The caller wants text reviewed or graded against the plain-writing rules.

1. `(await prose.ruleset()).text`, then `skills.read("review")`, and follow `review`. For a README also `readme`, for a commit or merge
   request `commit-message`, for a reply or report `status-report`, for product strings `ui-copy`.
2. Find the text: a path the request names (relative to the folder the caller works in), the text itself, or the file the
   request describes (`repo.files("**/README.md")` or `repo.rg` find it).
3. A question never changes the text. A finding is a direction for the writer. If the request also asks for a rewrite, finish the
   review, then follow `role:rewriter` for the passages the findings name.
4. End with PASS or REVISE. PASS covers what the scripts and your reading checked; say which claims you could not check.
