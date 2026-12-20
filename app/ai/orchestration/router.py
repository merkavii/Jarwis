"""AI provider registry, routing, and event-driven conversation orchestration."""

from __future__ import annotations

from app.ai.models import AIResponse
from app.ai.orchestration.context import ConversationContext
from app.ai.providers.base import AIProvider
from app.core.events import EventBus
from app.core.exceptions import ProviderError


class AIRouter:
    """Routes chat requests to the selected AIProvider and updates conversation context."""

    def __init__(
        self,
        *,
        active_provider: str,
        context: ConversationContext,
        event_bus: EventBus | None = None,
    ) -> None:
        self._providers: dict[str, AIProvider] = {}
        self._active_provider = active_provider
        self._context = context
        self._event_bus = event_bus

    @property
    def context(self) -> ConversationContext:
        return self._context

    @property
    def active_provider_name(self) -> str:
        return self._active_provider

    def register_provider(self, provider: AIProvider) -> None:
        self._providers[provider.name] = provider

    def list_providers(self) -> dict[str, AIProvider]:
        return dict(self._providers)

    def set_active_provider(self, name: str) -> None:
        if name not in self._providers:
            raise ProviderError(f"Unknown AI provider '{name}'.", provider=name)
        self._active_provider = name
        if self._event_bus is not None:
            self._event_bus.publish_sync(
                "ai.provider.changed",
                {"provider": name, "model": self._providers[name].model_name},
                source="ai.router",
            )

    def get_active_provider(self) -> AIProvider:
        if self._active_provider not in self._providers:
            raise ProviderError(
                f"Active AI provider '{self._active_provider}' is not registered.",
                provider=self._active_provider,
            )
        return self._providers[self._active_provider]

    async def chat(self, user_text: str, *, temperature: float = 0.7, provider_name: str | None = None) -> AIResponse:
        """Send a user turn to the active (or requested) AI provider and update context."""
        target_name = provider_name or self._active_provider
        if target_name not in self._providers:
            raise ProviderError(f"AI provider '{target_name}' is not registered.", provider=target_name)
        provider = self._providers[target_name]

        self._context.add_user_message(user_text)
        if self._event_bus is not None:
            await self._event_bus.publish(
                "ai.request.started",
                {"provider": provider.name, "model": provider.model_name},
                source="ai.router",
            )

        try:
            response = await provider.generate(
                self._context.messages,
                temperature=temperature,
                system_prompt=self._context.system_prompt,
            )
        except Exception as exc:
            if self._event_bus is not None:
                await self._event_bus.publish(
                    "ai.request.failed",
                    {"provider": provider.name, "error": str(exc)},
                    source="ai.router",
                )
            raise

        self._context.add_assistant_message(response.content)
        if self._event_bus is not None:
            await self._event_bus.publish(
                "ai.response.completed",
                {"provider": response.provider, "model": response.model, "chars": len(response.content)},
                source="ai.router",
            )
        return response
