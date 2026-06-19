"""Stats 模块业务逻辑层。

职责:
- 调用 StatsRepository 聚合数据
- 计算 streak / fluency score / 推荐场景
- 编排偏好读写 + 生词去重逻辑
"""

from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.datetime_utils import now_naive
from app.modules.chat.models import Conversation
from app.modules.content.repository import ContentRepository
from app.modules.stats.models import UserLearnedWord, UserPreference
from app.modules.stats.repository import StatsRepository
from app.modules.user.models import User


# 常量
_DEDUP_WINDOW = timedelta(minutes=5)
_TODAY_START_HOUR = 0  # UTC+8 当日起点


class StatsService:
    """Stats 业务逻辑编排。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = StatsRepository(session)
        self.content = ContentRepository(session)

    # ============================================================
    # 聚合统计
    # ============================================================

    async def compute_overview(self, user_id: UUID) -> dict[str, Any]:
        """总览卡片数据(全量聚合)。"""
        now = now_naive()
        month_start = now - timedelta(days=30)

        total_conversations = await self.repo.get_total_conversation_count(user_id)
        vocab_size = await self.repo.get_vocabulary_size(user_id)
        active_days_30d = await self.repo.get_active_days_count(user_id, month_start, now)
        char_count = await self.repo.get_distinct_character_count(user_id)
        current_streak = await self.compute_current_streak(user_id)
        longest_streak = await self.compute_longest_streak(user_id)

        # 全量时长(最多 1 年)
        start = now - timedelta(days=365)
        total_minutes = await self.repo.sum_duration_minutes_in_range(user_id, start, now)

        return {
            "total_conversations": total_conversations,
            "total_minutes": total_minutes,
            "vocabulary_size": vocab_size,
            "active_days_30d": active_days_30d,
            "characters_interacted": char_count,
            "current_streak": current_streak,
            "longest_streak": longest_streak,
        }

    async def compute_today(self, user_id: UUID) -> dict[str, Any]:
        """今日统计(UTC+8 当日 00:00 至 now)。"""
        now = now_naive()
        today_start = now.replace(hour=_TODAY_START_HOUR, minute=0, second=0, microsecond=0)

        conversations = await self.repo.count_conversations_in_range(user_id, today_start, now)
        minutes = await self.repo.sum_duration_minutes_in_range(user_id, today_start, now)
        new_words = await self.repo.count_learned_words_in_range(user_id, today_start, now)
        scenes = await self.repo.count_completed_scenes_in_range(user_id, today_start, now)

        pref = await self.repo.get_or_create_preference(user_id)
        return {
            "date": today_start.date().isoformat(),
            "conversations": conversations,
            "minutes": minutes,
            "new_words": new_words,
            "scenes_completed": scenes,
            "target_minutes": pref.target_minutes,
        }

    async def compute_weekly_progress(self, user_id: UUID, days: int = 7) -> dict[str, Any]:
        """每日数组(按日期倒序)。"""
        now = now_naive()
        items = []
        for i in range(days):
            day_start = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=i)
            day_end = day_start + timedelta(days=1)
            conversations = await self.repo.count_conversations_in_range(
                user_id, day_start, day_end
            )
            minutes = await self.repo.sum_duration_minutes_in_range(user_id, day_start, day_end)
            items.append(
                {
                    "date": day_start.date().isoformat(),
                    "conversations": conversations,
                    "minutes": minutes,
                    "_start": day_start,
                    "_end": day_end,
                }
            )
        items.reverse()
        return {"days": items}

    # ============================================================
    # Streak 计算
    # ============================================================

    async def compute_current_streak(self, user_id: UUID) -> int:
        """当前连续天数(从今天往前数,断则停)。"""
        active_days = await self._get_active_dates_set(user_id, lookback_days=365)
        if not active_days:
            return 0
        today = now_naive().date()
        streak = 0
        d = today
        while d in active_days:
            streak += 1
            d -= timedelta(days=1)
        return streak

    async def compute_longest_streak(self, user_id: UUID) -> int:
        """历史最长连续天数。"""
        active_days = await self._get_active_dates_set(user_id, lookback_days=365)
        if not active_days:
            return 0
        sorted_dates = sorted(active_days)
        longest = 1
        current = 1
        for prev, curr in zip(sorted_dates, sorted_dates[1:]):
            if (curr - prev).days == 1:
                current += 1
                longest = max(longest, current)
            else:
                current = 1
        return longest

    async def _get_active_dates_set(self, user_id: UUID, lookback_days: int) -> set:
        """查询活跃日期集合(SQL DATE distinct → Python set)。"""
        now = now_naive()
        start = now - timedelta(days=lookback_days)
        result = await self.session.execute(
            select(distinct(func.date(Conversation.updated_at))).where(
                Conversation.user_id == user_id,
                Conversation.updated_at >= start,
            )
        )
        return {row[0] for row in result.fetchall()}

    # ============================================================
    # Fluency score(5 维度加权)
    # ============================================================

    async def compute_fluency_breakdown(self, user_id: UUID) -> dict[str, Any]:
        """流畅度评分明细。

        5 维度:frequency(0.3) + consistency(0.25) + variety(0.2) + level(0.15) + vocab(0.1)
        各维度先归一化到 0-100,再加权求和。
        """
        now = now_naive()
        month_start = now - timedelta(days=30)

        # frequency: 30 天对话数 / 30(每天 1 个为满分)
        conv_count_30d = await self.repo.count_conversations_in_range(user_id, month_start, now)
        frequency = min(100, (conv_count_30d / 30) * 100)

        # consistency: 30 天活跃天数 / 30
        active_days = await self.repo.get_active_days_count(user_id, month_start, now)
        consistency = min(100, (active_days / 30) * 100)

        # variety: 互动过的角色数 / 6(标准 6 个)
        char_count = await self.repo.get_distinct_character_count(user_id)
        variety = min(100, (char_count / 6) * 100)

        # level: target_level → beginner=33, intermediate=66, advanced=100, native=100
        result = await self.session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        level_map = {"beginner": 33, "intermediate": 66, "advanced": 100, "native": 100}
        level = level_map.get(user.target_level if user else "intermediate", 66)

        # vocab: 生词数 / 200(满分)
        vocab_size = await self.repo.get_vocabulary_size(user_id)
        vocabulary = min(100, (vocab_size / 200) * 100)

        total = (
            frequency * 0.30
            + consistency * 0.25
            + variety * 0.20
            + level * 0.15
            + vocabulary * 0.10
        )
        return {
            "total_score": round(total, 1),
            "frequency": round(frequency, 1),
            "consistency": round(consistency, 1),
            "variety": round(variety, 1),
            "level": round(level, 1),
            "vocabulary": round(vocabulary, 1),
        }

    # ============================================================
    # 推荐场景
    # ============================================================

    async def recommend_next_scene(self, user_id: UUID) -> dict[str, Any] | None:
        """推荐下一个场景。

        策略:
        1. 查询用户已完成的场景 ID 列表
        2. 查询所有 active scene,排除已完成的
        3. 按用户的 selected_goals / interests 排序(简单随机即可,MVP)
        4. 没有可用场景时返回 None(由 routes 层 fallback 到第一个)
        """
        # 已完成 scene_id 列表
        result = await self.session.execute(
            select(Conversation.scene_id).where(Conversation.user_id == user_id).distinct()
        )
        completed_ids = {row[0] for row in result.fetchall()}

        # 所有 active scene
        all_scenes = await self.content.list_scenes()
        candidates = [s for s in all_scenes if s.id not in completed_ids]
        if not candidates:
            return None

        scene = candidates[0]  # MVP: 取第一个未完成的
        return {
            "scene_id": scene.id,
            "title": scene.title,
            "title_en": scene.title_en,
            "category": scene.category,
            "difficulty": scene.difficulty,
            "estimated_minutes": scene.estimated_minutes,
            "key_phrases": scene.key_phrases if hasattr(scene, "key_phrases") else [],
            "objectives": scene.objectives if hasattr(scene, "objectives") else [],
            "reason": "继续探索新场景",
        }

    # ============================================================
    # 偏好管理
    # ============================================================

    async def get_user_preference(self, user_id: UUID) -> UserPreference:
        return await self.repo.get_or_create_preference(user_id)

    async def update_daily_goal(self, user_id: UUID, target_minutes: int) -> UserPreference:
        if not (5 <= target_minutes <= 120):
            raise ValueError("每日目标必须在 5-120 分钟之间")
        pref = await self.repo.get_or_create_preference(user_id)
        pref.target_minutes = target_minutes
        pref.updated_at = now_naive()
        await self.session.commit()
        await self.session.refresh(pref)
        return pref

    # ============================================================
    # 生词(迁移自 user/learned_words_routes)
    # ============================================================

    async def add_learned_word(
        self, user_id: UUID, word: str, translation: str | None = None
    ) -> dict[str, Any]:
        """添加生词(5 分钟去重窗口)。"""
        threshold = now_naive() - _DEDUP_WINDOW
        result = await self.session.execute(
            select(UserLearnedWord)
            .where(UserLearnedWord.user_id == user_id, UserLearnedWord.word == word)
            .order_by(UserLearnedWord.first_seen_at.desc())
            .limit(1)
        )
        existing = result.scalar_one_or_none()

        if existing:
            if existing.first_seen_at > threshold:
                # 5 分钟内去重
                return {
                    "id": existing.id,
                    "word": existing.word,
                    "translation": existing.translation,
                    "mastery_level": existing.mastery_level,
                    "first_seen_at": existing.first_seen_at,
                    "is_new": False,
                }
            existing.mastery_level = min(100, existing.mastery_level + 5)
            existing.first_seen_at = now_naive()
            if translation:
                existing.translation = translation
            await self.session.commit()
            await self.session.refresh(existing)
            return {
                "id": existing.id,
                "word": existing.word,
                "translation": existing.translation,
                "mastery_level": existing.mastery_level,
                "first_seen_at": existing.first_seen_at,
                "is_new": False,
            }

        # 首次插入
        lw = UserLearnedWord(
            user_id=user_id,
            word=word,
            translation=translation,
            mastery_level=0,
        )
        self.session.add(lw)
        await self.session.commit()
        await self.session.refresh(lw)
        return {
            "id": lw.id,
            "word": lw.word,
            "translation": lw.translation,
            "mastery_level": lw.mastery_level,
            "first_seen_at": lw.first_seen_at,
            "is_new": True,
        }
