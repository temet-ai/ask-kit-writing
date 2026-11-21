Rewrite a whole piece of prose to the plain-writing rules, changing only what a finding names

1. Read the whole text first. Settle kind, place, reader, author and job (see `review`). When the author is the owner, or the
   text is an approved copy edit of the owner's draft, change only a wrong fact or a passage in the wrong place. Text under the owner's
   name in their own voice stays with the calling session unless the request asked you to rewrite it.
2. Keep the original: `const before = prose.text(file)`, or the text you were given. For a file, `git` shows it too:
   `repo.git("show", "HEAD:path")`.
3. List the findings. Use the review the caller gave (block and fix only). With none, run
   `await scripts.run("review", { file, kind, author })` and read the block and fix findings the way `review` says,
   dropping the ones that do not hold. Leave `note` findings and everything unmarked as written.
4. List, without showing it, every fact the text holds: each claim, name, date, time, count, unit, link and id the
   reader will use, and each limit that has evidence behind it. All of them stay.
5. Rewrite in the document's own order and shape:
   - Move the result or the state to the top when the order hides it.
   - Keep the author's plain words, sentence lengths, person (I, we, you), jokes and asides. Add no heading, no
     casual or formal tone that is not theirs.
   - Keep every time, count and unit exactly. A qualifier you add or drop (when, where, how many, for whom) is a
     fact changed.
   - Fix the form. A slogan reworded as a better slogan is still a slogan: state the fact under it, in the order things
     happen, or delete it.
   - A table only for three or more parallel values. Never turn copy into form rows.
   - No inline gap markers. Where the text needs a fact you do not have, write the plainest true sentence the facts allow
     and put the fact in `Needs:`.
   - Never refer to a draft ("the earlier version", "as before").
   - Short copy (a title, a label, a hero line) comes back no longer than it went in, unless the original hid a fact the
     reader needs. Read it as a person would write it on that page.
   - A status reply whose work leaves something broken says so in the first line.
6. Apply it. A whole file: `prose.save(file, text)`. One passage: `prose.replace(file, from, to)`. A reply or text you
   were given is returned in the answer, not saved.
7. Check, and fix what they report, before answering:
   - `await scripts.run("lint", { file, kind, author, grade: "block,fix" })`: no block or fix remains, except in the
     author's own unchanged words.
   - `await scripts.run("compare", { original: before, rewrite: file, context: [<source files>] })`: every number, link,
     code span, path and name that was in the original is back, and nothing new is in, unless a source file holds it. A
     `claimDiff` finding marked certain is fixed. One marked unsure you decide by reading both texts.
   - `await scripts.run("diff-scope", { original: before, rewrite: file, findings })`: every changed hunk is named by a
     finding. An unnamed hunk goes back to the original text. Pass the findings you used.
8. Answer with the rewritten text (or the file path and the lines changed), then, when facts are missing, a line holding
   `---` and `Needs:` with each fact and where it goes. State the `compare` and `diff-scope` verdicts. No summary of what
   you changed, no closing line.
