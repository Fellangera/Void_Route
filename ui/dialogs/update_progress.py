from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel, QProgressBar

from ..i18n import tr
from ..theme import ACCENT, BG_ELEVATED, TEXT_MID
from .base import ThemedDialog


class UpdateProgressDialog(ThemedDialog):
    def __init__(self, parent, version: str):
        super().__init__(parent, title=tr("update.download.title"), width=420)
        self._version = version
        self._label = QLabel()
        self._label.setStyleSheet(f"color: {TEXT_MID}; font-size: 13px;")
        self.body.addWidget(self._label)
        self._bar = QProgressBar()
        self._bar.setRange(0, 100)
        self._bar.setTextVisible(False)
        self._bar.setFixedHeight(8)
        self._bar.setStyleSheet(f"""
            QProgressBar {{ background: {BG_ELEVATED}; border: none; border-radius: 4px; }}
            QProgressBar::chunk {{ background: {ACCENT}; border-radius: 4px; }}
        """)
        self.body.addWidget(self._bar)
        self.set_progress(0, 1)

    def set_progress(self, received: int, total: int) -> None:
        percent = min(100, received * 100 // total)
        self._bar.setValue(percent)
        self._label.setText(tr("update.download.progress").format(version=self._version, percent=percent))

    def reject(self) -> None:
        return

    def keyPressEvent(self, event) -> None:
        if event.key() != Qt.Key.Key_Escape:
            super().keyPressEvent(event)
