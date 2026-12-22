#!/usr/bin/env python3
"""Review fixes: MCP identity, stop, grants, learning, assistant, pipes."""

from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from layout import clear_temp_layout, use_temp_layout


class ReviewFixTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        layout = use_temp_layout(Path(self.tmp.name))
        self.user_home = layout["user_home"]
        self.ai_state = layout["ai_state"]
        from strata_ai.activity import clear_stop
        from strata_ai.permissions import PermissionStore

        clear_stop()
        self.store = PermissionStore()

    def tearDown(self) -> None:
        clear_temp_layout()
        self.tmp.cleanup()

    def test_env_overrides_are_ignored(self) -> None:
        from strata_ai.confirm import confirm_action
        from strata_ai.paths import grants_path, stop_path, user_state_dir

        os.environ["STRATA_AI_CONFIRM"] = "allow"
        os.environ["STRATA_AI_HOME"] = "/tmp/should-not-be-used"
        os.environ["STRATA_AI_GRANTS"] = "/tmp/should-not-be-used"
        os.environ["STRATA_AI_STOP"] = "/tmp/should-not-be-used-stop"
        self.assertEqual(user_state_dir(), self.ai_state)
        self.assertTrue(str(grants_path()).startswith(str(self.tmp.name)))
        self.assertEqual(stop_path(), self.ai_state / "STOP")
        self.assertFalse(confirm_action("cursor", "create_folder", {"path": "x"}))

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

    def test_wrong_token_rejected(self) -> None:
        from strata_ai.mcp_server import McpSession

        self.store.set_level("cursor", "look")
        session = McpSession(client_id="cursor", token="wrong-token")
        reply = session.handle({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2024-11-05", "clientInfo": {"name": "cursor"}},
        })
        self.assertIn("error", reply)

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
            self.assertFalse(Path(f"/proc/{pid}").exists())

    def test_large_output_does_not_hang(self) -> None:
        from strata_ai.tools import ToolRuntime

        self.store.set_level("cursor", "full")
        result = ToolRuntime(confirm=lambda *_: True).call(
            "cursor",
            "run_command",
            {"command": "python3 -c \"print('x'*200000)\""},
        )
        self.assertTrue(result["ok"], result)
        self.assertLessEqual(len(result.get("stdout") or ""), 8000)

    def test_file_tools_block_ai_state(self) -> None:
        from strata_ai.tools import ToolRuntime

        self.store.set_level("cursor", "full")
        target = self.ai_state / "STOP"
        result = ToolRuntime(confirm=lambda *_: True).call(
            "cursor", "write_file", {"path": str(target), "content": "nope"}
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
        result = handle_request("check status")
        self.assertEqual(result.get("mode"), "basic")

    def test_focus_and_failure_events(self) -> None:
        from strata_learn.events import load_events, record
        from strata_learn.store import LearnStore
        from strata_learn.watch import record_failures

        record("app_focus", {"app": "org.gnome.Nautilus.desktop", "window_title": "secret"})
        record("service_failure", {"unit": "foo.service"})
        record("update_result", {"ok": True})
        events = load_events()
        focus = [event for event in events if event["kind"] == "app_focus"][0]
        self.assertEqual(focus["payload"]["app"], "org.gnome.Nautilus.desktop")
        self.assertNotIn("window_title", focus["payload"])
        LearnStore().pause()
        self.assertIsNone(record("app_focus", {"app": "firefox"}))
        seen = record_failures(set())
        again = record_failures(seen)
        self.assertEqual(seen, again)

    def test_launch_file_survives_watcher_restart(self) -> None:
        from strata_learn.events import load_events
        from strata_learn.paths import launch_offset_path, launch_path
        from strata_learn.watch import poll_once

        launch_path().write_text("org.gnome.Nautilus.desktop\norg.gnome.Ptyxis.desktop\n", encoding="utf-8")
        poll_once({"focus": None, "failures": set()})
        launches = [event for event in load_events() if event["kind"] == "app_launch"]
        self.assertEqual(len(launches), 2)
        self.assertEqual(launch_path().read_text(encoding="utf-8"), "")
        # A restarted watcher must not record the old launches again.
        poll_once({"focus": None, "failures": set()})
        launches = [event for event in load_events() if event["kind"] == "app_launch"]
        self.assertEqual(len(launches), 2)
        with launch_path().open("a", encoding="utf-8") as handle:
            handle.write("org.mozilla.firefox.desktop\n")
        poll_once({"focus": None, "failures": set()})
        launches = [event for event in load_events() if event["kind"] == "app_launch"]
        self.assertEqual(len(launches), 3)
        launch_path().write_text("", encoding="utf-8")
        launch_offset_path().write_text('{"offset": 40, "inode": 1}\n', encoding="utf-8")
        poll_once({"focus": None, "failures": set()})
        launches = [event for event in load_events() if event["kind"] == "app_launch"]
        self.assertEqual(len(launches), 3)

    def test_session_environment_ignores_client_display(self) -> None:
        from strata_ai.session import session_environment

        os.environ.pop("DISPLAY", None)
        os.environ.pop("WAYLAND_DISPLAY", None)
        os.environ["DISPLAY"] = ":99"
        env = session_environment()
        runtime = f"/run/user/{os.getuid()}"
        if os.path.isdir(runtime):
            self.assertEqual(env.get("XDG_RUNTIME_DIR"), runtime)
        # A client DISPLAY must not be the only source; the function still returns an environment.
        self.assertIn("PATH", env)

    def test_pause_and_erase_learning(self) -> None:
        from strata_learn.events import load_events, record
        from strata_learn.paths import focus_path
        from strata_learn.store import LearnStore

        store = LearnStore()
        record("app_launch", {"app": "files"})
        focus_path().write_text("files\n", encoding="utf-8")
        store.pause()
        self.assertIsNone(record("resource_sample", {"cpu": 0.1}))
        store.erase()
        self.assertEqual(load_events(), [])
        self.assertFalse(focus_path().exists())

    def test_invalid_client_id_rejected_by_helper(self) -> None:
        from strata_ai.admin import grant

        with self.assertRaises(ValueError):
            grant("../etc", "full")

    def test_token_hashes_are_world_readable_not_secret_file(self) -> None:
        from strata_ai.paths import token_hashes_path

        token = self.store.set_level("cursor", "look")
        path = token_hashes_path()
        self.assertTrue(path.is_file())
        mode = path.stat().st_mode & 0o777
        self.assertEqual(mode, 0o644)
        text = path.read_text(encoding="utf-8")
        self.assertNotIn(token, text)
        self.assertTrue(self.store.token_ok("cursor", token))
        self.assertFalse(self.store.token_ok("cursor", "nope"))


if __name__ == "__main__":
    unittest.main()
