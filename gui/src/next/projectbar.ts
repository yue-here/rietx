/** The project bar's words and width (WP-2438), as pure functions.
 * `next/ProjectBar.svelte` draws it, from `GET /api/projects`.
 */
import { BUSY, folderOf } from "../lib/filemenu";
import { MODEL_DEFAULT } from "../lib/resize";
import { pct } from "./lastrun";
import type { RunRow } from "./runbar";

/** The bar's width, in px. *(Chosen: WP-2438, 2026-12-30 — a name of some
 *  twenty letters and its state on one line, measured on the page.)* */
export const PROJECT_BAR_WIDTH = 236;

/** How often the list is asked for while it shows, in ms. An answer with
 *  nothing new is a 304. *(Chosen: WP-2438, 2026-12-31 — a person watching a
 *  fit's stages count up; one read of 200 projects takes 0.05 s.)* */
export const PROJECTS_POLL_MS = 2000;

/** How far a running fit or search has got. */
export interface Progress { what: string; index: number | null; of: number | null }

/** A working copy an agent made of a project through this window. */
export interface AgentCopy {
  path: string;
  /** what the agent calls the work in it */
  title: string | null;
  run: Progress | null;
  read: boolean;
  rwp: number | null;
  edited: boolean;
}

/** A person's own file in a project. */
export interface ProjectFile { path: string; name: string; kind: "pattern" | "export" | "series" }

/** One project, as `GuiSession.projects` lists it. */
export interface ProjectRow {
  path: string;
  name: string;
  missing: boolean;
  in_use: boolean;
  run: Progress | null;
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
  /** oldest first */
  copies: AgentCopy[];
  /** null unless they were asked for */
  files: ProjectFile[] | null;
}

export interface ProjectListing {
  folder: string | null;
  projects: ProjectRow[];
  elsewhere: ProjectRow[];
}

/** Whether the bar can take a place beside the graphs: it, the graphs at their
 *  floor and `model`, the width of what stands at their right, all fit. Below
 *  that a bar left open hides, and one called up floats. */
export function barDocks(windowWidth: number, graphsMin: number, model: number = MODEL_DEFAULT): boolean {
  return windowWidth >= PROJECT_BAR_WIDTH + graphsMin + model;
}

export const percent = (rwp: number) => `${pct(rwp)} %`;
const offers = (n: number) => (n === 1 ? "1 offer waits" : `${n} offers wait`);

export function progress(run: Progress): string {
  return run.index && run.of ? `${run.what} ${run.index}/${run.of}` : run.what;
}

/** The copies of it an agent is fitting. */
const agentFits = (row: ProjectRow): AgentCopy[] => row.copies.filter((copy) => copy.run);

/** What a row says at its right: the first of these that holds. An agent's fit
 *  is said while the project is `folded`, since unfolded its copy's row says it. */
export function rowState(row: ProjectRow, folded = true): string {
  if (row.missing) return "Not found";
  if (row.run) return progress(row.run);
  if (row.in_use) return "In use";
  const fits = folded ? agentFits(row) : [];
  if (fits.length) return `agent ${fits.length === 1 ? copyState(fits[0]) : `${fits.length} fits`}`;
  if (row.offers) return offers(row.offers);
  return fitted(row);
}

const fitted = (at: { read: boolean; rwp: number | null }): string =>
  !at.read ? "" : at.rwp === null ? "not fitted" : percent(at.rwp);
const lastFit = (at: { rwp: number | null; edited: boolean }): string =>
  at.rwp === null ? "" : `Rwp ${percent(at.rwp)} at its last fit${at.edited ? ", and the model was changed after it" : ""}`;

/** One row of the tree as it is drawn. */
interface Drawn {
  key: string;
  level: number;
  name: string;
  /** the end of its name, which is cut only once the name is down to its first
   *  letters */
  tail?: string;
  state: string;
  /** what is under it shows; null where nothing is */
  open: boolean | null;
  /** its place among the rows it stands with, from 1, and their number */
  at: number;
  of: number;
}

/** A project, or something under one. */
export interface ProjectTreeRow extends Drawn {
  kind: "project" | "copy" | "files" | "file";
  project: ProjectRow;
  file?: ProjectFile;
}

/** A run of a watched folder (`next/runbar.ts`). */
export interface RunTreeRow extends Drawn {
  kind: "run";
  run: RunRow;
  /** when it started, as its tooltip says it: whole where the row is cut */
  started: string;
}

export type TreeRow = ProjectTreeRow | RunTreeRow;

/** A copy's state: its fit's count alone, since its title needs the room. */
const copyState = (copy: AgentCopy): string => !copy.run ? fitted(copy)
  : copy.run.index && copy.run.of ? `${copy.run.index}/${copy.run.of}` : copy.run.what;

/** What a project's `Files` row is known by. */
export const filesKey = (project: string): string => `${project}\nfiles`;

/** A group of projects and what is unfolded under each, in drawing order:
 *  the agent's copies, then `Files`. Two levels, and no more. */
export function treeRows(projects: readonly ProjectRow[], unfolded: ReadonlySet<string>): ProjectTreeRow[] {
  const out: ProjectTreeRow[] = [];
  projects.forEach((project, i) => {
    const add = (row: Omit<ProjectTreeRow, "project">) => out.push({ ...row, project });
    const open = project.missing ? null : unfolded.has(project.path);
    add({ key: project.path, kind: "project", level: 1, name: project.name, state: rowState(project, !open),
      open, at: i + 1, of: projects.length });
    if (!open) return;
    const of = project.copies.length + 1;
    project.copies.forEach((copy, n) => add({ key: copy.path, kind: "copy", level: 2,
      name: copy.title ?? "Working copy", state: copyState(copy), open: null, at: n + 1, of }));
    const files = unfolded.has(filesKey(project.path));
    add({ key: filesKey(project.path), kind: "files", level: 2, name: "Files", state: "", open: files, at: of, of });
    if (!files) return;
    const list = project.files ?? [];
    list.forEach((file, n) => add({ key: file.path, kind: "file", file, level: 3, name: file.name, state: file.kind,
      open: null, at: n + 1, of: list.length }));
  });
  return out;
}

/** The projects whose files are on screen, which the list is asked to give. */
export const filesAsked = (unfolded: ReadonlySet<string>): string[] =>
  [...unfolded].filter((key) => unfolded.has(filesKey(key))).sort();

/** Why a click on this row opens nothing now, or "". */
export const heldRow = (row: ProjectRow, busy: boolean, current: string | null): string =>
  busy && row.path !== current ? BUSY : "";

/** A row's tooltip: why it is greyed, where it is, its phases, when it was
 *  opened, and what its state leaves out. */
export function rowTip(row: ProjectRow, held = "",
                       day: (utc: string) => string = openedOn): string {
  const fits = agentFits(row).length;
  const opened = row.opened_utc ? day(row.opened_utc) : "";
  const lines = [
    held,
    row.scratch_of ? `A scratch copy of ${row.scratch_of}, which is not written to` : folderOf(row.path),
    row.phases.map(([name, group]) => (group ? `${name} (${group})` : name)).join(", "),
    opened && `Opened ${opened}`,
  ];
  if (row.missing) lines.push("No project is in this folder now");
  else if (!row.read) lines.push("Its history cannot be read");
  else lines.push(lastFit(row));
  if (row.in_use) lines.push("Another program is writing it");
  if (fits) lines.push(fits === 1 ? "An agent is fitting a copy of it" : `An agent is fitting ${fits} copies of it`);
  if (row.offers && (row.in_use || row.run || fits)) lines.push(offers(row.offers));
  return lines.filter(Boolean).join("\n");
}

/** The tooltip of a row under a project. `reveal` is the platform's own name
 *  for its file manager. */
export function underTip(row: ProjectTreeRow, held: string, reveal: string): string {
  if (row.kind === "files") return row.open ? "Fold the files" : "Show the pattern, the exports and a series' patterns";
  if (row.kind === "file") return `${reveal}\n${row.file!.path}`;
  const copy = row.project.copies.find((c) => c.path === row.key)!;
  return [held || `Show the agent's work on ${row.project.name}`, copy.title ?? "",
    copy.run?.index && copy.run.of ? `Fitting, stage ${copy.run.index} of ${copy.run.of}` : "", lastFit(copy)].filter(Boolean).join("\n");
}

/** A date a person reads, from the list's UTC stamp; "" when it has none. */
export function openedOn(utc: string): string {
  const t = Date.parse(utc);
  return Number.isFinite(t) ? new Date(t).toLocaleDateString(undefined,
    { day: "numeric", month: "short", year: "numeric" }) : "";
}

/** What a key does in the tree: the row it moves to, whether it folds or
 *  unfolds the row it is on, or null for a key that is not the tree's. The keys
 *  are WAI-ARIA's tree view's. Right unfolds, then goes in. Left folds, else
 *  goes out. A letter goes to the next row that begins with it, round the end. */
export function treeKey(key: string, at: number,
                        rows: readonly Pick<TreeRow, "name" | "level" | "open">[]): number | "fold" | "unfold" | null {
  const last = rows.length - 1;
  if (last < 0) return null;
  if (key === "ArrowDown") return Math.min(at + 1, last);
  if (key === "ArrowUp") return Math.max(at - 1, 0);
  if (key === "Home") return 0;
  if (key === "End") return last;
  if (key === "ArrowRight") {
    if (rows[at].open === false) return "unfold";
    return rows[at + 1]?.level > rows[at].level ? at + 1 : at;
  }
  if (key === "ArrowLeft") {
    if (rows[at].open) return "fold";
    for (let i = at - 1; i >= 0; i--) if (rows[i].level < rows[at].level) return i;
    return at;
  }
  if (key.length !== 1 || !/\S/.test(key)) return null;
  const letter = key.toLowerCase();
  for (let step = 1; step <= rows.length; step++) {
    const i = (at + step) % rows.length;
    if (rows[i].name.toLowerCase().startsWith(letter)) return i;
  }
  return null;
}
