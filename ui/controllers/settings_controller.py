from __future__ import annotations

import glob
import logging
import os
import shutil
import sys
import threading

from PyQt6.QtWidgets import (
    QFileDialog,
    QMessageBox,
)

from common import autostart
from common.paths import get_logs_dir
from common.version import __version__
from core.engine.integrity import verify_binary
from core.engine.singbox import LOCAL_HTTP_PORT
from core.network import dns_leak, killswitch
from core.state import DEFAULT_STATE

from ..dialogs.about import build_about_dialog
from ..dialogs.base import ThemedMessageBox
from ..dialogs.changelog import build_changelog_dialog
from ..i18n import tr
from ..widgets.workers import CallbackWorker, HealthCheckWorker

logger = logging.getLogger("VoidRoute")


class SettingsMixin:

    def _open_data_folder(self):
        folder = self.state.data_dir
        try:
            os.startfile(folder)
        except OSError as e:
            self._show_error(tr("settings.error.open_folder").format(folder=folder, err=e))

    def _export_logs(self):
        log_dir   = get_logs_dir()
        log_files = sorted(
            glob.glob(os.path.join(log_dir, "voidroute_*.log")),
            key=os.path.getmtime,
        )
        if not log_files:
            self._show_error(tr("settings.export_logs.not_found").format(dir=log_dir))
            return
        dest, _ = QFileDialog.getSaveFileName(
            self, tr("settings.export_logs.dialog_title"), "voidroute_logs.log", tr("settings.export_logs.filter")
        )
        if not dest:
            return
        try:
            if len(log_files) == 1:
                shutil.copy(log_files[0], dest)
            else:
                with open(dest, "w", encoding="utf-8") as out:
                    for lf in log_files:
                        out.write(f"\n{'='*60}\n")
                        out.write(f"  Session: {os.path.basename(lf)}\n")
                        out.write(f"{'='*60}\n")
                        try:
                            with open(lf, encoding="utf-8", errors="replace") as src:
                                out.write(src.read())
                        except Exception as read_err:
                            out.write(f"[Could not read: {read_err}]\n")
        except Exception as e:
            self._show_error(tr("settings.export_logs.failed").format(err=e))

    def _reset_all_settings(self):
        reply = ThemedMessageBox.question(self, tr("settings.reset.confirm_title"),
            tr("settings.reset.confirm_body"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            defaults = DEFAULT_STATE["routing"]
            self.state.set_routing("vpn_domains", list(defaults["vpn_domains"]))
            self.state.set_routing("vpn_processes", list(defaults["vpn_processes"]))
            self.state.set_routing("direct_domains", list(defaults["direct_domains"]))
            self.state.set_routing("direct_processes", list(defaults["direct_processes"]))
            self.state.set_routing("tunnel_mode", defaults["tunnel_mode"])
            self.seg_tunnel.set_value(defaults["tunnel_mode"])
            self._reset_routing()

    def _is_autostart_enabled(self) -> bool:
        return autostart.is_enabled()

    def _on_autostart_changed(self, state: int) -> None:
        enabled = bool(state)
        action = (lambda: autostart.enable(sys.executable)) if enabled else autostart.disable
        self._autostart_worker = CallbackWorker(action)
        self._autostart_worker.result.connect(lambda value: self._on_autostart_result(value, enabled))
        self._autostart_worker.start()

    def _on_autostart_result(self, value, enabled: bool) -> None:
        if not isinstance(value, Exception):
            return
        logger.error("Failed to update autostart: %s", value)
        self._chk_autostart.blockSignals(True)
        self._chk_autostart.setChecked(not enabled)
        self._chk_autostart.blockSignals(False)
        self._show_error(tr("settings.autostart.failed").format(err=value))

    def _verify_binary_integrity(self):
        name = "sing-box"
        ok, reason = verify_binary(name, self.manager.binary, self.state)
        if ok or reason == "missing":
            return
        resp = ThemedMessageBox.warning(
            self, tr("settings.integrity.title"),
            tr("settings.integrity.body").format(name=name),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if resp == QMessageBox.StandardButton.Yes:
            hashes = dict(self.state.binary_hashes)
            hashes.pop(name, None)
            self.state.binary_hashes = hashes
            verify_binary(name, self.manager.binary, self.state)

    def _run_health_check(self):
        if not self.manager.is_running:
            self._health_timer.stop()
            return
        srv = self.manager.current_server
        if not srv:
            return
        if self._health_worker and self._health_worker.isRunning():
            return
        self._health_worker = HealthCheckWorker(self.manager, self)
        self._health_worker.result.connect(self._on_health_result)
        self._health_worker.start()

    def _on_health_result(self, ok: bool):
        if ok:
            self._health_fail_count = 0
            return
        self._health_fail_count += 1
        logger.warning(f"Health check miss #{self._health_fail_count}")
        if self._health_fail_count >= 2 and self.manager.is_running:
            self._health_fail_count = 0
            logger.warning("Health check failed twice in a row — reconnecting")
            if self._tray:
                self._tray.notify(
                    "VoidRoute",
                    tr("settings.health.reconnecting"),
                    level="warning",
                )
            self._health_triggered_restart = True
            self._restart_vpn_silent()

    def _on_killswitch_result(self, result):
        if isinstance(result, Exception):
            logger.warning(f"Kill switch error: {result}")
            return
        ok, msg = result
        if not ok and self._tray:
            self._tray.notify("VoidRoute", tr("settings.killswitch.error").format(msg=msg), level="warning")

    def _on_killswitch_toggled(self, _state):
        enabled = self._chk_killswitch.isChecked()
        self.state.kill_switch = enabled
        if enabled and self.manager.is_running:
            self._killswitch_worker = CallbackWorker(
                killswitch.enable, self.manager.binary
            )
            self._killswitch_worker.result.connect(self._on_killswitch_result)
            self._killswitch_worker.start()
        elif not enabled:
            self._killswitch_worker = CallbackWorker(killswitch.disable)
            self._killswitch_worker.start()

    def _run_dns_leak_test(self):
        if not self.manager.is_running:
            ThemedMessageBox.information(
                self, tr("settings.dnsleak.title"),
                tr("settings.dnsleak.need_connection")
            )
            return
        self._dnsleak_cancel = threading.Event()
        self._dnsleak_worker = CallbackWorker(
            dns_leak.run_check, LOCAL_HTTP_PORT,
            cancel=self._dnsleak_cancel,
            kill_switch_active=self.state.kill_switch,
        )
        self._dnsleak_worker.result.connect(self._on_dns_leak_result)
        self._dnsleak_worker.start()
        if self._tray:
            self._tray.notify("VoidRoute", tr("settings.dnsleak.checking"), level="info")

    def _on_dns_leak_result(self, result):
        if isinstance(result, Exception):
            ThemedMessageBox.warning(self, tr("settings.dnsleak.title"), tr("settings.dnsleak.failed"))
            return
        if not isinstance(result, dict) or not result.get("ok"):
            detail = result.get("detail") if isinstance(result, dict) else None
            ThemedMessageBox.warning(self, tr("settings.dnsleak.title"), detail or tr("settings.dnsleak.failed"))
            return
        title = tr("settings.dnsleak.leaking_title") if result["leaking"] else tr("settings.dnsleak.ok_title")
        ThemedMessageBox.information(
            self, f"DNS leak test — {title}",
            tr("settings.dnsleak.result_body").format(
                detail=result["detail"], tvpn=result["tunneled_ip"], direct=result["direct_ip"]
            )
        )

    def _show_changelog(self):
        path = os.path.join(self.base_dir, "CHANGELOG.md")
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read().strip()
        except OSError:
            ThemedMessageBox.information(
                self, tr("settings.changelog.not_found_title"),
                tr("settings.changelog.not_found_body")
            )
            return

        dlg = build_changelog_dialog(self, text, __version__)
        dlg.exec()

    def _show_about(self):
        dlg = build_about_dialog(self, __version__, self.base_dir, self.manager.binary)
        dlg.exec()
