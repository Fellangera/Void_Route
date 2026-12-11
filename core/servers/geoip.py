from __future__ import annotations

import array
import bisect
import ipaddress
import logging
import os
import re
import sys
import threading
from typing import Optional

from common.paths import get_base_dir
from core.network.nettools import resolve_ipv4

logger = logging.getLogger("VoidRoute.GeoIP")

_MAGIC = b"VRGEOIP1"

_lock = threading.Lock()
_starts: Optional[array.array] = None
_ends: Optional[array.array] = None
_codes: bytes = b""

_HOSTNAME_RE = re.compile(
    r"^(?=.{1,253}$)(?!-)[A-Za-z0-9-]{1,63}(?<!-)"
    r"(\.(?!-)[A-Za-z0-9-]{1,63}(?<!-))*$"
)


def _db_path() -> str:
    return os.path.join(get_base_dir(), "core", "servers", "data", "geoip_country_v4.bin")


def _ensure_loaded() -> None:
    global _starts, _ends, _codes
    if _starts is not None:
        return
    with _lock:
        if _starts is not None:
            return
        with open(_db_path(), "rb") as f:
            data = f.read()
        if data[:8] != _MAGIC:
            raise ValueError("geoip db: bad magic")
        n = int.from_bytes(data[8:12], "little")
        off = 12
        starts = array.array("I")
        starts.frombytes(data[off:off + 4 * n])
        off += 4 * n
        ends = array.array("I")
        ends.frombytes(data[off:off + 4 * n])
        off += 4 * n
        codes = data[off:off + 2 * n]
        if sys.byteorder != "little":
            starts.byteswap()
            ends.byteswap()
        _starts, _ends, _codes = starts, ends, codes
        logger.info(f"geoip: loaded {n} IPv4 ranges")


def _looks_like_hostname(address: str) -> bool:
    if not address or address.count(".") == 0:
        return bool(_HOSTNAME_RE.match(address or ""))
    labels = address.split(".")
    if all(label.isdigit() for label in labels) and len(labels) == 4:
        return False
    return bool(_HOSTNAME_RE.match(address))


def lookup_country(address: str) -> Optional[str]:
    try:
        ip = ipaddress.IPv4Address(address)
    except ValueError:
        return None
    _ensure_loaded()
    ip_int = int(ip)
    idx = bisect.bisect_right(_starts, ip_int) - 1
    if idx < 0 or idx >= len(_starts):
        return None
    if ip_int > _ends[idx]:
        return None
    code = _codes[idx * 2:idx * 2 + 2].decode("ascii", "ignore").lower()
    return code or None


def resolve_and_lookup(address: str, timeout: float = 2.0) -> Optional[str]:
    try:
        ipaddress.IPv4Address(address)
        return lookup_country(address)
    except ValueError:
        pass
    if not _looks_like_hostname(address):
        return None
    resolved = resolve_ipv4(address, timeout)
    if resolved is None:
        return None
    return lookup_country(resolved)
