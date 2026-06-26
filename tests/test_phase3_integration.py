"""Phase 3 端到端流程测试。"""

import uuid
import asyncio

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token


@pytest.fixture
def auth_client(client: TestClient):
    user_id = uuid.uuid4()
    token = create_access_token(user_id)

    # 创建用户
    from app.database import async_session_factory
    from app.modules.user.models import User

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


def test_phase3_full_flow(auth_client):
    """Phase 3 完整流程：注册 → 设提醒 → 收藏 → 下载 → 获取等级 → 注销。"""
    # 0. 先创建一个真实的角色和场景（用于收藏/下载）
    from app.database import async_session_factory
    from app.modules.content.models import Character, Scene
    import asyncio

    char_id = uuid.uuid4()
    scene_id = uuid.uuid4()

    async def create_content():
        async with async_session_factory() as session:
            char = Character(
                id=char_id,
                name="Test Char",
                subtitle="Test",
                origin="Test",
                accent="Test",
                difficulty="beginner",
                bio="test bio",
                greeting="Hi",
                is_active=True,
            )
            session.add(char)
            scene = Scene(
                id=scene_id,
                title="Test Scene",
                title_en="Test",
                category="test",
                difficulty="beginner",
                summary="test",
                estimated_minutes=10,
                is_active=True,
            )
            session.add(scene)
            await session.commit()

    asyncio.run(create_content())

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

    # 3. 获取提醒设置
    r = auth_client.get("/api/v1/me/preferences/reminder")
    assert r.json()["enabled"] is True

    # 4. 收藏角色
    r = auth_client.post(f"/api/v1/me/favorites/characters/{char_id}")
    assert r.json()["favorited"] is True

    # 5. 列出收藏的角色
    r = auth_client.get("/api/v1/me/favorites/characters")
    assert r.json()["total"] == 1

    # 6. 取消收藏
    r = auth_client.post(f"/api/v1/me/favorites/characters/{char_id}")
    assert r.json()["favorited"] is False

    # 7. 下载场景
    r = auth_client.post(
        f"/api/v1/me/downloads/scenes/{scene_id}",
        json={"size_kb": 150},
    )
    assert r.status_code == 201

    # 8. 列出下载
    r = auth_client.get("/api/v1/me/downloads/scenes")
    assert r.json()["total"] == 1

    # 9. 删除下载
    r = auth_client.delete(f"/api/v1/me/downloads/scenes/{scene_id}")
    assert r.status_code == 204

    # 10. 获取等级
    r = auth_client.get("/api/v1/me/level")
    assert r.status_code == 200
    assert r.json()["current_level"] == "beginner"

    # 11. 注销账号
    r = auth_client.delete("/api/v1/me")
    assert r.status_code == 204
