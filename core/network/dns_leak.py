from __future__ import annotations

import http.client
import logging
import threading
import urllib.request
from typing import Optional

logger = logging.getLogger("VoidRoute.DnsLeak")

_IP_ECHO_URLS = [
    "https://api.ipify.org",
    "https://checkip.amazonaws.com",
    "https://icanhazip.com",
]

_PER_REQUEST_TIMEOUT = 4.0


def _fetch_ip(
    proxy_port: Optional[int],
    cancel: Optional[threading.Event] = None,
    timeout: float = _PER_REQUEST_TIMEOUT,
) -> Optional[str]:
    for url in _IP_ECHO_URLS:
        if cancel is not None and cancel.is_set():
            return None
        try:
            if proxy_port:
                proxy_url = f"http://127.0.0.1:{proxy_port}"
                opener = urllib.request.build_opener(
                    urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url})
                )
            else:
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with opener.open(url, timeout=timeout) as r:
                ip = r.read().decode().strip()
            if ip:
                return ip
        except (OSError, http.client.HTTPException, UnicodeDecodeError):
            continue
    return None


def run_check(
    proxy_port: int,
    cancel: Optional[threading.Event] = None,
    kill_switch_active: bool = False,
) -> dict:
    results: dict = {}

    def _tunneled():
        results["tunneled_ip"] = _fetch_ip(proxy_port, cancel)

    t_tunneled = threading.Thread(target=_tunneled, daemon=True)
    t_tunneled.start()

    if kill_switch_active:
        t_tunneled.join()
        return {
            "ok": False,
            "tunneled_ip": results.get("tunneled_ip"),
            "direct_ip": None,
            "leaking": None,
            "detail": (
                "Kill Switch включён и блокирует прямое (не через VPN) "
                "подключение, которое нужно для сравнения. Временно "
                "отключите Kill Switch и повторите проверку."
            ),
        }

    def _direct():
        results["direct_ip"] = _fetch_ip(None, cancel)

    t_direct = threading.Thread(target=_direct, daemon=True)
    t_direct.start()

    t_tunneled.join()
    t_direct.join()

    tunneled_ip = results.get("tunneled_ip")
    direct_ip = results.get("direct_ip")

    if not tunneled_ip or not direct_ip:
        return {
            "ok": False, "tunneled_ip": tunneled_ip, "direct_ip": direct_ip,
            "leaking": None,
            "detail": "Не удалось выполнить проверку — один из запросов не прошёл.",
        }

    leaking = tunneled_ip == direct_ip
    detail = (
        "Похоже, трафик не проходит через туннель: IP через VPN совпадает "
        "с обычным (прямым) подключением."
        if leaking else
        "Трафик проходит через туннель: IP через VPN отличается от прямого "
        "подключения. Это не 100%-гарантия отсутствия DNS-утечки, но "
        "надёжный признак, что запросы действительно уходят через VPN."
    )
    return {
        "ok": True, "tunneled_ip": tunneled_ip, "direct_ip": direct_ip,
        "leaking": leaking, "detail": detail,
    }
