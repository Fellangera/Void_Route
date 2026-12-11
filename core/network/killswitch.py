from __future__ import annotations

import json
import logging
import os
import subprocess

from common.paths import killswitch_snapshot_path
from common.process import WIN_CREATE_NO_WINDOW
from common.result import Result

logger = logging.getLogger("VoidRoute.KillSwitch")

_ALLOW_RULE = "VoidRoute-KillSwitch-Allow"
_PROFILES = ("Domain", "Private", "Public")


def _run(args: list) -> Result:
    try:
        r = subprocess.run(
            args,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=10, creationflags=WIN_CREATE_NO_WINDOW,
        )
        out = (r.stdout or b"").decode(errors="ignore") + (r.stderr or b"").decode(errors="ignore")
        return Result(r.returncode == 0, out.strip())
    except Exception as e:
        return Result.failure(str(e))


def _run_powershell(script: str) -> Result:
    return _run([
        "powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
        "-Command", script,
    ])


def _save_previous_policy(policy: dict) -> None:
    try:
        with open(killswitch_snapshot_path(), "w", encoding="utf-8") as f:
            json.dump(policy, f)
    except OSError as e:
        logger.warning(f"Could not save the previous firewall policy: {e}")


def _load_previous_policy() -> dict | None:
    try:
        with open(killswitch_snapshot_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _clear_saved_policy() -> None:
    try:
        os.remove(killswitch_snapshot_path())
    except FileNotFoundError:
        pass


def enable(core_binary_path: str) -> Result:
    disable()

    query = _run_powershell(
        "Get-NetFirewallProfile -Profile " + ",".join(_PROFILES)
        + " | Select-Object Name,DefaultOutboundAction | ConvertTo-Json -Compress"
    )
    if not query.ok:
        return Result.failure(f"Could not read the current firewall policy: {query.message}")
    try:
        rows = json.loads(query.message)
        if isinstance(rows, dict):
            rows = [rows]
        previous_policy = {row["Name"]: row["DefaultOutboundAction"] for row in rows}
    except (ValueError, KeyError, TypeError) as e:
        return Result.failure(f"Could not parse the current firewall policy: {e}")
    _save_previous_policy(previous_policy)

    set_default = _run_powershell(
        "Set-NetFirewallProfile -Profile " + ",".join(_PROFILES) + " -DefaultOutboundAction Block"
    )
    if not set_default.ok:
        _clear_saved_policy()
        logger.warning(f"Failed to enable kill switch: {set_default.message}")
        return Result.failure(f"Failed to enable kill switch (needs admin rights?): {set_default.message}")

    allow = _run([
        "netsh", "advfirewall", "firewall", "add", "rule",
        f"name={_ALLOW_RULE}", "dir=out", "action=allow",
        "enable=yes", "profile=any", f"program={core_binary_path}",
    ])
    if not allow.ok:
        disable()
        logger.warning(f"Failed to enable kill switch: {allow.message}")
        return Result.failure(f"Failed to enable kill switch (needs admin rights?): {allow.message}")

    logger.info("Kill switch enabled")
    return Result.success("OK")


def disable() -> Result:
    _run(["netsh", "advfirewall", "firewall", "delete", "rule", f"name={_ALLOW_RULE}"])

    previous_policy = _load_previous_policy()
    if previous_policy:
        for profile, action in previous_policy.items():
            if profile in _PROFILES and action:
                _run_powershell(f"Set-NetFirewallProfile -Profile {profile} -DefaultOutboundAction {action}")
        _clear_saved_policy()
    else:
        _run_powershell(
            "Set-NetFirewallProfile -Profile " + ",".join(_PROFILES) + " -DefaultOutboundAction Allow"
        )

    logger.info("Kill switch disabled")
    return Result.success("OK")
