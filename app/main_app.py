"""Central JARVIS application lifecycle coordinator."""

from __future__ import annotations

from pathlib import Path

from app.ai.orchestration.context import ConversationContext
from app.ai.orchestration.router import AIRouter
from app.ai.providers.gemini import GeminiLiveProvider, GeminiTextProvider
from app.ai.providers.ollama_provider import OllamaProvider
from app.automation.browser.interfaces import BrowserUseAdapter
from app.automation.windows.interfaces import WindowsMCPClient
from app.core.config import JarvisSettings, load_settings
from app.core.container import ServiceContainer
from app.core.environment import EnvironmentDetector, EnvironmentReport
from app.core.events import EventBus
from app.core.logging import configure_logging, get_logger
from app.memory.interfaces import Mem0MemoryAdapter
from app.security.permissions import PermissionGuard, RiskLevel
from app.security.secrets import SecretManager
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
        self.ollama_provider = OllamaProvider(self.settings.ai.ollama)
        self.ai_router.register_provider(self.gemini_provider)
        self.ai_router.register_provider(self.ollama_provider)

        self.voice_pipeline = PipecatVoicePipeline(self.settings.voice, self.events)
        self.windows_automation = WindowsMCPClient(self.permissions)
        self.browser_automation = BrowserUseAdapter(self.permissions)
        self.memory = Mem0MemoryAdapter(redact_sensitive=self.settings.memory.redact_sensitive_data)

        self._register_services()
        self._started = False

    def _register_services(self) -> None:
        self.container.register("settings", self.settings)
        self.container.register("events", self.events)
        self.container.register("secrets", self.secrets)
        self.container.register("permissions", self.permissions)
        self.container.register("ai_router", self.ai_router)
        self.container.register("voice", self.voice_pipeline)
        self.container.register("windows_automation", self.windows_automation)
        self.container.register("browser_automation", self.browser_automation)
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
