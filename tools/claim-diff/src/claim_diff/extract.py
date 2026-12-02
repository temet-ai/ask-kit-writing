"""Split prose into claims and pull out the facts each one carries.

A claim is a clause: a sentence, or a part of one split at `;`, `:` or a comma
before `and`, `but`, `so` or `or`. Each claim keeps:

- content words, lower-cased and stemmed, without function words or light verbs;
- numbers with the unit that follows them (`15 days`, `37 %`, `a dozen` = 12);
- times (`every morning`, `at nine`, `by noon`, `00 UTC`, weekdays, months);
- qualifiers that narrow or widen a claim (`latest`, `only`, `every`, `not`);
- names (inline code, acronyms, capitalised words that do not start a sentence);
- whether the clause is an instruction (starts with an imperative or `don't`).

Everything is rule-based and deterministic. No model, no tagger.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

STOPWORDS = frozenset(
    [
        "a",
        "an",
        "the",
        "and",
        "or",
        "but",
        "nor",
        "so",
        "yet",
        "for",
        "of",
        "to",
        "in",
        "on",
        "at",
        "by",
        "with",
        "from",
        "into",
        "onto",
        "upon",
        "as",
        "than",
        "then",
        "that",
        "this",
        "these",
        "those",
        "there",
        "here",
        "it",
        "its",
        "it's",
        "itself",
        "they",
        "them",
        "their",
        "theirs",
        "we",
        "us",
        "our",
        "ours",
        "you",
        "your",
        "yours",
        "i",
        "me",
        "my",
        "mine",
        "he",
        "him",
        "his",
        "she",
        "her",
        "hers",
        "who",
        "whom",
        "whose",
        "which",
        "what",
        "when",
        "where",
        "why",
        "how",
        "if",
        "because",
        "while",
        "though",
        "although",
        "whether",
        "also",
        "just",
        "very",
        "really",
        "quite",
        "rather",
        "too",
        "about",
        "around",
        "over",
        "under",
        "above",
        "below",
        "up",
        "down",
        "out",
        "off",
        "again",
        "once",
        "both",
        "either",
        "neither",
        "any",
        "some",
        "such",
        "own",
        "s",
        "t",
        "can",
        "could",
        "will",
        "would",
        "shall",
        "should",
        "may",
        "might",
        "must",
        "am",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "have",
        "has",
        "had",
        "having",
        "do",
        "does",
        "did",
        "doing",
        "done",
        "get",
        "gets",
        "got",
        "getting",
        "make",
        "makes",
        "made",
        "making",
        "go",
        "goes",
        "went",
        "going",
        "gone",
        "use",
        "uses",
        "used",
        "using",
        "let",
        "lets",
        "put",
        "puts",
        "one's",
        "thing",
        "things",
        "way",
        "ways",
        "lot",
        "lots",
        "bit",
    ]
)

# Light verbs and auxiliaries carry no claim by themselves.
LIGHT = frozenset({"be", "have", "do", "get", "make", "go", "use", "let", "put"})

QUALIFIERS = {
    "latest": "latest",
    "newest": "latest",
    "only": "only",
    "just": None,  # too common in speech to count
    "all": "all",
    "every": "every",
    "each": "every",
    "always": "always",
    "never": "never",
    "not": "not",
    "no": "not",
    "none": "not",
    "without": "without",
    "first": "first",
    "last": "last",
    "most": "most",
    "least": "least",
    "per": "per",
    "before": "before",
    "after": "after",
    "until": "until",
    "daily": "daily",
    "weekly": "weekly",
    "hourly": "hourly",
}

NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
    "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90, "hundred": 100, "thousand": 1000,
    "dozen": 12, "half": 0.5, "twice": 2,
}  # fmt: skip

UNITS = {
    "%": "%", "percent": "%", "per cent": "%",
    "ms": "ms", "s": "s", "sec": "s", "second": "s", "minute": "min", "min": "min",
    "hour": "h", "hr": "h", "h": "h", "day": "day", "week": "week",
    "month": "month", "year": "year",
    "km": "km", "km/h": "km/h", "m": "m", "mm": "mm", "kb": "kb", "mb": "mb",
    "gb": "gb", "token": "token", "run": "run", "call": "call",
    "tool call": "call", "session": "session", "commit": "commit",
    "line": "line", "file": "file", "item": "item", "step": "step",
    "request": "request", "turn": "turn", "character": "character",
    "word": "word", "program": "program", "script": "script",
    "question": "question", "answer": "answer", "agent": "agent",
    "model": "model", "test": "test", "page": "page", "user": "user",
}  # fmt: skip

TIME_WORDS = (
    "morning|afternoon|evening|night|day|week|month|year|hour|minute|weekday|weekend"
)
WEEKDAYS = "monday|tuesday|wednesday|thursday|friday|saturday|sunday"
MONTHS = (
    "january|february|march|april|may|june|july|august|september|october"
    "|november|december"
)
CLOCK_WORDS = (
    "noon|midnight|midday|dawn|dusk|sunrise|sunset|tonight|today|tomorrow|yesterday"
)

TIME_RES = [
    re.compile(rf"\b(?:every|each)\s+(?:other\s+)?(?:{TIME_WORDS}|{WEEKDAYS})s?\b", re.IGNORECASE),
    re.compile(rf"\b(?:this|next|last)\s+(?:{TIME_WORDS}|{WEEKDAYS})\b", re.IGNORECASE),
    # Clock times first, so "at 06:30 UTC" and "06:30 UTC" read the same.
    re.compile(r"\b\d{1,2}(?::\d\d)?\s*(?:am|pm|utc|gmt|sast)\b", re.IGNORECASE),
    re.compile(r"\b\d{1,2}:\d\d\b"),
    re.compile(r"\b(?:at|by|before|after|until)\s+(?:"
               r"one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
               rf"{CLOCK_WORDS})\b", re.IGNORECASE),
    re.compile(rf"\b(?:{CLOCK_WORDS})\b", re.IGNORECASE),
    re.compile(rf"\b(?:{WEEKDAYS})\b", re.IGNORECASE),
    re.compile(rf"\b(?:\d{{1,2}}(?:st|nd|rd|th)?\s+(?:{MONTHS})|(?:{MONTHS})\s+\d{{1,2}}(?:st|nd|rd|th)?)\b", re.IGNORECASE),
    re.compile(r"\bthe\s+\d{1,2}(?:st|nd|rd|th)\b", re.IGNORECASE),
    re.compile(r"\b(?:daily|hourly|nightly|weekly|monthly)\b", re.IGNORECASE),
]  # fmt: skip

IMPERATIVE_START = re.compile(
    r"^\s*(?:please\s+)?(?:don'?t|do not|never|always|avoid|check|make sure|"
    r"ensure|remember|rely|trust|verify|run|use|try|keep|stop|start|read|"
    r"write|set|add|remove|install|open|click|enter|draw|pick|choose|"
    r"consider|note|see|treat|ask|tell|give|send|save)\b",
    re.IGNORECASE,
)

IRREGULAR = {
    "ran": "run", "running": "run", "runs": "run",
    "wrote": "write", "written": "write", "writes": "write", "writing": "write",
    "gave": "give", "given": "give", "shown": "show", "showed": "show",
    "took": "take", "taken": "take", "knew": "know", "known": "know",
    "found": "find", "told": "tell", "said": "say", "says": "say",
    "sent": "send", "built": "build", "kept": "keep", "left": "leave",
    "read": "read", "led": "lead", "lost": "lose", "brought": "bring",
    "thought": "think", "bought": "buy", "chose": "choose", "chosen": "choose",
    "children": "child", "people": "person", "data": "data",
    "its": "it", "isn't": "not", "aren't": "not", "don't": "not",
    "doesn't": "not", "didn't": "not", "won't": "not", "can't": "not",
    "cannot": "not", "wasn't": "not", "weren't": "not", "never": "never",
}  # fmt: skip

WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9'/-]*|\d+(?:[.,]\d+)?%?|%")
NUM_RE = re.compile(r"^\d+(?:[.,]\d+)?%?$")


def stem(word: str) -> str:
    """Reduce a word to a rough stem, enough to match inflections.

    `measure`, `measured` and `measuring` all become `measur`. Stems are only
    compared with each other; findings show the word as written.
    """
    w = word.lower().strip("'")
    w = w.removesuffix("'s")
    w = IRREGULAR.get(w, w)
    if len(w) <= 3:
        return w
    w = _strip_suffix(w)
    if len(w) > 3 and w.endswith("e"):
        w = w[:-1]
    return w


def _strip_suffix(w: str) -> str:
    for suffix, repl in (("ies", "y"), ("sses", "ss"), ("ied", "y")):
        if w.endswith(suffix) and len(w) > len(suffix) + 1:
            return w[: -len(suffix)] + repl
    if w.endswith("ing") and len(w) > 5:
        return _undouble(w[:-3])
    if w.endswith("ed") and len(w) > 4:
        return _undouble(w[:-2])
    if w.endswith("ly") and len(w) > 5:
        return w[:-2]
    if (w.endswith("es") and w[-3] in "sxz") or w.endswith(("ches", "shes")):
        return w[:-2]
    if w.endswith("s") and not w.endswith(("ss", "us", "is")):
        return w[:-1]
    return w


def _undouble(w: str) -> str:
    if len(w) >= 3 and w[-1] == w[-2] and w[-1] not in "lsz":
        return w[:-1]
    return w


LIGHT_STEMS = frozenset(stem(w) for w in LIGHT) | LIGHT


def _canon_unit(token: str) -> str | None:
    t = token.lower()
    for cand in (t, t.removesuffix("s")):
        if cand in UNITS:
            return UNITS[cand]
    return None


def _to_number(token: str) -> float | None:
    t = token.lower().rstrip("%")
    if NUM_RE.match(token):
        return (
            float(t.replace(",", ""))
            if "," in t and len(t.split(",")[-1]) == 3
            else float(t.replace(",", "."))
        )
    return NUMBER_WORDS.get(t)


@dataclass
class Claim:
    """One clause and the facts it carries."""

    source: str  # "original", "rewrite" or "context"
    index: int  # 1-based clause number within its text
    text: str
    words: frozenset[str] = field(default_factory=frozenset)
    surface: dict[str, str] = field(default_factory=dict)  # stem -> word as written
    numbers: tuple[tuple[float, str | None], ...] = ()
    times: tuple[str, ...] = ()
    qualifiers: tuple[str, ...] = ()
    names: tuple[str, ...] = ()
    instruction: bool = False

    @property
    def label(self) -> str:
        return f"{self.source}:{self.index}"


_FRONTMATTER = re.compile(r"\A---\n.*?\n---\n", re.DOTALL)
_FENCE = re.compile(r"^```.*?^```[^\n]*$", re.DOTALL | re.MULTILINE)
_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)


def clean_markdown(text: str) -> str:
    """Strip markup that is not prose, keeping inline code and link text."""
    text = _FRONTMATTER.sub("", text)
    text = _HTML_COMMENT.sub("", text)
    text = _FENCE.sub("", text)
    text = _LINK.sub(r"\1", text)
    lines = []
    for line in text.splitlines():
        s = line.strip()
        if re.fullmatch(r"\|?\s*:?-{3,}.*", s) or re.fullmatch(r"-{3,}|\*{3,}", s):
            continue  # table rule or horizontal rule
        s = re.sub(r"^#{1,6}\s+", "", s)
        s = re.sub(r"^(?:[-*+]|\d+[.)])\s+", "", s)
        s = re.sub(r"^>\s?", "", s)
        s = s.replace("**", "").replace("__", "")
        if s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            s = ". ".join(c for c in cells if c)
        lines.append(s)
    return "\n".join(lines)


_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[`\"'(A-Za-z0-9])|\n+")
_CLAUSE_SPLIT = re.compile(r"\s*;\s*|:\s+|,\s+(?=(?:and|but|so|or|while|whereas)\s)")


def split_clauses(text: str) -> list[str]:
    out: list[str] = []
    for sent in _SENT_SPLIT.split(clean_markdown(text)):
        sent = sent.strip()
        if not sent:
            continue
        for clause in _CLAUSE_SPLIT.split(sent):
            clause = re.sub(
                r"^(?:and|but|so|or|while|whereas)\s+",
                "",
                clause.strip(),
                flags=re.IGNORECASE,
            )
            if clause:
                out.append(clause)
    return out


def _names(clause: str) -> list[str]:
    names = [m.lower() for m in re.findall(r"`([^`]+)`", clause)]
    plain = re.sub(r"`[^`]+`", " ", clause)
    tokens = re.findall(r"[A-Za-z][A-Za-z0-9.-]*", plain)
    for i, tok in enumerate(tokens):
        tok = tok.rstrip(".-")
        if (
            len(tok) >= 2
            and tok.isupper()
            or (
                i > 0
                and tok[:1].isupper()
                and tok.lower() not in STOPWORDS
                and tok.lower() != "i"
            )
            or re.search(r"[a-z][A-Z]", tok)
        ):
            names.append(tok.lower())
    return names


def make_claim(source: str, index: int, clause: str) -> Claim:
    times = []
    masked = clause
    for rx in TIME_RES:
        for m in rx.finditer(masked):
            t = re.sub(r"\s+", " ", m.group(0).lower())
            t = re.sub(r"^each\b", "every", t)
            t = re.sub(r"s$", "", t) if t.startswith("every") else t
            times.append(t)
        masked = rx.sub(" ", masked)

    masked = re.sub(r"\b(?:each other|one another)\b", " ", masked, flags=re.IGNORECASE)
    tokens = WORD_RE.findall(masked.replace("`", " "))
    numbers: list[tuple[float, str | None]] = []
    words: dict[str, str] = {}
    quals: list[str] = []
    for i, tok in enumerate(tokens):
        low = tok.lower()
        if low in IRREGULAR and IRREGULAR[low] in ("not", "never"):
            quals.append(IRREGULAR[low])
            continue
        num = _to_number(tok)
        if num is not None and not (
            low == "one"
            and i + 1 < len(tokens)
            and tokens[i + 1].lower() in ("of", "another")
        ):
            unit = "%" if tok.endswith("%") else None
            if unit is None and i + 1 < len(tokens):
                nxt = tokens[i + 1]
                pair = f"{nxt} {tokens[i + 2]}" if i + 2 < len(tokens) else ""
                unit = _canon_unit(pair) or _canon_unit(nxt)
            numbers.append((num, unit))
            continue
        if low in QUALIFIERS:
            if QUALIFIERS[low]:
                quals.append(QUALIFIERS[low])
            continue
        if low in STOPWORDS or low == "%":
            continue
        s = stem(low)
        if s in LIGHT_STEMS or s in STOPWORDS or len(s) < 2:
            continue
        words.setdefault(s, low)

    return Claim(
        source=source,
        index=index,
        text=clause,
        words=frozenset(words),
        surface=words,
        numbers=tuple(numbers),
        times=tuple(times),
        qualifiers=tuple(quals),
        names=tuple(dict.fromkeys(_names(clause))),
        instruction=_is_instruction(clause),
    )


def _is_instruction(clause: str) -> bool:
    """An imperative start, unless the next word reads as a verb (`ask runs`)."""
    m = IMPERATIVE_START.match(clause)
    if not m:
        return False
    nxt = re.match(r"\s*([A-Za-z']+)", clause[m.end() :])
    if nxt and not m.group(0).lower().startswith(
        ("don", "do not", "never", "always", "please")
    ):
        word = nxt.group(1).lower()
        if word.endswith("s") and not word.endswith("ss") and word not in STOPWORDS:
            return False
    return True


def extract_claims(text: str, source: str = "text") -> list[Claim]:
    """Return the clauses of `text` that carry at least one fact."""
    claims = []
    for clause in split_clauses(text):
        c = make_claim(source, len(claims) + 1, clause)
        if c.words or c.numbers or c.times or c.names:
            claims.append(c)
    return claims
