"""Graphical session environment for the logged-in owner.

MCP clients often start the server with a trimmed environment. Display,
runtime directory, and the session bus come from the systemd user manager
or the owner's runtime directory, not from client arguments.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

SESSION_KEYS = (
    "DISPLAY",
    "WAYLAND_DISPLAY",
    "XDG_RUNTIME_DIR",
    "DBUS_SESSION_BUS_ADDRESS",
    "XDG_SESSION_TYPE",
    "XDG_CURRENT_DESKTOP",
)


def _systemd_user_environment() -> dict[str, str]:
    try:
        result = subprocess.run(
            ["/usr/bin/systemctl", "--user", "show-environment"],
            check=False,
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {}
    values: dict[str, str] = {}
    for line in (result.stdout or "").splitlines():
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        if key in SESSION_KEYS and value:
            values[key] = value
    return values


def session_environment() -> dict[str, str]:
    env = os.environ.copy()
    trusted = _systemd_user_environment()
    runtime = Path(f"/run/user/{os.getuid()}")
    if runtime.is_dir():
        trusted.setdefault("XDG_RUNTIME_DIR", str(runtime))
        bus = runtime / "bus"
        if bus.exists():
            trusted.setdefault("DBUS_SESSION_BUS_ADDRESS", f"unix:path={bus}")
        if (runtime / "wayland-0").exists():
            trusted.setdefault("WAYLAND_DISPLAY", "wayland-0")
    for key, value in trusted.items():
        env[key] = value
    return env


def graphical_session_available() -> bool:
    env = session_environment()
    return bool(env.get("DISPLAY") or env.get("WAYLAND_DISPLAY"))
