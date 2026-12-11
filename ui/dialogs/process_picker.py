from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
)

from ..i18n import tr
from ..theme import (
    ACCENT,
    BG_ELEVATED,
    BORDER_LIT,
    ON_ACCENT,
    ON_SECONDARY_CONTAINER,
    R_MD,
    SECONDARY_CONTAINER,
    TEXT,
    TEXT_SEC,
)
from ..widgets.controls import CompactLineEdit
from .base import ThemedDialog
from ..widgets.text_metrics import lift_css


def _list_running_process_names() -> list[str]:
    import psutil
    names = set()
    for p in psutil.process_iter(["name"]):
        try:
            name = p.info.get("name")
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
        if name:
            names.add(name)
    return sorted(names, key=str.lower)


class ProcessPickerDialog(ThemedDialog):
    def __init__(self, parent, base_dir: str, already_added: list[str]):
        super().__init__(parent, title=tr("routing.picker.title"), width=420)
        self.setMinimumHeight(420)
        self.setMaximumHeight(560)
        self._already_added = set(already_added)

        self.search = CompactLineEdit()
        self.search.setPlaceholderText(tr("routing.picker.search_placeholder"))
        self.search.setFixedHeight(40)
        self.search.textChanged.connect(self._apply_filter)
        self.body.addWidget(self.search)

        self.list = QListWidget()
        self.list.setStyleSheet(f"""
            QListWidget {{
                background: {BG_ELEVATED};
                border: none;
                border-radius: {R_MD}px;
                color: {TEXT};
                font-size: 13px;
                outline: none;
                padding: 6px;
            }}
            QListWidget::item {{
                padding: 8px 10px;
                border-radius: 8px;
            }}
            QListWidget::item:selected {{
                background: {SECONDARY_CONTAINER};
                color: {ON_SECONDARY_CONTAINER};
            }}
        """)
        self._all_names = _list_running_process_names()
        for name in self._all_names:
            item = QListWidgetItem(name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if name in self._already_added else Qt.CheckState.Unchecked)
            self.list.addItem(item)
        self.body.addWidget(self.list, 1)

        if not self._all_names:
            empty_lbl = QLabel(tr("routing.picker.empty"))
            empty_lbl.setStyleSheet(f"color: {TEXT_SEC}; font-size: 12px; background: transparent; border: none;")
            empty_lbl.setWordWrap(True)
            self.body.addWidget(empty_lbl)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        cancel_btn = QPushButton(tr("dialog.cancel"))
        cancel_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        cancel_btn.setFixedHeight(40)
        cancel_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; color: {ACCENT}; border: 1px solid {BORDER_LIT}; border-radius: 20px;
 font-size: 12px; font-weight: 600; padding: 0 16px; {lift_css(12)}
            }}
        """)
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)

        add_btn = QPushButton(tr("routing.picker.add"))
        add_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        add_btn.setFixedHeight(40)
        add_btn.setStyleSheet(f"""
            QPushButton {{
                background: {ACCENT}; color: {ON_ACCENT}; border: none; border-radius: 20px;
 font-size: 12px; font-weight: 600; padding: 0 16px; {lift_css(12)}
            }}
        """)
        add_btn.clicked.connect(self.accept)
        btn_row.addWidget(add_btn)
        self.body.addLayout(btn_row)

    def _apply_filter(self, text: str) -> None:
        text = text.strip().lower()
        for i in range(self.list.count()):
            item = self.list.item(i)
            item.setHidden(bool(text) and text not in item.text().lower())

    def selected_names(self) -> list[str]:
        return [
            self.list.item(i).text()
            for i in range(self.list.count())
            if self.list.item(i).checkState() == Qt.CheckState.Checked
        ]
