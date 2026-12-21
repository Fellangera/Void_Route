from __future__ import annotations

import os
from typing import Optional

from PyQt6.QtCore import QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QCursor, QPainter, QPen
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from common.paths import get_base_dir
from core.servers.countries import clean_remark, extract_country_code

from ..i18n import tr
from ..theme import ACCENT, ON_PRIMARY_CONTAINER, PRIMARY_CONTAINER, TEXT
from .badges import build_protocol_badges_row
from .flag_badge import FlagBadge
from .focus import KeyboardFocus
from .icon_buttons import RoundIconButton
from .ping_indicator import PingIndicator

CARD_HEIGHT = 68
CARD_RADIUS = 16
FLAG_W = 44
FLAG_H = 30


class ServerCard(KeyboardFocus, QWidget):
    selected = pyqtSignal(int)
    favorite_toggled = pyqtSignal(int)

    def __init__(self, idx, server, is_active=False, parent=None, is_favorite=False):
        super().__init__(parent)
        self.idx = idx
        self._active = is_active
        self._favorite = is_favorite
        self._hover = False
        self._pressed = False
        self.setFixedHeight(CARD_HEIGHT)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self._build(server)
        self._apply_name_color()

    def _build(self, server):
        icons_dir = os.path.join(get_base_dir(), "icons")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 0, 8, 0)
        lay.setSpacing(14)

        remark = server.get("remark", "")
        self._flag_code = server.get("country_code") or extract_country_code(remark)
        self.flag = FlagBadge(icons_dir, FLAG_W, FLAG_H)
        self.flag.set_code(self._flag_code)
        lay.addWidget(self.flag, 0, Qt.AlignmentFlag.AlignVCenter)

        info = QVBoxLayout()
        info.setSpacing(5)
        info.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self.lbl_name = QLabel(clean_remark(remark or tr("servers.unknown_name"), code=self._flag_code))
        info.addWidget(self.lbl_name)
        self.badges_row = build_protocol_badges_row(server, self.devicePixelRatioF())
        info.addWidget(self.badges_row)
        lay.addLayout(info, 1)

        star = "star_filled.svg" if self._favorite else "star_outline.svg"
        self.btn_fav = RoundIconButton(os.path.join(icons_dir, star), highlighted=self._favorite)
        self.btn_fav.clicked.connect(lambda: self.favorite_toggled.emit(self.idx))
        lay.addWidget(self.btn_fav, 0, Qt.AlignmentFlag.AlignVCenter)

        self.ping = PingIndicator()
        lay.addWidget(self.ping, 0, Qt.AlignmentFlag.AlignVCenter)

    def _apply_name_color(self):
        color = ON_PRIMARY_CONTAINER if self._active else TEXT
        self.lbl_name.setStyleSheet(f"color: {color}; font-size: 15px; font-weight: 600; border: none; background: transparent;")

    def matches(self, query: str) -> bool:
        return query in self.lbl_name.text().casefold()

    def refresh_flag(self):
        self.flag.refresh()

    def set_active(self, active: bool):
        self._active = active
        self._apply_name_color()
        self.update()

    def set_ping(self, ms: Optional[int]):
        self.ping.set_ping(ms)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect())
        p.setPen(Qt.PenStyle.NoPen)
        if self._active:
            p.setBrush(QColor(PRIMARY_CONTAINER))
            p.drawRoundedRect(rect, CARD_RADIUS, CARD_RADIUS)
        if self._hover or self._pressed:
            layer = QColor(TEXT)
            layer.setAlpha(30 if self._pressed else 16)
            p.setBrush(layer)
            p.drawRoundedRect(rect, CARD_RADIUS, CARD_RADIUS)
        if self._keyboard_focus:
            p.setPen(QPen(QColor(ACCENT), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(rect.adjusted(1, 1, -1, -1), CARD_RADIUS, CARD_RADIUS)

    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self._pressed = False
        self.update()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._pressed = True
            self.update()

    def mouseReleaseEvent(self, e):
        was_pressed = self._pressed
        self._pressed = False
        self.update()
        if e.button() == Qt.MouseButton.LeftButton and was_pressed and self.rect().contains(e.position().toPoint()):
            self.selected.emit(self.idx)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.selected.emit(self.idx)
            return
        super().keyPressEvent(e)
