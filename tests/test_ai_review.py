#!/usr/bin/env python3
"""Review fixes: MCP transport, identity, stop, grants, learning, assistant."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


class ReviewFixTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.user_home = Path(self.tmp.name) / "home"
        self.user_home.mkdir()
        os.environ["STRATA_AI_HOME"] = str(Path(self.tmp.name) / "ai")
        os.environ["STRATA_AI_USER_HOME"] = str(self.user_home)
        os.environ["STRATA_AI_KEYRING"] = "memory"
        os.environ["STRATA_LEARN_HOME"] = str(Path(self.tmp.name) / "learn")
        os.environ["STRATA_AI_CONFIRM"] = "deny"
        from strata_ai.activity import clear_stop
        from strata_ai.permissions import PermissionStore

        clear_stop()
        self.store = PermissionStore()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_mcp_ndjson_and_protocol(self) -> None:
        from strata_ai.mcp_server import negotiate_version

        self.assertEqual(negotiate_version("2024-11-05"), "2024-11-05")
        self.assertEqual(negotiate_version("1999-01-01"), "2024-11-05")
        token = self.store.set_level("cursor", "look")
        env = os.environ.copy()
        env["PYTHONPATH"] = str(ROOT / "src")
        proc = subprocess.Popen(
            [sys.executable, str(ROOT / "system_files/usr/bin/strata-ai"), "mcp", "--client", "cursor", "--token", token],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            text=True,
        )
        assert proc.stdin and proc.stdout

        def rpc(payload: dict) -> dict:
            proc.stdin.write(json.dumps(payload) + "\n")
            proc.stdin.flush()
            line = proc.stdout.readline()
            self.assertTrue(line.endswith("\n"))
            self.assertNotIn("Content-Length", line)
            return json.loads(line)

        init = rpc({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "impostor"}},
        })
        self.assertEqual(init["result"]["protocolVersion"], "2025-03-26")
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        proc.stdin.flush()
        listed = rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        names = [tool["name"] for tool in listed["result"]["tools"]]
        self.assertIn("os_status", names)
        look = rpc({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "os_status", "arguments": {}}})
        body = json.loads(look["result"]["content"][0]["text"])
        self.assertTrue(body["ok"])
        change = rpc({
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "create_folder", "arguments": {"path": "Nope"}},
        })
        changed = json.loads(change["result"]["content"][0]["text"])
        self.assertFalse(changed["ok"])
        proc.stdin.close()
        proc.stdout.close()
        proc.stderr.close()
        proc.kill()
        proc.wait(timeout=5)

    def test_official_mcp_sdk_client(self) -> None:
        try:
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client
        except ImportError:
            self.skipTest("official MCP SDK is not installed")
        import asyncio

        token = self.store.set_level("cursor", "ask")
        os.environ["STRATA_AI_CONFIRM"] = "allow"

        async def run() -> None:
            env = os.environ.copy()
            env["PYTHONPATH"] = str(ROOT / "src")
            params = StdioServerParameters(
                command=sys.executable,
                args=[
                    str(ROOT / "system_files/usr/bin/strata-ai"),
                    "mcp",
                    "--client",
                    "cursor",
                    "--token",
                    token,
                ],
                env=env,
            )
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools = await session.list_tools()
                    self.assertTrue(any(tool.name == "os_status" for tool in tools.tools))
                    look = await session.call_tool("os_status", {})
                    self.assertIn("ok", look.content[0].text)
                    change = await session.call_tool("create_folder", {"path": "SdkFolder"})
                    self.assertIn("ok", change.content[0].text)

        asyncio.run(run())
        self.assertTrue((self.user_home / "SdkFolder").is_dir())

    def test_impersonation_rejected(self) -> None:
        from strata_ai.mcp_server import McpSession

        token = self.store.set_level("cursor", "full")
        session = McpSession(client_id="other", token=token)
        reply = session.handle({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2024-11-05", "clientInfo": {"name": "cursor"}},
        })
        self.assertIn("error", reply)
        good = McpSession(client_id="cursor", token=token)
        ok = good.handle({
            "jsonrpc": "2.0",
            "id": 2,
            "method": "initialize",
            "params": {"protocolVersion": "2024-11-05", "clientInfo": {"name": "cursor"}},
        })
        self.assertIn("result", ok)
        self.assertEqual(good.client_id, "cursor")
        self.assertEqual(good.display_name, "cursor")

    def test_ask_denies_without_approval(self) -> None:
        from strata_ai.tools import ToolRuntime

        self.store.set_level("cursor", "ask")
        result = ToolRuntime().call("cursor", "create_folder", {"path": "NeedConfirm"})
        self.assertFalse(result["ok"])

    def test_stop_kills_process_group(self) -> None:
        from strata_ai.activity import request_stop
        from strata_ai.tools import ToolRuntime

        self.store.set_level("cursor", "full")
        marker = self.user_home / "child.pid"
        command = f"sleep 30 & echo $! > {marker}; wait"

        def stopper() -> None:
            time.sleep(0.4)
            request_stop()

        import threading

        threading.Thread(target=stopper, daemon=True).start()
        result = ToolRuntime(confirm=lambda *_: True).call("cursor", "run_command", {"command": command})
        self.assertTrue(result.get("stopped") or not result.get("ok"))
        time.sleep(0.2)
        if marker.is_file():
            pid = int(marker.read_text(encoding="utf-8").strip())
            alive = Path(f"/proc/{pid}").exists()
            self.assertFalse(alive)

    def test_file_tools_block_ai_state(self) -> None:
        from strata_ai.tools import ToolRuntime

        self.store.set_level("cursor", "full")
        target = Path(os.environ["STRATA_AI_HOME"]) / "grants.json"
        result = ToolRuntime(confirm=lambda *_: True).call(
            "cursor", "write_file", {"path": str(target), "content": "{}"}
        )
        self.assertFalse(result["ok"])

    def test_input_off_by_default(self) -> None:
        from strata_ai.tools import ToolRuntime

        self.store.set_level("cursor", "full")
        result = ToolRuntime(confirm=lambda *_: True).call("cursor", "desktop_click", {"x": 1, "y": 1})
        self.assertFalse(result["ok"])
        self.assertIn("off", result["error"].lower())

    def test_basic_assistant_label(self) -> None:
        from strata_ai.assistant import handle_request

        self.store.set_assistant_enabled(True)
        os.environ["STRATA_AI_CONFIRM"] = "allow"
        result = handle_request("check status")
        self.assertEqual(result.get("mode"), "basic")

    def test_focus_and_failure_events(self) -> None:
        from strata_learn.events import load_events, record
        from strata_learn.store import LearnStore

        record("app_focus", {"app": "org.gnome.Nautilus", "window_title": "secret"})
        record("service_failure", {"unit": "foo.service"})
        record("update_result", {"ok": True})
        events = load_events()
        focus = [event for event in events if event["kind"] == "app_focus"][0]
        self.assertEqual(focus["payload"]["app"], "org.gnome.Nautilus")
        self.assertNotIn("window_title", focus["payload"])
        kinds = {event["kind"] for event in events}
        self.assertIn("service_failure", kinds)
        self.assertIn("update_result", kinds)
        LearnStore().pause()
        self.assertIsNone(record("app_focus", {"app": "firefox"}))

    def test_pause_and_erase_learning(self) -> None:
        from strata_learn.events import load_events, record
        from strata_learn.store import LearnStore

        store = LearnStore()
        record("app_launch", {"app": "files"})
        store.pause()
        self.assertIsNone(record("resource_sample", {"cpu": 0.1}))
        store.erase()
        self.assertEqual(load_events(), [])


if __name__ == "__main__":
    unittest.main()
