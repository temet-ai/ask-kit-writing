// `prose`: reads prose a person will read (a README, guide page, post, status report, commit
// message, a Markdown file of any kind) against the plain-writing rules, and checks a rewrite
// against its original.
//
// The pattern checks are the ones in the kit's own `slop-lint` program (tools/slop-lint; the rules and ids of the plain-writing
// rules, `P-QUOTABLE`, `P-TRIAD` and the rest). This module runs it, grades each finding with the
// severity table in `GRADES` (block, fix, note by id and by where the span sits),
// and adds what slop-lint does not do: the document's structure, the facts a rewrite lost or added,
// and which lines of a rewrite changed with no finding naming them. Judgement rules (is the claim
// true to its source, does a section answer its heading, does it sound like its author) are not checked here.
//
// Reading never changes anything. `save` and `replace` write a text file and need `act`.
// Output goes to a cloud model, so credential-shaped strings are masked and credential files refused.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { execFile } from "node:child_process";

const notInThisAsk = (what) => {
  throw new Error(`not in this ask: ${what} changes things, and the caller did not ask for a change (act: true), so nothing was done. Answer what you can, and say that this needs \`ask\` with act: true. Do not look for another way to do it.`);
};
const refuse = (why) => {
  throw new Error(`not allowed: ${why}`);
};

// ---------------------------------------------------------------- small helpers

const home = () => process.env.HOME || os.homedir();
const expand = (p) => String(p).replace(/^~(?=\/|$)/, home());
const clip = (s, n) => (s == null ? s : String(s).length > n ? String(s).slice(0, n - 1).trimEnd() + "…" : String(s));
const SECRET_FILE = /(^|\/)(\.env[^/]*|[^/]*(credential|secret|passw|token)[^/]*|[^/]*\.(pem|key|p12|pfx|sqlite3?|db)|id_(rsa|ed25519)[^/]*|auth\.json|\.netrc|hosts\.yml|[^/]*cookie[^/]*)$/i;
const TEXT_EXT = /\.(md|mdx|markdown|txt|rst|adoc|org|html?)$/i;
const MAX_BYTES = 2_000_000;
const SECRET_TEXT = [
  /\b(sk|pk|rk)-[A-Za-z0-9_-]{16,}\b/g,
  /\bgh[pousr]_[A-Za-z0-9]{20,}\b/g,
  /\bglpat-[A-Za-z0-9_-]{16,}\b/g,
  /\bAKIA[0-9A-Z]{16}\b/g,
  /\bxox[abprs]-[A-Za-z0-9-]{10,}\b/g,
  /(authorization:\s*)(bearer|basic)\s+\S+/gi,
  /((?:password|passwd|secret|token|api[_-]?key)\s*[:=]\s*)["']?[^\s"']{8,}/gi,
];
const mask = (s) => {
  let t = String(s ?? "");
  for (const re of SECRET_TEXT) t = t.replace(re, (m, a) => (a && /[:=]\s*$|bearer|basic/i.test(a) ? `${a}***` : "***"));
  return t;
};

function run(cmd, args, { input, timeoutMs = 60_000, cwd } = {}) {
  return new Promise((resolve) => {
    const child = execFile(cmd, args, { cwd, timeout: timeoutMs, maxBuffer: 64 * 1024 * 1024, env: { ...process.env, NO_COLOR: "1" } }, (err, stdout, stderr) => {
      resolve({ code: err ? (typeof err.code === "number" ? err.code : err.killed ? 124 : 127) : 0, out: String(stdout || ""), err: String(stderr || ""), missing: err?.code === "ENOENT" });
    });
    if (input != null) child.stdin.end(input);
    else child.stdin?.end();
  });
}

// ---------------------------------------------------------------- rules: ids, how each is checked, grading

// How the rules file's catalogue says each pattern is checked: `rule` the lint catches it,
// `rule+judgement` it finds candidates a reader decides, `judgement` a reader has to find them.
const CHECK = {
  "P-NOT-X-BUT-Y": "rule", "P-SIGNPOST": "rule", "P-EMDASH-ASIDE": "rule", "P-PARTICIPLE-TAIL": "rule", "P-AI-VOCAB": "rule", "P-STOCK-PHRASE": "rule",
  "P-FILLER": "rule", "P-COPULA-AVOID": "rule", "P-INTENSIFIER": "rule", "P-HEDGE": "rule", "P-SIGNIFICANCE": "rule", "P-VAGUE-ATTRIBUTION": "rule",
  "P-CHALLENGES-OUTLOOK": "rule", "P-SYCOPHANCY": "rule", "P-CHAT-FRAME": "rule", "P-FORMAT-NOISE": "rule",
  "P-TRIAD": "rule+judgement", "P-COLON-REVEAL": "rule+judgement", "P-SHORT-PUNCH": "rule+judgement", "P-RESTATE": "rule+judgement",
  "P-UNIFORM-RHYTHM": "rule+judgement", "P-BALANCE": "rule+judgement", "P-ABSTRACT-NOUN": "rule+judgement", "P-INSIDER-TERM": "rule+judgement",
  "P-PUFFERY": "rule+judgement", "P-TEASER": "rule+judgement",
  "P-QUOTABLE": "judgement", "P-SOFTWARE-AS-PERSON": "judgement", "P-SPECIFICITY-THEATRE": "judgement", "P-ONE-QUESTION-REDUCTION": "judgement",
  "P-UNSUPPORTED-CAVEAT": "judgement", "P-MANAGED-FEELING": "judgement", "P-SLOGAN-HEADING": "judgement",
};
// What nothing in this kit can check: the investigator reads for these.
const JUDGEMENT_ONLY = [
  "FACT: a claim, number, name or link that does not match its source, or a motive or decision given to someone who did not state it",
  "PLACE: a section or passage that belongs in another document (install steps in a post)",
  "USE: a product string that describes or sells where the user needs a label, a datum or an instruction",
  "STRUCTURE: a section that does not answer its heading; the result or a breakage after the narration; voice drift in a post under the owner's name",
  "P-QUOTABLE, P-SPECIFICITY-THEATRE, P-ONE-QUESTION-REDUCTION, P-UNSUPPORTED-CAVEAT, P-MANAGED-FEELING, P-SOFTWARE-AS-PERSON beyond the few phrases the lint matches",
];

const QUOTABLE_NAMED = /would otherwise|only what .{0,40}(comes|goes) back|instead of (many|a dozen|several)|one \w+ instead of/i;
const NARRATION = /\b(still|now|currently)\s+(digging|syncing|checking|running|looking|reading)|\bsync(ing)?\b|\bdigging\b/i;

// The kit's severity table, for the ids the lint can raise. First matching row wins; no row is `fix`.
// `confirm` says what the investigator must check before a block stands.
const TITLE_SHORT_UI = ["title", "short", "ui"];
const GRADES = [
  { ids: ["P-TEASER"], slots: ["title"], sev: "block", ev: "grading table" },
  { ids: ["P-TEASER"], slots: ["short", "ui"], sev: "block", ev: "grading table" },
  { ids: ["P-SLOGAN-HEADING"], slots: TITLE_SHORT_UI, sev: "block", ev: "grading table" },
  { ids: ["P-QUOTABLE"], slots: TITLE_SHORT_UI, sev: "block", ev: "grading table" },
  { ids: ["P-QUOTABLE"], slots: ["body", "reply", "commit"], sev: "block", when: (f) => QUOTABLE_NAMED.test(f.span + " " + f.context), ev: "grading table" },
  { ids: ["P-SPECIFICITY-THEATRE"], slots: TITLE_SHORT_UI, sev: "block", ev: "grading table" },
  { ids: ["P-UNSUPPORTED-CAVEAT"], slots: null, sev: "block", confirm: "block only when the caveat casts doubt on a tool, product or model; otherwise fix", ev: "grading table" },
  { ids: ["P-ONE-QUESTION-REDUCTION"], slots: null, sev: "block", ev: "grading table" },
  { ids: ["P-SOFTWARE-AS-PERSON"], slots: TITLE_SHORT_UI, sev: "block", ev: "grading table" },
  { ids: ["P-MANAGED-FEELING"], slots: TITLE_SHORT_UI, sev: "block", ev: "grading table" },
  { ids: ["P-PUFFERY"], slots: TITLE_SHORT_UI, sev: "block", ev: "grading table" },
  { ids: ["P-NOT-X-BUT-Y", "P-TRIAD", "P-COLON-REVEAL", "P-SHORT-PUNCH", "P-UNIFORM-RHYTHM"], slots: ["title", "short"], sev: "block", ev: "grading table" },
  { ids: ["P-INSIDER-TERM"], slots: ["title", "ui"], sev: "block", ev: "grading table" },
  { ids: ["P-INSIDER-TERM"], slots: ["reply", "commit"], sev: "fix", confirm: "block when the reader must act on or decode it (issue or rule numbers with no names, paths to the author's planning files)", ev: "grading table" },
  { ids: ["P-FILLER"], slots: ["ui"], sev: "block", confirm: "block only when the label's meaning is unclear", ev: "grading table" },
  { ids: ["P-CHAT-FRAME"], slots: ["reply"], sev: "block", when: (f) => NARRATION.test(f.span), ev: "grading table" },
];
// Phrases the plain-writing catalogue names as examples of an id that slop-lint does not match (checked against slop-lint on 2026-11-20).
// They are added to the lint's findings, same ids, marked `via: "kit"`.
const EXTRA = [
  { id: "P-MANAGED-FEELING", re: /\b(no card (?:needed|required)|don'?t worry|do not worry|it'?s understandable(?: that)?|try it on your own)\b/gi, message: 'Managing the reader\'s feelings ("{match}"), a phrase the catalogue names.' },
  { id: "P-SYCOPHANCY", re: /\bha,? fair\b|\bis the right name for it\b/gi, message: 'Agreement or praise before an answer ("{match}"), a phrase the catalogue names.' },
  { id: "P-VAGUE-ATTRIBUTION", re: /\b(industry reports|observers have cited|studies show|critics say)\b/gi, message: 'An unnamed authority ("{match}").' },
  { id: "P-ONE-QUESTION-REDUCTION", re: /\bthe key is\b/gi, message: 'A many-sided matter framed as one thing ("{match}"); read it: a literal "the key is in a file" is not a finding.' },
  { id: "P-TEASER", re: /\b(?:two|three|four|five|six|seven|eight|nine|ten|\d+) (?:ways|things|reasons|lessons|tips|mistakes) (?:of|to|I|you|we)\b/gi, message: 'A list title that promises a count ("{match}").' },
];
const SEV_ORDER = { block: 0, fix: 1, note: 2 };
const LINT_ORDER = { error: 0, warn: 1, info: 2 };

// Candidates the lint raises that are a plain description in these cases, seen on real files. They stay in the list as notes, with the reason.
const escRe = (x) => x.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const DEMOTE = [
  { id: "*", when: (f) => f.span.length > 3 && new RegExp(`\\[[^\\]]*${escRe(f.span.slice(0, 60))}[^\\]]*\\]\\(#`).test(f.context), why: "inside a link to a heading, which is reported on its own line" },
  { id: "P-ONE-QUESTION-REDUCTION", when: (f) => !/real|key|comes down|the one|only/i.test(f.span), why: "a literal count of questions (\"answer one question\"), not a many-sided matter reduced to one" },
];

function gradeOf(f) {
  const d = DEMOTE.find((x) => (x.id === "*" || x.id === f.id) && x.when(f));
  if (d) return { grade: "note", row: `demoted: ${d.why}` };
  if (f.lintSeverity === "info") return { grade: "note", row: "lint severity info is taste" };
  for (const r of GRADES) {
    if (!r.ids.includes(f.id)) continue;
    if (r.slots && !r.slots.includes(f.slot)) continue;
    if (r.when && !r.when(f)) continue;
    return { grade: r.sev, row: `${r.ids.join("/")} in ${r.slots ? r.slots.join("/") : "any"}`, confirm: r.confirm, evidence: r.ev };
  }
  return { grade: "fix", row: "no row: fix" };
}

// ---------------------------------------------------------------- reading a document into blocks

function parseFrontmatter(L) {
  if (!/^---\s*$/.test(L[0] ?? "")) return null;
  for (let j = 1; j < L.length; j++) {
    if (/^(---|\.\.\.)\s*$/.test(L[j])) {
      const fields = [];
      for (let k = 1; k < j; k++) {
        const m = /^([A-Za-z_][\w-]*):\s*(.*)$/.exec(L[k]);
        if (!m) continue;
        let v = m[2].trim();
        if (/^[>|][+-]?$/.test(v)) {
          const parts = [];
          while (k + 1 < j && /^\s+\S/.test(L[k + 1])) parts.push(L[++k].trim());
          v = parts.join(" ");
        }
        v = v.replace(/^(["'])(.*)\1$/, "$2");
        fields.push({ key: m[1], value: v, line: k + 1 });
      }
      return { start: 1, end: j + 1, fields };
    }
  }
  return null;
}

const FENCE = /^\s{0,3}(```+|~~~+)\s*([\w+-]*)/;
const HEADING = /^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$/;
const LISTITEM = /^(\s*)([-*+]|\d+[.)])\s+(.*)$/;
const TABLESEP = /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/;

/** Split a Markdown text into blocks with 1-based line numbers. Code fences, tables, comments and frontmatter are blocks of their own type, so prose checks skip them. */
function parse(text) {
  const L = String(text).replace(/^﻿/, "").split(/\r?\n/);
  const fm = parseFrontmatter(L);
  const blocks = [];
  let i = fm ? fm.end : 0;
  let para = null;
  const flush = () => {
    if (para) {
      blocks.push(para);
      para = null;
    }
  };
  const startsBlock = (s, next) => FENCE.test(s) || HEADING.test(s) || LISTITEM.test(s) || /^\s{0,3}>/.test(s) || /^\s*<!--/.test(s) || (s.includes("|") && next != null && TABLESEP.test(next)) || /^\s{0,3}([-*_])(\s*\1){2,}\s*$/.test(s);
  while (i < L.length) {
    const s = L[i];
    const n = i + 1;
    if (!s.trim()) {
      flush();
      i++;
      continue;
    }
    const fence = FENCE.exec(s);
    if (fence) {
      flush();
      const mark = fence[1][0].repeat(3);
      let j = i + 1;
      while (j < L.length && !new RegExp(`^\\s{0,3}${mark}+\\s*$`).test(L[j])) j++;
      blocks.push({ type: "code", line: n, end: Math.min(j, L.length - 1) + 1, lang: fence[2] || "", text: L.slice(i + 1, j).join("\n") });
      i = j + 1;
      continue;
    }
    if (/^\s*<!--/.test(s)) {
      flush();
      let j = i;
      while (j < L.length && !/-->/.test(L[j])) j++;
      blocks.push({ type: "comment", line: n, end: Math.min(j, L.length - 1) + 1, text: L.slice(i, j + 1).join("\n") });
      i = j + 1;
      continue;
    }
    const h = HEADING.exec(s);
    if (h) {
      flush();
      blocks.push({ type: "heading", line: n, end: n, level: h[1].length, text: h[2], lines: [{ n, text: s }] });
      i++;
      continue;
    }
    if (/^\s{0,3}([-*_])(\s*\1){2,}\s*$/.test(s)) {
      flush();
      blocks.push({ type: "rule", line: n, end: n, text: "" });
      i++;
      continue;
    }
    if (s.includes("|") && i + 1 < L.length && TABLESEP.test(L[i + 1])) {
      flush();
      let j = i + 2;
      while (j < L.length && L[j].trim() && L[j].includes("|")) j++;
      blocks.push({ type: "table", line: n, end: j, rows: j - i - 2, header: s, text: L.slice(i, j).join("\n"), lines: L.slice(i, j).map((t, k) => ({ n: n + k, text: t })) });
      i = j;
      continue;
    }
    const li = LISTITEM.exec(s);
    if (li) {
      flush();
      const lines = [{ n, text: li[3] }];
      let j = i + 1;
      while (j < L.length && L[j].trim() && !startsBlock(L[j], L[j + 1])) {
        lines.push({ n: j + 1, text: L[j].trim() });
        j++;
      }
      blocks.push({ type: "li", line: n, end: j, depth: Math.floor(li[1].length / 2), ordered: /\d/.test(li[2]), lines, text: lines.map((x) => x.text).join(" ") });
      i = j;
      continue;
    }
    if (/^\s{0,3}>/.test(s)) {
      flush();
      const lines = [];
      let j = i;
      while (j < L.length && /^\s{0,3}>/.test(L[j])) {
        lines.push({ n: j + 1, text: L[j].replace(/^\s{0,3}>\s?/, "") });
        j++;
      }
      blocks.push({ type: "quote", line: n, end: j, lines, text: lines.map((x) => x.text).join(" ") });
      i = j;
      continue;
    }
    if (!para) para = { type: "para", line: n, end: n, lines: [] };
    para.lines.push({ n, text: s.trim() });
    para.end = n;
    para.text = para.lines.map((x) => x.text).join(" ");
    i++;
  }
  flush();
  return { lines: L, frontmatter: fm, blocks };
}

/** Prose with markup, links, URLs and inline code taken out, so words and sentences can be counted. */
function plain(s) {
  return String(s)
    .replace(/!\[([^\]]*)\]\([^)]*\)/g, "$1")
    .replace(/\[([^\]]+)\]\([^)]*\)/g, "$1")
    .replace(/\[([^\]]+)\]\[[^\]]*\]/g, "$1")
    .replace(/<(https?:[^>]+)>/g, "")
    .replace(/https?:\/\/[^\s)>\]]+/g, "")
    .replace(/`+([^`]*)`+/g, (_, c) => c.trim().replace(/\s+/g, "_"))
    .replace(/<\/?[A-Za-z][^>]*>/g, "")
    .replace(/(\*\*|__)(.+?)\1/g, "$2")
    .replace(/(^|[\s(])\*([^*\s][^*]*?)\*(?=[\s).,;:!?]|$)/g, "$1$2")
    .replace(/\s+/g, " ")
    .trim();
}

const ABBR = new Set(["e.g", "i.e", "etc", "vs", "dr", "mr", "mrs", "ms", "no", "fig", "approx", "cf", "al", "st", "inc", "ltd"]);
/** Sentences of a block with the line each starts on. */
function sentencesOf(block) {
  const parts = block.lines ?? [{ n: block.line, text: block.text }];
  let joined = "";
  const starts = [];
  for (const p of parts) {
    starts.push({ at: joined.length, n: p.n });
    joined += (joined ? " " : "") + p.text;
  }
  const lineAt = (idx) => {
    let n = starts[0].n;
    for (const s of starts) if (s.at <= idx) n = s.n;
    return n;
  };
  // mask inline code and links first, keeping offsets by replacing with same-length filler
  const keep = joined.replace(/`[^`]*`|\]\([^)]*\)|https?:\/\/[^\s)>\]]+/g, (m) => "x".repeat(m.length));
  const out = [];
  let from = 0;
  const re = /[.!?]["')\]]*(?=\s+(?:["'(\[]?[A-Z0-9]|`))/g;
  let m;
  while ((m = re.exec(keep))) {
    const end = m.index + m[0].length;
    const before = keep.slice(from, m.index).split(/\s+/).pop().toLowerCase().replace(/^[("'[]+/, "");
    if (m[0][0] === "." && (ABBR.has(before) || /^[a-z]$/i.test(before) || /^\d+$/.test(before))) continue;
    out.push({ at: from, end });
    from = end;
  }
  if (from < joined.length) out.push({ at: from, end: joined.length });
  return out
    .map(({ at, end }) => {
      const raw = joined.slice(at, end).trim();
      const t = plain(raw);
      return { text: t, raw, line: lineAt(at + (joined.slice(at, end).length - joined.slice(at, end).trimStart().length)), words: t ? t.split(/\s+/).length : 0 };
    })
    .filter((s) => s.words > 0);
}

// ---------------------------------------------------------------- document kind and slots

function detectKind(file, text) {
  const f = (file || "").toLowerCase();
  const b = path.basename(f);
  if (/^readme(\.|$)/.test(b)) return "readme";
  if (/commit_editmsg|merge_msg|squash_msg/.test(b)) return "commit";
  if (/\/(articles?|posts?|blog)\//.test(f)) return "post";
  if (/\/(docs?|guides?)\//.test(f)) return "guide";
  if (/(^|\/)(skill|claude|agents)\.md$|\/(skills|agents|rules|roles)\//.test(f)) return "instructions";
  return "doc";
}
const KIND_SLOT = { readme: "body", post: "body", guide: "body", doc: "body", instructions: "body", reply: "reply", commit: "commit", ui: "ui", short: "short" };
const KINDS = Object.keys(KIND_SLOT);

// ---------------------------------------------------------------- the client

export function make({ settings = {}, push = () => {}, cwd, act, kitDir }) {
  const startDir = path.resolve(cwd || process.cwd());
  const canAct = !!act;
  const needAct = (what) => {
    if (!canAct) notInThisAsk(what);
  };
  const track = (kind, detail, started) => push({ kind, detail: String(detail).slice(0, 200), ms: Date.now() - started });

  const resolvePath = (p) => path.resolve(startDir, expand(p));
  const looksLikePath = (s) => !/\n/.test(s) && s.length < 1024 && !/\s{2,}/.test(s) && (/^(~|\.{1,2})?\//.test(s) || /^[\w.@-]+(\/[\w.@-]+)*\.[A-Za-z0-9]{1,8}$/.test(s));

  /** A document: `ref` is a file path (relative to the folder the agent works in) or the text itself. */
  function load(ref, name) {
    if (ref && typeof ref === "object" && typeof ref.text === "string") return { file: ref.file || null, name: ref.name || "text.md", text: ref.text };
    if (typeof ref !== "string" || !ref) throw new Error("pass a file path or the text");
    if (looksLikePath(ref)) {
      const file = resolvePath(ref);
      if (SECRET_FILE.test(file)) refuse(`${path.basename(file)} looks like a credential file`);
      let st;
      try {
        st = fs.statSync(file);
      } catch {
        throw new Error(`no such file: ${ref} (relative paths are read from ${startDir}); pass the text itself if it is not a file`);
      }
      if (!st.isFile()) throw new Error(`${ref} is not a file`);
      if (st.size > MAX_BYTES) throw new Error(`${ref} is over ${MAX_BYTES} bytes`);
      return { file, name: file, text: fs.readFileSync(file, "utf8") };
    }
    return { file: null, name: name || "text.md", text: ref };
  }
  const tilde = (p) => (p && p.startsWith(home() + "/") ? "~" + p.slice(home().length) : p);

  // ---- the rules file

  /** The plain-writing rules the investigator reads: the file WRITING_RULES points at (the kit's own rules/plain-writing.md by default). */
  function ruleset() {
    const where = settings.WRITING_RULES || path.join(kitDir || path.dirname(new URL(import.meta.url).pathname), "rules", "plain-writing.md");
    const file = resolvePath(where);
    let text;
    try {
      text = fs.readFileSync(file, "utf8");
    } catch {
      throw new Error(`the rules file ${where} (setting WRITING_RULES) cannot be read`);
    }
    return { file: tilde(file), lines: text.split("\n").length, text };
  }

  // ---- the kit's programs: slop-lint and claim-diff, Python packages in tools/<name>
  //
  // The first call builds a program's environment with `uv sync` (tools/<name>/.venv), and again after the
  // kit's uv.lock or pyproject.toml changes. Every call then runs the program in that environment directly:
  // about 120 ms a call, against 170 ms through `uv run` and 150 ms through `uvx`.
  const toolsDir = path.join(kitDir || path.dirname(new URL(import.meta.url).pathname), "tools");
  const builds = new Map();
  function build(name) {
    const dir = path.join(toolsDir, name);
    const bin = path.join(dir, ".venv", "bin", name);
    const stamp = path.join(dir, ".venv", ".synced");
    const mtime = (f) => { try { return fs.statSync(f).mtimeMs; } catch { return -1; } };
    if (fs.existsSync(bin) && mtime(stamp) >= Math.max(mtime(path.join(dir, "uv.lock")), mtime(path.join(dir, "pyproject.toml")))) return Promise.resolve({ bin });
    return run("uv", ["sync", "--frozen", "--no-dev", "--quiet", "--project", dir], { timeoutMs: 300_000 }).then((r) => {
      if (r.missing) return { why: `uv is not installed; the kit runs its own ${name} (tools/${name}) with uv` };
      if (r.code !== 0 || !fs.existsSync(bin)) return { why: `uv sync for ${name} failed (exit ${r.code}): ${clip(r.err || r.out, 300)}` };
      fs.writeFileSync(stamp, "");
      return { bin };
    });
  }
  async function tool(name, args, opts) {
    if (!builds.has(name)) builds.set(name, build(name));
    const b = await builds.get(name);
    if (!b.bin) {
      builds.delete(name);
      return { code: 127, out: "", err: b.why, missing: true, why: b.why };
    }
    return run(b.bin, args, opts);
  }

  // ---- slop-lint

  // WRITING_LINT_RULES, when set, is a rules file for slop-lint itself (its --rules option); empty uses the built-in rules.
  const lintRulesArgs = () => (settings.WRITING_LINT_RULES ? ["--rules", resolvePath(settings.WRITING_LINT_RULES)] : []);

  let rulesCache = null;
  async function rules() {
    if (rulesCache) return rulesCache;
    const r = await tool("slop-lint", [...lintRulesArgs(), "--list-rules"]);
    if (r.missing) throw new Error(`slop-lint did not run: ${r.why}`);
    const out = new Map();
    for (const line of r.out.split("\n")) {
      const [id, severity, kind, fix] = line.split("\t");
      if (!id) continue;
      if (!out.has(id)) out.set(id, { id, check: CHECK[id] || kind, fix, lintSeverity: severity });
    }
    rulesCache = [...out.values()];
    return rulesCache;
  }

  async function slopLint(text, name) {
    const started = Date.now();
    const r = await tool("slop-lint", [...lintRulesArgs(), "--json", "--min-severity", "info", "--stdin-filename", name], { input: text });
    track("slop-lint", name, started);
    if (r.missing) throw new Error(`slop-lint did not run: ${r.why}`);
    if (r.code > 1 || !r.out.trim()) throw new Error(`slop-lint failed (exit ${r.code}): ${clip(r.err || r.out, 300)}`);
    return JSON.parse(r.out);
  }

  const LINT_LEVEL = { info: 0, warn: 1, error: 2 };

  /**
   * slop-lint's own verdict on a document, the way `slop-lint --fail-on <level>` decides it: the findings at or above
   * `failOn` (info, warn or error; default error). The kit's grading table is not applied; this is the program's gate.
   */
  async function gate(ref, o = {}) {
    const failOn = o.failOn ?? "error";
    if (!(failOn in LINT_LEVEL)) throw new Error("failOn must be info, warn or error");
    const d = load(ref, o.name);
    let raw;
    try {
      raw = await slopLint(d.text, /\.(md|markdown|html?)$/i.test(d.name) ? d.name : "text.md");
    } catch (e) {
      // slop-lint missing or failing is a check that did not run here, not a failed document.
      return { file: d.file ? tilde(d.file) : null, failOn, ok: true, ran: false, why: e.message, findings: [], belowFailOn: 0 };
    }
    const findings = raw
      .filter((x) => (LINT_LEVEL[x.severity] ?? 0) >= LINT_LEVEL[failOn])
      .sort((a, b) => a.line - b.line || a.col - b.col)
      .map((x) => ({ id: x.id, line: x.line, col: x.col, severity: x.severity, span: clip(mask(String(x.match ?? "")), 140), why: mask(x.message), fix: x.fix ?? "" }));
    return { file: d.file ? tilde(d.file) : null, failOn, ok: !findings.length, findings, belowFailOn: raw.length - findings.length };
  }

  /** The gate's result as lines a person reads. */
  function gateText(r) {
    const name = r.file ?? "the text";
    if (r.ran === false) return `slop-lint (fails on ${r.failOn}): not run on ${name}: ${r.why}`;
    if (r.ok) return `slop-lint (fails on ${r.failOn}): ${name} passes.`;
    return [`slop-lint (fails on ${r.failOn}): ${r.findings.length} finding(s) in ${name}. Fix each:`, ...r.findings.map((f) => `line ${f.line}:${f.col} ${f.id} (${f.severity}): "${f.span}". ${f.why}${f.fix ? ` Fix: ${f.fix}` : ""}`)].join("\n");
  }

  const FM_TEXT = ["title", "description", "summary", "summary1", "summary2", "summary3", "subtitle", "tagline", "lede", "excerpt", "deck", "agentLine"];

  /**
   * The lint findings for one document, graded. `kind` is where the text lives (readme, post, guide, doc, reply, commit, ui, short;
   * found from the path when left out) and `author` is owner, possibly-owner, model or unknown.
   */
  async function lint(ref, o = {}) {
    const d = load(ref, o.name);
    const kind = o.kind || detectKind(d.file, d.text);
    if (!KIND_SLOT[kind]) throw new Error(`kind must be one of ${KINDS.join(", ")}`);
    const author = o.author || "unknown";
    const doc = parse(d.text);
    const L = doc.lines;
    const raw = await slopLint(d.text, /\.(md|markdown|html?)$/i.test(d.name) ? d.name : "text.md");
    // Frontmatter values are skipped by the lint; read the ones that are copy (title, summary, description) as a second document.
    const fmFindings = [];
    if (doc.frontmatter) {
      const fields = doc.frontmatter.fields.filter((f) => FM_TEXT.includes(f.key) && f.value);
      if (fields.length) {
        const synth = [];
        const map = new Map();
        for (const f of fields) {
          synth.push(f.key === "title" ? `# ${f.value}` : f.value, "");
          map.set(synth.length - 1, f);
        }
        const extra = await slopLint(synth.join("\n"), "frontmatter.md");
        for (const x of extra) {
          const f = map.get(x.line);
          if (f) fmFindings.push({ ...x, line: f.line, fm: f.key });
        }
      }
    }
    const R = await rules();
    const fixOf = (id) => R.find((r) => r.id === id)?.fix || "";
    for (const b of doc.blocks) {
      if (!["para", "li", "quote", "heading", "table"].includes(b.type)) continue;
      for (const ln of b.lines ?? [{ n: b.line, text: b.text }]) {
        const t = L[ln.n - 1] ?? "";
        const hide = t.replace(/`[^`]*`|https?:\/\/[^\s)>\]]+/g, (m) => " ".repeat(m.length));
        for (const e of EXTRA) {
          e.re.lastIndex = 0;
          for (const m of hide.matchAll(e.re)) {
            const x = { id: e.id, line: ln.n, col: m.index + 1, end_col: m.index + 1 + m[0].length, severity: "warn", message: e.message.replace("{match}", m[0]), fix: fixOf(e.id), match: m[0], via: "kit" };
            if (!raw.some((y) => y.id === x.id && y.line === x.line && x.col < y.end_col && y.col < x.end_col)) raw.push(x);
          }
        }
      }
    }
    const blockAt = (line) => doc.blocks.find((b) => line >= b.line && line <= b.end);
    const seen = new Map();
    const all = [];
    for (const x of [...raw, ...fmFindings]) {
      const span = String(x.match ?? "");
      const key = `${x.id}|${x.line}|${x.fm || ""}`;
      const dupe = (seen.get(key) || []).find((y) => x.col < y.end_col && y.col < x.end_col);
      if (dupe) {
        if ((LINT_ORDER[x.severity] ?? 3) < (LINT_ORDER[dupe.severity] ?? 3)) Object.assign(dupe, x);
        continue;
      }
      seen.set(key, [...(seen.get(key) || []), x]);
      all.push(x);
    }
    const findings = [];
    for (const x of all) {
      const span = String(x.match ?? "");
      const b = x.fm ? null : blockAt(x.line);
      let slot = KIND_SLOT[kind];
      if (x.fm) slot = x.fm === "title" ? "title" : slot;
      else if (b?.type === "heading") slot = "title";
      else if (b?.type === "para" && x.line === b.line) {
        const lead = /^\*\*[^*]+\*\*/.exec(L[x.line - 1].trimStart());
        const off = L[x.line - 1].length - L[x.line - 1].trimStart().length;
        if (lead && x.col - 1 >= off && x.col - 1 < off + lead[0].length) slot = "title";
      }
      const lineText = x.fm ? "" : L[x.line - 1] ?? "";
      const f = {
        id: x.id,
        check: CHECK[x.id] || "rule",
        line: x.line,
        col: x.col,
        span: clip(mask(span), 140),
        slot,
        lintSeverity: x.severity,
        why: mask(x.message),
        fix: x.fix,
        context: x.fm ? `frontmatter ${x.fm}` : clip(mask(lineText.trim()), 160),
        ...(x.via ? { via: x.via } : {}),
        spanFound: x.fm ? true : lineText.includes(span) || lineText.includes(span.trim()),
      };
      const g = gradeOf(f);
      f.grade = g.grade;
      f.table = g.row;
      if (g.confirm) f.confirm = g.confirm;
      findings.push(f);
    }
    const lowered = [];
    let kept = findings;
    if (author === "owner") {
      lowered.push(...findings.map((f) => ({ ...f, lowered: "author is the owner" })));
      kept = [];
    } else if (author === "possibly-owner") {
      lowered.push(...findings.filter((f) => f.grade !== "block").map((f) => ({ ...f, lowered: "possibly the owner: only table blocks are reported" })));
      kept = findings.filter((f) => f.grade === "block");
    }
    kept.sort((a, b) => SEV_ORDER[a.grade] - SEV_ORDER[b.grade] || a.line - b.line || a.col - b.col);
    const counts = { block: 0, fix: 0, note: 0 };
    const byRule = {};
    for (const f of kept) {
      counts[f.grade]++;
      const r = (byRule[f.id] ||= { count: 0, block: 0, fix: 0, note: 0, check: f.check, lines: [] });
      r.count++;
      r[f.grade]++;
      if (r.lines.length < 12) r.lines.push(f.line);
    }
    const max = o.max ?? 40;
    const shown = o.grade ? kept.filter((f) => o.grade.split(",").includes(f.grade)) : kept;
    return {
      file: d.file ? tilde(d.file) : null,
      kind,
      author,
      lines: L.length,
      mechanical: counts.block ? "REVISE" : "PASS",
      verdictNote: "PASS and REVISE cover the lint's rules only. FACT, PLACE, USE and the judgement ids in `notChecked` are not read by this script.",
      counts,
      toConfirm: kept.filter((f) => f.grade === "block" && (f.check === "judgement" || f.confirm)).length,
      byRule,
      findings: shown.slice(0, max),
      cut: Math.max(0, shown.length - max),
      lowered: lowered.length ? { count: lowered.length, why: lowered[0].lowered } : undefined,
      notChecked: JUDGEMENT_ONLY,
    };
  }

  // ---- structure

  const STOP = new Set("a an the and or of to in on for with at by from as is are was were be been it its this that these those i you we they he she not no do does did can could should would will my your our their me us them what which who how why when where there here about into over under than then so if but also any all some each every more most other such only own same too very just use used using".split(" "));
  const words = (s) => (s.toLowerCase().replace(/['’]s\b/g, "").match(/[a-z0-9][a-z0-9'-]*/g) || []);
  const content = (s) => words(s).filter((w) => w.length > 2 && !STOP.has(w));
  const stem = (w) => w.replace(/(ing|ed|es|s)$/, "");
  const stats = (xs) => {
    if (!xs.length) return null;
    const a = [...xs].sort((x, y) => x - y);
    const mean = xs.reduce((s, v) => s + v, 0) / xs.length;
    const sd = Math.sqrt(xs.reduce((s, v) => s + (v - mean) ** 2, 0) / xs.length);
    return { n: xs.length, mean: +mean.toFixed(1), median: a[Math.floor(a.length / 2)], stdev: +sd.toFixed(1), min: a[0], max: a[a.length - 1] };
  };
  const NUMWORD = /^(\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s+(ways?|things?|reasons?|lessons?|tips?|steps?|mistakes?|rules?|questions?|patterns?)\b/i;
  const SMALL = new Set("a an and as at but by for from in into of on or the to with vs via".split(" "));

  function headingFlags(h) {
    const t = plain(h.text);
    const flags = [];
    const ws = t.split(/\s+/).filter(Boolean);
    const big = ws.filter((w) => !SMALL.has(w.toLowerCase()) && w.length > 3);
    if (big.length >= 3 && big.filter((w) => /^[A-Z]/.test(w)).length / big.length >= 0.75) flags.push({ id: "P-SLOGAN-HEADING", why: "title case; headings are sentence case" });
    if (/[.]$/.test(t) && ws.length > 3) flags.push({ id: "P-SLOGAN-HEADING", why: "a heading that is a full sentence with a full stop" });
    if (/^[^:]{1,30}:\s+\S.{12,}/.test(t) && ws.length > 5) flags.push({ id: "P-SLOGAN-HEADING", why: "a name with a colon and a pitch" });
    if (/,\s*(not|and what|but)\s|\bnot\b.+\bbut\b|\brather than\b/i.test(t)) flags.push({ id: "P-SLOGAN-HEADING", why: "parallel halves or a contrast" });
    if (NUMWORD.test(t)) flags.push({ id: "P-TEASER", why: "a list title that promises a count" });
    else if (/\?$/.test(t)) flags.push({ id: "P-TEASER", why: "a question heading; fine in a how-to, a tease when the next sentence answers it" });
    else if (/^(here'?s|the (secret|truth|real))\b/i.test(t)) flags.push({ id: "P-TEASER", why: "a heading that promises a point instead of stating it" });
    return flags;
  }

  /** The outline and the numbers of one document. */
  function structure(ref, o = {}) {
    const d = load(ref, o.name);
    const doc = parse(d.text);
    const bl = doc.blocks;
    const prose = bl.filter((b) => ["para", "li", "quote"].includes(b.type));
    const sents = [];
    for (const b of prose) for (const s of sentencesOf(b)) sents.push({ ...s, type: b.type, block: b.line });
    const totalWords = sents.reduce((s, x) => s + x.words, 0);
    const headings = bl.filter((b) => b.type === "heading");
    // sections: from a heading to the next heading of any level (own text), and to the next of the same or higher level (total)
    const outline = headings.map((h, k) => {
      const next = headings[k + 1];
      const endOwn = next ? next.line - 1 : doc.lines.length;
      const endAll = headings.slice(k + 1).find((x) => x.level <= h.level);
      const own = bl.filter((b) => b.line > h.line && b.line <= endOwn);
      const ownSents = sents.filter((s) => s.block > h.line && s.block <= endOwn);
      const ownWords = ownSents.reduce((s, x) => s + x.words, 0);
      const totalEnd = endAll ? endAll.line - 1 : doc.lines.length;
      const tw = sents.filter((s) => s.block > h.line && s.block <= totalEnd).reduce((s, x) => s + x.words, 0);
      const bodyText = own.filter((b) => ["para", "li", "quote", "table"].includes(b.type)).map((b) => b.text).join(" ");
      const ht = [...new Set(content(plain(h.text)).map(stem))];
      const bt = new Set(content(plain(bodyText)).map(stem));
      const found = ht.filter((w) => bt.has(w));
      return {
        line: h.line, level: h.level, heading: plain(h.text), ownWords, totalWords: tw,
        paragraphs: own.filter((b) => b.type === "para").length, listItems: own.filter((b) => b.type === "li").length,
        tables: own.filter((b) => b.type === "table").length, codeBlocks: own.filter((b) => b.type === "code").length,
        ...(ownWords === 0 && !own.some((b) => b.type === "table" || b.type === "code") ? { noBody: true } : {}),
        ...(ht.length >= 2 ? { headingTermsInBody: `${found.length}/${ht.length}`, headingTermsMissing: ht.filter((w) => !bt.has(w)) } : {}),
      };
    });
    const preamble = (() => {
      const first = headings[0];
      const own = sents.filter((s) => !first || s.block < first.line);
      return own.reduce((s, x) => s + x.words, 0);
    })();
    const paras = bl.filter((b) => b.type === "para");
    const perPara = paras.map((b) => sentencesOf(b).length).filter((x) => x > 0);
    const longParas = paras.filter((b) => sentencesOf(b).length > 6).map((b) => ({ line: b.line, sentences: sentencesOf(b).length }));
    const lens = sents.map((s) => s.words);
    // repeats
    const norm = (t) => content(t).map(stem).join(" ");
    const cand = sents.filter((s) => s.words >= 5).slice(0, 1500).map((s) => ({ ...s, key: norm(s.text), set: new Set(content(s.text).map(stem)) }));
    const exact = new Map();
    for (const s of cand) {
      if (!s.key) continue;
      (exact.get(s.key) || exact.set(s.key, []).get(s.key)).push(s);
    }
    const exactRepeats = [...exact.values()].filter((g) => g.length > 1).map((g) => ({ lines: g.map((s) => s.line), text: clip(g[0].text, 140) }));
    const near = [];
    for (let a = 0; a < cand.length && near.length < 30; a++) {
      for (let b = a + 1; b < cand.length; b++) {
        if (cand[a].key === cand[b].key || cand[a].set.size < 5 || cand[b].set.size < 5) continue;
        let inter = 0;
        for (const w of cand[a].set) if (cand[b].set.has(w)) inter++;
        const sim = inter / (cand[a].set.size + cand[b].set.size - inter);
        if (sim >= 0.6) near.push({ similarity: +sim.toFixed(2), a: { line: cand[a].line, text: clip(cand[a].text, 110) }, b: { line: cand[b].line, text: clip(cand[b].text, 110) } });
      }
    }
    near.sort((x, y) => y.similarity - x.similarity);
    const dupHeadings = Object.entries(outline.reduce((m, h) => ((m[h.heading.toLowerCase()] ||= []).push(h.line), m), {})).filter(([, v]) => v.length > 1).map(([heading, lines]) => ({ heading, lines }));
    // format
    const rawProse = prose.map((b) => b.lines.map((x) => x.text).join(" ")).join(" ");
    const bold = (rawProse.match(/(\*\*|__)[^*_]+\1/g) || []).length;
    const liWords = sents.filter((s) => s.type === "li").reduce((s, x) => s + x.words, 0);
    const inlineHeader = bl.filter((b) => b.type === "li" && /^(\*\*|__)[^*_]+(:)?\1:?\s/.test(b.text)).length;
    const boldLeadIns = paras.filter((b) => /^\*\*[^*]+\*\*/.test(b.text) && !/^\*\*[^*]+:\*\*|^\*\*[^*]+\*\*:/.test(b.text)).map((b) => ({ line: b.line, text: clip(/^\*\*([^*]+)\*\*/.exec(b.text)[1], 80) }));
    const sorted = [...sents].sort((x, y) => y.words - x.words);
    const lastPara = [...bl].reverse().find((b) => b.type === "para");
    const lastSents = lastPara ? sentencesOf(lastPara) : [];
    const fmCopy = (doc.frontmatter?.fields || []).filter((f) => FM_TEXT.includes(f.key)).map((f) => ({ line: f.line, key: f.key, text: clip(mask(f.value), 160) }));
    return {
      file: d.file ? tilde(d.file) : null,
      kind: o.kind || detectKind(d.file, d.text),
      lines: doc.lines.length,
      words: totalWords,
      sentences: sents.length,
      frontmatterCopy: fmCopy.length ? fmCopy : undefined,
      opening: bl.find((b) => b.type === "para") ? clip(sentencesOf(bl.find((b) => b.type === "para"))[0]?.text, 200) : null,
      closing: lastSents.length ? { line: lastSents[lastSents.length - 1].line, text: clip(lastSents[lastSents.length - 1].text, 200) } : null,
      wordsBeforeFirstHeading: preamble,
      outline,
      headingFlags: headings.flatMap((h) => headingFlags(h).map((f) => ({ line: h.line, heading: plain(h.text), ...f, check: "candidate" }))),
      duplicateHeadings: dupHeadings,
      paragraphs: { count: paras.length, sentencesPerParagraph: stats(perPara), over6Sentences: longParas.slice(0, 10) },
      sentenceLength: { ...stats(lens), longest: sorted.slice(0, 3).map((s) => ({ line: s.line, words: s.words, text: clip(s.text, 100) })), over40Words: sents.filter((s) => s.words > 40).length },
      repeats: { exactSentences: exactRepeats.slice(0, 10), nearSentences: near.slice(0, 10), nearTotal: near.length },
      format: {
        boldSpans: bold, boldPer100Words: totalWords ? +((bold * 100) / totalWords).toFixed(1) : 0,
        listItems: bl.filter((b) => b.type === "li").length, listShareOfWords: totalWords ? +(liWords / totalWords).toFixed(2) : 0,
        inlineHeaderBullets: inlineHeader, boldLeadIns: boldLeadIns.slice(0, 8), tables: bl.filter((b) => b.type === "table").length, codeBlocks: bl.filter((b) => b.type === "code").length,
        emDashes: (rawProse.match(/—/g) || []).length, emoji: (rawProse.match(/\p{Extended_Pictographic}/gu) || []).length,
      },
      note: "headingFlags and repeats are candidates from word counts. Whether a section answers its heading, or a repeat is the same point, is for the reader to judge.",
    };
  }

  // ---- compare: facts of the original that are missing from a rewrite, and facts that are new

  const NAME_SKIP = new Set("I A An The This That These Those It Its We You They He She My Our Your Their If But And Or So As At In On For To Of Is Are Was Were Not No Yes When Where What Which Who How Why Then There Here Also Each Every Some Any All One Two".split(" "));
  const SLASH_OK = /^(and\/or|either\/or|km\/h|s\/he|w\/o|i\/o|input\/output|true\/false|yes\/no|read\/write|on\/off|he\/she|his\/her|client\/server|n\/a)$/i;

  function facts(text) {
    const doc = parse(text);
    const nonCode = doc.blocks.filter((b) => b.type !== "code" && b.type !== "comment" && b.type !== "rule");
    const fmText = (doc.frontmatter?.fields || []).filter((f) => FM_TEXT.includes(f.key)).map((f) => f.value).join("\n");
    const rawAll = nonCode.map((b) => (b.lines ? b.lines.map((x) => x.text).join("\n") : b.text)).join("\n") + "\n" + fmText;
    const proseText = plain(rawAll);
    const out = { numbers: new Map(), links: new Map(), code: new Map(), paths: new Map(), names: new Map(), headings: new Map() };
    const add = (k, key, shown) => {
      if (!key) return;
      const e = out[k].get(key);
      if (e) e.count++;
      else out[k].set(key, { shown: shown ?? key, count: 1 });
    };
    for (const m of proseText.matchAll(/(?<![\w./:#@-])(\d{4}-\d{2}-\d{2}|\d{1,2}:\d{2}(?::\d{2})?|\d[\d,]*(?:\.\d+)?)(%|\s?(?:km\/h|mph|ms|min|kb|mb|gb|tb|[a-zA-Zµ°]{1,12}))?/g)) {
      const num = m[1].replace(/,(?=\d{3})/g, "");
      if (/^\d$/.test(num) && !m[2]) continue;
      add("numbers", num, m[0].trim());
    }
    for (const m of rawAll.matchAll(/\]\(\s*<?([^)\s>]+)>?[^)]*\)|(https?:\/\/[^\s)>\]]+)|<(https?:[^>]+)>/g)) {
      const u = (m[1] || m[2] || m[3]).replace(/[.,;:]+$/, "");
      if (u && !u.startsWith("#")) add("links", u);
    }
    for (const m of rawAll.matchAll(/`([^`\n]+)`/g)) add("code", m[1].trim());
    for (const b of doc.blocks.filter((x) => x.type === "code")) add("code", `[block ${b.lang || "text"}] ${b.text.split("\n")[0].trim()} (${b.text.split("\n").length} lines)`, `[${b.lang || "text"} block of ${b.text.split("\n").length} lines] ${clip(b.text.split("\n")[0].trim(), 60)}`);
    for (const m of (proseText + "\n" + [...out.code.values()].map((v) => v.shown).join("\n")).matchAll(/(?<![\w@:/])((?:~|\.{1,2})?\/?[\w.@-]+(?:\/[\w.@-]+)+\/?|[\w-]+\.(?:md|mjs|cjs|js|ts|tsx|rs|toml|json|ya?ml|sh|py|txt|css|html))(?![\w/])/g)) {
      const p = m[1];
      if (SLASH_OK.test(p) || /^\d+\/\d+/.test(p) || /^[\d.]+$/.test(p)) continue;
      if (!/[.~]/.test(p) && p.length < 8 && !/[A-Z]/.test(p)) continue;
      add("paths", p.replace(/[.,;:]+$/, ""));
    }
    for (const b of nonCode.filter((x) => x.type === "heading")) add("headings", plain(b.text).toLowerCase(), plain(b.text));
    for (const sentence of sentencesOf({ lines: plain(rawAll).split("\n").map((t, k) => ({ n: k + 1, text: t })) })) {
      const toks = [...sentence.text.matchAll(/[A-Z@][A-Za-z0-9]*(?:[-_][A-Za-z0-9]+)*/g)];
      toks.forEach((t, idx) => {
        const w = t[0];
        const first = t.index === 0;
        const inner = /[a-z][A-Z]|\d|[-_]|^[A-Z]{2,}$/.test(w);
        if (NAME_SKIP.has(w) || w.length < 2) return;
        if (first && !inner) return;
        add("names", w);
      });
    }
    return out;
  }

  // Items of `a` that `b` holds fewer times (numbers, links, code and paths count occurrences; names and headings are a set).
  const diffSets = (a, b, ci, counted) => {
    const bm = new Map([...b.entries()].map(([k, v]) => [ci ? k.toLowerCase() : k, v.count]));
    const out = [];
    for (const [k, v] of a.entries()) {
      const have = bm.get(ci ? k.toLowerCase() : k) ?? 0;
      if (counted ? have < v.count : have === 0) out.push(counted && have > 0 ? `${v.shown} (${v.count} in one text, ${have} in the other)` : v.shown);
    }
    return out;
  };

  /** What of the original's numbers, links, code, paths and names is gone from the rewrite, and what the rewrite adds that neither the original nor the context holds. Also runs claim-diff. */
  async function compare(original, rewrite, o = {}) {
    const a = load(original, "original.md");
    const b = load(rewrite, "rewrite.md");
    const ctxTexts = (o.context ? [].concat(o.context) : []).map((c) => load(c, "context.md").text);
    const A = facts(a.text);
    const B = facts(b.text);
    const C = ctxTexts.length ? facts(ctxTexts.join("\n\n")) : null;
    const ctxRaw = ctxTexts.join("\n").toLowerCase();
    const result = { missing: {}, added: {}, addedFromContext: {} };
    for (const k of ["numbers", "links", "code", "paths", "names"]) {
      const counted = k !== "names";
      result.missing[k] = diffSets(A[k], B[k], k === "paths" || k === "links", counted).map((v) => v.replace("in one text, ", "in the original, ").replace(/ in the other\)/, " in the rewrite)"));
      const add = diffSets(B[k], A[k], k === "paths" || k === "links", counted).map((v) => v.replace("in one text, ", "in the rewrite, ").replace(/ in the other\)/, " in the original)"));
      const inCtx = [];
      const fresh = [];
      for (const v of add) {
        const key = [...B[k].entries()].find(([kk, sv]) => v.startsWith(sv.shown))?.[0] ?? v;
        (C && (C[k].has(key) || ctxRaw.includes(String(key).toLowerCase())) ? inCtx : fresh).push(v);
      }
      result.added[k] = fresh;
      if (inCtx.length) result.addedFromContext[k] = inCtx;
    }
    result.headings = { missing: diffSets(A.headings, B.headings, false, false), added: diffSets(B.headings, A.headings, false, false) };
    // claim-diff
    let claimDiff = null;
    if (a.text === b.text) claimDiff = { certain: 0, unsure: 0, note: "the two texts are identical, claim-diff was not run" };
    else {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "prose-compare-"));
    try {
      fs.writeFileSync(path.join(tmp, "original.md"), a.text);
      fs.writeFileSync(path.join(tmp, "rewrite.md"), b.text);
      const args = ["--json"];
      ctxTexts.forEach((t, k) => {
        fs.writeFileSync(path.join(tmp, `context${k}.md`), t);
        args.push("--context", path.join(tmp, `context${k}.md`));
      });
      args.push(path.join(tmp, "original.md"), path.join(tmp, "rewrite.md"));
      const r = await tool("claim-diff", args);
      if (r.missing) claimDiff = { error: `claim-diff did not run (${r.why}); only the lists above were checked` };
      else {
        try {
          const j = JSON.parse(r.out);
          const pick = (x) => ({ certainty: x.certainty, where: x.where, reason: x.reason, detail: x.detail, text: clip(mask(x.text), 140) });
          claimDiff = {
            certain: j.certain, unsure: j.unsure,
            dropped: j.dropped.filter((x) => x.certainty === "certain").slice(0, 15).map(pick),
            added: j.added.filter((x) => x.certainty === "certain").slice(0, 15).map(pick),
            unsureItems: [...j.dropped, ...j.added].filter((x) => x.certainty === "unsure").slice(0, 10).map(pick),
            note: "certain: a number, time, unit, name or qualifier was dropped, or a claim was added that neither text nor context supports. unsure: decide by reading the two texts.",
          };
        } catch {
          claimDiff = { error: `claim-diff gave no JSON (exit ${r.code}): ${clip(r.err || r.out, 200)}` };
        }
      }
    } finally {
      fs.rmSync(tmp, { recursive: true, force: true });
    }
    }
    const lost = ["numbers", "links", "code", "paths", "names"].flatMap((k) => result.missing[k].map((v) => `${k}: ${v}`));
    const invented = ["numbers", "links", "code", "paths", "names"].flatMap((k) => result.added[k].map((v) => `${k}: ${v}`));
    return {
      original: { file: a.file ? tilde(a.file) : null, words: words(plain(a.text)).length },
      rewrite: { file: b.file ? tilde(b.file) : null, words: words(plain(b.text)).length },
      verdict: lost.length || invented.length || claimDiff?.certain ? "CHECK" : "facts kept",
      missing: Object.fromEntries(Object.entries(result.missing).map(([k, v]) => [k, v.slice(0, 25)])),
      added: Object.fromEntries(Object.entries(result.added).map(([k, v]) => [k, v.slice(0, 25)])),
      addedFromContext: result.addedFromContext,
      headings: { missing: result.headings.missing.slice(0, 15), added: result.headings.added.slice(0, 15) },
      counts: { missing: lost.length, added: invented.length },
      claimDiff,
      note: "Missing numbers, links, code, paths and names go back in unless the review marked the sentence for cutting. Added ones come out unless the context holds them. Names are capitalised words, so a reworded sentence can list a name that only moved: read the two texts.",
    };
  }

  // ---- diff-scope: which changed lines no finding names

  const normLine = (s) => s.trim().replace(/\s+/g, " ");
  function lineDiff(A, B) {
    const n = A.length;
    const m = B.length;
    if (n * m > 16_000_000) throw new Error(`too long to diff line by line (${n} x ${m} lines); compare a section at a time`);
    const NA = A.map(normLine);
    const NB = B.map(normLine);
    let pre = 0;
    while (pre < n && pre < m && NA[pre] === NB[pre]) pre++;
    let suf = 0;
    while (suf < n - pre && suf < m - pre && NA[n - 1 - suf] === NB[m - 1 - suf]) suf++;
    const a = NA.slice(pre, n - suf);
    const b = NB.slice(pre, m - suf);
    const w = b.length + 1;
    const T = new Uint32Array((a.length + 1) * w);
    for (let i = a.length - 1; i >= 0; i--) for (let j = b.length - 1; j >= 0; j--) T[i * w + j] = a[i] === b[j] ? T[(i + 1) * w + j + 1] + 1 : Math.max(T[(i + 1) * w + j], T[i * w + j + 1]);
    const hunks = [];
    let i = 0;
    let j = 0;
    let cur = null;
    const close = () => {
      if (cur) hunks.push(cur);
      cur = null;
    };
    while (i < a.length || j < b.length) {
      if (i < a.length && j < b.length && a[i] === b[j]) {
        close();
        i++;
        j++;
      } else {
        cur ||= { a1: pre + i + 1, a2: pre + i, b1: pre + j + 1, b2: pre + j };
        if (j < b.length && (i >= a.length || T[i * w + j + 1] >= T[(i + 1) * w + j])) {
          j++;
          cur.b2 = pre + j;
        } else {
          i++;
          cur.a2 = pre + i;
        }
      }
    }
    close();
    return hunks;
  }

  /**
   * Which hunks of a rewrite no finding names. `findings` is a list of {line, id, span?} (also {line, endLine}) from a review, or "auto":
   * the block and fix findings of the lint on the original. A hunk is named when a finding's line is inside its original lines, or the
   * finding's span is in the text it removed.
   */
  async function diffScope(original, rewrite, o = {}) {
    const a = load(original, "original.md");
    const b = load(rewrite, "rewrite.md");
    let findings = o.findings;
    let source = "given";
    if (!findings || findings === "auto") {
      const l = await lint(a.text, { kind: o.kind, author: o.author, max: 500, name: "original.md" });
      findings = l.findings.filter((f) => f.grade !== "note").map((f) => ({ line: f.line, id: f.id, span: f.span }));
      source = "lint of the original (block and fix)";
    }
    if (!Array.isArray(findings)) throw new Error("findings must be a list of {line, id, span} or \"auto\"");
    const AL = a.text.replace(/^﻿/, "").split(/\r?\n/);
    const BL = b.text.replace(/^﻿/, "").split(/\r?\n/);
    const hunks = lineDiff(AL, BL).map((h) => {
      const removedLines = AL.slice(h.a1 - 1, h.a2);
      const addedLines = BL.slice(h.b1 - 1, h.b2);
      const removed = removedLines.join(" ");
      const added = addedLines.join(" ");
      const same = (x) => words(x).join(" ");
      let status;
      let named = [];
      if (!removed.trim() && !added.trim()) status = "blank";
      else if (same(removed) === same(added)) status = "rewrap";
      else {
        const nr = removed.toLowerCase().replace(/\s+/g, " ");
        named = findings.filter((f) => {
          const lo = f.line ?? null;
          const hi = f.endLine ?? lo;
          if (lo != null && h.a2 >= h.a1 && hi >= h.a1 && lo <= h.a2) return true;
          return f.span && nr.includes(String(f.span).toLowerCase().replace(/\s+/g, " "));
        });
        status = named.length ? "named" : "unnamed";
      }
      return {
        status,
        original: h.a2 >= h.a1 ? [h.a1, h.a2] : null,
        rewrite: h.b2 >= h.b1 ? [h.b1, h.b2] : null,
        kind: h.a2 < h.a1 ? "added" : h.b2 < h.b1 ? "removed" : "changed",
        named: named.length ? [...new Set(named.map((f) => f.id || "finding"))] : undefined,
        removed: clip(mask(removed), 240),
        added: clip(mask(added), 240),
      };
    });
    const tally = (s) => hunks.filter((h) => h.status === s).length;
    const unnamed = hunks.filter((h) => h.status === "unnamed");
    return {
      original: a.file ? tilde(a.file) : null,
      rewrite: b.file ? tilde(b.file) : null,
      findingsFrom: source,
      findings: findings.length,
      linesOriginal: AL.length,
      linesRewrite: BL.length,
      hunks: hunks.length,
      named: tally("named"),
      unnamed: unnamed.length,
      rewrapOnly: tally("rewrap"),
      verdict: unnamed.length ? "CHECK: lines changed that no finding names" : "every change is named by a finding",
      unnamedHunks: unnamed.slice(0, 25),
      namedHunks: hunks.filter((h) => h.status === "named").slice(0, 25),
      cut: Math.max(0, unnamed.length - 25),
      note: "An unnamed hunk goes back to the original unless a finding that the review did not give a line for covers it. A finding with no line can be passed with its span.",
    };
  }

  // ---- reading and writing files

  const text = (ref) => load(ref).text;
  function read(ref, o = {}) {
    const d = load(ref);
    const L = d.text.split(/\r?\n/);
    const from = Math.max(1, o.from ?? 1);
    const to = Math.min(L.length, o.to ?? from + 119, from + 399);
    return { file: d.file ? tilde(d.file) : null, from, to, lines: L.length, text: mask(L.slice(from - 1, to).map((t, k) => `${from + k}\t${t}`).join("\n")) };
  }

  function writable(file) {
    const f = resolvePath(file);
    if (SECRET_FILE.test(f)) refuse(`${path.basename(f)} looks like a credential file`);
    if (!TEXT_EXT.test(f)) refuse(`${path.basename(f)} is not a prose file (md, mdx, txt, rst, adoc, org, html)`);
    if (fs.existsSync(f) && fs.lstatSync(f).isSymbolicLink()) refuse(`${file} is a symbolic link; write to the file it points at`);
    if (!fs.existsSync(path.dirname(f))) throw new Error(`the folder ${path.dirname(f)} does not exist`);
    return f;
  }
  const afterWrite = async (f, before, after) => {
    const l = await lint(f, { max: 0 });
    const a = before.split(/\r?\n/);
    const b = after.split(/\r?\n/);
    return { file: tilde(f), bytes: Buffer.byteLength(after), lines: b.length, linesBefore: a.length, mechanical: l.mechanical, counts: l.counts, note: "The previous text is in git when the file is tracked; compare it with the new text before answering." };
  };

  /** Write a whole prose file. Needs act. */
  async function save(file, newText) {
    needAct(`prose.save(${file})`);
    if (typeof newText !== "string" || !newText) throw new Error("pass the whole new text");
    const f = writable(file);
    const before = fs.existsSync(f) ? fs.readFileSync(f, "utf8") : "";
    fs.writeFileSync(f, newText.endsWith("\n") || !before.endsWith("\n") ? newText : newText + "\n");
    return afterWrite(f, before, fs.readFileSync(f, "utf8"));
  }
  /** Replace `from` with `to` in a prose file: exactly one occurrence, or all with { all: true }. Needs act. */
  async function replace(file, from, to, o = {}) {
    needAct(`prose.replace(${file})`);
    const f = writable(file);
    const before = fs.readFileSync(f, "utf8");
    const n = before.split(from).length - 1;
    if (!from) throw new Error("from is empty");
    if (n === 0) throw new Error(`\`from\` is not in ${file}`);
    if (n > 1 && !o.all) throw new Error(`\`from\` occurs ${n} times in ${file}; give more of the line, or pass { all: true }`);
    const after = before.split(from).join(to);
    fs.writeFileSync(f, after);
    return { replaced: n, ...(await afterWrite(f, before, after)) };
  }

  return { act: canAct, kinds: () => KINDS, ruleset, rules, text, read, gate, gateText, parse: (ref) => { const d = load(ref); const p = parse(d.text); return { lines: p.lines.length, frontmatter: p.frontmatter, blocks: p.blocks.map(({ type, line, end, level, lang, rows }) => ({ type, line, end, level, lang, rows })) }; }, lint, structure, compare, diffScope, save, replace };
}
