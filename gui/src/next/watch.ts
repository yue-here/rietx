/** The window's watching mode in words (WP-2391): `rietx gui --watch`, a view
 *  of a project another process refines.
 *
 * The server says what is true, in `watch` on the run frame and the project
 * document. These functions are how the window says it. */
import { runWords } from "../lib/statusbar";
import type { RunState } from "../lib/stream";
import { pct, seconds } from "./lastrun";

/** What the server sends beside `head` while the window watches
 *  (`gui/watching.py`, `_watch`). */
export interface Watch {
  path: string;
  /** which history the node ids belong to: another one when the project is
   *  made again at the same path */
  log: string | null;
  /** no project is at the path yet */
  waiting: boolean;
  /** the shown node is the project's newest head, and moves with it */
  following: boolean;
  /** the project's own head, which the other process moves */
  live_head: string | null;
  n_nodes: number;
  /** steps the project gained since the window last followed */
  fresh: number;
  /** counts the settings read anew, and every read: a plan, a range or a note
   *  changes without a new step */
  settings: number;
  reads: number;
  /** the newest recorded run, or null while there is none */
  run: { state: string; label: string; id: string; stoppable: boolean } | null;
  /** why the last read failed; the window keeps the read before it */
  unreadable: string | null;
}

/** Why a control that changes the model is off, in this mode. */
export const WATCHING_WHY = "This window only watches. Open a working copy to change the model.";

/** The palette's commands that look and change nothing. Every other command
 *  is left out of the mode, so a new one stays out until it is added here. */
const LOOKING = /^(graphs|model|console|report|maximise|stop|filter|history|settings|palette|keys)$|^(model|graph|theme|Pattern graph|Structure graph):/;
export const looks = (id: string): boolean => LOOKING.test(id);

/** What the last run came to, by `runs.liveness_of`'s states. Beside an older
 *  step it is the newest fit, since the step drawn is a fit too. */
const ENDED: Record<string, string> = {
  done: "finished",
  failed: "failed",
  cancelled: "stopped",
  abandoned: "ended without finishing",
};

/** The status bar's words: what the other process is doing, or last did. */
export function watchWords(watch: Watch, run: RunState | null): string {
  if (watch.waiting) return "";
  if (watch.unreadable) return `Not read: ${watch.unreadable}`;
  if (run?.state === "running" || run?.state === "cancelling") return runWords(run);
  if (!watch.run) return "No fit yet";
  const ended = ENDED[watch.run.state], r = run?.run;
  const said = ended ? `${watch.following ? "Last" : "Newest"} fit ${ended}` : "";
  if (watch.run.state !== "done" || r?.rwp == null) return said;
  // the numbers an editing window gives after a run, as far as a record holds them
  return `${said}: Rwp ${pct(r.rwp)} %${r.elapsed == null ? "" : `, ${seconds(r.elapsed)}`}`;
}

/** Whether those words say something went wrong. */
export const wentWrong = (watch: Watch | null): boolean =>
  !!watch?.unreadable || watch?.run?.state === "failed" || watch?.run?.state === "abandoned";
