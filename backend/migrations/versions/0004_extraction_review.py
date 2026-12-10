"""Page extraction, durable jobs and reviewed prayer points."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0004_extraction_review"
down_revision = "0003_source_documents"
branch_labels = None
depends_on = None


def timestamps():
    return [
        sa.Column(name, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())
        for name in ("created_at", "updated_at")
    ]


def upgrade() -> None:
    op.create_table(
        "source_document_pages",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("document_id", sa.Uuid(), sa.ForeignKey("source_documents.id"), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("ocr_used", sa.Boolean(), nullable=False),
        sa.Column("needs_review", sa.Boolean(), nullable=False),
        sa.Column("identified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.UniqueConstraint("document_id", "page_number", name="unique_document_page"),
    )
    op.create_index(
        "ix_source_document_pages_document_id", "source_document_pages", ["document_id"]
    )
    op.create_table(
        "extraction_jobs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("document_id", sa.Uuid(), sa.ForeignKey("source_documents.id"), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("stage", sa.String(40), nullable=False),
        sa.Column("completed_pages", sa.Integer(), nullable=False),
        sa.Column("total_pages", sa.Integer(), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("error_message", sa.String(500)),
        sa.Column("run_token", sa.Uuid()),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("requested_by", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        *timestamps(),
        sa.UniqueConstraint("document_id", "kind", name="unique_document_job"),
        sa.CheckConstraint("kind IN ('extract', 'identify')", name="valid_extraction_kind"),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'failed')",
            name="valid_extraction_job_status",
        ),
    )
    op.create_table(
        "source_prayer_points",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("page_id", sa.Uuid(), sa.ForeignKey("source_document_pages.id"), nullable=False),
        sa.Column("category_id", sa.Uuid(), sa.ForeignKey("prayer_categories.id")),
        sa.Column("original_source_text", sa.Text(), nullable=False),
        sa.Column("source_hash", sa.String(64), nullable=False),
        sa.Column("approved_display_text", sa.Text()),
        sa.Column(
            "scripture_references", sa.JSON().with_variant(JSONB(), "postgresql"), nullable=False
        ),
        sa.Column("review_status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("review_note", sa.String(500)),
        sa.Column(
            "extraction_metadata", sa.JSON().with_variant(JSONB(), "postgresql"), nullable=False
        ),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("reviewed_by", sa.Uuid(), sa.ForeignKey("users.id")),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        *timestamps(),
        sa.UniqueConstraint("page_id", "source_hash", name="unique_page_prayer"),
        sa.CheckConstraint(
            "review_status IN ('draft', 'approved', 'rejected')", name="valid_prayer_review"
        ),
    )
    op.create_index("ix_source_prayer_points_page_id", "source_prayer_points", ["page_id"])


def downgrade() -> None:
    op.drop_table("source_prayer_points")
    op.drop_table("extraction_jobs")
    op.drop_table("source_document_pages")
