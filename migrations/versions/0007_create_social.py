"""create social tables (friend_requests, friendships)

Revision ID: 0007
Revises: 0006
Create Date: 2026-06-19
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "0007"
down_revision: Union[str, None] = "0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # friend_requests
    op.create_table(
        "friend_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("from_user_id", sa.Uuid(), nullable=False),
        sa.Column("to_user_id", sa.Uuid(), nullable=False),
        sa.Column("message", sa.String(length=200), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["from_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["to_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_friend_req_from", "friend_requests", ["from_user_id", "status"])
    op.create_index(
        "idx_friend_req_to",
        "friend_requests",
        ["to_user_id", "status", "created_at"],
    )
    # 部分唯一索引：同一对 from→to 只能有一个 pending 请求
    op.create_index(
        "idx_friend_req_pending_unique",
        "friend_requests",
        ["from_user_id", "to_user_id"],
        unique=True,
        sqlite_where=sa.text("status = 'pending'"),
        postgresql_where=sa.text("status = 'pending'"),
    )

    # friendships
    op.create_table(
        "friendships",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("friend_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["friend_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "friend_id"),
        sa.CheckConstraint("user_id != friend_id"),
    )
    op.create_index(
        "idx_friendships_user_created",
        "friendships",
        ["user_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("idx_friendships_user_created", table_name="friendships")
    op.drop_table("friendships")
    op.drop_index("idx_friend_req_pending_unique", table_name="friend_requests")
    op.drop_index("idx_friend_req_to", table_name="friend_requests")
    op.drop_index("idx_friend_req_from", table_name="friend_requests")
    op.drop_table("friend_requests")
