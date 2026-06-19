"""Phase 3 端到端流程测试。"""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token


@pytest.fixture
def auth_client(client: TestClient):
    user_id = uuid.uuid4()
    token = create_access_token(user_id)
    client.headers["Authorization"] = f"Bearer {token}"
    return client


def test_phase3_full_flow(auth_client):
    """Phase 3 完整流程：注册 → 设提醒 → 收藏 → 下载 → 获取等级 → 注销。"""
    # 1. 获取二维码
    r = auth_client.get("/api/v1/me/qrcode")
    assert r.status_code == 200
    assert "qr_code_base64" in r.json()

    # 2. 设置提醒
    r = auth_client.patch(
        "/api/v1/me/preferences/reminder",
        json={"enabled": True, "hour": 20, "minute": 30},
    )
    assert r.status_code == 200
    assert r.json()["enabled"] is True
    assert r.json()["hour"] == 20

    # 3. 获取提醒设置
    r = auth_client.get("/api/v1/me/preferences/reminder")
    assert r.json()["enabled"] is True
    assert r.json()["hour"] == 20

    # 4. 收藏角色
    fake_char_id = uuid.uuid4()
    r = auth_client.post(f"/api/v1/me/favorites/characters/{fake_char_id}")
    assert r.json()["favorited"] is True

    # 5. 列出收藏的角色
    r = auth_client.get("/api/v1/me/favorites/characters")
    assert r.json()["total"] == 1

    # 6. 取消收藏
    r = auth_client.post(f"/api/v1/me/favorites/characters/{fake_char_id}")
    assert r.json()["favorited"] is False

    # 7. 下载场景
    fake_scene_id = uuid.uuid4()
    r = auth_client.post(
        f"/api/v1/me/downloads/scenes/{fake_scene_id}",
        json={"size_kb": 150},
    )
    assert r.status_code == 201

    # 8. 列出下载
    r = auth_client.get("/api/v1/me/downloads/scenes")
    assert r.json()["total"] == 1

    # 9. 删除下载
    r = auth_client.delete(f"/api/v1/me/downloads/scenes/{fake_scene_id}")
    assert r.status_code == 204

    # 10. 获取等级
    r = auth_client.get("/api/v1/me/level")
    assert r.status_code == 200
    assert "current_level" in r.json()
    assert r.json()["current_level"] == "beginner"  # 新注册用户应该是 beginner

    # 11. 注销账号
    r = auth_client.delete("/api/v1/me")
    assert r.status_code == 204

    # 12. 注销后调用其他接口应返回 401
    r = auth_client.get("/api/v1/me/qrcode")
    assert r.status_code == 401
