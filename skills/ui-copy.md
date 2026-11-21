Review or rewrite the strings of a product's own screens: labels, buttons, messages, empty states, errors

1. Kind is `ui`. Every string is a label, a piece of data or an instruction. A sentence that describes, sells or pitches the
   product, or tells the user how to feel, is USE and a block however plain its words.
2. A button says what it does (`Start trial`, `Save block`). A shortcut label says what the key does. Data sits where the user
   reads it, with its unit and its source (`Wind under 15 km/h`, `4 dry hours`). An error says what happened and what to do, in
   the field's own words. Instructions are imperative and specific.
3. Prices and terms go beside the button as values, or in a table when there are three or more plans.
4. No hero lines, taglines, feature pitches or reassurance (P-MANAGED-FEELING), no product that hears, knows or remembers
   (P-SOFTWARE-AS-PERSON), no internal ids (P-INSIDER-TERM), no "more specific" slogan (P-SPECIFICITY-THEATRE).
5. Padding in a label whose meaning is unclear is a block (P-FILLER). A label that repeats its button is P-RESTATE.
6. Rewriting: turn a slogan into labels and values the user reads, or delete it. Do not turn copy into form rows to look like an
   interface. Where a datum is missing, write the plainest true label and list the datum under `Needs:`.
7. Run `lint` with `kind: "ui"` on the new strings: the slot decides most grades.
