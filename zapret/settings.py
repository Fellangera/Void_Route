import json
import os
from typing import Any, Dict

GAME_FILTER_MODES = ("disabled", "all", "tcp", "udp")
IPSET_MODES = ("none", "loaded", "any")


def default_settings() -> Dict[str, Any]:
    return {
        "strategy": "general",
        "game_filter": "disabled",
        "game_tcp_ports": "1024-65535",
        "game_udp_ports": "1024-65535",
        "ipset_mode": "none",
        "youtube_ws": "ws-disorder",
        "autostart": False,
        "test_results": {},
    }


def load_settings(path: str) -> Dict[str, Any]:
    settings = default_settings()
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            settings.update(json.load(f))
    return settings


def save_settings(path: str, settings: Dict[str, Any]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2, ensure_ascii=False)
