"""Command line: slop-lint [paths] [--json] [--fail-on LEVEL]."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .engine import lint_file, lint_text
from .extract import ALL_SUFFIXES
from .model import SEVERITIES, Finding, UsageError
from .rules import Rule, load_rules

SKIP_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "__pycache__",
    "dist",
    "build",
    ".next",
    ".ruff_cache",
}


def _files(paths: list[str]) -> list[str]:
    out: list[str] = []
    for p in paths:
        path = Path(p)
        if path.is_dir():
            for f in sorted(path.rglob("*")):
                if (
                    f.is_file()
                    and f.suffix.lower() in ALL_SUFFIXES
                    and not (SKIP_DIRS & set(f.parts))
                ):
                    out.append(str(f))
        elif path.is_file():
            out.append(str(path))
        else:
            raise UsageError(f"no such file or folder: {p}")
    return out


def _rate(
    directory: str, rules: list[Rule], min_severity: str, verbose: bool
) -> tuple[int, int, list[str]]:
    files = [f for f in _files([directory]) if Path(f).name.lower() != "readme.md"]
    missed = [
        f
        for f in files
        if not lint_file(f, rules, min_severity=min_severity, use_config=False)
    ]
    return len(files) - len(missed), len(files), missed


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="slop-lint",
        description="Find the patterns that make prose read as machine-written. Reads files, folders or stdin.",
    )
    ap.add_argument(
        "paths", nargs="*", help="files or folders; with none, or '-', read stdin"
    )
    ap.add_argument("--json", action="store_true", help="print findings as a JSON list")
    ap.add_argument(
        "--min-severity",
        choices=list(SEVERITIES),
        default="warn",
        help="lowest severity to show (default warn)",
    )
    ap.add_argument(
        "--fail-on",
        choices=list(SEVERITIES),
        default="warn",
        help="exit 1 at or above this severity (default warn)",
    )
    ap.add_argument(
        "--rules", help="a rules file to use instead of the built-in rules.yaml"
    )
    ap.add_argument("--only", help="comma-separated pattern ids to run")
    ap.add_argument("--skip", help="comma-separated pattern ids not to run")
    ap.add_argument(
        "--type",
        choices=["markdown", "html", "code"],
        help="how to read stdin or override the suffix",
    )
    ap.add_argument(
        "--stdin-filename",
        default="<stdin>",
        help="name to report for stdin; its suffix picks the reader",
    )
    ap.add_argument(
        "--check-quotes",
        action="store_true",
        help="also read blockquote lines and short double-quoted spans, skipped by default",
    )
    ap.add_argument(
        "--list-rules",
        action="store_true",
        help="print every pattern id with severity and fix, then exit",
    )
    ap.add_argument(
        "--rate",
        action="append",
        default=[],
        metavar="DIR",
        help="print how many files in DIR get a finding",
    )
    ap.add_argument("--expect-flagged", nargs=2, action="append", default=[], metavar=("DIR", "MIN"),
                    help="exit 1 unless at least MIN (0-1) of the files in DIR get a finding")  # fmt: skip
    ap.add_argument("--expect-clean", nargs=2, action="append", default=[], metavar=("DIR", "MAX"),
                    help="exit 1 if more than MAX (0-1) of the files in DIR get a finding")  # fmt: skip
    ap.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="with --rate, list the files with no finding",
    )
    return ap


def _select(rules: list[Rule], only: str | None, skip: str | None) -> list[Rule]:
    if only:
        wanted = {x.strip() for x in only.split(",")}
        rules = [r for r in rules if r.id in wanted]
    if skip:
        dropped = {x.strip() for x in skip.split(",")}
        rules = [r for r in rules if r.id not in dropped]
    return rules


def run(argv: list[str]) -> int:
    args = build_parser().parse_args(argv)
    rules = _select(load_rules(args.rules), args.only, args.skip)

    if args.list_rules:
        for r in rules:
            tag = "judgement" if r.judgement else "rule"
            print(f"{r.id}\t{r.severity}\t{tag}\t{r.fix}")
        return 0

    failed = False
    checks = [(d, None, float(m)) for d, m in args.expect_flagged] + [
        (d, float(m), None) for d, m in args.expect_clean
    ]
    rate_dirs = list(dict.fromkeys(args.rate + [c[0] for c in checks]))
    if rate_dirs:
        for d in rate_dirs:
            hit, total, missed = _rate(d, rules, args.min_severity, args.verbose)
            share = hit / total if total else 0.0
            print(f"{d}: {hit}/{total} flagged ({share:.1%})")
            if args.verbose:
                for f in missed:
                    print(f"  no finding: {f}")
            for dd, max_share, min_share in checks:
                if dd != d:
                    continue
                if min_share is not None and share < min_share:
                    print(
                        f"  FAIL: {share:.1%} flagged, expected at least {min_share:.0%}"
                    )
                    failed = True
                if max_share is not None and share > max_share:
                    print(
                        f"  FAIL: {share:.1%} flagged, expected at most {max_share:.0%}"
                    )
                    failed = True
        if not args.paths:
            return 1 if failed else 0

    findings: list[Finding] = []
    paths = [p for p in args.paths if p != "-"]
    if paths:
        for f in _files(paths):
            findings += lint_file(
                f,
                rules,
                kind=args.type,
                min_severity=args.min_severity,
                skip_quotes=not args.check_quotes,
            )
    if not args.paths or "-" in args.paths:
        text = sys.stdin.read()
        findings += lint_text(
            text,
            args.stdin_filename,
            rules,
            kind=args.type,
            min_severity=args.min_severity,
            skip_quotes=not args.check_quotes,
        )

    if args.json:
        print(json.dumps([f.as_dict() for f in findings], indent=2, ensure_ascii=False))
    else:
        for f in findings:
            print(f.format())
    if findings and not args.json:
        files = len({f.path for f in findings})
        print(f"{len(findings)} finding(s) in {files} file(s)", file=sys.stderr)
    bar = SEVERITIES[args.fail_on]
    if any(SEVERITIES[f.severity] >= bar for f in findings):
        failed = True
    return 1 if failed else 0


def main() -> None:
    try:
        code = run(sys.argv[1:])
    except UsageError as exc:
        print(f"slop-lint: {exc}", file=sys.stderr)
        code = 2
    sys.exit(code)
