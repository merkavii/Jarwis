"""Abstract contracts for real-time audio, VAD, wake-word, STT, and TTS (Persian & English)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass
from enum import Enum


class SpeechLanguage(str, Enum):
    PERSIAN = "fa"
    ENGLISH = "en"
    AUTO = "auto"


class VoicePipelineState(str, Enum):
    STOPPED = "stopped"
    LISTENING = "listening"
    PROCESSING = "processing"
    SPEAKING = "speaking"
    INTERRUPTED = "interrupted"


@dataclass(slots=True)
class AudioFrame:
    pcm16: bytes
    sample_rate: int = 16000
    channels: int = 1


@dataclass(slots=True)
class TranscriptSegment:
    text: str
    language: str
    is_final: bool = True
    confidence: float | None = None


class AudioInputSource(ABC):
    """Microphone capture contract (backed by sounddevice/Pipecat when enabled)."""

    @abstractmethod
    async def start(self) -> None: ...

    @abstractmethod
    async def stop(self) -> None: ...

    @abstractmethod
    def frames(self) -> AsyncIterator[AudioFrame]: ...


class VADProvider(ABC):
    """Voice Activity Detection contract for speech onset/offset & barge-in."""

    @abstractmethod
    def is_speech(self, frame: AudioFrame) -> bool: ...


class WakeWordDetector(ABC):
    """Wake-word detection contract (e.g., 'jarvis')."""

    @abstractmethod
    def detect(self, frame: AudioFrame) -> bool: ...


class STTProvider(ABC):
    """Speech-to-Text contract supporting Persian ('fa') and English ('en')."""

    @abstractmethod
    async def transcribe(self, audio: AudioFrame, *, language: SpeechLanguage = SpeechLanguage.AUTO) -> TranscriptSegment: ...


class TTSProvider(ABC):
    """Text-to-Speech contract supporting Persian ('fa') and English ('en')."""

    @abstractmethod
    async def synthesize(self, text: str, *, language: SpeechLanguage = SpeechLanguage.PERSIAN) -> AsyncIterator[AudioFrame]: ...
