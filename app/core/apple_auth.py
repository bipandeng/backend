"""Apple identity_token 验证。"""

import json
from typing import Any

import httpx
import jwt
from jwt.algorithms import RSAAlgorithm
from loguru import logger

from app.config import settings
from app.exceptions import AuthError

APPLE_JWKS_URL = "https://appleid.apple.com/auth/keys"
APPLE_ISSUER = "https://appleid.apple.com"
_jwks_cache: dict[str, Any] | None = None


async def _fetch_jwks() -> dict[str, Any]:
    """从 Apple JWKS endpoint 拉取公钥(带缓存)。"""
    global _jwks_cache
    if _jwks_cache is not None:
        return _jwks_cache

    async with httpx.AsyncClient() as client:
        response = await client.get(APPLE_JWKS_URL, timeout=5.0)
        response.raise_for_status()
        _jwks_cache = response.json()
    return _jwks_cache


def _find_key(jwks: dict[str, Any], kid: str) -> dict[str, Any] | None:
    """在 JWKS 中按 kid 找 key。"""
    for key in jwks.get("keys", []):
        if key.get("kid") == kid:
            return key
    return None


async def verify_apple_token(identity_token: str) -> dict[str, Any]:
    """验证 Apple identity_token 并返回 claims。

    Args:
        identity_token: iOS 端 Sign in with Apple 拿到的 JWT

    Returns:
        claims dict(包含 sub = Apple user ID)

    Raises:
        AuthError: 验证失败
    """
    try:
        unverified_header = jwt.get_unverified_header(identity_token)
    except jwt.InvalidTokenError as e:
        raise AuthError("Apple token 格式错误") from e

    kid = unverified_header.get("kid")
    if not kid:
        raise AuthError("Apple token 缺少 kid")

    jwks = await _fetch_jwks()
    key_data = _find_key(jwks, kid)
    if not key_data:
        # 清缓存重试(可能是 Apple 轮换了 key)
        global _jwks_cache
        _jwks_cache = None
        jwks = await _fetch_jwks()
        key_data = _find_key(jwks, kid)
        if not key_data:
            raise AuthError("Apple token kid 不在 JWKS 中")

    public_key = RSAAlgorithm.from_jwk(json.dumps(key_data))

    try:
        claims = jwt.decode(
            identity_token,
            public_key,
            algorithms=["RS256"],
            audience=settings.apple_bundle_id,
            issuer=APPLE_ISSUER,
        )
    except jwt.ExpiredSignatureError as e:
        raise AuthError("Apple token 已过期") from e
    except jwt.InvalidTokenError as e:
        raise AuthError(f"Apple token 验证失败: {e}") from e

    if "sub" not in claims:
        raise AuthError("Apple token 缺少 sub 字段")

    logger.info(f"Apple token 验证成功: sub={claims['sub'][:8]}...")
    return claims
