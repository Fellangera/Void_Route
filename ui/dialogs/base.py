from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..i18n import tr
from ..theme import (
    ACCENT,
    ACCENT_DIM,
    ACCENT_GLOW,
    BG_SURFACE,
    ERROR,
    ERROR_CONTAINER,
    ON_ACCENT,
    ON_ERROR_CONTAINER,
    R_XL,
    TEXT,
    TEXT_MID,
    WARNING,
)
from ..widgets.text_metrics import lift_css

StandardButton = QMessageBox.StandardButton


Icon = QMessageBox.Icon


class ThemedDialog(QDialog):
    def __init__(self, parent=None, title: str = "VoidRoute", width: int = 400):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setModal(True)
        self._drag_pos: Optional[QPoint] = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)

        self.card = QFrame(self)
        self.card.setObjectName("ThemedDialogCard")
        self.card.setStyleSheet(f"""
            QFrame#ThemedDialogCard {{
                background: {BG_SURFACE};
                border: none;
                border-radius: {R_XL}px;
            }}
            QLabel {{ border: none; background: transparent; }}
        """)
        outer.addWidget(self.card)

        card_lay = QVBoxLayout(self.card)
        card_lay.setContentsMargins(0, 0, 0, 0)
        card_lay.setSpacing(0)

        titlebar = QWidget()
        titlebar.setObjectName("ThemedDialogTitleBar")
        titlebar.setFixedHeight(56)
        titlebar.setStyleSheet("""
            QWidget#ThemedDialogTitleBar {
                background: transparent;
                border: none;
            }
        """)
        tb_lay = QHBoxLayout(titlebar)
        tb_lay.setContentsMargins(24, 8, 16, 0)
        tb_lay.setSpacing(8)

        self._title_lbl = QLabel(title)
        self._title_lbl.setStyleSheet(f"color: {TEXT}; font-size: 18px; font-weight: 600;")
        tb_lay.addWidget(self._title_lbl, 1)

        btn_close = QPushButton("✕")
        btn_close.setFixedSize(32, 32)
        btn_close.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_close.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_close.setStyleSheet(f"""
            QPushButton {{
                background: transparent; border: none; border-radius: 16px;
                color: {TEXT_MID}; font-size: 12px;
            }}
            QPushButton:hover {{ background: {ERROR_CONTAINER}; color: {ON_ERROR_CONTAINER}; }}
        """)
        btn_close.clicked.connect(self.reject)
        tb_lay.addWidget(btn_close)

        def _tb_press(e):
            if e.button() == Qt.MouseButton.LeftButton:
                self._drag_pos = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

        def _tb_move(e):
            if self._drag_pos is not None and e.buttons() == Qt.MouseButton.LeftButton:
                self.move(e.globalPosition().toPoint() - self._drag_pos)

        def _tb_release(_):
            self._drag_pos = None

        titlebar.mousePressEvent = _tb_press
        titlebar.mouseMoveEvent = _tb_move
        titlebar.mouseReleaseEvent = _tb_release

        card_lay.addWidget(titlebar)

        self.body = QVBoxLayout()
        self.body.setContentsMargins(24, 8, 24, 24)
        self.body.setSpacing(14)
        card_lay.addLayout(self.body)

        self.setFixedWidth(width)


_ICON_GLYPHS = {
    Icon.Information: ("i", ACCENT),
    Icon.Warning: ("!", WARNING),
    Icon.Critical: ("✕", ERROR),
    Icon.Question: ("?", ACCENT),
    Icon.NoIcon: (None, TEXT),
}


def _button_labels() -> dict:
    return {
        StandardButton.Ok: tr("dialog.ok"),
        StandardButton.Yes: tr("dialog.yes"),
        StandardButton.No: tr("dialog.no"),
        StandardButton.Cancel: tr("dialog.cancel"),
        StandardButton.Close: tr("dialog.close"),
        StandardButton.Retry: tr("dialog.retry"),
        StandardButton.Abort: tr("dialog.abort"),
        StandardButton.Ignore: tr("dialog.ignore"),
    }


def _build_message_dialog(parent, title, text, icon, buttons, default_button) -> ThemedDialog:
    dlg = ThemedDialog(parent, title=title, width=400)
    dlg._result = default_button if default_button != StandardButton.NoButton else StandardButton.Ok

    header = QHBoxLayout()
    header.setSpacing(12)
    glyph, color = _ICON_GLYPHS.get(icon, (None, TEXT))
    if glyph:
        badge = QLabel(glyph)
        badge.setFixedSize(32, 32)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bg = ACCENT_GLOW if color == ACCENT else color + "26"
        badge.setStyleSheet(f"""
            background: {bg}; color: {color}; border-radius: 16px;
            font-size: 14px; font-weight: 600;
        """)
        header.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)

    text_lbl = QLabel(text)
    text_lbl.setWordWrap(True)
    text_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    text_lbl.setStyleSheet(f"color: {TEXT_MID}; font-size: 13px;")
    header.addWidget(text_lbl, 1)
    dlg.body.addLayout(header)

    btn_row = QHBoxLayout()
    btn_row.addStretch(1)

    labels = _button_labels()
    present = [sb for sb in labels if buttons & sb]
    if not present:
        present = [StandardButton.Ok]

    def _make_btn(std_button, label, primary):
        b = QPushButton(label)
        b.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        b.setFixedHeight(40)
        b.setMinimumWidth(84)
        if primary:
            b.setStyleSheet(f"""
                QPushButton {{
                    background: {ACCENT}; color: {ON_ACCENT}; border: none; border-radius: 20px;
                    font-size: 13px; font-weight: 600;
                    padding: 0 24px;
                    {lift_css(13)}
                }}
                QPushButton:hover {{ background: {ACCENT_DIM}; }}
            """)
        else:
            b.setStyleSheet(f"""
                QPushButton {{
                    background: transparent; color: {ACCENT}; border: none; border-radius: 20px;
                    font-size: 13px; font-weight: 600;
                    padding: 0 16px;
                    {lift_css(13)}
                }}
                QPushButton:hover {{ background: {ACCENT_GLOW}; }}
            """)

        def _clicked():
            dlg._result = std_button
            dlg.accept()

        b.clicked.connect(_clicked)
        return b

    for sb in present:
        is_primary = (sb == default_button) or (len(present) == 1)
        btn_row.addWidget(_make_btn(sb, labels[sb], is_primary))

    dlg.body.addLayout(btn_row)
    return dlg


class ThemedMessageBox:
    StandardButton = StandardButton
    Icon = Icon

    @staticmethod
    def information(parent, title, text,
                     buttons=StandardButton.Ok, defaultButton=StandardButton.NoButton):
        dlg = _build_message_dialog(parent, title, text, Icon.Information, buttons, defaultButton)
        dlg.exec()
        return dlg._result

    @staticmethod
    def warning(parent, title, text,
                buttons=StandardButton.Ok, defaultButton=StandardButton.NoButton):
        dlg = _build_message_dialog(parent, title, text, Icon.Warning, buttons, defaultButton)
        dlg.exec()
        return dlg._result

    @staticmethod
    def critical(parent, title, text,
                 buttons=StandardButton.Ok, defaultButton=StandardButton.NoButton):
        dlg = _build_message_dialog(parent, title, text, Icon.Critical, buttons, defaultButton)
        dlg.exec()
        return dlg._result

    @staticmethod
    def question(parent, title, text,
                  buttons=StandardButton.Yes | StandardButton.No,
                  defaultButton=StandardButton.NoButton):
        dlg = _build_message_dialog(parent, title, text, Icon.Question, buttons, defaultButton)
        dlg.exec()
        return dlg._result
