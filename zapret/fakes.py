import hashlib
import os
import shutil

KINDS = {"discord": "ACTIVE_DISCORD_UDP.bin", "game": "ACTIVE_GAME_UDP.bin"}


def _digest(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def list_fakes(bin_dir: str) -> list[str]:
    return sorted(
        file[:-4]
        for file in os.listdir(bin_dir)
        if file.lower().endswith(".bin") and not file.startswith("ACTIVE_")
    )


def current_fake(bin_dir: str, kind: str) -> str | None:
    active = _digest(os.path.join(bin_dir, KINDS[kind]))
    for name in list_fakes(bin_dir):
        if _digest(os.path.join(bin_dir, f"{name}.bin")) == active:
            return name
    return None


def replace_fake(bin_dir: str, kind: str, name: str) -> None:
    shutil.copyfile(os.path.join(bin_dir, f"{name}.bin"), os.path.join(bin_dir, KINDS[kind]))
