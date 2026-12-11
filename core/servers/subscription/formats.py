import base64
import binascii
import json
from urllib.parse import unquote, urlparse

from core.servers.subscription.awg import awg_endpoint_to_server
from core.servers.subscription.converters import (
    clash_proxy_to_server,
    singbox_outbound_to_server,
    xray_outbound_to_server,
)
from core.servers.subscription.uri_parsers import KNOWN_SCHEMES, parse_uri


def try_plain_uris(text: str) -> list[dict]:
    servers = []
    for line in text.splitlines():
        line = line.strip()
        if any(line.startswith(s) for s in KNOWN_SCHEMES):
            s = parse_uri(line)
            if s:
                servers.append(s)
    return servers


def try_base64_uris(text: str) -> list[dict]:
    try:
        padded = text + "=" * ((-len(text)) % 4)
        decoded = base64.b64decode(padded, altchars=b"-_", validate=False).decode(
            "utf-8", errors="ignore"
        )
        return try_plain_uris(decoded)
    except (binascii.Error, ValueError):
        return []


def try_naive_config(text: str) -> list[dict]:
    try:
        data = json.loads(text)
    except ValueError:
        return []
    if not isinstance(data, dict):
        return []
    proxy_url = data.get("proxy", "")
    if not proxy_url or not isinstance(proxy_url, str):
        return []
    if not proxy_url.startswith(("https://", "quic://")):
        return []
    p = urlparse(proxy_url)
    if not p.hostname:
        return []
    remark = data.get("remark") or f"Naive {p.hostname}:{p.port or 443}"
    return [{
        "protocol": "naive",
        "remark":   remark,
        "address":  p.hostname,
        "port":     p.port or 443,
        "username": unquote(p.username or ""),
        "password": unquote(p.password or ""),
        "sni":      p.hostname,
        "security": "tls",
        "network":  "tcp",
        "path":     "/",
        "host":     "",
        "pbk":      "",
        "sid":      "",
        "fp":       "chrome",
        "flow":     "",
        "uuid":     "",
        "ping":     None,
    }]


def _normalise_dns_address(entry) -> str | None:
    if isinstance(entry, str):
        addr = entry.strip()
        return addr or None

    if not isinstance(entry, dict):
        return None

    if entry.get("address"):
        return str(entry["address"]).strip() or None

    typ = (entry.get("type") or "").lower()
    server = entry.get("server")
    if not server:
        return None
    port = entry.get("server_port")
    path = entry.get("path") or "/dns-query"

    if typ in ("local", ""):
        return None
    if typ == "https":
        port_part = f":{port}" if port and port != 443 else ""
        return f"https://{server}{port_part}{path}"
    if typ == "tls":
        port_part = f":{port}" if port and port != 853 else ""
        return f"tls://{server}{port_part}"
    if typ in ("quic", "h3"):
        port_part = f":{port}" if port and port != 443 else ""
        return f"h3://{server}{port_part}{path}"
    if typ == "udp":
        return f"{server}:{port}" if port and port != 53 else str(server)
    return str(server)


def _extract_dns_servers(dns_block: dict) -> list[str]:
    if not isinstance(dns_block, dict):
        return []
    raw = dns_block.get("servers") or []
    out: list[str] = []
    for entry in raw:
        addr = _normalise_dns_address(entry)
        if addr and addr not in out:
            out.append(addr)
        if len(out) >= 4:
            break
    return out


XRAY_PROXY_PROTOCOLS = ("vless", "vmess", "trojan", "shadowsocks", "hysteria")


def try_xray_json(text: str) -> list[dict]:
    try:
        data = json.loads(text)
    except ValueError:
        return []

    servers = []
    for cfg in data if isinstance(data, list) else [data]:
        if not isinstance(cfg, dict):
            continue
        for ob in cfg.get("outbounds") or []:
            if ob.get("protocol") not in XRAY_PROXY_PROTOCOLS:
                continue
            server = xray_outbound_to_server(ob, cfg.get("remarks") or ob.get("tag", ""))
            if server:
                servers.append(server)
                break
    return servers


def try_singbox_json(text: str) -> list[dict]:
    try:
        data = json.loads(text)
    except ValueError:
        return []
    if not isinstance(data, dict):
        return []

    dns_servers = _extract_dns_servers(data.get("dns", {}))

    outbounds = data.get("outbounds", [])
    servers = []
    for ob in outbounds:
        t = ob.get("type", "")
        if t in ("selector", "urltest", "direct", "block", "dns", ""):
            continue
        s = singbox_outbound_to_server(ob)
        if s:
            if dns_servers:
                s["dns_servers"] = dns_servers
            servers.append(s)
    for endpoint in data.get("endpoints", []):
        if endpoint.get("type") != "wireguard":
            continue
        s = awg_endpoint_to_server(endpoint)
        if s:
            if dns_servers:
                s["dns_servers"] = dns_servers
            servers.append(s)
    return servers


def _extract_clash_dns(text: str) -> list[str]:
    out: list[str] = []
    in_dns = False
    in_nameserver = False
    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        stripped = line.lstrip()
        indent = len(line) - len(stripped)

        if indent == 0 and stripped.rstrip(":") == "dns":
            in_dns = True
            in_nameserver = False
            continue
        if indent == 0 and stripped:
            in_dns = False
            in_nameserver = False
            continue
        if not in_dns:
            continue

        if stripped.startswith("nameserver:"):
            rest = stripped.split(":", 1)[1].strip()
            if rest.startswith("[") and rest.endswith("]"):
                for item in rest.strip("[]").split(","):
                    item = item.strip().strip('"').strip("'")
                    if item and item not in out:
                        out.append(item)
            in_nameserver = not rest
            continue

        if in_nameserver and stripped.startswith("- "):
            item = stripped[2:].strip().strip('"').strip("'")
            if item and item not in out:
                out.append(item)
        elif in_nameserver and stripped and not stripped.startswith("-"):
            in_nameserver = False

        if len(out) >= 4:
            break
    return out


def try_clash_yaml(text: str) -> list[dict]:
    dns_servers = _extract_clash_dns(text)

    servers = []
    in_proxies = False
    current: dict | None = None

    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        stripped = line.lstrip()
        indent = len(line) - len(stripped)

        if stripped in ("proxies:", "proxies: []"):
            in_proxies = True
            current = None
            continue

        if not in_proxies:
            continue

        if line and not line[0].isspace() and ":" in line and not stripped.startswith("-"):
            if current:
                servers.append(current)
                current = None
            in_proxies = False
            continue

        if stripped.startswith("- "):
            if current:
                servers.append(current)
            current = {}
            stripped = stripped[2:]
            indent = indent + 2

        if current is None:
            continue

        if ":" in stripped:
            k, _, v = stripped.partition(":")
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if v:
                current[k] = v

    if current:
        servers.append(current)

    result = []
    for p in servers:
        s = clash_proxy_to_server(p)
        if s:
            if dns_servers:
                s["dns_servers"] = dns_servers
            result.append(s)
    return result
