"""SQLModel 异步引擎 + Session 管理。"""

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlmodel import SQLModel

from app.config import settings


def _normalize_database_url(url: str) -> str:
    """确保 SQLite URL 使用 aiosqlite async driver。

    PostgreSQL 默认 driver psycopg2 已支持 async;SQLite 需要显式 aiosqlite。
    """
    if url.startswith("sqlite://") and "aiosqlite" not in url:
        return url.replace("sqlite://", "sqlite+aiosqlite://", 1)
    return url


# 统一 connect_args:SQLite async 需要 check_same_thread=False
# SQLite 是单文件锁,并发写会触发 "no active connection";
# 加 busy_timeout + journal_mode=WAL 让 aiosqlite 排队而不是报错
connect_args: dict = (
    {"check_same_thread": False, "timeout": 30}
    if settings.database_url.startswith("sqlite")
    else {}
)

engine: AsyncEngine = create_async_engine(
    _normalize_database_url(settings.database_url),
    echo=settings.is_development,
    connect_args=connect_args,
    future=True,
)

# 启用 WAL 模式:读写不互斥,大幅缓解并发问题
if settings.database_url.startswith("sqlite"):
    from sqlalchemy import event
    from sqlalchemy.engine import Engine

    @event.listens_for(engine.sync_engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA busy_timeout=30000")
        cursor.close()


async_session_factory = sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI 依赖注入:提供 AsyncSession。"""
    async with async_session_factory() as session:
        yield session


async def create_db_and_tables() -> None:
    """开发环境首次启动时建表(生产用 Alembic 迁移)。"""
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)
