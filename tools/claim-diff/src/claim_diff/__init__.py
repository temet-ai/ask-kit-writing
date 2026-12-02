"""claim-diff: report claims a rewrite added or dropped, compared with the original."""

from .cli import main
from .diff import Diff, Finding, diff_texts
from .extract import Claim, extract_claims

__all__ = ["Claim", "Diff", "Finding", "diff_texts", "extract_claims", "main"]
