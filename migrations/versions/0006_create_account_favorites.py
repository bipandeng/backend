"""create account favorites and downloads tables

Revision ID: 0006
Revises: 0005
Create Date: 2026-06-19
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # user_favorites_characters
    op.create_table(
        "user_favorites_characters",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("character_id", sa.Uuid(), nullable=False),
        sa.Column("favorited_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "character_id"),
    )
    op.create_index(
        "idx_fav_char_user",
        "user_favorites_characters",
        ["user_id", "favorited_at"],
    )

    # user_favorites_scenes
    op.create_table(
        "user_favorites_scenes",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("scene_id", sa.Uuid(), nullable=False),
        sa.Column("favorited_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "scene_id"),
    )
    op.create_index(
        "idx_fav_scene_user",
        "user_favorites_scenes",
        ["user_id", "favorited_at"],
    )

    # user_scene_downloads
    op.create_table(
        "user_scene_downloads",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("scene_id", sa.Uuid(), nullable=False),
        sa.Column("downloaded_at", sa.DateTime(), nullable=False),
        sa.Column("size_kb", sa.Integer(), nullable=False, server_default="0"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "scene_id"),
    )
    op.create_index(
        "idx_downloads_user",
        "user_scene_downloads",
        ["user_id", "downloaded_at"],
    )


def downgrade() -> None:
    op.drop_index("idx_downloads_user", table_name="user_scene_downloads")
    op.drop_table("user_scene_downloads")
    op.drop_index("idx_fav_scene_user", table_name="user_favorites_scenes")
    op.drop_table("user_favorites_scenes")
    op.drop_index("idx_fav_char_user", table_name="user_favorites_characters")
    op.drop_table("user_favorites_characters")
