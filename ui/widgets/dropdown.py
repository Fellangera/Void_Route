from __future__ import annotations

import os
from typing import Callable, Optional

from PyQt6.QtCore import QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QCursor, QFontMetricsF, QPainter, QPen
from PyQt6.QtWidgets import QPushButton

from ..i18n import mark_tooltip
from ..theme import BORDER_LIT, ON_SECONDARY_CONTAINER, SECONDARY_CONTAINER, TEXT, TEXT_SEC
from .menu_popup import PopupMenu
from .pixmaps import render_svg_icon
from .text_metrics import draw_text, ui_font

Option = tuple[str, Callable[[], str], Optional[str]]

HEIGHT = 36
ICON_SIZE = 18
PAD = 14
GAP = 8
FONT_PX = 13


class DropdownButton(QPushButton):
    changed = pyqtSignal(str)

    def __init__(self, base_dir: str, options: list[Option], current: str, show_label: bool,
                 tooltip_key: str, parent=None):
        super().__init__(parent)
        self._icons_dir = os.path.join(base_dir, "icons")
        self._options = options
        self._current = current
        self._show_label = show_label
        self._open = False
        self._hovered = False

        self.setFixedHeight(HEIGHT)
        self.setFixedWidth(PAD + self._content_width() + GAP + ICON_SIZE + PAD - (4 if not show_label else 0))
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        mark_tooltip(self, tooltip_key)
        self.clicked.connect(self._open_popup)

    def _content_width(self) -> int:
        if not self._show_label:
            return ICON_SIZE
        metrics = QFontMetricsF(ui_font(FONT_PX))
        return int(max(metrics.horizontalAdvance(label()) for _, label, _ in self._options)) + 1

    def _option(self, value: str) -> Option:
        return next(o for o in self._options if o[0] == value)

    def _open_popup(self):
        menu = PopupMenu(self._icons_dir, self.window())
        for value, label, icon in self._options:
            menu.add_item(icon, label(), lambda v=value: self._on_chosen(v), checked=value == self._current)
        menu.set_min_width(self.width())
        menu.dismissed.connect(self._on_dismissed)
        self._open = True
        self.update()
        menu.popup_below(self, align_right=self.mapToGlobal(self.rect().center()).x() > self.screen().geometry().center().x())

    def _on_dismissed(self):
        self._open = False
        self.update()

    def _on_chosen(self, value: str):
        if value == self._current:
            return
        self._current = value
        self.update()
        QTimer.singleShot(0, lambda: self.changed.emit(value))

    def enterEvent(self, e):
        self._hovered = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hovered = False
        self.update()
        super().leaveEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = HEIGHT / 2

        if self._open:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(SECONDARY_CONTAINER))
        else:
            p.setPen(QPen(QColor(BORDER_LIT), 1))
            tint = QColor(TEXT)
            tint.setAlpha(22 if self._hovered else 0)
            p.setBrush(tint)
        p.drawRoundedRect(rect, radius, radius)

        foreground = ON_SECONDARY_CONTAINER if self._open else TEXT
        _, label, icon_name = self._option(self._current)
        top = (self.height() - ICON_SIZE) // 2
        dpr = self.devicePixelRatioF()
        left = PAD if self._show_label else PAD - 2
        if self._show_label:
            p.setPen(QColor(foreground))
            draw_text(p, QRectF(left, 0, self._content_width(), self.height()), label(), ui_font(FONT_PX))
        else:
            icon = render_svg_icon(os.path.join(self._icons_dir, icon_name), ICON_SIZE, foreground, device_pixel_ratio=dpr)
            p.drawPixmap(left, top, icon)

        chevron = render_svg_icon(
            os.path.join(self._icons_dir, "chevron_down.svg"), ICON_SIZE,
            foreground if (self._hovered or self._open) else TEXT_SEC, device_pixel_ratio=dpr,
        )
        chevron_x = self.width() - PAD + (2 if not self._show_label else 0) - ICON_SIZE
        if self._open:
            p.save()
            p.translate(chevron_x + ICON_SIZE / 2, top + ICON_SIZE / 2)
            p.rotate(180)
            p.drawPixmap(-ICON_SIZE // 2, -ICON_SIZE // 2, chevron)
            p.restore()
        else:
            p.drawPixmap(chevron_x, top, chevron)
