"""Windows automation interfaces and permission-gated Windows-MCP adapter (Phase 5)."""

from __future__ import annotations

import importlib.util
from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.core.exceptions import DependencyMissingError
from app.security.permissions import ActionRequest, PermissionGuard, RiskLevel


@dataclass(slots=True)
class WindowInfo:
    handle: int
    title: str
    process_name: str
    is_active: bool = False


class WindowsAutomationAdapter(ABC):
    """Contract for Windows desktop discovery, window management, and input automation."""

    @abstractmethod
    async def list_windows(self) -> list[WindowInfo]: ...

    @abstractmethod
    async def launch_application(self, app_name: str) -> None: ...

    @abstractmethod
    async def focus_window(self, title_query: str) -> bool: ...


class WindowsMCPClient(WindowsAutomationAdapter):
    """Windows-MCP adapter enforcing PermissionGuard checks before desktop actions."""

    def __init__(self, permission_guard: PermissionGuard) -> None:
        self._guard = permission_guard

    @staticmethod
    def is_backend_available() -> bool:
        try:
            has_mcp = importlib.util.find_spec("mcp") is not None
            has_win_mcp = importlib.util.find_spec("windows_mcp") is not None
            return has_mcp and has_win_mcp
        except (ModuleNotFoundError, ValueError):
            return False

    def _ensure_ready(self) -> None:
        if not self.is_backend_available():
            raise DependencyMissingError("Windows-MCP", "windows-mcp + mcp")

    async def list_windows(self) -> list[WindowInfo]:
        self._guard.authorize_or_raise(
            ActionRequest(
                domain="windows",
                action="list_windows",
                description="Enumerate open desktop windows",
                risk=RiskLevel.LOW,
            )
        )
        self._ensure_ready()
        raise NotImplementedError("Windows-MCP integration will be wired in Phase 5.")

    async def launch_application(self, app_name: str) -> None:
        self._guard.authorize_or_raise(
            ActionRequest(
                domain="windows",
                action="launch_application",
                description=f"Launch Windows application: {app_name}",
                risk=RiskLevel.HIGH,
                metadata={"app_name": app_name},
            )
        )
        self._ensure_ready()
        raise NotImplementedError("Windows-MCP integration will be wired in Phase 5.")

    async def focus_window(self, title_query: str) -> bool:
        self._guard.authorize_or_raise(
            ActionRequest(
                domain="windows",
                action="focus_window",
                description=f"Focus window matching: {title_query}",
                risk=RiskLevel.MEDIUM,
                metadata={"title_query": title_query},
            )
        )
        self._ensure_ready()
        raise NotImplementedError("Windows-MCP integration will be wired in Phase 5.")
