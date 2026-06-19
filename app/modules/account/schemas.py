"""账户功能 Pydantic schemas（Phase 3）。"""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


# ===== QR Code =====


class QrCodeResponse(BaseModel):
    """二维码响应。"""

    qr_code_base64: str
    content: str
    user_id: UUID
    display_name: str


# ===== Level =====


class LevelCriteria(BaseModel):
    """等级计算依据。"""

    conversations: int
    scenes_completed: int
    total_minutes: int
    thresholds: dict[str, dict[str, int]]


class LevelResponse(BaseModel):
    """等级响应。"""

    current_level: Literal["beginner", "intermediate", "advanced", "native"]
    next_level: Literal["beginner", "intermediate", "advanced", "native"] | None
    progress_percent: int = Field(ge=0, le=100)
    criteria: LevelCriteria


# ===== Reminder =====


class ReminderSettings(BaseModel):
    """提醒设置。"""

    enabled: bool = False
    hour: int = Field(default=9, ge=0, le=23)
    minute: int = Field(default=0, ge=0, le=59)


class ReminderSettingsUpdate(BaseModel):
    """更新提醒设置请求（所有字段可选）。"""

    enabled: bool | None = None
    hour: int | None = Field(default=None, ge=0, le=23)
    minute: int | None = Field(default=None, ge=0, le=59)


# ===== Favorites =====


class FavoriteToggleResponse(BaseModel):
    """收藏切换响应。"""

    favorited: bool


class FavoritedCharacterResponse(BaseModel):
    """收藏的角色响应（含收藏时间）。"""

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
    avatar_emoji: str | None = None
    is_user_created: bool = False
    created_by: dict | None = None
    favorited_at: datetime


class FavoritedSceneResponse(BaseModel):
    """收藏的场景响应（含收藏时间）。"""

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
    recommended_char_id: UUID | None = None
    available_char_ids: list[UUID]
    min_participants: int
    max_participants: int
    estimated_minutes: int
    is_user_created: bool = False
    created_by: dict | None = None
    favorited_at: datetime


class FavoriteCharacterListResponse(BaseModel):
    """收藏角色列表响应。"""

    characters: list[FavoritedCharacterResponse]
    total: int


class FavoriteSceneListResponse(BaseModel):
    """收藏场景列表响应。"""

    scenes: list[FavoritedSceneResponse]
    total: int


# ===== Downloads =====


class DownloadCreate(BaseModel):
    """创建下载请求。"""

    size_kb: int = Field(default=0, ge=0)


class DownloadResponse(BaseModel):
    """下载响应。"""

    scene_id: UUID
    downloaded_at: datetime
    size_kb: int


class DownloadListResponse(BaseModel):
    """下载列表响应。"""

    downloads: list[DownloadResponse]
    total: int
