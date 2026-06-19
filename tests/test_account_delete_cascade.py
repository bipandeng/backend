"""账号注销级联删除测试。"""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.security import create_access_token
from app.modules.account.models import UserFavoriteCharacter, UserSceneDownload
from app.modules.chat.models import Conversation, Message
from app.modules.social.models import FriendRequest, Friendship
from app.modules.user.models import LearnedWord, User
from app.modules.user_content.models import UserCharacter, UserScene


@pytest.fixture
def auth_client(client: TestClient):
    user_id = uuid.uuid4()
    token = create_access_token(user_id)
    client.headers["Authorization"] = f"Bearer {token}"
    return client


def test_delete_account_cascade(client: TestClient, db_session):
    """DELETE /me 应级联删除所有关联数据。"""
    # 1. 创建用户
    user_id = uuid.uuid4()
    user = User(
        id=user_id,
        email=f"test_{user_id}@example.com",
        display_name="Test User",
        password_hash="hash",
    )
    db_session.add(user)

    # 2. 创建关联数据
    # LearnedWord
    db_session.add(LearnedWord(user_id=user_id, word="test"))

    # Conversation + Message
    conv_id = uuid.uuid4()
    db_session.add(
        Conversation(
            id=conv_id,
            user_id=user_id,
            scene_id=uuid.uuid4(),
            character_id=uuid.uuid4(),
        )
    )
    db_session.add(
        Message(
            id=uuid.uuid4(),
            conversation_id=conv_id,
            sender="user",
            text="hello",
        )
    )

    # UserCharacter
    db_session.add(
        UserCharacter(
            id=uuid.uuid4(),
            user_id=user_id,
            name="Test Char",
            avatar_emoji="😀",
            avatar_color="blue",
            difficulty="beginner",
            greeting="Hi",
        )
    )

    # UserScene
    db_session.add(
        UserScene(
            id=uuid.uuid4(),
            user_id=user_id,
            title="Test Scene",
            summary="summary",
            objectives_json=["obj1"],
        )
    )

    # UserFavoriteCharacter
    db_session.add(UserFavoriteCharacter(user_id=user_id, character_id=uuid.uuid4()))

    # UserSceneDownload
    db_session.add(UserSceneDownload(user_id=user_id, scene_id=uuid.uuid4(), size_kb=100))

    # FriendRequest
    db_session.add(
        FriendRequest(
            from_user_id=user_id,
            to_user_id=uuid.uuid4(),
            status="pending",
        )
    )

    # Friendship
    friend_id = uuid.uuid4()
    db_session.add(Friendship(user_id=user_id, friend_id=friend_id))
    db_session.add(Friendship(user_id=friend_id, friend_id=user_id))

    db_session.commit()

    # 3. 调用 DELETE /me
    token = create_access_token(user_id)
    client.headers["Authorization"] = f"Bearer {token}"
    r = client.delete("/api/v1/me")
    assert r.status_code == 204

    # 4. 验证所有关联数据已删除
    # User 应仍存在但 del_flag=1
    result = db_session.execute(select(User).where(User.id == user_id))
    deleted_user = result.scalar_one_or_none()
    assert deleted_user is not None
    assert deleted_user.del_flag == 1

    # LearnedWord 应为 0
    result = db_session.execute(select(LearnedWord).where(LearnedWord.user_id == user_id))
    assert len(result.scalars().all()) == 0

    # Conversation 应为 0
    result = db_session.execute(select(Conversation).where(Conversation.user_id == user_id))
    assert len(result.scalars().all()) == 0

    # Message 应为 0
    result = db_session.execute(select(Message).where(Message.conversation_id == conv_id))
    assert len(result.scalars().all()) == 0

    # UserCharacter 应为 0
    result = db_session.execute(select(UserCharacter).where(UserCharacter.user_id == user_id))
    assert len(result.scalars().all()) == 0

    # UserScene 应为 0
    result = db_session.execute(select(UserScene).where(UserScene.user_id == user_id))
    assert len(result.scalars().all()) == 0

    # UserFavoriteCharacter 应为 0
    result = db_session.execute(
        select(UserFavoriteCharacter).where(UserFavoriteCharacter.user_id == user_id)
    )
    assert len(result.scalars().all()) == 0

    # UserSceneDownload 应为 0
    result = db_session.execute(
        select(UserSceneDownload).where(UserSceneDownload.user_id == user_id)
    )
    assert len(result.scalars().all()) == 0

    # FriendRequest 应为 0
    result = db_session.execute(select(FriendRequest).where(FriendRequest.from_user_id == user_id))
    assert len(result.scalars().all()) == 0

    # Friendship 应为 0（双向）
    result = db_session.execute(
        select(Friendship).where(
            (Friendship.user_id == user_id) | (Friendship.friend_id == user_id)
        )
    )
    assert len(result.scalars().all()) == 0
