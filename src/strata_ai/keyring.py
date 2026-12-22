"""Store the owner's cloud API key in the system keyring.

The key is never written into the image, the git repo, or the activity log.
Tests may switch the store to memory through use_memory().
"""

from __future__ import annotations

import os
import shutil
import subprocess

SERVICE = "strata-ai"
ACCOUNT = "cloud-api-key"
_MEMORY: dict[str, str] = {}
_MEMORY_MODE = False


def use_memory(enabled: bool = True) -> None:
    global _MEMORY_MODE
    _MEMORY_MODE = bool(enabled)
    if not enabled:
        _MEMORY.clear()


def _memory_mode() -> bool:
    return _MEMORY_MODE


def store_api_key(secret: str) -> None:
    if not secret or not secret.strip():
        raise ValueError("API key is empty")
    if _memory_mode():
        _MEMORY[ACCOUNT] = secret.strip()
        return
    tool = shutil.which("secret-tool")
    if not tool:
        raise RuntimeError("secret-tool is not installed; cannot store the API key in the keyring")
    subprocess.run(
        [tool, "store", "--label", "Strata AI cloud key", "service", SERVICE, "account", ACCOUNT],
        input=secret.strip(),
        text=True,
        check=True,
    )


def load_api_key() -> str | None:
    if _memory_mode():
        return _MEMORY.get(ACCOUNT)
    tool = shutil.which("secret-tool")
    if not tool:
        return None
    result = subprocess.run(
        [tool, "lookup", "service", SERVICE, "account", ACCOUNT],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return None
    value = result.stdout.strip()
    return value or None


def clear_api_key() -> None:
    if _memory_mode():
        _MEMORY.pop(ACCOUNT, None)
        return
    tool = shutil.which("secret-tool")
    if tool:
        subprocess.run(
            [tool, "clear", "service", SERVICE, "account", ACCOUNT],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


def has_api_key() -> bool:
    return bool(load_api_key())
