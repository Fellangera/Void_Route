from __future__ import annotations

from PyQt6.QtCore import QEvent, QObject
from PyQt6.QtGui import QFont, QFontMetrics, QIcon, QPixmap
from PyQt6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget


def no_subpixel_aa(widget):
    f = widget.font()
    f.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.NoSubpixelAntialias)
    widget.setFont(f)


def baseline_align_wrap(reference_lbl: QLabel, small_lbl: QLabel, ref_px: int, small_px: int, ref_weight=None) -> QWidget:
    ref_font = QFont(reference_lbl.font())
    ref_font.setPixelSize(ref_px)
    if ref_weight is not None:
        ref_font.setWeight(ref_weight)
    small_font = QFont(small_lbl.font())
    small_font.setPixelSize(small_px)
    ascent_gap = round(QFontMetrics(ref_font).ascent() - QFontMetrics(small_font).ascent())

    wrap = QWidget()
    wrap.setStyleSheet("background: transparent; border: none;")
    wrap.setFixedHeight(reference_lbl.sizeHint().height())
    wrap_lay = QVBoxLayout(wrap)
    wrap_lay.setContentsMargins(0, max(0, ascent_gap), 0, 0)
    wrap_lay.setSpacing(0)
    wrap_lay.addWidget(small_lbl)
    wrap_lay.addStretch(1)
    return wrap


class HoverIconFilter(QObject):
    def __init__(self, icon_normal: QIcon, icon_hover: QIcon, parent=None):
        super().__init__(parent)
        self._icon_normal = icon_normal
        self._icon_hover = icon_hover

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Enter:
            obj.setIcon(self._icon_hover)
        elif event.type() == QEvent.Type.Leave:
            obj.setIcon(self._icon_normal)
        return False


def install_hover_icon_swap(btn: QPushButton, icon_normal: QPixmap, icon_hover: QPixmap) -> None:
    btn.installEventFilter(HoverIconFilter(QIcon(icon_normal), QIcon(icon_hover), parent=btn))
