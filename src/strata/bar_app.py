"""GTK command bar for Strata OS."""

from __future__ import annotations

import sys
from pathlib import Path

# Allow running from the installed tree or the source tree.
for candidate in (Path("/usr/lib/strata"), Path(__file__).resolve().parents[1]):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

from strata.bar_parser import parse_command, suggest
from strata.desktop import (
    home_dir,
    launch_desktop,
    load_desktop_apps,
    notify,
    run_detached,
    which_terminal,
)
from strata.launchers import (
    open_bottles,
    open_files,
    open_mail,
    open_office,
    open_pdf,
    open_pdf_arranger,
    open_permissions,
    open_snapshots,
    open_steam,
)


def _gtk():
    import gi

    gi.require_version("Gtk", "4.0")
    try:
        gi.require_version("Adw", "1")
        from gi.repository import Adw as AdwMod
    except (ValueError, ImportError):
        AdwMod = None
    from gi.repository import Gtk, Gio, GLib

    return Gtk, Gio, GLib, AdwMod


class CommandBar:
    def __init__(self) -> None:
        self.Gtk, self.Gio, self.GLib, self.Adw = _gtk()
        self.apps = load_desktop_apps()
        if self.Adw is not None:
            self.app = self.Adw.Application(application_id="os.strata.Bar")
        else:
            self.app = self.Gtk.Application(application_id="os.strata.Bar")
        self.app.connect("activate", self.on_activate)

    def on_activate(self, app) -> None:
        window = self.Gtk.ApplicationWindow(application=app)
        window.set_title("Strata")
        window.set_default_size(640, 420)
        window.set_decorated(True)

        box = self.Gtk.Box(orientation=self.Gtk.Orientation.VERTICAL, spacing=12)
        box.set_margin_top(18)
        box.set_margin_bottom(18)
        box.set_margin_start(18)
        box.set_margin_end(18)

        title = self.Gtk.Label(label="Strata")
        title.add_css_class("title-2")
        title.set_xalign(0)
        box.append(title)

        self.entry = self.Gtk.SearchEntry()
        self.entry.set_placeholder_text(
            "Try “open files”, “open word”, “open mail”, or “check for updates”"
        )
        self.entry.connect("search-changed", self.on_search)
        self.entry.connect("activate", self.on_activate_entry)
        box.append(self.entry)

        self.listbox = self.Gtk.ListBox()
        self.listbox.set_selection_mode(self.Gtk.SelectionMode.SINGLE)
        self.listbox.connect("row-activated", self.on_row_activated)
        scroller = self.Gtk.ScrolledWindow()
        scroller.set_vexpand(True)
        scroller.set_child(self.listbox)
        box.append(scroller)

        hint = self.Gtk.Label(
            label="Enter runs the selected command  ·  Esc closes  ·  Ctrl+K or Super+K opens this bar"
        )
        hint.add_css_class("dim-label")
        hint.set_xalign(0)
        box.append(hint)

        window.set_child(box)
        controller = self.Gtk.EventControllerKey()
        controller.connect("key-pressed", self.on_key, window)
        window.add_controller(controller)
        self.window = window
        self.refresh("")
        window.present()
        self.entry.grab_focus()

    def on_key(self, _controller, keyval, _keycode, _state, window) -> bool:
        if keyval == 65307:  # Escape
            window.close()
            return True
        return False

    def on_search(self, entry) -> None:
        self.refresh(entry.get_text())

    def refresh(self, text: str) -> None:
        child = self.listbox.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self.listbox.remove(child)
            child = nxt

        parsed = parse_command(text, self.apps)
        rows = []
        if text.strip():
            rows.append(parsed)
        for item in suggest(text, self.apps):
            if item.label != parsed.label:
                rows.append(item)

        for item in rows:
            row = self.Gtk.ListBoxRow()
            label = self.Gtk.Label(label=item.label or item.raw or item.action)
            label.set_xalign(0)
            label.set_margin_top(8)
            label.set_margin_bottom(8)
            label.set_margin_start(8)
            row.set_child(label)
            row.parsed = item  # type: ignore[attr-defined]
            self.listbox.append(row)

        first = self.listbox.get_row_at_index(0)
        if first is not None:
            self.listbox.select_row(first)

    def on_activate_entry(self, _entry) -> None:
        row = self.listbox.get_selected_row()
        if row is not None:
            self.run_parsed(row.parsed)
        else:
            self.run_parsed(parse_command(self.entry.get_text(), self.apps))

    def on_row_activated(self, _listbox, row) -> None:
        self.run_parsed(row.parsed)

    def run_parsed(self, parsed) -> None:
        try:
            self.dispatch(parsed)
            self.window.close()
        except Exception as exc:  # noqa: BLE001 - surface any launch failure
            notify("Strata", str(exc))

    def dispatch(self, parsed) -> None:
        try:
            from strata_learn.events import record

            record("bar_command", {"command": parsed.action})
            if parsed.action == "launch_app" and parsed.desktop_id:
                record("app_launch", {"app": parsed.desktop_id})
        except Exception:
            pass
        action = parsed.action
        if action == "open_files":
            open_files()
        elif action == "open_terminal":
            run_detached(which_terminal())
        elif action == "open_permissions":
            open_permissions()
        elif action == "open_snapshots":
            open_snapshots()
        elif action == "check_updates":
            open_snapshots()
            run_detached(["strata", "status"])
        elif action == "rollback":
            open_snapshots()
        elif action == "lock_screen":
            run_detached(["loginctl", "lock-session"])
        elif action == "open_bottles":
            open_bottles()
        elif action == "open_steam":
            open_steam()
        elif action == "open_shield":
            run_detached(["strata-shield"])
        elif action == "scan_downloads":
            run_detached(["strata-shield", "scan", str(home_dir() / "Downloads")])
            run_detached(["strata-shield"])
        elif action == "open_office":
            open_office()
        elif action == "open_mail":
            open_mail()
        elif action == "open_pdf":
            open_pdf()
        elif action == "merge_pdf":
            open_pdf_arranger()
        elif action == "open_ai":
            run_detached(["strata-ai-panel"])
        elif action == "open_learn":
            run_detached(["strata-learn-panel"])
        elif action == "stop_ai":
            run_detached(["strata-ai", "stop"])
            notify("Strata", "AI stop requested")
        elif action == "ask_assistant":
            self.ask_assistant(parsed.argument or parsed.raw)
        elif action == "create_folder":
            self.create_folder(parsed.argument or "")
        elif action == "new_note":
            self.new_note(parsed.argument or "")
        elif action == "launch_app":
            if parsed.desktop_id:
                launch_desktop(parsed.desktop_id)
            elif parsed.argument:
                match = parse_command(parsed.argument, self.apps)
                if match.desktop_id:
                    launch_desktop(match.desktop_id)
                else:
                    raise RuntimeError(f"No installed app matches “{parsed.argument}”")
        elif action in {"empty", "unknown"}:
            raise RuntimeError(parsed.label or "No matching command")
        else:
            raise RuntimeError(f"Unsupported action: {action}")

    def create_folder(self, name: str) -> None:
        if not name:
            raise RuntimeError("Folder name is required")
        target = home_dir() / name
        target.mkdir(parents=True, exist_ok=False)
        notify("Strata", f"Created folder {target}")
        open_files(str(target))

    def ask_assistant(self, text: str) -> None:
        import threading

        def run() -> None:
            from strata_ai.assistant import handle_request

            result = handle_request(text)
            if result.get("ok"):
                notify("Strata AI", f"Done: {result.get('planned_tool') or 'request'}")
            else:
                notify("Strata AI", result.get("error") or "The assistant could not do that")

        threading.Thread(target=run, daemon=True).start()
        notify("Strata AI", "Working on that request")

    def new_note(self, title: str) -> None:
        if not title:
            raise RuntimeError("Note title is required")
        notes = home_dir() / "Documents" / "Strata Notes"
        notes.mkdir(parents=True, exist_ok=True)
        path = notes / f"{title}.md"
        if not path.exists():
            path.write_text(f"# {title}\n\n", encoding="utf-8")
        editor = "gnome-text-editor"
        run_detached([editor, str(path)])
        notify("Strata", f"Opened note {title}")

    def run(self) -> int:
        return self.app.run(None)


def main() -> int:
    return CommandBar().run()


if __name__ == "__main__":
    raise SystemExit(main())
