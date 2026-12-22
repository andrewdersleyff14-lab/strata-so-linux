"""Simple screen showing what the on-device learner has learned."""

from __future__ import annotations

import json
import sys
from pathlib import Path

for candidate in (Path("/usr/lib/strata"), Path(__file__).resolve().parents[1]):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

from strata_learn.store import LearnStore


def _gtk():
    import gi

    gi.require_version("Gtk", "4.0")
    from gi.repository import Gtk

    return Gtk


class LearnPanel:
    def __init__(self) -> None:
        self.Gtk = _gtk()
        self.store = LearnStore()
        self.app = self.Gtk.Application(application_id="os.strata.Learn")
        self.app.connect("activate", self.on_activate)

    def on_activate(self, app) -> None:
        window = self.Gtk.ApplicationWindow(application=app)
        window.set_title("Strata Learning")
        window.set_default_size(640, 520)
        box = self.Gtk.Box(orientation=self.Gtk.Orientation.VERTICAL, spacing=10)
        for setter in (box.set_margin_top, box.set_margin_bottom, box.set_margin_start, box.set_margin_end):
            setter(16)

        title = self.Gtk.Label(label="Strata Learning")
        title.add_css_class("title-2")
        title.set_xalign(0)
        box.append(title)

        note = self.Gtk.Label(
            label="This is a small model of habits and system behaviour. It is not a chatbot, and it stays on this machine."
        )
        note.set_wrap(True)
        note.set_xalign(0)
        box.append(note)

        self.body = self.Gtk.Label()
        self.body.set_xalign(0)
        self.body.set_wrap(True)
        box.append(self.body)

        buttons = self.Gtk.Box(orientation=self.Gtk.Orientation.HORIZONTAL, spacing=8)
        for label, handler in (
            ("Train now", self.on_train),
            ("Pause", self.on_pause),
            ("Resume", self.on_resume),
            ("Erase learned data", self.on_erase),
        ):
            button = self.Gtk.Button(label=label)
            button.connect("clicked", handler)
            buttons.append(button)
        box.append(buttons)
        self.refresh()
        window.set_child(box)
        window.present()

    def refresh(self) -> None:
        data = self.store.inspect()
        metrics = data.get("metrics") or {}
        text = (
            f"Events stored: {data.get('events', 0)}\n"
            f"Training samples: {metrics.get('samples', 0)}\n"
            f"Measured accuracy: {float(metrics.get('accuracy') or 0):.2f}\n"
            f"Simple baseline: {float(metrics.get('baseline') or 0):.2f}\n"
            f"Next prediction: {json.dumps(data.get('prediction'))}\n"
            f"Paused: {data.get('paused')}\n"
            f"{data.get('note')}"
        )
        self.body.set_text(text)

    def on_train(self, _button) -> None:
        self.store.train()
        self.refresh()

    def on_pause(self, _button) -> None:
        self.store.pause()
        self.refresh()

    def on_resume(self, _button) -> None:
        self.store.resume()
        self.refresh()

    def on_erase(self, _button) -> None:
        self.store.erase()
        self.refresh()

    def run(self) -> int:
        return self.app.run(None)


def main() -> int:
    return LearnPanel().run()


if __name__ == "__main__":
    raise SystemExit(main())
