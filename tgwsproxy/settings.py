import json
import os
from typing import Any, Dict


def default_settings() -> Dict[str, Any]:
    return {
        "host": "127.0.0.1",
        "port": 1443,
        "secret": os.urandom(16).hex(),
        "dc_ip": "2:149.154.167.220,4:149.154.167.220",
        "cfproxy": True,
        "cfproxy_user_domain": "",
        "cfproxy_worker_domain": "",
        "h2": True,
        "buf_kb": 256,
        "pool_size": 4,
        "no_secure": False,
        "autostart": False,
    }


def load_settings(path: str) -> Dict[str, Any]:
    settings = default_settings()
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            settings.update(json.load(f))
    return settings


def save_settings(path: str, settings: Dict[str, Any]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)
