"""PySide6 Desktop GUI package for JARVIS."""

from app.gui.app import is_pyside6_available, launch_gui
from app.gui.orb_widget import JarvisOrbWidget, OrbState, build_orb_html

__all__ = ["JarvisOrbWidget", "OrbState", "build_orb_html", "is_pyside6_available", "launch_gui"]
