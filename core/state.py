import json
import logging
import os
import tempfile
from typing import Any, Optional, cast

from common.paths import get_appdata_dir, get_config_dir, state_path
from core.network.nettools import server_ping_key
from core.servers.favorites import server_key

logger = logging.getLogger("VoidRoute.State")

STATE_SCHEMA_VERSION = 3

DEFAULT_STATE: dict[str, Any] = {
    "schema_version": STATE_SCHEMA_VERSION,
    "subscription_url": "",
    "subscription_meta": {},
    "last_sub_sync": 0,
    "subscriptions": [],
    "last_server_index": -1,
    "cached_servers": [],
    "routing": {
        "tunnel_mode":       "split",
        "vpn_domains":       [],
        "vpn_processes":     [],
        "direct_domains":    [".ru"],
        "direct_processes":  [],
    },
    "autoconnect": False,
    "socks_port": 10808,
    "http_port": 10809,
    "core_type": "sing-box",
    "favorites": [],
    "kill_switch": False,
    "language": "ru",
    "theme": "light",
    "accent": "violet",
    "hero_scene": "auto",
    "binary_hashes": {},
    "window_geometry": {"x": None, "y": None, "width": 780, "height": 580, "maximized": False},
}


def _migration_v0_to_v1(data: dict) -> dict:
    routing = data.setdefault("routing", {})
    if "direct_domains" not in routing:
        routing["direct_domains"] = list(DEFAULT_STATE["routing"]["direct_domains"])
        logger.info("Migration v0→v1: applied default direct_domains bypass")
    return data


def _migration_v1_to_v2(data: dict) -> dict:
    if data.get("subscriptions"):
        return data
    url = data.get("subscription_url", "")
    if url:
        import uuid as _uuid
        data["subscriptions"] = [{
            "id": f"sub_{_uuid.uuid4().hex[:12]}",
            "url": url,
            "title": (data.get("subscription_meta") or {}).get("title", ""),
            "meta": data.get("subscription_meta", {}),
            "servers": data.get("cached_servers", []),
            "last_sync": data.get("last_sub_sync", 0),
        }]
        logger.info("Migration v1→v2: wrapped the single existing subscription into subscriptions[0]")
    else:
        data["subscriptions"] = []
    return data


def _migration_v2_to_v3(data: dict) -> dict:
    old_keys = set(data.get("favorites", []))
    migrated = []
    for sub in data["subscriptions"]:
        for srv in sub.get("servers", []):
            if server_ping_key(srv) in old_keys:
                migrated.append(server_key({**srv, "_sub_id": sub["id"]}))
    data["favorites"] = sorted(migrated)
    logger.info("Migration v2→v3: favorites re-keyed by server identity")
    return data


_MIGRATIONS = [
    (0, _migration_v0_to_v1),
    (1, _migration_v1_to_v2),
    (2, _migration_v2_to_v3),
]


def _migrate(data: dict) -> dict:
    version = int(data.get("schema_version", 0) or 0)
    for from_version, migration in _MIGRATIONS:
        if version <= from_version:
            data = migration(data)
            version = from_version + 1
    data["schema_version"] = STATE_SCHEMA_VERSION
    return data


class AppState:
    def __init__(self):
        self._appdata_dir = get_appdata_dir()
        self.path = state_path()
        self._data: dict[str, Any] = {}
        self.load()

    @property
    def data_dir(self) -> str:
        return self._appdata_dir

    def load(self) -> None:
        if not os.path.isfile(self.path):
            self._data = dict(DEFAULT_STATE)
            self._data["routing"] = dict(DEFAULT_STATE["routing"])
            return
        with open(self.path, encoding="utf-8") as f:
            loaded = json.load(f)
        incoming_version = int(loaded.get("schema_version", 0) or 0)
        loaded = _migrate(loaded)
        self._data = {**DEFAULT_STATE, **loaded}
        self._data["routing"] = {
            **DEFAULT_STATE["routing"],
            **loaded.get("routing", {}),
        }
        if incoming_version < STATE_SCHEMA_VERSION:
            self.save()

    def save(self) -> None:
        fd, tmp_path = tempfile.mkstemp(
            dir=get_config_dir(), prefix=".state_", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, self.path)
        except BaseException:
            os.remove(tmp_path)
            raise

    @property
    def subscription_url(self) -> str:
        return cast(str, self._data.get("subscription_url", ""))

    @subscription_url.setter
    def subscription_url(self, v: str) -> None:
        self._data["subscription_url"] = v
        self.save()

    @property
    def subscription_meta(self) -> dict:
        return cast(dict, self._data.get("subscription_meta", {}))

    @subscription_meta.setter
    def subscription_meta(self, v: dict) -> None:
        self._data["subscription_meta"] = v
        self.save()

    @property
    def last_server_index(self) -> int:
        return cast(int, self._data.get("last_server_index", -1))

    @last_server_index.setter
    def last_server_index(self, v: int) -> None:
        self._data["last_server_index"] = v
        self.save()

    @property
    def cached_servers(self) -> list:
        return cast(list, self._data.get("cached_servers", []))

    @cached_servers.setter
    def cached_servers(self, v: list) -> None:
        self._data["cached_servers"] = v
        self.save()


    @property
    def subscriptions(self) -> list:
        return cast(list, self._data.get("subscriptions", []))

    @subscriptions.setter
    def subscriptions(self, v: list) -> None:
        self._data["subscriptions"] = v
        self.save()

    @property
    def window_geometry(self) -> dict:
        return cast(dict, self._data.get("window_geometry", DEFAULT_STATE["window_geometry"]))

    @window_geometry.setter
    def window_geometry(self, v: dict) -> None:
        self._data["window_geometry"] = v
        self.save()

    def add_subscription(self, url: str, title: str = "") -> dict:
        import uuid
        entry: dict[str, Any] = {
            "id": f"sub_{uuid.uuid4().hex[:12]}",
            "url": url,
            "title": title,
            "meta": {},
            "servers": [],
            "last_sync": 0,
        }
        subs = self.subscriptions
        subs.append(entry)
        self.subscriptions = subs
        return entry

    def remove_subscription(self, sub_id: str) -> None:
        self.subscriptions = [s for s in self.subscriptions if s.get("id") != sub_id]

    def update_subscription(self, sub_id: str, **fields) -> None:
        subs = self.subscriptions
        for s in subs:
            if s.get("id") == sub_id:
                s.update(fields)
                break
        self.subscriptions = subs

    def get_subscription(self, sub_id: str) -> Optional[dict]:
        for s in self.subscriptions:
            if s.get("id") == sub_id:
                return s
        return None

    def all_servers(self) -> list:
        out = []
        for sub in self.subscriptions:
            for srv in sub.get("servers", []):
                tagged = dict(srv)
                tagged["_sub_id"] = sub.get("id")
                out.append(tagged)
        return out

    @property
    def routing(self) -> dict:
        return cast(dict, self._data.setdefault("routing", dict(DEFAULT_STATE["routing"])))

    def set_routing(self, key: str, values: list) -> None:
        self._data.setdefault("routing", {})[key] = values
        self.save()

    @property
    def autoconnect(self) -> bool:
        return cast(bool, self._data.get("autoconnect", False))

    @autoconnect.setter
    def autoconnect(self, v: bool) -> None:
        self._data["autoconnect"] = v
        self.save()

    @property
    def core_type(self) -> str:
        return cast(str, self._data.get("core_type", "sing-box"))

    @core_type.setter
    def core_type(self, v: str) -> None:
        self._data["core_type"] = v
        self.save()

    @property
    def favorites(self) -> list:
        return cast(list, self._data.get("favorites", []))

    @favorites.setter
    def favorites(self, v: list) -> None:
        self._data["favorites"] = v
        self.save()

    @property
    def last_sub_sync(self) -> float:
        return cast(float, self._data.get("last_sub_sync", 0))

    @last_sub_sync.setter
    def last_sub_sync(self, v: float) -> None:
        self._data["last_sub_sync"] = v
        self.save()

    @property
    def kill_switch(self) -> bool:
        return cast(bool, self._data.get("kill_switch", False))

    @kill_switch.setter
    def kill_switch(self, v: bool) -> None:
        self._data["kill_switch"] = v
        self.save()

    @property
    def language(self) -> str:
        return cast(str, self._data.get("language", "ru"))

    @language.setter
    def language(self, v: str) -> None:
        self._data["language"] = v
        self.save()

    @property
    def theme(self) -> str:
        v = self._data.get("theme", "light")
        return v if v in ("light", "dark", "system") else "light"

    @theme.setter
    def theme(self, v: str) -> None:
        self._data["theme"] = v if v in ("light", "dark", "system") else "light"
        self.save()

    @property
    def accent(self) -> str:
        return cast(str, self._data["accent"])

    @accent.setter
    def accent(self, v: str) -> None:
        self._data["accent"] = v
        self.save()

    @property
    def hero_scene(self) -> str:
        return cast(str, self._data["hero_scene"])

    @hero_scene.setter
    def hero_scene(self, v: str) -> None:
        self._data["hero_scene"] = v
        self.save()

    @property
    def ping_sort(self) -> str:
        v = self._data.get("ping_sort", "none")
        return v if v in ("none", "fast", "slow") else "none"

    @ping_sort.setter
    def ping_sort(self, v: str) -> None:
        self._data["ping_sort"] = v if v in ("none", "fast", "slow") else "none"
        self.save()

    @property
    def binary_hashes(self) -> dict:
        return cast(dict, self._data.get("binary_hashes", {}))

    @binary_hashes.setter
    def binary_hashes(self, v: dict) -> None:
        self._data["binary_hashes"] = v
        self.save()
