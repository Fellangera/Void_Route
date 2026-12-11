from __future__ import annotations

import os

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QIcon, QMouseEvent

from ..theme import BG, BORDER, R_WINDOW, TEXT_MID, TITLEBAR_H
from ..widgets.pixmaps import render_svg_icon


class FrameMixin:
    def _apply_chrome_radius(self):
        radius = 0 if self.isMaximized() else R_WINDOW
        self._root.setStyleSheet(f"""
            #root {{
                background: {BG};
                border: 1px solid {BORDER};
                border-radius: {radius}px;
            }}
        """)
        self._titlebar_widget.setStyleSheet("#TitleBar { background: transparent; border: none; }")
        self._sidebar_widget.setStyleSheet("#Sidebar { background: transparent; border: none; }")

    def _toggle_maximize(self):
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()
        self._apply_chrome_radius()
        self._update_maximize_icon()

    def _update_maximize_icon(self):
        icons_dir = os.path.join(self.base_dir, "icons")
        name = "window_restore.svg" if self.isMaximized() else "window_maximize.svg"
        path = os.path.join(icons_dir, name)
        if os.path.exists(path):
            self._btn_maximize.setIcon(
                QIcon(render_svg_icon(path, 13, TEXT_MID, device_pixel_ratio=self.devicePixelRatioF()))
            )

    def _edge_at(self, y: int) -> str:
        if y <= self._EDGE_PX:
            return "top"
        if y >= self.height() - self._EDGE_PX:
            return "bottom"
        return ""

    def mousePressEvent(self, e: QMouseEvent):
        if e.button() == Qt.MouseButton.LeftButton:
            y = int(e.position().y())
            edge = self._edge_at(y)
            if edge:
                self._resize_edge = edge
                self._resize_start_global = e.globalPosition().toPoint()
                self._resize_start_geom = self.geometry()
                self._drag_pos = QPoint()
            elif y < TITLEBAR_H:
                self._resize_edge = ""
                if self.isMaximized():
                    cursor = e.globalPosition().toPoint()
                    ratio_x = cursor.x() / max(self.width(), 1)
                    self.showNormal()
                    self._apply_chrome_radius()
                    self._update_maximize_icon()
                    self.move(cursor.x() - int(self.width() * ratio_x), 0)
                self._drag_pos = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
            else:
                self._resize_edge = ""

    def mouseMoveEvent(self, e: QMouseEvent):
        y = int(e.position().y())
        edge = self._edge_at(y)
        if edge:
            self.setCursor(Qt.CursorShape.SizeVerCursor)
        elif y < TITLEBAR_H:
            self.setCursor(Qt.CursorShape.SizeAllCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)

        if e.buttons() == Qt.MouseButton.LeftButton:
            if self._resize_edge:
                delta = e.globalPosition().toPoint() - self._resize_start_global
                g = self._resize_start_geom
                min_h = self.minimumHeight()
                if self._resize_edge == "bottom":
                    new_h = max(min_h, g.height() + delta.y())
                    self.setGeometry(g.x(), g.y(), g.width(), new_h)
                else:
                    new_h = max(min_h, g.height() - delta.y())
                    new_y = g.y() + g.height() - new_h
                    self.setGeometry(g.x(), new_y, g.width(), new_h)
            elif not self._drag_pos.isNull():
                self.move(e.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, e):
        self._drag_pos = QPoint()
        self._resize_edge = ""
        self.setCursor(Qt.CursorShape.ArrowCursor)
