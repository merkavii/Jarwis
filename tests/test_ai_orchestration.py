"""Tests for AI orchestration, context management, and Gemini/Ollama providers."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from app.ai.models import AIResponse, ChatMessage, ProviderCapabilities
from app.ai.orchestration.context import ConversationContext
from app.ai.orchestration.router import AIRouter
from app.ai.providers.base import AIProvider
from app.ai.providers.gemini import GeminiLiveProvider, GeminiTextProvider
from app.core.config import GeminiConfig
from app.core.events import EventBus
from app.core.exceptions import AuthenticationError, DependencyMissingError
from app.security.secrets import SecretManager


class _FakeProvider(AIProvider):
    @property
    def name(self) -> str:
        return "fake"

    @property
    def model_name(self) -> str:
        return "fake-1"

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities()

    def is_configured(self) -> bool:
        return True

    async def generate(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.7,
        system_prompt: str | None = None,
    ) -> AIResponse:
        return AIResponse(content=f"echo:{messages[-1].content}", provider=self.name, model=self.model_name)


def test_conversation_context_bounded_turns() -> None:
    ctx = ConversationContext(max_turns=2, default_language="fa")
    for i in range(4):
        ctx.add_user_message(f"u{i}")
        ctx.add_assistant_message(f"a{i}")
    assert len(ctx.messages) == 4
    assert ctx.messages[0].content == "u2"


def test_ai_router_chat_updates_context_and_events() -> None:
    bus = EventBus()
    ctx = ConversationContext(max_turns=10, default_language="en")
    router = AIRouter(active_provider="fake", context=ctx, event_bus=bus)
    router.register_provider(_FakeProvider())

    reply = asyncio.run(router.chat("hello jarvis"))
    assert reply.content == "echo:hello jarvis"
    assert len(ctx.messages) == 2
    topics = [e.topic for e in bus.recent_events]
    assert "ai.request.started" in topics
    assert "ai.response.completed" in topics


def test_gemini_missing_key_and_live_dependency(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("JARVIS_GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    secrets = SecretManager(vault_path=tmp_path / "vault.json", passphrase="pw")
    cfg = GeminiConfig()

    gemini = GeminiTextProvider(cfg, secrets)
    assert gemini.is_configured() is False
    with pytest.raises(AuthenticationError):
        asyncio.run(gemini.generate([ChatMessage(role="user", content="hi")]))  # type: ignore[arg-type]

    live = GeminiLiveProvider(cfg, secrets)
    ready, _ = live.is_ready()
    if not ready:
        with pytest.raises((DependencyMissingError, AuthenticationError)):
            asyncio.run(live.connect())
