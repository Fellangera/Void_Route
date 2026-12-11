from __future__ import annotations

import json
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


def _detect_theme() -> str:
    path = state_path()
    if not os.path.isfile(path):
        return "light"
    with open(path, encoding="utf-8") as f:
        return resolve_theme(json.load(f).get("theme", "light"))


THEME = _detect_theme()

if THEME == "dark":
    BG          = "#141218"
    BG_CARD     = "#211F26"
    BG_SURFACE  = "#2B2930"
    BG_ELEVATED = "#36343B"
    SIDEBAR_BG  = "#1D1B20"
    BORDER      = "#49454F"
    BORDER_LIT  = "#938F99"
    ACCENT      = "#D0BCFF"
    ACCENT_DIM  = "#B69DF8"
    ACCENT_LIGHT = "#4F378B"
    ACCENT_GLOW = "rgba(208,188,255,0.16)"
    ACCENT_SOFT = "#EADDFF"
    ON_ACCENT   = "#381E72"
    PRIMARY_CONTAINER = "#4F378B"
    ON_PRIMARY_CONTAINER = "#EADDFF"
    SECONDARY_CONTAINER = "#4A4458"
    ON_SECONDARY_CONTAINER = "#E8DEF8"
    ERROR_CONTAINER = "#8C1D18"
    ON_ERROR_CONTAINER = "#F9DEDC"
    SUCCESS     = "#81C995"
    WARNING     = "#FDD663"
    ERROR       = "#F2B8B5"
    TEXT        = "#E6E0E9"
    TEXT_SEC    = "#938F99"
    TEXT_MID    = "#CAC4D0"
else:
    BG          = "#FEF7FF"
    BG_CARD     = "#F3EDF7"
    BG_SURFACE  = "#ECE6F0"
    BG_ELEVATED = "#E6E0E9"
    SIDEBAR_BG  = "#F7F2FA"
    BORDER      = "#CAC4D0"
    BORDER_LIT  = "#79747E"
    ACCENT      = "#6750A4"
    ACCENT_DIM  = "#7F67BE"
    ACCENT_LIGHT = "#EADDFF"
    ACCENT_GLOW = "rgba(103,80,164,0.10)"
    ACCENT_SOFT = "#6750A4"
    ON_ACCENT   = "#FFFFFF"
    PRIMARY_CONTAINER = "#EADDFF"
    ON_PRIMARY_CONTAINER = "#21005D"
    SECONDARY_CONTAINER = "#E8DEF8"
    ON_SECONDARY_CONTAINER = "#1D192B"
    ERROR_CONTAINER = "#F9DEDC"
    ON_ERROR_CONTAINER = "#410E0B"
    SUCCESS     = "#1E8E3E"
    WARNING     = "#B06000"
    ERROR       = "#B3261E"
    TEXT        = "#1D1B20"
    TEXT_SEC    = "#79747E"
    TEXT_MID    = "#49454F"

R_XS = 4
R_SM = 8
R_MD = 12
R_LG = 16
R_CARD = 20
R_XL = 28
R_WINDOW = 24

SIDEBAR_W   = 284
TITLEBAR_H  = 68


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
