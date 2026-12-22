"""Owner approval for ask-first actions.

An AI client cannot approve its own request. No graphical session, timeout,
close, or Stop means Deny.
"""

from __future__ import annotations

import json
import subprocess
import time
from typing import Any

from strata_ai.activity import stop_requested
from strata_ai.paths import APPROVE_HELPER
from strata_ai.session import graphical_session_available, session_environment


def desktop_available() -> bool:
    return graphical_session_available()


def confirm_action(client_id: str, tool: str, arguments: dict[str, Any], timeout: int = 60) -> bool:
    if stop_requested() or not desktop_available():
        return False
    if not APPROVE_HELPER.is_file():
        return False
    proc = subprocess.Popen(
        [
            str(APPROVE_HELPER),
            "--client",
            client_id,
            "--tool",
            tool,
            "--args",
            json.dumps(arguments, sort_keys=True),
            "--timeout",
            str(timeout),
        ],
        env=session_environment(),
    )
    deadline = time.monotonic() + timeout + 5
    while proc.poll() is None:
        if stop_requested() or time.monotonic() > deadline:
            proc.terminate()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()
            return False
        time.sleep(0.1)
    return proc.returncode == 0
