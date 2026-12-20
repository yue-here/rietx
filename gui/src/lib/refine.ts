/**
 * The action bar's two ways to refine (WP-2389). One runs every ticked
 * parameter in one fit; the other, Staged, runs the project's plan.
 *
 * The first one's word is written here and in `textdoc.py:TICKED_WORD` and
 * nowhere else in the code, and `tests/test_textdoc.py` holds the two equal.
 */
export const TICKED = { word: "Together", command: "Refine together", ran: "Refined together", runs: "Refining together" };

/** The choice, as `ProjectDoc.ui` keeps it under `REFINE_KEY`. Not the words
 *  above, so a word can change without touching a project. */
export type RefineChoice = "ticked" | "staged";
export const REFINE_KEY = "refine";

export function refineChoice(doc: any): RefineChoice {
  return doc?.doc?.ui?.[REFINE_KEY] === "ticked" ? "ticked" : "staged";
}

/** The name of the one stage that choice runs, as its history nodes hold it. */
export const TICKED_STAGE = "cycle";
export const TICKED_CALL = `p.run_stage(rx.Stage("${TICKED_STAGE}", turn_on=[]))`;
