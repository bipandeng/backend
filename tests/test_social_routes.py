"""社交系统路由集成测试。"""

import uuid
import asyncio

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token


def _create_user_via_api(user_id: uuid.UUID):
    """通过数据库创建用户（确保表已存在）。"""
    from app.database import async_session_factory
    from app.modules.user.models import User

    async def create_user():
        async with async_session_factory() as session:
            from sqlalchemy import select
            result = await session.execute(select(User).where(User.id == user_id))
            if result.scalar_one_or_none() is None:
                user = User(
                    id=user_id,
                    email=f"test-{user_id}@example.com",
                    display_name=f"Test User {str(user_id)[:8]}",
                    password_hash="dummy_hash",
                )
                session.add(user)
                await session.commit()

    asyncio.run(create_user())


@pytest.fixture
def auth_client_a(client: TestClient):
    """用户 A 的认证客户端。"""
    user_id = uuid.uuid4()
    token = create_access_token(user_id)
    _create_user_via_api(user_id)
    headers = {"Authorization": f"Bearer {token}"}
    return client, user_id, headers


@pytest.fixture
def auth_client_b(client: TestClient):
    """用户 B 的认证客户端。"""
    user_id = uuid.uuid4()
    token = create_access_token(user_id)
    _create_user_via_api(user_id)
    headers = {"Authorization": f"Bearer {token}"}
    return client, user_id, headers


def test_list_friends_empty(auth_client_a):
    """GET /me/friends 空列表。"""
    client, _, headers = auth_client_a
    r = client.get("/api/v1/me/friends", headers=headers)
    assert r.status_code == 200
    data = r.json()
    assert data["friends"] == []
    assert data["total"] == 0


def test_send_friend_request(auth_client_a, auth_client_b):
    """POST /me/friends/requests/{user_id} 发送好友请求。"""
    client_a, user_a, headers_a = auth_client_a
    _, user_b, _ = auth_client_b

    r = client_a.post(
        f"/api/v1/me/friends/requests/{user_b}",
        json={"message": "Hi, let's practice together!"},
        headers=headers_a,
    )
    assert r.status_code == 201
    data = r.json()
    assert data["from_user_id"] == str(user_a)
    assert data["status"] == "pending"
    assert "request_id" in data


def test_send_friend_request_to_self(auth_client_a):
    """POST /me/friends/requests/{self_id} → 403。"""
    client_a, user_a, headers_a = auth_client_a

    r = client_a.post(
        f"/api/v1/me/friends/requests/{user_a}",
        json={"message": "Hi"},
        headers=headers_a,
    )
    assert r.status_code == 403


def test_accept_friend_request(auth_client_a, auth_client_b):
    """POST /me/friends/requests/{id}/accept 接受请求。"""
    client_a, user_a, headers_a = auth_client_a
    client_b, user_b, headers_b = auth_client_b

    # A 发给 B
    r = client_a.post(
        f"/api/v1/me/friends/requests/{user_b}",
        json={"message": "Hi"},
        headers=headers_a,
    )
    request_id = r.json()["request_id"]

    # B 接受
    r = client_b.post(
        f"/api/v1/me/friends/requests/{request_id}/accept",
        headers=headers_b,
    )
    assert r.status_code == 200
    assert r.json()["status"] == "accepted"

    # 双方好友列表应有对方
    r = client_a.get("/api/v1/me/friends", headers=headers_a)
    assert r.json()["total"] == 1

    r = client_b.get("/api/v1/me/friends", headers=headers_b)
    assert r.json()["total"] == 1


def test_reject_friend_request(auth_client_a, auth_client_b):
    """POST /me/friends/requests/{id}/reject 拒绝请求。"""
    client_a, user_a, headers_a = auth_client_a
    client_b, user_b, headers_b = auth_client_b

    r = client_a.post(
        f"/api/v1/me/friends/requests/{user_b}",
        json={},
        headers=headers_a,
    )
    request_id = r.json()["request_id"]

    r = client_b.post(
        f"/api/v1/me/friends/requests/{request_id}/reject",
        headers=headers_b,
    )
    assert r.status_code == 200
    assert r.json()["status"] == "rejected"


def test_cancel_friend_request(auth_client_a, auth_client_b):
    """POST /me/friends/requests/{id}/cancel 取消请求。"""
    client_a, user_a, headers_a = auth_client_a
    _, user_b, _ = auth_client_b

    r = client_a.post(
        f"/api/v1/me/friends/requests/{user_b}",
        json={},
        headers=headers_a,
    )
    request_id = r.json()["request_id"]

    r = client_a.post(
        f"/api/v1/me/friends/requests/{request_id}/cancel",
        headers=headers_a,
    )
    assert r.status_code == 200
    assert r.json()["status"] == "cancelled"


def test_delete_friend(auth_client_a, auth_client_b):
    """DELETE /me/friends/{user_id} 删除好友。"""
    client_a, user_a, headers_a = auth_client_a
    client_b, user_b, headers_b = auth_client_b

    # 先成为好友
    r = client_a.post(
        f"/api/v1/me/friends/requests/{user_b}",
        json={},
        headers=headers_a,
    )
    request_id = r.json()["request_id"]
    client_b.post(
        f"/api/v1/me/friends/requests/{request_id}/accept",
        headers=headers_b,
    )

    # 删除好友
    r = client_a.delete(f"/api/v1/me/friends/{user_b}", headers=headers_a)
    assert r.status_code == 204

    # 双方好友列表应为空
    r = client_a.get("/api/v1/me/friends", headers=headers_a)
    assert r.json()["total"] == 0

    r = client_b.get("/api/v1/me/friends", headers=headers_b)
    assert r.json()["total"] == 0


def test_get_public_profile_self(auth_client_a):
    """GET /users/{self_id} → 404（不能查看自己）。"""
    client_a, user_a, headers_a = auth_client_a

    r = client_a.get(f"/api/v1/users/{user_a}", headers=headers_a)
    assert r.status_code == 404


def test_get_public_profile_other(auth_client_a, auth_client_b):
    """GET /users/{other_id} 返回公开主页。"""
    client_a, user_a, headers_a = auth_client_a
    _, user_b, _ = auth_client_b

    r = client_a.get(f"/api/v1/users/{user_b}", headers=headers_a)
    assert r.status_code == 200
    data = r.json()
    assert data["user_id"] == str(user_b)
    assert "display_name" in data
    assert "relationship" in data
    assert data["relationship"] == "none"


def test_search_users(auth_client_a, auth_client_b):
    """GET /users/search?q=... 搜索用户。"""
    client_a, _, headers_a = auth_client_a

    r = client_a.get("/api/v1/users/search?q=Test", headers=headers_a)
    if r.status_code != 200:
        print(f"Response: {r.json()}")
    assert r.status_code == 200
    data = r.json()
    assert "users" in data


def test_search_users_short_query(auth_client_a):
    """GET /users/search?q=A → 422（搜索词太短）。"""
    client_a, _, headers_a = auth_client_a

    r = client_a.get("/api/v1/users/search?q=A", headers=headers_a)
    assert r.status_code == 422
