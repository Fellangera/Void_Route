from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QGridLayout, QLabel, QVBoxLayout, QWidget

from ..theme import (
    BG_SURFACE,
    BORDER,
    R_MD,
    TEXT,
    TEXT_SEC,
)

GAP_BELOW_ANCHOR = 6


class InfoPopup(QFrame):
    def __init__(self, rows: list[tuple[str, str]], parent=None):
        super().__init__(
            parent,
            Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)

        card = QFrame()
        card.setObjectName("InfoCard")
        card.setStyleSheet(f"""
            QFrame#InfoCard {{
                background: {BG_SURFACE};
                border: 1px solid {BORDER};
                border-radius: {R_MD}px;
            }}
            QLabel {{ border: none; background: transparent; font-size: 12px; }}
        """)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(card)

        grid = QGridLayout(card)
        grid.setContentsMargins(16, 12, 16, 12)
        grid.setHorizontalSpacing(20)
        grid.setVerticalSpacing(8)
        for row, (label, value) in enumerate(rows):
            key_lbl = QLabel(label)
            key_lbl.setStyleSheet(f"color: {TEXT_SEC};")
            value_lbl = QLabel(value)
            value_lbl.setStyleSheet(f"color: {TEXT}; font-weight: 600;")
            value_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            grid.addWidget(key_lbl, row, 0)
            grid.addWidget(value_lbl, row, 1)

    def show_below(self, anchor: QWidget):
        self.adjustSize()
        screen = anchor.screen().availableGeometry()
        corner = anchor.mapToGlobal(anchor.rect().bottomRight())
        x = min(max(corner.x() - self.width(), screen.left()), screen.right() - self.width())
        y = min(corner.y() + GAP_BELOW_ANCHOR, screen.bottom() - self.height())
        self.move(x, y)
        self.show()
