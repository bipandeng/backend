"""Phase 1 e2e 集成测试 - 验证完整用户流程。"""

import uuid

import pytest
from fastapi.testclient import TestClient


def test_full_flow_stats_summary(client: TestClient, populated_user: uuid.UUID, auth_headers: dict):
    """有数据的用户调用 summary → 返回非零值。"""
    resp = client.get("/api/v1/me/stats/summary", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_conversations"] >= 5
    assert data["words_learned"] >= 3
    assert data["current_streak"] >= 1


def test_full_flow_today_stats(client: TestClient, populated_user: uuid.UUID, auth_headers: dict):
    """今日统计应反映最新数据。"""
    resp = client.get("/api/v1/me/stats/today", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["target_minutes"] == 15  # 默认
    assert data["completed_minutes"] >= 10  # 今天有 1 条对话


def test_full_flow_calendar(client: TestClient, populated_user: uuid.UUID, auth_headers: dict):
    """日历应显示 5 天活跃。"""
    resp = client.get("/api/v1/me/stats/calendar?weeks=2", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    active_days = [d for d in data["days"] if d["active"]]
    assert len(active_days) == 5  # 5 天活跃


def test_full_flow_update_and_get_daily_goal(client: TestClient, stats_user: uuid.UUID, auth_headers: dict):
    """更新 daily goal → GET 应返回新值。"""
    # 更新
    resp = client.patch(
        "/api/v1/me/preferences/daily-goal",
        json={"target_minutes": 45},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    assert resp.json()["target_minutes"] == 45

    # 获取
    resp = client.get("/api/v1/me/preferences/daily-goal", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["target_minutes"] == 45


def test_full_flow_add_learned_word(client: TestClient, stats_user: uuid.UUID, auth_headers: dict):
    """添加生词 → 查询应包含。"""
    resp = client.post(
        "/api/v1/me/learned-words",
        json={"word": "newword", "translation": "新词"},
        headers=auth_headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["word"] == "newword"
    assert data["mastery_level"] == 0

    # 查询最近单词
    resp = client.get("/api/v1/me/stats/recent-words?limit=10", headers=auth_headers)
    assert resp.status_code == 200
    words = [w["word"] for w in resp.json()["words"]]
    assert "newword" in words
