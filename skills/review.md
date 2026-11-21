Review a whole piece of prose against the plain-writing rules and grade the findings, ending in PASS or REVISE

1. Read the text once, start to end, before marking a sentence. For a file: `prose.read(file, { from: 1, to: 200 })`,
   or `repo.read(file)`. Write down, from the text and the request: the kind (README, guide, post, reply, commit,
   UI), where it appears, who reads it, who wrote it, and the job (what the reader must be able to do or know).
   Mark anything you inferred `(assumed)`.
   - Author: the request says the person the kit serves (the owner) wrote it, or the text is first person, informal (lowercase starts,
     typos, jokes, asides) and speaks of what a named person built: `possibly-owner`. Otherwise `model` or `unknown`.
   - A product's own screens, landing and sign-up pages are where a user came to use the product. There every
     string is a label, a datum or an instruction, and a sentence that describes or sells the product is `USE`.
     A post, a project write-up or a README about a product is different: prose that explains it is the content.
2. `await scripts.run("review", { file, kind, author })`. Take `mechanical`, `counts` and `findings` as candidates.
3. Read each finding's line. A finding with `check: "judgement"` or a `confirm` line, and any finding whose
   `spanFound` is false, needs you to decide. Keep it only if it costs this reader, in this place, something the
   job needs. Count the ones you drop and say so. A span quoted on purpose (a code block, a quotation the text marks)
   is not a finding.
4. Judge the whole against the job, with `structure` from the review result:
   - repetition across sections (`nearRepeats`, `exactRepeats`): P-RESTATE, or STRUCTURE when a section is said twice;
   - a section that does not answer its heading: read the section and its `headingTermsMissing`;
   - a section that belongs elsewhere (install steps in a post, a changelog in a README): PLACE;
   - pitch where data or instructions belong: USE;
   - voice drift: a post under the owner's name that turns into a report or a sales page halfway: STRUCTURE;
   - the answer buried: the result in the last line, a reply that narrates, a status that says "done" before it says
     the thing is still broken for the user: STRUCTURE;
   - `headingFlags`: a title that withholds its point or reads as a tagline;
   - a fact the reader needs for the job that the text lacks: FACT, listed under Needs.
5. Check facts against the source when the request gives it or the text names it: the code in `repo`, the results file,
   the commit. Never guess; list what you could not check under Not checked.
6. Read for the judgement ids the lint barely sees: P-QUOTABLE, P-SPECIFICITY-THEATRE, P-ONE-QUESTION-REDUCTION,
   P-UNSUPPORTED-CAVEAT, P-MANAGED-FEELING, P-SOFTWARE-AS-PERSON, P-SLOGAN-HEADING. `(await prose.ruleset()).text` says how to
   spot each. Give every one you add its line and exact span.
7. Grade by the table in the rules file (`(await prose.ruleset()).text`): id and slot give the grade. Lower one only for a stated reason.
8. When the author is the owner, report only FACT and PLACE. Their idioms, jokes, typos, casual asides and short lines are their
   voice. When the author is possibly the owner, report FACT, PLACE and the table's blocks.
9. Verify every span before you answer: `prose.read` the line, or `repo.rg(span, { fixed: true })`. Drop a finding whose
   span you cannot find.
10. Answer in this order:
    - `Kind`, `Place`, `Reader`, `Author`, `Job` in one line each, and `Whole document` in one or two sentences;
    - the findings, block first: `file:line  ID  [grade]  slot  "exact span"  what it does to this reader  fix`;
      a fix says what to cut, what to state instead or which fact is missing, and never keeps a slogan's form with
      better words. Never supply a missing fact yourself;
    - `Needs:` facts the job needs that the text lacks, or "nothing";
    - `Not checked:` what you could not verify, or "nothing";
    - `PASS` when no finding is block, `REVISE` otherwise.
11. You do not rewrite the text. A fix is a direction.
