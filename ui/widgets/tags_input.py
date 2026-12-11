from __future__ import annotations

from PyQt6.QtCore import QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QCursor, QMouseEvent
from PyQt6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..i18n import mark_text
from .text_metrics import lift_css
from ..theme import (
    ACCENT,
    ERROR_CONTAINER,
    ON_ACCENT,
    ON_ERROR_CONTAINER,
    ON_SECONDARY_CONTAINER,
    SECONDARY_CONTAINER,
)


class _TagRow(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def minimumSizeHint(self) -> QSize:
        return QSize(0, super().minimumSizeHint().height())


class TagsInputWidget(QWidget):
    changed = pyqtSignal(list)

    _H_GAP    = 6
    _V_GAP    = 4

    def __init__(self, placeholder="", parent=None):
        super().__init__(parent)
        self._tags: list[str] = []
        self._placeholder = placeholder
        self._pending = False
        self._rows: list[QWidget] = []
        self._setup()

    def _setup(self):
        self._outer = QVBoxLayout(self)
        self._outer.setContentsMargins(0, 0, 0, 0)
        self._outer.setSpacing(6)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        input_row = QHBoxLayout()
        input_row.setSpacing(8)
        self.input = QLineEdit()
        self.input.setPlaceholderText(self._placeholder)
        self.input.setFixedHeight(38)
        self.input.returnPressed.connect(self._add_current)
        input_row.addWidget(self.input)

        self.add_button = QPushButton()
        mark_text(self.add_button, "tags.add_button")
        self.add_button.setFixedSize(56, 38)
        self.add_button.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.add_button.setStyleSheet(f"""
            QPushButton {{
                background: {SECONDARY_CONTAINER};
                border: none;
                border-radius: 19px;
                color: {ON_SECONDARY_CONTAINER};
                font-size: 13px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background: {ACCENT};
                color: {ON_ACCENT};
            }}
        """)
        self.add_button.clicked.connect(self._add_current)
        input_row.addWidget(self.add_button)
        self._outer.addLayout(input_row)

        self._tags_box = QVBoxLayout()
        self._tags_box.setContentsMargins(0, 0, 0, 0)
        self._tags_box.setSpacing(self._V_GAP)
        self._outer.addLayout(self._tags_box)


    @staticmethod
    def _tag_style() -> str:
        return f"""
        QPushButton {{
            background: {SECONDARY_CONTAINER};
            border: none;
            border-radius: 15px;
            color: {ON_SECONDARY_CONTAINER};
            font-size: 13px;
            font-weight: 600;
            padding: 0 14px;
            {lift_css(13)}
        }}
        QPushButton:hover {{
            color: {ON_ERROR_CONTAINER};
            background: {ERROR_CONTAINER};
        }}
    """

    def _clear_rows(self):
        for rw in self._rows:
            self._tags_box.removeWidget(rw)
            rw.hide()
            rw.setParent(None)
        self._rows.clear()

    def _rebuild(self):
        if not self._pending:
            self._pending = True
            QTimer.singleShot(0, self._do_rebuild)

    def _make_tag_button(self, text: str) -> QPushButton:
        btn = QPushButton(text)
        btn.setStyleSheet(self._tag_style())
        btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        btn.setFixedHeight(30)
        btn.clicked.connect(lambda checked=False, v=text: self._remove_tag(v))
        return btn

    def _do_rebuild(self):
        self._pending = False
        avail = self.width()
        if avail < 40:
            return

        self._clear_rows()
        if not self._tags:
            self.updateGeometry()
            return

        rows: list[list[QPushButton]] = []
        cur: list[QPushButton] = []
        cur_w = 0
        for tag in self._tags:
            btn = self._make_tag_button(tag)
            tw = btn.sizeHint().width()
            gap = self._H_GAP if cur else 0
            if cur and cur_w + gap + tw > avail:
                rows.append(cur)
                cur = [btn]
                cur_w = tw
            else:
                cur.append(btn)
                cur_w += gap + tw
        if cur:
            rows.append(cur)

        for row_buttons in rows:
            rw = _TagRow(self)
            rl = QHBoxLayout(rw)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.setSpacing(self._H_GAP)
            for btn in row_buttons:
                rl.addWidget(btn)
            rl.addStretch()
            self._tags_box.addWidget(rw)
            rw.show()
            self._rows.append(rw)

        self.updateGeometry()
        QTimer.singleShot(0, self._refresh_hover)

    def _refresh_hover(self):
        pos = self.mapFromGlobal(QCursor.pos())
        child = self.childAt(pos)
        if isinstance(child, QPushButton):
            local = child.mapFromGlobal(QCursor.pos())
            ev = QMouseEvent(
                QMouseEvent.Type.MouseMove,
                local.toPointF(),
                Qt.MouseButton.NoButton,
                Qt.MouseButton.NoButton,
                Qt.KeyboardModifier.NoModifier,
            )
            QApplication.sendEvent(child, ev)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._tags and event.size().width() != event.oldSize().width():
            self._rebuild()


    def _add_current(self):
        val = self.input.text().strip()
        if val and val not in self._tags:
            self._tags.append(val)
            self._rebuild()
            self.changed.emit(self._tags)
        self.input.clear()

    def _remove_tag(self, val: str):
        if val in self._tags:
            self._tags.remove(val)
            self._rebuild()
            self.changed.emit(self._tags)

    def _rebuild_sync(self):
        self._pending = False
        self._do_rebuild()

    def set_tags(self, tags: list[str]):
        self._tags = list(tags)
        self._rebuild()

    def get_tags(self) -> list[str]:
        return list(self._tags)
