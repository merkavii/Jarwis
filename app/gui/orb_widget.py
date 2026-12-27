"""Animated JARVIS core orb widget built from the user-provided SVG/CSS design."""

from __future__ import annotations

import os
from enum import Enum

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QRadialGradient
from PySide6.QtWidgets import QVBoxLayout, QWidget


class OrbState(str, Enum):
    IDLE = "idle"
    LISTENING = "listening"
    THINKING = "thinking"
    SPEAKING = "speaking"
    ERROR = "error"


_ORB_STATE_STYLES: dict[OrbState, dict[str, str]] = {
    OrbState.IDLE: {
        "color_one": "#ffbf48",
        "color_two": "#be4a1d",
        "color_three": "#ffbf4780",
        "color_four": "#bf4a1d80",
        "color_five": "#ffbf4740",
        "duration": "2.6s",
        "size": "1.2",
        "label_fa": "آماده",
        "label_en": "IDLE",
    },
    OrbState.LISTENING: {
        "color_one": "#ffd166",
        "color_two": "#d97706",
        "color_three": "#ffd16690",
        "color_four": "#d9770688",
        "color_five": "#ffd16648",
        "duration": "1.5s",
        "size": "1.32",
        "label_fa": "در حال گوش دادن",
        "label_en": "LISTENING",
    },
    OrbState.THINKING: {
        "color_one": "#ff9f1c",
        "color_two": "#be4a1d",
        "color_three": "#ff9f1c95",
        "color_four": "#be4a1d90",
        "color_five": "#ff9f1c50",
        "duration": "0.9s",
        "size": "1.28",
        "label_fa": "در حال پردازش",
        "label_en": "THINKING",
    },
    OrbState.SPEAKING: {
        "color_one": "#ffbf48",
        "color_two": "#e85d04",
        "color_three": "#ffbf48a0",
        "color_four": "#e85d0490",
        "color_five": "#ffbf4855",
        "duration": "1.1s",
        "size": "1.38",
        "label_fa": "در حال پاسخ",
        "label_en": "SPEAKING",
    },
    OrbState.ERROR: {
        "color_one": "#ff595e",
        "color_two": "#991b1b",
        "color_three": "#ff595e88",
        "color_four": "#991b1b88",
        "color_five": "#ff595e40",
        "duration": "2.2s",
        "size": "1.15",
        "label_fa": "خطا",
        "label_en": "ERROR",
    },
}


def build_orb_html(*, background_hex: str = "#111520") -> str:
    """Return HTML embedding the user's SVG/CSS animated orb with dynamic CSS variable hooks."""
    initial = _ORB_STATE_STYLES[OrbState.IDLE]
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  html, body {{
    margin: 0;
    padding: 0;
    width: 100%;
    height: 100%;
    overflow: hidden;
    background: {background_hex};
    display: flex;
    align-items: center;
    justify-content: center;
    user-select: none;
  }}

  .loader {{
    --color-one: {initial["color_one"]};
    --color-two: {initial["color_two"]};
    --color-three: {initial["color_three"]};
    --color-four: {initial["color_four"]};
    --color-five: {initial["color_five"]};
    --time-animation: {initial["duration"]};
    --size: {initial["size"]};
    position: relative;
    width: 100px;
    height: 100px;
    border-radius: 50%;
    transform: translate3d(0, 0, 0) scale(var(--size));
    transition: transform 0.3s ease;
    will-change: transform, filter;
    backface-visibility: hidden;
    contain: layout style;
    box-shadow:
      0 0 22px 0 var(--color-three),
      0 14px 36px 0 var(--color-four);
    animation: colorize calc(var(--time-animation) * 3) ease-in-out infinite;
  }}

  .loader::before {{
    content: "";
    position: absolute;
    top: 0;
    left: 0;
    width: 100px;
    height: 100px;
    border-radius: 50%;
    border-top: solid 1px var(--color-one);
    border-bottom: solid 1px var(--color-two);
    background: linear-gradient(180deg, var(--color-five), var(--color-four));
    box-shadow:
      inset 0 10px 10px 0 var(--color-three),
      inset 0 -10px 10px 0 var(--color-four);
  }}

  .loader .box {{
    width: 100px;
    height: 100px;
    background: linear-gradient(
      180deg,
      var(--color-one) 30%,
      var(--color-two) 70%
    );
    mask: url(#clipping);
    -webkit-mask: url(#clipping);
  }}

  .loader svg {{
    position: absolute;
    top: 0;
    left: 0;
  }}

  .loader svg #clipping {{
    filter: contrast(10);
  }}

  .loader svg #clipping polygon {{
    filter: blur(5px);
    will-change: transform;
  }}

  .loader svg #clipping polygon:nth-child(1) {{
    transform-origin: 75% 25%;
    transform: rotate(90deg);
  }}

  .loader svg #clipping polygon:nth-child(2) {{
    transform-origin: 50% 50%;
    animation: rotation var(--time-animation) linear infinite reverse;
  }}

  .loader svg #clipping polygon:nth-child(3) {{
    transform-origin: 50% 60%;
    animation: rotation var(--time-animation) linear infinite;
    animation-delay: calc(var(--time-animation) / -3);
  }}

  .loader svg #clipping polygon:nth-child(4) {{
    transform-origin: 40% 40%;
    animation: rotation var(--time-animation) linear infinite reverse;
  }}

  .loader svg #clipping polygon:nth-child(5) {{
    transform-origin: 40% 40%;
    animation: rotation var(--time-animation) linear infinite reverse;
    animation-delay: calc(var(--time-animation) / -2);
  }}

  .loader svg #clipping polygon:nth-child(6) {{
    transform-origin: 60% 40%;
    animation: rotation var(--time-animation) linear infinite;
  }}

  .loader svg #clipping polygon:nth-child(7) {{
    transform-origin: 60% 40%;
    animation: rotation var(--time-animation) linear infinite;
    animation-delay: calc(var(--time-animation) / -1.5);
  }}

  @keyframes rotation {{
    0% {{ transform: rotate(0deg); }}
    100% {{ transform: rotate(360deg); }}
  }}

  @keyframes roundness {{
    0% {{ filter: contrast(15); }}
    20% {{ filter: contrast(3); }}
    40% {{ filter: contrast(3); }}
    60% {{ filter: contrast(15); }}
    100% {{ filter: contrast(15); }}
  }}

  @keyframes colorize {{
    0% {{ filter: hue-rotate(0deg); }}
    20% {{ filter: hue-rotate(-30deg); }}
    40% {{ filter: hue-rotate(-60deg); }}
    60% {{ filter: hue-rotate(-90deg); }}
    80% {{ filter: hue-rotate(-45deg); }}
    100% {{ filter: hue-rotate(0deg); }}
  }}
</style>
</head>
<body>
  <div id="jarvis-orb" class="loader">
    <svg width="100" height="100" viewBox="0 0 100 100">
      <defs>
        <mask id="clipping">
          <polygon points="0,0 100,0 100,100 0,100" fill="black"></polygon>
          <polygon points="25,25 75,25 50,75" fill="white"></polygon>
          <polygon points="50,25 75,75 25,75" fill="white"></polygon>
          <polygon points="35,35 65,35 50,65" fill="white"></polygon>
          <polygon points="35,35 65,35 50,65" fill="white"></polygon>
          <polygon points="35,35 65,35 50,65" fill="white"></polygon>
          <polygon points="35,35 65,35 50,65" fill="white"></polygon>
        </mask>
      </defs>
    </svg>
    <div class="box"></div>
  </div>
  <script>
    window.setOrbState = function(cfg) {{
      const el = document.getElementById("jarvis-orb");
      if (!el) return;
      el.style.setProperty("--color-one", cfg.color_one);
      el.style.setProperty("--color-two", cfg.color_two);
      el.style.setProperty("--color-three", cfg.color_three);
      el.style.setProperty("--color-four", cfg.color_four);
      el.style.setProperty("--color-five", cfg.color_five);
      el.style.setProperty("--time-animation", cfg.duration);
      el.style.setProperty("--size", cfg.size);
    }};
  </script>
</body>
</html>
"""


class _FallbackOrbCanvas(QWidget):
    """Lightweight QPainter orb fallback used in headless/offscreen mode or when WebEngine is unavailable."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = OrbState.IDLE
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(40)

    def set_state(self, state: OrbState) -> None:
        self._state = state
        self.update()

    def _tick(self) -> None:
        self._phase = (self._phase + 0.06) % 6.2831853
        self.update()

    def paintEvent(self, _event: object) -> None:
        import math

        cfg = _ORB_STATE_STYLES[self._state]
        c1 = QColor(cfg["color_one"])
        c2 = QColor(cfg["color_two"])
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        cx = self.width() / 2.0
        cy = self.height() / 2.0
        pulse = 1.0 + 0.06 * math.sin(self._phase)
        radius = min(self.width(), self.height()) * 0.28 * pulse

        glow = QRadialGradient(cx, cy, radius * 1.6)
        glow_c1 = QColor(c1)
        glow_c1.setAlpha(130)
        glow_c2 = QColor(c2)
        glow_c2.setAlpha(0)
        glow.setColorAt(0.0, glow_c1)
        glow.setColorAt(1.0, glow_c2)
        painter.setBrush(glow)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(cx - radius * 1.6, cy - radius * 1.6, radius * 3.2, radius * 3.2))

        core = QRadialGradient(cx - radius * 0.25, cy - radius * 0.25, radius * 1.2)
        core.setColorAt(0.0, c1)
        core.setColorAt(1.0, c2)
        painter.setBrush(core)
        painter.drawEllipse(QRectF(cx - radius, cy - radius, radius * 2.0, radius * 2.0))


class JarvisOrbWidget(QWidget):
    """Displays the animated SVG/CSS orb via QWebEngineView, with native QPainter fallback."""

    def __init__(self, parent: QWidget | None = None, *, background_hex: str = "#111520") -> None:
        super().__init__(parent)
        self._state = OrbState.IDLE
        self._background_hex = background_hex
        self._web_view = None
        self._fallback: _FallbackOrbCanvas | None = None
        self._page_ready = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.setMinimumSize(200, 200)

        if self._should_use_webengine():
            try:
                from PySide6.QtWebEngineWidgets import QWebEngineView

                view = QWebEngineView(self)
                view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
                view.page().setBackgroundColor(QColor(background_hex))
                view.loadFinished.connect(self._on_load_finished)
                view.setHtml(build_orb_html(background_hex=background_hex))
                layout.addWidget(view)
                self._web_view = view
            except Exception:  # noqa: BLE001
                self._web_view = None

        if self._web_view is None:
            self._fallback = _FallbackOrbCanvas(self)
            layout.addWidget(self._fallback)

    @staticmethod
    def _should_use_webengine() -> bool:
        return os.environ.get("QT_QPA_PLATFORM", "").lower() != "offscreen"

    @property
    def state(self) -> OrbState:
        return self._state

    @property
    def uses_webengine(self) -> bool:
        return self._web_view is not None

    def state_label(self, language: str = "fa") -> str:
        cfg = _ORB_STATE_STYLES[self._state]
        return cfg["label_fa"] if language == "fa" else cfg["label_en"]

    def _on_load_finished(self, ok: bool) -> None:
        self._page_ready = bool(ok)
        if self._page_ready:
            self._push_state_js()

    def _push_state_js(self) -> None:
        if self._web_view is None or not self._page_ready:
            return
        import json

        payload = json.dumps(_ORB_STATE_STYLES[self._state])
        self._web_view.page().runJavaScript(f"window.setOrbState && window.setOrbState({payload});")

    def set_state(self, state: OrbState) -> None:
        """Update orb animation color, speed, and scale to reflect assistant state."""
        self._state = state
        if self._web_view is not None:
            self._push_state_js()
        if self._fallback is not None:
            self._fallback.set_state(state)
