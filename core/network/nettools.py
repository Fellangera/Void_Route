from __future__ import annotations

import re
import socket
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as ResolveTimeout
from typing import Optional

from common.process import WIN_CREATE_NO_WINDOW

_resolver_pool = ThreadPoolExecutor(max_workers=16, thread_name_prefix="voidroute-dns")


def _resolve(host: str, port: int, timeout: float):
    fut = _resolver_pool.submit(socket.getaddrinfo, host, port, 0, socket.SOCK_STREAM)
    return fut.result(timeout=timeout)


def resolve_ipv4(host: str, timeout: float) -> Optional[str]:
    fut = _resolver_pool.submit(socket.getaddrinfo, host, None, socket.AF_INET, socket.SOCK_STREAM)
    try:
        infos = fut.result(timeout=timeout)
    except (socket.gaierror, ResolveTimeout):
        return None
    return infos[0][4][0]


def tcp_ping(addr: str, port: int, timeout: float = 2.0) -> Optional[int]:
    start = time.monotonic()
    try:
        infos = _resolve(addr, port, timeout)
    except (socket.gaierror, ResolveTimeout):
        return None

    remaining = timeout - (time.monotonic() - start)
    if remaining <= 0:
        return None

    for family, socktype, proto, _canon, sockaddr in infos:
        try:
            with socket.socket(family, socktype, proto) as s:
                s.settimeout(remaining)
                s.connect(sockaddr)
            return int((time.monotonic() - start) * 1000)
        except OSError:
            continue
    return None


def icmp_ping(host: str, count: int = 3, timeout: float = 9.0) -> Optional[int]:
    try:
        r = subprocess.run(
            ["ping", "-n", str(count), "-w", "2000", host],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=timeout, creationflags=WIN_CREATE_NO_WINDOW,
        )
    except subprocess.TimeoutExpired:
        return None
    m = re.search(r"Average\s*=\s*(\d+)\s*ms", r.stdout.decode(errors="ignore"))
    return int(m.group(1)) if m else None


def server_ping_key(server: dict) -> str:
    proto = (server.get("protocol") or "").lower()
    return f"{proto}:{server.get('address', '')}:{server.get('port', '')}"


_BIND_ERROR_HINTS = (
    "address already in use",
    "one usage of each socket address",
    "eaddrinuse",
    "bind:",
    "bind error",
    "listen tcp",
    "listen udp",
    "listen error",
    "port is already allocated",
)


def looks_like_bind_error(message: str) -> bool:
    low = (message or "").lower()
    return any(hint in low for hint in _BIND_ERROR_HINTS)


class PingCache:
    def __init__(self, ttl: float = 120.0):
        self._ttl = ttl
        self._lock = threading.Lock()
        self._store: dict[str, tuple[float, Optional[int]]] = {}

    def get(self, key: str) -> tuple[Optional[int], bool]:
        with self._lock:
            entry = self._store.get(key)
        if entry is None:
            return None, False
        ts, ms = entry
        if time.monotonic() - ts > self._ttl:
            return None, False
        return ms, True

    def set(self, key: str, ms: Optional[int]):
        with self._lock:
            self._store[key] = (time.monotonic(), ms)

    def clear(self):
        with self._lock:
            self._store.clear()


ping_cache = PingCache()


def is_port_free(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
        except OSError:
            return False
        return True
