from __future__ import annotations

import os
import sys

APP_NAME = "VoidRoute"


def get_base_dir() -> str:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return sys._MEIPASS
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _ensure(*parts: str) -> str:
    path = os.path.join(os.environ["APPDATA"], APP_NAME, *parts)
    os.makedirs(path, exist_ok=True)
    return path


def get_appdata_dir() -> str:
    return _ensure()


def get_config_dir() -> str:
    return _ensure("config")


def get_runtime_dir() -> str:
    return _ensure("runtime")


def get_logs_dir() -> str:
    return _ensure("logs")


def state_path() -> str:
    return os.path.join(get_config_dir(), "state.json")


def zapret_config_path() -> str:
    return os.path.join(get_config_dir(), "zapret.json")


def tgws_config_path() -> str:
    return os.path.join(get_config_dir(), "tgwsproxy.json")


def engine_config_path() -> str:
    return os.path.join(get_runtime_dir(), "engine.json")


def killswitch_snapshot_path() -> str:
    return os.path.join(get_runtime_dir(), "killswitch.json")
