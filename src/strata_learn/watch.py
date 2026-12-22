"""Record app focus, launches, service failures, and update results."""

from __future__ import annotations

import shutil
import subprocess
import time

from strata_learn.events import paused, record
from strata_learn.paths import ensure_home, focus_path, home_dir, launch_path


def _focused_app() -> str | None:
    drop = focus_path()
    if drop.is_file():
        value = drop.read_text(encoding="utf-8").strip()
        return value or None
    return None


def record_launches(seen: int) -> int:
    path = launch_path()
    if not path.is_file():
        return seen
    lines = path.read_text(encoding="utf-8").splitlines()
    for line in lines[seen:]:
        app = line.strip()
        if app:
            record("app_launch", {"app": app, "source": "shell"})
    return len(lines)


def record_failures(previous: set[str]) -> set[str]:
    result = subprocess.run(
        ["systemctl", "--failed", "--no-legend", "--plain"],
        check=False,
        capture_output=True,
        text=True,
    )
    current: set[str] = set()
    for line in (result.stdout or "").splitlines():
        unit = line.split()[0] if line.split() else ""
        if unit:
            current.add(unit)
            if unit not in previous:
                record("service_failure", {"unit": unit})
    return current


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


def poll_once(state: dict) -> dict:
    if paused():
        return state
    app = _focused_app()
    if app and app != state.get("focus"):
        record("app_focus", {"app": app})
        state["focus"] = app
    state["launches"] = record_launches(int(state.get("launches") or 0))
    state["failures"] = record_failures(set(state.get("failures") or []))
    record_update()
    return state


def main() -> int:
    state: dict = {"focus": None, "launches": 0, "failures": set()}
    while True:
        state = poll_once(state)
        time.sleep(5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
