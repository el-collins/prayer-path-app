import uuid
from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    false,
    func,
    true,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Timestamps:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class User(Timestamps, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('user', 'admin', 'superadmin')", name="valid_user_role"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    firebase_uid: Mapped[str] = mapped_column(String(128), unique=True)
    email: Mapped[str | None] = mapped_column(String(320))
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    display_name: Mapped[str] = mapped_column(String(100), default="", server_default="")
    role: Mapped[str] = mapped_column(String(20), default="user", server_default="user")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())


class PrayerCategory(Timestamps, Base):
    __tablename__ = "prayer_categories"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100))
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str | None] = mapped_column(String(500))
    sort_order: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())


class AdminAuditLog(Base):
    __tablename__ = "admin_audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    action: Mapped[str] = mapped_column(String(100))
    target_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    before_data: Mapped[dict[str, str]] = mapped_column(JSON().with_variant(JSONB, "postgresql"))
    after_data: Mapped[dict[str, str]] = mapped_column(JSON().with_variant(JSONB, "postgresql"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PrayerGuide(Timestamps, Base):
    __tablename__ = "prayer_guides"
    __table_args__ = (
        CheckConstraint("status IN ('draft', 'published', 'archived')", name="valid_guide_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(String(2000))
    category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("prayer_categories.id"))
    publisher: Mapped[str | None] = mapped_column(String(200))
    publication_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="draft", server_default="draft")
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class SourceDocument(Timestamps, Base):
    __tablename__ = "source_documents"
    __table_args__ = (
        CheckConstraint(
            "processing_status IN ('pending_upload', 'uploaded')", name="valid_document_status"
        ),
        CheckConstraint("file_size > 0", name="positive_document_size"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    guide_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("prayer_guides.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    original_filename: Mapped[str] = mapped_column(String(200))
    mime_type: Mapped[str] = mapped_column(String(100), default="application/pdf")
    file_size: Mapped[int] = mapped_column(Integer)
    r2_object_key: Mapped[str] = mapped_column(String(300), unique=True)
    processing_status: Mapped[str] = mapped_column(
        String(30), default="pending_upload", server_default="pending_upload"
    )
    uploaded_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class DocumentPage(Base):
    __tablename__ = "source_document_pages"
    __table_args__ = (UniqueConstraint("document_id", "page_number", name="unique_document_page"),)
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("source_documents.id"), index=True)
    page_number: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    ocr_used: Mapped[bool] = mapped_column(Boolean)
    needs_review: Mapped[bool] = mapped_column(Boolean)
    identified: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())


class ExtractionJob(Timestamps, Base):
    __tablename__ = "extraction_jobs"
    __table_args__ = (
        UniqueConstraint("document_id", "kind", name="unique_document_job"),
        CheckConstraint("kind IN ('extract', 'identify')", name="valid_extraction_kind"),
        CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'failed')",
            name="valid_extraction_job_status",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("source_documents.id"))
    kind: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="queued")
    stage: Mapped[str] = mapped_column(String(40), default="queued")
    completed_pages: Mapped[int] = mapped_column(Integer, default=0)
    total_pages: Mapped[int] = mapped_column(Integer, default=0)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(String(500))
    run_token: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    requested_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))


class SourcePrayerPoint(Timestamps, Base):
    __tablename__ = "source_prayer_points"
    __table_args__ = (
        UniqueConstraint("page_id", "source_hash", name="unique_page_prayer"),
        CheckConstraint(
            "review_status IN ('draft', 'approved', 'rejected')", name="valid_prayer_review"
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    page_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("source_document_pages.id"), index=True)
    category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("prayer_categories.id"))
    original_source_text: Mapped[str] = mapped_column(Text)
    source_hash: Mapped[str] = mapped_column(String(64))
    approved_display_text: Mapped[str | None] = mapped_column(Text)
    scripture_references: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql")
    )
    review_status: Mapped[str] = mapped_column(String(20), default="draft", server_default="draft")
    review_note: Mapped[str | None] = mapped_column(String(500))
    extraction_metadata: Mapped[dict[str, str]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql")
    )
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Programme(Timestamps, Base):
    __tablename__ = "programmes"
    __table_args__ = (
        UniqueConstraint("user_id", "request_id", name="unique_programme_request"),
        CheckConstraint("total_days > 0 AND prayers_per_day > 0", name="positive_programme_size"),
        CheckConstraint(
            "distribution_strategy IN ('random', 'balanced')", name="valid_distribution"
        ),
        CheckConstraint("batch_size > 0", name="positive_batch_size"),
        CheckConstraint(
            "generation_mode IN ('original', 'ai_assisted', 'hybrid')", name="valid_generation_mode"
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    request_id: Mapped[str] = mapped_column(String(100))
    request_hash: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(150))
    total_days: Mapped[int] = mapped_column(Integer)
    prayers_per_day: Mapped[int] = mapped_column(Integer)
    generation_mode: Mapped[str] = mapped_column(
        String(20), default="original", server_default="original"
    )
    topic: Mapped[str | None] = mapped_column(String(200))
    distribution_strategy: Mapped[str] = mapped_column(String(20))
    plan_seed: Mapped[str] = mapped_column(String(64))
    plan_version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    batch_size: Mapped[int] = mapped_column(Integer, default=5, server_default="5")
    guide_snapshots: Mapped[list[dict[str, str]]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql")
    )
    content_version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ProgrammeDay(Timestamps, Base):
    __tablename__ = "programme_days"
    __table_args__ = (
        UniqueConstraint("programme_id", "day_number", name="unique_programme_day"),
        CheckConstraint(
            "generation_status IN ('pending', 'queued', 'generating', 'ready', 'failed')",
            name="valid_day_status",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    programme_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("programmes.id"), index=True)
    day_number: Mapped[int] = mapped_column(Integer)
    generation_status: Mapped[str] = mapped_column(
        String(20), default="pending", server_default="pending"
    )
    error_message: Mapped[str | None] = mapped_column(String(500))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ProgrammeBatch(Timestamps, Base):
    __tablename__ = "programme_batches"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'failed')", name="valid_batch_status"
        ),
        CheckConstraint("start_day > 0 AND end_day >= start_day", name="valid_batch_range"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    programme_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("programmes.id"), index=True)
    start_day: Mapped[int] = mapped_column(Integer)
    end_day: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="queued", server_default="queued")
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    error_message: Mapped[str | None] = mapped_column(String(500))
    run_token: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    requested_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    ai_usage: Mapped[dict[str, int] | None] = mapped_column(
        JSON().with_variant(JSONB, "postgresql")
    )


class ProgrammePlanPrayer(Base):
    """The immutable allocation decided at planning time; batches materialize it into
    ProgrammePrayer. A source edit after planning never reaches this table."""

    __tablename__ = "programme_plan_prayers"
    __table_args__ = (
        UniqueConstraint("day_id", "position", name="unique_plan_day_position"),
        UniqueConstraint("programme_id", "source_point_id", name="unique_plan_programme_source"),
        # The plan is always a real, approved context pool; generation (Phase 6)
        # decides per-slot whether materialize_day copies it or uses it as AI context.
        CheckConstraint("content_type = 'original'", name="plan_always_original"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    programme_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("programmes.id"), index=True)
    day_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("programme_days.id"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    source_point_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("source_prayer_points.id"))
    source_version: Mapped[int] = mapped_column(Integer)
    text_snapshot: Mapped[str] = mapped_column(Text)
    original_source_text: Mapped[str] = mapped_column(Text)
    source_guide_title: Mapped[str] = mapped_column(String(200))
    source_document_title: Mapped[str] = mapped_column(String(200))
    source_document_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    source_page: Mapped[int] = mapped_column(Integer)
    category_name: Mapped[str | None] = mapped_column(String(100))
    scripture_references: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql")
    )
    content_type: Mapped[str] = mapped_column(
        String(20), default="original", server_default="original"
    )


class ProgrammePrayer(Base):
    __tablename__ = "programme_prayers"
    __table_args__ = (
        UniqueConstraint("day_id", "position", name="unique_day_prayer_position"),
        UniqueConstraint("programme_id", "source_point_id", name="unique_programme_source"),
        CheckConstraint(
            "content_type IN ('original', 'ai_generated')", name="valid_prayer_content_type"
        ),
        # Original rows keep their literal source; AI-generated rows instead carry
        # the context point they were generated from, never both or neither.
        CheckConstraint(
            "(content_type = 'original' AND source_point_id IS NOT NULL "
            "AND context_source_point_id IS NULL) "
            "OR (content_type = 'ai_generated' AND source_point_id IS NULL "
            "AND context_source_point_id IS NOT NULL)",
            name="valid_prayer_provenance",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    programme_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("programmes.id"), index=True)
    day_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("programme_days.id"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    source_point_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("source_prayer_points.id")
    )
    source_version: Mapped[int | None] = mapped_column(Integer)
    text_snapshot: Mapped[str] = mapped_column(Text)
    original_source_text: Mapped[str] = mapped_column(Text)
    source_guide_title: Mapped[str] = mapped_column(String(200))
    source_document_title: Mapped[str] = mapped_column(String(200))
    source_document_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    source_page: Mapped[int] = mapped_column(Integer)
    category_name: Mapped[str | None] = mapped_column(String(100))
    scripture_references: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql")
    )
    content_type: Mapped[str] = mapped_column(
        String(20), default="original", server_default="original"
    )
    context_source_point_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("source_prayer_points.id")
    )
    ai_provider: Mapped[str | None] = mapped_column(String(50))
    ai_model: Mapped[str | None] = mapped_column(String(100))
    prompt_version: Mapped[str | None] = mapped_column(String(50))


class ProgrammeExport(Timestamps, Base):
    __tablename__ = "programme_exports"
    __table_args__ = (
        CheckConstraint("format IN ('pdf', 'docx')", name="valid_export_format"),
        CheckConstraint("scope IN ('full', 'selected_days')", name="valid_export_scope"),
        CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'failed')",
            name="valid_export_status",
        ),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    programme_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("programmes.id"), index=True)
    requested_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    format: Mapped[str] = mapped_column(String(10))
    scope: Mapped[str] = mapped_column(String(20))
    selected_days: Mapped[list[int] | None] = mapped_column(
        JSON().with_variant(JSONB, "postgresql")
    )
    content_version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="queued", server_default="queued")
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    error_message: Mapped[str | None] = mapped_column(String(500))
    run_token: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    r2_object_key: Mapped[str | None] = mapped_column(String(500))
    file_size: Mapped[int | None] = mapped_column(Integer)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
