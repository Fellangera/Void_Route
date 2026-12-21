from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..i18n import mark_text, mark_tooltip, tr
from ..theme import ACCENT, ERROR, TEXT, TEXT_MID, TEXT_SEC
from ..widgets.controls import CompactLineEdit, ToggleSwitch
from ..widgets.segmented import SegmentedControl
from ..widgets.strategy_card import StrategyCard
from ..widgets.surfaces import (
    AutoHideLabel,
    CARD_PAD,
    ICON_TILE,
    ListRow,
    caption_label,
    card,
    divider,
    make_button,
    new_page,
    padded_card,
    page_header,
    section_label,
    status_chip,
    status_label_qss,
    title_label,
)

SETTING_ROW_PAD_V = 12
FIELD_HEIGHT = 40


def _setting_row(win, lay: QVBoxLayout, icon: str, key: str, widget: QWidget, last: bool = False):
    row = QWidget()
    row.setStyleSheet("background: transparent;")
    row_lay = QHBoxLayout(row)
    row_lay.setContentsMargins(CARD_PAD, SETTING_ROW_PAD_V, CARD_PAD, SETTING_ROW_PAD_V)
    row_lay.setSpacing(14)
    row_lay.addWidget(win._svg_icon_label(icon, 20, TEXT_MID))
    label = QLabel()
    mark_text(label, key)
    label.setStyleSheet(f"color: {TEXT}; font-size: 14px; font-weight: 600; border: none; background: transparent;")
    row_lay.addWidget(label, 1)
    row_lay.addWidget(widget)
    lay.addWidget(row)
    if not last:
        divider(lay)


def build_page_zapret(win) -> QScrollArea:
    scroll, lay = new_page()
    win._zapret_status_badge, win._zapret_status_dot, win._zapret_status_lbl = status_chip("zapret.status.stopped")
    lay.addLayout(page_header("zapret.title", win._zapret_status_badge))
    if not win._zapret_ready:
        lay.addWidget(_build_unavailable(win))

    body = QWidget()
    body.setStyleSheet("background: transparent;")
    body_lay = QVBoxLayout(body)
    body_lay.setContentsMargins(0, 0, 0, 0)
    body_lay.setSpacing(16)
    body_lay.addWidget(_build_control_card(win))
    body_lay.addWidget(_build_strategies_card(win))
    body_lay.addWidget(_build_settings_card(win))
    body_lay.addWidget(_build_service_card(win))
    body_lay.addWidget(_build_tools_card(win))
    body.setEnabled(win._zapret_ready)
    lay.addWidget(body)

    lay.addStretch()
    return scroll


def _build_unavailable(win) -> QFrame:
    frame, lay = padded_card()
    label = QLabel(tr("zapret.unavailable").format(reason=win._zapret_error))
    label.setWordWrap(True)
    label.setStyleSheet(f"color: {ERROR}; font-size: 13px; font-weight: 600; border: none; background: transparent;")
    lay.addWidget(label)
    return frame


def _build_control_card(win) -> QFrame:
    frame, lay = padded_card()
    win._zapret_toggle_btn = make_button("zapret.start_button", "filled", 48)
    win._zapret_toggle_btn.clicked.connect(win._zapret_toggle)
    lay.addWidget(win._zapret_toggle_btn)

    win._zapret_info_lbl = AutoHideLabel()
    win._zapret_info_lbl.hide()
    win._zapret_info_lbl.setStyleSheet(f"color: {TEXT_SEC}; font-size: 12px; border: none; background: transparent;")
    lay.addWidget(win._zapret_info_lbl)
    return frame


def _build_strategies_card(win) -> QFrame:
    frame, lay = card()
    win._zapret_cards = {}

    header = QWidget()
    header.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
    header.setStyleSheet("background: transparent;")
    header_lay = QHBoxLayout(header)
    header_lay.setContentsMargins(CARD_PAD, 14, CARD_PAD, 14)
    header_lay.setSpacing(16)
    header_lay.addWidget(win._svg_icon_box("bolt.svg", ICON_TILE, ACCENT))

    text = QVBoxLayout()
    text.setSpacing(2)
    text.addWidget(title_label("zapret.strategies.header"))
    win._zapret_strategy_lbl = QLabel()
    win._zapret_strategy_lbl.setStyleSheet(
        f"color: {ACCENT}; font-size: 12px; font-weight: 600; border: none; background: transparent;"
    )
    text.addWidget(win._zapret_strategy_lbl)
    header_lay.addLayout(text, 1)

    win._zapret_test_btn = make_button("zapret.strategies.test", "tonal", 36)
    win._zapret_test_btn.setMinimumWidth(92)
    mark_tooltip(win._zapret_test_btn, "zapret.strategies.test_tooltip")
    win._zapret_test_btn.clicked.connect(win._zapret_toggle_tests)
    header_lay.addWidget(win._zapret_test_btn)

    chevron = QLabel("▾")
    chevron.setStyleSheet(f"color: {TEXT_MID}; font-size: 14px; border: none; background: transparent;")
    header_lay.addWidget(chevron)
    lay.addWidget(header)

    body = QWidget()
    body.setStyleSheet("background: transparent;")
    body_lay = QVBoxLayout(body)
    body_lay.setContentsMargins(12, 0, 12, 14)
    body_lay.setSpacing(8)
    for name in win._zapret_strategies:
        strategy_card = StrategyCard(name, win._zapret_modes[name])
        strategy_card.selected.connect(win._zapret_select_strategy)
        body_lay.addWidget(strategy_card)
        win._zapret_cards[name] = strategy_card
    body.setVisible(False)
    lay.addWidget(body)

    def toggle(event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            body.setVisible(not body.isVisible())
            chevron.setText("▴" if body.isVisible() else "▾")

    header.mousePressEvent = toggle
    return frame


def _build_settings_card(win) -> QFrame:
    frame, lay = card()
    section_label(lay, "zapret.settings.header")
    settings = win._zapret_settings

    win._zapret_game_seg = SegmentedControl(
        [
            ("disabled", "zapret.game.off"),
            ("all", "zapret.game.all"),
            ("tcp", "zapret.game.tcp"),
            ("udp", "zapret.game.udp"),
        ],
        settings["game_filter"],
    )
    win._zapret_game_seg.changed.connect(win._zapret_on_game_filter)
    _setting_row(win, lay, "apps.svg", "zapret.game_filter.label", win._zapret_game_seg)

    ports = QWidget()
    ports.setStyleSheet("background: transparent;")
    ports_lay = QHBoxLayout(ports)
    ports_lay.setContentsMargins(CARD_PAD, SETTING_ROW_PAD_V, CARD_PAD, SETTING_ROW_PAD_V)
    ports_lay.setSpacing(12)
    win._zapret_tcp_ports = CompactLineEdit(settings["game_tcp_ports"])
    win._zapret_udp_ports = CompactLineEdit(settings["game_udp_ports"])
    for edit, key in (
        (win._zapret_tcp_ports, "zapret.game.ports_tcp"),
        (win._zapret_udp_ports, "zapret.game.ports_udp"),
    ):
        edit.setFixedHeight(FIELD_HEIGHT)
        edit.setMinimumWidth(0)
        edit.setStyleSheet(win._input_style())
        edit.editingFinished.connect(win._zapret_on_ports)
        ports_lay.addWidget(caption_label(key))
        ports_lay.addWidget(edit, 1)
    lay.addWidget(ports)
    divider(lay)

    win._zapret_ipset_seg = SegmentedControl(
        [
            ("none", "zapret.ipset.none"),
            ("loaded", "zapret.ipset.loaded"),
            ("any", "zapret.ipset.any"),
        ],
        settings["ipset_mode"],
    )
    mark_tooltip(win._zapret_ipset_seg, "zapret.ipset.tooltip")
    win._zapret_ipset_seg.changed.connect(win._zapret_on_ipset)
    _setting_row(win, lay, "network.svg", "zapret.ipset.label", win._zapret_ipset_seg)

    win._zapret_youtube_ws_seg = SegmentedControl(
        [
            ("disabled", "zapret.youtube_ws.off"),
            ("ws-fake", "zapret.youtube_ws.fake"),
            ("ws-disorder", "zapret.youtube_ws.disorder"),
            ("ws-disorder2", "zapret.youtube_ws.disorder2"),
        ],
        settings["youtube_ws"],
    )
    mark_tooltip(win._zapret_youtube_ws_seg, "zapret.youtube_ws.tooltip")
    win._zapret_youtube_ws_seg.changed.connect(win._zapret_on_youtube_ws)
    _setting_row(win, lay, "network.svg", "zapret.youtube_ws.label", win._zapret_youtube_ws_seg)

    win._zapret_autostart = ToggleSwitch(checked=settings["autostart"])
    win._zapret_autostart.stateChanged.connect(win._zapret_on_autostart)
    _setting_row(win, lay, "power.svg", "zapret.autostart.title", win._zapret_autostart, last=True)
    return frame


def _build_service_card(win) -> QFrame:
    frame, lay = card()
    lay.addWidget(ListRow(
        win, "server.svg", "zapret.service.title", "zapret.service.subtitle",
        interactive=False, chevron=False,
    ))

    bottom = QHBoxLayout()
    bottom.setContentsMargins(CARD_PAD, 0, CARD_PAD, 0)
    bottom.setSpacing(10)
    win._zapret_service_lbl = QLabel()
    win._zapret_service_lbl.setStyleSheet(status_label_qss(TEXT_SEC))
    bottom.addWidget(win._zapret_service_lbl, 1)
    win._zapret_service_install_btn = make_button("zapret.service.install", "filled", 40)
    win._zapret_service_install_btn.clicked.connect(win._zapret_install_service)
    win._zapret_service_remove_btn = make_button("zapret.service.remove", "danger", 40)
    win._zapret_service_remove_btn.clicked.connect(win._zapret_remove_service)
    bottom.addWidget(win._zapret_service_install_btn)
    bottom.addWidget(win._zapret_service_remove_btn)
    lay.addLayout(bottom)

    hint = caption_label("zapret.service.hint")
    hint.setContentsMargins(CARD_PAD, 10, CARD_PAD, CARD_PAD)
    lay.addWidget(hint)
    return frame


def _build_tools_card(win) -> QFrame:
    frame, lay = card()
    section_label(lay, "zapret.tools.header")
    grid_host = QWidget()
    grid_host.setStyleSheet("background: transparent;")
    grid = QGridLayout(grid_host)
    grid.setContentsMargins(CARD_PAD, 8, CARD_PAD, CARD_PAD)
    grid.setHorizontalSpacing(10)
    grid.setVerticalSpacing(10)

    tools = [
        ("zapret.tools.diagnostics", win._zapret_open_diagnostics),
        ("zapret.tools.hosts", win._zapret_check_hosts),
        ("zapret.tools.fakes", win._zapret_open_fakes),
        ("zapret.tools.folder", win._zapret_open_lists_folder),
    ]
    win._zapret_tool_btns = []
    for index, (key, handler) in enumerate(tools):
        btn = make_button(key, "outlined", 44)
        btn.clicked.connect(handler)
        grid.addWidget(btn, index // 2, index % 2)
        win._zapret_tool_btns.append(btn)
    lay.addWidget(grid_host)
    return frame
