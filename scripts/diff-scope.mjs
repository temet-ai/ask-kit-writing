export const meta = {
  purpose:
    "Before answering with a rewrite: which lines of the rewrite changed that no finding named. Matches each changed hunk to the findings (by line, or by the finding's span in the text it removed). Changes that only re-wrap lines are counted apart. An unnamed hunk goes back to the original.",
  params: {
    original: "the original: a file path or the text",
    rewrite: "the rewrite: a file path or the text",
    findings: "a review's findings as a list of {line, id, span?} (or {line, endLine}); default 'auto': the block and fix findings of the lint on the original",
    kind: "readme, post, guide, doc, instructions, reply, commit, ui or short, for the auto findings; default from the path",
    author: "owner, possibly-owner, model or unknown, for the auto findings",
  },
  returns: "{findingsFrom, findings, hunks, named, unnamed, rewrapOnly, verdict, unnamedHunks:[{status,original:[from,to]|null,rewrite:[from,to]|null,kind,removed,added}], namedHunks, cut, note}",
  example: 'await scripts.run("diff-scope", { original: before, rewrite: "README.md", findings: [{ line: 12, id: "P-SIGNPOST", span: "Here\'s the thing:" }] })',
};

export default async function ({ prose }, { original, rewrite, findings = "auto", kind, author } = {}) {
  if (!original || !rewrite) throw new Error("pass original and rewrite: file paths or texts");
  return prose.diffScope(original, rewrite, { findings, kind, author });
}
