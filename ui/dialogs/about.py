from __future__ import annotations

import importlib.metadata
import os
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.engine.version import get_local_version
from tgwsproxy.proxy import __version__ as TGWS_VERSION
from zapret import __version__ as ZAPRET_VERSION

from ..i18n import tr
from ..theme import (
    ACCENT,
    ON_ACCENT,
    TEXT,
    TEXT_SEC,
)
from ..widgets.pixmaps import render_svg_icon
from .base import ThemedDialog
from ..widgets.text_metrics import lift_css


def _dep_row(name: str, version: Optional[str], license_name: str, url: str) -> QWidget:
    version = version or "—"

    row = QWidget()
    row.setStyleSheet("background: transparent; border: none;")
    lay = QVBoxLayout(row)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(1)

    top = QLabel(f"{name} <span style='color:{TEXT_SEC};font-weight:400;'>{version}</span>")
    top.setStyleSheet(f"color: {TEXT}; font-size: 13px; font-weight: 600; background: transparent; border: none;")
    lay.addWidget(top)

    bottom = QLabel(f"{license_name} · <a href=\"{url}\" style=\"color:{ACCENT};\">{url}</a>")
    bottom.setOpenExternalLinks(True)
    bottom.setWordWrap(True)
    bottom.setStyleSheet(f"color: {TEXT_SEC}; font-size: 11px; background: transparent; border: none;")
    lay.addWidget(bottom)

    return row


_ABOUT_CORE = [
    ("sing-box", "GPL-3.0", "https://github.com/SagerNet/sing-box"),
    ("Tg-Ws Proxy", "MIT", "https://github.com/Flowseal/tg-ws-proxy"),
    ("Zapret", "MIT", "https://github.com/Flowseal/zapret-discord-youtube"),
]



_ABOUT_DEPS = [
    ("PyQt6", "PyQt6", "GPL v3 / Commercial (Riverbank Computing)", "https://www.riverbankcomputing.com/software/pyqt/"),
    ("Qt6 (via PyQt6-Qt6)", "PyQt6-Qt6", "LGPL v3", "https://www.qt.io/licensing/"),
    ("requests", "requests", "Apache License 2.0", "https://github.com/psf/requests"),
    ("psutil", "psutil", "BSD 3-Clause License", "https://github.com/giampaolo/psutil"),
    ("cryptography", "cryptography", "Apache License 2.0 / BSD 3-Clause", "https://github.com/pyca/cryptography"),
    ("qrcode", "qrcode", "BSD License", "https://github.com/lincolnloop/python-qrcode"),
    ("certifi", "certifi", "Mozilla Public License 2.0", "https://github.com/certifi/python-certifi"),
]


def build_about_dialog(parent, app_version: str, base_dir: str, engine_binary: str) -> ThemedDialog:
    dlg = ThemedDialog(parent, title=tr("settings.about.title"), width=520)
    dlg.setMinimumHeight(480)
    dlg.setMaximumHeight(680)

    header = QHBoxLayout()
    header.setSpacing(12)
    shield_path = os.path.join(base_dir, "icons", "shield.svg")
    if os.path.exists(shield_path):
        icon_lbl = QLabel()
        icon_lbl.setPixmap(render_svg_icon(shield_path, 40, ACCENT, device_pixel_ratio=dlg.devicePixelRatioF()))
        icon_lbl.setStyleSheet("background: transparent; border: none;")
        header.addWidget(icon_lbl)

    title_col = QVBoxLayout()
    title_col.setSpacing(2)
    name_lbl = QLabel(f"VoidRoute <span style='color:{TEXT_SEC};font-weight:400;font-size:13px;'>v{app_version}</span>")
    name_lbl.setStyleSheet(f"color: {TEXT}; font-size: 18px; font-weight: 600; background: transparent; border: none;")
    title_col.addWidget(name_lbl)
    tagline_lbl = QLabel(tr("about.tagline"))
    tagline_lbl.setWordWrap(True)
    tagline_lbl.setStyleSheet(f"color: {TEXT_SEC}; font-size: 12px; background: transparent; border: none;")
    title_col.addWidget(tagline_lbl)
    header.addLayout(title_col, 1)
    dlg.body.addLayout(header)

    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setStyleSheet("background: transparent; border: none;")
    holder = QWidget()
    holder.setStyleSheet("background: transparent;")
    holder_lay = QVBoxLayout(holder)
    holder_lay.setContentsMargins(0, 4, 0, 0)
    holder_lay.setSpacing(14)

    def _section(title_key: str, rows) -> None:
        sec_lbl = QLabel(tr(title_key).upper())
        sec_lbl.setStyleSheet(f"color: {TEXT_SEC}; font-size: 10px; font-weight: 600; letter-spacing: 1px; background: transparent; border: none;")
        holder_lay.addWidget(sec_lbl)
        for name, version, license_name, url in rows:
            holder_lay.addWidget(_dep_row(name, version, license_name, url))

    core_versions = {"sing-box": get_local_version(engine_binary), "Tg-Ws Proxy": TGWS_VERSION, "Zapret": ZAPRET_VERSION}
    _section("about.core_section", [(name, core_versions[name], lic, url) for name, lic, url in _ABOUT_CORE])
    _section("about.deps_section", [(name, importlib.metadata.version(dist), lic, url) for name, dist, lic, url in _ABOUT_DEPS])

    note_lbl = QLabel(tr("about.license_note"))
    note_lbl.setWordWrap(True)
    note_lbl.setStyleSheet(f"color: {TEXT_SEC}; font-size: 10.5px; background: transparent; border: none;")
    holder_lay.addWidget(note_lbl)

    holder_lay.addStretch(1)
    scroll.setWidget(holder)
    dlg.body.addWidget(scroll, 1)

    btn_row = QHBoxLayout()
    btn_row.addStretch(1)
    ok_btn = QPushButton(tr("dialog.ok"))
    ok_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
    ok_btn.setFixedHeight(40)
    ok_btn.setMinimumWidth(84)
    ok_btn.setStyleSheet(f"""
        QPushButton {{
            background: {ACCENT}; color: {ON_ACCENT}; border: none; border-radius: 20px;
 font-size: 12px; font-weight: 600;
            padding: 0 16px;
            {lift_css(12)}
        }}
    """)
    ok_btn.clicked.connect(dlg.accept)
    btn_row.addWidget(ok_btn)
    dlg.body.addLayout(btn_row)

    return dlg
