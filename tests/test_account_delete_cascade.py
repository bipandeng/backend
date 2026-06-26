"""账号注销级联删除测试。"""

import uuid
import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.security import create_access_token
from app.database import async_session_factory
from app.modules.account.models import UserFavoriteCharacter, UserSceneDownload
from app.modules.chat.models import Conversation, Message
from app.modules.social.models import FriendRequest, Friendship
from app.modules.user.models import LearnedWord, User
from app.modules.user_content.models import UserCharacter, UserScene


def test_delete_account_cascade(client: TestClient):
    """DELETE /me 应级联删除所有关联数据。"""
    # 1. 创建用户（使用全局 engine）
    user_id = uuid.uuid4()

    async def create_test_data():
        async with async_session_factory() as session:
            user = User(
                id=user_id,
                email=f"test_{user_id}@example.com",
                display_name="Test User",
                password_hash="hash",
            )
            session.add(user)

            # 2. 创建关联数据
            session.add(LearnedWord(user_id=user_id, word="test"))

            conv_id = uuid.uuid4()
            session.add(
                Conversation(
                    id=conv_id,
                    user_id=user_id,
                    scene_id=uuid.uuid4(),
                    character_id=uuid.uuid4(),
                )
            )
            session.add(
                Message(
                    id=uuid.uuid4(),
                    conversation_id=conv_id,
                    sender="user",
                    text="hello",
                )
            )

            session.add(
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

            session.add(
                UserScene(
                    id=uuid.uuid4(),
                    user_id=user_id,
                    title="Test Scene",
                    summary="summary",
                    objectives_json=["obj1"],
                )
            )

            session.add(UserFavoriteCharacter(user_id=user_id, character_id=uuid.uuid4()))
            session.add(UserSceneDownload(user_id=user_id, scene_id=uuid.uuid4(), size_kb=100))

            session.add(
                FriendRequest(
                    from_user_id=user_id,
                    to_user_id=uuid.uuid4(),
                    status="pending",
                )
            )

            friend_id = uuid.uuid4()
            session.add(Friendship(user_id=user_id, friend_id=friend_id))
            session.add(Friendship(user_id=friend_id, friend_id=user_id))

            await session.commit()

    asyncio.run(create_test_data())

    # 3. 调用 DELETE /me
    token = create_access_token(user_id)
    client.headers["Authorization"] = f"Bearer {token}"
    r = client.delete("/api/v1/me")
    assert r.status_code == 204

    # 4. 验证所有关联数据已删除
    async def verify_deletion():
        async with async_session_factory() as session:
            result = await session.execute(select(User).where(User.id == user_id))
            deleted_user = result.scalar_one_or_none()
            assert deleted_user is not None
            assert deleted_user.del_flag == 1

            result = await session.execute(select(LearnedWord).where(LearnedWord.user_id == user_id))
            assert len(result.scalars().all()) == 0

            result = await session.execute(select(Conversation).where(Conversation.user_id == user_id))
            assert len(result.scalars().all()) == 0

            result = await session.execute(select(UserCharacter).where(UserCharacter.user_id == user_id))
            assert len(result.scalars().all()) == 0

            result = await session.execute(select(UserScene).where(UserScene.user_id == user_id))
            assert len(result.scalars().all()) == 0

            result = await session.execute(
                select(UserFavoriteCharacter).where(UserFavoriteCharacter.user_id == user_id)
            )
            assert len(result.scalars().all()) == 0

            result = await session.execute(
                select(UserSceneDownload).where(UserSceneDownload.user_id == user_id)
            )
            assert len(result.scalars().all()) == 0

            result = await session.execute(select(FriendRequest).where(FriendRequest.from_user_id == user_id))
            assert len(result.scalars().all()) == 0

            result = await session.execute(
                select(Friendship).where(
                    (Friendship.user_id == user_id) | (Friendship.friend_id == user_id)
                )
            )
            assert len(result.scalars().all()) == 0

    asyncio.run(verify_deletion())
