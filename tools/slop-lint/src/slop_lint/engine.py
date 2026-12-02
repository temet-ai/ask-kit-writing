"""Run rules over a document and apply ignores."""

from __future__ import annotations

import fnmatch
import re
from collections.abc import Iterable
from pathlib import Path

import yaml

from .extract import extract, kind_for
from .model import SEVERITIES, Finding, UsageError
from .rules import Rule, load_rules
from .structural import CHECKS

_DIRECTIVE = re.compile(
    r"^\s*(?:<!--|//|#|/\*|\{/\*)\s*slop-lint-ignore(-line)?\b[ \t:]*([^\n]*)"
)
_FENCE_LINE = re.compile(r"^\s{0,3}(?:```|~~~)")


class _Vars(dict):
    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def _fmt(template: str, **vars_: object) -> str:
    return template.format_map(_Vars(vars_))


def parse_directives(text: str, path: str) -> tuple[set[str], dict[int, set[str]], str]:
    """Find slop-lint-ignore directives. Returns file ids, per-line ids and text with them blanked."""
    file_ids: set[str] = set()
    line_ids: dict[int, set[str]] = {}
    out = list(text)
    pos = 0
    in_fence = False
    for lineno, line in enumerate(text.split("\n"), 1):
        if _FENCE_LINE.match(line):
            in_fence = not in_fence
        m = None if in_fence else _DIRECTIVE.match(line)
        if m:
            body = re.split(r"\s*(?:-->|\*/|\}\})", m.group(2))[0]
            if "--" not in body:
                raise UsageError(
                    f"{path}:{lineno}: slop-lint-ignore needs a reason: ids -- reason"
                )
            ids_part, reason = body.split("--", 1)
            if not reason.strip():
                raise UsageError(
                    f"{path}:{lineno}: slop-lint-ignore needs a reason after --"
                )
            ids = {i for i in re.split(r"[\s,]+", ids_part.strip()) if i}
            if not ids:
                raise UsageError(
                    f"{path}:{lineno}: slop-lint-ignore names no pattern id"
                )
            if m.group(1):
                line_ids.setdefault(lineno, set()).update(ids)
                line_ids.setdefault(lineno + 1, set()).update(ids)
            else:
                file_ids.update(ids)
            for k in range(pos + m.start(), pos + len(line)):
                out[k] = " "
        pos += len(line) + 1
    return file_ids, line_ids, "".join(out)


def config_ignores(path: str) -> list[tuple[str, set[str]]]:
    """Read .slop-lint.yaml from the file's folder upwards: ignore: [{path, ids, reason}]."""
    start = Path(path).resolve().parent if path != "<stdin>" else Path.cwd()
    for folder in [start, *start.parents]:
        cfg = folder / ".slop-lint.yaml"
        if cfg.is_file():
            data = yaml.safe_load(cfg.read_text(encoding="utf-8")) or {}
            rel = (
                str(Path(path).resolve().relative_to(folder))
                if path != "<stdin>"
                else ""
            )
            out: list[tuple[str, set[str]]] = []
            for entry in data.get("ignore", []):
                if not str(entry.get("reason", "")).strip():
                    raise UsageError(
                        f"{cfg}: ignore entry for {entry.get('path')} needs a reason"
                    )
                if fnmatch.fnmatch(rel, entry["path"]) or fnmatch.fnmatch(
                    Path(rel).name, entry["path"]
                ):
                    out.append((rel, set(entry.get("ids", ["*"]))))
            return out
    return []


def _ignored(rule_id: str, ids: Iterable[str]) -> bool:
    return any(i in ("*", "all") or i == rule_id for i in ids)


def lint_text(
    text: str,
    path: str = "<stdin>",
    rules: list[Rule] | None = None,
    kind: str | None = None,
    min_severity: str = "warn",
    use_config: bool = True,
    skip_quotes: bool = True,
) -> list[Finding]:
    rules = rules if rules is not None else load_rules()
    file_ids, line_ids, text = parse_directives(text, path)
    if use_config:
        for _, ids in config_ignores(path):
            file_ids |= ids
    doc = extract(text, kind_for(path, kind), skip_quotes)
    threshold = SEVERITIES[min_severity]
    findings: dict[tuple[str, int], Finding] = {}

    def add(rule: Rule, start: int, end: int, match: str, **vars_: object) -> None:
        line, col = doc.pos(start)
        if _ignored(rule.id, file_ids) or _ignored(rule.id, line_ids.get(line, ())):
            return
        _, end_col = doc.pos(max(start, end - 1))
        msg = _fmt(rule.message, match=match.strip(), **vars_)
        findings.setdefault(
            (rule.id, start),
            Finding(
                path,
                line,
                col,
                end_col + 1,
                rule.id,
                rule.severity,
                msg,
                rule.fix,
                match.strip(),
            ),
        )

    for rule in rules:
        if SEVERITIES[rule.severity] < threshold:
            continue
        if rule.kind == "regex" and rule.source == "original":
            for pat in rule.patterns:
                for m in pat.finditer(doc.original):
                    if not doc.text[m.start() : m.end()].strip():
                        continue
                    add(rule, m.start(), m.end(), m.group(0))
            continue
        for block in doc.blocks:
            if rule.scope == "heading" and block.kind != "heading":
                continue
            if rule.scope == "prose" and block.kind == "heading":
                continue
            if rule.kind == "regex":
                seg = doc.block_text(block)
                for pat in rule.patterns:
                    for m in pat.finditer(seg):
                        if rule.exclude_first:
                            first = re.match(r"\W*([\w'’-]+)", m.group(0))
                            if first and first.group(1).lower() in rule.exclude_first:
                                continue
                        add(
                            rule,
                            block.start + m.start(),
                            block.start + m.end(),
                            m.group(0),
                        )
            else:
                fn = CHECKS.get(rule.check)
                if fn is None:
                    raise UsageError(f"rule {rule.id}: unknown check {rule.check!r}")
                for hit in fn(doc, rule, block):
                    add(
                        rule,
                        hit.start,
                        hit.end,
                        doc.text[hit.start : hit.end],
                        **hit.vars,
                    )
    return sorted(findings.values(), key=lambda f: (f.line, f.col, f.id))


def lint_file(path: str, rules: list[Rule] | None = None, **kwargs) -> list[Finding]:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise UsageError(f"cannot read {path}: {exc}") from exc
    return lint_text(text, path, rules, **kwargs)
