"""Configuration management for JARVIS using YAML defaults, .env, and Pydantic models."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Literal

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field, ValidationError

from app.core.exceptions import ConfigurationError

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "settings.yaml"
DEFAULT_USER_CONFIG_PATH = PROJECT_ROOT / "config" / "user_settings.yaml"


class AppConfig(BaseModel):
    name: str = "JARVIS"
    version: str = "0.1.0"
    environment: Literal["development", "production", "test"] = "development"
    default_language: Literal["fa", "en"] = "fa"
    supported_languages: list[Literal["fa", "en"]] = Field(default_factory=lambda: ["fa", "en"])


class LoggingConfig(BaseModel):
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    json_format: bool = False
    log_dir: str = "logs"


class StorageConfig(BaseModel):
    """Non-C: storage paths for caches, browsers, and future AI models."""

    cache_dir: str = ".cache"
    models_dir: str = "data/models"
    pip_cache_dir: str = ".cache/pip"
    uv_cache_dir: str = ".cache/uv"
    hf_home: str = ".cache/huggingface"
    torch_home: str = ".cache/torch"
    playwright_browsers_dir: str = ".cache/ms-playwright"


class GeminiConfig(BaseModel):
    model: str = "gemini-3.5-flash-lite"
    live_model: str = "gemini-3.8-live"
    stt_model: str = "gemini-3.5-transcribe"
    tts_model: str = "gemini-3.8-flash-lite-tts"
    tts_voice: str = "Charon"
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_history_turns: int = Field(default=20, ge=1, le=200)


class OllamaConfig(BaseModel):
    host: str = "http://127.0.0.1:11434"
    model: str = "qwen2.5:3b"
    embed_model: str = "bge-m3:latest"


class AIConfig(BaseModel):
    active_provider: Literal["gemini", "ollama"] = "gemini"
    gemini: GeminiConfig = Field(default_factory=GeminiConfig)
    ollama: OllamaConfig = Field(default_factory=OllamaConfig)


class VoiceConfig(BaseModel):
    enabled: bool = False
    pipeline_backend: str = "pipecat"
    stt_backend: str = "faster-whisper"
    tts_backend: str = "piper"
    sample_rate: int = Field(default=16000, ge=8000, le=48000)
    channels: int = Field(default=1, ge=1, le=2)
    vad_enabled: bool = True
    barge_in_enabled: bool = True
    wake_word: str = "jarvis"


class VisionConfig(BaseModel):
    enabled: bool = False
    camera_index: int = Field(default=0, ge=0)
    max_fps: int = Field(default=5, ge=1, le=60)


class WindowsAutomationConfig(BaseModel):
    enabled: bool = False
    backend: str = "windows-mcp"
    require_confirmation_for_high_risk: bool = True


class BrowserAutomationConfig(BaseModel):
    enabled: bool = False
    backend: str = "browser-use"
    require_confirmation_for_sensitive_actions: bool = True
    prompt_injection_guard: bool = True


class AutomationConfig(BaseModel):
    windows: WindowsAutomationConfig = Field(default_factory=WindowsAutomationConfig)
    browser: BrowserAutomationConfig = Field(default_factory=BrowserAutomationConfig)


class MemoryConfig(BaseModel):
    enabled: bool = False
    backend: str = "mem0"
    short_term_max_messages: int = Field(default=30, ge=2, le=500)
    redact_sensitive_data: bool = True


class GUIConfig(BaseModel):
    theme: str = "dark-hud"
    rtl_for_persian: bool = True
    window_width: int = Field(default=1280, ge=640)
    window_height: int = Field(default=820, ge=480)


class JarvisSettings(BaseModel):
    """Root validated settings object for JARVIS."""

    project_root: Path = PROJECT_ROOT
    app: AppConfig = Field(default_factory=AppConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    ai: AIConfig = Field(default_factory=AIConfig)
    voice: VoiceConfig = Field(default_factory=VoiceConfig)
    vision: VisionConfig = Field(default_factory=VisionConfig)
    automation: AutomationConfig = Field(default_factory=AutomationConfig)
    memory: MemoryConfig = Field(default_factory=MemoryConfig)
    gui: GUIConfig = Field(default_factory=GUIConfig)

    def resolve_path(self, relative_or_abs: str | Path) -> Path:
        """Resolve a path relative to project_root when not already absolute."""
        path = Path(relative_or_abs)
        return path if path.is_absolute() else (self.project_root / path)


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _read_yaml_dict(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ConfigurationError(f"Failed to read YAML config '{path}': {exc}") from exc
    if loaded is None:
        return {}
    if not isinstance(loaded, dict):
        raise ConfigurationError(f"Config file '{path}' must contain a YAML mapping at root.")
    return loaded


def _apply_env_overrides(data: dict[str, Any]) -> dict[str, Any]:
    env_map: list[tuple[str, tuple[str, ...]]] = [
        ("JARVIS_APP_NAME", ("app", "name")),
        ("JARVIS_ENVIRONMENT", ("app", "environment")),
        ("JARVIS_DEFAULT_LANGUAGE", ("app", "default_language")),
        ("JARVIS_LOG_LEVEL", ("logging", "level")),
        ("JARVIS_CACHE_DIR", ("storage", "cache_dir")),
        ("JARVIS_MODELS_DIR", ("storage", "models_dir")),
        ("PIP_CACHE_DIR", ("storage", "pip_cache_dir")),
        ("UV_CACHE_DIR", ("storage", "uv_cache_dir")),
        ("HF_HOME", ("storage", "hf_home")),
        ("TORCH_HOME", ("storage", "torch_home")),
        ("PLAYWRIGHT_BROWSERS_PATH", ("storage", "playwright_browsers_dir")),
        ("JARVIS_ACTIVE_PROVIDER", ("ai", "active_provider")),
        ("JARVIS_GEMINI_MODEL", ("ai", "gemini", "model")),
        ("JARVIS_GEMINI_LIVE_MODEL", ("ai", "gemini", "live_model")),
        ("OLLAMA_HOST", ("ai", "ollama", "host")),
        ("JARVIS_OLLAMA_MODEL", ("ai", "ollama", "model")),
        ("JARVIS_OLLAMA_EMBED_MODEL", ("ai", "ollama", "embed_model")),
    ]
    updated = dict(data)
    for env_key, path_keys in env_map:
        val = os.environ.get(env_key)
        if not val:
            continue
        cursor = updated
        for segment in path_keys[:-1]:
            if segment not in cursor or not isinstance(cursor[segment], dict):
                cursor[segment] = {}
            cursor = cursor[segment]
        cursor[path_keys[-1]] = val
    return updated


def load_settings(
    config_path: Path | None = None,
    user_config_path: Path | None = None,
    env_file: Path | None = None,
) -> JarvisSettings:
    """Load settings from defaults YAML, user YAML overrides, .env, and environment variables."""
    dotenv_target = env_file or (PROJECT_ROOT / ".env")
    if dotenv_target.exists():
        load_dotenv(dotenv_path=dotenv_target, override=False)

    base_path = config_path or DEFAULT_CONFIG_PATH
    user_path = user_config_path or DEFAULT_USER_CONFIG_PATH

    raw_base = _read_yaml_dict(base_path)
    raw_user = _read_yaml_dict(user_path)
    merged = _deep_merge(raw_base, raw_user)
    merged = _apply_env_overrides(merged)

    try:
        return JarvisSettings(project_root=PROJECT_ROOT, **merged)
    except ValidationError as exc:
        raise ConfigurationError(f"Invalid JARVIS configuration: {exc}") from exc


def save_user_settings(settings: JarvisSettings, target_path: Path | None = None) -> Path:
    """Persist non-secret user settings overrides to YAML."""
    destination = target_path or DEFAULT_USER_CONFIG_PATH
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = settings.model_dump(exclude={"project_root"}, mode="json")
    destination.write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return destination
