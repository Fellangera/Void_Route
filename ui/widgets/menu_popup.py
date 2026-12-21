from __future__ import annotations

import os
from typing import Callable, Optional

from PyQt6.QtCore import QPoint, QRect, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QCursor, QFontMetricsF, QPainter, QPen
from PyQt6.QtWidgets import QFrame, QVBoxLayout, QWidget

from ..theme import (
    BG_SURFACE,
    BORDER,
    BORDER_LIT,
    ERROR,
    ON_SECONDARY_CONTAINER,
    R_CARD,
    SECONDARY_CONTAINER,
    TEXT,
    TEXT_MID,
)
from .pixmaps import render_svg_icon
from .text_metrics import draw_text, ui_font

MENU_PAD = 8
ITEM_HEIGHT = 48
ITEM_RADIUS = 16
ITEM_PAD_X = 14
ICON_SIZE = 20
ICON_GAP = 14
FONT_PX = 14
ITEM_SPACING = 2
SEPARATOR_HEIGHT = 13
MIN_WIDTH = 208
ANCHOR_GAP = 4
SCREEN_MARGIN = 8


class MenuItem(QWidget):
    activated = pyqtSignal()

    def __init__(self, icons_dir: str, icon_name: Optional[str], text: str,
                 danger: bool = False, checked: bool = False, parent=None):
        super().__init__(parent)
        self._icons_dir = icons_dir
        self._icon_name = icon_name
        self._text = text
        self._danger = danger
        self._checked = checked
        self._hover = False
        self._highlight = False
        self.setFixedHeight(ITEM_HEIGHT)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

    def needed_width(self, reserve_check: bool) -> int:
        text_w = QFontMetricsF(ui_font(FONT_PX, 600 if self._checked else 400)).horizontalAdvance(self._text)
        width = ITEM_PAD_X * 2 + text_w
        if self._icon_name:
            width += ICON_SIZE + ICON_GAP
        if reserve_check:
            width += ICON_SIZE + ICON_GAP
        return int(width) + 1

    def set_highlight(self, highlight: bool):
        self._highlight = highlight
        self.update()

    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.activated.emit()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        dpr = self.devicePixelRatioF()
        rect = QRectF(self.rect())

        p.setPen(Qt.PenStyle.NoPen)
        if self._checked:
            p.setBrush(QColor(SECONDARY_CONTAINER))
            p.drawRoundedRect(rect, ITEM_RADIUS, ITEM_RADIUS)
        if self._hover or self._highlight:
            layer = QColor(ERROR if self._danger else TEXT)
            layer.setAlpha(34 if self._danger else 20)
            p.setBrush(layer)
            p.drawRoundedRect(rect, ITEM_RADIUS, ITEM_RADIUS)

        if self._danger:
            text_color = icon_color = ERROR
        elif self._checked:
            text_color = icon_color = ON_SECONDARY_CONTAINER
        else:
            text_color, icon_color = TEXT, TEXT_MID

        x = ITEM_PAD_X
        if self._icon_name:
            icon = render_svg_icon(os.path.join(self._icons_dir, self._icon_name), ICON_SIZE, icon_color, device_pixel_ratio=dpr)
            p.drawPixmap(x, (self.height() - ICON_SIZE) // 2, icon)
            x += ICON_SIZE + ICON_GAP

        p.setPen(QColor(text_color))
        font = ui_font(FONT_PX, 600 if self._checked else 400)
        draw_text(p, QRectF(x, 0, self.width() - x - ITEM_PAD_X, self.height()), self._text, font)

        if self._checked:
            check = render_svg_icon(os.path.join(self._icons_dir, "check.svg"), ICON_SIZE, icon_color, device_pixel_ratio=dpr)
            p.drawPixmap(self.width() - ITEM_PAD_X - ICON_SIZE, (self.height() - ICON_SIZE) // 2, check)


class PopupMenu(QWidget):
    dismissed = pyqtSignal()

    def __init__(self, icons_dir: str, parent=None):
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._icons_dir = icons_dir
        self._anchor: Optional[QWidget] = None
        self._items: list[MenuItem] = []
        self._min_width = MIN_WIDTH
        self._current = -1
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(MENU_PAD, MENU_PAD, MENU_PAD, MENU_PAD)
        self._lay.setSpacing(ITEM_SPACING)

    def set_min_width(self, width: int):
        self._min_width = max(MIN_WIDTH, width)

    def add_item(self, icon_name: Optional[str], text: str, callback: Callable[[], None],
                 danger: bool = False, checked: bool = False) -> MenuItem:
        item = MenuItem(self._icons_dir, icon_name, text, danger, checked)
        item.activated.connect(lambda: self._activate(callback))
        self._items.append(item)
        self._lay.addWidget(item)
        return item

    def add_separator(self):
        line = QFrame()
        line.setFixedHeight(SEPARATOR_HEIGHT)
        line.setStyleSheet(
            f"background: transparent; border: none; border-top: 1px solid {BORDER};"
            f" margin: {SEPARATOR_HEIGHT // 2}px {ITEM_PAD_X}px 0 {ITEM_PAD_X}px;"
        )
        self._lay.addWidget(line)

    def _activate(self, callback: Callable[[], None]):
        self.close()
        QTimer.singleShot(0, callback)

    def _fit(self):
        reserve_check = any(item._checked for item in self._items)
        widest = max((item.needed_width(reserve_check) for item in self._items), default=0)
        self.setFixedWidth(max(self._min_width, widest + MENU_PAD * 2))
        self.adjustSize()

    def popup(self, global_pos: QPoint):
        self._fit()
        screen = self.screen().availableGeometry()
        x = min(max(global_pos.x(), screen.left() + SCREEN_MARGIN), screen.right() - self.width() - SCREEN_MARGIN)
        y = min(max(global_pos.y(), screen.top() + SCREEN_MARGIN), screen.bottom() - self.height() - SCREEN_MARGIN)
        self.move(x, y)
        self.show()

    def popup_below(self, anchor: QWidget, align_right: bool = False):
        self._anchor = anchor
        self._fit()
        corner = anchor.mapToGlobal(QPoint(anchor.width() if align_right else 0, anchor.height() + ANCHOR_GAP))
        self.popup(QPoint(corner.x() - self.width() if align_right else corner.x(), corner.y()))

    def _move_highlight(self, step: int):
        if not self._items:
            return
        if 0 <= self._current < len(self._items):
            self._items[self._current].set_highlight(False)
        self._current = (self._current + step) % len(self._items)
        self._items[self._current].set_highlight(True)

    def keyPressEvent(self, e):
        key = e.key()
        if key == Qt.Key.Key_Down:
            self._move_highlight(1)
        elif key == Qt.Key.Key_Up:
            self._move_highlight(-1)
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space) and 0 <= self._current < len(self._items):
            self._items[self._current].activated.emit()
        elif key == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(e)

    def mousePressEvent(self, e):
        if self._anchor is not None and not self.rect().contains(e.position().toPoint()):
            anchor_rect = QRect(self._anchor.mapToGlobal(QPoint(0, 0)), self._anchor.size())
            if anchor_rect.contains(e.globalPosition().toPoint()):
                self.setAttribute(Qt.WidgetAttribute.WA_NoMouseReplay)
        super().mousePressEvent(e)

    def hideEvent(self, e):
        self.dismissed.emit()
        super().hideEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(BORDER_LIT), 1))
        p.setBrush(QColor(BG_SURFACE))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), R_CARD, R_CARD)
