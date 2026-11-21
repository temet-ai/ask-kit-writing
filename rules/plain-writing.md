The plain-writing rules with their ids, how a finding is graded, and how to fix each pattern

These are the kit's plain-writing rules. They target the default model style, "the gradient of middle": fluent,
average text that tells the reader little. Each rule and pattern has an id that the lint and the reviewer use.

## The eight rules

0. Start from the whole document: its kind, where it appears, who reads it, who wrote it, what it has to
   let the reader do or know. Repetition, a section in the wrong place, pitch where data belongs, voice
   drift and a buried answer come before any sentence fix.
1. Write from the source. Every claim, number, name and link matches the code, the results, the commit
   or what the person said. Never give a person a reason, motive or decision they did not state.
2. State the fact in plain words, in the order it happens, with its number. Leave out the sentence that
   frames, sells or sums it up.
3. No payoff sentences: the contrast with a claim nobody made, the line built to be quoted, the colon that
   sets up a reveal, the short line after a long one, the list of three for rhythm, the last line that
   restates the paragraph.
4. No lines that manage the reader: reassurance, praise, flattery, a pre-empted objection. A caveat needs
   a measured failure behind it. A doubt with no evidence is shade, above all on ask, kits and cheap models.
5. Use words the reader has. Session labels, issue and rule numbers, paths and hashes mean nothing to
   someone who did not see the session. Keep an id only where the reader will click, search or type it.
6. Fix the form. A slogan reworded as a better slogan is still a slogan. On a page, make it labels and
   values; in prose, state the fact under it; or delete it.
7. List missing facts after the text, under `Needs:` after a line holding `---`. Shipping text holds no
   `[missing]` or placeholder, and the gap is never filled with a pitch.
8. A table starts at three parallel values. Two facts go in a sentence. Copy is never turned into form rows.

## Pattern ids

How the lint treats each: `rule` it finds it; `rule+judgement` it finds candidates; `judgement` a reader
has to find it (the lint matches only a few phrases).

Sentence shapes
- P-NOT-X-BUT-Y (rule): `not X, but Y`, `it's not X, it's Y`, `not just X`. State Y. If X is a misreading some
  readers hold, name who holds it and answer it in its own sentence.
- P-TRIAD (rule+judgement): three items by habit, the longest last. Write the number that is true.
- P-COLON-REVEAL (rule+judgement): a colon that splits set-up from payoff. A colon before a list, a label or a
  time is fine.
- P-QUOTABLE (judgement): a sentence built to be quoted: `does what would otherwise take N`, `only what
  matters comes back`, `one X instead of many`, balanced halves. Say what happens, in order, with the number.
- P-SHORT-PUNCH (rule+judgement): two to four words after a long sentence, to land a point. Fine when it
  carries a new fact.
- P-SIGNPOST (rule): words about the text (`here's the thing`, `below is`, `in this section`, a line ending in a
  colon that announces a list). Delete it and start with what it announced.
- P-RESTATE (rule+judgement): `In summary`, `Overall`, a last line that sums up its paragraph. End at the last new fact.
- P-UNIFORM-RHYTHM (rule+judgement): sentences of one length in a row, or three cards cut from one template.
- P-EMDASH-ASIDE (rule): a dash for an aside or reveal. Use a full stop, a comma or brackets.
- P-PARTICIPLE-TAIL (rule): a trailing `-ing` clause that adds an interpretation (`, highlighting`, `, ensuring`).
- P-BALANCE (rule+judgement): `While X, Y is also important`, `whether you're a beginner or an expert`.

Words
- P-AI-VOCAB (rule): delve, tapestry, testament, pivotal, robust, leverage, foster, crucial, seamless and the like.
- P-STOCK-PHRASE (rule): `it's important to note`, `plays a crucial role`, `honestly`, `to be honest`.
- P-FILLER (rule): `in order to`, `make use of`, `is able to`; a label that takes words and leaves its meaning unclear.
- P-ABSTRACT-NOUN (rule+judgement): implementation, ecosystem, framework, `jobs` with no job named. Find the verb.
- P-INSIDER-TERM (rule+judgement): the writer's own shorthand: session labels, issue and rule numbers, branch names, paths.
- P-COPULA-AVOID (rule): `serves as`, `features`, `boasts` where `is` or `has` is the fact.
- P-INTENSIFIER (rule): truly, really, deeply, actually. Give the number instead.
- P-HEDGE (rule): `may potentially`, `arguably`, `for now`. State the claim at the confidence the evidence gives.

Claims
- P-SIGNIFICANCE (rule): `a pivotal moment`, `represents a shift`, a grand role given to a person who never claimed it.
- P-PUFFERY (rule+judgement): powerful, seamless, effortless, cutting-edge. Replace the praise with the fact behind it.
- P-SOFTWARE-AS-PERSON (judgement): a product that knows, hears, understands, remembers, cares or is told things.
  Say what it does with data: reads, stores, checks, shows.
- P-VAGUE-ATTRIBUTION (rule): `experts argue`, `industry reports`. Name and link the source.
- P-SPECIFICITY-THEATRE (judgement): a sentence packed with numbers that still works as a pitch, usually a headline.
  Move the numbers into labels and values where the user reads them.
- P-ONE-QUESTION-REDUCTION (judgement): `the real question`, `the key is`, `it all comes down to`. List the criteria.
  A literal "answer one question" is a count, not a finding.
- P-UNSUPPORTED-CAVEAT (judgement): a warning for balance with no measured failure, including shade on a tool or a
  cheaper model. A caveat is supported when the text names who raised it, the run that failed, or what was built in answer.
- P-CHALLENGES-OUTLOOK (rule): `Despite these challenges`, `Future outlook`. Put each problem where it applies.

Lines aimed at the reader
- P-MANAGED-FEELING (judgement): `No card needed`, `Don't worry`, `No guesswork`, `Try it on your own land`.
  Give the fact where the reader needs it, with prices and terms beside the button or in a table.
- P-SYCOPHANCY (rule): `Great question`, `You're absolutely right`. Start with the answer.
- P-CHAT-FRAME (rule): `Certainly!`, `I hope this helps`, `Let me know if`, and running narration (`Still digging`).
- P-TEASER (rule+judgement): list titles (`Four ways of`), `Here's why`, a question answered in the next sentence.

Format
- P-SLOGAN-HEADING (judgement): a tagline as a heading: parallel halves, Title Case, a full stop, a bold slogan opening a
  paragraph, a name with a colon and a pitch. Name what the section holds, in sentence case.
- P-FORMAT-NOISE (rule): bold scattered through prose, `**Label:**` bullets, emoji, decorative glyphs, bullets for one sentence.

Ids the lint cannot raise, used by the reviewer: FACT (wrong or unsupported claim, or a missing fact the job
needs), PLACE (a passage that belongs in another document), USE (a product string that sells where the user
needs a label, a datum or an instruction), STRUCTURE (see the review playbook).

## Grading

The scripts grade each finding by its id and its slot. The slot is where the span sits: `title` (a heading, a
frontmatter title, a bold lead-in), `short` (a text of one to three lines), `ui` (a string on a product's own
screen), `body` (running prose in a post, README or guide), `reply` (a chat reply or status report), `commit`.

- block: FACT that is wrong or gives a person a motive they did not state; PLACE; USE; P-TEASER, P-SLOGAN-HEADING,
  P-QUOTABLE, P-SPECIFICITY-THEATRE, P-SOFTWARE-AS-PERSON, P-MANAGED-FEELING, P-PUFFERY in a title, short or ui slot;
  P-NOT-X-BUT-Y, P-TRIAD, P-COLON-REVEAL, P-SHORT-PUNCH, P-UNIFORM-RHYTHM in a title or short slot; P-QUOTABLE in
  its named forms anywhere; P-UNSUPPORTED-CAVEAT about a tool, product or model; P-ONE-QUESTION-REDUCTION;
  P-INSIDER-TERM in a title or ui slot, or in a reply or commit when the reader must decode it; P-CHAT-FRAME as
  narration in a reply; STRUCTURE where the result or a breakage comes after the narration, a section is said
  twice, or three or more fixes of one kind make the reader wade.
- fix: every other id, in every slot.
- note: a matter of taste only.

A grade is lowered only for a stated reason, written on the finding: `author is the owner` (everything except FACT
and PLACE comes out), `quoted on purpose` (a code block, inline code or a marked quotation), `not shipping copy`.
A grade is never lowered because the text otherwise reads well or the pattern is mild.
