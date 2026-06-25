from __future__ import annotations

import importlib


def test_default_config_deepseek_api_key_is_none_when_env_unset(monkeypatch):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)

    import app.config as config

    config = importlib.reload(config)

    assert config.DEFAULT_CONFIG.deepseek_api_key is None


def test_app_config_reads_deepseek_api_key_from_env(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-deepseek-key")

    from app.config import AppConfig

    assert AppConfig().deepseek_api_key == "test-deepseek-key"


def test_external_code_sharing_is_disabled_by_default():
    from app.config import AppConfig

    assert AppConfig().allow_external_code_sharing is False
