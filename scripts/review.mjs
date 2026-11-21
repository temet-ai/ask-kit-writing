export const meta = {
  purpose:
    "Start of a review. For one document, the graded lint findings (block, fix, note, by id and by where the span sits), the outline and numbers (words per section, sentence lengths, repeats, heading shapes, bold and list density) and the opening and closing sentence, in one call. The mechanical PASS or REVISE it gives covers the lint's rules only; facts, place and the judgement rules are read by you afterwards.",
  params: {
    file: "a file path (read from the folder you work in) or the text itself",
    kind: "readme, post, guide, doc, instructions, reply, commit, ui or short; default from the path, else doc",
    author: "owner, possibly-owner, model or unknown (default unknown); owner reports no findings, because the owner's own words are only checked for facts and place",
    max: "how many findings to list, default 30",
  },
  returns: "{file, kind, author, mechanical, counts, toConfirm, byRule, findings:[{id,grade,slot,line,span,why,fix,confirm?}], cut, structure:{words, sentences, opening, closing, outline:['line heading (own words)'], headingFlags, duplicateHeadings, longParagraphs, nearRepeats, format, sentenceLength}, notChecked, next}",
  example: 'await scripts.run("review", { file: "README.md", kind: "readme" })',
};

export default async function ({ prose }, { file, text, kind, author, max = 30 } = {}) {
  const ref = text ?? file;
  if (!ref) throw new Error("pass file: a path or the text");
  const l = await prose.lint(ref, { kind, author, max });
  const s = prose.structure(ref, { kind: l.kind });
  const slim = ({ id, grade, slot, line, span, why, fix, confirm, via }) => ({ id, grade, slot, line, span, why, fix, ...(confirm ? { confirm } : {}), ...(via ? { via } : {}) });
  return {
    file: l.file,
    kind: l.kind,
    author: l.author,
    mechanical: l.mechanical,
    counts: l.counts,
    toConfirm: l.toConfirm,
    byRule: Object.fromEntries(Object.entries(l.byRule).map(([id, r]) => [id, `${r.count} (block ${r.block}, fix ${r.fix}, note ${r.note}) lines ${r.lines.join(",")}`])),
    findings: l.findings.map(slim),
    cut: l.cut,
    lowered: l.lowered,
    structure: {
      lines: s.lines, words: s.words, sentences: s.sentences, wordsBeforeFirstHeading: s.wordsBeforeFirstHeading,
      opening: s.opening, closing: s.closing, frontmatterCopy: s.frontmatterCopy,
      outline: s.outline.map((h) => `${h.line} ${"#".repeat(h.level)} ${h.heading} (${h.ownWords} words${h.noBody ? ", no body" : ""}${h.headingTermsInBody ? `, heading terms in body ${h.headingTermsInBody}` : ""})`),
      headingFlags: s.headingFlags, duplicateHeadings: s.duplicateHeadings,
      longParagraphs: s.paragraphs.over6Sentences,
      nearRepeats: s.repeats.nearSentences.slice(0, 5), exactRepeats: s.repeats.exactSentences.slice(0, 5),
      format: s.format,
      sentenceLength: { mean: s.sentenceLength.mean, stdev: s.sentenceLength.stdev, max: s.sentenceLength.max, over40Words: s.sentenceLength.over40Words },
    },
    notChecked: l.notChecked,
    next: "Read the whole text for kind, place, reader, author and job. Confirm each finding with toConfirm or check 'judgement' by reading its line (drop what does not hold, and count the drops). Then read for the notChecked items. PASS only when no block remains.",
  };
}
