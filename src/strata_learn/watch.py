"""Record app focus, service failures, and update results. App ids and times only."""

from __future__ import annotations

import json
import shutil
import subprocess
import time

from strata_learn.events import paused, record
from strata_learn.paths import ensure_home, home_dir


def _focused_app() -> str | None:
    bus = shutil.which("gdbus")
    if not bus:
        return None
    result = subprocess.run(
        [
            bus,
            "call",
            "--session",
            "--dest",
            "org.gnome.Shell",
            "--object-path",
            "/org/gnome/Shell",
            "--method",
            "org.freedesktop.DBus.Properties.Get",
            "org.gnome.Shell",
            "FocusApp",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    # Fallback: read the extension drop file if present.
    drop = home_dir() / "focus-app"
    if drop.is_file():
        value = drop.read_text(encoding="utf-8").strip()
        return value or None
    text = (result.stdout or "").strip()
    if result.returncode == 0 and text:
        return text.strip("()'<>, ")
    return None


def record_failures() -> None:
    result = subprocess.run(
        ["systemctl", "--failed", "--no-legend", "--plain"],
        check=False,
        capture_output=True,
        text=True,
    )
    for line in (result.stdout or "").splitlines():
        unit = line.split()[0] if line.split() else ""
        if unit:
            record("service_failure", {"unit": unit})


def record_update() -> None:
    marker = home_dir() / "last-image"
    current = ""
    if shutil.which("bootc"):
        result = subprocess.run(
            ["bootc", "status", "--format", "json"],
            check=False,
            capture_output=True,
            text=True,
        )
        current = (result.stdout or "")[:200]
        ok = result.returncode == 0
    else:
        ok = False
    previous = marker.read_text(encoding="utf-8") if marker.is_file() else ""
    if current and current != previous:
        record("update_result", {"ok": ok, "changed": bool(previous)})
        ensure_home()
        marker.write_text(current, encoding="utf-8")


def poll_once(last_app: str | None = None) -> str | None:
    if paused():
        return last_app
    app = _focused_app()
    if app and app != last_app:
        record("app_focus", {"app": app})
        record("app_launch", {"app": app, "source": "focus"})
    record_failures()
    record_update()
    return app or last_app


def main() -> int:
    last = None
    while True:
        last = poll_once(last)
        time.sleep(5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
