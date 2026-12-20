"""Local Ollama AI provider using the locally installed Ollama server and models."""

from __future__ import annotations

import importlib.util
import shutil

import httpx

from app.ai.models import AIResponse, ChatMessage, ProviderCapabilities
from app.ai.providers.base import AIProvider
from app.core.config import OllamaConfig
from app.core.exceptions import DependencyMissingError, ProviderError


class OllamaProvider(AIProvider):
    """Local offline AI provider communicating with Ollama over localhost HTTP."""

    def __init__(self, config: OllamaConfig) -> None:
        self._config = config

    @property
    def name(self) -> str:
        return "ollama"

    @property
    def model_name(self) -> str:
        return self._config.model

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            text_generation=True,
            streaming=True,
            vision_input=False,
            realtime_live_audio=False,
            realtime_live_video=False,
            local_offline=True,
        )

    def is_configured(self) -> bool:
        has_cli = shutil.which("ollama") is not None
        try:
            has_sdk = importlib.util.find_spec("ollama") is not None
        except (ModuleNotFoundError, ValueError):
            has_sdk = False
        return has_cli or has_sdk

    async def is_server_reachable(self) -> bool:
        """Check whether the local Ollama HTTP daemon is currently running."""
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                resp = await client.get(f"{self._config.host.rstrip('/')}/api/tags")
                return resp.status_code == 200
        except httpx.HTTPError:
            return False

    async def generate(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.7,
        system_prompt: str | None = None,
    ) -> AIResponse:
        if not self.is_configured():
            raise DependencyMissingError("Ollama", "ollama")

        payload_messages: list[dict[str, str]] = []
        if system_prompt:
            payload_messages.append({"role": "system", "content": system_prompt})
        for msg in messages:
            payload_messages.append({"role": msg.role.value, "content": msg.content})

        url = f"{self._config.host.rstrip('/')}/api/chat"
        payload = {
            "model": self._config.model,
            "messages": payload_messages,
            "stream": False,
            "options": {"temperature": temperature},
        }
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                resp = await client.post(url, json=payload)
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"Ollama request failed (ensure `ollama serve` is running at {self._config.host}): {exc}",
                provider=self.name,
            ) from exc

        message_obj = data.get("message", {})
        return AIResponse(
            content=message_obj.get("content", ""),
            provider=self.name,
            model=self._config.model,
            finish_reason=data.get("done_reason"),
            raw_metadata={"total_duration": data.get("total_duration")},
        )
