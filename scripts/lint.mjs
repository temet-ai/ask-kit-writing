export const meta = {
  purpose:
    "The mechanical findings for one document or text, graded and grouped by rule id: pattern id, grade (block, fix, note), slot, line, the exact span, why and the fix direction, with counts and a PASS or REVISE on the lint's rules only. Use it to check a rewrite again, or when only the findings are needed.",
  params: {
    file: "a file path (read from the folder you work in) or the text itself",
    kind: "readme, post, guide, doc, instructions, reply, commit, ui or short; default from the path, else doc. It sets the slot of every non-heading span, and the slot sets the grade.",
    author: "owner, possibly-owner, model or unknown (default unknown)",
    grade: "keep only these grades, for example block or block,fix; default all",
    max: "how many findings to list, default 40",
  },
  returns: "{file, kind, author, lines, mechanical:'PASS'|'REVISE', counts:{block,fix,note}, toConfirm, byRule:{id:{count,block,fix,note,check,lines}}, findings:[{id,check,line,col,span,slot,grade,table,confirm?,why,fix,context,spanFound}], cut, lowered?, notChecked}",
  example: 'await scripts.run("lint", { file: "docs/guide/install.md", kind: "guide", grade: "block,fix" })',
};

export default async function ({ prose }, { file, text, kind, author, grade, max = 40 } = {}) {
  const ref = text ?? file;
  if (!ref) throw new Error("pass file: a path or the text");
  return prose.lint(ref, { kind, author, grade, max });
}
