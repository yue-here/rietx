/**
 * What the last run did, in one line that stays until the next one (WP-2389).
 *
 * A converged model re-fits in 0.16 s on the fluorapatite example, so a word
 * shown only while a run is in flight comes and goes unread. Two things answer
 * that. The running state is held on screen for `MIN_RUN_MS`, which delays
 * neither the result nor the next run. Then the status bar's run slot keeps
 * this line: what ran, the Rwp before and after, the largest shift, the
 * cycles and the time.
 *
 * The line reports numbers and calls nothing better or worse (docs/rulings.md
 * § Triggers). "No value changed" is the server's equality test on the
 * parameters, with no tolerance (`session.py:GuiSession._with_moves`). A Le Bail
 * or Pawley run refines intensities no parameter lists, so it is never said to
 * have changed or refined nothing: its numbers are given instead.
 */
import { PLAN, TICKED, TICKED_STAGE } from "../lib/refine";
import type { RunState } from "../lib/stream";

/** The least time a run's words and the button's `Refining…` stay up. Android's
 *  ContentLoadingProgressBar holds its bar 500 ms for the same reason. */
export const MIN_RUN_MS = 500;

export interface LastRun {
  text: string;
  /** the second line of the tooltip: which parameter moved most, or "" */
  detail: string;
  failed: boolean;
}

export const pct = (v: number) => (v * 100).toFixed(2);

/** A duration to the figure a person reads: 0.16 s, 12.3 s, 2 min 5 s. */
export function seconds(t: number): string {
  if (t < 9.995) return `${t.toFixed(2)} s`;
  if (t < 59.95) return `${t.toFixed(1)} s`;
  const whole = Math.round(t);
  return `${Math.floor(whole / 60)} min ${whole % 60} s`;
}

/** A shift in esd to two figures; a start far from any answer is `over 1000`. */
export function shiftText(esd: number): string {
  if (esd > 1000) return "over 1000 esd";
  if (esd < 0.01) return "under 0.01 esd";
  return `${Number(esd.toPrecision(2))} esd`;
}

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

/** The choice as the action bar names it, or the one stage run by hand. */
function whatRan(r: RunState["run"]): string {
  if (r.name === TICKED_STAGE) return r.how?.reason === "asked" ? `${TICKED.ran}, all at once` : TICKED.ran;
  if (r.kind === "stage") return r.name ? `Stage ${r.name}` : TICKED.ran;
  if (r.how?.ran === "one_stage") return `${PLAN.ran}, in one stage`;
  const n = r.completed_stages?.length ?? 0;
  return n ? `${PLAN.ran}, ${plural(n, "stage")}` : PLAN.ran;
}

/** The same, as the subject of "failed". */
function failing(r: RunState["run"]): string {
  if (r.name === TICKED_STAGE) return TICKED.word;
  return r.kind === "stage" ? whatRan(r) : PLAN.word;
}

const WHAT: Record<string, string> = {
  index: "Indexing", extinction: "The extinction screen", series: "The series",
  series_first: "The first fit",
};

/** The line for the run frame, or `null` where there is no finished run to
 *  describe: none yet, one in flight, or a workflow's, whose own panel says
 *  what it found. A failure is said for every kind. */
export function lastRun(frame: RunState | null): LastRun | null {
  const r = frame?.run;
  if (!r || frame.state !== "idle" || !r.status) return null;
  const refined = r.kind === "fit" || r.kind === "stage";
  const time = r.elapsed == null ? "" : seconds(r.elapsed);
  if (r.status === "failed") {
    // the exception's class is the Console's business, not the reader's
    const why = (r.error?.message ?? "").replace(/^\w*(Error|Exception): /, "");
    const what = refined ? failing(r) : WHAT[r.kind ?? ""] ?? "The run";
    return { text: `${what} failed${time && ` after ${time}`}${why && `: ${why}`}`, detail: "", failed: true };
  }
  if (!refined) return null;
  if (r.status === "cancelled") {
    const done = r.completed_stages?.length ?? 0;
    const left = done
      ? `The model keeps the ${done === 1 ? "first stage" : `first ${done} stages`}${r.n_stages ? ` of ${r.n_stages}` : ""}.`
      : "The model is as it was before the run.";
    return { text: `Stopped${time && ` after ${time}`}. ${left}`, detail: "", failed: false };
  }
  const what = whatRan(r);
  const m = r.moves;
  const rwp = r.rwp == null ? "" : `Rwp ${pct(r.rwp)} %`;
  const list = (...parts: string[]) => parts.filter(Boolean).join(", ");
  if (m && !m.intensities && m.n_free === 0 && m.n_moved === 0) {
    const none = r.name === TICKED_STAGE
      ? `Nothing is ticked, so nothing was refined. Tick parameters, or press ${PLAN.word}.`
      : `${what}: no parameter is free, so nothing was refined.`;
    return { text: none, detail: "", failed: false };
  }
  if (m && !m.intensities && m.n_moved === 0 && r.status === "converged") {
    return { text: `${what}: no value changed. The fit had already converged. ${list(rwp, time)}`,
             detail: "", failed: false };
  }
  const ended = r.status === "max_iter" ? "stopped at its limit of cycles"
    : r.status === "diverged" ? "diverged" : "";
  const moved = r.rwp != null && m?.rwp_before != null
    ? `Rwp ${pct(m.rwp_before)} → ${pct(r.rwp)} %` : rwp;
  const shift = m?.max_shift ? `largest shift ${shiftText(m.max_shift.esd)}` : "";
  const cycles = m?.cycles == null ? "" : plural(m.cycles, "cycle");
  return {
    text: `${what}: ${list(ended, moved, shift, cycles, time)}`,
    detail: m?.max_shift ? `The largest shift is ${m.max_shift.path}` : "",
    failed: false,
  };
}
