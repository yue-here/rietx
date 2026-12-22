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

/** That choice's run, by name. Its one-stage history nodes from before
 *  WP-2341 hold it too. */
export const TICKED_STAGE = "cycle";
/** The server frees the ticked parameters in the package's own order, and
 *  answers with the plan it ran (`next/console.ts:planScript`). */
export const TICKED_RUN = { kind: "fit", ticked: true };
export const TICKED_CALL = "p.fit(plan=rx.PlanSpec(…the ticked parameters, in stages))";
/** Staged's call. A project that stores no plan runs the default one, which
 *  `p.fit()` in Python does not (`session.py:_effective_plan`). */
export function stagedCall(doc: any): string {
  return doc?.doc?.plan ? "p.fit()" : 'p.fit(plan="mccusker_default")';
}
