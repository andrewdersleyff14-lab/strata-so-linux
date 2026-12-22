"""Command-line control for Strata AI."""

from __future__ import annotations

import argparse
import json
import sys

from strata_ai.activity import clear_stop, read_log, request_stop, stop_requested
from strata_ai.assistant import can_download_local_model, handle_request
from strata_ai.keyring import clear_api_key, has_api_key, store_api_key
from strata_ai.mcp_server import serve_stdio, serve_unix
from strata_ai.permissions import LEVELS, PermissionStore
from strata_ai.tools import ToolRuntime


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Strata AI control layer")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status")
    grant = sub.add_parser("grant")
    grant.add_argument("client")
    grant.add_argument("level", choices=LEVELS)
    revoke = sub.add_parser("revoke")
    revoke.add_argument("client")
    assistant = sub.add_parser("assistant")
    assistant.add_argument("state", choices=("on", "off"))
    socket = sub.add_parser("socket")
    socket.add_argument("state", choices=("on", "off"))
    ask = sub.add_parser("ask")
    ask.add_argument("text", nargs="+")
    sub.add_parser("stop")
    sub.add_parser("resume")
    log = sub.add_parser("log")
    log.add_argument("--limit", type=int, default=50)
    key = sub.add_parser("set-key")
    key.add_argument("secret")
    sub.add_parser("clear-key")
    mcp = sub.add_parser("mcp")
    mcp.add_argument("--client", default="mcp-client")
    mcp.add_argument("--token", default="")
    mcp.add_argument("--unix", action="store_true")
    inp = sub.add_parser("input")
    inp.add_argument("state", choices=("on", "off"))
    call = sub.add_parser("call")
    call.add_argument("client")
    call.add_argument("tool")
    call.add_argument("--args", default="{}")
    sub.add_parser("model-check")

    args = parser.parse_args(argv)
    store = PermissionStore()

    if args.command == "status":
        print(json.dumps({
            "grants": store.snapshot(),
            "stopped": stop_requested(),
            "cloud_key": has_api_key(),
        }, indent=2))
        return 0
    if args.command == "grant":
        token = store.set_level(args.client, args.level)
        print(f"{args.client} is now {args.level}")
        if token:
            print("This token is shown only now. Copy it into that AI client.")
            print(token)
            print("Start the client with:")
            print(f"strata-ai mcp --client {args.client} --token {token}")
        return 0
    if args.command == "revoke":
        store.set_level(args.client, "off")
        print(f"{args.client} is off")
        return 0
    if args.command == "assistant":
        store.set_assistant_enabled(args.state == "on")
        print(f"assistant {args.state}")
        return 0
    if args.command == "socket":
        store.set_socket_enabled(args.state == "on")
        print(f"socket {args.state}")
        return 0
    if args.command == "ask":
        print(json.dumps(handle_request(" ".join(args.text)), indent=2))
        return 0
    if args.command == "stop":
        request_stop()
        print("Stopped.")
        return 0
    if args.command == "resume":
        clear_stop()
        print("Stop cleared. AI clients still need their granted level.")
        return 0
    if args.command == "log":
        print(json.dumps(read_log(args.limit), indent=2))
        return 0
    if args.command == "set-key":
        store_api_key(args.secret)
        print("API key stored in the keyring.")
        return 0
    if args.command == "clear-key":
        clear_api_key()
        print("API key removed from the keyring.")
        return 0
    if args.command == "mcp":
        token = args.token or None
        if args.unix:
            return serve_unix(args.client, token)
        return serve_stdio(args.client, token)
    if args.command == "call":
        runtime = ToolRuntime()
        print(json.dumps(runtime.call(args.client, args.tool, json.loads(args.args)), indent=2))
        return 0
    if args.command == "input":
        store.set_input_enabled(args.state == "on")
        print(f"desktop input {args.state}")
        return 0
    if args.command == "model-check":
        ok, message = can_download_local_model()
        print(message)
        return 0 if ok else 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
