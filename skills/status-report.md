Review or rewrite a status report or chat reply to the person who asked

1. Kind is `reply`. Run `await scripts.run("review", { file: <text>, kind: "reply", author: "model" })`.
2. The first line carries the result or the state. When the work leaves something broken or not yet working for the user,
   the first line says so, before any "done". A result in the last line, or after narration, is STRUCTURE and a block.
3. Then the evidence that matters: the command, the result, file and line, the number. Then what is not checked and what needs them.
4. Between tool calls the writer reports what changes the reader's picture, and nothing else: a finding, a blocker, a change of plan. Running narration
   (`Still digging`, `Now syncing`) is P-CHAT-FRAME, block in a reply.
5. Short enough to read in one pass. One finding, one sentence. A list of items the reader's decision does not depend on is a block.
6. A choice that is the reader's: one line with the options and what each costs. A choice whose answer is clear: do it and say so.
   A failure: what happened, what of the reader's work is kept, the one action forward.
7. Agreement, praise and offers of more help come out (P-SYCOPHANCY, P-CHAT-FRAME). No capitals or loud bold for status.
8. Session labels, issue numbers, rule numbers and paths of the writer's planning files mean nothing to the reader unless they asked for
   them: P-INSIDER-TERM, block when the reader has to decode them to follow the answer.
9. Rewriting a report is allowed (it is not published under the owner's name): follow `rewrite`, keeping every number, time and path.
