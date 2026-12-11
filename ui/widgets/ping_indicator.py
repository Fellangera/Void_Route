from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QWidget

from ..i18n import tr
from ..theme import BORDER_LIT, ERROR, SUCCESS, TEXT_SEC, WARNING
from .text_metrics import draw_text, ui_font

RING_SIZE = 18
RING_WIDTH = 3
RING_TEXT_GAP = 8
GOOD_MS = 80
OK_MS = 250
FULL_RING_MS = 200
MIN_FILL = 0.1


class PingIndicator(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(84, 32)
        self._text = "···"
        self._color = TEXT_SEC
        self._fill = 0.0

    def set_ping(self, ms: Optional[int]):
        if ms is None or ms < 0:
            self._text, self._color, self._fill = "—", TEXT_SEC, 0.0
        else:
            self._text = f"{ms} {tr('servers.ping_unit')}"
            self._color = SUCCESS if ms < GOOD_MS else WARNING if ms < OK_MS else ERROR
            self._fill = min(1.0, max(MIN_FILL, ms / FULL_RING_MS))
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        half = RING_WIDTH / 2
        top = (self.height() - RING_SIZE) / 2
        ring = QRectF(half, top + half, RING_SIZE - RING_WIDTH, RING_SIZE - RING_WIDTH)

        track = QPen(QColor(BORDER_LIT), RING_WIDTH)
        p.setPen(track)
        p.drawEllipse(ring)

        if self._fill > 0:
            arc = QPen(QColor(self._color), RING_WIDTH)
            arc.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(arc)
            p.drawArc(ring, 90 * 16, -round(self._fill * 360 * 16))

        p.setPen(QColor(self._color))
        text_left = RING_SIZE + RING_TEXT_GAP
        draw_text(p, QRectF(text_left, 0, self.width() - text_left, self.height()), self._text, ui_font(12))
