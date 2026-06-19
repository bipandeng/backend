"""角色 + 场景数据访问层。"""

from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.content.models import Character, Scene


class ContentRepository:
    """ContentRepository - 角色和场景查询。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _to_uuid(self, id_value: str | UUID) -> UUID | None:
        """容错转换:str / UUID / 32 字符 hex 都能解析。"""
        if isinstance(id_value, UUID):
            return id_value
        if isinstance(id_value, str):
            try:
                return UUID(id_value)
            except (ValueError, TypeError):
                return None
        return None

    async def get_character(self, character_id: str | UUID) -> Character | None:
        """获取单个角色(is_active=True)。

        接受 str 或 UUID,str 可以是 UUID 字符串或 32 字符 hex。
        """
        uid = self._to_uuid(character_id)
        if uid is None:
            return None
        result = await self.session.execute(
            select(Character).where(
                Character.id == uid, Character.is_active.is_(True)
            )
        )
        return result.scalar_one_or_none()

    async def list_characters(self) -> list[Character]:
        """所有活跃角色(按 name 排序)。"""
        result = await self.session.execute(
            select(Character)
            .where(Character.is_active.is_(True))
            .order_by(Character.name)
        )
        return list(result.scalars().all())

    async def get_scene(self, scene_id: str | UUID) -> Scene | None:
        """获取单个场景(接受 str 或 UUID)。"""
        uid = self._to_uuid(scene_id)
        if uid is None:
            return None
        result = await self.session.execute(
            select(Scene).where(Scene.id == uid, Scene.is_active.is_(True))
        )
        return result.scalar_one_or_none()

    async def get_first_character(self) -> Character | None:
        """获取第一个可用角色(fallback)。"""
        result = await self.session.execute(
            select(Character)
            .where(Character.is_active.is_(True))
            .order_by(Character.name)
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def get_first_scene(self) -> Scene | None:
        """获取第一个可用场景(fallback)。"""
        result = await self.session.execute(
            select(Scene).order_by(Scene.title).limit(1)
        )
        return result.scalar_one_or_none()

    async def list_scenes(self, category: str | None = None) -> list[Scene]:
        """场景列表(可选 category 过滤)。"""
        stmt = select(Scene).where(Scene.is_active.is_(True))
        if category:
            stmt = stmt.where(Scene.category == category)
        stmt = stmt.order_by(Scene.title)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())