"""FastAPI 应用入口。"""

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from app.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """应用生命周期。"""
    logger.info(f"启动 {settings.app_env} 环境")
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