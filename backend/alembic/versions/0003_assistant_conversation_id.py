"""Add nullable conversation_id column and index to assistant_runs.

Revision ID: 0003_assistant_conversation_id
Revises: 0002_add_cat_avatar_key
Create Date: 2026-12-22
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_assistant_conversation_id"
down_revision: str | None = "0002_add_cat_avatar_key"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "assistant_runs",
        sa.Column("conversation_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_index(
        "idx_assistant_runs_conv_created",
        "assistant_runs",
        ["conversation_id", sa.text("created_at DESC")],
    )


def downgrade() -> None:
    op.drop_index("idx_assistant_runs_conv_created", table_name="assistant_runs")
    op.drop_column("assistant_runs", "conversation_id")
