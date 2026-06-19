from datetime import datetime

from app.core.datetime_utils import datetime_to_utc_iso, now, now_naive


def test_to_utc_iso_formats_correctly():
    """UTC+8 早上 10 点 → UTC 早上 2 点 + Z 后缀"""
    naive_utc8 = datetime(2026, 6, 19, 10, 0, 0)
    result = datetime_to_utc_iso(naive_utc8)
    assert result == "2026-06-19T02:00:00Z"


def test_to_utc_iso_handles_midnight():
    """UTC+8 0 点 → 前一天 UTC 16 点"""
    naive_utc8 = datetime(2026, 6, 19, 0, 0, 0)
    result = datetime_to_utc_iso(naive_utc8)
    assert result == "2026-06-18T16:00:00Z"


def test_to_utc_iso_preserves_seconds():
    """秒级精度保留"""
    naive_utc8 = datetime(2026, 6, 19, 8, 30, 45)
    result = datetime_to_utc_iso(naive_utc8)
    assert result == "2026-06-19T00:30:45Z"


def test_now_naive_still_works():
    """now_naive() 不被破坏"""
    result = now_naive()
    assert isinstance(result, datetime)
    assert result.tzinfo is None


def test_now_returns_tz_aware():
    """now() 返回带时区信息的 UTC+8 时间"""
    result = now()
    assert isinstance(result, datetime)
    assert result.tzinfo is not None
