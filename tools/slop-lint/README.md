# slop-lint

slop-lint finds the patterns that make prose read as machine-written. It reads markdown, plain text, HTML, and the string literals and JSX text in `.ts`, `.tsx` and `.jsx` files. It prints one line per finding and exits 1 when any finding is serious enough to fix.

The pattern ids are the ones in the kit's plain-writing rules, `rules/plain-writing.md`. Each rule in `src/slop_lint/rules.yaml` is keyed by one of them, so a finding points at an entry in that file.

## Run it

The writing kit runs it for you (its `lint` and `gate` scripts). To run it by hand from the kit's folder, with `uv` installed:

```
uv run --project tools/slop-lint slop-lint README.md docs/
echo "It works for now." | uv run --project tools/slop-lint slop-lint --stdin-filename reply.md
```

`uv tool install --from tools/slop-lint slop-lint` puts it on PATH as `slop-lint`.

With no paths it reads stdin. A folder is searched for `.md`, `.mdx`, `.txt`, `.html`, `.ts`, `.tsx`, `.jsx` and `.js` files.

Each finding is one line:

```
page.md:3:10 P-HEDGE "for now" marks a state as temporary without saying until when. (fix: State what is true. ...)
```

That is `path:line:col`, the pattern id, a message and a fix hint. `--json` prints the same data as a list of objects with `path`, `line`, `col`, `end_col`, `id`, `severity`, `message`, `fix` and `match`.

Exit codes: 0 when nothing at or above `--fail-on` remains, 1 when something does, 2 for a usage error such as an unreadable file or an ignore with no reason.

| Option | Effect |
|---|---|
| `--min-severity info\|warn\|error` | Lowest severity shown. Default `warn`. |
| `--fail-on info\|warn\|error` | Lowest severity that makes the exit code 1. Default `warn`. |
| `--only IDS`, `--skip IDS` | Run or leave out comma-separated pattern ids. |
| `--rules FILE` | Use another rules file. |
| `--check-quotes` | Also read blockquote lines and short double-quoted spans. |
| `--type markdown\|html\|code` | Choose the reader for stdin or override the suffix. |
| `--stdin-filename NAME` | Name reported for stdin. Its suffix picks the reader. |
| `--list-rules` | Print every id with severity, rule or judgement, and the fix hint. |
| `--rate DIR` | Print how many files in DIR get a finding. |
| `--expect-flagged DIR MIN` | Exit 1 unless at least MIN of the files in DIR get a finding. |
| `--expect-clean DIR MAX` | Exit 1 if more than MAX of the files in DIR get a finding. |

To measure it on your own samples, keep the text you rejected and the text you accepted in two folders:

```
slop-lint --expect-flagged samples/rejected 0.8 --expect-clean samples/accepted 0.1
```

## What it reads

- Markdown: front matter, fenced code, inline code, link targets, URLs and HTML tags are skipped. Link text and everything else is read. Headings, list items, table rows and paragraphs are separate blocks, so no rule matches across them.
- HTML: scripts, styles, SVG and comments are skipped. Block tags split the text, and `h1` to `h6` and `title` count as headings.
- `.ts`, `.tsx`, `.jsx`: comments and code are skipped. A string literal is read when it has at least two words and does not look like a class list, an import or an attribute value. JSX text between tags is read. A string after `title:` or text inside `<h1>` to `<h6>` counts as a heading.

Line and column always refer to the original file.

A report about slop has to name the patterns, so two kinds of quoted text are skipped in markdown and HTML: lines that start with `>`, and spans in double quotes (straight or curly) of up to eight words. Longer quotes are read like any other text, and the same phrases without quotes still fail. `--check-quotes` turns the skipping off.

## Ignores

Quoting a bad sentence on purpose, as a before-and-after does, needs a way out. Three exist:

- Put the quoted text in a fenced code block or in inline code.
- Wrap a region in `<!-- slop-lint-off -->` and `<!-- slop-lint-on -->`.
- Name the ids and give a reason. A reason is required, and a directive without one is a usage error.

```
<!-- slop-lint-ignore P-HEDGE, P-STOCK-PHRASE -- quotes a rejected draft -->
# slop-lint-ignore-line P-EMDASH-ASIDE -- the quoted sentence
```

`slop-lint-ignore` covers the whole file. `slop-lint-ignore-line` covers its own line and the next one. A `.slop-lint.yaml` in the file's folder or any folder above it can ignore by path:

```yaml
ignore:
  - path: "samples/rejected/*.md"
    ids: ["*"]
    reason: These files are the bad examples.
```

## Rules

Two kinds, both in `rules.yaml`.

Regex rules match phrases and constructions: stock phrases, hedges, intensifiers, `not X but Y`, colon set-ups, dashes used as asides, `for now`, candour markers, a product name followed by a verb of knowing or caring, `So,` at the start of a sentence, and the rest of the list in `rules/plain-writing.md`. `{AP}` in a pattern stands for a straight or curly apostrophe.

Structural rules measure the shape of a paragraph or a heading. Their thresholds are under `params` in the rule:

- `uniform_rhythm`: sentences of near-equal length (P-UNIFORM-RHYTHM).
- `abstract_density`: abstract nouns per word (P-ABSTRACT-NOUN).
- `repeat_content`: a sentence that repeats the content words of an earlier one (P-RESTATE).
- `short_punch`: a short closing sentence after a long one (P-SHORT-PUNCH).
- `triad`: three abstract items in a row (P-TRIAD).
- `colon_clause`: a full clause, a colon, then a short payoff (P-COLON-REVEAL).
- `hypophora`: a short question answered at once (P-TEASER).
- `headline_shape`: a heading with two parallel halves or in title case (P-SLOGAN-HEADING).

Severity is `error` for the patterns the plain-writing rules reject by name, `warn` for the rest. `info` marks heuristics that over-fire on plain prose, such as the structural checks `uniform_rhythm` and `colon_clause`, and the plain contrast `not X, but Y` that appears in ordinary instructions. It also covers (`uniform_rhythm`, `colon_clause`, a general doubt about whether answers are right). The default run hides `info`; `--min-severity info` shows it.

## What the rules do not catch

`--list-rules` marks these as `judgement`. A rule catches the obvious cases of each. The kit's reviewer covers the rest:

- P-QUOTABLE, P-SPECIFICITY-THEATRE and P-ONE-QUESTION-REDUCTION: the phrases are only a sample, and the pattern is a way of building a claim.
- P-UNSUPPORTED-CAVEAT: a doubt is shade only when no measured failure stands behind it, and a regex cannot see that.
- P-MANAGED-FEELING, P-PUFFERY and P-SOFTWARE-AS-PERSON: the word lists find the common wording. A new phrasing of the same move passes.
- P-SLOGAN-HEADING, P-TEASER and P-BALANCE: the shapes vary more than the patterns.
- P-TRIAD, P-ABSTRACT-NOUN, P-RESTATE, P-UNIFORM-RHYTHM, P-SHORT-PUNCH and P-COLON-REVEAL (the structural part): these are heuristics and they miss and over-fire. Read each as a prompt to look.

No rule checks facts. A sentence with no pattern in it can still be wrong, and the lint says nothing about that.

## Tests

`tools/check.sh` runs ruff, the format check and pytest for slop-lint and claim-diff. The tests cover:

- one positive and one negative example for every pattern id, in `tests/fixtures/examples.yaml`;
- six seed texts in `tests/fixtures/seed/`. Five are lines from rejected drafts. The sixth is a constructed landing paragraph and says so;
- the readers, the ignores, the output format and the exit codes;
- plain prose written for another purpose (this README), which must stay clean, so a new rule is tested on text that was never written as a bad example.

## Changing a rule

Edit `rules.yaml`, add or change the example for that id in `examples.yaml`, and run `tools/check.sh`. A pattern id has to exist in `rules/plain-writing.md`. Tune it against samples of real rejected and accepted text without fitting a rule to one sample: if a pattern only matches a single rejected text, it belongs in the reviewer.
