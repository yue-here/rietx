/**
 * The series workflow's First fit step, as pure functions (WP-2243 task 9).
 *
 * First fit refines the walk's first pattern alone under the project's plan
 * (`GuiSession.run(kind="series_first")`), and a series run then starts from
 * its refined models while the walk still starts at that pattern and the
 * model has not moved (round 12, calls 18 and 19; the maintainer's ruling of
 * 2026-11-08, "start a pattern in single refinement mode, then pass it as a
 * warm start"). The step's four label-value rows say what the fit is made
 * with, and its result rows what came of it.
 */
import type { FirstFit, Rung, SeriesStart } from "../lib/series";
import { rwpText, startedFrom } from "./seriesrun";

const MODE_WORDS: Record<string, string> = {
  rietveld: "Rietveld", lebail: "Le Bail", pawley: "Pawley",
};

/** How a phase's own `intensities` is said beside its name. */
const INTENSITY_WORDS: Record<string, string> = {
  structure: "Rietveld", pawley: "Pawley", extracted: "held intensities",
};

/**
 * The Model row: the phases and the mode ("CuCr₂O₄ + CuO, Rietveld"). In a
 * Rietveld fit a phase can declare free or held intensities of its own
 * (`Phase.intensities`, WP-2321), and then each phase says how it is fitted:
 * "CuCr₂O₄ (Rietveld) + Al (Pawley)".
 */
export function modelText(phases: readonly string[], mode: string,
                          intensities: readonly string[] = []): string {
  const named = phases.length ? phases.join(" + ") : "no phases";
  if (mode === "rietveld" && intensities.some((w) => w !== "structure")) {
    return phases.map((p, i) => `${p} (${INTENSITY_WORDS[intensities[i]] ?? intensities[i]})`).join(" + ");
  }
  return `${named}, ${MODE_WORDS[mode] ?? mode}`;
}

/** The Plan row: the preset's title, or the stage count of an edited plan. */
export function planText(plan: string | null, nStages: number): string {
  return plan ?? `Custom, ${nStages} stage${nStages === 1 ? "" : "s"}`;
}

/** The 2θ row: the project's limits, or the whole range. */
export function rangeText(limits: readonly [number, number] | null): string {
  return limits ? `${limits[0].toFixed(1)}–${limits[1].toFixed(1)}°` : "the whole range";
}

/** The Warnings row: a count, or "none". */
export const warningsText = (n: number) => (n ? String(n) : "none");

/** Whether the held fit seeds the next series run. */
export function seeds(first: FirstFit | null | undefined): boolean {
  return !!first?.fit && first.fit.stale === null;
}

/**
 * The "Starts from" row (WP-2430; the maintainer, 2026-12-28, "confirmation
 * that single fit is brought into series?"): the project's last fit, or its
 * model where a value moved since or nothing is fitted. `first` is the held
 * First fit, passed where the series is what starts.
 */
export function startText(s: SeriesStart, first: FirstFit | null = null): string {
  const of = (name: string, rwp: number | null) =>
    `${name}${rwp == null ? "" : `, Rwp ${rwpText(rwp)} %`}`;
  if (seeds(first)) return `the first fit of ${of(first!.fit!.label, first!.fit!.rwp)}`;
  if (s.rwp === null) return "the current model, not fitted yet";
  return s.changed ? `the current model, changed since your last fit of ${s.pattern}`
    : `your last fit of ${of(s.pattern, s.rwp)}`;
}

/** The line under it: what comes along beside the values, or "" for nothing.
 *  The fixed values are not counted, since a file fixes some of them. */
export function keepsText(s: SeriesStart): string {
  const n = (k: number, word: string) => (k ? [`${k} ${word}${k === 1 ? "" : "s"}`] : []);
  const parts = [...n(s.ties, "tie"), ...n(s.variables, "user variable"),
                 ...(s.fixed ? ["the fixed values"] : [])];
  if (!parts.length) return "";
  const last = parts.pop()!;
  return `with ${parts.length ? `${parts.join(", ")} and ${last}` : last}`;
}

/** Where the walk starts in a list of `n`: the last pattern for a walk
 *  from last to first, else the first (`session._walk_start`). The record of
 *  "Both" reports the forward walk, which starts at the first. */
export function walkStart(direction: string, n: number): number {
  return direction === "backward" ? Math.max(0, n - 1) : 0;
}

/** "Started from" for a fit of a run the First fit seeded: a cold fit starts
 *  from the chain's initial models, which are then the First fit's, so it
 *  started from the first fit (the prototype's words). That holds for the
 *  walk's first pattern and for a cold restart later in the walk alike
 *  (`sequential.RUNGS`), which the rung alone does not say. */
export function startedFromAt(rung: Rung | string | null, fromFirst: boolean): string {
  return fromFirst && rung === "cold" ? "first fit" : startedFrom(rung);
}

/** The progress line while the fit runs: the run frame's stage count, the
 *  Console's (a fit's evaluation count is not known until it ends). */
export function fittingLine(label: string, stage: number | null, nStages: number | null): string {
  return stage && nStages ? `Fitting ${label}, stage ${stage} of ${nStages}` : `Fitting ${label}`;
}
