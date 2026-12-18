import uuid
import time
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased, joinedload

from app.core.database import get_db
from app.core.security import (
    create_access_token,
    get_current_admin_user,
    oauth2_scheme,
    verify_password,
)
from app.models import AdminUser, Department, DuplicateCandidate, Issue, IssueStatusHistory
from app.schemas.admin import (
    AdminLogin,
    AdminStats,
    AdminUserOut,
    DepartmentCreate,
    DepartmentOut,
    DepartmentUpdate,
    DuplicateCandidateOut,
    DuplicateReview,
    IssueAdminUpdate,
    TokenResponse,
)
from app.services.duplicate_service import run_duplicate_detection

router = APIRouter(prefix="/admin", tags=["admin"])

_LOGIN_WINDOW_SECONDS = 60
_LOGIN_ATTEMPTS_LIMIT = 10
_login_attempts: dict[str, list[float]] = {}


def _check_login_rate_limit(request: Request) -> None:
    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    attempts = [timestamp for timestamp in _login_attempts.get(client_ip, []) if now - timestamp < _LOGIN_WINDOW_SECONDS]
    if len(attempts) >= _LOGIN_ATTEMPTS_LIMIT:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Please try again later.",
        )
    attempts.append(now)
    _login_attempts[client_ip] = attempts


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------


@router.post(
    "/auth/login",
    response_model=TokenResponse,
    summary="Admin login",
)
def admin_login(
    credentials: AdminLogin,
    request: Request,
    db: Session = Depends(get_db),
):
    """Authenticate an administrator and return a JWT access token."""
    _check_login_rate_limit(request)
    admin = db.scalar(select(AdminUser).where(AdminUser.email == credentials.email))
    if admin is None or not verify_password(credentials.password, admin.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if admin.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator role required.",
        )
    token = create_access_token(subject=admin.email, extra_claims={"role": admin.role})
    return TokenResponse(access_token=token)


@router.get(
    "/auth/me",
    response_model=AdminUserOut,
    summary="Current admin user",
)
def admin_me(
    current_admin: Annotated[AdminUser, Depends(get_current_admin_user)],
):
    """Return the currently authenticated administrator."""
    return current_admin


# ---------------------------------------------------------------------------
# Issue management (admin)
# ---------------------------------------------------------------------------


@router.get(
    "/issues",
    summary="List all issues (admin view)",
)
def admin_list_issues(
    current_admin: Annotated[AdminUser, Depends(get_current_admin_user)],
    db: Session = Depends(get_db),
    status_filter: str | None = Query(None, alias="status"),
    category: str | None = Query(None),
    search: str | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    """List all issues including duplicates/rejected, for admin review."""
    conditions = []
    if status_filter:
        conditions.append(Issue.status == status_filter.strip().lower())
    if category:
        conditions.append(Issue.category == category.strip())
    if search and search.strip():
        search_pattern = f"%{search.strip()}%"
        conditions.append(
            or_(
                Issue.tracking_code.ilike(search_pattern),
                Issue.title.ilike(search_pattern),
                Issue.description.ilike(search_pattern),
            )
        )

    stmt = select(Issue).options(joinedload(Issue.department))
    if conditions:
        stmt = stmt.where(*conditions)
    stmt = stmt.order_by(Issue.created_at.desc()).limit(limit).offset(offset)

    issues = db.scalars(stmt).all()
    total = db.scalar(select(func.count(Issue.id)).where(*conditions)) or 0

    return {
        "items": [
            {
                "id": i.id,
                "tracking_code": i.tracking_code,
                "title": i.title,
                "description": i.description,
                "category": i.category,
                "severity": i.severity,
                "status": i.status,
                "ai_status": i.ai_status,
                "latitude": i.latitude,
                "longitude": i.longitude,
                "address_text": i.address_text,
                "image_url": i.image_url,
                "department_name": i.department.name if i.department else None,
                "department_id": i.department_id,
                "duplicate_of_id": i.duplicate_of_id,
                "created_at": i.created_at,
                "updated_at": i.updated_at,
            }
            for i in issues
        ],
        "total": total,
    }


@router.patch(
    "/issues/{issue_id}",
    summary="Update issue status / department (admin)",
)
def admin_update_issue(
    issue_id: uuid.UUID,
    update: IssueAdminUpdate,
    current_admin: Annotated[AdminUser, Depends(get_current_admin_user)],
    db: Session = Depends(get_db),
):
    """Update an issue's status, department, and record a status history entry."""
    issue = db.get(Issue, issue_id)
    if issue is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Issue not found.",
        )

    old_status = issue.status
    changed = False

    if update.status is not None and update.status != old_status:
        issue.status = update.status.strip().lower()
        changed = True

    if (
        "department_id" in update.model_fields_set
        and issue.department_id != update.department_id
    ):
        if update.department_id is not None:
            department = db.get(Department, update.department_id)
            if department is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Department not found.",
                )
        issue.department_id = update.department_id
        changed = True

    if changed or update.note:
        history = IssueStatusHistory(
            issue_id=issue.id,
            old_status=old_status,
            new_status=issue.status,
            note=update.note or (
                f"Status updated by admin {current_admin.email}."
                if update.status is not None
                else "Department updated by admin."
            ),
            changed_by=current_admin.id,
        )
        db.add(history)

    try:
        db.commit()
        db.refresh(issue)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Issue update conflicts with existing database constraints.",
        ) from exc

    return {
        "id": issue.id,
        "tracking_code": issue.tracking_code,
        "status": issue.status,
        "department_id": issue.department_id,
        "ai_status": issue.ai_status,
    }


# ---------------------------------------------------------------------------
# Department management (admin)
# ---------------------------------------------------------------------------


@router.get(
    "/departments",
    response_model=list[DepartmentOut],
    summary="List all departments (admin)",
)
def admin_list_departments(
    current_admin: Annotated[AdminUser, Depends(get_current_admin_user)],
    db: Session = Depends(get_db),
):
    """List all civic departments."""
    departments = db.scalars(select(Department).order_by(Department.name.asc())).all()
    return departments


@router.post(
    "/departments",
    response_model=DepartmentOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a department (admin)",
)
def admin_create_department(
    payload: DepartmentCreate,
    current_admin: Annotated[AdminUser, Depends(get_current_admin_user)],
    db: Session = Depends(get_db),
):
    """Create a new civic department."""
    exists = db.scalar(select(Department).where(Department.slug == payload.slug))
    if exists:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Department with slug '{payload.slug}' already exists.",
        )
    dept = Department(
        name=payload.name,
        slug=payload.slug,
        description=payload.description,
    )
    db.add(dept)
    db.commit()
    db.refresh(dept)
    return dept


@router.put(
    "/departments/{dept_id}",
    response_model=DepartmentOut,
    summary="Update a department (admin)",
)
def admin_update_department(
    dept_id: int,
    payload: DepartmentUpdate,
    current_admin: Annotated[AdminUser, Depends(get_current_admin_user)],
    db: Session = Depends(get_db),
):
    """Update an existing civic department."""
    dept = db.get(Department, dept_id)
    if dept is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Department not found.",
        )

    if payload.name is not None:
        dept.name = payload.name
    if payload.slug is not None:
        slug_exists = db.scalar(
            select(Department).where(
                Department.slug == payload.slug,
                Department.id != dept_id,
            )
        )
        if slug_exists:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Department with slug '{payload.slug}' already exists.",
            )
        dept.slug = payload.slug
    if payload.description is not None:
        dept.description = payload.description

    db.commit()
    db.refresh(dept)
    return dept


@router.delete(
    "/departments/{dept_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a department (admin)",
)
def admin_delete_department(
    dept_id: int,
    current_admin: Annotated[AdminUser, Depends(get_current_admin_user)],
    db: Session = Depends(get_db),
):
    """Delete a civic department (issues referencing it are set to NULL)."""
    dept = db.get(Department, dept_id)
    if dept is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Department not found.",
        )
    db.delete(dept)
    db.commit()
    return None


# ---------------------------------------------------------------------------
# Duplicate review (admin)
# ---------------------------------------------------------------------------


@router.get(
    "/duplicates",
    response_model=list[DuplicateCandidateOut],
    summary="List pending duplicate candidates (admin)",
)
def admin_list_duplicates(
    current_admin: Annotated[AdminUser, Depends(get_current_admin_user)],
    db: Session = Depends(get_db),
    review_status: str | None = Query(None, alias="status"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    """List duplicate candidate pairs for admin review."""
    conditions = []
    if review_status:
        conditions.append(DuplicateCandidate.review_status == review_status)

    source_issue = aliased(Issue)
    candidate_issue = aliased(Issue)
    stmt = (
        select(DuplicateCandidate, source_issue, candidate_issue)
        .join(source_issue, source_issue.id == DuplicateCandidate.issue_id)
        .join(candidate_issue, candidate_issue.id == DuplicateCandidate.candidate_issue_id)
        .order_by(
        DuplicateCandidate.created_at.desc()
        )
    )
    if conditions:
        stmt = stmt.where(*conditions)
    stmt = stmt.limit(limit).offset(offset)

    rows = db.execute(stmt).all()
    result = []
    for row, source, candidate in rows:
        result.append(
            DuplicateCandidateOut(
                id=row.id,
                issue_id=row.issue_id,
                candidate_issue_id=row.candidate_issue_id,
                issue_tracking_code=source.tracking_code,
                issue_title=source.title,
                candidate_tracking_code=candidate.tracking_code,
                candidate_title=candidate.title,
                similarity_score=row.similarity_score,
                distance_meters=row.distance_meters,
                review_status=row.review_status,
                created_at=row.created_at,
            )
        )
    return result


@router.post(
    "/duplicates/{candidate_id}/review",
    summary="Review a duplicate candidate (admin)",
)
def admin_review_duplicate(
    candidate_id: int,
    payload: DuplicateReview,
    current_admin: Annotated[AdminUser, Depends(get_current_admin_user)],
    db: Session = Depends(get_db),
):
    """Approve or reject a duplicate candidate. If approved, link the issues."""
    candidate = db.get(DuplicateCandidate, candidate_id)
    if candidate is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Duplicate candidate not found.",
        )

    if payload.review_status not in ("approved", "rejected"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="review_status must be 'approved' or 'rejected'.",
        )

    candidate.review_status = payload.review_status
    candidate.reviewed_by = current_admin.id

    if payload.review_status == "approved":
        issue = db.get(Issue, candidate.issue_id)
        if issue is not None:
            issue.duplicate_of_id = candidate.candidate_issue_id
            issue.status = "duplicate"

    db.commit()
    return {
        "id": candidate.id,
        "review_status": candidate.review_status,
        "reviewed_by": current_admin.id,
    }


# ---------------------------------------------------------------------------
# Dashboard statistics (admin)
# ---------------------------------------------------------------------------


@router.get(
    "/stats",
    response_model=AdminStats,
    summary="Admin dashboard statistics",
)
def admin_stats(
    current_admin: Annotated[AdminUser, Depends(get_current_admin_user)],
    db: Session = Depends(get_db),
):
    """Return aggregate statistics for the admin dashboard."""
    total_issues = db.scalar(select(func.count(Issue.id))) or 0

    status_rows = db.execute(
        select(Issue.status, func.count(Issue.id)).group_by(Issue.status)
    ).all()
    issues_by_status = {row[0]: row[1] for row in status_rows}

    category_rows = db.execute(
        select(Issue.category, func.count(Issue.id)).group_by(Issue.category)
    ).all()
    issues_by_category = {row[0]: row[1] for row in category_rows}

    severity_rows = db.execute(
        select(Issue.severity, func.count(Issue.id)).group_by(Issue.severity)
    ).all()
    issues_by_severity = {row[0]: row[1] for row in severity_rows}

    pending_duplicates = db.scalar(
        select(func.count(DuplicateCandidate.id)).where(
            DuplicateCandidate.review_status == "pending"
        )
    ) or 0

    return AdminStats(
        total_issues=total_issues,
        issues_by_status=issues_by_status,
        issues_by_category=issues_by_category,
        issues_by_severity=issues_by_severity,
        pending_duplicates=pending_duplicates,
    )
