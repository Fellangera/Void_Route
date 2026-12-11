import os
import re
import shutil

from .errors import ZapretError

LIVE_IPSET = "ipset-all.txt"
LOADED_IPSET = "ipset-loaded.txt"
NONE_MARKER = "203.0.113.113/32"

_USER_LISTS = {
    "ipset-exclude-user.txt": f"{NONE_MARKER}\n",
    "list-general-user.txt": "# Never leave this file empty\ndomain.example.abc\n",
    "list-exclude-user.txt": "domain.example.abc\n",
}
_PORT_ITEM = re.compile(r"[1-9]\d{0,4}(?:-[1-9]\d{0,4})?")


def ensure_user_lists(lists_dir: str) -> None:
    for name, text in _USER_LISTS.items():
        path = os.path.join(lists_dir, name)
        if not os.path.isfile(path):
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)


def apply_ipset_mode(lists_dir: str, mode: str) -> None:
    live = os.path.join(lists_dir, LIVE_IPSET)
    if mode == "loaded":
        shutil.copyfile(os.path.join(lists_dir, LOADED_IPSET), live)
    elif mode == "none":
        with open(live, "w", encoding="utf-8") as f:
            f.write(f"{NONE_MARKER}\n")
    elif mode == "any":
        open(live, "w", encoding="utf-8").close()
    else:
        raise ValueError(f"Unknown ipset mode: {mode!r}")


def validate_ports(text: str) -> str:
    cleaned = text.replace(" ", "")
    items = cleaned.split(",")
    for item in items:
        if not _PORT_ITEM.fullmatch(item):
            raise ZapretError("zapret.error.ports_invalid")
        start, _, end = item.partition("-")
        if int(end or start) > 65535 or int(start) > int(end or start):
            raise ZapretError("zapret.error.ports_invalid")
    return cleaned


def game_filter_ports(settings: dict) -> tuple[str, str]:
    mode = settings["game_filter"]
    tcp = settings["game_tcp_ports"] if mode in ("all", "tcp") else "12"
    udp = settings["game_udp_ports"] if mode in ("all", "udp") else "12"
    return tcp, udp
