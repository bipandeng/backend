"""等级计算纯函数（Phase 3）。"""

from typing import Literal

from app.modules.account.schemas import LevelCriteria, LevelResponse

# 等级阈值：(最低对话数, 等级名称)
THRESHOLDS = [
    (0, "beginner"),
    (10, "intermediate"),
    (30, "advanced"),
    (80, "native"),
]

# 阈值字典（供 API 返回）
THRESHOLDS_DICT = {
    "beginner": {"min_conversations": 0},
    "intermediate": {"min_conversations": 10},
    "advanced": {"min_conversations": 30},
    "native": {"min_conversations": 80},
}


def calculate_level(
    conversations: int,
    scenes_completed: int,
    total_minutes: int,
) -> LevelResponse:
    """根据对话数计算用户等级。

    Args:
        conversations: 总对话数
        scenes_completed: 完成的场景数（仅展示用）
        total_minutes: 总学习时长（分钟，仅展示用）

    Returns:
        LevelResponse: 包含当前等级、下一等级、进度百分比、计算依据
    """
    # 找出当前等级（满足阈值的最高档）
    current_idx = 0
    for idx, (min_conv, _) in enumerate(THRESHOLDS):
        if conversations >= min_conv:
            current_idx = idx

    current_level = THRESHOLDS[current_idx][1]

    # 计算下一等级和进度
    if current_idx + 1 < len(THRESHOLDS):
        next_level = THRESHOLDS[current_idx + 1][1]
        prev_min = THRESHOLDS[current_idx][0]
        next_min = THRESHOLDS[current_idx + 1][0]
        # 进度 = (当前值 - 上一档阈值) / (下一档阈值 - 上一档阈值) * 100
        progress = int((conversations - prev_min) / (next_min - prev_min) * 100)
    else:
        # 已达最高等级
        next_level = None
        progress = 100

    return LevelResponse(
        current_level=current_level,  # type: ignore[arg-type]
        next_level=next_level,  # type: ignore[arg-type]
        progress_percent=progress,
        criteria=LevelCriteria(
            conversations=conversations,
            scenes_completed=scenes_completed,
            total_minutes=total_minutes,
            thresholds=THRESHOLDS_DICT,
        ),
    )
