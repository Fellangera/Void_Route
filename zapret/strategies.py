import os
import re

from .errors import ZapretError
from .system import WINWS_EXE

_TOKEN = re.compile(r'(?:[^\s"]+|"[^"]*")+')
_PLACEHOLDER = re.compile(r"%\w+%")


def _natural_key(name: str) -> str:
    return re.sub(r"\d+", lambda match: match.group().zfill(8), name.lower().replace(")", ""))


def list_strategies(bundle_dir: str) -> list[str]:
    names = [file[:-4] for file in os.listdir(bundle_dir) if file.lower().endswith(".bat")]
    if not names:
        raise ZapretError("zapret.error.no_strategies")
    return sorted(names, key=_natural_key)


def _command_text(name: str, bat_text: str) -> str:
    collected = []
    started = False
    for line in bat_text.replace("\r", "").split("\n"):
        if not started:
            index = line.lower().find(WINWS_EXE)
            if index == -1:
                continue
            started = True
            line = line[index + len(WINWS_EXE):].lstrip('"')
        line = line.rstrip()
        if not line:
            continue
        collected.append(line.rstrip("^"))
        if not line.endswith("^"):
            return " ".join(collected)
    if not started:
        raise ZapretError("zapret.error.bad_strategy", name=name)
    return " ".join(collected)


def build_args(
    bundle_dir: str,
    name: str,
    bin_dir: str,
    lists_dir: str,
    lua_dir: str,
    game_tcp: str,
    game_udp: str,
    youtube_ws: tuple[list[str], list[str]],
) -> list[str]:
    with open(os.path.join(bundle_dir, f"{name}.bat"), encoding="utf-8") as f:
        text = f.read()
    values = {
        "%BIN%": bin_dir + os.sep,
        "%LISTS%": lists_dir + os.sep,
        "%LUA%": lua_dir + os.sep,
        "%GameFilterTCP%": game_tcp,
        "%GameFilterUDP%": game_udp,
    }
    expansions = {"%YoutubeWSOptions%": youtube_ws[0], "%YoutubeWSProfile%": youtube_ws[1]}
    args = ["--chdir"]
    for token in _TOKEN.findall(_command_text(name, text)):
        if token in expansions:
            args.extend(expansions[token])
            continue
        arg = token.replace('"', "")
        for placeholder, value in values.items():
            arg = arg.replace(placeholder, value)
        if _PLACEHOLDER.search(arg):
            raise ZapretError("zapret.error.bad_strategy", name=name)
        args.append(arg)
    return args


def desync_modes(args: list[str]) -> list[str]:
    modes = []
    for arg in args:
        if arg.startswith("--lua-desync="):
            mode = arg.partition("=")[2].partition(":")[0]
            if mode not in modes:
                modes.append(mode)
    return modes
