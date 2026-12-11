from __future__ import annotations

from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from common.paths import tgws_config_path
from tgwsproxy.settings import load_settings

from ..i18n import mark_placeholder, mark_text, mark_tooltip
from ..theme import TEXT, TEXT_MID
from ..widgets.controls import CompactLineEdit, ToggleSwitch
from ..widgets.surfaces import (
    BUTTON_HEIGHT,
    CARD_PAD,
    ListRow,
    card,
    divider,
    make_button,
    new_page,
    padded_card,
    page_header,
    section_label,
    status_chip,
)

KEY_LABEL_WIDTH = 150
FIELD_HEIGHT = 40
FIELD_ROW_PAD_V = 10


def _field(win, text: str = "") -> CompactLineEdit:
    edit = CompactLineEdit(text)
    edit.setFixedHeight(FIELD_HEIGHT)
    edit.setMinimumWidth(0)
    edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    edit.setStyleSheet(win._input_style())
    return edit


def _key_label(text: str = "", key: str = "") -> QLabel:
    label = QLabel(text)
    if key:
        mark_text(label, key)
    label.setFixedWidth(KEY_LABEL_WIDTH)
    label.setStyleSheet(f"color: {TEXT}; font-size: 14px; font-weight: 600; border: none; background: transparent;")
    return label


def _config_row(win, lay: QVBoxLayout, icon: str, label: QLabel, widget: QWidget, last: bool = False):
    row = QWidget()
    row.setStyleSheet("background: transparent;")
    row_lay = QHBoxLayout(row)
    row_lay.setContentsMargins(CARD_PAD, FIELD_ROW_PAD_V, CARD_PAD, FIELD_ROW_PAD_V)
    row_lay.setSpacing(14)
    row_lay.addWidget(win._svg_icon_label(icon, 20, TEXT_MID))
    row_lay.addWidget(label)
    if isinstance(widget, QLineEdit):
        row_lay.addWidget(widget, 1)
    else:
        row_lay.addStretch()
        row_lay.addWidget(widget)
    lay.addWidget(row)
    if not last:
        divider(lay)


def build_page_tgwsproxy(win) -> QScrollArea:
    win._tgws_cfg_path = tgws_config_path()
    win._tgws_config = load_settings(win._tgws_cfg_path)
    config = win._tgws_config

    scroll, lay = new_page()
    win._tgws_status_badge, win._tgws_status_dot, win._tgws_status_lbl = status_chip("tgws.status.stopped")
    lay.addLayout(page_header("tgws.title", win._tgws_status_badge))

    control_card, control_lay = padded_card()
    win._tgws_toggle_btn = make_button("tgws.start_button", "filled", 48)
    win._tgws_toggle_btn.clicked.connect(win._tgws_toggle)
    control_lay.addWidget(win._tgws_toggle_btn)

    link_row = QHBoxLayout()
    link_row.setSpacing(10)
    win._tgws_link_edit = CompactLineEdit()
    win._tgws_link_edit.setReadOnly(True)
    mark_placeholder(win._tgws_link_edit, "tgws.link_placeholder")
    win._tgws_link_edit.setFixedHeight(BUTTON_HEIGHT)
    win._tgws_link_edit.setStyleSheet(win._input_style())
    link_row.addWidget(win._tgws_link_edit, 1)
    import_btn = make_button("tgws.import_button", "tonal")
    import_btn.setMinimumWidth(104)
    mark_tooltip(import_btn, "tgws.import_tooltip")
    import_btn.clicked.connect(win._tgws_open_in_telegram)
    link_row.addWidget(import_btn)
    control_lay.addLayout(link_row)
    lay.addWidget(control_card)

    config_card, config_lay = card()
    section_label(config_lay, "tgws.config_header")

    host_row = QWidget()
    host_row.setStyleSheet("background: transparent;")
    host_lay = QHBoxLayout(host_row)
    host_lay.setContentsMargins(CARD_PAD, FIELD_ROW_PAD_V, CARD_PAD, FIELD_ROW_PAD_V)
    host_lay.setSpacing(14)
    host_lay.addWidget(win._svg_icon_label("server.svg", 20, TEXT_MID))
    host_lay.addWidget(_key_label(key="tgws.host_label"))
    win._tgws_host = _field(win, config["host"])
    host_lay.addWidget(win._tgws_host, 2)
    port_label = _key_label(key="tgws.port_label")
    port_label.setFixedWidth(48)
    host_lay.addWidget(port_label)
    win._tgws_port = _field(win, str(config["port"]))
    host_lay.addWidget(win._tgws_port, 1)
    config_lay.addWidget(host_row)
    divider(config_lay)

    win._tgws_secret = _field(win, config["secret"])
    _config_row(win, config_lay, "key.svg", _key_label("Secret"), win._tgws_secret)

    win._tgws_dc_ip = _field(win, config["dc_ip"])
    win._tgws_dc_ip.setPlaceholderText("2:IP, 4:IP")
    _config_row(win, config_lay, "network.svg", _key_label("DC IPs"), win._tgws_dc_ip)

    win._tgws_cfproxy = ToggleSwitch(checked=config["cfproxy"])
    _config_row(win, config_lay, "cloud.svg", _key_label("Cloudflare Proxy"), win._tgws_cfproxy)

    win._tgws_cfproxy_domain = _field(win, config["cfproxy_user_domain"])
    mark_placeholder(win._tgws_cfproxy_domain, "tgws.cf_user_domain_placeholder")
    _config_row(win, config_lay, "user.svg", _key_label("CF User Domain"), win._tgws_cfproxy_domain)

    win._tgws_cfworker_domain = _field(win, config["cfproxy_worker_domain"])
    mark_placeholder(win._tgws_cfworker_domain, "tgws.cf_worker_domain_placeholder")
    _config_row(win, config_lay, "worker.svg", _key_label("CF Worker Domain"), win._tgws_cfworker_domain)

    win._tgws_no_secure = ToggleSwitch(checked=config["no_secure"])
    mark_tooltip(win._tgws_no_secure, "tgws.no_secure_tooltip")
    _config_row(win, config_lay, "shield.svg", _key_label("CF No TLS"), win._tgws_no_secure)

    win._tgws_h2 = ToggleSwitch(checked=config["h2"])
    mark_tooltip(win._tgws_h2, "tgws.h2_tooltip")
    _config_row(win, config_lay, "bolt.svg", _key_label("CF HTTP/2"), win._tgws_h2, last=True)

    def sync_h2(*_):
        win._tgws_h2.setEnabled(win._tgws_cfproxy.isChecked() and not win._tgws_no_secure.isChecked())

    win._tgws_cfproxy.stateChanged.connect(sync_h2)
    win._tgws_no_secure.stateChanged.connect(sync_h2)
    sync_h2()

    save_row = QHBoxLayout()
    save_row.setContentsMargins(CARD_PAD, 6, CARD_PAD, CARD_PAD)
    save_btn = make_button("tgws.save_config_button", "tonal")
    save_btn.clicked.connect(win._tgws_save_config)
    save_row.addStretch()
    save_row.addWidget(save_btn)
    config_lay.addLayout(save_row)
    lay.addWidget(config_card)

    autostart_card, autostart_lay = card()
    win._tgws_autostart = ToggleSwitch(checked=config["autostart"])
    win._tgws_autostart.stateChanged.connect(win._tgws_save_config)
    autostart_row = ListRow(
        win, "power.svg", "tgws.autostart.title", "tgws.autostart.subtitle",
        trailing=win._tgws_autostart,
    )
    autostart_row.clicked.connect(lambda: win._tgws_autostart.setChecked(not win._tgws_autostart.isChecked()))
    autostart_lay.addWidget(autostart_row)
    lay.addWidget(autostart_card)

    lay.addStretch()
    return scroll
