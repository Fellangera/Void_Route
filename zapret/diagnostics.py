import os
import re
import shutil
import winreg
from dataclasses import dataclass

import psutil

from .errors import ZapretError
from .files import ZapretFiles
from .service import query_state, release_windivert, remove_services
from .system import WINWS_EXE, enable_tcp_timestamps, is_process_running, kill_processes, require_admin

CONFLICTING_SERVICES = ("GoodbyeDPI", "discordfix_zapret", "winws1", "winws2")
_DISCORD_PROCESSES = ("Discord.exe", "DiscordPTB.exe", "DiscordCanary.exe", "DiscordDevelopment.exe")
_DISCORD_DIRS = ("discord", "discordptb", "discordcanary", "discorddevelopment")
_DISCORD_CACHE = ("Cache", "Code Cache", "GPUCache")
_INTERNET_SETTINGS = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
_DOH_ROOT = r"System\CurrentControlSet\Services\Dnscache\InterfaceSpecificParameters"
from .hosts import SYSTEM_HOSTS as _HOSTS


@dataclass(frozen=True)
class Check:
    id: str
    level: str
    detail: str = ""


def _services() -> list[tuple[str, str]]:
    return [(svc.name(), svc.display_name()) for svc in psutil.win_service_iter()]


def _matching(services: list[tuple[str, str]], *words: str) -> list[str]:
    return [
        name
        for name, display in services
        if any(word in f"{name} {display}".lower() for word in words)
    ]


def _proxy() -> Check:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _INTERNET_SETTINGS) as key:
        if not winreg.QueryValueEx(key, "ProxyEnable")[0]:
            return Check("proxy", "ok")
        try:
            server = winreg.QueryValueEx(key, "ProxyServer")[0]
        except FileNotFoundError:
            server = ""
    return Check("proxy", "warn", server)


def _has_doh(key) -> bool:
    try:
        if winreg.QueryValueEx(key, "DohFlags")[0] > 0:
            return True
    except FileNotFoundError:
        pass
    index = 0
    while True:
        try:
            name = winreg.EnumKey(key, index)
        except OSError:
            return False
        with winreg.OpenKey(key, name) as sub:
            if _has_doh(sub):
                return True
        index += 1


def _doh() -> Check:
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _DOH_ROOT) as key:
            configured = _has_doh(key)
    except FileNotFoundError:
        configured = False
    return Check("doh", "ok" if configured else "warn")


def _hosts() -> Check:
    with open(_HOSTS, encoding="utf-8", errors="replace") as f:
        text = f.read().lower()
    return Check("hosts", "warn" if ("youtube.com" in text or "youtu.be" in text) else "ok")


def _windivert() -> Check:
    if is_process_running(WINWS_EXE) or query_state("WinDivert") in (None, "STOPPED"):
        return Check("windivert", "ok")
    if release_windivert():
        return Check("windivert", "warn", "released")
    remove_services(["GoodbyeDPI"])
    if release_windivert():
        return Check("windivert", "warn", "released")
    return Check("windivert", "error")


def run_diagnostics(files: ZapretFiles) -> list[Check]:
    require_admin()
    services = _services()
    killer = _matching(services, "killer")
    checkpoint = _matching(services, "tracsrvwrapper") + _matching(services, "epwd")
    smartbyte = _matching(services, "smartbyte")
    intel = [n for n, d in services if all(w in f"{n} {d}".lower() for w in ("intel", "connectivity", "network"))]
    vpn = _matching(services, "vpn", "happservice")
    conflicts = [name for name in CONFLICTING_SERVICES if query_state(name) is not None]
    onedrive = os.environ.get("OneDrive", "")
    in_onedrive = bool(onedrive) and files.root.lower().startswith(onedrive.lower())
    has_sys = os.path.isdir(files.bin) and any(f.lower().endswith(".sys") for f in os.listdir(files.bin))

    def flag(id_: str, bad: bool, level: str, detail: str = "") -> Check:
        return Check(id_, level if bad else "ok", detail if bad else "")

    return [
        flag("bfe", query_state("BFE") != "RUNNING", "error"),
        _proxy(),
        Check("tcp_timestamps", "ok" if enable_tcp_timestamps() else "error"),
        flag("adguard", is_process_running("AdguardSvc.exe"), "error"),
        flag("killer", bool(killer), "error", ", ".join(killer)),
        flag("intel", bool(intel), "error", ", ".join(intel)),
        flag("checkpoint", bool(checkpoint), "error", ", ".join(checkpoint)),
        flag("smartbyte", bool(smartbyte), "error", ", ".join(smartbyte)),
        flag("cyrillic", bool(re.search("[а-яА-ЯёЁ]", files.root)), "warn", files.root),
        flag("onedrive", in_onedrive, "error", files.root),
        flag("windivert_file", not has_sys, "error"),
        flag("vpn", bool(vpn), "warn", ", ".join(vpn[:5])),
        _doh(),
        _hosts(),
        _windivert(),
        flag("conflicts", bool(conflicts), "error", ", ".join(conflicts)),
    ]


def remove_conflicts() -> None:
    require_admin()
    remove_services([name for name in CONFLICTING_SERVICES if query_state(name) is not None])
    release_windivert()


def clear_discord_cache() -> list[str]:
    for name in _DISCORD_PROCESSES:
        kill_processes(name)
    appdata = os.environ["APPDATA"]
    cleared = []
    for folder in _DISCORD_DIRS:
        base = os.path.join(appdata, folder)
        if not os.path.isdir(base):
            continue
        for cache in _DISCORD_CACHE:
            path = os.path.join(base, cache)
            if os.path.isdir(path):
                shutil.rmtree(path)
        cleared.append(folder)
    if not cleared:
        raise ZapretError("zapret.error.discord_not_found")
    return cleared
