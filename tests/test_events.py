"""Tests for the modular EventBus."""

from __future__ import annotations

import asyncio

from app.core.events import Event, EventBus


def test_event_bus_sync_and_wildcard() -> None:
    bus = EventBus()
    received: list[str] = []

    sub_id = bus.subscribe("ai.*", lambda evt: received.append(evt.topic))
    bus.publish_sync("ai.request.started", {"model": "gemini"})
    bus.publish_sync("voice.started", {})
    assert received == ["ai.request.started"]

    assert bus.unsubscribe(sub_id) is True
    bus.publish_sync("ai.response.completed", {})
    assert received == ["ai.request.started"]


def test_event_bus_async_and_error_isolation() -> None:
    bus = EventBus()
    seen: list[str] = []

    def failing_handler(_evt: Event) -> None:
        raise RuntimeError("boom")

    async def healthy_handler(evt: Event) -> None:
        seen.append(evt.payload["msg"])

    bus.subscribe("core.ping", failing_handler)
    bus.subscribe("core.ping", healthy_handler)

    asyncio.run(bus.publish("core.ping", {"msg": "ok"}))
    assert seen == ["ok"]
    assert len(bus.recent_events) == 1
