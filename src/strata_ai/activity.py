"""Activity log, acting indicator, and the instant stop control."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Any

from strata_ai.paths import acting_path, activity_path, ensure_home, grants_dir, stop_path

SECRET_MARKERS = ("api_key", "apikey", "password", "secret", "token", "authorization")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        cleaned = {}
        for key, item in value.items():
            if any(marker in str(key).lower() for marker in SECRET_MARKERS):
                cleaned[key] = "[redacted]"
            else:
                cleaned[key] = _redact(item)
        return cleaned
    if isinstance(value, list):
        return [_redact(item) for item in value]
    if isinstance(value, str) and any(marker in value.lower() for marker in ("sk-", "api_key=")):
        return "[redacted]"
    return value


class StopRequested(RuntimeError):
    """Raised when the owner hits Stop."""


def stop_requested() -> bool:
    return stop_path().is_file()


def request_stop() -> None:
    ensure_home()
    path = stop_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_now() + "\n", encoding="utf-8")
    clear_acting()
    log_event("owner", "stop", {"reason": "owner pressed stop"})


def clear_stop() -> None:
    path = stop_path()
    if path.exists():
        try:
            path.unlink()
        except PermissionError as exc:
            raise RuntimeError("Only the owner can clear Stop.") from exc
    _ = grants_dir


def check_stop() -> None:
    if stop_requested():
        raise StopRequested("Stopped by the owner.")


def set_acting(client_id: str, tool: str, detail: str = "") -> None:
    ensure_home()
    acting_path().write_text(
        json.dumps({"client": client_id, "tool": tool, "detail": detail, "since": _now()}) + "\n",
        encoding="utf-8",
    )


def clear_acting() -> None:
    path = acting_path()
    if path.exists():
        path.unlink()


def current_acting() -> dict[str, Any] | None:
    path = acting_path()
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def log_event(client_id: str, action: str, detail: dict[str, Any] | None = None, result: str = "ok") -> None:
    ensure_home()
    record = {
        "time": _now(),
        "client": client_id,
        "action": action,
        "result": result,
        "detail": _redact(detail or {}),
    }
    with activity_path().open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")


def read_log(limit: int = 200) -> list[dict[str, Any]]:
    path = activity_path()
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
