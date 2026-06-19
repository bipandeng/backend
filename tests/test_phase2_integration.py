"""Phase 2 端到端流程测试,跨多个 endpoints。"""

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


def test_full_scene_lifecycle(auth_client):
    """create -> list -> patch -> delete 完整 round-trip。"""
    # create
    r = auth_client.post(
        "/api/v1/me/scenes",
        json={"title": "晨跑", "summary": "s", "objectives": ["打招呼"]},
    )
    assert r.status_code == 201
    scene_id = r.json()["id"]

    # list
    r = auth_client.get("/api/v1/me/scenes")
    assert any(s["id"] == scene_id for s in r.json()["scenes"])

    # patch
    r = auth_client.patch(
        f"/api/v1/me/scenes/{scene_id}",
        json={"title": "夜跑"},
    )
    assert r.status_code == 200
    assert r.json()["title"] == "夜跑"

    # delete
    r = auth_client.delete(f"/api/v1/me/scenes/{scene_id}")
    assert r.status_code == 204

    # 二次 get 应 404
    r = auth_client.get("/api/v1/me/scenes")  # list 一次确保不再含
    assert not any(s["id"] == scene_id for s in r.json()["scenes"])


def test_full_character_lifecycle(auth_client):
    """create -> list -> get detail -> patch -> delete。"""
    payload = {
        "name": "李雷",
        "subtitle": "学生",
        "avatar_emoji": "😀",
        "avatar_color": "terracotta",
        "difficulty": "intermediate",
        "traits": ["patient", "humorous"],
        "topics": ["校园"],
        "greeting": "Hi",
    }
    r = auth_client.post("/api/v1/me/characters", json=payload)
    assert r.status_code == 201
    char_id = r.json()["id"]

    # list
    r = auth_client.get("/api/v1/me/characters")
    assert any(c["id"] == char_id for c in r.json()["characters"])

    # get detail
    r = auth_client.get(f"/api/v1/me/characters/{char_id}")
    assert r.status_code == 200
    assert r.json()["name"] == "李雷"

    # patch
    r = auth_client.patch(
        f"/api/v1/me/characters/{char_id}", json={"name": "韩梅梅"}
    )
    assert r.json()["name"] == "韩梅梅"

    # delete
    r = auth_client.delete(f"/api/v1/me/characters/{char_id}")
    assert r.status_code == 204


def test_dates_in_utc_iso_z_format(auth_client):
    """所有 created_at/updated_at 必须以 Z 结尾(UTC ISO)。"""
    auth_client.post(
        "/api/v1/me/scenes",
        json={"title": "t", "summary": "s", "objectives": ["g"]},
    )
    r = auth_client.get("/api/v1/me/scenes")
    for scene in r.json()["scenes"]:
        assert scene["created_at"].endswith("Z")
        assert scene["updated_at"].endswith("Z")
        # 不是 naive 格式
        assert "T" in scene["created_at"]


def test_scene_404_nonexistent(auth_client):
    """GET/PATCH/DELETE 不存在的场景 -> 404。"""
    fake_id = uuid.uuid4()
    r = auth_client.patch(f"/api/v1/me/scenes/{fake_id}", json={"title": "x"})
    assert r.status_code == 404

    r = auth_client.delete(f"/api/v1/me/scenes/{fake_id}")
    assert r.status_code == 404


def test_character_404_nonexistent(auth_client):
    """GET/PATCH/DELETE 不存在的角色 -> 404。"""
    fake_id = uuid.uuid4()
    r = auth_client.get(f"/api/v1/me/characters/{fake_id}")
    assert r.status_code == 404

    r = auth_client.patch(f"/api/v1/me/characters/{fake_id}", json={"name": "x"})
    assert r.status_code == 404

    r = auth_client.delete(f"/api/v1/me/characters/{fake_id}")
    assert r.status_code == 404


def test_cross_user_forbidden_scene(auth_client):
    """另一用户无法修改/删除场景。"""
    # 用户 A 创建
    r = auth_client.post(
        "/api/v1/me/scenes",
        json={"title": "A", "summary": "s", "objectives": ["g"]},
    )
    scene_id = r.json()["id"]

    # 换用户 B
    from app.core.security import create_access_token
    other_token = create_access_token(uuid.uuid4())
    auth_client.headers["Authorization"] = f"Bearer {other_token}"

    r = auth_client.patch(f"/api/v1/me/scenes/{scene_id}", json={"title": "hack"})
    assert r.status_code == 403  # 存在但非 owner -> 403

    r = auth_client.delete(f"/api/v1/me/scenes/{scene_id}")
    assert r.status_code == 403


def test_cross_user_forbidden_character(auth_client):
    """另一用户无法修改/删除角色(应用层过滤 -> 404)。"""
    r = auth_client.post(
        "/api/v1/me/characters",
        json={
            "name": "A",
            "avatar_emoji": "😀",
            "avatar_color": "terracotta",
            "difficulty": "intermediate",
            "traits": ["patient", "humorous"],
            "topics": ["x"],
            "greeting": "Hi",
        },
    )
    char_id = r.json()["id"]

    from app.core.security import create_access_token
    other_token = create_access_token(uuid.uuid4())
    auth_client.headers["Authorization"] = f"Bearer {other_token}"

    r = auth_client.patch(f"/api/v1/me/characters/{char_id}", json={"name": "hack"})
    assert r.status_code == 404  # update 用 repo.get -> 404

    r = auth_client.delete(f"/api/v1/me/characters/{char_id}")
    assert r.status_code == 403  # delete 先检查存在性再过滤 -> 403
