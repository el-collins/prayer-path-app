import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class CategoryWrite(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=100)
    slug: str = Field(min_length=1, max_length=100, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    description: str | None = Field(default=None, max_length=500)
    sort_order: int = Field(default=0, ge=0, le=10000)
    is_active: bool = True


class CategoryAdminRead(CategoryWrite):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


class GuideWrite(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    category_id: uuid.UUID | None = None
    publisher: str | None = Field(default=None, max_length=200)
    publication_date: date | None = None
    # Publishing is reserved until content review is implemented.
    status: Literal["draft", "archived"] = "draft"


class GuideRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    title: str
    description: str | None
    category_id: uuid.UUID | None
    publisher: str | None
    publication_date: date | None
    status: str
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime
    # Defaulted: audit-log snapshots validate against this schema too, and
    # don't carry point counts (irrelevant to a guide metadata diff).
    approved_point_count: int = 0
    total_point_count: int = 0
