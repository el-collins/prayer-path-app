"""Prayer guide metadata."""

import sqlalchemy as sa
from alembic import op

revision = "0002_prayer_guides"
down_revision = "0001_accounts_categories"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "prayer_guides",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.String(2000)),
        sa.Column("category_id", sa.Uuid(), sa.ForeignKey("prayer_categories.id")),
        sa.Column("publisher", sa.String(200)),
        sa.Column("publication_date", sa.Date()),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("created_by", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'published', 'archived')", name="valid_guide_status"
        ),
    )


def downgrade() -> None:
    op.drop_table("prayer_guides")
