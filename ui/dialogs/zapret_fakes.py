from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout

from ..i18n import tr
from ..theme import (
    ACCENT,
    ACCENT_GLOW,
    BG_ELEVATED,
    ON_ACCENT,
    R_MD,
    TEXT,
    TEXT_SEC,
)
from .base import ThemedDialog
from ..widgets.text_metrics import lift_css

_LIST_QSS = f"""
    QListWidget {{
        background: {BG_ELEVATED}; border: none; border-radius: {R_MD}px;
        color: {TEXT}; font-size: 13px; outline: none; padding: 6px;
    }}
    QListWidget::item {{ padding: 8px 10px; border-radius: 8px; }}
    QListWidget::item:hover {{ background: {ACCENT_GLOW}; }}
    QListWidget::item:selected {{ background: {ACCENT}; color: {ON_ACCENT}; }}
"""


def _fake_list(names: list[str], current: str | None) -> QListWidget:
    widget = QListWidget()
    widget.setStyleSheet(_LIST_QSS)
    widget.setFixedHeight(260)
    widget.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    widget.setTextElideMode(Qt.TextElideMode.ElideMiddle)
    for name in names:
        label = f"✓  {name}" if name == current else name
        item = QListWidgetItem(label)
        item.setData(Qt.ItemDataRole.UserRole, name)
        widget.addItem(item)
        if name == current:
            widget.setCurrentItem(item)
    return widget


class ZapretFakesDialog(ThemedDialog):
    def __init__(self, parent, names: list[str], current: dict[str, str | None]):
        super().__init__(parent, title=tr("zapret.fakes.title"), width=680)
        columns = QHBoxLayout()
        columns.setSpacing(14)
        self._lists: dict[str, QListWidget] = {}
        for kind in ("discord", "game"):
            column = QVBoxLayout()
            column.setSpacing(6)
            caption = QLabel(tr(f"zapret.fakes.{kind}"))
            caption.setStyleSheet(f"color: {TEXT_SEC}; font-size: 11px; font-weight: 600;")
            column.addWidget(caption)
            self._lists[kind] = _fake_list(names, current[kind])
            column.addWidget(self._lists[kind])
            columns.addLayout(column, 1)
        self.body.addLayout(columns)

        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = self._button(tr("zapret.fakes.cancel"), False)
        cancel.clicked.connect(self.reject)
        apply_btn = self._button(tr("zapret.fakes.apply"), True)
        apply_btn.clicked.connect(self.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(apply_btn)
        self.body.addLayout(buttons)

    @staticmethod
    def _button(text: str, accent: bool) -> QPushButton:
        btn = QPushButton(text)
        btn.setFixedHeight(40)
        btn.setMinimumWidth(100)
        btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        if accent:
            style = (
                f"QPushButton {{ background: {ACCENT}; border: none; border-radius: 20px;"
                f" color: {ON_ACCENT}; font-size: 13px; font-weight: 600; {lift_css(13)} }}"
            )
        else:
            style = (
                f"QPushButton {{ background: transparent; border: none; border-radius: 20px;"
                f" color: {ACCENT}; font-size: 13px; font-weight: 600; {lift_css(13)} }}"
                f"QPushButton:hover {{ background: {ACCENT_GLOW}; }}"
            )
        btn.setStyleSheet(style)
        return btn

    def selection(self) -> dict[str, str]:
        return {
            kind: widget.currentItem().data(Qt.ItemDataRole.UserRole)
            for kind, widget in self._lists.items()
            if widget.currentItem() is not None
        }
