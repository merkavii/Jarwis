"""Vision subsystem contracts (webcam, screenshots, video, and vision providers)."""

from app.vision.interfaces import ImageInput, ScreenObserver, VisionAnalysisResult, VisionProvider, WebcamSource
from app.vision.local_vision import GeminiVisionProvider, LocalScreenObserver, LocalWebcamSource

__all__ = [
    "GeminiVisionProvider",
    "ImageInput",
    "LocalScreenObserver",
    "LocalWebcamSource",
    "ScreenObserver",
    "VisionAnalysisResult",
    "VisionProvider",
    "WebcamSource",
]
