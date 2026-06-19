"""Stats 模块 Pydantic schemas(13 个 endpoint 的 DTO)。"""

from datetime import date, datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field, computed_field


# ============================================================
# 请求
# ============================================================


class DailyGoalUpdateRequest(BaseModel):
    """PATCH /me/preferences/daily-goal。"""

    target_minutes: int = Field(ge=5, le=120)


class LearnedWordCreateRequest(BaseModel):
    """POST /me/learned-words。"""

    word: str = Field(min_length=1, max_length=100)
    translation: Optional[str] = Field(default=None, max_length=200)


# ============================================================
# 响应
# ============================================================


class StatsSummaryResponse(BaseModel):
    """GET /me/stats/summary。"""

    current_streak: int
    longest_streak: int
    total_conversations: int
    total_minutes_spent: int
    words_learned: int
    scenes_completed: int
    fluency_score: float
    last_active_date: Optional[str] = None  # ISO UTC


class TodayStatsResponse(BaseModel):
    """GET /me/stats/today。"""

    date: str  # YYYY-MM-DD
    target_minutes: int
    completed_minutes: int
    target_conversations: int
    completed_conversations: int

    @computed_field
    @property
    def progress_percent(self) -> int:
        if self.target_minutes <= 0:
            return 0
        return min(100, int(self.completed_minutes / self.target_minutes * 100))

    @computed_field
    @property
    def is_completed(self) -> bool:
        return self.completed_minutes >= self.target_minutes


class CalendarDayItem(BaseModel):
    """单日数据。"""

    date: str  # YYYY-MM-DD
    active: bool
    conversation_count: int


class StatsCalendarResponse(BaseModel):
    """GET /me/stats/calendar。"""

    weeks: int
    days: list[CalendarDayItem]


class FluencyResponse(BaseModel):
    """GET /me/stats/fluency。"""

    pronunciation: float
    vocabulary: float
    grammar: float
    fluency: float
    listening: float
    overall: float


class RecentWordItem(BaseModel):
    """最近单词。"""

    word: str
    first_seen_at: datetime
    conversation_id: Optional[UUID] = None


class RecentWordsResponse(BaseModel):
    """GET /me/stats/recent-words。"""

    words: list[RecentWordItem]


class DailyGoalResponse(BaseModel):
    """GET/PATCH /me/preferences/daily-goal。"""

    target_minutes: int
    updated_at: datetime


class UserLevelResponse(BaseModel):
    """GET /me/preferences/level。"""

    level: str
    native_language: str


class SceneRecommendationResponse(BaseModel):
    """GET /me/recommendations/scene。"""

    scene_id: UUID
    title: str
    title_en: str
    category: str
    difficulty: str
    estimated_minutes: int
    key_phrases: list[str] = Field(default_factory=list)
    objectives: list[str] = Field(default_factory=list)
    reason: str
    character_id: Optional[UUID] = None
    character_name: Optional[str] = None
    character_avatar: Optional[str] = None


class ConversationSummaryItem(BaseModel):
    """对话摘要(列表用)。"""

    id: UUID
    scene_id: UUID
    scene_title: str
    character_name: str
    character_avatar: Optional[str] = None
    duration_minutes: int
    message_count: int
    fluency_score: Optional[float] = None
    started_at: datetime
    updated_at: datetime


class ConversationsListResponse(BaseModel):
    """GET /me/conversations + /me/recent/conversations。"""

    total: int
    conversations: list[ConversationSummaryItem]


class LearnedWordResponse(BaseModel):
    """POST /me/learned-words 响应。"""

    id: UUID
    word: str
    translation: Optional[str]
    mastery_level: int
    learned_at: datetime


class DeleteAccountResponse(BaseModel):
    """POST /me/delete。"""

    message: str
