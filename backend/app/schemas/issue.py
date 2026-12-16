import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class IssueStatusHistoryOut(BaseModel):
    """Single status transition entry for public transparency timelines."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    old_status: str | None
    new_status: str
    note: str | None
    created_at: datetime


class IssueCreateResponse(BaseModel):
    """Response returned immediately after a citizen submits a civic issue."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tracking_code: str
    title: str
    category: str
    status: str
    ai_status: str
    image_url: str | None
    latitude: float
    longitude: float
    created_at: datetime


class IssueSummary(BaseModel):
    """Issue representation used for the public map markers and issue feed."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tracking_code: str
    title: str
    description: str
    category: str
    severity: str
    status: str
    ai_status: str
    latitude: float
    longitude: float
    address_text: str | None
    image_url: str | None
    department_name: str | None = None
    created_at: datetime


class IssueListResponse(BaseModel):
    """Paginated list of public civic issues."""

    items: list[IssueSummary]
    total: int


class IssueDetailResponse(IssueSummary):
    """Full public issue details including status history timeline."""

    reporter_name: str | None
    duplicate_of_tracking_code: str | None = None
    updated_at: datetime
    status_history: list[IssueStatusHistoryOut] = []
