"""Read-only CLI. Reports go to stdout so users control where to store them."""
import argparse
import json
from pathlib import Path
import sys

from . import __version__
from .audit import compare, scan
from .report import render


def main(argv=None):
    parser = argparse.ArgumentParser(prog="agentautopsy", description="Inventory local agent artifacts.")
    parser.add_argument("--version", action="version", version=__version__)
    subs = parser.add_subparsers(dest="command", required=True)
    for action, help_text in [("scan", "Review a home or project directory"),
                              ("diff", "Compare two stable directory snapshots")]:
        cmd = subs.add_parser(action, help=help_text)
        if action == "diff":
            cmd.add_argument("previous", type=Path)
        cmd.add_argument("root", type=Path, help="Directory containing .claude, .codex, etc.")
        cmd.add_argument("--format", choices=["text", "json", "html"], default="text")
        cmd.add_argument("--redact", action="store_true",
                         help="Hide skill directory names and omit hashes from reports")
    args = parser.parse_args(argv)
    try:
        old = scan(args.previous) if args.command == "diff" else None
        report = scan(args.root)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if old:
        report["changes"] = compare(old, report)
        report["previous_gaps"] = old["gaps"]
    if args.redact:
        aliases = {}

        def label(path):
            if "/skills/" not in path:
                return path
            return aliases.setdefault(path, f"skill-{len(aliases) + 1:03d}/SKILL.md")

        for record in report["timeline"]:
            record["path"] = label(record["path"])
            del record["sha256"]
        for key in ("gaps", "previous_gaps"):
            if key in report:
                report[key] = {label(k): v for k, v in report[key].items()}
        for key, paths in report.get("changes", {}).items():
            report["changes"][key] = [label(p) for p in paths]
    print(json.dumps(report, indent=2) if args.format == "json" else render(report, args.format))
    return 3 if report["gaps"] or report.get("previous_gaps") else 0
