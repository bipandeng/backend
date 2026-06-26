"""FastAPI 应用入口(整合所有模块)。"""

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from app.config import settings
from app.database import create_db_and_tables

# 导入所有模型以确保 SQLModel.metadata 注册完整
from app.modules.user.models import User, RefreshToken, LearnedWord  # noqa: F401
from app.modules.content.models import Character, Scene  # noqa: F401
from app.modules.chat.models import Conversation, Message, ConversationParticipant  # noqa: F401
from app.modules.user_content.models import UserScene, UserCharacter  # noqa: F401
from app.modules.account.models import UserFavoriteCharacter, UserFavoriteScene, UserSceneDownload  # noqa: F401
from app.modules.social.models import FriendRequest, Friendship  # noqa: F401

from app.modules.account.routes import router as account_router
from app.modules.chat.routes import router as chat_router
from app.modules.content.routes import router as content_router
from app.modules.dictionary.routes import router as dictionary_router
from app.modules.social.routes import router as social_router, users_router as social_users_router
from app.modules.stats.routes import router as stats_router
from app.modules.user_content.routes import router as user_content_router
from app.modules.user.routes import router as user_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """应用生命周期:启动建表 / 关闭清理。"""
    logger.info(f"启动 {settings.app_env} 环境")
    # 开发环境启动时自动建表(生产用 Alembic)
    if settings.is_development:
        await create_db_and_tables()
    yield
    logger.info("关闭")


app = FastAPI(
    title="LinguaScene Backend",
    version="0.1.0",
    description="LinguaScene iOS app 后端服务",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["meta"])
def health() -> dict:
    """健康检查。"""
    return {
        "status": "ok",
        "env": settings.app_env,
        "version": "0.1.0",
    }


# 路由挂载
app.include_router(user_router)  # /api/v1/auth/*
app.include_router(stats_router)  # /api/v1/me/* (stats, preferences, recommendations, learned-words, delete)
app.include_router(
    account_router
)  # /api/v1/me/* (qrcode, level, reminder, favorites, downloads, delete)
app.include_router(content_router)  # /api/v1/characters/* + /api/v1/scenes/*
app.include_router(chat_router)  # /api/v1/chat/*
app.include_router(dictionary_router)  # /api/v1/dictionary/*
app.include_router(user_content_router)  # /api/v1/me/scenes + /api/v1/me/characters
app.include_router(social_router)  # /api/v1/me/friends + /api/v1/me/friends/requests
app.include_router(social_users_router)  # /api/v1/users/*
