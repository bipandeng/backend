"""Phase 4 端到端流程测试。"""

import uuid
import asyncio

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token


def _create_user(user_id: uuid.UUID):
    """在全局数据库中创建测试用户。"""
    from app.database import async_session_factory
    from app.modules.user.models import User

    async def _create():
        async with async_session_factory() as session:
            user = User(
                id=user_id,
                email=f"test-{user_id}@example.com",
                display_name=f"Test User {str(user_id)[:8]}",
                password_hash="dummy_hash",
            )
            session.add(user)
            await session.commit()

    asyncio.run(_create())


@pytest.fixture
def auth_client_a(client: TestClient):
    """用户 A 的认证客户端。"""
    user_id = uuid.uuid4()
    token = create_access_token(user_id)
    _create_user(user_id)
    headers = {"Authorization": f"Bearer {token}"}
    return client, user_id, headers


@pytest.fixture
def auth_client_b(client: TestClient):
    """用户 B 的认证客户端。"""
    user_id = uuid.uuid4()
    token = create_access_token(user_id)
    _create_user(user_id)
    headers = {"Authorization": f"Bearer {token}"}
    return client, user_id, headers


def test_phase4_full_flow(auth_client_a, auth_client_b):
    """Phase 4 完整流程：A 和 B 注册 → A 申请 → B 接受 → 互为好友 → 查看主页 → 删除好友。"""
    client_a, user_a, headers_a = auth_client_a
    client_b, user_b, headers_b = auth_client_b

    # 1. A 给 B 发送好友请求
    r = client_a.post(
        f"/api/v1/me/friends/requests/{user_b}",
        json={"message": "Hi, let's practice together!"},
        headers=headers_a,
    )
    assert r.status_code == 201
    request_id = r.json()["request_id"]

    # 2. B 查看入站请求
    r = client_b.get("/api/v1/me/friends/requests?status=pending", headers=headers_b)
    assert r.status_code == 200
    requests = r.json()["requests"]
    assert len(requests) == 1
    assert requests[0]["request_id"] == request_id

    # 3. B 接受请求
    r = client_b.post(f"/api/v1/me/friends/requests/{request_id}/accept", headers=headers_b)
    assert r.status_code == 200
    assert r.json()["status"] == "accepted"

    # 4. A 查看好友列表
    r = client_a.get("/api/v1/me/friends", headers=headers_a)
    assert r.status_code == 200
    friends = r.json()["friends"]
    assert len(friends) == 1
    assert friends[0]["user_id"] == str(user_b)

    # 5. B 查看好友列表
    r = client_b.get("/api/v1/me/friends", headers=headers_b)
    assert r.status_code == 200
    friends = r.json()["friends"]
    assert len(friends) == 1
    assert friends[0]["user_id"] == str(user_a)

    # 6. A 查看 B 的公开主页
    r = client_a.get(f"/api/v1/users/{user_b}", headers=headers_a)
    assert r.status_code == 200
    profile = r.json()
    assert profile["user_id"] == str(user_b)
    assert profile["relationship"] == "friend"
    assert profile["friends_count"] == 1

    # 7. B 查看自己的公开主页 → 404
    r = client_b.get(f"/api/v1/users/{user_b}", headers=headers_b)
    assert r.status_code == 404

    # 8. A 删除 B 为好友
    r = client_a.delete(f"/api/v1/me/friends/{user_b}", headers=headers_a)
    assert r.status_code == 204

    # 9. 双方好友列表应为空
    r = client_a.get("/api/v1/me/friends", headers=headers_a)
    assert r.json()["total"] == 0

    r = client_b.get("/api/v1/me/friends", headers=headers_b)
    assert r.json()["total"] == 0

    # 10. A 再次查看 B 的主页，relationship 应为 none
    r = client_a.get(f"/api/v1/users/{user_b}", headers=headers_a)
    assert r.status_code == 200
    assert r.json()["relationship"] == "none"
