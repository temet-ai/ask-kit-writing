# ask-kit-writing

An [ask-kit](https://github.com/temet-ai/ask-kit) kit that lets your coding agent's `ask` tool review and
rewrite prose a person will read (a README, a guide page, a post, a status report, UI copy, a commit or merge
request description) against a set of plain-writing rules, outside your agent's context. A cheap model runs the
lint and reads the text, and answers with the rule id, the exact span, `file:line` and a fix.
The rules are a Markdown file: the kit's own (`rules/plain-writing.md`) or one you point it at with the
`WRITING_RULES` setting.

Questions from its bench, of the kinds agents answer by hand about prose:

- Review `sample-readme.md` against the plain-writing rules. Which rule ids does it break, and on which lines?
- Does the line `No card needed. Try it on your own land.` on a sign-up page break a rule? Which id, and what is the fix?
- What are the sections of `sample-readme.md`, and which has the most words?

## Install

You need [ask-kit](https://github.com/temet-ai/ask-kit#set-it-up), Node.js and [uv](https://docs.astral.sh/uv/).
The kit carries its two programs in `tools/`: `slop-lint` finds the patterns, and `claim-diff` lists the claims a
rewrite added or dropped. Both are Python packages. The first call builds each one's environment with `uv sync`
(uv fetches Python 3.13 if it is missing), and later calls run them directly. `tools/check.sh` runs their tests.
If the build fails, `lint` and `review` stop with an error that says so, `gate` says the check did not run, and
`compare` checks the lists of facts only.

Two settings, both optional: `WRITING_RULES` is the Markdown rules file the investigator reads (default: the kit's own
`rules/plain-writing.md`), and `WRITING_LINT_RULES` is a rules file for `slop-lint` itself (default: its built-in rules).
Set them with `ask-kit` in `domains.writing.settings` of your config or as environment variables.

Paste this into your agent:

```
Read ~/.config/ask-kit/AGENTS.md, then add this kit: github.com/temet-ai/ask-kit-writing
```

Or run it yourself:

```sh
ask-kit kit install temet-ai/ask-kit-writing        # shows what it reads, changes and runs
ask-kit kit install temet-ai/ask-kit-writing --yes  # installs and enables it
```

Restart your agents so `ask` lists `writing`. A path in a question is read from the folder your agent works in.

## What it carries

| | |
|---|---|
| Scripts | `review` (graded findings, outline and numbers in one call), `lint` (the findings by rule id with PASS or REVISE on the lint's rules), `gate` (slop-lint's own pass or fail at a severity, `slop-lint --fail-on error` as one call; `fail=true` exits 1, for a check before a push; when slop-lint cannot run it says the check did not run and passes), `structure` (sections, words per section, sentence lengths, repeats, heading shapes, bold and list density), `compare` (which numbers, names, paths, links and code a rewrite lost or added, plus `claim-diff`), `diff-scope` (which changed lines no finding named) |
| Rules file | `rules/plain-writing.md`: the rules, the ids and the grading table; read with `prose.ruleset()` |
| Skills | `review`, `rewrite`, `readme`, `commit-message`, `status-report`, `ui-copy`: playbooks the investigator loads when the job calls for one |
| Roles | `reviewer` for requests to review, check or grade text; `rewriter` for requests to rewrite, tighten or fix it |

The pattern checks are `slop-lint`'s, with the ids of the plain-writing rules (`P-QUOTABLE`, `P-TRIAD`,
`P-MANAGED-FEELING` and the rest). The kit adds a short list of phrases the rules name and the lint does not
match (`No card needed`, `Don't worry`, `Ha, fair`, `industry reports`), marked `via: "kit"`. Each finding is
graded block, fix or note by its id and by where the span sits (a heading, a UI string, a reply, running
prose), with the kit's severity table; PASS means no finding is graded block.

What no script can check is read by the investigator: whether a claim is true to its source, whether a section
answers its heading, whether the text is in the right place, whether it sounds like its author. Each script also runs
with no model: `ask-kit run writing lint file=README.md`, or `ask(do: "writing.lint")` from an agent.

Text published under the owner's name in their own voice is reviewed by this kit. The rewriting of such passages
stays with the calling session unless the request asks the kit to rewrite it.

## What it can change

When the request asks for a change, it rewrites a prose file: `prose.save` writes a whole file and
`prose.replace` swaps one passage, both only for `md`, `mdx`, `txt`, `rst`, `adoc`, `org` and `html` files, and
both return the lint of the new text. `repo.edit` and `repo.write` work in the caller's repository. A question
never changes anything: each of these throws unless the caller asked for a change (`act`).

Before it answers with a rewrite its playbook has it run `compare` and `diff-scope`, so a number, name, path or
link is not lost or invented and no line changes that a finding did not name. Files whose names look like
credentials are refused, and credential-shaped strings are masked in what the investigator reads, because
that goes to a model.

## How well it works

`bench/questions.json` holds six questions and three script runs, each with patterns its answer must hold, put to two
fixture READMEs in `bench/fixtures`. Run it from the kit's folder. It has not been run on a model yet;
`ask-kit kit test writing` runs it. The scripts were run without a model on real READMEs and pages, on a text written
to break twenty-one rules and on a clean text. The false positives seen are in `RECIPE.md`. The grading table in
`prose.mjs` is fixed for the ids `slop-lint` raises; a rules file of your own changes what the investigator reads
and judges, and the grades the scripts print stay as they are.
