import base64
from dataclasses import dataclass
import io
import json
from pathlib import Path
from typing import Any

import httpx
from PIL import Image, ImageOps
from pydantic import ValidationError

from app.core.config import get_settings
from app.schemas.ai import CivicAIOutput
from app.services.ai_provider_service import analyze_gemini, analyze_openai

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
    "with exact keys category, subcategory, severity, department, summary, description, "
    "location, urgency, confidence, requires_human_review, suggested_action, and status. "
    "Use severity low/medium/high/critical and urgency low/normal/urgent/emergency."
)

DEPARTMENT_MAPPING = {
    "pothole": "roads-infrastructure",
    "garbage": "sanitation-waste",
    "water_leakage": "water-drainage",
    "streetlight": "street-lighting",
    "drainage": "water-drainage",
    "traffic": "roads-infrastructure",
    "encroachment": "parks-public-safety",
    "other": "parks-public-safety",
}


def _civic_prompt(title: str, description: str, citizen_category: str, latitude: float | None = None, longitude: float | None = None) -> str:
    location = ""
    if latitude is not None and longitude is not None:
        location = f"\nLatitude: {latitude}\nLongitude: {longitude}"
    return (
        f"{VISION_SYSTEM_PROMPT}\nCitizen issue:\nTitle: {title}\n"
        f"Citizen-selected category: {citizen_category}\nDescription: {description}{location}\n"
        "Return JSON with category, subcategory, severity, department, summary, description, "
        "location, urgency, confidence, requires_human_review, suggested_action, and status."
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
    is_valid_civic_issue: bool = False
    confidence: float | None = None
    raw_response: dict[str, Any] | None = None
    error: str | None = None
    usage: dict[str, Any] | None = None
    estimated_cost_usd: float = 0.0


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
    latitude: float | None = None,
    longitude: float | None = None,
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
                    + (f"\nLatitude: {latitude}\nLongitude: {longitude}" if latitude is not None and longitude is not None else "")
                ),
                "images": [image_b64],
            },
        ],
    }

    primary = settings.AI_PROVIDER.lower()
    if primary in {"openai", "gemini"}:
        if not settings.AI_CLOUD_CONSENT_ENABLED:
            return VisionAnalysisResult(status="failed", model_name=model_name, error="Cloud AI consent is not enabled.")
        prompt = _civic_prompt(title, description, citizen_category)
        try:
            if primary == "openai":
                if not settings.OPENAI_API_KEY or not settings.OPENAI_MODEL:
                    raise ValueError("OpenAI API key/model is not configured.")
                parsed = await analyze_openai(
                    base_url=settings.OPENAI_BASE_URL,
                    api_key=settings.OPENAI_API_KEY,
                    model=settings.OPENAI_MODEL,
                    prompt=prompt,
                    image_b64=image_b64,
                    timeout=settings.OLLAMA_TIMEOUT_SECONDS,
                )
                provider_model = settings.OPENAI_MODEL
            else:
                if not settings.GEMINI_API_KEY or not settings.GEMINI_MODEL:
                    raise ValueError("Gemini API key/model is not configured.")
                parsed = await analyze_gemini(
                    base_url=settings.GEMINI_BASE_URL,
                    api_key=settings.GEMINI_API_KEY,
                    model=settings.GEMINI_MODEL,
                    prompt=prompt,
                    image_b64=image_b64,
                    timeout=settings.OLLAMA_TIMEOUT_SECONDS,
                )
                provider_model = settings.GEMINI_MODEL
        except Exception as exc:  # noqa: BLE001
            return VisionAnalysisResult(status="failed", model_name=provider_model if "provider_model" in locals() else primary, error=f"{primary} AI request failed: {exc}")
        return _validated_vision_result(parsed, provider_model, citizen_category)

    last_error: Exception | None = None
    for attempt in range(max(1, settings.AI_REQUEST_RETRIES + 1)):
        try:
            async with httpx.AsyncClient(timeout=settings.OLLAMA_TIMEOUT_SECONDS) as client:
                response = await client.post(f"{base_url}/api/chat", json=payload)
                response.raise_for_status()
                data = response.json()
            break
        except (httpx.TimeoutException, httpx.ConnectError) as exc:
            last_error = exc
            if attempt < settings.AI_REQUEST_RETRIES:
                continue
        except httpx.HTTPStatusError as exc:
            return VisionAnalysisResult(
                status="failed",
                model_name=model_name,
                error=f"Ollama returned HTTP {exc.response.status_code}: {exc.response.text[:200]}",
            )
        except Exception as exc:  # noqa: BLE001
            return VisionAnalysisResult(status="failed", model_name=model_name, error=f"Unexpected Ollama error: {exc}")
    else:
        if isinstance(last_error, httpx.TimeoutException):
            ollama_error = f"Ollama request timed out after {settings.OLLAMA_TIMEOUT_SECONDS:.0f}s while running '{model_name}'."
        else:
            ollama_error = f"Ollama service is unavailable at '{base_url}'."
        if settings.AI_FALLBACK_ENABLED and settings.AI_CLOUD_CONSENT_ENABLED:
            prompt = _civic_prompt(title, description, citizen_category)
            try:
                if settings.OPENAI_API_KEY and settings.OPENAI_MODEL:
                    parsed = await analyze_openai(
                        base_url=settings.OPENAI_BASE_URL,
                        api_key=settings.OPENAI_API_KEY,
                        model=settings.OPENAI_MODEL,
                        prompt=prompt,
                        image_b64=image_b64,
                        timeout=settings.OLLAMA_TIMEOUT_SECONDS,
                    )
                    return _validated_vision_result(parsed, settings.OPENAI_MODEL, citizen_category)
                if settings.GEMINI_API_KEY and settings.GEMINI_MODEL:
                    parsed = await analyze_gemini(
                        base_url=settings.GEMINI_BASE_URL,
                        api_key=settings.GEMINI_API_KEY,
                        model=settings.GEMINI_MODEL,
                        prompt=prompt,
                        image_b64=image_b64,
                        timeout=settings.OLLAMA_TIMEOUT_SECONDS,
                    )
                    return _validated_vision_result(parsed, settings.GEMINI_MODEL, citizen_category)
            except Exception as exc:  # noqa: BLE001
                return VisionAnalysisResult(status="failed", model_name=model_name, error=f"{ollama_error} Cloud fallback failed: {exc}")
        return VisionAnalysisResult(status="failed", model_name=model_name, error=ollama_error)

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

    if "category" in parsed and "severity" in parsed:
        return _validated_vision_result(parsed, model_name, citizen_category)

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

    civic_output = _legacy_to_civic_output(parsed, citizen_description=description)
    try:
        CivicAIOutput.model_validate(civic_output)
    except ValidationError as exc:
        return VisionAnalysisResult(
            status="failed",
            model_name=model_name,
            raw_response=parsed,
            error=f"Ollama returned invalid structured output: {exc}",
        )

    return VisionAnalysisResult(
        status="completed",
        model_name=model_name,
        predicted_category=civic_output["category"],
        predicted_severity=predicted_severity,
        suggested_department_slug=suggested_dept,
        visual_summary=str(parsed.get("visual_summary") or "Visual inspection completed.").strip(),
        is_valid_civic_issue=bool(parsed.get("is_valid_civic_issue", True)) and not civic_output["requires_human_review"],
        confidence=civic_output["confidence"],
        raw_response={**parsed, "validated_civic_output": civic_output},
        usage={
            "prompt_eval_count": data.get("prompt_eval_count"),
            "eval_count": data.get("eval_count"),
        },
        estimated_cost_usd=0.0,
    )


def _validated_vision_result(parsed: dict[str, Any], model_name: str, citizen_category: str) -> VisionAnalysisResult:
    normalized = dict(parsed)
    normalized["category"] = str(normalized.get("category") or citizen_category or "other").strip().lower()
    normalized["subcategory"] = str(normalized.get("subcategory") or normalized["category"]).strip().lower()
    normalized["severity"] = str(normalized.get("severity") or "medium").strip().lower()
    normalized["urgency"] = str(normalized.get("urgency") or "normal").strip().lower()
    normalized["status"] = "pending" if normalized.get("status") not in {"pending", "in_review"} else normalized["status"]
    try:
        normalized["confidence"] = max(0.0, min(1.0, float(normalized.get("confidence", 0.5))))
    except (TypeError, ValueError):
        normalized["confidence"] = 0.5
    normalized["requires_human_review"] = bool(normalized.get("requires_human_review", normalized["confidence"] < 0.7))

    location = normalized.get("location")
    if isinstance(location, str):
        try:
            lat_text, lon_text = (part.strip() for part in location.split(",", 1))
            normalized["location"] = {"latitude": float(lat_text), "longitude": float(lon_text)}
        except (TypeError, ValueError):
            normalized.pop("location", None)
    elif location is not None and not isinstance(location, dict):
        normalized.pop("location", None)

    try:
        validated = CivicAIOutput.model_validate(normalized)
    except ValidationError as exc:
        return VisionAnalysisResult(status="failed", model_name=model_name, error=f"AI returned invalid structured output: {exc}")
    severity = validated.severity
    department = DEPARTMENT_MAPPING.get(validated.category, "parks-public-safety")
    return VisionAnalysisResult(
        status="completed",
        model_name=model_name,
        predicted_category=validated.category,
        predicted_severity=severity,
        suggested_department_slug=department,
        visual_summary=validated.summary,
        is_valid_civic_issue=not validated.requires_human_review,
        confidence=validated.confidence,
        raw_response=validated.model_dump(),
        usage=parsed.get("_usage"),
        estimated_cost_usd=0.0,
    )


def _legacy_to_civic_output(
    parsed: dict[str, Any],
    *,
    citizen_description: str,
) -> dict[str, Any]:
    category = str(parsed.get("predicted_category") or "other").strip().lower()
    category_map = {
        "pothole": "pothole",
        "roads & infrastructure": "pothole",
        "garbage": "garbage",
        "sanitation": "garbage",
        "water leakage": "water_leakage",
        "streetlight": "streetlight",
        "drainage": "drainage",
        "traffic": "traffic",
        "encroachment": "encroachment",
    }
    normalized_category = category_map.get(category, "other")
    raw_severity = str(parsed.get("predicted_severity") or "medium").lower()
    severity = raw_severity if raw_severity in {"low", "medium", "high", "critical"} else "medium"
    confidence_raw = parsed.get("confidence")
    try:
        confidence = max(0.0, min(1.0, float(confidence_raw)))
    except (TypeError, ValueError):
        confidence = 0.5
    urgency = {"low": "low", "medium": "normal", "high": "urgent", "critical": "emergency"}[severity]
    summary = str(parsed.get("visual_summary") or "Civic issue detected.")
    return {
        "category": normalized_category,
        "subcategory": normalized_category,
        "severity": severity,
        "department": "municipal_road_department",
        "summary": summary,
        "description": citizen_description,
        "urgency": urgency,
        "confidence": confidence,
        "requires_human_review": confidence < 0.7,
        "suggested_action": "Inspect the reported civic issue and take appropriate action.",
        "status": "pending",
    }


async def check_ollama_model_available(model: str | None = None) -> tuple[bool, str]:
    """Check Ollama connectivity and whether the configured model is installed."""
    settings = get_settings()
    base_url = settings.OLLAMA_BASE_URL.rstrip("/")
    expected = model or settings.OLLAMA_VL_MODEL
    try:
        async with httpx.AsyncClient(timeout=min(settings.OLLAMA_TIMEOUT_SECONDS, 10.0)) as client:
            response = await client.get(f"{base_url}/api/tags")
            response.raise_for_status()
            models = response.json().get("models", [])
    except Exception as exc:  # noqa: BLE001
        return False, f"Ollama unavailable: {exc}"

    names = {item.get("name", "") for item in models}
    if expected in names or f"{expected}:latest" in names:
        return True, expected
    return False, f"Model '{expected}' is not installed."
