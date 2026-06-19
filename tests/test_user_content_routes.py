"""HTTP 集成测试 — 场景 4 endpoints (GET/POST/PATCH/DELETE /api/v1/me/scenes)。"""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token


@pytest.fixture
def client_with_user(client: TestClient, current_user_id: uuid.UUID) -> TestClient:
    """提供带 Authorization header 的 client。"""
    token = create_access_token(current_user_id)
    client.headers["Authorization"] = f"Bearer {token}"
    return client


def test_post_scene_201(client_with_user: TestClient):
    payload = {"title": "Test", "summary": "summary", "objectives": ["goal"]}
    r = client_with_user.post("/api/v1/me/scenes", json=payload)
    assert r.status_code == 201
    body = r.json()
    assert body["title"] == "Test"
    assert "id" in body
    assert body["created_at"].endswith("Z")


def test_post_scene_422_missing_title(client_with_user: TestClient):
    payload = {"summary": "summary", "objectives": ["goal"]}
    r = client_with_user.post("/api/v1/me/scenes", json=payload)
    assert r.status_code == 422


def test_get_scenes_empty(client_with_user: TestClient):
    r = client_with_user.get("/api/v1/me/scenes")
    assert r.status_code == 200
    assert r.json() == {"scenes": []}


def test_patch_scene_other_user_returns_403(
    client: TestClient,
    client_with_user: TestClient,
    current_user_id: uuid.UUID,
):
    """用户 A 创建场景, B 用另一 token PATCH -> 403(应用层过滤看不到)。"""
    # 1. 用户 A 创建场景
    r1 = client_with_user.post(
        "/api/v1/me/scenes",
        json={"title": "A", "summary": "s", "objectives": ["g"]},
    )
    scene_id = r1.json()["id"]

    # 2. 另一用户登录拿 token
    other_user_id = uuid.uuid4()
    other_token = create_access_token(other_user_id)
    client.headers["Authorization"] = f"Bearer {other_token}"

    # 3. 用 B 的 token PATCH
    r2 = client.patch(
        f"/api/v1/me/scenes/{scene_id}",
        json={"title": "hacked"},
    )
    assert r2.status_code == 403  # 非 owner -> 403


def test_delete_scene_204(client_with_user: TestClient):
    r1 = client_with_user.post(
        "/api/v1/me/scenes",
        json={"title": "t", "summary": "s", "objectives": ["g"]},
    )
    scene_id = r1.json()["id"]
    r2 = client_with_user.delete(f"/api/v1/me/scenes/{scene_id}")
    assert r2.status_code == 204
    # 再 GET 列表不应包含该场景
    r3 = client_with_user.get("/api/v1/me/scenes")
    assert not any(s["id"] == scene_id for s in r3.json()["scenes"])


def test_patch_scene_nonexistent_returns_404(client_with_user: TestClient):
    """PATCH 不存在的场景 -> 404。"""
    r = client_with_user.patch(
        "/api/v1/me/scenes/00000000-0000-0000-0000-000000000000",
        json={"title": "hack"},
    )
    assert r.status_code == 404


def test_delete_scene_nonexistent_returns_404(client_with_user: TestClient):
    """DELETE 不存在的场景 -> 404。"""
    r = client_with_user.delete("/api/v1/me/scenes/00000000-0000-0000-0000-000000000000")
    assert r.status_code == 404
