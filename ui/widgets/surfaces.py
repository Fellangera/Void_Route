from __future__ import annotations

import os
from typing import Optional

from PyQt6.QtCore import QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QCursor, QPainter
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..i18n import mark_text
from ..theme import (
    ACCENT,
    ACCENT_DIM,
    BG_CARD,
    BG_SURFACE,
    BORDER,
    CONTENT_TOP,
    ERROR,
    ERROR_CONTAINER,
    GUTTER,
    ON_ACCENT,
    ON_ERROR_CONTAINER,
    ON_SECONDARY_CONTAINER,
    R_CARD,
    SECONDARY_CONTAINER,
    SIDEBAR_INSET,
    TEXT,
    TEXT_MID,
    TEXT_SEC,
)
from .controls import SmoothScrollArea, ToggleSwitch
from .focus import KeyboardFocus
from .pixmaps import render_svg_icon
from .text_metrics import lift_css

PAGE_MARGINS = (GUTTER - SIDEBAR_INSET, CONTENT_TOP, GUTTER, GUTTER)
PAGE_SPACING = 16
CARD_PAD = 20
ROW_PAD_V = 14
ROW_GAP = 16
ICON_TILE = 44
BUTTON_HEIGHT = 44
CHEVRON_SIZE = 22
ROW_HOVER_INSET_X = 8
ROW_HOVER_INSET_Y = 2
ROW_HOVER_RADIUS = 16

BUTTON_KINDS = {
    "filled": (ACCENT, ON_ACCENT, ACCENT_DIM, "none"),
    "tonal": (SECONDARY_CONTAINER, ON_SECONDARY_CONTAINER, SECONDARY_CONTAINER, "none"),
    "outlined": ("transparent", ACCENT, SECONDARY_CONTAINER, f"1px solid {BORDER}"),
    "danger": ("transparent", ERROR, ERROR_CONTAINER, f"1px solid {BORDER}"),
}


def button_qss(kind: str, height: int = BUTTON_HEIGHT, padding: int = 22) -> str:
    background, color, hover_bg, border = BUTTON_KINDS[kind]
    hover_color = ON_ERROR_CONTAINER if kind == "danger" else color
    return f"""
        QPushButton {{
            background: {background};
            border: {border};
            border-radius: {height // 2}px;
            color: {color};
            font-size: 14px;
            font-weight: 600;
            padding: 0 {padding}px;
            {lift_css(14)}
        }}
        QPushButton:hover {{ background: {hover_bg}; color: {hover_color}; }}
        QPushButton:disabled {{ color: {TEXT_SEC}; background: {BG_SURFACE}; border: none; }}
    """


def make_button(key: str, kind: str, height: int = BUTTON_HEIGHT) -> QPushButton:
    btn = QPushButton()
    mark_text(btn, key)
    btn.setFixedHeight(height)
    btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
    btn.setStyleSheet(button_qss(kind, height))
    return btn


def new_page() -> tuple[SmoothScrollArea, QVBoxLayout]:
    page = QWidget()
    page.setStyleSheet("background: transparent;")
    scroll = SmoothScrollArea()
    scroll.setWidget(page)
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.setStyleSheet("background: transparent; border: none;")
    lay = QVBoxLayout(page)
    lay.setContentsMargins(*PAGE_MARGINS)
    lay.setSpacing(PAGE_SPACING)
    return scroll, lay


def page_header(title_key: str, trailing: Optional[QWidget] = None) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setSpacing(12)
    title = QLabel()
    mark_text(title, title_key)
    title.setStyleSheet(f"color: {TEXT}; font-size: 28px; font-weight: 700; border: none; background: transparent;")
    row.addWidget(title, 0, Qt.AlignmentFlag.AlignVCenter)
    row.addStretch(1)
    if trailing is not None:
        row.addWidget(trailing, 0, Qt.AlignmentFlag.AlignVCenter)
    return row


def status_label_qss(color: str) -> str:
    return f"color: {color}; font-size: 12px; font-weight: 600; border: none; background: transparent; {lift_css(12)}"


def status_chip(initial_key: str) -> tuple[QFrame, QLabel, QLabel]:
    chip = QFrame()
    chip.setFixedHeight(32)
    chip.setStyleSheet(f"QFrame {{ background: {BG_CARD}; border: none; border-radius: 16px; }}")
    lay = QHBoxLayout(chip)
    lay.setContentsMargins(14, 0, 16, 0)
    lay.setSpacing(8)
    dot = QLabel("●")
    dot.setStyleSheet(f"color: {TEXT_SEC}; font-size: 8px; border: none; background: transparent;")
    label = QLabel()
    mark_text(label, initial_key)
    label.setStyleSheet(status_label_qss(TEXT_SEC))
    lay.addWidget(dot)
    lay.addWidget(label)
    return chip, dot, label


def card() -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("SurfaceCard")
    frame.setStyleSheet(f"""
        QFrame#SurfaceCard {{ background: {BG_CARD}; border: none; border-radius: {R_CARD}px; }}
        QLabel {{ border: none; background: transparent; }}
    """)
    frame.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
    lay = QVBoxLayout(frame)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(0)
    return frame, lay


def padded_card() -> tuple[QFrame, QVBoxLayout]:
    frame, outer = card()
    inner = QVBoxLayout()
    inner.setContentsMargins(CARD_PAD, CARD_PAD - 2, CARD_PAD, CARD_PAD)
    inner.setSpacing(12)
    outer.addLayout(inner)
    return frame, inner


def section_label(lay: QVBoxLayout, key: str):
    label = QLabel()
    mark_text(label, key)
    label.setStyleSheet(
        f"color: {ACCENT}; font-size: 15px; font-weight: 700; border: none; background: transparent;"
        f" padding: 18px {CARD_PAD}px 6px {CARD_PAD}px;"
    )
    lay.addWidget(label)


def divider(lay: QVBoxLayout):
    line = QFrame()
    line.setFixedHeight(1)
    line.setStyleSheet(f"background: {BORDER}; border: none; margin: 0 {CARD_PAD}px;")
    lay.addWidget(line)


def title_label(key: str, size: int = 15) -> QLabel:
    label = QLabel()
    mark_text(label, key)
    label.setStyleSheet(f"color: {TEXT}; font-size: {size}px; font-weight: 600; border: none; background: transparent;")
    return label


def category_label(key: str) -> QLabel:
    label = QLabel()
    mark_text(label, key)
    label.setStyleSheet(f"color: {TEXT}; font-size: 16px; font-weight: 700; border: none; background: transparent;")
    return label


def caption_label(key: str) -> QLabel:
    label = QLabel()
    mark_text(label, key)
    label.setWordWrap(True)
    label.setStyleSheet(f"color: {TEXT_SEC}; font-size: 12px; border: none; background: transparent;")
    return label


def text_block(title_key: str, subtitle_key: Optional[str] = None) -> QVBoxLayout:
    col = QVBoxLayout()
    col.setSpacing(2)
    col.addWidget(title_label(title_key))
    if subtitle_key is not None:
        col.addWidget(caption_label(subtitle_key))
    return col


class AutoHideLabel(QLabel):
    def setText(self, text: str):
        super().setText(text)
        self.setVisible(bool(text))


class ListRow(KeyboardFocus, QWidget):
    clicked = pyqtSignal()

    def __init__(self, win, icon_name: str, title_key: str, subtitle_key: Optional[str],
                 trailing: Optional[QWidget] = None, interactive: bool = True,
                 chevron: bool = True, parent=None):
        super().__init__(parent)
        self._hover = False
        self._pressed = False
        self._interactive = interactive
        lay = QHBoxLayout(self)
        lay.setContentsMargins(CARD_PAD, ROW_PAD_V, CARD_PAD, ROW_PAD_V)
        lay.setSpacing(ROW_GAP)
        lay.addWidget(win._svg_icon_box(icon_name, ICON_TILE, ACCENT), 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addLayout(text_block(title_key, subtitle_key), 1)
        if trailing is None and chevron:
            trailing = _chevron(win)
        if trailing is not None:
            lay.addWidget(trailing, 0, Qt.AlignmentFlag.AlignVCenter)
        if interactive:
            self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    def _hover_rect(self) -> QRectF:
        return QRectF(self.rect()).adjusted(ROW_HOVER_INSET_X, ROW_HOVER_INSET_Y, -ROW_HOVER_INSET_X, -ROW_HOVER_INSET_Y)

    def paintEvent(self, _):
        if not self._interactive or not (self._hover or self._pressed or self._keyboard_focus):
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        layer = QColor(TEXT)
        layer.setAlpha(30 if self._pressed else 16)
        p.setBrush(layer)
        p.drawRoundedRect(self._hover_rect(), ROW_HOVER_RADIUS, ROW_HOVER_RADIUS)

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
        if self._interactive and e.button() == Qt.MouseButton.LeftButton:
            self._pressed = True
            self.update()

    def mouseReleaseEvent(self, e):
        was_pressed = self._pressed
        self._pressed = False
        self.update()
        if self._interactive and e.button() == Qt.MouseButton.LeftButton and was_pressed \
                and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()

    def keyPressEvent(self, e):
        if self._interactive and e.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.clicked.emit()
            return
        super().keyPressEvent(e)


def _chevron(win) -> QLabel:
    label = QLabel()
    label.setFixedSize(CHEVRON_SIZE, CHEVRON_SIZE)
    label.setStyleSheet("border: none; background: transparent;")
    label.setPixmap(render_svg_icon(
        os.path.join(win.base_dir, "icons", "chevron_right.svg"), CHEVRON_SIZE, TEXT_MID,
        device_pixel_ratio=win.devicePixelRatioF(),
    ))
    return label


def action_row(win, icon_name: str, title_key: str, subtitle_key: str) -> ListRow:
    return ListRow(win, icon_name, title_key, subtitle_key)


def toggle_row(win, icon_name: str, title_key: str, subtitle_key: str):
    toggle = ToggleSwitch()
    row = ListRow(win, icon_name, title_key, subtitle_key, trailing=toggle, interactive=True)
    row.clicked.connect(lambda: toggle.setChecked(not toggle.isChecked()))
    return row, toggle
