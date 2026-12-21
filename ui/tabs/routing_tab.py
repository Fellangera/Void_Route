from __future__ import annotations

import os

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLineEdit,
    QScrollArea,
    QVBoxLayout,
)

from ..i18n import mark_tooltip
from ..theme import (
    ACCENT,
    ACCENT_DIM,
    ON_ACCENT,
)
from ..widgets.controls import SvgIconButton
from ..widgets.segmented import SegmentedControl
from ..widgets.surfaces import (
    BUTTON_HEIGHT,
    caption_label,
    category_label,
    new_page,
    padded_card,
    page_header,
)
from ..widgets.tags_input import TagsInputWidget

SEGMENT_HEIGHT = 44


def build_page_routing(win) -> QScrollArea:
    scroll, lay = new_page()
    lay.addLayout(page_header("routing.title"))

    tunnel_card, tunnel_lay = padded_card()
    tunnel_lay.addWidget(category_label("routing.tunnel.title"))
    tunnel_lay.addWidget(caption_label("routing.tunnel.desc"))
    saved_mode = win.state.routing.get("tunnel_mode", "split")
    win.seg_tunnel = SegmentedControl(
        [("split", "routing.tunnel.split"), ("full", "routing.tunnel.full")],
        saved_mode, height=SEGMENT_HEIGHT, font_px=14, stretch=True,
    )
    win.seg_tunnel.changed.connect(win._on_routing_changed)
    tunnel_lay.addWidget(win.seg_tunnel)
    lay.addWidget(tunnel_card)

    domains_card, domains_lay = padded_card()
    domains_lay.addWidget(category_label("routing.domains.title"))
    win.tags_domains_input, win.tags_domains = _tag_editor(
        win, domains_lay, domains_card, "example.com, netflix.com...", win._on_routing_changed,
    )
    lay.addWidget(domains_card)

    apps_card, apps_lay = padded_card()
    apps_lay.addWidget(category_label("routing.apps.title"))
    win.tags_procs_input, win.tags_procs = _tag_editor(
        win, apps_lay, apps_card, "chrome.exe, telegram.exe...", win._on_routing_changed, picker=True,
    )
    lay.addWidget(apps_card)

    bypass_card, bypass_lay = padded_card()
    bypass_lay.addWidget(category_label("routing.bypass.title"))
    bypass_lay.addWidget(caption_label("routing.bypass.desc"))
    win.tags_direct_input, win.tags_direct = _tag_editor(
        win, bypass_lay, bypass_card, "2ip.ru, gosuslugi.ru, .ru ...", win._on_direct_changed,
    )
    lay.addWidget(bypass_card)

    lay.addStretch()
    return scroll


def _tag_editor(win, card_lay: QVBoxLayout, card, placeholder: str, on_changed, picker: bool = False):
    row = QHBoxLayout()
    row.setSpacing(10)
    field = QLineEdit()
    field.setPlaceholderText(placeholder)
    field.setFixedHeight(BUTTON_HEIGHT)
    field.setStyleSheet(win._input_style())
    row.addWidget(field, 1)
    if picker:
        pick_btn = _square_button(win, "apps.svg", 20)
        mark_tooltip(pick_btn, "routing.picker.tooltip")
        pick_btn.clicked.connect(win._pick_apps_for_routing)
        row.addWidget(pick_btn)
    add_btn = _square_button(win, "plus.svg", 22)
    mark_tooltip(add_btn, "routing.add_button")
    row.addWidget(add_btn)
    card_lay.addLayout(row)

    tags = TagsInputWidget("", parent=card)
    tags.input.hide()
    tags.add_button.hide()
    tags.changed.connect(on_changed)
    card_lay.addWidget(tags)

    add_btn.clicked.connect(lambda: win._add_to_tags(tags, field))
    field.returnPressed.connect(lambda: win._add_to_tags(tags, field))
    return field, tags


def _square_button(win, icon_name: str, icon_size: int) -> SvgIconButton:
    btn = SvgIconButton(
        os.path.join(win.base_dir, "icons", icon_name), size=icon_size,
        normal_color=ON_ACCENT, hover_color=ON_ACCENT,
        bg_color=ACCENT, bg_hover_color=ACCENT_DIM,
    )
    btn.setFixedSize(BUTTON_HEIGHT, BUTTON_HEIGHT)
    btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
    return btn
