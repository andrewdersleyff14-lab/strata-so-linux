"""Permission grants for AI clients.

Grants and token hashes live in a root-owned, user-readable store for the
logged-in owner. MCP tools cannot change them.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
import subprocess
from typing import Any

from strata_ai.admin import validate_client_id
from strata_ai.paths import ADMIN_HELPER, PKEXEC, grants_path, testing, token_hashes_path

LEVEL_OFF = "off"
LEVEL_LOOK = "look"
LEVEL_ASK = "ask"
LEVEL_FULL = "full"
LEVELS = (LEVEL_OFF, LEVEL_LOOK, LEVEL_ASK, LEVEL_FULL)

LOOK_TOOLS = {
    "os_status",
    "list_apps",
    "list_files",
    "read_file",
    "list_flatpaks",
    "list_services",
    "shield_status",
    "snapshot_status",
    "activity_log",
    "learn_context",
    "desktop_screenshot",
}

MUTATING_TOOLS = {
    "launch_app",
    "write_file",
    "create_folder",
    "trash_file",
    "install_flatpak",
    "remove_flatpak",
    "service_action",
    "stage_update",
    "rollback",
    "pin_snapshot",
    "shield_scan",
    "run_command",
    "desktop_click",
    "desktop_type",
    "desktop_key",
    "desktop_scroll",
    "set_setting",
}

SYSTEM_TOOLS = {
    "install_flatpak",
    "remove_flatpak",
    "service_action",
    "stage_update",
    "rollback",
    "pin_snapshot",
    "run_command",
}

FORBIDDEN_TOOLS = {
    "set_permission",
    "grant_access",
    "raise_access",
    "enable_client",
    "disable_stop",
    "approve",
    "allow",
}


@dataclass(frozen=True)
class Decision:
    allowed: bool
    needs_confirm: bool
    reason: str
    level: str


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class PermissionStore:
    def __init__(self) -> None:
        self.path = grants_path()

    def _load(self) -> dict[str, Any]:
        empty = {
            "clients": {},
            "assistant_enabled": False,
            "socket_enabled": False,
            "input_enabled": False,
        }
        if not self.path.is_file():
            return empty
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return empty
        payload.setdefault("clients", {})
        payload.setdefault("assistant_enabled", False)
        payload.setdefault("socket_enabled", False)
        payload.setdefault("input_enabled", False)
        return payload

    def snapshot(self) -> dict[str, Any]:
        return self._load()

    def level_for(self, client_id: str) -> str:
        clients = self._load()["clients"]
        level = str(clients.get(client_id, LEVEL_OFF))
        return level if level in LEVELS else LEVEL_OFF

    def token_ok(self, client_id: str, token: str | None) -> bool:
        if client_id == "strata-assistant":
            return True
        if not token:
            return False
        try:
            stored = json.loads(token_hashes_path().read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return False
        expected = stored.get(client_id)
        return bool(expected) and expected == _hash_token(token)

    def _admin(self, args: list[str]) -> str:
        if testing() or os.geteuid() == 0:
            from strata_ai.admin import grant, set_flag

            if args[0] == "grant":
                return grant(args[1], args[2])
            set_flag(args[1], args[2] == "on")
            return ""
        if not ADMIN_HELPER.is_file():
            raise RuntimeError(f"Missing admin helper: {ADMIN_HELPER}")
        cmd = [str(PKEXEC), str(ADMIN_HELPER), *args]
        result = subprocess.run(cmd, check=False, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or "Could not change AI grants")
        return (result.stdout or "").strip()

    def set_level(self, client_id: str, level: str) -> str:
        validate_client_id(client_id)
        return self._admin(["grant", client_id, level])

    def set_assistant_enabled(self, enabled: bool) -> None:
        self._admin(["flag", "assistant_enabled", "on" if enabled else "off"])

    def assistant_enabled(self) -> bool:
        return bool(self._load().get("assistant_enabled"))

    def set_socket_enabled(self, enabled: bool) -> None:
        self._admin(["flag", "socket_enabled", "on" if enabled else "off"])

    def socket_enabled(self) -> bool:
        return bool(self._load().get("socket_enabled"))

    def set_input_enabled(self, enabled: bool) -> None:
        self._admin(["flag", "input_enabled", "on" if enabled else "off"])
        self._sync_ydotoold(enabled)

    def input_enabled(self) -> bool:
        return bool(self._load().get("input_enabled"))

    def _sync_ydotoold(self, enabled: bool) -> None:
        systemctl = "/usr/bin/systemctl"
        if not os.path.exists(systemctl):
            return
        action = "start" if enabled else "stop"
        subprocess.run(
            [systemctl, "--user", action, "strata-ydotoold.service"],
            check=False,
            capture_output=True,
            text=True,
        )

    def decide(self, client_id: str, tool: str) -> Decision:
        if tool in FORBIDDEN_TOOLS:
            return Decision(False, False, "Permission changes are not available to AI clients.", LEVEL_OFF)
        level = self.level_for(client_id)
        if level == LEVEL_OFF:
            return Decision(False, False, "This AI is switched off. The owner must grant access first.", level)
        if tool in LOOK_TOOLS:
            return Decision(True, False, "Look-only access.", level)
        if tool not in MUTATING_TOOLS:
            return Decision(False, False, f"Unknown tool: {tool}", level)
        if level == LEVEL_LOOK:
            return Decision(False, False, "This AI can look, but it cannot change the system.", level)
        if level == LEVEL_ASK:
            return Decision(True, True, "Ask first: the owner must confirm this action.", level)
        if level == LEVEL_FULL:
            return Decision(True, False, "Full control is switched on for this AI.", level)
        return Decision(False, False, "Access denied.", level)
