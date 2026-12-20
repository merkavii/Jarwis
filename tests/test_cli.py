"""Tests for Typer CLI commands and JarvisApplication lifecycle."""

from __future__ import annotations

from typer.testing import CliRunner

from app.cli.commands import cli_app
from app.gui.app import is_pyside6_available
from app.main_app import JarvisApplication

runner = CliRunner()


def test_application_lifecycle() -> None:
    app = JarvisApplication()
    assert app.is_started is False
    app.start()
    assert app.is_started is True
    assert app.container.has("ai_router")
    app.stop()
    assert app.is_started is False


def test_cli_status_and_deps() -> None:
    res_status = runner.invoke(cli_app, ["status"])
    assert res_status.exit_code == 0
    assert "JARVIS System Status" in res_status.stdout

    res_deps = runner.invoke(cli_app, ["deps"])
    assert res_deps.exit_code == 0
    assert "Selected Architecture Dependency Audit" in res_deps.stdout


def test_cli_config_show() -> None:
    res = runner.invoke(cli_app, ["config", "show"])
    assert res.exit_code == 0
    assert "JARVIS" in res.stdout


def test_cli_gui_reports_missing_pyside6() -> None:
    if not is_pyside6_available():
        res = runner.invoke(cli_app, ["gui"])
        assert res.exit_code == 1
        assert "PySide6" in res.stdout
