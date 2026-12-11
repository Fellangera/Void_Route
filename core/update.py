from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.request
from typing import Callable, NamedTuple

from common.version import GITHUB_REPO, __version__

_API_URL = "https://api.github.com/repos/{repo}/releases/latest"
_INSTALLER_NAME = re.compile(r"^VoidRoute-Setup-.+\.exe$")
_CHUNK = 256 * 1024
_DETACHED_PROCESS = 0x00000008
_CREATE_NEW_PROCESS_GROUP = 0x00000200


class Release(NamedTuple):
    version: str
    notes: str
    asset_name: str
    url: str
    size: int
    sha256: str


def parse_version(text: str) -> tuple[int, ...]:
    match = re.fullmatch(r"v?(\d+(?:\.\d+)*)", text.strip())
    if match is None:
        raise ValueError(f"Unsupported version: {text!r}")
    return tuple(int(part) for part in match.group(1).split("."))


def _request(url: str) -> urllib.request.Request:
    return urllib.request.Request(
        url,
        headers={"User-Agent": f"VoidRoute/{__version__}", "Accept": "application/vnd.github+json"},
    )


def fetch_latest() -> Release:
    if not GITHUB_REPO:
        raise RuntimeError("GITHUB_REPO is not set in common/version.py")
    with urllib.request.urlopen(_request(_API_URL.format(repo=GITHUB_REPO)), timeout=15) as response:
        data = json.load(response)
    installers = [asset for asset in data["assets"] if _INSTALLER_NAME.match(asset["name"])]
    if len(installers) != 1:
        raise ValueError(f"Release {data['tag_name']} must contain exactly one VoidRoute-Setup-*.exe, found {len(installers)}")
    asset = installers[0]
    digest = asset.get("digest") or ""
    if not digest.startswith("sha256:"):
        raise ValueError(f"GitHub reports no SHA-256 digest for {asset['name']}")
    return Release(
        version=".".join(str(part) for part in parse_version(data["tag_name"])),
        notes=(data.get("body") or "").strip(),
        asset_name=asset["name"],
        url=asset["browser_download_url"],
        size=asset["size"],
        sha256=digest.removeprefix("sha256:").lower(),
    )


def is_newer(release: Release) -> bool:
    return parse_version(release.version) > parse_version(__version__)


def download(release: Release, progress: Callable[[int, int], None]) -> str:
    folder = os.path.join(tempfile.gettempdir(), "VoidRoute-update")
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    path = os.path.join(folder, release.asset_name)
    digest = hashlib.sha256()
    received = 0
    with urllib.request.urlopen(_request(release.url), timeout=30) as response, open(path, "wb") as target:
        while True:
            chunk = response.read(_CHUNK)
            if not chunk:
                break
            target.write(chunk)
            digest.update(chunk)
            received += len(chunk)
            progress(received, release.size)
    if received != release.size or digest.hexdigest() != release.sha256:
        os.remove(path)
        raise ValueError("Downloaded installer does not match the published checksum")
    return path


def launch_installer(path: str) -> None:
    subprocess.Popen(
        [path, "/S", "/R"],
        creationflags=_DETACHED_PROCESS | _CREATE_NEW_PROCESS_GROUP,
        close_fds=True,
    )
