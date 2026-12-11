import os
import subprocess
import tempfile
import winreg
from xml.sax.saxutils import escape

from .process import WIN_CREATE_NO_WINDOW

TASK_NAME = "VoidRoute"
AUTOSTART_ARGUMENT = "--autostart"

_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_APPROVED_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"

_TASK_XML = """<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <Principals>
    <Principal id="Author">
      <UserId>{user}</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>HighestAvailable</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Priority>4</Priority>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{exe}</Command>
      <WorkingDirectory>{cwd}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"""


def _schtasks(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["schtasks", *args],
        capture_output=True,
        text=True,
        errors="replace",
        creationflags=WIN_CREATE_NO_WINDOW,
    )


def _task_exists() -> bool:
    return _schtasks("/Query", "/TN", TASK_NAME).returncode == 0


def _run_command(executable: str) -> str:
    return f'"{executable}" {AUTOSTART_ARGUMENT}'


def _delete_value(subkey: str) -> None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, subkey, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, TASK_NAME)
    except FileNotFoundError:
        pass


def _disabled_in_task_manager() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _APPROVED_KEY) as key:
            data, _ = winreg.QueryValueEx(key, TASK_NAME)
    except FileNotFoundError:
        return False
    return bool(data[0] & 1)


def is_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as key:
            winreg.QueryValueEx(key, TASK_NAME)
    except FileNotFoundError:
        return False
    return not _disabled_in_task_manager()


def enable(executable: str) -> None:
    user = f"{os.environ['USERDOMAIN']}\\{os.environ['USERNAME']}"
    xml = _TASK_XML.format(
        user=escape(user),
        exe=escape(executable),
        cwd=escape(os.path.dirname(executable)),
    )
    handle, path = tempfile.mkstemp(suffix=".xml")
    os.close(handle)
    try:
        with open(path, "w", encoding="utf-16") as f:
            f.write(xml)
        result = _schtasks("/Create", "/TN", TASK_NAME, "/XML", path, "/F")
    finally:
        os.remove(path)
    if result.returncode != 0:
        raise OSError(result.stderr.strip())
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as key:
        winreg.SetValueEx(key, TASK_NAME, 0, winreg.REG_SZ, _run_command(executable))
    _delete_value(_APPROVED_KEY)


def disable() -> None:
    _delete_value(_RUN_KEY)
    _delete_value(_APPROVED_KEY)
    if not _task_exists():
        return
    result = _schtasks("/Delete", "/TN", TASK_NAME, "/F")
    if result.returncode != 0:
        raise OSError(result.stderr.strip())
