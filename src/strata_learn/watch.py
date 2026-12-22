"""Record app focus, launches, service failures, and update results."""

from __future__ import annotations

import json
import shutil
import subprocess
import time

from strata_learn.events import paused, record
from strata_learn.paths import ensure_home, focus_path, home_dir, launch_offset_path, launch_path


def _focused_app() -> str | None:
    drop = focus_path()
    if drop.is_file():
        value = drop.read_text(encoding="utf-8").strip()
        return value or None
    return None


def _load_offset() -> dict[str, int]:
    path = launch_offset_path()
    if not path.is_file():
        return {"offset": 0, "inode": 0}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"offset": 0, "inode": 0}
    return {"offset": int(payload.get("offset") or 0), "inode": int(payload.get("inode") or 0)}


def _save_offset(offset: int, inode: int) -> None:
    ensure_home()
    path = launch_offset_path()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"offset": offset, "inode": inode}) + "\n", encoding="utf-8")
    tmp.replace(path)


def record_launches() -> None:
    path = launch_path()
    if not path.is_file():
        _save_offset(0, 0)
        return
    stat = path.stat()
    state = _load_offset()
    offset = state["offset"]
    if state["inode"] and state["inode"] != stat.st_ino:
        offset = 0
    if stat.st_size < offset:
        offset = 0
    with path.open("r", encoding="utf-8") as handle:
        handle.seek(offset)
        chunk = handle.read()
        new_offset = handle.tell()
    for line in chunk.splitlines():
        app = line.strip()
        if app:
            record("app_launch", {"app": app, "source": "shell"})
    # Keep the file from growing forever once every line has been consumed.
    if new_offset >= stat.st_size and stat.st_size > 0:
        path.write_text("", encoding="utf-8")
        _save_offset(0, path.stat().st_ino)
        return
    _save_offset(new_offset, stat.st_ino)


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
    record_launches()
    state["failures"] = record_failures(set(state.get("failures") or []))
    record_update()
    return state


def main() -> int:
    state: dict = {"focus": None, "failures": set()}
    while True:
        state = poll_once(state)
        time.sleep(5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
