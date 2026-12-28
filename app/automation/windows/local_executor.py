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
        disks: dict[str, float] = {}
        for letter in ("C", "D", "E", "F", "G"):
            root = f"{letter}:\\"
            if os.path.exists(root):
                try:
                    disks[letter] = round(psutil.disk_usage(root).free / (1024**3), 2)
                except OSError:
                    pass
        battery = psutil.sensors_battery()
        return {
            "cpu_percent": psutil.cpu_percent(interval=0.2),
            "ram_used_gb": round(vm.used / (1024**3), 2),
            "ram_total_gb": round(vm.total / (1024**3), 2),
            "ram_percent": vm.percent,
            "disk_free_gb": disks,
            "battery_percent": round(battery.percent, 1) if battery else None,
            "power_plugged": battery.power_plugged if battery else None,
        }

    @staticmethod
    def _run_ps_json(script: str, *, timeout: int = 8) -> Any:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return None
        return json.loads(proc.stdout)

    def check_windows_security_sync(self) -> dict[str, Any]:
        """Read-only Windows Defender and active threat status (makes NO changes)."""
        self._guard.authorize_or_raise(
            ActionRequest(
                domain="windows",
                action="check_windows_security",
                description="Inspect Windows Defender protection status and active threats (read-only)",
                risk=RiskLevel.LOW,
            )
        )
        status: dict[str, Any] = {}
        try:
            raw = self._run_ps_json(
                "Get-MpComputerStatus | Select-Object AntivirusEnabled, RealTimeProtectionEnabled, "
                "AntispywareEnabled, BehaviorMonitorEnabled, IoavProtectionEnabled, "
                "AntivirusSignatureAge, QuickScanEndTime, FullScanEndTime | ConvertTo-Json -Compress",
                timeout=8,
            )
            if isinstance(raw, dict):
                status["defender"] = raw
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            status["defender_error"] = str(exc)

        try:
            threats = self._run_ps_json(
                "$t = Get-MpThreatDetection -ErrorAction SilentlyContinue | Select-Object -First 5 "
                "ThreatID, InitialDetectionTime, Resources; if ($t) { $t | ConvertTo-Json -Compress } else { '[]' }",
                timeout=8,
            )
            if isinstance(threats, dict):
                threats = [threats]
            status["recent_threats"] = threats if isinstance(threats, list) else []
        except (OSError, ValueError, subprocess.SubprocessError):
            status["recent_threats"] = []

        return status

    def check_windows_updates_sync(self, *, online_search: bool = True) -> dict[str, Any]:
        """Read-only Windows Update check and pending reboot status (installs/changes NOTHING)."""
        self._guard.authorize_or_raise(
            ActionRequest(
                domain="windows",
                action="check_windows_updates",
                description="Check pending Windows updates and reboot status (read-only)",
                risk=RiskLevel.LOW,
            )
        )
        result: dict[str, Any] = {"changes_made": False}

        # Pending reboot check (read-only registry paths)
        try:
            reboot = self._run_ps_json(
                "$r = (Test-Path 'HKLM:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\WindowsUpdate\\Auto Update\\RebootRequired') "
                "-or (Test-Path 'HKLM:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Component Based Servicing\\RebootPending'); "
                "@{reboot_required=$r} | ConvertTo-Json -Compress",
                timeout=5,
            )
            result["reboot_required"] = bool(reboot.get("reboot_required")) if isinstance(reboot, dict) else False
        except (OSError, ValueError, subprocess.SubprocessError):
            result["reboot_required"] = None

        # Recent installed hotfixes
        try:
            hotfixes = self._run_ps_json(
                "Get-HotFix | Sort-Object InstalledOn -Descending | Select-Object -First 5 "
                "HotFixID, Description, @{N='InstalledOn';E={if($_.InstalledOn){$_.InstalledOn.ToString('yyyy-MM-dd')}else{''}}} "
                "| ConvertTo-Json -Compress",
                timeout=8,
            )
            if isinstance(hotfixes, dict):
                hotfixes = [hotfixes]
            result["recent_hotfixes"] = hotfixes if isinstance(hotfixes, list) else []
        except (OSError, ValueError, subprocess.SubprocessError):
            result["recent_hotfixes"] = []

        # Pending software updates (read-only COM search)
        if online_search:
            try:
                pending = self._run_ps_json(
                    "$s = New-Object -ComObject Microsoft.Update.Session; "
                    "$sr = $s.CreateUpdateSearcher(); "
                    "$res = $sr.Search(\"IsInstalled=0 and Type='Software'\"); "
                    "$items = @($res.Updates | Select-Object -First 10 Title, MsrcSeverity, IsMandatory); "
                    "@{count=$res.Updates.Count; updates=$items} | ConvertTo-Json -Compress -Depth 3",
                    timeout=20,
                )
                if isinstance(pending, dict):
                    result["pending_updates_count"] = pending.get("count", 0)
                    result["pending_updates"] = pending.get("updates", [])
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                result["pending_updates_error"] = str(exc)

        return result

    def list_top_processes_sync(self, *, limit: int = 10, sort_by: str = "memory") -> list[dict[str, Any]]:
        """Return top running processes sorted by memory or cpu usage (read-only)."""
        self._guard.authorize_or_raise(
            ActionRequest(
                domain="windows",
                action="list_top_processes",
                description="Inspect top running Windows processes",
                risk=RiskLevel.LOW,
            )
        )
        rows: list[dict[str, Any]] = []
        for proc in psutil.process_iter(["pid", "name", "memory_percent", "cpu_percent"]):
            try:
                info = proc.info
                rows.append(
                    {
                        "pid": info["pid"],
                        "name": info["name"] or "unknown",
                        "ram_percent": round(float(info.get("memory_percent") or 0.0), 2),
                        "cpu_percent": round(float(info.get("cpu_percent") or 0.0), 1),
                    }
                )
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        key = "cpu_percent" if sort_by == "cpu" else "ram_percent"
        rows.sort(key=lambda r: r[key], reverse=True)
        return rows[: max(1, min(limit, 25))]

    def get_network_status_sync(self) -> dict[str, Any]:
        """Read-only network interface addresses and traffic counters."""
        self._guard.authorize_or_raise(
            ActionRequest(
                domain="windows",
                action="get_network_status",
                description="Read local network interfaces and traffic statistics",
                risk=RiskLevel.LOW,
            )
        )
        import socket

        addrs = psutil.net_if_addrs()
        stats = psutil.net_if_stats()
        active_ifaces: list[dict[str, Any]] = []
        for name, nic_addrs in addrs.items():
            st = stats.get(name)
            if not st or not st.isup:
                continue
            ipv4 = [a.address for a in nic_addrs if a.family == socket.AF_INET and not a.address.startswith("127.")]
            if ipv4:
                active_ifaces.append({"interface": name, "ipv4": ipv4, "speed_mbps": st.speed})
        counters = psutil.net_io_counters()
        return {
            "active_interfaces": active_ifaces,
            "sent_mb": round(counters.bytes_sent / (1024**2), 1),
            "received_mb": round(counters.bytes_recv / (1024**2), 1),
        }

    def list_installed_apps_sync(self, query: str = "", *, limit: int = 30) -> list[dict[str, str]]:
        """List or search installed Windows Start Menu apps (read-only)."""
        self._guard.authorize_or_raise(
            ActionRequest(
                domain="windows",
                action="list_installed_apps",
                description="Search installed Windows applications",
                risk=RiskLevel.LOW,
            )
        )
        needle = query.strip().lower()
        try:
            raw = self._run_ps_json(
                "Get-StartApps | Sort-Object Name | Select-Object Name, AppID | ConvertTo-Json -Compress",
                timeout=6,
            )
            items = raw if isinstance(raw, list) else ([raw] if raw else [])
            results: list[dict[str, str]] = []
            for item in items:
                name = str(item.get("Name", ""))
                if not needle or needle in name.lower():
                    results.append({"name": name, "app_id": str(item.get("AppID", ""))})
                    if len(results) >= max(1, min(limit, 100)):
                        break
            return results
        except (OSError, ValueError, subprocess.SubprocessError):
            return []

    def find_files_sync(self, folder: str = "Downloads", pattern: str = "*", *, limit: int = 20) -> list[str]:
        """Safely search files by glob pattern in a user folder (read-only)."""
        self._guard.authorize_or_raise(
            ActionRequest(
                domain="filesystem",
                action="find_files",
                description=f"Search files matching '{pattern}' in '{folder}'",
                risk=RiskLevel.LOW,
            )
        )
        from pathlib import Path

        home = Path.home()
        aliases = {
            "downloads": home / "Downloads",
            "desktop": home / "Desktop",
            "documents": home / "Documents",
            "pictures": home / "Pictures",
            "jarvis": Path("D:\\jarvis"),
        }
        target_dir = aliases.get(folder.strip().lower(), Path(os.path.expandvars(folder)))
        if not target_dir.exists() or not target_dir.is_dir():
            return []
        matches: list[str] = []
        for entry in target_dir.glob(pattern):
            matches.append(str(entry))
            if len(matches) >= max(1, min(limit, 50)):
                break
        return matches

    def read_clipboard_sync(self) -> str:
        """Read current text from the Windows clipboard (read-only)."""
        self._guard.authorize_or_raise(
            ActionRequest(
                domain="windows",
                action="read_clipboard",
                description="Read current clipboard text",
                risk=RiskLevel.LOW,
            )
        )
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"],
            capture_output=True,
            text=True,
            timeout=4,
            check=False,
        )
        return proc.stdout if proc.returncode == 0 else ""

    def write_clipboard_sync(self, text: str) -> dict[str, Any]:
        """Write text safely to the Windows clipboard."""
        self._guard.authorize_or_raise(
            ActionRequest(
                domain="windows",
                action="write_clipboard",
                description="Copy text to Windows clipboard",
                risk=RiskLevel.LOW,
            )
        )
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "Set-Clipboard -Value ([Console]::In.ReadToEnd())"],
            input=text,
            capture_output=True,
            text=True,
            timeout=4,
            check=False,
        )
        return {"copied": proc.returncode == 0, "chars": len(text)}

    def media_control_sync(self, action: str, *, steps: int = 3) -> dict[str, Any]:
        """Control system volume and media playback using Windows virtual media keys."""
        key_map = {
            "play_pause": 0xB3,  # VK_MEDIA_PLAY_PAUSE
            "next_track": 0xB0,  # VK_MEDIA_NEXT_TRACK
            "prev_track": 0xB1,  # VK_MEDIA_PREV_TRACK
            "stop_media": 0xB2,  # VK_MEDIA_STOP
            "volume_up": 0xAF,   # VK_VOLUME_UP
            "volume_down": 0xAE, # VK_VOLUME_DOWN
            "mute_toggle": 0xAD, # VK_VOLUME_MUTE
        }
        normalized = action.strip().lower()
        if normalized not in key_map:
            return {"ok": False, "message": f"Unsupported action '{action}'. Use one of: {', '.join(key_map)}"}

        self._guard.authorize_or_raise(
            ActionRequest(
                domain="windows",
                action="media_control",
                description=f"Media/volume action: {normalized}",
                risk=RiskLevel.LOW,
            )
        )
        import win32api
        import win32con

        vk = key_map[normalized]
        repeat = max(1, min(int(steps), 15)) if normalized in ("volume_up", "volume_down") else 1
        for _ in range(repeat):
            win32api.keybd_event(vk, 0, 0, 0)
            win32api.keybd_event(vk, 0, win32con.KEYEVENTF_KEYUP, 0)
        return {"ok": True, "action": normalized, "steps": repeat}

    def save_note_sync(self, filename: str, content: str, *, notes_dir: str = "data/notes") -> dict[str, Any]:
        """Save a plain-text/markdown note file safely inside data/notes (or approved path)."""
        from pathlib import Path

        safe_name = Path(filename.strip()).name or "note.txt"
        if not safe_name.lower().endswith((".txt", ".md")):
            safe_name = f"{safe_name}.md"
        base = Path(notes_dir)
        if not base.is_absolute():
            base = Path("D:\\jarvis") / base
        base.mkdir(parents=True, exist_ok=True)
        target = base / safe_name

        self._guard.authorize_or_raise(
            ActionRequest(
                domain="filesystem",
                action="save_note",
                description=f"Save note to: {target}",
                risk=RiskLevel.MEDIUM,
                metadata={"path": str(target)},
            )
        )
        target.write_text(content, encoding="utf-8")
        return {"saved": True, "path": str(target), "chars": len(content)}

    def lock_workstation_sync(self) -> dict[str, Any]:
        """Lock the Windows workstation (requires explicit HIGH-risk user confirmation)."""
        import ctypes

        self._guard.authorize_or_raise(
            ActionRequest(
                domain="windows",
                action="lock_workstation",
                description="Lock the Windows 11 workstation immediately",
                risk=RiskLevel.HIGH,
            )
        )
        ok = bool(ctypes.windll.user32.LockWorkStation())
        return {"locked": ok}

    def run_powershell_command_sync(self, command: str) -> dict[str, Any]:
        """Execute a PowerShell command ONLY after explicit user HIGH-risk confirmation."""
        cleaned = command.strip()
        if not cleaned:
            return {"executed": False, "message": "Empty command."}
        self._guard.authorize_or_raise(
            ActionRequest(
                domain="windows",
                action="run_powershell_command",
                description=f"Execute PowerShell command:\n{cleaned}",
                risk=RiskLevel.HIGH,
                metadata={"command": cleaned},
            )
        )
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", cleaned],
            capture_output=True,
            text=True,
            timeout=25,
            check=False,
        )
        return {
            "executed": True,
            "exit_code": proc.returncode,
            "stdout": proc.stdout[:3000],
            "stderr": proc.stderr[:1000],
        }
