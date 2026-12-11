from __future__ import annotations

import os
from typing import Optional

from PyQt6.QtCore import QPointF
from PyQt6.QtGui import QPainter, QPixmap
from PyQt6.QtWidgets import QLabel

from ..theme import BORDER, ON_SECONDARY_CONTAINER, SECONDARY_CONTAINER, TEXT_MID
from .flags import FlagCache, flag_chip_pixmap
from .pixmaps import render_svg_icon
from .special_flags import SPECIAL_FLAG_ICONS

PLACEHOLDER_ICON = "tab_servers.svg"


class FlagBadge(QLabel):
    def __init__(self, icons_dir: str, width: int = 60, height: int = 42, parent=None):
        super().__init__(parent)
        self._icons_dir = icons_dir
        self._w = width
        self._h = height
        self._code: Optional[str] = None
        self.setFixedSize(width, height)
        self.setStyleSheet("background: transparent; border: none;")
        self.set_code(None)

    def set_code(self, code: Optional[str]):
        self._code = code
        self.refresh()

    def refresh(self):
        dpr = self.devicePixelRatioF()
        if self._code is None:
            self.setPixmap(self._icon_chip(PLACEHOLDER_ICON, ON_SECONDARY_CONTAINER, dpr))
            return
        special = SPECIAL_FLAG_ICONS.get(self._code)
        if special:
            self.setPixmap(self._icon_chip(special[0], special[1], dpr))
            return
        source = FlagCache.instance().get(self._code)
        if source is not None:
            self.setPixmap(flag_chip_pixmap(self._w, self._h, dpr, BORDER, source=source))
            return
        self.setPixmap(flag_chip_pixmap(
            self._w, self._h, dpr, BORDER,
            fill_color=SECONDARY_CONTAINER, text=self._code.upper(), text_color=TEXT_MID,
        ))

    def _icon_chip(self, icon_name: str, color: str, dpr: float) -> QPixmap:
        chip = flag_chip_pixmap(self._w, self._h, dpr, BORDER, fill_color=SECONDARY_CONTAINER)
        size = int(min(self._w, self._h) * 0.58)
        icon = render_svg_icon(os.path.join(self._icons_dir, icon_name), size, color, device_pixel_ratio=dpr)
        p = QPainter(chip)
        p.drawPixmap(QPointF((self._w - size) / 2, (self._h - size) / 2), icon)
        p.end()
        return chip
