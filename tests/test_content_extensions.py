"""验证 GET /scenes 和 /characters 返回新字段。"""

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token


@pytest.fixture
def auth_client(client: TestClient):
    import uuid

    user_id = uuid.uuid4()
    token = create_access_token(user_id)
    client.headers["Authorization"] = f"Bearer {token}"
    return client


def test_get_scenes_has_new_fields(auth_client):
    r = auth_client.get("/api/v1/scenes")
    assert r.status_code == 200
    scenes = r.json()
    # routes.py 返回 list[SceneResponse] 直接作为列表
    if scenes:
        s = scenes[0]
        assert "is_user_created" in s
        assert s["is_user_created"] is False
        assert "created_by" in s
        assert s["created_by"] is None


def test_get_characters_has_new_fields(auth_client):
    r = auth_client.get("/api/v1/characters")
    assert r.status_code == 200
    chars = r.json()
    # routes.py 返回 list[CharacterResponse] 直接作为列表
    if chars:
        c = chars[0]
        assert "is_user_created" in c
        assert c["is_user_created"] is False
        assert "is_user_creatable" in c
        assert c["is_user_creatable"] is True
        assert "created_by" in c
        assert c["created_by"] is None
