"""账户功能路由（Phase 3）。"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_token
from app.database import get_session
from app.exceptions import AuthError, NotFoundError
from app.modules.account.schemas import (
    DownloadCreate,
    DownloadListResponse,
    DownloadResponse,
    FavoriteCharacterListResponse,
    FavoriteSceneListResponse,
    FavoriteToggleResponse,
    LevelResponse,
    QrCodeResponse,
    ReminderSettings,
    ReminderSettingsUpdate,
)
from app.modules.account.service import (
    AccountDeletionService,
    DownloadService,
    FavoriteService,
    LevelService,
    QRCodeService,
    ReminderService,
)
from app.modules.user.models import User
from app.modules.user.service import UserService

router = APIRouter(prefix="/api/v1/me", tags=["account"])


async def current_user_id(
    authorization: Annotated[str | None, Header()] = None,
) -> UUID:
    """本模块的 current_user_id 依赖。"""
    if not authorization or not authorization.startswith("Bearer "):
        raise AuthError("缺少 Bearer token")
    token = authorization.removeprefix("Bearer ").strip()
    return decode_token(token, expected_type="access")


async def get_current_user(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> User:
    """获取当前用户（用于需要 user 对象的 endpoint）。"""
    user_service = UserService(session)
    user = await user_service.get_me(user_id)
    if not user:
        raise NotFoundError("用户不存在")
    return user


# ===== QR Code =====


@router.get("/qrcode", response_model=QrCodeResponse)
async def get_qrcode(
    user: Annotated[User, Depends(get_current_user)],
    session: AsyncSession = Depends(get_session),
) -> QrCodeResponse:
    """获取用户二维码。"""
    service = QRCodeService(session)
    return await service.generate_qrcode(user)


# ===== Level =====


@router.get("/level", response_model=LevelResponse)
async def get_level(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> LevelResponse:
    """获取用户等级（实时计算）。"""
    service = LevelService(session)
    return await service.get_user_level(user_id)


# ===== Reminder =====


@router.get("/preferences/reminder", response_model=ReminderSettings)
async def get_reminder_settings(
    user: Annotated[User, Depends(get_current_user)],
    session: AsyncSession = Depends(get_session),
) -> ReminderSettings:
    """获取用户提醒设置。"""
    service = ReminderService(session)
    return await service.get_reminder_settings(user)


@router.patch("/preferences/reminder", response_model=ReminderSettings)
async def update_reminder_settings(
    data: ReminderSettingsUpdate,
    user: Annotated[User, Depends(get_current_user)],
    session: AsyncSession = Depends(get_session),
) -> ReminderSettings:
    """更新用户提醒设置。"""
    service = ReminderService(session)
    return await service.update_reminder_settings(user, data)


# ===== Favorites - Characters =====


@router.get("/favorites/characters", response_model=FavoriteCharacterListResponse)
async def list_favorite_characters(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> FavoriteCharacterListResponse:
    """列出用户收藏的角色。"""
    service = FavoriteService(session)
    return await service.list_favorite_characters(user_id)


@router.post(
    "/favorites/characters/{character_id}",
    response_model=FavoriteToggleResponse,
)
async def toggle_favorite_character(
    character_id: UUID,
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> FavoriteToggleResponse:
    """切换角色收藏状态。"""
    service = FavoriteService(session)
    return await service.toggle_favorite_character(user_id, character_id)


# ===== Favorites - Scenes =====


@router.get("/favorites/scenes", response_model=FavoriteSceneListResponse)
async def list_favorite_scenes(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> FavoriteSceneListResponse:
    """列出用户收藏的场景。"""
    service = FavoriteService(session)
    return await service.list_favorite_scenes(user_id)


@router.post(
    "/favorites/scenes/{scene_id}",
    response_model=FavoriteToggleResponse,
)
async def toggle_favorite_scene(
    scene_id: UUID,
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> FavoriteToggleResponse:
    """切换场景收藏状态。"""
    service = FavoriteService(session)
    return await service.toggle_favorite_scene(user_id, scene_id)


# ===== Downloads =====


@router.get("/downloads/scenes", response_model=DownloadListResponse)
async def list_downloads(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> DownloadListResponse:
    """列出用户下载的场景。"""
    service = DownloadService(session)
    downloads = await service.list_downloads(user_id)
    return DownloadListResponse(downloads=downloads, total=len(downloads))


@router.post(
    "/downloads/scenes/{scene_id}",
    response_model=DownloadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_download(
    scene_id: UUID,
    data: DownloadCreate,
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> DownloadResponse:
    """创建或更新下载记录。"""
    service = DownloadService(session)
    return await service.create_download(user_id, scene_id, data.size_kb)


@router.delete(
    "/downloads/scenes/{scene_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_download(
    scene_id: UUID,
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> None:
    """删除下载记录。"""
    service = DownloadService(session)
    await service.delete_download(user_id, scene_id)


# ===== Delete Account =====


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> None:
    """注销账号（软删除 + 级联删除所有数据）。"""
    service = AccountDeletionService(session)
    await service.purge_and_soft_delete(user_id)
