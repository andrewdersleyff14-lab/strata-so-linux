"""Privileged helper that writes AI grants for the logged-in owner."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
from pathlib import Path

from strata_ai.paths import SYSTEM_GRANTS_ROOT, grants_dir, testing

LEVEL_OFF = "off"
LEVELS = ("off", "look", "ask", "full")

CLIENT_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def validate_client_id(client_id: str) -> str:
    if not CLIENT_RE.fullmatch(client_id or ""):
        raise ValueError("Client id is invalid")
    return client_id


def owner_uid() -> int:
    for key in ("PKEXEC_UID", "SUDO_UID"):
        raw = os.environ.get(key)
        if raw and raw.isdigit():
            return int(raw)
    if os.geteuid() == 0 and not testing():
        raise RuntimeError("Run this helper through pkexec so the grant belongs to the logged-in owner.")
    return os.getuid()


def grants_dir_for_owner() -> Path:
    if testing():
        return grants_dir()
    return SYSTEM_GRANTS_ROOT / str(owner_uid())


def _load(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _save(path: Path, payload: dict, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(path.parent, 0o755)
    except OSError:
        pass
    tmp = path.with_name(path.name + ".tmp")
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
    fd = os.open(tmp, flags, mode)
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, indent=2, sort_keys=True) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
    except Exception:
        try:
            os.close(fd)
        except OSError:
            pass
        raise
    os.replace(tmp, path)
    os.chmod(path, mode)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def grant(client_id: str, level: str) -> str:
    client_id = validate_client_id(client_id)
    if level not in LEVELS:
        raise ValueError(f"Unknown permission level: {level}")
    directory = grants_dir_for_owner()
    directory.mkdir(parents=True, exist_ok=True)
    grants_file = directory / "grants.json"
    hashes_file = directory / "token-hashes.json"
    grants = _load(grants_file)
    grants.setdefault("clients", {})
    grants.setdefault("assistant_enabled", False)
    grants.setdefault("socket_enabled", False)
    grants.setdefault("input_enabled", False)
    grants["owner_uid"] = owner_uid()
    hashes = _load(hashes_file)
    token = ""
    if level == LEVEL_OFF:
        grants["clients"].pop(client_id, None)
        hashes.pop(client_id, None)
    else:
        grants["clients"][client_id] = level
        token = secrets.token_urlsafe(32)
        while token.startswith("-"):
            token = secrets.token_urlsafe(32)
        hashes[client_id] = hash_token(token)
    _save(grants_file, grants, 0o644)
    _save(hashes_file, hashes, 0o644)
    return token


def set_flag(name: str, enabled: bool) -> None:
    directory = grants_dir_for_owner()
    directory.mkdir(parents=True, exist_ok=True)
    grants_file = directory / "grants.json"
    grants = _load(grants_file)
    grants.setdefault("clients", {})
    grants["owner_uid"] = owner_uid()
    grants[name] = bool(enabled)
    if name == "assistant_enabled" and enabled:
        grants["clients"].setdefault("strata-assistant", "ask")
    _save(grants_file, grants, 0o644)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Change Strata AI grants")
    sub = parser.add_subparsers(dest="command", required=True)
    g = sub.add_parser("grant")
    g.add_argument("client")
    g.add_argument("level", choices=LEVELS)
    flag = sub.add_parser("flag")
    flag.add_argument("name", choices=("assistant_enabled", "socket_enabled", "input_enabled"))
    flag.add_argument("state", choices=("on", "off"))
    args = parser.parse_args(argv)
    if os.geteuid() != 0 and not testing():
        raise SystemExit("strata-ai-admin must run as root")
    if args.command == "grant":
        token = grant(args.client, args.level)
        if token:
            print(token)
        return 0
    if args.command == "flag":
        set_flag(args.name, args.state == "on")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
