"""社交系统数据访问层（Phase 4）。"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.datetime_utils import now_naive
from app.modules.social.models import Friendship, FriendRequest
from app.modules.user.models import User


class FriendRequestRepository:
    """好友请求表 CRUD。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, request_id: UUID) -> FriendRequest | None:
        """通过 ID 查询请求。"""
        result = await self.session.execute(
            select(FriendRequest).where(FriendRequest.id == request_id)
        )
        return result.scalar_one_or_none()

    async def get_pending(self, from_user_id: UUID, to_user_id: UUID) -> FriendRequest | None:
        """查询 pending 状态的请求。"""
        result = await self.session.execute(
            select(FriendRequest).where(
                FriendRequest.from_user_id == from_user_id,
                FriendRequest.to_user_id == to_user_id,
                FriendRequest.status == "pending",
            )
        )
        return result.scalar_one_or_none()

    async def exists_pending(self, from_user_id: UUID, to_user_id: UUID) -> bool:
        """检查是否存在 pending 请求。"""
        result = await self.session.execute(
            select(FriendRequest.id).where(
                FriendRequest.from_user_id == from_user_id,
                FriendRequest.to_user_id == to_user_id,
                FriendRequest.status == "pending",
            )
        )
        return result.scalar_one_or_none() is not None

    async def list_incoming(self, to_user_id: UUID, status: str = "pending") -> list[FriendRequest]:
        """列出入站请求。"""
        result = await self.session.execute(
            select(FriendRequest)
            .where(
                FriendRequest.to_user_id == to_user_id,
                FriendRequest.status == status,
            )
            .order_by(FriendRequest.created_at.desc())
        )
        return list(result.scalars().all())

    async def create(
        self,
        from_user_id: UUID,
        to_user_id: UUID,
        message: str | None = None,
    ) -> FriendRequest:
        """创建好友请求。"""
        request = FriendRequest(
            from_user_id=from_user_id,
            to_user_id=to_user_id,
            message=message,
            status="pending",
        )
        self.session.add(request)
        await self.session.commit()
        await self.session.refresh(request)
        return request

    async def update_status(self, request_id: UUID, status: str) -> FriendRequest | None:
        """更新请求状态。"""
        result = await self.session.execute(
            select(FriendRequest).where(FriendRequest.id == request_id)
        )
        request = result.scalar_one_or_none()
        if request:
            request.status = status
            request.updated_at = now_naive()
            await self.session.commit()
            await self.session.refresh(request)
        return request

    async def delete_all_for_user(self, user_id: UUID) -> int:
        """删除用户所有请求（发起或接收）。"""
        result = await self.session.execute(
            delete(FriendRequest).where(
                (FriendRequest.from_user_id == user_id) | (FriendRequest.to_user_id == user_id)
            )
        )
        return result.rowcount


class FriendshipRepository:
    """好友关系表 CRUD。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def exists(self, user_id: UUID, friend_id: UUID) -> bool:
        """检查是否已是好友（单向查询）。"""
        result = await self.session.execute(
            select(Friendship).where(
                Friendship.user_id == user_id,
                Friendship.friend_id == friend_id,
            )
        )
        return result.scalar_one_or_none() is not None

    async def create(self, user_id: UUID, friend_id: UUID) -> None:
        """创建好友关系（单向）。"""
        friendship = Friendship(user_id=user_id, friend_id=friend_id)
        self.session.add(friendship)

    async def create_bidirectional(self, user_id: UUID, friend_id: UUID) -> None:
        """创建双向好友关系。"""
        await self.create(user_id, friend_id)
        await self.create(friend_id, user_id)
        await self.session.commit()

    async def delete_bidirectional(self, user_id: UUID, friend_id: UUID) -> int:
        """删除双向好友关系。"""
        result = await self.session.execute(
            delete(Friendship).where(
                ((Friendship.user_id == user_id) & (Friendship.friend_id == friend_id))
                | ((Friendship.user_id == friend_id) & (Friendship.friend_id == user_id))
            )
        )
        await self.session.commit()
        return result.rowcount

    async def list_friends(self, user_id: UUID) -> list[Friendship]:
        """列出用户的所有好友。"""
        result = await self.session.execute(
            select(Friendship)
            .where(Friendship.user_id == user_id)
            .order_by(Friendship.created_at.desc())
        )
        return list(result.scalars().all())

    async def count_friends(self, user_id: UUID) -> int:
        """统计用户好友数。"""
        result = await self.session.execute(
            select(func.count(Friendship.friend_id)).where(Friendship.user_id == user_id)
        )
        return result.scalar_one()

    async def count_mutual_friends(self, user_id: UUID, friend_id: UUID) -> int:
        """统计两个用户的共同好友数。"""
        # 子查询：user_id 的好友集合
        subquery1 = select(Friendship.friend_id).where(Friendship.user_id == user_id)
        # 子查询：friend_id 的好友集合
        subquery2 = select(Friendship.friend_id).where(Friendship.user_id == friend_id)
        # 交集
        result = await self.session.execute(
            select(func.count())
            .where(Friendship.friend_id.in_(subquery1))
            .where(Friendship.friend_id.in_(subquery2))
        )
        return result.scalar_one()

    async def delete_all_for_user(self, user_id: UUID) -> int:
        """删除用户所有好友关系。"""
        result = await self.session.execute(
            delete(Friendship).where(
                (Friendship.user_id == user_id) | (Friendship.friend_id == user_id)
            )
        )
        return result.rowcount


class UserSearchRepository:
    """用户搜索查询。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def search_by_display_name(
        self,
        query: str,
        exclude_user_id: UUID,
        limit: int = 20,
    ) -> list[User]:
        """按 displayName 搜索用户（排除自己 + 软删除）。"""
        result = await self.session.execute(
            select(User)
            .where(
                User.display_name.ilike(f"%{query}%"),
                User.id != exclude_user_id,
                User.del_flag == 0,
            )
            .limit(limit)
        )
        return list(result.scalars().all())
