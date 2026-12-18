import secrets
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models import Issue, IssueAttachment, IssueStatusHistory
from app.schemas.issue import IssueDetailResponse, IssueSummary

PUBLIC_VISIBLE_STATUSES = ("open", "in_progress", "resolved")
TRACKING_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generate_unique_tracking_code(db: Session) -> str:
    """Generate a unique tracking code formatted as CS-XXXXXX."""
    for _ in range(20):
        suffix = "".join(secrets.choice(TRACKING_ALPHABET) for _ in range(6))
        code = f"CS-{suffix}"
        existing = db.scalar(select(Issue.id).where(Issue.tracking_code == code))
        if not existing:
            return code
    raise RuntimeError("Failed to generate a unique tracking code.")


def serialize_issue_summary(issue: Issue) -> IssueSummary:
    """Convert an Issue ORM object into a public IssueSummary schema."""
    return IssueSummary(
        id=issue.id,
        tracking_code=issue.tracking_code,
        title=issue.title,
        description=issue.description,
        category=issue.category,
        severity=issue.severity,
        status=issue.status,
        ai_status=issue.ai_status,
        latitude=issue.latitude,
        longitude=issue.longitude,
        address_text=issue.address_text,
        image_url=issue.image_url,
        department_name=issue.department.name if issue.department else None,
        created_at=issue.created_at,
    )


def serialize_issue_detail(db: Session, issue: Issue) -> IssueDetailResponse:
    """Convert an Issue ORM object into a detailed public response with timeline."""
    duplicate_code: str | None = None
    if issue.duplicate_of_id:
        duplicate_code = db.scalar(
            select(Issue.tracking_code).where(Issue.id == issue.duplicate_of_id)
        )

    return IssueDetailResponse(
        id=issue.id,
        tracking_code=issue.tracking_code,
        title=issue.title,
        description=issue.description,
        category=issue.category,
        severity=issue.severity,
        status=issue.status,
        ai_status=issue.ai_status,
        latitude=issue.latitude,
        longitude=issue.longitude,
        address_text=issue.address_text,
        image_url=issue.image_url,
        department_name=issue.department.name if issue.department else None,
        reporter_name=issue.reporter_name,
        duplicate_of_tracking_code=duplicate_code,
        created_at=issue.created_at,
        updated_at=issue.updated_at,
        status_history=issue.status_history,
    )


def create_public_issue(
    db: Session,
    *,
    title: str,
    description: str,
    category: str,
    latitude: float,
    longitude: float,
    image_url: str,
    address_text: str | None = None,
    reporter_name: str | None = None,
    reporter_contact: str | None = None,
    attachment_content_type: str | None = None,
    attachment_original_name: str | None = None,
) -> Issue:
    """Persist a new citizen-submitted issue and record its initial status history."""
    tracking_code = generate_unique_tracking_code(db)

    issue = Issue(
        tracking_code=tracking_code,
        title=title.strip(),
        description=description.strip(),
        category=category.strip() or "Uncategorized",
        status="open",
        ai_status="pending",
        latitude=latitude,
        longitude=longitude,
        address_text=address_text.strip() if address_text else None,
        image_url=image_url,
        reporter_name=reporter_name.strip() if reporter_name else None,
        reporter_contact=reporter_contact.strip() if reporter_contact else None,
    )
    db.add(issue)
    db.flush()

    initial_history = IssueStatusHistory(
        issue_id=issue.id,
        old_status=None,
        new_status="open",
        note="Issue submitted by citizen.",
    )
    db.add(initial_history)
    if image_url:
        db.add(
            IssueAttachment(
                issue_id=issue.id,
                storage_url=image_url,
                content_type=attachment_content_type,
                original_name=attachment_original_name,
            )
        )
    db.commit()
    db.refresh(issue)
    return issue


def list_public_issues(
    db: Session,
    *,
    status_filter: str | None = None,
    category_filter: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[IssueSummary], int]:
    """Return publicly visible issues (excluding rejected/duplicate by default)."""
    conditions = []
    if status_filter:
        conditions.append(Issue.status == status_filter.strip().lower())
    else:
        conditions.append(Issue.status.in_(PUBLIC_VISIBLE_STATUSES))

    if category_filter:
        conditions.append(Issue.category == category_filter.strip())

    total = db.scalar(select(func.count(Issue.id)).where(*conditions)) or 0

    stmt = (
        select(Issue)
        .options(joinedload(Issue.department))
        .where(*conditions)
        .order_by(Issue.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    issues = db.scalars(stmt).all()
    return [serialize_issue_summary(issue) for issue in issues], total


def get_issue_by_tracking_code(db: Session, tracking_code: str) -> Issue | None:
    """Look up a single issue by case-insensitive tracking code."""
    normalized = tracking_code.strip().upper()
    stmt = (
        select(Issue)
        .options(
            joinedload(Issue.department),
            selectinload(Issue.status_history),
        )
        .where(Issue.tracking_code == normalized)
    )
    return db.scalar(stmt)


def get_issue_by_id(db: Session, issue_id: uuid.UUID) -> Issue | None:
    """Look up a single issue by UUID."""
    stmt = (
        select(Issue)
        .options(
            joinedload(Issue.department),
            selectinload(Issue.status_history),
        )
        .where(Issue.id == issue_id)
    )
    return db.scalar(stmt)
