"""账户功能数据访问层（Phase 3）。"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.datetime_utils import now_naive
from app.modules.account.models import (
    UserFavoriteCharacter,
    UserFavoriteScene,
    UserSceneDownload,
)


class UserFavoriteCharacterRepository:
    """用户收藏角色表 CRUD。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_for_user(self, user_id: UUID) -> list[UserFavoriteCharacter]:
        """列出用户所有收藏。"""
        result = await self.session.execute(
            select(UserFavoriteCharacter)
            .where(UserFavoriteCharacter.user_id == user_id)
            .order_by(UserFavoriteCharacter.favorited_at.desc())
        )
        return list(result.scalars().all())

    async def get(self, user_id: UUID, character_id: UUID) -> UserFavoriteCharacter | None:
        """查询单条收藏。"""
        result = await self.session.execute(
            select(UserFavoriteCharacter).where(
                UserFavoriteCharacter.user_id == user_id,
                UserFavoriteCharacter.character_id == character_id,
            )
        )
        return result.scalar_one_or_none()

    async def create(self, user_id: UUID, character_id: UUID) -> UserFavoriteCharacter:
        """添加收藏。"""
        fav = UserFavoriteCharacter(user_id=user_id, character_id=character_id)
        self.session.add(fav)
        await self.session.commit()
        await self.session.refresh(fav)
        return fav

    async def delete(self, user_id: UUID, character_id: UUID) -> bool:
        """删除收藏，返回是否成功。"""
        result = await self.session.execute(
            delete(UserFavoriteCharacter).where(
                UserFavoriteCharacter.user_id == user_id,
                UserFavoriteCharacter.character_id == character_id,
            )
        )
        await self.session.commit()
        return result.rowcount > 0

    async def delete_all_for_user(self, user_id: UUID) -> int:
        """删除用户所有收藏。"""
        result = await self.session.execute(
            delete(UserFavoriteCharacter).where(
                UserFavoriteCharacter.user_id == user_id,
            )
        )
        return result.rowcount


class UserFavoriteSceneRepository:
    """用户收藏场景表 CRUD。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_for_user(self, user_id: UUID) -> list[UserFavoriteScene]:
        """列出用户所有收藏。"""
        result = await self.session.execute(
            select(UserFavoriteScene)
            .where(UserFavoriteScene.user_id == user_id)
            .order_by(UserFavoriteScene.favorited_at.desc())
        )
        return list(result.scalars().all())

    async def get(self, user_id: UUID, scene_id: UUID) -> UserFavoriteScene | None:
        """查询单条收藏。"""
        result = await self.session.execute(
            select(UserFavoriteScene).where(
                UserFavoriteScene.user_id == user_id,
                UserFavoriteScene.scene_id == scene_id,
            )
        )
        return result.scalar_one_or_none()

    async def create(self, user_id: UUID, scene_id: UUID) -> UserFavoriteScene:
        """添加收藏。"""
        fav = UserFavoriteScene(user_id=user_id, scene_id=scene_id)
        self.session.add(fav)
        await self.session.commit()
        await self.session.refresh(fav)
        return fav

    async def delete(self, user_id: UUID, scene_id: UUID) -> bool:
        """删除收藏，返回是否成功。"""
        result = await self.session.execute(
            delete(UserFavoriteScene).where(
                UserFavoriteScene.user_id == user_id,
                UserFavoriteScene.scene_id == scene_id,
            )
        )
        await self.session.commit()
        return result.rowcount > 0

    async def delete_all_for_user(self, user_id: UUID) -> int:
        """删除用户所有收藏。"""
        result = await self.session.execute(
            delete(UserFavoriteScene).where(
                UserFavoriteScene.user_id == user_id,
            )
        )
        return result.rowcount


class UserSceneDownloadRepository:
    """用户下载场景表 CRUD。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_for_user(self, user_id: UUID) -> list[UserSceneDownload]:
        """列出用户所有下载。"""
        result = await self.session.execute(
            select(UserSceneDownload)
            .where(UserSceneDownload.user_id == user_id)
            .order_by(UserSceneDownload.downloaded_at.desc())
        )
        return list(result.scalars().all())

    async def get(self, user_id: UUID, scene_id: UUID) -> UserSceneDownload | None:
        """查询单条下载。"""
        result = await self.session.execute(
            select(UserSceneDownload).where(
                UserSceneDownload.user_id == user_id,
                UserSceneDownload.scene_id == scene_id,
            )
        )
        return result.scalar_one_or_none()

    async def upsert(self, user_id: UUID, scene_id: UUID, size_kb: int) -> UserSceneDownload:
        """创建或更新下载记录。"""
        existing = await self.get(user_id, scene_id)
        if existing:
            existing.downloaded_at = now_naive()
            existing.size_kb = size_kb
            await self.session.commit()
            await self.session.refresh(existing)
            return existing
        else:
            download = UserSceneDownload(user_id=user_id, scene_id=scene_id, size_kb=size_kb)
            self.session.add(download)
            await self.session.commit()
            await self.session.refresh(download)
            return download

    async def delete(self, user_id: UUID, scene_id: UUID) -> bool:
        """删除下载记录，返回是否成功。"""
        result = await self.session.execute(
            delete(UserSceneDownload).where(
                UserSceneDownload.user_id == user_id,
                UserSceneDownload.scene_id == scene_id,
            )
        )
        await self.session.commit()
        return result.rowcount > 0

    async def delete_all_for_user(self, user_id: UUID) -> int:
        """删除用户所有下载记录。"""
        result = await self.session.execute(
            delete(UserSceneDownload).where(
                UserSceneDownload.user_id == user_id,
            )
        )
        return result.rowcount


class AccountDeletionRepository:
    """账号注销时的级联删除操作。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def purge_user_data(self, user_id: UUID) -> None:
        """删除用户所有关联数据（在软删除 user 前调用）。"""
        # 删除收藏
        await self.session.execute(
            delete(UserFavoriteCharacter).where(UserFavoriteCharacter.user_id == user_id)
        )
        await self.session.execute(
            delete(UserFavoriteScene).where(UserFavoriteScene.user_id == user_id)
        )
        # 删除下载
        await self.session.execute(
            delete(UserSceneDownload).where(UserSceneDownload.user_id == user_id)
        )
        # 注意：其他表的删除（conversations, messages, learned_words 等）
        # 由 ORM 级联或 UserService.delete_account 处理


async def count_user_conversations(session: AsyncSession, user_id: UUID) -> int:
    """统计用户总对话数。"""
    from app.modules.chat.models import Conversation

    result = await session.execute(
        select(func.count(Conversation.id)).where(
            Conversation.user_id == user_id,
            Conversation.is_active.is_(True),
        )
    )
    return result.scalar_one()


async def count_user_scenes_completed(session: AsyncSession, user_id: UUID) -> int:
    """统计用户完成的场景数（去重 scene_id）。"""
    from app.modules.chat.models import Conversation

    result = await session.execute(
        select(func.count(func.distinct(Conversation.scene_id))).where(
            Conversation.user_id == user_id,
            Conversation.is_active.is_(True),
        )
    )
    return result.scalar_one()


async def get_user_total_minutes(session: AsyncSession, user_id: UUID) -> int:
    """获取用户总学习时长（分钟）。"""
    from app.modules.stats.models import UserStats

    result = await session.execute(
        select(UserStats.total_minutes_spent).where(UserStats.user_id == user_id)
    )
    minutes = result.scalar_one_or_none()
    return minutes or 0
