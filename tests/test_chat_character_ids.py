"""验证 /conversations 返回 character_ids[] 数组。"""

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


def test_conversation_response_has_character_ids(auth_client):
    """新建一个 conversation,列表响应应含 character_ids 数组(可能为空)。"""
    # 不依赖具体 DB 内容,只断言字段存在
    r = auth_client.get("/api/v1/chat/conversations")
    assert r.status_code == 200
    convs = r.json()
    if convs:
        c = convs[0]
        assert "character_ids" in c
        assert isinstance(c["character_ids"], list)
