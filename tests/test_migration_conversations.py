"""验证 conversation.character_ids 迁移把旧数据正确包成数组。"""

import uuid

import pytest
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import create_async_engine


@pytest.mark.asyncio
async def test_conversation_character_ids_migration_sqlite():
    """SQLite 路径:旧 character_id 单值 → character_ids JSON 数组。"""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        # 模拟迁移后的表结构
        await conn.execute(
            sa.text("""
            CREATE TABLE conversations (
                id TEXT PRIMARY KEY,
                character_id TEXT,
                character_ids JSON NOT NULL DEFAULT '[]'
            )
        """)
        )
        old_char_id = str(uuid.uuid4())
        await conn.execute(
            sa.text(
                "INSERT INTO conversations (id, character_id, character_ids) "
                "VALUES (:id, :cid, '[]')"
            ),
            {"id": str(uuid.uuid4()), "cid": old_char_id},
        )

    # 模拟迁移的 UPDATE
    async with engine.begin() as conn:
        await conn.execute(
            sa.text(
                "UPDATE conversations SET character_ids = json_array(character_id) "
                "WHERE character_id IS NOT NULL"
            )
        )
        result = await conn.execute(sa.text("SELECT character_ids FROM conversations"))
        row = result.first()
        # SQLite JSON 列返回 str
        assert old_char_id in row[0]
        assert row[0].startswith("[") and row[0].endswith("]")

    await engine.dispose()


@pytest.mark.asyncio
async def test_conversation_character_ids_migration_skips_null():
    """character_id 为 NULL 的行,character_ids 保持空数组。"""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.execute(
            sa.text("""
            CREATE TABLE conversations (
                id TEXT PRIMARY KEY,
                character_id TEXT,
                character_ids JSON NOT NULL DEFAULT '[]'
            )
        """)
        )
        await conn.execute(
            sa.text(
                "INSERT INTO conversations (id, character_id, character_ids) "
                "VALUES (:id, NULL, '[]')"
            ),
            {"id": str(uuid.uuid4())},
        )

    async with engine.begin() as conn:
        await conn.execute(
            sa.text(
                "UPDATE conversations SET character_ids = json_array(character_id) "
                "WHERE character_id IS NOT NULL"
            )
        )
        result = await conn.execute(sa.text("SELECT character_ids FROM conversations"))
        row = result.first()
        # NULL 行不应被 UPDATE 命中,保持 '[]'
        assert row[0] == "[]"

    await engine.dispose()
