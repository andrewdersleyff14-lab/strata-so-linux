#!/usr/bin/python3
"""Boot a Strata qcow2 with KVM, EFI, and SATA, then capture screenshots."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path


def find_ovmf() -> tuple[Path, Path]:
    candidates = [
        (Path("/usr/share/OVMF/OVMF_CODE_4M.fd"), Path("/usr/share/OVMF/OVMF_VARS_4M.fd")),
        (Path("/usr/share/OVMF/OVMF_CODE.fd"), Path("/usr/share/OVMF/OVMF_VARS.fd")),
        (Path("/usr/share/edk2/ovmf/OVMF_CODE.fd"), Path("/usr/share/edk2/ovmf/OVMF_VARS.fd")),
    ]
    for code, vars_src in candidates:
        if code.is_file() and vars_src.is_file():
            return code, vars_src
    raise SystemExit("OVMF firmware files were not found")


class Qmp:
    def __init__(self, path: Path) -> None:
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        deadline = time.monotonic() + 30
        while True:
            try:
                self.sock.connect(str(path))
                break
            except OSError:
                if time.monotonic() > deadline:
                    raise
                time.sleep(0.2)
        self.file = self.sock.makefile("rw")
        self._read()
        self.cmd({"execute": "qmp_capabilities"})

    def _read(self) -> dict:
        while True:
            line = self.file.readline()
            if not line:
                raise RuntimeError("QMP connection closed")
            payload = json.loads(line)
            if "event" in payload:
                continue
            return payload

    def cmd(self, payload: dict) -> dict:
        self.file.write(json.dumps(payload) + "\n")
        self.file.flush()
        reply = self._read()
        if "error" in reply:
            raise RuntimeError(reply["error"])
        return reply

    def screendump(self, dest: Path) -> None:
        ppm = dest.with_suffix(".ppm")
        self.cmd({"execute": "screendump", "arguments": {"filename": str(ppm)}})
        subprocess.run(["pnmtopng", str(ppm)], check=True, stdout=dest.open("wb"))
        ppm.unlink(missing_ok=True)


class GuestAgent:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.sock: socket.socket | None = None
        self.file = None

    def connect(self, timeout: float = 180) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                sock.settimeout(5)
                sock.connect(str(self.path))
                self.sock = sock
                self.file = sock.makefile("rw")
                self.call("guest-ping")
                return
            except OSError:
                time.sleep(1)
        raise RuntimeError("qemu-guest-agent did not become ready")

    def call(self, execute: str, arguments: dict | None = None) -> dict:
        assert self.file is not None
        payload = {"execute": execute}
        if arguments:
            payload["arguments"] = arguments
        self.file.write(json.dumps(payload) + "\n")
        self.file.flush()
        line = self.file.readline()
        if not line:
            raise RuntimeError("guest agent closed")
        reply = json.loads(line)
        if "error" in reply:
            raise RuntimeError(reply["error"])
        return reply.get("return", {})

    def exec(self, argv: list[str], timeout: float = 120) -> tuple[int, str, str]:
        started = self.call(
            "guest-exec",
            {
                "path": argv[0] if argv[0].startswith("/") else f"/usr/bin/{argv[0]}",
                "arg": argv[1:],
                "capture-output": True,
            },
        )
        pid = started["pid"]
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            status = self.call("guest-exec-status", {"pid": pid})
            if status.get("exited"):
                import base64

                out = base64.b64decode(status.get("out-data") or "").decode("utf-8", "replace")
                err = base64.b64decode(status.get("err-data") or "").decode("utf-8", "replace")
                return int(status.get("exitcode") or 0), out, err
            time.sleep(0.4)
        raise RuntimeError(f"guest command timed out: {argv}")


def ocr(path: Path) -> str:
    if not shutil.which("tesseract"):
        return ""
    result = subprocess.run(
        ["tesseract", str(path), "stdout"],
        check=False,
        capture_output=True,
        text=True,
    )
    return result.stdout


def mostly_black(path: Path) -> bool:
    result = subprocess.run(
        ["python3", "-c", (
            "from pathlib import Path\n"
            "import sys\n"
            "p=Path(sys.argv[1])\n"
            "data=p.read_bytes()\n"
            "print(len(data))\n"
        ), str(path)],
        check=False,
        capture_output=True,
        text=True,
    )
    try:
        return int(result.stdout.strip() or "0") < 8000
    except ValueError:
        return True


def start_qemu(disk: Path, work: Path, memory: int) -> subprocess.Popen:
    code, vars_src = find_ovmf()
    vars_copy = work / "OVMF_VARS.fd"
    shutil.copy(vars_src, vars_copy)
    qmp = work / "qmp.sock"
    qga = work / "qga.sock"
    serial = work / "serial.log"
    cmd = [
        "qemu-system-x86_64",
        "-machine", "q35,accel=kvm",
        "-cpu", "host",
        "-smp", "2",
        "-m", str(memory),
        "-drive", f"if=pflash,format=raw,readonly=on,file={code}",
        "-drive", f"if=pflash,format=raw,file={vars_copy}",
        "-device", "ahci,id=ahci0",
        "-drive", f"file={disk},format=qcow2,if=none,id=disk0",
        "-device", "ide-hd,drive=disk0,bus=ahci0.0",
        "-device", "virtio-vga",
        "-display", "none",
        "-netdev", "user,id=net0",
        "-device", "virtio-net-pci,netdev=net0",
        "-device", "virtio-serial",
        "-chardev", f"socket,path={qga},server=on,wait=off,id=qga0",
        "-device", "virtserialport,chardev=qga0,name=org.qemu.guest_agent.0",
        "-qmp", f"unix:{qmp},server,nowait",
        "-serial", f"file:{serial}",
    ]
    log = (work / "qemu.log").open("w", encoding="utf-8")
    return subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)


def wait_screenshot(qmp: Qmp, dest: Path, needles: list[str], timeout: float) -> str:
    deadline = time.monotonic() + timeout
    last_text = ""
    while time.monotonic() < deadline:
        qmp.screendump(dest)
        last_text = ocr(dest)
        lowered = last_text.lower()
        if any(needle.lower() in lowered for needle in needles) and not mostly_black(dest):
            return last_text
        time.sleep(5)
    raise RuntimeError(
        f"screen did not show {needles!r} within {timeout:.0f}s. OCR was:\n{last_text}"
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--disk", required=True)
    parser.add_argument("--outdir", required=True)
    parser.add_argument("--mode", choices=("first-boot", "desktop"), required=True)
    parser.add_argument("--memory", type=int, default=4096)
    args = parser.parse_args()

    if not Path("/dev/kvm").exists():
        raise SystemExit("KVM is required and /dev/kvm is missing")

    disk = Path(args.disk).resolve()
    outdir = Path(args.outdir).resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    work = outdir / f"run-{args.mode}"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir()

    proc = start_qemu(disk, work, args.memory)
    try:
        qmp = Qmp(work / "qmp.sock")
        agent = GuestAgent(work / "qga.sock")
        agent.connect(240)
        if args.mode == "first-boot":
            shot = outdir / "01-first-boot-setup.png"
            text = wait_screenshot(
                qmp,
                shot,
                ["Welcome", "Language", "English", "Keyboard", "Strata", "Start Setup"],
                360,
            )
            (outdir / "01-first-boot-setup.ocr.txt").write_text(text, encoding="utf-8")
            code, passwd, err = agent.exec(["cat", "/etc/passwd"], timeout=30)
            (outdir / "first-boot-passwd.txt").write_text(passwd + err, encoding="utf-8")
            users = [
                line for line in passwd.splitlines()
                if line and not line.startswith("#") and line.split(":")[2].isdigit()
                and int(line.split(":")[2]) >= 1000
            ]
            if users:
                raise RuntimeError(f"first-boot disk already has users: {users}")
            code, status, err = agent.exec(["bootc", "status"], timeout=60)
            (outdir / "first-boot-bootc-status.txt").write_text(status + err, encoding="utf-8")
            if code != 0:
                raise RuntimeError(f"bootc status failed: {err or status}")
            code, setup, err = agent.exec(["bash", "-lc", "pgrep -a gnome-initial-setup || pgrep -a initial-setup || true"], timeout=30)
            (outdir / "first-boot-processes.txt").write_text(setup + err, encoding="utf-8")
            if "initial-setup" not in setup and not any(
                needle.lower() in text.lower()
                for needle in ("Welcome", "Language", "English", "Keyboard", "Start Setup")
            ):
                raise RuntimeError("first-boot setup did not appear")
            print("First-boot setup is visible.")
            return 0

        # Desktop mode: wait until GNOME Shell is up, then run the guest test.
        deadline = time.monotonic() + 360
        shell_up = False
        while time.monotonic() < deadline:
            try:
                code, out, err = agent.exec(["bash", "-lc", "pgrep -a gnome-shell"], timeout=20)
            except Exception:
                time.sleep(3)
                continue
            if code == 0 and "gnome-shell" in out:
                shell_up = True
                break
            time.sleep(3)
        if not shell_up:
            qmp.screendump(outdir / "desktop-timeout.png")
            raise RuntimeError("GNOME Shell did not start")
        time.sleep(8)
        qmp.screendump(outdir / "02-desktop.png")
        (outdir / "02-desktop.ocr.txt").write_text(ocr(outdir / "02-desktop.png"), encoding="utf-8")

        uid_code, uid_out, uid_err = agent.exec(["id", "-u", "strata-ci"], timeout=20)
        if uid_code != 0:
            raise RuntimeError(f"CI user is missing: {uid_err}")
        uid = uid_out.strip()
        code, out, err = agent.exec(
            [
                "bash",
                "-lc",
                (
                    "runuser -u strata-ci -- env "
                    f"XDG_RUNTIME_DIR=/run/user/{uid} "
                    f"DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/{uid}/bus "
                    "WAYLAND_DISPLAY=wayland-0 "
                    "python3 /var/lib/strata-ci/guest-desktop-test.py"
                ),
            ],
            timeout=240,
        )
        (outdir / "guest-desktop-test.json").write_text(out or err, encoding="utf-8")
        if code != 0:
            qmp.screendump(outdir / "desktop-test-failed.png")
            raise RuntimeError(f"guest desktop test failed:\n{out}\n{err}")

        # Copy guest screenshots out through the agent.
        for name in (
            "desktop",
            "approval-deny",
            "approval-allow",
            "indicator",
            "stop",
            "input-on",
            "dock-launch",
        ):
            code, b64, err = agent.exec(
                ["bash", "-lc", f"base64 -w0 /var/lib/strata-ci/shots/{name}.png || true"],
                timeout=30,
            )
            if b64.strip():
                import base64

                (outdir / f"guest-{name}.png").write_bytes(base64.b64decode(b64.strip()))
            qmp.screendump(outdir / f"host-{name}.png")

        policy_before = agent.exec(["sha256sum", "/etc/containers/policy.json"], timeout=20)[1]
        (outdir / "policy-before.txt").write_text(policy_before, encoding="utf-8")

        switch_latest = agent.exec(
            ["bootc", "switch", "ghcr.io/andrewdersleyff14-lab/strata-os-vm:latest"],
            timeout=600,
        )
        (outdir / "bootc-switch-latest.txt").write_text(
            switch_latest[1] + switch_latest[2], encoding="utf-8"
        )
        if switch_latest[0] != 0:
            raise RuntimeError(f"bootc switch to latest failed:\n{switch_latest[1]}\n{switch_latest[2]}")

        try:
            agent.exec(["systemctl", "reboot"], timeout=10)
        except Exception:
            pass
        time.sleep(8)
        agent = GuestAgent(work / "qga.sock")
        agent.connect(240)
        status_latest = agent.exec(["bootc", "status"], timeout=60)
        (outdir / "bootc-status-latest.txt").write_text(status_latest[1] + status_latest[2], encoding="utf-8")
        if "latest" not in status_latest[1]:
            raise RuntimeError("after reboot, bootc status did not show latest")
        qmp.screendump(outdir / "03-after-switch-latest.png")

        switch_back = agent.exec(
            ["bootc", "switch", "ghcr.io/andrewdersleyff14-lab/strata-os-vm:ai-test"],
            timeout=600,
        )
        (outdir / "bootc-switch-ai-test.txt").write_text(
            switch_back[1] + switch_back[2], encoding="utf-8"
        )
        if switch_back[0] != 0:
            raise RuntimeError(f"bootc switch back to ai-test failed:\n{switch_back[1]}\n{switch_back[2]}")
        try:
            agent.exec(["systemctl", "reboot"], timeout=10)
        except Exception:
            pass
        time.sleep(8)
        agent = GuestAgent(work / "qga.sock")
        agent.connect(240)
        status_back = agent.exec(["bootc", "status"], timeout=60)
        (outdir / "bootc-status-ai-test.txt").write_text(status_back[1] + status_back[2], encoding="utf-8")
        if "ai-test" not in status_back[1]:
            raise RuntimeError("after switching back, bootc status did not show ai-test")
        policy_after = agent.exec(["sha256sum", "/etc/containers/policy.json"], timeout=20)[1]
        (outdir / "policy-after.txt").write_text(policy_after, encoding="utf-8")
        if policy_before.strip() != policy_after.strip():
            raise RuntimeError("container signature policy changed during bootc switch")
        qmp.screendump(outdir / "04-after-switch-ai-test.png")
        print("Desktop boot and switch tests passed.")
        return 0
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
