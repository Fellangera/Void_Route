from __future__ import annotations

import logging
import os
import time
from datetime import datetime
from urllib.parse import urlparse

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (
    QApplication,
    QMessageBox,
)

from core.network.nettools import server_ping_key
from core.servers.favorites import server_key
from core.servers.favorites import toggle as _fav_toggle

from ..dialogs.base import ThemedMessageBox
from ..dialogs.manual_import import ManualImportDialog
from ..dialogs.qr import build_qr_dialog
from ..i18n import plural_word, tr
from ..tabs.servers_tab import build_subscription_card
from ..widgets.menu_popup import PopupMenu
from ..widgets.server_card import ServerCard
from ..widgets.workers import FetchThread, ServerPingWorker, disconnect_signals

CARD_BATCH = 20

logger = logging.getLogger("VoidRoute")


class SubscriptionMixin:

    def _hydrate_routing_ui(self):
        routes = self.state.routing
        self.tags_domains.set_tags(routes.get("vpn_domains", []))
        self.tags_procs.set_tags(routes.get("vpn_processes", []))
        self.tags_direct.set_tags(routes.get("direct_domains", []))
        self._update_mode_label()

    def _load_saved(self):
        self._hydrate_routing_ui()

        self.servers = self.state.all_servers()
        self._rebuild_subscription_cards()
        self._start_ping_workers()

        for sub in self.state.subscriptions:
            if sub.get("url"):
                self._sync_sub(sub["id"], silent=True)

        if self._tgws_config["autostart"]:
            QTimer.singleShot(500, self._tgws_start)

        self._zapret_on_startup()

    def _add_subscription(self, url: str, name: str = ""):
        url = (url or "").strip()
        if not url:
            return
        entry = self.state.add_subscription(url, title=name)
        self._rebuild_subscription_cards()
        self._sync_sub(entry["id"])

    def _rebuild_subscription_cards(self):
        while self._subs_layout.count() > 1:
            item = self._subs_layout.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()
        self._sub_cards = {}

        subs = self.state.subscriptions
        self._subs_empty_lbl.setVisible(not subs)
        self._servers_search.setVisible(bool(subs))

        for i, sub in enumerate(subs):
            card = build_subscription_card(self, sub["id"])
            self._subs_layout.insertWidget(i, card)
            self._update_sub_group_header(sub["id"])

        self._rebuild_cards()

    def _update_all_sub_headers(self):
        for sub in self.state.subscriptions:
            self._update_sub_group_header(sub["id"])

    def _sync_sub(self, sub_id: str, silent: bool = False):
        sub = self.state.get_subscription(sub_id)
        if sub is None:
            return
        url = sub.get("url", "").strip()
        if not url:
            return

        old = self._fetch_threads.get(sub_id)
        if old and old.isRunning():
            disconnect_signals(old, old.done, old.fail)

        card = self._sub_cards.get(sub_id)
        if card and not silent:
            card["btn_fetch"].setEnabled(False)

        thread = FetchThread(url)
        thread.done.connect(lambda servers, u, meta, sid=sub_id: self._on_fetched(sid, servers, u, meta))
        thread.fail.connect(lambda err, sid=sub_id: self._on_fetch_fail(sid, err, silent))
        self._fetch_threads[sub_id] = thread
        thread.start()

    def _on_fetched(self, sub_id: str, servers: list, url: str, meta: dict | None = None):
        card = self._sub_cards.get(sub_id)
        if card:
            card["btn_fetch"].setEnabled(True)

        sub = self.state.get_subscription(sub_id)
        if sub is None or sub.get("url") != url:
            return

        title = sub.get("title") or (meta or {}).get("title", "")
        self.state.update_subscription(
            sub_id, servers=servers, meta=meta or {}, last_sync=time.time(),
            title=title,
        )
        self.servers = self.state.all_servers()
        self._rebuild_cards()
        self._start_ping_workers()
        self._update_sub_group_header(sub_id)

    def _on_fetch_fail(self, sub_id: str, err: str, silent: bool):
        card = self._sub_cards.get(sub_id)
        if card:
            card["btn_fetch"].setEnabled(True)
        if not silent:
            self._show_error(tr("servers.fetch_failed").format(err=err))

    def _on_flags_loaded(self):
        for card in self.server_cards:
            if card is not None:
                card.refresh_flag()
        self.server_summary.refresh_flag()
        if self._tray:
            self._tray.refresh_flags()

    def _rebuild_cards(self):
        for card in self._sub_cards.values():
            layout = card["servers_layout"]
            while layout.count() > 1:
                item = layout.takeAt(0)
                if item and item.widget():
                    item.widget().deleteLater()

        self.server_cards = [None] * len(self.servers)
        self._card_queue = [
            (sub_id, i)
            for sub_id, indices in self._indices_by_sub().items()
            if sub_id in self._sub_cards
            for i in self._ordered_indices(indices)
        ]
        self._build_card_batch()

        self._refresh_status_server()
        if self._tray:
            self._tray.set_servers(self.servers, self.active_idx)

    def _build_card_batch(self):
        batch = self._card_queue[:CARD_BATCH]
        self._card_queue = self._card_queue[CARD_BATCH:]
        for sub_id, i in batch:
            srv = self.servers[i]
            is_fav = server_key(srv) in self._favorites
            sc = ServerCard(i, srv, i == self.active_idx, is_favorite=is_fav)
            sc.selected.connect(self._select_server)
            sc.favorite_toggled.connect(self._toggle_favorite)
            cached_ms = self._pings.get(server_ping_key(srv))
            if cached_ms is not None:
                sc.set_ping(cached_ms)
            layout = self._sub_cards[sub_id]["servers_layout"]
            layout.insertWidget(layout.count() - 1, sc)
            self.server_cards[i] = sc
        self._apply_server_filter()
        if self._card_queue:
            self._card_timer.start()
        else:
            self._apply_ping_sort()

    def _apply_server_filter(self):
        query = self._servers_search.text().strip().casefold()
        by_sub = self._indices_by_sub()
        total = 0
        for sub_id, card in self._sub_cards.items():
            matched = 0
            for i in by_sub.get(sub_id, []):
                if self.server_cards[i] is None:
                    continue
                hit = self.server_cards[i].matches(query)
                self.server_cards[i].setVisible(hit)
                matched += hit
            card["card"].setVisible(matched > 0 or not query)
            total += matched
        self._servers_no_match.setVisible(bool(query) and total == 0)

    def _indices_by_sub(self) -> dict:
        by_sub: dict = {}
        for i, srv in enumerate(self.servers):
            by_sub.setdefault(srv.get("_sub_id"), []).append(i)
        return by_sub

    def _ordered_indices(self, indices: list) -> list:
        mode = self.state.ping_sort

        def key(i):
            favorite = 0 if server_key(self.servers[i]) in self._favorites else 1
            ms = self._pings.get(server_ping_key(self.servers[i]))
            if mode == "none" or ms is None or ms < 0:
                return (favorite, 1, 0)
            return (favorite, 0, ms if mode == "fast" else -ms)

        return sorted(indices, key=key)

    def _apply_ping_sort(self):
        for sub_id, indices in self._indices_by_sub().items():
            card = self._sub_cards.get(sub_id)
            if card is None:
                continue
            layout = card["servers_layout"]
            built = [i for i in self._ordered_indices(indices) if self.server_cards[i] is not None]
            for pos, i in enumerate(built):
                sc = self.server_cards[i]
                layout.removeWidget(sc)
                layout.insertWidget(pos, sc)

    def _on_ping_sort_changed(self, mode: str):
        self.state.ping_sort = mode
        self._apply_ping_sort()

    def _toggle_favorite(self, idx: int):
        if not (0 <= idx < len(self.servers)):
            return
        self._favorites = _fav_toggle(self.servers[idx], self._favorites)
        self.state.favorites = sorted(self._favorites)
        self._rebuild_cards()

    def _start_ping_workers(self):
        self._stop_ping_worker()
        if not self.servers:
            return
        self._ping_worker = ServerPingWorker(list(self.servers), self.manager, parent=self)
        self._ping_worker.finished.connect(self._on_ping_worker_finished)
        self._ping_worker.ping_completed.connect(self._on_ping_result)
        self._ping_worker.start()

    def _on_ping_worker_finished(self):
        worker = self.sender()
        if worker is self._ping_worker:
            self._ping_worker = None
        worker.deleteLater()

    def _on_ping_result(self, idx: int, ms: int):
        if 0 <= idx < len(self.servers):
            if self.server_cards[idx] is not None:
                self.server_cards[idx].set_ping(ms)
            self._pings[server_ping_key(self.servers[idx])] = ms
            if idx == self.active_idx:
                self.server_summary.set_ping(ms)
            if self.state.ping_sort != "none":
                self._ping_sort_timer.start()

    def _stop_ping_worker(self):
        w = self._ping_worker
        if w is not None:
            disconnect_signals(w, w.ping_completed)
            w.stop()
        self._ping_worker = None

    def _tray_quick_connect(self, idx: int):
        QTimer.singleShot(0, lambda: self._do_tray_quick_connect(idx))

    def _tray_quick_disconnect(self):
        QTimer.singleShot(0, self._stop_vpn)

    def _do_tray_quick_connect(self, idx: int):
        if idx < 0 or idx >= len(self.servers):
            return
        self.active_idx = idx
        self.state.last_server_index = idx
        for i, card in enumerate(self.server_cards):
            if card is not None:
                card.set_active(i == idx)
        srv = self.servers[idx]
        self._set_status_server(srv)
        if self._tray:
            self._tray.set_servers(self.servers, self.active_idx)
        if self.manager.is_running:
            self._restart_vpn_silent(srv)
        else:
            self._start_vpn()

    def _update_sub_group_header(self, sub_id: str):
        card = self._sub_cards.get(sub_id)
        sub = self.state.get_subscription(sub_id)
        if card is None or sub is None:
            return

        meta = sub.get("meta") or {}
        title = (sub.get("title") or meta.get("title") or "").strip()
        if not title:
            url = sub.get("url", "").strip()
            title = (urlparse(url).hostname if url else "") or tr("servers.default_title")
        card["title_lbl"].setText(title)

        count = len(sub.get("servers", []))
        word = plural_word(count, "server", "servers", "сервер", "сервера", "серверов")
        rows = [(tr("servers.info.servers"), f"{count} {word}")]

        total = meta.get("total")
        upload = meta.get("upload")
        download = meta.get("download")
        if total:
            used = (upload or 0) + (download or 0)
            rows.append((tr("servers.info.traffic"), tr("servers.gb_used_of_total").format(used=used / (1024 ** 3), total=total / (1024 ** 3))))
        elif upload is not None or download is not None:
            used = (upload or 0) + (download or 0)
            rows.append((tr("servers.info.traffic"), tr("servers.gb_used").format(used=used / (1024 ** 3))))

        expire = meta.get("expire")
        if expire:
            days = int((expire - time.time()) // 86400)
            rows.append((tr("servers.info.expires"), tr("servers.days_left").format(days=days) if days >= 0 else tr("servers.expired")))

        last_sync = sub.get("last_sync")
        stamp = datetime.fromtimestamp(last_sync).strftime("%d.%m.%Y, %H:%M") if last_sync else "—"
        rows.append((tr("servers.info.updated"), stamp))

        card["info_rows"] = rows
        summary = [tr("servers.no_servers")] if count == 0 else [rows[0][1]]
        if expire:
            summary.append(rows[-2][1])
        card["meta_lbl"].setText("  •  ".join(summary))

    def _sub_title_for(self, srv: dict) -> str:
        sub = self.state.get_subscription(srv.get("_sub_id"))
        if sub is None:
            return ""
        meta = sub.get("meta") or {}
        title = (sub.get("title") or meta.get("title") or "").strip()
        if title:
            return title
        url = sub.get("url", "").strip()
        return (urlparse(url).hostname if url else "") or ""

    def _set_status_server(self, srv):
        if srv is None:
            self.server_summary.set_server(None, "", None)
            return
        self.server_summary.set_server(srv, self._sub_title_for(srv), self._pings.get(server_ping_key(srv)))

    def _refresh_status_server(self):
        if 0 <= self.active_idx < len(self.servers):
            self._set_status_server(self.servers[self.active_idx])
        else:
            self._set_status_server(None)

    def _show_sub_menu(self, sub_id: str):
        card = self._sub_cards.get(sub_id)
        if card is None:
            return
        menu = PopupMenu(os.path.join(self.base_dir, "icons"), self)
        menu.add_item("edit.svg", tr("servers.menu.edit"), lambda: self._sub_edit(sub_id))
        menu.add_item("link.svg", tr("servers.menu.copy_link"), lambda: self._sub_copy_link(sub_id))
        menu.add_item("qr_code.svg", tr("servers.menu.show_qr"), lambda: self._sub_show_qr(sub_id))
        menu.add_separator()
        menu.add_item("trash.svg", tr("servers.menu.delete"), lambda: self._sub_delete(sub_id), danger=True)
        menu.popup_below(card["btn_more"], align_right=True)

    def _sub_edit(self, sub_id: str):
        sub = self.state.get_subscription(sub_id)
        if sub is None:
            return
        dlg = ManualImportDialog(self)
        dlg.txt_name.setText(sub.get("title", ""))
        dlg.txt_url.setText(sub.get("url", ""))
        if dlg.exec() != dlg.DialogCode.Accepted:
            return
        name, url = dlg.get_values()
        if not url:
            return
        self.state.update_subscription(sub_id, url=url, title=name)
        self._update_sub_group_header(sub_id)
        self._sync_sub(sub_id)

    def _sub_copy_link(self, sub_id: str):
        sub = self.state.get_subscription(sub_id)
        if sub and sub.get("url"):
            QApplication.clipboard().setText(sub["url"])

    def _sub_show_qr(self, sub_id: str):
        sub = self.state.get_subscription(sub_id)
        if not sub or not sub.get("url"):
            return
        dlg = build_qr_dialog(self, sub.get("title", ""), sub["url"])
        dlg.exec()

    def _sub_delete(self, sub_id: str):
        reply = ThemedMessageBox.question(
            self, tr("servers.delete_confirm.title"),
            tr("servers.delete_confirm.body"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        active_key = None
        if 0 <= self.active_idx < len(self.servers):
            active_key = server_key(self.servers[self.active_idx])

        self.state.remove_subscription(sub_id)
        self.servers = self.state.all_servers()

        self.active_idx = -1
        if active_key is not None:
            for i, srv in enumerate(self.servers):
                if server_key(srv) == active_key:
                    self.active_idx = i
                    break
        self.state.last_server_index = self.active_idx
        self._refresh_status_server()

        self._rebuild_subscription_cards()
        self._start_ping_workers()

    def _select_server(self, idx):
        self.active_idx = idx
        self.state.last_server_index = idx
        for i, card in enumerate(self.server_cards):
            if card is not None:
                card.set_active(i == idx)
        srv = self.servers[idx]
        self._set_status_server(srv)
        if self.manager.is_running:
            self._restart_vpn_silent(srv)
        else:
            if self._tray:
                self._tray.set_servers(self.servers, self.active_idx)
