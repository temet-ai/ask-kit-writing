"""slop-lint: find the patterns that make prose read as machine-written."""

from .cli import main
from .engine import lint_file, lint_text
from .model import Finding, UsageError
from .rules import Rule, load_rules

__all__ = [
    "Finding",
    "Rule",
    "UsageError",
    "lint_file",
    "lint_text",
    "load_rules",
    "main",
]
