"""Load rules.yaml into Rule objects."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .model import SEVERITIES, UsageError

DEFAULT_RULES = Path(__file__).with_name("rules.yaml")
APOSTROPHE = "['’]"


@dataclass
class Rule:
    id: str
    severity: str
    kind: str  # regex or structural
    message: str
    fix: str
    scope: str = "any"  # any, prose (not headings), heading
    source: str = "masked"  # masked, or original for markup-level patterns
    patterns: list[re.Pattern] = field(default_factory=list)
    check: str = ""
    params: dict = field(default_factory=dict)
    wordset: frozenset[str] = frozenset()
    exclude_first: frozenset[str] = frozenset()
    judgement: bool = False


def load_rules(path: str | Path | None = None) -> list[Rule]:
    path = Path(path) if path else DEFAULT_RULES
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise UsageError(f"cannot read rules {path}: {exc}") from exc
    rules: list[Rule] = []
    seen: set[str] = set()
    for raw in data["rules"]:
        rid = raw["id"]
        seen.add(rid)
        severity = raw.get("severity", "warn")
        if severity not in SEVERITIES:
            raise UsageError(
                f"{path}: {rid}: severity must be one of {sorted(SEVERITIES)}"
            )
        flags = re.MULTILINE | (0 if raw.get("case_sensitive") else re.IGNORECASE)
        compiled = []
        for pat in raw.get("patterns", []):
            try:
                compiled.append(re.compile(pat.replace("{AP}", APOSTROPHE), flags))
            except re.error as exc:
                raise UsageError(f"{path}: {rid}: bad pattern {pat!r}: {exc}") from exc
        rule = Rule(
            id=rid,
            severity=severity,
            kind=raw.get("kind", "regex"),
            message=raw["message"],
            fix=raw["fix"],
            scope=raw.get("scope", "any"),
            source=raw.get("source", "masked"),
            patterns=compiled,
            check=raw.get("check", ""),
            params=raw.get("params", {}) or {},
            wordset=frozenset(w.lower() for w in raw.get("words", [])),
            exclude_first=frozenset(w.lower() for w in raw.get("exclude_first", [])),
            judgement=bool(raw.get("judgement", False)),
        )
        rules.append(rule)
    return rules


def merge_ids(rules: list[Rule]) -> list[str]:
    return sorted({r.id for r in rules})
