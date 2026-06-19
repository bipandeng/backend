"""角色与场景 SQLModel 模型(含 5 语言多语言字段)。"""

from datetime import datetime
from app.core.datetime_utils import now_naive
from typing import Optional
from uuid import UUID, uuid4

from sqlmodel import JSON, Field, SQLModel


class Character(SQLModel, table=True):
    """AI 角色(预填充)。"""

    __tablename__ = "characters"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    name: str = Field(max_length=100)
    subtitle: str = Field(max_length=200)
    origin: str = Field(max_length=100)
    accent: str = Field(max_length=100)
    difficulty: str = Field(max_length=20, index=True)

    traits: list[str] = Field(default_factory=list, sa_type=JSON)
    topics: list[str] = Field(default_factory=list, sa_type=JSON)

    bio: str
    bio_translations: dict[str, str] = Field(default_factory=dict, sa_type=JSON)

    greeting: str
    greeting_translations: dict[str, str] = Field(default_factory=dict, sa_type=JSON)

    avatar_emoji: Optional[str] = Field(default=None, max_length=10)
    system_prompt: Optional[str] = Field(default=None)

    is_active: bool = Field(default=True, index=True)
    is_user_creatable: bool = Field(default=True, nullable=False)
    created_at: datetime = Field(default_factory=now_naive)
    updated_at: datetime = Field(default_factory=now_naive)


class Scene(SQLModel, table=True):
    """学习场景(预填充,含 5 语言翻译字段)。"""

    __tablename__ = "scenes"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    title: str = Field(max_length=100)
    title_en: str = Field(max_length=200)
    category: str = Field(max_length=50, index=True)
    difficulty: str = Field(max_length=20, index=True)

    summary: str
    summary_translations: dict[str, str] = Field(default_factory=dict, sa_type=JSON)

    objectives: list[str] = Field(default_factory=list, sa_type=JSON)
    objectives_translations: dict[str, list[str]] = Field(default_factory=dict, sa_type=JSON)

    key_phrases: list[str] = Field(default_factory=list, sa_type=JSON)
    key_phrases_translations: dict[str, dict[str, str]] = Field(
        default_factory=dict, sa_type=JSON
    )

    recommended_char_id: Optional[UUID] = Field(default=None)
    available_char_ids: list[UUID] = Field(default_factory=list, sa_type=JSON)

    min_participants: int = Field(default=1)
    max_participants: int = Field(default=1)
    estimated_minutes: int

    is_active: bool = Field(default=True, index=True)
    created_at: datetime = Field(default_factory=now_naive)
    updated_at: datetime = Field(default_factory=now_naive)