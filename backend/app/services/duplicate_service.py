import math
from typing import Any

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models import Department, DuplicateCandidate, Issue

settings = get_settings()


def _haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two points in meters."""
    R = 6_371_000.0  # Earth radius in meters
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)

    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * R * math.asin(math.sqrt(a))


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Cosine similarity between two vectors (assumes normalized vectors)."""
    dot = sum(x * y for x, y in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(x * x for x in vec_a))
    norm_b = math.sqrt(sum(x * x for x in vec_b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def find_potential_duplicates(
    issue: Issue,
    radius_meters: float | None = None,
    similarity_threshold: float | None = None,
) -> list[dict[str, Any]]:
    """Find existing issues similar to `issue` by embedding + proximity.

    Returns a list of dicts with keys: candidate_issue, similarity_score,
    distance_meters. Caller is responsible for persisting DuplicateCandidate
    rows and avoiding duplicates.
    """
    if radius_meters is None:
        radius_meters = settings.DUPLICATE_RADIUS_METERS
    if similarity_threshold is None:
        similarity_threshold = settings.DUPLICATE_SIMILARITY_THRESHOLD

        if issue.embedding is None:
            return []

        with SessionLocal() as db:
            candidates = list(
                db.scalars(
                    select(Issue).where(
                        Issue.id != issue.id,
                        Issue.embedding.is_not(None),
                    )
                )
            )

    results: list[dict[str, Any]] = []
    for other in candidates:
        sim = _cosine_similarity(issue.embedding, other.embedding)
        if sim < similarity_threshold:
            continue
        dist = _haversine_meters(
            issue.latitude, issue.longitude, other.latitude, other.longitude
        )
        if dist > radius_meters:
            continue
        results.append(
            {
                "candidate_issue": other,
                "similarity_score": round(sim, 4),
                "distance_meters": round(dist, 2),
            }
        )

    results.sort(key=lambda r: r["similarity_score"], reverse=True)
    return results


def persist_duplicate_candidates(
    db,
    issue: Issue,
    candidates: list[dict[str, Any]],
) -> list[DuplicateCandidate]:
    """Insert DuplicateCandidate rows for new pairs that don't already exist."""
    created: list[DuplicateCandidate] = []
    for cand in candidates:
        other = cand["candidate_issue"]
        existing = db.scalar(
            select(DuplicateCandidate).where(
                DuplicateCandidate.issue_id == issue.id,
                DuplicateCandidate.candidate_issue_id == other.id,
            )
        )
        if existing:
            continue
        row = DuplicateCandidate(
            issue_id=issue.id,
            candidate_issue_id=other.id,
            similarity_score=cand["similarity_score"],
            distance_meters=cand["distance_meters"],
            review_status="pending",
        )
        db.add(row)
        created.append(row)
    db.commit()
    return created


def run_duplicate_detection(issue_id) -> None:
    """Background task: run duplicate detection for an issue and persist candidates.

    Safe to call even when the database is unavailable (e.g. test environments).
    """
    try:
        with SessionLocal() as db:
            issue = db.get(Issue, issue_id)
            if issue is None:
                return
            candidates = find_potential_duplicates(issue)
            if candidates:
                persist_duplicate_candidates(db, issue, candidates)
    except Exception:  # noqa: BLE001
        # Duplicate detection is best-effort; never block issue submission.
        return
