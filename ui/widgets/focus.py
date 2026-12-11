from __future__ import annotations

from PyQt6.QtCore import Qt

KEYBOARD_REASONS = (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason)


class KeyboardFocus:
    _keyboard_focus = False

    def focusInEvent(self, e):
        self._keyboard_focus = e.reason() in KEYBOARD_REASONS
        self.update()
        super().focusInEvent(e)

    def focusOutEvent(self, e):
        self._keyboard_focus = False
        self.update()
        super().focusOutEvent(e)
