"""用户相关 SQLModel 模型。"""

from datetime import datetime
from app.core.datetime_utils import now_naive
from typing import Optional
from uuid import UUID, uuid4

from sqlmodel import JSON, Field, Relationship, SQLModel


class User(SQLModel, table=True):
    """用户主表。"""

    __tablename__ = "users"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    email: str = Field(unique=True, index=True, max_length=255)
    password_hash: Optional[str] = Field(default=None, max_length=255)
    apple_user_id: Optional[str] = Field(default=None, unique=True, index=True, max_length=255)
    display_name: str = Field(max_length=100)
    native_lang: str = Field(default="zh-Hans", max_length=10)
    target_level: str = Field(default="intermediate", max_length=20)

    selected_goals: list[str] = Field(default_factory=list, sa_type=JSON)
    interests: list[str] = Field(default_factory=list, sa_type=JSON)

    # 学习提醒设置（JSON 格式：{enabled: bool, hour: int, minute: int}）
    reminder_settings: Optional[dict] = Field(default=None, sa_type=JSON)

    # 软删除标志：0=正常，1=已注销
    del_flag: int = Field(default=0, ge=0, le=1)

    created_at: datetime = Field(default_factory=now_naive)
    updated_at: datetime = Field(default_factory=now_naive)
    last_active_at: Optional[datetime] = Field(default=None)
    deleted_at: Optional[datetime] = Field(default=None)

    refresh_tokens: list["RefreshToken"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )
    learned_words: list["LearnedWord"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )
    # Phase 3: 收藏和下载关系
    favorite_characters: list["UserFavoriteCharacter"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )
    favorite_scenes: list["UserFavoriteScene"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )
    scene_downloads: list["UserSceneDownload"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )


class RefreshToken(SQLModel, table=True):
    """Refresh Token 表(存储哈希,原始 token 只返回一次)。"""

    __tablename__ = "refresh_tokens"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="users.id", index=True)
    token_hash: str = Field(unique=True, index=True, max_length=255)
    expires_at: datetime
    revoked_at: Optional[datetime] = Field(default=None)
    created_at: datetime = Field(default_factory=now_naive)

    user: Optional[User] = Relationship(back_populates="refresh_tokens")


class LearnedWord(SQLModel, table=True):
    """生词本:用户查过的单词。"""

    __tablename__ = "learned_words"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="users.id", index=True)
    word: str = Field(max_length=100)
    translation: Optional[str] = Field(default=None, max_length=200)
    mastery_level: int = Field(default=0, ge=0, le=100)
    learned_at: datetime = Field(default_factory=now_naive)

    user: Optional[User] = Relationship(back_populates="learned_words")
