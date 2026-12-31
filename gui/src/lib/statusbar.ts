/** The status bar's words, as pure functions (WP-2207).
 *
 * The run state left the header for the status bar because a slot whose words
 * change must sit where nothing depends on its width: in the header it was a
 * content-sized pill in a right-aligned group, so a project's first run, `idle`
 * becoming `converged`, moved `Simple | Advanced`, the theme and `Cancel` 35 px
 * to the left. In the bar it is a slot that takes the room left between the
 * console toggle and `Cancel`, and the words are written here once.
 */
import { tip } from "./keys";
import { TICKED_STAGE } from "./refine";
import type { RunState } from "./stream";

/** The run's state in words: the stage and its count while a run is in flight,
 *  the last run's status after one, and `idle` before any. `null` before the
 *  first state frame arrives, which draws nothing rather than a guess. */
export function runWords(run: RunState | null): string {
  if (!run) return "";
  const r = run.run;
  if (run.state === "idle") return r.status ?? "idle";
  // the bar says what it refines, never a stage's name
  if (r.name === TICKED_STAGE) return "Refining the ticked parameters";
  let text = r.stage ?? "starting";
  if (r.stage_index) text += ` (${r.stage_index}/${r.n_stages})`;
  if (r.lebail?.pass) {
    text += `, pass ${r.lebail.pass}`;
    if (r.lebail.of) text += ` of ${r.lebail.of}`;
  }
  return text;
}

/** A reopened project's saved series has no curves, so the Map has the
 *  server replay each fit (WP-2376 task 3). Its count is said in the status
 *  bar as a running series' is, `(k/N)` after the words (Yue 2026-12-17:
 *  "Status bar is the right place."). */
export function recomputeWords(done: number, of: number): string {
  return `Recomputing fits (${done}/${of})`;
}

/** A project whose curve takes longer than its open may wait opens on its data,
 *  and the curve follows (WP-2437). Said where the server's other work is. */
export const DRAWING = "Recomputing the curve";

/** What the console toggle's click does, as a verb phrase (`gui/STYLE.md`
 *  § Components: a tooltip is a verb phrase, its shortcut on a second line). */
export function toggleTitle(project: boolean, shown: boolean): string {
  if (!project) return "No project is open";
  return tip(`${shown ? "Hide" : "Show"} the console and history`, "console");
}
