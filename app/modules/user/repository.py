"""用户数据访问层。"""

from datetime import datetime
from app.core.datetime_utils import now_naive
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.user.models import RefreshToken, User


class UserRepository:
    """User 表 CRUD。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, user_id: UUID) -> User | None:
        """通过 ID 查询。"""
        result = await self.session.execute(
            select(User).where(User.id == user_id)
        )
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        """通过邮箱查询（排除已注销账号）。"""
        result = await self.session.execute(
            select(User).where(User.email == email, User.del_flag == 0)
        )
        return result.scalar_one_or_none()

    async def get_by_email_including_deleted(self, email: str) -> User | None:
        """通过邮箱查询（包括已注销账号，用于重新注册时恢复账号）。"""
        result = await self.session.execute(
            select(User).where(User.email == email)
        )
        return result.scalar_one_or_none()

    async def get_by_apple_id(self, apple_user_id: str) -> User | None:
        """通过 Apple user ID 查询。"""
        result = await self.session.execute(
            select(User).where(User.apple_user_id == apple_user_id)
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        email: str,
        password_hash: str | None,
        display_name: str,
        apple_user_id: str | None = None,
        **kwargs,
    ) -> User:
        """创建新用户。"""
        user = User(
            email=email,
            password_hash=password_hash,
            display_name=display_name,
            apple_user_id=apple_user_id,
            **kwargs,
        )
        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        return user

    async def update(self, user: User, **fields) -> User:
        """更新用户字段。"""
        for key, value in fields.items():
            if value is not None:
                setattr(user, key, value)
        user.updated_at = now_naive()
        await self.session.commit()
        await self.session.refresh(user)
        return user

    async def soft_delete(self, user: User) -> User:
        """软删除账号（设置 del_flag=1）。"""
        user.del_flag = 1
        user.deleted_at = now_naive()
        user.updated_at = now_naive()
        await self.session.commit()
        await self.session.refresh(user)
        return user


class RefreshTokenRepository:
    """RefreshToken 表 CRUD。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        user_id: UUID,
        token_hash: str,
        expires_at: datetime,
    ) -> RefreshToken:
        rt = RefreshToken(
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        self.session.add(rt)
        await self.session.commit()
        await self.session.refresh(rt)
        return rt

    async def get_by_hash(self, token_hash: str) -> RefreshToken | None:
        result = await self.session.execute(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        )
        return result.scalar_one_or_none()

    async def revoke(self, rt: RefreshToken) -> RefreshToken:
        rt.revoked_at = now_naive()
        await self.session.commit()
        await self.session.refresh(rt)
        return rt