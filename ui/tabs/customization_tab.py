from __future__ import annotations

from PyQt6.QtWidgets import QHBoxLayout, QScrollArea, QWidget

from ..i18n import mark_text, mark_tooltip
from ..theme import ACCENTS, THEME, palette
from ..widgets.choice_tile import ChoiceTile, ColorDot
from ..widgets.hero import SCENE_MODES
from ..widgets.previews import paint_scene_preview, paint_theme_preview
from ..widgets.surfaces import CARD_PAD, caption_label, card, new_page, page_header, section_label

THEME_MODES = ("system", "light", "dark")
TILE_GAP = 10


def _row(widgets: list, trailing_stretch: bool) -> QWidget:
    row = QWidget()
    lay = QHBoxLayout(row)
    lay.setContentsMargins(CARD_PAD, 4, CARD_PAD, 0)
    lay.setSpacing(TILE_GAP)
    for widget in widgets:
        lay.addWidget(widget)
    if trailing_stretch:
        lay.addStretch(1)
    return row


def _hint(key: str):
    label = caption_label(key)
    label.setContentsMargins(CARD_PAD, 10, CARD_PAD, 18)
    return label


def build_page_customization(win) -> QScrollArea:
    scroll, lay = new_page()
    lay.addLayout(page_header("customization.title"))

    theme_card, theme_lay = card()
    section_label(theme_lay, "customization.section.theme")
    theme_tiles = []
    for mode in THEME_MODES:
        tile = ChoiceTile(lambda p, rect, m=mode: paint_theme_preview(p, rect, m), win.state.theme == mode)
        mark_text(tile, f"theme.{mode}")
        tile.clicked.connect(lambda _checked=False, m=mode: win._on_theme_toggled(m))
        theme_tiles.append(tile)
    theme_lay.addWidget(_row(theme_tiles, False))
    theme_lay.addWidget(_hint("customization.theme.hint"))
    lay.addWidget(theme_card)

    accent_card, accent_lay = card()
    section_label(accent_lay, "customization.section.accent")
    dots = []
    for name in ACCENTS:
        dot = ColorDot(palette(THEME, name)["ACCENT"], win.state.accent == name)
        mark_tooltip(dot, f"accent.{name}")
        dot.clicked.connect(lambda _checked=False, n=name: win._on_accent_chosen(n))
        dots.append(dot)
    accent_lay.addWidget(_row(dots, True))
    accent_lay.addWidget(_hint("customization.accent.hint"))
    lay.addWidget(accent_card)

    scene_card, scene_lay = card()
    section_label(scene_lay, "customization.section.scene")
    scene_tiles = []
    for mode in SCENE_MODES:
        tile = ChoiceTile(lambda p, rect, m=mode: paint_scene_preview(p, rect, m), win.state.hero_scene == mode)
        mark_text(tile, f"scene.{mode}")
        tile.clicked.connect(lambda _checked=False, m=mode: win._on_scene_chosen(m))
        scene_tiles.append(tile)
    scene_lay.addWidget(_row(scene_tiles, False))
    scene_lay.addWidget(_hint("customization.scene.hint"))
    lay.addWidget(scene_card)

    lay.addStretch()
    return scroll
