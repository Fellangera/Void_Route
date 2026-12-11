from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from zapret.diagnostics import Check

from ..i18n import tr
from ..theme import (
    ACCENT,
    ACCENT_GLOW,
    BG_ELEVATED,
    BORDER_LIT,
    ERROR,
    ON_ACCENT,
    R_MD,
    SUCCESS,
    TEXT,
    TEXT_SEC,
    WARNING,
)
from .base import ThemedDialog
from ..widgets.text_metrics import lift_css

_LEVELS = {"ok": ("✓", SUCCESS), "warn": ("!", WARNING), "error": ("✕", ERROR)}
_SEVERITY = {"error": 0, "warn": 1, "ok": 2}


def _hint(check: Check) -> str:
    if check.level == "ok":
        return ""
    key = f"zapret.diag.{check.id}.hint"
    if check.detail == "released":
        key = f"zapret.diag.{check.id}.released"
    return tr(key).format(detail=check.detail)


def _row(check: Check) -> QFrame:
    glyph, color = _LEVELS[check.level]
    row = QFrame()
    row.setStyleSheet(f"QFrame {{ background: {BG_ELEVATED}; border: none; border-radius: {R_MD}px; }}")
    lay = QHBoxLayout(row)
    lay.setContentsMargins(12, 8, 12, 8)
    lay.setSpacing(12)

    icon = QLabel(glyph)
    icon.setFixedWidth(18)
    icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
    icon.setStyleSheet(f"color: {color}; font-size: 15px; font-weight: 600; border: none; background: transparent;")
    lay.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)

    text = QVBoxLayout()
    text.setSpacing(2)
    title = QLabel(tr(f"zapret.diag.{check.id}"))
    title.setStyleSheet(f"color: {TEXT}; font-size: 12px; font-weight: 600; border: none; background: transparent;")
    text.addWidget(title)
    hint = _hint(check)
    if hint:
        detail = QLabel(hint)
        detail.setWordWrap(True)
        detail.setStyleSheet(f"color: {TEXT_SEC}; font-size: 11px; border: none; background: transparent;")
        text.addWidget(detail)
    lay.addLayout(text, 1)
    return row


def _action_button(text: str, accent: bool) -> QPushButton:
    btn = QPushButton(text)
    btn.setFixedHeight(40)
    btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
    if accent:
        style = f"""
            QPushButton {{
                background: {ACCENT}; border: none; border-radius: 20px;
                color: {ON_ACCENT}; font-size: 13px; font-weight: 600; padding: 0 20px; {lift_css(13)}
            }}
        """
    else:
        style = f"""
            QPushButton {{
                background: transparent; border: 1px solid {BORDER_LIT}; border-radius: 20px;
                color: {ACCENT}; font-size: 13px; font-weight: 600; padding: 0 16px; {lift_css(13)}
            }}
            QPushButton:hover {{ background: {ACCENT_GLOW}; }}
        """
    btn.setStyleSheet(style)
    return btn


class ZapretDiagnosticsDialog(ThemedDialog):
    def __init__(self, parent, checks: list[Check], on_fix_conflicts, on_clear_discord):
        super().__init__(parent, title=tr("zapret.diag.title"), width=600)
        problems = [check for check in checks if check.level != "ok"]
        summary = QLabel(tr("zapret.diag.issues").format(count=len(problems)) if problems else tr("zapret.diag.ok"))
        color = WARNING if problems else SUCCESS
        summary.setStyleSheet(f"color: {color}; font-size: 13px; font-weight: 600;")
        self.body.addWidget(summary)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setFixedHeight(340)
        scroll.setStyleSheet("background: transparent; border: none;")
        host = QWidget()
        host.setStyleSheet("background: transparent;")
        host_lay = QVBoxLayout(host)
        host_lay.setContentsMargins(0, 0, 6, 0)
        host_lay.setSpacing(6)
        for check in sorted(checks, key=lambda c: _SEVERITY[c.level]):
            host_lay.addWidget(_row(check))
        host_lay.addStretch()
        scroll.setWidget(host)
        self.body.addWidget(scroll)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        if any(check.id == "conflicts" and check.level != "ok" for check in checks):
            fix = _action_button(tr("zapret.diag.fix_conflicts"), True)
            fix.clicked.connect(on_fix_conflicts)
            buttons.addWidget(fix)
        clear = _action_button(tr("zapret.diag.clear_discord"), False)
        clear.clicked.connect(on_clear_discord)
        buttons.addWidget(clear)
        buttons.addStretch()
        close = _action_button(tr("zapret.diag.close"), False)
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        self.body.addLayout(buttons)
