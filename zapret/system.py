import ctypes
import subprocess

import psutil

from common.process import WIN_CREATE_NO_WINDOW

from .errors import ZapretError

WINWS_EXE = "winws2.exe"


def run(command: list[str], timeout: float = 60) -> subprocess.CompletedProcess:
    return subprocess.run(
        command,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=timeout,
        creationflags=WIN_CREATE_NO_WINDOW,
    )


def require_admin() -> None:
    if not ctypes.windll.shell32.IsUserAnAdmin():
        raise ZapretError("zapret.error.admin")


def is_process_running(name: str) -> bool:
    return any(
        (proc.info["name"] or "").lower() == name.lower()
        for proc in psutil.process_iter(["name"])
    )


def kill_processes(name: str) -> None:
    for proc in psutil.process_iter(["name"]):
        if (proc.info["name"] or "").lower() == name.lower():
            try:
                proc.kill()
            except psutil.NoSuchProcess:
                continue


def enable_tcp_timestamps() -> bool:
    return run(["netsh", "interface", "tcp", "set", "global", "timestamps=enabled"]).returncode == 0
