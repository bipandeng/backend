"""学习统计 + 用户偏好模型。"""

from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4

from sqlmodel import Field, SQLModel
from sqlalchemy import UniqueConstraint

from app.core.datetime_utils import now_naive


class UserPreference(SQLModel, table=True):
    """用户偏好配置(每日目标等可编辑字段)。

    每用户 1 行;target_minutes 由用户通过 PATCH /me/preferences/daily-goal 修改。
    """

    __tablename__ = "user_preferences"

    user_id: UUID = Field(
        foreign_key="users.id",
        primary_key=True,
        ondelete="CASCADE",
    )
    target_minutes: int = Field(default=15, ge=5, le=120)
    updated_at: datetime = Field(default_factory=now_naive)


class UserLearnedWord(SQLModel, table=True):
    """用户生词本(学习过程中掌握的单词)。

    原 learned_words 表迁移:
    - 表名 learned_words → user_learned_words
    - learned_at → first_seen_at(字段重命名)
    - 新增 conversation_id(可空,旧数据允许 NULL)
    - 新增 UNIQUE(user_id, word) 约束
    """

    __tablename__ = "user_learned_words"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(
        foreign_key="users.id",
        index=True,
        ondelete="CASCADE",
    )
    conversation_id: Optional[UUID] = Field(
        default=None,
        foreign_key="conversations.id",
        ondelete="SET NULL",
    )
    word: str = Field(max_length=64)
    translation: Optional[str] = Field(default=None, max_length=200)
    mastery_level: int = Field(default=0, ge=0, le=100)
    first_seen_at: datetime = Field(default_factory=now_naive)

    __table_args__ = (
        UniqueConstraint("user_id", "word", name="uq_user_learned_word"),
    )
