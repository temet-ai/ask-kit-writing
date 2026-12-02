"""Shared data types: findings, severities, documents and blocks."""

from __future__ import annotations

import bisect
from dataclasses import dataclass, field

SEVERITIES = {"info": 0, "warn": 1, "error": 2}


class UsageError(Exception):
    """A problem with the input or the configuration, not with the prose."""


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    col: int
    end_col: int
    id: str
    severity: str
    message: str
    fix: str
    match: str

    def format(self) -> str:
        return f"{self.path}:{self.line}:{self.col} {self.id} {self.message} (fix: {self.fix})"

    def as_dict(self) -> dict:
        return {
            "path": self.path,
            "line": self.line,
            "col": self.col,
            "end_col": self.end_col,
            "id": self.id,
            "severity": self.severity,
            "message": self.message,
            "fix": self.fix,
            "match": self.match,
        }


@dataclass
class Block:
    """A run of prose. kind is prose, heading, list or table."""

    start: int
    end: int
    kind: str = "prose"


@dataclass
class Doc:
    original: str
    text: str  # same length as original; non-prose characters are spaces
    blocks: list[Block] = field(default_factory=list)
    _starts: list[int] = field(default_factory=list, repr=False)

    def __post_init__(self) -> None:
        starts = [0]
        for i, ch in enumerate(self.original):
            if ch == "\n":
                starts.append(i + 1)
        self._starts = starts

    def pos(self, offset: int) -> tuple[int, int]:
        """Return the 1-based line and column of a character offset."""
        line = bisect.bisect_right(self._starts, offset) - 1
        return line + 1, offset - self._starts[line] + 1

    def block_text(self, block: Block) -> str:
        return self.text[block.start : block.end]
