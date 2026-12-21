"""GTK Snapshots app for bootc / rpm-ostree deployments."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

for candidate in (Path("/usr/lib/strata"), Path(__file__).resolve().parents[1]):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

from strata.desktop import notify
from strata.snapshots_parser import SystemStatus, parse_status


def _gtk():
    import gi

    gi.require_version("Gtk", "4.0")
    try:
        gi.require_version("Adw", "1")
        from gi.repository import Adw as AdwMod
    except (ValueError, ImportError):
        AdwMod = None
    from gi.repository import Gtk, GLib

    return Gtk, GLib, AdwMod


def read_status() -> SystemStatus:
    bootc = subprocess.run(
        ["bootc", "status", "--format=json"],
        check=False,
        capture_output=True,
        text=True,
    )
    if bootc.returncode == 0 and bootc.stdout.strip():
        return parse_status(bootc.stdout, source="bootc")

    rpm_ostree = subprocess.run(
        ["rpm-ostree", "status", "--json"],
        check=False,
        capture_output=True,
        text=True,
    )
    if rpm_ostree.returncode == 0 and rpm_ostree.stdout.strip():
        return parse_status(rpm_ostree.stdout, source="rpm-ostree")

    detail = (bootc.stderr or rpm_ostree.stderr or "bootc and rpm-ostree are unavailable").strip()
    raise RuntimeError(detail)


def run_privileged(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["pkexec", *args],
        check=False,
        capture_output=True,
        text=True,
    )


class SnapshotsApp:
    def __init__(self) -> None:
        self.Gtk, self.GLib, self.Adw = _gtk()
        if self.Adw is not None:
            self.app = self.Adw.Application(application_id="os.strata.Snapshots")
        else:
            self.app = self.Gtk.Application(application_id="os.strata.Snapshots")
        self.app.connect("activate", self.on_activate)
        self.status: SystemStatus | None = None

    def on_activate(self, app) -> None:
        window = self.Gtk.ApplicationWindow(application=app)
        window.set_title("Snapshots")
        window.set_default_size(760, 560)
        self.window = window

        root = self.Gtk.Box(orientation=self.Gtk.Orientation.VERTICAL, spacing=12)
        root.set_margin_top(18)
        root.set_margin_bottom(18)
        root.set_margin_start(18)
        root.set_margin_end(18)

        header = self.Gtk.Label(label="System snapshots")
        header.add_css_class("title-1")
        header.set_xalign(0)
        root.append(header)

        self.summary = self.Gtk.Label(label="Loading deployments…")
        self.summary.set_xalign(0)
        self.summary.set_wrap(True)
        root.append(self.summary)

        self.listbox = self.Gtk.ListBox()
        self.listbox.set_selection_mode(self.Gtk.SelectionMode.SINGLE)
        scroller = self.Gtk.ScrolledWindow()
        scroller.set_vexpand(True)
        scroller.set_child(self.listbox)
        root.append(scroller)

        buttons = self.Gtk.Box(orientation=self.Gtk.Orientation.HORIZONTAL, spacing=8)
        for label, handler in (
            ("Refresh", self.on_refresh),
            ("Check for updates", self.on_check),
            ("Apply update", self.on_update),
            ("Pin selected", self.on_pin),
            ("Roll back", self.on_rollback),
        ):
            button = self.Gtk.Button(label=label)
            button.connect("clicked", handler)
            buttons.append(button)
        root.append(buttons)

        self.message = self.Gtk.Label(label="")
        self.message.set_xalign(0)
        self.message.set_wrap(True)
        root.append(self.message)

        window.set_child(root)
        window.present()
        self.reload()

    def set_message(self, text: str) -> None:
        self.message.set_text(text)

    def reload(self) -> None:
        child = self.listbox.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self.listbox.remove(child)
            child = nxt
        try:
            self.status = read_status()
        except Exception as exc:  # noqa: BLE001
            self.summary.set_text("Could not read system status.")
            self.set_message(str(exc))
            return

        booted = self.status.booted()
        staged = self.status.staged()
        bits = [f"Source: {self.status.source}"]
        if booted:
            bits.append(f"Running: {booted.title()}")
        if staged:
            bits.append(f"Staged for next reboot: {staged.title()}")
        if self.status.rollback_queued:
            bits.append("Rollback is queued")
        self.summary.set_text("  ·  ".join(bits))

        for item in self.status.deployments:
            row = self.Gtk.ListBoxRow()
            box = self.Gtk.Box(orientation=self.Gtk.Orientation.VERTICAL, spacing=2)
            box.set_margin_top(8)
            box.set_margin_bottom(8)
            box.set_margin_start(8)
            flags = [item.role]
            if item.pinned:
                flags.append("pinned")
            title = self.Gtk.Label(label=f"{item.title()}  ({', '.join(flags)})")
            title.set_xalign(0)
            detail = self.Gtk.Label(
                label=" · ".join(part for part in (item.image, item.timestamp, item.checksum[:16]) if part)
            )
            detail.set_xalign(0)
            detail.add_css_class("dim-label")
            box.append(title)
            box.append(detail)
            row.set_child(box)
            row.deployment = item  # type: ignore[attr-defined]
            self.listbox.append(row)

        first = self.listbox.get_row_at_index(0)
        if first is not None:
            self.listbox.select_row(first)
        self.set_message("Previous deployments stay in the GRUB menu for one-click rollback.")

    def on_refresh(self, _button) -> None:
        self.reload()

    def on_check(self, _button) -> None:
        result = subprocess.run(
            ["bootc", "upgrade", "--check"],
            check=False,
            capture_output=True,
            text=True,
        )
        text = (result.stdout or result.stderr or "No update information returned.").strip()
        self.set_message(text)
        notify("Strata Snapshots", text.splitlines()[0] if text else "Update check finished")

    def on_update(self, _button) -> None:
        result = run_privileged(["bootc", "upgrade"])
        text = (result.stdout or result.stderr or "").strip()
        if result.returncode == 0:
            self.set_message(text or "Update staged. Reboot to apply it. The current snapshot stays in GRUB.")
            self.reload()
        else:
            self.set_message(text or "Update failed.")

    def on_pin(self, _button) -> None:
        row = self.listbox.get_selected_row()
        if row is None:
            self.set_message("Select a snapshot to pin.")
            return
        deployment = row.deployment
        index = deployment.index
        if index is None:
            # bootc status does not always include rpm-ostree indices; refresh from rpm-ostree.
            try:
                ostree_status = read_status()
            except Exception:
                ostree_status = None
            if ostree_status and ostree_status.source == "bootc":
                probe = subprocess.run(
                    ["rpm-ostree", "status", "--json"],
                    check=False,
                    capture_output=True,
                    text=True,
                )
                if probe.returncode == 0:
                    from strata.snapshots_parser import parse_rpm_ostree_status

                    parsed = parse_rpm_ostree_status(probe.stdout)
                    for item in parsed.deployments:
                        if item.checksum and item.checksum == deployment.checksum:
                            index = item.index
                            break
                        if item.booted and deployment.booted:
                            index = item.index
                            break
        if index is None:
            index = 0 if deployment.booted else 1
        result = run_privileged(["ostree", "admin", "pin", str(index)])
        text = (result.stdout or result.stderr or "").strip()
        if result.returncode == 0:
            self.set_message(text or f"Pinned snapshot {index}.")
            self.reload()
        else:
            self.set_message(text or "Pin failed.")

    def on_rollback(self, _button) -> None:
        result = run_privileged(["bootc", "rollback"])
        text = (result.stdout or result.stderr or "").strip()
        if result.returncode == 0:
            self.set_message(text or "Rollback queued. Reboot to start the previous snapshot.")
            self.reload()
        else:
            self.set_message(text or "Rollback failed.")

    def run(self) -> int:
        return self.app.run(None)


def main() -> int:
    return SnapshotsApp().run()


if __name__ == "__main__":
    raise SystemExit(main())
