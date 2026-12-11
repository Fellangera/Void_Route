import base64
import binascii
import json
import logging
from urllib.parse import parse_qs, unquote, urlparse

from core.servers.subscription.awg import parse_amnezia_link

logger = logging.getLogger("VoidRoute.Subscription")


KNOWN_SCHEMES = (
    "vless://", "vmess://", "trojan://",
    "ss://",
    "hysteria2://", "hy2://",
    "tuic://",
    "naive+https://", "naive+http://",
    "vpn://",
)


def parse_uri(uri: str) -> dict | None:
    try:
        if uri.startswith("vless://"):
            return _parse_vless(uri)
        elif uri.startswith("vmess://"):
            return _parse_vmess(uri)
        elif uri.startswith("trojan://"):
            return _parse_trojan(uri)
        elif uri.startswith(("ss://",)):
            return _parse_ss(uri)
        elif uri.startswith(("hysteria2://", "hy2://")):
            return _parse_hysteria2(uri)
        elif uri.startswith("tuic://"):
            return _parse_tuic(uri)
        elif uri.startswith(("naive+https://", "naive+http://")):
            return _parse_naive(uri)
        elif uri.startswith("vpn://"):
            return parse_amnezia_link(uri)
    except Exception as e:
        logger.warning(f"URI parse failed ({uri[:40]}): {e}")
    return None


def _parse_vless(uri: str) -> dict | None:
    p = urlparse(uri)
    params = parse_qs(p.query)

    def q(key, default=""):
        return params.get(key, [default])[0]

    remark = unquote(p.fragment) if p.fragment else p.hostname or ""
    return {
        "protocol": "vless",
        "uuid":     p.username or "",
        "address":  p.hostname or "",
        "port":     p.port or 443,
        "remark":   remark,
        "network":  q("type", "tcp"),
        "security": q("security", "none"),
        "sni":      q("sni"),
        "path":     q("serviceName", "/") if q("type", "tcp") == "grpc" else q("path", "/"),
        "host":     q("host"),
        "pbk":      q("pbk"),
        "sid":      q("sid"),
        "fp":       q("fp", "chrome"),
        "flow":     q("flow"),
        "ping":     None,
    }


def _parse_vmess(uri: str) -> dict | None:
    b64 = uri[len("vmess://"):]
    if "#" in b64:
        b64, fragment = b64.rsplit("#", 1)
    else:
        fragment = ""

    padded = b64 + "=" * ((-len(b64)) % 4)
    try:
        raw = base64.b64decode(padded, altchars=b"-_", validate=False).decode(
            "utf-8", errors="ignore"
        )
        cfg = json.loads(raw)
    except (binascii.Error, ValueError) as e:
        logger.warning(f"VMess base64 decode: {e}")
        return None

    remark = unquote(fragment) if fragment else cfg.get("ps", cfg.get("add", ""))
    security = cfg.get("tls", "none")
    if security not in ("tls", "reality"):
        security = "none" if not security else security

    return {
        "protocol": "vmess",
        "uuid":     cfg.get("id", ""),
        "address":  cfg.get("add", ""),
        "port":     int(cfg.get("port", 443)),
        "remark":   remark,
        "network":  cfg.get("net", "tcp"),
        "security": security,
        "sni":      cfg.get("sni", cfg.get("host", "")),
        "path":     cfg.get("path", "/"),
        "host":     cfg.get("host", ""),
        "pbk":      "",
        "sid":      "",
        "fp":       cfg.get("fp", "chrome"),
        "flow":     "",
        "aid":      int(cfg.get("aid", 0)),
        "cipher":   cfg.get("scy", "auto"),
        "ping":     None,
    }


def _parse_trojan(uri: str) -> dict | None:
    p = urlparse(uri)
    params = parse_qs(p.query)

    def q(key, default=""):
        return params.get(key, [default])[0]

    remark = unquote(p.fragment) if p.fragment else p.hostname or ""
    network = q("type", "tcp")
    security = q("security", "tls")
    if not security or security == "none":
        security = "tls"

    return {
        "protocol": "trojan",
        "password": unquote(p.username or ""),
        "address":  p.hostname or "",
        "port":     p.port or 443,
        "remark":   remark,
        "network":  network,
        "security": security,
        "sni":      q("sni", p.hostname or ""),
        "path":     q("serviceName", "/") if network == "grpc" else q("path", "/"),
        "host":     q("host"),
        "pbk":      q("pbk"),
        "sid":      q("sid"),
        "fp":       q("fp", "chrome"),
        "flow":     q("flow"),
        "ping":     None,
        "uuid":     "",
    }


def _parse_ss(uri: str) -> dict | None:
    rest = uri[len("ss://"):]
    remark = ""
    if "#" in rest:
        rest, remark = rest.rsplit("#", 1)
        remark = unquote(remark)

    if "@" in rest:
        userinfo, hostport = rest.rsplit("@", 1)
        if "?" in hostport:
            hostport = hostport.split("?")[0]
        if "/" in hostport:
            hostport = hostport.split("/")[0]
        try:
            decoded = base64.b64decode(
                userinfo + "=" * ((-len(userinfo)) % 4), altchars=b"-_", validate=False
            ).decode("utf-8", errors="ignore")
        except (binascii.Error, ValueError):
            decoded = userinfo

        if ":" in decoded:
            method, password = decoded.split(":", 1)
        else:
            method, password = "aes-256-gcm", decoded

        if ":" in hostport:
            host, port_str = hostport.rsplit(":", 1)
            port = int(port_str)
        else:
            host, port = hostport, 443
    else:
        padded = rest + "=" * ((-len(rest)) % 4)
        try:
            decoded = base64.b64decode(padded, altchars=b"-_", validate=False).decode(
                "utf-8", errors="ignore"
            )
        except (binascii.Error, ValueError):
            return None
        if "@" not in decoded:
            return None
        userinfo, hostport = decoded.rsplit("@", 1)
        method, password = userinfo.split(":", 1) if ":" in userinfo else ("aes-256-gcm", userinfo)
        host, port_str = hostport.rsplit(":", 1) if ":" in hostport else (hostport, "443")
        port = int(port_str)

    if not remark:
        remark = host

    return {
        "protocol": "shadowsocks",
        "method":   method,
        "password": password,
        "address":  host,
        "port":     port,
        "remark":   remark,
        "network":  "tcp",
        "security": "none",
        "sni":      "",
        "path":     "/",
        "host":     "",
        "pbk":      "",
        "sid":      "",
        "fp":       "chrome",
        "flow":     "",
        "uuid":     "",
        "ping":     None,
    }


def _parse_hysteria2(uri: str) -> dict | None:
    normalised = uri.replace("hy2://", "hysteria2://", 1)
    p = urlparse(normalised)
    params = parse_qs(p.query)

    def q(key, default=""):
        return params.get(key, [default])[0]

    remark = unquote(p.fragment) if p.fragment else p.hostname or ""
    username = unquote(p.username or "")
    password = unquote(p.password or "")
    auth = f"{username}:{password}" if password else username

    return {
        "protocol":       "hysteria2",
        "password":       auth,
        "address":        p.hostname or "",
        "port":           p.port or 443,
        "remark":         remark,
        "network":        "udp",
        "security":       "tls",
        "sni":            q("sni"),
        "insecure":       q("insecure", "0") == "1",
        "obfs":           q("obfs"),
        "obfs_password":  q("obfs-password"),
        "pin_sha256":     q("pinSHA256"),
        "path":           "/",
        "host":           "",
        "pbk":            "",
        "sid":            "",
        "fp":             "chrome",
        "flow":           "",
        "uuid":           "",
        "ping":           None,
    }


def _parse_tuic(uri: str) -> dict | None:
    p = urlparse(uri)
    params = parse_qs(p.query)

    def q(key, default=""):
        return params.get(key, [default])[0]

    remark = unquote(p.fragment) if p.fragment else p.hostname or ""
    uuid = unquote(p.username or "")
    password = unquote(p.password or "")

    return {
        "protocol":            "tuic",
        "uuid":                uuid,
        "password":            password,
        "address":             p.hostname or "",
        "port":                p.port or 443,
        "remark":              remark,
        "network":             "udp",
        "security":            "tls",
        "sni":                 q("sni"),
        "insecure":            q("allow_insecure", q("insecure", "0")) == "1",
        "congestion_control":  q("congestion_control", "bbr"),
        "udp_relay_mode":      q("udp_relay_mode", "native"),
        "alpn":                q("alpn", "h3"),
        "disable_sni":         q("disable_sni", "0") == "1",
        "path": "", "host": "", "pbk": "", "sid": "", "fp": "chrome",
        "flow": "", "obfs": "", "obfs_password": "", "pin_sha256": "",
        "ping": None,
    }


def _parse_naive(uri: str) -> dict | None:
    clean = uri.replace("naive+https://", "https://").replace("naive+http://", "http://")
    p = urlparse(clean)
    remark = unquote(p.fragment) if p.fragment else f"{p.hostname}:{p.port}"
    return {
        "protocol": "naive",
        "remark":   remark,
        "address":  p.hostname or "",
        "port":     p.port or 443,
        "username": unquote(p.username or ""),
        "password": unquote(p.password or ""),
        "sni":      p.hostname or "",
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
    }
