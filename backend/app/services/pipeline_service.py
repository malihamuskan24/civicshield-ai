import asyncio
from pathlib import Path
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models import AIAnalysis, Department, Issue
from app.services.embedding_service import EmbeddingResult, generate_issue_embedding
from app.services.qwen_vl_service import VisionAnalysisResult, analyze_issue_image
from app.services.severity_service import score_issue_severity

# Serialize local Ollama vision calls so CPU/RAM is not overloaded by concurrent requests
_ollama_semaphore = asyncio.Semaphore(1)


def _resolve_local_image_path(image_url: str | None) -> Path:
    settings = get_settings()
    if not image_url:
        return Path("")
    filename = Path(image_url).name
    return settings.upload_path / filename


def _upsert_ai_analysis(
    db: Session,
    *,
    issue: Issue,
    vision: VisionAnalysisResult,
    predicted_category: str,
    predicted_severity: str,
    suggested_department_id: int | None,
    visual_summary: str,
    raw_payload: dict,
) -> None:
    existing = db.scalar(select(AIAnalysis).where(AIAnalysis.issue_id == issue.id))
    if existing:
        existing.model_name = vision.model_name
        existing.predicted_category = predicted_category
        existing.predicted_severity = predicted_severity
        existing.suggested_department_id = suggested_department_id
        existing.visual_summary = visual_summary
        existing.is_valid_civic_issue = vision.is_valid_civic_issue
        existing.confidence = vision.confidence
        existing.raw_response = raw_payload
    else:
        db.add(
            AIAnalysis(
                issue_id=issue.id,
                model_name=vision.model_name,
                predicted_category=predicted_category,
                predicted_severity=predicted_severity,
                suggested_department_id=suggested_department_id,
                visual_summary=visual_summary,
                is_valid_civic_issue=vision.is_valid_civic_issue,
                confidence=vision.confidence,
                raw_response=raw_payload,
            )
        )


async def run_issue_ai_pipeline(
    issue_id: uuid.UUID,
    session_factory=SessionLocal,
) -> None:
    """Run Qwen3-VL, explainable severity scoring, and E5 embedding in the background."""
    with session_factory() as db:
        issue = db.scalar(select(Issue).where(Issue.id == issue_id))
        if not issue:
            return
        title = issue.title
        description = issue.description
        category = issue.category
        address_text = issue.address_text
        image_url = issue.image_url
        latitude = getattr(issue, "latitude", None)
        longitude = getattr(issue, "longitude", None)

    image_path = _resolve_local_image_path(image_url)

    async with _ollama_semaphore:
        vision: VisionAnalysisResult = await analyze_issue_image(
            image_path=image_path,
            title=title,
            description=description,
            citizen_category=category,
            latitude=latitude,
            longitude=longitude,
        )

    severity_rec = score_issue_severity(
        title=title,
        description=description,
        category=category,
        address_text=address_text,
        vision_severity=vision.predicted_severity if vision.status == "completed" else None,
        vision_confidence=vision.confidence if vision.status == "completed" else None,
    )

    visual_summary_for_e5 = (
        vision.visual_summary if vision.status == "completed" else None
    )
    embedding_res: EmbeddingResult = await asyncio.to_thread(
        generate_issue_embedding,
        title=title,
        description=description,
        category=category,
        visual_summary=visual_summary_for_e5,
    )

    with session_factory() as db:
        issue = db.scalar(select(Issue).where(Issue.id == issue_id))
        if not issue:
            return

        suggested_dept_id: int | None = None
        if vision.suggested_department_slug:
            suggested_dept_id = db.scalar(
                select(Department.id).where(Department.slug == vision.suggested_department_slug)
            )

        issue.severity = severity_rec.level
        issue.ai_status = (
            "completed"
            if vision.status == "completed" and embedding_res.status == "completed"
            else "failed"
        )

        if embedding_res.status == "completed" and embedding_res.vector is not None:
            issue.embedding = embedding_res.vector

        visual_summary_text = (
            vision.visual_summary
            if vision.status == "completed" and vision.visual_summary
            else f"Vision analysis failed: {vision.error or 'Ollama unavailable.'}"
        )

        raw_payload = {
            "vision_status": vision.status,
            "vision_error": vision.error,
            "vision_raw": vision.raw_response,
            "embedding_status": embedding_res.status,
            "embedding_error": embedding_res.error,
            "severity_recommendation": severity_rec.to_dict(),
            "usage": vision.usage,
            "estimated_cost_usd": vision.estimated_cost_usd,
        }

        _upsert_ai_analysis(
            db,
            issue=issue,
            vision=vision,
            predicted_category=vision.predicted_category or issue.category,
            predicted_severity=severity_rec.level,
            suggested_department_id=suggested_dept_id,
            visual_summary=visual_summary_text,
            raw_payload=raw_payload,
        )
        db.commit()
