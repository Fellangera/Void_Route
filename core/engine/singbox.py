import ipaddress
import json
import logging
import re
import secrets
import urllib.request
from collections.abc import Callable

from core.engine.base_manager import LOCAL_API_PORT, LOCAL_HTTP_PORT, LOCAL_SOCKS_PORT, PROBE_HOST, BaseCoreManager
from core.engine.domains import normalize_domain_list

logger = logging.getLogger("VoidRoute.SingBox")

__all__ = [
    "SingBoxManager", "build_config", "register_protocol",
    "LOCAL_SOCKS_PORT", "LOCAL_HTTP_PORT", "LOCAL_API_PORT",
]

_LOCAL_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _split_host_port(host_port: str, default_port: int) -> tuple[str, int]:
    if host_port.startswith("["):
        host, _, rest = host_port[1:].partition("]")
        return host, int(rest[1:]) if rest.startswith(":") else default_port
    try:
        ipaddress.ip_address(host_port)
    except ValueError:
        host, _, port = host_port.partition(":")
        return host, int(port) if port else default_port
    return host_port, default_port


def _parse_dns_address(addr: str, tag: str) -> dict:
    if addr.startswith("https://") or addr.startswith("h3://"):
        scheme, _, rest = addr.partition("://")
        host_port, _, path = rest.partition("/")
        host, port = _split_host_port(host_port, 443)
        return {
            "tag": tag, "type": "https" if scheme == "https" else "quic", "server": host,
            "server_port": port,
            "path": "/" + path if path else "/dns-query",
        }
    if addr.startswith("tls://"):
        host, port = _split_host_port(addr[len("tls://"):], 853)
        return {"tag": tag, "type": "tls", "server": host, "server_port": port}
    host, port = _split_host_port(addr, 53)
    return {"tag": tag, "type": "udp", "server": host, "server_port": port}


def _with_domain_resolver(server: dict) -> dict:
    try:
        ipaddress.ip_address(server["server"])
    except ValueError:
        server["domain_resolver"] = "dns-local"
    return server


def _build_dns_block(server: dict, direct_domains: list[str]) -> dict:
    custom = server.get("dns_servers") or []
    if custom:
        main_servers = [
            _with_domain_resolver(_parse_dns_address(addr, f"dns-sub-{i}"))
            for i, addr in enumerate(custom)
        ]
    else:
        main_servers = [{
            "tag": "dns-main", "type": "https",
            "server": "8.8.8.8", "server_port": 443, "path": "/dns-query",
        }]
    final_tag = main_servers[0]["tag"]

    return {
        "servers": [
            *main_servers,
            {"tag": "dns-local", "type": "local"},
        ],
        "rules": [
            {"domain_suffix": [".local", ".lan"], "server": "dns-local"},
            *(
                [{
                    "domain": direct_domains,
                    "domain_suffix": [f".{d}" for d in direct_domains],
                    "server": "dns-local",
                }]
                if direct_domains else []
            ),
        ],
        "final": final_tag,
    }


def build_config(server: dict, routing_rules: dict, api_secret: str) -> dict:
    outbound_proxy = _build_outbound(server)
    is_endpoint = outbound_proxy["type"] == "wireguard"

    vpn_domains      = normalize_domain_list(routing_rules.get("vpn_domains",      []))
    vpn_processes    = routing_rules.get("vpn_processes",    [])
    direct_domains   = normalize_domain_list(routing_rules.get("direct_domains",   []))
    dns_block        = _build_dns_block(server, direct_domains)
    direct_processes = routing_rules.get("direct_processes", [])

    rules = [{"domain": [PROBE_HOST], "outbound": "proxy-out"}]

    def _domain_match_fields(domains: list[str]) -> dict:
        return {
            "domain": domains,
            "domain_suffix": [f".{d}" for d in domains],
        }

    if direct_domains:
        rules.append({**_domain_match_fields(direct_domains), "outbound": "direct"})
    if direct_processes:
        rules.append({"process_name": direct_processes, "outbound": "direct"})

    if vpn_domains:
        rules.append({**_domain_match_fields(vpn_domains), "outbound": "proxy-out"})
    if vpn_processes:
        rules.append({"process_name": vpn_processes, "outbound": "proxy-out"})

    has_vpn_rules = bool(vpn_domains or vpn_processes)
    final_outbound = "direct" if has_vpn_rules else "proxy-out"

    return {
        "log": {"level": "warn"},
        "experimental": {
            "clash_api": {
                "external_controller": f"127.0.0.1:{LOCAL_API_PORT}",
                "secret": api_secret,
            },
        },
        "dns": dns_block,
        "inbounds": [
            {
                "type": "socks",
                "tag":  "socks-in",
                "listen": "127.0.0.1",
                "listen_port": LOCAL_SOCKS_PORT,
            },
            {
                "type": "http",
                "tag":  "http-in",
                "listen": "127.0.0.1",
                "listen_port": LOCAL_HTTP_PORT,
            },
        ],
        **({"endpoints": [outbound_proxy]} if is_endpoint else {}),
        "outbounds": [
            *([] if is_endpoint else [outbound_proxy]),
            {"type": "direct", "tag": "direct"},
        ],
        "route": {
            "rules":                 rules,
            "final":                 final_outbound,
            "auto_detect_interface": True,
            "default_domain_resolver": dns_block["final"],
        },
    }


PROTOCOL_BUILDERS: dict[str, Callable[[dict], dict]] = {}


def register_protocol(*names: str):
    def _decorator(fn: Callable[[dict], dict]) -> Callable[[dict], dict]:
        for name in names:
            PROTOCOL_BUILDERS[name.lower()] = fn
        return fn
    return _decorator


def _build_outbound(s: dict) -> dict:
    proto = (s.get("protocol") or s.get("type") or "vless").lower()
    builder = PROTOCOL_BUILDERS.get(proto)
    if builder is None:
        logger.warning(f"Unknown protocol '{proto}', falling back to VLESS")
        builder = PROTOCOL_BUILDERS["vless"]
    return builder(s)


def _tls_block(s: dict) -> dict | None:
    security = s.get("security", "none")
    if security not in ("tls", "reality"):
        return None
    tls: dict = {
        "enabled":     True,
        "server_name": s.get("sni") or s.get("address", ""),
        "utls": {
            "enabled":     True,
            "fingerprint": s.get("fp", "chrome"),
        },
    }
    if security == "reality":
        tls["reality"] = {
            "enabled":    True,
            "public_key": s.get("pbk", ""),
            "short_id":   s.get("sid", ""),
        }
    return tls


def _transport_block(s: dict) -> dict | None:
    net = s.get("network", "tcp")
    if net == "ws":
        host = s.get("host") or s.get("sni") or s.get("address", "")
        return {
            "type": "ws",
            "path": s.get("path") or "/",
            "headers": {"Host": host},
        }
    elif net == "grpc":
        return {
            "type": "grpc",
            "service_name": (s.get("path") or "").lstrip("/"),
        }
    return None


@register_protocol("vless")
def _build_vless(s: dict) -> dict:
    ob: dict = {
        "type": "vless",
        "tag":  "proxy-out",
        "server":      s["address"],
        "server_port": int(s["port"]),
        "uuid":   s.get("uuid", ""),
        "flow":   s.get("flow", ""),
        "packet_encoding": "xudp",
    }
    tls = _tls_block(s)
    if tls:
        ob["tls"] = tls
    tr = _transport_block(s)
    if tr:
        ob["transport"] = tr
    return ob


@register_protocol("vmess")
def _build_vmess(s: dict) -> dict:
    ob: dict = {
        "type": "vmess",
        "tag":  "proxy-out",
        "server":      s["address"],
        "server_port": int(s["port"]),
        "uuid":     s.get("uuid", ""),
        "alter_id": int(s.get("aid", 0)),
        "security": s.get("cipher", "auto"),
        "packet_encoding": "xudp",
    }
    tls = _tls_block(s)
    if tls:
        ob["tls"] = tls
    tr = _transport_block(s)
    if tr:
        ob["transport"] = tr
    return ob


@register_protocol("trojan")
def _build_trojan(s: dict) -> dict:
    ob: dict = {
        "type": "trojan",
        "tag":  "proxy-out",
        "server":      s["address"],
        "server_port": int(s["port"]),
        "password":    s.get("password", ""),
    }
    tls: dict = {
        "enabled":     True,
        "server_name": s.get("sni") or s.get("address", ""),
        "utls": {
            "enabled":     True,
            "fingerprint": s.get("fp", "chrome"),
        },
    }
    ob["tls"] = tls
    tr = _transport_block(s)
    if tr:
        ob["transport"] = tr
    return ob


@register_protocol("shadowsocks", "ss")
def _build_shadowsocks(s: dict) -> dict:
    return {
        "type": "shadowsocks",
        "tag":  "proxy-out",
        "server":      s["address"],
        "server_port": int(s["port"]),
        "method":   s.get("method", "aes-256-gcm"),
        "password": s.get("password", ""),
    }


@register_protocol("hysteria2")
def _build_hysteria2(s: dict) -> dict:
    sni = s.get("sni", "")
    address = s.get("address", "")

    _ip_re = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")
    sni_resolved = sni if sni and not _ip_re.match(sni) else (
        address if not _ip_re.match(address) else ""
    )

    insecure = bool(s.get("insecure", False))
    if not sni_resolved:
        insecure = True

    tls_block: dict = {
        "enabled":     True,
        "server_name": sni_resolved,
        "insecure":    insecure,
    }

    if s.get("pin_sha256") and not tls_block["insecure"]:
        tls_block["insecure"] = True

    ob: dict = {
        "type":        "hysteria2",
        "tag":         "proxy-out",
        "server":      address,
        "server_port": int(s["port"]),
        "password":    s.get("password", ""),
        "tls":         tls_block,
    }

    obfs_type = s.get("obfs", "")
    obfs_password = s.get("obfs_password", "")
    if obfs_type:
        ob["obfs"] = {
            "type":     obfs_type,
            "password": obfs_password,
        }
        if not tls_block["insecure"]:
            logger.warning(
                "hysteria2 obfs is set but insecure=False — "
                "connection may fail if the server uses a self-signed certificate."
            )

    if s.get("up_mbps"):
        ob["up_mbps"] = int(s["up_mbps"])
    if s.get("down_mbps"):
        ob["down_mbps"] = int(s["down_mbps"])

    return ob


@register_protocol("hysteria")
def _build_hysteria(s: dict) -> dict:
    return {
        "type": "hysteria",
        "tag":  "proxy-out",
        "server":      s["address"],
        "server_port": int(s["port"]),
        "auth_str":    s.get("password", ""),
        "up_mbps":     s.get("up_mbps", 100),
        "down_mbps":   s.get("down_mbps", 100),
        "tls": {
            "enabled":     True,
            "server_name": s.get("sni") or s.get("address", ""),
            "insecure":    s.get("insecure", False),
        },
    }


@register_protocol("naive")
def _build_naive(s: dict) -> dict:
    address = s.get("address", "")
    sni = s.get("sni") or address

    ob: dict = {
        "type": "naive",
        "tag":  "proxy-out",
        "server":      address,
        "server_port": int(s.get("port", 443)),
        "username":    s.get("username", ""),
        "password":    s.get("password", ""),
        "tls": {
            "enabled":     True,
            "server_name": sni,
            "insecure":    bool(s.get("insecure", False)),
        },
    }
    return ob


@register_protocol("awg", "wireguard")
def _build_awg(s: dict) -> dict:
    return {"type": "wireguard", "tag": "proxy-out", **s["endpoint"]}


@register_protocol("tuic")
def _build_tuic(s: dict) -> dict:
    address = s.get("address", "")
    sni = s.get("sni") or address
    alpn = [a.strip() for a in (s.get("alpn") or "h3").split(",") if a.strip()]

    return {
        "type": "tuic",
        "tag":  "proxy-out",
        "server":      address,
        "server_port": int(s.get("port", 443)),
        "uuid":        s.get("uuid", ""),
        "password":    s.get("password", ""),
        "congestion_control": s.get("congestion_control", "bbr"),
        "udp_relay_mode":     s.get("udp_relay_mode", "native"),
        "zero_rtt_handshake": False,
        "heartbeat": "10s",
        "tls": {
            "enabled":     True,
            "server_name": sni,
            "insecure":    bool(s.get("insecure", False)),
            "disable_sni": bool(s.get("disable_sni", False)),
            "alpn":        alpn,
        },
    }


class SingBoxManager(BaseCoreManager):
    engine_name = "sing-box"
    exe_name = "sing-box.exe"
    exe_subdir = "sing-box"
    download_url = "https://github.com/Leadaxe/sing-box-lx/releases"
    hysteria_aliases = ("hysteria2", "hysteria", "hy2", "tuic", "awg", "wireguard")

    def __init__(self, base_dir: str):
        super().__init__(base_dir)
        self._api_secret = secrets.token_hex(16)

    def build_config(self, server: dict, routing_rules: dict) -> dict:
        return build_config(server, routing_rules, self._api_secret)

    def read_traffic(self) -> tuple[int, int]:
        request = urllib.request.Request(
            f"http://127.0.0.1:{LOCAL_API_PORT}/connections",
            headers={"Authorization": f"Bearer {self._api_secret}"},
        )
        with _LOCAL_OPENER.open(request, timeout=2) as response:
            totals = json.load(response)
        return totals["downloadTotal"], totals["uploadTotal"]
