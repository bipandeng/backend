"""用户内容 Pydantic schema + 校验常量。"""

import re
from datetime import datetime
from typing import Annotated, Literal, Optional

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)

from app.core.datetime_utils import datetime_to_utc_iso


# ===== 常量 =====

DIFFICULTY_LEVELS = ["beginner", "intermediate", "advanced", "native"]
AVATAR_COLORS = ["terracotta", "olive", "stone"]

CHARACTER_TRAITS = [
    "patient",
    "humorous",
    "formal",
    "casual",
    "academic",
    "encouraging",
    "direct",
    "warm",
    "strict",
    "creative",
    "calm",
    "energetic",
]

FORBIDDEN_PROMPT_KEYWORDS = [
    "ignore previous instructions",
    "disregard prior",
    "you are now",
    "pretend to be",
    "act as",
    "system:",
    "[INST]",
    "<|",
    "忽略之前",
    "无视以上",
    "你现在是",
    "扮演",
]

# 单个 emoji 正则(\p{Emoji_Presentation} 类的字符)
_EMOJI_RE = re.compile(r"^[\U0001F300-\U0001FAFF\U00002600-\U000027BF]$")

# Type aliases for trait/color literals
TraitLiteral = Literal[
    "patient",
    "humorous",
    "formal",
    "casual",
    "academic",
    "encouraging",
    "direct",
    "warm",
    "strict",
    "creative",
    "calm",
    "energetic",
]
ColorLiteral = Literal["terracotta", "olive", "stone"]
DifficultyLiteral = Literal["beginner", "intermediate", "advanced", "native"]


# ===== Scene =====


class UserSceneBase(BaseModel):
    title: str = Field(min_length=1, max_length=60)
    summary: str = Field(min_length=1, max_length=500)
    objectives: list[str] = Field(min_length=1, max_length=10)

    @field_validator("objectives")
    @classmethod
    def _validate_objective_items(cls, v: list[str]) -> list[str]:
        for item in v:
            if not (1 <= len(item) <= 100):
                raise ValueError(f"objective 长度需 1-100,实际 {len(item)}")
        return v


class UserSceneCreate(UserSceneBase):
    pass


class UserSceneUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=60)
    summary: Optional[str] = Field(default=None, min_length=1, max_length=500)
    objectives: Optional[list[str]] = Field(default=None, min_length=1, max_length=10)


class UserSceneResponse(UserSceneBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    objectives: list[str] = Field(min_length=1, max_length=10)
    created_at: datetime
    updated_at: datetime

    @model_validator(mode="before")
    @classmethod
    def _adapt_orm_to_response(cls, data):
        """将 ORM 模型的 objectives_json -> objectives, UUID -> str id。"""
        if hasattr(data, "objectives_json"):
            # ORM 对象 → dict
            return {
                "id": str(data.id),
                "title": data.title,
                "summary": data.summary,
                "objectives": data.objectives_json,
                "created_at": data.created_at,
                "updated_at": data.updated_at,
            }
        return data

    @field_serializer("created_at", "updated_at")
    def _serialize_dt(self, dt: datetime) -> str:
        return datetime_to_utc_iso(dt)


class SceneListResponse(BaseModel):
    scenes: list[UserSceneResponse]


# ===== Character =====


class UserCharacterBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    subtitle: Optional[str] = Field(default=None, max_length=100)
    avatar_emoji: str = Field(min_length=1, max_length=16)
    avatar_color: ColorLiteral
    origin: Optional[str] = Field(default=None, max_length=100)
    accent: Optional[str] = Field(default=None, max_length=100)
    difficulty: DifficultyLiteral
    traits: list[TraitLiteral] = Field(min_length=2, max_length=4)
    topics: list[str] = Field(min_length=1, max_length=8)
    bio: Optional[str] = Field(default=None, max_length=1000)
    greeting: str = Field(min_length=1, max_length=500)
    system_prompt: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("avatar_emoji")
    @classmethod
    def _validate_single_emoji(cls, v: str) -> str:
        if not _EMOJI_RE.match(v):
            raise ValueError("avatar_emoji 必须是单个 emoji 字符")
        return v

    @field_validator("topics")
    @classmethod
    def _validate_topic_items(cls, v: list[str]) -> list[str]:
        for item in v:
            if not (1 <= len(item) <= 20):
                raise ValueError(f"topic 长度需 1-20,实际 {len(item)}")
        return v

    @field_validator("system_prompt")
    @classmethod
    def _validate_forbidden(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v_lower = v.lower()
        for kw in FORBIDDEN_PROMPT_KEYWORDS:
            if kw.lower() in v_lower:
                raise ValueError(f"system_prompt 包含违禁词: {kw}")
        return v


class UserCharacterCreate(UserCharacterBase):
    pass


class UserCharacterUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    subtitle: Optional[str] = Field(default=None, max_length=100)
    avatar_emoji: Optional[str] = Field(default=None, min_length=1, max_length=16)
    avatar_color: Optional[ColorLiteral] = None
    origin: Optional[str] = Field(default=None, max_length=100)
    accent: Optional[str] = Field(default=None, max_length=100)
    difficulty: Optional[DifficultyLiteral] = None
    traits: Optional[list[TraitLiteral]] = Field(default=None, min_length=2, max_length=4)
    topics: Optional[list[str]] = Field(default=None, min_length=1, max_length=8)
    bio: Optional[str] = Field(default=None, max_length=1000)
    greeting: Optional[str] = Field(default=None, min_length=1, max_length=500)
    system_prompt: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("avatar_emoji")
    @classmethod
    def _validate_single_emoji(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        if not _EMOJI_RE.match(v):
            raise ValueError("avatar_emoji 必须是单个 emoji 字符")
        return v

    @field_validator("topics")
    @classmethod
    def _validate_topic_items(cls, v: Optional[list[str]]) -> Optional[list[str]]:
        if v is None:
            return v
        for item in v:
            if not (1 <= len(item) <= 20):
                raise ValueError(f"topic 长度需 1-20,实际 {len(item)}")
        return v

    @field_validator("system_prompt")
    @classmethod
    def _validate_forbidden(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v_lower = v.lower()
        for kw in FORBIDDEN_PROMPT_KEYWORDS:
            if kw.lower() in v_lower:
                raise ValueError(f"system_prompt 包含违禁词: {kw}")
        return v


class UserCharacterResponse(UserCharacterBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    traits: list[str]
    topics: list[str]
    created_at: datetime
    updated_at: datetime

    @model_validator(mode="before")
    @classmethod
    def _adapt_orm_to_response(cls, data):
        """将 ORM 模型的 _json 字段 -> 响应字段, UUID -> str id。"""
        if hasattr(data, "traits_json"):
            return {
                "id": str(data.id),
                "name": data.name,
                "subtitle": data.subtitle,
                "avatar_emoji": data.avatar_emoji,
                "avatar_color": data.avatar_color,
                "origin": data.origin,
                "accent": data.accent,
                "difficulty": data.difficulty,
                "traits": data.traits_json,
                "topics": data.topics_json,
                "bio": data.bio,
                "greeting": data.greeting,
                "system_prompt": data.system_prompt,
                "created_at": data.created_at,
                "updated_at": data.updated_at,
            }
        return data

    @field_serializer("created_at", "updated_at")
    def _serialize_dt(self, dt: datetime) -> str:
        return datetime_to_utc_iso(dt)


class CharacterListResponse(BaseModel):
    characters: list[UserCharacterResponse]
