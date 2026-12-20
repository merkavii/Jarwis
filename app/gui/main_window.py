"""Initial PySide6 dark HUD main window supporting Persian RTL and English LTR."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

if TYPE_CHECKING:
    from app.main_app import JarvisApplication


class _ChatWorker(QThread):
    finished_reply = Signal(str, str)  # (provider, content)
    failed_reply = Signal(str)

    def __init__(self, jarvis: JarvisApplication, prompt: str) -> None:
        super().__init__()
        self._jarvis = jarvis
        self._prompt = prompt

    def run(self) -> None:
        try:
            response = asyncio.run(self._jarvis.ai_router.chat(self._prompt))
            self.finished_reply.emit(response.provider, response.content)
        except Exception as exc:  # noqa: BLE001
            self.failed_reply.emit(str(exc))


DARK_HUD_STYLESHEET = """
QMainWindow {
    background-color: #0b101b;
    color: #e2e8f0;
}
QWidget#panel {
    background-color: #121a2b;
    border: 1px solid #1e293b;
    border-radius: 10px;
}
QLabel#title {
    color: #38bdf8;
    font-size: 18px;
    font-weight: 700;
}
QTextEdit, QLineEdit, QComboBox {
    background-color: #0f172a;
    color: #f8fafc;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 8px;
}
QPushButton {
    background-color: #0284c7;
    color: #ffffff;
    border: none;
    border-radius: 8px;
    padding: 8px 16px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #0ea5e9;
}
"""


class JarvisMainWindow(QMainWindow):
    """JARVIS Phase 1/8 desktop HUD foundation built with PySide6."""

    def __init__(self, jarvis: JarvisApplication) -> None:
        super().__init__()
        self._jarvis = jarvis
        self._worker: _ChatWorker | None = None

        self.setWindowTitle(f"{jarvis.settings.app.name} — Desktop Assistant")
        self.resize(jarvis.settings.gui.window_width, jarvis.settings.gui.window_height)
        self.setStyleSheet(DARK_HUD_STYLESHEET)

        self._build_ui()
        self._apply_language_direction(jarvis.settings.app.default_language)
        self._refresh_status()

    def _build_ui(self) -> None:
        root = QWidget()
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(16, 16, 16, 16)
        root_layout.setSpacing(12)

        # Header bar
        header = QHBoxLayout()
        self.title_label = QLabel("J.A.R.V.I.S // CORE HUD")
        self.title_label.setObjectName("title")
        header.addWidget(self.title_label)
        header.addStretch()

        self.provider_combo = QComboBox()
        self.provider_combo.addItems(list(self._jarvis.ai_router.list_providers().keys()))
        self.provider_combo.setCurrentText(self._jarvis.ai_router.active_provider_name)
        self.provider_combo.currentTextChanged.connect(self._on_provider_changed)
        header.addWidget(self.provider_combo)

        self.lang_combo = QComboBox()
        self.lang_combo.addItems(["fa", "en"])
        self.lang_combo.setCurrentText(self._jarvis.settings.app.default_language)
        self.lang_combo.currentTextChanged.connect(self._apply_language_direction)
        header.addWidget(self.lang_combo)
        root_layout.addLayout(header)

        # Body split: Status sidebar + Conversation area
        body = QHBoxLayout()
        body.setSpacing(12)

        status_panel = QWidget()
        status_panel.setObjectName("panel")
        status_panel.setFixedWidth(300)
        status_layout = QVBoxLayout(status_panel)
        self.status_box = QTextEdit()
        self.status_box.setReadOnly(True)
        status_layout.addWidget(QLabel("System & Module Status"))
        status_layout.addWidget(self.status_box)
        body.addWidget(status_panel)

        chat_panel = QWidget()
        chat_panel.setObjectName("panel")
        chat_layout = QVBoxLayout(chat_panel)
        self.chat_history = QTextEdit()
        self.chat_history.setReadOnly(True)
        chat_layout.addWidget(self.chat_history)

        input_row = QHBoxLayout()
        self.prompt_input = QLineEdit()
        self.prompt_input.returnPressed.connect(self._on_send_clicked)
        self.send_button = QPushButton("Send")
        self.send_button.clicked.connect(self._on_send_clicked)
        input_row.addWidget(self.prompt_input)
        input_row.addWidget(self.send_button)
        chat_layout.addLayout(input_row)
        body.addWidget(chat_panel, stretch=1)

        root_layout.addLayout(body, stretch=1)
        self.setCentralWidget(root)

    def _apply_language_direction(self, language: str) -> None:
        is_rtl = language == "fa" and self._jarvis.settings.gui.rtl_for_persian
        direction = Qt.LayoutDirection.RightToLeft if is_rtl else Qt.LayoutDirection.LeftToRight
        self.setLayoutDirection(direction)
        if language == "fa":
            self.prompt_input.setPlaceholderText("پیام خود را برای JARVIS بنویسید...")
            self.send_button.setText("ارسال")
        else:
            self.prompt_input.setPlaceholderText("Type a message for JARVIS...")
            self.send_button.setText("Send")

    def _refresh_status(self) -> None:
        report = self._jarvis.inspect_environment()
        gpu_line = f"GPU: {report.gpu.name} ({report.gpu.vram_total_mb} MB)" if report.gpu.available else "GPU: N/A"
        ollama_line = f"Ollama Models: {', '.join(report.ollama.models) or 'None'}"
        gemini_line = f"Gemini Key: {'Configured' if self._jarvis.gemini_provider.is_configured() else 'Missing'}"
        lines = [
            f"OS: {report.os_name} {report.os_release}",
            f"Python: {report.python_version}",
            gpu_line,
            ollama_line,
            gemini_line,
            f"Voice (Pipecat): {'Ready' if self._jarvis.voice_pipeline.is_backend_available() else 'Pending Install'}",
            f"Windows-MCP: {'Ready' if self._jarvis.windows_automation.is_backend_available() else 'Pending Install'}",
            f"Browser-Use: {'Ready' if self._jarvis.browser_automation.is_backend_available() else 'Pending Install'}",
            f"Memory (Mem0): {'Ready' if self._jarvis.memory.is_backend_available() else 'Pending Install'}",
        ]
        self.status_box.setPlainText("\n".join(lines))

    def _on_provider_changed(self, name: str) -> None:
        if name:
            self._jarvis.ai_router.set_active_provider(name)

    def _on_send_clicked(self) -> None:
        text = self.prompt_input.text().strip()
        if not text:
            return
        self.prompt_input.clear()
        self.chat_history.append(f"You: {text}")
        self.send_button.setEnabled(False)
        self._worker = _ChatWorker(self._jarvis, text)
        self._worker.finished_reply.connect(self._on_reply_ok)
        self._worker.failed_reply.connect(self._on_reply_err)
        self._worker.start()

    def _on_reply_ok(self, provider: str, content: str) -> None:
        self.chat_history.append(f"JARVIS ({provider}): {content}\n")
        self.send_button.setEnabled(True)

    def _on_reply_err(self, error_msg: str) -> None:
        self.chat_history.append(f"[Error] {error_msg}\n")
        self.send_button.setEnabled(True)
