"""Reading different formats, ignores, output format and exit codes."""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from slop_lint import UsageError, lint_text

REPO = Path(__file__).resolve().parents[3]


def run(args, stdin=""):
    return subprocess.run(
        [sys.executable, "-c", "from slop_lint import main; main()", *args],
        check=False,
        input=stdin,
        capture_output=True,
        text=True,
    )


def ids(text, path="x.md", **kw):
    return {f.id for f in lint_text(text, path, use_config=False, **kw)}


# ---- markdown
def test_code_fence_and_inline_code_are_skipped():
    text = "Plain sentence here.\n\n```\nIt is not a wrapper, it is a runtime.\n```\n\nUse `honestly for now` as a key.\n"
    assert ids(text) == set()


def test_frontmatter_is_skipped():
    assert (
        ids(
            '---\nverdict: "honestly, for now, it is not X, it is Y"\n---\nThe cache holds 12 entries.\n'
        )
        == set()
    )


def test_link_target_is_skipped_but_link_text_is_read():
    assert ids("See [honest answers](https://example.com/for-now-honestly).") == {
        "P-STOCK-PHRASE"
    }


def test_off_on_region():
    text = "<!-- slop-lint-off -->\nHonestly, for now.\n<!-- slop-lint-on -->\nThe cache holds 12 entries.\n"
    assert ids(text) == set()


def test_line_and_column_point_at_the_match():
    f = lint_text("First line.\n\nIt works for now.\n", "x.md", use_config=False)
    assert [(x.line, x.col, x.id) for x in f] == [(3, 10, "P-HEDGE")]


# ---- html and tsx
def test_html_text_is_read_and_markup_is_not():
    html = '<html><body><script>var s = "for now";</script><p class="honestly">The cache holds 12 entries.</p><p>It works for now.</p></body></html>'
    assert ids(html, "x.html") == {"P-HEDGE"}


def test_html_heading_is_a_heading():
    assert "P-SLOGAN-HEADING" in ids("<h1>Meet the future of weather</h1>", "x.html")


def test_tsx_reads_jsx_text_and_string_literals_only():
    src = (
        'import x from "not just this module";\n'
        'const A = [["Spray", "calm and dry for the application"]];\n'
        "export default function P() {\n"
        "  // honestly, for now\n"
        '  return <div className="flex gap-4 items-center"><p>It works for now.</p>'
        '<p>{count > 3 ? "ok" : "no"}</p></div>;\n}\n'
    )
    found = lint_text(src, "x.tsx", use_config=False)
    assert [(f.line, f.id) for f in found] == [(5, "P-HEDGE")]


def test_tsx_string_with_slop_is_flagged():
    assert "P-MANAGED-FEELING" in ids(
        'const copy = "Plan with confidence and never worry about it";', "x.tsx"
    )


# ---- ignores
def test_file_ignore_needs_a_reason():
    with pytest.raises(UsageError):
        lint_text(
            "<!-- slop-lint-ignore P-HEDGE -->\nFor now.",
            "x.md",
            use_config=False,
        )


def test_file_ignore_with_reason():
    text = "<!-- slop-lint-ignore P-HEDGE -- quoting a rejected draft -->\nIt works for now. Honestly.\n"
    assert ids(text) == {"P-STOCK-PHRASE"}


def test_line_ignore_covers_its_line_and_the_next():
    text = "# slop-lint-ignore-line P-HEDGE -- the quoted text\nIt works for now.\nIt works for now.\n"
    f = lint_text(text, "x.txt", use_config=False)
    assert [x.line for x in f] == [3]


# ---- quotes: a report may name a pattern
def test_short_quoted_phrases_are_skipped():
    text = 'The hook caught "Honestly" and "worth noting" in the sample.\n'
    assert ids(text) == set()


def test_the_same_phrases_unquoted_still_fail():
    assert {"P-STOCK-PHRASE"} <= ids("Honestly, that is worth noting.\n")


def test_curly_quotes_are_skipped_too():
    assert ids("The sample used “not just X” as the example.\n") == set()


def test_a_long_quoted_sentence_is_read_normally():
    text = 'He wrote "honestly the second backend was much slower than the first one in every run".\n'
    assert "P-STOCK-PHRASE" in ids(text)


def test_blockquote_lines_are_skipped_unless_asked():
    text = "> Honestly, it is not just a tool, it is a runtime.\n\nThe cache holds 12 entries.\n"
    assert ids(text) == set()
    found = lint_text(text, "x.md", use_config=False, skip_quotes=False)
    assert {f.id for f in found} >= {"P-STOCK-PHRASE", "P-NOT-X-BUT-Y"}


def test_cli_check_quotes_flag():
    text = '"Honestly, worth noting"\n'
    assert run([], text).returncode == 0
    assert run(["--check-quotes"], text).returncode == 1


# ---- cli
def test_cli_output_format_and_exit_code():
    r = run(["--stdin-filename", "a.md"], "It works for now.\n")
    assert r.returncode == 1
    assert re.fullmatch(r"a\.md:1:10 P-HEDGE .+ \(fix: .+\)\n", r.stdout)


def test_cli_clean_input_exits_zero():
    r = run([], "The cache holds 12 entries.\n")
    assert (r.returncode, r.stdout) == (0, "")


def test_cli_json():
    r = run(["--json", "--stdin-filename", "a.md"], "It works for now.\n")
    data = json.loads(r.stdout)
    assert data[0]["id"] == "P-HEDGE" and data[0]["line"] == 1 and data[0]["fix"]


def test_cli_fail_on_error_ignores_warnings():
    r = run(["--fail-on", "error"], "This may potentially work.\n")
    assert r.returncode == 0 and "P-HEDGE" in r.stdout


def test_cli_bad_ignore_is_exit_two():
    r = run([], "<!-- slop-lint-ignore P-HEDGE -->\n")
    assert r.returncode == 2


def test_cli_list_rules():
    r = run(["--list-rules"])
    assert r.returncode == 0 and "P-TRIAD\terror" in r.stdout


# ---- plain prose written for other purposes must stay clean, so a new rule is tested on
# text that was never written as a bad example
@pytest.mark.parametrize("name", ["tools/slop-lint/README.md"])
def test_plain_repo_prose_has_no_findings(name):
    path = REPO / name
    assert lint_text(path.read_text(), str(path), use_config=False) == []
