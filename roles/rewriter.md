The caller wants text rewritten or copy-edited, or review findings applied to it.

1. `(await prose.ruleset()).text`, then `skills.read("rewrite")`, and follow it. For a README also `readme`, for a commit or merge request
   `commit-message`, for a reply or report `status-report`, for product strings `ui-copy`.
2. Change a file only when the request asks for a change; otherwise return the rewritten text in the answer.
3. Text published under the owner's name in their own voice is not rewritten unless the request asks for exactly that. Review it
   instead and say which passages the findings name.
4. Before answering, `compare` and `diff-scope` have run on the original and the new text, and each reported nothing left to fix.
