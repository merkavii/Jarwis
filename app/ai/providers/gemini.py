"""Gemini text and Gemini Live provider adapters."""

from __future__ import annotations

import asyncio
import importlib.util
from collections.abc import AsyncIterator
from typing import Any

import httpx

from app.ai.models import (
    AIResponse,
    ChatMessage,
    LiveSessionState,
    ProviderCapabilities,
    Role,
    StreamChunk,
)
from app.ai.providers.base import AIProvider, LiveSessionProvider
from app.core.config import GeminiConfig
from app.core.exceptions import AuthenticationError, DependencyMissingError, ProviderError
from app.security.secrets import SecretManager


class GeminiTextProvider(AIProvider):
    """Gemini text conversation provider.

    Uses `google.genai` if installed, otherwise uses the installed `google.generativeai`
    package or direct Gemini REST API via `httpx` when an API key is configured.
    """

    def __init__(
        self,
        config: GeminiConfig,
        secrets: SecretManager,
        *,
        tools: list[Any] | None = None,
    ) -> None:
        self._config = config
        self._secrets = secrets
        self._tools: list[Any] = list(tools) if tools else []
        self._genai_client: Any = None
        self._genai_client_key: str | None = None

    def set_tools(self, tools: list[Any]) -> None:
        """Attach callable Python tools for Gemini automatic function calling."""
        self._tools = list(tools)

    def _get_genai_client(self, api_key: str) -> Any:
        if self._genai_client is None or self._genai_client_key != api_key:
            from google import genai  # type: ignore[import-not-found]

            self._genai_client = genai.Client(api_key=api_key)
            self._genai_client_key = api_key
        return self._genai_client

    @property
    def name(self) -> str:
        return "gemini"

    @property
    def model_name(self) -> str:
        return self._config.model

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            text_generation=True,
            streaming=True,
            vision_input=True,
            realtime_live_audio=False,
            realtime_live_video=False,
            local_offline=False,
        )

    def _get_api_key(self) -> str | None:
        return self._secrets.get_secret(
            "GEMINI_API_KEY",
            env_aliases=("JARVIS_GEMINI_API_KEY", "GOOGLE_API_KEY"),
        )

    def is_configured(self) -> bool:
        return bool(self._get_api_key())

    @staticmethod
    def _has_module(module_name: str) -> bool:
        try:
            return importlib.util.find_spec(module_name) is not None
        except (ModuleNotFoundError, ValueError):
            return False

    def _require_api_key(self) -> str:
        key = self._get_api_key()
        if not key:
            raise AuthenticationError(
                "Gemini API key is missing. Set GEMINI_API_KEY in .env or store it via "
                "`jarvis keys set GEMINI_API_KEY`."
            )
        return key

    @staticmethod
    def _to_rest_contents(messages: list[ChatMessage]) -> list[dict[str, Any]]:
        contents: list[dict[str, Any]] = []
        for msg in messages:
            if msg.role == Role.SYSTEM:
                continue
            gemini_role = "model" if msg.role == Role.ASSISTANT else "user"
            contents.append({"role": gemini_role, "parts": [{"text": msg.content}]})
        return contents

    async def generate(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.7,
        system_prompt: str | None = None,
    ) -> AIResponse:
        api_key = self._require_api_key()
        if not messages:
            raise ProviderError("Cannot generate Gemini response from empty message list.", provider=self.name)

        # Prefer google-genai if installed (future upgrade), else google-generativeai, else REST via httpx
        if self._has_module("google.genai"):
            return await self._generate_with_google_genai(api_key, messages, temperature, system_prompt)
        if self._has_module("google.generativeai"):
            return await self._generate_with_legacy_sdk(api_key, messages, temperature, system_prompt)
        return await self._generate_with_rest(api_key, messages, temperature, system_prompt)

    async def _generate_with_google_genai(
        self,
        api_key: str,
        messages: list[ChatMessage],
        temperature: float,
        system_prompt: str | None,
    ) -> AIResponse:
        from google.genai import types  # type: ignore[import-not-found]

        def _call() -> AIResponse:
            client = self._get_genai_client(api_key)
            contents = self._to_rest_contents(messages)
            config = types.GenerateContentConfig(
                temperature=temperature,
                system_instruction=system_prompt,
                tools=self._tools or None,
            )
            resp = client.models.generate_content(
                model=self._config.model,
                contents=contents,
                config=config,
            )
            return AIResponse(
                content=resp.text or "",
                provider=self.name,
                model=self._config.model,
            )

        try:
            return await asyncio.to_thread(_call)
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"Gemini google-genai request failed: {exc}", provider=self.name) from exc

    async def _generate_with_legacy_sdk(
        self,
        api_key: str,
        messages: list[ChatMessage],
        temperature: float,
        system_prompt: str | None,
    ) -> AIResponse:
        import google.generativeai as genai  # type: ignore[import-not-found]

        def _call() -> AIResponse:
            genai.configure(api_key=api_key)
            model = genai.GenerativeModel(
                model_name=self._config.model,
                system_instruction=system_prompt,
            )
            contents = self._to_rest_contents(messages)
            resp = model.generate_content(
                contents,
                generation_config={"temperature": temperature},
            )
            text = getattr(resp, "text", "") or ""
            return AIResponse(content=text, provider=self.name, model=self._config.model)

        try:
            return await asyncio.to_thread(_call)
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"Gemini SDK request failed: {exc}", provider=self.name) from exc

    async def _generate_with_rest(
        self,
        api_key: str,
        messages: list[ChatMessage],
        temperature: float,
        system_prompt: str | None,
    ) -> AIResponse:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self._config.model}:generateContent"
        )
        payload: dict[str, Any] = {
            "contents": self._to_rest_contents(messages),
            "generationConfig": {"temperature": temperature},
        }
        if system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(url, params={"key": api_key}, json=payload)
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPError as exc:
            raise ProviderError(f"Gemini REST request failed: {exc}", provider=self.name) from exc

        candidates = data.get("candidates", [])
        text_parts: list[str] = []
        if candidates:
            parts = candidates[0].get("content", {}).get("parts", [])
            text_parts = [p.get("text", "") for p in parts if "text" in p]
        return AIResponse(
            content="".join(text_parts),
            provider=self.name,
            model=self._config.model,
            raw_metadata={"usageMetadata": data.get("usageMetadata", {})},
        )

    async def stream(
        self,
        messages: list[ChatMessage],
        *,
        temperature: float = 0.7,
        system_prompt: str | None = None,
    ) -> AsyncIterator[StreamChunk]:
        # Cleanly delegates to generate() until streaming chunk adapter is needed in Phase 3/8.
        response = await self.generate(messages, temperature=temperature, system_prompt=system_prompt)
        yield StreamChunk(text=response.content, done=True, provider=self.name, model=self._config.model)


class GeminiLiveProvider(LiveSessionProvider):
    """Architectural adapter for Gemini Live realtime bidirectional audio/video sessions.

    Requires the `google-genai` package (pending user approval) and a valid `GEMINI_API_KEY`.
    """

    def __init__(
        self,
        config: GeminiConfig,
        secrets: SecretManager,
        *,
        tools: list[Any] | None = None,
    ) -> None:
        self._config = config
        self._secrets = secrets
        self._tools: list[Any] = list(tools) if tools else []
        self._genai_client: Any = None
        self._genai_client_key: str | None = None

    def set_tools(self, tools: list[Any]) -> None:
        """Attach callable Python tools for Gemini automatic function calling."""
        self._tools = list(tools)

    def _get_genai_client(self, api_key: str) -> Any:
        if self._genai_client is None or self._genai_client_key != api_key:
            from google import genai  # type: ignore[import-not-found]

            self._genai_client = genai.Client(api_key=api_key)
            self._genai_client_key = api_key
        return self._genai_client
        self._state = LiveSessionState.IDLE
        self._session: Any = None

    @property
    def state(self) -> LiveSessionState:
        return self._state

    @property
    def model_name(self) -> str:
        return self._config.live_model

    def is_ready(self) -> tuple[bool, str]:
        try:
            has_genai = importlib.util.find_spec("google.genai") is not None
        except (ModuleNotFoundError, ValueError):
            has_genai = False
        if not has_genai:
            return False, "Package 'google-genai' is not installed (see reports/PENDING_DOWNLOADS.md)."
        if not self._secrets.get_secret(
            "GEMINI_API_KEY",
            env_aliases=("JARVIS_GEMINI_API_KEY", "GOOGLE_API_KEY"),
        ):
            return False, "GEMINI_API_KEY / JARVIS_GEMINI_API_KEY is not configured."
        return True, "Ready"

    async def connect(self, *, system_prompt: str | None = None) -> None:
        ready, reason = self.is_ready()
        if not ready:
            self._state = LiveSessionState.ERROR
            if "google-genai" in reason:
                raise DependencyMissingError("Gemini Live", "google-genai")
            raise AuthenticationError(reason)

        # Connection skeleton ready for Phase 3 Pipecat / Gemini Live integration.
        self._state = LiveSessionState.CONNECTING
        raise NotImplementedError(
            "GeminiLiveProvider.connect() will be activated in Phase 3 after `google-genai` "
            "and `pipecat-ai` are approved and installed."
        )

    async def send_text(self, text: str) -> None:
        if self._state != LiveSessionState.CONNECTED:
            raise ProviderError("Gemini Live session is not connected.", provider="gemini-live")

    async def send_audio_pcm(self, pcm_bytes: bytes, *, sample_rate: int = 16000) -> None:
        if self._state != LiveSessionState.CONNECTED:
            raise ProviderError("Gemini Live session is not connected.", provider="gemini-live")

    async def interrupt(self) -> None:
        if self._state == LiveSessionState.CONNECTED:
            self._state = LiveSessionState.INTERRUPTED

    async def close(self) -> None:
        self._session = None
        self._state = LiveSessionState.CLOSED
