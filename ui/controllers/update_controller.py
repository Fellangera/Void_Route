from __future__ import annotations

import logging
import sys
from typing import Optional

from core import update
from common.version import __version__

from ..dialogs.base import StandardButton, ThemedMessageBox
from ..dialogs.update_progress import UpdateProgressDialog
from ..i18n import tr
from ..widgets.workers import CallbackWorker, UpdateDownloadWorker

logger = logging.getLogger(__name__)

_NOTES_LIMIT = 700


class UpdateMixin:
    _update_check_worker: Optional[CallbackWorker] = None
    _update_download_worker: Optional[UpdateDownloadWorker] = None
    _update_progress: Optional[UpdateProgressDialog] = None

    def _check_updates_on_startup(self) -> None:
        if getattr(sys, "frozen", False):
            self._check_for_updates(False)

    def _check_for_updates(self, manual: bool) -> None:
        if self._update_check_worker is not None or self._update_download_worker is not None:
            return
        self._update_check_worker = CallbackWorker(self._fetch_update)
        self._update_check_worker.result.connect(lambda value: self._on_update_checked(value, manual))
        self._update_check_worker.start()

    @staticmethod
    def _fetch_update():
        release = update.fetch_latest()
        return release if update.is_newer(release) else None

    def _on_update_checked(self, value, manual: bool) -> None:
        self._update_check_worker = None
        if isinstance(value, Exception):
            logger.warning("Update check failed: %s", value)
            if manual:
                ThemedMessageBox.warning(self, "VoidRoute", tr("update.check_failed").format(err=value))
            return
        if value is None:
            if manual:
                ThemedMessageBox.information(self, "VoidRoute", tr("update.none").format(version=__version__))
            return
        notes = value.notes if len(value.notes) <= _NOTES_LIMIT else value.notes[:_NOTES_LIMIT].rstrip() + "…"
        answer = ThemedMessageBox.question(
            self,
            tr("update.available.title"),
            tr("update.available.text").format(version=value.version, current=__version__, notes=notes),
            StandardButton.Yes | StandardButton.No,
            StandardButton.Yes,
        )
        if answer == StandardButton.Yes:
            self._start_update_download(value)

    def _start_update_download(self, release) -> None:
        self._update_progress = UpdateProgressDialog(self, release.version)
        self._update_download_worker = UpdateDownloadWorker(release)
        self._update_download_worker.progress.connect(self._update_progress.set_progress)
        self._update_download_worker.done.connect(self._on_update_downloaded)
        self._update_download_worker.start()
        self._update_progress.show()

    def _on_update_downloaded(self, value) -> None:
        self._update_progress.accept()
        self._update_progress = None
        self._update_download_worker = None
        if isinstance(value, Exception):
            logger.error("Update download failed: %s", value)
            ThemedMessageBox.critical(self, "VoidRoute", tr("update.download_failed").format(err=value))
            return
        update.launch_installer(value)
        self._quit_app()
