/**
 * The action bar's two runs (WP-2341, the maintainer 2026-12-22: "2 buttons
 * look reasonable"). Refine ticked refines exactly the ticked parameters. Run
 * plan lets the project's plan choose them. Each is one Python call, and the
 * words are written here and nowhere else in the code.
 */
export const TICKED = { word: "Refine ticked", ran: "Refined ticked" };
export const PLAN = { word: "Run plan", ran: "Ran plan" };

export type RefineChoice = "ticked" | "plan";

/** `ProjectDoc.ui`'s key for the In stages box. Absent means in stages. */
export const STAGES_KEY = "in_stages";

export function inStages(doc: any): boolean {
  return doc?.doc?.ui?.[STAGES_KEY] !== false;
}

/** The ticked run, by name. Its one-stage history nodes from before WP-2341
 *  hold it too. */
export const TICKED_STAGE = "cycle";

/** The server frees the ticked parameters in the package's own order, and
 *  answers with the plan it ran (`next/console.ts:planScript`). */
export function tickedRun(stages: boolean): Record<string, unknown> {
  return stages ? { kind: "fit", ticked: true } : { kind: "fit", ticked: true, staged: false };
}

/** Its call. `settings` is the server's word that `p.fit()` alone is the same
 *  run: a tick shows what is free now, which a plan writes too, and `fit` reads
 *  the refine settings. */
export function tickedCall(stages: boolean, settings = true): string {
  const args = [settings ? "" : "plan=rx.PlanSpec(stages=[...])",
                stages ? "" : "staged=False"].filter(Boolean);
  return `p.fit(${args.join(", ")})${settings ? "" : "  # the ticked parameters"}`;
}

/** Run plan's call. A project that stores no plan runs the default one, which
 *  the server reads under what the project does. `p.fit` reads a name under
 *  `doc.mode`, still "rietveld" where every phase is marked Pawley, so there
 *  the call names Pawley's own default. */
export function planCall(doc: any): string {
  if (doc?.doc?.plan) return "p.fit(plan=p.doc.plan)";
  return doc?.method === "pawley" ? 'p.fit(plan="pawley_default")' : 'p.fit(plan="mccusker_default")';
}
