// `prose`: reads prose a person will read (a README, guide page, post, status report, commit message,
// UI copy, a Markdown file of any kind) against the plain-writing rules, and checks a rewrite
// against its original. The pattern checks are the `slop-lint` program's; each finding is graded
// block, fix or note by the kit's severity table. Facts, places and judgement rules
// are not checked here: the investigator reads for those.
//
// A `ref` is a file path (relative paths are read from the folder the agent works in) or the text itself.
// Credential-looking files are refused and credential-shaped strings are masked in output.

/** Where the text lives. It sets the slot of every finding that is not a heading: readme, post, guide, doc and instructions are `body`. */
type Kind = "readme" | "post" | "guide" | "doc" | "instructions" | "reply" | "commit" | "ui" | "short";
/** owner: the person the kit serves wrote it in their own voice, so no finding is reported (only FACT and PLACE apply, which no script checks). possibly-owner: only table blocks are reported. */
type Author = "owner" | "possibly-owner" | "model" | "unknown";
type Grade = "block" | "fix" | "note";
/** Where a span sits: title (a heading, a frontmatter title, a bold lead-in), short, ui, body, reply, commit. */
type Slot = "title" | "short" | "ui" | "body" | "reply" | "commit";

interface Finding {
  id: string;            // a plain-writing pattern id, such as P-QUOTABLE
  check: "rule" | "rule+judgement" | "judgement";  // how reliably the lint finds it: `judgement` means a reader has to confirm the span
  line: number; col: number;
  span: string;          // the exact text, as in the file
  slot: Slot;
  grade: Grade;          // from the reviewer's table by id and slot; lint severity info is a note
  table: string;         // the table row that gave the grade, or "no row: fix"
  confirm?: string;      // what to check before a block stands
  lintSeverity: "error" | "warn" | "info";
  why: string; fix: string;
  context: string;       // the line the span is on (or "frontmatter title")
  via?: "kit";           // found by this kit's own list of phrases the catalogue names and the lint misses
  spanFound: boolean;    // false when the span is not on its line: do not quote it
}

interface Section {
  line: number; level: number; heading: string;
  ownWords: number;      // words under the heading up to the next heading
  totalWords: number;    // including sub-sections
  paragraphs: number; listItems: number; tables: number; codeBlocks: number;
  noBody?: true;         // a heading with nothing under it
  headingTermsInBody?: string;       // "2/3": how many of the heading's content words appear in its own text
  headingTermsMissing?: string[];    // a hint for "does the section answer its heading", not a verdict
}

declare const prose: {
  /** True when this ask may change files; `save` and `replace` throw "not in this ask" otherwise. */
  act: boolean;
  kinds(): Kind[];
  /** The plain-writing rules file the person set (WRITING_RULES; the kit's own rules/plain-writing.md by default): rules, pattern ids, grading and fixes, as Markdown. Read it before the first job. */
  ruleset(): { file: string; lines: number; text: string };

  /** Every pattern id the lint knows: how it is checked and the fix it gives. */
  rules(): Promise<{ id: string; check: string; fix: string; lintSeverity: string }[]>;

  /** The text of a file (or the text itself). Use it to keep the original before an edit: `const before = prose.text(file)`. */
  text(ref: string): string;
  /** Numbered lines of a file, `from` to `to` (default 120 lines, at most 400). */
  read(ref: string, o?: { from?: number; to?: number }): { file: string | null; from: number; to: number; lines: number; text: string };
  /** The blocks of a Markdown text with line numbers: heading, para, li, quote, table, code, comment, rule; code, tables and frontmatter are never prose. */
  parse(ref: string): { lines: number; frontmatter: { start: number; end: number; fields: { key: string; value: string; line: number }[] } | null; blocks: { type: string; line: number; end: number; level?: number; lang?: string; rows?: number }[] };

  /** slop-lint's own verdict, as `slop-lint --fail-on <failOn>` decides it (default error): the findings at or above that severity. The kit's grading table is not applied. When slop-lint is missing or fails, ran is false, why says so, and ok is true: the check did not run, the document did not fail. */
  gate(ref: string, o?: { failOn?: "info" | "warn" | "error" }): Promise<{ file: string | null; failOn: string; ok: boolean; ran?: false; why?: string; findings: { id: string; line: number; col: number; severity: string; span: string; why: string; fix: string }[]; belowFailOn: number }>;
  /** A gate result as lines a person reads. */
  gateText(r: object): string;

  /**
   * Run slop-lint on the text (and on frontmatter title, summary and description, which it skips), grade each finding and group them.
   * `mechanical` is REVISE when any finding is graded block. It covers the lint's rules only. `toConfirm` counts blocks whose id needs a reader's
   * confirmation (a `judgement` id, or a `confirm` note). `grade` ("block", "block,fix") keeps only those grades; `max` caps `findings` (default 40, `cut` says how many were left out).
   * author "owner" puts every finding in `lowered` and reports none.
   */
  lint(ref: string, o?: { kind?: Kind; author?: Author; grade?: string; max?: number }): Promise<{
    file: string | null; kind: Kind; author: Author; lines: number;
    mechanical: "PASS" | "REVISE"; verdictNote: string;
    counts: { block: number; fix: number; note: number }; toConfirm: number;
    byRule: Record<string, { count: number; block: number; fix: number; note: number; check: string; lines: number[] }>;
    findings: Finding[]; cut: number;
    lowered?: { count: number; why: string };
    notChecked: string[];   // what no script here reads
  }>;

  /**
   * The outline and numbers of one document: headings with words per section, sentences per paragraph, sentence-length spread, repeated and
   * near-repeated sentences, heading shapes that read as slogans or teasers (candidates), bold, list and table density, the opening and closing sentence.
   */
  structure(ref: string, o?: { kind?: Kind }): {
    file: string | null; kind: Kind; lines: number; words: number; sentences: number;
    frontmatterCopy?: { line: number; key: string; text: string }[];
    opening: string | null; closing: { line: number; text: string } | null; wordsBeforeFirstHeading: number;
    outline: Section[];
    headingFlags: { line: number; heading: string; id: string; why: string; check: "candidate" }[];
    duplicateHeadings: { heading: string; lines: number[] }[];
    paragraphs: { count: number; sentencesPerParagraph: { n: number; mean: number; median: number; stdev: number; min: number; max: number } | null; over6Sentences: { line: number; sentences: number }[] };
    sentenceLength: { n: number; mean: number; median: number; stdev: number; min: number; max: number; longest: { line: number; words: number; text: string }[]; over40Words: number };
    repeats: { exactSentences: { lines: number[]; text: string }[]; nearSentences: { similarity: number; a: { line: number; text: string }; b: { line: number; text: string } }[]; nearTotal: number };
    format: { boldSpans: number; boldPer100Words: number; listItems: number; listShareOfWords: number; inlineHeaderBullets: number; boldLeadIns: { line: number; text: string }[]; tables: number; codeBlocks: number; emDashes: number; emoji: number };
    note: string;
  };

  /**
   * For a rewrite: the numbers, links, inline code, paths and names of the original that the rewrite lacks (`missing`), and those the rewrite has
   * that neither the original nor `context` (files or texts the facts may come from) holds (`added`). Also runs claim-diff. `verdict` is "facts kept" or "CHECK".
   */
  compare(original: string, rewrite: string, o?: { context?: string | string[] }): Promise<{
    original: { file: string | null; words: number }; rewrite: { file: string | null; words: number };
    verdict: "facts kept" | "CHECK";
    missing: Record<"numbers" | "links" | "code" | "paths" | "names", string[]>;
    added: Record<"numbers" | "links" | "code" | "paths" | "names", string[]>;
    addedFromContext: Record<string, string[]>;
    headings: { missing: string[]; added: string[] };
    counts: { missing: number; added: number };
    claimDiff: { certain?: number; unsure?: number; dropped?: unknown[]; added?: unknown[]; unsureItems?: unknown[]; note?: string; error?: string } | null;
    note: string;
  }>;

  /**
   * Which lines of a rewrite changed with no finding naming them. `findings` is a review's list of {line, id, span?} (or {line, endLine}), or "auto"
   * (the default): the block and fix findings of the lint on the original. A hunk counts as named when a finding's line is inside the original lines it
   * changed, or the finding's span is in the text it removed. Changes that only re-wrap lines are counted apart.
   */
  diffScope(original: string, rewrite: string, o?: { findings?: { line?: number; endLine?: number; id?: string; span?: string }[] | "auto"; kind?: Kind; author?: Author }): Promise<{
    findingsFrom: string; findings: number; linesOriginal: number; linesRewrite: number;
    hunks: number; named: number; unnamed: number; rewrapOnly: number;
    verdict: string;
    unnamedHunks: { status: string; original: [number, number] | null; rewrite: [number, number] | null; kind: "added" | "removed" | "changed"; removed: string; added: string }[];
    namedHunks: { status: string; original: [number, number] | null; rewrite: [number, number] | null; named?: string[]; removed: string; added: string }[];
    cut: number; note: string;
  }>;

  /** Write a whole prose file (md, mdx, txt, rst, adoc, org, html). Needs act. Returns the lint verdict of the new text. */
  save(file: string, text: string): Promise<{ file: string; bytes: number; lines: number; linesBefore: number; mechanical: "PASS" | "REVISE"; counts: { block: number; fix: number; note: number }; note: string }>;
  /** Replace `from` with `to` in a prose file: exactly one occurrence, or every one with { all: true }. Needs act. Returns the same as save, plus `replaced`. */
  replace(file: string, from: string, to: string, o?: { all?: boolean }): Promise<{ replaced: number; file: string; bytes: number; lines: number; linesBefore: number; mechanical: "PASS" | "REVISE"; counts: { block: number; fix: number; note: number }; note: string }>;
};
