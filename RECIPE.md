# Recipe: writing kit

## What it answers

Prose a person will read, against the plain-writing rules in the file the `WRITING_RULES` setting names (default `rules/plain-writing.md`): which
sentences break which rule id, whether a document passes, what its structure is, whether a rewrite kept every
fact; and the rewrite itself, changing only what a finding names. It carries the method for reviewing READMEs.

## What it needs

- `uv`, the one program the manifest requires. The kit's own `slop-lint` and `claim-diff` are Python packages in
  `tools/` (Python 3.13, uv fetches it when missing). The first call runs `uv sync --frozen --no-dev` for each and
  writes `.venv/.synced`; a call after `uv.lock` or `pyproject.toml` changes syncs again. If a sync fails, each
  script says what it could not run, so `gate` reports "not run".
- Node.js 22 or later. It needs no keys and has no build step.

## What it reads and runs

- Runs `tools/slop-lint/.venv/bin/slop-lint --json --min-severity info --stdin-filename <name>` with the text on
  stdin, and `tools/claim-diff/.venv/bin/claim-diff --json` on two temporary files (removed afterwards). No shell, a
  60 second timeout each. Running the program in its environment costs about 120 ms a call, against 170 ms through
  `uv run` and 150 ms through `uvx`.
- Reads the file a question names, by absolute path or relative to the agent's folder. Refuses file names that look
  like credentials. Masks token-shaped strings in what it returns.
- Writes a prose file only when the ask may act. It refuses other extensions and symbolic links.

## Rebuild it from an empty folder

Write `ask-kit.toml` with `requires = ["uv"]`, `reads = ["slop-lint", "claim-diff"]`, a `WRITING_ROOT` setting (detected with `git
rev-parse --show-toplevel`, default `.`), a `WRITING_RULES` setting (default `${KIT_DIR}/rules/plain-writing.md`) and an optional `WRITING_LINT_RULES`, a `module` source `prose` and a `folder` source `repo` on that root with
credentials excluded, `acts` written as prose, and two roles. `prose.mjs` exports `make({settings, push, cwd, act})`
returning `lint`, `structure`, `compare`, `diffScope`, `text`, `read`, `parse`, `ruleset`, `rules`, `save` and `replace`.

- `parse` splits Markdown into blocks with line numbers (frontmatter, headings, paragraphs, list items, quotes, tables,
  code fences, comments) so that code, tables and URLs are never read as prose.
- `lint` runs slop-lint on the text and on the frontmatter title, description and summaries (slop-lint skips frontmatter),
  merges findings that overlap, adds the phrases in `EXTRA`, finds each finding's slot (a heading and a bold lead-in
  are `title`; the rest by the caller's `kind`), and grades it from the `GRADES` table, which is the kit's severity
  table for the ids the lint can raise. A lint severity of info is a note. `DEMOTE` lists cases seen
  on real files that become notes. `author: "owner"` reports nothing.
- `structure` gives the outline with words per section, sentences per paragraph, sentence-length spread, exact and
  near-repeated sentences (word-set overlap of 0.6 or more), heading shapes (title case, full stop, colon and pitch,
  parallel halves, count titles), bold, list and table density, the opening and closing sentence.
- `compare` lists numbers, links, inline code, paths and names of the original that the rewrite holds fewer times, and
  those the rewrite adds that neither the original nor the `context` holds, then runs `claim-diff`.
- `diffScope` diffs by line and marks each changed hunk named (a finding's line is inside it, or its span is in the text
  it removed), unnamed, or a re-wrap.

Scripts `review`, `lint`, `gate` (slop-lint's own verdict at `--fail-on` severity, no grading table), `structure`, `compare` and `diff-scope` call these. The rules file `rules/plain-writing.md`; skills `review`, `rewrite`,
`readme`, `commit-message`, `status-report`, `ui-copy`; roles `reviewer` and `rewriter`. `instructions.md`: start from a
script, read the whole document first, confirm candidates before keeping them, never invent a fact, review text in
the owner's voice but leave its rewriting to the caller, run `compare` and `diff-scope` before a rewrite is answered.

## False positives seen on real files

- P-ONE-QUESTION-REDUCTION on "answer one question" (a count): demoted to a note.
- P-TRIAD on link text that points at a heading already reported: demoted to a note.
- `claim-diff` on two identical texts, and on a heading that exists in both texts: `compare` skips identical texts;
  the second case is listed as a certain finding by `claim-diff` and the playbook says to read it.
- "Why I built it" as a teaser heading by this kit's own check: that heading was removed from the check.
- P-UNIFORM-RHYTHM spans are whole paragraphs and are notes; P-SLOGAN-HEADING on a product-name heading is the lint's
  judgement and stays a block to confirm.

## Bench

`bench/questions.json`: six questions of the kinds agents answer by hand about prose, put to the fixtures in `bench/fixtures`, and three
script runs.
