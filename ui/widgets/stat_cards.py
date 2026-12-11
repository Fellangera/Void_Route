from __future__ import annotations

import os
from typing import Optional

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QCursor, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from core.servers.countries import clean_remark, extract_country_code

from ..formatting import format_bytes, format_speed
from ..i18n import mark_text, tr
from ..theme import (
    ACCENT,
    BG_CARD,
    R_CARD,
    R_MD,
    TEXT,
    TEXT_SEC,
    THEME,
)
from .badges import protocol_badges
from .flag_badge import FlagBadge
from .focus import KeyboardFocus
from .pixmaps import render_svg_icon

UP_COLOR = "#8AB4F8" if THEME == "dark" else "#1A73E8"
CARD_MARGIN = 20
CHIP_RADIUS = 18

GLYPH_STROKES = {
    "arrow_down": (((12, 4), (12, 20)), ((6, 14), (12, 20), (18, 14))),
    "arrow_up": (((12, 20), (12, 4)), ((6, 10), (12, 4), (18, 10))),
    "layers": (
        ((12, 3), (21, 8), (12, 13), (3, 8), (12, 3)),
        ((3, 12), (12, 17), (21, 12)),
        ((3, 16), (12, 21), (21, 16)),
    ),
}


class Glyph(QWidget):
    def __init__(self, kind: str, size: int, color: str, parent=None):
        super().__init__(parent)
        self._kind = kind
        self._color = QColor(color)
        self.setFixedSize(size, size)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        scale = self.width() / 24.0
        pen = QPen(self._color, 2.0 * scale)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        if self._kind == "speed":
            self._paint_gauge(p, scale)
            return
        for stroke in GLYPH_STROKES[self._kind]:
            path = QPainterPath()
            x0, y0 = stroke[0]
            path.moveTo(x0 * scale, y0 * scale)
            for x, y in stroke[1:]:
                path.lineTo(x * scale, y * scale)
            p.drawPath(path)

    def _paint_gauge(self, p: QPainter, scale: float):
        arc = QRectF(3 * scale, 3 * scale, 18 * scale, 18 * scale)
        p.drawArc(arc, 210 * 16, -240 * 16)
        p.drawLine(QPointF(12 * scale, 13 * scale), QPointF(17 * scale, 8 * scale))


class SpeedChart(QWidget):
    POINTS = 48
    MIN_PEAK = 64 * 1024

    def __init__(self, parent=None):
        super().__init__(parent)
        self._down = [0.0] * self.POINTS
        self._up = [0.0] * self.POINTS
        self.setMinimumSize(110, 56)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def push(self, down: float, up: float):
        self._down = self._down[1:] + [down]
        self._up = self._up[1:] + [up]
        self.update()

    def reset(self):
        self._down = [0.0] * self.POINTS
        self._up = [0.0] * self.POINTS
        self.update()

    def _line(self, values: list[float], peak: float) -> QPainterPath:
        w, h = float(self.width()), float(self.height())
        step = w / (self.POINTS - 1)
        usable = h - 8
        points = [QPointF(i * step, h - 3 - (v / peak) * usable) for i, v in enumerate(values)]
        path = QPainterPath(points[0])
        for prev, cur in zip(points, points[1:]):
            mid = QPointF((prev.x() + cur.x()) / 2, (prev.y() + cur.y()) / 2)
            path.quadTo(prev, mid)
        path.lineTo(points[-1])
        return path

    def _draw_series(self, p: QPainter, values: list[float], peak: float, color: str):
        h = float(self.height())
        line = self._line(values, peak)
        area = QPainterPath(line)
        area.lineTo(self.width(), h)
        area.lineTo(0, h)
        area.closeSubpath()
        fill = QLinearGradient(0, 0, 0, h)
        top = QColor(color)
        top.setAlphaF(0.42)
        bottom = QColor(color)
        bottom.setAlphaF(0.0)
        fill.setColorAt(0.0, top)
        fill.setColorAt(1.0, bottom)
        p.fillPath(area, fill)
        pen = QPen(QColor(color), 1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawPath(line)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), R_MD, R_MD)
        p.setClipPath(clip)
        peak = max(max(self._down), max(self._up), self.MIN_PEAK)
        self._draw_series(p, self._down, peak, ACCENT)
        self._draw_series(p, self._up, peak, UP_COLOR)


class StatCard(QWidget):
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(BG_CARD))
        p.drawRoundedRect(QRectF(self.rect()), R_CARD, R_CARD)


def _title_label(key: str) -> QLabel:
    label = QLabel()
    mark_text(label, key)
    label.setStyleSheet(f"color: {TEXT}; font-size: 15px; font-weight: 600;")
    return label


def _value_label(text: str) -> QLabel:
    label = QLabel(text)
    label.setStyleSheet(f"color: {TEXT}; font-size: 16px; font-weight: 600;")
    return label


def _rate_row(glyph: Glyph, label: QLabel) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setSpacing(8)
    row.addWidget(glyph, 0, Qt.AlignmentFlag.AlignVCenter)
    row.addWidget(label, 0, Qt.AlignmentFlag.AlignVCenter)
    row.addStretch(1)
    return row


def _header_row(glyph: Glyph, title: QLabel) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setSpacing(10)
    row.addWidget(glyph, 0, Qt.AlignmentFlag.AlignVCenter)
    row.addWidget(title, 0, Qt.AlignmentFlag.AlignVCenter)
    row.addStretch(1)
    return row


class SpeedCard(StatCard):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(CARD_MARGIN + 2, CARD_MARGIN - 2, CARD_MARGIN - 4, CARD_MARGIN - 2)
        lay.setSpacing(16)

        left = QVBoxLayout()
        left.setSpacing(8)
        left.addLayout(_header_row(Glyph("speed", 22, ACCENT), _title_label("home.speed")))
        left.addStretch(1)
        self.lbl_down = _value_label(format_speed(0))
        self.lbl_up = _value_label(format_speed(0))
        left.addLayout(_rate_row(Glyph("arrow_down", 20, ACCENT), self.lbl_down))
        left.addLayout(_rate_row(Glyph("arrow_up", 20, UP_COLOR), self.lbl_up))
        lay.addLayout(left)

        self.chart = SpeedChart()
        lay.addWidget(self.chart, 1)

    def push(self, down: float, up: float):
        self.lbl_down.setText(format_speed(down))
        self.lbl_up.setText(format_speed(up))
        self.chart.push(down, up)

    def reset(self):
        self.lbl_down.setText(format_speed(0))
        self.lbl_up.setText(format_speed(0))
        self.chart.reset()


class TrafficCard(StatCard):
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(CARD_MARGIN + 2, CARD_MARGIN - 2, CARD_MARGIN, CARD_MARGIN - 2)
        lay.setSpacing(8)
        lay.addLayout(_header_row(Glyph("layers", 22, ACCENT), _title_label("home.traffic")))
        lay.addStretch(1)
        self.lbl_down = _value_label(format_bytes(0))
        self.lbl_up = _value_label(format_bytes(0))
        lay.addLayout(_rate_row(Glyph("arrow_down", 20, ACCENT), self.lbl_down))
        lay.addLayout(_rate_row(Glyph("arrow_up", 20, UP_COLOR), self.lbl_up))

    def set_totals(self, down: float, up: float):
        self.lbl_down.setText(format_bytes(down))
        self.lbl_up.setText(format_bytes(up))

    def reset(self):
        self.set_totals(0, 0)


class ServerSummaryCard(KeyboardFocus, StatCard):
    clicked = pyqtSignal()

    def __init__(self, icons_dir: str, parent=None):
        super().__init__(parent)
        self._hover = False
        self._pressed = False
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(CARD_MARGIN + 4, 0, CARD_MARGIN, 0)
        lay.setSpacing(18)

        self.flag = FlagBadge(icons_dir)
        lay.addWidget(self.flag, 0, Qt.AlignmentFlag.AlignVCenter)

        texts = QVBoxLayout()
        texts.setSpacing(3)
        texts.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self.lbl_name = QLabel(tr("status.select_server"))
        self.lbl_name.setStyleSheet(f"color: {TEXT}; font-size: 20px; font-weight: 600;")
        self.lbl_meta = QLabel(tr("home.server.pick_hint"))
        self.lbl_meta.setStyleSheet(f"color: {TEXT_SEC}; font-size: 13px; font-weight: 600;")
        texts.addWidget(self.lbl_name)
        texts.addWidget(self.lbl_meta)
        lay.addLayout(texts, 1)

        chevron = QLabel()
        chevron.setFixedSize(28, 28)
        chevron.setStyleSheet("background: transparent; border: none;")
        chevron.setPixmap(render_svg_icon(
            os.path.join(icons_dir, "chevron_right.svg"), 28, ACCENT, device_pixel_ratio=self.devicePixelRatioF(),
        ))
        lay.addWidget(chevron, 0, Qt.AlignmentFlag.AlignVCenter)

        self._server: Optional[dict] = None
        self._sub_title = ""
        self._ping: Optional[int] = None

    def set_server(self, server: Optional[dict], sub_title: str, ping_ms: Optional[int]):
        self._server = server
        self._sub_title = sub_title
        self._ping = ping_ms
        self._render()

    def set_ping(self, ping_ms: Optional[int]):
        self._ping = ping_ms
        self._render()

    def refresh_flag(self):
        self.flag.refresh()

    def _render(self):
        server = self._server
        if server is None:
            self.flag.set_code(None)
            self.lbl_name.setText(tr("status.select_server"))
            self.lbl_meta.setText(tr("home.server.pick_hint"))
            self.lbl_meta.setStyleSheet(f"color: {TEXT_SEC}; font-size: 13px; font-weight: 600;")
            return
        remark = server.get("remark", "")
        code = server.get("country_code") or extract_country_code(remark)
        self.flag.set_code(code)
        self.lbl_name.setText(clean_remark(remark or tr("servers.unknown_name"), code=code))
        parts = [self._sub_title, protocol_badges(server)[0][0]]
        if self._ping is not None and self._ping >= 0:
            parts.append(f"{self._ping} {tr('servers.ping_unit')}")
        self.lbl_meta.setText("  •  ".join(part for part in parts if part))
        self.lbl_meta.setStyleSheet(f"color: {ACCENT}; font-size: 13px; font-weight: 600;")

    def paintEvent(self, e):
        super().paintEvent(e)
        if not (self._hover or self._pressed):
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        layer = QColor(TEXT)
        layer.setAlpha(30 if self._pressed else 16)
        p.setBrush(layer)
        p.drawRoundedRect(QRectF(self.rect()), R_CARD, R_CARD)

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
            self.clicked.emit()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.clicked.emit()
            return
        super().keyPressEvent(e)
