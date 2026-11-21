export const meta = {
  purpose:
    "Before answering with a rewrite: which numbers, links, inline code, paths and names of the original are missing from the new text, and which the new text adds that neither the original nor the source material holds. Also runs claim-diff for dropped units, times and qualifiers and for added claims. A fact is never lost or invented when `verdict` is 'facts kept'.",
  params: {
    original: "the original: a file path or the text",
    rewrite: "the rewrite: a file path or the text",
    context: "source material the rewrite may draw facts from: a path or text, or a list of them (optional)",
  },
  returns: "{original, rewrite, verdict:'facts kept'|'CHECK', missing:{numbers,links,code,paths,names}, added:{...}, addedFromContext, headings:{missing,added}, counts, claimDiff:{certain,unsure,dropped,added,unsureItems}, note}",
  example: 'await scripts.run("compare", { original: before, rewrite: "README.md", context: ["src/main.rs"] })',
};

export default async function ({ prose }, { original, rewrite, context } = {}) {
  if (!original || !rewrite) throw new Error("pass original and rewrite: file paths or texts");
  return prose.compare(original, rewrite, { context });
}
