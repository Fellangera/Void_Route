from __future__ import annotations

from PyQt6.QtCore import QRectF, QSize
from PyQt6.QtGui import QIcon, QPainter
from PyQt6.QtWidgets import QWidget


class LogoMark(QWidget):
    def __init__(self, icon_path: str, size: int = 36, parent=None):
        super().__init__(parent)
        self._icon = QIcon(icon_path)
        self.setFixedSize(size, size)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        dpr = self.devicePixelRatioF()
        pixmap = self._icon.pixmap(QSize(round(self.width() * dpr), round(self.height() * dpr)))
        pixmap.setDevicePixelRatio(dpr)
        p.drawPixmap(QRectF(self.rect()).toRect(), pixmap)
