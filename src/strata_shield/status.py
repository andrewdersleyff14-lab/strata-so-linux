"""Protection status for the Strata Shield GUI and CLI."""

from __future__ import annotations

import shutil
import subprocess

from strata_shield.clamav import clamscan_available, definitions_present, last_signature_update
from strata_shield.nn_model import DEFAULT_WEIGHTS_PATHS
from strata_shield.quarantine import list_quarantine


def _unit_state(unit: str, user: bool = False) -> str:
    command = ["systemctl"]
    if user:
        command.append("--user")
    command.extend(["is-active", unit])
    result = subprocess.run(command, check=False, capture_output=True, text=True)
    return (result.stdout or result.stderr or "unknown").strip()


def protection_status() -> dict[str, str | int | bool]:
    weights_present = any(path.is_file() for path in DEFAULT_WEIGHTS_PATHS)
    return {
        "clamav_installed": clamscan_available(),
        "definitions_present": definitions_present(),
        "last_signature_update": last_signature_update(),
        "freshclam_timer": _unit_state("clamav-freshclam-once.timer"),
        "watcher": _unit_state("strata-shield-watch.service", user=True),
        "neural_network": "ready" if weights_present else "missing weights",
        "quarantine_count": len(list_quarantine()),
        "freshclam_installed": shutil.which("freshclam") is not None,
    }


def format_status(status: dict[str, str | int | bool] | None = None) -> str:
    data = status or protection_status()
    lines = [
        "Strata Shield status",
        f"  ClamAV: {'installed' if data['clamav_installed'] else 'missing'}",
        f"  Definitions: {'present' if data['definitions_present'] else 'waiting for first update'}",
        f"  Last signature update: {data['last_signature_update']}",
        f"  Signature timer: {data['freshclam_timer']}",
        f"  Neural network: {data['neural_network']}",
        f"  Real-time watcher: {data['watcher']}",
        f"  Quarantine items: {data['quarantine_count']}",
        "  Layers: ClamAV daily definitions + local neural heuristic + immutable OS / Flatpak sandboxes.",
    ]
    return "\n".join(lines)
