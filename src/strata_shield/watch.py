"""Watch Downloads and Bottles folders for new or changed files."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import time

from strata_shield.nn_model import TIER_CLEAN
from strata_shield.quarantine import quarantine_file
from strata_shield.scanner import scan_file


POLL_SECONDS = 4


def watch_roots() -> list[Path]:
    home = Path.home()
    roots = [
        home / "Downloads",
        home / ".var/app/com.usebottles.bottles/data/bottles",
    ]
    extra = os.environ.get("STRATA_SHIELD_WATCH")
    if extra:
        roots.extend(Path(item) for item in extra.split(":") if item)
    return roots


def _notify(title: str, body: str, path: Path) -> str:
    sender = shutil.which("notify-send")
    if not sender:
        return ""
    result = subprocess.run(
        [
            sender,
            "--app-name=Strata Shield",
            "--action=quarantine=Quarantine",
            "--action=ignore=Ignore",
            title,
            f"{body}\n{path}",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    return (result.stdout or "").strip()


def watch_forever() -> None:
    seen: dict[str, float] = {}
    primed = False
    while True:
        current: dict[str, float] = {}
        for root in watch_roots():
            if not root.exists():
                continue
            for path in root.rglob("*"):
                if not path.is_file():
                    continue
                try:
                    mtime = path.stat().st_mtime
                except OSError:
                    continue
                key = str(path)
                current[key] = mtime
                if not primed:
                    continue
                previous = seen.get(key)
                if previous is not None and mtime <= previous:
                    continue
                try:
                    finding = scan_file(path)
                except Exception:
                    continue
                if finding.tier == TIER_CLEAN:
                    continue
                action = _notify(
                    f"Strata Shield: {finding.tier}",
                    f"Risk score {finding.score}/100. {finding.reasons[0] if finding.reasons else ''}",
                    path,
                )
                if action == "quarantine" and path.exists():
                    quarantine_file(
                        path,
                        score=finding.score,
                        tier=finding.tier,
                        reasons=finding.reasons,
                    )
        seen = current
        primed = True
        time.sleep(POLL_SECONDS)


def main() -> int:
    watch_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
