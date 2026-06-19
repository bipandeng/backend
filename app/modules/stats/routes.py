"""Stats 模块路由 - 13 个 endpoint。"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_token
from app.database import get_session
from app.exceptions import AuthError
from app.modules.stats.schemas import (
    ConversationsListResponse,
    DailyGoalResponse,
    DailyGoalUpdateRequest,
    DeleteAccountResponse,
    FluencyResponse,
    LearnedWordCreateRequest,
    LearnedWordResponse,
    RecentWordsResponse,
    SceneRecommendationResponse,
    StatsCalendarResponse,
    StatsSummaryResponse,
    TodayStatsResponse,
    UserLevelResponse,
)
from app.modules.stats.service import StatsService
from app.modules.stats.repository import StatsRepository
from app.modules.user.models import User
from app.modules.user.service import UserService

router = APIRouter(prefix="/api/v1/me", tags=["stats"])


async def current_user_id(
    authorization: Annotated[str | None, Header()] = None,
) -> UUID:
    """从 Authorization header 提取 user_id。"""
    if not authorization or not authorization.startswith("Bearer "):
        raise AuthError("缺少 Bearer token")
    token = authorization.removeprefix("Bearer ").strip()
    return decode_token(token, expected_type="access")


# ============================================================
# 3.1 GET /me/stats/summary
# ============================================================

@router.get("/stats/summary", response_model=StatsSummaryResponse)
async def get_stats_summary(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> StatsSummaryResponse:
    """总览卡片数据(streak/total_conversations/vocab/fluency)。"""
    svc = StatsService(session)
    overview = await svc.compute_overview(user_id)
    fluency = await svc.compute_fluency_breakdown(user_id)

    # 获取最后活跃日期
    repo = StatsRepository(session)
    now = __import__("app.core.datetime_utils", fromlist=["now_naive"]).now_naive()
    month_start = now - __import__("datetime").timedelta(days=30)
    active_days = await repo.get_active_days_count(user_id, month_start, now)
    last_active = now if active_days > 0 else None

    return StatsSummaryResponse(
        current_streak=overview["current_streak"],
        longest_streak=overview["longest_streak"],
        total_conversations=overview["total_conversations"],
        total_minutes_spent=overview["total_minutes"],
        words_learned=overview["vocabulary_size"],
        scenes_completed=0,  # TODO: 需要单独查询
        fluency_score=fluency["total_score"],
        last_active_date=last_active.isoformat() + "Z" if last_active else None,
    )


# ============================================================
# 3.2 GET /me/stats/today
# ============================================================

@router.get("/stats/today", response_model=TodayStatsResponse)
async def get_stats_today(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> TodayStatsResponse:
    """今日统计(目标完成度)。"""
    svc = StatsService(session)
    data = await svc.compute_today(user_id)
    return TodayStatsResponse(
        date=data["date"],
        target_minutes=data["target_minutes"],
        completed_minutes=data["minutes"],
        target_conversations=3,  # TODO: 从 preference 获取
        completed_conversations=data["conversations"],
    )


# ============================================================
# 3.3 GET /me/stats/calendar
# ============================================================

@router.get("/stats/calendar", response_model=StatsCalendarResponse)
async def get_stats_calendar(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
    weeks: int = Query(default=4, ge=1, le=12),
) -> StatsCalendarResponse:
    """日历热力图(weeks 周内每日活跃状态)。"""
    svc = StatsService(session)
    week_data = await svc.compute_weekly_progress(user_id, days=weeks * 7)

    days = []
    for day_info in week_data["days"]:
        days.append({
            "date": day_info["date"],
            "active": day_info["conversations"] > 0,
            "conversation_count": day_info["conversations"],
        })
    return StatsCalendarResponse(weeks=weeks, days=days)


# ============================================================
# 3.4 GET /me/stats/fluency
# ============================================================

@router.get("/stats/fluency", response_model=FluencyResponse)
async def get_stats_fluency(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> FluencyResponse:
    """流利度 5 维评分。"""
    svc = StatsService(session)
    breakdown = await svc.compute_fluency_breakdown(user_id)
    return FluencyResponse(
        pronunciation=50,  # Phase 1 兜底
        vocabulary=breakdown["vocabulary"],
        grammar=50,  # Phase 1 兜底
        fluency=breakdown["frequency"],  # 用 frequency 近似
        listening=50,  # Phase 1 兜底
        overall=breakdown["total_score"],
    )


# ============================================================
# 3.5 GET /me/stats/recent-words
# ============================================================

@router.get("/stats/recent-words", response_model=RecentWordsResponse)
async def get_recent_words(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
    limit: int = Query(default=5, ge=1, le=20),
) -> RecentWordsResponse:
    """最近学习的单词。"""
    repo = StatsRepository(session)
    words = await repo.list_learned_words_paginated(user_id, limit=limit, offset=0)
    return RecentWordsResponse(
        words=[
            {
                "word": w.word,
                "first_seen_at": w.first_seen_at,
                "conversation_id": w.conversation_id,
            }
            for w in words
        ]
    )


# ============================================================
# 3.6 GET /me/preferences/daily-goal
# ============================================================

@router.get("/preferences/daily-goal", response_model=DailyGoalResponse)
async def get_daily_goal(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> DailyGoalResponse:
    """获取每日目标。"""
    svc = StatsService(session)
    pref = await svc.get_user_preference(user_id)
    return DailyGoalResponse(
        target_minutes=pref.target_minutes,
        updated_at=pref.updated_at,
    )


# ============================================================
# 3.7 PATCH /me/preferences/daily-goal
# ============================================================

@router.patch("/preferences/daily-goal", response_model=DailyGoalResponse)
async def update_daily_goal(
    data: DailyGoalUpdateRequest,
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> DailyGoalResponse:
    """更新每日目标。"""
    svc = StatsService(session)
    pref = await svc.update_daily_goal(user_id, data.target_minutes)
    return DailyGoalResponse(
        target_minutes=pref.target_minutes,
        updated_at=pref.updated_at,
    )


# ============================================================
# 3.8 GET /me/preferences/level
# ============================================================

@router.get("/preferences/level", response_model=UserLevelResponse)
async def get_user_level(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> UserLevelResponse:
    """获取用户水平(只读,从 users 表读取)。"""
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        return UserLevelResponse(level="intermediate", native_language="zh-Hans")
    return UserLevelResponse(
        level=user.target_level,
        native_language=user.native_lang,
    )


# ============================================================
# 3.9 GET /me/recommendations/scene
# ============================================================

@router.get("/recommendations/scene", response_model=SceneRecommendationResponse | None)
async def recommend_scene(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> SceneRecommendationResponse | None:
    """推荐下一个场景。"""
    svc = StatsService(session)
    rec = await svc.recommend_next_scene(user_id)
    if not rec:
        return None
    return SceneRecommendationResponse(**rec)


# ============================================================
# 3.10 GET /me/recent/conversations
# ============================================================

@router.get("/recent/conversations", response_model=ConversationsListResponse)
async def get_recent_conversations(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
    limit: int = Query(default=3, ge=1, le=10),
) -> ConversationsListResponse:
    """最近对话(默认 3 条)。"""
    # TODO: 实现 list_conversations_paginated
    return ConversationsListResponse(total=0, conversations=[])


# ============================================================
# 3.11 GET /me/conversations
# ============================================================

@router.get("/conversations", response_model=ConversationsListResponse)
async def list_conversations(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
) -> ConversationsListResponse:
    """对话列表(分页)。"""
    # TODO: 实现 list_conversations_paginated
    return ConversationsListResponse(total=0, conversations=[])


# ============================================================
# 3.12 POST /me/learned-words (从 user 模块迁移)
# ============================================================

@router.post(
    "/learned-words",
    response_model=LearnedWordResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_learned_word(
    data: LearnedWordCreateRequest,
    response: Response,
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> LearnedWordResponse:
    """添加生词(5 分钟去重窗口)。"""
    svc = StatsService(session)
    result = await svc.add_learned_word(user_id, data.word, data.translation)
    if not result["is_new"]:
        response.status_code = status.HTTP_200_OK
    return LearnedWordResponse(
        id=result["id"],
        word=result["word"],
        translation=result["translation"],
        mastery_level=result["mastery_level"],
        learned_at=result["first_seen_at"],
    )


# ============================================================
# 3.13 POST /me/delete (从 user 模块迁移)
# ============================================================

@router.post("/delete", response_model=DeleteAccountResponse)
async def delete_account(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> DeleteAccountResponse:
    """注销账号(软删除)。"""
    await UserService(session).delete_account(user_id)
    return DeleteAccountResponse(message="账号已注销")
