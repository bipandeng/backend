"""FastAPI 应用入口(整合所有模块)。"""

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from app.config import settings
from app.database import create_db_and_tables
from app.modules.chat.routes import router as chat_router
from app.modules.content.routes import router as content_router
from app.modules.dictionary.routes import router as dictionary_router
from app.modules.user.learned_words_routes import router as me_router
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
app.include_router(user_router)           # /api/v1/auth/*
app.include_router(me_router)              # /api/v1/me/*
app.include_router(content_router)         # /api/v1/characters/* + /api/v1/scenes/*
app.include_router(chat_router)            # /api/v1/chat/*
app.include_router(dictionary_router)     # /api/v1/dictionary/*
app.include_router(user_content_router)    # /api/v1/me/scenes + /api/v1/me/characters