from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..i18n import tr
from ..theme import (
    ACCENT,
    ACCENT_DIM,
    ACCENT_GLOW,
    TEXT_MID,
    BG_SURFACE,
    BORDER_LIT,
    ERROR_CONTAINER,
    ON_ACCENT,
    ON_ERROR_CONTAINER,
    R_XL,
    TEXT,
    TEXT_SEC,
)
from ..widgets.text_metrics import lift_px


class ManualImportDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("manual_import.window_title"))
        self.setFixedSize(400, 300)
        self.setWindowFlags(
            Qt.WindowType.Dialog |
            Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        self._drag_pos = None

        outer = QWidget(self)
        outer.setObjectName("DlgOuter")
        outer.setGeometry(0, 0, 400, 300)
        outer.setStyleSheet(f"""
            QWidget#DlgOuter {{
                background: {BG_SURFACE};
                border: none;
                border-radius: {R_XL}px;
            }}
            QLabel {{ border: none; background: transparent; }}
        """)

        root = QVBoxLayout(outer)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        titlebar = QWidget()
        titlebar.setObjectName("DlgTitleBar")
        titlebar.setFixedHeight(56)
        titlebar.setStyleSheet("""
            QWidget#DlgTitleBar {
                background: transparent;
                border: none;
            }
        """)
        tb_lay = QHBoxLayout(titlebar)
        tb_lay.setContentsMargins(24, 8, 16, 0)
        tb_lay.setSpacing(8)

        lbl_title = QLabel(tr("manual_import.window_title"))
        lbl_title.setStyleSheet(f"color: {TEXT}; font-size: 18px; font-weight: 600;")
        tb_lay.addWidget(lbl_title, 1)

        btn_close = QPushButton("✕")
        btn_close.setFixedSize(32, 32)
        btn_close.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_close.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_close.setStyleSheet(f"""
            QPushButton {{
                background: transparent; border: none; border-radius: 16px;
                color: {TEXT_MID}; font-size: 13px;
            }}
            QPushButton:hover {{ background: {ERROR_CONTAINER}; color: {ON_ERROR_CONTAINER}; }}
        """)
        btn_close.clicked.connect(self.reject)
        tb_lay.addWidget(btn_close)

        def _tb_press(e):
            if e.button() == Qt.MouseButton.LeftButton:
                self._drag_pos = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
        def _tb_move(e):
            if self._drag_pos and e.buttons() == Qt.MouseButton.LeftButton:
                self.move(e.globalPosition().toPoint() - self._drag_pos)
        def _tb_release(_):
            self._drag_pos = None

        titlebar.mousePressEvent   = _tb_press
        titlebar.mouseMoveEvent    = _tb_move
        titlebar.mouseReleaseEvent = _tb_release

        root.addWidget(titlebar)

        body = QWidget()
        body.setStyleSheet("background: transparent;")
        body_lay = QVBoxLayout(body)
        body_lay.setContentsMargins(24, 8, 24, 24)
        body_lay.setSpacing(14)

        field_style = f"""
            QLineEdit {{
                background: transparent;
                border: 1px solid {BORDER_LIT};
                border-radius: 4px;
                color: {TEXT};
                padding: 9px 12px;
                font-size: 13px;
            }}
            QLineEdit:focus {{ border: 2px solid {ACCENT}; padding: 8px 11px; }}
        """

        name_block = QVBoxLayout()
        name_block.setSpacing(5)
        name_lbl = QLabel(tr("manual_import.name_label"))
        name_lbl.setStyleSheet(f"font-size: 11px; color: {TEXT_SEC}; font-weight: 600;")
        name_block.addWidget(name_lbl)
        self.txt_name = QLineEdit()
        self.txt_name.setPlaceholderText(tr("manual_import.name_placeholder"))
        self.txt_name.setStyleSheet(field_style)
        self.txt_name.setFixedHeight(38)
        name_block.addWidget(self.txt_name)
        body_lay.addLayout(name_block)

        url_block = QVBoxLayout()
        url_block.setSpacing(5)
        url_lbl = QLabel(tr("manual_import.url_label"))
        url_lbl.setStyleSheet(f"font-size: 11px; color: {TEXT_SEC}; font-weight: 600;")
        url_block.addWidget(url_lbl)
        self.txt_url = QLineEdit()
        self.txt_url.setPlaceholderText(tr("manual_import.url_placeholder"))
        self.txt_url.setStyleSheet(field_style)
        self.txt_url.setFixedHeight(38)
        url_block.addWidget(self.txt_url)
        body_lay.addLayout(url_block)

        body_lay.addStretch()

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_row.addStretch()

        btn_cancel = QPushButton(tr("manual_import.cancel"))
        btn_cancel.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_cancel.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_cancel.setStyleSheet(f"""
            QPushButton {{ background: transparent; color: {ACCENT}; border: none; border-radius: 20px;
                          padding: 10px 16px {10 + lift_px(13)}px 16px; font-size: 13px; font-weight: 600; }}
            QPushButton:hover {{ background: {ACCENT_GLOW}; }}
        """)
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_cancel)

        btn_add = QPushButton(tr("manual_import.add"))
        btn_add.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_add.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_add.setStyleSheet(f"""
            QPushButton {{ background: {ACCENT}; color: {ON_ACCENT}; border: none; border-radius: 20px;
 padding: 10px 24px {10 + lift_px(13)}px 24px; font-size: 13px; font-weight: 600; }}
            QPushButton:hover {{ background: {ACCENT_DIM}; }}
        """)
        btn_add.clicked.connect(self.accept)
        btn_row.addWidget(btn_add)

        body_lay.addLayout(btn_row)
        root.addWidget(body, 1)

        self.txt_name.setFocus()

    def get_values(self) -> tuple[str, str]:
        return self.txt_name.text().strip(), self.txt_url.text().strip()
