"""账户功能 ORM 模型（Phase 3：收藏、下载）。"""

from datetime import datetime
from uuid import UUID

from sqlmodel import Field, Relationship, SQLModel

from app.core.datetime_utils import now_naive


class UserFavoriteCharacter(SQLModel, table=True):
    """用户收藏的角色表。"""

    __tablename__ = "user_favorites_characters"

    user_id: UUID = Field(
        foreign_key="users.id", primary_key=True, nullable=False, ondelete="CASCADE"
    )
    character_id: UUID = Field(primary_key=True, nullable=False)
    favorited_at: datetime = Field(default_factory=now_naive, nullable=False)

    user: "User" = Relationship(back_populates="favorite_characters")


class UserFavoriteScene(SQLModel, table=True):
    """用户收藏的场景表。"""

    __tablename__ = "user_favorites_scenes"

    user_id: UUID = Field(
        foreign_key="users.id", primary_key=True, nullable=False, ondelete="CASCADE"
    )
    scene_id: UUID = Field(primary_key=True, nullable=False)
    favorited_at: datetime = Field(default_factory=now_naive, nullable=False)

    user: "User" = Relationship(back_populates="favorite_scenes")


class UserSceneDownload(SQLModel, table=True):
    """用户下载的场景表（iOS 本地缓存元信息）。"""

    __tablename__ = "user_scene_downloads"

    user_id: UUID = Field(
        foreign_key="users.id", primary_key=True, nullable=False, ondelete="CASCADE"
    )
    scene_id: UUID = Field(primary_key=True, nullable=False)
    downloaded_at: datetime = Field(default_factory=now_naive, nullable=False)
    size_kb: int = Field(default=0, ge=0, nullable=False)

    user: "User" = Relationship(back_populates="scene_downloads")
