"""Collect only allowed OS events. Never keystrokes, secrets, or document contents."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Any

from strata_learn.paths import ensure_home, events_path, pause_path

ALLOWED_KINDS = {
    "app_launch",
    "app_focus",
    "bar_command",
    "resource_sample",
    "service_failure",
    "update_result",
}

FORBIDDEN_KEYS = {
    "keystrokes",
    "password",
    "keys",
    "clipboard",
    "message",
    "email_body",
    "document",
    "browser_history",
    "url_history",
    "window_title",
    "title",
    "url",
    "typed_text",
}


def paused() -> bool:
    return pause_path().is_file()


def record(kind: str, payload: dict[str, Any] | None = None) -> dict[str, Any] | None:
    if paused():
        return None
    if kind not in ALLOWED_KINDS:
        raise ValueError(f"Event kind is not allowed: {kind}")
    clean = {}
    for key, value in (payload or {}).items():
        if key.lower() in FORBIDDEN_KEYS:
            continue
        if isinstance(value, str) and len(value) > 120:
            value = value[:120]
        clean[key] = value
    event = {
        "time": datetime.now(timezone.utc).isoformat(),
        "kind": kind,
        "payload": clean,
    }
    ensure_home()
    with events_path().open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, sort_keys=True) + "\n")
    return event


def load_events(limit: int = 5000) -> list[dict[str, Any]]:
    path = events_path()
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows[-limit:]
