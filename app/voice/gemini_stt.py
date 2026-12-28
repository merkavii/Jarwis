"""Microphone recording and fast Gemini Cloud Speech-to-Text (Persian & English)."""

from __future__ import annotations

import asyncio
import io
import threading
import wave

import numpy as np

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


def trim_silence_pcm16(
    pcm_bytes: bytes,
    *,
    sample_rate: int = 16000,
    threshold: int = 280,
    pad_ms: int = 180,
) -> bytes:
    """Trim leading and trailing silence from mono PCM16 audio while keeping short padding."""
    if not pcm_bytes:
        return b""
    samples = np.frombuffer(pcm_bytes, dtype=np.int16)
    if samples.size == 0:
        return b""
    active = np.flatnonzero(np.abs(samples) > threshold)
    if active.size == 0:
        return b""
    pad = int(sample_rate * pad_ms / 1000)
    start = max(0, int(active[0]) - pad)
    end = min(samples.size, int(active[-1]) + pad)
    return samples[start:end].tobytes()


def encode_audio_for_upload(
    audio_bytes: bytes,
    *,
    sample_rate: int = 16000,
    channels: int = 1,
) -> tuple[bytes, str]:
    """Compress PCM16 WAV bytes into lossless FLAC (55-85% smaller upload) with WAV fallback."""
    if not audio_bytes:
        return b"", "audio/wav"

    pcm_bytes = audio_bytes
    if audio_bytes[:4] == b"RIFF":
        with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
            sample_rate = wf.getframerate()
            channels = wf.getnchannels()
            pcm_bytes = wf.readframes(wf.getnframes())

    trimmed = trim_silence_pcm16(pcm_bytes, sample_rate=sample_rate) if channels == 1 else pcm_bytes
    if not trimmed:
        return b"", "audio/flac"

    try:
        import soundfile as sf

        samples = np.frombuffer(trimmed, dtype=np.int16)
        if channels > 1:
            samples = samples.reshape(-1, channels)
        out = io.BytesIO()
        sf.write(out, samples, sample_rate, format="FLAC", subtype="PCM_16")
        return out.getvalue(), "audio/flac"
    except Exception:  # noqa: BLE001
        return pcm16_to_wav_bytes(trimmed, sample_rate=sample_rate, channels=channels), "audio/wav"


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
    """Fast cloud STT using dedicated `gemini-3.5-transcribe`, FLAC compression, and silence trimming."""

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

    def warmup(self) -> None:
        """Pre-initialize the Gemini client on startup so the first voice turn has no cold init."""
        key = self._get_api_key()
        if key:
            self._get_client(key)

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
        """Trim silence, compress to FLAC, and transcribe via fast Gemini transcription model."""
        if not wav_bytes:
            return ""
        api_key = self._require_api_key()

        payload, mime_type = encode_audio_for_upload(wav_bytes)
        if not payload:
            # Pure silence — skip network request completely!
            return ""

        lang_hint = {
            SpeechLanguage.PERSIAN: "Persian (Farsi)",
            SpeechLanguage.ENGLISH: "English",
            SpeechLanguage.AUTO: "Persian (Farsi) or English",
        }[language]
        prompt = f"Transcribe spoken words only ({lang_hint}). No commentary."

        def _call() -> str:
            from google.genai import types

            client = self._get_client(api_key)
            resp = client.models.generate_content(
                model=self._config.stt_model,
                contents=[
                    types.Part.from_bytes(data=payload, mime_type=mime_type),
                    prompt,
                ],
            )
            extracted: list[str] = []
            cands = getattr(resp, "candidates", None) or []
            for cand in cands:
                content = getattr(cand, "content", None)
                parts = getattr(content, "parts", None) or []
                for part in parts:
                    tr = getattr(part, "audio_transcription", None)
                    if tr is not None:
                        tr_text = getattr(tr, "text", None) or (tr if isinstance(tr, str) else "")
                        if tr_text:
                            extracted.append(str(tr_text).strip())
                            continue
                    txt = getattr(part, "text", None)
                    if txt:
                        extracted.append(str(txt).strip())
            if extracted:
                return " ".join(extracted).strip()
            return (getattr(resp, "text", "") or "").strip()

        try:
            return await asyncio.to_thread(_call)
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"Gemini STT failed: {exc}", provider="gemini-stt") from exc

    async def transcribe(self, audio: AudioFrame, *, language: SpeechLanguage = SpeechLanguage.AUTO) -> TranscriptSegment:
        wav_bytes = pcm16_to_wav_bytes(audio.pcm16, sample_rate=audio.sample_rate, channels=audio.channels)
        text = await self.transcribe_wav(wav_bytes, language=language)
        return TranscriptSegment(text=text, language=language.value, is_final=True)
