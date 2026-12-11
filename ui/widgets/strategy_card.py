from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout

from ..theme import (
    BG_ELEVATED,
    BG_SURFACE,
    ERROR,
    ON_SECONDARY_CONTAINER,
    R_LG,
    SECONDARY_CONTAINER,
    SUCCESS,
    TEXT,
    WARNING,
)

_MODE_COLORS = {
    "fake": "#7C3AED",
    "multisplit": "#0E7490",
    "fakedsplit": "#DB2777",
    "multidisorder": "#C2410C",
    "split2": "#0369A1",
    "disorder2": "#B45309",
    "syndata": "#047857",
}
_DEFAULT_MODE_COLOR = "#475569"


def _chip(text: str, color: str) -> QLabel:
    lbl = QLabel(text)
    lbl.setStyleSheet(
        f"background: {color}; color: #FFFFFF; border: none; border-radius: 6px;"
        " font-size: 10px; font-weight: 600; padding: 2px 8px;"
    )
    return lbl


class StrategyCard(QFrame):
    selected = pyqtSignal(str)

    def __init__(self, name: str, modes: list[str], parent=None):
        super().__init__(parent)
        self.name = name
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFixedHeight(64)

        row = QHBoxLayout(self)
        row.setContentsMargins(14, 8, 14, 8)
        row.setSpacing(10)

        text = QVBoxLayout()
        text.setSpacing(4)
        self._title = QLabel(name)
        text.addWidget(self._title)
        chips = QHBoxLayout()
        chips.setSpacing(4)
        for mode in modes:
            chips.addWidget(_chip(mode, _MODE_COLORS.get(mode, _DEFAULT_MODE_COLOR)))
        chips.addStretch()
        text.addLayout(chips)
        row.addLayout(text, 1)

        self._score = QLabel()
        row.addWidget(self._score)
        self.set_active(False)
        self.set_score(None, False)

    def set_active(self, active: bool) -> None:
        background = SECONDARY_CONTAINER if active else BG_SURFACE
        hover = SECONDARY_CONTAINER if active else BG_ELEVATED
        self.setStyleSheet(
            f"StrategyCard {{ background: {background}; border: none; border-radius: {R_LG}px; }}"
            f"StrategyCard:hover {{ background: {hover}; }}"
        )
        color = ON_SECONDARY_CONTAINER if active else TEXT
        self._title.setStyleSheet(
            f"color: {color}; font-size: 14px; font-weight: 600; border: none; background: transparent;"
        )

    def set_score(self, score: tuple[int, int] | None, best: bool) -> None:
        if score is None:
            self._score.setText("")
            return
        ok, total = score
        ratio = ok / total if total else 0
        color = SUCCESS if ratio >= 0.8 else WARNING if ratio >= 0.5 else ERROR
        star = "★ " if best else ""
        self._score.setText(f"{star}{ok}/{total}")
        self._score.setStyleSheet(
            f"color: {color}; font-size: 12px; font-weight: 600; border: none; background: transparent;"
        )

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.selected.emit(self.name)
        super().mousePressEvent(event)
