"""Gemini Cloud Text-to-Speech provider and local audio playback (Persian & English)."""

from __future__ import annotations

import asyncio
import io
import queue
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
        prebuffer_ms: int = 350,
    ) -> None:
        """Stream PCM audio chunks using a jitter pre-buffer and dedicated playback thread (zero stutter)."""
        cleaned = text.strip()
        if not cleaned:
            raise ProviderError("Cannot synthesize empty text.", provider="gemini-tts")

        api_key = self._require_api_key()
        voice = voice_name or self._config.tts_voice

        import sounddevice as sd
        from google.genai import types

        audio_queue: queue.Queue[bytes | None] = queue.Queue()
        sample_rate_holder: list[int] = [24000]
        channels_holder: list[int] = [1]
        producer_error: list[BaseException] = []
        format_ready = threading.Event()

        def _producer() -> None:
            got_header_check = False
            leftover = b""
            try:
                client = self._get_client(api_key)
                cfg = types.GenerateContentConfig(
                    response_modalities=["AUDIO"],
                    speech_config=types.SpeechConfig(
                        voice_config=types.VoiceConfig(
                            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice)
                        )
                    ),
                )
                models_to_try = [self._config.tts_model]
                for alt in ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"):
                    if alt not in models_to_try:
                        models_to_try.append(alt)

                response_stream = None
                last_stream_err: BaseException | None = None
                for candidate_model in models_to_try:
                    try:
                        response_stream = client.models.generate_content_stream(
                            model=candidate_model,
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
                                if not got_header_check:
                                    got_header_check = True
                                    pcm, wav_rate, wav_ch = strip_wav_header_if_present(raw)
                                    sample_rate_holder[0] = wav_rate or _extract_sample_rate(mime, default=24000)
                                    channels_holder[0] = wav_ch or 1
                                    raw = pcm
                                    format_ready.set()
                                if leftover:
                                    raw = leftover + raw
                                    leftover = b""
                                frame_bytes = 2 * channels_holder[0]
                                rem = len(raw) % frame_bytes
                                if rem:
                                    leftover = raw[-rem:]
                                    raw = raw[:-rem]
                                if raw:
                                    audio_queue.put(raw)
                        last_stream_err = None
                        break
                    except Exception as exc:  # noqa: BLE001
                        last_stream_err = exc
                        err_text = str(exc)
                        is_rate_limit = "429" in err_text or "RESOURCE_EXHAUSTED" in err_text
                        if not got_header_check and is_rate_limit:
                            continue
                        raise
                if last_stream_err is not None:
                    raise last_stream_err
            except Exception as exc:  # noqa: BLE001
                producer_error.append(exc)
            finally:
                format_ready.set()
                audio_queue.put(None)

        producer_thread = threading.Thread(target=_producer, daemon=True)
        producer_thread.start()

        format_ready.wait(timeout=15.0)
        if producer_error and audio_queue.empty():
            raise ProviderError(f"Gemini streaming TTS failed: {producer_error[0]}", provider="gemini-tts") from producer_error[0]

        sample_rate = sample_rate_holder[0]
        channels = channels_holder[0]
        prebuffer_bytes = int(sample_rate * 2 * channels * max(0, prebuffer_ms) / 1000)

        buffered = bytearray()
        stream_finished = False
        while not stream_finished and len(buffered) < prebuffer_bytes:
            if cancel_event is not None and cancel_event.is_set():
                return
            try:
                item = audio_queue.get(timeout=0.05)
            except queue.Empty:
                continue
            if item is None:
                stream_finished = True
                break
            buffered.extend(item)

        if not buffered and stream_finished:
            if producer_error:
                raise ProviderError(
                    f"Gemini streaming TTS failed: {producer_error[0]}",
                    provider="gemini-tts",
                ) from producer_error[0]
            return

        stream_out = None
        first_emitted = False
        try:
            stream_out = sd.RawOutputStream(
                samplerate=sample_rate,
                channels=channels,
                dtype="int16",
                latency="high",
            )
            stream_out.start()

            if buffered:
                if not first_emitted:
                    first_emitted = True
                    if on_first_chunk is not None:
                        on_first_chunk()
                stream_out.write(bytes(buffered))
                buffered.clear()

            while not stream_finished:
                if cancel_event is not None and cancel_event.is_set():
                    break
                try:
                    item = audio_queue.get(timeout=0.05)
                except queue.Empty:
                    continue
                if item is None:
                    stream_finished = True
                    break
                if not first_emitted:
                    first_emitted = True
                    if on_first_chunk is not None:
                        on_first_chunk()
                stream_out.write(item)
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"Gemini streaming TTS playback failed: {exc}", provider="gemini-tts") from exc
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
            producer_thread.join(timeout=1.0)

        if producer_error and not (cancel_event is not None and cancel_event.is_set()):
            raise ProviderError(
                f"Gemini streaming TTS failed: {producer_error[0]}",
                provider="gemini-tts",
            ) from producer_error[0]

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
