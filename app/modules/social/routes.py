"""社交系统路由（Phase 4）。"""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_token
from app.database import get_session
from app.exceptions import AuthError
from app.modules.social.schemas import (
    FriendListResponse,
    FriendRequestCreate,
    FriendRequestListResponse,
    FriendRequestResponse,
    FriendRequestStatusResponse,
    UserProfilePublicResponse,
    UserSearchListResponse,
)
from app.modules.social.service import (
    FriendsService,
    FriendRequestService,
    UserProfileService,
)

router = APIRouter(prefix="/api/v1/me", tags=["social"])


async def current_user_id(
    authorization: Annotated[str | None, Header()] = None,
) -> UUID:
    """本模块的 current_user_id 依赖。"""
    if not authorization or not authorization.startswith("Bearer "):
        raise AuthError("缺少 Bearer token")
    token = authorization.removeprefix("Bearer ").strip()
    return decode_token(token, expected_type="access")


# ===== Friends =====


@router.get("/friends", response_model=FriendListResponse)
async def list_friends(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> FriendListResponse:
    """列出用户好友。"""
    service = FriendsService(session)
    return await service.list_friends(user_id)


@router.delete("/friends/{friend_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_friend(
    friend_id: UUID,
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> None:
    """删除好友。"""
    service = FriendsService(session)
    await service.delete_friend(user_id, friend_id)


# ===== Friend Requests =====


@router.get("/friends/requests", response_model=FriendRequestListResponse)
async def list_friend_requests(
    user_id: Annotated[UUID, Depends(current_user_id)],
    status: Literal["pending", "accepted", "rejected", "cancelled"] = Query(default="pending"),
    session: AsyncSession = Depends(get_session),
) -> FriendRequestListResponse:
    """列出入站好友请求。"""
    service = FriendRequestService(session)
    return await service.list_incoming_requests(user_id, status)


@router.post(
    "/friends/requests/{target_user_id}",
    response_model=FriendRequestResponse,
    status_code=status.HTTP_201_CREATED,
)
async def send_friend_request(
    target_user_id: UUID,
    data: FriendRequestCreate,
    from_user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> FriendRequestResponse:
    """发送好友请求。"""
    service = FriendRequestService(session)
    return await service.send_request(from_user_id, target_user_id, data)


@router.post(
    "/friends/requests/{request_id}/accept",
    response_model=FriendRequestStatusResponse,
)
async def accept_friend_request(
    request_id: UUID,
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> FriendRequestStatusResponse:
    """接受好友请求。"""
    service = FriendRequestService(session)
    return await service.accept_request(request_id, user_id)


@router.post(
    "/friends/requests/{request_id}/reject",
    response_model=FriendRequestStatusResponse,
)
async def reject_friend_request(
    request_id: UUID,
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> FriendRequestStatusResponse:
    """拒绝好友请求。"""
    service = FriendRequestService(session)
    return await service.reject_request(request_id, user_id)


@router.post(
    "/friends/requests/{request_id}/cancel",
    response_model=FriendRequestStatusResponse,
)
async def cancel_friend_request(
    request_id: UUID,
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> FriendRequestStatusResponse:
    """取消好友请求。"""
    service = FriendRequestService(session)
    return await service.cancel_request(request_id, user_id)


# ===== Public User Profiles =====

users_router = APIRouter(prefix="/api/v1/users", tags=["users"])


@users_router.get("/search", response_model=UserSearchListResponse)
async def search_users(
    viewer_id: Annotated[UUID, Depends(current_user_id)],
    q: str = Query(..., min_length=2),
    limit: int = Query(default=20, le=100),
    session: AsyncSession = Depends(get_session),
) -> UserSearchListResponse:
    """搜索用户。"""
    service = UserProfileService(session)
    return await service.search_users(viewer_id, q, limit)


@users_router.get("/{user_id}", response_model=UserProfilePublicResponse)
async def get_public_profile(
    user_id: UUID,
    viewer_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> UserProfilePublicResponse:
    """获取用户公开主页。"""
    service = UserProfileService(session)
    return await service.get_public_profile(viewer_id, user_id)
