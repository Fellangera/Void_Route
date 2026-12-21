from __future__ import annotations

import logging
import os
import threading
from typing import Optional

from PyQt6.QtCore import QPoint, Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from common.paths import get_base_dir
from core.engine.singbox import SingBoxManager
from core.state import AppState

from .controllers.connection_controller import ConnectionMixin
from .controllers.routing_controller import RoutingMixin
from .controllers.settings_controller import SettingsMixin
from .controllers.subscription_controller import SubscriptionMixin
from .controllers.tgws_controller import TgwsMixin
from .controllers.update_controller import UpdateMixin
from .controllers.zapret_controller import ZapretMixin
from .dialogs.base import ThemedMessageBox
from .i18n import retranslate_all, set_language, tr
from .shell.deeplink import DeepLinkMixin
from .shell.frame import FrameMixin
from .shell.lifecycle import LifecycleMixin
from .shell.sidebar import SidebarMixin
from .shell.theme_live import ThemeLiveMixin
from .shell.titlebar import TitlebarMixin
from .tabs.home_tab import build_page_home
from .tabs.routing_tab import build_page_routing
from .tabs.servers_tab import build_page_servers
from .tabs.customization_tab import build_page_customization
from .tabs.settings_tab import build_page_settings
from .tabs.tgws_tab import build_page_tgwsproxy
from .tabs.zapret_tab import build_page_zapret
from .theme import (
    full_qss,
    icon_box_qss,
    input_style,
)
from .tray import TrayIcon
from .widgets.flags import FlagCache
from .widgets.pixmaps import render_svg_icon
from .widgets.server_card import ServerCard
from .widgets.workers import (
    CallbackWorker,
    HealthCheckWorker,
    RestartVpnWorker,
    ServerPingWorker,
)

logger = logging.getLogger("VoidRoute")


class VoidRouteWindow(
    DeepLinkMixin,
    FrameMixin,
    LifecycleMixin,
    SidebarMixin,
    TitlebarMixin,
    ThemeLiveMixin,
    ConnectionMixin,
    SubscriptionMixin,
    RoutingMixin,
    TgwsMixin,
    ZapretMixin,
    SettingsMixin,
    UpdateMixin,
    QMainWindow,
):
    tgws_failed = pyqtSignal(str)

    def __init__(
        self,
        base_dir: Optional[str] = None,
        state: Optional[AppState] = None,
        sb_manager: Optional[SingBoxManager] = None,
    ):
        super().__init__()
        self.tgws_failed.connect(self._on_tgws_failed)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
        self.setStyleSheet(full_qss())
        self.setMinimumSize(880, 600)
        self.resize(960, 660)
        self._pending_restore_maximized = False
        self._tgws_running = False
        self._conn_state = "off"
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        self._drag_pos = QPoint()
        self._resize_edge = ""
        self._resize_start_global = QPoint()
        self._resize_start_geom = self.geometry()

        self.base_dir = base_dir if base_dir is not None else get_base_dir()

        self.state = state if state is not None else AppState()
        set_language(self.state.language)
        self._restore_window_geometry()
        self._sb_manager = sb_manager if sb_manager is not None else SingBoxManager(self.base_dir)
        self.manager = self._sb_manager
        FlagCache.instance().init_dir(self.base_dir)
        FlagCache.instance().loaded.connect(self._on_flags_loaded)
        self._init_zapret()

        self._tray = TrayIcon(self.base_dir, self)
        self._tray.show_requested.connect(self._bring_to_front)
        self._tray.quit_requested.connect(self._quit_app)
        self._tray.connect_requested.connect(self._tray_quick_connect)
        self._tray.disconnect_requested.connect(self._tray_quick_disconnect)
        QTimer.singleShot(1000, self._verify_binary_integrity)
        QTimer.singleShot(8000, self._check_updates_on_startup)

        self.servers: list[dict] = []
        self.server_cards: list[ServerCard] = []
        self._favorites: set = set(self.state.favorites)
        self.active_idx = self.state.last_server_index
        self._fetch_threads: dict = {}
        self._ping_worker: Optional[ServerPingWorker] = None
        self._pings: dict[str, int] = {}
        self._ping_sort_timer = QTimer(self)
        self._ping_sort_timer.setSingleShot(True)
        self._ping_sort_timer.setInterval(200)
        self._ping_sort_timer.timeout.connect(self._apply_ping_sort)
        self._card_queue: list[tuple] = []
        self._card_timer = QTimer(self)
        self._card_timer.setSingleShot(True)
        self._card_timer.timeout.connect(self._build_card_batch)
        self._restart_worker: Optional[RestartVpnWorker] = None
        self._stop_worker: Optional[QThread] = None
        self._killswitch_worker: Optional[CallbackWorker] = None
        self._dnsleak_worker: Optional[CallbackWorker] = None
        self._dnsleak_cancel: Optional[threading.Event] = None
        self._update_worker: Optional[CallbackWorker] = None
        self._autostart_worker: Optional[CallbackWorker] = None
        self._health_timer = QTimer(self)
        self._health_timer.setInterval(45_000)
        self._health_timer.timeout.connect(self._run_health_check)
        self._health_worker: Optional[HealthCheckWorker] = None
        self._health_fail_count = 0
        self._health_triggered_restart = False
        self._sub_age_timer = QTimer(self)
        self._sub_age_timer.setInterval(60_000)
        self._sub_age_timer.timeout.connect(self._update_all_sub_headers)
        self._sub_age_timer.start()
        self._speed_timer = QTimer(self)
        self._speed_timer.setInterval(1000)
        self._speed_timer.timeout.connect(self._sample_speed)
        self._speed_last_sample: Optional[tuple] = None
        self._traffic_worker: Optional[CallbackWorker] = None
        self._connect_start_ts: Optional[float] = None
        self._live_update_timer = QTimer(self)
        self._live_update_timer.setSingleShot(True)
        self._live_update_timer.setInterval(1500)
        self._live_update_timer.timeout.connect(self._apply_routing_live)

        app_icon = QIcon(os.path.join(self.base_dir, "icon.ico"))
        self.setWindowIcon(app_icon)
        QApplication.instance().setWindowIcon(app_icon)

        self._setup_ui()
        self._load_saved()
        self._watch_windows_theme()
        self._listen_for_links()

    def _setup_ui(self):
        root = QWidget()
        root.setObjectName("root")
        self._root = root
        self.setCentralWidget(root)

        root_vbox = QVBoxLayout(root)
        root_vbox.setContentsMargins(0, 0, 0, 0)
        root_vbox.setSpacing(0)

        self._titlebar_widget = self._build_titlebar()
        root_vbox.addWidget(self._titlebar_widget)

        body = QWidget()
        body.setStyleSheet("background: transparent;")
        main_lay = QHBoxLayout(body)
        main_lay.setContentsMargins(0, 0, 0, 0)
        main_lay.setSpacing(0)

        self._sidebar_widget = self._build_sidebar()
        main_lay.addWidget(self._sidebar_widget)

        content_area = QWidget()
        content_area.setStyleSheet("background: transparent;")
        content_vbox = QVBoxLayout(content_area)
        content_vbox.setContentsMargins(0, 0, 0, 0)
        content_vbox.setSpacing(0)

        self.stack = QStackedWidget()
        self.stack.setStyleSheet("background: transparent;")
        content_vbox.addWidget(self.stack)

        main_lay.addWidget(content_area)
        root_vbox.addWidget(body, 1)

        self._apply_chrome_radius()

        self._build_page_home()
        self._build_page_subscriptions()
        self._build_page_routing()
        self._build_page_tgwsproxy()
        self._build_page_zapret()
        self._build_page_settings()
        self._build_page_customization()


    def _build_page_home(self):
        page = build_page_home(self)
        self.stack.addWidget(page)

    def _build_page_subscriptions(self):
        page = build_page_servers(self)
        self.stack.addWidget(page)

    def _build_page_routing(self):
        scroll = build_page_routing(self)
        self.stack.addWidget(scroll)

    def _build_page_tgwsproxy(self):
        scroll = build_page_tgwsproxy(self)
        self.stack.addWidget(scroll)

    def _build_page_zapret(self):
        scroll = build_page_zapret(self)
        self.stack.addWidget(scroll)

    def _build_page_settings(self):
        scroll = build_page_settings(self)
        self.stack.addWidget(scroll)

    def _build_page_customization(self):
        scroll = build_page_customization(self)
        self.stack.addWidget(scroll)


    def _on_language_changed(self, lang: str):
        set_language(lang)
        self.state.language = lang

        retranslate_all(self)

        self._show_state(self._conn_state)
        self._refresh_status_server()

        self._update_mode_label()
        self._update_all_sub_headers()

        if self._tgws_running:
            self._tgws_status_lbl.setText(tr("tgws.status.running"))
            self._tgws_toggle_btn.setText(tr("tgws.stop_button"))
        else:
            self._tgws_status_lbl.setText(tr("tgws.status.stopped"))
            self._tgws_toggle_btn.setText(tr("tgws.start_button"))

        self._zapret_refresh()

        if self._tray is not None:
            self._tray.retranslate()


    def _input_style(self) -> str:
        return input_style()

    def _svg_icon_label(self, name: str, size: int, color: str) -> QLabel:
        lbl = QLabel()
        lbl.setFixedSize(size, size)
        lbl.setStyleSheet("border: none; background: transparent;")
        path = os.path.join(self.base_dir, "icons", name)
        if os.path.exists(path):
            dpr = self.devicePixelRatioF()
            lbl.setPixmap(render_svg_icon(path, size, color, device_pixel_ratio=dpr))
        return lbl

    def _svg_icon_box(self, name: str, size: int, color: str) -> QLabel:
        lbl = QLabel()
        lbl.setFixedSize(size, size)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setStyleSheet(icon_box_qss())
        path = os.path.join(self.base_dir, "icons", name)
        icon_size = int(size * 0.5)
        if os.path.exists(path):
            dpr = self.devicePixelRatioF()
            lbl.setPixmap(render_svg_icon(path, icon_size, color, device_pixel_ratio=dpr))
        return lbl

    def _show_error(self, msg):
        ThemedMessageBox.critical(self, "VoidRoute", msg)

    _EDGE_PX = 8


