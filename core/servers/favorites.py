from __future__ import annotations

import hashlib
import json


def server_key(server: dict) -> str:
    payload = json.dumps(server, sort_keys=True, ensure_ascii=False)
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:16]


def is_favorite(server: dict, favorites: set[str]) -> bool:
    return server_key(server) in favorites


def toggle(server: dict, favorites: set[str]) -> set[str]:
    key = server_key(server)
    new_favs = set(favorites)
    if key in new_favs:
        new_favs.discard(key)
    else:
        new_favs.add(key)
    return new_favs
