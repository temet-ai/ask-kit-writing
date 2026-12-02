"""Small text helpers: words, sentences and content words."""

from __future__ import annotations

import re
from collections.abc import Iterator

WORD = re.compile(r"[A-Za-z][A-Za-z'’-]*")

ABBREVIATIONS = {
    "e.g",
    "i.e",
    "vs",
    "etc",
    "dr",
    "mr",
    "mrs",
    "ms",
    "approx",
    "no",
    "fig",
    "inc",
    "st",
    "cf",
}

STOPWORDS = frozenset(
    [
        "about",
        "above",
        "after",
        "again",
        "against",
        "all",
        "also",
        "and",
        "any",
        "are",
        "because",
        "been",
        "before",
        "being",
        "below",
        "between",
        "both",
        "but",
        "can",
        "cannot",
        "could",
        "did",
        "does",
        "doing",
        "down",
        "during",
        "each",
        "few",
        "for",
        "from",
        "further",
        "had",
        "has",
        "have",
        "having",
        "here",
        "how",
        "into",
        "its",
        "itself",
        "just",
        "more",
        "most",
        "much",
        "must",
        "not",
        "now",
        "off",
        "once",
        "only",
        "other",
        "our",
        "out",
        "over",
        "own",
        "same",
        "she",
        "should",
        "some",
        "such",
        "than",
        "that",
        "the",
        "their",
        "theirs",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "those",
        "through",
        "too",
        "under",
        "until",
        "very",
        "was",
        "were",
        "what",
        "when",
        "where",
        "which",
        "while",
        "who",
        "whom",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
        "yours",
    ]
)

_BOUNDARY = re.compile(r"""([.!?]+["')\]”’]*)(\s+)(?=["“'(\[]?[A-Z0-9])""")


def words(text: str) -> list[str]:
    return WORD.findall(text)


def sentences(text: str, base: int = 0) -> list[tuple[int, int, str]]:
    """Split text into sentences. Returns (start, end, text) with offsets shifted by base."""
    out: list[tuple[int, int, str]] = []
    start = 0
    for m in _BOUNDARY.finditer(text):
        end = m.end(1)
        before = text[start:end]
        last = re.findall(r"[A-Za-z.]+", before)
        last_word = last[-1].rstrip(".").lower() if last else ""
        if last_word in ABBREVIATIONS or len(last_word) == 1:
            continue
        out.append((base + start, base + end, before))
        start = m.end()
    tail = text[start:]
    if tail.strip():
        out.append((base + start, base + len(text), tail))
    cleaned: list[tuple[int, int, str]] = []
    for s, e, t in out:
        stripped = t.strip()
        if not stripped:
            continue
        lead = len(t) - len(t.lstrip())
        cleaned.append((s + lead, s + lead + len(stripped), stripped))
    return cleaned


def stem(word: str) -> str:
    w = word.lower().strip("'’-")
    for suffix in ("ing", "ed", "es", "s", "ly"):
        if w.endswith(suffix) and len(w) - len(suffix) >= 4:
            return w[: -len(suffix)]
    return w


def content_words(text: str) -> set[str]:
    return {stem(w) for w in words(text) if len(w) >= 4 and w.lower() not in STOPWORDS}


def iter_lines(text: str) -> Iterator[tuple[int, str]]:
    pos = 0
    for line in text.split("\n"):
        yield pos, line
        pos += len(line) + 1
