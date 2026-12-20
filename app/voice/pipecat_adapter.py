"""Pipecat voice pipeline adapter with explicit dependency verification."""

from __future__ import annotations

import importlib.util

from app.core.config import VoiceConfig
from app.core.events import EventBus
from app.core.exceptions import DependencyMissingError
from app.voice.interfaces import VoicePipelineState


class PipecatVoicePipeline:
    """Orchestrates microphone input, VAD, barge-in interruption, and Gemini Live / local STT-TTS.

    Requires `pipecat-ai` (pending user approval in reports/PENDING_DOWNLOADS.md).
    """

    def __init__(self, config: VoiceConfig, event_bus: EventBus | None = None) -> None:
        self._config = config
        self._event_bus = event_bus
        self._state = VoicePipelineState.STOPPED

    @property
    def state(self) -> VoicePipelineState:
        return self._state

    @staticmethod
    def is_backend_available() -> bool:
        try:
            return importlib.util.find_spec("pipecat") is not None
        except (ModuleNotFoundError, ValueError):
            return False

    async def start(self) -> None:
        if not self.is_backend_available():
            raise DependencyMissingError("Pipecat Voice Pipeline", "pipecat-ai")
        raise NotImplementedError("Pipecat pipeline wiring will be completed in Phase 3 once installed.")

    async def interrupt(self) -> None:
        """Handle user barge-in by stopping current TTS playback."""
        self._state = VoicePipelineState.INTERRUPTED
        if self._event_bus is not None:
            await self._event_bus.publish("voice.barge_in", {}, source="voice.pipecat")

    async def stop(self) -> None:
        self._state = VoicePipelineState.STOPPED
