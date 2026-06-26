"""账户功能路由集成测试。"""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token


@pytest.fixture
def auth_client(client: TestClient):
    """创建测试用户并返回认证客户端。"""
    user_id = uuid.uuid4()
    token = create_access_token(user_id)

    # 创建用户（通过直接数据库操作）
    from app.database import async_session_factory
    from app.modules.user.models import User
    import asyncio

    async def create_user():
        async with async_session_factory() as session:
            user = User(
                id=user_id,
                email=f"test-{user_id}@example.com",
                display_name="Test User",
                password_hash="dummy_hash",
            )
            session.add(user)
            await session.commit()

    asyncio.run(create_user())

    client.headers["Authorization"] = f"Bearer {token}"
    return client


def test_get_qrcode(auth_client):
    """GET /me/qrcode 返回二维码。"""
    r = auth_client.get("/api/v1/me/qrcode")
    assert r.status_code == 200
    data = r.json()
    assert "qr_code_base64" in data
    assert "content" in data
    assert "user_id" in data
    assert "display_name" in data
    assert data["content"].startswith("linguascene://user/")


def test_get_level(auth_client):
    """GET /me/level 返回等级。"""
    r = auth_client.get("/api/v1/me/level")
    assert r.status_code == 200
    data = r.json()
    assert "current_level" in data
    assert "next_level" in data
    assert "progress_percent" in data
    assert "criteria" in data
    assert data["current_level"] in ["beginner", "intermediate", "advanced", "native"]


def test_get_reminder_settings_default(auth_client):
    """GET /me/preferences/reminder 返回默认设置。"""
    r = auth_client.get("/api/v1/me/preferences/reminder")
    assert r.status_code == 200
    data = r.json()
    assert data["enabled"] is False
    assert data["hour"] == 9
    assert data["minute"] == 0


def test_update_reminder_settings(auth_client):
    """PATCH /me/preferences/reminder 更新设置。"""
    r = auth_client.patch(
        "/api/v1/me/preferences/reminder",
        json={"enabled": True, "hour": 20, "minute": 30},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["enabled"] is True
    assert data["hour"] == 20
    assert data["minute"] == 30

    # 再次获取验证已更新
    r = auth_client.get("/api/v1/me/preferences/reminder")
    assert r.json()["enabled"] is True
    assert r.json()["hour"] == 20


def test_update_reminder_settings_invalid_hour(auth_client):
    """PATCH /me/preferences/reminder 无效 hour → 422。"""
    r = auth_client.patch(
        "/api/v1/me/preferences/reminder",
        json={"hour": 25},
    )
    assert r.status_code == 422


def test_list_favorite_characters_empty(auth_client):
    """GET /me/favorites/characters 空列表。"""
    r = auth_client.get("/api/v1/me/favorites/characters")
    assert r.status_code == 200
    data = r.json()
    assert data["characters"] == []
    assert data["total"] == 0


def test_list_favorite_scenes_empty(auth_client):
    """GET /me/favorites/scenes 空列表。"""
    r = auth_client.get("/api/v1/me/favorites/scenes")
    assert r.status_code == 200
    data = r.json()
    assert data["scenes"] == []
    assert data["total"] == 0


def test_toggle_favorite_character(auth_client):
    """POST /me/favorites/characters/{id} 切换收藏。"""
    fake_id = uuid.uuid4()
    # 第一次：添加收藏
    r = auth_client.post(f"/api/v1/me/favorites/characters/{fake_id}")
    assert r.status_code == 200
    assert r.json()["favorited"] is True

    # 第二次：取消收藏
    r = auth_client.post(f"/api/v1/me/favorites/characters/{fake_id}")
    assert r.status_code == 200
    assert r.json()["favorited"] is False


def test_list_downloads_empty(auth_client):
    """GET /me/downloads/scenes 空列表。"""
    r = auth_client.get("/api/v1/me/downloads/scenes")
    assert r.status_code == 200
    data = r.json()
    assert data["downloads"] == []
    assert data["total"] == 0


def test_create_and_delete_download(auth_client):
    """POST + DELETE /me/downloads/scenes/{id}。"""
    fake_id = uuid.uuid4()
    # 创建下载
    r = auth_client.post(
        f"/api/v1/me/downloads/scenes/{fake_id}",
        json={"size_kb": 123},
    )
    assert r.status_code == 201
    data = r.json()
    assert data["scene_id"] == str(fake_id)
    assert data["size_kb"] == 123

    # 列表应有一条
    r = auth_client.get("/api/v1/me/downloads/scenes")
    assert r.json()["total"] == 1

    # 删除
    r = auth_client.delete(f"/api/v1/me/downloads/scenes/{fake_id}")
    assert r.status_code == 204

    # 列表应为空
    r = auth_client.get("/api/v1/me/downloads/scenes")
    assert r.json()["total"] == 0


def test_delete_download_nonexistent(auth_client):
    """DELETE /me/downloads/scenes/{id} 不存在 → 404。"""
    fake_id = uuid.uuid4()
    r = auth_client.delete(f"/api/v1/me/downloads/scenes/{fake_id}")
    assert r.status_code == 404
