from __future__ import annotations

from .i18n import tr

_KIB = 1024
_MIB = _KIB * 1024
_GIB = _MIB * 1024


def format_speed(bytes_per_sec: float) -> str:
    if bytes_per_sec >= _MIB:
        return f"{bytes_per_sec / _MIB:.1f} {tr('units.mbps')}"
    if bytes_per_sec >= _KIB:
        return f"{bytes_per_sec / _KIB:.0f} {tr('units.kbps')}"
    return f"{bytes_per_sec:.0f} {tr('units.bps')}"


def format_bytes(total: float) -> str:
    if total >= _GIB:
        return f"{total / _GIB:.2f} {tr('units.gb')}"
    if total >= _MIB:
        return f"{total / _MIB:.0f} {tr('units.mb')}"
    if total >= _KIB:
        return f"{total / _KIB:.0f} {tr('units.kb')}"
    return f"{total:.0f} {tr('units.b')}"


def format_uptime(seconds: float) -> str:
    total = max(0, int(seconds))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"
