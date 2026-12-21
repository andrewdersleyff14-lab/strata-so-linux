"""Quarantine, restore, and delete files flagged by Strata Shield."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import uuid


def shield_home() -> Path:
    override = os.environ.get("STRATA_SHIELD_HOME")
    if override:
        return Path(override)
    return Path.home() / ".local/share/strata-shield"


def quarantine_dir() -> Path:
    path = shield_home() / "quarantine"
    path.mkdir(parents=True, exist_ok=True)
    return path


@dataclass
class QuarantineItem:
    item_id: str
    original_path: str
    stored_path: str
    sha256: str
    quarantined_at: str
    score: int
    tier: str
    reasons: list[str]
    original_mode: int

    def to_dict(self) -> dict:
        return {
            "item_id": self.item_id,
            "original_path": self.original_path,
            "stored_path": self.stored_path,
            "sha256": self.sha256,
            "quarantined_at": self.quarantined_at,
            "score": self.score,
            "tier": self.tier,
            "reasons": self.reasons,
            "original_mode": self.original_mode,
        }


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def quarantine_file(
    path: str | Path,
    *,
    score: int = 0,
    tier: str = "Suspicious",
    reasons: list[str] | None = None,
) -> QuarantineItem:
    source = Path(path).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Cannot quarantine missing file: {source}")

    item_id = uuid.uuid4().hex
    folder = quarantine_dir() / item_id
    folder.mkdir(parents=True, exist_ok=False)
    stored = folder / "payload"
    original_mode = source.stat().st_mode & 0o777
    digest = _sha256(source)
    shutil.move(str(source), str(stored))
    os.chmod(stored, 0o000)

    item = QuarantineItem(
        item_id=item_id,
        original_path=str(source),
        stored_path=str(stored),
        sha256=digest,
        quarantined_at=datetime.now(timezone.utc).isoformat(),
        score=score,
        tier=tier,
        reasons=list(reasons or []),
        original_mode=original_mode,
    )
    (folder / "metadata.json").write_text(json.dumps(item.to_dict(), indent=2) + "\n", encoding="utf-8")
    return item


def list_quarantine() -> list[QuarantineItem]:
    items: list[QuarantineItem] = []
    root = quarantine_dir()
    for folder in sorted(root.iterdir()):
        meta = folder / "metadata.json"
        if not meta.is_file():
            continue
        payload = json.loads(meta.read_text(encoding="utf-8"))
        items.append(QuarantineItem(**payload))
    return items


def _load_item(item_id: str) -> tuple[Path, QuarantineItem]:
    folder = quarantine_dir() / item_id
    meta = folder / "metadata.json"
    if not meta.is_file():
        raise FileNotFoundError(f"Unknown quarantine item: {item_id}")
    payload = json.loads(meta.read_text(encoding="utf-8"))
    return folder, QuarantineItem(**payload)


def restore_item(item_id: str, destination: str | Path | None = None) -> Path:
    folder, item = _load_item(item_id)
    stored = Path(item.stored_path)
    target = Path(destination) if destination else Path(item.original_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        raise FileExistsError(f"Restore target already exists: {target}")
    os.chmod(stored, 0o600)
    shutil.move(str(stored), str(target))
    os.chmod(target, item.original_mode or 0o600)
    shutil.rmtree(folder)
    return target


def delete_item(item_id: str) -> None:
    folder, item = _load_item(item_id)
    stored = Path(item.stored_path)
    if stored.exists():
        os.chmod(stored, 0o600)
        stored.unlink()
    shutil.rmtree(folder)
