#!/usr/bin/env python3
"""Unit tests for the strata-bar plain-English command parser."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from strata.bar_parser import DesktopApp, parse_command, suggest


APPS = [
    DesktopApp("org.gnome.Nautilus", "Files", ("file manager",), filename="org.gnome.Nautilus.desktop"),
    DesktopApp("org.gnome.Ptyxis", "Terminal", filename="org.gnome.Ptyxis.desktop"),
    DesktopApp("firefox", "Firefox", ("browser", "web"), filename="firefox.desktop"),
    DesktopApp("strata-snapshots", "Snapshots", filename="strata-snapshots.desktop"),
]


class BarParserTests(unittest.TestCase):
    def test_empty_query(self) -> None:
        parsed = parse_command("   ")
        self.assertEqual(parsed.action, "empty")

    def test_open_files(self) -> None:
        self.assertEqual(parse_command("open files").action, "open_files")
        self.assertEqual(parse_command("  OPEN   FILES ").action, "open_files")

    def test_open_terminal(self) -> None:
        self.assertEqual(parse_command("open terminal").action, "open_terminal")

    def test_open_permissions(self) -> None:
        self.assertEqual(parse_command("open permissions").action, "open_permissions")
        self.assertEqual(parse_command("flatseal").action, "open_permissions")

    def test_open_snapshots(self) -> None:
        self.assertEqual(parse_command("open snapshots").action, "open_snapshots")

    def test_check_for_updates(self) -> None:
        self.assertEqual(parse_command("check for updates").action, "check_updates")
        self.assertEqual(parse_command("updates").action, "check_updates")

    def test_rollback_system(self) -> None:
        self.assertEqual(parse_command("rollback system").action, "rollback")
        self.assertEqual(parse_command("roll back").action, "rollback")

    def test_lock_screen(self) -> None:
        self.assertEqual(parse_command("lock screen").action, "lock_screen")

    def test_windows_apps_and_bottles(self) -> None:
        self.assertEqual(parse_command("open windows apps").action, "open_bottles")
        self.assertEqual(parse_command("open bottles").action, "open_bottles")
        self.assertEqual(parse_command("windows apps").action, "open_bottles")

    def test_open_steam(self) -> None:
        self.assertEqual(parse_command("open steam").action, "open_steam")
        self.assertEqual(parse_command("steam").action, "open_steam")

    def test_shield_commands(self) -> None:
        self.assertEqual(parse_command("open antivirus").action, "open_shield")
        self.assertEqual(parse_command("open strata shield").action, "open_shield")
        self.assertEqual(parse_command("scan downloads").action, "scan_downloads")

    def test_office_mail_and_pdf_commands(self) -> None:
        self.assertEqual(parse_command("open word").action, "open_office")
        self.assertEqual(parse_command("open excel").action, "open_office")
        self.assertEqual(parse_command("open office").action, "open_office")
        self.assertEqual(parse_command("open mail").action, "open_mail")
        self.assertEqual(parse_command("open outlook").action, "open_mail")
        self.assertEqual(parse_command("open pdf").action, "open_pdf")
        self.assertEqual(parse_command("merge pdf").action, "merge_pdf")

    def test_create_folder(self) -> None:
        parsed = parse_command("create folder Project Notes")
        self.assertEqual(parsed.action, "create_folder")
        self.assertEqual(parsed.argument, "Project Notes")

    def test_create_folder_strips_path_separators(self) -> None:
        parsed = parse_command("create folder ../secret")
        self.assertEqual(parsed.action, "create_folder")
        self.assertEqual(parsed.argument, "..-secret")

    def test_new_note(self) -> None:
        parsed = parse_command("new note Shopping List")
        self.assertEqual(parsed.action, "new_note")
        self.assertEqual(parsed.argument, "Shopping List")

    def test_launch_installed_desktop_app(self) -> None:
        parsed = parse_command("firefox", APPS)
        self.assertEqual(parsed.action, "launch_app")
        self.assertEqual(parsed.desktop_id, "firefox")

    def test_launch_prefix_matches_app(self) -> None:
        parsed = parse_command("launch Firefox", APPS)
        self.assertEqual(parsed.action, "launch_app")
        self.assertEqual(parsed.desktop_id, "firefox")

    def test_open_prefix_still_hits_builtin_alias(self) -> None:
        parsed = parse_command("open files", APPS)
        self.assertEqual(parsed.action, "open_files")

    def test_unknown_command(self) -> None:
        parsed = parse_command("teleport to the moon", APPS)
        self.assertEqual(parsed.action, "unknown")

    def test_suggestions_include_windows_and_steam(self) -> None:
        labels = [item.label for item in suggest("open")]
        self.assertIn("Open Windows apps", labels)
        self.assertIn("Open Steam", labels)
        self.assertIn("Open Office", labels)
        self.assertIn("Open Mail", labels)
        self.assertIn("Open PDF", labels)


if __name__ == "__main__":
    unittest.main()
