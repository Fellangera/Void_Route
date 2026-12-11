from __future__ import annotations

import os

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QCursor, QIcon
from PyQt6.QtWidgets import QHBoxLayout, QPushButton, QWidget

from ..i18n import mark_tooltip
from ..theme import ACCENT, BG_ELEVATED, BG_SURFACE, BORDER_LIT, TEXT, TEXT_SEC
from .pixmaps import render_svg_icon


class LanguageSwitcher(QWidget):
    changed = pyqtSignal(str)

    def __init__(self, initial: str = "ru", parent=None):
        super().__init__(parent)
        self._lang = initial if initial in ("ru", "en") else "ru"
        self.setObjectName("LangSwitcher")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            QWidget#LangSwitcher {{
                background: {BG_SURFACE};
                border: 1px solid {BORDER_LIT};
                border-radius: 7px;
            }}
        """)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(2)

        self._btn_ru = QPushButton("RU")
        self._btn_en = QPushButton("EN")
        for b in (self._btn_ru, self._btn_en):
            b.setFixedSize(36, 26)
            b.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            lay.addWidget(b)

        self._btn_ru.clicked.connect(lambda: self._set("ru"))
        self._btn_en.clicked.connect(lambda: self._set("en"))
        self._refresh_style()

    def _set(self, lang: str):
        if lang == self._lang:
            return
        self._lang = lang
        self._refresh_style()
        self.changed.emit(lang)

    def _refresh_style(self):
        active = f"""
            QPushButton {{
                background: {ACCENT}; color: #FFFFFF; border: none;
                border-radius: 5px; font-size: 11px; font-weight: 600;
            }}
        """
        inactive = f"""
            QPushButton {{
                background: transparent; color: {TEXT_SEC}; border: none;
                border-radius: 5px; font-size: 11px; font-weight: 600;
            }}
            QPushButton:hover {{ color: {TEXT}; }}
        """
        self._btn_ru.setStyleSheet(active if self._lang == "ru" else inactive)
        self._btn_en.setStyleSheet(active if self._lang == "en" else inactive)


class ThemeSwitcher(QWidget):
    changed = pyqtSignal(str)

    def __init__(self, base_dir: str, initial: str = "light", parent=None):
        super().__init__(parent)
        self._theme = initial if initial in ("light", "dark", "system") else "light"
        self._base_dir = base_dir
        self.setObjectName("ThemeSwitcher")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            QWidget#ThemeSwitcher {{
                background: {BG_SURFACE};
                border: 1px solid {BORDER_LIT};
                border-radius: 7px;
            }}
        """)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(2)

        self._btn_light = QPushButton()
        self._btn_system = QPushButton()
        self._btn_dark = QPushButton()
        icons_dir = os.path.join(base_dir, "icons")
        self._icon_sun = os.path.join(icons_dir, "sun.svg")
        self._icon_system = os.path.join(icons_dir, "system.svg")
        self._icon_moon = os.path.join(icons_dir, "moon.svg")
        for b in (self._btn_light, self._btn_system, self._btn_dark):
            b.setFixedSize(30, 26)
            b.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setIconSize(QSize(14, 14))
            lay.addWidget(b)

        self._btn_light.clicked.connect(lambda: self._set("light"))
        self._btn_system.clicked.connect(lambda: self._set("system"))
        self._btn_dark.clicked.connect(lambda: self._set("dark"))
        self._refresh_style()

    def _set(self, theme: str):
        if theme == self._theme:
            return
        self._theme = theme
        self._refresh_style()
        self.changed.emit(theme)

    def _refresh_style(self):
        active = f"""
            QPushButton {{
                background: {ACCENT}; border: none; border-radius: 5px;
            }}
        """
        inactive = """
            QPushButton {
                background: transparent; border: none; border-radius: 5px;
            }
        """
        self._btn_light.setStyleSheet(active if self._theme == "light" else inactive)
        self._btn_system.setStyleSheet(active if self._theme == "system" else inactive)
        self._btn_dark.setStyleSheet(active if self._theme == "dark" else inactive)

        sun_color = "#FFFFFF" if self._theme == "light" else TEXT_SEC
        system_color = "#FFFFFF" if self._theme == "system" else TEXT_SEC
        moon_color = "#FFFFFF" if self._theme == "dark" else TEXT_SEC
        if os.path.exists(self._icon_sun):
            self._btn_light.setIcon(QIcon(render_svg_icon(self._icon_sun, 14, sun_color, device_pixel_ratio=self.devicePixelRatioF())))
        if os.path.exists(self._icon_system):
            self._btn_system.setIcon(QIcon(render_svg_icon(self._icon_system, 14, system_color, device_pixel_ratio=self.devicePixelRatioF())))
        if os.path.exists(self._icon_moon):
            self._btn_dark.setIcon(QIcon(render_svg_icon(self._icon_moon, 14, moon_color, device_pixel_ratio=self.devicePixelRatioF())))


class PingSortSwitcher(QWidget):
    changed = pyqtSignal(str)

    MODES = (
        ("none", "sort_list.svg", "servers.sort.none"),
        ("fast", "sort_fast.svg", "servers.sort.fast"),
        ("slow", "sort_slow.svg", "servers.sort.slow"),
    )
    BUTTON_SIZE = 26

    def __init__(self, base_dir: str, initial: str = "none", parent=None):
        super().__init__(parent)
        self._mode = initial
        self._icons_dir = os.path.join(base_dir, "icons")
        self.setObjectName("PingSortSwitcher")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"""
            QWidget#PingSortSwitcher {{
                background: {BG_SURFACE};
                border: 1px solid {BORDER_LIT};
                border-radius: 15px;
            }}
        """)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(2)

        self._buttons = {}
        for mode, icon, tooltip_key in self.MODES:
            b = QPushButton()
            b.setFixedSize(self.BUTTON_SIZE, self.BUTTON_SIZE)
            b.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setIconSize(QSize(14, 14))
            mark_tooltip(b, tooltip_key)
            b.clicked.connect(lambda checked=False, m=mode: self._set(m))
            lay.addWidget(b)
            self._buttons[mode] = b
        self._refresh_style()

    def _set(self, mode: str):
        if mode == self._mode:
            return
        self._mode = mode
        self._refresh_style()
        self.changed.emit(mode)

    def _refresh_style(self):
        radius = self.BUTTON_SIZE // 2
        active = f"QPushButton {{ background: {ACCENT}; border: none; border-radius: {radius}px; }}"
        inactive = f"""
            QPushButton {{ background: transparent; border: none; border-radius: {radius}px; }}
            QPushButton:hover {{ background: {BG_ELEVATED}; }}
        """
        dpr = self.devicePixelRatioF()
        for mode, icon, _ in self.MODES:
            b = self._buttons[mode]
            selected = mode == self._mode
            b.setStyleSheet(active if selected else inactive)
            color = "#FFFFFF" if selected else TEXT_SEC
            b.setIcon(QIcon(render_svg_icon(os.path.join(self._icons_dir, icon), 14, color, device_pixel_ratio=dpr)))
