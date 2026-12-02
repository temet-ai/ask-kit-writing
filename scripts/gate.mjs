export const meta = {
  purpose:
    "slop-lint's own pass or fail for one document, as `slop-lint --fail-on <level>` decides it: the findings at or above the level, each with line, rule id, span, why and fix. For a check before a push or a merge; the `lint` script grades findings with the kit's table instead. When slop-lint is missing or fails, it says the check did not run and does not fail.",
  params: {
    file: "a file path (read from the folder you work in) or the text itself",
    fail_on: "info, warn or error (default error): the lowest severity that fails",
    fail: "true: end in an error (exit 1 from `ask-kit run`) when the document fails",
    text: "true: return the result as lines a person reads",
  },
  returns: "{file, failOn, ok, findings:[{id, line, col, severity, span, why, fix}], belowFailOn}, or the same as text",
  example: 'await scripts.run("gate", { file: "docs/design.md", fail_on: "error" })',
};

export default async function ({ prose }, { file, fail_on = "error", fail = false, text = false } = {}) {
  if (!file) throw new Error("pass file: a path or the text");
  const r = await prose.gate(file, { failOn: fail_on });
  if (fail && !r.ok) throw new Error(prose.gateText(r));
  return text ? prose.gateText(r) : r;
}
