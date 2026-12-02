"""Build the prompt a caller passes to a model for the cases the heuristic leaves open."""

from __future__ import annotations

from .diff import Diff

HEADER = """\
You check a rewrite against its original for added and dropped claims. You do not
judge style. A claim is anything the reader could act on or repeat: who does what,
a number, a time, a unit, a name, a limit, an instruction, a relation between two
things.

- ADDED: the rewrite states it, and neither the original nor the context states it
  or plainly implies it. A subject, owner, cause or qualifier the original left
  unsaid counts as added.
- DROPPED: the original states it and the rewrite does not. A line that only sells,
  reassures or repeats an earlier line is not a claim; mark it CUT.
- SUPPORTED / KEPT: the claim is there, in any words.

Answer one line per numbered item, in this form and nothing else:

<n>. <ADDED | SUPPORTED | DROPPED | KEPT | CUT>: <the source sentence that supports
it or the reason, in at most 20 words>
"""


def build_prompt(diff: Diff, original: str, rewrite: str, context: str = "") -> str:
    parts = [HEADER, "## Original\n", original.strip(), ""]
    if context.strip():
        parts += ["## Context\n", context.strip(), ""]
    parts += ["## Rewrite\n", rewrite.strip(), "", "## Items to decide\n"]
    items = diff.unsure
    if not items:
        parts.append(
            "1. The heuristic found nothing it could not decide. List any claim the rewrite added or dropped, "
            "one per line in the same form, or answer `1. KEPT: nothing added or dropped`."
        )
    for n, f in enumerate(items, 1):
        side = "rewrite" if f.kind == "added" else "original"
        question = (
            "Is it supported?" if f.kind == "added" else "Does the rewrite keep it?"
        )
        detail = f" ({', '.join(f.detail)})" if f.detail else ""
        text = f.text.rstrip(".")
        parts.append(
            f'{n}. In the {side}: "{text}". Heuristic: {f.reason}{detail}. {question}'
        )
    return "\n".join(parts) + "\n"
