"""claim-diff tests. The four named cases are failures a rewriter made on real drafts: an added
instruction, an added relation, an added framing and a dropped time."""

from __future__ import annotations

import json

import pytest

from claim_diff import diff_texts, extract_claims, main
from claim_diff.extract import stem

# A caveat with no measured failure behind it.
R017 = (
    "**The answer is a summary you trust.** A wrong kit answer arrives looking just as sure "
    "as a right one. The benchmarks catch this per kit, not per answer."
)
# A sentence built to be quoted.
R018 = "One program does what would otherwise be a dozen tool calls, and only what it prints goes back to the model."
# A figure caption.
R020 = "Four tool calls, or one program"
# Landing copy.
R002 = (
    "Draw a farm block, a building site or a route, and tell the app what the job needs from the "
    "weather. Every morning it checks your rules against the latest ECMWF ensemble forecast and "
    "shows how likely each day is to suit the work."
)


def certain(diff, kind):
    return [f for f in diff.certain if f.kind == kind]


def details(findings):
    return {d for f in findings for d in f.detail} | {f.reason for f in findings}


# The rewriter failures.


def test_r017_added_instruction_is_caught():
    rewrite = (
        "A wrong kit answer arrives looking as sure as a right one. The benchmarks catch this per kit, "
        "not per answer. Don't rely on a kit's answer without checking it."
    )
    added = certain(diff_texts(R017, rewrite), "added")
    assert "new instruction" in details(added)
    assert {"rely", "checking"} <= details(added)
    assert all("rely" in f.text for f in added)


def test_r018_ask_runs_one_program_is_caught():
    rewrite = "ask runs one program. The program makes a dozen tool calls, and only what it prints goes back to the model."
    added = certain(diff_texts(R018, rewrite), "added")
    assert [f.text for f in added] == ["ask runs one program."]
    assert "ask" in details(added)


def test_r018_with_context_naming_ask_is_still_not_supported():
    context = "ask-kit gives your coding agent one tool, `ask`. It answers about your past sessions."
    rewrite = "ask runs one program. The program makes a dozen tool calls."
    d = diff_texts(R018, rewrite, context)
    flagged = [
        f for f in d.findings if f.kind == "added" and f.text == "ask runs one program."
    ]
    assert flagged, "the relation between ask and the program is in no source sentence"


def test_r020_same_task_is_caught():
    added = certain(
        diff_texts(
            R020, "The same task done with four tool calls and with one program"
        ),
        "added",
    )
    assert {"same", "task"} <= details(added)


def test_r002_dropped_every_morning_is_caught():
    rewrite = (
        "Draw a farm block, a building site or a route, and set the weather rules the job needs. The app "
        "checks your rules against the ECMWF ensemble forecast and shows how likely each day is to suit the work."
    )
    dropped = certain(diff_texts(R002, rewrite), "dropped")
    assert "every morning" in details(dropped)
    assert "latest" in details(dropped)


def test_r002_rewrite_that_keeps_the_time_passes():
    rewrite = (
        "Draw a farm block, a building site or a route, and set the weather rules the job needs. Every "
        "morning the app checks your rules against the latest ECMWF ensemble forecast and shows how likely "
        "each day is to suit the work."
    )
    assert diff_texts(R002, rewrite).certain == []


def test_each_morning_matches_every_morning():
    d = diff_texts("Each morning it reads 51 runs.", "Every morning it reads 51 runs.")
    assert d.findings == []


# Facts.


def test_identical_texts_have_no_findings():
    assert diff_texts(R002, R002).findings == []


def test_added_number_is_certain():
    d = diff_texts("The job ran on 50 runs.", "The job ran on 51 runs.")
    assert "51 run" in details(certain(d, "added"))
    assert "50 run" in details(certain(d, "dropped"))


def test_number_words_match_digits():
    d = diff_texts(
        "It took a dozen tool calls and four days.", "It took 12 tool calls and 4 days."
    )
    assert d.certain == []


def test_percent_and_units():
    claims = extract_claims(
        "The sessions overseeing them took 37% of the hours over 15 days."
    )
    assert (37.0, "%") in claims[0].numbers
    assert (15.0, "day") in claims[0].numbers


def test_times():
    c = extract_claims(
        "Coffee at nine, wine by noon, on Friday 20 November at 06:30 UTC."
    )[0]
    assert {"at nine", "by noon", "friday", "20 november", "06:30 utc"} <= set(c.times)


def test_number_after_from_is_not_a_time():
    c = extract_claims("Updated from 51 forecast runs.")[0]
    assert c.times == ()
    assert c.numbers == ((51.0, None),) or c.numbers[0][0] == 51.0


def test_added_time_is_certain():
    d = diff_texts("It checks the forecast.", "It checks the forecast every morning.")
    assert "every morning" in details(certain(d, "added"))


def test_context_supports_a_fact():
    original = "It checks your rules against the forecast."
    rewrite = "It checks your rules against the ECMWF ensemble forecast."
    assert certain(diff_texts(original, rewrite), "added")
    context = "The app reads the ECMWF ensemble, 50 runs, each morning."
    assert diff_texts(original, rewrite, context).certain == []


def test_added_name_is_certain():
    d = diff_texts(
        "I built the proxy to learn about my sessions.",
        "I built the proxy to learn about my Claude Code sessions.",
    )
    assert "claude" in details(certain(d, "added"))


def test_dropped_name_is_certain():
    d = diff_texts("It reads the ECMWF forecast.", "It reads the forecast.")
    assert "ecmwf" in details(certain(d, "dropped"))


def test_dropped_negation_is_unsure_not_certain():
    d = diff_texts("The fix is not a rename, it is a move.", "The fix is a move.")
    assert d.certain == []


def test_cut_pitch_line_is_unsure():
    d = diff_texts("It reads 51 runs. Neither loses anything.", "It reads 51 runs.")
    assert d.certain == []
    assert [f.kind for f in d.unsure] == ["dropped"]


def test_paraphrase_with_one_new_word_is_unsure():
    d = diff_texts("It reads the 51 runs.", "It scans the 51 runs.")
    assert d.certain == []
    assert "scans" in details(d.unsure)


def test_original_instruction_kept_is_not_new():
    assert (
        diff_texts("Draw the block on the map.", "Draw the block on the map.").findings
        == []
    )


def test_named_subject_with_verb_is_not_an_instruction():
    assert not extract_claims("ask runs one program.")[0].instruction
    assert extract_claims("Don't rely on it.")[0].instruction


def test_markdown_is_stripped():
    text = "---\nid: X\n---\n# Title here\n\n- **Bold** item with [a link](http://x.y)\n\n```\ncode 99\n```\n"
    claims = extract_claims(text)
    assert [c.text for c in claims] == ["Title here", "Bold item with a link"]


def test_stem_matches_inflections():
    assert stem("measured") == stem("measure") == stem("measuring")
    assert stem("runs") == stem("ran") == stem("run")
    assert stem("calls") == stem("call")


def test_deterministic():
    a = diff_texts(R002, R018)
    b = diff_texts(R002, R018)
    assert [f.to_dict() for f in a.findings] == [f.to_dict() for f in b.findings]


# CLI.


@pytest.fixture
def files(tmp_path):
    def write(name, text):
        p = tmp_path / name
        p.write_text(text, encoding="utf-8")
        return str(p)

    return write


def test_cli_exit_codes(files, capsys):
    o = files("o.md", R020)
    assert (
        main(
            [
                o,
                files(
                    "bad.md",
                    "The same task done with four tool calls and with one program",
                ),
            ]
        )
        == 1
    )
    assert "same" in capsys.readouterr().out
    assert main([o, files("good.md", "Four tool calls, or one program")]) == 0


def test_cli_json(files, capsys):
    rc = main(
        [
            "--json",
            files("o.md", R002),
            files("r.md", R002.replace("Every morning it", "It")),
        ]
    )
    out = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert any("every morning" in f["detail"] for f in out["dropped"])


def test_cli_context(files):
    o = files("o.md", "It checks the forecast.")
    r = files("r.md", "It checks the ECMWF forecast.")
    assert main([o, r]) == 1
    assert main([o, r, "--context", files("c.md", "The forecast is ECMWF.")]) == 0


def test_cli_missing_file(files, capsys):
    assert main([files("o.md", "x"), "/nonexistent/file.md"]) == 2
    assert "no such file" in capsys.readouterr().err


def test_cli_judge_lists_unsure_items(files, capsys):
    rc = main(
        [
            "--judge",
            files("o.md", "It reads the 51 runs."),
            files("r.md", "It scans the 51 runs."),
        ]
    )
    out = capsys.readouterr().out
    assert rc == 0
    assert "## Original" in out and "## Rewrite" in out
    assert '1. In the rewrite: "It scans the 51 runs"' in out
    assert "ADDED | SUPPORTED | DROPPED | KEPT | CUT" in out


def test_cli_judge_with_nothing_unsure(files, capsys):
    main(["--judge", files("o.md", R002), files("r.md", R002)])
    assert "found nothing it could not decide" in capsys.readouterr().out
