from __future__ import annotations

import logging
import os
import threading
import xml.etree.ElementTree as ET
from typing import Optional

from PyQt6.QtCore import QByteArray, QObject, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtSvg import QSvgRenderer

logger = logging.getLogger("VoidRoute")


def flag_chip_pixmap(
    w: int, h: int, device_pixel_ratio: float, border_color: str,
    source: Optional[QPixmap] = None, fill_color: Optional[str] = None,
    text: Optional[str] = None, text_color: Optional[str] = None,
) -> QPixmap:
    dpr = max(float(device_pixel_ratio), 1.0)
    W, H = max(1, round(w * dpr)), max(1, round(h * dpr))
    px = QPixmap(W, H)
    px.fill(Qt.GlobalColor.transparent)

    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    radius = 5 * dpr
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, W, H), radius, radius)
    p.setClipPath(clip)

    if fill_color:
        p.fillRect(px.rect(), QColor(fill_color))

    if source is not None and not source.isNull():
        scaled = source.scaled(
            W, H, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        p.drawPixmap((W - scaled.width()) // 2, (H - scaled.height()) // 2, scaled)

    if text:
        p.setPen(QColor(text_color or "#FFFFFF"))
        font = QFont("Segoe UI", round(6 * dpr), QFont.Weight.DemiBold)
        p.setFont(font)
        p.drawText(px.rect(), Qt.AlignmentFlag.AlignCenter, text)

    p.setClipping(False)
    border_w = max(1.0, 1.4 * dpr)
    pen = QPen(QColor(border_color))
    pen.setWidthF(border_w)
    p.setPen(pen)
    inset = border_w / 2
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(QRectF(inset, inset, W - border_w, H - border_w), radius - inset, radius - inset)
    p.end()

    px.setDevicePixelRatio(dpr)
    return px


class FlagCache(QObject):
    _instance = None
    _RENDER_SCALE = 2.0
    loaded = pyqtSignal()

    @classmethod
    def instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        super().__init__()
        self._sprite_path: str = ""
        self._symbols: dict[str, tuple[str, str]] = {}
        self._pixmaps: dict[str, QPixmap] = {}
        self._loading = False
        self._load_thread: Optional[threading.Thread] = None

    def init_dir(self, base_dir: str):
        sprite_path = os.path.join(base_dir, "icons", "flags-sprite.svg")
        if self._loading or (self._symbols and sprite_path == self._sprite_path):
            return
        self._sprite_path = sprite_path
        self._loading = True
        self._load_thread = threading.Thread(target=self._load_sprite, daemon=True)
        self._load_thread.start()

    def _load_sprite(self):
        symbols: dict[str, tuple[str, str]] = {}
        try:
            if not self._sprite_path or not os.path.isfile(self._sprite_path):
                logger.warning(f"Flag sprite not found: {self._sprite_path}")
                return
            tree = ET.parse(self._sprite_path)
            root = tree.getroot()
            ns = "{http://www.w3.org/2000/svg}"
            for sym in root.findall(f"{ns}symbol"):
                sym_id = sym.get("id", "")
                if not sym_id.startswith("flag-"):
                    continue
                code = sym_id[len("flag-"):].lower()
                if code in symbols:
                    continue
                view_box = sym.get("viewBox")
                inner = "".join(ET.tostring(c, encoding="unicode") for c in sym)
                symbols[code] = (view_box, inner)
            logger.info(f"Loaded {len(symbols)} flags from sprite")
        except Exception as e:
            logger.error(f"Could not parse flag sprite: {e}")
        finally:
            if symbols:
                self._symbols = symbols
            self._loading = False
            self.loaded.emit()

    def get(self, code: str) -> Optional[QPixmap]:
        code = code.lower()
        if code in self._pixmaps:
            return self._pixmaps[code]

        sym = self._symbols.get(code)
        if not sym:
            return None

        view_box, inner = sym
        svg_doc = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view_box}">{inner}</svg>'
        renderer = QSvgRenderer(QByteArray(svg_doc.encode("utf-8")))
        if not renderer.isValid():
            return None

        _, _, vb_w, vb_h = (float(v) for v in view_box.split())
        w = max(1, round(vb_w * self._RENDER_SCALE))
        h = max(1, round(vb_h * self._RENDER_SCALE))

        px = QPixmap(w, h)
        px.fill(Qt.GlobalColor.transparent)
        p = QPainter(px)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        renderer.render(p)
        p.end()

        self._pixmaps[code] = px
        return px
