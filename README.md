# JARVIS — Personal Advanced Desktop Assistant

[English](#english) | [فارسی](#فارسی)

---

<a id="english"></a>
## English

JARVIS is a modular, event-driven personal desktop assistant for Windows 11 built with Python 3.12+.
All external downloads and installations are strictly gated behind explicit user approval (see [`reports/PENDING_DOWNLOADS.md`](reports/PENDING_DOWNLOADS.md)).

### Selected Architecture

| Layer | Technology | Current State |
|---|---|---|
| Core & Events | Python 3.12, Pydantic v2, `structlog`, `EventBus` | Implemented |
| CLI | `typer` + `rich` | Implemented |
| Desktop GUI | `PySide6` (Dark HUD, RTL/LTR) | Base HUD Implemented (`PySide6 6.12.1` installed) |
| AI Brain | Gemini (`google-generativeai` / `google-genai` Live) | Text & Live SDK Ready (`google-genai 3.12.0` installed; API key pending) |
| Local AI | `Ollama` (`qwen2.5:3b`, `bge-m3:latest`) | Adapter Ready & Local Models Detected |
| Voice | `Pipecat`, `faster-whisper`, `Piper` | Packages Installed (`pipecat-ai`, `faster-whisper`, `piper-tts`) / Model Weights Pending |
| Vision | `OpenCV`, `MediaPipe`, Multimodal Vision | Contracts Ready (`opencv-python`, `mediapipe` installed) |
| Windows Automation | `Windows-MCP` + `PermissionGuard` | Contracts, Guard & Package Installed (`windows-mcp 0.8.5`, `mcp 2.3.0`) |
| Browser Automation | `Browser-Use` + Prompt-Injection Guard | Package & Chromium Installed on `G:\JARVIS_Storage\ms-playwright` |
| Long-Term Memory | `Mem0` + PII Redaction | Contracts, Filter & Package Installed (`mem0ai 2.2.1`) |

### Quick Commands

```powershell
# Check system, GPU, Ollama, and package readiness
python main.py status
python main.py deps

# View or change configuration
python main.py config show
python main.py config set-lang fa
python main.py config set-provider ollama

# Manage encrypted API keys (Windows DPAPI / Fernet)
python main.py keys status
python main.py keys set GEMINI_API_KEY

# Text chat (requires GEMINI_API_KEY for gemini, or running ollama serve for ollama)
python main.py chat --prompt "سلام جارویس"

# Desktop GUI (requires PySide6 installation approval)
python main.py gui
```

---

<a id="فارسی"></a>
## فارسی

**JARVIS** یک دستیار دسکتاپ ماژولار و رویدادمحور برای ویندوز ۱۱ است که با پایتون ۳.۱۲ توسعه داده می‌شود.
در این پروژه هیچ بسته، مدل هوش مصنوعی یا ابزار خارجی بدون اجازه صریح کاربر دانلود یا نصب نمی‌شود (فهرست کامل در [`reports/PENDING_DOWNLOADS.md`](reports/PENDING_DOWNLOADS.md)).

### قابلیت‌های فعلی (فاز ۱ و زیرساخت فاز ۲)

- مدیریت پیکربندی با `YAML`، `.env` و `Pydantic v2` ([`app/core/config.py`](app/core/config.py))
- لاگ‌گیری ساختاریافته با `structlog` و فایل چرخشی در `logs/jarvis.log` ([`app/core/logging.py`](app/core/logging.py))
- باس رویداد ناهمگام/همگام `EventBus` ([`app/core/events.py`](app/core/events.py))
- شناسایی محیط، GPU، `Ollama` و بسته‌های نصب‌شده بدون دانلود ([`app/core/environment.py`](app/core/environment.py))
- ذخیره‌سازی امن کلیدهای API با رمزنگاری بومی ویندوز (`DPAPI`) یا `Fernet` ([`app/security/secrets.py`](app/security/secrets.py))
- کنترل دسترسی و تاییدیه اقدامات پرخطر (`PermissionGuard`) ([`app/security/permissions.py`](app/security/permissions.py))
- رابط خط فرمان کامل با `Typer` و `Rich` ([`app/cli/commands.py`](app/cli/commands.py))
- ساختار اولیه رابط دسکتاپ `PySide6` با پشتیبانی از راست‌به‌چپ فارسی (RTL) و انگلیسی (LTR) ([`app/gui/main_window.py`](app/gui/main_window.py))
- لایه انتزاعی هوش مصنوعی برای `Gemini` و `Ollama` + اسکلت معماری فازهای ۳ تا ۹
