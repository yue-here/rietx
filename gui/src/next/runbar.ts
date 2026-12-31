/** The words and rows of the bar in a window that watches a folder (WP-2438,
 * part C): the folder's runs, from `GET /api/watch/runs`. `next/ProjectBar.svelte`
 * draws them as it draws projects.
 */
import { percent, progress, type Progress, type RunTreeRow } from "./projectbar";

/** One run, as `WatchSession.run_list` lists it. */
export interface RunRow {
  id: string;
  /** the `label=` it was given, or null */
  name: string | null;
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

/** What a run is called. One nobody named goes by when it started, and by its
 *  project where it has one, since the folder's name is over the whole list. */
export const runName = (run: Pick<RunRow, "name" | "created" | "project">, now: number = Date.now()): string =>
  run.name ?? [run.project, startedAt(run.created, now)].filter(Boolean).join(", ");

/** A run's tooltip: what a click does, its whole name, and what its row
 *  leaves out. */
export function runTip(row: RunRow, when: (t: number) => string = startedAt): string {
  const of = row.run?.index && row.run.of
    ? `${row.patterns ? "Pattern" : "Stage"} ${row.run.index} of ${row.run.of}` : "";
  return ["Show this run", row.name ?? "", `Started ${when(row.created)}`,
    row.project ? `In the project ${row.project}` : "",
    of || (ENDED[row.state]?.[1] ?? (row.state === "unknown" ? "How it ended was not recorded" : "")),
    row.state !== "done" || row.patterns ? "" : row.rwp === null ? "It recorded no Rwp" : `Rwp ${percent(row.rwp)}`,
  ].filter(Boolean).join("\n");
}

const formats = new Map<string, Intl.DateTimeFormat>();

/** The time a run started, to the second, as a person reads it. The day is left
 *  out where it is `now`'s. A format costs 70 µs to make, and a list has 500
 *  runs, so each is made once. */
export function startedAt(t: number, now?: number, digits?: 3): string {
  const today = now !== undefined && new Date(t * 1000).toDateString() === new Date(now).toDateString();
  const key = `${today}/${digits}`;
  let format = formats.get(key);
  if (!format) {
    format = new Intl.DateTimeFormat(undefined, { ...(today ? {} : { day: "numeric", month: "short" } as const),
      hour: "2-digit", minute: "2-digit", second: "2-digit", fractionalSecondDigits: digits });
    formats.set(key, format);
  }
  return format.format(t * 1000);
}

/** The unnamed runs that started in one second with another, which a pool or a
 *  quick fit makes, by id. Their times go to the millisecond. */
function crowded(runs: readonly RunRow[]): Set<string> {
  const unnamed = runs.filter((run) => run.name === null);
  const second = (run: RunRow) => `${run.project}/${Math.floor(run.created)}`;
  const count = new Map<string, number>();
  for (const run of unnamed) count.set(second(run), (count.get(second(run)) ?? 0) + 1);
  return new Set(unnamed.filter((run) => count.get(second(run))! > 1).map((run) => run.id));
}

/** Each run's name in the list, by its id, for whatever else names it. */
export function namesOf(runs: readonly RunRow[], now: number = Date.now()): Map<string, string> {
  return new Map(runRows(runs, now).map((row) => [row.key, row.name + (row.tail ?? "")]));
}

/** The rows, as the tree draws them. */
export function runRows(runs: readonly RunRow[], now: number = Date.now()): RunTreeRow[] {
  const close = crowded(runs);
  return runs.map((run, i) => {
    const digits = close.has(run.id) ? 3 : undefined;
    const at = startedAt(run.created, now, digits);
    return { kind: "run", key: run.id, run, level: 1, name: run.name ?? run.project ?? at,
      tail: run.name === null && run.project ? `, ${at}` : undefined,
      started: startedAt(run.created, undefined, digits),
      state: runState(run), open: null, at: i + 1, of: runs.length };
  });
}

/** The list to draw while the pointer is on it: the rows it had, each saying
 *  what it says now, so a run that begins moves none of them under the
 *  pointer (`gui/STYLE.md` principle 4). */
export function heldStill(drawn: RunListing, now: RunListing): RunListing {
  const by = new Map(now.runs.map((run) => [run.id, run]));
  return { ...now, runs: drawn.runs.flatMap((run) => by.get(run.id) ?? []) };
}
