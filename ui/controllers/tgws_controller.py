from __future__ import annotations

import logging
import os

from PyQt6.QtWidgets import (
    QApplication,
)

from tgwsproxy.service import start_proxy, stop_proxy
from tgwsproxy.settings import save_settings

from ..i18n import tr
from ..theme import (
    ERROR,
    SUCCESS,
    TEXT_SEC,
    WARNING,
)
from ..widgets.workers import CallbackWorker

logger = logging.getLogger("VoidRoute")


class TgwsMixin:

    def _resync_tgws_ui(self):
        if not self._tgws_running:
            return
        self._tgws_status_lbl.setText(tr("tgws.status.running"))
        self._tgws_status_dot.setStyleSheet(f"color: {SUCCESS}; font-size: 8px; border: none; background: transparent;")
        self._tgws_status_lbl.setStyleSheet(f"color: {SUCCESS}; font-size: 11px; font-weight: 600; border: none; background: transparent;")
        self._tgws_toggle_btn.setText(tr("tgws.stop_button"))
        self._tgws_link_edit.setText(self._tgws_build_link())

    def _tgws_build_link(self) -> str:
        host = self._tgws_host.text().strip() or "127.0.0.1"
        port = self._tgws_port.text().strip() or "1443"
        secret = self._tgws_secret.text().strip()
        link_host = host if host not in ("0.0.0.0", "") else "127.0.0.1"
        return f"tg://proxy?server={link_host}&port={port}&secret=dd{secret}"

    def _tgws_open_in_telegram(self):
        url = self._tgws_build_link()
        try:
            os.startfile(url)
        except OSError as exc:
            logger.error("Failed to open Telegram link: %s", exc)
            QApplication.clipboard().setText(url)
            self._show_error(tr("tgws.open_telegram_failed").format(url=url))

    def _tgws_save_config(self, *_):
        self._tgws_config.update({
            "host": self._tgws_host.text().strip() or "127.0.0.1",
            "port": int(self._tgws_port.text().strip() or "1443"),
            "secret": self._tgws_secret.text().strip(),
            "dc_ip": self._tgws_dc_ip.text().strip(),
            "cfproxy": self._tgws_cfproxy.isChecked(),
            "cfproxy_user_domain": self._tgws_cfproxy_domain.text().strip(),
            "cfproxy_worker_domain": self._tgws_cfworker_domain.text().strip(),
            "no_secure": self._tgws_no_secure.isChecked(),
            "h2": self._tgws_h2.isChecked(),
            "autostart": self._tgws_autostart.isChecked(),
        })
        save_settings(self._tgws_cfg_path, self._tgws_config)

    def _tgws_toggle(self):
        if self._tgws_running:
            self._tgws_stop()
        else:
            self._tgws_save_config()
            self._tgws_start()

    def _tgws_start(self):
        try:
            start_proxy(self._tgws_config, self.tgws_failed.emit)
        except ValueError as exc:
            logger.error("Failed to start TgWsProxy: %s", exc)
            self._tgws_show_error()
            self._show_error(tr("tgws.error.dc_config"))
            return
        self._tgws_running = True
        self._tgws_status_lbl.setText(tr("tgws.status.running"))
        self._tgws_status_dot.setStyleSheet(f"color: {SUCCESS}; font-size: 8px; border: none; background: transparent;")
        self._tgws_status_lbl.setStyleSheet(f"color: {SUCCESS}; font-size: 11px; font-weight: 600; border: none; background: transparent;")
        self._tgws_toggle_btn.setText(tr("tgws.stop_button"))
        self._tgws_link_edit.setText(self._tgws_build_link())
        if self._tray:
            self._tray.set_tgws_connected(self._tgws_config["port"])

    def _tgws_show_error(self):
        self._tgws_status_lbl.setText(tr("tgws.status.error"))
        self._tgws_status_dot.setStyleSheet(f"color: {ERROR}; font-size: 8px; border: none; background: transparent;")
        self._tgws_status_lbl.setStyleSheet(f"color: {ERROR}; font-size: 11px; font-weight: 600; border: none; background: transparent;")

    def _on_tgws_failed(self, message_key: str):
        logger.error("TgWsProxy failed: %s", message_key)
        self._tgws_running = False
        self._tgws_toggle_btn.setText(tr("tgws.start_button"))
        self._tgws_link_edit.clear()
        self._tgws_show_error()
        if self._tray:
            self._tray.set_tgws_stopped()
        self._show_error(tr(message_key))

    def _tgws_stop(self):
        self._tgws_running = False
        self._tgws_status_lbl.setText(tr("tgws.status.stopping"))
        self._tgws_status_dot.setStyleSheet(f"color: {WARNING}; font-size: 8px; border: none; background: transparent;")
        self._tgws_status_lbl.setStyleSheet(f"color: {WARNING}; font-size: 11px; font-weight: 600; border: none; background: transparent;")
        self._tgws_toggle_btn.setEnabled(False)
        self._tgws_link_edit.clear()

        def _do_stop():
            stop_proxy()

        def _on_stopped():
            self._tgws_toggle_btn.setEnabled(True)
            self._tgws_status_lbl.setText(tr("tgws.status.stopped"))
            self._tgws_status_dot.setStyleSheet(f"color: {TEXT_SEC}; font-size: 8px; border: none; background: transparent;")
            self._tgws_status_lbl.setStyleSheet(f"color: {TEXT_SEC}; font-size: 11px; font-weight: 600; border: none; background: transparent;")
            self._tgws_toggle_btn.setText(tr("tgws.start_button"))
            if self._tray:
                self._tray.set_tgws_stopped()

        self._tgws_stop_thread = CallbackWorker(_do_stop)
        self._tgws_stop_thread.result.connect(lambda _: _on_stopped())
        self._tgws_stop_thread.start()
