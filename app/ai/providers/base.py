"""Abstract interfaces for AI text and Gemini Live realtime providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

from app.ai.models import AIResponse, ChatMessage, LiveSessionState, ProviderCapabilities, StreamChunk


class AIProvider(ABC):
    """Base contract for all text/multimodal AI providers (Gemini, Ollama, etc.)."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique provider identifier (e.g. 'gemini', 'ollama')."""

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Active model identifier."""

    @property
    @abstractmethod
    def capabilities(self) -> ProviderCapabilities:
        """Capability flags for this provider."""

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if dependencies and credentials/endpoints appear ready."""

    @abstractmethod
    async def generate(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.7,
        system_prompt: str | None = None,
    ) -> AIResponse:
        """Generate a complete response from conversation messages."""

    async def stream(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.7,
        system_prompt: str | None = None,
    ) -> AsyncIterator[StreamChunk]:
        """Stream response chunks. Defaults to wrapping generate() if not overridden."""
        response = await self.generate(messages, temperature=temperature, system_prompt=system_prompt)
        yield StreamChunk(text=response.content, done=True, provider=response.provider, model=response.model)


class LiveSessionProvider(ABC):
    """Contract for bidirectional realtime multimodal sessions (Gemini Live)."""

    @property
    @abstractmethod
    def state(self) -> LiveSessionState:
        """Current live session lifecycle state."""

    @abstractmethod
    async def connect(self, *, system_prompt: str | None = None) -> None:
        """Open a realtime bidirectional session."""

    @abstractmethod
    async def send_text(self, text: str) -> None:
        """Send a user text turn into the active live session."""

    @abstractmethod
    async def send_audio_pcm(self, pcm_bytes: bytes, *, sample_rate: int = 16000) -> None:
        """Stream raw PCM16 mono audio frames into the live session."""

    @abstractmethod
    async def interrupt(self) -> None:
        """Signal barge-in / interruption of current assistant output."""

    @abstractmethod
    async def close(self) -> None:
        """Close the live session cleanly."""
