import base64
import ipaddress
import json
import struct
import zlib

_INT_KEYS = ("jc", "jmin", "jmax", "s1", "s2", "s3", "s4")
_MAGIC_KEYS = ("h1", "h2", "h3", "h4")
_TEXT_KEYS = ("i1", "i2", "i3", "i4", "i5", "id", "ip", "ib", "header_protection_key")
_RANGE_KEYS = (
    "content_padding_addition", "rekey_after_time", "rekey_timeout",
    "reject_after_time", "keepalive_timeout", "max_handshake_attempts",
)
_BOOL_KEYS = ("random_trailers", "disable_cookies")
AWG_KEYS = _INT_KEYS + _MAGIC_KEYS + _TEXT_KEYS + _RANGE_KEYS + _BOOL_KEYS

_CONF_KEY_ALIASES = {key.replace("_", ""): key for key in AWG_KEYS}
_PEER_KEYS = ("address", "port", "public_key", "pre_shared_key", "allowed_ips", "persistent_keepalive_interval")
_TRUE_VALUES = ("on", "true", "yes", "1")


def _number_or_range(value) -> int | str:
    text = str(value).strip()
    return int(text) if text.isdigit() else text


def _awg_fields(raw: dict) -> dict:
    fields: dict = {}
    for key in _INT_KEYS:
        if raw.get(key) not in (None, ""):
            fields[key] = int(raw[key])
    for key in _MAGIC_KEYS + _RANGE_KEYS:
        if raw.get(key) not in (None, ""):
            fields[key] = _number_or_range(raw[key])
    for key in _TEXT_KEYS:
        if raw.get(key):
            fields[key] = str(raw[key])
    for key in _BOOL_KEYS:
        if raw.get(key) not in (None, ""):
            fields[key] = raw[key] is True or str(raw[key]).strip().lower() in _TRUE_VALUES
    return fields


def _address_prefixes(value) -> list[str]:
    items = [value] if isinstance(value, str) else list(value or [])
    return [str(ipaddress.ip_interface(str(item).strip())) for item in items]


def _endpoint_body(raw: dict) -> dict:
    peers = raw.get("peers") or []
    if not peers or not raw.get("private_key"):
        raise ValueError("wireguard endpoint needs private_key and a peer")
    peer = {key: peers[0][key] for key in _PEER_KEYS if peers[0].get(key) not in (None, "")}
    for required in ("address", "port", "public_key", "allowed_ips"):
        if required not in peer:
            raise ValueError(f"wireguard peer is missing {required}")
    peer["port"] = int(peer["port"])
    body: dict = {
        "address": _address_prefixes(raw.get("address")),
        "private_key": raw["private_key"],
        "peers": [peer],
    }
    if raw.get("mtu"):
        body["mtu"] = int(raw["mtu"])
    body.update(_awg_fields(raw))
    return body


def _server_from_body(body: dict, remark: str, dns_servers: list[str]) -> dict:
    peer = body["peers"][0]
    protocol = "awg" if any(key in body for key in AWG_KEYS) else "wireguard"
    server = {
        "protocol": protocol,
        "remark": remark or f"{'AmneziaWG' if protocol == 'awg' else 'WireGuard'} {peer['address']}:{peer['port']}",
        "address": peer["address"],
        "port": peer["port"],
        "endpoint": body,
        "ping": None,
    }
    if dns_servers:
        server["dns_servers"] = dns_servers
    return server


def awg_endpoint_to_server(endpoint: dict, remark: str = "") -> dict | None:
    try:
        return _server_from_body(_endpoint_body(endpoint), remark or endpoint.get("tag", ""), [])
    except (ValueError, TypeError, KeyError):
        return None


def _split_list(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _parse_endpoint_address(value: str) -> tuple[str, int]:
    host, _, port = value.strip().rpartition(":")
    return host.strip("[]"), int(port)


def _conf_sections(text: str) -> dict[str, list[dict]]:
    sections: dict[str, list[dict]] = {}
    current: dict | None = None
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            current = {}
            sections.setdefault(line[1:-1].strip().lower(), []).append(current)
        elif current is not None and "=" in line:
            key, _, value = line.partition("=")
            current[key.strip().lower()] = value.strip()
    return sections


def _valid_dns(entries: list[str]) -> list[str]:
    valid = []
    for entry in entries:
        try:
            ipaddress.ip_address(entry)
        except ValueError:
            continue
        valid.append(entry)
    return valid


def parse_awg_conf(text: str, remark: str = "") -> dict | None:
    sections = _conf_sections(text)
    interfaces = sections.get("interface")
    peers = sections.get("peer")
    if not interfaces or not peers:
        return None
    interface, peer = interfaces[0], peers[0]
    try:
        host, port = _parse_endpoint_address(peer["endpoint"])
        raw: dict = {
            "address": _split_list(interface.get("address", "")),
            "private_key": interface["privatekey"],
            "mtu": interface.get("mtu"),
            "peers": [{
                "address": host,
                "port": port,
                "public_key": peer["publickey"],
                "pre_shared_key": peer.get("presharedkey"),
                "allowed_ips": _split_list(peer.get("allowedips", "")),
                "persistent_keepalive_interval": _number_or_range(peer["persistentkeepalive"])
                if peer.get("persistentkeepalive") else None,
            }],
        }
        for conf_key, value in interface.items():
            if conf_key in _CONF_KEY_ALIASES:
                raw[_CONF_KEY_ALIASES[conf_key]] = value
        return _server_from_body(_endpoint_body(raw), remark, _valid_dns(_split_list(interface.get("dns", ""))))
    except (ValueError, KeyError):
        return None


def _decode_amnezia_link(link: str) -> dict:
    payload = link[len("vpn://"):].strip()
    raw = base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
    try:
        raw = zlib.decompress(raw[4:])
    except zlib.error:
        pass
    return json.loads(raw)


def parse_amnezia_link(link: str) -> dict | None:
    profile = _decode_amnezia_link(link)
    for container in profile.get("containers") or []:
        for value in container.values():
            if not isinstance(value, dict) or not value.get("last_config"):
                continue
            last_config = json.loads(value["last_config"])
            server = parse_awg_conf(last_config.get("config", ""), profile.get("description", ""))
            if server:
                return server
    return None


def try_awg_conf(text: str) -> list[dict]:
    server = parse_awg_conf(text)
    return [server] if server else []


def conf_to_link(conf: str, description: str = "") -> str:
    profile = {
        "containers": [{"container": "amnezia-awg", "awg": {"last_config": json.dumps({"config": conf})}}],
        "description": description,
    }
    raw = json.dumps(profile, ensure_ascii=False).encode()
    packed = struct.pack(">I", len(raw)) + zlib.compress(raw)
    return "vpn://" + base64.urlsafe_b64encode(packed).decode().rstrip("=")


def normalize_conf(text: str, description: str = "") -> str:
    text = text.strip()
    return conf_to_link(text, description) if parse_awg_conf(text) else text
