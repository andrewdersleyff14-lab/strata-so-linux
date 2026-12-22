"""GTK panel for AI access, stop, and the activity log."""

from __future__ import annotations

import sys
from pathlib import Path

for candidate in (Path("/usr/lib/strata"), Path(__file__).resolve().parents[1]):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

from strata_ai.activity import current_acting, read_log, request_stop, stop_requested
from strata_ai.permissions import LEVELS, PermissionStore


def _gtk():
    import gi

    gi.require_version("Gtk", "4.0")
    from gi.repository import Gtk

    return Gtk


class AiPanel:
    def __init__(self) -> None:
        self.Gtk = _gtk()
        self.store = PermissionStore()
        self.app = self.Gtk.Application(application_id="os.strata.Ai")
        self.app.connect("activate", self.on_activate)

    def on_activate(self, app) -> None:
        window = self.Gtk.ApplicationWindow(application=app)
        window.set_title("Strata AI")
        window.set_default_size(640, 560)
        box = self.Gtk.Box(orientation=self.Gtk.Orientation.VERTICAL, spacing=10)
        for setter in (box.set_margin_top, box.set_margin_bottom, box.set_margin_start, box.set_margin_end):
            setter(16)

        title = self.Gtk.Label(label="Strata AI")
        title.add_css_class("title-2")
        title.set_xalign(0)
        box.append(title)

        note = self.Gtk.Label(
            label="Nothing can connect until you switch it on. Full control includes admin actions."
        )
        note.set_wrap(True)
        note.set_xalign(0)
        box.append(note)

        acting = current_acting()
        status = "An AI is acting now." if acting else "No AI is acting."
        if stop_requested():
            status = "Stopped. Resume before an AI can act again."
        self.status = self.Gtk.Label(label=status)
        self.status.set_xalign(0)
        box.append(self.status)

        stop = self.Gtk.Button(label="Stop AI now")
        stop.connect("clicked", self.on_stop)
        box.append(stop)

        assistant = self.Gtk.Button(
            label="Switch built-in assistant on" if not self.store.assistant_enabled() else "Switch built-in assistant off"
        )
        assistant.connect("clicked", self.on_assistant)
        box.append(assistant)

        grant_box = self.Gtk.Box(orientation=self.Gtk.Orientation.HORIZONTAL, spacing=8)
        self.client_entry = self.Gtk.Entry()
        self.client_entry.set_placeholder_text("AI client name, for example cursor or claude")
        grant_box.append(self.client_entry)
        self.level = self.Gtk.DropDown.new_from_strings(list(LEVELS[1:]))
        grant_box.append(self.level)
        grant = self.Gtk.Button(label="Grant")
        grant.connect("clicked", self.on_grant)
        grant_box.append(grant)
        box.append(grant_box)

        self.log = self.Gtk.TextView()
        self.log.set_editable(False)
        self.log.set_wrap_mode(self.Gtk.WrapMode.WORD_CHAR)
        scroller = self.Gtk.ScrolledWindow()
        scroller.set_vexpand(True)
        scroller.set_child(self.log)
        box.append(scroller)
        self.refresh_log()

        window.set_child(box)
        window.present()

    def on_stop(self, _button) -> None:
        request_stop()
        self.status.set_text("Stopped. Resume from the terminal with: strata ai resume")

    def on_assistant(self, button) -> None:
        enabled = not self.store.assistant_enabled()
        self.store.set_assistant_enabled(enabled)
        button.set_label("Switch built-in assistant off" if enabled else "Switch built-in assistant on")

    def on_grant(self, _button) -> None:
        client = self.client_entry.get_text().strip()
        if not client:
            return
        level = LEVELS[1:][self.level.get_selected()]
        token = self.store.set_level(client, level)
        if token:
            self.status.set_text(
                f"Granted {client}. Token shown once: {token}. "
                f"Start the client with: strata-ai mcp --client {client} --token {token}"
            )
        self.refresh_log()

    def refresh_log(self) -> None:
        lines = []
        for entry in read_log(80):
            lines.append(f"{entry.get('time')}  {entry.get('client')}  {entry.get('action')}  {entry.get('result')}")
        self.log.get_buffer().set_text("\n".join(lines) or "No AI activity yet.")

    def run(self) -> int:
        return self.app.run(None)


def main() -> int:
    return AiPanel().run()


if __name__ == "__main__":
    raise SystemExit(main())
