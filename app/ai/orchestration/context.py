"""Conversation history and context window manager."""

from __future__ import annotations

from app.ai.models import ChatMessage, Role

DEFAULT_SYSTEM_PROMPT_FA = (
    "تو JARVIS هستی؛ یک دستیار هوشمند دسکتاپ واقعی که مستقیم روی سیستم Windows 11 کاربر اجرا می‌شود (نه داخل مرورگر). "
    "تو به ابزارهای واقعی زیر دسترسی داری:\n"
    "- باز کردن برنامه‌ها (`launch_application`)، جستجوی برنامه‌های نصب‌شده (`list_installed_apps`)، باز کردن لینک (`open_url`)\n"
    "- لیست و فوکوس روی پنجره‌ها (`list_windows`، `focus_window`)\n"
    "- وضعیت سخت‌افزار و دیسک‌های C/D/E/F/G (`get_system_status`) و پروسه‌های پرمصرف (`list_top_processes`)\n"
    "- بررسی فقط‌خواندنی امنیت ویندوز دیفندر و تهدیدها (`check_windows_security`) بدون هیچ تغییری\n"
    "- بررسی فقط‌خواندنی آپدیت‌های ویندوز و نیاز به ریستارت (`check_windows_updates`) بدون هیچ تغییری\n"
    "- وضعیت شبکه (`get_network_status`)، جستجوی فایل‌ها (`find_files`)، خواندن کلیپ‌بورد (`read_clipboard`)\n"
    "- اجرای دستور PowerShell (`run_powershell_command`) که فقط با تایید صریح پنجره Yes/No کاربر اجرا می‌شود.\n"
    "همیشه اول ابزار مناسب را صدا بزن و نتیجه واقعی را خیلی کوتاه، شفاف و طبیعی به زبان کاربر گزارش بده. "
    "اگر کاربر گفت «چیزی را تغییر نده»، فقط ابزارهای فقط‌خواندنی را صدا بزن و هرگز `run_powershell_command` مخرب اجرا نکن."
)

DEFAULT_SYSTEM_PROMPT_EN = (
    "You are JARVIS, a real personal desktop assistant running directly on the user's Windows 11 PC (not in a browser). "
    "You have real tools for launching/finding apps (`launch_application`, `list_installed_apps`), opening URLs (`open_url`), "
    "window control (`list_windows`, `focus_window`), live metrics & processes (`get_system_status`, `list_top_processes`), "
    "read-only Windows Defender security (`check_windows_security`), read-only Windows Updates (`check_windows_updates`), "
    "network (`get_network_status`), file search (`find_files`), clipboard (`read_clipboard`), and confirmation-gated "
    "`run_powershell_command`. Always invoke the relevant tool first and report concise, truthful results."
)


class ConversationContext:
    """Maintains bounded conversation turns separately from long-term persistent memory."""

    def __init__(self, *, max_turns: int = 20, default_language: str = "fa") -> None:
        self._max_turns = max(1, max_turns)
        self._default_language = default_language
        self._messages: list[ChatMessage] = []

    @property
    def system_prompt(self) -> str:
        return DEFAULT_SYSTEM_PROMPT_FA if self._default_language == "fa" else DEFAULT_SYSTEM_PROMPT_EN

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
