import logging

logger = logging.getLogger("VoidRoute.Subscription")


def singbox_outbound_to_server(ob: dict) -> dict | None:
    t = ob.get("type", "")
    tag = ob.get("tag", "")

    def _tls_info(tls: dict):
        security = "reality" if tls.get("reality", {}).get("enabled") else (
            "tls" if tls.get("enabled") else "none"
        )
        real = tls.get("reality", {})
        utls = tls.get("utls", {})
        return {
            "security": security,
            "sni":  tls.get("server_name", ""),
            "pbk":  real.get("public_key", ""),
            "sid":  real.get("short_id", ""),
            "fp":   utls.get("fingerprint", "chrome"),
        }

    def _transport_info(tr: dict):
        net = tr.get("type", "tcp")
        path = tr.get("path", "/")
        host = ""
        if net == "ws":
            host = (tr.get("headers") or {}).get("Host", "")
        elif net == "grpc":
            path = "/" + tr.get("service_name", "")
        return {"network": net, "path": path, "host": host}

    base = {
        "remark":   tag,
        "path":     "/",
        "host":     "",
        "pbk":      "",
        "sid":      "",
        "fp":       "chrome",
        "security": "none",
        "network":  "tcp",
        "sni":      "",
        "flow":     "",
        "uuid":     "",
        "ping":     None,
    }

    if t == "vless":
        vnext = ob.get("settings", {}).get("vnext", [{}])[0]
        users = vnext.get("users", [{}]) if vnext.get("users") else [{}]
        user = users[0]

        tls = ob.get("tls", {})
        tls_d = _tls_info(tls) if tls else {}
        tr = ob.get("transport", {})
        tr_d = _transport_info(tr) if tr else {}

        base.update({
            "protocol": "vless",
            "uuid":    ob.get("uuid") or user.get("id", ""),
            "address": ob.get("server") or vnext.get("address", ""),
            "port":    ob.get("server_port") or vnext.get("port", 443),
            "flow":    ob.get("flow") or user.get("flow", ""),
        })
        base.update(tls_d)
        base.update(tr_d)

    elif t == "vmess":
        vnext = ob.get("settings", {}).get("vnext", [{}])[0]
        users = vnext.get("users", [{}])
        user = users[0] if users else {}
        tls = ob.get("tls", {})
        tls_d = _tls_info(tls) if tls else {}
        tr = ob.get("transport", {})
        tr_d = _transport_info(tr) if tr else {}

        base.update({
            "protocol": "vmess",
            "uuid":    ob.get("uuid") or user.get("id", ""),
            "address": ob.get("server") or vnext.get("address", ""),
            "port":    ob.get("server_port") or vnext.get("port", 443),
            "aid":     user.get("alterId", 0),
            "cipher":  user.get("security", "auto"),
        })
        base.update(tls_d)
        base.update(tr_d)

    elif t == "trojan":
        tls = ob.get("tls", {})
        tls_d = _tls_info(tls) if tls else {"security": "tls"}
        tr = ob.get("transport", {})
        tr_d = _transport_info(tr) if tr else {}

        base.update({
            "protocol": "trojan",
            "password": ob.get("password", ""),
            "address":  ob.get("server", ""),
            "port":     ob.get("server_port", 443),
        })
        base.update(tls_d)
        base.update(tr_d)

    elif t == "shadowsocks":
        base.update({
            "protocol": "shadowsocks",
            "method":   ob.get("method", "aes-256-gcm"),
            "password": ob.get("password", ""),
            "address":  ob.get("server", ""),
            "port":     ob.get("server_port", 443),
            "network":  "tcp",
        })

    elif t == "hysteria2":
        tls = ob.get("tls", {})
        pin_sha256 = ""
        pinned = tls.get("pinned_peer_certificate_chain_sha256")
        if isinstance(pinned, list) and pinned:
            pin_sha256 = pinned[0]
        elif isinstance(pinned, str):
            pin_sha256 = pinned
        base.update({
            "protocol":      "hysteria2",
            "password":      ob.get("password", ""),
            "address":       ob.get("server", ""),
            "port":          ob.get("server_port", 443),
            "network":       "udp",
            "security":      "tls",
            "sni":           tls.get("server_name", ob.get("server", "")),
            "insecure":      tls.get("insecure", False),
            "obfs":          (ob.get("obfs") or {}).get("type", ""),
            "obfs_password": (ob.get("obfs") or {}).get("password", ""),
            "pin_sha256":    pin_sha256,
        })


    elif t == "naive":
        base.update({
            "protocol": "naive",
            "address":  ob.get("server", ""),
            "port":     ob.get("server_port", 443),
            "username": ob.get("username", ""),
            "password": ob.get("password", ""),
            "sni":      (ob.get("tls") or {}).get("server_name", ob.get("server", "")),
            "security": "tls",
        })
    else:
        logger.debug(f"Unsupported sing-box outbound type: {t}")
        return None

    if not base.get("address"):
        return None
    return base


def clash_proxy_to_server(p: dict) -> dict | None:
    t = p.get("type", "").lower()
    name = p.get("name", p.get("server", "?"))
    server = p.get("server", "")
    try:
        port = int(p.get("port", 443))
    except (TypeError, ValueError):
        return None

    base = {
        "remark":   name,
        "address":  server,
        "port":     port,
        "path":     p.get("ws-path", p.get("path", "/")),
        "host":     p.get("ws-headers", {}).get("Host", "") if isinstance(p.get("ws-headers"), dict) else "",
        "pbk":      "",
        "sid":      "",
        "fp":       p.get("client-fingerprint", "chrome"),
        "security": "tls" if p.get("tls") in ("true", "True", True) else "none",
        "sni":      p.get("servername", p.get("sni", server)),
        "network":  p.get("network", "tcp"),
        "flow":     p.get("flow", ""),
        "uuid":     "",
        "ping":     None,
    }

    if t == "vless":
        base.update({
            "protocol": "vless",
            "uuid": p.get("uuid", ""),
        })
        if p.get("reality-opts"):
            base["security"] = "reality"
            opts = p.get("reality-opts", {}) if isinstance(p.get("reality-opts"), dict) else {}
            base["pbk"] = opts.get("public-key", "")
            base["sid"] = opts.get("short-id", "")

    elif t == "vmess":
        base.update({
            "protocol": "vmess",
            "uuid":   p.get("uuid", ""),
            "aid":    int(p.get("alterId", 0)),
            "cipher": p.get("cipher", "auto"),
        })

    elif t == "trojan":
        base.update({
            "protocol": "trojan",
            "password": p.get("password", ""),
            "security": "tls",
        })

    elif t == "ss":
        base.update({
            "protocol": "shadowsocks",
            "method":   p.get("cipher", "aes-256-gcm"),
            "password": p.get("password", ""),
            "security": "none",
            "network":  "tcp",
        })

    elif t == "hysteria2":
        base.update({
            "protocol":      "hysteria2",
            "password":      p.get("password", p.get("auth", "")),
            "network":       "udp",
            "security":      "tls",
            "insecure":      p.get("skip-cert-verify") in (True, "true", "True"),
            "obfs":          p.get("obfs", ""),
            "obfs_password": p.get("obfs-password", ""),
            "pin_sha256":    p.get("pinSHA256", ""),
        })


    else:
        logger.debug(f"Unsupported Clash proxy type: {t}")
        return None

    if not base.get("address"):
        return None
    return base


XRAY_NETWORK_ALIASES = {
    "raw":       "tcp",
    "splithttp": "xhttp",
    "http":      "h2",
    "mkcp":      "kcp",
}

XRAY_TRANSPORT_SETTINGS = {
    "ws":          "wsSettings",
    "grpc":        "grpcSettings",
    "xhttp":       "xhttpSettings",
    "httpupgrade": "httpupgradeSettings",
    "h2":          "httpSettings",
}


def _xray_endpoint(settings: dict) -> tuple[dict, dict]:
    if settings.get("vnext"):
        endpoint = settings["vnext"][0]
        users = endpoint.get("users") or [{}]
        return endpoint, users[0]
    if settings.get("servers"):
        endpoint = settings["servers"][0]
        return endpoint, endpoint
    return settings, settings


def _xray_transport(network: str, stream: dict) -> dict:
    block = stream.get(XRAY_TRANSPORT_SETTINGS.get(network, ""), None) or {}
    if network == "grpc":
        return {"path": block.get("serviceName", "") or "/", "host": ""}
    host = block.get("host", "")
    if not host:
        host = (block.get("headers") or {}).get("Host", "")
    if isinstance(host, list):
        host = host[0] if host else ""
    return {"path": block.get("path", "/") or "/", "host": host}


def xray_outbound_to_server(ob: dict, remark: str) -> dict | None:
    protocol = ob["protocol"]
    settings = ob.get("settings") or {}
    stream = ob.get("streamSettings") or {}
    endpoint, user = _xray_endpoint(settings)

    network = (stream.get("network") or stream.get("method") or "tcp").lower()
    network = XRAY_NETWORK_ALIASES.get(network, network)
    security = (stream.get("security") or "none").lower()
    tls = stream.get("tlsSettings") or {}
    reality = stream.get("realitySettings") or {}
    secure = reality if security == "reality" else tls

    base = {
        "remark":   remark,
        "address":  endpoint.get("address", ""),
        "port":     endpoint.get("port", 443),
        "network":  network,
        "security": security,
        "sni":      secure.get("serverName", ""),
        "fp":       secure.get("fingerprint") or "chrome",
        "pbk":      reality.get("publicKey", ""),
        "sid":      reality.get("shortId", ""),
        "flow":     "",
        "uuid":     "",
        "ping":     None,
    }
    base.update(_xray_transport(network, stream))

    if protocol == "vless":
        base.update({"protocol": "vless", "uuid": user.get("id", ""), "flow": user.get("flow", "")})
    elif protocol == "vmess":
        base.update({
            "protocol": "vmess",
            "uuid":     user.get("id", ""),
            "aid":      int(user.get("alterId", 0)),
            "cipher":   user.get("security", "auto"),
        })
    elif protocol == "trojan":
        base.update({"protocol": "trojan", "password": endpoint.get("password", "")})
        if security == "none":
            base["security"] = "tls"
    elif protocol == "shadowsocks":
        base.update({
            "protocol": "shadowsocks",
            "method":   endpoint.get("method", "aes-256-gcm"),
            "password": endpoint.get("password", ""),
            "network":  "tcp",
        })
    elif protocol == "hysteria":
        pinned = tls.get("pinnedPeerCertSha256") or ""
        if isinstance(pinned, list):
            pinned = pinned[0] if pinned else ""
        salamander = next(
            (m for m in (stream.get("finalmask") or {}).get("udp", []) if m.get("type") == "salamander"),
            {},
        )
        base.update({
            "protocol":      "hysteria2",
            "password":      (stream.get("hysteriaSettings") or {}).get("auth", ""),
            "network":       "udp",
            "security":      "tls",
            "sni":           tls.get("serverName") or endpoint.get("address", ""),
            "insecure":      bool(tls.get("allowInsecure", False)),
            "obfs":          salamander.get("type", ""),
            "obfs_password": (salamander.get("settings") or {}).get("password", ""),
            "pin_sha256":    pinned,
        })
    else:
        logger.debug(f"Unsupported xray outbound protocol: {protocol}")
        return None

    if not base["address"]:
        return None
    return base
