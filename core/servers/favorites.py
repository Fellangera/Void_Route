from __future__ import annotations

from core.network.nettools import server_ping_key


def server_key(server: dict) -> str:
    return server_ping_key(server)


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
