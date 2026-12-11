from __future__ import annotations

import logging
import os
from typing import Optional

from PyQt6 import sip
from PyQt6.QtCore import (
    QObject,
    QPoint,
    QPointF,
    QRectF,
    Qt,
    QTimer,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetricsF,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from core.servers.countries import clean_remark
from ui.i18n import mark_text, tr
from ui.theme import (
    ACCENT,
    BG,
    BG_ELEVATED,
    BG_SURFACE,
    BORDER,
    BORDER_LIT,
    ERROR,
    ON_SECONDARY_CONTAINER,
    R_CARD,
    SECONDARY_CONTAINER,
    SUCCESS,
    TEXT,
    TEXT_MID,
    TEXT_SEC,
    WARNING,
)

from .widgets.chrome_helpers import no_subpixel_aa
from .widgets.flags import FlagCache
from .widgets.pixmaps import (
    render_svg_icon,
    scale_pixmap_for_display,
    screen_device_pixel_ratio,
)
from .widgets.special_flags import SPECIAL_FLAG_ICONS
from .widgets.text_metrics import draw_text, lift_css, ui_font

logger = logging.getLogger("VoidRoute.Tray")

_IC   = 20
_RL   = 14
_RR   = 14
_GAP  = 14
_ROW_H = 44
_ROW_R = 14
_CARD_R = 16
_FONT_PX = 14
_ICON_PX = 20
_CHIP_H = 24

def _menu_qss() -> str:
    return f"""
QMenu {{
    background: {BG_SURFACE};
    border: 1px solid {BORDER_LIT};
    border-radius: {R_CARD}px;
    color: {TEXT};
    font-size: {_FONT_PX}px;
    font-family: "Roboto", "Segoe UI Variable Text", "Segoe UI", sans-serif;
    padding: 8px;
}}
QMenu::item {{ padding: 0; margin: 0; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: 6px 14px; }}
QMenu::right-arrow {{ image: none; width: 0; }}
"""


def _label_style(color: str, weight: int = 400) -> str:
    return (
        f"color: {color}; font-size: {_FONT_PX}px; font-weight: {weight}; "
        f"background: transparent; border: none; {lift_css(_FONT_PX, weight)}"
    )


def _make_shield_icon(color: Optional[str] = None, size: int = 64) -> QPixmap:
    color = color if color is not None else TEXT_SEC
    px = QPixmap(size, size); px.fill(QColor(0, 0, 0, 0))
    p = QPainter(px); p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = size / 20.0
    path = QPainterPath()
    path.moveTo(10*s, 2*s); path.lineTo(3.5*s, 4.5*s)
    path.lineTo(3.5*s, 9.5*s)
    path.cubicTo(3.5*s, 13.5*s, 6.5*s, 17*s, 10*s, 18*s)
    path.cubicTo(13.5*s, 17*s, 16.5*s, 13.5*s, 16.5*s, 9.5*s)
    path.lineTo(16.5*s, 4.5*s); path.closeSubpath()
    p.setBrush(QBrush(QColor(color))); p.setPen(QColor(0, 0, 0, 0))
    p.drawPath(path)
    if color == SUCCESS:
        pen = QPen(QColor(BG)); pen.setWidthF(1.8*s)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap); p.setPen(pen)
        p.setBrush(QColor(0, 0, 0, 0))
        p.drawLine(int(7*s), int(10*s), int(9*s), int(12*s))
        p.drawLine(int(9*s), int(12*s), int(13*s), int(8*s))
    p.end(); return px


def _make_dot_icon(color: str, size: int = 16) -> QPixmap:
    px = QPixmap(size, size); px.fill(QColor(0, 0, 0, 0))
    p = QPainter(px); p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(QBrush(QColor(color))); p.setPen(QColor(0, 0, 0, 0))
    p.drawEllipse(QPointF(size/2, size/2), size*0.25, size*0.25)
    p.end(); return px


def _make_flag_tray(flag_px: Optional[QPixmap], size: int = 64) -> Optional[QPixmap]:
    if flag_px is None or flag_px.isNull():
        return None
    dpr = screen_device_pixel_ratio()
    scaled = scale_pixmap_for_display(flag_px, size, size, dpr)
    physical = round(size * dpr)
    canvas = QPixmap(physical, physical); canvas.fill(QColor(0, 0, 0, 0))
    p = QPainter(canvas); p.setRenderHint(QPainter.RenderHint.Antialiasing)
    clip = QPainterPath(); clip.addRoundedRect(0, 0, physical, physical, physical*0.12, physical*0.12)
    p.setClipPath(clip)
    p.drawPixmap((physical-scaled.width())//2, (physical-scaled.height())//2, scaled)
    p.end()
    canvas.setDevicePixelRatio(dpr)
    return canvas


def _make_flag_menu(flag_px: Optional[QPixmap], size: int = 18) -> Optional[QPixmap]:
    if flag_px is None or flag_px.isNull():
        return None
    return scale_pixmap_for_display(flag_px, size, size, screen_device_pixel_ratio())


def _render_svg(svg_path: str, color: str, size: int) -> Optional[QPixmap]:
    if not os.path.isfile(svg_path):
        return None
    return render_svg_icon(svg_path, size, color, device_pixel_ratio=screen_device_pixel_ratio())


class _StatusDot(QWidget):
    def __init__(self, color: str, text: str, parent=None):
        super().__init__(parent)
        self._color = QColor(color)
        self._text = text
        self.setFixedHeight(_CHIP_H)
        self.set_status(color, text)

    def _font(self) -> QFont:
        return ui_font(12)

    def set_status(self, color: str, text: str):
        self._color = QColor(color)
        self._text = text
        text_w = QFontMetricsF(self._font()).horizontalAdvance(text)
        self.setFixedWidth(int(text_w) + 2 * 10 + 6 + 6 + 1)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        tint = QColor(self._color)
        tint.setAlphaF(0.16)
        p.setBrush(tint)
        p.drawRoundedRect(QRectF(self.rect()), _CHIP_H / 2, _CHIP_H / 2)
        p.setBrush(self._color)
        p.drawEllipse(QPointF(10 + 3, self.height() / 2), 3, 3)
        p.setPen(self._color)
        draw_text(p, QRectF(10 + 6 + 6, 0, self.width() - 10 - 6 - 6, self.height()), self._text, self._font())


def _status_dot(color: str, label: str) -> _StatusDot:
    return _StatusDot(color, label)


class _RoundedMenu(QMenu):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setWindowFlags(
            self.windowFlags()
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        _menu_font = self.font()
        _menu_font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.NoSubpixelAntialias)
        self.setFont(_menu_font)
        self.setMouseTracking(True)
        self.setStyleSheet(_menu_qss())
        self._hovered_row: Optional[_ClickableRow] = None
        self.hovered.connect(self._on_action_hovered)

    def clear(self):
        self._hovered_row = None
        super().clear()

    def _on_action_hovered(self, action):
        widget = action.defaultWidget() if hasattr(action, "defaultWidget") else None
        if (
            self._hovered_row is not None
            and self._hovered_row is not widget
            and not sip.isdeleted(self._hovered_row)
        ):
            self._hovered_row.set_hovered(False)
        if isinstance(widget, _ClickableRow):
            widget.set_hovered(True)
            self._hovered_row = widget
        else:
            self._hovered_row = None

    def leaveEvent(self, e):
        if self._hovered_row is not None and not sip.isdeleted(self._hovered_row):
            self._hovered_row.set_hovered(False)
        self._hovered_row = None
        super().leaveEvent(e)


class _ClickableRow(QWidget):
    clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(_ROW_H)
        self._hovered = False
        self._active = False
        self._danger = False
        self._hover_label: Optional[QLabel] = None
        self._hover_text_color: Optional[str] = None
        self._base_label_style: Optional[str] = None

    def set_hover_label(self, label: QLabel, hover_color: str):
        self._hover_label = label
        self._hover_text_color = hover_color
        self._base_label_style = label.styleSheet()
        self._danger = True

    def set_active(self, active: bool):
        self._active = active
        self.update()

    def set_hovered(self, hovered: bool):
        self._hovered = hovered
        if self._hover_label is not None and self._hover_text_color and self._base_label_style is not None:
            self._hover_label.setStyleSheet(
                _label_style(self._hover_text_color) if hovered else self._base_label_style
            )
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        rect = QRectF(self.rect())
        if self._active:
            p.setBrush(QColor(SECONDARY_CONTAINER))
            p.drawRoundedRect(rect, _ROW_R, _ROW_R)
        if self._hovered:
            layer = QColor(ERROR if self._danger else TEXT)
            layer.setAlpha(34 if self._danger else 20)
            p.setBrush(layer)
            p.drawRoundedRect(rect, _ROW_R, _ROW_R)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(e)

    def enterEvent(self, e):
        self.set_hovered(True)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.set_hovered(False)
        super().leaveEvent(e)


class TrayIcon(QObject):
    show_requested      = pyqtSignal()
    quit_requested      = pyqtSignal()
    connect_requested   = pyqtSignal(int)
    disconnect_requested = pyqtSignal()

    def __init__(self, base_dir: str, parent=None):
        super().__init__(parent)
        self._icons_dir  = os.path.join(base_dir, "icons")

        FlagCache.instance().init_dir(base_dir)

        self._vpn_connected    = False
        self._connected_server = ""
        self._connected_code   = ""
        self._tgws_on          = False
        self._zapret_on        = False
        self._servers: list[dict] = []
        self._active_idx: int = -1

        self._tgws_px: Optional[QPixmap] = _render_svg(
            os.path.join(self._icons_dir, "tab_tgwsproxy.svg"), ACCENT, _ICON_PX
        )
        self._zapret_px: Optional[QPixmap] = _render_svg(
            os.path.join(self._icons_dir, "tab_zapret.svg"), ACCENT, _ICON_PX
        )
        self._servers_px: Optional[QPixmap] = _render_svg(
            os.path.join(self._icons_dir, "tab_servers.svg"), TEXT_MID, _ICON_PX
        )
        self._app_px: Optional[QPixmap] = _render_svg(
            os.path.join(self._icons_dir, "apps.svg"), TEXT_MID, _ICON_PX
        )
        self._arrow_px: Optional[QPixmap] = _render_svg(
            os.path.join(self._icons_dir, "chevron_right.svg"), TEXT_MID, _ICON_PX
        )
        self._check_px: Optional[QPixmap] = _render_svg(
            os.path.join(self._icons_dir, "check.svg"), ON_SECONDARY_CONTAINER, _ICON_PX
        )
        self._quit_px: Optional[QPixmap] = _render_svg(
            os.path.join(self._icons_dir, "power.svg"), TEXT_MID, _ICON_PX
        )

        if not QSystemTrayIcon.isSystemTrayAvailable():
            self._tray = None
            return

        self._tray = QSystemTrayIcon(self)
        self._tray.setToolTip("VoidRoute")
        self._tray.activated.connect(self._on_activated)
        self._build_menu()
        self.set_disconnected()
        self._tray.show()


    def _icon_cell(self, px: Optional[QPixmap], w: int = _IC, h: int = _IC) -> QLabel:
        cell = QLabel()
        cell.setFixedSize(w, h)
        cell.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if px:
            cell.setPixmap(px)
        cell.setStyleSheet("background: transparent;")
        return cell

    def _build_menu(self):
        menu = _RoundedMenu()

        card = self._build_info_card()
        card_wa = QWidgetAction(menu)
        card_wa.setDefaultWidget(card)
        menu.addAction(card_wa)

        menu.addSeparator()

        self._quick_menu = _RoundedMenu(menu)
        self._quick_menu.aboutToShow.connect(self._rebuild_quick_menu)
        qc_row = self._build_static_row(
            icon_px=self._servers_px,
            text_key="tray.quick_connect",
            arrow=True,
        )
        qc_row.clicked.connect(self._show_quick_menu)
        qc_wa = QWidgetAction(menu)
        qc_wa.setDefaultWidget(qc_row)
        self._act_quick_menu_wa = qc_wa
        self._act_quick_menu_wa.setVisible(False)
        menu.addAction(qc_wa)
        self._qc_row = qc_row

        menu.addSeparator()

        open_row = self._build_static_row(icon_px=self._app_px, text_key="tray.open")
        open_row.clicked.connect(self.show_requested)
        open_wa = QWidgetAction(menu)
        open_wa.setDefaultWidget(open_row)
        menu.addAction(open_wa)

        menu.addSeparator()

        quit_row = self._build_static_row(icon_px=self._quit_px, text_key="tray.quit", text_color=TEXT_MID, danger=True)
        quit_row.clicked.connect(self.quit_requested)
        quit_wa = QWidgetAction(menu)
        quit_wa.setDefaultWidget(quit_row)
        menu.addAction(quit_wa)

        self._tray.setContextMenu(menu)
        self._menu = menu

    def _info_row(self, icon_cell: QLabel, label: QLabel, chip: _StatusDot) -> QWidget:
        row = QWidget()
        row.setFixedHeight(_ROW_H)
        row.setStyleSheet("background: transparent;")
        lay = QHBoxLayout(row)
        lay.setContentsMargins(_RL, 0, _RR - 2, 0)
        lay.setSpacing(_GAP)
        lay.addWidget(icon_cell)
        lay.addWidget(label)
        lay.addStretch()
        lay.addWidget(chip)
        return row

    def _build_info_card(self) -> QWidget:
        outer = QWidget()
        outer.setStyleSheet("background: transparent;")
        outer_lay = QVBoxLayout(outer)
        outer_lay.setContentsMargins(0, 0, 0, 0)
        outer_lay.setSpacing(0)

        card = QFrame()
        card.setObjectName("TrayInfoCard")
        card.setStyleSheet(f"QFrame#TrayInfoCard {{ background: {BG_ELEVATED}; border: none; border-radius: {_CARD_R}px; }}")
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(0, 4, 0, 4)
        card_lay.setSpacing(0)

        self._status_icon_lbl = self._icon_cell(None)
        self._location_lbl = QLabel("—")
        self._location_lbl.setStyleSheet(_label_style(TEXT, 600))
        self._location_lbl.setFrameShape(QFrame.Shape.NoFrame)
        no_subpixel_aa(self._location_lbl)
        self._vpn_dot_lbl = _status_dot(TEXT_MID, tr("tray.off"))
        card_lay.addWidget(self._info_row(self._status_icon_lbl, self._location_lbl, self._vpn_dot_lbl))

        self._tgws_icon_lbl = self._icon_cell(self._tgws_px)
        tgws_lbl = QLabel()
        mark_text(tgws_lbl, "tgws.title")
        tgws_lbl.setStyleSheet(_label_style(TEXT_MID))
        tgws_lbl.setFrameShape(QFrame.Shape.NoFrame)
        no_subpixel_aa(tgws_lbl)
        self._tgws_dot_lbl = _status_dot(TEXT_MID, tr("tray.off"))
        card_lay.addWidget(self._info_row(self._tgws_icon_lbl, tgws_lbl, self._tgws_dot_lbl))

        self._zapret_icon_lbl = self._icon_cell(self._zapret_px)
        zapret_lbl = QLabel()
        mark_text(zapret_lbl, "zapret.title")
        zapret_lbl.setStyleSheet(_label_style(TEXT_MID))
        zapret_lbl.setFrameShape(QFrame.Shape.NoFrame)
        no_subpixel_aa(zapret_lbl)
        self._zapret_dot_lbl = _status_dot(TEXT_MID, tr("tray.off"))
        card_lay.addWidget(self._info_row(self._zapret_icon_lbl, zapret_lbl, self._zapret_dot_lbl))

        outer_lay.addWidget(card)
        return outer

    def _build_static_row(
        self,
        icon_px: Optional[QPixmap],
        text_key: str,
        text_color: Optional[str] = None,
        arrow: bool = False,
        danger: bool = False,
    ) -> _ClickableRow:
        text_color = text_color if text_color is not None else TEXT
        row = _ClickableRow()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(_RL, 0, _RR, 0)
        lay.setSpacing(_GAP)

        lay.addWidget(self._icon_cell(icon_px))

        lbl = QLabel()
        mark_text(lbl, text_key)
        lbl.setStyleSheet(_label_style(text_color))
        no_subpixel_aa(lbl)
        lay.addWidget(lbl)
        lay.addStretch()

        if arrow:
            lay.addWidget(self._icon_cell(self._arrow_px, w=_IC, h=_IC))

        if danger:
            row.set_hover_label(lbl, ERROR)

        return row

    def _quick_connect_row(
        self, icon_px: Optional[QPixmap], text: str, active: bool
    ) -> _ClickableRow:
        row = _ClickableRow()
        row.set_active(active)
        lay = QHBoxLayout(row)
        lay.setContentsMargins(_RL, 0, _RR, 0)
        lay.setSpacing(_GAP)

        lay.addWidget(self._icon_cell(icon_px))

        color = ON_SECONDARY_CONTAINER if active else TEXT
        lbl = QLabel(text)
        lbl.setStyleSheet(_label_style(color, 600 if active else 400))
        no_subpixel_aa(lbl)
        lay.addWidget(lbl)
        lay.addStretch()

        if active:
            lay.addWidget(self._icon_cell(self._check_px, w=_IC, h=_IC))

        return row

    def _show_quick_menu(self):
        if not self._quick_menu or not self._qc_row:
            return
        self._rebuild_quick_menu()
        menu_w = self._quick_menu.sizeHint().width()
        pos = self._qc_row.mapToGlobal(QPoint(-menu_w, 0))
        self._quick_menu.popup(pos)

    def set_servers(self, servers: list, active_idx: int = -1):
        if not self._tray:
            return
        self._servers    = servers or []
        self._active_idx = active_idx
        self._act_quick_menu_wa.setVisible(bool(self._servers))
        self._refresh_vpn_row()

    def _rebuild_quick_menu(self):
        if not self._tray:
            return
        self._quick_menu.clear()

        if not self._servers:
            return

        if self._vpn_connected:
            stop_px = _make_dot_icon(ERROR, _ICON_PX)
            d_row = self._quick_connect_row(stop_px, tr("tray.disconnect"), active=False)
            d_row.clicked.connect(self._on_quick_disconnect)
            d_wa = QWidgetAction(self._quick_menu)
            d_wa.setDefaultWidget(d_row)
            self._quick_menu.addAction(d_wa)
            self._quick_menu.addSeparator()

        MAX_ITEMS = 40
        for i, srv in enumerate(self._servers[:MAX_ITEMS]):
            code     = srv.get("country_code", "")
            raw_name = srv.get("remark", "") or tr("tray.server_indexed").format(n=i + 1)
            name     = clean_remark(raw_name, code) if code else raw_name
            flag_px  = self._flag_pixmap(code)
            icon_px  = _make_flag_menu(flag_px, _ICON_PX) if flag_px else _make_dot_icon(TEXT_MID, _ICON_PX)
            is_active = (i == self._active_idx and self._vpn_connected)

            row = self._quick_connect_row(icon_px, name, is_active)
            row.clicked.connect(lambda checked=False, idx=i: self._on_quick_connect(idx))
            wa = QWidgetAction(self._quick_menu)
            wa.setDefaultWidget(row)
            self._quick_menu.addAction(wa)

        if len(self._servers) > MAX_ITEMS:
            self._quick_menu.addSeparator()
            more = self._quick_menu.addAction(
                tr("tray.more_servers").format(n=len(self._servers) - MAX_ITEMS)
            )
            more.triggered.connect(self.show_requested)

    def _on_quick_connect(self, idx: int):
        self._quick_menu.close()
        self._menu.close()
        QTimer.singleShot(0, lambda: self.connect_requested.emit(idx))

    def _on_quick_disconnect(self):
        self._quick_menu.close()
        self._menu.close()
        QTimer.singleShot(0, self.disconnect_requested.emit)


    def _flag_pixmap(self, code: str) -> Optional[QPixmap]:
        if not code:
            return None
        special = SPECIAL_FLAG_ICONS.get(code)
        if special:
            icon_name, color = special
            path = os.path.join(self._icons_dir, icon_name)
            if os.path.isfile(path):
                return render_svg_icon(path, 16, color, device_pixel_ratio=screen_device_pixel_ratio())
            return None
        return FlagCache.instance().get(code.lower())

    def _refresh_vpn_row(self):
        if not self._tray:
            return
        if self._vpn_connected:
            name = self._connected_server or "—"
            code = self._connected_code
            dot_color, dot_text = SUCCESS, tr("tray.on")
        else:
            srv = (
                self._servers[self._active_idx]
                if 0 <= self._active_idx < len(self._servers) else None
            )
            if srv:
                code = srv.get("country_code", "")
                raw_name = srv.get("remark", "") or tr("tray.server_fallback")
                name = clean_remark(raw_name, code) if code else raw_name
            else:
                code, name = "", tr("tray.no_server_selected")
            dot_color, dot_text = TEXT_MID, tr("tray.off")

        self._location_lbl.setText(name)

        flag_px = self._flag_pixmap(code)
        if flag_px:
            px = _make_flag_menu(flag_px, _ICON_PX)
            if px:
                self._status_icon_lbl.setPixmap(px)
            else:
                self._status_icon_lbl.clear()
        else:
            self._status_icon_lbl.clear()

        self._vpn_dot_lbl.set_status(dot_color, dot_text)


    def refresh_flags(self):
        if not self._tray:
            return
        if self._vpn_connected:
            self.set_connected(self._connected_code, self._connected_server)
        else:
            self.set_servers(self._servers, self._active_idx)

    def set_connected(self, country_code: str, server_name: str):
        if not self._tray:
            return
        self._connected_server = server_name
        self._connected_code   = (country_code or "").lower()
        self._vpn_connected    = True
        flag_px = self._flag_pixmap(country_code)
        px = _make_flag_tray(flag_px) if flag_px else _make_shield_icon(SUCCESS)
        self._tray.setIcon(QIcon(px))
        self._tray.setToolTip(f"VoidRoute\n{server_name}")
        self._refresh_vpn_row()
        self.set_servers(self._servers, self._active_idx)

    def set_disconnected(self):
        if not self._tray:
            return
        self._vpn_connected    = False
        self._connected_server = ""
        self._connected_code   = ""
        px = _make_shield_icon(TEXT_SEC)
        self._tray.setIcon(QIcon(px))
        self._tray.setToolTip("VoidRoute")
        self._refresh_vpn_row()
        self.set_servers(self._servers, self._active_idx)

    def set_connecting_with_flag(self, country_code: str, server_name: str):
        if not self._tray:
            return
        flag_px = self._flag_pixmap(country_code)
        px = _make_flag_tray(flag_px) if flag_px else _make_shield_icon(ACCENT)
        self._tray.setIcon(QIcon(px))
        self._tray.setToolTip(f"VoidRoute\n{tr('status.connecting')}")
        self._vpn_dot_lbl.set_status(WARNING, tr('status.connecting'))
        self._location_lbl.setText(server_name or "—")
        row_px = _make_flag_menu(flag_px, _ICON_PX) if flag_px else None
        if row_px:
            self._status_icon_lbl.setPixmap(row_px)
        else:
            self._status_icon_lbl.clear()

    def set_error(self):
        if not self._tray:
            return
        px = _make_shield_icon(ERROR)
        self._tray.setIcon(QIcon(px))
        self._tray.setToolTip(f"VoidRoute\n{tr('status.error')}")
        self._vpn_dot_lbl.set_status(ERROR, tr('status.error'))

    def set_tgws_connected(self, port: int = 0):
        if not self._tray:
            return
        self._tgws_on = True
        self._tgws_dot_lbl.set_status(SUCCESS, tr('tray.on'))

    def set_tgws_stopped(self):
        if not self._tray:
            return
        self._tgws_on = False
        self._tgws_dot_lbl.set_status(TEXT_MID, tr('tray.off'))

    def set_zapret_state(self, on: bool):
        if not self._tray:
            return
        self._zapret_on = on
        self._apply_zapret_dot()

    def _apply_zapret_dot(self):
        if self._zapret_on:
            self._zapret_dot_lbl.set_status(SUCCESS, tr('tray.on'))
        else:
            self._zapret_dot_lbl.set_status(TEXT_MID, tr('tray.off'))

    def hide(self):
        if self._tray:
            self._tray.hide()

    def notify(self, title: str, message: str, level: str = "info", msecs: int = 4000):
        if not self._tray:
            return
        icon = {
            "info": QSystemTrayIcon.MessageIcon.Information,
            "warning": QSystemTrayIcon.MessageIcon.Warning,
            "error": QSystemTrayIcon.MessageIcon.Critical,
            "critical": QSystemTrayIcon.MessageIcon.Critical,
        }[level]
        self._tray.showMessage(title, message, icon, msecs)

    def retranslate(self):
        if not self._tray:
            return
        old_menu = self._menu
        self._build_menu()
        old_menu.deleteLater()

        self._refresh_vpn_row()
        self.set_servers(self._servers, self._active_idx)
        if self._tgws_on:
            self._tgws_dot_lbl.set_status(SUCCESS, tr('tray.on'))
        else:
            self._tgws_dot_lbl.set_status(TEXT_MID, tr('tray.off'))
        self._apply_zapret_dot()

    def retheme(self):
        if not self._tray:
            return
        self._tgws_px = _render_svg(os.path.join(self._icons_dir, "tab_tgwsproxy.svg"), ACCENT, _ICON_PX)
        self._zapret_px = _render_svg(os.path.join(self._icons_dir, "tab_zapret.svg"), ACCENT, _ICON_PX)
        self._servers_px = _render_svg(os.path.join(self._icons_dir, "tab_servers.svg"), TEXT_MID, _ICON_PX)
        self._app_px = _render_svg(os.path.join(self._icons_dir, "apps.svg"), TEXT_MID, _ICON_PX)
        self._arrow_px = _render_svg(os.path.join(self._icons_dir, "chevron_right.svg"), TEXT_MID, _ICON_PX)
        self._check_px = _render_svg(os.path.join(self._icons_dir, "check.svg"), ON_SECONDARY_CONTAINER, _ICON_PX)
        self._quit_px = _render_svg(os.path.join(self._icons_dir, "power.svg"), TEXT_MID, _ICON_PX)

        old_menu = self._menu
        self._build_menu()
        old_menu.deleteLater()

        self._refresh_vpn_row()
        self.set_servers(self._servers, self._active_idx)
        if self._tgws_on:
            self._tgws_dot_lbl.set_status(SUCCESS, tr('tray.on'))
        else:
            self._tgws_dot_lbl.set_status(TEXT_MID, tr('tray.off'))
        self._apply_zapret_dot()

        if self._vpn_connected:
            flag_px = self._flag_pixmap(self._connected_code)
            px = _make_flag_tray(flag_px) if flag_px else _make_shield_icon(SUCCESS)
        else:
            px = _make_shield_icon(TEXT_SEC)
        self._tray.setIcon(QIcon(px))

    def _on_activated(self, reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.DoubleClick,
            QSystemTrayIcon.ActivationReason.Trigger,
        ):
            self.show_requested.emit()
