"""Dedicated voice and chart-enabled offline agricultural assistant."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QCheckBox,
    QScrollArea,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

try:
    from PySide6.QtTextToSpeech import QTextToSpeech
except Exception:
    QTextToSpeech = None

try:
    import speech_recognition as sr
except Exception:
    sr = None

from services.ai_assistant import FarmingAssistant
from ui.widgets import CardFrame, MplCanvas


class _AssistantRequestThread(QThread):
    completed = Signal(bool, str)

    def __init__(self, assistant: FarmingAssistant, question: str, context: str, parent=None) -> None:
        super().__init__(parent)
        self.assistant = assistant
        self.question = question
        self.context = context

    def run(self) -> None:
        self.completed.emit(*self.assistant.external_answer(self.question, self.context))


class AiAssistantPage(QWidget):
    def __init__(self, ctx, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.assistant = FarmingAssistant(ctx)
        self.speech = QTextToSpeech(self) if QTextToSpeech is not None else None
        self._assistant_thread: Optional[_AssistantRequestThread] = None
        self._build_ui()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 16, 18, 18)
        heading = QLabel("🤖 AI Farming Assistant")
        heading.setObjectName("SectionTitle")
        outer.addWidget(heading)

        row = QHBoxLayout()

        chat_card = CardFrame("AgriCard")
        chat_layout = QVBoxLayout(chat_card)
        chat_layout.setContentsMargins(14, 12, 14, 12)
        chat_title = QLabel("Ask from saved farm records")
        chat_title.setObjectName("CardTitle")
        self.chat = QTextEdit()
        self.chat.setReadOnly(True)
        self.chat.setPlainText(
            "Assistant: Hello. Ask about dashboard status, soil, weather, crop, fertilizer or disease data."
        )
        self.input = QLineEdit()
        self.input.setPlaceholderText("Example: Show my latest soil and weather status")
        self.input.returnPressed.connect(self._send)

        controls = QHBoxLayout()
        self.send_btn = QPushButton("Send")
        self.send_btn.setObjectName("PrimaryBtn")
        self.send_btn.clicked.connect(self._send)
        self.voice_btn = QPushButton("🔊 Speak latest answer")
        self.voice_btn.setObjectName("SecondaryBtn")
        self.voice_btn.clicked.connect(self._speak)
        self.listen_btn = QPushButton("🎤 Voice input")
        self.listen_btn.setObjectName("SecondaryBtn")
        self.listen_btn.clicked.connect(self._listen)
        controls.addWidget(self.send_btn)
        controls.addWidget(self.voice_btn)
        controls.addWidget(self.listen_btn)
        controls.addStretch()

        chat_layout.addWidget(chat_title)
        self.external_toggle = QCheckBox("Use AI with saved record context")
        available, status = self.assistant.external_status()
        local_ollama_ready = status.startswith("Ollama local API ready")
        if local_ollama_ready:
            self.external_toggle.setText("Use local Ollama AI with saved record context")
            self.external_toggle.setChecked(True)
        self.external_status_label = QLabel(status)
        self.external_status_label.setStyleSheet("color: #64748B; font-size: 11px;")
        self.external_toggle.setEnabled(available)
        chat_layout.addWidget(self.external_status_label)
        chat_layout.addWidget(self.external_toggle)
        chat_layout.addWidget(self.chat, 1)
        chat_layout.addWidget(self.input)
        chat_layout.addLayout(controls)
        row.addWidget(chat_card, 2)

        chart_card = CardFrame("AgriCard")
        chart_layout = QVBoxLayout(chart_card)
        chart_layout.setContentsMargins(12, 10, 12, 10)
        chart_title = QLabel("📊 Weather Record Chart")
        chart_title.setObjectName("CardTitle")
        self.chart = MplCanvas(width=5.2, height=3.2, dpi=100)
        chart_layout.addWidget(chart_title)
        chart_layout.addWidget(self.chart)
        row.addWidget(chart_card, 1)

        outer.addLayout(row, 1)
        self._plot()

    def _send(self) -> None:
        question = self.input.text().strip()
        if not question or self._assistant_thread is not None:
            return
        answer = self.assistant.answer(question)
        self.chat.append(f"\nYou: {question}")
        if self.external_toggle.isChecked():
            self.chat.append("Assistant: Thinking...")
            self.input.clear()
            self.input.setEnabled(False)
            self.send_btn.setEnabled(False)
            self._plot()
            self._assistant_thread = _AssistantRequestThread(self.assistant, question, answer, self)
            self._assistant_thread.completed.connect(self._on_ai_answer)
            self._assistant_thread.finished.connect(self._on_ai_thread_finished)
            self._assistant_thread.start()
            return
        self.chat.append(f"Assistant: {answer}")
        self.input.clear()
        self._plot()

    def _on_ai_answer(self, succeeded: bool, answer: str) -> None:
        if succeeded:
            self.chat.append(f"Assistant: {answer}")
        else:
            self.chat.append(f"Assistant: AI response failed: {answer}")

    def _on_ai_thread_finished(self) -> None:
        thread = self._assistant_thread
        self._assistant_thread = None
        if thread is not None:
            thread.deleteLater()
        self.input.setEnabled(True)
        self.send_btn.setEnabled(True)

    def _speak(self) -> None:
        if self.speech is None:
            self.chat.append("\nAssistant: Text-to-speech is not available in this runtime.")
            return
        if self.chat.toPlainText():
            lines = self.chat.toPlainText().splitlines()
            latest = next((line for line in reversed(lines) if line.startswith("Assistant:")), "")
            if latest:
                self.speech.say(latest.replace("Assistant:", "").strip())

    def _listen(self) -> None:
        if sr is None:
            self.chat.append(
                "\nAssistant: Voice input is unavailable. Install SpeechRecognition "
                "and a working microphone/PyAudio package."
            )
            return
        try:
            recognizer = sr.Recognizer()
            with sr.Microphone() as microphone:
                self.chat.append("\nAssistant: Listening...")
                audio = recognizer.listen(microphone, timeout=5, phrase_time_limit=12)
            text = recognizer.recognize_google(audio)
            self.input.setText(text)
            self._send()
        except Exception as exc:
            self.chat.append(f"\nAssistant: Voice input could not be completed: {exc}")

    def _plot(self) -> None:
        history = self.ctx.db.get_weather_history(12)
        ax = self.chart.ax
        ax.clear()
        if history:
            history = list(reversed(history))
            labels = [str(row.get("recorded_at", ""))[5:16] for row in history]
            temperatures = [row["temperature_c"] for row in history]
            humidity = [row["humidity_pct"] for row in history]
            ax.plot(labels, temperatures, marker="o", color="#EF6C00", label="Temperature C")
            ax.plot(labels, humidity, marker="s", color="#0288D1", label="Humidity %")
            ax.set_title("Saved weather observations", fontsize=10, fontweight="bold")
            ax.tick_params(axis="x", labelrotation=35, labelsize=7)
            ax.legend(fontsize=8)
        else:
            ax.text(
                0.5,
                0.5,
                "No saved weather records",
                ha="center",
                va="center",
                transform=ax.transAxes,
            )
            ax.set_title("Weather chart", fontsize=10)
        ax.grid(axis="y", linestyle="--", alpha=0.3)
        self.chart.fig.tight_layout()
        self.chart.draw()

    def refresh(self) -> None:
        self._plot()
