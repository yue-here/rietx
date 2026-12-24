/**
 * The File menu's items, as data (WP-2133).
 *
 * The maintainer's save model A (2026-11-07): work saves itself, so the menu
 * has no Save, and ⌘S only says "Saved". The items are the round-6 design's,
 * less ⌘N and ⌘W, which the browser keeps. Show in Finder, left out by
 * WP-2133 as a page's to lack, is the server's to run (WP-2378, the
 * maintainer's note of 2026-12-17). The graphs' pictures have no server writer: today's page leaves them
 * to the plot's own PNG/SVG buttons, and the rebuilt page hands them in as
 * `pictures`, which its graphs draw (WP-2378). Kept pure so the enabled states are asserted
 * without a DOM.
 */
import { holdsMod, keyText, type KeyId } from "./keys";
import { lastSeparator } from "./wizard";

export type MenuItem = {
  id: string;
  label: string;
  /** the shortcut, as the platform spells it */
  key?: string;
  disabled?: boolean;
  /** why it is disabled, or what a recent row points at */
  title?: string;
  sub?: Entry[];
};
export type Entry = MenuItem | "-";

/**
 * The server's export kinds (`session.EXPORT_DEFAULTS`), each with the file
 * name the dialog starts from. `tests/test_gui_file_menu.py` holds the kinds
 * and the names equal to the server's, since this file cannot import Python.
 * `modelOnly` is `_EXPORT_MODEL_ONLY`: answered from the project, no fit needed.
 * `series` is `_EXPORT_SERIES`: the last series answer, no fit needed
 * (WP-2243 task 12). Only those kinds carry it.
 */
export const EXPORT_KINDS = [
  { kind: "cif", label: "Refined structure (CIF)", file: "refinement.cif", modelOnly: false },
  { kind: "reflections", label: "Reflections (CSV)", file: "reflections.csv", modelOnly: false },
  { kind: "qpa", label: "Phase fractions (CSV)", file: "qpa.csv", modelOnly: false },
  { kind: "html", label: "Fit report (HTML)", file: "fit.html", modelOnly: false },
  { kind: "result_json", label: "Result (JSON)", file: "result.json", modelOnly: false },
  { kind: "instrument_profile", label: "Instrument profile (JSON)", file: "instrument_profile.json",
    modelOnly: true },
  // the page's own record (WP-2212): offered only where the page keeps one
  { kind: "script", label: "Console as a Python script", file: "session.py", modelOnly: true },
  // the Series panel's Save table… opens this one too (WP-2243 task 12)
  { kind: "series_table", label: "Series table (CSV)", file: "series.csv", modelOnly: false,
    series: true },
  // another program's input (WP-2378, the maintainer's note of 2026-12-17:
  // "other code. For example, Topaz GSAS for prof"). One menu row opens one
  // dialog, which picks among these (his ruling of 2026-12-17: "a single
  // export to different format modal"). `ext` names the file after the
  // project and `also` is the second file the writer puts beside it
  { kind: "topas", label: "TOPAS (.inp)", file: "refinement.inp", modelOnly: true,
    // `_topas`, so the data file beside it (`<stem>.xye`) is never the
    // measured `<project>.xye` the project was made from, in the same folder
    program: "TOPAS", ext: "_topas.inp", also: ".xye" },
  { kind: "fullprof", label: "FullProf (.pcr)", file: "refinement.pcr", modelOnly: true,
    program: "FullProf", ext: ".pcr", also: "" },
  { kind: "gsas2", label: "GSAS-II (.cif, .instprm)", file: "refinement_gsas2.cif",
    modelOnly: true, program: "GSAS-II", ext: "_gsas2.cif", also: ".instprm" },
  { kind: "gsas", label: "GSAS (.EXP, .prm)", file: "refinement.EXP", modelOnly: true,
    program: "GSAS", ext: ".EXP", also: ".prm" },
] as const;

/** One line of the export dialog's "Cannot be exported:" list, as the server
 *  groups them (WP-2378, the maintainer's ruling of 2026-12-17): the setting,
 *  and the closest equivalent the file holds, `null` when it leaves it out. */
export type LostItem = { setting: string; instead: string | null };
export type LostGroup = { group: string; items: LostItem[] };

/** The list's heading (Yue, 2026-12-18: "Instead of not exported, should we
 *  say cannot be exported?"). */
export const LOST_HEADING = "Cannot be exported:";

/** How the file states a setting it does not state as rietx computes it: ""
 *  for one it leaves out, since the heading already says so, and the closest
 *  equivalent for one it states in part. */
export function lostState(item: LostItem): string {
  return item.instead ? `partly: ${item.instead}` : "";
}

/** A group's lines, those the file leaves out wholly first, so what is lost
 *  leads and an approximation follows (Yue, 2026-12-18: "not enough to
 *  distinguish where the eye should be drawn"). Stable within each kind. */
export function lostFirst(items: readonly LostItem[]): LostItem[] {
  return [...items.filter((it) => !it.instead), ...items.filter((it) => it.instead)];
}

/** The programs the one "For another program…" dialog offers (WP-2378). */
export const PROGRAMS = EXPORT_KINDS.filter(
  (k): k is Extract<ExportKind, { program: string }> => "program" in k);

/** The menu row that opens that dialog, and the label it carries. */
export const FOREIGN_ROW = "export:foreign";
export const FOREIGN_LABEL = "For another program";

export type ExportKind = (typeof EXPORT_KINDS)[number];

export type MenuState = {
  hasProject: boolean;
  busy: boolean;
  hasResult: boolean;
  /** the drawn curve is calculated at a step no fit gave (WP-2406) */
  unfitted?: boolean;
  /** the drawn curve was computed again from the history, a fit's own included */
  redrawn?: boolean;
  /** …and the covariance its esds need is at hand, or not looked for yet (WP-1990) */
  covariance?: boolean;
  nPhases: number;
  /** what the project does, `project.method`: "mixed" when some phases are Pawley */
  method: string;
  /** every phase has atoms of its own, kept by one fitted by Pawley */
  hasAtoms: boolean;
  /** `GET /api/recent`, newest first */
  recent: { path: string; name: string; missing?: boolean }[];
  /** the open project's folder, left off Open recent */
  current: string | null;
  /** whether this page keeps the session's calls, so the script can be exported */
  scriptable?: boolean;
  /** whether a series answer is loaded, so its table can be exported (WP-2243 task 12) */
  hasSeries?: boolean;
  /** Windows, whose file manager names Show in Finder's row */
  windows?: boolean;
  /** `rietx gui --scratch`'s source, when the open project is its copy */
  scratchOf?: string | null;
  /** the graphs' own pictures, which the page draws rather than the server
   *  writes (WP-2378, inventory rows 36 and 79): listed after the server's
   *  files, as the prototype lists its Pattern plot */
  pictures?: readonly Picture[];
  mac: boolean;
};

/** A picture a graph draws, offered under Export as `picture:<id>`. */
export type Picture = { id: string; label: string; disabled?: boolean; title?: string };

const BUSY = "A run is in flight";

/** What a file cannot say of a step drawn from the history, by export kind
 *  (`GuiSession._need_own_fit`). A kind not here holds nothing it lacks. */
const REFINE_FROM_IT = "Refine from this step to write it. That adds a step, and values may move slightly.";
const NO_COVARIANCE = `The history keeps no covariance, so the esds of volumes, distances and weight fractions cannot be written. ${REFINE_FROM_IT}`;
const REDRAWN: Partial<Record<ExportKind["kind"], string>> = {
  cif: NO_COVARIANCE, qpa: NO_COVARIANCE, result_json: NO_COVARIANCE,
  html: `The history does not keep which points the Rwp counted. ${REFINE_FROM_IT}`,
};

/** A shortcut as the platform spells it. */
export const keyLabel = (mac: boolean, id: KeyId): string => keyText(id, mac ? "Mac" : "");

/** Show in Finder's row as each platform names it (WP-2378): Finder's own
 *  "Show in Finder", the prototype's; File Explorer by Windows' name for it,
 *  as VS Code's "Reveal in File Explorer" names it; and VS Code's "Open
 *  Containing Folder" on Linux, where `xdg-open` opens the folder and selects
 *  nothing. */
export function revealLabel(mac: boolean, windows: boolean): string {
  return mac ? "Show in Finder" : windows ? "Show in File Explorer" : "Open containing folder";
}

/** A recent project's name, with its folder where another row has the same one
 *  (WP-2386): a menu and the palette show no path, so the two read alike. Two
 *  folders of one name take their parents too, as far up as they differ. */
function recentLabel(path: string, name: string,
                     all: readonly { path: string; name: string }[]): string {
  const stem = name.replace(/\.rex$/, "");
  const folders = (p: string) => p.split(/[\\/]/).slice(0, -1);
  const twins = all.filter((r) => r.name === name && r.path !== path).map((r) => folders(r.path));
  if (!twins.length) return stem;
  const own = folders(path);
  const tail = (parts: string[], n: number) => parts.slice(-n).join("/");
  let n = 1;
  while (n < own.length && twins.some((t) => tail(t, n) === tail(own, n))) n++;
  const where = tail(own, n);
  return where ? `${stem} (${where})` : stem;
}

/** The File menu, in the round-6 order. */
export function fileMenu(s: MenuState): Entry[] {
  const none = !s.hasProject;
  const held = none || s.busy;
  const why = none ? "No project is open" : s.busy ? BUSY : undefined;
  const others = s.recent.filter((r) => r.path !== s.current);
  return [
    { id: "new", label: "New project…", disabled: s.busy, title: s.busy ? BUSY : undefined },
    { id: "open", label: "Open…", key: keyLabel(s.mac, "open"), disabled: s.busy,
      title: s.busy ? BUSY : undefined },
    { id: "recent", label: "Open recent", disabled: !others.length,
      sub: [
        ...others.map((r) => ({
          id: `recent:${r.path}`, label: recentLabel(r.path, r.name, s.recent),
          disabled: s.busy || !!r.missing, title: r.missing ? `Not found: ${r.path}` : r.path,
        })),
        "-",
        { id: "recent-clear", label: "Clear the list", disabled: !s.recent.length },
      ] },
    "-",
    { id: "copy", label: "Save a copy…", key: keyLabel(s.mac, "copy"), disabled: held, title: why },
    { id: "rename", label: "Rename…", disabled: held, title: why },
    { id: "move", label: "Move to…", disabled: held, title: why },
    // it changes nothing, so a run does not hold it back
    { id: "reveal", label: revealLabel(s.mac, !!s.windows), disabled: none,
      title: none ? why : s.scratchOf
        ? `Shows the scratch copy. ${s.scratchOf} is not written to.` : undefined },
    "-",
    { id: "export", label: "Export", disabled: none, title: none ? why : undefined,
      sub: exportItems(s) },
    "-",
    { id: "close", label: "Close project", disabled: held, title: why },
  ];
}

/** Export's submenu: the server's files, then the graphs' pictures after a
 *  rule, ahead of the page's own record (the prototype's order). */
function exportItems(s: MenuState): Entry[] {
  const row = (k: ExportKind): MenuItem => {
    const reason = exportBlocked(k, s);
    return { id: `export:${k.kind}`, label: `${k.label}…`, disabled: !!reason, title: reason };
  };
  const files: Entry[] = EXPORT_KINDS
    .filter((k) => !("program" in k) && (k.kind !== "script" || s.scriptable)).map(row);
  // the other programs' inputs last, after a rule, as one row opening one
  // dialog (WP-2378, the maintainer's ruling of 2026-12-17); every program
  // shares one gate, so the first one's reason is the row's
  const reason = exportBlocked(PROGRAMS[0], s);
  const programs: Entry[] = ["-", { id: FOREIGN_ROW, label: `${FOREIGN_LABEL}…`,
                                    disabled: !!reason, title: reason }];
  if (!s.pictures?.length) return [...files, ...programs];
  const at = files.findIndex((e) => e !== "-" && e.id === "export:script");
  const cut = at < 0 ? files.length : at;
  const pictures: Entry[] = s.pictures.map((p) => ({
    id: `picture:${p.id}`, label: `${p.label}…`,
    // a picture is of the graph as drawn, so a run in flight holds it back no
    // more than it does the graph's own Save image…
    disabled: !s.hasProject || !!p.disabled,
    title: !s.hasProject ? "No project is open" : p.title,
  }));
  return [...files.slice(0, cut), "-", ...pictures, ...files.slice(cut), ...programs];
}

/** Why an export kind cannot be written now, or `undefined` when it can. */
export function exportBlocked(k: ExportKind, s: MenuState): string | undefined {
  if (!s.hasProject) return "No project is open";
  if (s.busy) return BUSY;
  if ("series" in k) return s.hasSeries ? undefined : "Run a series first";
  if (!k.modelOnly && !s.hasResult) return "Run a fit first";
  if (REDRAWN[k.kind] && s.unfitted) return "Run a fit first";
  if (k.kind === "qpa" && s.method !== "rietveld" && s.method !== "mixed") return "Phase fractions need a Rietveld fit";
  if (k.kind === "qpa" && s.nPhases < 2) return "One phase: nothing to quantify";
  // the writers state atoms, and none has a form for extracted intensities
  if ("program" in k && s.method === "lebail") return "Needs a Rietveld project";
  if ("program" in k && !s.hasAtoms) return "A phase has a cell and no atoms";
  if (s.redrawn && (k.kind === "html" || !s.covariance)) return REDRAWN[k.kind];
  return undefined;
}

/** Which File menu shortcut a key press is, if any. ⌘N and ⌘W stay the browser's. */
export function shortcut(event: { key: string; metaKey: boolean; ctrlKey: boolean; shiftKey: boolean; altKey: boolean },
    on?: string):
    "open" | "copy" | "saved" | null {
  if (!holdsMod(event, on) || event.altKey) return null;
  const k = event.key.toLowerCase();
  if (k === "o" && !event.shiftKey) return "open";
  if (k === "s") return event.shiftKey ? "copy" : "saved";
  return null;
}

/** The project name's tooltip (WP-2214 row 6): the whole path the button
 *  cuts short, then the data file it reads and its point count, which the
 *  first GUI's header showed and the rebuilt bar drops ("infoslop"). Commas
 *  and plain words separate the facts, as in every tooltip (`gui/STYLE.md`). */
export function projectTip(project: { path?: string | null;
                                      data?: { filename?: string | null; n_points?: number | null } | null }
                           | null): string {
  if (!project?.path) return "File";
  const file = project.data?.filename;
  const n = project.data?.n_points;
  const facts = [file, typeof n === "number" ? `${n} point${n === 1 ? "" : "s"}` : null]
    .filter(Boolean).join(", ");
  return facts ? `${project.path}\n${facts}` : project.path;
}

/** A project's name without its suffix: `/a/b/sample.rex` → `sample`. */
export function projectStem(path: string): string {
  return path.slice(lastSeparator(path) + 1).replace(/\.rex$/, "");
}

/** The folder a project sits in: `/sample.rex` sits in `/`. */
export function folderOf(path: string): string {
  const cut = lastSeparator(path);
  return cut > 0 ? path.slice(0, cut) : cut === 0 ? path.slice(0, 1) : path;
}
