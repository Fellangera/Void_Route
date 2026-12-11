import os

import requests

HOSTS_URL = "https://raw.githubusercontent.com/Flowseal/zapret-discord-youtube/refs/heads/main/.service/hosts"
SYSTEM_HOSTS = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "drivers", "etc", "hosts")
_TIMEOUT = 10


def hosts_status() -> tuple[bool, str]:
    response = requests.get(HOSTS_URL, headers={"Cache-Control": "no-cache"}, timeout=_TIMEOUT)
    response.raise_for_status()
    remote = response.text
    lines = [line for line in remote.splitlines() if line.strip()]
    with open(SYSTEM_HOSTS, encoding="utf-8", errors="replace") as f:
        local = f.read()
    return lines[0] in local and lines[-1] in local, remote
