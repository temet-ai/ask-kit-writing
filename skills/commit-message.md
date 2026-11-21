Review or write a commit message, merge request or PR description

1. What the text must do: tell the reviewer what changed and why, at the level the reviewer needs. Read the change:
   `repo.git("show", "--stat", rev)` or `repo.git("diff", "--cached", "--stat")`, then the diff of the files that matter.
2. Every claim matches the diff or what the person said. A motive or decision the person did not state is FACT, block.
   Never word your own choice as one the operator asked for.
3. Leave out the narration of how the work got there, the history of attempts, and the paths of planning files or workspace
   folders. Issue and rule numbers stay only where the reviewer will search for them, next to the plain name.
4. Subject line: what changed, in the imperative, in plain words, with no slogan and no bare ticket number. Body: why, and anything the
   reviewer must know to check it. No summary at the end, no `P-CHAT-FRAME` opener or closer.
5. Check an existing message: `await scripts.run("lint", { file: <text>, kind: "commit" })` with the message as the text.
   The grade table treats `P-INSIDER-TERM` as a block when the reader has to decode it.
6. Repositories can forbid attribution lines. Never add a `Co-Authored-By`, a session link or a tool trailer unless the
   request says to; copy trailers from the caller's text as given.
7. Writing the message is the job; running `git commit` is not. Committing belongs to the git kit.
