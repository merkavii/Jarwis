"""PySide6 GUI launcher with explicit availability guard."""

from __future__ import annotations

import importlib.util
from typing import TYPE_CHECKING

from app.core.exceptions import DependencyMissingError

if TYPE_CHECKING:
    from app.main_app import JarvisApplication


def is_pyside6_available() -> bool:
    """Return True if PySide6 is installed and importable."""
    try:
        return importlib.util.find_spec("PySide6") is not None
    except (ModuleNotFoundError, ValueError):
        return False


def launch_gui(app: JarvisApplication) -> int:
    """Launch the PySide6 JARVIS desktop interface, or raise DependencyMissingError if missing."""
    if not is_pyside6_available():
        raise DependencyMissingError("PySide6 Desktop GUI", "PySide6")

    from PySide6.QtWidgets import QApplication

    from app.gui.main_window import JarvisMainWindow

    qt_app = QApplication.instance() or QApplication([])
    window = JarvisMainWindow(app)
    window.show()
    return int(qt_app.exec())
