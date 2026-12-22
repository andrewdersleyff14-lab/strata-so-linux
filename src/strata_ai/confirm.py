"""Owner approval for ask-first actions.

An AI client cannot approve its own request. No display, timeout, or close
means Deny.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from typing import Any


def desktop_available() -> bool:
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def confirm_action(client_id: str, tool: str, arguments: dict[str, Any], timeout: int = 60) -> bool:
    forced = os.environ.get("STRATA_AI_CONFIRM")
    if forced == "allow":
        return True
    if forced == "deny":
        return False
    if not desktop_available():
        return False
    helper = shutil.which("strata-ai-approve")
    command = [helper] if helper else ["python3", "-c", "raise SystemExit(1)"]
    if not helper:
        local = os.path.join(os.path.dirname(__file__), "approve.py")
        command = ["python3", local]
    try:
        result = subprocess.run(
            command
            + [
                "--client",
                client_id,
                "--tool",
                tool,
                "--args",
                json.dumps(arguments, sort_keys=True),
                "--timeout",
                str(timeout),
            ],
            check=False,
            timeout=timeout + 5,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0
