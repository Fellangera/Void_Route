from __future__ import annotations

import os

from PyQt6.QtWidgets import QButtonGroup, QHBoxLayout, QVBoxLayout, QWidget

from tgwsproxy.proxy import __version__ as TGWS_VERSION
from zapret import __version__ as ZAPRET_VERSION

from ..i18n import mark_text, mark_tooltip
from ..theme import CONTENT_TOP, GUTTER, SIDEBAR_INSET, SIDEBAR_W
from ..widgets.nav_button import NAV_GAP, NavButton, SquareIconButton
from .tab_ids import (
    TAB_CUSTOMIZATION,
    TAB_HOME,
    TAB_ROUTING,
    TAB_SETTINGS,
    TAB_SUBSCRIPTIONS,
    TAB_TGWS,
    TAB_ZAPRET,
)

NAV_ITEMS = (
    (TAB_HOME, "nav.home", "home.svg", ""),
    (TAB_SUBSCRIPTIONS, "nav.servers", "tab_servers.svg", ""),
    (TAB_ROUTING, "nav.routing", "tab_routing.svg", ""),
    (TAB_TGWS, "nav.tgws", "tab_tgwsproxy.svg", f"v{TGWS_VERSION}"),
    (TAB_ZAPRET, "nav.zapret", "tab_zapret.svg", f"v{ZAPRET_VERSION}"),
)


class SidebarMixin:
    def _build_sidebar(self):
        icons_dir = os.path.join(self.base_dir, "icons")

        sidebar = QWidget()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(SIDEBAR_W)
        lay = QVBoxLayout(sidebar)
        lay.setContentsMargins(GUTTER, CONTENT_TOP, SIDEBAR_INSET, GUTTER)
        lay.setSpacing(NAV_GAP)

        self._nav_btns = [None] * (TAB_CUSTOMIZATION + 1)
        for tab, text_key, icon_name, badge in NAV_ITEMS:
            btn = NavButton(os.path.join(icons_dir, icon_name), badge)
            mark_text(btn, text_key)
            self._nav_btns[tab] = btn
            lay.addWidget(btn)
        lay.addStretch(1)

        customization_btn = SquareIconButton(os.path.join(icons_dir, "tab_customization.svg"), checkable=True)
        mark_tooltip(customization_btn, "nav.customization")
        self._nav_btns[TAB_CUSTOMIZATION] = customization_btn
        customization_row = QHBoxLayout()
        customization_row.addStretch(1)
        customization_row.addWidget(customization_btn)
        lay.addLayout(customization_row)

        bottom = QHBoxLayout()
        bottom.setSpacing(NAV_GAP)
        settings_btn = NavButton(os.path.join(icons_dir, "tab_settings.svg"), tile=True)
        mark_text(settings_btn, "nav.settings")
        self._nav_btns[TAB_SETTINGS] = settings_btn
        bottom.addWidget(settings_btn, 1)

        info_btn = SquareIconButton(os.path.join(icons_dir, "info.svg"))
        mark_tooltip(info_btn, "settings.about.title")
        info_btn.clicked.connect(self._show_about)
        bottom.addWidget(info_btn)
        lay.addLayout(bottom)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        for tab, btn in enumerate(self._nav_btns):
            self._nav_group.addButton(btn)
            btn.clicked.connect(lambda _checked=False, t=tab: self._goto_tab(t))

        self._nav_btns[TAB_HOME].setChecked(True)
        return sidebar

    def _goto_tab(self, idx: int):
        self.stack.setCurrentIndex(idx)
        self._update_nav(idx)

    def _update_nav(self, idx: int):
        for i, btn in enumerate(self._nav_btns):
            btn.setChecked(i == idx)
