import os
import shutil

from . import __version__
from .errors import ZapretError
from .lists import apply_ipset_mode, ensure_user_lists
from .system import WINWS_EXE


class ZapretFiles:
    def __init__(self, base_dir: str, appdata_dir: str):
        self.bundle = os.path.join(base_dir, "bin", "zapret")
        self.root = os.path.join(appdata_dir, "zapret")
        self.bin = os.path.join(self.root, "bin")
        self.lists = os.path.join(self.root, "lists")
        self.lua = os.path.join(self.root, "lua")
        self.winws = os.path.join(self.bin, WINWS_EXE)
        self.log = os.path.join(self.root, "winws.log")
        self.targets = os.path.join(self.bundle, "utils", "targets.txt")
        self._stamp = os.path.join(self.root, ".version")

    def deploy(self, ipset_mode: str) -> None:
        bundled_winws = os.path.join(self.bundle, "bin", WINWS_EXE)
        if not os.path.isfile(bundled_winws):
            raise ZapretError("zapret.error.missing_files", path=bundled_winws)
        if not self._is_current():
            shutil.copytree(os.path.join(self.bundle, "bin"), self.bin, dirs_exist_ok=True)
            shutil.copytree(os.path.join(self.bundle, "lua"), self.lua, dirs_exist_ok=True)
            shutil.copytree(os.path.join(self.bundle, "lists"), self.lists, dirs_exist_ok=True)
            apply_ipset_mode(self.lists, ipset_mode)
            with open(self._stamp, "w", encoding="utf-8") as f:
                f.write(__version__)
        ensure_user_lists(self.lists)

    def _is_current(self) -> bool:
        if not (os.path.isfile(self._stamp) and os.path.isfile(self.winws)):
            return False
        with open(self._stamp, encoding="utf-8") as f:
            return f.read() == __version__
