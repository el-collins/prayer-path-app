"""Programme exports: PDF/DOCX export jobs, content versioning, and archiving."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0008_programme_exports"
down_revision = "0007_ai_generation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("programmes") as batch:
        batch.add_column(
            sa.Column("content_version", sa.Integer(), nullable=False, server_default="1")
        )
        batch.add_column(sa.Column("archived_at", sa.DateTime(timezone=True)))

    op.create_table(
        "programme_exports",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("programme_id", sa.Uuid(), sa.ForeignKey("programmes.id"), nullable=False),
        sa.Column("requested_by", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("format", sa.String(10), nullable=False),
        sa.Column("scope", sa.String(20), nullable=False),
        sa.Column("selected_days", sa.JSON().with_variant(JSONB(), "postgresql")),
        sa.Column("content_version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="queued"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.String(500)),
        sa.Column("run_token", sa.Uuid()),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("r2_object_key", sa.String(500)),
        sa.Column("file_size", sa.Integer()),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
            onupdate=sa.func.now(),
        ),
        sa.CheckConstraint("format IN ('pdf', 'docx')", name="valid_export_format"),
        sa.CheckConstraint("scope IN ('full', 'selected_days')", name="valid_export_scope"),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'failed')",
            name="valid_export_status",
        ),
    )
    op.create_index("ix_programme_exports_programme_id", "programme_exports", ["programme_id"])


def downgrade() -> None:
    op.drop_index("ix_programme_exports_programme_id", table_name="programme_exports")
    op.drop_table("programme_exports")
    with op.batch_alter_table("programmes") as batch:
        batch.drop_column("archived_at")
        batch.drop_column("content_version")
