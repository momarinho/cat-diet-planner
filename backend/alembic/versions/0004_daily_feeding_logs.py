"""Add feeding_logs table for Daily Log meal tracking.

Revision ID: 0004_daily_feeding_logs
Revises: 0003_assistant_conversation_id
Create Date: 2026-12-22
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_daily_feeding_logs"
down_revision: str | None = "0003_assistant_conversation_id"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "feeding_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "cat_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("cats.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "plan_revision_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("diet_plan_revisions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("log_date", sa.Date(), nullable=False),
        sa.Column("meal_number", sa.SmallInteger(), nullable=False),
        sa.Column("food_slug", sa.Text(), nullable=True),
        sa.Column("food_name", sa.Text(), nullable=False),
        sa.Column("kcal_per_100g", sa.Numeric(6, 2), nullable=True),
        sa.Column("served_grams", sa.Numeric(6, 2), nullable=False),
        sa.Column("leftover_grams", sa.Numeric(6, 2), nullable=False, server_default="0"),
        sa.Column("appetite_note", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("meal_number BETWEEN 1 AND 6", name="ck_feeding_logs_meal_number"),
        sa.CheckConstraint("served_grams > 0", name="ck_feeding_logs_served_positive"),
        sa.CheckConstraint(
            "leftover_grams >= 0 AND leftover_grams <= served_grams",
            name="ck_feeding_logs_leftover_range",
        ),
        sa.CheckConstraint(
            "appetite_note IS NULL OR appetite_note IN "
            "('enthusiastic', 'normal', 'reduced', 'refused')",
            name="ck_feeding_logs_appetite_note",
        ),
    )
    op.create_index(
        "idx_feeding_logs_cat_date",
        "feeding_logs",
        ["cat_id", "log_date", "meal_number"],
    )


def downgrade() -> None:
    op.drop_index("idx_feeding_logs_cat_date", table_name="feeding_logs")
    op.drop_table("feeding_logs")
