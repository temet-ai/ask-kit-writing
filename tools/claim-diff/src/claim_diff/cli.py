"""Command line: claim-diff ORIGINAL REWRITE [--context FILE]... [--json | --judge]."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .diff import diff_texts
from .judge import build_prompt

USAGE_ERROR = 2


def _read(path: str, stdin_used: list[bool]) -> str:
    if path == "-":
        if stdin_used[0]:
            raise SystemExit("claim-diff: only one argument can be '-'")
        stdin_used[0] = True
        return sys.stdin.read()
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(path)
    return p.read_text(encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="claim-diff",
        description=(
            "Report claims a rewrite added that the original and context do not support, "
            "and claims of the original the rewrite dropped. Exit 1 when a certain finding exists."
        ),
    )
    ap.add_argument("original", help="the original text, or - for stdin")
    ap.add_argument("rewrite", help="the rewritten text, or - for stdin")
    ap.add_argument(
        "--context",
        action="append",
        default=[],
        metavar="FILE",
        help="source material the rewrite may draw facts from (repeatable)",
    )
    out = ap.add_mutually_exclusive_group()
    out.add_argument("--json", action="store_true", help="print findings as JSON")
    out.add_argument(
        "--judge",
        action="store_true",
        help="print a prompt for a model to decide the unsure findings, and exit 0",
    )
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    stdin_used = [False]
    try:
        original = _read(args.original, stdin_used)
        rewrite = _read(args.rewrite, stdin_used)
        context = "\n\n".join(_read(c, stdin_used) for c in args.context)
    except FileNotFoundError as e:
        print(f"claim-diff: no such file: {e}", file=sys.stderr)
        return USAGE_ERROR

    diff = diff_texts(original, rewrite, context)

    if args.judge:
        sys.stdout.write(build_prompt(diff, original, rewrite, context))
        return 0
    if args.json:
        json.dump(
            {
                "added": [f.to_dict() for f in diff.findings if f.kind == "added"],
                "dropped": [f.to_dict() for f in diff.findings if f.kind == "dropped"],
                "certain": len(diff.certain),
                "unsure": len(diff.unsure),
            },
            sys.stdout,
            indent=2,
        )
        sys.stdout.write("\n")
        return 1 if diff.certain else 0

    for kind, title in (
        ("added", "Added, no support in the original or context"),
        ("dropped", "Dropped from the original"),
    ):
        items = [f for f in diff.findings if f.kind == kind]
        if not items:
            continue
        print(f"{title}:")
        for f in items:
            detail = f": {', '.join(f.detail)}" if f.detail else ""
            print(f"  [{f.certainty}] {f.where} {f.reason}{detail}")
            print(f'      "{f.text}"')
    added = sum(1 for f in diff.certain if f.kind == "added")
    dropped = sum(1 for f in diff.certain if f.kind == "dropped")
    tail = (
        f"; run with --judge for the {len(diff.unsure)} unsure" if diff.unsure else ""
    )
    print(
        f"claim-diff: {added} added, {dropped} dropped, {len(diff.unsure)} unsure{tail}"
    )
    return 1 if diff.certain else 0
