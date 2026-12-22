"""Persistent paths for the AI control layer.

Production paths are fixed. Tests may inject a layout through configure().
Environment variables cannot redirect grants, tokens, or Stop.
"""

from __future__ import annotations

import os
from pathlib import Path

ADMIN_HELPER = Path("/usr/libexec/strata-ai-admin")
APPROVE_HELPER = Path("/usr/bin/strata-ai-approve")
PKEXEC = Path("/usr/bin/pkexec")
SYSTEM_GRANTS_ROOT = Path("/var/lib/strata-ai")

_TEST: dict[str, Path] | None = None


def configure(
    *,
    user_home: Path | None = None,
    ai_state: Path | None = None,
    grants_root: Path | None = None,
    learn_home: Path | None = None,
) -> None:
    """Install a test layout. Production code never calls this."""
    global _TEST
    _TEST = {
        "user_home": Path(user_home) if user_home else Path.home(),
        "ai_state": Path(ai_state) if ai_state else Path.home() / ".local/share/strata-ai",
        "grants_root": Path(grants_root) if grants_root else SYSTEM_GRANTS_ROOT,
        "learn_home": Path(learn_home) if learn_home else Path.home() / ".local/share/strata-learn",
    }


def reset() -> None:
    global _TEST
    _TEST = None


def testing() -> bool:
    return _TEST is not None


def user_home() -> Path:
    if _TEST:
        return _TEST["user_home"]
    return Path.home()


def user_state_dir() -> Path:
    if _TEST:
        return _TEST["ai_state"]
    return Path.home() / ".local/share/strata-ai"


def owner_uid() -> int:
    return os.getuid()


def grants_dir() -> Path:
    root = _TEST["grants_root"] if _TEST else SYSTEM_GRANTS_ROOT
    return root / str(owner_uid())


def home_dir() -> Path:
    return user_state_dir()


def ensure_home() -> Path:
    path = user_state_dir()
    path.mkdir(parents=True, exist_ok=True)
    return path


def grants_path() -> Path:
    return grants_dir() / "grants.json"


def token_hashes_path() -> Path:
    return grants_dir() / "token-hashes.json"


def tokens_path() -> Path:
    return token_hashes_path()


def activity_path() -> Path:
    return user_state_dir() / "activity.jsonl"


def stop_path() -> Path:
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


def ydotool_socket() -> Path:
    from strata_ai.session import session_environment

    runtime = session_environment().get("XDG_RUNTIME_DIR")
    if runtime:
        return Path(runtime) / "strata-ydotool.sock"
    return user_state_dir() / "strata-ydotool.sock"


def learn_home() -> Path:
    if _TEST:
        return _TEST["learn_home"]
    return Path.home() / ".local/share/strata-learn"


def protected_roots() -> list[Path]:
    roots = [
        user_state_dir(),
        SYSTEM_GRANTS_ROOT,
        grants_dir(),
        learn_home(),
        Path.home() / ".local/share/strata-learn",
        Path.home() / ".local/share/strata-ai",
    ]
    resolved: list[Path] = []
    for root in roots:
        try:
            resolved.append(root.resolve())
        except OSError:
            resolved.append(root)
    return resolved
