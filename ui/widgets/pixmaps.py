from __future__ import annotations

from typing import Optional

import qrcode
from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPixmap
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import QApplication


def screen_device_pixel_ratio() -> float:
    return float(QApplication.primaryScreen().devicePixelRatio())


svg_icon_cache: dict[tuple, QPixmap] = {}


def render_svg_icon(
    svg_path: str,
    size: int,
    color: Optional[str] = None,
    device_pixel_ratio: float = 1.0,
    supersample: int = 2,
) -> QPixmap:
    dpr = max(float(device_pixel_ratio), 1.0)
    key = (svg_path, size, color, dpr, supersample)
    cached = svg_icon_cache.get(key)
    if cached is not None:
        return cached

    physical = max(1, round(size * dpr))
    render_size = physical * max(1, int(supersample))

    buf = QPixmap(render_size, render_size)
    buf.fill(Qt.GlobalColor.transparent)
    painter = QPainter(buf)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(svg_path).render(painter, QRectF(0, 0, render_size, render_size))
    if color:
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        painter.fillRect(buf.rect(), QColor(color))
    painter.end()

    result = buf.scaled(
        physical, physical,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    result.setDevicePixelRatio(dpr)
    svg_icon_cache[key] = result
    return result


def render_qr_pixmap(data: str, max_size: int = 260, border: int = 2, device_pixel_ratio: float = 1.0, min_module_px: int = 4) -> Optional[QPixmap]:
    qr = qrcode.QRCode(border=border, error_correction=qrcode.constants.ERROR_CORRECT_M)
    qr.add_data(data)
    try:
        qr.make(fit=True)
    except qrcode.exceptions.DataOverflowError:
        return None
    matrix = qr.get_matrix()
    modules = len(matrix)

    dpr = max(float(device_pixel_ratio), 1.0)
    box_size = max_size // modules
    if box_size < min_module_px:
        return None
    px_per_module = max(1, round(box_size * dpr))
    side = modules * px_per_module

    buf = QPixmap(side, side)
    buf.fill(QColor("#FFFFFF"))
    painter = QPainter(buf)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#000000"))
    for y, row in enumerate(matrix):
        for x, dark in enumerate(row):
            if dark:
                painter.drawRect(x * px_per_module, y * px_per_module, px_per_module, px_per_module)
    painter.end()
    buf.setDevicePixelRatio(dpr)
    return buf


def scale_pixmap_for_display(px: QPixmap, w: int, h: int, device_pixel_ratio: float = 1.0) -> QPixmap:
    dpr = max(float(device_pixel_ratio), 1.0)
    result = px.scaled(
        max(1, round(w * dpr)), max(1, round(h * dpr)),
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    result.setDevicePixelRatio(dpr)
    return result


badge_pixmap_cache: dict[tuple, QPixmap] = {}


def badge_pixmap(text: str, bg: str, fg: str, dpr: float) -> QPixmap:
    scale = max(float(dpr), 1.0)
    key = (text, bg, fg, scale)
    cached = badge_pixmap_cache.get(key)
    if cached is not None:
        return cached

    font = QFont("Segoe UI", round(8 * scale), QFont.Weight.DemiBold)
    fm = QFontMetrics(font)
    pad_x = round(7 * scale)
    pad_y = round(3 * scale)
    text_w = fm.horizontalAdvance(text)
    text_h = fm.ascent() + fm.descent()
    w = max(1, text_w + pad_x * 2)
    h = max(1, text_h + pad_y * 2)
    px = QPixmap(w, h)
    px.fill(Qt.GlobalColor.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(bg))
    p.drawRoundedRect(QRectF(0, 0, w, h), 6 * scale, 6 * scale)
    p.setFont(font)
    p.setPen(QColor(fg))
    p.drawText(px.rect(), Qt.AlignmentFlag.AlignCenter, text)
    p.end()
    px.setDevicePixelRatio(scale)
    badge_pixmap_cache[key] = px
    return px
