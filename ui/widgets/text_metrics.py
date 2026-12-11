from __future__ import annotations

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QFont, QFontMetricsF, QPainter

FONT_FAMILIES = ("Roboto", "Segoe UI Variable Text", "Segoe UI")


def ui_font(px: int, weight: int = 600) -> QFont:
    font = QFont()
    font.setFamilies(list(FONT_FAMILIES))
    font.setPixelSize(px)
    font.setWeight(QFont.Weight(weight))
    return font


def cap_offset(font: QFont) -> float:
    metrics = QFontMetricsF(font)
    return (metrics.ascent() - metrics.descent()) / 2 - metrics.capHeight() / 2


def lift_px(px: int, weight: int = 600) -> int:
    return max(0, round(2 * cap_offset(ui_font(px, weight))))


def lift_css(px: int, weight: int = 600) -> str:
    return f"padding-bottom: {lift_px(px, weight)}px;"


def draw_text(p: QPainter, rect: QRectF, text: str, font: QFont, align: Qt.AlignmentFlag = Qt.AlignmentFlag.AlignLeft) -> None:
    metrics = QFontMetricsF(font)
    baseline = rect.center().y() + metrics.capHeight() / 2
    width = metrics.horizontalAdvance(text)
    if align == Qt.AlignmentFlag.AlignHCenter:
        x = rect.center().x() - width / 2
    elif align == Qt.AlignmentFlag.AlignRight:
        x = rect.right() - width
    else:
        x = rect.left()
    p.setFont(font)
    p.drawText(round(x), round(baseline), text)
