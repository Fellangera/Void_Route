from __future__ import annotations

import threading

from PyQt6.QtCore import QPoint
from PyQt6.QtWidgets import QApplication

from core.network import killswitch

from ..widgets.workers import CallbackWorker, ServerPingWorker


class LifecycleMixin:
    def _bring_to_front(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _quit_app(self):
        self._save_window_geometry()
        self._health_timer.stop()
        self._stop_ping_worker()
        for worker in self.findChildren(ServerPingWorker):
            worker.wait(3000)
        if self._tray:
            self._tray.hide()
        if self._tgws_running:
            self._tgws_stop()
        self._zapret_shutdown()
        if self._dnsleak_cancel:
            self._dnsleak_cancel.set()
        manager = self.manager
        def _do_stop():
            if manager.is_running:
                manager.stop()
        t = threading.Thread(target=_do_stop, daemon=True)
        t.start()
        t.join(timeout=2.0)
        killswitch.disable()
        CallbackWorker.wait_all(300)
        QApplication.quit()

    def _restore_window_geometry(self):
        saved = self.state.window_geometry or {}
        w = saved.get("width")
        h = saved.get("height")
        if isinstance(w, int) and isinstance(h, int) and w > 0 and h > 0:
            self.resize(max(700, w), max(520, h))
        x, y = saved.get("x"), saved.get("y")
        if isinstance(x, int) and isinstance(y, int):
            pt = QPoint(x, y)
            if QApplication.screenAt(pt) is not None:
                self.move(pt)
        self._pending_restore_maximized = bool(saved.get("maximized", False))

    def showEvent(self, e):
        super().showEvent(e)
        if self._pending_restore_maximized:
            self._pending_restore_maximized = False
            self.showMaximized()
            self._apply_chrome_radius()
            self._update_maximize_icon()

    def _save_window_geometry(self):
        is_max = self.isMaximized()
        geom = self.normalGeometry() if is_max else self.geometry()
        self.state.window_geometry = {
            "x": geom.x(), "y": geom.y(),
            "width": geom.width(), "height": geom.height(),
            "maximized": is_max,
        }

    def closeEvent(self, e):
        self._save_window_geometry()
        e.ignore()
        self.hide()
