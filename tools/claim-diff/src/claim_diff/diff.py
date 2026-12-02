"""Compare the claims of a rewrite with those of the original and any context.

Two kinds of finding:

- `added`: a rewrite claim with no support in the original or the context.
- `dropped`: an original claim, or a fact in one, that the rewrite does not keep.

Each finding is `certain` (the heuristic is sure) or `unsure` (a model or a person
has to decide; `--judge` prints the prompt for these).

Rules, in order:

- A number, time, qualifier or name in the rewrite that the sources do not hold
  (or hold fewer times) is added, certain. The same in reverse is dropped, certain,
  except a dropped `not` or `without`, which is unsure, since removing a contrast
  formula drops one on purpose.
- A rewrite clause with two or more content words found nowhere in the sources is
  added, certain. With one such word it is unsure.
- A rewrite clause whose words are all in the sources, but not in any one source
  clause, is unsure when more than half its words come from elsewhere: it may join
  two facts into a relation the original never stated.
- An instruction (an imperative clause) in the rewrite is added, certain, when its
  closest source clause is not an instruction.
- An original clause that keeps under a third of its content words in the rewrite
  is dropped, unsure: it may be a pitch line the review said to cut, or a claim lost.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass, field

from .extract import Claim, extract_claims


@dataclass
class Finding:
    kind: str  # "added" or "dropped"
    certainty: str  # "certain" or "unsure"
    where: str  # "rewrite:3", "original:2"
    text: str  # the clause
    reason: str  # what was added or lost
    detail: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Diff:
    original: list[Claim]
    rewrite: list[Claim]
    context: list[Claim]
    findings: list[Finding]

    @property
    def certain(self) -> list[Finding]:
        return [f for f in self.findings if f.certainty == "certain"]

    @property
    def unsure(self) -> list[Finding]:
        return [f for f in self.findings if f.certainty == "unsure"]


def _fmt_num(value: float) -> str:
    return str(int(value)) if value == int(value) else str(value)


def _best(claim: Claim, pool: list[Claim]) -> Claim | None:
    best, score = None, -1
    for c in pool:
        s = len(claim.words & c.words) + len(set(claim.numbers) & set(c.numbers))
        if s > score:
            best, score = c, s
    return best


def _counts(claims: list[Claim], attr: str) -> Counter:
    out: Counter = Counter()
    for c in claims:
        for item in getattr(c, attr):
            out[item[0] if attr == "numbers" else item] += 1
    return out


def _fact_diff(
    src: list[Claim], dst: list[Claim], attr: str
) -> list[tuple[Claim, str]]:
    """Facts of type `attr` in `src` that `dst` never states, each with its first clause.

    Presence, not count: a number said twice in the original and once in the
    rewrite is kept.
    """
    other = _counts(dst, attr)
    out, seen = [], set()
    for c in src:
        for item in getattr(c, attr):
            key = item[0] if attr == "numbers" else item
            if key in seen or other[key]:
                continue
            seen.add(key)
            label = (
                (_fmt_num(item[0]) + (f" {item[1]}" if item[1] else ""))
                if attr == "numbers"
                else key
            )
            out.append((c, label))
    return out


def _surface(c: Claim, stems) -> list[str]:
    return sorted(c.surface.get(s, s) for s in stems)


def _names_missing(src: list[Claim], dst_text: str) -> list[tuple[Claim, str]]:
    low = dst_text.lower()
    out = []
    for c in src:
        for n in c.names:
            if n not in low:
                out.append((c, n))
    return out


FACT_LABELS = {"numbers": "number", "times": "time", "qualifiers": "qualifier"}
SOFT_QUALIFIERS = {"not", "without"}


def diff_texts(original: str, rewrite: str, context: str = "") -> Diff:
    orig = extract_claims(original, "original")
    new = extract_claims(rewrite, "rewrite")
    ctx = extract_claims(context, "context") if context else []
    sources = orig + ctx
    source_text = original + "\n" + context
    findings: list[Finding] = []

    # Hard facts: numbers, times, qualifiers, names.
    for attr, label in FACT_LABELS.items():
        for c, fact in _fact_diff(new, sources, attr):
            findings.append(
                Finding("added", "certain", c.label, c.text, f"new {label}", [fact])
            )
        for c, fact in _fact_diff(orig, new, attr):
            soft = attr == "qualifiers" and fact in SOFT_QUALIFIERS
            findings.append(
                Finding(
                    "dropped",
                    "unsure" if soft else "certain",
                    c.label,
                    c.text,
                    f"lost {label}",
                    [fact],
                )
            )
    for c, name in _names_missing(new, source_text):
        if name not in {w for s in sources for w in s.words}:
            findings.append(
                Finding("added", "certain", c.label, c.text, "new name", [name])
            )
    for c, name in _names_missing(orig, rewrite):
        findings.append(
            Finding("dropped", "certain", c.label, c.text, "lost name", [name])
        )

    # Content words of each rewrite clause.
    source_words = {w for s in sources for w in s.words}
    for c in new:
        unknown = _surface(c, c.words - source_words)
        best = _best(c, sources)
        if len(unknown) >= 2:
            findings.append(
                Finding("added", "certain", c.label, c.text, "new words", unknown)
            )
        elif len(unknown) == 1:
            findings.append(
                Finding("added", "unsure", c.label, c.text, "one new word", unknown)
            )
        elif best is not None and len(c.words) >= 3:
            elsewhere = _surface(c, c.words - best.words)
            if len(elsewhere) * 2 > len(c.words):
                findings.append(
                    Finding(
                        "added",
                        "unsure",
                        c.label,
                        c.text,
                        "joins words from separate clauses",
                        elsewhere,
                    )
                )
        if c.instruction and (best is None or not best.instruction):
            findings.append(
                Finding("added", "certain", c.label, c.text, "new instruction", [])
            )

    # Content words of each original clause.
    rewrite_words = {w for c in new for w in c.words}
    for c in orig:
        if len(c.words) < 2:
            continue
        kept = c.words & rewrite_words
        if len(kept) * 3 < len(c.words):
            lost = _surface(c, c.words - rewrite_words)
            findings.append(
                Finding(
                    "dropped", "unsure", c.label, c.text, "clause mostly gone", lost
                )
            )

    findings.sort(
        key=lambda f: (
            f.kind,
            f.certainty,
            f.where.split(":")[0],
            int(f.where.split(":")[1]),
        )
    )
    return Diff(orig, new, ctx, _dedupe(findings))


def _dedupe(findings: list[Finding]) -> list[Finding]:
    seen, out = set(), []
    for f in findings:
        key = (f.kind, f.where, f.reason, tuple(f.detail))
        if key not in seen:
            seen.add(key)
            out.append(f)
    return out
