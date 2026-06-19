"""用户内容 Repository:纯 DB 操作,不带业务编排。"""

from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.datetime_utils import now_naive
from app.modules.user_content.models import UserCharacter, UserScene


class UserSceneRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        user_id: UUID,
        title: str,
        summary: str,
        objectives: list[str],
    ) -> UserScene:
        scene = UserScene(
            user_id=user_id,
            title=title,
            summary=summary,
            objectives_json=objectives,
        )
        self.session.add(scene)
        await self.session.commit()
        await self.session.refresh(scene)
        return scene

    async def list_for(self, user_id: UUID) -> list[UserScene]:
        stmt = (
            select(UserScene)
            .where(UserScene.user_id == user_id)
            .order_by(UserScene.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get(self, scene_id: UUID, user_id: UUID) -> Optional[UserScene]:
        stmt = select(UserScene).where(
            UserScene.id == scene_id, UserScene.user_id == user_id
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def update(
        self,
        scene_id: UUID,
        user_id: UUID,
        title: Optional[str] = None,
        summary: Optional[str] = None,
        objectives: Optional[list[str]] = None,
    ) -> Optional[UserScene]:
        scene = await self.get(scene_id, user_id)
        if scene is None:
            return None
        if title is not None:
            scene.title = title
        if summary is not None:
            scene.summary = summary
        if objectives is not None:
            scene.objectives_json = objectives
        scene.updated_at = now_naive()
        await self.session.commit()
        await self.session.refresh(scene)
        return scene

    async def delete(self, scene_id: UUID, user_id: UUID) -> bool:
        scene = await self.get(scene_id, user_id)
        if scene is None:
            return False
        await self.session.delete(scene)
        await self.session.commit()
        return True


class UserCharacterRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        user_id: UUID,
        name: str,
        subtitle: Optional[str],
        avatar_emoji: str,
        avatar_color: str,
        difficulty: str,
        traits: list[str],
        topics: list[str],
        greeting: str,
        origin: Optional[str] = None,
        accent: Optional[str] = None,
        bio: Optional[str] = None,
        system_prompt: Optional[str] = None,
    ) -> UserCharacter:
        char = UserCharacter(
            user_id=user_id,
            name=name,
            subtitle=subtitle,
            avatar_emoji=avatar_emoji,
            avatar_color=avatar_color,
            origin=origin,
            accent=accent,
            difficulty=difficulty,
            traits_json=traits,
            topics_json=topics,
            bio=bio,
            greeting=greeting,
            system_prompt=system_prompt,
        )
        self.session.add(char)
        await self.session.commit()
        await self.session.refresh(char)
        return char

    async def list_for(self, user_id: UUID) -> list[UserCharacter]:
        stmt = (
            select(UserCharacter)
            .where(UserCharacter.user_id == user_id)
            .order_by(UserCharacter.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get(
        self, character_id: UUID, user_id: UUID
    ) -> Optional[UserCharacter]:
        stmt = select(UserCharacter).where(
            UserCharacter.id == character_id, UserCharacter.user_id == user_id
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def update(
        self,
        character_id: UUID,
        user_id: UUID,
        name: Optional[str] = None,
        subtitle: Optional[str] = None,
        avatar_emoji: Optional[str] = None,
        avatar_color: Optional[str] = None,
        origin: Optional[str] = None,
        accent: Optional[str] = None,
        difficulty: Optional[str] = None,
        traits: Optional[list[str]] = None,
        topics: Optional[list[str]] = None,
        bio: Optional[str] = None,
        greeting: Optional[str] = None,
        system_prompt: Optional[str] = None,
    ) -> Optional[UserCharacter]:
        char = await self.get(character_id, user_id)
        if char is None:
            return None
        fields = {
            "name": name,
            "subtitle": subtitle,
            "avatar_emoji": avatar_emoji,
            "avatar_color": avatar_color,
            "origin": origin,
            "accent": accent,
            "difficulty": difficulty,
            "traits_json": traits,
            "topics_json": topics,
            "bio": bio,
            "greeting": greeting,
            "system_prompt": system_prompt,
        }
        for attr, value in fields.items():
            if value is not None:
                setattr(char, attr, value)
        char.updated_at = now_naive()
        await self.session.commit()
        await self.session.refresh(char)
        return char

    async def delete(self, character_id: UUID, user_id: UUID) -> bool:
        char = await self.get(character_id, user_id)
        if char is None:
            return False
        await self.session.delete(char)
        await self.session.commit()
        return True
