"""Typed exception hierarchy for JARVIS."""

from __future__ import annotations


class JarvisError(Exception):
    """Base exception for all JARVIS application errors."""

    def __init__(self, message: str, *, code: str = "JARVIS_ERROR", details: dict | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.details = details or {}


class ConfigurationError(JarvisError):
    """Raised when configuration loading or validation fails."""

    def __init__(self, message: str, *, details: dict | None = None) -> None:
        super().__init__(message, code="CONFIG_ERROR", details=details)


class DependencyMissingError(JarvisError):
    """Raised when an optional or pending component package/binary is not installed."""

    def __init__(
        self,
        component: str,
        package_hint: str | None = None,
        *,
        details: dict | None = None,
    ) -> None:
        hint = f" (required package/tool: {package_hint})" if package_hint else ""
        super().__init__(
            f"Component '{component}' is not installed or unavailable{hint}. "
            "Check reports/PENDING_DOWNLOADS.md before installing.",
            code="DEPENDENCY_MISSING",
            details={"component": component, "package_hint": package_hint, **(details or {})},
        )
        self.component = component
        self.package_hint = package_hint


class AuthenticationError(JarvisError):
    """Raised when an API key or credential is missing or invalid."""

    def __init__(self, message: str, *, details: dict | None = None) -> None:
        super().__init__(message, code="AUTH_ERROR", details=details)


class ProviderError(JarvisError):
    """Raised when an AI, voice, or vision provider fails."""

    def __init__(self, message: str, *, provider: str = "unknown", details: dict | None = None) -> None:
        super().__init__(message, code="PROVIDER_ERROR", details={"provider": provider, **(details or {})})
        self.provider = provider


class SecurityPermissionError(JarvisError):
    """Raised when an action is denied by the security or user confirmation policy."""

    def __init__(self, message: str, *, action: str = "", details: dict | None = None) -> None:
        super().__init__(message, code="PERMISSION_DENIED", details={"action": action, **(details or {})})
        self.action = action


class AutomationError(JarvisError):
    """Raised when Windows or Browser automation fails."""

    def __init__(self, message: str, *, target: str = "unknown", details: dict | None = None) -> None:
        super().__init__(message, code="AUTOMATION_ERROR", details={"target": target, **(details or {})})
        self.target = target


class JarvisMemoryError(JarvisError):
    """Raised when short-term or long-term memory operations fail."""

    def __init__(self, message: str, *, details: dict | None = None) -> None:
        super().__init__(message, code="MEMORY_ERROR", details=details)
