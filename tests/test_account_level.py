"""等级计算单元测试。"""

from app.modules.account.level import calculate_level


def test_level_beginner_0_conversations():
    """0 对话 → beginner，进度 0%。"""
    result = calculate_level(conversations=0, scenes_completed=0, total_minutes=0)
    assert result.current_level == "beginner"
    assert result.next_level == "intermediate"
    assert result.progress_percent == 0
    assert result.criteria.conversations == 0


def test_level_beginner_9_conversations():
    """9 对话 → beginner，进度 90%。"""
    result = calculate_level(conversations=9, scenes_completed=0, total_minutes=0)
    assert result.current_level == "beginner"
    assert result.next_level == "intermediate"
    assert result.progress_percent == 90


def test_level_intermediate_10_conversations():
    """10 对话 → intermediate，进度 0%。"""
    result = calculate_level(conversations=10, scenes_completed=5, total_minutes=30)
    assert result.current_level == "intermediate"
    assert result.next_level == "advanced"
    assert result.progress_percent == 0
    assert result.criteria.scenes_completed == 5
    assert result.criteria.total_minutes == 30


def test_level_intermediate_29_conversations():
    """29 对话 → intermediate，进度 95%。"""
    result = calculate_level(conversations=29, scenes_completed=0, total_minutes=0)
    assert result.current_level == "intermediate"
    assert result.next_level == "advanced"
    assert result.progress_percent == 95


def test_level_advanced_30_conversations():
    """30 对话 → advanced，进度 0%。"""
    result = calculate_level(conversations=30, scenes_completed=0, total_minutes=0)
    assert result.current_level == "advanced"
    assert result.next_level == "native"
    assert result.progress_percent == 0


def test_level_advanced_80_conversations():
    """80 对话 → native，进度 100%（已达最高）。"""
    result = calculate_level(conversations=80, scenes_completed=0, total_minutes=0)
    assert result.current_level == "native"
    assert result.next_level is None
    assert result.progress_percent == 100


def test_level_native_100_conversations():
    """100 对话 → native，进度 100%。"""
    result = calculate_level(conversations=100, scenes_completed=0, total_minutes=0)
    assert result.current_level == "native"
    assert result.next_level is None
    assert result.progress_percent == 100


def test_level_criteria_thresholds():
    """验证阈值字典结构。"""
    result = calculate_level(conversations=0, scenes_completed=0, total_minutes=0)
    assert "beginner" in result.criteria.thresholds
    assert "intermediate" in result.criteria.thresholds
    assert "advanced" in result.criteria.thresholds
    assert "native" in result.criteria.thresholds
    assert result.criteria.thresholds["beginner"]["min_conversations"] == 0
    assert result.criteria.thresholds["intermediate"]["min_conversations"] == 10
    assert result.criteria.thresholds["advanced"]["min_conversations"] == 30
    assert result.criteria.thresholds["native"]["min_conversations"] == 80
