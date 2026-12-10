import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    page_number: int
    text: str
    ocr_used: bool
    needs_review: bool
    identified: bool


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    kind: str
    status: str
    stage: str
    completed_pages: int
    total_pages: int
    attempt_count: int
    error_message: str | None
    lease_until: datetime | None


class PointRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    page_id: uuid.UUID
    category_id: uuid.UUID | None
    original_source_text: str
    approved_display_text: str | None
    scripture_references: list[str]
    review_status: str
    review_note: str | None
    extraction_metadata: dict[str, str]
    version: int


class PointCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    original_source_text: str = Field(min_length=1, max_length=10000)


class PointReview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=1)
    approved_display_text: str = Field(min_length=1, max_length=10000)
    category_id: uuid.UUID | None = None
    scripture_references: list[str] = Field(default_factory=list, max_length=20)
    review_note: str | None = Field(default=None, max_length=500)
    review_status: Literal["draft", "approved", "rejected"]


class PublishRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    published: bool
