"""Private source document upload records."""

import sqlalchemy as sa
from alembic import op

revision = "0003_source_documents"
down_revision = "0002_prayer_guides"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "source_documents",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("guide_id", sa.Uuid(), sa.ForeignKey("prayer_guides.id"), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("original_filename", sa.String(200), nullable=False),
        sa.Column("mime_type", sa.String(100), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("r2_object_key", sa.String(300), nullable=False, unique=True),
        sa.Column(
            "processing_status", sa.String(30), nullable=False, server_default="pending_upload"
        ),
        sa.Column("uploaded_by", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.CheckConstraint(
            "processing_status IN ('pending_upload', 'uploaded')", name="valid_document_status"
        ),
        sa.CheckConstraint("file_size > 0", name="positive_document_size"),
    )
    op.create_index("ix_source_documents_guide_id", "source_documents", ["guide_id"])


def downgrade() -> None:
    op.drop_table("source_documents")
