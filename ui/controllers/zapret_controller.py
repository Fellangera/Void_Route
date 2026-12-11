from __future__ import annotations

import logging
import os
import subprocess
import tempfile

from PyQt6.QtCore import QTimer

from common.paths import zapret_config_path
from zapret.diagnostics import clear_discord_cache, remove_conflicts, run_diagnostics
from zapret.errors import ZapretError
from zapret.fakes import KINDS, current_fake, list_fakes, replace_fake
from zapret.files import ZapretFiles
from zapret.lists import (
    apply_ipset_mode,
    game_filter_ports,
    validate_ports,
)
from zapret.runner import WinwsRunner
from zapret.service import (
    install_service,
    installed_strategy,
    remove_service,
    service_state,
)
from zapret.settings import load_settings, save_settings
from zapret.strategies import build_args, desync_modes, list_strategies
from zapret.tester import best_config
from zapret.youtube_ws import youtube_ws_args
from zapret.hosts import SYSTEM_HOSTS, hosts_status

from ..dialogs.base import StandardButton, ThemedMessageBox
from ..dialogs.zapret_diagnostics import ZapretDiagnosticsDialog
from ..dialogs.zapret_fakes import ZapretFakesDialog
from ..i18n import tr
from ..theme import ERROR, SUCCESS, TEXT_SEC, WARNING
from ..widgets.workers import CallbackWorker, ZapretTestWorker

logger = logging.getLogger("VoidRoute")

_POLL_INTERVAL_MS = 2000


class ZapretMixin:

    def _init_zapret(self):
        self._zapret_settings_path = zapret_config_path()
        self._zapret_settings = load_settings(self._zapret_settings_path)
        self._zapret_files = ZapretFiles(self.base_dir, self.state.data_dir)
        self._zapret_runner = WinwsRunner(self._zapret_files)
        self._zapret_strategies: list[str] = []
        self._zapret_modes: dict[str, list[str]] = {}
        self._zapret_ready = False
        self._zapret_error = ""
        self._zapret_busy = False
        self._zapret_busy_text: str | None = None
        self._zapret_failed = False
        self._zapret_was_running = False
        self._zapret_testing = False
        self._zapret_progress_text = ""
        self._zapret_testing_name = ""
        self._zapret_restore_after_tests = False
        self._zapret_run_scores: dict[str, tuple[int, int]] = {}
        self._zapret_service: tuple[str | None, str | None] = (None, None)
        self._zapret_workers: set = set()
        self._zapret_test_worker: ZapretTestWorker | None = None
        self._zapret_cards: dict = {}

        try:
            self._zapret_files.deploy(self._zapret_settings["ipset_mode"])
            self._zapret_strategies = list_strategies(self._zapret_files.bundle)
            self._zapret_modes = {
                name: desync_modes(self._zapret_build_args(name, "disabled")) for name in self._zapret_strategies
            }
        except ZapretError as exc:
            self._zapret_error = self._zapret_message(exc)
        except OSError as exc:
            self._zapret_error = tr("zapret.error.deploy_failed").format(error=exc)
        else:
            self._zapret_ready = True
            if self._zapret_settings["strategy"] not in self._zapret_strategies:
                self._zapret_settings["strategy"] = self._zapret_strategies[0]
                self._zapret_save()

        self._zapret_timer = QTimer(self)
        self._zapret_timer.setInterval(_POLL_INTERVAL_MS)
        self._zapret_timer.timeout.connect(self._zapret_poll)
        self._zapret_timer.start()

    def _zapret_on_startup(self):
        if not self._zapret_ready:
            return
        self._zapret_query_service(then=self._zapret_startup_actions)

    def _zapret_startup_actions(self):
        if self._zapret_settings["autostart"] and self._zapret_service[0] != "RUNNING":
            self._zapret_start()

    def _zapret_shutdown(self):
        self._zapret_timer.stop()
        if self._zapret_test_worker is not None and self._zapret_test_worker.isRunning():
            self._zapret_test_worker.cancel()
            self._zapret_test_worker.wait(8000)
        self._zapret_runner.stop()

    def _zapret_save(self):
        save_settings(self._zapret_settings_path, self._zapret_settings)

    def _zapret_args(self, name: str) -> list[str]:
        return self._zapret_build_args(name, self._zapret_settings["youtube_ws"])

    def _zapret_build_args(self, name: str, youtube_ws: str) -> list[str]:
        tcp, udp = game_filter_ports(self._zapret_settings)
        files = self._zapret_files
        return build_args(
            files.bundle, name, files.bin, files.lists, files.lua, tcp, udp,
            youtube_ws_args(youtube_ws, files.lua),
        )

    def _zapret_message(self, exc: Exception) -> str:
        if isinstance(exc, ZapretError):
            return tr(exc.key).format(**exc.params)
        return tr("zapret.error.generic").format(error=exc)

    def _zapret_report(self, exc: Exception):
        logger.error("Zapret: %s", exc)
        self._show_error(self._zapret_message(exc))

    def _zapret_info(self, key: str, **params):
        ThemedMessageBox.information(self, "VoidRoute", tr(key).format(**params))

    def _zapret_ask(self, key: str, **params) -> bool:
        answer = ThemedMessageBox.question(self, "VoidRoute", tr(key).format(**params))
        return answer == StandardButton.Yes

    def _zapret_spawn(self, func, on_result):
        worker = CallbackWorker(func)
        self._zapret_workers.add(worker)

        def finished(value):
            self._zapret_workers.discard(worker)
            on_result(value)

        worker.result.connect(finished)
        worker.start()

    def _zapret_run(self, func, on_done, busy_text=None, mark_failed=False, report=True):
        self._zapret_busy = True
        self._zapret_busy_text = busy_text
        self._zapret_refresh()

        def finished(value):
            self._zapret_busy = False
            if isinstance(value, Exception):
                self._zapret_failed = mark_failed
                if report:
                    self._zapret_report(value)
            else:
                self._zapret_failed = False
                on_done(value)
            self._zapret_refresh()

        self._zapret_spawn(func, finished)

    def _zapret_query_service(self, then=None):
        def query():
            state = service_state()
            return state, (installed_strategy() if state else None)

        def done(value):
            if isinstance(value, Exception):
                logger.error("Zapret service query failed: %s", value)
            else:
                self._zapret_service = value
                self._zapret_refresh()
            if then is not None:
                then()

        self._zapret_spawn(query, done)

    def _zapret_poll(self):
        if self._zapret_busy or self._zapret_testing:
            return
        running = self._zapret_runner.is_running
        if self._zapret_was_running and not running:
            self._zapret_failed = True
            self._zapret_refresh()

    def _resync_zapret_ui(self):
        self._zapret_refresh()
        self._zapret_mark_best()

    def _zapret_mark_best(self):
        results = {
            name: (score[0], score[2])
            for name, score in self._zapret_settings["test_results"].items()
            if name in self._zapret_cards
        }
        if not results:
            return
        best = best_config(results)
        for name, score in self._zapret_settings["test_results"].items():
            if name in self._zapret_cards:
                self._zapret_cards[name].set_score((score[0], score[1]), name == best)

    def _zapret_refresh(self):
        running = self._zapret_runner.is_running
        self._zapret_was_running = running
        service_state_name, installed = self._zapret_service
        service_running = service_state_name == "RUNNING"
        idle = self._zapret_ready and not self._zapret_busy and not self._zapret_testing

        if self._zapret_testing:
            text, color = self._zapret_progress_text, WARNING
        elif self._zapret_busy and self._zapret_busy_text:
            text, color = self._zapret_busy_text, WARNING
        elif service_running:
            text, color = tr("zapret.status.service"), SUCCESS
        elif running:
            text, color = tr("zapret.status.running"), SUCCESS
        elif self._zapret_failed:
            text, color = tr("zapret.status.error"), ERROR
        else:
            text, color = tr("zapret.status.stopped"), TEXT_SEC

        self._zapret_status_dot.setStyleSheet(
            f"color: {color}; font-size: 8px; border: none; background: transparent;"
        )
        self._zapret_status_lbl.setStyleSheet(
            f"color: {color}; font-size: 11px; font-weight: 600; border: none; background: transparent;"
        )
        self._zapret_status_lbl.setText(text)

        self._zapret_toggle_btn.setText(tr("zapret.stop_button" if running else "zapret.start_button"))
        self._zapret_toggle_btn.setEnabled(idle and not service_running)

        strategy = installed if service_running and installed else self._zapret_settings["strategy"]
        mode = tr("zapret.mode.service" if service_running else "zapret.mode.process")
        self._zapret_info_lbl.setText(tr("zapret.info").format(strategy=strategy, mode=mode))
        if self._zapret_testing and self._zapret_testing_name:
            self._zapret_strategy_lbl.setText(tr("zapret.strategies.testing_now").format(name=self._zapret_testing_name))
        else:
            self._zapret_strategy_lbl.setText(self._zapret_settings["strategy"])
        for name, card in self._zapret_cards.items():
            card.set_active(name == self._zapret_settings["strategy"])

        self._zapret_test_btn.setText(tr("zapret.strategies.test_stop" if self._zapret_testing else "zapret.strategies.test"))
        self._zapret_test_btn.setEnabled(self._zapret_ready and (self._zapret_testing or not self._zapret_busy))

        if service_state_name is None:
            service_text, service_color = tr("zapret.service.not_installed"), TEXT_SEC
        elif service_running:
            service_text, service_color = tr("zapret.service.running").format(strategy=installed), SUCCESS
        else:
            service_text, service_color = tr("zapret.service.installed").format(strategy=installed), WARNING
        self._zapret_service_lbl.setText(service_text)
        self._zapret_service_lbl.setStyleSheet(
            f"color: {service_color}; font-size: 12px; font-weight: 600; border: none; background: transparent;"
        )
        self._zapret_service_install_btn.setEnabled(idle)
        self._zapret_service_remove_btn.setEnabled(idle and service_state_name is not None)
        for btn in self._zapret_tool_btns:
            btn.setEnabled(idle)

        self._tray.set_zapret_state(running or service_running)

    def _zapret_toggle(self):
        if self._zapret_runner.is_running:
            self._zapret_stop()
        else:
            self._zapret_start()

    def _zapret_start(self):
        if self._zapret_busy or self._zapret_testing or not self._zapret_ready:
            return
        runner = self._zapret_runner
        args = self._zapret_args(self._zapret_settings["strategy"])

        def start():
            runner.stop()
            runner.start(args)

        self._zapret_run(start, lambda _: None, tr("zapret.status.starting"), mark_failed=True)

    def _zapret_stop(self):
        if self._zapret_busy:
            return
        self._zapret_run(self._zapret_runner.stop, lambda _: None, tr("zapret.status.stopping"))

    def _zapret_restart_if_running(self):
        if self._zapret_runner.is_running:
            self._zapret_start()

    def _zapret_select_strategy(self, name: str):
        if self._zapret_busy or self._zapret_testing or name == self._zapret_settings["strategy"]:
            return
        self._zapret_settings["strategy"] = name
        self._zapret_save()
        self._zapret_refresh()
        self._zapret_restart_if_running()

    def _zapret_on_game_filter(self, mode: str):
        self._zapret_settings["game_filter"] = mode
        self._zapret_save()
        self._zapret_restart_if_running()

    def _zapret_on_youtube_ws(self, mode: str):
        self._zapret_settings["youtube_ws"] = mode
        self._zapret_save()
        self._zapret_restart_if_running()

    def _zapret_on_ports(self):
        settings = self._zapret_settings
        try:
            tcp = validate_ports(self._zapret_tcp_ports.text())
            udp = validate_ports(self._zapret_udp_ports.text())
        except ZapretError as exc:
            self._zapret_tcp_ports.setText(settings["game_tcp_ports"])
            self._zapret_udp_ports.setText(settings["game_udp_ports"])
            self._zapret_report(exc)
            return
        self._zapret_tcp_ports.setText(tcp)
        self._zapret_udp_ports.setText(udp)
        if (tcp, udp) == (settings["game_tcp_ports"], settings["game_udp_ports"]):
            return
        settings["game_tcp_ports"] = tcp
        settings["game_udp_ports"] = udp
        self._zapret_save()
        if settings["game_filter"] != "disabled":
            self._zapret_restart_if_running()

    def _zapret_on_ipset(self, mode: str):
        try:
            apply_ipset_mode(self._zapret_files.lists, mode)
        except OSError as exc:
            self._zapret_ipset_seg.set_value(self._zapret_settings["ipset_mode"])
            self._zapret_report(exc)
            return
        self._zapret_settings["ipset_mode"] = mode
        self._zapret_save()
        self._zapret_restart_if_running()

    def _zapret_on_autostart(self, *_):
        self._zapret_settings["autostart"] = self._zapret_autostart.isChecked()
        self._zapret_save()

    def _zapret_install_service(self):
        name = self._zapret_settings["strategy"]
        args = self._zapret_args(name)
        runner = self._zapret_runner
        files = self._zapret_files

        def install():
            runner.stop()
            install_service(files.winws, args, name)
            state = service_state()
            return state, installed_strategy()

        def done(value):
            self._zapret_service = value
            self._zapret_info("zapret.msg.service_installed", strategy=name)

        self._zapret_run(install, done, tr("zapret.status.starting"))

    def _zapret_remove_service(self):
        def remove():
            remove_service()
            return service_state(), None

        def done(value):
            self._zapret_service = value
            self._zapret_info("zapret.msg.service_removed")

        self._zapret_run(remove, done, tr("zapret.status.stopping"))

    def _zapret_toggle_tests(self):
        if self._zapret_testing:
            self._zapret_test_worker.cancel()
            return
        if self._zapret_busy or not self._zapret_ready:
            return
        was_running = self._zapret_runner.is_running
        if was_running:
            if not self._zapret_ask("zapret.msg.test_stops_zapret"):
                return
            self._zapret_runner.stop()
        self._zapret_restore_after_tests = was_running
        self._zapret_run_scores = {}
        worker = ZapretTestWorker(
            self._zapret_files,
            self._zapret_runner,
            self._zapret_strategies,
            self._zapret_args,
            self._zapret_settings["ipset_mode"],
        )
        worker.progress.connect(self._on_zapret_test_progress)
        worker.scored.connect(self._on_zapret_test_scored)
        worker.failed.connect(self._zapret_report)
        worker.done.connect(self._on_zapret_test_done)
        self._zapret_test_worker = worker
        self._zapret_testing = True
        self._zapret_progress_text = tr("zapret.status.testing").format(current=0, total=len(self._zapret_strategies))
        self._zapret_refresh()
        worker.start()

    def _on_zapret_test_progress(self, current: int, total: int, name: str):
        self._zapret_testing_name = name
        self._zapret_progress_text = tr("zapret.status.testing").format(current=current, total=total)
        self._zapret_refresh()

    def _on_zapret_test_scored(self, name: str, ok: int, total: int, ping_ok: int):
        self._zapret_run_scores[name] = (ok, ping_ok)
        self._zapret_settings["test_results"][name] = [ok, total, ping_ok]
        self._zapret_cards[name].set_score((ok, total), False)

    def _on_zapret_test_done(self, completed: bool):
        self._zapret_testing = False
        self._zapret_save()
        self._zapret_mark_best()
        self._zapret_refresh()
        if self._zapret_restore_after_tests:
            self._zapret_start()
        if completed and self._zapret_run_scores:
            best = best_config(self._zapret_run_scores)
            ok, total, _ = self._zapret_settings["test_results"][best]
            if self._zapret_ask("zapret.msg.best_found", name=best, ok=ok, total=total):
                self._zapret_select_strategy(best)

    def _zapret_open_diagnostics(self):
        files = self._zapret_files
        self._zapret_run(lambda: run_diagnostics(files), self._zapret_show_diagnostics)

    def _zapret_show_diagnostics(self, checks):
        dialog = ZapretDiagnosticsDialog(self, checks, self._zapret_fix_conflicts, self._zapret_clear_discord)
        dialog.exec()

    def _zapret_fix_conflicts(self):
        try:
            remove_conflicts()
        except Exception as exc:
            self._zapret_report(exc)
            return
        self._zapret_info("zapret.msg.conflicts_removed")

    def _zapret_clear_discord(self):
        try:
            cleared = clear_discord_cache()
        except Exception as exc:
            self._zapret_report(exc)
            return
        self._zapret_info("zapret.msg.discord_cleared", names=", ".join(cleared))

    def _zapret_check_hosts(self):
        def done(value):
            up_to_date, remote = value
            if up_to_date:
                self._zapret_info("zapret.msg.hosts_ok")
            elif self._zapret_ask("zapret.msg.hosts_outdated"):
                path = os.path.join(tempfile.gettempdir(), "zapret_hosts.txt")
                with open(path, "w", encoding="utf-8") as f:
                    f.write(remote)
                subprocess.Popen(["notepad", path])
                subprocess.Popen(["explorer", f"/select,{SYSTEM_HOSTS}"])

        self._zapret_run(hosts_status, done)

    def _zapret_open_fakes(self):
        bin_dir = self._zapret_files.bin
        try:
            names = list_fakes(bin_dir)
            current = {kind: current_fake(bin_dir, kind) for kind in KINDS}
        except OSError as exc:
            self._zapret_report(exc)
            return
        dialog = ZapretFakesDialog(self, names, current)
        if not dialog.exec():
            return
        changed = {kind: name for kind, name in dialog.selection().items() if name != current[kind]}
        if not changed:
            return
        try:
            for kind, name in changed.items():
                replace_fake(bin_dir, kind, name)
        except OSError as exc:
            self._zapret_report(exc)
            return
        self._zapret_info("zapret.msg.fakes_applied")
        self._zapret_restart_if_running()

    def _zapret_open_lists_folder(self):
        os.startfile(self._zapret_files.lists)
