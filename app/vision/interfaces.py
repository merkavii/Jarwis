"""Vision provider and capture contracts (Phase 4)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class ImageInput:
    """Normalized image frame for webcam, screenshot, or file inspection."""

    data: bytes
    mime_type: str = "image/png"
    width: int = 0
    height: int = 0
    source: str = "unknown"


@dataclass(slots=True)
class VisionAnalysisResult:
    summary: str
    provider: str
    metadata: dict[str, Any] = field(default_factory=dict)


class WebcamSource(ABC):
    """Contract for webcam capture (OpenCV backend)."""

    @abstractmethod
    def capture_frame(self) -> ImageInput: ...


class ScreenObserver(ABC):
    """Contract for Windows desktop screenshot and region observation."""

    @abstractmethod
    def capture_screen(self, *, monitor_index: int = 0) -> ImageInput: ...


class VisionProvider(ABC):
    """Contract for multimodal vision analysis (e.g., Gemini multimodal)."""

    @abstractmethod
    async def analyze_image(self, image: ImageInput, prompt: str) -> VisionAnalysisResult: ...
