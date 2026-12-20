"""Lightweight dependency container for JARVIS subsystems."""

from __future__ import annotations

from typing import Any, TypeVar

T = TypeVar("T")


class ServiceContainer:
    """Simple explicit registry for application services."""

    def __init__(self) -> None:
        self._services: dict[str, Any] = {}

    def register(self, name: str, instance: Any) -> None:
        """Register a service instance by logical name."""
        self._services[name] = instance

    def get(self, name: str, expected_type: type[T] | None = None) -> T:
        """Retrieve a registered service or raise KeyError/TypeError."""
        if name not in self._services:
            raise KeyError(f"Service '{name}' is not registered.")
        instance = self._services[name]
        if expected_type is not None and not isinstance(instance, expected_type):
            raise TypeError(f"Service '{name}' is not of type {expected_type.__name__}.")
        return instance

    def has(self, name: str) -> bool:
        """Check whether a service is registered."""
        return name in self._services

    def names(self) -> list[str]:
        """List registered service names."""
        return sorted(self._services.keys())
