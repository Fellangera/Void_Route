import re
import subprocess
import time
import winreg

from .errors import ZapretError
from .system import WINWS_EXE, is_process_running, kill_processes, require_admin, run

SERVICE_NAME = "zapret"
_REG_PATH = r"System\CurrentControlSet\Services\zapret"
_REG_VALUE = "zapret-discord-youtube"
_START_WAIT_SECONDS = 6.0
_WINDIVERT_SERVICES = ("WinDivert", "WinDivert14")
_SERVICE_NOT_FOUND = 1060
_STATE_VALUE = re.compile(
    r"\b(RUNNING|STOPPED|START_PENDING|STOP_PENDING|CONTINUE_PENDING|PAUSE_PENDING|PAUSED)\b"
)


def query_state(name: str) -> str | None:
    result = run(["sc", "query", name])
    if result.returncode == _SERVICE_NOT_FOUND:
        return None
    if result.returncode != 0:
        raise ZapretError("zapret.error.sc_failed", output=result.stdout.strip())
    match = _STATE_VALUE.search(result.stdout)
    return match.group(1) if match else "UNKNOWN"


def service_state() -> str | None:
    return query_state(SERVICE_NAME)


def installed_strategy() -> str | None:
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _REG_PATH) as key:
            return winreg.QueryValueEx(key, _REG_VALUE)[0]
    except FileNotFoundError:
        return None


def remove_services(names: list[str]) -> None:
    for name in names:
        run(["net", "stop", name])
        run(["sc", "delete", name])


def release_windivert() -> bool:
    remove_services(list(_WINDIVERT_SERVICES))
    return query_state("WinDivert") is None


def install_service(winws: str, args: list[str], strategy: str) -> None:
    require_admin()
    remove_services([SERVICE_NAME])
    kill_processes(WINWS_EXE)
    command_line = subprocess.list2cmdline([winws, *args])
    created = run(
        ["sc", "create", SERVICE_NAME, "binPath=", command_line,
         "DisplayName=", SERVICE_NAME, "start=", "auto"]
    )
    if created.returncode != 0:
        raise ZapretError("zapret.error.service_create_failed", output=created.stdout.strip())
    run(["sc", "description", SERVICE_NAME, "Zapret DPI bypass software"])
    run(["sc", "start", SERVICE_NAME])
    with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, _REG_PATH) as key:
        winreg.SetValueEx(key, _REG_VALUE, 0, winreg.REG_SZ, strategy)
    deadline = time.monotonic() + _START_WAIT_SECONDS
    while time.monotonic() < deadline:
        if service_state() == "RUNNING" or is_process_running(WINWS_EXE):
            return
        time.sleep(0.3)
    raise ZapretError("zapret.error.service_start_failed")


def remove_service() -> None:
    require_admin()
    remove_services([SERVICE_NAME])
    kill_processes(WINWS_EXE)
    remove_services(list(_WINDIVERT_SERVICES))
