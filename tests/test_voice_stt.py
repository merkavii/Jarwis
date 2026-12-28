"""Unit tests for GeminiSTTProvider and WAV encoding."""

from __future__ import annotations

import asyncio
import io
import wave
from pathlib import Path

import numpy as np
import pytest

from app.core.config import GeminiConfig
from app.core.exceptions import AuthenticationError
from app.security.secrets import SecretManager
from app.voice.gemini_stt import (
    SUPPORTED_GEMINI_VOICES,
    GeminiSTTProvider,
    encode_audio_for_upload,
    pcm16_to_wav_bytes,
    trim_silence_pcm16,
)


def test_pcm16_to_wav_bytes() -> None:
    wav_bytes = pcm16_to_wav_bytes(b"\x00\x00" * 160, sample_rate=16000, channels=1)
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        assert wf.getnchannels() == 1
        assert wf.getsampwidth() == 2
        assert wf.getframerate() == 16000
        assert wf.getnframes() == 160


def test_gemini_stt_missing_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("JARVIS_GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    secrets = SecretManager(vault_path=tmp_path / "vault.json", passphrase="pw")
    stt = GeminiSTTProvider(GeminiConfig(), secrets)
    assert stt.is_configured() is False
    assert asyncio.run(stt.transcribe_wav(b"")) == ""

    wav = pcm16_to_wav_bytes(b"\x00\x00" * 160)
    with pytest.raises(AuthenticationError):
        asyncio.run(stt.transcribe_wav(wav))
    assert "Charon" in SUPPORTED_GEMINI_VOICES


def test_trim_silence_and_flac_compression() -> None:
    silence = np.zeros(8000, dtype=np.int16)
    tone = (np.sin(2 * np.pi * 300 * np.linspace(0, 0.5, 8000)) * 4000).astype(np.int16)
    combined = np.concatenate([silence, tone, silence]).tobytes()

    assert trim_silence_pcm16(silence.tobytes()) == b""
    trimmed = trim_silence_pcm16(combined, sample_rate=16000)
    assert 0 < len(trimmed) < len(combined)

    wav = pcm16_to_wav_bytes(combined, sample_rate=16000)
    payload, mime = encode_audio_for_upload(wav)
    assert mime in ("audio/flac", "audio/wav")
    assert 0 < len(payload) < len(wav)
