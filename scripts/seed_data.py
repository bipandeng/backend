"""导入角色 + 场景 seed 数据(含 5 语言翻译)。

用法:
    conda activate lingua-scene
    cd lingua-scene-backend
    uv run python scripts/seed_data.py
"""

import asyncio
import json
import sys
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_factory, create_db_and_tables, engine
from app.modules.content.models import Character, Scene

DATA_DIR = Path(__file__).parent.parent / "data"


def _coerce_dict(d: dict) -> dict:
    """JSON 字段转 SQLModel 字段类型。

    - id / recommended_char_id:str → UUID(SQLAlchemy 用作主键/外键查询)
    - available_char_ids: list[str] → list[str](保持字符串,JSON 列存字符串)
    """
    out: dict = {}
    for k, v in d.items():
        if k in ("id", "recommended_char_id") and isinstance(v, str):
            out[k] = uuid.UUID(v)
        # available_char_ids 保持 list[str],JSON 列直接序列化
        else:
            out[k] = v
    return out


async def seed_characters(session: AsyncSession) -> int:
    """UPSERT 角色数据。"""
    with open(DATA_DIR / "characters.json", encoding="utf-8") as f:
        chars_data = json.load(f)

    count = 0
    for raw in chars_data:
        char_dict = _coerce_dict(raw)
        char_id = char_dict["id"]
        existing = (
            await session.execute(select(Character).where(Character.id == char_id))
        ).scalar_one_or_none()

        if existing:
            for key, value in char_dict.items():
                setattr(existing, key, value)
        else:
            session.add(Character(**char_dict))
        count += 1

    await session.commit()
    return count


async def seed_scenes(session: AsyncSession) -> int:
    """UPSERT 场景数据。"""
    with open(DATA_DIR / "scenes.json", encoding="utf-8") as f:
        scenes_data = json.load(f)

    count = 0
    for raw in scenes_data:
        scene_dict = _coerce_dict(raw)
        scene_id = scene_dict["id"]
        existing = (
            await session.execute(select(Scene).where(Scene.id == scene_id))
        ).scalar_one_or_none()

        if existing:
            for key, value in scene_dict.items():
                setattr(existing, key, value)
        else:
            session.add(Scene(**scene_dict))
        count += 1

    await session.commit()
    return count


async def main() -> None:
    print("开始 seed...")
    # 先建表(开发环境;Alembic 在生产接管)
    await create_db_and_tables()
    async with async_session_factory() as session:
        char_count = await seed_characters(session)
        scene_count = await seed_scenes(session)
    print(f"✓ 导入 {char_count} 角色 + {scene_count} 场景(含 5 语言翻译)")
    await engine.dispose()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:
        print(f"✗ Seed 失败: {e}", file=sys.stderr)
        sys.exit(1)
