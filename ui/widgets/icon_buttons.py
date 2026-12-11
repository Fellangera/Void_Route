from __future__ import annotations

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QCursor, QPainter, QPen
from PyQt6.QtWidgets import QAbstractButton

from ..theme import ACCENT, TEXT, TEXT_MID
from .focus import KeyboardFocus
from .pixmaps import render_svg_icon

DISABLED_OPACITY = 0.4


class RoundIconButton(KeyboardFocus, QAbstractButton):
    def __init__(self, svg_path: str, size: int = 40, icon_size: int = 20, highlighted: bool = False, parent=None):
        super().__init__(parent)
        self._svg_path = svg_path
        self._icon_size = icon_size
        self._highlighted = highlighted
        self._hover = False
        self.setFixedSize(size, size)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    def set_svg(self, svg_path: str):
        self._svg_path = svg_path
        self.update()

    def set_highlighted(self, highlighted: bool):
        self._highlighted = highlighted
        self.update()

    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(DISABLED_OPACITY)
        rect = QRectF(self.rect())
        if self._hover or self.isDown():
            layer = QColor(TEXT)
            layer.setAlpha(34 if self.isDown() else 20)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(layer)
            p.drawEllipse(rect)
        if self._keyboard_focus:
            p.setPen(QPen(QColor(ACCENT), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(rect.adjusted(1, 1, -1, -1))
        color = ACCENT if self._highlighted else (TEXT if self._hover else TEXT_MID)
        icon = render_svg_icon(self._svg_path, self._icon_size, color, device_pixel_ratio=self.devicePixelRatioF())
        p.drawPixmap(
            int((self.width() - self._icon_size) / 2),
            int((self.height() - self._icon_size) / 2),
            icon,
        )
