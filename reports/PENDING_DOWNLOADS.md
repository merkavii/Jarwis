# JARVIS Pending Downloads & Installations Report

> **Policy:** Nothing listed below has been downloaded or installed. Explicit user approval is required per item or group before running any `pip` / `uv` / binary / model installation.

## 1. Already Available on System (No Download Needed)

- **Python**: `3.12.10` (`C:\Users\USER\AppData\Local\Programs\Python\Python312\python.exe`)
- **GPU**: `NVIDIA GeForce RTX 4060` (`8188 MiB` VRAM, Driver `610.88`, `torch 2.5.1+cu121`)
- **CLI Tools**: `git`, `uv`, `ollama`, `node`, `npm`
- **Local Ollama Models**: `qwen2.5:3b` (`1.9 GB`), `bge-m3:latest` (`1.2 GB`)
- **Storage Policy (Off `C:`)**: Virtual environment at `D:\jarvis\.venv` (`--system-site-packages`); caches, Playwright browsers, and future AI models configured at **`G:\JARVIS_Storage`** (`cache/pip`, `cache/uv`, `cache/huggingface`, `cache/torch`, `ms-playwright`, `models`).
- **Installed Python Packages (in `D:\jarvis\.venv` + host)**: `typer 0.25.1`, `rich 14.3.2`, `pydantic 2.14.3`, `pydantic-settings 2.14.2`, `python-dotenv 1.2.4`, `PyYAML 6.0.3`, `structlog 26.1.0`, `httpx 0.28.1`, `websockets 15.0.1`, `cryptography 48.0.1`, `psutil 7.2.2`, `pywin32 311`, `google-generativeai 0.8.5`, `google-genai 2.34.0` (pinned in `.venv` for compatibility; `3.12.0` on host), `PySide6 6.12.1`, `pipecat-ai 1.19.0`, `windows-mcp 0.8.5`, `mcp 2.3.0`, `browser-use 1.0.12`, `playwright 1.66.1` (+ Chromium `161.0.8219.4` on `G:\JARVIS_Storage\ms-playwright`), `mem0ai 2.2.1`, `faster-whisper 1.2.1`, `piper-tts 1.9.2`, `ollama 0.6.2`, `sounddevice 0.5.5`, `opencv-python 4.13.0.92`, `mediapipe 0.10.35`, `Pillow 13.0.0`, `faiss-cpu 1.14.3`, `SQLAlchemy 2.0.44`, `sentence-transformers 5.6.0`, `pytest 9.1.1`.

---

## 2. Downloadable-Dependency Report (Pending Approval)

### A. Python Packages & Runtime Tools

| Component | Purpose | Required or Optional | Estimated Download Size | Installation Size | Source | Dependencies | GPU Requirement | Current Status |
|---|---|---|---|---|---|---|---|---|
| `PySide6` | Desktop GUI (Qt 6, Persian RTL + English LTR HUD) | Required for GUI (CLI works without it) | ~261 MB (actual wheel set incl. WebEngine) | ~550–700 MB | https://pypi.org/project/PySide6/ | `shiboken6`, `PySide6_Essentials`, `PySide6_Addons`, `PySide6_WebEngine`, `PySide6_Pdf` | None (CPU/OS GPU compositor) | **Already available (`6.12.1`)** |
| `google-genai` | Official Google GenAI SDK required for Gemini Live bidirectional audio/video | Required for Gemini Live (Phase 2/3) | ~2 MB (actual) | ~8–15 MB | https://pypi.org/project/google-genai/ | `httpx2`, `websockets`, `pydantic`, `google-auth` | None (Cloud API) | **Already available (`2.34.0` in `.venv`)** |
| `pipecat-ai` | Real-time audio/video voice pipeline, streaming, VAD & barge-in orchestration | Required for Phase 3 Voice Pipeline | Installed (cached on `G:`) | Installed in `D:\jarvis\.venv` | https://pypi.org/project/pipecat-ai/ | `aiohttp`, `loguru`, `soundfile`, `pipecat-resampler`, `onnxruntime` | Optional | **Already available (`1.19.0`)** |
| `windows-mcp` + `mcp` | Windows desktop & UI automation over MCP | Required for Phase 5 Windows Automation | Installed (cached on `G:`) | Installed in `D:\jarvis\.venv` | https://pypi.org/project/mcp/ & https://github.com/CursorTouch/Windows-MCP | `fastmcp`, `comtypes`, `dxcam`, `pywin32`, `psutil` | None | **Already available (`0.8.5` / `2.3.0`)** |
| `browser-use` + `playwright` | Intelligent browser automation + Chromium browser control | Required for Phase 6 Browser Automation | ~457 MB (Chromium + Headless Shell + Playwright FFmpeg on `G:`) | Stored on `G:\JARVIS_Storage\ms-playwright` | https://pypi.org/project/browser-use/ & https://pypi.org/project/playwright/ | `cdp-use`, `browser-harness`, Chromium `161.0.8219.4` | None | **Already available (`1.0.12` / `1.66.1`)** |
| `mem0ai` | Long-term persistent memory & recall layer | Required for Phase 7 Memory | Installed (cached on `G:`) | Installed in `D:\jarvis\.venv` | https://pypi.org/project/mem0ai/ | `qdrant-client`, `pydantic`, `posthog` | None | **Already available (`2.2.1`)** |
| `faster-whisper` | Offline GPU/CPU Speech-to-Text (CTranslate2) | Optional (Phase 9 Offline STT) | Installed (`ctranslate2` + `av` cached on `G:`) | Installed in `D:\jarvis\.venv` | https://pypi.org/project/faster-whisper/ | `ctranslate2`, `av`, `onnxruntime`, `huggingface_hub` | Recommended (RTX 4060 CUDA supported) | **Already available (`1.2.1`)** |
| `piper-tts` | Offline neural Text-to-Speech | Optional (Phase 9 Offline TTS) | Installed (cached on `G:`) | Installed in `D:\jarvis\.venv` | https://github.com/rhasspy/piper / https://pypi.org/project/piper-tts/ | `onnxruntime` | None (fast on CPU) | **Already available (`1.9.2`)** |
| `ffmpeg` (system PATH build) | Audio/video codec transcoding helper for media pipelines (note: Playwright bundled FFmpeg already exists at `G:\JARVIS_Storage\ms-playwright\ffmpeg-1013`) | Optional | ~30–90 MB | ~100–250 MB | https://ffmpeg.org/download.html | None | None | Pending approval |

### B. AI Model Weights & Voice Assets (Separate from Python Packages)

| Component | Purpose | Required or Optional | Estimated Download Size | Installation Size | Source | Dependencies | GPU Requirement | Current Status |
|---|---|---|---|---|---|---|---|---|
| Whisper `large-v3-turbo` or `medium` (CTranslate2) | Offline multilingual STT (strong Persian + English support) | Optional (Phase 9 Offline STT) | `medium`: ~1.5 GB / `large-v3-turbo`: ~1.6 GB | ~1.6–1.7 GB | https://huggingface.co/Systran | `faster-whisper` | ~2.5–4.5 GB VRAM (fits RTX 4060 8 GB) | Pending approval |
| Piper Voice Models (`fa_IR` + `en_US`) | Offline Persian & English TTS voices | Optional (Phase 9 Offline TTS) | ~60–150 MB (2 voices) | ~70–160 MB | https://huggingface.co/rhasspy/piper-voices | `piper-tts` | None (CPU) | Pending approval |
| Silero VAD / OpenWakeWord weights | Local Voice Activity Detection & wake-word (`jarvis`) | Optional (Phase 3/9 local audio) | ~5–25 MB | ~10–35 MB | https://github.com/snakers4/silero-vad & https://github.com/dscripka/openWakeWord | `onnxruntime` / `torch` (installed) | None (CPU) | Pending approval |

---

## 3. Totals & Storage Summary (Estimated — Remaining Pending Items)

- **Remaining Optional System Tool (`ffmpeg` on PATH):**
  - Estimated Download Size: **~30 – 90 MB**
  - Estimated Additional Disk Usage: **~100 – 250 MB**
- **AI Model Storage (Separate from Python Packages, Offline Phase 9 — NOT Downloaded Yet, Target: `G:\JARVIS_Storage\models`):**
  - Estimated Download Size: **~1.57 – 1.78 GB** (1 Whisper model + 2 Piper voices + VAD/wake-word)
  - Estimated Additional Disk Usage: **~1.68 – 1.90 GB**
- **Remaining Combined Grand Total (if all remaining optional items are approved):**
  - Estimated Download Size: **~1.60 – 1.87 GB**
  - Estimated Additional Disk Usage: **~1.78 – 2.15 GB**
- **Already Approved & Installed:**
  - All selected architecture Python packages are installed inside `D:\jarvis\.venv` (with pip cache and Playwright Chromium `161.0.8219.4` on `G:\JARVIS_Storage`).
- **GPU VRAM Assessment (`NVIDIA GeForce RTX 4060`, `8188 MiB`):**
  - Cloud Gemini / Gemini Live: **0 MB VRAM**
  - Local Ollama `qwen2.5:3b` (already installed): **~2.5–3.2 GB VRAM**
  - Local `faster-whisper` (`medium` or `large-v3-turbo`, int8/fp16): **~2.5–4.5 GB VRAM**
  - Concurrent `qwen2.5:3b` + `faster-whisper` (`~5.5–7.5 GB VRAM`): fits within 8 GB VRAM if other GPU apps are closed, or run Whisper on `int8`/CPU when needed.
