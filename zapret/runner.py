import subprocess
import threading
import time

from common.process import WIN_CREATE_NO_WINDOW

from .errors import ZapretError
from .files import ZapretFiles
from .service import service_state
from .system import WINWS_EXE, enable_tcp_timestamps, is_process_running, require_admin

_START_WAIT_SECONDS = 1.5
_LOG_TAIL_CHARS = 600


class WinwsRunner:
    def __init__(self, files: ZapretFiles):
        self._files = files
        self._proc: subprocess.Popen | None = None
        self._lock = threading.Lock()

    @property
    def is_running(self) -> bool:
        with self._lock:
            return self._proc is not None and self._proc.poll() is None

    def start(self, args: list[str]) -> None:
        require_admin()
        if service_state() == "RUNNING":
            raise ZapretError("zapret.error.service_running")
        if is_process_running(WINWS_EXE):
            raise ZapretError("zapret.error.already_running")
        enable_tcp_timestamps()
        with self._lock:
            with open(self._files.log, "wb") as log:
                self._proc = subprocess.Popen(
                    [self._files.winws, *args],
                    cwd=self._files.bin,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    creationflags=WIN_CREATE_NO_WINDOW,
                )
            proc = self._proc
        deadline = time.monotonic() + _START_WAIT_SECONDS
        while time.monotonic() < deadline and proc.poll() is None:
            time.sleep(0.1)
        if proc.poll() is not None:
            with self._lock:
                self._proc = None
            raise ZapretError("zapret.error.crashed", log=self._log_tail())

    def stop(self) -> None:
        with self._lock:
            proc, self._proc = self._proc, None
        if proc is None or proc.poll() is not None:
            return
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                raise ZapretError("zapret.error.stop_failed") from None

    def _log_tail(self) -> str:
        with open(self._files.log, encoding="utf-8", errors="replace") as f:
            return f.read()[-_LOG_TAIL_CHARS:].strip()
