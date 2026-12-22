"""Persistent paths for the learner. Weights survive OS updates."""

from __future__ import annotations

from pathlib import Path

from strata_ai.paths import learn_home


def home_dir() -> Path:
    return learn_home()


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


def focus_path() -> Path:
    return home_dir() / "focus-app"


def launch_path() -> Path:
    return home_dir() / "launches.jsonl"


def launch_offset_path() -> Path:
    return home_dir() / "launches.offset"
