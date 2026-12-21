"""GTK interface for Strata Shield."""

from __future__ import annotations

from pathlib import Path
import sys

for candidate in (Path("/usr/lib/strata"), Path(__file__).resolve().parents[1]):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

from strata_shield.quarantine import delete_item, list_quarantine, quarantine_file, restore_item
from strata_shield.scanner import scan_path
from strata_shield.status import protection_status


def _gtk():
    import gi

    gi.require_version("Gtk", "4.0")
    try:
        gi.require_version("Adw", "1")
        from gi.repository import Adw as AdwMod
    except (ValueError, ImportError):
        AdwMod = None
    from gi.repository import Gtk

    return Gtk, AdwMod


class ShieldApp:
    def __init__(self) -> None:
        self.Gtk, self.Adw = _gtk()
        if self.Adw is not None:
            self.app = self.Adw.Application(application_id="os.strata.Shield")
        else:
            self.app = self.Gtk.Application(application_id="os.strata.Shield")
        self.app.connect("activate", self.on_activate)
        self.findings = []

    def on_activate(self, app) -> None:
        window = self.Gtk.ApplicationWindow(application=app)
        window.set_title("Strata Shield")
        window.set_default_size(820, 640)
        self.window = window

        root = self.Gtk.Box(orientation=self.Gtk.Orientation.VERTICAL, spacing=10)
        root.set_margin_top(16)
        root.set_margin_bottom(16)
        root.set_margin_start(16)
        root.set_margin_end(16)

        title = self.Gtk.Label(label="Strata Shield")
        title.add_css_class("title-1")
        title.set_xalign(0)
        root.append(title)

        honesty = self.Gtk.Label(
            label=(
                "Layered defense: ClamAV daily definitions, a local neural-network heuristic, "
                "and Strata's read-only immutable OS plus Flatpak sandboxes. "
                "The neural network is a static file-risk scorer, not a guarantee."
            )
        )
        honesty.set_wrap(True)
        honesty.set_xalign(0)
        honesty.add_css_class("dim-label")
        root.append(honesty)

        self.status_label = self.Gtk.Label(label="")
        self.status_label.set_xalign(0)
        self.status_label.set_wrap(True)
        root.append(self.status_label)

        buttons = self.Gtk.Box(orientation=self.Gtk.Orientation.HORIZONTAL, spacing=8)
        for label, handler in (
            ("Refresh status", self.on_refresh),
            ("Quick Scan Downloads", self.on_quick_scan),
            ("Scan file or folder", self.on_custom_scan),
            ("Quarantine selected", self.on_quarantine_selected),
        ):
            button = self.Gtk.Button(label=label)
            button.connect("clicked", handler)
            buttons.append(button)
        root.append(buttons)

        self.path_entry = self.Gtk.Entry()
        self.path_entry.set_placeholder_text("Custom file or folder path")
        root.append(self.path_entry)

        self.results = self.Gtk.ListBox()
        self.results.set_selection_mode(self.Gtk.SelectionMode.SINGLE)
        self.results.connect("row-selected", self.on_result_selected)
        result_scroll = self.Gtk.ScrolledWindow()
        result_scroll.set_vexpand(True)
        result_scroll.set_child(self.results)
        root.append(result_scroll)

        self.detail = self.Gtk.Label(label="Select a result to see the neural-network risk breakdown.")
        self.detail.set_wrap(True)
        self.detail.set_xalign(0)
        root.append(self.detail)

        quarantine_title = self.Gtk.Label(label="Quarantine")
        quarantine_title.set_xalign(0)
        quarantine_title.add_css_class("title-3")
        root.append(quarantine_title)

        self.quarantine_list = self.Gtk.ListBox()
        self.quarantine_list.set_selection_mode(self.Gtk.SelectionMode.SINGLE)
        qscroll = self.Gtk.ScrolledWindow()
        qscroll.set_min_content_height(120)
        qscroll.set_child(self.quarantine_list)
        root.append(qscroll)

        qbuttons = self.Gtk.Box(orientation=self.Gtk.Orientation.HORIZONTAL, spacing=8)
        restore = self.Gtk.Button(label="Restore")
        restore.connect("clicked", self.on_restore)
        delete = self.Gtk.Button(label="Delete")
        delete.connect("clicked", self.on_delete)
        qbuttons.append(restore)
        qbuttons.append(delete)
        root.append(qbuttons)

        window.set_child(root)
        window.present()
        self.on_refresh(None)

    def on_refresh(self, _button) -> None:
        status = protection_status()
        self.status_label.set_text(
            "Protection: "
            f"ClamAV {'ready' if status['clamav_installed'] else 'missing'} · "
            f"definitions {'present' if status['definitions_present'] else 'pending'} · "
            f"last update {status['last_signature_update']} · "
            f"neural network {status['neural_network']} · "
            f"watcher {status['watcher']}"
        )
        self.reload_quarantine()

    def _clear(self, listbox) -> None:
        child = listbox.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            listbox.remove(child)
            child = nxt

    def show_findings(self, findings) -> None:
        self.findings = findings
        self._clear(self.results)
        for finding in findings:
            row = self.Gtk.ListBoxRow()
            label = self.Gtk.Label(label=f"{finding.tier}  {finding.score}/100  {finding.path}")
            label.set_xalign(0)
            label.set_margin_top(6)
            label.set_margin_bottom(6)
            row.set_child(label)
            row.finding = finding
            self.results.append(row)
        if not findings:
            self.detail.set_text("No files scanned.")

    def on_quick_scan(self, _button) -> None:
        downloads = Path.home() / "Downloads"
        downloads.mkdir(parents=True, exist_ok=True)
        self.show_findings(scan_path(downloads))

    def on_custom_scan(self, _button) -> None:
        raw = self.path_entry.get_text().strip()
        if not raw:
            self.detail.set_text("Enter a file or folder path first.")
            return
        self.show_findings(scan_path(raw))

    def on_result_selected(self, _listbox, row) -> None:
        if row is None:
            return
        finding = row.finding
        reasons = "\n".join(f"• {reason}" for reason in finding.reasons)
        features = ""
        if finding.neural:
            features = "\n".join(f"{name}: {value}" for name, value in finding.neural.features.items())
        self.detail.set_text(
            f"{finding.path}\nTier: {finding.tier}\nScore: {finding.score}/100\n\n{reasons}\n\nFeatures:\n{features}"
        )

    def on_quarantine_selected(self, _button) -> None:
        row = self.results.get_selected_row()
        if row is None:
            self.detail.set_text("Select a scan result to quarantine.")
            return
        finding = row.finding
        quarantine_file(finding.path, score=finding.score, tier=finding.tier, reasons=finding.reasons)
        self.detail.set_text(f"Quarantined {finding.path}")
        self.reload_quarantine()

    def reload_quarantine(self) -> None:
        self._clear(self.quarantine_list)
        for item in list_quarantine():
            row = self.Gtk.ListBoxRow()
            label = self.Gtk.Label(label=f"{item.tier}  {item.original_path}")
            label.set_xalign(0)
            row.set_child(label)
            row.item_id = item.item_id
            self.quarantine_list.append(row)

    def on_restore(self, _button) -> None:
        row = self.quarantine_list.get_selected_row()
        if row is None:
            return
        restore_item(row.item_id)
        self.reload_quarantine()

    def on_delete(self, _button) -> None:
        row = self.quarantine_list.get_selected_row()
        if row is None:
            return
        delete_item(row.item_id)
        self.reload_quarantine()

    def run(self) -> int:
        return self.app.run(None)


def main() -> int:
    return ShieldApp().run()


if __name__ == "__main__":
    raise SystemExit(main())
