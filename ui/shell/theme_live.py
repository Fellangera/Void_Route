from __future__ import annotations

import importlib
import sys

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, Qt
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import QGraphicsOpacityEffect, QLabel, QToolTip

from .. import theme
from ..widgets.workers import disconnect_signals

THEME_FADE_MS = 220


class ThemeLiveMixin:
    def _on_theme_toggled(self, theme_name: str):
        if theme_name == self.state.theme:
            return
        self.state.theme = theme_name
        self._apply_theme_live()

    def _on_accent_chosen(self, accent: str):
        if accent == self.state.accent:
            return
        self.state.accent = accent
        self._apply_theme_live()

    def _on_scene_chosen(self, mode: str):
        if mode == self.state.hero_scene:
            return
        self.state.hero_scene = mode
        self._apply_theme_live()

    def _watch_windows_theme(self):
        QGuiApplication.styleHints().colorSchemeChanged.connect(self._on_windows_theme_changed)

    def _on_windows_theme_changed(self, *_):
        if self.state.theme == "system" and theme.resolve_theme("system") != theme.THEME:
            self._apply_theme_live()

    def _snapshot_overlay(self) -> QLabel:
        overlay = QLabel(self)
        overlay.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        overlay.setPixmap(self.grab())
        overlay.setGeometry(self.rect())
        overlay.show()
        return overlay

    def _fade_out_overlay(self, overlay: QLabel):
        overlay.raise_()
        effect = QGraphicsOpacityEffect(overlay)
        overlay.setGraphicsEffect(effect)
        fade = QPropertyAnimation(effect, b"opacity", overlay)
        fade.setDuration(THEME_FADE_MS)
        fade.setStartValue(1.0)
        fade.setEndValue(0.0)
        fade.setEasingCurve(QEasingCurve.Type.InOutQuad)
        fade.finished.connect(overlay.deleteLater)
        fade.start()

    def _reload_themed_modules(self):
        importlib.reload(theme)
        palette = {name for name in vars(theme) if name.isupper()}
        for name, module in list(sys.modules.items()):
            if name.startswith("ui.") and name != "ui.theme" and palette & vars(module).keys():
                importlib.reload(module)

    def _apply_theme_live(self):
        overlay = self._snapshot_overlay()
        self._reload_themed_modules()
        QToolTip.setPalette(theme.tooltip_palette())
        self._health_timer.stop()
        self._speed_timer.stop()
        for worker in list(self._fetch_threads.values()):
            if worker.isRunning():
                disconnect_signals(worker, worker.done, worker.fail)

        current_tab = self.stack.currentIndex()
        old_central = self.takeCentralWidget()
        old_nav_group = self._nav_group

        self.setUpdatesEnabled(False)
        try:
            self.setStyleSheet(theme.full_qss())
            self._setup_ui()

            if old_central is not None:
                old_central.deleteLater()
            old_nav_group.deleteLater()

            self.stack.setCurrentIndex(current_tab)
            self._update_nav(current_tab)
            self._update_maximize_icon()

            self._rebuild_subscription_cards()
            self._hydrate_routing_ui()
            self._resync_connection_ui()
            self._resync_tgws_ui()
            self._resync_zapret_ui()
            if self._tray is not None:
                self._tray.retheme()
        finally:
            self.setUpdatesEnabled(True)

        self._fade_out_overlay(overlay)
        self._health_timer.start()
        self._speed_timer.start()
