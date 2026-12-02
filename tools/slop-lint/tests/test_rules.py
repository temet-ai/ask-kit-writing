"""Every pattern id has one positive and one negative example."""

from pathlib import Path

import pytest
import yaml

from slop_lint import lint_text, load_rules

FIXTURES = Path(__file__).parent / "fixtures"
EXAMPLES = yaml.safe_load((FIXTURES / "examples.yaml").read_text())
RULE_IDS = sorted({r.id for r in load_rules()})


def ids(text: str, suffix: str = ".md", severity: str = "info") -> set[str]:
    return {
        f.id
        for f in lint_text(text, f"x{suffix}", min_severity=severity, use_config=False)
    }


def test_every_rule_has_examples():
    assert set(EXAMPLES) == set(RULE_IDS)


@pytest.mark.parametrize("rule_id", RULE_IDS)
def test_positive(rule_id):
    ex = EXAMPLES[rule_id]
    pos = ex["pos"] if isinstance(ex["pos"], list) else [ex["pos"]]
    for text in pos:
        assert rule_id in ids(text, ex.get("suffix", ".md")), (
            f"{rule_id} missed its positive example {text!r}"
        )


@pytest.mark.parametrize("rule_id", RULE_IDS)
def test_negative(rule_id):
    ex = EXAMPLES[rule_id]
    assert rule_id not in ids(ex["neg"], ex.get("suffix", ".md")), (
        f"{rule_id} fired on its negative example"
    )


@pytest.mark.parametrize(
    "path", sorted((FIXTURES / "seed").glob("*.md")), ids=lambda p: p.name
)
def test_seed_texts_are_flagged(path):
    assert lint_text(path.read_text(), str(path), use_config=False), (
        f"{path.name} drew no finding"
    )


def test_every_finding_has_a_fix_and_a_known_id():
    known = set(RULE_IDS)
    for ex in EXAMPLES.values():
        pos = ex["pos"] if isinstance(ex["pos"], list) else [ex["pos"]]
        for text in pos:
            for f in lint_text(text, "x.md", min_severity="info", use_config=False):
                assert f.id in known
                assert f.fix.strip()
