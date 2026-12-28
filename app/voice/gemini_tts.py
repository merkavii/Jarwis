"""Gemini Cloud Text-to-Speech provider and local audio playback (Persian & English)."""

from __future__ import annotations

import asyncio
import io
import re
import threading
import wave
from collections.abc import AsyncIterator, Callable

from app.core.config import GeminiConfig
from app.core.exceptions import AuthenticationError, ProviderError
from app.security.secrets import SecretManager
from app.voice.interfaces import AudioFrame, SpeechLanguage, TTSProvider


def _extract_sample_rate(mime_type: str, default: int = 24000) -> int:
    match = re.search(r"rate=(\d+)", mime_type or "", flags=re.IGNORECASE)
    return int(match.group(1)) if match else default


def decode_audio_bytes(data: bytes, mime_type: str = "audio/wav") -> tuple[bytes, int, int]:
    """Return (pcm16_bytes, sample_rate, channels) from WAV or raw PCM audio bytes."""
    if data[:4] == b"RIFF":
        with wave.open(io.BytesIO(data), "rb") as wf:
            return wf.readframes(wf.getnframes()), wf.getframerate(), wf.getnchannels()
    rate = _extract_sample_rate(mime_type, default=24000)
    return data, rate, 1


def strip_wav_header_if_present(chunk: bytes) -> tuple[bytes, int | None, int | None]:
    """If chunk starts with a RIFF WAV header, strip it and return (pcm_bytes, sample_rate, channels)."""
    if chunk[:4] != b"RIFF" or len(chunk) < 44:
        return chunk, None, None
    data_idx = chunk.find(b"data")
    if data_idx == -1 or data_idx + 8 > len(chunk):
        return chunk, None, None
    channels = int.from_bytes(chunk[22:24], "little") or 1
    sample_rate = int.from_bytes(chunk[24:28], "little") or 24000
    return chunk[data_idx + 8 :], sample_rate, channels


def play_audio_bytes(data: bytes, mime_type: str = "audio/wav") -> None:
    """Play WAV or PCM16 audio bytes synchronously using sounddevice."""
    import numpy as np
    import sounddevice as sd

    if data[:4] == b"RIFF":
        try:
            import soundfile as sf

            samples, sample_rate = sf.read(io.BytesIO(data), dtype="float32")
            sd.play(samples, samplerate=sample_rate)
            sd.wait()
            return
        except Exception:  # noqa: BLE001
            pass

    pcm_bytes, sample_rate, channels = decode_audio_bytes(data, mime_type)
    samples = np.frombuffer(pcm_bytes, dtype=np.int16)
    if channels > 1:
        samples = samples.reshape(-1, channels)
    sd.play(samples, samplerate=sample_rate)
    sd.wait()


def stop_audio_playback() -> None:
    """Stop any currently playing audio immediately (barge-in support)."""
    try:
        import sounddevice as sd

        sd.stop()
    except Exception:  # noqa: BLE001
        pass


class GeminiTTSProvider(TTSProvider):
    """Cloud TTS backed by Gemini native audio models (no local voice download required)."""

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
        """Pre-initialize the Gemini TTS client on startup to avoid cold latency."""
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

    async def synthesize_raw(self, text: str, *, voice_name: str | None = None) -> tuple[bytes, str]:
        """Generate (audio_bytes, mime_type) from text using Gemini TTS."""
        cleaned = text.strip()
        if not cleaned:
            raise ProviderError("Cannot synthesize empty text.", provider="gemini-tts")

        api_key = self._require_api_key()
        voice = voice_name or self._config.tts_voice

        def _call() -> tuple[bytes, str]:
            from google.genai import types

            client = self._get_client(api_key)
            resp = client.models.generate_content(
                model=self._config.tts_model,
                contents=cleaned,
                config=types.GenerateContentConfig(
                    response_modalities=["AUDIO"],
                    speech_config=types.SpeechConfig(
                        voice_config=types.VoiceConfig(
                            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice)
                        )
                    ),
                ),
            )
            candidates = getattr(resp, "candidates", None) or []
            if not candidates:
                raise ProviderError("Gemini TTS returned no audio candidates.", provider="gemini-tts")
            parts = getattr(candidates[0].content, "parts", None) or []
            for part in parts:
                inline = getattr(part, "inline_data", None)
                if inline and getattr(inline, "data", None):
                    return bytes(inline.data), str(inline.mime_type or "audio/wav")
            raise ProviderError("Gemini TTS response contained no inline audio.", provider="gemini-tts")

        try:
            return await asyncio.to_thread(_call)
        except ProviderError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"Gemini TTS failed: {exc}", provider="gemini-tts") from exc

    def stream_and_play(
        self,
        text: str,
        *,
        voice_name: str | None = None,
        cancel_event: threading.Event | None = None,
        on_first_chunk: Callable[[], None] | None = None,
    ) -> None:
        """Stream PCM audio chunks from Gemini TTS directly to sounddevice (~0.6-0.8s TTFB)."""
        cleaned = text.strip()
        if not cleaned:
            raise ProviderError("Cannot synthesize empty text.", provider="gemini-tts")

        api_key = self._require_api_key()
        voice = voice_name or self._config.tts_voice

        import sounddevice as sd
        from google.genai import types

        client = self._get_client(api_key)
        cfg = types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice)
                )
            ),
        )

        stream_out = None
        first_emitted = False
        try:
            response_stream = client.models.generate_content_stream(
                model=self._config.tts_model,
                contents=cleaned,
                config=cfg,
            )
            for chunk in response_stream:
                if cancel_event is not None and cancel_event.is_set():
                    break
                cands = getattr(chunk, "candidates", None) or []
                if not cands or not cands[0].content or not cands[0].content.parts:
                    continue
                for part in cands[0].content.parts:
                    if cancel_event is not None and cancel_event.is_set():
                        break
                    inline = getattr(part, "inline_data", None)
                    if not inline or not getattr(inline, "data", None):
                        continue
                    raw = bytes(inline.data)
                    mime = str(inline.mime_type or "audio/l16;rate=24000;channels=1")
                    if stream_out is None:
                        pcm, wav_rate, wav_ch = strip_wav_header_if_present(raw)
                        sample_rate = wav_rate or _extract_sample_rate(mime, default=24000)
                        channels = wav_ch or 1
                        stream_out = sd.RawOutputStream(
                            samplerate=sample_rate,
                            channels=channels,
                            dtype="int16",
                        )
                        stream_out.start()
                        raw = pcm
                    if raw:
                        if not first_emitted:
                            first_emitted = True
                            if on_first_chunk is not None:
                                on_first_chunk()
                        stream_out.write(raw)
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"Gemini streaming TTS failed: {exc}", provider="gemini-tts") from exc
        finally:
            if stream_out is not None:
                try:
                    if cancel_event is not None and cancel_event.is_set():
                        stream_out.abort()
                    else:
                        stream_out.stop()
                    stream_out.close()
                except Exception:  # noqa: BLE001
                    pass

    async def synthesize(
        self,
        text: str,
        *,
        language: SpeechLanguage = SpeechLanguage.PERSIAN,
    ) -> AsyncIterator[AudioFrame]:
        _ = language
        raw_bytes, mime_type = await self.synthesize_raw(text)
        pcm_bytes, sample_rate, channels = decode_audio_bytes(raw_bytes, mime_type)
        yield AudioFrame(pcm16=pcm_bytes, sample_rate=sample_rate, channels=channels)
