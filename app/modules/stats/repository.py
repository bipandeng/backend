"""Stats 模块数据访问层 - 聚合查询(实时计算,无快照表)。"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.chat.models import Conversation
from app.modules.stats.models import UserLearnedWord, UserPreference


class StatsRepository:
    """Stats 模块聚合查询。

    所有方法均为 async。Stats 数据全部实时聚合(SQL COUNT/SUM/AVG),
    不存预聚合快照表。Duration 计算: (updated_at - started_at) / 60。
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def count_conversations_in_range(
        self, user_id: UUID, start: datetime, end: datetime
    ) -> int:
        """时间范围内对话数(updated_at ∈ [start, end])。"""
        result = await self.session.execute(
            select(func.count(Conversation.id)).where(
                Conversation.user_id == user_id,
                Conversation.updated_at >= start,
                Conversation.updated_at < end,
            )
        )
        return int(result.scalar_one() or 0)

    async def sum_duration_minutes_in_range(
        self, user_id: UUID, start: datetime, end: datetime
    ) -> int:
        """时间范围内累计时长(分钟,(updated_at - started_at) / 60)。"""
        # SQLite: unixepoch() 返回秒数; PG: extract(epoch from ...)
        duration_expr = func.cast(
            (func.unixepoch(Conversation.updated_at) - func.unixepoch(Conversation.started_at)),
            0,
        )
        secs = func.coalesce(func.sum(duration_expr), 0)
        result = await self.session.execute(
            select(secs).where(
                Conversation.user_id == user_id,
                Conversation.updated_at >= start,
                Conversation.updated_at < end,
            )
        )
        total_secs = int(result.scalar_one() or 0)
        return total_secs // 60

    async def get_active_days_count(
        self, user_id: UUID, start: datetime, end: datetime
    ) -> int:
        """时间范围内有对话的不同日期数(DATE(updated_at) distinct)。"""
        result = await self.session.execute(
            select(func.count(func.distinct(func.date(Conversation.updated_at)))).where(
                Conversation.user_id == user_id,
                Conversation.updated_at >= start,
                Conversation.updated_at < end,
            )
        )
        return int(result.scalar_one() or 0)

    async def count_learned_words_in_range(
        self, user_id: UUID, start: datetime, end: datetime
    ) -> int:
        """时间范围内生词数(first_seen_at ∈ [start, end])。"""
        result = await self.session.execute(
            select(func.count(UserLearnedWord.id)).where(
                UserLearnedWord.user_id == user_id,
                UserLearnedWord.first_seen_at >= start,
                UserLearnedWord.first_seen_at < end,
            )
        )
        return int(result.scalar_one() or 0)

    async def count_completed_scenes_in_range(
        self, user_id: UUID, start: datetime, end: datetime
    ) -> int:
        """时间范围内完成的场景数(distinct scene_id)。"""
        result = await self.session.execute(
            select(func.count(func.distinct(Conversation.scene_id))).where(
                Conversation.user_id == user_id,
                Conversation.updated_at >= start,
                Conversation.updated_at < end,
            )
        )
        return int(result.scalar_one() or 0)

    async def list_learned_words_paginated(
        self, user_id: UUID, limit: int, offset: int
    ) -> list[UserLearnedWord]:
        """生词分页查询(按 first_seen_at DESC)。"""
        result = await self.session.execute(
            select(UserLearnedWord)
            .where(UserLearnedWord.user_id == user_id)
            .order_by(UserLearnedWord.first_seen_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def get_vocabulary_size(self, user_id: UUID) -> int:
        """用户总生词数(unique word count)。"""
        result = await self.session.execute(
            select(func.count(UserLearnedWord.id)).where(
                UserLearnedWord.user_id == user_id
            )
        )
        return int(result.scalar_one() or 0)

    async def get_distinct_character_count(self, user_id: UUID) -> int:
        """互动过的角色数(distinct character_id)。"""
        result = await self.session.execute(
            select(func.count(func.distinct(Conversation.character_id))).where(
                Conversation.user_id == user_id
            )
        )
        return int(result.scalar_one() or 0)

    async def get_total_conversation_count(self, user_id: UUID) -> int:
        """用户总对话数。"""
        result = await self.session.execute(
            select(func.count(Conversation.id)).where(
                Conversation.user_id == user_id
            )
        )
        return int(result.scalar_one() or 0)

    async def get_or_create_preference(self, user_id: UUID) -> UserPreference:
        """获取用户偏好,不存在则创建默认行(target_minutes=15)。"""
        result = await self.session.execute(
            select(UserPreference).where(UserPreference.user_id == user_id)
        )
        pref = result.scalar_one_or_none()
        if pref:
            return pref
        pref = UserPreference(user_id=user_id, target_minutes=15)
        self.session.add(pref)
        await self.session.commit()
        await self.session.refresh(pref)
        return pref
