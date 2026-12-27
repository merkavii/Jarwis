"""Tests for YAML, .env, and Pydantic configuration loading."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.core.config import load_settings, save_user_settings
from app.core.exceptions import ConfigurationError


def test_load_default_settings() -> None:
    settings = load_settings()
    assert settings.app.name == "JARVIS"
    assert settings.app.default_language in ("fa", "en")
    assert settings.ai.active_provider in ("gemini", "ollama")
    assert settings.resolve_path(settings.storage.models_dir).drive.upper() != "C:"


def test_user_override_and_save(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JARVIS_DEFAULT_LANGUAGE", raising=False)
    base_cfg = tmp_path / "settings.yaml"
    user_cfg = tmp_path / "user_settings.yaml"
    base_cfg.write_text("app:\n  name: JARVIS\n  default_language: fa\n", encoding="utf-8")

    settings = load_settings(config_path=base_cfg, user_config_path=user_cfg, env_file=tmp_path / ".env")
    assert settings.app.default_language == "fa"

    settings.app.default_language = "en"
    save_user_settings(settings, target_path=user_cfg)

    reloaded = load_settings(config_path=base_cfg, user_config_path=user_cfg, env_file=tmp_path / ".env")
    assert reloaded.app.default_language == "en"


def test_env_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    base_cfg = tmp_path / "settings.yaml"
    base_cfg.write_text("app:\n  default_language: fa\n", encoding="utf-8")
    monkeypatch.setenv("JARVIS_DEFAULT_LANGUAGE", "en")

    settings = load_settings(
        config_path=base_cfg,
        user_config_path=tmp_path / "missing_user.yaml",
        env_file=tmp_path / ".env",
    )
    assert settings.app.default_language == "en"


def test_invalid_yaml_raises_configuration_error(tmp_path: Path) -> None:
    bad_cfg = tmp_path / "bad.yaml"
    bad_cfg.write_text("- not a mapping\n", encoding="utf-8")
    with pytest.raises(ConfigurationError):
        load_settings(config_path=bad_cfg, user_config_path=tmp_path / "none.yaml", env_file=tmp_path / ".env")
