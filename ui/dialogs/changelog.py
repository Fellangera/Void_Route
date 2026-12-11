from __future__ import annotations

import html
import os
import re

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

from common.paths import get_base_dir

from ..i18n import tr
from ..theme import (
    ACCENT,
    BG_ELEVATED,
    BG_CARD,
    BORDER,
    ERROR,
    ON_ACCENT,
    R_MD,
    SUCCESS,
    TEXT,
    TEXT_MID,
    TEXT_SEC,
    WARNING,
)
from ..widgets.pixmaps import render_svg_icon
from .base import ThemedDialog
from ..widgets.text_metrics import lift_css


_HEADINGS = {
    "Новое": ("✨", ACCENT),
    "Исправлено": ("🔧", SUCCESS),
    "Изменено": ("🔄", WARNING),
    "Стало удобнее": ("🎯", ACCENT),
    "Убрано": ("🗑", ERROR),
    "Удалено": ("🗑", ERROR),
    "Важно при обновлении": ("⚠️", WARNING),
    "Для разработчиков": ("🛠", TEXT_SEC),
}
_INLINE = re.compile(r"\*\*(.+?)\*\*|`([^`]+)`")


def _inline_html(text: str, color: str) -> str:
    def render(match: re.Match) -> str:
        if match.group(1) is not None:
            return f'<b style="color:{color};">{match.group(1)}</b>'
        return (
            f'<span style="font-family:Consolas,monospace; color:{ACCENT};'
            f' background-color:{BG_CARD};">&nbsp;{match.group(2)}&nbsp;</span>'
        )
    return _INLINE.sub(render, html.escape(text, quote=False))


def _markdown_to_html(md_text: str) -> str:
    blocks: list[tuple[str, str]] = []
    for line in md_text.splitlines():
        if line.startswith("### "):
            blocks.append(("heading", line[4:].strip()))
        elif line.startswith("- "):
            blocks.append(("bullet", line[2:].strip()))
        elif not line.strip():
            blocks.append(("gap", ""))
        elif blocks and blocks[-1][0] in ("bullet", "text"):
            kind, previous = blocks[-1]
            blocks[-1] = (kind, f"{previous} {line.strip()}")
        else:
            blocks.append(("text", line.strip()))

    out = []
    color = ACCENT
    for kind, text in blocks:
        if kind == "heading":
            icon, color = _HEADINGS[text]
            out.append(
                f'<p style="margin:14px 0 6px 0; font-size:14px; font-weight:700;'
                f' color:{color};">{icon}&nbsp;&nbsp;{html.escape(text)}</p>'
            )
        elif kind == "bullet":
            out.append(
                f'<p style="margin:0 0 6px 16px; text-indent:-14px; color:{TEXT_MID};">'
                f'<span style="color:{color};">●</span>&nbsp;&nbsp;{_inline_html(text, color)}</p>'
            )
        elif kind == "text":
            out.append(f'<p style="margin:4px 0; color:{TEXT_MID};">{_inline_html(text, color)}</p>')
    return "".join(out)


def _parse_changelog_sections(md_text: str) -> tuple:
    parts = re.split(r"^##\s+(.+)$", md_text, flags=re.MULTILINE)
    intro = re.sub(r"^#\s+.+\n?", "", parts[0].strip(), count=1).strip()
    sections = []
    i = 1
    while i < len(parts) - 1:
        sections.append((parts[i].strip(), parts[i + 1].strip()))
        i += 2
    return intro, sections


class _ChangelogSection(QFrame):
    def __init__(self, version_title: str, body_markdown: str, parent=None, expanded: bool = False):
        super().__init__(parent)
        self.setStyleSheet(f"""
            QFrame {{
                background: {BG_ELEVATED};
                border: none;
                border-radius: {R_MD}px;
            }}
        """)
        self._expanded = expanded

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        header = QWidget()
        header.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        header.setFixedHeight(46)
        header.setStyleSheet("background: transparent; border: none;")
        h_lay = QHBoxLayout(header)
        h_lay.setContentsMargins(16, 0, 16, 0)
        h_lay.setSpacing(10)

        title_lbl = QLabel(f"{tr('settings.update.title')} {version_title}")
        title_lbl.setStyleSheet(f"color: {TEXT}; font-size: 13px; font-weight: 600; background: transparent; border: none;")
        h_lay.addWidget(title_lbl, 1)

        self._icons_dir = os.path.join(get_base_dir(), "icons")
        self._chevron = QLabel()
        self._chevron.setFixedSize(14, 14)
        self._update_chevron()
        h_lay.addWidget(self._chevron)

        outer.addWidget(header)

        self._body_lbl = QLabel()
        self._body_lbl.setWordWrap(True)
        self._body_lbl.setTextFormat(Qt.TextFormat.RichText)
        self._body_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._body_lbl.setOpenExternalLinks(True)
        self._body_lbl.setStyleSheet(f"""
            QLabel {{
                color: {TEXT_MID}; font-size: 12px; background: transparent;
                border: none; border-top: 1px solid {BORDER};
                padding: 12px 16px 16px 16px;
            }}
        """)
        self._body_lbl.setText(_markdown_to_html(body_markdown))
        self._body_lbl.setVisible(self._expanded)
        outer.addWidget(self._body_lbl)

        header.mousePressEvent = lambda e: self._toggle()

    def _update_chevron(self):
        name = "arrow_down.svg" if self._expanded else "arrow_right.svg"
        path = os.path.join(self._icons_dir, name)
        if os.path.isfile(path):
            self._chevron.setPixmap(render_svg_icon(path, 14, ACCENT))

    def _toggle(self):
        self._expanded = not self._expanded
        self._body_lbl.setVisible(self._expanded)
        self._update_chevron()


def build_changelog_dialog(parent, changelog_text: str, app_version: str) -> ThemedDialog:
    dlg = ThemedDialog(parent, title=f"VoidRoute v{app_version}: {tr('settings.changelog.title')}", width=620)
    dlg.setMinimumHeight(520)
    dlg.setMaximumHeight(720)

    intro, sections = _parse_changelog_sections(changelog_text)

    if intro:
        intro_lbl = QLabel(intro)
        intro_lbl.setWordWrap(True)
        intro_lbl.setStyleSheet(f"color: {TEXT_SEC}; font-size: 12px; background: transparent; border: none;")
        dlg.body.addWidget(intro_lbl)

    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setStyleSheet("background: transparent; border: none;")
    holder = QWidget()
    holder.setStyleSheet("background: transparent;")
    holder_lay = QVBoxLayout(holder)
    holder_lay.setContentsMargins(0, 0, 0, 0)
    holder_lay.setSpacing(8)

    for title, body in sections:
        holder_lay.addWidget(_ChangelogSection(title, body, expanded=False))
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
