"""Content 模块 Pydantic schemas(含 5 语言翻译字段)。"""

from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class CharacterResponse(BaseModel):
    """角色响应(API 输出,含 bio_translations / greeting_translations)。"""

    id: UUID
    name: str
    subtitle: str
    origin: str
    accent: str
    difficulty: str
    traits: list[str]
    topics: list[str]
    bio: str
    bio_translations: dict[str, str]
    greeting: str
    greeting_translations: dict[str, str]
    avatar_emoji: str | None
    is_user_created: bool = False
    is_user_creatable: bool = True
    created_by: Optional[dict] = None

    class Config:
        from_attributes = True


class SceneResponse(BaseModel):
    """场景响应(含 summary / objectives / key_phrases 多语言字段)。"""

    id: UUID
    title: str
    title_en: str
    category: str
    difficulty: str
    summary: str
    summary_translations: dict[str, str]
    objectives: list[str]
    objectives_translations: dict[str, list[str]]
    key_phrases: list[str]
    key_phrases_translations: dict[str, dict[str, str]]
    recommended_char_id: UUID | None
    available_char_ids: list[UUID]
    min_participants: int
    max_participants: int
    estimated_minutes: int
    is_user_created: bool = False
    created_by: Optional[dict] = None

    class Config:
        from_attributes = True
