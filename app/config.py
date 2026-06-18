"""应用配置 - 通过环境变量加载,Pydantic Settings 提供类型校验。"""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """应用全局配置。"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_env: Literal["development", "staging", "production"] = "development"
    app_debug: bool = True
    app_port: int = 8000

    # Database
    database_url: str = "sqlite:///./lingua_scene.db"

    # JWT
    jwt_secret_key: str = "dev-only-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 30

    # Apple Sign In
    apple_bundle_id: str = "com.lingua.scene"
    apple_team_id: str | None = None

    # DeepSeek
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com/v1"
    deepseek_model: str = "deepseek-chat"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Free Dictionary API
    free_dict_base_url: str = "https://api.dictionaryapi.dev/api/v2/entries/en"

    # CORS
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    # Logging
    log_level: str = "INFO"

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    """返回 Settings 单例。"""
    return Settings()


settings = get_settings()
