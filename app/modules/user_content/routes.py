"""用户内容路由 — /api/v1/me/scenes + /api/v1/me/characters。"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_token
from app.database import get_session
from app.exceptions import AuthError
from app.modules.user_content.schemas import (
    CharacterListResponse,
    SceneListResponse,
    UserCharacterCreate,
    UserCharacterResponse,
    UserCharacterUpdate,
    UserSceneCreate,
    UserSceneResponse,
    UserSceneUpdate,
)
from app.modules.user_content.service import (
    UserCharacterService,
    UserSceneService,
)


router = APIRouter(prefix="/api/v1/me", tags=["user_content"])


async def current_user_id(
    authorization: Annotated[str | None, Header()] = None,
) -> UUID:
    """本模块的 current_user_id 依赖(暂与 user/chat 模块重复,Phase 0 抽 core/)。"""
    if not authorization or not authorization.startswith("Bearer "):
        raise AuthError("缺少 Bearer token")
    token = authorization.removeprefix("Bearer ").strip()
    return decode_token(token, expected_type="access")


# ===== Scenes =====

@router.get("/scenes", response_model=SceneListResponse)
async def list_scenes(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
):
    """列出当前用户创建的所有场景。"""
    svc = UserSceneService(session)
    scenes = await svc.list_scenes(user_id)
    return SceneListResponse(
        scenes=[UserSceneResponse.model_validate(s) for s in scenes]
    )


@router.post("/scenes", response_model=UserSceneResponse, status_code=status.HTTP_201_CREATED)
async def create_scene(
    payload: UserSceneCreate,
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
):
    """创建新场景。"""
    svc = UserSceneService(session)
    scene = await svc.create_scene(user_id, payload)
    return UserSceneResponse.model_validate(scene)


@router.patch("/scenes/{scene_id}", response_model=UserSceneResponse)
async def update_scene(
    scene_id: UUID,
    payload: UserSceneUpdate,
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
):
    """更新场景(部分更新)。"""
    svc = UserSceneService(session)
    scene = await svc.update_scene(scene_id, user_id, payload)
    return UserSceneResponse.model_validate(scene)


@router.delete("/scenes/{scene_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_scene(
    scene_id: UUID,
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
):
    """删除场景。"""
    svc = UserSceneService(session)
    await svc.delete_scene(scene_id, user_id)
    return None


# ===== Characters =====

@router.get("/characters", response_model=CharacterListResponse)
async def list_characters(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
):
    """列出当前用户创建的所有角色。"""
    svc = UserCharacterService(session)
    chars = await svc.list_characters(user_id)
    return CharacterListResponse(
        characters=[UserCharacterResponse.model_validate(c) for c in chars]
    )


@router.get("/characters/{character_id}", response_model=UserCharacterResponse)
async def get_character(
    character_id: UUID,
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
):
    """获取角色详情。"""
    svc = UserCharacterService(session)
    char = await svc.get_character(character_id, user_id)
    return UserCharacterResponse.model_validate(char)


@router.post("/characters", response_model=UserCharacterResponse, status_code=status.HTTP_201_CREATED)
async def create_character(
    payload: UserCharacterCreate,
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
):
    """创建新角色。"""
    svc = UserCharacterService(session)
    char = await svc.create_character(user_id, payload)
    return UserCharacterResponse.model_validate(char)


@router.patch("/characters/{character_id}", response_model=UserCharacterResponse)
async def update_character(
    character_id: UUID,
    payload: UserCharacterUpdate,
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
):
    """更新角色(部分更新)。"""
    svc = UserCharacterService(session)
    char = await svc.update_character(character_id, user_id, payload)
    return UserCharacterResponse.model_validate(char)


@router.delete("/characters/{character_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_character(
    character_id: UUID,
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
):
    """删除角色。"""
    svc = UserCharacterService(session)
    await svc.delete_character(character_id, user_id)
    return None
