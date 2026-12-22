#!/usr/bin/env python3
"""Installed-layout checks. No override environment variables.

These tests expect the production paths:
  /usr/lib/strata
  /usr/bin/strata-ai
  /usr/libexec/strata-ai-admin
  /var/lib/strata-ai/<uid>/
and an unprivileged user.
"""

from __future__ import annotations

import asyncio
import json
import os
import stat
import subprocess
import sys
import time
import unittest
from pathlib import Path

FORBIDDEN_ENV = (
    "STRATA_AI_HOME",
    "STRATA_AI_GRANTS",
    "STRATA_AI_STOP",
    "STRATA_AI_CONFIRM",
    "STRATA_AI_USER_HOME",
    "STRATA_LEARN_HOME",
    "STRATA_AI_KEYRING",
    "STRATA_AI_TOKEN",
    "PYTHONPATH",
)


def _clean_env() -> dict[str, str]:
    env = os.environ.copy()
    for key in FORBIDDEN_ENV:
        env.pop(key, None)
    return env


class InstalledLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if os.geteuid() == 0:
            raise unittest.SkipTest("installed-layout tests must run as an unprivileged user")
        if not Path("/usr/lib/strata/strata_ai").is_dir():
            raise unittest.SkipTest("installed layout is not present")
        if not Path("/usr/bin/strata-ai").is_file():
            raise unittest.SkipTest("strata-ai is not installed")
        if os.environ.get("STRATA_RUN_INSTALLED") != "1":
            raise unittest.SkipTest("installed-layout tests run from scripts/installed-layout-test.sh")

    def setUp(self) -> None:
        self.env = _clean_env()
        self.uid = os.getuid()
        self.grants = Path(f"/var/lib/strata-ai/{self.uid}")
        subprocess.run(["/usr/bin/strata-ai", "resume"], check=False, env=self.env, capture_output=True)

    def _grant(self, client: str, level: str) -> str:
        result = subprocess.run(
            ["sudo", "-n", "/usr/libexec/strata-ai-admin", "grant", client, level],
            check=False,
            capture_output=True,
            text=True,
            env={**self.env, "PKEXEC_UID": str(self.uid)},
        )
        # sudo clears PKEXEC_UID unless passed with env after sudo. Use sudo env.
        if result.returncode != 0:
            result = subprocess.run(
                ["sudo", "-n", "env", f"PKEXEC_UID={self.uid}", "/usr/libexec/strata-ai-admin", "grant", client, level],
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        token = (result.stdout or "").strip().splitlines()[-1]
        self.assertTrue(token)
        return token

    def test_stop_is_user_writable(self) -> None:
        result = subprocess.run(
            ["/usr/bin/strata-ai", "stop"],
            check=False,
            capture_output=True,
            text=True,
            env=self.env,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        stop = Path.home() / ".local/share/strata-ai/STOP"
        self.assertTrue(stop.is_file())
        subprocess.run(["/usr/bin/strata-ai", "resume"], check=True, env=self.env, capture_output=True)

    def test_grants_are_root_owned_and_hashes_readable(self) -> None:
        token = self._grant("cursor", "look")
        grants = self.grants / "grants.json"
        hashes = self.grants / "token-hashes.json"
        self.assertTrue(grants.is_file())
        self.assertTrue(hashes.is_file())
        self.assertEqual(grants.stat().st_uid, 0)
        self.assertEqual(hashes.stat().st_uid, 0)
        self.assertEqual(stat.S_IMODE(hashes.stat().st_mode), 0o644)
        self.assertNotIn(token, hashes.read_text(encoding="utf-8"))
        hashes.read_text(encoding="utf-8")

    def test_admin_rejects_bad_client_id(self) -> None:
        result = subprocess.run(
            ["sudo", "-n", "env", f"PKEXEC_UID={self.uid}", "/usr/libexec/strata-ai-admin", "grant", "../x", "full"],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(result.returncode, 0)

    def test_official_mcp_sdk_end_to_end(self) -> None:
        try:
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client
        except ImportError:
            self.fail("official MCP SDK is required for the installed-layout test")

        token = self._grant("cursor", "ask")

        async def refused() -> None:
            params = StdioServerParameters(
                command="/usr/bin/strata-ai",
                args=["mcp", "--client", "cursor", "--token=wrong-token"],
                env=self.env,
            )
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    with self.assertRaises(Exception):
                        await session.initialize()

        async def allowed_look_and_ask() -> None:
            params = StdioServerParameters(
                command="/usr/bin/strata-ai",
                args=["mcp", "--client", "cursor", f"--token={token}"],
                env=self.env,
            )
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    look = await session.call_tool("os_status", {})
                    self.assertIn("ok", look.content[0].text)
                    denied = await session.call_tool("create_folder", {"path": str(Path.home() / "AskDenied")})
                    body = json.loads(denied.content[0].text)
                    self.assertFalse(body.get("ok"))

        asyncio.run(refused())
        asyncio.run(allowed_look_and_ask())

        async def default_sdk_environment() -> None:
            # Official SDK default environment is trimmed. The server must still start.
            params = StdioServerParameters(
                command="/usr/bin/strata-ai",
                args=["mcp", "--client", "cursor", f"--token={token}"],
            )
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    look = await session.call_tool("os_status", {})
                    self.assertIn("ok", look.content[0].text)
                    denied = await session.call_tool("create_folder", {"path": str(Path.home() / "NoDisplay")})
                    body = json.loads(denied.content[0].text)
                    self.assertFalse(body.get("ok"))
                    self.assertTrue(body.get("needs_confirm") or "graphical" in str(body.get("error", "")).lower() or "confirm" in str(body.get("error", "")).lower())

        asyncio.run(default_sdk_environment())

        # Allow path: grant full so the changing tool can run without a display dialog.
        full = self._grant("cursor-full", "full")

        async def change_and_stop() -> None:
            params = StdioServerParameters(
                command="/usr/bin/strata-ai",
                args=["mcp", "--client", "cursor-full", f"--token={full}"],
                env=self.env,
            )
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    created = await session.call_tool("create_folder", {"path": str(Path.home() / "InstalledOk")})
                    body = json.loads(created.content[0].text)
                    self.assertTrue(body.get("ok"), body)

            marker = Path.home() / "stop-child.pid"
            params = StdioServerParameters(
                command="/usr/bin/strata-ai",
                args=["mcp", "--client", "cursor-full", f"--token={full}"],
                env=self.env,
            )

            async def long_command() -> None:
                async with stdio_client(params) as (read, write):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        await session.call_tool(
                            "run_command",
                            {"command": f"sleep 30 & echo $! > {marker}; wait"},
                        )

            subprocess.run(["/usr/bin/strata-ai", "resume"], check=True, env=self.env, capture_output=True)
            task = asyncio.create_task(long_command())
            for _ in range(40):
                if marker.is_file():
                    break
                await asyncio.sleep(0.1)
            subprocess.run(["/usr/bin/strata-ai", "stop"], check=True, env=self.env, capture_output=True)
            try:
                await asyncio.wait_for(task, timeout=10)
            except Exception:
                # The SDK surfaces the server stop error when the command is killed.
                pass
            if marker.is_file():
                pid = int(marker.read_text(encoding="utf-8").strip())
                self.assertFalse(Path(f"/proc/{pid}").exists())
            subprocess.run(["/usr/bin/strata-ai", "resume"], check=True, env=self.env, capture_output=True)

        asyncio.run(change_and_stop())


if __name__ == "__main__":
    unittest.main()
