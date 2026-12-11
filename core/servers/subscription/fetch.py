import base64
import binascii
import logging
from urllib.parse import unquote

import requests

from core.servers.countries import (
    clean_remark,
    detect_special_kind,
    extract_country_code,
)
from core.servers.geoip import lookup_country, resolve_and_lookup
from core.servers.subscription.awg import try_awg_conf
from core.servers.subscription.formats import (
    try_base64_uris,
    try_clash_yaml,
    try_naive_config,
    try_plain_uris,
    try_singbox_json,
    try_xray_json,
)
from core.servers.subscription.uri_parsers import KNOWN_SCHEMES, parse_uri

logger = logging.getLogger("VoidRoute.Subscription")


def _empty_meta() -> dict:
    return {"title": "", "upload": None, "download": None, "total": None, "expire": None}


def _parse_subscription_meta(headers) -> dict:
    meta = _empty_meta()

    userinfo = headers.get("Subscription-Userinfo") if headers else None
    if userinfo:
        for part in userinfo.split(";"):
            part = part.strip()
            if "=" not in part:
                continue
            k, v = part.split("=", 1)
            k = k.strip().lower()
            v = v.strip()
            if k in ("upload", "download", "total", "expire") and v.isdigit():
                meta[k] = int(v)

    title_raw = headers.get("Profile-Title") if headers else None
    if title_raw:
        title = title_raw.strip()
        if title.lower().startswith("base64:"):
            title = title.split(":", 1)[1]
        try:
            padded = title + "=" * ((-len(title)) % 4)
            decoded = base64.b64decode(padded, validate=False).decode("utf-8", errors="ignore")
        except binascii.Error:
            decoded = ""
        if decoded.strip():
            title = decoded
        meta["title"] = unquote(title).strip()

    return meta


def _clean_server_names(servers: list[dict]) -> list[dict]:
    for srv in servers:
        raw_remark = srv.get("remark", "") or ""
        address = srv.get("address", "") or ""

        special = detect_special_kind(raw_remark)
        if special:
            code = f"__{special}__"
            srv["country_code"] = code
            srv["remark"] = raw_remark.strip()
            continue

        code = extract_country_code(raw_remark)
        if not code or code == "un":
            code = lookup_country(address) or code
        if not code or code == "un":
            code = resolve_and_lookup(address, timeout=1.5) or code
        srv["country_code"] = code
        srv["remark"] = clean_remark(raw_remark, code=code)
    return servers


USER_AGENTS = (
    "Happ/2.7.0",
    "v2rayN/6.23",
    "clash-verge/1.7.0",
    "ClashforWindows/0.20.39",
    "Hiddify/2.0.5",
    "sing-box/1.9.0",
)

SUBSCRIPTION_FORMATS = (
    ("uri-list", try_plain_uris),
    ("base64-uri-list", try_base64_uris),
    ("naive-json", try_naive_config),
    ("xray-json", try_xray_json),
    ("sing-box-json", try_singbox_json),
    ("clash-yaml", try_clash_yaml),
    ("awg-conf", try_awg_conf),
)


def parse_subscription_body(text: str) -> tuple[list[dict], str]:
    for name, parse in SUBSCRIPTION_FORMATS:
        servers = parse(text)
        if servers:
            return servers, name
    return [], ""


def fetch_subscription(url: str) -> tuple[list[dict], dict]:
    servers: list[dict] = []
    meta = _empty_meta()

    url_stripped = url.strip()
    if any(url_stripped.lower().startswith(s) for s in KNOWN_SCHEMES):
        server = parse_uri(url_stripped)
        if server:
            logger.info("Subscription field contains a single proxy URI — parsed directly.")
            return _clean_server_names([server]), meta
        logger.error(f"Could not parse proxy URI: {url_stripped[:80]!r}")
        return [], meta

    if not url_stripped.lower().startswith(("http://", "https://")):
        logger.error(
            f"Unrecognised URL scheme: {url_stripped[:80]!r}. "
            "Enter an http:// / https:// subscription link, or a single "
            "proxy URI (vless://, vmess://, trojan://, ss://, hy2://)."
        )
        return [], meta

    for ua in USER_AGENTS:
        try:
            resp = requests.get(
                url,
                headers={"User-Agent": ua, "Accept": "*/*"},
                timeout=15,
            )
            resp.raise_for_status()
        except requests.exceptions.Timeout:
            logger.warning(f"Fetch ({ua}): connection timed out — server unreachable, aborting")
            return [], meta
        except requests.exceptions.ConnectionError as e:
            logger.warning(f"Fetch ({ua}): connection error — {e} — server unreachable, aborting")
            return [], meta
        except requests.exceptions.RequestException as e:
            logger.warning(f"Fetch ({ua}): {e} — trying next User-Agent")
            continue

        text = resp.text.strip()
        if not text:
            logger.warning(f"Fetch ({ua}): empty response, trying next User-Agent")
            continue

        servers, fmt = parse_subscription_body(text)
        if not servers:
            logger.warning(f"Fetch ({ua}): no servers recognised in the response, trying next User-Agent")
            continue

        logger.info(f"Loaded {len(servers)} servers from subscription (User-Agent {ua}, format {fmt})")
        return _clean_server_names(servers), _parse_subscription_meta(resp.headers)

    logger.error("All fetch attempts failed")
    return [], meta
