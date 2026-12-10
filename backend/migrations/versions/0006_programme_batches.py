"""Durable programme batches, immutable plan snapshots and day failure state."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0006_programme_batches"
down_revision = "0005_original_programmes"
branch_labels = None
depends_on = None


def timestamps():
    return [
        sa.Column(name, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())
        for name in ("created_at", "updated_at")
    ]


def upgrade() -> None:
    with op.batch_alter_table("programmes") as batch:
        batch.add_column(
            sa.Column("batch_size", sa.Integer(), nullable=False, server_default="5")
        )
        batch.create_check_constraint("positive_batch_size", "batch_size > 0")

    with op.batch_alter_table("programme_days") as batch:
        batch.add_column(sa.Column("error_message", sa.String(500)))
        batch.alter_column("generation_status", server_default="pending")
        batch.create_check_constraint(
            "valid_day_status",
            "generation_status IN ('pending', 'queued', 'generating', 'ready', 'failed')",
        )

    op.create_table(
        "programme_batches",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("programme_id", sa.Uuid(), sa.ForeignKey("programmes.id"), nullable=False),
        sa.Column("start_day", sa.Integer(), nullable=False),
        sa.Column("end_day", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="queued"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.String(500)),
        sa.Column("run_token", sa.Uuid()),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("requested_by", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        *timestamps(),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'failed')", name="valid_batch_status"
        ),
        sa.CheckConstraint("start_day > 0 AND end_day >= start_day", name="valid_batch_range"),
    )
    op.create_index("ix_programme_batches_programme_id", "programme_batches", ["programme_id"])

    op.create_table(
        "programme_plan_prayers",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("programme_id", sa.Uuid(), sa.ForeignKey("programmes.id"), nullable=False),
        sa.Column("day_id", sa.Uuid(), sa.ForeignKey("programme_days.id"), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column(
            "source_point_id", sa.Uuid(), sa.ForeignKey("source_prayer_points.id"), nullable=False
        ),
        sa.Column("source_version", sa.Integer(), nullable=False),
        sa.Column("text_snapshot", sa.Text(), nullable=False),
        sa.Column("original_source_text", sa.Text(), nullable=False),
        sa.Column("source_guide_title", sa.String(200), nullable=False),
        sa.Column("source_document_title", sa.String(200), nullable=False),
        sa.Column("source_document_id", sa.Uuid(), nullable=False),
        sa.Column("source_page", sa.Integer(), nullable=False),
        sa.Column("category_name", sa.String(100)),
        sa.Column(
            "scripture_references", sa.JSON().with_variant(JSONB(), "postgresql"), nullable=False
        ),
        sa.Column("content_type", sa.String(20), nullable=False, server_default="original"),
        sa.UniqueConstraint("day_id", "position", name="unique_plan_day_position"),
        sa.UniqueConstraint("programme_id", "source_point_id", name="unique_plan_programme_source"),
    )
    op.create_index(
        "ix_programme_plan_prayers_programme_id", "programme_plan_prayers", ["programme_id"]
    )
    op.create_index("ix_programme_plan_prayers_day_id", "programme_plan_prayers", ["day_id"])

    # Existing programmes materialized every day synchronously; their already-ready
    # content becomes its own plan so later retry/regeneration logic has one to read.
    op.execute(
        "INSERT INTO programme_plan_prayers "
        "(id, programme_id, day_id, position, source_point_id, source_version, "
        "text_snapshot, original_source_text, source_guide_title, source_document_title, "
        "source_document_id, source_page, category_name, scripture_references, content_type) "
        "SELECT id, programme_id, day_id, position, source_point_id, source_version, "
        "text_snapshot, original_source_text, source_guide_title, source_document_title, "
        "source_document_id, source_page, category_name, scripture_references, content_type "
        "FROM programme_prayers"
    )


def downgrade() -> None:
    op.drop_index("ix_programme_plan_prayers_day_id", table_name="programme_plan_prayers")
    op.drop_index("ix_programme_plan_prayers_programme_id", table_name="programme_plan_prayers")
    op.drop_table("programme_plan_prayers")
    op.drop_index("ix_programme_batches_programme_id", table_name="programme_batches")
    op.drop_table("programme_batches")

    with op.batch_alter_table("programme_days") as batch:
        batch.drop_constraint("valid_day_status", type_="check")
        batch.alter_column("generation_status", server_default="ready")
        batch.drop_column("error_message")

    with op.batch_alter_table("programmes") as batch:
        batch.drop_constraint("positive_batch_size", type_="check")
        batch.drop_column("batch_size")
