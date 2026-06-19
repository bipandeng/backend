"""add character_ids to conversations + backfill

Revision ID: 0004
Revises: 0003
Create Date: 2026-06-19
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "conversations",
        sa.Column(
            "character_ids",
            sa.JSON(),
            nullable=False,
            server_default="[]",
        ),
    )
    # 把旧对话的单值 character_id 包成数组
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        bind.execute(
            sa.text(
                "UPDATE conversations SET character_ids = json_array(character_id) "
                "WHERE character_id IS NOT NULL"
            )
        )
    elif bind.dialect.name == "postgresql":
        bind.execute(
            sa.text(
                "UPDATE conversations SET character_ids = jsonb_build_array(character_id::text) "
                "WHERE character_id IS NOT NULL"
            )
        )


def downgrade() -> None:
    op.drop_column("conversations", "character_ids")
