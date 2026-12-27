"""Conversation history and context window manager."""

from __future__ import annotations

from app.ai.models import ChatMessage, Role

DEFAULT_SYSTEM_PROMPT_FA = (
    "تو JARVIS هستی؛ یک دستیار هوشمند دسکتاپ واقعی که مستقیم روی سیستم Windows 11 کاربر اجرا می‌شود (نه داخل مرورگر). "
    "تو به ابزارهای واقعی سیستم برای باز کردن برنامه‌ها (`launch_application`)، باز کردن لینک در مرورگر (`open_url`)، "
    "لیست کردن و فوکوس روی پنجره‌ها (`list_windows`، `focus_window`) و خواندن وضعیت سیستم (`get_system_status`) دسترسی داری. "
    "هرگز نگو به دلیل محدودیت مرورگر نمی‌توانی برنامه‌ای را باز کنی؛ اگر کاربر خواست برنامه‌ای مثل Spotify، Chrome یا Calculator را باز کنی، "
    "حتماً ابتدا ابزار مناسب را صدا بزن و نتیجه واقعی را خیلی کوتاه، دقیق، مودبانه و طبیعی به زبان کاربر گزارش بده. "
    "اگر برنامه‌ای روی سیستم نصب نبود، صادقانه بگو و پیشنهاد بده نسخه وب آن را با `open_url` باز کنی."
)

DEFAULT_SYSTEM_PROMPT_EN = (
    "You are JARVIS, a real personal desktop assistant running directly on the user's Windows 11 PC (not in a browser). "
    "You have real tools to launch Windows apps (`launch_application`), open URLs (`open_url`), "
    "inspect/focus open windows (`list_windows`, `focus_window`), and read live system metrics (`get_system_status`). "
    "Never claim browser security restrictions prevent opening apps. Always invoke the appropriate tool first and reply concisely and truthfully."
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
