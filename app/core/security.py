"""JWT token 生成与验证。"""

from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt

from app.config import settings
from app.exceptions import AuthError


def create_access_token(user_id: UUID) -> str:
    """生成 access token(60 分钟过期)。"""
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.access_token_expire_minutes
    )
    payload = {
        "sub": str(user_id),
        "type": "access",
        "exp": expire,
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_refresh_token(user_id: UUID) -> str:
    """生成 refresh token(30 天过期)。"""
    expire = datetime.now(timezone.utc) + timedelta(
        days=settings.refresh_token_expire_days
    )
    payload = {
        "sub": str(user_id),
        "type": "refresh",
        "exp": expire,
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_token(token: str, expected_type: str = "access") -> UUID:
    """解码 token 并返回 user_id。

    Raises:
        AuthError: token 无效、过期或类型错误
    """
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except jwt.ExpiredSignatureError as e:
        raise AuthError("Token 已过期") from e
    except jwt.InvalidTokenError as e:
        raise AuthError("Token 无效") from e

    if payload.get("type") != expected_type:
        raise AuthError(f"Token 类型错误,期望 {expected_type}")

    sub = payload.get("sub")
    if not sub:
        raise AuthError("Token 缺少 sub 字段")
    try:
        return UUID(sub)
    except ValueError as e:
        raise AuthError("Token sub 字段格式错误") from e