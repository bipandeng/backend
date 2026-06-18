"""测试 config.py。"""

import pytest

from app.config import Settings, get_settings


def test_settings_default_values():
    """默认值符合开发环境预期。"""
    s = Settings()
    assert s.app_env == "development"
    assert s.app_port == 8000
    assert s.database_url.startswith("sqlite")
    assert s.jwt_algorithm == "HS256"


def test_get_settings_singleton():
    """get_settings 返回同一实例。"""
    s1 = get_settings()
    s2 = get_settings()
    assert s1 is s2


def test_settings_is_production_property():
    """is_production 在不同环境下正确判断。"""
    dev = Settings(app_env="development")
    prod = Settings(app_env="production", jwt_secret_key="x" * 32)
    assert dev.is_development is True
    assert dev.is_production is False
    assert prod.is_production is True
