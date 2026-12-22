"""MCP server for Strata OS.

Stdio and the optional Unix socket use newline-delimited JSON-RPC.
Nothing listens on TCP or the network.
"""

from __future__ import annotations

import json
import os
import socket
import sys
from typing import Any

from strata_ai.activity import check_stop, log_event, stop_requested
from strata_ai.permissions import PermissionStore
from strata_ai.tools import TOOL_SCHEMAS, ToolRuntime

SUPPORTED_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
DEFAULT_VERSION = "2024-11-05"


def _read_message(stream) -> dict[str, Any] | None:
    while True:
        line = stream.readline()
        if not line:
            return None
        text = line.decode("utf-8") if isinstance(line, (bytes, bytearray)) else line
        text = text.strip()
        if not text:
            continue
        return json.loads(text)


def _write_message(stream, payload: dict[str, Any]) -> None:
    body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    if "\n" in body:
        body = json.dumps(payload, separators=(",", ":"), ensure_ascii=True)
    data = (body + "\n").encode("utf-8")
    stream.write(data)
    stream.flush()


def negotiate_version(requested: str | None) -> str:
    if requested in SUPPORTED_VERSIONS:
        return requested
    return DEFAULT_VERSION


class McpSession:
    def __init__(
        self,
        client_id: str = "mcp-client",
        token: str | None = None,
        runtime: ToolRuntime | None = None,
    ) -> None:
        self.client_id = client_id
        self.token = token if token is not None else os.environ.get("STRATA_AI_TOKEN")
        self.display_name = client_id
        self.runtime = runtime or ToolRuntime()
        self.permissions = PermissionStore()

    def handle(self, message: dict[str, Any]) -> dict[str, Any] | None:
        method = message.get("method")
        msg_id = message.get("id")
        if method is None:
            return None
        if stop_requested() and method not in {"initialize", "notifications/initialized", "ping"}:
            return self._error(msg_id, -32000, "Stopped by the owner.")
        if method == "initialize":
            params = message.get("params") or {}
            self.display_name = str((params.get("clientInfo") or {}).get("name") or self.client_id)
            if not self.permissions.token_ok(self.client_id, self.token):
                log_event(self.client_id, "initialize", {"label": self.display_name}, result="denied")
                return self._error(msg_id, -32001, "This AI needs the token issued when the owner granted access.")
            if self.permissions.level_for(self.client_id) == "off":
                log_event(self.client_id, "initialize", {"label": self.display_name}, result="denied")
                return self._error(msg_id, -32001, "This AI is switched off. Grant access in Strata AI first.")
            version = negotiate_version(str(params.get("protocolVersion") or ""))
            log_event(self.client_id, "initialize", {"label": self.display_name, "protocolVersion": version})
            return self._result(
                msg_id,
                {
                    "protocolVersion": version,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": "strata-os", "version": "1.1.0"},
                },
            )
        if method == "notifications/initialized":
            return None
        if method == "tools/list":
            if self.permissions.level_for(self.client_id) == "off":
                return self._error(msg_id, -32001, "This AI is switched off.")
            return self._result(msg_id, {"tools": TOOL_SCHEMAS})
        if method == "tools/call":
            params = message.get("params") or {}
            name = str(params.get("name") or "")
            arguments = params.get("arguments") or {}
            check_stop()
            result = self.runtime.call(self.client_id, name, arguments)
            return self._result(
                msg_id,
                {
                    "content": [{"type": "text", "text": json.dumps(result)}],
                    "isError": not bool(result.get("ok", False)),
                },
            )
        if method == "ping":
            return self._result(msg_id, {})
        return self._error(msg_id, -32601, f"Unknown method: {method}")

    def _result(self, msg_id: Any, result: dict[str, Any]) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": msg_id, "result": result}

    def _error(self, msg_id: Any, code: int, message: str) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


def serve_stdio(client_id: str = "mcp-client", token: str | None = None) -> int:
    session = McpSession(client_id=client_id, token=token)
    stdin = sys.stdin.buffer
    stdout = sys.stdout.buffer
    while True:
        message = _read_message(stdin)
        if message is None:
            return 0
        reply = session.handle(message)
        if reply is not None:
            _write_message(stdout, reply)


def serve_unix(client_id: str = "mcp-client", token: str | None = None) -> int:
    store = PermissionStore()
    if not store.socket_enabled():
        raise RuntimeError("The local AI socket is off. Turn it on in Strata AI first.")
    from strata_ai.paths import socket_path

    path = socket_path()
    if path.exists():
        path.unlink()
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(str(path))
    os.chmod(path, 0o600)
    server.listen(1)
    conn, _ = server.accept()
    session = McpSession(client_id=client_id, token=token)
    with conn:
        reader = conn.makefile("rb")
        writer = conn.makefile("wb")
        while True:
            message = _read_message(reader)
            if message is None:
                break
            reply = session.handle(message)
            if reply is not None:
                _write_message(writer, reply)
    return 0
