"""社交系统业务逻辑层（Phase 4）。"""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.modules.account.level import calculate_level
from app.modules.account.repository import (
    count_user_conversations,
    count_user_scenes_completed,
    get_user_total_minutes,
)
from app.modules.social.repository import (
    FriendRequestRepository,
    FriendshipRepository,
    UserSearchRepository,
)
from app.modules.social.schemas import (
    FriendListResponse,
    FriendRequestCreate,
    FriendRequestListResponse,
    FriendRequestResponse,
    FriendRequestStatusResponse,
    FriendResponse,
    UserProfilePublicResponse,
    UserSearchListResponse,
    UserSearchResponse,
)
from app.modules.user.models import User
from app.modules.user.service import UserService


def get_avatar_initial(display_name: str) -> str:
    """从 displayName 提取首字母（大写）。"""
    name = display_name.strip()
    if not name:
        return "?"
    return name[0].upper()


class FriendRequestService:
    """好友请求服务。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = FriendRequestRepository(session)
        self.friendship_repo = FriendshipRepository(session)
        self.user_service = UserService(session)

    async def send_request(
        self,
        from_user_id: UUID,
        to_user_id: UUID,
        data: FriendRequestCreate,
    ) -> FriendRequestResponse:
        """发送好友请求。"""
        # 不能给自己发
        if from_user_id == to_user_id:
            raise ForbiddenError("不能给自己发送好友请求")

        # 检查目标用户是否存在
        to_user = await self.user_service.get_me(to_user_id)
        if not to_user:
            raise NotFoundError("目标用户不存在")

        # 检查是否已是好友
        if await self.friendship_repo.exists(from_user_id, to_user_id):
            raise ConflictError("已经是好友")

        # 检查是否已有 pending 请求
        if await self.repo.exists_pending(from_user_id, to_user_id):
            raise ConflictError("已发送过好友请求")

        # 创建请求
        request = await self.repo.create(
            from_user_id=from_user_id,
            to_user_id=to_user_id,
            message=data.message,
        )

        # 获取发送者信息
        from_user = await self.user_service.get_me(from_user_id)
        return FriendRequestResponse(
            request_id=request.id,
            from_user_id=request.from_user_id,
            from_display_name=from_user.display_name,
            from_avatar_initial=get_avatar_initial(from_user.display_name),
            message=request.message,
            status=request.status,  # type: ignore[arg-type]
            created_at=request.created_at,
        )

    async def accept_request(
        self,
        request_id: UUID,
        user_id: UUID,
    ) -> FriendRequestStatusResponse:
        """接受好友请求。"""
        request = await self.repo.get_by_id(request_id)
        if not request:
            raise NotFoundError("好友请求不存在")

        # 只有接收者可以接受
        if request.to_user_id != user_id:
            raise ForbiddenError("无权操作此请求")

        # 只有 pending 状态可以接受
        if request.status != "pending":
            raise ConflictError("请求已处理")

        # 更新状态
        await self.repo.update_status(request_id, "accepted")

        # 创建双向好友关系
        await self.friendship_repo.create_bidirectional(request.from_user_id, request.to_user_id)

        return FriendRequestStatusResponse(status="accepted")  # type: ignore[arg-type]

    async def reject_request(
        self,
        request_id: UUID,
        user_id: UUID,
    ) -> FriendRequestStatusResponse:
        """拒绝好友请求。"""
        request = await self.repo.get_by_id(request_id)
        if not request:
            raise NotFoundError("好友请求不存在")

        if request.to_user_id != user_id:
            raise ForbiddenError("无权操作此请求")

        if request.status != "pending":
            raise ConflictError("请求已处理")

        await self.repo.update_status(request_id, "rejected")
        return FriendRequestStatusResponse(status="rejected")  # type: ignore[arg-type]

    async def cancel_request(
        self,
        request_id: UUID,
        user_id: UUID,
    ) -> FriendRequestStatusResponse:
        """取消好友请求（发起方）。"""
        request = await self.repo.get_by_id(request_id)
        if not request:
            raise NotFoundError("好友请求不存在")

        # 只有发起者可以取消
        if request.from_user_id != user_id:
            raise ForbiddenError("无权操作此请求")

        if request.status != "pending":
            raise ConflictError("请求已处理")

        await self.repo.update_status(request_id, "cancelled")
        return FriendRequestStatusResponse(status="cancelled")  # type: ignore[arg-type]

    async def list_incoming_requests(
        self,
        user_id: UUID,
        status: str = "pending",
    ) -> FriendRequestListResponse:
        """列出入站好友请求。"""
        requests = await self.repo.list_incoming(user_id, status)
        responses = []
        for request in requests:
            from_user = await self.user_service.get_me(request.from_user_id)
            responses.append(
                FriendRequestResponse(
                    request_id=request.id,
                    from_user_id=request.from_user_id,
                    from_display_name=from_user.display_name,
                    from_avatar_initial=get_avatar_initial(from_user.display_name),
                    message=request.message,
                    status=request.status,  # type: ignore[arg-type]
                    created_at=request.created_at,
                )
            )
        return FriendRequestListResponse(requests=responses)


class FriendsService:
    """好友服务。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = FriendshipRepository(session)
        self.user_service = UserService(session)

    async def list_friends(self, user_id: UUID) -> FriendListResponse:
        """列出用户好友。"""
        friendships = await self.repo.list_friends(user_id)
        friends = []
        for friendship in friendships:
            friend_user = await self.user_service.get_me(friendship.friend_id)
            mutual_count = await self.repo.count_mutual_friends(user_id, friendship.friend_id)
            friends.append(
                FriendResponse(
                    user_id=friend_user.id,
                    display_name=friend_user.display_name,
                    avatar_initial=get_avatar_initial(friend_user.display_name),
                    became_friends_at=friendship.created_at,
                    mutual_friends=mutual_count,
                )
            )
        return FriendListResponse(friends=friends, total=len(friends))

    async def delete_friend(self, user_id: UUID, friend_id: UUID) -> None:
        """删除好友。"""
        deleted = await self.repo.delete_bidirectional(user_id, friend_id)
        if deleted == 0:
            raise NotFoundError("不是好友")


class UserProfileService:
    """用户公开主页服务。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.friend_repo = FriendshipRepository(session)
        self.request_repo = FriendRequestRepository(session)
        self.search_repo = UserSearchRepository(session)
        self.user_service = UserService(session)

    async def get_public_profile(
        self,
        viewer_id: UUID,
        target_id: UUID,
    ) -> UserProfilePublicResponse:
        """获取用户公开主页。"""
        # 不能查看自己
        if viewer_id == target_id:
            raise NotFoundError("无法查看自己的公开主页")

        # 获取目标用户
        target_user = await self.user_service.get_me(target_id)
        if not target_user:
            raise NotFoundError("用户不存在")

        # 计算 relationship
        relationship = await self._compute_relationship(viewer_id, target_id)

        # 获取等级
        level_response = await self._get_user_level(target_id)

        # 统计好友数
        friends_count = await self.friend_repo.count_friends(target_id)

        # 统计共同好友数
        mutual_friends = await self.friend_repo.count_mutual_friends(viewer_id, target_id)

        return UserProfilePublicResponse(
            user_id=target_user.id,
            display_name=target_user.display_name,
            avatar_initial=get_avatar_initial(target_user.display_name),
            joined_at=target_user.created_at,
            level=level_response,  # type: ignore[arg-type]
            friends_count=friends_count,
            relationship=relationship,  # type: ignore[arg-type]
            mutual_friends=mutual_friends,
        )

    async def search_users(
        self,
        viewer_id: UUID,
        query: str,
        limit: int = 20,
    ) -> UserSearchListResponse:
        """搜索用户。"""
        if len(query) < 2:
            from fastapi import HTTPException

            raise HTTPException(status_code=422, detail="搜索词至少 2 个字符")

        users = await self.search_repo.search_by_display_name(query, viewer_id, limit)
        responses = []
        for user in users:
            relationship = await self._compute_relationship(viewer_id, user.id)
            friends_count = await self.friend_repo.count_friends(user.id)
            level_response = await self._get_user_level(user.id)
            responses.append(
                UserSearchResponse(
                    user_id=user.id,
                    display_name=user.display_name,
                    avatar_initial=get_avatar_initial(user.display_name),
                    level=level_response,  # type: ignore[arg-type]
                    friends_count=friends_count,
                    relationship=relationship,  # type: ignore[arg-type]
                )
            )
        return UserSearchListResponse(users=responses)

    async def _compute_relationship(self, viewer_id: UUID, target_id: UUID) -> str:
        """计算 viewer 与 target 的关系。"""
        # 1. 是否已是好友
        if await self.friend_repo.exists(viewer_id, target_id):
            return "friend"

        # 2. 是否收到对方的请求（pending_received）
        if await self.request_repo.exists_pending(target_id, viewer_id):
            return "pending_received"

        # 3. 是否已发送请求给对方（pending_sent）
        if await self.request_repo.exists_pending(viewer_id, target_id):
            return "pending_sent"

        return "none"

    async def _get_user_level(self, user_id: UUID) -> str:
        """获取用户等级（仅返回等级名称）。"""
        conversations = await count_user_conversations(self.session, user_id)
        scenes_completed = await count_user_scenes_completed(self.session, user_id)
        total_minutes = await get_user_total_minutes(self.session, user_id)
        level_response = calculate_level(
            conversations=conversations,
            scenes_completed=scenes_completed,
            total_minutes=total_minutes,
        )
        return level_response.current_level
