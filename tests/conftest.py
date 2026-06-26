"""共享 pytest fixtures。"""

import os
import tempfile
import uuid
from collections.abc import AsyncIterator

# 在任何 app 模块导入之前设置 DATABASE_URL
# 这确保 app.config.settings 使用正确的测试数据库
if "DATABASE_URL" not in os.environ:
    # 创建一个临时数据库文件
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    os.environ["DATABASE_URL"] = f"sqlite:///{path}"

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlmodel import SQLModel


# 使用临时 SQLite 数据库
@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    """整个测试会话使用一个临时 SQLite 文件。"""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    os.environ["DATABASE_URL"] = f"sqlite:///{path}"

    # 导入所有模型，确保它们使用正确的 DATABASE_URL
    from app.modules.user.models import User, RefreshToken, LearnedWord  # noqa: F401
    from app.modules.content.models import Character, Scene  # noqa: F401
    from app.modules.chat.models import Conversation, Message, ConversationParticipant  # noqa: F401
    from app.modules.user_content.models import UserScene, UserCharacter  # noqa: F401
    from app.modules.account.models import UserFavoriteCharacter, UserFavoriteScene, UserSceneDownload  # noqa: F401
    from app.modules.social.models import FriendRequest, Friendship  # noqa: F401

    yield path
    if os.path.exists(path):
        os.unlink(path)


@pytest_asyncio.fixture
async def db_session() -> AsyncIterator[AsyncSession]:
    """每个测试函数一个新的内存数据库 + session。"""
    from app.database import engine
    from sqlmodel import SQLModel

    # 导入所有模型以确保 metadata 注册完整
    from app.modules.user.models import User, RefreshToken, LearnedWord  # noqa: F401
    from app.modules.content.models import Character, Scene  # noqa: F401
    from app.modules.chat.models import Conversation, Message, ConversationParticipant  # noqa: F401
    from app.modules.user_content.models import UserScene, UserCharacter  # noqa: F401
    from app.modules.account.models import UserFavoriteCharacter, UserFavoriteScene, UserSceneDownload  # noqa: F401
    from app.modules.social.models import FriendRequest, Friendship  # noqa: F401

    # 创建内存引擎(显式指定 aiosqlite driver)
    test_engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
        connect_args={"check_same_thread": False},
    )
    async with test_engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)

    test_session_factory = sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with test_session_factory() as session:
        yield session

    await test_engine.dispose()


@pytest.fixture
def client(setup_test_db) -> TestClient:
    """FastAPI 测试客户端(自动启动 lifespan 建表)。"""
    # 确保在导入 app 之前 DATABASE_URL 已经设置
    # setup_test_db fixture 已经设置了 DATABASE_URL
    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture
def current_user_id() -> uuid.UUID:
    """提供一个固定的测试用户 UUID。"""
    return uuid.uuid4()


@pytest_asyncio.fixture
async def stats_user(db_session: AsyncSession) -> uuid.UUID:
    """创建一个测试用户并返回 user_id。"""
    from app.modules.user.models import User

    user_id = uuid.uuid4()
    user = User(
        id=user_id,
        email=f"test-{user_id}@example.com",
        password_hash="dummy_hash",
        display_name="Test User",
    )
    db_session.add(user)
    await db_session.commit()
    return user_id


@pytest_asyncio.fixture
async def populated_user(db_session: AsyncSession, stats_user: uuid.UUID) -> uuid.UUID:
    """创建有对话 + 生词的测试用户。"""
    from datetime import timedelta

    from app.core.datetime_utils import now_naive
    from app.modules.chat.models import Conversation
    from app.modules.stats.models import UserLearnedWord

    # 5 条对话(最近 5 天)
    for i in range(5):
        started = now_naive() - timedelta(days=i, minutes=10)
        conv = Conversation(
            user_id=stats_user,
            scene_id=uuid.uuid4(),
            character_id=uuid.uuid4(),
            started_at=started,
            updated_at=started + timedelta(minutes=10),
        )
        db_session.add(conv)

    # 3 个生词
    for w in ["hello", "world", "test"]:
        lw = UserLearnedWord(user_id=stats_user, word=w)
        db_session.add(lw)

    await db_session.commit()
    return stats_user


@pytest.fixture
def auth_headers(stats_user: uuid.UUID) -> dict[str, str]:
    """生成 JWT → Authorization header。"""
    from app.core.security import create_access_token

    token = create_access_token(stats_user)
    return {"Authorization": f"Bearer {token}"}
