import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict


class AdminLogin(BaseModel):
    """Admin login credentials."""

    email: str
    password: str


class TokenResponse(BaseModel):
    """JWT access token response."""

    access_token: str
    token_type: str = "bearer"


class AdminUserOut(BaseModel):
    """Public admin user representation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str


class IssueAdminUpdate(BaseModel):
    """Fields an administrator can update on an issue."""

    status: Literal["open", "in_progress", "resolved", "rejected", "duplicate"] | None = None
    department_id: int | None = None
    note: str | None = None


class DepartmentCreate(BaseModel):
    """Payload for creating a civic department."""

    name: str
    slug: str
    description: str | None = None


class DepartmentUpdate(BaseModel):
    """Payload for updating a civic department."""

    name: str | None = None
    slug: str | None = None
    description: str | None = None


class DepartmentOut(BaseModel):
    """Department representation for admin API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    description: str | None = None


class DuplicateCandidateOut(BaseModel):
    """Duplicate candidate returned to admins for review."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    issue_id: uuid.UUID
    candidate_issue_id: uuid.UUID
    issue_tracking_code: str
    issue_title: str
    candidate_tracking_code: str
    candidate_title: str
    similarity_score: float
    distance_meters: float
    review_status: str
    created_at: datetime


class DuplicateReview(BaseModel):
    """Admin decision on a duplicate candidate."""

    review_status: str
    note: str | None = None


class AdminStats(BaseModel):
    """Dashboard statistics for the admin portal."""

    total_issues: int
    issues_by_status: dict[str, int]
    issues_by_category: dict[str, int]
    issues_by_severity: dict[str, int]
    pending_duplicates: int
