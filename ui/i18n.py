from __future__ import annotations

import json
import os

from PyQt6.QtCore import QEvent, QObject, QPoint, QRect
from PyQt6.QtWidgets import QToolTip

from common.paths import get_base_dir

_LANGUAGES = ("ru", "en")
_LOCALES_DIR = os.path.join(get_base_dir(), "locales")


def _load_locale(lang: str) -> dict[str, str]:
    with open(os.path.join(_LOCALES_DIR, f"{lang}.json"), encoding="utf-8") as f:
        return json.load(f)


_CURRENT = "ru"
_STRINGS: dict[str, dict[str, str]] = {lang: _load_locale(lang) for lang in _LANGUAGES}


def set_language(lang: str) -> None:
    global _CURRENT
    if lang not in _LANGUAGES:
        raise ValueError(f"Unsupported language: {lang!r}")
    _CURRENT = lang


def tr(key: str) -> str:
    return _STRINGS[_CURRENT][key]


def plural_word(n: int, en_one: str, en_many: str, ru_one: str, ru_few: str, ru_many: str) -> str:
    if _CURRENT == "en":
        return en_one if n == 1 else en_many
    n_abs = abs(n) % 100
    n1 = n_abs % 10
    if 11 <= n_abs <= 14:
        return ru_many
    if n1 == 1:
        return ru_one
    if 2 <= n1 <= 4:
        return ru_few
    return ru_many


_KEY_PROP = "_i18n_key"
_PLACEHOLDER_PROP = "_i18n_placeholder_key"
_TOOLTIP_PROP = "_i18n_tooltip_key"


def mark_text(widget, key: str):
    widget.setText(tr(key))
    widget.setProperty(_KEY_PROP, key)
    return widget


def mark_placeholder(widget, key: str):
    widget.setPlaceholderText(tr(key))
    widget.setProperty(_PLACEHOLDER_PROP, key)
    return widget


class _TooltipRelay(QObject):
    def eventFilter(self, obj, event):
        if event.type() != QEvent.Type.ToolTip or not obj.toolTip():
            return False
        window = obj.window()
        area = QRect(obj.mapTo(window, QPoint(0, 0)), obj.size())
        QToolTip.showText(event.globalPos(), obj.toolTip(), window, area, obj.toolTipDuration())
        return True


_tooltip_relay = _TooltipRelay()


def mark_tooltip(widget, key: str):
    widget.setToolTip(tr(key))
    widget.setProperty(_TOOLTIP_PROP, key)
    widget.installEventFilter(_tooltip_relay)
    return widget


def retranslate_all(root: QObject) -> None:
    objects = [root] + list(root.findChildren(QObject))
    for obj in objects:
        key = obj.property(_KEY_PROP)
        if key:
            obj.setText(tr(key))
        pkey = obj.property(_PLACEHOLDER_PROP)
        if pkey:
            obj.setPlaceholderText(tr(pkey))
        tkey = obj.property(_TOOLTIP_PROP)
        if tkey:
            obj.setToolTip(tr(tkey))
