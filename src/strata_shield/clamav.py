"""ClamAV helpers for Strata Shield."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import shutil
import subprocess


SIGNATURE_DIRS = (
    Path("/var/lib/clamav"),
    Path("/usr/share/clamav"),
)


@dataclass
class ClamResult:
    available: bool
    definitions_present: bool
    infected: bool
    signature: str
    detail: str


def definitions_present() -> bool:
    for directory in SIGNATURE_DIRS:
        if not directory.is_dir():
            continue
        for pattern in ("*.cvd", "*.cld", "*.cud"):
            if any(directory.glob(pattern)):
                return True
    return False


def last_signature_update() -> str:
    newest = 0.0
    newest_path = ""
    for directory in SIGNATURE_DIRS:
        if not directory.is_dir():
            continue
        for path in directory.iterdir():
            if path.suffix.lower() in {".cvd", ".cld", ".cud"}:
                mtime = path.stat().st_mtime
                if mtime > newest:
                    newest = mtime
                    newest_path = path.name
    if not newest:
        return "No signature database found yet"
    from datetime import datetime, timezone

    stamp = datetime.fromtimestamp(newest, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return f"{stamp} ({newest_path})"


def clamscan_available() -> bool:
    return shutil.which("clamscan") is not None


def scan_with_clamav(path: str | Path) -> ClamResult:
    target = Path(path)
    if not clamscan_available():
        return ClamResult(False, definitions_present(), False, "", "clamscan is not installed")
    if not definitions_present():
        return ClamResult(True, False, False, "", "ClamAV is installed, but signature definitions are not present yet")

    result = subprocess.run(
        ["clamscan", "--infected", "--no-summary", str(target)],
        check=False,
        capture_output=True,
        text=True,
    )
    output = (result.stdout or "") + (result.stderr or "")
    infected = result.returncode == 1
    signature = ""
    if infected:
        for line in output.splitlines():
            if line.endswith(" FOUND"):
                signature = line.rsplit(":", 1)[-1].replace(" FOUND", "").strip()
                break
    detail = output.strip() or ("ClamAV found no signature match" if result.returncode == 0 else "ClamAV scan failed")
    return ClamResult(True, True, infected, signature, detail)
