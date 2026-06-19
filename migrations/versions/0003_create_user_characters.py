"""create user_characters table

Revision ID: 0003
Revises: 0002
Create Date: 2026-06-19
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "user_characters",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "user_id",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("subtitle", sa.String(100), nullable=True),
        sa.Column("avatar_emoji", sa.String(16), nullable=False),
        sa.Column("avatar_color", sa.String(20), nullable=False),
        sa.Column("origin", sa.String(100), nullable=True),
        sa.Column("accent", sa.String(100), nullable=True),
        sa.Column("difficulty", sa.String(20), nullable=False),
        sa.Column("traits_json", sa.JSON(), nullable=False),
        sa.Column("topics_json", sa.JSON(), nullable=False),
        sa.Column("bio", sa.Text(), nullable=True),
        sa.Column("greeting", sa.String(500), nullable=False),
        sa.Column("system_prompt", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index(
        "idx_user_characters_user_created",
        "user_characters",
        ["user_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("idx_user_characters_user_created", table_name="user_characters")
    op.drop_table("user_characters")
