from __future__ import annotations

import hashlib
import logging
import os
from typing import Optional

logger = logging.getLogger("VoidRoute.Integrity")


def sha256_of(path: str) -> Optional[str]:
    if not path or not os.path.isfile(path):
        return None
    try:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError as e:
        logger.warning(f"Could not hash {path}: {e}")
        return None


def verify_binary(name: str, path: str, state) -> tuple[bool, str]:
    digest = sha256_of(path)
    if digest is None:
        return False, "missing"

    hashes = dict(state.binary_hashes)
    prior = hashes.get(name)

    if prior is None:
        hashes[name] = digest
        state.binary_hashes = hashes
        logger.info(f"Integrity: recorded first-seen hash for {name}")
        return True, "first-seen"

    if prior == digest:
        return True, "unchanged"

    logger.warning(
        f"Integrity: {name} hash changed since it was first seen "
        f"(expected {prior[:12]}…, got {digest[:12]}…) — the binary on "
        f"disk was replaced."
    )
    return False, f"mismatch: {name} was replaced since first run"
