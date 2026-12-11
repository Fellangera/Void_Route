from __future__ import annotations

import os

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QCursor, QIcon
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from common.version import __version__

from ..i18n import tr
from ..theme import (
    ACCENT_GLOW,
    ERROR_CONTAINER,
    ON_ERROR_CONTAINER,
    ON_PRIMARY_CONTAINER,
    PRIMARY_CONTAINER,
    TEXT,
    TEXT_MID,
    TITLEBAR_H,
)
from ..widgets.chrome_helpers import install_hover_icon_swap, no_subpixel_aa
from ..widgets.dropdown import DropdownButton
from ..widgets.logo import LogoMark
from ..widgets.pixmaps import render_svg_icon
from ..widgets.text_metrics import lift_css

WINDOW_BUTTON = 38
WINDOW_ICON = 14


class TitlebarMixin:
    def _build_titlebar(self):
        bar = QWidget()
        bar.setObjectName("TitleBar")
        bar.setFixedHeight(TITLEBAR_H)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(30, 0, 18, 0)
        lay.setSpacing(0)

        lay.addWidget(LogoMark(os.path.join(self.base_dir, "icon.ico"), 40), 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addSpacing(12)

        title = QLabel("VoidRoute")
        title.setStyleSheet(f"color: {TEXT}; font-size: 22px; font-weight: 700; background: transparent; border: none;")
        no_subpixel_aa(title)
        lay.addWidget(title, 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addSpacing(14)

        version = QLabel(f"v{__version__}")
        version.setFixedHeight(28)
        version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        version.setStyleSheet(
            f"color: {ON_PRIMARY_CONTAINER}; background: {PRIMARY_CONTAINER}; border: none;"
            " border-radius: 14px; padding: 0 13px; font-size: 13px; font-weight: 600;"
            f" {lift_css(13)}"
        )
        no_subpixel_aa(version)
        lay.addWidget(version, 0, Qt.AlignmentFlag.AlignVCenter)

        lay.addStretch(1)

        self._lang_dropdown = DropdownButton(
            self.base_dir,
            [("ru", lambda: "RU", None), ("en", lambda: "EN", None)],
            self.state.language, show_label=True, tooltip_key="titlebar.language",
        )
        self._lang_dropdown.changed.connect(self._on_language_changed)
        lay.addWidget(self._lang_dropdown, 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addSpacing(8)

        self._theme_dropdown = DropdownButton(
            self.base_dir,
            [
                ("system", lambda: tr("theme.system"), "system.svg"),
                ("dark", lambda: tr("theme.dark"), "moon.svg"),
                ("light", lambda: tr("theme.light"), "sun.svg"),
            ],
            self.state.theme, show_label=False, tooltip_key="titlebar.theme",
        )
        self._theme_dropdown.changed.connect(self._on_theme_toggled)
        lay.addWidget(self._theme_dropdown, 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addSpacing(20)

        icons_dir = os.path.join(self.base_dir, "icons")
        dpr = self.devicePixelRatioF()
        for name, handler, is_close in (
            ("window_minimize.svg", self.showMinimized, False),
            ("window_maximize.svg", self._toggle_maximize, False),
            ("window_close.svg", self.close, True),
        ):
            btn = QPushButton()
            btn.setFixedSize(WINDOW_BUTTON, WINDOW_BUTTON)
            btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            btn.clicked.connect(handler)
            icon_path = os.path.join(icons_dir, name)
            hover_bg = ERROR_CONTAINER if is_close else ACCENT_GLOW
            hover_color = ON_ERROR_CONTAINER if is_close else TEXT
            icon_normal = render_svg_icon(icon_path, WINDOW_ICON, TEXT_MID, device_pixel_ratio=dpr)
            icon_hover = render_svg_icon(icon_path, WINDOW_ICON, hover_color, device_pixel_ratio=dpr)
            btn.setIcon(QIcon(icon_normal))
            install_hover_icon_swap(btn, icon_normal, icon_hover)
            btn.setIconSize(QSize(WINDOW_ICON, WINDOW_ICON))
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: transparent; border: none; border-radius: {WINDOW_BUTTON // 2}px;
                }}
                QPushButton:hover {{ background: {hover_bg}; }}
            """)
            if name == "window_maximize.svg":
                self._btn_maximize = btn
            lay.addWidget(btn)

        return bar
