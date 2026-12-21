from __future__ import annotations

from typing import Callable

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QCursor, QFontMetrics, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QAbstractButton, QSizePolicy

from ..theme import (
    ACCENT,
    BG_SURFACE,
    ON_ACCENT,
    ON_PRIMARY_CONTAINER,
    PRIMARY_CONTAINER,
    R_LG,
    R_MD,
    TEXT,
)
from .focus import KeyboardFocus
from .nav_button import paint_focus_ring, paint_state_layer
from .text_metrics import draw_text, ui_font

TILE_HEIGHT = 120
TILE_PAD = 8
PREVIEW_HEIGHT = 74
LABEL_HEIGHT = 30
CHECK_SIZE = 20
DOT_SIZE = 44
DOT_RING = 3


def _paint_check(p: QPainter, center: QPointF, size: float, color: str):
    path = QPainterPath()
    path.moveTo(center.x() - size * 0.28, center.y() + size * 0.02)
    path.lineTo(center.x() - size * 0.06, center.y() + size * 0.24)
    path.lineTo(center.x() + size * 0.30, center.y() - size * 0.20)
    pen = QPen(QColor(color), max(2.0, size * 0.11))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(path)


class ChoiceTile(KeyboardFocus, QAbstractButton):
    def __init__(self, preview: Callable[[QPainter, QRectF], None], selected: bool, parent=None):
        super().__init__(parent)
        self._preview = preview
        self._selected = selected
        self._hover = False
        self.setFixedHeight(TILE_HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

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
        rect = QRectF(self.rect())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(PRIMARY_CONTAINER if self._selected else BG_SURFACE))
        p.drawRoundedRect(rect, R_LG, R_LG)
        paint_state_layer(p, rect, R_LG, self._hover, self.isDown())
        if self._keyboard_focus:
            paint_focus_ring(p, rect, R_LG)

        preview_rect = QRectF(TILE_PAD, TILE_PAD, rect.width() - 2 * TILE_PAD, PREVIEW_HEIGHT)
        clip = QPainterPath()
        clip.addRoundedRect(preview_rect, R_MD, R_MD)
        p.save()
        p.setClipPath(clip)
        self._preview(p, preview_rect)
        p.restore()

        if self._selected:
            badge = QRectF(preview_rect.right() - CHECK_SIZE - 6, preview_rect.top() + 6, CHECK_SIZE, CHECK_SIZE)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(ACCENT))
            p.drawEllipse(badge)
            _paint_check(p, badge.center(), CHECK_SIZE, ON_ACCENT)

        font = ui_font(13)
        label_rect = QRectF(TILE_PAD, preview_rect.bottom(), rect.width() - 2 * TILE_PAD, LABEL_HEIGHT)
        text = QFontMetrics(font).elidedText(self.text(), Qt.TextElideMode.ElideRight, int(label_rect.width()))
        p.setPen(QColor(ON_PRIMARY_CONTAINER if self._selected else TEXT))
        draw_text(p, label_rect, text, font, Qt.AlignmentFlag.AlignHCenter)


class ColorDot(KeyboardFocus, QAbstractButton):
    def __init__(self, color: str, selected: bool, parent=None):
        super().__init__(parent)
        self._color = color
        self._selected = selected
        self._hover = False
        self.setFixedSize(DOT_SIZE, DOT_SIZE)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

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
        rect = QRectF(self.rect())
        inset = DOT_RING + 2 if self._selected else (2 if self._hover else 4)
        dot = rect.adjusted(inset, inset, -inset, -inset)
        if self._selected:
            p.setPen(QPen(QColor(TEXT), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(rect.adjusted(1, 1, -1, -1))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(self._color))
        p.drawEllipse(dot)
        if self._keyboard_focus:
            p.setPen(QPen(QColor(ACCENT), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(rect.adjusted(-1, -1, 1, 1))
        if self._selected:
            _paint_check(p, rect.center(), DOT_SIZE * 0.5, ON_ACCENT)
