from __future__ import annotations

import logging
import time

from core.network import killswitch
from core.servers.countries import clean_remark, extract_country_code

from ..formatting import format_uptime
from ..i18n import tr
from ..theme import (
    ERROR,
    SUCCESS,
    TEXT,
    TEXT_MID,
    TEXT_SEC,
    WARNING,
)
from ..widgets.workers import CallbackWorker, RestartVpnWorker, disconnect_signals

logger = logging.getLogger("VoidRoute")


def _flag_code(srv: dict) -> str:
    return srv.get("country_code") or extract_country_code(srv.get("remark", ""))


def _state_view(state: str) -> tuple[str, str, str]:
    return {
        "off": (tr("status.not_connected"), TEXT_MID, TEXT_SEC),
        "connecting": (tr("status.connecting"), TEXT, WARNING),
        "on": (tr("status.connected"), TEXT, SUCCESS),
        "error": (tr("status.error"), ERROR, ERROR),
    }[state]


class ConnectionMixin:

    def _show_state(self, state: str):
        text, text_color, dot_color = _state_view(state)
        self._conn_state = state
        self.btn_power.set_state(state)
        self.lbl_state.setText(text)
        self.lbl_state.setStyleSheet(f"font-size: 30px; font-weight: 700; color: {text_color};")
        self._status_dot.set_color(dot_color)

    def _begin_session_stats(self):
        self._speed_last_sample = None
        self._connect_start_ts = time.monotonic()
        self.speed_card.reset()
        self.traffic_card.reset()
        self.lbl_uptime.setText(format_uptime(0))
        self.lbl_uptime.show()

    def _end_session_stats(self):
        self._speed_last_sample = None
        self._connect_start_ts = None
        self.speed_card.reset()
        self.traffic_card.reset()
        self.lbl_uptime.hide()
        self.lbl_uptime.setText("")

    def _resync_connection_ui(self):
        self._show_state(self._conn_state)
        if not (self.manager.is_running and self.manager.current_server):
            self._refresh_status_server()
            return
        srv = self.manager.current_server
        self._set_status_server(srv)
        if self._tray:
            self._tray.set_connected(_flag_code(srv), clean_remark(srv.get("remark", "")))
        if self._connect_start_ts is not None:
            self.lbl_uptime.setText(format_uptime(time.monotonic() - self._connect_start_ts))
            self.lbl_uptime.show()

    def _toggle_vpn(self):
        if self.manager.is_running:
            self._stop_vpn()
        else:
            self._start_vpn()

    def _start_vpn(self):
        if self.active_idx < 0 or self.active_idx >= len(self.servers):
            self._show_error(tr("vpn.select_server_first"))
            return
        self._live_update_timer.stop()
        srv = self.servers[self.active_idx]
        self._show_state("connecting")
        self.btn_power.setEnabled(False)
        if self._tray:
            code = _flag_code(srv)
            self._tray.set_connecting_with_flag(code, clean_remark(srv.get("remark", "")))
        routing = self._current_routing()
        if self._restart_worker and self._restart_worker.isRunning():
            disconnect_signals(self._restart_worker, self._restart_worker.finished)
            self._restart_worker.cancel()
            self._restart_worker = None
        self._restart_worker = RestartVpnWorker(self.manager, srv, routing)
        self._restart_worker.finished.connect(self._on_start_vpn_done)
        self._restart_worker.start()

    def _on_start_vpn_done(self, ok: bool, msg: str):
        sender = self.sender()
        if sender is not self._restart_worker:
            return
        self.btn_power.setEnabled(True)
        srv = sender.srv
        if ok:
            self._show_state("on")
            if srv:
                self._set_status_server(srv)
            self._update_mode_label()
            if self._tray and srv:
                code = _flag_code(srv)
                self._tray.set_connected(code, clean_remark(srv.get("remark", "")))
            self._health_fail_count = 0
            self._health_timer.start()
            self._speed_timer.start()
            self._begin_session_stats()
            if self.state.kill_switch:
                self._killswitch_worker = CallbackWorker(
                    killswitch.enable, self.manager.binary
                )
                self._killswitch_worker.result.connect(self._on_killswitch_result)
                self._killswitch_worker.start()
        else:
            self._show_state("error")
            if self._tray:
                self._tray.set_error()
            self._show_error(tr("vpn.start_failed").format(msg=msg))

    def _stop_vpn(self):
        self._health_timer.stop()
        self._speed_timer.stop()
        self._end_session_stats()
        if self._restart_worker and self._restart_worker.isRunning():
            disconnect_signals(self._restart_worker, self._restart_worker.finished)
            self._restart_worker.cancel()
            self._restart_worker = None
        self._show_state("off")
        if self._tray:
            self._tray.set_disconnected()
        manager = self.manager

        self._stop_worker = CallbackWorker(manager.stop)
        self._stop_worker.start()
        self._killswitch_worker = CallbackWorker(killswitch.disable)
        self._killswitch_worker.start()

    def _restart_vpn_silent(self, srv=None):
        if not self.manager.is_running:
            return
        if srv is None:
            if self.active_idx < 0 or self.active_idx >= len(self.servers):
                return
            srv = self.servers[self.active_idx]
        routing = self._current_routing()
        if self._restart_worker and self._restart_worker.isRunning():
            disconnect_signals(self._restart_worker, self._restart_worker.finished)
            self._restart_worker.cancel()
            self._restart_worker = None
        self._restart_worker = RestartVpnWorker(self.manager, srv, routing)
        self._restart_worker.finished.connect(self._on_restart_done)
        self._restart_worker.start()

    def _on_restart_done(self, ok: bool, msg: str):
        was_health_triggered = self._health_triggered_restart
        self._health_triggered_restart = False
        srv = self.sender().srv
        if ok:
            if self.manager.is_running:
                self._show_state("on")
                self.btn_power.setEnabled(True)
                self._update_mode_label()
                if srv:
                    self._set_status_server(srv)
                if self._tray and srv:
                    code = _flag_code(srv)
                    self._tray.set_connected(code, clean_remark(srv.get("remark", "")))
                self._health_fail_count = 0
                self._health_timer.start()
                self._speed_timer.start()
                self._begin_session_stats()
                if was_health_triggered and self._tray:
                    self._tray.notify("VoidRoute", tr("tray.reconnected"), level="info")
        else:
            self._health_timer.stop()
            self._speed_timer.stop()
            self._end_session_stats()
            self._show_state("error")
            if self._tray:
                self._tray.set_error()
            if was_health_triggered and self._tray:
                self._tray.notify(
                    "VoidRoute",
                    tr("tray.reconnect_failed"),
                    level="critical",
                )

    def _sample_speed(self):
        if not self.manager.is_running:
            self._speed_last_sample = None
            self.speed_card.reset()
            self.lbl_uptime.hide()
            return

        if self._connect_start_ts is not None:
            self.lbl_uptime.setText(format_uptime(time.monotonic() - self._connect_start_ts))
            self.lbl_uptime.show()

        if self._traffic_worker is not None and self._traffic_worker.isRunning():
            return
        self._traffic_worker = CallbackWorker(self.manager.read_traffic)
        self._traffic_worker.result.connect(self._on_traffic_sample)
        self._traffic_worker.start()

    def _on_traffic_sample(self, sample):
        if not self._speed_timer.isActive():
            return
        if isinstance(sample, Exception):
            logger.debug("Traffic counters unavailable: %s", sample)
            return

        down_total, up_total = sample
        now = time.monotonic()
        self.traffic_card.set_totals(down_total, up_total)

        if self._speed_last_sample is not None:
            prev_t, prev_down, prev_up = self._speed_last_sample
            dt = now - prev_t
            if dt > 0:
                self.speed_card.push(
                    max(0.0, (down_total - prev_down) / dt),
                    max(0.0, (up_total - prev_up) / dt),
                )

        self._speed_last_sample = (now, down_total, up_total)
