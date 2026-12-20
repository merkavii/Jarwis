"""Unified AI data models and capability descriptors."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any


class Role(str, Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


@dataclass(slots=True)
class ChatMessage:
    """Single message in a JARVIS conversation."""

    role: Role
    content: str
    language: str | None = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ProviderCapabilities:
    """Declares what a provider supports without assuming all modes are installed."""

    text_generation: bool = True
    streaming: bool = True
    vision_input: bool = False
    realtime_live_audio: bool = False
    realtime_live_video: bool = False
    local_offline: bool = False


@dataclass(slots=True)
class AIResponse:
    """Structured response returned by an AIProvider."""

    content: str
    provider: str
    model: str
    finish_reason: str | None = None
    usage: dict[str, int] = field(default_factory=dict)
    raw_metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class StreamChunk:
    """Incremental text/audio delta emitted during streaming generation."""

    text: str = ""
    done: bool = False
    provider: str = ""
    model: str = ""


class LiveSessionState(str, Enum):
    IDLE = "idle"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    INTERRUPTED = "interrupted"
    CLOSED = "closed"
    ERROR = "error"
