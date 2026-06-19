"""学习统计 + 每日目标模型。"""

from datetime import date as date_type
from app.core.datetime_utils import now_naive
from datetime import datetime
from app.core.datetime_utils import now_naive
from uuid import UUID, uuid4

from sqlmodel import Field, SQLModel


class UserStats(SQLModel, table=True):
    """用户学习统计(连续天数、对话次数、学习时长等)。"""

    __tablename__ = "user_stats"

    user_id: UUID = Field(foreign_key="users.id", primary_key=True)

    current_streak: int = Field(default=0)
    longest_streak: int = Field(default=0)
    total_conversations: int = Field(default=0)
    total_minutes_spent: int = Field(default=0)
    words_learned: int = Field(default=0)
    scenes_completed: int = Field(default=0)
    fluency_score: int = Field(default=0)

    last_active_date: date_type | None = Field(default=None)
    updated_at: datetime = Field(default_factory=now_naive)


class DailyGoal(SQLModel, table=True):
    """每日学习目标(分钟数 + 对话数)。"""

    __tablename__ = "daily_goals"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="users.id", index=True)
    date: date_type

    target_minutes: int = Field(default=15)
    completed_minutes: int = Field(default=0)
    target_conversations: int = Field(default=3)
    completed_conversations: int = Field(default=0)