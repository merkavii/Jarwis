"""Initial PySide6 dark HUD main window supporting Persian RTL and English LTR."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.gui.orb_widget import JarvisOrbWidget, OrbState
from app.voice.gemini_stt import SUPPORTED_GEMINI_VOICES, MicrophoneRecorder
from app.voice.gemini_tts import play_audio_bytes, stop_audio_playback
from app.voice.interfaces import SpeechLanguage

if TYPE_CHECKING:
    from app.main_app import JarvisApplication


class _StatusWorker(QThread):
    status_ready = Signal(str)

    def __init__(self, jarvis: JarvisApplication) -> None:
        super().__init__()
        self._jarvis = jarvis

    def run(self) -> None:
        # Warm up STT and TTS clients in background alongside hardware scan
        try:
            self._jarvis.stt_provider.warmup()
            self._jarvis.tts_provider.warmup()
        except Exception:  # noqa: BLE001
            pass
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
            f"Gemini Live: {'Ready' if self._jarvis.gemini_live_provider.is_ready()[0] else 'Pending Key'}",
            f"Voice (Pipecat): {'Installed' if self._jarvis.voice_pipeline.is_backend_available() else 'Pending'}",
            f"Windows-MCP: {'Installed' if self._jarvis.windows_automation.is_backend_available() else 'Pending'}",
            f"Browser-Use: {'Installed' if self._jarvis.browser_automation.is_backend_available() else 'Pending'}",
            f"Memory (Mem0): {'Installed' if self._jarvis.memory.is_backend_available() else 'Pending'}",
        ]
        self.status_ready.emit("\n".join(lines))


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


class _VoiceWorker(QThread):
    playback_started = Signal()
    playback_finished = Signal()
    playback_failed = Signal(str)

    def __init__(self, jarvis: JarvisApplication, text: str, *, voice_name: str | None = None) -> None:
        super().__init__()
        import threading

        self._jarvis = jarvis
        self._text = text
        self._voice_name = voice_name
        self._cancel_event = threading.Event()

    def cancel(self) -> None:
        self._cancel_event.set()
        stop_audio_playback()

    def run(self) -> None:
        try:
            self._jarvis.tts_provider.stream_and_play(
                self._text,
                voice_name=self._voice_name,
                cancel_event=self._cancel_event,
                on_first_chunk=self.playback_started.emit,
            )
            self.playback_finished.emit()
        except Exception as exc:  # noqa: BLE001
            if not self._cancel_event.is_set():
                self.playback_failed.emit(str(exc))
            else:
                self.playback_finished.emit()


class _STTWorker(QThread):
    finished_text = Signal(str)
    failed_stt = Signal(str)

    def __init__(self, jarvis: JarvisApplication, wav_bytes: bytes, language: str) -> None:
        super().__init__()
        self._jarvis = jarvis
        self._wav_bytes = wav_bytes
        self._language = language

    def run(self) -> None:
        try:
            lang_enum = (
                SpeechLanguage.PERSIAN
                if self._language == "fa"
                else SpeechLanguage.ENGLISH
                if self._language == "en"
                else SpeechLanguage.AUTO
            )
            text = asyncio.run(self._jarvis.stt_provider.transcribe_wav(self._wav_bytes, language=lang_enum))
            self.finished_text.emit(text)
        except Exception as exc:  # noqa: BLE001
            self.failed_stt.emit(str(exc))


DARK_HUD_STYLESHEET = """
QMainWindow {
    background-color: #090b10;
    color: #e2e8f0;
}
QWidget#panel {
    background-color: #111520;
    border: 1px solid #2a241d;
    border-radius: 12px;
}
QLabel#title {
    color: #ffbf48;
    font-size: 18px;
    font-weight: 700;
    letter-spacing: 1px;
}
QLabel#orb_state {
    color: #ffbf48;
    font-size: 12px;
    font-weight: 600;
    padding: 4px 10px;
    background-color: #1d1914;
    border: 1px solid #4a3518;
    border-radius: 10px;
}
QTextEdit, QLineEdit, QComboBox {
    background-color: #0c1018;
    color: #f8fafc;
    border: 1px solid #2d3340;
    border-radius: 8px;
    padding: 8px;
}
QLineEdit:focus, QComboBox:focus {
    border: 1px solid #ffbf48;
}
QPushButton {
    background-color: #be4a1d;
    color: #ffffff;
    border: none;
    border-radius: 8px;
    padding: 8px 18px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #d95d26;
}
QPushButton:disabled {
    background-color: #473228;
    color: #9ca3af;
}
"""


class JarvisMainWindow(QMainWindow):
    """JARVIS Phase 1/8 desktop HUD foundation built with PySide6."""

    permission_requested = Signal(object, object)  # (ActionRequest, holder dict)

    def __init__(self, jarvis: JarvisApplication) -> None:
        super().__init__()
        self._jarvis = jarvis
        self._worker: _ChatWorker | None = None
        self._status_worker: _StatusWorker | None = None
        self._voice_worker: _VoiceWorker | None = None
        self._stt_worker: _STTWorker | None = None
        self._recorder = MicrophoneRecorder(
            sample_rate=jarvis.settings.voice.sample_rate,
            channels=jarvis.settings.voice.channels,
        )
        self._voice_enabled = jarvis.tts_provider.is_configured()
        self._selected_voice = jarvis.settings.ai.gemini.tts_voice
        self._current_language = jarvis.settings.app.default_language

        self.setWindowTitle(f"{jarvis.settings.app.name} — Desktop Assistant")
        self.resize(jarvis.settings.gui.window_width, jarvis.settings.gui.window_height)
        self.setStyleSheet(DARK_HUD_STYLESHEET)

        self._build_ui()
        self.permission_requested.connect(self._show_permission_dialog)
        self._jarvis.permissions._confirm_callback = self._confirm_from_any_thread
        self._apply_language_direction(jarvis.settings.app.default_language)
        self.status_box.setPlainText("Loading system status...")
        QTimer.singleShot(50, self._refresh_status)

    def _confirm_from_any_thread(self, request: object) -> bool:
        import threading

        holder: dict[str, object] = {"approved": False, "event": threading.Event()}
        self.permission_requested.emit(request, holder)
        holder["event"].wait(timeout=60)  # type: ignore[union-attr]
        return bool(holder["approved"])

    def _show_permission_dialog(self, request: object, holder: dict[str, object]) -> None:
        title = "تایید عملیات JARVIS" if self._current_language == "fa" else "JARVIS Action Confirmation"
        desc = getattr(request, "description", str(request))
        risk = getattr(getattr(request, "risk", None), "value", "high")
        body = (
            f"آیا اجازه انجام این عملیات ({risk}) را می‌دهید؟\n\n{desc}"
            if self._current_language == "fa"
            else f"Allow this {risk}-risk action?\n\n{desc}"
        )
        reply = QMessageBox.question(self, title, body, QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        holder["approved"] = reply == QMessageBox.StandardButton.Yes
        holder["event"].set()  # type: ignore[union-attr]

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

        self.voice_toggle = QPushButton()
        self.voice_toggle.setCheckable(True)
        self.voice_toggle.setChecked(self._voice_enabled)
        self.voice_toggle.toggled.connect(self._on_voice_toggled)
        header.addWidget(self.voice_toggle)

        self.voice_combo = QComboBox()
        self.voice_combo.addItems(list(SUPPORTED_GEMINI_VOICES))
        if self._selected_voice in SUPPORTED_GEMINI_VOICES:
            self.voice_combo.setCurrentText(self._selected_voice)
        self.voice_combo.currentTextChanged.connect(self._on_voice_name_changed)
        header.addWidget(self.voice_combo)

        self.stop_voice_button = QPushButton()
        self.stop_voice_button.setVisible(False)
        self.stop_voice_button.clicked.connect(self._stop_voice)
        header.addWidget(self.stop_voice_button)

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
        status_panel.setFixedWidth(310)
        status_layout = QVBoxLayout(status_panel)
        status_layout.setContentsMargins(14, 14, 14, 14)
        status_layout.setSpacing(10)

        self.orb_widget = JarvisOrbWidget(status_panel, background_hex="#111520")
        self.orb_widget.setFixedHeight(210)
        status_layout.addWidget(self.orb_widget)

        self.orb_state_label = QLabel()
        self.orb_state_label.setObjectName("orb_state")
        self.orb_state_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        status_layout.addWidget(self.orb_state_label)

        self.status_box = QTextEdit()
        self.status_box.setReadOnly(True)
        self.status_header_label = QLabel("System & Module Status")
        status_layout.addWidget(self.status_header_label)
        status_layout.addWidget(self.status_box, stretch=1)
        body.addWidget(status_panel)

        chat_panel = QWidget()
        chat_panel.setObjectName("panel")
        chat_layout = QVBoxLayout(chat_panel)
        self.chat_history = QTextEdit()
        self.chat_history.setReadOnly(True)
        chat_layout.addWidget(self.chat_history)

        input_row = QHBoxLayout()
        self.mic_button = QPushButton()
        self.mic_button.setCheckable(True)
        self.mic_button.clicked.connect(self._on_mic_clicked)
        self.screen_button = QPushButton("📸")
        self.screen_button.setToolTip("Inspect Screen / تحلیل صفحه نمایش")
        self.screen_button.clicked.connect(self._on_inspect_screen_clicked)
        self.prompt_input = QLineEdit()
        self.prompt_input.returnPressed.connect(self._on_send_clicked)
        self.send_button = QPushButton("Send")
        self.send_button.clicked.connect(self._on_send_clicked)
        input_row.addWidget(self.mic_button)
        input_row.addWidget(self.screen_button)
        input_row.addWidget(self.prompt_input)
        input_row.addWidget(self.send_button)
        chat_layout.addLayout(input_row)
        body.addWidget(chat_panel, stretch=1)

        root_layout.addLayout(body, stretch=1)
        self.setCentralWidget(root)

    def _apply_language_direction(self, language: str) -> None:
        self._current_language = language
        is_rtl = language == "fa" and self._jarvis.settings.gui.rtl_for_persian
        direction = Qt.LayoutDirection.RightToLeft if is_rtl else Qt.LayoutDirection.LeftToRight
        self.setLayoutDirection(direction)
        if language == "fa":
            self.prompt_input.setPlaceholderText("پیام خود را برای JARVIS بنویسید...")
            self.send_button.setText("ارسال")
            self.status_header_label.setText("وضعیت سیستم و ماژول‌ها")
            self.voice_toggle.setText("🔊 صدا: روشن" if self._voice_enabled else "🔇 صدا: خاموش")
            self.stop_voice_button.setText("⏹ توقف")
            self.mic_button.setText("⏹ ارسال صدا" if self._recorder.is_recording else "🎤 صحبت")
        else:
            self.prompt_input.setPlaceholderText("Type a message for JARVIS...")
            self.send_button.setText("Send")
            self.status_header_label.setText("System & Module Status")
            self.voice_toggle.setText("🔊 Voice: ON" if self._voice_enabled else "🔇 Voice: OFF")
            self.stop_voice_button.setText("⏹ Stop")
            self.mic_button.setText("⏹ Send Audio" if self._recorder.is_recording else "🎤 Mic")
        self._update_orb_state_label()

    def _set_orb_state(self, state: OrbState) -> None:
        self.orb_widget.set_state(state)
        self._update_orb_state_label()

    def _update_orb_state_label(self) -> None:
        self.orb_state_label.setText(self.orb_widget.state_label(self._current_language))

    def _refresh_status(self) -> None:
        self._status_worker = _StatusWorker(self._jarvis)
        self._status_worker.status_ready.connect(self.status_box.setPlainText)
        self._status_worker.start()

    def _on_provider_changed(self, name: str) -> None:
        if name:
            self._jarvis.ai_router.set_active_provider(name)

    def _on_voice_name_changed(self, voice_name: str) -> None:
        if voice_name:
            self._selected_voice = voice_name

    def _on_mic_clicked(self) -> None:
        if not self._recorder.is_recording:
            if not self._jarvis.stt_provider.is_configured():
                self.mic_button.setChecked(False)
                self.chat_history.append("[Voice Error] Gemini API key is missing for microphone transcription.\n")
                return
            self._stop_voice()  # Barge-in: stop speaking when user starts talking
            try:
                self._recorder.start()
            except Exception as exc:  # noqa: BLE001
                self.mic_button.setChecked(False)
                self.chat_history.append(f"[Mic Error] {exc}\n")
                return
            self.mic_button.setChecked(True)
            self._set_orb_state(OrbState.LISTENING)
            self._apply_language_direction(self._current_language)
            return

        wav_bytes = self._recorder.stop()
        self.mic_button.setChecked(False)
        self.mic_button.setEnabled(False)
        self.send_button.setEnabled(False)
        self._apply_language_direction(self._current_language)

        if not wav_bytes:
            self.mic_button.setEnabled(True)
            self.send_button.setEnabled(True)
            self._set_orb_state(OrbState.IDLE)
            return

        self._set_orb_state(OrbState.THINKING)
        self._stt_worker = _STTWorker(self._jarvis, wav_bytes, self._current_language)
        self._stt_worker.finished_text.connect(self._on_stt_ok)
        self._stt_worker.failed_stt.connect(self._on_stt_err)
        self._stt_worker.start()

    def _on_stt_ok(self, text: str) -> None:
        self.mic_button.setEnabled(True)
        cleaned = text.strip()
        if not cleaned:
            self.send_button.setEnabled(True)
            self._set_orb_state(OrbState.IDLE)
            return
        self._submit_prompt(cleaned)

    def _on_stt_err(self, error_msg: str) -> None:
        self.mic_button.setEnabled(True)
        self.send_button.setEnabled(True)
        self.chat_history.append(f"[STT Error] {error_msg}\n")
        self._set_orb_state(OrbState.ERROR)
        QTimer.singleShot(2500, lambda: self._set_orb_state(OrbState.IDLE))

    def _submit_prompt(self, text: str) -> None:
        self.chat_history.append(f"You: {text}")
        self.send_button.setEnabled(False)
        self._set_orb_state(OrbState.THINKING)
        self._worker = _ChatWorker(self._jarvis, text)
        self._worker.finished_reply.connect(self._on_reply_ok)
        self._worker.failed_reply.connect(self._on_reply_err)
        self._worker.start()

    def _on_inspect_screen_clicked(self) -> None:
        prompt = self.prompt_input.text().strip() or (
            "الان روی صفحه نمایش من چه چیزی هست و اگر اروری می‌بینی کوتاه بگو."
            if self._current_language == "fa"
            else "What is on my screen right now? Summarize briefly and note any errors."
        )
        self.prompt_input.clear()
        self._submit_prompt(prompt)

    def _on_send_clicked(self) -> None:
        text = self.prompt_input.text().strip()
        if not text:
            return
        self.prompt_input.clear()
        self._submit_prompt(text)

    def _on_voice_toggled(self, checked: bool) -> None:
        self._voice_enabled = checked
        if not checked:
            self._stop_voice()
        self._apply_language_direction(self._current_language)

    def _stop_voice(self) -> None:
        if self._voice_worker is not None and self._voice_worker.isRunning():
            self._voice_worker.cancel()
        else:
            stop_audio_playback()
        self.stop_voice_button.setVisible(False)
        self._set_orb_state(OrbState.IDLE)

    def _speak_reply(self, text: str) -> None:
        self._stop_voice()
        self._voice_worker = _VoiceWorker(self._jarvis, text, voice_name=self._selected_voice)
        self._voice_worker.playback_started.connect(self._on_voice_started)
        self._voice_worker.playback_finished.connect(self._on_voice_finished)
        self._voice_worker.playback_failed.connect(self._on_voice_failed)
        self._voice_worker.start()

    def _on_voice_started(self) -> None:
        self.stop_voice_button.setVisible(True)
        self._set_orb_state(OrbState.SPEAKING)

    def _on_voice_finished(self) -> None:
        self.stop_voice_button.setVisible(False)
        self._set_orb_state(OrbState.IDLE)

    def _on_voice_failed(self, error_msg: str) -> None:
        self.stop_voice_button.setVisible(False)
        self.chat_history.append(f"[Voice Error] {error_msg}\n")
        self._set_orb_state(OrbState.IDLE)

    def _on_reply_ok(self, provider: str, content: str) -> None:
        self.chat_history.append(f"JARVIS ({provider}): {content}\n")
        self.send_button.setEnabled(True)
        if self._voice_enabled and self._jarvis.tts_provider.is_configured():
            self._speak_reply(content)
        else:
            self._set_orb_state(OrbState.SPEAKING)
            QTimer.singleShot(1800, lambda: self._set_orb_state(OrbState.IDLE))

    def _on_reply_err(self, error_msg: str) -> None:
        self.chat_history.append(f"[Error] {error_msg}\n")
        self.send_button.setEnabled(True)
        self._set_orb_state(OrbState.ERROR)
        QTimer.singleShot(2500, lambda: self._set_orb_state(OrbState.IDLE))
