"""Persistent paths for the AI control layer."""

from __future__ import annotations

import os
from pathlib import Path


def user_state_dir() -> Path:
    override = os.environ.get("STRATA_AI_HOME")
    if override:
        return Path(override)
    return Path.home() / ".local/share/strata-ai"


def grants_dir() -> Path:
    override = os.environ.get("STRATA_AI_GRANTS")
    if override:
        return Path(override)
    if os.environ.get("STRATA_AI_HOME"):
        return Path(os.environ["STRATA_AI_HOME"])
    system = Path("/var/lib/strata-ai")
    if system.exists() or os.access("/var/lib", os.W_OK):
        return system
    return user_state_dir()


def home_dir() -> Path:
    return user_state_dir()


def ensure_home() -> Path:
    path = user_state_dir()
    path.mkdir(parents=True, exist_ok=True)
    return path


def ensure_grants_dir() -> Path:
    path = grants_dir()
    path.mkdir(parents=True, exist_ok=True)
    return path


def grants_path() -> Path:
    return grants_dir() / "grants.json"


def tokens_path() -> Path:
    return grants_dir() / "tokens.json"


def activity_path() -> Path:
    return user_state_dir() / "activity.jsonl"


def stop_path() -> Path:
    override = os.environ.get("STRATA_AI_STOP")
    if override:
        return Path(override)
    system = Path("/var/lib/strata-ai/STOP")
    if grants_dir() == Path("/var/lib/strata-ai"):
        return system
    return user_state_dir() / "STOP"


def acting_path() -> Path:
    return user_state_dir() / "acting.json"


def pending_path() -> Path:
    return user_state_dir() / "pending.json"


def models_dir() -> Path:
    return user_state_dir() / "models"


def socket_path() -> Path:
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if runtime:
        return Path(runtime) / "strata-ai.sock"
    return user_state_dir() / "strata-ai.sock"


def protected_roots() -> list[Path]:
    roots = [
        user_state_dir().resolve(),
        grants_dir().resolve(),
        Path.home() / ".local/share/strata-learn",
        Path("/var/lib/strata-ai"),
    ]
    learn = os.environ.get("STRATA_LEARN_HOME")
    if learn:
        roots.append(Path(learn).resolve())
    return roots
