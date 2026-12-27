"""Tests for the PySide6 dark HUD main window (headless offscreen verification)."""

from __future__ import annotations

import os

import pytest

from app.gui.app import is_pyside6_available
from app.main_app import JarvisApplication


@pytest.mark.skipif(not is_pyside6_available(), reason="PySide6 is not installed")
def test_jarvis_main_window_rtl_and_ltr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    os.environ["QT_QPA_PLATFORM"] = "offscreen"

    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    from app.gui.main_window import JarvisMainWindow
    from app.gui.orb_widget import OrbState, build_orb_html

    html = build_orb_html()
    assert 'id="clipping"' in html
    assert "#ffbf48" in html
    assert "@keyframes colorize" in html

    qt_app = QApplication.instance() or QApplication([])
    assert qt_app is not None

    jarvis = JarvisApplication()
    jarvis.start()
    try:
        window = JarvisMainWindow(jarvis)
        assert "JARVIS" in window.windowTitle()

        window._apply_language_direction("fa")
        assert window.layoutDirection() == Qt.LayoutDirection.RightToLeft

        window._apply_language_direction("en")
        assert window.layoutDirection() == Qt.LayoutDirection.LeftToRight

        window._set_orb_state(OrbState.THINKING)
        assert window.orb_widget.state == OrbState.THINKING
        assert window.orb_state_label.text() == "THINKING"
        assert window.voice_combo.count() >= 4
        window._on_voice_name_changed("Kore")
        assert window._selected_voice == "Kore"
        assert window.mic_button.text() == "🎤 Mic"
        window.close()
    finally:
        jarvis.stop()
