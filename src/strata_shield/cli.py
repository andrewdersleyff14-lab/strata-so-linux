"""Command-line entry points for Strata Shield."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

for candidate in (Path("/usr/lib/strata"), Path(__file__).resolve().parents[1]):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

from strata_shield.gui import main as gui_main
from strata_shield.scanner import scan_path, summarize
from strata_shield.status import format_status
from strata_shield.watch import main as watch_main


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="strata-shield", description="Strata Shield antivirus")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("status", help="Show protection status")
    scan = sub.add_parser("scan", help="Scan a file or folder")
    scan.add_argument("path")
    sub.add_parser("gui", help="Open the Strata Shield window")
    sub.add_parser("watch", help="Run the real-time watcher")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command in {None, "gui"}:
        return gui_main()
    if args.command == "status":
        print(format_status())
        return 0
    if args.command == "scan":
        findings = scan_path(args.path)
        for finding in findings:
            print(f"{finding.tier:10} {finding.score:3}/100  {finding.path}")
            for reason in finding.reasons:
                print(f"           - {reason}")
        summary = summarize(findings)
        print(
            f"Scanned {len(findings)} file(s): "
            f"{summary.get('Clean', 0)} clean, "
            f"{summary.get('Suspicious', 0)} suspicious, "
            f"{summary.get('High Risk', 0)} high risk"
        )
        return 0
    if args.command == "watch":
        return watch_main()
    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
