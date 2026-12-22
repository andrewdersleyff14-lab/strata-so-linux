#!/usr/bin/python3
"""Guest-side desktop checks. Copied only onto the CI disk."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

HOME = Path("/home/strata-ci")
REPORT = Path("/var/lib/strata-ci/report.json")
SHOT_DIR = Path("/var/lib/strata-ci/shots")


def run(argv: list[str], timeout: int = 60, check: bool = False) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    uid = os.getuid()
    env.setdefault("XDG_RUNTIME_DIR", f"/run/user/{uid}")
    env.setdefault("DBUS_SESSION_BUS_ADDRESS", f"unix:path=/run/user/{uid}/bus")
    env.setdefault("WAYLAND_DISPLAY", "wayland-0")
    return subprocess.run(
        argv,
        check=check,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
    )


def screenshot(name: str) -> str:
    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    path = SHOT_DIR / f"{name}.png"
    for cmd in (
        ["gnome-screenshot", "-f", str(path)],
        ["grim", str(path)],
    ):
        result = run(cmd, timeout=20)
        if result.returncode == 0 and path.is_file() and path.stat().st_size > 1000:
            return str(path)
    return ""


def click_named(label: str, timeout: float = 20.0) -> bool:
    try:
        import gi

        gi.require_version("Atspi", "2.0")
        from gi.repository import Atspi
    except Exception as exc:  # noqa: BLE001
        print(f"atspi unavailable: {exc}", file=sys.stderr)
        return False

    deadline = time.monotonic() + timeout
    needle = label.lower()
    while time.monotonic() < deadline:
        desktop = Atspi.get_desktop(0)
        stack = [desktop]
        while stack:
            node = stack.pop()
            try:
                name = (node.get_name() or "").strip()
                role = node.get_role_name() or ""
            except Exception:
                continue
            if name.lower() == needle and role in {"push button", "button", "toggle button", "menu item"}:
                try:
                    action = node.get_action_iface()
                    if action and action.get_n_actions() > 0:
                        action.do_action(0)
                        return True
                except Exception:
                    pass
                try:
                    component = node.get_component_iface()
                    if component:
                        component.grab_focus()
                except Exception:
                    pass
            try:
                count = node.get_child_count()
            except Exception:
                count = 0
            for index in range(count):
                try:
                    stack.append(node.get_child_at_index(index))
                except Exception:
                    continue
        time.sleep(0.4)
    return False


def wait_for_window(title_part: str, timeout: float = 25.0) -> bool:
    try:
        import gi

        gi.require_version("Atspi", "2.0")
        from gi.repository import Atspi
    except Exception:
        return False
    deadline = time.monotonic() + timeout
    needle = title_part.lower()
    while time.monotonic() < deadline:
        desktop = Atspi.get_desktop(0)
        for i in range(desktop.get_child_count()):
            app = desktop.get_child_at_index(i)
            for j in range(app.get_child_count()):
                try:
                    name = app.get_child_at_index(j).get_name() or ""
                except Exception:
                    continue
                if needle in name.lower():
                    return True
        time.sleep(0.4)
    return False


def admin(args: list[str]) -> None:
    result = run(["pkexec", "/usr/libexec/strata-ai-admin", *args], timeout=30)
    if result.returncode != 0:
        # CI disk polkit rule should allow pkexec. Fall back to sudo, which
        # the admin helper accepts through SUDO_UID.
        result = run(["sudo", "-n", "/usr/libexec/strata-ai-admin", *args], timeout=30)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "admin helper failed")


def main() -> int:
    report: dict[str, object] = {"ok": False, "steps": {}}
    try:
        desktop = run(["bash", "-lc", "pgrep -a gnome-shell"], timeout=10)
        report["steps"]["gnome_shell"] = desktop.stdout.strip()
        if desktop.returncode != 0:
            raise RuntimeError("gnome-shell is not running")

        report["steps"]["desktop_shot"] = screenshot("desktop")
        bootc = run(["bootc", "status"], timeout=30)
        report["steps"]["bootc_status"] = bootc.stdout
        if "ai-test" not in bootc.stdout and "strata-os-vm" not in bootc.stdout:
            raise RuntimeError("bootc status did not show the Strata VM image")

        df = run(["df", "-B1", "/"], timeout=10)
        report["steps"]["df_root"] = df.stdout
        size = run(["bash", "-lc", "findmnt -n -o SIZE / || true"], timeout=10)
        report["steps"]["root_size"] = size.stdout.strip()

        admin(["grant", "strata-assistant", "ask"])
        admin(["flag", "assistant_enabled", "on"])

        deny_folder = HOME / "AITestDeny"
        if deny_folder.exists():
            deny_folder.rmdir()
        deny_proc = subprocess.Popen(
            ["strata-ai", "ask", "create", "folder", "AITestDeny"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env={
                **os.environ,
                "XDG_RUNTIME_DIR": f"/run/user/{os.getuid()}",
                "DBUS_SESSION_BUS_ADDRESS": f"unix:path=/run/user/{os.getuid()}/bus",
                "WAYLAND_DISPLAY": "wayland-0",
            },
        )
        if not wait_for_window("Allow this AI action?"):
            raise RuntimeError("approval window did not appear for Deny")
        report["steps"]["approval_deny_shot"] = screenshot("approval-deny")
        if not click_named("Deny"):
            raise RuntimeError("could not click Deny")
        deny_out, deny_err = deny_proc.communicate(timeout=30)
        report["steps"]["deny_result"] = deny_out or deny_err
        if deny_folder.exists():
            raise RuntimeError("Deny still created the folder")

        allow_folder = HOME / "AITestAllow"
        if allow_folder.exists():
            allow_folder.rmdir()
        allow_proc = subprocess.Popen(
            ["strata-ai", "ask", "create", "folder", "AITestAllow"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env={
                **os.environ,
                "XDG_RUNTIME_DIR": f"/run/user/{os.getuid()}",
                "DBUS_SESSION_BUS_ADDRESS": f"unix:path=/run/user/{os.getuid()}/bus",
                "WAYLAND_DISPLAY": "wayland-0",
            },
        )
        if not wait_for_window("Allow this AI action?"):
            raise RuntimeError("approval window did not appear for Allow once")
        report["steps"]["approval_allow_shot"] = screenshot("approval-allow")
        if not click_named("Allow once"):
            raise RuntimeError("could not click Allow once")
        allow_out, allow_err = allow_proc.communicate(timeout=30)
        report["steps"]["allow_result"] = allow_out or allow_err
        if not allow_folder.is_dir():
            raise RuntimeError("Allow once did not create the folder")

        admin(["grant", "strata-assistant", "full"])
        run(["strata-ai", "resume"], timeout=10)
        long_proc = subprocess.Popen(
            [
                "strata-ai",
                "call",
                "strata-assistant",
                "run_command",
                "--args",
                json.dumps({"command": ["sleep", "40"]}),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env={
                **os.environ,
                "XDG_RUNTIME_DIR": f"/run/user/{os.getuid()}",
                "DBUS_SESSION_BUS_ADDRESS": f"unix:path=/run/user/{os.getuid()}/bus",
                "WAYLAND_DISPLAY": "wayland-0",
            },
        )
        if not wait_for_window("AI acting", timeout=15):
            # The indicator window title is "AI acting".
            time.sleep(2)
        report["steps"]["indicator_shot"] = screenshot("indicator")
        if not click_named("Stop", timeout=10):
            run(["strata-ai", "stop"], timeout=10)
            report["steps"]["stop_method"] = "cli-fallback"
        else:
            report["steps"]["stop_method"] = "indicator-button"
        try:
            long_out, long_err = long_proc.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            long_proc.kill()
            raise RuntimeError("Stop did not end the running action")
        report["steps"]["stop_result"] = long_out or long_err
        report["steps"]["stop_shot"] = screenshot("stop")
        run(["strata-ai", "resume"], timeout=10)

        input_on = run(["strata-ai", "input", "on"], timeout=30)
        report["steps"]["input_on"] = (input_on.stdout + input_on.stderr).strip()
        if input_on.returncode != 0:
            raise RuntimeError("strata-ai input on failed")
        status_on = run(["strata-ai", "status"], timeout=15)
        report["steps"]["input_on_status"] = status_on.stdout
        if '"input_enabled": true' not in status_on.stdout:
            raise RuntimeError("input did not turn on")
        report["steps"]["input_on_shot"] = screenshot("input-on")

        input_off = run(["strata-ai", "input", "off"], timeout=30)
        report["steps"]["input_off"] = (input_off.stdout + input_off.stderr).strip()
        status_off = run(["strata-ai", "status"], timeout=15)
        report["steps"]["input_off_status"] = status_off.stdout
        if '"input_enabled": false' not in status_off.stdout:
            raise RuntimeError("input did not turn off")

        launches = HOME / ".local/share/strata-learn/launches.jsonl"
        before = launches.read_text(encoding="utf-8") if launches.is_file() else ""
        launched = click_named("Files", timeout=8)
        report["steps"]["dock_click"] = launched
        if not launched:
            run(["gtk-launch", "org.gnome.Nautilus.desktop"], timeout=15)
            report["steps"]["dock_fallback"] = "gtk-launch"
        time.sleep(3)
        after = launches.read_text(encoding="utf-8") if launches.is_file() else ""
        report["steps"]["launches_before"] = before[-500:]
        report["steps"]["launches_after"] = after[-500:]
        if "Nautilus" not in after and "nautilus" not in after.lower() and "org.gnome.Nautilus" not in after:
            raise RuntimeError("Files launch was not recorded")
        if not launched:
            raise RuntimeError("dock Files button was not clicked; launch was only a fallback")
        report["steps"]["dock_shot"] = screenshot("dock-launch")

        policy = Path("/etc/containers/policy.json").read_text(encoding="utf-8")
        report["steps"]["policy_sha"] = __import__("hashlib").sha256(policy.encode()).hexdigest()
        report["ok"] = True
    except Exception as exc:  # noqa: BLE001
        report["error"] = str(exc)
        screenshot("failure")
    REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
