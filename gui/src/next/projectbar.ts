/** The project bar's words and width (WP-2438), as pure functions.
 * `next/ProjectBar.svelte` draws it, from `GET /api/projects`.
 */
import { BUSY, folderOf } from "../lib/filemenu";
import { MODEL_DEFAULT } from "../lib/resize";
import { pct } from "./lastrun";

/** The bar's width, in px. *(Chosen: WP-2438, 2026-12-30 — a name of some
 *  twenty letters and its state on one line, measured on the page.)* */
export const PROJECT_BAR_WIDTH = 236;

/** How often the list is asked for while it shows, in ms. An answer with
 *  nothing new is a 304. *(Chosen: WP-2438, 2026-12-31 — a person watching a
 *  fit's stages count up; one read of 200 projects takes 0.05 s.)* */
export const PROJECTS_POLL_MS = 2000;

/** One project, as `GuiSession.projects` lists it. */
export interface ProjectRow {
  path: string;
  name: string;
  missing: boolean;
  in_use: boolean;
  /** how far a running fit or search has got */
  run: { what: string; index: number | null; of: number | null } | null;
  /** its history could be read */
  read: boolean;
  /** the last fit's, a fraction */
  rwp: number | null;
  /** the model was changed after that fit */
  edited: boolean;
  offers: number;
  phases: [string, string][];
  opened_utc: string | null;
  /** the project this window's scratch copy was made from */
  scratch_of?: string | null;
}

export interface ProjectListing {
  folder: string | null;
  projects: ProjectRow[];
  elsewhere: ProjectRow[];
}

/** Whether the bar takes a place beside the graphs: it, the graphs at their
 *  floor and the model at its opening width all fit. Below that it floats. */
export function barDocks(windowWidth: number, graphsMin: number): boolean {
  return windowWidth >= PROJECT_BAR_WIDTH + graphsMin + MODEL_DEFAULT;
}

const percent = (rwp: number) => `${pct(rwp)} %`;
const offers = (n: number) => (n === 1 ? "1 offer waits" : `${n} offers wait`);

function progress(run: NonNullable<ProjectRow["run"]>): string {
  return run.index && run.of ? `${run.what} ${run.index}/${run.of}` : run.what;
}

/** What a row says at its right: the first of these that holds. */
export function rowState(row: ProjectRow): string {
  if (row.missing) return "Not found";
  if (row.run) return progress(row.run);
  if (row.in_use) return "In use";
  if (row.offers) return offers(row.offers);
  if (!row.read) return "";
  return row.rwp === null ? "not fitted" : percent(row.rwp);
}

/** Why a click on this row opens nothing now, or "". */
export const heldRow = (row: ProjectRow, busy: boolean, current: string | null): string =>
  busy && row.path !== current ? BUSY : "";

/** A row's tooltip: why it is greyed, where it is, its phases, when it was
 *  opened, and what its state leaves out. */
export function rowTip(row: ProjectRow, held = "",
                       day: (utc: string) => string = openedOn): string {
  const opened = row.opened_utc ? day(row.opened_utc) : "";
  const lines = [
    held,
    row.scratch_of ? `A scratch copy of ${row.scratch_of}, which is not written to` : folderOf(row.path),
    row.phases.map(([name, group]) => (group ? `${name} (${group})` : name)).join(", "),
    opened && `Opened ${opened}`,
  ];
  if (row.missing) lines.push("No project is in this folder now");
  else if (!row.read) lines.push("Its history cannot be read");
  else if (row.rwp !== null) {
    lines.push(`Rwp ${percent(row.rwp)} at its last fit${row.edited ? ", and the model was changed after it" : ""}`);
  }
  if (row.in_use) lines.push("Another program is writing it");
  if (row.offers && (row.in_use || row.run)) lines.push(offers(row.offers));
  return lines.filter(Boolean).join("\n");
}

/** A date a person reads, from the list's UTC stamp; "" when it has none. */
export function openedOn(utc: string): string {
  const t = Date.parse(utc);
  return Number.isFinite(t) ? new Date(t).toLocaleDateString(undefined,
    { day: "numeric", month: "short", year: "numeric" }) : "";
}

/** The row a key moves to in the tree, or null for a key that is not its own:
 *  WAI-ARIA's tree view keys for rows that hold no others. A letter goes to the
 *  next row that begins with it, round the end. */
export function treeKey(key: string, at: number, names: readonly string[]): number | null {
  const last = names.length - 1;
  if (last < 0) return null;
  if (key === "ArrowDown") return Math.min(at + 1, last);
  if (key === "ArrowUp") return Math.max(at - 1, 0);
  if (key === "Home") return 0;
  if (key === "End") return last;
  if (key.length !== 1 || !/\S/.test(key)) return null;
  const letter = key.toLowerCase();
  for (let step = 1; step <= names.length; step++) {
    const i = (at + step) % names.length;
    if (names[i].toLowerCase().startsWith(letter)) return i;
  }
  return null;
}
