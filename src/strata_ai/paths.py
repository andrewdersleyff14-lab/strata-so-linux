"""Persistent paths for the AI control layer.

State lives in the user's home directory so it survives bootc updates.
The immutable image never stores API keys or grants.
"""

from __future__ import annotations

import os
from pathlib import Path


def home_dir() -> Path:
    override = os.environ.get("STRATA_AI_HOME")
    if override:
        return Path(override)
    return Path.home() / ".local/share/strata-ai"


def ensure_home() -> Path:
    path = home_dir()
    path.mkdir(parents=True, exist_ok=True)
    return path


def grants_path() -> Path:
    return home_dir() / "grants.json"


def activity_path() -> Path:
    return home_dir() / "activity.jsonl"


def stop_path() -> Path:
    return home_dir() / "STOP"


def acting_path() -> Path:
    return home_dir() / "acting.json"


def pending_path() -> Path:
    return home_dir() / "pending.json"


def models_dir() -> Path:
    return home_dir() / "models"


def socket_path() -> Path:
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if runtime:
        return Path(runtime) / "strata-ai.sock"
    return home_dir() / "strata-ai.sock"
