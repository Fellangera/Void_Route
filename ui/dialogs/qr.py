from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QLabel, QLineEdit, QPushButton

from ..i18n import tr
from ..theme import (
    ACCENT,
    BORDER_LIT,
    ON_ACCENT,
    TEXT_SEC,
    WARNING,
)
from ..widgets.pixmaps import render_qr_pixmap
from .base import ThemedDialog
from ..widgets.text_metrics import lift_css


def build_qr_dialog(parent, title: str, url: str) -> ThemedDialog:
    dlg = ThemedDialog(parent, title=tr("qr.dialog.title"), width=340)

    name_lbl = QLabel(title)
    name_lbl.setWordWrap(True)
    name_lbl.setStyleSheet(f"color: {TEXT_SEC}; font-size: 12px; background: transparent; border: none;")
    dlg.body.addWidget(name_lbl)

    qr_px = render_qr_pixmap(url, max_size=250, border=2, device_pixel_ratio=dlg.devicePixelRatioF())
    qr_lbl = QLabel()
    qr_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    if qr_px is not None:
        qr_lbl.setPixmap(qr_px)
        logical_size = qr_px.deviceIndependentSize().toSize()
        qr_lbl.setFixedSize(logical_size.width() + 24, logical_size.height() + 24)
        qr_lbl.setStyleSheet("background: #FFFFFF; padding: 12px;")
    else:
        qr_lbl.setText(tr("qr.dialog.unavailable"))
        qr_lbl.setWordWrap(True)
        qr_lbl.setStyleSheet(f"color: {WARNING}; font-size: 12px; background: transparent; border: none;")
    qr_row = QHBoxLayout()
    qr_row.addStretch(1)
    qr_row.addWidget(qr_lbl)
    qr_row.addStretch(1)
    dlg.body.addLayout(qr_row)

    link_edit = QLineEdit(url)
    link_edit.setReadOnly(True)
    link_edit.setCursorPosition(0)
    link_edit.setStyleSheet(f"""
        QLineEdit {{
            background: transparent; border: 1px solid {BORDER_LIT}; border-radius: 4px;
 color: {TEXT_SEC}; font-size: 12px;
            padding: 6px 8px;
        }}
    """)
    dlg.body.addWidget(link_edit)

    btn_row = QHBoxLayout()
    btn_row.addStretch(1)
    copy_btn = QPushButton(tr("qr.dialog.copy"))
    copy_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
    copy_btn.setFixedHeight(40)
    copy_btn.setStyleSheet(f"""
        QPushButton {{
            background: transparent; color: {ACCENT}; border: 1px solid {BORDER_LIT}; border-radius: 20px;
 font-size: 12px; font-weight: 600; padding: 0 14px; {lift_css(12)}
        }}
    """)
    copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(url))
    btn_row.addWidget(copy_btn)
    ok_btn = QPushButton(tr("dialog.ok"))
    ok_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
    ok_btn.setFixedHeight(40)
    ok_btn.setStyleSheet(f"""
        QPushButton {{
            background: {ACCENT}; color: {ON_ACCENT}; border: none; border-radius: 20px;
 font-size: 12px; font-weight: 600; padding: 0 16px; {lift_css(12)}
        }}
    """)
    ok_btn.clicked.connect(dlg.accept)
    btn_row.addWidget(ok_btn)
    dlg.body.addLayout(btn_row)

    return dlg
