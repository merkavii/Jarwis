"""Microphone recording and Gemini Cloud Speech-to-Text (Persian & English)."""

from __future__ import annotations

import asyncio
import io
import threading
import wave

from app.core.config import GeminiConfig
from app.core.exceptions import AuthenticationError, ProviderError
from app.security.secrets import SecretManager
from app.voice.interfaces import AudioFrame, SpeechLanguage, STTProvider, TranscriptSegment

SUPPORTED_GEMINI_VOICES: tuple[str, ...] = ("Charon", "Kore", "Puck", "Fenrir", "Aoede")


def pcm16_to_wav_bytes(pcm_bytes: bytes, *, sample_rate: int = 16000, channels: int = 1) -> bytes:
    """Wrap raw PCM16 samples into a standard WAV container."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return buf.getvalue()


class MicrophoneRecorder:
    """Push-to-talk microphone recorder capturing mono PCM16 WAV via sounddevice."""

    def __init__(self, *, sample_rate: int = 16000, channels: int = 1) -> None:
        self._sample_rate = sample_rate
        self._channels = channels
        self._chunks: list[bytes] = []
        self._lock = threading.Lock()
        self._stream = None
        self._recording = False

    @property
    def is_recording(self) -> bool:
        return self._recording

    def start(self) -> None:
        """Start capturing microphone input."""
        if self._recording:
            return
        import sounddevice as sd

        with self._lock:
            self._chunks = []

        def _callback(indata, _frames, _time_info, _status) -> None:
            with self._lock:
                self._chunks.append(bytes(indata))

        try:
            stream = sd.RawInputStream(
                samplerate=self._sample_rate,
                channels=self._channels,
                dtype="int16",
                callback=_callback,
            )
            stream.start()
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"Could not start microphone recording: {exc}", provider="microphone") from exc

        self._stream = stream
        self._recording = True

    def stop(self) -> bytes:
        """Stop capturing and return recorded audio as WAV bytes."""
        stream = self._stream
        self._stream = None
        self._recording = False
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception:  # noqa: BLE001
                pass
        with self._lock:
            raw_pcm = b"".join(self._chunks)
            self._chunks = []
        if not raw_pcm:
            return b""
        return pcm16_to_wav_bytes(raw_pcm, sample_rate=self._sample_rate, channels=self._channels)


class GeminiSTTProvider(STTProvider):
    """Cloud STT backed by Gemini multimodal audio transcription (Persian & English)."""

    def __init__(self, config: GeminiConfig, secrets: SecretManager) -> None:
        self._config = config
        self._secrets = secrets
        self._client = None
        self._client_key: str | None = None

    def _get_client(self, api_key: str):
        if self._client is None or self._client_key != api_key:
            from google import genai

            self._client = genai.Client(api_key=api_key)
            self._client_key = api_key
        return self._client

    def _get_api_key(self) -> str | None:
        return self._secrets.get_secret(
            "GEMINI_API_KEY",
            env_aliases=("JARVIS_GEMINI_API_KEY", "GOOGLE_API_KEY"),
        )

    def is_configured(self) -> bool:
        return bool(self._get_api_key())

    def _require_api_key(self) -> str:
        key = self._get_api_key()
        if not key:
            raise AuthenticationError(
                "Gemini API key is missing. Set JARVIS_GEMINI_API_KEY or GEMINI_API_KEY."
            )
        return key

    async def transcribe_wav(self, wav_bytes: bytes, *, language: SpeechLanguage = SpeechLanguage.AUTO) -> str:
        """Transcribe WAV bytes into text using Gemini."""
        if not wav_bytes:
            return ""
        api_key = self._require_api_key()

        lang_hint = {
            SpeechLanguage.PERSIAN: "The audio is likely in Persian (Farsi).",
            SpeechLanguage.ENGLISH: "The audio is likely in English.",
            SpeechLanguage.AUTO: "The audio may be in Persian (Farsi) or English.",
        }[language]
        prompt = (
            f"Transcribe only the exact spoken words from this audio. {lang_hint} "
            "Do not answer the question or add commentary. If there is no clear speech, return an empty string."
        )

        def _call() -> str:
            from google.genai import types

            client = self._get_client(api_key)
            resp = client.models.generate_content(
                model=self._config.model,
                contents=[
                    types.Part.from_bytes(data=wav_bytes, mime_type="audio/wav"),
                    prompt,
                ],
            )
            return (getattr(resp, "text", "") or "").strip()

        try:
            return await asyncio.to_thread(_call)
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"Gemini STT failed: {exc}", provider="gemini-stt") from exc

    async def transcribe(self, audio: AudioFrame, *, language: SpeechLanguage = SpeechLanguage.AUTO) -> TranscriptSegment:
        wav_bytes = pcm16_to_wav_bytes(audio.pcm16, sample_rate=audio.sample_rate, channels=audio.channels)
        text = await self.transcribe_wav(wav_bytes, language=language)
        return TranscriptSegment(text=text, language=language.value, is_final=True)
