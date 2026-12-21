from __future__ import annotations

import os

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ..i18n import tr
from ..shell.tab_ids import TAB_SUBSCRIPTIONS
from ..theme import ACCENT, TEXT_MID, THEME
from ..widgets.hero import HeroCard, PowerButton, StatusDot
from ..widgets.pixmaps import render_svg_icon
from ..widgets.stat_cards import ServerSummaryCard, SpeedCard, TrafficCard
from ..widgets.surfaces import PAGE_MARGINS

HERO_MIN_HEIGHT = 196
SERVER_CARD_HEIGHT = 92
STATS_HEIGHT = 140
STATS_SPLIT = (11, 9)
CHIP_BG = "rgba(18, 10, 44, 0.58)" if THEME == "dark" else "rgba(255, 255, 255, 0.66)"


def _mode_chip(win, icons_dir: str) -> QFrame:
    chip = QFrame()
    chip.setObjectName("ModeChip")
    chip.setFixedHeight(30)
    chip.setStyleSheet(f"""
        QFrame#ModeChip {{ background: {CHIP_BG}; border: none; border-radius: 15px; }}
        QLabel {{ background: transparent; border: none; }}
    """)
    chip_lay = QHBoxLayout(chip)
    chip_lay.setContentsMargins(12, 0, 16, 0)
    chip_lay.setSpacing(8)
    icon = QLabel()
    icon.setFixedSize(16, 16)
    icon.setPixmap(render_svg_icon(
        os.path.join(icons_dir, "shield.svg"), 16, ACCENT, device_pixel_ratio=win.devicePixelRatioF(),
    ))
    chip_lay.addWidget(icon)
    win.lbl_mode = QLabel(tr("mode.full_tunnel_empty"))
    win.lbl_mode.setStyleSheet("font-size: 12px; font-weight: 600;")
    chip_lay.addWidget(win.lbl_mode)
    return chip


def _status_block(win) -> QVBoxLayout:
    block = QVBoxLayout()
    block.setSpacing(2)

    row = QHBoxLayout()
    row.setSpacing(12)
    win._status_dot = StatusDot(TEXT_MID)
    row.addWidget(win._status_dot, 0, Qt.AlignmentFlag.AlignVCenter)
    win.lbl_state = QLabel(tr("status.not_connected"))
    row.addWidget(win.lbl_state, 0, Qt.AlignmentFlag.AlignVCenter)
    row.addStretch(1)
    block.addLayout(row)

    win.lbl_uptime = QLabel("")
    win.lbl_uptime.setStyleSheet(f"color: {ACCENT}; font-size: 22px; font-weight: 500; padding-left: 28px;")
    win.lbl_uptime.hide()
    block.addWidget(win.lbl_uptime)
    return block


def build_page_home(win) -> QWidget:
    icons_dir = os.path.join(win.base_dir, "icons")

    page = QWidget()
    page.setStyleSheet("background: transparent;")
    lay = QVBoxLayout(page)
    lay.setContentsMargins(*PAGE_MARGINS)
    lay.setSpacing(16)

    hero = HeroCard(win.state.hero_scene)
    hero.setMinimumHeight(HERO_MIN_HEIGHT)
    hero_lay = QHBoxLayout(hero)
    hero_lay.setContentsMargins(32, 22, 36, 26)
    hero_lay.setSpacing(24)

    left = QVBoxLayout()
    left.setSpacing(0)
    left.addWidget(_mode_chip(win, icons_dir), 0, Qt.AlignmentFlag.AlignLeft)
    left.addStretch(1)
    left.addLayout(_status_block(win))
    hero_lay.addLayout(left, 1)

    win.btn_power = PowerButton(icons_dir)
    win.btn_power.clicked.connect(win._toggle_vpn)
    win.btn_power.stateChanged.connect(hero.set_state)
    hero_lay.addWidget(win.btn_power, 0, Qt.AlignmentFlag.AlignVCenter)
    lay.addWidget(hero, 1)

    win.server_summary = ServerSummaryCard(icons_dir)
    win.server_summary.setFixedHeight(SERVER_CARD_HEIGHT)
    win.server_summary.clicked.connect(lambda: win._goto_tab(TAB_SUBSCRIPTIONS))
    lay.addWidget(win.server_summary)

    stats = QHBoxLayout()
    stats.setSpacing(16)
    win.speed_card = SpeedCard()
    win.traffic_card = TrafficCard()
    for card, stretch in zip((win.speed_card, win.traffic_card), STATS_SPLIT):
        card.setFixedHeight(STATS_HEIGHT)
        stats.addWidget(card, stretch)
    lay.addLayout(stats)

    win._show_state(win._conn_state)
    return page
