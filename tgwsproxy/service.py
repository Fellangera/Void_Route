import asyncio
import logging
import threading
from typing import Callable, Optional, Tuple

from .diagnostics import diagnose_listen_error
from .proxy import coerce_domain_list, parse_dc_ip_list, proxy_config
from .proxy.tg_ws_proxy import _run
from .proxy.utils import DomainCensorFilter

log = logging.getLogger("tg-mtproto-proxy")
log.addFilter(DomainCensorFilter())

_proxy_thread: Optional[threading.Thread] = None
_async_stop: Optional[Tuple[asyncio.AbstractEventLoop, asyncio.Event]] = None


def apply_proxy_config(settings: dict) -> None:
    pc = proxy_config
    pc.host = settings["host"]
    pc.port = settings["port"]
    pc.secret = settings["secret"]
    pc.dc_redirects = parse_dc_ip_list(
        [item.strip() for item in settings["dc_ip"].split(",") if item.strip()]
    )
    pc.buffer_size = max(4, settings["buf_kb"]) * 1024
    pc.pool_size = max(0, settings["pool_size"])
    pc.fallback_cfproxy = settings["cfproxy"]
    pc.cfproxy_h2_media = settings["h2"]
    pc.cfproxy_user_domains = coerce_domain_list(settings["cfproxy_user_domain"])
    pc.cfproxy_worker_domains = coerce_domain_list(settings["cfproxy_worker_domain"])
    pc.disable_secure = settings["no_secure"]


def _run_proxy_thread(on_error: Callable[[str], None]) -> None:
    global _async_stop

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    stop_ev = asyncio.Event()
    _async_stop = (loop, stop_ev)

    try:
        loop.run_until_complete(_run(stop_event=stop_ev))
    except Exception as exc:
        log.error("Proxy thread crashed: %s", repr(exc))
        on_error(diagnose_listen_error(exc))
    finally:
        pending = [task for task in asyncio.all_tasks(loop) if not task.done()]
        for task in pending:
            task.cancel()
        if pending:
            loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
        loop.run_until_complete(loop.shutdown_asyncgens())
        loop.close()
        _async_stop = None


def start_proxy(settings: dict, on_error: Callable[[str], None]) -> None:
    global _proxy_thread
    if _proxy_thread and _proxy_thread.is_alive():
        log.info("Proxy already running")
        return

    apply_proxy_config(settings)
    log.info("Starting proxy on %s:%d ...", proxy_config.host, proxy_config.port)
    _proxy_thread = threading.Thread(
        target=_run_proxy_thread, args=(on_error,), daemon=True, name="proxy"
    )
    _proxy_thread.start()


def stop_proxy() -> None:
    global _proxy_thread
    if _async_stop:
        loop, stop_ev = _async_stop
        loop.call_soon_threadsafe(stop_ev.set)
        if _proxy_thread:
            _proxy_thread.join(timeout=5)
            if _proxy_thread.is_alive():
                log.warning("Proxy thread did not stop within timeout; port may still be in use")
    _proxy_thread = None
    log.info("Proxy stopped")
