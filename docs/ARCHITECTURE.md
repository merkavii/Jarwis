# JARVIS Architecture Overview

## 1. Core Event-Driven Lifecycle (`app/main_app.py`, `app/core/`)
- `JarvisSettings` loads defaults from `config/settings.yaml`, overlays `config/user_settings.yaml`, and applies `JARVIS_*` / `.env` overrides.
- `EventBus` decouples subsystems (`app.*`, `ai.*`, `voice.*`, `security.*`).
- `ServiceContainer` holds active singleton services.
- `EnvironmentDetector` performs read-only host/GPU/Ollama/package checks.

## 2. Security & Safety (`app/security/`)
- `SecretManager`: Precedence = environment variables -> encrypted local vault (`data/secrets/vault.json` protected via Windows DPAPI `CryptProtectData`, or PBKDF2+Fernet).
- `PermissionGuard`: Evaluates `ActionRequest(domain, action, risk)` and blocks `HIGH`/`CRITICAL` operations unless explicitly confirmed by the user callback.

## 3. AI Layer (`app/ai/`)
- `AIProvider` & `LiveSessionProvider` define clean contracts.
- `GeminiTextProvider`: Supports `google-genai` (when approved), `google-generativeai` (installed `0.8.5`), or direct `httpx` REST calls.
- `GeminiLiveProvider`: Prepared for bidirectional Gemini Live once `google-genai` + API key are available.
- `OllamaProvider`: Connects to local `ollama` (`qwen2.5:3b` already installed).
- `ConversationContext`: Bounded short-term sliding turn window separate from long-term memory.

## 4. Interfaces for Upcoming Phases (`app/voice/`, `app/vision/`, `app/automation/`, `app/memory/`, `app/gui/`)
- **Voice**: `PipecatVoicePipeline`, `AudioInputSource`, `VADProvider`, `WakeWordDetector`, `STTProvider`, `TTSProvider` supporting `fa` and `en`.
- **Vision**: `WebcamSource`, `ScreenObserver`, `VisionProvider`.
- **Windows Automation**: `WindowsMCPClient` enforcing `PermissionGuard`.
- **Browser Automation**: `BrowserUseAdapter` enforcing `PermissionGuard` + `sanitize_untrusted_web_text`.
- **Memory**: `Mem0MemoryAdapter` + `redact_sensitive_text`.
- **GUI**: `JarvisMainWindow` (`PySide6`) with dark HUD theme and dynamic RTL/LTR switching.
