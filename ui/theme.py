from __future__ import annotations

import json
import math
import os
import winreg

from PyQt6.QtGui import QColor, QPalette

from common.paths import state_path


def windows_theme() -> str:
    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER,
        r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
    ) as key:
        apps_use_light, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
    return "light" if apps_use_light else "dark"


def resolve_theme(preference: str) -> str:
    return windows_theme() if preference == "system" else preference


def _read_preferences() -> dict:
    path = state_path()
    if not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


VIOLET_HUE = 295.0
ACCENTS = {
    "violet": (VIOLET_HUE, 1.0),
    "blue": (255.0, 1.1),
    "teal": (195.0, 1.1),
    "green": (150.0, 1.1),
    "amber": (72.0, 1.15),
    "rose": (357.0, 1.1),
    "graphite": (VIOLET_HUE, 0.0),
}

_PREFERENCES = _read_preferences()
THEME = resolve_theme(_PREFERENCES.get("theme", "light"))
ACCENT_NAME = _PREFERENCES.get("accent", "violet")


def _srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _linear_to_srgb(c: float) -> float:
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def _to_oklab(color: QColor) -> tuple[float, float, float]:
    r, g, b = (_srgb_to_linear(c) for c in (color.redF(), color.greenF(), color.blueF()))
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (
        0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
        1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
        0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s,
    )


def _from_oklab(light: float, a: float, b: float) -> tuple[float, float, float]:
    l = (light + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (light - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (light - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (
        4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
        -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
        -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s,
    )


def _in_gamut(rgb: tuple[float, float, float]) -> bool:
    return all(-0.002 <= c <= 1.002 for c in rgb)


def shift_color(color: str, accent: str = ACCENT_NAME, base_hue: float = VIOLET_HUE) -> str:
    target_hue, chroma_scale = ACCENTS[accent]
    light, a, b = _to_oklab(QColor(color))
    chroma = math.hypot(a, b) * chroma_scale
    hue = math.atan2(b, a) + math.radians(target_hue - base_hue)

    def rgb_at(factor: float) -> tuple[float, float, float]:
        return _from_oklab(light, chroma * factor * math.cos(hue), chroma * factor * math.sin(hue))

    factor = 1.0
    if not _in_gamut(rgb_at(1.0)):
        low, high = 0.0, 1.0
        for _ in range(24):
            mid = (low + high) / 2
            if _in_gamut(rgb_at(mid)):
                low = mid
            else:
                high = mid
        factor = low
    r, g, bl = (min(1.0, max(0.0, _linear_to_srgb(max(0.0, c)))) for c in rgb_at(factor))
    return "#{:02X}{:02X}{:02X}".format(round(r * 255), round(g * 255), round(bl * 255))


def _rgba(color: str, alpha: float) -> str:
    qcolor = QColor(color)
    return f"rgba({qcolor.red()},{qcolor.green()},{qcolor.blue()},{alpha})"


_BASE_PALETTES = {
    "dark": {
        "BG": "#141218", "BG_CARD": "#211F26", "BG_SURFACE": "#2B2930", "BG_ELEVATED": "#36343B",
        "SIDEBAR_BG": "#1D1B20", "BORDER": "#49454F", "BORDER_LIT": "#938F99",
        "ACCENT": "#D0BCFF", "ACCENT_DIM": "#B69DF8", "ACCENT_LIGHT": "#4F378B", "ACCENT_SOFT": "#EADDFF",
        "ON_ACCENT": "#381E72", "PRIMARY_CONTAINER": "#4F378B", "ON_PRIMARY_CONTAINER": "#EADDFF",
        "SECONDARY_CONTAINER": "#4A4458", "ON_SECONDARY_CONTAINER": "#E8DEF8",
        "TEXT": "#E6E0E9", "TEXT_SEC": "#938F99", "TEXT_MID": "#CAC4D0",
    },
    "light": {
        "BG": "#FEF7FF", "BG_CARD": "#F3EDF7", "BG_SURFACE": "#ECE6F0", "BG_ELEVATED": "#E6E0E9",
        "SIDEBAR_BG": "#F7F2FA", "BORDER": "#CAC4D0", "BORDER_LIT": "#79747E",
        "ACCENT": "#6750A4", "ACCENT_DIM": "#7F67BE", "ACCENT_LIGHT": "#EADDFF", "ACCENT_SOFT": "#6750A4",
        "ON_ACCENT": "#FFFFFF", "PRIMARY_CONTAINER": "#EADDFF", "ON_PRIMARY_CONTAINER": "#21005D",
        "SECONDARY_CONTAINER": "#E8DEF8", "ON_SECONDARY_CONTAINER": "#1D192B",
        "TEXT": "#1D1B20", "TEXT_SEC": "#79747E", "TEXT_MID": "#49454F",
    },
}
_GLOW_ALPHA = {"dark": 0.16, "light": 0.10}


def palette(mode: str, accent: str) -> dict[str, str]:
    colors = {name: shift_color(value, accent) for name, value in _BASE_PALETTES[mode].items()}
    colors["ACCENT_GLOW"] = _rgba(colors["ACCENT"], _GLOW_ALPHA[mode])
    return colors


_ACTIVE = palette(THEME, ACCENT_NAME)
BG = _ACTIVE["BG"]
BG_CARD = _ACTIVE["BG_CARD"]
BG_SURFACE = _ACTIVE["BG_SURFACE"]
BG_ELEVATED = _ACTIVE["BG_ELEVATED"]
SIDEBAR_BG = _ACTIVE["SIDEBAR_BG"]
BORDER = _ACTIVE["BORDER"]
BORDER_LIT = _ACTIVE["BORDER_LIT"]
ACCENT = _ACTIVE["ACCENT"]
ACCENT_DIM = _ACTIVE["ACCENT_DIM"]
ACCENT_LIGHT = _ACTIVE["ACCENT_LIGHT"]
ACCENT_GLOW = _ACTIVE["ACCENT_GLOW"]
ACCENT_SOFT = _ACTIVE["ACCENT_SOFT"]
ON_ACCENT = _ACTIVE["ON_ACCENT"]
PRIMARY_CONTAINER = _ACTIVE["PRIMARY_CONTAINER"]
ON_PRIMARY_CONTAINER = _ACTIVE["ON_PRIMARY_CONTAINER"]
SECONDARY_CONTAINER = _ACTIVE["SECONDARY_CONTAINER"]
ON_SECONDARY_CONTAINER = _ACTIVE["ON_SECONDARY_CONTAINER"]
TEXT = _ACTIVE["TEXT"]
TEXT_SEC = _ACTIVE["TEXT_SEC"]
TEXT_MID = _ACTIVE["TEXT_MID"]

if THEME == "dark":
    ERROR_CONTAINER = "#8C1D18"
    ON_ERROR_CONTAINER = "#F9DEDC"
    SUCCESS = "#81C995"
    WARNING = "#FDD663"
    ERROR = "#F2B8B5"
else:
    ERROR_CONTAINER = "#F9DEDC"
    ON_ERROR_CONTAINER = "#410E0B"
    SUCCESS = "#1E8E3E"
    WARNING = "#B06000"
    ERROR = "#B3261E"

R_XS = 4
R_SM = 8
R_MD = 12
R_LG = 16
R_CARD = 20
R_XL = 28
R_WINDOW = 24

SIDEBAR_W   = 284
TITLEBAR_H  = 68
GUTTER      = 24
CONTENT_TOP = 4
SIDEBAR_INSET = 16


def tooltip_palette() -> QPalette:
    palette = QPalette()
    for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive, QPalette.ColorGroup.Disabled):
        palette.setColor(group, QPalette.ColorRole.ToolTipBase, QColor(TEXT))
        palette.setColor(group, QPalette.ColorRole.ToolTipText, QColor(BG))
    return palette


def full_qss() -> str:
    return f"""
QMainWindow, QWidget {{
    background-color: {BG};
    color: {TEXT};
    font-family: "Roboto", "Segoe UI Variable Text", "Segoe UI", sans-serif;
    font-size: 13px;
}}
QMainWindow {{
    background-color: transparent;
}}
/* Suppress Qt's native dotted keyboard-focus rectangle everywhere — it
   shows up on buttons/cards/nav items when navigating with Tab or when
   the platform's "keyboard cues" are toggled (often via Alt), and clashes
   with this app's custom focus/hover styling which is handled per-widget
   instead. */
*:focus {{
    outline: none;
}}
QLabel {{
    color: {TEXT};
    background: transparent;
    border: none;
}}
QFrame {{
    border: none;
}}
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{
    background: transparent; width: 0px; margin: 0;
}}
QScrollBar::handle:vertical {{
    background: transparent; min-height: 0px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}

QLineEdit {{
    background: {BG_SURFACE};
    border: 2px solid transparent;
    border-radius: {R_MD}px;
    color: {TEXT};
    padding: 8px 14px;
    font-size: 14px;
    selection-background-color: {PRIMARY_CONTAINER};
    selection-color: {ON_PRIMARY_CONTAINER};
}}
QLineEdit:focus {{ border: 2px solid {ACCENT}; }}

QTextEdit {{
    background: transparent;
    border: 1px solid {BORDER_LIT};
    border-radius: {R_XS}px;
    color: {TEXT};
    padding: 8px 12px;
    font-size: 13px;
    selection-background-color: {PRIMARY_CONTAINER};
    selection-color: {ON_PRIMARY_CONTAINER};
}}
QTextEdit:focus {{ border: 2px solid {ACCENT}; padding: 7px 11px; }}
"""



def input_style() -> str:
    return f"""
        QLineEdit {{
            background: {BG_SURFACE};
            border: 2px solid transparent;
            border-radius: {R_MD}px;
            color: {TEXT};
            font-size: 14px;
            padding: 0 14px;
            selection-background-color: {PRIMARY_CONTAINER};
            selection-color: {ON_PRIMARY_CONTAINER};
        }}
        QLineEdit:focus {{
            border: 2px solid {ACCENT};
        }}
        QLineEdit::placeholder {{
            color: {TEXT_SEC};
        }}
    """


def icon_box_qss() -> str:
    return f"""
        background: {SECONDARY_CONTAINER};
        border: none;
        border-radius: {R_MD}px;
    """
