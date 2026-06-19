"""用户业务逻辑层。"""

import hashlib
from datetime import datetime, timedelta, timezone
from app.core.datetime_utils import now_naive
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.password import hash_password, verify_password
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
)
from app.exceptions import AuthError, ConflictError, NotFoundError
from app.modules.user.models import User
from app.modules.user.repository import RefreshTokenRepository, UserRepository
from app.modules.user.schemas import (
    AppleSignInRequest,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserResponse,
    UserUpdate,
)


class UserService:
    """用户业务逻辑。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.user_repo = UserRepository(session)
        self.rt_repo = RefreshTokenRepository(session)

    # ----- register / login / refresh / logout -----

    async def register(self, data: UserCreate) -> TokenResponse:
        """邮箱注册。

        处理已注销账号重新注册的情况:
        - 正常账号( del_flag=0) → ConflictError 邮箱已被注册
        - 已注销账号(del_flag=1) → 恢复账号(重置 del_flag=0,更新密码和昵称)
        """
        # 查询所有匹配 email 的用户(包括已注销)
        existing = await self.user_repo.get_by_email_including_deleted(data.email)

        if existing:
            if existing.del_flag == 0:
                # 正常账号,邮箱已被注册
                raise ConflictError("邮箱已被注册")
            else:
                # 已注销账号,恢复账号
                existing.del_flag = 0
                existing.deleted_at = None
                existing.password_hash = hash_password(data.password)
                existing.display_name = data.display_name
                existing.updated_at = now_naive()
                await self.session.commit()
                await self.session.refresh(existing)
                return await self._build_token_response(existing)

        # 新建用户
        user = await self.user_repo.create(
            email=data.email,
            password_hash=hash_password(data.password),
            display_name=data.display_name,
        )
        return await self._build_token_response(user)

    async def login(self, data: UserLogin) -> TokenResponse:
        """邮箱登录。"""
        user = await self.user_repo.get_by_email(data.email)
        if not user or not user.password_hash:
            raise AuthError("邮箱或密码错误")
        if not verify_password(data.password, user.password_hash):
            raise AuthError("邮箱或密码错误")

        return await self._build_token_response(user)

    async def refresh(self, refresh_token: str) -> TokenResponse:
        """刷新 access token。"""
        user_id = decode_token(refresh_token, expected_type="refresh")

        token_hash = self._hash_token(refresh_token)
        rt = await self.rt_repo.get_by_hash(token_hash)
        if not rt or rt.revoked_at is not None or rt.expires_at < now_naive():
            raise AuthError("Refresh token 无效")

        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise NotFoundError("用户不存在")

        return await self._build_token_response(user)

    async def logout(self, refresh_token: str) -> None:
        """登出(撤销 refresh token)。"""
        token_hash = self._hash_token(refresh_token)
        rt = await self.rt_repo.get_by_hash(token_hash)
        if rt and rt.revoked_at is None:
            await self.rt_repo.revoke(rt)

    # ----- me -----

    async def get_me(self, user_id: UUID) -> User:
        """获取当前用户。"""
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise NotFoundError("用户不存在")
        return user

    async def update_me(self, user_id: UUID, data: UserUpdate) -> User:
        """更新用户档案。"""
        user = await self.get_me(user_id)
        return await self.user_repo.update(user, **data.model_dump(exclude_unset=True))

    async def delete_account(self, user_id: UUID) -> None:
        """注销账号（软删除）。"""
        user = await self.get_me(user_id)
        await self.user_repo.soft_delete(user)

    # ----- Apple -----

    async def login_with_apple(self, data: AppleSignInRequest, claims: dict) -> TokenResponse:
        """Apple Sign In:已通过 verify_apple_token 验证 → 查找/创建用户 → 返回 tokens。"""
        apple_user_id = claims["sub"]

        user = await self.user_repo.get_by_apple_id(apple_user_id)
        if not user and claims.get("email"):
            user = await self.user_repo.get_by_email(claims["email"])

        if user:
            if not user.apple_user_id:
                user.apple_user_id = apple_user_id
                await self.session.commit()
        else:
            email = claims.get("email") or f"{apple_user_id}@apple.privaterelay"
            user = await self.user_repo.create(
                email=email,
                password_hash=None,
                display_name=data.user.display_name or "Apple User",
                apple_user_id=apple_user_id,
            )

        return await self._build_token_response(user)

    # ----- private helpers -----

    async def _build_token_response(self, user: User) -> TokenResponse:
        """生成 token + 持久化 refresh token hash + 组装响应。"""
        access = create_access_token(user.id)
        refresh = create_refresh_token(user.id)

        token_hash = self._hash_token(refresh)
        await self.rt_repo.create(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=now_naive()
            + timedelta(days=settings.refresh_token_expire_days),
        )

        return TokenResponse(
            access_token=access,
            refresh_token=refresh,
            expires_in=settings.access_token_expire_minutes * 60,
            user=UserResponse(
                id=user.id,
                email=user.email,
                display_name=user.display_name,
                native_lang=user.native_lang,
                target_level=user.target_level,
                selected_goals=user.selected_goals,
                interests=user.interests,
                created_at=user.created_at,
            ),
        )

    @staticmethod
    def _hash_token(token: str) -> str:
        """SHA256 哈希 refresh token 用于存储。"""
        return hashlib.sha256(token.encode("utf-8")).hexdigest()