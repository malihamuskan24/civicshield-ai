from typing import Literal

from pydantic import BaseModel, Field


ALLOWED_CATEGORIES = (
    "pothole",
    "garbage",
    "water_leakage",
    "streetlight",
    "drainage",
    "traffic",
    "encroachment",
    "other",
)


class AIReportedLocation(BaseModel):
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)


class CivicAIOutput(BaseModel):
    category: Literal[
        "pothole",
        "garbage",
        "water_leakage",
        "streetlight",
        "drainage",
        "traffic",
        "encroachment",
        "other",
    ]
    subcategory: str = Field(min_length=1, max_length=120)
    severity: Literal["low", "medium", "high", "critical"]
    department: str = Field(min_length=1, max_length=120)
    summary: str = Field(min_length=1, max_length=1000)
    description: str = Field(min_length=1, max_length=2000)
    urgency: Literal["low", "normal", "urgent", "emergency"]
    location: AIReportedLocation | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    requires_human_review: bool
    suggested_action: str = Field(min_length=1, max_length=1000)
    status: Literal["pending", "in_review"] = "pending"
