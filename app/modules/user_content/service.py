"""用户内容 Service:业务编排与异常语义。"""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import ForbiddenError, NotFoundError
from app.modules.user_content.models import UserCharacter, UserScene
from app.modules.user_content.repository import (
    UserCharacterRepository,
    UserSceneRepository,
)
from app.modules.user_content.schemas import (
    FORBIDDEN_PROMPT_KEYWORDS,
    UserCharacterCreate,
    UserCharacterUpdate,
    UserSceneCreate,
    UserSceneUpdate,
)


class UserSceneService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = UserSceneRepository(session)

    async def create_scene(
        self, user_id: UUID, payload: UserSceneCreate
    ):
        return await self.repo.create(
            user_id=user_id,
            title=payload.title,
            summary=payload.summary,
            objectives=payload.objectives,
        )

    async def list_scenes(self, user_id: UUID):
        return await self.repo.list_for(user_id)

    async def get_scene(self, scene_id: UUID, user_id: UUID):
        scene = await self.repo.get(scene_id, user_id)
        if scene is None:
            raise NotFoundError("场景不存在")
        return scene

    async def update_scene(
        self, scene_id: UUID, user_id: UUID, payload: UserSceneCreate | UserSceneUpdate
    ):
        # 先检查场景是否存在（不过滤 owner）
        stmt = select(UserScene).where(UserScene.id == scene_id)
        result = await self.session.execute(stmt)
        if result.scalar_one_or_none() is None:
            raise NotFoundError("场景不存在")
        # 再检查 owner
        existing = await self.repo.get(scene_id, user_id)
        if existing is None:
            raise ForbiddenError("无权访问该资源")
        # Pydantic v2:用 model_dump(exclude_unset=True) 取已设置字段
        data = payload.model_dump(exclude_unset=True)
        updated = await self.repo.update(scene_id, user_id, **data)
        return updated

    async def delete_scene(self, scene_id: UUID, user_id: UUID) -> None:
        # 先检查是否存在
        stmt = select(UserScene).where(UserScene.id == scene_id)
        result = await self.session.execute(stmt)
        if result.scalar_one_or_none() is None:
            raise NotFoundError("场景不存在")
        # 再检查 owner
        deleted = await self.repo.delete(scene_id, user_id)
        if not deleted:
            raise ForbiddenError("无权访问该资源")


class UserCharacterService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = UserCharacterRepository(session)

    async def create_character(
        self, user_id: UUID, payload: UserCharacterCreate
    ):
        # Pydantic 校验已在路由层完成(422),这里再做一次防御性校验
        if payload.system_prompt:
            # 二次校验(若路由层有遗漏)
            for kw in FORBIDDEN_PROMPT_KEYWORDS:
                if kw.lower() in payload.system_prompt.lower():
                    raise ValueError(f"system_prompt 包含违禁词: {kw}")
        return await self.repo.create(
            user_id=user_id,
            name=payload.name,
            subtitle=payload.subtitle,
            avatar_emoji=payload.avatar_emoji,
            avatar_color=payload.avatar_color,
            origin=payload.origin,
            accent=payload.accent,
            difficulty=payload.difficulty,
            traits=payload.traits,
            topics=payload.topics,
            bio=payload.bio,
            greeting=payload.greeting,
            system_prompt=payload.system_prompt,
        )

    async def list_characters(self, user_id: UUID):
        return await self.repo.list_for(user_id)

    async def get_character(self, character_id: UUID, user_id: UUID):
        char = await self.repo.get(character_id, user_id)
        if char is None:
            raise NotFoundError("角色不存在")
        return char

    async def update_character(
        self,
        character_id: UUID,
        user_id: UUID,
        payload: UserCharacterUpdate,
    ):
        existing = await self.repo.get(character_id, user_id)
        if existing is None:
            raise NotFoundError("角色不存在")
        data = payload.model_dump(exclude_unset=True)
        updated = await self.repo.update(character_id, user_id, **data)
        if updated is None:
            raise ForbiddenError("无权访问该资源")
        return updated

    async def delete_character(self, character_id: UUID, user_id: UUID) -> None:
        # 先检查是否存在（不过滤 owner）
        stmt = select(UserCharacter).where(UserCharacter.id == character_id)
        result = await self.session.execute(stmt)
        if result.scalar_one_or_none() is None:
            raise NotFoundError("角色不存在")
        # 再检查 owner
        deleted = await self.repo.delete(character_id, user_id)
        if not deleted:
            raise ForbiddenError("无权访问该资源")
