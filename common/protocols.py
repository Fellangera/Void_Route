import os
import sys
import winreg

from core.servers.subscription.uri_parsers import KNOWN_SCHEMES

LINK_SERVER_NAME = "VoidRoute_OpenLink"
URL_SCHEMES = tuple(scheme.removesuffix("://") for scheme in KNOWN_SCHEMES if "+" not in scheme)
_LINK_PREFIXES = tuple(f"{scheme}://" for scheme in URL_SCHEMES)
_CLASSES_KEY = r"Software\Classes"


def _open_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" "%1"'
    return f'"{sys.executable}" "{os.path.abspath(sys.argv[0])}" "%1"'


def register_url_schemes() -> None:
    command = _open_command()
    for scheme in URL_SCHEMES:
        base = rf"{_CLASSES_KEY}\{scheme}"
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, base) as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, f"URL:{scheme} Protocol")
            winreg.SetValueEx(key, "URL Protocol", 0, winreg.REG_SZ, "")
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{base}\shell\open\command") as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, command)


def link_from_argv(argv: list[str]) -> str | None:
    for arg in argv[1:]:
        if arg.lower().startswith(_LINK_PREFIXES):
            return arg
    return None


def send_link_to_running_instance(link: str) -> bool:
    try:
        with open(rf"\\.\pipe\{LINK_SERVER_NAME}", "r+b", buffering=0) as pipe:
            pipe.write(link.encode("utf-8"))
    except FileNotFoundError:
        return False
    return True
