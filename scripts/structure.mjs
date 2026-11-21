export const meta = {
  purpose:
    "The outline and numbers of one document: every heading with the words under it, sentences per paragraph, sentence-length spread, sentences that repeat or nearly repeat, heading shapes that read as slogans or teasers, how much is bold, listed or tabled, the first and last sentence. Use it for 'what is the structure', 'which section is longest', 'does it repeat itself', 'does a section have a body'.",
  params: {
    file: "a file path (read from the folder you work in) or the text itself",
    kind: "readme, post, guide, doc, instructions, reply, commit, ui or short; default from the path",
  },
  returns: "{file, kind, lines, words, sentences, opening, closing, wordsBeforeFirstHeading, outline:[{line,level,heading,ownWords,totalWords,paragraphs,listItems,tables,codeBlocks,noBody?,headingTermsInBody?,headingTermsMissing?}], headingFlags, duplicateHeadings, paragraphs, sentenceLength, repeats:{exactSentences,nearSentences}, format, frontmatterCopy}. headingFlags and repeats are candidates; whether a section answers its heading is yours to judge.",
  example: 'await scripts.run("structure", { file: "README.md" })',
};

export default async function ({ prose }, { file, text, kind } = {}) {
  const ref = text ?? file;
  if (!ref) throw new Error("pass file: a path or the text");
  return prose.structure(ref, { kind });
}
