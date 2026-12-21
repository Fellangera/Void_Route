from __future__ import annotations

from PyQt6.QtWidgets import QScrollArea

from ..widgets.segmented import SegmentedControl
from ..widgets.surfaces import (
    ListRow,
    action_row,
    card,
    divider,
    new_page,
    page_header,
    section_label,
    toggle_row,
)


def build_page_settings(win) -> QScrollArea:
    scroll, lay = new_page()
    lay.addLayout(page_header("settings.title"))

    system_card, system_lay = card()
    section_label(system_lay, "settings.section.system")
    auto_row, win._chk_autostart = toggle_row(
        win, "power.svg", "settings.autostart.title", "settings.autostart.subtitle",
    )
    win._chk_autostart.setChecked(win._is_autostart_enabled())
    win._chk_autostart.stateChanged.connect(win._on_autostart_changed)
    system_lay.addWidget(auto_row)
    lay.addWidget(system_card)

    security_card, security_lay = card()
    section_label(security_lay, "settings.section.security")
    ks_row, win._chk_killswitch = toggle_row(
        win, "shield.svg", "settings.killswitch.title", "settings.killswitch.subtitle",
    )
    win._chk_killswitch.setChecked(win.state.kill_switch)
    win._chk_killswitch.stateChanged.connect(win._on_killswitch_toggled)
    security_lay.addWidget(ks_row)
    divider(security_lay)
    dns_row = action_row(win, "globe.svg", "settings.dnsleak.title", "settings.dnsleak.subtitle")
    dns_row.clicked.connect(win._run_dns_leak_test)
    security_lay.addWidget(dns_row)
    lay.addWidget(security_card)

    app_card, app_lay = card()
    section_label(app_lay, "settings.section.app")
    language_switch = SegmentedControl(
        [("en", "language.en"), ("ru", "language.ru")], win.state.language, height=36,
    )
    language_switch.changed.connect(win._on_language_changed)
    language_row = ListRow(
        win, "language.svg", "settings.language.title", "settings.language.subtitle",
        trailing=language_switch, interactive=False, chevron=False,
    )
    app_lay.addWidget(language_row)
    divider(app_lay)
    update_row = action_row(win, "reset.svg", "settings.update_check.title", "settings.update_check.subtitle")
    update_row.clicked.connect(lambda: win._check_for_updates(True))
    app_lay.addWidget(update_row)
    divider(app_lay)
    changelog_row = action_row(win, "changelog.svg", "settings.changelog.title", "settings.changelog.subtitle")
    changelog_row.clicked.connect(win._show_changelog)
    app_lay.addWidget(changelog_row)
    divider(app_lay)
    about_row = action_row(win, "info.svg", "settings.about.title", "settings.about.subtitle")
    about_row.clicked.connect(win._show_about)
    app_lay.addWidget(about_row)
    lay.addWidget(app_card)

    advanced_card, advanced_lay = card()
    section_label(advanced_lay, "settings.section.advanced")
    logs_row = action_row(win, "log.svg", "settings.export_logs.title", "settings.export_logs.subtitle")
    logs_row.clicked.connect(win._export_logs)
    advanced_lay.addWidget(logs_row)
    divider(advanced_lay)
    folder_row = action_row(win, "info.svg", "settings.open_data_folder.title", "settings.open_data_folder.subtitle")
    folder_row.clicked.connect(win._open_data_folder)
    advanced_lay.addWidget(folder_row)
    divider(advanced_lay)
    reset_row = action_row(win, "reset.svg", "settings.reset.title", "settings.reset.subtitle")
    reset_row.clicked.connect(win._reset_all_settings)
    advanced_lay.addWidget(reset_row)
    lay.addWidget(advanced_card)

    lay.addStretch()
    return scroll
