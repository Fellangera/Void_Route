import http.client
import logging
import re
import ssl
import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass
from urllib.parse import urlparse

from core.network.nettools import icmp_ping

_TARGET_LINE = re.compile(r'^\s*(\w+)\s*=\s*"([^"]+)"')
_PROBES = (("HTTP", None), ("TLS1.2", ssl.TLSVersion.TLSv1_2), ("TLS1.3", ssl.TLSVersion.TLSv1_3))
_PROBE_TIMEOUT = 4.0
_BATCH_DEADLINE = 45.0
_CANCEL_POLL_SECONDS = 0.2

log = logging.getLogger("VoidRoute")


@dataclass(frozen=True)
class Target:
    name: str
    host: str
    url: str | None


@dataclass(frozen=True)
class TargetResult:
    name: str
    probes: dict[str, str]
    ping_ms: int | None


@dataclass(frozen=True)
class ConfigScore:
    ok: int
    total: int
    ping_ok: int


def load_targets(path: str) -> list[Target]:
    targets = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            match = _TARGET_LINE.match(line)
            if not match:
                continue
            name, value = match.groups()
            if value.upper().startswith("PING:"):
                targets.append(Target(name, value[5:].strip(), None))
            else:
                targets.append(Target(name, urlparse(value).hostname, value))
    return targets


def expected_probe_count(targets: list[Target]) -> int:
    return sum(len(_PROBES) for target in targets if target.url)


def _probe(host: str, version: ssl.TLSVersion | None) -> str:
    context = ssl.create_default_context()
    if version is not None:
        context.minimum_version = version
        context.maximum_version = version
    connection = http.client.HTTPSConnection(host, timeout=_PROBE_TIMEOUT, context=context)
    try:
        connection.request("HEAD", "/")
        connection.getresponse()
        return "OK"
    except ssl.SSLCertVerificationError:
        return "SSL"
    except ssl.SSLError as exc:
        text = str(exc)
        return "UNSUP" if "UNSUPPORTED_PROTOCOL" in text or "NO_PROTOCOLS" in text else "ERROR"
    except (OSError, http.client.HTTPException):
        return "ERROR"
    finally:
        connection.close()


def test_target(target: Target) -> TargetResult:
    probes = {} if target.url is None else {label: _probe(target.host, ver) for label, ver in _PROBES}
    return TargetResult(target.name, probes, icmp_ping(target.host, count=1, timeout=4))


def _unfinished_result(target: Target) -> TargetResult:
    probes = {} if target.url is None else {label: "ERROR" for label, _ in _PROBES}
    return TargetResult(target.name, probes, None)


def run_target_tests(
    targets: list[Target], cancel: threading.Event, deadline: float = _BATCH_DEADLINE
) -> list[TargetResult] | None:
    pool = ThreadPoolExecutor(len(targets))
    started = time.monotonic()
    try:
        futures = [pool.submit(test_target, target) for target in targets]
        pending = set(futures)
        while pending and time.monotonic() - started < deadline:
            if cancel.is_set():
                return None
            _, pending = wait(pending, timeout=_CANCEL_POLL_SECONDS)
        results = [
            future.result() if future.done() else _unfinished_result(target)
            for future, target in zip(futures, targets)
        ]
        stalled = [target.name for future, target in zip(futures, targets) if not future.done()]
        log.info(
            "Zapret targets tested in %.1fs, stalled: %s",
            time.monotonic() - started,
            ", ".join(stalled) or "none",
        )
        return results
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def score_config(results: list[TargetResult]) -> ConfigScore:
    return ConfigScore(
        ok=sum(1 for r in results for token in r.probes.values() if token == "OK"),
        total=sum(len(r.probes) for r in results),
        ping_ok=sum(1 for r in results if r.ping_ms is not None),
    )


def best_config(scores: dict[str, tuple[int, int]]) -> str:
    return max(scores, key=lambda name: scores[name])
