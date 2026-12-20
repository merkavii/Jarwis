"""Conversation history and context window manager."""

from __future__ import annotations

from app.ai.models import ChatMessage, Role

DEFAULT_SYSTEM_PROMPT_FA = (
    "تو JARVIS هستی؛ یک دستیار هوشمند دسکتاپ پیشرفته، دقیق، مودب و قابل اعتماد برای ویندوز 11. "
    "به زبان کاربر (فارسی یا انگلیسی) به صورت شفاف، ساختارمند و کاربردی پاسخ بده."
)

DEFAULT_SYSTEM_PROMPT_EN = (
    "You are JARVIS, a personal advanced desktop assistant for Windows 11. "
    "Respond clearly, concisely, and accurately in the user's language (English or Persian)."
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
