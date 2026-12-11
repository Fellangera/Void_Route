from __future__ import annotations

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QCursor, QFontMetrics, QPainter, QPen
from PyQt6.QtWidgets import QAbstractButton

from ..theme import (
    ACCENT,
    BG_SURFACE,
    ON_PRIMARY_CONTAINER,
    PRIMARY_CONTAINER,
    TEXT,
    TEXT_MID,
)
from .focus import KeyboardFocus
from .pixmaps import render_svg_icon
from .text_metrics import draw_text, ui_font

NAV_HEIGHT = 56
TILE_RADIUS = 18
ICON_SIZE = 24
PAD_LEFT = 18
ICON_GAP = 12
BADGE_HEIGHT = 24
BADGE_PAD = 8
BADGE_RIGHT = 12
LABEL_BADGE_GAP = 8


def _paint_state_layer(p: QPainter, rect: QRectF, radius: float, hover: bool, pressed: bool):
    if not (hover or pressed):
        return
    layer = QColor(TEXT)
    layer.setAlpha(34 if pressed else 18)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(layer)
    p.drawRoundedRect(rect, radius, radius)


def _paint_focus_ring(p: QPainter, rect: QRectF, radius: float):
    p.setPen(QPen(QColor(ACCENT), 2))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(rect.adjusted(1, 1, -1, -1), radius, radius)


class NavButton(KeyboardFocus, QAbstractButton):
    def __init__(self, icon_path: str, badge: str = "", tile: bool = False, parent=None):
        super().__init__(parent)
        self._icon_path = icon_path
        self._badge = badge
        self._tile = tile
        self._hover = False
        self.setCheckable(True)
        self.setAutoExclusive(False)
        self.setFixedHeight(NAV_HEIGHT)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    def _radius(self) -> float:
        return TILE_RADIUS if self._tile else NAV_HEIGHT / 2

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
        radius = self._radius()
        checked = self.isChecked()

        if checked:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(PRIMARY_CONTAINER))
            p.drawRoundedRect(rect, radius, radius)
        elif self._tile:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(BG_SURFACE))
            p.drawRoundedRect(rect, radius, radius)
        _paint_state_layer(p, rect, radius, self._hover, self.isDown())
        if self._keyboard_focus:
            _paint_focus_ring(p, rect, radius)

        foreground = ON_PRIMARY_CONTAINER if checked else TEXT_MID
        icon = render_svg_icon(self._icon_path, ICON_SIZE, foreground, device_pixel_ratio=self.devicePixelRatioF())
        p.drawPixmap(PAD_LEFT, (self.height() - ICON_SIZE) // 2, icon)

        font = ui_font(14)
        metrics = QFontMetrics(font)
        text_x = PAD_LEFT + ICON_SIZE + ICON_GAP
        text_right = self.width() - BADGE_RIGHT

        if self._badge:
            badge_font = ui_font(12)
            badge_metrics = QFontMetrics(badge_font)
            badge_w = badge_metrics.horizontalAdvance(self._badge) + 2 * BADGE_PAD
            badge_rect = QRectF(
                self.width() - BADGE_RIGHT - badge_w,
                (self.height() - BADGE_HEIGHT) / 2,
                badge_w,
                BADGE_HEIGHT,
            )
            tint = QColor(ACCENT)
            tint.setAlpha(46)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(tint)
            p.drawRoundedRect(badge_rect, BADGE_HEIGHT / 2, BADGE_HEIGHT / 2)
            p.setPen(QColor(ON_PRIMARY_CONTAINER if checked else TEXT_MID))
            draw_text(p, badge_rect, self._badge, badge_font, Qt.AlignmentFlag.AlignHCenter)
            text_right = badge_rect.left() - LABEL_BADGE_GAP

        label = metrics.elidedText(self.text(), Qt.TextElideMode.ElideRight, int(text_right - text_x))
        p.setPen(QColor(ON_PRIMARY_CONTAINER if checked else TEXT))
        draw_text(p, QRectF(text_x, 0, text_right - text_x, self.height()), label, font)


class SquareIconButton(KeyboardFocus, QAbstractButton):
    SIZE = NAV_HEIGHT

    def __init__(self, icon_path: str, parent=None):
        super().__init__(parent)
        self._icon_path = icon_path
        self._hover = False
        self.setFixedSize(self.SIZE, self.SIZE)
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
        p.setBrush(QColor(BG_SURFACE))
        p.drawRoundedRect(rect, TILE_RADIUS, TILE_RADIUS)
        _paint_state_layer(p, rect, TILE_RADIUS, self._hover, self.isDown())
        if self._keyboard_focus:
            _paint_focus_ring(p, rect, TILE_RADIUS)
        icon = render_svg_icon(self._icon_path, ICON_SIZE, TEXT_MID, device_pixel_ratio=self.devicePixelRatioF())
        p.drawPixmap((self.width() - ICON_SIZE) // 2, (self.height() - ICON_SIZE) // 2, icon)
