"""Content 模块路由 — /api/v1/characters/* + /api/v1/scenes/*。"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.exceptions import NotFoundError
from app.modules.content.repository import ContentRepository
from app.modules.content.schemas import CharacterResponse, SceneResponse

router = APIRouter(prefix="/api/v1", tags=["content"])


@router.get("/characters", response_model=list[CharacterResponse])
async def list_characters(
    session: AsyncSession = Depends(get_session),
) -> list[CharacterResponse]:
    """获取所有活跃角色。"""
    chars = await ContentRepository(session).list_characters()
    return [CharacterResponse.model_validate(c) for c in chars]


@router.get("/characters/{character_id}", response_model=CharacterResponse)
async def get_character(
    character_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> CharacterResponse:
    """获取单个角色。"""
    char = await ContentRepository(session).get_character(character_id)
    if not char:
        raise NotFoundError("角色不存在")
    return CharacterResponse.model_validate(char)


@router.get("/scenes", response_model=list[SceneResponse])
async def list_scenes(
    category: Annotated[str | None, Query(description="按 category 过滤")] = None,
    session: AsyncSession = Depends(get_session),
) -> list[SceneResponse]:
    """获取场景列表。"""
    scenes = await ContentRepository(session).list_scenes(category)
    return [SceneResponse.model_validate(s) for s in scenes]


@router.get("/scenes/{scene_id}", response_model=SceneResponse)
async def get_scene(
    scene_id: UUID,
    session: AsyncSession = Depends(get_session),
) -> SceneResponse:
    """获取单个场景。"""
    scene = await ContentRepository(session).get_scene(scene_id)
    if not scene:
        raise NotFoundError("场景不存在")
    return SceneResponse.model_validate(scene)
