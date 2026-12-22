"""Persistent paths for the learner. Weights survive OS updates."""

from __future__ import annotations

import os
from pathlib import Path


def home_dir() -> Path:
    override = os.environ.get("STRATA_LEARN_HOME")
    if override:
        return Path(override)
    return Path.home() / ".local/share/strata-learn"


def ensure_home() -> Path:
    path = home_dir()
    path.mkdir(parents=True, exist_ok=True)
    return path


def events_path() -> Path:
    return home_dir() / "events.jsonl"


def weights_path() -> Path:
    return home_dir() / "weights.json"


def metrics_path() -> Path:
    return home_dir() / "metrics.json"


def pause_path() -> Path:
    return home_dir() / "PAUSED"
