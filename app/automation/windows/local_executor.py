"""Safe local Windows desktop tools (app discovery, launch, window focus, URL open, system metrics)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import webbrowser
from typing import Any

import psutil

from app.automation.windows.interfaces import WindowInfo, WindowsAutomationAdapter
from app.core.exceptions import AutomationError
from app.security.permissions import ActionRequest, PermissionGuard, RiskLevel

# Common safe aliases -> executable/URI candidates
_APP_ALIASES: dict[str, tuple[str, ...]] = {
    "notepad": ("notepad.exe",),
    "نوت‌پد": ("notepad.exe",),
    "نوت پد": ("notepad.exe",),
    "calc": ("calc.exe",),
    "calculator": ("calc.exe",),
    "ماشین حساب": ("calc.exe",),
    "explorer": ("explorer.exe",),
    "file explorer": ("explorer.exe",),
    "فایل اکسپلورر": ("explorer.exe",),
    "chrome": ("chrome.exe",),
    "google chrome": ("chrome.exe",),
    "کروم": ("chrome.exe",),
    "edge": ("msedge.exe",),
    "vscode": ("code",),
    "vs code": ("code",),
    "code": ("code",),
    "وی اس کد": ("code",),
    "terminal": ("wt.exe", "powershell.exe"),
    "cmd": ("cmd.exe",),
    "powershell": ("powershell.exe",),
    "settings": ("ms-settings:",),
    "تنظیمات": ("ms-settings:",),
    "spotify": ("%APPDATA%\\Spotify\\Spotify.exe", "%LOCALAPPDATA%\\Microsoft\\WindowsApps\\Spotify.exe"),
    "اسپاتیفای": ("%APPDATA%\\Spotify\\Spotify.exe", "%LOCALAPPDATA%\\Microsoft\\WindowsApps\\Spotify.exe"),
    "telegram": ("%APPDATA%\\Telegram Desktop\\Telegram.exe",),
    "تلگرام": ("%APPDATA%\\Telegram Desktop\\Telegram.exe",),
    "discord": ("%LOCALAPPDATA%\\Discord\\Update.exe",),
    "دیسکورد": ("%LOCALAPPDATA%\\Discord\\Update.exe",),
    "paint": ("mspaint.exe",),
    "task manager": ("taskmgr.exe",),
}

_SAFE_ALLOWLIST = {
    "notepad",
    "calc",
    "calculator",
    "explorer",
    "chrome",
    "google chrome",
    "edge",
    "vscode",
    "vs code",
    "code",
    "settings",
    "spotify",
    "telegram",
    "discord",
    "paint",
    "task manager",
    "نوت‌پد",
    "نوت پد",
    "ماشین حساب",
    "فایل اکسپلورر",
    "کروم",
    "وی اس کد",
    "تنظیمات",
    "اسپاتیفای",
    "تلگرام",
    "دیسکورد",
}


class LocalWindowsExecutor(WindowsAutomationAdapter):
    """Lightweight Windows 11 executor using pywin32, psutil, and safe OS launch APIs."""

    def __init__(self, permission_guard: PermissionGuard) -> None:
        self._guard = permission_guard

    @staticmethod
    def _find_start_app_id(app_query: str) -> tuple[str, str] | None:
        """Query Windows Start Menu apps via PowerShell Get-StartApps safely."""
        needle = app_query.strip().lower()
        if not needle:
            return None
        try:
            proc = subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    "Get-StartApps | Select-Object Name, AppID | ConvertTo-Json -Compress",
                ],
                capture_output=True,
                text=True,
                timeout=4,
                check=False,
            )
            if proc.returncode != 0 or not proc.stdout.strip():
                return None
            raw = json.loads(proc.stdout)
            items = raw if isinstance(raw, list) else [raw]
            for item in items:
                name = str(item.get("Name", ""))
                app_id = str(item.get("AppID", ""))
                if needle == name.lower() or needle in name.lower():
                    return name, app_id
        except (OSError, ValueError, subprocess.SubprocessError):
            return None
        return None

    async def list_windows(self) -> list[WindowInfo]:
        self._guard.authorize_or_raise(
            ActionRequest(
                domain="windows",
                action="list_windows",
                description="Enumerate visible desktop windows",
                risk=RiskLevel.LOW,
            )
        )
        return self.list_windows_sync()

    def list_windows_sync(self) -> list[WindowInfo]:
        try:
            import win32gui
            import win32process
        except ImportError as exc:
            raise AutomationError("pywin32 is required for window enumeration.", target="windows") from exc

        active_hwnd = win32gui.GetForegroundWindow()
        windows: list[WindowInfo] = []

        def _enum_cb(hwnd: int, _ctx: Any) -> bool:
            if not win32gui.IsWindowVisible(hwnd):
                return True
            title = win32gui.GetWindowText(hwnd).strip()
            if not title:
                return True
            try:
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                proc_name = psutil.Process(pid).name()
            except Exception:  # noqa: BLE001
                proc_name = "unknown"
            windows.append(
                WindowInfo(
                    handle=hwnd,
                    title=title,
                    process_name=proc_name,
                    is_active=(hwnd == active_hwnd),
                )
            )
            return True

        win32gui.EnumWindows(_enum_cb, None)
        return windows

    async def focus_window(self, title_query: str) -> bool:
        return self.focus_window_sync(title_query)

    def focus_window_sync(self, title_query: str) -> bool:
        self._guard.authorize_or_raise(
            ActionRequest(
                domain="windows",
                action="focus_window",
                description=f"Focus window matching: {title_query}",
                risk=RiskLevel.MEDIUM,
                metadata={"title_query": title_query},
            )
        )
        import win32con
        import win32gui

        query = title_query.strip().lower()
        for win in self.list_windows_sync():
            if query in win.title.lower() or query in win.process_name.lower():
                try:
                    win32gui.ShowWindow(win.handle, win32con.SW_RESTORE)
                    win32gui.SetForegroundWindow(win.handle)
                    return True
                except Exception as exc:  # noqa: BLE001
                    raise AutomationError(f"Could not focus window '{win.title}': {exc}", target="windows") from exc
        return False

    async def launch_application(self, app_name: str) -> None:
        result = self.launch_application_sync(app_name)
        if not result["launched"]:
            raise AutomationError(result["message"], target="windows")

    def launch_application_sync(self, app_name: str) -> dict[str, Any]:
        cleaned = app_name.strip()
        if not cleaned:
            return {"launched": False, "message": "Empty application name."}

        lowered = cleaned.lower()
        risk = RiskLevel.MEDIUM if lowered in _SAFE_ALLOWLIST else RiskLevel.HIGH
        self._guard.authorize_or_raise(
            ActionRequest(
                domain="windows",
                action="launch_application",
                description=f"Launch Windows application: {cleaned}",
                risk=risk,
                metadata={"app_name": cleaned},
            )
        )

        # 1) Check curated aliases / common install paths / URI schemes
        for candidate in _APP_ALIASES.get(lowered, ()):
            expanded = os.path.expandvars(candidate)
            if expanded.endswith(":"):
                os.startfile(expanded)  # type: ignore[attr-defined]
                return {"launched": True, "target": expanded, "message": f"Launched {cleaned}."}
            if os.path.isabs(expanded) and os.path.exists(expanded):
                os.startfile(expanded)  # type: ignore[attr-defined]
                return {"launched": True, "target": expanded, "message": f"Launched {cleaned}."}
            found = shutil.which(expanded)
            if found:
                subprocess.Popen([found], close_fds=True)  # noqa: S603
                return {"launched": True, "target": found, "message": f"Launched {cleaned}."}

        # 2) Direct executable on PATH
        direct = shutil.which(cleaned)
        if direct:
            subprocess.Popen([direct], close_fds=True)  # noqa: S603
            return {"launched": True, "target": direct, "message": f"Launched {cleaned}."}

        # 3) Windows Start Menu apps (UWP / packaged / installed shortcuts)
        match = self._find_start_app_id(cleaned)
        if match:
            friendly_name, app_id = match
            subprocess.Popen(["explorer.exe", f"shell:AppsFolder\\{app_id}"], close_fds=True)  # noqa: S603
            return {
                "launched": True,
                "target": friendly_name,
                "message": f"Launched '{friendly_name}'.",
            }

        return {
            "launched": False,
            "target": cleaned,
            "message": f"Application '{cleaned}' was not found installed on this Windows PC.",
        }

    def open_url_sync(self, url: str) -> dict[str, Any]:
        cleaned = url.strip()
        if not (cleaned.startswith("https://") or cleaned.startswith("http://")):
            return {"opened": False, "message": "Only http:// and https:// URLs are allowed."}
        self._guard.authorize_or_raise(
            ActionRequest(
                domain="browser",
                action="open_url",
                description=f"Open URL in default browser: {cleaned}",
                risk=RiskLevel.MEDIUM,
                metadata={"url": cleaned},
            )
        )
        ok = webbrowser.open(cleaned)
        return {"opened": bool(ok), "url": cleaned, "message": f"Opened {cleaned} in browser."}

    @staticmethod
    def get_system_status_sync() -> dict[str, Any]:
        vm = psutil.virtual_memory()
        disk_d = psutil.disk_usage("D:\\") if os.path.exists("D:\\") else None
        disk_g = psutil.disk_usage("G:\\") if os.path.exists("G:\\") else None
        return {
            "cpu_percent": psutil.cpu_percent(interval=0.2),
            "ram_used_gb": round(vm.used / (1024**3), 2),
            "ram_total_gb": round(vm.total / (1024**3), 2),
            "ram_percent": vm.percent,
            "disk_d_free_gb": round(disk_d.free / (1024**3), 2) if disk_d else None,
            "disk_g_free_gb": round(disk_g.free / (1024**3), 2) if disk_g else None,
        }
