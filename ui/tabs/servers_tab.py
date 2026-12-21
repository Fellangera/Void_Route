from __future__ import annotations

import os

from PyQt6.QtCore import QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QCursor, QIcon, QPainter
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from core.servers.subscription.awg import normalize_conf

from ..dialogs.base import ThemedMessageBox
from ..dialogs.manual_import import ManualImportDialog
from ..i18n import mark_placeholder, mark_text, mark_tooltip, tr
from ..theme import ACCENT, BG_CARD, ON_ACCENT, R_CARD, TEXT, TEXT_SEC
from ..widgets.controls import SmoothScrollArea
from ..widgets.dropdown import DropdownButton
from ..widgets.icon_buttons import RoundIconButton
from ..widgets.info_popup import InfoPopup
from ..widgets.menu_popup import PopupMenu
from ..widgets.pixmaps import render_svg_icon
from ..widgets.surfaces import BUTTON_HEIGHT, PAGE_MARGINS, caption_label, make_button, page_header, title_label

HEADER_HEIGHT = 72
HEADER_HOVER_INSET = 8
HEADER_HOVER_RADIUS = 18
ICON_TILE = 44
ADD_BUTTON_HEIGHT = 48
EMPTY_ICON_TILE = 80


class SubHeader(QWidget):
    clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._hover = False
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def paintEvent(self, _):
        if not self._hover:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        layer = QColor(TEXT)
        layer.setAlpha(14)
        p.setBrush(layer)
        rect = QRectF(self.rect()).adjusted(HEADER_HOVER_INSET, HEADER_HOVER_INSET, -HEADER_HOVER_INSET, -HEADER_HOVER_INSET)
        p.drawRoundedRect(rect, HEADER_HOVER_RADIUS, HEADER_HOVER_RADIUS)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()


def _show_add_menu(win, anchor: QWidget):
    menu = PopupMenu(os.path.join(win.base_dir, "icons"), win)

    def import_clipboard():
        text = QApplication.clipboard().text().strip()
        if not text:
            ThemedMessageBox.warning(win, tr("servers.clipboard_empty.title"), tr("servers.clipboard_empty.body"))
            return
        QTimer.singleShot(0, lambda: win._add_subscription(normalize_conf(text)))

    def import_file():
        path, _ = QFileDialog.getOpenFileName(
            win, tr("servers.menu.import_file"), "", tr("servers.import_file.filter"),
        )
        if not path:
            return
        name = os.path.splitext(os.path.basename(path))[0]
        try:
            with open(path, encoding="utf-8-sig", errors="replace") as f:
                link = normalize_conf(f.read(), name)
        except OSError as e:
            ThemedMessageBox.warning(win, tr("servers.menu.import_file"), str(e))
            return
        if not link.startswith("vpn://"):
            ThemedMessageBox.warning(win, tr("servers.menu.import_file"), tr("servers.import_file.invalid"))
            return
        QTimer.singleShot(0, lambda: win._add_subscription(link, name))

    def import_manual():
        dlg = ManualImportDialog(win)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        name, url = dlg.get_values()
        if not url:
            return
        QTimer.singleShot(0, lambda: win._add_subscription(url, name))

    menu.add_item("content_paste.svg", tr("servers.menu.import_clipboard"), import_clipboard)
    menu.add_item("file_open.svg", tr("servers.menu.import_file"), import_file)
    menu.add_item("edit.svg", tr("servers.menu.import_manual"), import_manual)
    menu.popup_below(anchor, align_right=True)


def _build_add_button(win):
    btn = make_button("servers.add_button", "filled", ADD_BUTTON_HEIGHT)
    btn.setIcon(QIcon(render_svg_icon(
        os.path.join(win.base_dir, "icons", "plus.svg"), 22, ON_ACCENT, device_pixel_ratio=win.devicePixelRatioF(),
    )))
    btn.setIconSize(QSize(22, 22))
    mark_tooltip(btn, "servers.add_tooltip")
    btn.clicked.connect(lambda: _show_add_menu(win, btn))
    return btn


def _build_empty_state(win) -> QWidget:
    box = QWidget()
    box.setStyleSheet("background: transparent;")
    lay = QVBoxLayout(box)
    lay.setContentsMargins(0, 56, 0, 0)
    lay.setSpacing(10)
    lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

    lay.addWidget(win._svg_icon_box("tab_servers.svg", EMPTY_ICON_TILE, ACCENT), 0, Qt.AlignmentFlag.AlignHCenter)
    lay.addSpacing(8)
    heading = title_label("servers.empty_title", 18)
    heading.setAlignment(Qt.AlignmentFlag.AlignHCenter)
    lay.addWidget(heading)
    hint = caption_label("servers.empty_subtitle")
    hint.setAlignment(Qt.AlignmentFlag.AlignHCenter)
    lay.addWidget(hint)
    lay.addSpacing(10)

    cta = make_button("servers.add_tooltip", "tonal")
    cta.clicked.connect(lambda: _show_add_menu(win, cta))
    lay.addWidget(cta, 0, Qt.AlignmentFlag.AlignHCenter)
    return box


def build_page_servers(win) -> QWidget:
    page = QWidget()
    page.setStyleSheet("background: transparent;")
    lay = QVBoxLayout(page)
    lay.setContentsMargins(*PAGE_MARGINS)
    lay.setSpacing(16)

    win._ping_sort_dropdown = DropdownButton(
        win.base_dir,
        [
            ("none", lambda: tr("servers.sort.none"), "sort_list.svg"),
            ("fast", lambda: tr("servers.sort.fast"), "sort_fast.svg"),
            ("slow", lambda: tr("servers.sort.slow"), "sort_slow.svg"),
        ],
        win.state.ping_sort, show_label=False, tooltip_key="titlebar.ping_sort",
    )
    win._ping_sort_dropdown.changed.connect(win._on_ping_sort_changed)

    actions = QWidget()
    actions.setStyleSheet("background: transparent;")
    actions_lay = QHBoxLayout(actions)
    actions_lay.setContentsMargins(0, 0, 0, 0)
    actions_lay.setSpacing(12)
    actions_lay.addWidget(win._ping_sort_dropdown, 0, Qt.AlignmentFlag.AlignVCenter)
    actions_lay.addWidget(_build_add_button(win), 0, Qt.AlignmentFlag.AlignVCenter)
    lay.addLayout(page_header("servers.title", actions))

    win._subs_empty_lbl = _build_empty_state(win)
    lay.addWidget(win._subs_empty_lbl)

    win._servers_search = QLineEdit()
    mark_placeholder(win._servers_search, "servers.search_placeholder")
    win._servers_search.setFixedHeight(BUTTON_HEIGHT)
    win._servers_search.setStyleSheet(win._input_style())
    win._servers_search.textChanged.connect(win._apply_server_filter)
    lay.addWidget(win._servers_search)

    win._servers_no_match = caption_label("servers.search_empty")
    win._servers_no_match.setAlignment(Qt.AlignmentFlag.AlignHCenter)
    win._servers_no_match.hide()
    lay.addWidget(win._servers_no_match)

    subs_scroll = SmoothScrollArea()
    subs_scroll.setWidgetResizable(True)
    subs_scroll.setFrameShape(QFrame.Shape.NoFrame)
    subs_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    subs_scroll.setStyleSheet("background: transparent; border: none;")
    win._subs_container = QWidget()
    win._subs_container.setStyleSheet("background: transparent;")
    win._subs_layout = QVBoxLayout(win._subs_container)
    win._subs_layout.setContentsMargins(0, 0, 6, 0)
    win._subs_layout.setSpacing(16)
    win._subs_layout.addStretch(1)
    subs_scroll.setWidget(win._subs_container)
    lay.addWidget(subs_scroll, 1000)

    win._sub_cards = {}
    return page


def build_subscription_card(win, sub_id: str) -> QFrame:
    icons_dir = os.path.join(win.base_dir, "icons")

    group_card = QFrame()
    group_card.setObjectName("SubGroupCard")
    group_card.setStyleSheet(f"""
        QFrame#SubGroupCard {{ background: {BG_CARD}; border: none; border-radius: {R_CARD}px; }}
        QLabel {{ border: none; background: transparent; }}
    """)
    group_lay = QVBoxLayout(group_card)
    group_lay.setContentsMargins(0, 0, 0, 0)
    group_lay.setSpacing(0)

    header = SubHeader()
    header.setFixedHeight(HEADER_HEIGHT)
    header_lay = QHBoxLayout(header)
    header_lay.setContentsMargins(18, 0, 14, 0)
    header_lay.setSpacing(14)
    header_lay.addWidget(win._svg_icon_box("tab_servers.svg", ICON_TILE, ACCENT), 0, Qt.AlignmentFlag.AlignVCenter)

    texts = QVBoxLayout()
    texts.setSpacing(2)
    texts.setAlignment(Qt.AlignmentFlag.AlignVCenter)
    title_lbl = QLabel()
    mark_text(title_lbl, "servers.default_title")
    title_lbl.setStyleSheet(f"color: {TEXT}; font-size: 17px; font-weight: 600;")
    meta_lbl = QLabel("")
    meta_lbl.setStyleSheet(f"color: {TEXT_SEC}; font-size: 12px; font-weight: 600;")
    texts.addWidget(title_lbl)
    texts.addWidget(meta_lbl)
    header_lay.addLayout(texts, 1)

    btn_info = RoundIconButton(os.path.join(icons_dir, "info.svg"))
    mark_tooltip(btn_info, "servers.info_tooltip")
    btn_fetch = RoundIconButton(os.path.join(icons_dir, "refresh.svg"))
    mark_tooltip(btn_fetch, "servers.refresh_tooltip")
    btn_more = RoundIconButton(os.path.join(icons_dir, "more_vertical.svg"))
    mark_tooltip(btn_more, "servers.actions_tooltip")
    chevron = RoundIconButton(os.path.join(icons_dir, "chevron_down.svg"))
    for btn in (btn_info, btn_fetch, btn_more, chevron):
        header_lay.addWidget(btn, 0, Qt.AlignmentFlag.AlignVCenter)
    group_lay.addWidget(header)

    body = QWidget()
    body.setStyleSheet("background: transparent;")
    servers_layout = QVBoxLayout(body)
    servers_layout.setContentsMargins(8, 0, 8, 10)
    servers_layout.setSpacing(2)
    servers_layout.addStretch()
    group_lay.addWidget(body)

    card_state = {
        "card": group_card,
        "title_lbl": title_lbl,
        "meta_lbl": meta_lbl,
        "btn_info": btn_info,
        "btn_fetch": btn_fetch,
        "btn_more": btn_more,
        "chevron": chevron,
        "body": body,
        "servers_layout": servers_layout,
        "info_rows": [],
        "collapsed": False,
    }

    btn_fetch.clicked.connect(lambda checked=False, sid=sub_id: win._sync_sub(sid))
    btn_more.clicked.connect(lambda checked=False, sid=sub_id: win._show_sub_menu(sid))
    btn_info.clicked.connect(lambda: InfoPopup(card_state["info_rows"], win).show_below(btn_info))

    def toggle():
        card_state["collapsed"] = not card_state["collapsed"]
        collapsed = card_state["collapsed"]
        body.setVisible(not collapsed)
        chevron.set_svg(os.path.join(icons_dir, "chevron_right.svg" if collapsed else "chevron_down.svg"))

    header.clicked.connect(toggle)
    chevron.clicked.connect(toggle)

    win._sub_cards[sub_id] = card_state
    return group_card
