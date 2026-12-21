from __future__ import annotations

import os

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QCursor, QIcon
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from common.version import __version__

from ..theme import (
    ACCENT_GLOW,
    ERROR_CONTAINER,
    GUTTER,
    ON_ERROR_CONTAINER,
    TEXT,
    TEXT_MID,
    TITLEBAR_H,
)
from ..widgets.chrome_helpers import install_hover_icon_swap, no_subpixel_aa
from ..widgets.logo import LogoMark
from ..widgets.nav_button import PAD_X as NAV_PAD_X
from ..widgets.pixmaps import render_svg_icon

WINDOW_BUTTON = 38
BRAND_LOGO = 36
BRAND_TEXT_GAP = 12
WINDOW_ICON = 14


class TitlebarMixin:
    def _build_titlebar(self):
        bar = QWidget()
        bar.setObjectName("TitleBar")
        bar.setFixedHeight(TITLEBAR_H)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(0, 0, GUTTER, 0)
        lay.setSpacing(0)

        lay.addSpacing(GUTTER + NAV_PAD_X)
        lay.addWidget(LogoMark(os.path.join(self.base_dir, "icon.ico"), BRAND_LOGO), 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addSpacing(BRAND_TEXT_GAP)

        brand_text = QVBoxLayout()
        brand_text.setContentsMargins(0, 0, 0, 0)
        brand_text.setSpacing(0)
        brand_text.addStretch(1)
        title = QLabel("VoidRoute")
        title.setStyleSheet(f"color: {TEXT}; font-size: 20px; font-weight: 700; background: transparent; border: none;")
        no_subpixel_aa(title)
        brand_text.addWidget(title)
        version = QLabel(f"v{__version__}")
        version.setStyleSheet(f"color: {TEXT_MID}; font-size: 12px; font-weight: 500; background: transparent; border: none;")
        no_subpixel_aa(version)
        brand_text.addWidget(version)
        brand_text.addStretch(1)
        lay.addLayout(brand_text)
        lay.addStretch(1)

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
