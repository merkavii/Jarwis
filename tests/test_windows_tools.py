"""Unit tests for LocalWindowsExecutor safety guards, URL validation, and system metrics."""

from __future__ import annotations

import pytest

from app.automation.windows.local_executor import LocalWindowsExecutor
from app.core.exceptions import SecurityPermissionError
from app.security.permissions import PermissionGuard, RiskLevel


def test_open_url_blocks_non_http_schemes() -> None:
    executor = LocalWindowsExecutor(PermissionGuard(require_confirmation_from=RiskLevel.HIGH))
    res = executor.open_url_sync("file:///C:/Windows/System32/cmd.exe")
    assert res["opened"] is False


def test_launch_unknown_app_requires_confirmation() -> None:
    denied_guard = PermissionGuard(confirm_callback=lambda _req: False, require_confirmation_from=RiskLevel.HIGH)
    executor = LocalWindowsExecutor(denied_guard)
    with pytest.raises(SecurityPermissionError):
        executor.launch_application_sync("some_custom_unknown_tool.exe")


def test_get_system_status_metrics() -> None:
    metrics = LocalWindowsExecutor.get_system_status_sync()
    assert "cpu_percent" in metrics
    assert metrics["ram_total_gb"] > 0
    assert isinstance(metrics["disk_free_gb"], dict)


def test_new_readonly_and_guarded_tools() -> None:
    denied_guard = PermissionGuard(confirm_callback=lambda _req: False, require_confirmation_from=RiskLevel.HIGH)
    executor = LocalWindowsExecutor(denied_guard)

    procs = executor.list_top_processes_sync(limit=5)
    assert len(procs) > 0
    assert "name" in procs[0]

    net = executor.get_network_status_sync()
    assert "active_interfaces" in net

    files = executor.find_files_sync(folder="jarvis", pattern="*.md")
    assert any("README.md" in f for f in files)

    with pytest.raises(SecurityPermissionError):
        executor.run_powershell_command_sync("Get-Date")
