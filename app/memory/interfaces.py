"""Long-term memory interfaces (Mem0) separated from temporary conversation context (Phase 7)."""

from __future__ import annotations

import importlib.util
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.core.exceptions import DependencyMissingError

_SECRET_PATTERNS = (
    re.compile(r"AIza[0-9A-Za-z\-_]{20,}"),  # Google/Gemini API keys
    re.compile(r"sk-[0-9A-Za-z]{20,}"),  # OpenAI-style keys
    re.compile(r"(?i)(password|passphrase|secret|token)\s*[:=]\s*\S+"),
)


def redact_sensitive_text(text: str) -> str:
    """Redact API keys and obvious credential assignments before persisting to memory."""
    cleaned = text
    for pattern in _SECRET_PATTERNS:
        cleaned = pattern.sub("[REDACTED_SECRET]", cleaned)
    return cleaned


@dataclass(slots=True)
class MemoryRecord:
    id: str
    content: str
    user_id: str = "default"
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    metadata: dict[str, Any] = field(default_factory=dict)


class LongTermMemoryProvider(ABC):
    """Contract for persistent semantic memory recall and storage."""

    @abstractmethod
    async def add(self, text: str, *, user_id: str = "default", metadata: dict[str, Any] | None = None) -> str: ...

    @abstractmethod
    async def search(self, query: str, *, user_id: str = "default", limit: int = 5) -> list[MemoryRecord]: ...

    @abstractmethod
    async def delete(self, memory_id: str) -> bool: ...


class Mem0MemoryAdapter(LongTermMemoryProvider):
    """Mem0 adapter with automatic sensitive-data redaction."""

    def __init__(self, *, redact_sensitive: bool = True) -> None:
        self._redact = redact_sensitive

    @staticmethod
    def is_backend_available() -> bool:
        try:
            return importlib.util.find_spec("mem0") is not None
        except (ModuleNotFoundError, ValueError):
            return False

    def prepare_text(self, text: str) -> str:
        return redact_sensitive_text(text) if self._redact else text

    async def add(self, text: str, *, user_id: str = "default", metadata: dict[str, Any] | None = None) -> str:
        _ = self.prepare_text(text)
        if not self.is_backend_available():
            raise DependencyMissingError("Mem0 Long-Term Memory", "mem0ai")
        raise NotImplementedError("Mem0 integration will be wired in Phase 7.")

    async def search(self, query: str, *, user_id: str = "default", limit: int = 5) -> list[MemoryRecord]:
        if not self.is_backend_available():
            raise DependencyMissingError("Mem0 Long-Term Memory", "mem0ai")
        raise NotImplementedError("Mem0 integration will be wired in Phase 7.")

    async def delete(self, memory_id: str) -> bool:
        if not self.is_backend_available():
            raise DependencyMissingError("Mem0 Long-Term Memory", "mem0ai")
        raise NotImplementedError("Mem0 integration will be wired in Phase 7.")
