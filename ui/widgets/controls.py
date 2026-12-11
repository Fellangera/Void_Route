from __future__ import annotations

import os
from typing import Optional

from PyQt6.QtCore import (
    QEasingCurve,
    QEvent,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    QTimer,
    Qt,
    pyqtProperty,
    pyqtSignal,
)
from PyQt6.QtGui import QBrush, QColor, QCursor, QPainter, QPen, QPixmap
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import QLineEdit, QPushButton, QScrollArea, QWidget

from ..theme import (
    ACCENT,
    BG_ELEVATED,
    BORDER_LIT,
    ON_ACCENT,
    R_MD,
)


def _mix(a: QColor, b: QColor, t: float) -> QColor:
    return QColor(
        int(a.red()   + (b.red()   - a.red())   * t),
        int(a.green() + (b.green() - a.green()) * t),
        int(a.blue()  + (b.blue()  - a.blue())  * t),
    )


class ToggleSwitch(QWidget):
    stateChanged = pyqtSignal(int)

    W, H = 52, 32
    _THUMB_OFF = 16
    _THUMB_ON = 24

    def __init__(self, checked=False, parent=None):
        super().__init__(parent)
        self.setFixedSize(self.W, self.H)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._checked = checked
        self._pos = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"_anim_pos", self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutCubic)

    def _get_anim_pos(self): return self._pos
    def _set_anim_pos(self, v):
        self._pos = v
        self.update()
    _anim_pos = pyqtProperty(float, _get_anim_pos, _set_anim_pos)

    def isChecked(self): return self._checked

    def setChecked(self, val: bool):
        if self._checked == val:
            return
        self._checked = val
        target = 1.0 if val else 0.0
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(target)
        self._anim.start()
        self.stateChanged.emit(int(val))

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.setChecked(not self._checked)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = self._pos

        accent = QColor(ACCENT)
        track = _mix(QColor(BG_ELEVATED), accent, t)
        edge = _mix(QColor(BORDER_LIT), accent, t)
        p.setPen(QPen(edge, 2))
        p.setBrush(QBrush(track))
        p.drawRoundedRect(QRectF(1, 1, self.W - 2, self.H - 2), (self.H - 2) / 2, (self.H - 2) / 2)

        d = self._THUMB_OFF + (self._THUMB_ON - self._THUMB_OFF) * t
        cx = self.H / 2 + t * (self.W - self.H)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(_mix(QColor(BORDER_LIT), QColor(ON_ACCENT), t)))
        p.drawEllipse(QPointF(cx, self.H / 2), d / 2, d / 2)
        p.end()


class SmoothScrollArea(QScrollArea):
    _TICK_MS   = 16
    _FRICTION  = 0.88
    _STEP_BASE = 8

    def __init__(self, parent=None):
        super().__init__(parent)
        self._velocity: float = 0.0
        self._pos: float = 0.0
        self._ticker = QTimer(self)
        self._ticker.setInterval(self._TICK_MS)
        self._ticker.timeout.connect(self._tick)

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        bar = self.verticalScrollBar()
        at_edge = (delta > 0 and bar.value() <= bar.minimum()) or (delta < 0 and bar.value() >= bar.maximum())
        if at_edge and not self._ticker.isActive():
            event.ignore()
            return
        notches = delta / 120.0
        self._velocity += notches * self._STEP_BASE
        if not self._ticker.isActive():
            self._pos = float(self.verticalScrollBar().value())
            self._ticker.start()
        event.accept()

    def _tick(self):
        if abs(self._velocity) < 0.5:
            self._ticker.stop()
            self._velocity = 0.0
            return

        self._pos -= self._velocity
        lo = float(self.verticalScrollBar().minimum())
        hi = float(self.verticalScrollBar().maximum())
        self._pos = max(lo, min(hi, self._pos))

        self.verticalScrollBar().setValue(int(round(self._pos)))

        if self._pos <= lo or self._pos >= hi:
            self._ticker.stop()
            self._velocity = 0.0
            return

        self._velocity *= self._FRICTION

    def scrollContentsBy(self, dx, dy):
        super().scrollContentsBy(dx, dy)
        if not self._ticker.isActive():
            self._pos = float(self.verticalScrollBar().value())


class ContentFitScrollArea(SmoothScrollArea):
    def __init__(self, min_visible_height: int, parent=None):
        super().__init__(parent)
        self._min_visible_height = min_visible_height

    def setWidget(self, widget):
        super().setWidget(widget)
        widget.installEventFilter(self)

    def eventFilter(self, obj, event):
        if obj is self.widget() and event.type() == QEvent.Type.LayoutRequest:
            self.updateGeometry()
        return super().eventFilter(obj, event)

    def sizeHint(self):
        return QSize(super().sizeHint().width(), self.widget().sizeHint().height())

    def minimumSizeHint(self):
        return QSize(super().minimumSizeHint().width(), min(self.sizeHint().height(), self._min_visible_height))


class SvgIconButton(QPushButton):
    def __init__(self, svg_path: str, size: int = 20,
                 normal_color: str = "#00D5FF", hover_color: str = "#090D14",
                 hover_bg: str = "#00D5FF", bg_color: Optional[str] = None,
                 bg_hover_color: Optional[str] = None,
                 parent=None):
        super().__init__(parent)
        self._svg_path = svg_path
        self._icon_size = size
        self._normal_color = QColor(normal_color)
        self._hover_color  = QColor(hover_color)
        self._hover_bg     = QColor(hover_bg)
        self._bg_color = QColor(bg_color) if bg_color else None
        self._bg_hover_color = QColor(bg_hover_color) if bg_hover_color else self._bg_color
        self._hovered = False
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self._px_normal = self._render(normal_color)
        self._px_hover  = self._render(hover_color)

    def _render(self, tint: str) -> QPixmap:
        hi = self._icon_size * 3
        px = QPixmap(hi, hi)
        px.fill(Qt.GlobalColor.transparent)
        if os.path.exists(self._svg_path):
            p = QPainter(px)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            QSvgRenderer(self._svg_path).render(p)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
            p.fillRect(px.rect(), QColor(tint))
            p.end()
        return px

    def enterEvent(self, e):
        self._hovered = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hovered = False
        self.update()
        super().leaveEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self._bg_color is not None:
            fill = self._bg_hover_color if (self._hovered and self.isEnabled()) else self._bg_color
            p.setBrush(QBrush(fill))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(QRectF(self.rect()), R_MD, R_MD)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r = self.rect()
        px = self._px_hover if (self._hovered and self.isEnabled()) else self._px_normal
        s = self._icon_size
        x = (r.width()  - s) // 2
        y = (r.height() - s) // 2
        p.drawPixmap(x, y, s, s, px)
        p.end()


class CompactLineEdit(QLineEdit):
    def minimumSizeHint(self):
        hint = super().minimumSizeHint()
        return hint.__class__(0, hint.height())
