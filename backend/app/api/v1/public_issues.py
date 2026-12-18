import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.issue import IssueCreateResponse, IssueDetailResponse, IssueListResponse
from app.services.issue_service import (
    create_public_issue,
    get_issue_by_id,
    get_issue_by_tracking_code,
    list_public_issues,
    serialize_issue_detail,
)
from app.services.pipeline_service import run_issue_ai_pipeline
from app.services.storage_service import save_issue_photo
from app.services.duplicate_service import run_duplicate_detection

router = APIRouter(prefix="/issues", tags=["public-issues"])


@router.post(
    "",
    response_model=IssueCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_issue(
    background_tasks: BackgroundTasks,
    title: Annotated[str, Form(min_length=3, max_length=200)],
    description: Annotated[str, Form(min_length=5, max_length=3000)],
    category: Annotated[str, Form(min_length=2, max_length=80)],
    latitude: Annotated[float, Form(ge=-90.0, le=90.0)],
    longitude: Annotated[float, Form(ge=-180.0, le=180.0)],
    photo: UploadFile = File(...),
    address_text: Annotated[str | None, Form(max_length=255)] = None,
    reporter_name: Annotated[str | None, Form(max_length=120)] = None,
    reporter_contact: Annotated[str | None, Form(max_length=160)] = None,
    db: Session = Depends(get_db),
):
    """Submit a new civic issue with a photo, location, and description."""
    image_url = await save_issue_photo(photo)
    issue = create_public_issue(
        db,
        title=title,
        description=description,
        category=category,
        latitude=latitude,
        longitude=longitude,
        image_url=image_url,
        address_text=address_text,
        reporter_name=reporter_name,
        reporter_contact=reporter_contact,
        attachment_content_type=photo.content_type,
        attachment_original_name=photo.filename,
    )
    background_tasks.add_task(run_issue_ai_pipeline, issue.id)
    background_tasks.add_task(run_duplicate_detection, issue.id)
    return issue


@router.get("", response_model=IssueListResponse)
def get_public_issues(
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    category: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
    db: Session = Depends(get_db),
):
    """List publicly visible civic issues for the map and public feed."""
    items, total = list_public_issues(
        db,
        status_filter=status_filter,
        category_filter=category,
        limit=limit,
        offset=offset,
    )
    return IssueListResponse(items=items, total=total)


@router.get("/track/{tracking_code}", response_model=IssueDetailResponse)
def track_issue(tracking_code: str, db: Session = Depends(get_db)):
    """Look up a reported civic issue and its status timeline by tracking code."""
    issue = get_issue_by_tracking_code(db, tracking_code)
    if not issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No civic issue found with tracking code '{tracking_code.strip().upper()}'.",
        )
    return serialize_issue_detail(db, issue)


@router.get("/{issue_id}", response_model=IssueDetailResponse)
def get_issue_detail(issue_id: uuid.UUID, db: Session = Depends(get_db)):
    """Retrieve full public details for a single civic issue by UUID."""
    issue = get_issue_by_id(db, issue_id)
    if not issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Civic issue not found.",
        )
    return serialize_issue_detail(db, issue)
