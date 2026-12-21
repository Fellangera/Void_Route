from __future__ import annotations

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPolygonF

from ..theme import ACCENT_NAME, palette
from .hero import FAR_RIDGE, MID_RIDGE, NEAR_RIDGE, SKY_STOPS, ridge_path, scene_for


def _lower_right_half(rect: QRectF) -> QPolygonF:
    return QPolygonF([
        QPointF(rect.right(), rect.top()),
        QPointF(rect.right(), rect.bottom()),
        QPointF(rect.left(), rect.bottom()),
    ])


def _paint_split(p: QPainter, rect: QRectF, first, second):
    first(p, rect)
    half = QPainterPath()
    half.addPolygon(_lower_right_half(rect))
    half.closeSubpath()
    p.save()
    p.setClipPath(half, Qt.ClipOperation.IntersectClip)
    second(p, rect)
    p.restore()


def _paint_mock(p: QPainter, rect: QRectF, mode: str):
    colors = palette(mode, ACCENT_NAME)
    p.setPen(QColor(0, 0, 0, 0))
    p.setBrush(QColor(colors["BG"]))
    p.drawRect(rect)

    side_w = rect.width() * 0.28
    p.setBrush(QColor(colors["PRIMARY_CONTAINER"]))
    p.drawRoundedRect(QRectF(rect.left() + 7, rect.top() + 13, side_w - 6, 10), 5, 5)
    muted = QColor(colors["TEXT_SEC"])
    muted.setAlpha(110)
    p.setBrush(muted)
    for i in range(3):
        p.drawRoundedRect(QRectF(rect.left() + 7, rect.top() + 30 + i * 13, side_w - 6 - (i % 2) * 8, 6), 3, 3)

    content_left = rect.left() + side_w + 10
    content_w = rect.right() - content_left - 7
    hero = QRectF(content_left, rect.top() + 8, content_w, rect.height() * 0.5)
    gradient = QLinearGradient(hero.topLeft(), hero.bottomRight())
    gradient.setColorAt(0.0, QColor(colors["PRIMARY_CONTAINER"]))
    gradient.setColorAt(1.0, QColor(colors["ACCENT"]))
    p.setBrush(gradient)
    p.drawRoundedRect(hero, 7, 7)
    p.setBrush(QColor(colors["BG_CARD"]))
    card_y = hero.bottom() + 6
    card_h = rect.bottom() - card_y - 7
    half = (content_w - 6) / 2
    p.drawRoundedRect(QRectF(content_left, card_y, half, card_h), 6, 6)
    p.drawRoundedRect(QRectF(content_left + half + 6, card_y, half, card_h), 6, 6)


def _paint_scene(p: QPainter, rect: QRectF, mode: str):
    scene = scene_for(mode)
    p.save()
    p.translate(rect.topLeft())
    w, h = rect.width(), rect.height()
    sky = QLinearGradient(0, 0, 0, h)
    for stop, color in zip(SKY_STOPS, scene["sky"]):
        sky.setColorAt(stop, color)
    p.fillRect(QRectF(0, 0, w, h), sky)
    p.setPen(QColor(0, 0, 0, 0))
    p.setBrush(scene["body"])
    p.drawEllipse(QPointF(w * 0.74, h * 0.28), h * 0.13, h * 0.13)
    p.fillPath(ridge_path(FAR_RIDGE, w, h), scene["far"])
    p.fillPath(ridge_path(MID_RIDGE, w, h), scene["mid"])
    p.fillPath(ridge_path(NEAR_RIDGE, w, h), scene["near"])
    p.restore()


def paint_theme_preview(p: QPainter, rect: QRectF, mode: str):
    if mode == "system":
        _paint_split(p, rect, lambda pp, r: _paint_mock(pp, r, "dark"), lambda pp, r: _paint_mock(pp, r, "light"))
    else:
        _paint_mock(p, rect, mode)


def paint_scene_preview(p: QPainter, rect: QRectF, mode: str):
    if mode == "auto":
        _paint_split(p, rect, lambda pp, r: _paint_scene(pp, r, "night"), lambda pp, r: _paint_scene(pp, r, "day"))
    else:
        _paint_scene(p, rect, mode)
