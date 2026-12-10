"""AI-assisted/hybrid prayer generation: topic, provenance and usage tracking."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0007_ai_generation"
down_revision = "0006_programme_batches"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("programmes") as batch:
        batch.add_column(sa.Column("topic", sa.String(200)))
        batch.create_check_constraint(
            "valid_generation_mode", "generation_mode IN ('original', 'ai_assisted', 'hybrid')"
        )

    with op.batch_alter_table("programme_batches") as batch:
        batch.add_column(
            sa.Column("ai_usage", sa.JSON().with_variant(JSONB(), "postgresql"))
        )

    with op.batch_alter_table("programme_plan_prayers") as batch:
        batch.create_check_constraint("plan_always_original", "content_type = 'original'")

    with op.batch_alter_table("programme_prayers") as batch:
        batch.alter_column("source_point_id", existing_type=sa.Uuid(), nullable=True)
        batch.alter_column("source_version", existing_type=sa.Integer(), nullable=True)
        batch.add_column(sa.Column("context_source_point_id", sa.Uuid()))
        batch.create_foreign_key(
            "fk_programme_prayers_context_source_point_id",
            "source_prayer_points",
            ["context_source_point_id"],
            ["id"],
        )
        batch.add_column(sa.Column("ai_provider", sa.String(50)))
        batch.add_column(sa.Column("ai_model", sa.String(100)))
        batch.add_column(sa.Column("prompt_version", sa.String(50)))
        batch.create_check_constraint(
            "valid_prayer_content_type", "content_type IN ('original', 'ai_generated')"
        )
        batch.create_check_constraint(
            "valid_prayer_provenance",
            "(content_type = 'original' AND source_point_id IS NOT NULL "
            "AND context_source_point_id IS NULL) "
            "OR (content_type = 'ai_generated' AND source_point_id IS NULL "
            "AND context_source_point_id IS NOT NULL)",
        )


def downgrade() -> None:
    with op.batch_alter_table("programme_prayers") as batch:
        batch.drop_constraint("valid_prayer_provenance", type_="check")
        batch.drop_constraint("valid_prayer_content_type", type_="check")
        batch.drop_column("prompt_version")
        batch.drop_column("ai_model")
        batch.drop_column("ai_provider")
        batch.drop_constraint(
            "fk_programme_prayers_context_source_point_id", type_="foreignkey"
        )
        batch.drop_column("context_source_point_id")
        batch.alter_column("source_version", existing_type=sa.Integer(), nullable=False)
        batch.alter_column("source_point_id", existing_type=sa.Uuid(), nullable=False)

    with op.batch_alter_table("programme_plan_prayers") as batch:
        batch.drop_constraint("plan_always_original", type_="check")

    with op.batch_alter_table("programme_batches") as batch:
        batch.drop_column("ai_usage")

    with op.batch_alter_table("programmes") as batch:
        batch.drop_constraint("valid_generation_mode", type_="check")
        batch.drop_column("topic")
