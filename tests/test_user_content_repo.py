"""Repository 层集成测试,用 in-memory SQLite。"""

import uuid
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlmodel import SQLModel

from app.modules.user_content.models import UserCharacter, UserScene
from app.modules.user_content.repository import (
    UserCharacterRepository,
    UserSceneRepository,
)
from app.modules.user.models import User  # noqa: F401 确保 users 表在 metadata 中


@pytest_asyncio.fixture
async def session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)
    factory = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as s:
        yield s
    await engine.dispose()


# ===== Scene =====


async def test_create_scene_persists_user_id(session: AsyncSession):
    repo = UserSceneRepository(session)
    user_id = uuid.uuid4()
    scene = await repo.create(
        user_id=user_id,
        title="Test",
        summary="Summary",
        objectives=["goal"],
    )
    assert scene.user_id == user_id
    assert scene.title == "Test"


async def test_list_scenes_excludes_other_users(session: AsyncSession):
    user_a, user_b = uuid.uuid4(), uuid.uuid4()
    repo = UserSceneRepository(session)
    await repo.create(user_a, "A1", "s1", ["g"])
    await repo.create(user_a, "A2", "s2", ["g"])
    await repo.create(user_b, "B1", "s3", ["g"])

    a_scenes = await repo.list_for(user_a)
    b_scenes = await repo.list_for(user_b)
    assert len(a_scenes) == 2
    assert len(b_scenes) == 1
    assert all(s.user_id == user_a for s in a_scenes)


async def test_get_scene_returns_owners_only(session: AsyncSession):
    user_a, user_b = uuid.uuid4(), uuid.uuid4()
    repo = UserSceneRepository(session)
    scene = await repo.create(user_a, "A1", "s1", ["g"])

    # owner 能 get
    found = await repo.get(scene.id, user_a)
    assert found is not None
    # 非 owner get 不到(应用层过滤)
    not_found = await repo.get(scene.id, user_b)
    assert not_found is None


async def test_update_scene_requires_owner(session: AsyncSession):
    user_a, user_b = uuid.uuid4(), uuid.uuid4()
    repo = UserSceneRepository(session)
    scene = await repo.create(user_a, "old", "s", ["g"])

    # 非 owner update 返回 None
    result = await repo.update(scene.id, user_b, title="hacked")
    assert result is None
    # owner 能 update
    result = await repo.update(scene.id, user_a, title="new")
    assert result is not None
    assert result.title == "new"


async def test_delete_scene_requires_owner(session: AsyncSession):
    user_a, user_b = uuid.uuid4(), uuid.uuid4()
    repo = UserSceneRepository(session)
    scene = await repo.create(user_a, "A1", "s", ["g"])

    # 非 owner delete 返回 False
    assert await repo.delete(scene.id, user_b) is False
    # owner delete 返回 True
    assert await repo.delete(scene.id, user_a) is True
    # 删完再 get 不到
    assert await repo.get(scene.id, user_a) is None


# ===== Character =====


async def test_create_character_persists_user_id(session: AsyncSession):
    repo = UserCharacterRepository(session)
    user_id = uuid.uuid4()
    char = await repo.create(
        user_id=user_id,
        name="李雷",
        subtitle="学生",
        avatar_emoji="😀",
        avatar_color="terracotta",
        difficulty="intermediate",
        traits=["patient", "humorous"],
        topics=["校园"],
        greeting="Hi!",
    )
    assert char.user_id == user_id
    assert char.name == "李雷"


async def test_list_characters_excludes_other_users(session: AsyncSession):
    user_a, user_b = uuid.uuid4(), uuid.uuid4()
    repo = UserCharacterRepository(session)
    await repo.create(
        user_a, "A1", None, "😀", "terracotta", "intermediate", ["patient", "humorous"], ["x"], "Hi"
    )
    await repo.create(
        user_b, "B1", None, "😀", "terracotta", "intermediate", ["patient", "humorous"], ["x"], "Hi"
    )
    assert len(await repo.list_for(user_a)) == 1
    assert len(await repo.list_for(user_b)) == 1


async def test_get_character_owner_only(session: AsyncSession):
    user_a, user_b = uuid.uuid4(), uuid.uuid4()
    repo = UserCharacterRepository(session)
    char = await repo.create(
        user_a, "A1", None, "😀", "terracotta", "intermediate", ["patient", "humorous"], ["x"], "Hi"
    )
    assert await repo.get(char.id, user_a) is not None
    assert await repo.get(char.id, user_b) is None


async def test_delete_character_requires_owner(session: AsyncSession):
    user_a, user_b = uuid.uuid4(), uuid.uuid4()
    repo = UserCharacterRepository(session)
    char = await repo.create(
        user_a, "A1", None, "😀", "terracotta", "intermediate", ["patient", "humorous"], ["x"], "Hi"
    )
    assert await repo.delete(char.id, user_b) is False
    assert await repo.delete(char.id, user_a) is True
    assert await repo.get(char.id, user_a) is None


async def test_update_character_supports_partial(session: AsyncSession):
    user_id = uuid.uuid4()
    repo = UserCharacterRepository(session)
    char = await repo.create(
        user_id,
        "old",
        None,
        "😀",
        "terracotta",
        "intermediate",
        ["patient", "humorous"],
        ["x"],
        "Hi",
    )
    updated = await repo.update(char.id, user_id, name="new")
    assert updated is not None
    assert updated.name == "new"
    # 其它字段不变
    assert updated.avatar_emoji == "😀"
    assert updated.greeting == "Hi"
