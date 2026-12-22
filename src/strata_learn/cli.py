"""CLI for the on-device learner."""

from __future__ import annotations

import argparse
import json

from strata_learn.events import record
from strata_learn.service import train_if_idle
from strata_learn.store import LearnStore


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Strata on-device learner")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status")
    sub.add_parser("train")
    sub.add_parser("pause")
    sub.add_parser("resume")
    sub.add_parser("erase")
    rec = sub.add_parser("record")
    rec.add_argument("kind")
    rec.add_argument("--app", default="")
    rec.add_argument("--bar-command", default="")
    args = parser.parse_args(argv)
    store = LearnStore()
    if args.command == "status":
        print(json.dumps(store.inspect(), indent=2))
        return 0
    if args.command == "train":
        print(json.dumps(train_if_idle(), indent=2))
        return 0
    if args.command == "pause":
        store.pause()
        print("Learning paused.")
        return 0
    if args.command == "resume":
        store.resume()
        print("Learning resumed.")
        return 0
    if args.command == "erase":
        store.erase()
        print("Learned data and weights erased.")
        return 0
    if args.command == "record":
        payload = {}
        if args.app:
            payload["app"] = args.app
        if args.bar_command:
            payload["command"] = args.bar_command
        print(json.dumps(record(args.kind, payload), indent=2))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
