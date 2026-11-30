"""SECRET_KEY 生产环境强制校验测试"""
import pytest

from config.settings import Settings, ensure_secure_secret_key

_STRONG_KEY = "a" * 40


def test_development_allows_default_key():
    ensure_secure_secret_key(Settings(ENVIRONMENT="development"))


def test_production_rejects_default_key():
    with pytest.raises(RuntimeError):
        ensure_secure_secret_key(
            Settings(ENVIRONMENT="production", SECRET_KEY="change-me-in-production")
        )


def test_production_rejects_empty_key():
    with pytest.raises(RuntimeError):
        ensure_secure_secret_key(Settings(ENVIRONMENT="production", SECRET_KEY=""))


def test_production_rejects_short_key():
    with pytest.raises(RuntimeError):
        ensure_secure_secret_key(Settings(ENVIRONMENT="production", SECRET_KEY="short-key"))


def test_production_accepts_strong_key():
    ensure_secure_secret_key(Settings(ENVIRONMENT="production", SECRET_KEY=_STRONG_KEY))
