"""Desktop approval dialog. Exit 0 means Allow once; anything else is Deny."""

from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--client", required=True)
    parser.add_argument("--tool", required=True)
    parser.add_argument("--args", default="{}")
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args(argv)

    try:
        import gi

        gi.require_version("Gtk", "4.0")
        from gi.repository import GLib, Gtk
    except Exception:
        return 1

    decision = {"allow": False}

    app = Gtk.Application(application_id="os.strata.AiApprove")

    def on_activate(application: Gtk.Application) -> None:
        window = Gtk.ApplicationWindow(application=application)
        window.set_title("Allow this AI action?")
        window.set_default_size(520, 280)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        for setter in (box.set_margin_top, box.set_margin_bottom, box.set_margin_start, box.set_margin_end):
            setter(16)
        text = (
            f"AI: {args.client}\n"
            f"Action: {args.tool}\n"
            f"Arguments: {args.args}\n\n"
            "Allow once lets this one action run. Deny, closing the window, "
            "or waiting until the timer ends refuses it."
        )
        label = Gtk.Label(label=text)
        label.set_wrap(True)
        label.set_xalign(0)
        box.append(label)
        buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        allow = Gtk.Button(label="Allow once")
        deny = Gtk.Button(label="Deny")

        def finish(value: bool) -> None:
            decision["allow"] = value
            window.close()
            application.quit()

        allow.connect("clicked", lambda *_: finish(True))
        deny.connect("clicked", lambda *_: finish(False))
        buttons.append(allow)
        buttons.append(deny)
        box.append(buttons)
        window.set_child(box)
        window.connect("close-request", lambda *_: finish(False) or False)
        window.present()
        GLib.timeout_add_seconds(max(args.timeout, 1), lambda: finish(False) or False)

        def watch_stop() -> bool:
            from strata_ai.activity import stop_requested

            if stop_requested():
                finish(False)
                return False
            return True

        GLib.timeout_add(200, watch_stop)

    app.connect("activate", on_activate)
    app.run(None)
    return 0 if decision["allow"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
