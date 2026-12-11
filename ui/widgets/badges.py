from __future__ import annotations

from PyQt6.QtWidgets import QHBoxLayout, QLabel, QWidget

from ..i18n import tr
from .pixmaps import badge_pixmap

PROTO_COLORS = {
    "VLESS":       "#6750A4",
    "VMESS":       "#3B82F6",
    "TROJAN":      "#1E40AF",
    "HYSTERIA":    "#E11D48",
    "HYSTERIA2":   "#E11D48",
    "HY2":         "#E11D48",
    "TUIC":        "#F97316",
    "SHADOWSOCKS": "#10B981",
    "SS":          "#10B981",
    "SOCKS5":      "#4ADE80",
    "HTTP":        "#4ADE80",
    "WIREGUARD":   "#0891B2",
    "WG":          "#0891B2",
    "AWG":         "#0D9488",
    "NAIVE":       "#6B7280",
}


DEFAULT_PROTO_COLOR = "#6B7280"

SECURITY_COLORS = {
    "REALITY": "#A21CAF",
    "TLS":     "#15803D",
    "XTLS":    "#A16207",
}

TRANSPORT_LABELS = {
    "TCP":         "TCP",
    "WS":          "WebSocket",
    "GRPC":        "gRPC",
    "H2":          "HTTP/2",
    "QUIC":        "QUIC",
    "XHTTP":       "XHTTP",
    "SPLITHTTP":   "XHTTP",
    "HTTPUPGRADE": "HTTPUpgrade",
    "KCP":         "mKCP",
}

TRANSPORT_COLORS = {
    "TCP":         "#0E7490",
    "WS":          "#0F766E",
    "GRPC":        "#DB2777",
    "H2":          "#0369A1",
    "QUIC":        "#7C3AED",
    "XHTTP":       "#C2410C",
    "SPLITHTTP":   "#C2410C",
    "HTTPUPGRADE": "#4D7C0F",
    "KCP":         "#9D174D",
}

UNKNOWN_BADGE_COLOR = "#52525B"
OBFS_COLOR = "#7E22CE"
PINNING_COLOR = "#047857"
INSECURE_COLOR = "#B45309"
STREAM_PROTOCOLS = ("VLESS", "VMESS", "TROJAN")
BADGE_TEXT_COLOR = "#FFFFFF"


def protocol_badges(server: dict) -> list[tuple[str, str]]:
    proto = server["protocol"].upper()
    net   = (server.get("network") or "tcp").upper()
    sec   = server.get("security")
    flow  = server.get("flow", "")

    proto_map = {
        "VLESS":       "VLESS",
        "VMESS":       "VMess",
        "TROJAN":      "Trojan",
        "SHADOWSOCKS": "SS",
        "SS":          "SS",
        "HYSTERIA":    "Hysteria",
        "HYSTERIA2":   "Hysteria 2",
        "HY2":         "Hysteria 2",
        "TUIC":        "TUIC",
        "WIREGUARD":   "WireGuard",
        "WG":          "WireGuard",
        "AWG":         "AmneziaWG",
        "SOCKS5":      "SOCKS5",
        "NAIVE":       "NaiveProxy",
    }
    badges = [(proto_map.get(proto, proto), PROTO_COLORS.get(proto, DEFAULT_PROTO_COLOR))]

    if proto == "NAIVE":
        return badges

    if proto in ("HYSTERIA2", "HY2"):
        badges.append(("TLS", SECURITY_COLORS["TLS"]))
        obfs = server.get("obfs", "")
        if obfs:
            badges.append((obfs.capitalize(), OBFS_COLOR))
        if server.get("pin_sha256"):
            badges.append((tr("servers.tls_pinning"), PINNING_COLOR))
        if server.get("insecure"):
            badges.append((tr("servers.insecure"), INSECURE_COLOR))
        return badges

    if proto in STREAM_PROTOCOLS:
        badges.append((TRANSPORT_LABELS.get(net, net), TRANSPORT_COLORS.get(net, UNKNOWN_BADGE_COLOR)))

    if sec and sec.upper() in SECURITY_COLORS:
        badges.append((sec.capitalize() if sec.upper() == "REALITY" else sec.upper(), SECURITY_COLORS[sec.upper()]))
    if "xtls" in (flow or "").lower():
        badges.append(("XTLS", SECURITY_COLORS["XTLS"]))
    return badges


def build_protocol_badges_row(server: dict, device_pixel_ratio: float = 1.0) -> QWidget:
    row = QWidget()
    row.setStyleSheet("background: transparent; border: none;")
    lay = QHBoxLayout(row)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(6)

    for text, color in protocol_badges(server):
        lbl = QLabel()
        lbl.setStyleSheet("background: transparent; border: none;")
        pixmap = badge_pixmap(text, color, BADGE_TEXT_COLOR, device_pixel_ratio)
        lbl.setPixmap(pixmap)
        lbl.setFixedSize(
            max(1, round(pixmap.width() / max(device_pixel_ratio, 1.0))),
            max(1, round(pixmap.height() / max(device_pixel_ratio, 1.0))),
        )
        lay.addWidget(lbl)
    lay.addStretch(1)
    return row
