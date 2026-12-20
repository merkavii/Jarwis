# JARVIS Pending Downloads & Installations Report

> **Policy:** Nothing listed below has been downloaded or installed. Explicit user approval is required per item or group before running any `pip` / `uv` / binary / model installation.

## 1. Already Available on System (No Download Needed)

- **Python**: `3.12.10` (`C:\Users\USER\AppData\Local\Programs\Python\Python312\python.exe`)
- **GPU**: `NVIDIA GeForce RTX 4060` (`8188 MiB` VRAM, Driver `610.88`, `torch 2.5.1+cu121`)
- **CLI Tools**: `git`, `uv`, `ollama`, `node`, `npm`
- **Local Ollama Models**: `qwen2.5:3b` (`1.9 GB`), `bge-m3:latest` (`1.2 GB`)
- **Installed Python Packages**: `typer 0.25.1`, `rich 14.3.2`, `pydantic 2.12.4`, `pydantic-settings 2.14.2`, `python-dotenv 1.2.1`, `PyYAML 6.0.3`, `structlog 26.1.0`, `httpx 0.28.1`, `websockets 15.0.1`, `cryptography 48.0.1`, `psutil 7.2.2`, `pywin32 311`, `google-generativeai 0.8.5`, `ollama 0.6.2`, `sounddevice 0.5.5`, `opencv-python 4.13.0.92`, `mediapipe 0.10.35`, `Pillow 13.0.0`, `faiss-cpu 1.14.3`, `SQLAlchemy 2.0.44`, `sentence-transformers 5.6.0`, `pytest 9.1.1`.

---

## 2. Downloadable-Dependency Report (Pending Approval)

### A. Python Packages & Runtime Tools

| Component | Purpose | Required or Optional | Estimated Download Size | Installation Size | Source | Dependencies | GPU Requirement | Current Status |
|---|---|---|---|---|---|---|---|---|
| `PySide6` | Desktop GUI (Qt 6, Persian RTL + English LTR HUD) | Required for GUI (CLI works without it) | ~160–200 MB | ~450–550 MB | https://pypi.org/project/PySide6/ | `shiboken6`, Qt6 Windows DLLs | None (CPU/OS GPU compositor) | Pending approval |
| `google-genai` | Official Google GenAI SDK required for Gemini Live bidirectional audio/video | Required for Gemini Live (Phase 2/3) | ~1–3 MB | ~5–10 MB | https://pypi.org/project/google-genai/ | `httpx`, `websockets`, `pydantic` (already installed) | None (Cloud API) | Pending approval |
| `pipecat-ai` | Real-time audio/video voice pipeline, streaming, VAD & barge-in orchestration | Required for Phase 3 Voice Pipeline | ~5–15 MB | ~25–60 MB (depends on extras) | https://pypi.org/project/pipecat-ai/ | `aiohttp`, `pydantic`, `websockets` (installed); optional `silero-vad`/audio extras | Optional (CPU sufficient for pipeline; GPU helps local VAD/STT) | Pending approval |
| `windows-mcp` + `mcp` | Windows desktop & UI automation over MCP | Required for Phase 5 Windows Automation | ~5–15 MB | ~20–40 MB | https://pypi.org/project/mcp/ & https://github.com/CursorTouch/Windows-MCP | `pydantic`, `httpx`, `pywin32`, `psutil` (installed), UIAutomation bindings | None | Pending approval |
| `browser-use` + `playwright` | Intelligent browser automation + Chromium browser control | Required for Phase 6 Browser Automation | ~10–25 MB (Python pkgs) + ~150–180 MB (Chromium driver) | ~400–550 MB total | https://pypi.org/project/browser-use/ & https://pypi.org/project/playwright/ | `playwright`, `httpx`, `pydantic`, Chromium binary (`playwright install chromium`) | None | Pending approval |
| `mem0ai` | Long-term persistent memory & recall layer | Required for Phase 7 Memory | ~5–15 MB | ~30–80 MB | https://pypi.org/project/mem0ai/ | `pydantic`, vector/LLM client (local `faiss-cpu`/`qdrant-client`) | None (uses embeddings/LLM) | Pending approval |
| `faster-whisper` | Offline GPU/CPU Speech-to-Text (CTranslate2) | Optional (Phase 9 Offline STT) | ~40–90 MB (wheels + `ctranslate2`) | ~150–250 MB | https://pypi.org/project/faster-whisper/ | `ctranslate2`, `onnxruntime` (installed), `huggingface_hub` (installed) | Recommended (RTX 4060 CUDA supported) | Pending approval |
| `piper-tts` | Offline neural Text-to-Speech | Optional (Phase 9 Offline TTS) | ~15–40 MB | ~50–100 MB | https://github.com/rhasspy/piper / https://pypi.org/project/piper-tts/ | `onnxruntime` (installed) | None (fast on CPU) | Pending approval |
| `ffmpeg` (Windows build) | Audio/video codec transcoding helper for media pipelines | Optional (recommended for Phase 3/4/9 audio formats) | ~30–90 MB | ~100–250 MB | https://ffmpeg.org/download.html | None | None | Pending approval |

### B. AI Model Weights & Voice Assets (Separate from Python Packages)

| Component | Purpose | Required or Optional | Estimated Download Size | Installation Size | Source | Dependencies | GPU Requirement | Current Status |
|---|---|---|---|---|---|---|---|---|
| Whisper `large-v3-turbo` or `medium` (CTranslate2) | Offline multilingual STT (strong Persian + English support) | Optional (Phase 9 Offline STT) | `medium`: ~1.5 GB / `large-v3-turbo`: ~1.6 GB | ~1.6–1.7 GB | https://huggingface.co/Systran | `faster-whisper` | ~2.5–4.5 GB VRAM (fits RTX 4060 8 GB) | Pending approval |
| Piper Voice Models (`fa_IR` + `en_US`) | Offline Persian & English TTS voices | Optional (Phase 9 Offline TTS) | ~60–150 MB (2 voices) | ~70–160 MB | https://huggingface.co/rhasspy/piper-voices | `piper-tts` | None (CPU) | Pending approval |
| Silero VAD / OpenWakeWord weights | Local Voice Activity Detection & wake-word (`jarvis`) | Optional (Phase 3/9 local audio) | ~5–25 MB | ~10–35 MB | https://github.com/snakers4/silero-vad & https://github.com/dscripka/openWakeWord | `onnxruntime` / `torch` (installed) | None (CPU) | Pending approval |

---

## 3. Totals & Storage Summary (Estimated)

- **Python Packages + Tools (All Pending Items):**
  - Estimated Download Size: **~421 – 660 MB** (includes Playwright Chromium browser binary ~150–180 MB)
  - Estimated Additional Disk Usage: **~1.22 – 1.83 GB**
- **AI Model Storage (Separate from Python Packages, Offline Phase 9):**
  - Estimated Download Size: **~1.57 – 1.78 GB** (1 Whisper model + 2 Piper voices + VAD/wake-word)
  - Estimated Additional Disk Usage: **~1.68 – 1.90 GB**
- **Combined Grand Total (if all optional + required items are approved):**
  - Estimated Download Size: **~2.0 – 2.44 GB**
  - Estimated Additional Disk Usage: **~2.9 – 3.73 GB**
- **Minimum Core GUI + Gemini Live Only (`PySide6` + `google-genai`):**
  - Estimated Download Size: **~161 – 203 MB**
  - Estimated Additional Disk Usage: **~455 – 560 MB**
- **GPU VRAM Assessment (`NVIDIA GeForce RTX 4060`, `8188 MiB`):**
  - Cloud Gemini / Gemini Live: **0 MB VRAM**
  - Local Ollama `qwen2.5:3b` (already installed): **~2.5–3.2 GB VRAM**
  - Local `faster-whisper` (`medium` or `large-v3-turbo`, int8/fp16): **~2.5–4.5 GB VRAM**
  - Concurrent `qwen2.5:3b` + `faster-whisper` (`~5.5–7.5 GB VRAM`): fits within 8 GB VRAM if other GPU apps are closed, or run Whisper on `int8`/CPU when needed.
