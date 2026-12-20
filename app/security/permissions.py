"""Permission and confirmation guard for Windows and Browser automation actions."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from app.core.events import EventBus
from app.core.exceptions import SecurityPermissionError


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass(slots=True)
class ActionRequest:
    """Describes an automation or privileged action requiring policy evaluation."""

    domain: str  # e.g. 'windows', 'browser', 'filesystem'
    action: str  # e.g. 'focus_window', 'delete_file', 'submit_form'
    description: str
    risk: RiskLevel = RiskLevel.LOW
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class PermissionDecision:
    allowed: bool
    reason: str
    requires_confirmation: bool = False


ConfirmationCallback = Callable[[ActionRequest], bool]


class PermissionGuard:
    """Evaluates action risk and enforces explicit user confirmation for high-impact actions."""

    def __init__(
        self,
        event_bus: EventBus | None = None,
        confirm_callback: ConfirmationCallback | None = None,
        *,
        require_confirmation_from: RiskLevel = RiskLevel.HIGH,
    ) -> None:
        self._event_bus = event_bus
        self._confirm_callback = confirm_callback
        self._threshold = require_confirmation_from

    @staticmethod
    def _risk_rank(level: RiskLevel) -> int:
        order = {
            RiskLevel.LOW: 0,
            RiskLevel.MEDIUM: 1,
            RiskLevel.HIGH: 2,
            RiskLevel.CRITICAL: 3,
        }
        return order[level]

    def evaluate(self, request: ActionRequest) -> PermissionDecision:
        """Evaluate whether an action may proceed or needs explicit confirmation."""
        needs_confirm = self._risk_rank(request.risk) >= self._risk_rank(self._threshold)
        if not needs_confirm:
            return PermissionDecision(allowed=True, reason="Low/medium risk policy permits execution.")

        if self._confirm_callback is None:
            return PermissionDecision(
                allowed=False,
                requires_confirmation=True,
                reason=f"Action '{request.action}' ({request.risk.value}) requires explicit user confirmation.",
            )

        approved = bool(self._confirm_callback(request))
        decision = PermissionDecision(
            allowed=approved,
            requires_confirmation=True,
            reason="Approved by user." if approved else "Denied by user confirmation prompt.",
        )
        if self._event_bus is not None:
            self._event_bus.publish_sync(
                "security.permission_evaluated",
                {
                    "domain": request.domain,
                    "action": request.action,
                    "risk": request.risk.value,
                    "allowed": decision.allowed,
                },
                source="security.permissions",
            )
        return decision

    def authorize_or_raise(self, request: ActionRequest) -> None:
        """Authorize an ActionRequest or raise SecurityPermissionError."""
        decision = self.evaluate(request)
        if not decision.allowed:
            raise SecurityPermissionError(decision.reason, action=request.action)
