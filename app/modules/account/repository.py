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
        """删除用户所有关联数据（在软删除 user 前调用）。

        SQLite 不开启 PRAGMA foreign_keys=ON,所以 FK CASCADE 在 DB 层无效,
        必须显式删除所有依赖行。
        """
        from app.modules.chat.models import Conversation, Message, ConversationParticipant
        from app.modules.social.models import FriendRequest, Friendship
        from app.modules.stats.models import UserPreference, UserLearnedWord
        from app.modules.user_content.models import UserCharacter, UserScene
        from app.modules.user.models import LearnedWord, RefreshToken

        # 1. 删除 messages（通过 conversation_id 关联）
        await self.session.execute(
            delete(Message).where(
                Message.conversation_id.in_(
                    select(Conversation.id).where(Conversation.user_id == user_id)
                )
            )
        )

        # 2. 删除 conversation_participants
        await self.session.execute(
            delete(ConversationParticipant).where(
                ConversationParticipant.conversation_id.in_(
                    select(Conversation.id).where(Conversation.user_id == user_id)
                )
            )
        )

        # 3. 删除 conversations
        await self.session.execute(
            delete(Conversation).where(Conversation.user_id == user_id)
        )

        # 4. 删除 learned_words（User 模型中的）
        await self.session.execute(
            delete(LearnedWord).where(LearnedWord.user_id == user_id)
        )

        # 5. 删除 user_learned_words（stats 模块中的）
        await self.session.execute(
            delete(UserLearnedWord).where(UserLearnedWord.user_id == user_id)
        )

        # 6. 删除 refresh_tokens
        await self.session.execute(
            delete(RefreshToken).where(RefreshToken.user_id == user_id)
        )

        # 7. 删除收藏
        await self.session.execute(
            delete(UserFavoriteCharacter).where(UserFavoriteCharacter.user_id == user_id)
        )
        await self.session.execute(
            delete(UserFavoriteScene).where(UserFavoriteScene.user_id == user_id)
        )

        # 8. 删除下载
        await self.session.execute(
            delete(UserSceneDownload).where(UserSceneDownload.user_id == user_id)
        )

        # 9. 删除用户自创内容
        await self.session.execute(
            delete(UserCharacter).where(UserCharacter.user_id == user_id)
        )
        await self.session.execute(
            delete(UserScene).where(UserScene.user_id == user_id)
        )

        # 10. 删除 stats 相关
        await self.session.execute(
            delete(UserPreference).where(UserPreference.user_id == user_id)
        )

        # 11. 删除社交关系
        await self.session.execute(
            delete(FriendRequest).where(
                (FriendRequest.from_user_id == user_id)
                | (FriendRequest.to_user_id == user_id)
            )
        )
        await self.session.execute(
            delete(Friendship).where(
                (Friendship.user_id == user_id) | (Friendship.friend_id == user_id)
            )
        )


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
    """获取用户总学习时长（分钟）。

    注意：当前 stats 模型不跟踪总学习时长，暂时返回 0。
    未来可以从对话时长计算或添加新的统计字段。
    """
    # TODO: 未来可以从 conversations 表的 updated_at - started_at 计算总时长
    return 0
