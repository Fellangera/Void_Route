from __future__ import annotations

import logging

logger = logging.getLogger("VoidRoute.OSProxy")


def set_windows_proxy(enable: bool, host: str = "127.0.0.1", port: int = 10809):
    import ctypes
    import winreg

    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER,
        r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
        0, winreg.KEY_SET_VALUE,
    ) as key:
        if enable:
            winreg.SetValueEx(key, "ProxyEnable",   0, winreg.REG_DWORD, 1)
            winreg.SetValueEx(key, "ProxyServer",   0, winreg.REG_SZ,    f"{host}:{port}")
            winreg.SetValueEx(key, "ProxyOverride", 0, winreg.REG_SZ,
                              "localhost;127.*;10.*;172.16.*;192.168.*;<local>")
        else:
            winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 0)
    ctypes.windll.Wininet.InternetSetOptionW(0, 39, 0, 0)
    ctypes.windll.Wininet.InternetSetOptionW(0, 37, 0, 0)
    logger.info(f"System proxy {'enabled' if enable else 'disabled'}")
