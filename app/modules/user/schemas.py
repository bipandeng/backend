"""用户模块 Pydantic schemas。"""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class UserCreate(BaseModel):
    """邮箱注册请求。"""

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=100)


class UserLogin(BaseModel):
    """邮箱登录请求。"""

    email: EmailStr
    password: str


class UserResponse(BaseModel):
    """用户响应(不含密码哈希)。"""

    id: UUID
    email: str
    display_name: str
    native_lang: str
    target_level: str
    selected_goals: list[str]
    interests: list[str]
    created_at: datetime


class TokenResponse(BaseModel):
    """认证 token 响应。"""

    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserResponse


class RefreshTokenRequest(BaseModel):
    """刷新 token 请求。"""

    refresh_token: str


class UserUpdate(BaseModel):
    """更新用户档案请求(所有字段可选)。"""

    display_name: str | None = Field(default=None, min_length=1, max_length=100)
    target_level: Literal["beginner", "intermediate", "advanced", "native"] | None = None
    selected_goals: list[str] | None = None
    interests: list[str] | None = None
    native_lang: Literal["zh-Hans", "zh-Hant", "en", "ja", "ko"] | None = None


class LearnedWordCreate(BaseModel):
    """添加生词请求(新需求:翻译+单词释义功能)。"""

    word: str = Field(min_length=1, max_length=100)
    translation: str | None = Field(default=None, max_length=200)
    context: str | None = Field(default=None, max_length=500)
    source: Literal["tap_lookup", "manual"] = "tap_lookup"


class LearnedWordResponse(BaseModel):
    """生词响应。"""

    id: UUID
    word: str
    translation: str | None
    mastery_level: int
    learned_at: datetime


class AppleUserInfo(BaseModel):
    """iOS 端 Sign in with Apple 拿到的用户信息。"""

    apple_user_id: str = Field(min_length=1, max_length=255)
    email: EmailStr | None = None
    display_name: str | None = Field(default=None, max_length=100)


class AppleSignInRequest(BaseModel):
    """Apple 登录请求。"""

    identity_token: str
    authorization_code: str
    user: AppleUserInfo
