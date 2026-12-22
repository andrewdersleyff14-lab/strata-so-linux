"""Inject a temporary layout for unit tests. Production code does not read env overrides."""

from __future__ import annotations

from pathlib import Path

from strata_ai.keyring import use_memory
from strata_ai.paths import configure, reset
from strata_learn.paths import ensure_home


def use_temp_layout(root: Path) -> dict[str, Path]:
    user_home = root / "home"
    ai_state = root / "ai"
    grants_root = root / "grants"
    learn = root / "learn"
    user_home.mkdir(parents=True, exist_ok=True)
    configure(user_home=user_home, ai_state=ai_state, grants_root=grants_root, learn_home=learn)
    use_memory(True)
    ensure_home()
    return {
        "user_home": user_home,
        "ai_state": ai_state,
        "grants_root": grants_root,
        "learn": learn,
    }


def clear_temp_layout() -> None:
    use_memory(False)
    reset()
