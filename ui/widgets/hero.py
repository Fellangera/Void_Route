from __future__ import annotations

import os

from PyQt6.QtCore import QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt, QTimer, pyqtProperty, pyqtSignal
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QRadialGradient,
)
from PyQt6.QtWidgets import QWidget

from ..theme import (
    ACCENT,
    ERROR_CONTAINER,
    ON_ACCENT,
    ON_ERROR_CONTAINER,
    ON_PRIMARY_CONTAINER,
    ON_SECONDARY_CONTAINER,
    PRIMARY_CONTAINER,
    R_XL,
    SECONDARY_CONTAINER,
    THEME,
)
from .focus import KeyboardFocus
from .pixmaps import render_svg_icon

SCENES = {
    "dark": {
        "sky": ((0.0, "#22155C"), (0.55, "#4A29A6"), (1.0, "#8A4BEB")),
        "moon": "#EBD9FF",
        "far": "#6B3FD2",
        "far_lit": "#8A5CF2",
        "mid": "#4A2A9E",
        "near": "#2C1768",
        "tree": "#150C36",
        "scrim": "#120B2B",
        "scrim_alpha": 0.92,
    },
    "light": {
        "sky": ((0.0, "#EADDFF"), (0.55, "#D5C3FF"), (1.0, "#B89DF3")),
        "moon": "#FFFFFF",
        "far": "#B59AEF",
        "far_lit": "#CFBAFF",
        "mid": "#9D7EDE",
        "near": "#8461CB",
        "tree": "#523A93",
        "scrim": "#F3EDF7",
        "scrim_alpha": 0.94,
    },
}

FAR_RIDGE = (
    (0.00, 0.62), (0.09, 0.50), (0.17, 0.57), (0.31, 0.34), (0.43, 0.50), (0.57, 0.38),
    (0.69, 0.52), (0.82, 0.40), (0.93, 0.50), (1.00, 0.45),
)
FAR_FACETS = (
    ((0.31, 0.34), (0.17, 0.57), (0.31, 0.62)),
    ((0.57, 0.38), (0.43, 0.50), (0.57, 0.58)),
    ((0.82, 0.40), (0.69, 0.52), (0.82, 0.58)),
)
MID_RIDGE = (
    (0.00, 0.76), (0.11, 0.64), (0.22, 0.72), (0.37, 0.56), (0.50, 0.70), (0.64, 0.58),
    (0.77, 0.69), (0.90, 0.60), (1.00, 0.66),
)
NEAR_RIDGE = (
    (0.00, 0.88), (0.14, 0.79), (0.29, 0.86), (0.45, 0.77), (0.61, 0.87), (0.77, 0.80),
    (0.91, 0.86), (1.00, 0.82),
)
PINE = (
    (0.0, -1.0), (0.5, -0.62), (0.28, -0.62), (0.7, -0.28), (0.4, -0.28), (0.9, 0.0),
    (-0.9, 0.0), (-0.4, -0.28), (-0.7, -0.28), (-0.28, -0.62), (-0.5, -0.62),
)
PINES = (
    (0.025, 0.20), (0.065, 0.15), (0.105, 0.22), (0.145, 0.13),
    (0.875, 0.14), (0.915, 0.22), (0.955, 0.16), (0.99, 0.21),
)
GLOW_BY_STATE = {"off": 0.0, "connecting": 0.6, "on": 1.0, "error": 0.0}
GLOW_MS = 480


def _ridge_path(points, w: float, h: float) -> QPainterPath:
    path = QPainterPath()
    x0, y0 = points[0]
    path.moveTo(0, h)
    path.lineTo(x0 * w, y0 * h)
    for x, y in points[1:]:
        path.lineTo(x * w, y * h)
    path.lineTo(w, h)
    path.closeSubpath()
    return path


class HeroCard(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._scene = SCENES[THEME]
        self._glow = 0.0
        self._anim = QPropertyAnimation(self, b"glow", self)
        self._anim.setDuration(GLOW_MS)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutCubic)

    def _get_glow(self) -> float:
        return self._glow

    def _set_glow(self, value: float):
        self._glow = value
        self.update()

    glow = pyqtProperty(float, _get_glow, _set_glow)

    def set_state(self, state: str):
        self._anim.stop()
        self._anim.setStartValue(self._glow)
        self._anim.setEndValue(GLOW_BY_STATE[state])
        self._anim.start()

    def _paint_moon(self, p: QPainter, w: float, h: float):
        radius = h * 0.15
        center = QPointF(w * 0.5, h * 0.27)
        halo_radius = radius * (1.8 + 1.6 * self._glow)
        color = QColor(self._scene["moon"])
        halo = QRadialGradient(center, halo_radius)
        color.setAlphaF(0.10 + 0.32 * self._glow)
        halo.setColorAt(0.0, color)
        color.setAlphaF(0.0)
        halo.setColorAt(1.0, color)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(halo))
        p.drawEllipse(center, halo_radius, halo_radius)
        color.setAlphaF(0.55 + 0.45 * self._glow)
        p.setBrush(color)
        p.drawEllipse(center, radius, radius)

    def _paint_pines(self, p: QPainter, w: float, h: float):
        p.setBrush(QColor(self._scene["tree"]))
        base = h * 0.93
        for x, height_frac in PINES:
            height = h * height_frac
            half_width = height * 0.30
            polygon = QPolygonF([
                QPointF(x * w + px * half_width, base + py * height) for px, py in PINE
            ])
            p.drawPolygon(polygon)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        scene = self._scene

        clip = QPainterPath()
        clip.addRoundedRect(QRectF(0, 0, w, h), R_XL, R_XL)
        p.setClipPath(clip)

        sky = QLinearGradient(0, 0, 0, h)
        for stop, color in scene["sky"]:
            sky.setColorAt(stop, QColor(color))
        p.fillRect(self.rect(), QBrush(sky))

        self._paint_moon(p, w, h)

        p.setPen(Qt.PenStyle.NoPen)
        p.fillPath(_ridge_path(FAR_RIDGE, w, h), QColor(scene["far"]))
        lit = QColor(scene["far_lit"])
        lit.setAlphaF(0.55)
        p.setBrush(lit)
        for a, b, c in FAR_FACETS:
            p.drawPolygon(QPolygonF([QPointF(x * w, y * h) for x, y in (a, b, c)]))
        p.fillPath(_ridge_path(MID_RIDGE, w, h), QColor(scene["mid"]))
        p.fillPath(_ridge_path(NEAR_RIDGE, w, h), QColor(scene["near"]))
        self._paint_pines(p, w, h)

        scrim = QLinearGradient(0, h * 0.55, 0, h)
        edge = QColor(scene["scrim"])
        edge.setAlphaF(0.0)
        scrim.setColorAt(0.0, edge)
        edge.setAlphaF(scene["scrim_alpha"])
        scrim.setColorAt(1.0, edge)
        p.fillRect(self.rect(), QBrush(scrim))


class StatusDot(QWidget):
    SIZE = 16

    def __init__(self, color: str, parent=None):
        super().__init__(parent)
        self._color = QColor(color)
        self.setFixedSize(self.SIZE, self.SIZE)

    def set_color(self, color: str):
        self._color = QColor(color)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        halo = QColor(self._color)
        halo.setAlphaF(0.28)
        p.setBrush(halo)
        p.drawEllipse(QRectF(self.rect()))
        p.setBrush(self._color)
        inset = 3.0
        p.drawEllipse(QRectF(self.rect()).adjusted(inset, inset, -inset, -inset))


class PowerButton(KeyboardFocus, QWidget):
    clicked = pyqtSignal()
    stateChanged = pyqtSignal(str)

    SIZE = 116
    BODY = 96
    STATES = {
        "off": (SECONDARY_CONTAINER, ON_SECONDARY_CONTAINER),
        "connecting": (PRIMARY_CONTAINER, ON_PRIMARY_CONTAINER),
        "on": (ACCENT, ON_ACCENT),
        "error": (ERROR_CONTAINER, ON_ERROR_CONTAINER),
    }

    def __init__(self, icons_dir: str, parent=None):
        super().__init__(parent)
        self._state = "off"
        self._hover = False
        self._pressed = False
        self._angle = 0
        self._icon_path = os.path.join(icons_dir, "power.svg")
        self.setFixedSize(self.SIZE, self.SIZE)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    def set_state(self, state: str):
        self._state = state
        if state == "connecting":
            self._timer.start(30)
        else:
            self._timer.stop()
        self.update()
        self.stateChanged.emit(state)

    def _tick(self):
        self._angle = (self._angle + 4) % 360
        self.update()

    def _body_rect(self) -> QRectF:
        offset = (self.SIZE - self.BODY) / 2
        return QRectF(offset, offset, self.BODY, self.BODY)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        fill, icon_color = self.STATES[self._state]
        body = self._body_rect()
        radius = R_XL + 2

        p.setPen(Qt.PenStyle.NoPen)
        for spread, alpha in ((6, 10), (4, 14), (2, 18)):
            shadow = QColor(0, 0, 0, alpha)
            p.setBrush(shadow)
            p.drawRoundedRect(body.adjusted(-spread, -spread + 5, spread, spread + 5), radius + spread, radius + spread)

        if self._state == "connecting":
            ring = QPen(QColor(ACCENT), 2.5)
            ring.setDashPattern([4, 3])
            ring.setDashOffset(-self._angle / 4)
            p.setPen(ring)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(body.adjusted(-6, -6, 6, 6), radius + 6, radius + 6)
            p.setPen(Qt.PenStyle.NoPen)

        p.setBrush(QColor(fill))
        p.drawRoundedRect(body, radius, radius)

        if self.isEnabled() and (self._hover or self._pressed):
            layer = QColor(icon_color)
            layer.setAlpha(46 if self._pressed else 26)
            p.setBrush(layer)
            p.drawRoundedRect(body, radius, radius)

        if self._keyboard_focus:
            focus = QPen(QColor(ACCENT), 2.5)
            p.setPen(focus)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(body.adjusted(-5, -5, 5, 5), radius + 5, radius + 5)

        icon_size = 44
        icon = render_svg_icon(self._icon_path, icon_size, icon_color, device_pixel_ratio=self.devicePixelRatioF())
        p.drawPixmap(int(body.center().x() - icon_size / 2), int(body.center().y() - icon_size / 2), icon)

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
        if e.button() == Qt.MouseButton.LeftButton and self.isEnabled():
            self._pressed = True
            self.update()

    def mouseReleaseEvent(self, e):
        was_pressed = self._pressed
        self._pressed = False
        self.update()
        if e.button() == Qt.MouseButton.LeftButton and was_pressed and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.isEnabled():
            self.clicked.emit()
            return
        super().keyPressEvent(e)
