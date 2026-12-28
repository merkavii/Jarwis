"""Central JARVIS application lifecycle coordinator."""

from __future__ import annotations

import os
from pathlib import Path

from app.ai.orchestration.context import ConversationContext
from app.ai.orchestration.router import AIRouter
from app.ai.providers.gemini import GeminiLiveProvider, GeminiTextProvider
from app.ai.providers.ollama_provider import OllamaProvider
from app.automation.browser.interfaces import BrowserUseAdapter
from app.automation.browser.local_browser import LocalWebTools
from app.automation.windows.interfaces import WindowsMCPClient
from app.automation.windows.local_executor import LocalWindowsExecutor
from app.core.config import JarvisSettings, load_settings
from app.core.container import ServiceContainer
from app.core.environment import EnvironmentDetector, EnvironmentReport
from app.core.events import EventBus
from app.core.logging import configure_logging, get_logger
from app.memory.interfaces import Mem0MemoryAdapter
from app.memory.sqlite_store import SQLiteMemoryStore
from app.security.permissions import PermissionGuard, RiskLevel
from app.security.secrets import SecretManager
from app.vision.local_vision import GeminiVisionProvider, LocalScreenObserver, LocalWebcamSource
from app.voice.gemini_stt import GeminiSTTProvider
from app.voice.gemini_tts import GeminiTTSProvider
from app.voice.pipecat_adapter import PipecatVoicePipeline


class JarvisApplication:
    """Wires together configuration, logging, events, security, AI, and subsystem adapters."""

    def __init__(
        self,
        settings: JarvisSettings | None = None,
        *,
        config_path: Path | None = None,
    ) -> None:
        self.settings = settings or load_settings(config_path=config_path)
        self._apply_storage_environment()
        configure_logging(self.settings.logging, self.settings.project_root)
        self.logger = get_logger("jarvis.app")

        self.events = EventBus()
        self.container = ServiceContainer()
        self.detector = EnvironmentDetector()

        vault_path = self.settings.resolve_path("data/secrets/vault.json")
        self.secrets = SecretManager(vault_path=vault_path)

        threshold = (
            RiskLevel.HIGH
            if self.settings.automation.windows.require_confirmation_for_high_risk
            else RiskLevel.CRITICAL
        )
        self.permissions = PermissionGuard(event_bus=self.events, require_confirmation_from=threshold)

        self.context = ConversationContext(
            max_turns=self.settings.ai.gemini.max_history_turns,
            default_language=self.settings.app.default_language,
        )
        self.ai_router = AIRouter(
            active_provider=self.settings.ai.active_provider,
            context=self.context,
            event_bus=self.events,
        )

        self.gemini_provider = GeminiTextProvider(self.settings.ai.gemini, self.secrets)
        self.gemini_live_provider = GeminiLiveProvider(self.settings.ai.gemini, self.secrets)
        self.tts_provider = GeminiTTSProvider(self.settings.ai.gemini, self.secrets)
        self.stt_provider = GeminiSTTProvider(self.settings.ai.gemini, self.secrets)
        self.ollama_provider = OllamaProvider(self.settings.ai.ollama)
        self.ai_router.register_provider(self.gemini_provider)
        self.ai_router.register_provider(self.ollama_provider)

        self.voice_pipeline = PipecatVoicePipeline(self.settings.voice, self.events)
        self.windows_executor = LocalWindowsExecutor(self.permissions)
        self.windows_automation = WindowsMCPClient(self.permissions)
        self.web_tools = LocalWebTools(self.permissions)
        self.browser_automation = BrowserUseAdapter(self.permissions)
        self.screen_observer = LocalScreenObserver()
        self.webcam_source = LocalWebcamSource(camera_index=self.settings.vision.camera_index)
        self.vision_provider = GeminiVisionProvider(self.settings.ai.gemini, self.secrets)
        self.memory_store = SQLiteMemoryStore(
            self.settings.resolve_path("data/memory/jarvis_memory.db"),
            redact_sensitive=self.settings.memory.redact_sensitive_data,
        )
        self.memory = Mem0MemoryAdapter(redact_sensitive=self.settings.memory.redact_sensitive_data)
        self.context.set_memory_provider(self.memory_store)

        self.gemini_provider.set_tools(self._build_desktop_tools())
        self._register_services()
        self._started = False

    def _build_desktop_tools(self) -> list:
        """Expose safe Windows desktop actions to Gemini automatic function calling."""
        executor = self.windows_executor

        def launch_application(app_name: str) -> dict:
            """Launch a desktop application on the user's Windows 11 PC (e.g. spotify, chrome, notepad, calculator)."""
            try:
                return executor.launch_application_sync(app_name)
            except Exception as exc:  # noqa: BLE001
                return {"launched": False, "message": str(exc)}

        def open_url(url: str) -> dict:
            """Open an http:// or https:// URL in the user's default Windows browser."""
            try:
                return executor.open_url_sync(url)
            except Exception as exc:  # noqa: BLE001
                return {"opened": False, "message": str(exc)}

        def list_windows() -> list[dict]:
            """List visible open desktop windows on Windows."""
            try:
                return [
                    {"title": w.title, "process": w.process_name, "active": w.is_active}
                    for w in executor.list_windows_sync()[:25]
                ]
            except Exception as exc:  # noqa: BLE001
                return [{"error": str(exc)}]

        def focus_window(title_query: str) -> dict:
            """Bring an open Windows application window matching title_query to the foreground."""
            try:
                found = executor.focus_window_sync(title_query)
                return {"focused": found, "query": title_query}
            except Exception as exc:  # noqa: BLE001
                return {"focused": False, "message": str(exc)}

        def get_system_status() -> dict:
            """Get live CPU, RAM, battery, and disk free space metrics for all drives on this Windows PC."""
            return executor.get_system_status_sync()

        def check_windows_security() -> dict:
            """Read-only check of Windows Defender antivirus, real-time protection, signature age, and recent threats. Makes zero changes."""
            try:
                return executor.check_windows_security_sync()
            except Exception as exc:  # noqa: BLE001
                return {"error": str(exc)}

        def check_windows_updates(online_search: bool = True) -> dict:
            """Read-only check of pending Windows Updates, reboot-required flag, and recent installed hotfixes. Makes zero changes."""
            try:
                return executor.check_windows_updates_sync(online_search=online_search)
            except Exception as exc:  # noqa: BLE001
                return {"error": str(exc)}

        def list_top_processes(limit: int = 10, sort_by: str = "memory") -> list[dict]:
            """List top running Windows processes sorted by 'memory' or 'cpu'."""
            try:
                return executor.list_top_processes_sync(limit=limit, sort_by=sort_by)
            except Exception as exc:  # noqa: BLE001
                return [{"error": str(exc)}]

        def get_network_status() -> dict:
            """Get active Windows network interfaces, IPv4 addresses, and data counters."""
            try:
                return executor.get_network_status_sync()
            except Exception as exc:  # noqa: BLE001
                return {"error": str(exc)}

        def list_installed_apps(query: str = "") -> list[dict]:
            """Search installed Windows Start Menu applications by name (read-only)."""
            try:
                return executor.list_installed_apps_sync(query=query)
            except Exception as exc:  # noqa: BLE001
                return [{"error": str(exc)}]

        def find_files(folder: str = "Downloads", pattern: str = "*") -> list[str]:
            """Search files matching a glob pattern inside Downloads, Desktop, Documents, Pictures, jarvis, or an explicit path."""
            try:
                return executor.find_files_sync(folder=folder, pattern=pattern)
            except Exception as exc:  # noqa: BLE001
                return [f"error: {exc}"]

        def read_clipboard() -> str:
            """Read the current text stored in the Windows clipboard (read-only)."""
            try:
                return executor.read_clipboard_sync()
            except Exception as exc:  # noqa: BLE001
                return f"error: {exc}"

        def write_clipboard(text: str) -> dict:
            """Copy text to the Windows clipboard."""
            try:
                return executor.write_clipboard_sync(text)
            except Exception as exc:  # noqa: BLE001
                return {"copied": False, "message": str(exc)}

        def media_control(action: str, steps: int = 3) -> dict:
            """Control media playback or system volume: play_pause, next_track, prev_track, stop_media, volume_up, volume_down, mute_toggle."""
            try:
                return executor.media_control_sync(action, steps=steps)
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "message": str(exc)}

        def save_note(filename: str, content: str) -> dict:
            """Save a text/markdown note file inside data/notes."""
            try:
                return executor.save_note_sync(filename, content)
            except Exception as exc:  # noqa: BLE001
                return {"saved": False, "message": str(exc)}

        def lock_workstation() -> dict:
            """Lock the Windows PC immediately (requires explicit user confirmation)."""
            try:
                return executor.lock_workstation_sync()
            except Exception as exc:  # noqa: BLE001
                return {"locked": False, "message": str(exc)}

        def inspect_screen(question: str = "Describe what is on the screen and any errors.") -> str:
            """Capture the user's current Windows desktop screen and analyze it visually."""
            try:
                img = self.screen_observer.capture_screen()
                return self.vision_provider.analyze_image_sync(img, question).summary
            except Exception as exc:  # noqa: BLE001
                return f"error: {exc}"

        def save_screenshot(filename: str = "") -> dict:
            """Capture and save a screenshot PNG into data/screenshots."""
            try:
                target = self.screen_observer.save_screenshot(
                    self.settings.resolve_path("data/screenshots"),
                    filename or None,
                )
                return {"saved": True, "path": str(target)}
            except Exception as exc:  # noqa: BLE001
                return {"saved": False, "message": str(exc)}

        def inspect_webcam(question: str = "Describe what you see from the webcam.") -> str:
            """Capture a single frame from the user's webcam and analyze it visually."""
            try:
                img = self.webcam_source.capture_frame()
                return self.vision_provider.analyze_image_sync(img, question).summary
            except Exception as exc:  # noqa: BLE001
                return f"error: {exc}"

        def fetch_webpage(url: str) -> dict:
            """Fast read-only fetch of text content from an http/https webpage."""
            try:
                return self.web_tools.fetch_webpage_sync(url)
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "message": str(exc)}

        def browse_and_read(url: str) -> dict:
            """Render a dynamic JS webpage using headless Playwright Chromium on G: and extract text."""
            try:
                return self.web_tools.browse_and_read_sync(url)
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "message": str(exc)}

        def remember_fact(text: str, category: str = "general") -> dict:
            """Save a persistent fact, preference, or note to JARVIS long-term memory (secrets auto-redacted)."""
            try:
                mem_id = self.memory_store.add_sync(text, category=category)
                return {"saved": True, "id": mem_id}
            except Exception as exc:  # noqa: BLE001
                return {"saved": False, "message": str(exc)}

        def recall_memories(query: str) -> list[dict]:
            """Search persistent long-term memories matching query."""
            records = self.memory_store.search_sync(query)
            return [{"id": r.id, "category": r.metadata.get("category"), "content": r.content} for r in records]

        def list_memories() -> list[dict]:
            """List all saved long-term memories (up to 25)."""
            records = self.memory_store.list_all_sync()
            return [{"id": r.id, "category": r.metadata.get("category"), "content": r.content} for r in records]

        def forget_memory(memory_id: str) -> dict:
            """Delete a saved memory by its ID."""
            return {"deleted": self.memory_store.delete_sync(memory_id)}

        def run_powershell_command(command: str) -> dict:
            """Run a PowerShell command ONLY after explicit user confirmation via GUI Yes/No popup."""
            try:
                return executor.run_powershell_command_sync(command)
            except Exception as exc:  # noqa: BLE001
                return {"executed": False, "message": str(exc)}

        return [
            launch_application,
            open_url,
            list_windows,
            focus_window,
            get_system_status,
            check_windows_security,
            check_windows_updates,
            list_top_processes,
            get_network_status,
            list_installed_apps,
            find_files,
            read_clipboard,
            write_clipboard,
            media_control,
            save_note,
            lock_workstation,
            inspect_screen,
            save_screenshot,
            inspect_webcam,
            fetch_webpage,
            browse_and_read,
            remember_fact,
            recall_memories,
            list_memories,
            forget_memory,
            run_powershell_command,
        ]

    def _apply_storage_environment(self) -> None:
        """Keep pip/uv/HuggingFace/PyTorch/Playwright caches off C: by defaulting to project paths."""
        mappings = {
            "PIP_CACHE_DIR": self.settings.storage.pip_cache_dir,
            "UV_CACHE_DIR": self.settings.storage.uv_cache_dir,
            "HF_HOME": self.settings.storage.hf_home,
            "TORCH_HOME": self.settings.storage.torch_home,
            "PLAYWRIGHT_BROWSERS_PATH": self.settings.storage.playwright_browsers_dir,
        }
        for env_key, rel_or_abs in mappings.items():
            resolved = str(self.settings.resolve_path(rel_or_abs))
            os.environ.setdefault(env_key, resolved)

    def _register_services(self) -> None:
        self.container.register("settings", self.settings)
        self.container.register("events", self.events)
        self.container.register("secrets", self.secrets)
        self.container.register("permissions", self.permissions)
        self.container.register("ai_router", self.ai_router)
        self.container.register("tts", self.tts_provider)
        self.container.register("stt", self.stt_provider)
        self.container.register("voice", self.voice_pipeline)
        self.container.register("windows_executor", self.windows_executor)
        self.container.register("windows_automation", self.windows_automation)
        self.container.register("browser_automation", self.browser_automation)
        self.container.register("web_tools", self.web_tools)
        self.container.register("vision", self.vision_provider)
        self.container.register("memory_store", self.memory_store)
        self.container.register("memory", self.memory)

    @property
    def is_started(self) -> bool:
        return self._started

    def start(self) -> None:
        """Initialize runtime lifecycle and emit startup event."""
        if self._started:
            return
        self.events.publish_sync("app.starting", {"version": self.settings.app.version}, source="app")
        self._started = True
        self.events.publish_sync(
            "app.ready",
            {
                "language": self.settings.app.default_language,
                "active_provider": self.ai_router.active_provider_name,
            },
            source="app",
        )
        self.logger.info(
            "jarvis_started",
            environment=self.settings.app.environment,
            language=self.settings.app.default_language,
            provider=self.ai_router.active_provider_name,
        )

    def stop(self) -> None:
        """Shut down JARVIS subsystems cleanly."""
        if not self._started:
            return
        self.events.publish_sync("app.stopping", {}, source="app")
        self._started = False
        self.logger.info("jarvis_stopped")

    def inspect_environment(self) -> EnvironmentReport:
        """Collect current host, GPU, Ollama, and package availability report."""
        return self.detector.collect()
