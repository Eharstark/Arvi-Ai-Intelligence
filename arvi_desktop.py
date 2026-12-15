"""
Arvi — minimal full-screen desktop interface.

The orb IS the interface. No sidebars, no panels, no buttons. This file
only does three things:

  1. Runs the existing voice_chat.py engine (main()) in a background
     QThread, completely unmodified in behaviour.
  2. Listens to the engine's real state via voice_chat.set_state_callback
     (idle / listening / thinking / speaking / sleeping) and forwards it
     to the OrbWidget through a thread-safe Qt signal.
  3. Shows a borderless, full-screen, near-black window containing only
     the orb.

Run with the project's existing virtual environment:
    ~/Ezhar/voice-mentor/venv/bin/python arvi_desktop.py
"""

import sys

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout

from orb_widget import OrbWidget

import voice_chat as engine


class EngineThread(QThread):
    """Runs voice_chat.main() unmodified in a background thread and
    relays its real state changes to the GUI thread."""

    state_changed = Signal(str)
    engine_crashed = Signal(str)

    def run(self):
        engine.set_state_callback(self._on_state)
        try:
            engine.main()
        except Exception as error:
            self.engine_crashed.emit(repr(error))

    def _on_state(self, state_name):
        # Called from the engine thread (this thread). Signal/slot crosses
        # safely into the GUI thread via Qt's automatic queued connection.
        self.state_changed.emit(state_name)

    def request_stop(self):
        engine.request_shutdown()


class ArviWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Arvi")
        self.setStyleSheet("background-color: #08040f;")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground, False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.orb = OrbWidget(self)
        layout.addWidget(self.orb)

        self.showFullScreen()

        self._engine_thread = EngineThread(self)
        self._engine_thread.state_changed.connect(self.orb.set_state)
        self._engine_thread.engine_crashed.connect(self._on_engine_crashed)
        self._engine_thread.start()

        self._shutting_down = False

    def _on_engine_crashed(self, message):
        print("Arvi engine crashed:", message)
        self.close()

    def keyPressEvent(self, event: QKeyEvent):
        # Optional keyboard shortcuts — no visible controls.
        if event.key() == Qt.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        if not self._shutting_down:
            self._shutting_down = True
            self._engine_thread.request_stop()
            # Give the engine loop a moment to unwind cleanly (it tears
            # down the TTS worker and screen monitor in its own finally
            # block). If it doesn't finish in time, exit anyway rather
            # than hang the window.
            if not self._engine_thread.wait(4000):
                print("Arvi engine did not stop in time; exiting anyway.")
        event.accept()


def main():
    app = QApplication(sys.argv)
    window = ArviWindow()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
