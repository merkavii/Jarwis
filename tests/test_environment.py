"""Tests for read-only EnvironmentDetector."""

from __future__ import annotations

from app.core.environment import EnvironmentDetector


def test_environment_detector_collect() -> None:
    detector = EnvironmentDetector()
    report = detector.collect()
    assert report.python_version.startswith("3.")
    assert len(report.packages) > 10
    typer_pkg = next(p for p in report.packages if p.distribution_name == "typer")
    assert typer_pkg.installed is True
    data = report.to_dict()
    assert "gpu" in data
    assert "ollama" in data
