"""认证路由 + Apple 登录。"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.apple_auth import verify_apple_token
from app.core.security import decode_token
from app.database import get_session
from app.exceptions import AuthError
from app.modules.user.schemas import (
    AppleSignInRequest,
    RefreshTokenRequest,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserResponse,
    UserUpdate,
)
from app.modules.user.service import UserService

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


async def current_user_id(
    authorization: Annotated[str | None, Header()] = None,
) -> UUID:
    """从 Authorization header 提取 user_id。"""
    if not authorization or not authorization.startswith("Bearer "):
        raise AuthError("缺少 Bearer token")
    token = authorization.removeprefix("Bearer ").strip()
    return decode_token(token, expected_type="access")


@router.post("/register", response_model=TokenResponse, status_code=201)
async def register(
    data: UserCreate,
    session: AsyncSession = Depends(get_session),
) -> TokenResponse:
    """邮箱注册。"""
    return await UserService(session).register(data)


@router.post("/login", response_model=TokenResponse)
async def login(
    data: UserLogin,
    session: AsyncSession = Depends(get_session),
) -> TokenResponse:
    """邮箱登录。"""
    return await UserService(session).login(data)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    data: RefreshTokenRequest,
    session: AsyncSession = Depends(get_session),
) -> TokenResponse:
    """刷新 access token。"""
    return await UserService(session).refresh(data.refresh_token)


@router.post("/logout", status_code=204)
async def logout(
    data: RefreshTokenRequest,
    session: AsyncSession = Depends(get_session),
) -> None:
    """登出。"""
    await UserService(session).logout(data.refresh_token)


@router.post("/apple", response_model=TokenResponse)
async def login_apple(
    data: AppleSignInRequest,
    session: AsyncSession = Depends(get_session),
) -> TokenResponse:
    """Apple Sign In(验证 identity_token → 查找/创建用户 → 返回 tokens)。"""
    claims = await verify_apple_token(data.identity_token)
    return await UserService(session).login_with_apple(data, claims)


@router.get("/me", response_model=UserResponse)
async def get_me(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> UserResponse:
    """获取当前用户。"""
    user = await UserService(session).get_me(user_id)
    return UserResponse(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        native_lang=user.native_lang,
        target_level=user.target_level,
        selected_goals=user.selected_goals,
        interests=user.interests,
        created_at=user.created_at,
    )


@router.patch("/me", response_model=UserResponse)
async def update_me(
    data: UserUpdate,
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> UserResponse:
    """更新用户档案。"""
    user = await UserService(session).update_me(user_id, data)
    return UserResponse(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        native_lang=user.native_lang,
        target_level=user.target_level,
        selected_goals=user.selected_goals,
        interests=user.interests,
        created_at=user.created_at,
    )
