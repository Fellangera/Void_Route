from __future__ import annotations

from PyQt6.QtCore import QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QCursor, QFontMetricsF, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QButtonGroup, QHBoxLayout, QPushButton, QSizePolicy, QWidget

from ..i18n import mark_text
from ..theme import BORDER_LIT, ON_SECONDARY_CONTAINER, SECONDARY_CONTAINER, TEXT
from .text_metrics import draw_text, ui_font

SEGMENT_PAD = 16
HOVER_ALPHA = 22


class _Segment(QPushButton):
    def __init__(self, font_px: int, parent=None):
        super().__init__(parent)
        self._font_px = font_px
        self._hovered = False
        self.setCheckable(True)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

    @property
    def hovered(self) -> bool:
        return self._hovered

    def sizeHint(self) -> QSize:
        width = QFontMetricsF(ui_font(self._font_px)).horizontalAdvance(self.text())
        return QSize(round(width) + 2 * SEGMENT_PAD, 0)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def enterEvent(self, e):
        self._hovered = True
        self.parentWidget().update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hovered = False
        self.parentWidget().update()
        super().leaveEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QColor(ON_SECONDARY_CONTAINER if self.isChecked() else TEXT))
        draw_text(p, QRectF(self.rect()), self.text(), ui_font(self._font_px), Qt.AlignmentFlag.AlignHCenter)


class SegmentedControl(QWidget):
    changed = pyqtSignal(str)

    def __init__(self, options: list[tuple[str, str]], value: str, height: int = 40,
                 font_px: int = 13, stretch: bool = False, parent=None):
        super().__init__(parent)
        self.setFixedHeight(height)
        self._value = value
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._group.buttonToggled.connect(lambda *_: self.update())
        self._segments: dict[str, _Segment] = {}
        for option, key in options:
            segment = _Segment(font_px)
            mark_text(segment, key)
            segment.clicked.connect(lambda _=False, v=option: self._on_clicked(v))
            self._group.addButton(segment)
            lay.addWidget(segment, 1 if stretch else 0)
            self._segments[option] = segment
        self.set_value(value)

    def value(self) -> str:
        return self._value

    def set_value(self, value: str) -> None:
        self._segments[value].setChecked(True)
        self._value = value

    def _on_clicked(self, value: str) -> None:
        if value == self._value:
            return
        self._value = value
        self.changed.emit(value)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        width, height = self.width(), self.height()
        radius = (height - 1) / 2
        track = QPainterPath()
        track.addRoundedRect(QRectF(0.5, 0.5, width - 1, height - 1), radius, radius)

        hover = QColor(TEXT)
        hover.setAlpha(HOVER_ALPHA)
        segments = list(self._segments.values())
        for segment in segments:
            if segment.isChecked():
                fill = QColor(SECONDARY_CONTAINER)
            elif segment.hovered:
                fill = hover
            else:
                continue
            p.save()
            p.setClipRect(segment.geometry())
            p.fillPath(track, fill)
            p.restore()

        divider = QColor(BORDER_LIT)
        for left, right in zip(segments, segments[1:]):
            if left.isChecked() or right.isChecked():
                continue
            p.fillRect(QRectF(right.x() - 0.5, 0.5, 1, height - 1), divider)

        p.setPen(QPen(QColor(BORDER_LIT), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(track)
