"""Minimal MCP server for Strata OS.

Default transport is stdio. A Unix socket is available only after the owner
turns it on. Nothing listens on TCP or the network.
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

PROTOCOL_VERSION = "2024-11-05"


def _read_message(stdin) -> dict[str, Any] | None:
    header = b""
    while True:
        line = stdin.readline()
        if not line:
            return None
        if line in (b"\r\n", b"\n"):
            break
        header += line
    length = 0
    for raw in header.decode("utf-8", errors="replace").splitlines():
        if raw.lower().startswith("content-length:"):
            length = int(raw.split(":", 1)[1].strip())
    if length <= 0:
        # Fallback: one JSON object per line for local tests.
        text = header.decode("utf-8", errors="replace").strip()
        return json.loads(text) if text else None
    body = stdin.read(length)
    if not body:
        return None
    return json.loads(body.decode("utf-8"))


def _write_message(stdout, payload: dict[str, Any]) -> None:
    body = json.dumps(payload).encode("utf-8")
    stdout.write(f"Content-Length: {len(body)}\r\n\r\n".encode("ascii") + body)
    stdout.flush()


class McpSession:
    def __init__(self, client_id: str = "mcp-client", runtime: ToolRuntime | None = None) -> None:
        self.client_id = client_id
        self.runtime = runtime or ToolRuntime()
        self.permissions = PermissionStore()

    def handle(self, message: dict[str, Any]) -> dict[str, Any] | None:
        method = message.get("method")
        msg_id = message.get("id")
        if method is None:
            return None
        if stop_requested() and method not in {"initialize", "notifications/initialized"}:
            return self._error(msg_id, -32000, "Stopped by the owner.")
        if method == "initialize":
            params = message.get("params") or {}
            client = str(params.get("clientInfo", {}).get("name") or self.client_id)
            self.client_id = client
            if self.permissions.level_for(client) == "off":
                log_event(client, "initialize", {}, result="denied")
                return self._error(msg_id, -32001, "This AI is switched off. Grant access in Strata AI first.")
            log_event(client, "initialize", {"client": client})
            return self._result(
                msg_id,
                {
                    "protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "strata-os", "version": "1.0.0"},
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


def serve_stdio(client_id: str = "mcp-client") -> int:
    session = McpSession(client_id=client_id)
    stdin = sys.stdin.buffer
    stdout = sys.stdout.buffer
    while True:
        message = _read_message(stdin)
        if message is None:
            return 0
        reply = session.handle(message)
        if reply is not None:
            _write_message(stdout, reply)


def serve_unix(client_id: str = "mcp-client") -> int:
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
    session = McpSession(client_id=client_id)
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
