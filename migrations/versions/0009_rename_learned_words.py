"""rename learned_words → user_learned_words + add conversation_id + UNIQUE

Revision ID: 0009
Revises: 0008
Create Date: 2026-06-19
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "0009"
down_revision: Union[str, None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. 重命名表
    op.rename_table("learned_words", "user_learned_words")

    # 2. 添加 conversation_id 列(可空,旧数据允许 NULL)
    with op.batch_alter_table("user_learned_words") as batch_op:
        batch_op.add_column(
            sa.Column("conversation_id", sa.String(36), nullable=True)
        )
        batch_op.create_foreign_key(
            "fk_user_learned_words_conversation",
            "conversations",
            ["conversation_id"],
            ["id"],
            ondelete="SET NULL",
        )

    # 3. 重命名 learned_at → first_seen_at(SQLite 用 batch)
    with op.batch_alter_table("user_learned_words") as batch_op:
        batch_op.alter_column("learned_at", new_column_name="first_seen_at")

    # 4. 添加 UNIQUE(user_id, word) 约束
    op.create_unique_constraint(
        "uq_user_learned_word",
        "user_learned_words",
        ["user_id", "word"],
    )

    # 5. 添加索引(user_id, first_seen_at DESC)
    op.create_index(
        "idx_user_learned_words_user_time",
        "user_learned_words",
        ["user_id", sa.text("first_seen_at DESC")],
    )


def downgrade() -> None:
    op.drop_index("idx_user_learned_words_user_time", table_name="user_learned_words")
    op.drop_constraint("uq_user_learned_word", "user_learned_words", type_="unique")
    with op.batch_alter_table("user_learned_words") as batch_op:
        batch_op.alter_column("first_seen_at", new_column_name="learned_at")
        batch_op.drop_constraint("fk_user_learned_words_conversation", type_="foreignkey")
        batch_op.drop_column("conversation_id")
    op.rename_table("user_learned_words", "learned_words")
