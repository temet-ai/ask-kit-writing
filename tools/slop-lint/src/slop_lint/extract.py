"""Turn a file into a Doc: the prose kept in place, everything else blanked.

Every extractor keeps the text the same length as the source, so an offset in the
masked text is an offset in the file. Blocks mark where one run of prose ends and
the next begins, so a rule never matches across a heading, a list item or a string.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

from .model import Block, Doc

MARKDOWN_SUFFIXES = {".md", ".mdx", ".markdown", ".txt", ""}
HTML_SUFFIXES = {".html", ".htm"}
CODE_SUFFIXES = {".ts", ".tsx", ".jsx", ".js", ".mjs"}
ALL_SUFFIXES = MARKDOWN_SUFFIXES | HTML_SUFFIXES | CODE_SUFFIXES - {""}


def kind_for(path: str, forced: str | None = None) -> str:
    if forced:
        return forced
    suffix = Path(path).suffix.lower()
    if suffix in HTML_SUFFIXES:
        return "html"
    if suffix in CODE_SUFFIXES:
        return "code"
    return "markdown"


_SHORT_QUOTE = re.compile(r"[\"“][^\"“”\n]{1,100}[\"”]")
MAX_QUOTE_WORDS = 8


def _mask_short_quotes(text: str) -> str:
    """Blank double-quoted spans of up to 8 words: a report may name a pattern in quotes."""

    def repl(m: re.Match) -> str:
        inner = m.group(0)[1:-1]
        return (
            re.sub(r"[^\n]", " ", m.group(0))
            if len(inner.split()) <= MAX_QUOTE_WORDS
            else m.group(0)
        )

    return _SHORT_QUOTE.sub(repl, text)


def extract(text: str, kind: str, skip_quotes: bool = True) -> Doc:
    """skip_quotes blanks blockquote lines and short double-quoted spans in markdown and HTML."""
    if kind == "code":
        return _extract_code(text)
    doc = (
        _extract_html(text) if kind == "html" else _extract_markdown(text, skip_quotes)
    )
    if skip_quotes:
        doc.text = _mask_short_quotes(doc.text)
    return doc


def _blank(match: re.Match) -> str:
    return re.sub(r"[^\n]", " ", match.group(0))


def _mask(buf: list[str], start: int, end: int) -> None:
    for i in range(start, end):
        if buf[i] != "\n":
            buf[i] = " "


# ---------------------------------------------------------------- markdown

_FENCE = re.compile(r"^\s{0,3}(```+|~~~+)")
_HEADING = re.compile(r"^(\s{0,3})(#{1,6})(\s+)")
_LIST = re.compile(r"^(\s*)([-*+]|\d+[.)])(\s+)")
_RULE = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")
_TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)*\|?\s*$")
_QUOTE = re.compile(r"^(\s*>[> ]*)")
_OFF = re.compile(r"^\s*<!--\s*slop-lint-off\s*-->")
_ON = re.compile(r"^\s*<!--\s*slop-lint-on\s*-->")


def _extract_markdown(src: str, skip_quotes: bool = True) -> Doc:
    buf = list(src)
    blocks: list[Block] = []
    lines = src.split("\n")
    offsets = []
    pos = 0
    for line in lines:
        offsets.append(pos)
        pos += len(line) + 1

    current: Block | None = None

    def close() -> None:
        nonlocal current
        if current is not None:
            current.end = _rstrip_end(buf, current.start, current.end)
            if current.end > current.start:
                blocks.append(current)
        current = None

    def open_block(kind: str, at: int) -> None:
        nonlocal current
        close()
        current = Block(at, at, kind)

    i = 0
    if lines and lines[0].strip() == "---":
        for j in range(1, len(lines)):
            if lines[j].strip() in ("---", "..."):
                _mask(buf, 0, offsets[j] + len(lines[j]))
                i = j + 1
                break
    fence: str | None = None
    off = False
    while i < len(lines):
        line = lines[i]
        s = offsets[i]
        e = s + len(line)
        i += 1
        if fence is not None:
            _mask(buf, s, e)
            m = _FENCE.match(line)
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
            continue
        m = _FENCE.match(line)
        if m:
            close()
            fence = m.group(1)
            _mask(buf, s, e)
            continue
        if off:
            _mask(buf, s, e)
            if _ON.match(line):
                off = False
            continue
        if _OFF.match(line):
            close()
            _mask(buf, s, e)
            off = True
            continue
        if not line.strip():
            close()
            continue
        if _RULE.match(line):
            close()
            _mask(buf, s, e)
            continue
        m = _HEADING.match(line)
        if m:
            open_block("heading", s + m.end())
            _mask(buf, s, s + m.end())
            trail = re.search(r"\s+#+\s*$", line)
            if trail:
                _mask(buf, s + trail.start(), e)
            assert current is not None
            current.end = e
            close()
            continue
        if line.lstrip().startswith("|"):
            if _TABLE_SEP.match(line):
                _mask(buf, s, e)
                continue
            if current is None or current.kind != "table":
                open_block("table", s)
            for k in range(s, e):
                if buf[k] == "|":
                    buf[k] = " "
            assert current is not None
            current.end = e
            continue
        m = _LIST.match(line)
        if m:
            open_block("list", s + m.end())
            _mask(buf, s, s + m.end())
            assert current is not None
            current.end = e
            continue
        m = _QUOTE.match(line)
        start_text = s
        if m and skip_quotes:
            close()
            _mask(buf, s, e)
            continue
        if m:
            _mask(buf, s, s + m.end())
            start_text = s + m.end()
            if current is None:
                open_block("prose", start_text)
        elif current is None:
            open_block("prose", s)
        assert current is not None
        current.end = e
        _ = start_text
    close()

    text = "".join(buf)
    text = _mask_inline(text)
    return Doc(src, text, blocks)


def _rstrip_end(buf: list[str], start: int, end: int) -> int:
    while end > start and buf[end - 1] in " \n\t":
        end -= 1
    return end


_INLINE_CODE = re.compile(r"(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.DOTALL)
_IMAGE = re.compile(r"!\[[^\]\n]*\]\([^)\n]*\)")
_LINK = re.compile(r"\[([^\]\n]*)\]\(([^)\n]*)\)")
_REF_LINK = re.compile(r"\]\[[^\]\n]*\]|^\s*\[[^\]\n]+\]:\s*\S+.*$", re.MULTILINE)
_URL = re.compile(r"<?https?://[^\s<>)\]]+>?")
_TAG = re.compile(r"</?[A-Za-z][^>\n]*>|<!--.*?-->", re.DOTALL)
_EMPH = re.compile(r"\*+|(?<![A-Za-z0-9])_+|_+(?![A-Za-z0-9])")


def _mask_inline(text: str) -> str:
    text = _INLINE_CODE.sub(_blank, text)
    text = _IMAGE.sub(_blank, text)

    def link(m: re.Match) -> str:
        label = m.group(1)
        return " " + label + " " * (len(m.group(0)) - len(label) - 1)

    text = _LINK.sub(link, text)
    text = _REF_LINK.sub(_blank, text)
    text = _URL.sub(_blank, text)
    text = _TAG.sub(_blank, text)
    text = _EMPH.sub(_blank, text)
    return text


# -------------------------------------------------------------------- html

_HTML_SKIP = re.compile(
    r"<!--.*?-->|<(script|style|svg|pre|code|template|noscript)\b[^>]*>.*?</\1\s*>",
    re.DOTALL | re.IGNORECASE,
)
_HTML_TAG = re.compile(r"<(/?)([A-Za-z][A-Za-z0-9-]*)\b[^>]*>")
_ENTITY = re.compile(r"&(?:#\d+|#x[0-9a-fA-F]+|[A-Za-z][A-Za-z0-9]*);")
_BREAK_TAGS = {
    "p", "div", "li", "ul", "ol", "tr", "td", "th", "table", "section", "article", "header",
    "footer", "main", "nav", "aside", "br", "blockquote", "button", "label", "title", "head",
    "body", "html", "form", "figure", "figcaption", "dt", "dd", "dl", "option", "summary",
    "h1", "h2", "h3", "h4", "h5", "h6",
}  # fmt: skip
_HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6", "title"}


def _extract_html(src: str) -> Doc:
    buf = list(src)
    for m in _HTML_SKIP.finditer(src):
        _mask(buf, m.start(), m.end())
    masked = "".join(buf)

    marks: list[tuple[int, int, str]] = []  # (start, end of tag, kind after it)
    kind_after = "prose"
    for m in _HTML_TAG.finditer(masked):
        name = m.group(2).lower()
        closing = bool(m.group(1))
        if name in _BREAK_TAGS:
            if closing:
                kind_after = "prose"
            elif name in _HEADING_TAGS:
                kind_after = "heading"
            elif name == "li":
                kind_after = "list"
            elif name in ("td", "th"):
                kind_after = "table"
            else:
                kind_after = "prose"
            marks.append((m.start(), m.end(), kind_after))
        _mask(buf, m.start(), m.end())
    text = "".join(buf)

    text = _ENTITY.sub(_decode_entity, text)

    blocks: list[Block] = []
    prev_end = 0
    kind = "prose"
    for start, end, next_kind in marks:
        _add_block(blocks, text, prev_end, start, kind)
        prev_end = end
        kind = next_kind
    _add_block(blocks, text, prev_end, len(text), kind)
    return Doc(src, text, blocks)


def _add_block(blocks: list[Block], text: str, start: int, end: int, kind: str) -> None:
    seg = text[start:end]
    if not seg.strip():
        return
    lead = len(seg) - len(seg.lstrip())
    blocks.append(Block(start + lead, start + len(seg.rstrip()), kind))


# -------------------------------------------------------------------- code

_CLASSISH_CONTEXT = re.compile(
    r"(?:className|class|id|key|href|src|htmlFor|type|variant|size|name|role|rel|target|method|action|"
    r"style|aria-[\w-]+|data-[\w-]+|animationDelay|background|import|from|require|cva|clsx|cn|twMerge)"
    r"\s*[=:(,]?\s*\{?\s*\(?\s*$"
)
_TITLE_CONTEXT = re.compile(
    r"\btitle\s*:\s*(?:\{\s*(?:absolute|default|template)\s*:\s*)?$"
)
_HEADING_OPEN = re.compile(r"<(?:h[1-6]|title)\b[^>]*>\s*$")
_TOKEN_CODEISH = re.compile(r"[-:\[\]/=_.]|^\d")


def _looks_like_copy(value: str, before: str) -> bool:
    toks = value.split()
    if len(toks) < 2:
        return False
    if not any(re.fullmatch(r"[A-Za-z]{3,}[.,;:!?]?", t) for t in toks):
        return False
    if _CLASSISH_CONTEXT.search(before[-60:]):
        return False
    codeish = sum(1 for t in toks if _TOKEN_CODEISH.search(t))
    return codeish * 2 < len(toks)


def _extract_code(src: str) -> Doc:
    n = len(src)
    spans: list[tuple[int, int, str]] = []
    code_mask = list(src)  # code with strings and comments blanked, for the JSX pass

    i = 0
    while i < n:
        c = src[i]
        nxt = src[i + 1] if i + 1 < n else ""
        if c == "/" and nxt == "/":
            j = src.find("\n", i)
            j = n if j == -1 else j
            _mask(code_mask, i, j)
            i = j
        elif c == "/" and nxt == "*":
            j = src.find("*/", i + 2)
            j = n if j == -1 else j + 2
            _mask(code_mask, i, j)
            i = j
        elif c in "\"'":
            j = i + 1
            while j < n and src[j] != c and src[j] != "\n":
                j += 2 if src[j] == "\\" else 1
            value = src[i + 1 : j]
            before = src[max(0, i - 80) : i]
            if _looks_like_copy(value, before):
                kind = "heading" if _TITLE_CONTEXT.search(before) else "prose"
                spans.append((i + 1, j, kind))
            _mask(code_mask, i, min(j + 1, n))
            i = j + 1
        elif c == "`":
            j = i + 1
            depth = 0
            seg_start = j
            parts: list[tuple[int, int]] = []
            while j < n:
                ch = src[j]
                if ch == "\\":
                    j += 2
                    continue
                if depth == 0 and ch == "`":
                    break
                if depth == 0 and ch == "$" and src[j : j + 2] == "${":
                    parts.append((seg_start, j))
                    depth = 1
                    j += 2
                    continue
                if depth and ch == "{":
                    depth += 1
                elif depth and ch == "}":
                    depth -= 1
                    if depth == 0:
                        seg_start = j + 1
                j += 1
            if depth == 0:
                parts.append((seg_start, j))
            before = src[max(0, i - 80) : i]
            for a, b in parts:
                if b > a and _looks_like_copy(src[a:b], before):
                    spans.append((a, b, "prose"))
            _mask(code_mask, i, min(j + 1, n))
            i = j + 1
        else:
            i += 1

    # JSX text: what sits between a tag's > and the next < or {.
    code = "".join(code_mask)
    for m in re.finditer(r">([^<>{}()=;]+)(?=[<{])", code):
        if m.start() > 0 and code[m.start() - 1] == "=":
            continue
        seg = m.group(1)
        if not re.search(r"[A-Za-z]{3,}", seg) or len(seg.split()) < 2:
            continue
        a, b = m.start(1), m.end(1)
        lead = len(seg) - len(seg.lstrip())
        a += lead
        b = a + len(seg.strip())
        kind = (
            "heading"
            if _HEADING_OPEN.search(code[max(0, m.start() - 160) : m.start() + 1])
            else "prose"
        )
        spans.append((a, b, kind))

    out = [" "] * n
    blocks: list[Block] = []
    for a, b, kind in sorted(spans):
        out[a:b] = src[a:b]
        blocks.append(Block(a, b, kind))
    text = _ENTITY.sub(_decode_entity, "".join(out))
    return Doc(src, text, blocks)


def _decode_entity(m: re.Match) -> str:
    decoded = html.unescape(m.group(0))
    if decoded == "\xa0":
        decoded = " "
    if decoded == m.group(0) or len(decoded) > len(m.group(0)):
        return " " * len(m.group(0))
    return decoded + " " * (len(m.group(0)) - len(decoded))
