import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ProgrammeCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: str = Field(min_length=16, max_length=100, pattern=r"^[a-zA-Z0-9_-]+$")
    name: str = Field(min_length=1, max_length=150)
    total_days: int = Field(ge=1, le=30, strict=True)
    prayers_per_day: int = Field(ge=1, le=10, strict=True)
    guide_ids: list[uuid.UUID] = Field(min_length=1, max_length=20)
    distribution_strategy: Literal["random", "balanced"] = "balanced"
    generation_mode: Literal["original", "ai_assisted", "hybrid"] = "original"
    topic: str | None = Field(default=None, max_length=200)

    @field_validator("guide_ids")
    @classmethod
    def distinct_guides(cls, values: list[uuid.UUID]) -> list[uuid.UUID]:
        if len(set(values)) != len(values):
            raise ValueError("Select each guide once.")
        return sorted(values)

    @model_validator(mode="after")
    def topic_requires_ai(self) -> "ProgrammeCreate":
        if self.topic is not None and self.generation_mode == "original":
            raise ValueError("A topic only applies to AI-assisted or hybrid generation.")
        return self


class ProgrammeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    total_days: int
    prayers_per_day: int
    generation_mode: str
    topic: str | None
    distribution_strategy: str
    plan_version: int
    batch_size: int
    guide_snapshots: list[dict[str, str]]
    content_version: int
    archived_at: datetime | None
    created_at: datetime


class DayRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    day_number: int
    generation_status: str
    error_message: str | None
    completed_at: datetime | None


class BatchRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    start_day: int
    end_day: int
    status: str
    attempt_count: int
    error_message: str | None
    ai_usage: dict[str, int] | None
    created_at: datetime
    updated_at: datetime


class ProgrammeOverview(BaseModel):
    programme: ProgrammeRead
    days: list[DayRead]
    completed_days: int
    pending_days: int
    queued_days: int
    generating_days: int
    ready_days: int
    failed_days: int
    active_batch: BatchRead | None
    can_queue_next: bool


class PrayerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    position: int
    source_point_id: uuid.UUID | None
    source_version: int | None
    text_snapshot: str
    original_source_text: str
    source_guide_title: str
    source_document_title: str
    source_document_id: uuid.UUID
    source_page: int
    category_name: str | None
    scripture_references: list[str]
    content_type: str
    context_source_point_id: uuid.UUID | None
    ai_provider: str | None
    ai_model: str | None
    prompt_version: str | None


class DayDetail(BaseModel):
    day: DayRead
    prayers: list[PrayerRead]


class CompletionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    completed: bool


class ArchiveUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    archived: bool


class ExportCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    format: Literal["pdf", "docx"]
    scope: Literal["full", "selected_days"] = "full"
    selected_days: list[int] | None = Field(default=None, max_length=30)

    @model_validator(mode="after")
    def scope_matches_selected_days(self) -> "ExportCreate":
        if self.scope == "selected_days" and not self.selected_days:
            raise ValueError("Select at least one day to export.")
        if self.scope == "full" and self.selected_days:
            raise ValueError("Selected days only apply to a selected-days export.")
        return self


class ExportRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    format: str
    scope: str
    selected_days: list[int] | None
    content_version: int
    status: str
    error_message: str | None
    file_size: int | None
    created_at: datetime


class ExportDownload(BaseModel):
    export: ExportRead
    download_url: str | None
    note: str | None
