"""Privileged helper that writes AI grants. Only the owner should run this."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import sys
from pathlib import Path

from strata_ai.paths import ensure_grants_dir, grants_path, tokens_path
from strata_ai.permissions import LEVELS, LEVEL_OFF


def _load(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _save(path: Path, payload: dict) -> None:
    ensure_grants_dir()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)
    try:
        os.chmod(path, 0o644)
    except OSError:
        pass


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def grant(client_id: str, level: str) -> str:
    if level not in LEVELS:
        raise ValueError(f"Unknown permission level: {level}")
    grants = _load(grants_path())
    grants.setdefault("clients", {})
    grants.setdefault("assistant_enabled", False)
    grants.setdefault("socket_enabled", False)
    grants.setdefault("input_enabled", False)
    tokens = _load(tokens_path())
    token = ""
    if level == LEVEL_OFF:
        grants["clients"].pop(client_id, None)
        tokens.pop(client_id, None)
    else:
        grants["clients"][client_id] = level
        token = secrets.token_urlsafe(24)
        tokens[client_id] = hash_token(token)
    _save(grants_path(), grants)
    _save(tokens_path(), tokens)
    try:
        os.chmod(tokens_path(), 0o600)
    except OSError:
        pass
    return token


def set_flag(name: str, enabled: bool) -> None:
    grants = _load(grants_path())
    grants.setdefault("clients", {})
    grants[name] = bool(enabled)
    if name == "assistant_enabled" and enabled:
        grants["clients"].setdefault("strata-assistant", "ask")
    _save(grants_path(), grants)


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
