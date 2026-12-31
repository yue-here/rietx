/** The words and rows of the bar in a window that watches a folder (WP-2438,
 * part C): the folder's runs, from `GET /api/watch/runs`. `next/ProjectBar.svelte`
 * draws them as it draws projects.
 */
import { percent, progress, type Progress, type RunTreeRow } from "./projectbar";

/** One run, as `WatchSession.run_list` lists it. */
export interface RunRow {
  id: string;
  /** its label. Runs nobody named share their folder's or project's */
  name: string;
  /** when it started, Unix time */
  created: number;
  /** `runs.liveness_of`'s state */
  state: string;
  /** going, and asked to stop */
  stopping: boolean;
  run: Progress | null;
  /** how many patterns a series has; null for any other run */
  patterns: number | null;
  /** the last Rwp it recorded, a fraction */
  rwp: number | null;
  /** the project of the folder it was recorded in */
  project: string | null;
}

export interface RunListing {
  folder: string;
  /** newest first */
  runs: RunRow[];
  /** how many older ones are not listed */
  older: number;
}

const ENDED: Record<string, [string, string]> = {
  failed: ["failed", "It failed"],
  cancelled: ["stopped", "It was stopped"],
  abandoned: ["unfinished", "It ended without finishing"],
};

const patterns = (n: number) => `${n} pattern${n === 1 ? "" : "s"}`;

/** What a run's row says at its right. A series is told without an Rwp, since
 *  the one it recorded last is one pattern's (`next/watch.ts:watchWords`). */
export function runState(row: RunRow): string {
  if (row.stopping) return "stopping";
  if (row.run) return progress(row.run);
  if (row.state !== "done") return ENDED[row.state]?.[0] ?? "";
  return row.patterns ? patterns(row.patterns) : row.rwp === null ? "finished" : percent(row.rwp);
}

/** A run's tooltip: what a click does, its whole name, and what its row
 *  leaves out. */
export function runTip(row: RunRow, when: (t: number) => string = startedAt): string {
  const of = row.run?.index && row.run.of
    ? `${row.patterns ? "Pattern" : "Stage"} ${row.run.index} of ${row.run.of}` : "";
  return ["Show this run", row.name, `Started ${when(row.created)}`,
    row.project ? `In the project ${row.project}` : "",
    of || (ENDED[row.state]?.[1] ?? (row.state === "unknown" ? "How it ended was not recorded" : "")),
    row.state !== "done" || row.patterns ? "" : row.rwp === null ? "It recorded no Rwp" : `Rwp ${percent(row.rwp)}`,
  ].filter(Boolean).join("\n");
}

/** The day and the time a run started, as a person reads them. */
export const startedAt = (t: number): string => new Intl.DateTimeFormat(undefined,
  { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", second: "2-digit" }).format(t * 1000);

/** The rows, as the tree draws them. */
export const runRows = (runs: readonly RunRow[]): RunTreeRow[] => runs.map((run, i) => ({
  kind: "run", key: run.id, run, level: 1, name: run.name, state: runState(run),
  open: null, at: i + 1, of: runs.length }));

/** The list to draw while the pointer is on it: the rows it had, each saying
 *  what it says now, so a run that begins moves none of them under the
 *  pointer (`gui/STYLE.md` principle 4). */
export function heldStill(drawn: RunListing, now: RunListing): RunListing {
  const by = new Map(now.runs.map((run) => [run.id, run]));
  return { ...now, runs: drawn.runs.flatMap((run) => by.get(run.id) ?? []) };
}
