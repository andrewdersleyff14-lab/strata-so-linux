"""Permission grants for AI clients.

Nothing can connect until the owner grants a client a level.
MCP tools and untrusted text cannot raise a client's level.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any

from strata_ai.paths import ensure_home, grants_path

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

# These names must never be exposed as MCP tools.
FORBIDDEN_TOOLS = {
    "set_permission",
    "grant_access",
    "raise_access",
    "enable_client",
    "disable_stop",
}


@dataclass(frozen=True)
class Decision:
    allowed: bool
    needs_confirm: bool
    reason: str
    level: str


class PermissionStore:
    def __init__(self) -> None:
        ensure_home()
        self.path = grants_path()

    def _load(self) -> dict[str, Any]:
        if not self.path.is_file():
            return {"clients": {}, "assistant_enabled": False, "socket_enabled": False}
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {"clients": {}, "assistant_enabled": False, "socket_enabled": False}
        payload.setdefault("clients", {})
        payload.setdefault("assistant_enabled", False)
        payload.setdefault("socket_enabled", False)
        return payload

    def _save(self, payload: dict[str, Any]) -> None:
        ensure_home()
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        tmp.replace(self.path)

    def snapshot(self) -> dict[str, Any]:
        return self._load()

    def level_for(self, client_id: str) -> str:
        clients = self._load()["clients"]
        level = str(clients.get(client_id, LEVEL_OFF))
        return level if level in LEVELS else LEVEL_OFF

    def set_level(self, client_id: str, level: str) -> None:
        if level not in LEVELS:
            raise ValueError(f"Unknown permission level: {level}")
        if not client_id or "/" in client_id or ".." in client_id:
            raise ValueError("Client id is invalid")
        payload = self._load()
        if level == LEVEL_OFF:
            payload["clients"].pop(client_id, None)
        else:
            payload["clients"][client_id] = level
        self._save(payload)

    def set_assistant_enabled(self, enabled: bool) -> None:
        payload = self._load()
        payload["assistant_enabled"] = bool(enabled)
        if enabled and payload["clients"].get("strata-assistant", LEVEL_OFF) == LEVEL_OFF:
            payload["clients"]["strata-assistant"] = LEVEL_ASK
        self._save(payload)

    def assistant_enabled(self) -> bool:
        return bool(self._load().get("assistant_enabled"))

    def set_socket_enabled(self, enabled: bool) -> None:
        payload = self._load()
        payload["socket_enabled"] = bool(enabled)
        self._save(payload)

    def socket_enabled(self) -> bool:
        return bool(self._load().get("socket_enabled"))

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
