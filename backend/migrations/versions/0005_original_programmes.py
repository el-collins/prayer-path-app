"""Stable original-source programmes and completion tracking."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0005_original_programmes"
down_revision = "0004_extraction_review"
branch_labels = None
depends_on = None


def timestamps():
    return [
        sa.Column(name, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())
        for name in ("created_at", "updated_at")
    ]


def upgrade() -> None:
    op.create_table(
        "programmes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("request_id", sa.String(100), nullable=False),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("total_days", sa.Integer(), nullable=False),
        sa.Column("prayers_per_day", sa.Integer(), nullable=False),
        sa.Column("generation_mode", sa.String(20), nullable=False, server_default="original"),
        sa.Column("distribution_strategy", sa.String(20), nullable=False),
        sa.Column("plan_seed", sa.String(64), nullable=False),
        sa.Column("plan_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("guide_snapshots", sa.JSON().with_variant(JSONB(), "postgresql"), nullable=False),
        *timestamps(),
        sa.UniqueConstraint("user_id", "request_id", name="unique_programme_request"),
        sa.CheckConstraint(
            "total_days > 0 AND prayers_per_day > 0", name="positive_programme_size"
        ),
        sa.CheckConstraint(
            "distribution_strategy IN ('random', 'balanced')", name="valid_distribution"
        ),
    )
    op.create_index("ix_programmes_user_id", "programmes", ["user_id"])
    op.create_table(
        "programme_days",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("programme_id", sa.Uuid(), sa.ForeignKey("programmes.id"), nullable=False),
        sa.Column("day_number", sa.Integer(), nullable=False),
        sa.Column("generation_status", sa.String(20), nullable=False, server_default="ready"),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        *timestamps(),
        sa.UniqueConstraint("programme_id", "day_number", name="unique_programme_day"),
    )
    op.create_index("ix_programme_days_programme_id", "programme_days", ["programme_id"])
    op.create_table(
        "programme_prayers",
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
        sa.UniqueConstraint("day_id", "position", name="unique_day_prayer_position"),
        sa.UniqueConstraint("programme_id", "source_point_id", name="unique_programme_source"),
    )
    op.create_index("ix_programme_prayers_programme_id", "programme_prayers", ["programme_id"])
    op.create_index("ix_programme_prayers_day_id", "programme_prayers", ["day_id"])


def downgrade() -> None:
    op.drop_table("programme_prayers")
    op.drop_table("programme_days")
    op.drop_table("programmes")
