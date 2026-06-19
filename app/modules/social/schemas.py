"""社交系统 Pydantic schemas（Phase 4）。"""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


# ===== Friends =====


class FriendResponse(BaseModel):
    """好友响应。"""

    user_id: UUID
    display_name: str
    avatar_initial: str
    became_friends_at: datetime
    mutual_friends: int


class FriendListResponse(BaseModel):
    """好友列表响应。"""

    friends: list[FriendResponse]
    total: int


# ===== Friend Requests =====


class FriendRequestCreate(BaseModel):
    """创建好友请求。"""

    message: str | None = Field(default=None, max_length=200)


class FriendRequestResponse(BaseModel):
    """好友请求响应。"""

    request_id: UUID
    from_user_id: UUID
    from_display_name: str
    from_avatar_initial: str
    message: str | None
    status: Literal["pending", "accepted", "rejected", "cancelled"]
    created_at: datetime


class FriendRequestListResponse(BaseModel):
    """好友请求列表响应。"""

    requests: list[FriendRequestResponse]


class FriendRequestStatusResponse(BaseModel):
    """好友请求状态响应。"""

    status: Literal["pending", "accepted", "rejected", "cancelled"]


# ===== User Profile =====


class UserProfilePublicResponse(BaseModel):
    """用户公开主页响应。"""

    user_id: UUID
    display_name: str
    avatar_initial: str
    joined_at: datetime
    level: Literal["beginner", "intermediate", "advanced", "native"]
    friends_count: int
    relationship: Literal["none", "pending_sent", "pending_received", "friend"]
    mutual_friends: int


class UserSearchResponse(BaseModel):
    """用户搜索结果。"""

    user_id: UUID
    display_name: str
    avatar_initial: str
    level: Literal["beginner", "intermediate", "advanced", "native"]
    friends_count: int
    relationship: Literal["none", "pending_sent", "pending_received", "friend"]


class UserSearchListResponse(BaseModel):
    """用户搜索列表响应。"""

    users: list[UserSearchResponse]
