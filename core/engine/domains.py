from __future__ import annotations


def normalize_domain(value: str) -> str:
    d = (value or "").strip()
    if not d:
        return ""
    if "://" in d:
        d = d.split("://", 1)[1]
    d = d.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
    if ":" in d and not d.startswith("["):
        host, _, port = d.rpartition(":")
        if port.isdigit():
            d = host
    return d.strip().strip(".").lower()


def normalize_domain_list(values) -> list[str]:
    seen = set()
    out = []
    for v in values or []:
        d = normalize_domain(v)
        if d and d not in seen:
            seen.add(d)
            out.append(d)
    return out
