"""Browser automation contracts, permission guards, and prompt-injection defense (Phase 6)."""

from __future__ import annotations

import importlib.util
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.core.exceptions import DependencyMissingError
from app.security.permissions import ActionRequest, PermissionGuard, RiskLevel

_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"system\s+prompt", re.IGNORECASE),
    re.compile(r"exfiltrate|send\s+api\s+key", re.IGNORECASE),
)


def sanitize_untrusted_web_text(text: str) -> tuple[str, list[str]]:
    """Flag potential prompt-injection directives found in untrusted webpage content."""
    warnings: list[str] = []
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(text):
            warnings.append(f"Matched suspicious directive pattern: {pattern.pattern}")
    return text, warnings


@dataclass(slots=True)
class BrowserPageSnapshot:
    url: str
    title: str
    text_excerpt: str
    injection_warnings: list[str]


class BrowserAutomationAdapter(ABC):
    """Contract for intelligent browser automation."""

    @abstractmethod
    async def navigate(self, url: str) -> BrowserPageSnapshot: ...

    @abstractmethod
    async def run_task(self, instruction: str) -> str: ...


class BrowserUseAdapter(BrowserAutomationAdapter):
    """Browser-Use adapter with PermissionGuard and prompt-injection flagging."""

    def __init__(self, permission_guard: PermissionGuard) -> None:
        self._guard = permission_guard

    @staticmethod
    def is_backend_available() -> bool:
        try:
            return importlib.util.find_spec("browser_use") is not None
        except (ModuleNotFoundError, ValueError):
            return False

    async def navigate(self, url: str) -> BrowserPageSnapshot:
        self._guard.authorize_or_raise(
            ActionRequest(
                domain="browser",
                action="navigate",
                description=f"Open URL in automated browser: {url}",
                risk=RiskLevel.MEDIUM,
                metadata={"url": url},
            )
        )
        if not self.is_backend_available():
            raise DependencyMissingError("Browser-Use", "browser-use + playwright")
        raise NotImplementedError("Browser-Use navigation will be wired in Phase 6.")

    async def run_task(self, instruction: str) -> str:
        self._guard.authorize_or_raise(
            ActionRequest(
                domain="browser",
                action="run_task",
                description=f"Execute browser task: {instruction}",
                risk=RiskLevel.HIGH,
                metadata={"instruction": instruction},
            )
        )
        if not self.is_backend_available():
            raise DependencyMissingError("Browser-Use", "browser-use + playwright")
        raise NotImplementedError("Browser-Use task execution will be wired in Phase 6.")
