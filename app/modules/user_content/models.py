"""用户内容 ORM 模型。"""

from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import Index
from sqlalchemy.types import JSON
from sqlmodel import Field, SQLModel

from app.core.datetime_utils import now_naive


class UserScene(SQLModel, table=True):
    """用户自创场景表。"""

    __tablename__ = "user_scenes"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="users.id", nullable=False, ondelete="CASCADE")
    title: str = Field(max_length=60, nullable=False)
    summary: str = Field(max_length=500, nullable=False)
    objectives_json: list[str] = Field(sa_type=JSON, default_factory=list, nullable=False)
    created_at: datetime = Field(default_factory=now_naive, nullable=False)
    updated_at: datetime = Field(default_factory=now_naive, nullable=False)

    __table_args__ = (
        Index("idx_user_scenes_user_created", "user_id", "created_at"),
    )


class UserCharacter(SQLModel, table=True):
    """用户自创角色表。"""

    __tablename__ = "user_characters"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="users.id", nullable=False, ondelete="CASCADE")
    name: str = Field(max_length=100, nullable=False)
    subtitle: Optional[str] = Field(default=None, max_length=100)
    avatar_emoji: str = Field(max_length=16, nullable=False)
    avatar_color: str = Field(max_length=20, nullable=False)
    origin: Optional[str] = Field(default=None, max_length=100)
    accent: Optional[str] = Field(default=None, max_length=100)
    difficulty: str = Field(max_length=20, nullable=False)
    traits_json: list[str] = Field(sa_type=JSON, default_factory=list, nullable=False)
    topics_json: list[str] = Field(sa_type=JSON, default_factory=list, nullable=False)
    bio: Optional[str] = Field(default=None, max_length=1000)
    greeting: str = Field(max_length=500, nullable=False)
    system_prompt: Optional[str] = Field(default=None, max_length=2000)
    created_at: datetime = Field(default_factory=now_naive, nullable=False)
    updated_at: datetime = Field(default_factory=now_naive, nullable=False)

    __table_args__ = (
        Index("idx_user_characters_user_created", "user_id", "created_at"),
    )