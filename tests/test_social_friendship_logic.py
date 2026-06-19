"""社交系统 service 层单元测试。"""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.modules.social.models import FriendRequest, Friendship
from app.modules.social.repository import FriendRequestRepository, FriendshipRepository
from app.modules.social.service import FriendRequestService, FriendsService
from app.modules.user.models import User


@pytest.fixture
async def test_user(db_session: AsyncSession):
    """创建测试用户。"""
    user = User(
        id=uuid.uuid4(),
        email=f"test_{uuid.uuid4()}@example.com",
        display_name="Test User",
        password_hash="hash",
    )
    db_session.add(user)
    await db_session.commit()
    return user


@pytest.fixture
async def test_user2(db_session: AsyncSession):
    """创建第二个测试用户。"""
    user = User(
        id=uuid.uuid4(),
        email=f"test2_{uuid.uuid4()}@example.com",
        display_name="Test User 2",
        password_hash="hash",
    )
    db_session.add(user)
    await db_session.commit()
    return user


async def test_send_request_to_self(db_session, test_user):
    """给自己发请求 → ForbiddenError。"""
    service = FriendRequestService(db_session)
    from app.modules.social.schemas import FriendRequestCreate

    with pytest.raises(ForbiddenError, match="不能给自己发送好友请求"):
        await service.send_request(
            test_user.id,
            test_user.id,
            FriendRequestCreate(message="Hi"),
        )


async def test_send_request_nonexistent_user(db_session, test_user):
    """给不存在的用户发请求 → NotFoundError。"""
    service = FriendRequestService(db_session)
    from app.modules.social.schemas import FriendRequestCreate

    with pytest.raises(NotFoundError, match="目标用户不存在"):
        await service.send_request(
            test_user.id,
            uuid.uuid4(),
            FriendRequestCreate(message="Hi"),
        )


async def test_send_request_duplicate(db_session, test_user, test_user2):
    """重复发请求 → ConflictError。"""
    service = FriendRequestService(db_session)
    from app.modules.social.schemas import FriendRequestCreate

    # 第一次发送
    await service.send_request(
        test_user.id,
        test_user2.id,
        FriendRequestCreate(message="Hi"),
    )

    # 第二次发送 → 冲突
    with pytest.raises(ConflictError, match="已发送过好友请求"):
        await service.send_request(
            test_user.id,
            test_user2.id,
            FriendRequestCreate(message="Hi again"),
        )


async def test_accept_request(db_session, test_user, test_user2):
    """接受请求 → 创建双向好友关系。"""
    service = FriendRequestService(db_session)
    from app.modules.social.schemas import FriendRequestCreate

    # 发送请求
    request = await service.send_request(
        test_user.id,
        test_user2.id,
        FriendRequestCreate(message="Hi"),
    )

    # 接受请求
    result = await service.accept_request(request.request_id, test_user2.id)
    assert result.status == "accepted"

    # 验证双向好友关系
    friendship_repo = FriendshipRepository(db_session)
    assert await friendship_repo.exists(test_user.id, test_user2.id)
    assert await friendship_repo.exists(test_user2.id, test_user.id)


async def test_reject_request(db_session, test_user, test_user2):
    """拒绝请求 → 状态变为 rejected。"""
    service = FriendRequestService(db_session)
    from app.modules.social.schemas import FriendRequestCreate

    request = await service.send_request(
        test_user.id,
        test_user2.id,
        FriendRequestCreate(message="Hi"),
    )

    result = await service.reject_request(request.request_id, test_user2.id)
    assert result.status == "rejected"


async def test_cancel_request(db_session, test_user, test_user2):
    """取消请求 → 状态变为 cancelled。"""
    service = FriendRequestService(db_session)
    from app.modules.social.schemas import FriendRequestCreate

    request = await service.send_request(
        test_user.id,
        test_user2.id,
        FriendRequestCreate(message="Hi"),
    )

    result = await service.cancel_request(request.request_id, test_user.id)
    assert result.status == "cancelled"


async def test_accept_request_wrong_user(db_session, test_user, test_user2):
    """非接收者接受请求 → ForbiddenError。"""
    service = FriendRequestService(db_session)
    from app.modules.social.schemas import FriendRequestCreate

    request = await service.send_request(
        test_user.id,
        test_user2.id,
        FriendRequestCreate(message="Hi"),
    )

    # test_user 尝试接受（但他是发送者，不是接收者）
    with pytest.raises(ForbiddenError, match="无权操作此请求"):
        await service.accept_request(request.request_id, test_user.id)


async def test_delete_friend(db_session, test_user, test_user2):
    """删除好友 → 双向关系都删除。"""
    service = FriendsService(db_session)
    friendship_repo = FriendshipRepository(db_session)

    # 先创建双向好友关系
    await friendship_repo.create_bidirectional(test_user.id, test_user2.id)

    # 删除好友
    await service.delete_friend(test_user.id, test_user2.id)

    # 验证双向关系都已删除
    assert not await friendship_repo.exists(test_user.id, test_user2.id)
    assert not await friendship_repo.exists(test_user2.id, test_user.id)


async def test_delete_friend_not_friends(db_session, test_user, test_user2):
    """删除非好友 → NotFoundError。"""
    service = FriendsService(db_session)

    with pytest.raises(NotFoundError, match="不是好友"):
        await service.delete_friend(test_user.id, test_user2.id)
