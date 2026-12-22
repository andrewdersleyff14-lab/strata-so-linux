"""Always-visible indicator while an AI is acting."""

from __future__ import annotations

import sys
from pathlib import Path

for candidate in (Path("/usr/lib/strata"), Path(__file__).resolve().parents[1]):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

from strata_ai.activity import current_acting, request_stop


def main() -> int:
    import gi

    gi.require_version("Gtk", "4.0")
    from gi.repository import GLib, Gtk

    app = Gtk.Application(application_id="os.strata.AiIndicator")

    def on_activate(application: Gtk.Application) -> None:
        window = Gtk.ApplicationWindow(application=application)
        window.set_title("AI acting")
        window.set_default_size(280, 80)
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        label = Gtk.Label(label="")
        stop = Gtk.Button(label="Stop")
        stop.connect("clicked", lambda *_: request_stop())
        box.append(label)
        box.append(stop)
        window.set_child(box)

        def refresh() -> bool:
            acting = current_acting()
            if acting:
                label.set_text(f"AI acting: {acting.get('client')} / {acting.get('tool')}")
                window.present()
            else:
                window.set_visible(False)
            return True

        GLib.timeout_add(400, refresh)
        refresh()

    app.connect("activate", on_activate)
    return app.run(None)


if __name__ == "__main__":
    raise SystemExit(main())
