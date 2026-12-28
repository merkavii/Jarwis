"""Local Screen Capture, Webcam Capture, and Gemini Multimodal Vision Provider."""

from __future__ import annotations

import asyncio
import io
from datetime import datetime
from pathlib import Path
from typing import Any

from app.core.config import GeminiConfig
from app.core.exceptions import AuthenticationError, ProviderError
from app.security.secrets import SecretManager
from app.vision.interfaces import ImageInput, ScreenObserver, VisionAnalysisResult, VisionProvider, WebcamSource


def _encode_resized_jpeg(pil_image: Any, *, max_width: int = 1440, quality: int = 82) -> tuple[bytes, int, int]:
    """Downscale wide screenshots for fast multimodal upload while preserving text clarity."""
    width, height = pil_image.size
    if width > max_width:
        ratio = max_width / float(width)
        new_size = (max_width, max(1, int(height * ratio)))
        pil_image = pil_image.resize(new_size)
        width, height = pil_image.size
    rgb = pil_image.convert("RGB")
    buf = io.BytesIO()
    rgb.save(buf, format="JPEG", quality=quality, optimize=True)
    return buf.getvalue(), width, height


class LocalScreenObserver(ScreenObserver):
    """Captures the Windows desktop using Pillow ImageGrab."""

    def capture_screen(self, *, monitor_index: int = 0) -> ImageInput:
        _ = monitor_index
        try:
            from PIL import ImageGrab

            img = ImageGrab.grab(all_screens=False)
            data, width, height = _encode_resized_jpeg(img, max_width=1440, quality=84)
            return ImageInput(data=data, mime_type="image/jpeg", width=width, height=height, source="screen")
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"Screen capture failed: {exc}", provider="screen") from exc

    def save_screenshot(self, output_dir: Path, filename: str | None = None) -> Path:
        from PIL import ImageGrab

        output_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        name = Path(filename).name if filename else f"screenshot_{stamp}.png"
        if not name.lower().endswith((".png", ".jpg", ".jpeg")):
            name = f"{name}.png"
        target = output_dir / name
        img = ImageGrab.grab(all_screens=False)
        img.save(target)
        return target


class LocalWebcamSource(WebcamSource):
    """Captures a single frame from the local webcam using OpenCV."""

    def __init__(self, *, camera_index: int = 0) -> None:
        self._camera_index = camera_index

    def capture_frame(self) -> ImageInput:
        try:
            import cv2
            from PIL import Image

            cap = cv2.VideoCapture(self._camera_index)
            if not cap.isOpened():
                raise ProviderError(f"Webcam index {self._camera_index} could not be opened.", provider="webcam")
            try:
                ok, frame = cap.read()
            finally:
                cap.release()
            if not ok or frame is None:
                raise ProviderError("Failed to read frame from webcam.", provider="webcam")
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(rgb_frame)
            data, width, height = _encode_resized_jpeg(img, max_width=1280, quality=82)
            return ImageInput(data=data, mime_type="image/jpeg", width=width, height=height, source="webcam")
        except ProviderError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"Webcam capture failed: {exc}", provider="webcam") from exc


class GeminiVisionProvider(VisionProvider):
    """Analyzes screen/webcam images via Gemini multimodal vision."""

    def __init__(self, config: GeminiConfig, secrets: SecretManager) -> None:
        self._config = config
        self._secrets = secrets
        self._client: Any = None
        self._client_key: str | None = None

    def _get_api_key(self) -> str | None:
        return self._secrets.get_secret(
            "GEMINI_API_KEY",
            env_aliases=("JARVIS_GEMINI_API_KEY", "GOOGLE_API_KEY"),
        )

    def _get_client(self, api_key: str) -> Any:
        if self._client is None or self._client_key != api_key:
            from google import genai

            self._client = genai.Client(api_key=api_key)
            self._client_key = api_key
        return self._client

    def analyze_image_sync(self, image: ImageInput, prompt: str) -> VisionAnalysisResult:
        api_key = self._get_api_key()
        if not api_key:
            raise AuthenticationError("Gemini API key is missing for vision analysis.")
        try:
            from google.genai import types

            client = self._get_client(api_key)
            resp = client.models.generate_content(
                model=self._config.model,
                contents=[
                    types.Part.from_bytes(data=image.data, mime_type=image.mime_type),
                    prompt.strip() or "Describe what is visible in this image clearly and concisely.",
                ],
            )
            summary = (getattr(resp, "text", "") or "").strip()
            return VisionAnalysisResult(
                summary=summary,
                provider="gemini-vision",
                metadata={"source": image.source, "width": image.width, "height": image.height},
            )
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"Gemini vision analysis failed: {exc}", provider="gemini-vision") from exc

    async def analyze_image(self, image: ImageInput, prompt: str) -> VisionAnalysisResult:
        return await asyncio.to_thread(self.analyze_image_sync, image, prompt)
