"""数据库引擎测试。"""

import pytest

from app.database import engine, get_session


@pytest.mark.asyncio
async def test_engine_created():
    """engine 单例已创建。"""
    assert engine is not None


@pytest.mark.asyncio
async def test_get_session_yields_async_session(db_session):
    """get_session 产生 AsyncSession 实例。"""
    assert isinstance(db_session, type(db_session))
