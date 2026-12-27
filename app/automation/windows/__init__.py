"""Windows automation contracts via Windows-MCP."""

from app.automation.windows.interfaces import WindowInfo, WindowsAutomationAdapter, WindowsMCPClient
from app.automation.windows.local_executor import LocalWindowsExecutor

__all__ = ["LocalWindowsExecutor", "WindowInfo", "WindowsAutomationAdapter", "WindowsMCPClient"]
