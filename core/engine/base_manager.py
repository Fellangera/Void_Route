from __future__ import annotations

import http.client
import json
import logging
import os
import socket
import subprocess
import threading
import time
import urllib.request
from abc import ABC, abstractmethod
from typing import Optional

from common.paths import engine_config_path
from common.process import WIN_CREATE_NO_WINDOW
from common.result import Result
from core.network.nettools import (
    icmp_ping,
    is_port_free,
    looks_like_bind_error,
    ping_cache,
    server_ping_key,
    tcp_ping,
)
from core.network.system_proxy import set_windows_proxy

LOCAL_SOCKS_PORT = 10808
LOCAL_HTTP_PORT = 10809
LOCAL_API_PORT = 10810
PROBE_HOST = "connectivitycheck.gstatic.com"
PROBE_URL = f"http://{PROBE_HOST}/generate_204"


class BaseCoreManager(ABC):
    engine_name: str = "core"
    exe_name: str = "core.exe"
    exe_subdir: str = "core"
    download_url: str = ""
    hysteria_aliases: tuple = ("hysteria2", "hysteria", "hy2")

    def __init__(self, base_dir: str):
        self.base_dir = base_dir
        self.config_path = engine_config_path()
        self._proc: Optional[subprocess.Popen] = None
        self._current_server: Optional[dict] = None
        self._lock = threading.Lock()
        self.logger = logging.getLogger(f"VoidRoute.{self.engine_name}")
        threading.Thread(target=self._kill_orphans, daemon=True).start()

    @abstractmethod
    def build_config(self, server: dict, routing_rules: dict) -> dict:
        raise NotImplementedError

    @property
    def binary(self) -> str:
        return os.path.join(self.base_dir, "bin", self.exe_subdir, self.exe_name)

    @property
    def is_running(self) -> bool:
        with self._lock:
            return self._proc is not None and self._proc.poll() is None

    @property
    def current_server(self) -> Optional[dict]:
        with self._lock:
            return self._current_server

    def binary_exists(self) -> bool:
        return os.path.isfile(self.binary)

    def start(self, server: dict, routing_rules: dict) -> Result:
        last_err = "Unknown error"
        for attempt in range(3):
            res = self._start_once(server, routing_rules)
            if res.ok:
                return res
            last_err = res.message
            if attempt == 2 or not looks_like_bind_error(res.message):
                return res
            self.logger.warning(
                f"Start attempt {attempt + 1} failed ({res.message[:120]!r}); retrying…"
            )
            self._kill_orphans()
            time.sleep(0.4 * (attempt + 1))
        return Result.failure(last_err)

    def _start_once(self, server: dict, routing_rules: dict) -> Result:
        self._kill_orphans()

        with self._lock:
            self._stop_locked()

            if not self.binary_exists():
                hint = (
                    f"and place {self.exe_name_win} into bin/{self.exe_subdir}/"
                )
                return Result.failure(
                    f"{self.engine_name} binary not found: {self.binary}\n"
                    f"Download {self.engine_name} from {self.download_url}\n"
                    f"{hint}"
                )

            for port, label in ((LOCAL_SOCKS_PORT, "SOCKS"), (LOCAL_HTTP_PORT, "HTTP"), (LOCAL_API_PORT, "API")):
                if not is_port_free(port):
                    return Result.failure(
                        f"Локальный порт {port} ({label}) уже занят (address "
                        f"already in use) другим приложением. Закройте его "
                        f"или освободите порт и попробуйте снова."
                    )

            cfg = self.build_config(server, routing_rules)
            try:
                with open(self.config_path, "w", encoding="utf-8") as f:
                    json.dump(cfg, f, ensure_ascii=False, indent=2)
            except Exception as e:
                return Result.failure(f"Config write error: {e}")

            try:
                self._proc = subprocess.Popen(
                    [self.binary, "run", "-c", self.config_path],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    cwd=os.path.join(self.base_dir, "bin", self.exe_subdir),
                    creationflags=WIN_CREATE_NO_WINDOW,
                )
            except Exception as e:
                return Result.failure(f"Process start error: {e}")

        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline:
            with self._lock:
                if self._proc is None:
                    return Result.failure("Stopped before startup completed")
                if self._proc.poll() is not None:
                    err = self._read_stderr()
                    self._proc = None
                    return Result.failure(f"{self.engine_name} crashed: {err}")
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(0.05)
                if s.connect_ex(("127.0.0.1", LOCAL_SOCKS_PORT)) == 0:
                    break
            time.sleep(0.05)

        with self._lock:
            if self._proc is None:
                return Result.failure("Stopped before startup completed")
            if self._proc.poll() is not None:
                err = self._read_stderr()
                self._proc = None
                return Result.failure(f"{self.engine_name} crashed: {err}")

            set_windows_proxy(True, "127.0.0.1", LOCAL_HTTP_PORT)
            self._current_server = server
            proto = server.get("protocol", "?")
            self.logger.info(
                f"{self.engine_name} started [{proto}]: "
                f"{server.get('remark')} {server['address']}:{server['port']}"
            )
            return Result.success("OK")

    def _read_stderr(self) -> str:
        if self._proc is None or self._proc.stderr is None:
            return ""
        raw: bytes = self._proc.stderr.read()
        return raw.decode(errors="ignore")[-800:]

    def _stop_locked(self) -> None:
        if self._proc and self._proc.poll() is None:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._proc.kill()
        self._proc = None
        self._current_server = None

    def _kill_orphans(self) -> None:
        subprocess.run(
            ["taskkill", "/F", "/IM", self.exe_name],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=WIN_CREATE_NO_WINDOW,
        )

    def stop(self) -> None:
        with self._lock:
            self._stop_locked()
        set_windows_proxy(False, "127.0.0.1", LOCAL_HTTP_PORT)
        threading.Thread(target=self._kill_orphans, daemon=True).start()

    def probe_tunnel(self) -> Optional[int]:
        proxy_url = f"http://127.0.0.1:{LOCAL_HTTP_PORT}"
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url})
        )
        opener.addheaders = [("User-Agent", "ping-check/1.0")]
        start = time.monotonic()
        try:
            opener.open(PROBE_URL, timeout=5)
        except (OSError, http.client.HTTPException):
            return None
        return int((time.monotonic() - start) * 1000)

    def ping_server(self, server: dict) -> Optional[int]:
        proto = (server.get("protocol") or "").lower()
        addr = server.get("address", "")
        port = int(server.get("port", 443))

        current = self.current_server
        is_current = current is not None and server_ping_key(current) == server_ping_key(server)
        if self.is_running and is_current:
            ms = self.probe_tunnel()
            if ms is not None:
                return ms

        cache_key = server_ping_key(server)
        cached_ms, hit = ping_cache.get(cache_key)
        if hit:
            return cached_ms

        ms = None
        if proto in self.hysteria_aliases:
            ms = icmp_ping(addr)

        if ms is None:
            for p in (port, 443, 80):
                ms = tcp_ping(addr, p, timeout=2.0)
                if ms is not None:
                    break

        ping_cache.set(cache_key, ms)
        return ms
