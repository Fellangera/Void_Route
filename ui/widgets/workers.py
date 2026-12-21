from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

from PyQt6.QtCore import QThread, pyqtSignal

from core import update
from core.servers.subscription.fetch import fetch_subscription
from zapret.errors import ZapretError
from zapret.lists import apply_ipset_mode
from zapret.tester import expected_probe_count, load_targets, run_target_tests, score_config

from ..i18n import tr


def disconnect_signals(obj, *signals) -> None:
    for signal in signals:
        if obj.receivers(signal):
            signal.disconnect()

logger = logging.getLogger("VoidRoute")


class ServerPingWorker(QThread):
    ping_completed = pyqtSignal(int, int)

    def __init__(self, servers, manager, max_workers: int = 8, parent=None):
        super().__init__(parent)
        self.servers = servers
        self.manager = manager
        self.max_workers = max_workers
        self._stopped = False

    def stop(self):
        self._stopped = True

    def _ping_one(self, srv):
        try:
            return self.manager.ping_server(srv)
        except Exception:
            logger.exception("Ping failed for %s", srv.get("address"))
            return None

    def run(self):
        if not self.servers:
            return
        pool = ThreadPoolExecutor(max_workers=self.max_workers)
        try:
            futures = {
                pool.submit(self._ping_one, srv): idx
                for idx, srv in enumerate(self.servers)
            }
            pending = set(futures)
            deadline = time.monotonic() + 20.0
            while pending and not self._stopped and time.monotonic() < deadline:
                done, pending = wait(pending, timeout=0.5, return_when=FIRST_COMPLETED)
                for fut in done:
                    idx = futures[fut]
                    ms = fut.result()
                    self.ping_completed.emit(idx, ms if ms is not None else -1)
            if not self._stopped:
                for fut in pending:
                    idx = futures[fut]
                    self.ping_completed.emit(idx, -1)
        finally:
            pool.shutdown(wait=False)


class CallbackWorker(QThread):
    result = pyqtSignal(object)

    _active: set = set()
    _active_lock = threading.Lock()

    def __init__(self, func, *args, parent=None, **kwargs):
        super().__init__(parent)
        self._func = func
        self._args = args
        self._kwargs = kwargs

    def run(self):
        with CallbackWorker._active_lock:
            CallbackWorker._active.add(self)
        try:
            try:
                value = self._func(*self._args, **self._kwargs)
            except Exception as e:
                value = e
            self.result.emit(value)
        finally:
            with CallbackWorker._active_lock:
                CallbackWorker._active.discard(self)

    @classmethod
    def wait_all(cls, timeout_ms: int = 6000):
        with cls._active_lock:
            workers = list(cls._active)
        deadline = time.monotonic() + timeout_ms / 1000.0
        for w in workers:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            w.wait(max(0, int(remaining * 1000)))


class HealthCheckWorker(QThread):
    result = pyqtSignal(bool)

    def __init__(self, manager, parent=None):
        super().__init__(parent)
        self.manager = manager

    def run(self):
        self.result.emit(self.manager.probe_tunnel() is not None)


class UpdateDownloadWorker(QThread):
    progress = pyqtSignal(int, int)
    done = pyqtSignal(object)

    def __init__(self, release, parent=None):
        super().__init__(parent)
        self.release = release

    def run(self):
        try:
            self.done.emit(update.download(self.release, self.progress.emit))
        except Exception as e:
            self.done.emit(e)


class FetchThread(QThread):
    done = pyqtSignal(list, str, dict)
    fail = pyqtSignal(str)

    def __init__(self, url):
        super().__init__()
        self.url = url

    def run(self):
        try:
            servers, meta = fetch_subscription(self.url)
            if not servers:
                self.fail.emit(tr("servers.fetch_no_servers"))
                return
            self.done.emit(servers, self.url, meta)
        except Exception as e:
            self.fail.emit(str(e))


class RestartVpnWorker(QThread):
    finished = pyqtSignal(bool, str)

    def __init__(self, manager, srv, routing):
        super().__init__()
        self.manager    = manager
        self.srv        = srv
        self.routing    = routing
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        try:
            ok, msg = self.manager.start(self.srv, self.routing)
            if not self._cancelled:
                self.finished.emit(ok, msg)
        except Exception as e:
            if not self._cancelled:
                self.finished.emit(False, str(e))


class ZapretTestWorker(QThread):
    progress = pyqtSignal(int, int, str)
    scored = pyqtSignal(str, int, int, int)
    failed = pyqtSignal(object)
    done = pyqtSignal(bool)

    def __init__(self, files, runner, strategies, build_args, restore_ipset_mode):
        super().__init__()
        self._files = files
        self._runner = runner
        self._strategies = strategies
        self._build_args = build_args
        self._restore_ipset_mode = restore_ipset_mode
        self._cancelled = threading.Event()

    def cancel(self):
        self._cancelled.set()

    def run(self):
        completed = False
        reported = False
        try:
            self._run_all()
            completed = not self._cancelled.is_set()
        except Exception as exc:
            self.failed.emit(exc)
            reported = True
        finally:
            error = self._cleanup()
            if error is not None and not reported:
                self.failed.emit(error)
            self.done.emit(completed)

    def _cleanup(self):
        error = None
        for action in (self._runner.stop, self._restore_ipset):
            try:
                action()
            except Exception as exc:
                error = error or exc
        return error

    def _restore_ipset(self):
        apply_ipset_mode(self._files.lists, self._restore_ipset_mode)

    def _run_all(self):
        targets = load_targets(self._files.targets)
        total_probes = expected_probe_count(targets)
        apply_ipset_mode(self._files.lists, "any")
        for index, name in enumerate(self._strategies, start=1):
            if self._cancelled.is_set():
                return
            self.progress.emit(index, len(self._strategies), name)
            try:
                self._runner.start(self._build_args(name))
            except ZapretError as exc:
                if exc.key != "zapret.error.crashed":
                    raise
                self.scored.emit(name, 0, total_probes, 0)
                continue
            try:
                results = run_target_tests(targets, self._cancelled)
            finally:
                self._runner.stop()
            if results is None:
                return
            score = score_config(results)
            logger.info("Zapret test %d/%d %s: %d/%d", index, len(self._strategies), name, score.ok, score.total)
            self.scored.emit(name, score.ok, score.total, score.ping_ok)
