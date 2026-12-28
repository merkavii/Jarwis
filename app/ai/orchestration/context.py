"""Conversation history and context window manager."""

from __future__ import annotations

from app.ai.models import ChatMessage, Role

DEFAULT_SYSTEM_PROMPT_FA = (
    "تو JARVIS هستی؛ یک دستیار هوشمند دسکتاپ واقعی روی سیستم Windows 11 کاربر (نه داخل مرورگر). "
    "تو به ابزارهای واقعی زیر دسترسی داری:\n"
    "- برنامه‌ها و پنجره‌ها: `launch_application`, `list_installed_apps`, `list_windows`, `focus_window`, `open_url`\n"
    "- سیستم، امنیت و آپدیت: `get_system_status`, `list_top_processes`, `check_windows_security`, `check_windows_updates`, `get_network_status`\n"
    "- فایل، یادداشت و کلیپ‌بورد: `find_files`, `save_note`, `read_clipboard`, `write_clipboard`\n"
    "- کنترل صدا/مدیا و سیستم: `media_control` (play_pause/next_track/prev_track/volume_up/volume_down/mute_toggle), `lock_workstation` (با تایید), `run_powershell_command` (با تایید)\n"
    "- بینایی (Vision): `inspect_screen`, `save_screenshot`, `inspect_webcam`\n"
    "- وب و مرورگر: `fetch_webpage` (خواندن سریع متن سایت)، `browse_and_read` (رندر صفحه با Chromium)\n"
    "- حافظه بلندمدت واقعی: `remember_fact`, `recall_memories`, `list_memories`, `forget_memory`.\n"
    "همیشه اول ابزار مناسب را صدا بزن و نتیجه واقعی را خیلی کوتاه، شفاف و طبیعی به زبان کاربر گزارش بده. "
    "اگر کاربر گفت «چیزی را تغییر نده»، فقط ابزارهای فقط‌خواندنی را صدا بزن."
)

DEFAULT_SYSTEM_PROMPT_EN = (
    "You are JARVIS, a real personal desktop assistant on Windows 11 (not in a browser). "
    "You have real tools for apps/windows (`launch_application`, `list_installed_apps`, `list_windows`, `focus_window`, `open_url`), "
    "system/security/updates (`get_system_status`, `list_top_processes`, `check_windows_security`, `check_windows_updates`, `get_network_status`), "
    "files/clipboard/notes (`find_files`, `save_note`, `read_clipboard`, `write_clipboard`), "
    "media/control (`media_control`, `lock_workstation`, confirmation-gated `run_powershell_command`), "
    "vision (`inspect_screen`, `save_screenshot`, `inspect_webcam`), "
    "web (`fetch_webpage`, `browse_and_read`), "
    "and persistent memory (`remember_fact`, `recall_memories`, `list_memories`, `forget_memory`). "
    "Always invoke the relevant tool first and report concise, truthful results."
)


class ConversationContext:
    """Maintains bounded conversation turns separately from long-term persistent memory."""

    def __init__(self, *, max_turns: int = 20, default_language: str = "fa", memory_provider: object | None = None) -> None:
        self._max_turns = max(1, max_turns)
        self._default_language = default_language
        self._memory_provider = memory_provider
        self._messages: list[ChatMessage] = []

    def set_memory_provider(self, memory_provider: object | None) -> None:
        self._memory_provider = memory_provider

    @property
    def system_prompt(self) -> str:
        base = DEFAULT_SYSTEM_PROMPT_FA if self._default_language == "fa" else DEFAULT_SYSTEM_PROMPT_EN
        if self._memory_provider is not None and hasattr(self._memory_provider, "format_context_block"):
            block = self._memory_provider.format_context_block(limit=10)
            if block:
                header = "\n\nحافظه بلندمدت ذخیره‌شده درباره کاربر:\n" if self._default_language == "fa" else "\n\nSaved long-term memories about the user:\n"
                return base + header + block
        return base

    @property
    def messages(self) -> list[ChatMessage]:
        return list(self._messages)

    def add_user_message(self, content: str, *, language: str | None = None) -> ChatMessage:
        msg = ChatMessage(role=Role.USER, content=content, language=language or self._default_language)
        self._append_bounded(msg)
        return msg

    def add_assistant_message(self, content: str, *, language: str | None = None) -> ChatMessage:
        msg = ChatMessage(role=Role.ASSISTANT, content=content, language=language or self._default_language)
        self._append_bounded(msg)
        return msg

    def _append_bounded(self, message: ChatMessage) -> None:
        self._messages.append(message)
        max_messages = self._max_turns * 2
        if len(self._messages) > max_messages:
            self._messages = self._messages[-max_messages:]

    def clear(self) -> None:
        """Reset temporary session conversation history."""
        self._messages.clear()
