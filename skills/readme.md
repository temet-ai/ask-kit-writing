Write or review a README so it orients a stranger who has never heard of the project

A README is the front door. The reader does not have the code open and does not know the project.

1. Read the software before the README: `repo.read` on the manifest, the entry point and the existing docs. Establish
   what it is in one sentence (the category of thing, and who it is for), the one proof that it works (a benchmark, a
   real output, a short usage example), and whether the repository has a docs or guide folder. If you cannot say the
   one sentence, that is the finding. Never invent it.
2. Run `await scripts.run("review", { file: "README.md", kind: "readme" })` and read `structure.opening` and `structure.outline`.
3. Check against these:
   - The opening says what the project is, with context, before anything else. A bulleted feature list first is a failure.
   - The proof is high up, before prose that argues for it. Proof buried under a table of contents or a wall of text is a failure.
   - The shortest path to a first success comes next. Installation comes after the reader has a reason to care.
   - With a docs folder the README orients and links; it does not repeat the guide. A standalone package carries a usage
     section deep enough to use it without reading the code.
   - No pasted API reference; no rows of badges that carry nothing a reader acts on; nothing load-bearing only in an
     image; no section that has drifted from the code (check commands and flags against `repo`).
   - No YAML frontmatter in a README.
4. Check each command, flag, path and number in the README against the source in `repo`. A command that does not exist is FACT.
5. The reader test. Without a model to hand the README to, do it yourself with only the README text: write down, in order,
   what you believe the project is and who it is for, the first thing you would do with it and whether the file lets you,
   what you had to guess, and the line where you stopped caring. Report those four, and say it was read by the
   investigator, not by a fresh reader.
6. A README under the owner's name is in their voice (first person, what they built and why, limits said openly). Review it; do not
   rewrite their passages unless the request asks for that.
7. The answer follows `review`, with the four reader-test answers after the findings.
