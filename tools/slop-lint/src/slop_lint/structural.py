"""Structural checks: patterns that live in the shape of a paragraph, not in a phrase.

Each check takes the Doc, the Rule and a Block and yields Hit objects. A check
reads its settings from rule.params, so the thresholds sit in rules.yaml.
"""

from __future__ import annotations

import re
import statistics
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field

from .model import Block, Doc
from .textutil import content_words, sentences, words


@dataclass
class Hit:
    start: int
    end: int
    vars: dict[str, object] = field(default_factory=dict)


Check = Callable[[Doc, "object", Block], Iterator[Hit]]
CHECKS: dict[str, Check] = {}


def check(name: str) -> Callable[[Check], Check]:
    def register(fn: Check) -> Check:
        CHECKS[name] = fn
        return fn

    return register


def _prose_sentences(doc: Doc, block: Block) -> list[tuple[int, int, str]]:
    return sentences(doc.block_text(block), block.start)


def _wc(sentence: str) -> int:
    return len(words(sentence))


@check("uniform_rhythm")
def uniform_rhythm(doc: Doc, rule, block: Block) -> Iterator[Hit]:
    if block.kind != "prose":
        return
    p = rule.params
    sents = [
        s for s in _prose_sentences(doc, block) if _wc(s[2]) >= p.get("min_words", 4)
    ]
    n = len(sents)
    if n < p.get("min_sentences", 3):
        return
    lengths = [_wc(s[2]) for s in sents]
    mean = statistics.fmean(lengths)
    cv = statistics.pstdev(lengths) / mean if mean else 1.0
    limit = p.get("cv_limit_4", 0.25) if n >= 4 else p.get("cv_limit_3", 0.15)
    if cv < limit:
        yield Hit(
            sents[0][0],
            sents[-1][1],
            {"n": n, "mean": round(mean, 1), "cv": round(cv, 2)},
        )


@check("abstract_density")
def abstract_density(doc: Doc, rule, block: Block) -> Iterator[Hit]:
    if block.kind == "heading":
        return
    p = rule.params
    vocabulary = rule.wordset
    text = doc.block_text(block)
    found = [
        m
        for m in re.finditer(r"[A-Za-z][A-Za-z'’-]*", text)
        if m.group(0).lower() in vocabulary
    ]
    total = len(words(text))
    if not found or total == 0:
        return
    density = len(found) / total
    if len(found) >= p.get("min_hits", 2) and (
        density >= p.get("density", 0.06) or len(found) >= p.get("hard_hits", 4)
    ):
        first = found[0]
        listed = ", ".join(dict.fromkeys(m.group(0).lower() for m in found))
        yield Hit(
            block.start + first.start(),
            block.start + found[-1].end(),
            {"n": len(found), "words": total, "list": listed},
        )


@check("repeat_content")
def repeat_content(doc: Doc, rule, block: Block) -> Iterator[Hit]:
    if block.kind != "prose":
        return
    p = rule.params
    sents = _prose_sentences(doc, block)
    sets = [content_words(s[2]) for s in sents]
    min_shared = p.get("min_shared", 3)
    ratio = p.get("ratio", 0.5)

    def similar(a: set[str], b: set[str]) -> set[str] | None:
        shared = a & b
        if (
            len(shared) >= min_shared
            and len(shared) / max(1, min(len(a), len(b))) >= ratio
        ):
            return shared
        return None

    reported: set[int] = set()
    for i in range(1, len(sents)):
        shared = similar(sets[i - 1], sets[i])
        if shared:
            reported.add(i)
            yield Hit(sents[i][0], sents[i][1], {"shared": ", ".join(sorted(shared))})
    if len(sents) >= 3 and (len(sents) - 1) not in reported:
        shared = similar(sets[0], sets[-1])
        if shared:
            yield Hit(sents[-1][0], sents[-1][1], {"shared": ", ".join(sorted(shared))})


_NEGATED_SHORT = re.compile(
    r"^(?:they|it|we|you|that|this|there|he|she|nothing|none|no one|nobody)\b.*\b(?:not|never|n[’']t|nothing|none)\b",
    re.IGNORECASE,
)


@check("short_punch")
def short_punch(doc: Doc, rule, block: Block) -> Iterator[Hit]:
    if block.kind != "prose":
        return
    p = rule.params
    sents = _prose_sentences(doc, block)
    for i in range(1, len(sents)):
        s = sents[i]
        wc = _wc(s[2])
        if (
            wc == 0
            or wc > p.get("max_words", 4)
            or not s[2].rstrip().endswith((".", "!"))
        ):
            continue
        prev_wc = _wc(sents[i - 1][2])
        last = i == len(sents) - 1
        negated = bool(_NEGATED_SHORT.match(s[2]))
        if (prev_wc >= p.get("after_words", 10) and last) or (negated and prev_wc >= 6):
            yield Hit(s[0], s[1], {"words": wc})


@check("hypophora")
def hypophora(doc: Doc, rule, block: Block) -> Iterator[Hit]:
    if block.kind == "heading":
        return
    p = rule.params
    sents = _prose_sentences(doc, block)
    for i in range(len(sents) - 1):
        s = sents[i]
        text = s[2].rstrip()
        if text.endswith("?") and 1 <= _wc(text) <= p.get("max_words", 7):
            yield Hit(s[0], sents[i + 1][1], {"question": text})


@check("colon_clause")
def colon_clause(doc: Doc, rule, block: Block) -> Iterator[Hit]:
    if block.kind in ("heading", "table", "list"):
        return
    p = rule.params
    for s, e, t in _prose_sentences(doc, block):
        if (
            t.count(":") != 1
            or re.search(r":\s*(?://|\d)", t)
            or re.search(r"\d:\d", t)
        ):
            continue
        left, right = t.split(":", 1)
        if right.lstrip().startswith(('"', "“", "'", "`")) or right.count(",") >= 2:
            continue  # a lead-in to a list of quoted or listed items
        lw, rw = _wc(left), _wc(right)
        if (
            lw >= p.get("min_left", 4)
            and 1 <= rw <= p.get("max_right", 8)
            and right.strip().endswith((".", "!"))
        ):
            yield Hit(s + len(left), s + len(left) + 1, {"left": lw, "right": rw})


_SMALL = {
    "a",
    "an",
    "the",
    "and",
    "or",
    "of",
    "to",
    "in",
    "on",
    "for",
    "at",
    "by",
    "with",
    "from",
    "is",
    "as",
    "vs",
}


@check("headline_shape")
def headline_shape(doc: Doc, rule, block: Block) -> Iterator[Hit]:
    if block.kind != "heading":
        return
    p = rule.params
    text = doc.block_text(block).strip()
    start = block.start + (
        len(doc.block_text(block)) - len(doc.block_text(block).lstrip())
    )
    ws = text.split()
    if ":" in text:
        return  # "Label: what it covers" is a label heading
    parts = [x for x in re.split(r"\s*(?:,|;|—|(?<=\w{3})\.\s)\s*", text) if x]
    if len(parts) >= 2 and all(len(x.split()) >= 2 for x in parts):
        yield Hit(start, start + len(text), {"why": "two parallel halves"})
        return
    caps = [w for w in ws if w.lower() not in _SMALL and w[0].isalpha()]
    if (
        len(ws) >= p.get("title_case_words", 4)
        and caps
        and all(w[0].isupper() for w in caps)
    ):
        yield Hit(start, start + len(text), {"why": "title case"})


_ABSTRACT_SUFFIX = (
    "ity", "ness", "tion", "sion", "ment", "ance", "ence", "ive", "ous", "ful", "able", "ible", "less", "ier",
)  # fmt: skip


def _abstractish(word: str, vocabulary: frozenset[str]) -> bool:
    w = word.lower()
    return w in vocabulary or (len(w) > 5 and w.endswith(_ABSTRACT_SUFFIX))


_TRIAD = re.compile(
    r"\b([A-Za-z][\w'’-]*(?: [A-Za-z][\w'’-]*)?), ([A-Za-z][\w'’-]*(?: [A-Za-z][\w'’-]*)?),? (?:and|or) "
    r"([A-Za-z][\w'’-]*(?: [A-Za-z][\w'’-]*)?)\b"
)


@check("triad")
def triad(doc: Doc, rule, block: Block) -> Iterator[Hit]:
    if block.kind == "table":
        return
    vocabulary = rule.wordset
    text = doc.block_text(block)
    for m in _TRIAD.finditer(text):
        items = [m.group(1), m.group(2), m.group(3)]
        if any(re.search(r"\w[A-Z]", it) for it in items):
            continue  # identifiers such as P-HEDGE, not a list of qualities
        heads = [it.split()[-1] for it in items]
        score = sum(_abstractish(h, vocabulary) for h in heads)
        if all(" " not in it for it in items):
            score = sum(_abstractish(it, vocabulary) for it in items)
        # In a short standalone line (a tagline, a card caption) any series of three is the
        # rhythm the rules reject, whatever the nouns are. In running prose it needs abstract items.
        short = block.kind in ("prose", "heading") and len(
            words(text)
        ) <= rule.params.get("short_block_words", 0)
        if score >= 2 or short:
            yield Hit(
                block.start + m.start(),
                block.start + m.end(),
                {"items": " / ".join(items)},
            )


@check("standalone_headline")
def standalone_headline(doc: Doc, rule, block: Block) -> Iterator[Hit]:
    if block.kind != "prose":
        return
    text = doc.block_text(block).strip()
    if "\n" in text or text.endswith((".", "!", "?", ":")):
        return
    if not text or len(text.split()) > rule.params.get("max_words", 10):
        return
    parts = [x for x in re.split(r"\s*(?:,|;|—)\s*", text) if x]
    if len(parts) >= 2 and all(len(x.split()) >= 2 for x in parts):
        start = block.start + (
            len(doc.block_text(block)) - len(doc.block_text(block).lstrip())
        )
        yield Hit(start, start + len(text))
