"""Unit tests for GeminiTTSProvider helpers and validation."""

from __future__ import annotations

import asyncio
import io
import wave
from pathlib import Path

import pytest

from app.core.config import GeminiConfig
from app.core.exceptions import AuthenticationError, ProviderError
from app.security.secrets import SecretManager
from app.voice.gemini_tts import GeminiTTSProvider, decode_audio_bytes, strip_wav_header_if_present


def _make_wav_bytes(sample_rate: int = 24000, frames: int = 100) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * frames)
    return buf.getvalue()


def test_decode_wav_and_raw_pcm() -> None:
    wav_data = _make_wav_bytes(sample_rate=24000, frames=120)
    pcm, rate, channels = decode_audio_bytes(wav_data, "audio/wav")
    assert rate == 24000
    assert channels == 1
    assert len(pcm) == 240

    raw_pcm, raw_rate, raw_ch = decode_audio_bytes(b"\x01\x00\x02\x00", "audio/L16;rate=16000")
    assert raw_rate == 16000
    assert raw_ch == 1
    assert raw_pcm == b"\x01\x00\x02\x00"


def test_gemini_tts_validation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("JARVIS_GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    secrets = SecretManager(vault_path=tmp_path / "vault.json", passphrase="pw")
    tts = GeminiTTSProvider(GeminiConfig(), secrets)

    assert tts.is_configured() is False
    with pytest.raises(ProviderError):
        asyncio.run(tts.synthesize_raw("   "))
    with pytest.raises(AuthenticationError):
        asyncio.run(tts.synthesize_raw("سلام"))


def test_strip_wav_header_if_present() -> None:
    wav_data = _make_wav_bytes(sample_rate=24000, frames=50)
    pcm, rate, ch = strip_wav_header_if_present(wav_data)
    assert rate == 24000
    assert ch == 1
    assert len(pcm) == 100

    raw = b"\x01\x02\x03\x04"
    same, raw_rate, raw_ch = strip_wav_header_if_present(raw)
    assert same == raw
    assert raw_rate is None
    assert raw_ch is None
