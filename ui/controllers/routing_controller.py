from __future__ import annotations

import logging

from ..dialogs.process_picker import ProcessPickerDialog
from ..i18n import plural_word, tr
from ..theme import (
    ACCENT,
    TEXT,
    WARNING,
)

logger = logging.getLogger("VoidRoute")


class RoutingMixin:

    def _add_to_tags(self, tags_widget, line_edit):
        val = line_edit.text().strip()
        if val and val not in tags_widget._tags:
            tags_widget._tags.append(val)
            tags_widget._rebuild()
            tags_widget.changed.emit(tags_widget._tags)
        line_edit.clear()

    def _pick_apps_for_routing(self):
        dlg = ProcessPickerDialog(self, self.base_dir, self.tags_procs.get_tags())
        if dlg.exec() == dlg.DialogCode.Accepted:
            merged = sorted(set(self.tags_procs.get_tags()) | set(dlg.selected_names()), key=str.lower)
            self.tags_procs.set_tags(merged)
            self.tags_procs.changed.emit(merged)

    def _reset_routing(self):
        self.tags_domains.set_tags(self.state.routing.get("vpn_domains", []))
        self.tags_procs.set_tags(self.state.routing.get("vpn_processes", []))
        self.tags_direct.set_tags(self.state.routing.get("direct_domains", []))
        self._on_routing_changed()

    def _on_direct_changed(self, *_):
        domains = self.tags_direct.get_tags()
        self.state.set_routing("direct_domains", domains)
        self._live_update_timer.start()

    def _on_routing_changed(self, *_):
        domains = self.tags_domains.get_tags()
        procs = self.tags_procs.get_tags()
        self.state.set_routing("vpn_domains", domains)
        self.state.set_routing("vpn_processes", procs)
        self.state.set_routing("tunnel_mode", self.seg_tunnel.value())
        self._update_mode_label()
        self._live_update_timer.start()

    def _apply_routing_live(self):
        if self.manager.is_running:
            self._restart_vpn_silent()

    def _current_routing(self) -> dict:
        full_mode = self.seg_tunnel.value() == "full"
        direct_domains   = self.state.routing.get("direct_domains",   [])
        direct_processes = self.state.routing.get("direct_processes", [])
        if full_mode:
            return {
                "vpn_domains":      [],
                "vpn_processes":    [],
                "direct_domains":   direct_domains,
                "direct_processes": direct_processes,
            }
        return {
            "vpn_domains":      self.tags_domains.get_tags(),
            "vpn_processes":    self.tags_procs.get_tags(),
            "direct_domains":   direct_domains,
            "direct_processes": direct_processes,
        }

    def _update_mode_label(self):
        domains = self.tags_domains.get_tags()
        procs = self.tags_procs.get_tags()
        full = self.seg_tunnel.value() == "full"
        if full:
            self.lbl_mode.setText(tr("mode.full_tunnel"))
            self.lbl_mode.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {WARNING};")
        elif domains or procs:
            total = len(domains) + len(procs)
            word = plural_word(total, "rule", "rules", "правило", "правила", "правил")
            self.lbl_mode.setText(f"{tr('mode.split_tunnel')}, {total} {word}")
            self.lbl_mode.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {ACCENT};")
        else:
            self.lbl_mode.setText(tr("mode.full_tunnel_empty"))
            self.lbl_mode.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {TEXT};")
