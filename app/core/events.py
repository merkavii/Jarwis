"""Modular event-driven publish/subscribe EventBus for JARVIS."""

from __future__ import annotations

import asyncio
import fnmatch
import inspect
import uuid
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.core.logging import get_logger

logger = get_logger("jarvis.events")

EventHandler = Callable[["Event"], Any | Awaitable[Any]]


@dataclass(slots=True)
class Event:
    """Immutable-style event payload passed across JARVIS subsystems."""

    topic: str
    payload: dict[str, Any] = field(default_factory=dict)
    source: str = "system"
    correlation_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))


class EventBus:
    """Async and sync compatible event bus with wildcard topic matching."""

    def __init__(self) -> None:
        self._subscribers: dict[str, list[tuple[str, EventHandler]]] = defaultdict(list)
        self._history: list[Event] = []
        self._max_history = 200

    def subscribe(self, pattern: str, handler: EventHandler) -> str:
        """Register a handler for an exact topic or fnmatch pattern (e.g. 'ai.*'). Returns subscription ID."""
        sub_id = uuid.uuid4().hex
        self._subscribers[pattern].append((sub_id, handler))
        return sub_id

    def unsubscribe(self, subscription_id: str) -> bool:
        """Remove a subscriber by its subscription ID."""
        for pattern, entries in list(self._subscribers.items()):
            for idx, (sub_id, _) in enumerate(entries):
                if sub_id == subscription_id:
                    entries.pop(idx)
                    if not entries:
                        del self._subscribers[pattern]
                    return True
        return False

    def _matching_handlers(self, topic: str) -> list[EventHandler]:
        matched: list[EventHandler] = []
        for pattern, entries in self._subscribers.items():
            if pattern == topic or fnmatch.fnmatchcase(topic, pattern):
                matched.extend(handler for _, handler in entries)
        return matched

    def _record(self, event: Event) -> None:
        self._history.append(event)
        if len(self._history) > self._max_history:
            self._history = self._history[-self._max_history :]

    @property
    def recent_events(self) -> list[Event]:
        """Return a copy of recent emitted events."""
        return list(self._history)

    async def publish(self, topic: str, payload: dict[str, Any] | None = None, *, source: str = "system") -> Event:
        """Emit an event asynchronously, awaiting async handlers and isolating handler failures."""
        event = Event(topic=topic, payload=payload or {}, source=source)
        self._record(event)
        for handler in self._matching_handlers(topic):
            try:
                result = handler(event)
                if inspect.isawaitable(result):
                    await result
            except Exception as exc:  # noqa: BLE001
                logger.exception("event_handler_failed", topic=topic, error=str(exc))
        return event

    def publish_sync(self, topic: str, payload: dict[str, Any] | None = None, *, source: str = "system") -> Event:
        """Emit an event synchronously for non-async callers (schedules awaitables if loop is running)."""
        event = Event(topic=topic, payload=payload or {}, source=source)
        self._record(event)
        for handler in self._matching_handlers(topic):
            try:
                result = handler(event)
                if inspect.isawaitable(result):
                    try:
                        loop = asyncio.get_running_loop()
                        loop.create_task(result)  # type: ignore[arg-type]
                    except RuntimeError:
                        asyncio.run(result)  # type: ignore[arg-type]
            except Exception as exc:  # noqa: BLE001
                logger.exception("event_handler_failed_sync", topic=topic, error=str(exc))
        return event
