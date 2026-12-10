import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class UploadRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    guide_id: uuid.UUID
    title: str = Field(min_length=1, max_length=200)
    original_filename: str = Field(min_length=5, max_length=200)
    file_size: int = Field(gt=0, strict=True)

    @field_validator("original_filename")
    @classmethod
    def pdf_filename(cls, value: str) -> str:
        if not value.lower().endswith(".pdf") or any(
            ord(c) < 32 or ord(c) in {47, 92, 127} for c in value
        ):
            raise ValueError("Choose a PDF filename without path separators or control characters.")
        return value


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    guide_id: uuid.UUID
    title: str
    original_filename: str
    mime_type: str
    file_size: int
    processing_status: str
    uploaded_by: uuid.UUID
    created_at: datetime
    updated_at: datetime


class UploadTicket(BaseModel):
    document: DocumentRead
    upload_url: str
    expires_in: int = 600


class DownloadTicket(BaseModel):
    download_url: str
    expires_in: int = 60
