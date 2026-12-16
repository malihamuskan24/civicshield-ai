import base64
from dataclasses import dataclass
import io
import json
from pathlib import Path
from typing import Any

import httpx
from PIL import Image, ImageOps

from app.core.config import get_settings

VALID_SEVERITIES = {"low", "medium", "high", "critical"}
VALID_DEPARTMENT_SLUGS = {
    "roads-infrastructure",
    "sanitation-waste",
    "water-drainage",
    "street-lighting",
    "parks-public-safety",
}

VISION_SYSTEM_PROMPT = (
    "You are a civic infrastructure triage assistant for CivicShield AI. "
    "Analyze the uploaded photo and citizen report text, then respond ONLY with valid JSON "
    "containing these exact keys: "
    "predicted_category (string), "
    "predicted_severity (one of: low, medium, high, critical), "
    "suggested_department_slug (one of: roads-infrastructure, sanitation-waste, "
    "water-drainage, street-lighting, parks-public-safety), "
    "visual_summary (1-2 concise sentences describing what is visible in the photo), "
    "is_valid_civic_issue (boolean), "
    "confidence (number between 0.0 and 1.0)."
)


@dataclass(frozen=True)
class VisionAnalysisResult:
    """Structured result from Qwen3-VL via Ollama (or explicit failure metadata)."""

    status: str  # "completed" | "failed"
    model_name: str
    predicted_category: str | None = None
    predicted_severity: str | None = None
    suggested_department_slug: str | None = None
    visual_summary: str | None = None
    is_valid_civic_issue: bool = True
    confidence: float | None = None
    raw_response: dict[str, Any] | None = None
    error: str | None = None


def prepare_resized_image_base64(image_path: Path, max_dim: int = 768) -> str:
    """Resize an image in memory with Pillow and return base64-encoded JPEG."""
    with Image.open(image_path) as img:
        normalized = ImageOps.exif_transpose(img)
        if normalized.mode not in ("RGB", "L"):
            normalized = normalized.convert("RGB")
        elif normalized.mode == "L":
            normalized = normalized.convert("RGB")

        normalized.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

        buffer = io.BytesIO()
        normalized.save(buffer, format="JPEG", quality=85, optimize=True)
    return base64.b64encode(buffer.getvalue()).decode("utf-8")


def _parse_json_content(raw_content: str) -> dict[str, Any]:
    """Parse strict JSON or fenced ```json ... ``` output from an LLM response."""
    cleaned = raw_content.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return json.loads(cleaned)


async def analyze_issue_image(
    *,
    image_path: Path,
    title: str,
    description: str,
    citizen_category: str,
) -> VisionAnalysisResult:
    """Send a resized issue photo + description to Ollama Qwen3-VL and parse JSON."""
    settings = get_settings()
    model_name = settings.OLLAMA_VL_MODEL
    base_url = settings.OLLAMA_BASE_URL.rstrip("/")

    if not image_path.is_file():
        return VisionAnalysisResult(
            status="failed",
            model_name=model_name,
            error=f"Issue image file not found at '{image_path}'.",
        )

    try:
        image_b64 = prepare_resized_image_base64(
            image_path, max_dim=settings.OLLAMA_IMAGE_MAX_DIM
        )
    except Exception as exc:  # noqa: BLE001
        return VisionAnalysisResult(
            status="failed",
            model_name=model_name,
            error=f"Failed to prepare image for vision analysis: {exc}",
        )

    payload = {
        "model": model_name,
        "stream": False,
        "format": "json",
        "messages": [
            {"role": "system", "content": VISION_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Title: {title}\n"
                    f"Citizen-selected category: {citizen_category}\n"
                    f"Description: {description}"
                ),
                "images": [image_b64],
            },
        ],
    }

    try:
        async with httpx.AsyncClient(timeout=settings.OLLAMA_TIMEOUT_SECONDS) as client:
            response = await client.post(f"{base_url}/api/chat", json=payload)
            response.raise_for_status()
            data = response.json()
    except httpx.TimeoutException:
        return VisionAnalysisResult(
            status="failed",
            model_name=model_name,
            error=(
                f"Ollama request timed out after {settings.OLLAMA_TIMEOUT_SECONDS:.0f}s "
                f"while running '{model_name}'."
            ),
        )
    except httpx.ConnectError:
        return VisionAnalysisResult(
            status="failed",
            model_name=model_name,
            error=f"Ollama service is unavailable at '{base_url}'.",
        )
    except httpx.HTTPStatusError as exc:
        return VisionAnalysisResult(
            status="failed",
            model_name=model_name,
            error=f"Ollama returned HTTP {exc.response.status_code}: {exc.response.text[:200]}",
        )
    except Exception as exc:  # noqa: BLE001
        return VisionAnalysisResult(
            status="failed",
            model_name=model_name,
            error=f"Unexpected Ollama error: {exc}",
        )

    content = data.get("message", {}).get("content", "")
    try:
        parsed = _parse_json_content(content)
    except Exception as exc:  # noqa: BLE001
        return VisionAnalysisResult(
            status="failed",
            model_name=model_name,
            raw_response=data if isinstance(data, dict) else None,
            error=f"Qwen3-VL did not return valid JSON: {exc}",
        )

    raw_sev = str(parsed.get("predicted_severity", "medium")).strip().lower()
    predicted_severity = raw_sev if raw_sev in VALID_SEVERITIES else "medium"

    raw_dept = str(parsed.get("suggested_department_slug", "")).strip().lower()
    suggested_dept = raw_dept if raw_dept in VALID_DEPARTMENT_SLUGS else None

    raw_conf = parsed.get("confidence")
    confidence: float | None = None
    if raw_conf is not None:
        try:
            confidence = max(0.0, min(1.0, float(raw_conf)))
        except (TypeError, ValueError):
            confidence = None

    return VisionAnalysisResult(
        status="completed",
        model_name=model_name,
        predicted_category=str(parsed.get("predicted_category") or citizen_category).strip(),
        predicted_severity=predicted_severity,
        suggested_department_slug=suggested_dept,
        visual_summary=str(parsed.get("visual_summary") or "Visual inspection completed.").strip(),
        is_valid_civic_issue=bool(parsed.get("is_valid_civic_issue", True)),
        confidence=confidence,
        raw_response=parsed,
    )
