/** The HTTP surface as typed calls, and the one place an error envelope is read.
 *
 * Every route answers `{...}` on success or `{error: {code, message, where,
 * details}}` with a 4xx/5xx status, so this module turns a refusal into a thrown
 * `ApiError` carrying the *code* — which is what callers branch on.  Two codes
 * are not failures in the UI sense and are named here so panels can say so:
 * `RUN_IN_FLIGHT` (a mutating verb during a run — disable the control, do not
 * toast) and `NO_RESULT` / `NO_PROJECT` (an empty state, not an error).
 */

import type { OnScreen, Seen } from "./next/agent";
import { edits, editsProject, leavesProject } from "./next/edits";
import { refused } from "./next/inuse";
import type { ProjectListing } from "./next/projectbar";
import type { RunListing } from "./next/runbar";
import { heard, warned } from "./lib/py";

/** This load of the page, so one tab closing does not withdraw what another
 *  tab said is on screen (WP-2401). */
const PAGE = Math.random().toString(36).slice(2);

export class ApiError extends Error {
  code: string;
  status: number;
  where: string[];
  /** per refusal code; `PROJECT_IN_USE` carries one `InUseFacts` */
  details: any[];

  constructor(status: number, payload: any) {
    const error = payload?.error ?? {};
    super(error.message ?? `HTTP ${status}`);
    this.code = error.code ?? "HTTP_ERROR";
    this.status = status;
    this.where = error.where ?? [];
    this.details = error.details ?? [];
  }

  /** True when the refusal is "a run is in flight", not "you did it wrong". */
  get busy(): boolean {
    return this.code === "RUN_IN_FLIGHT";
  }

  /** True when there is simply nothing to show yet. */
  get empty(): boolean {
    return this.code === "NO_RESULT" || this.code === "NO_PROJECT";
  }
}

/** What an open may ask for beside the project. */
export interface OpenHow { copy?: boolean; take_over?: boolean; from_list?: boolean }

/** A list the page asks for again and again, with the tag its last answer came
 *  with: null where nothing in it has changed. */
async function polled<T>(path: string, tag: string | null): Promise<{ tag: string | null; listing: T } | null> {
  const response = await fetch(path, { headers: tag ? { "If-None-Match": tag } : {} });
  if (response.status === 304) return null;
  const payload = await response.json();
  if (!response.ok) throw new ApiError(response.status, payload);
  return { tag: response.headers?.get("ETag") ?? null, listing: payload };
}

async function projects(tag: string | null, files: readonly string[] = []): Promise<{ tag: string | null; listing: ProjectListing } | null> {
  const query = files.length ? `?${new URLSearchParams(files.map((path) => ["files", path]))}` : "";
  return polled(`/api/projects${query}`, tag);
}

/** One request. An edit is on the window's queue until its answer, so ⌘Z
 *  waits for it (`next/edits.ts`). Leaving the project waits for the queue. */
function call(method: string, path: string, body?: unknown, say = true): Promise<any> {
  if (leavesProject(method, path) && !edits.idle) return leave(method, path, body, say);
  const request = ask(method, path, body, say);
  return editsProject(method, path, body) ? edits.sent(request) : request;
}

async function leave(method: string, path: string, body: unknown, say: boolean): Promise<any> {
  while (!edits.idle) await edits.settled();
  return ask(method, path, body, say);
}

async function ask(method: string, path: string, body: unknown, say: boolean): Promise<any> {
  const init: RequestInit = { method, headers: {} };
  if (body !== undefined) {
    (init.headers as Record<string, string>)["Content-Type"] = "application/json";
    init.body = JSON.stringify(body);
  }
  const response = await fetch(path, init);
  const text = await response.text();
  let payload: any = null;
  try {
    payload = text ? JSON.parse(text) : null;
  } catch {
    payload = { error: { code: "BAD_RESPONSE", message: text.slice(0, 200) } };
  }
  if (!response.ok) {
    const error = new ApiError(response.status, payload);
    if (["PROJECT_IN_USE", "PROJECT_CHANGED"].includes(error.code)
        && !(body && typeof body === "object" && "ui" in body)) refused.inUse?.(error.details[0]);
    throw error;
  }
  // after the caller's own next lines, so the Console has the call first
  if (say) setTimeout(() => warned(payload).forEach((line) => heard.warning?.(line)));
  return payload;
}

/** What the last check of the text document warned. */
let lastCheck: string[] = [];

/**
 * The upload routes, which are the only ones whose body is not JSON.
 *
 * A `File` goes up as its own bytes with the filename and the reader options in
 * the query string (WP-1014); `token` re-reads a file the server already holds,
 * which is what flipping the aniso checkbox or picking another pdCIF block does.
 * Base64 in a JSON envelope would inflate the body by a third and change
 * nothing else.
 */
async function upload(kind: string, file: File | null,
                      options: Record<string, string> = {},
                      token?: string): Promise<any> {
  const query = new URLSearchParams(options);
  if (file) query.set("filename", file.name);
  if (token) query.set("upload", token);
  const response = await fetch(`/api/upload/${kind}?${query}`, {
    method: "POST",
    headers: { "Content-Type": "application/octet-stream" },
    body: file ?? new Blob([]),
  });
  const text = await response.text();
  let payload: any = null;
  try {
    payload = text ? JSON.parse(text) : null;
  } catch {
    payload = { error: { code: "BAD_RESPONSE", message: text.slice(0, 200) } };
  }
  if (!response.ok) throw new ApiError(response.status, payload);
  return payload;
}

/**
 * A route answering float64 arrays rather than JSON (WP-1461, D4): the curves,
 * every channel once. A refusal is still the JSON error envelope.
 */
async function arrays(path: string, body?: unknown): Promise<ArrayBuffer> {
  const response = await fetch(path, body === undefined ? undefined : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  if (response.ok) return response.arrayBuffer();
  const text = await response.text();
  let payload: any = null;
  try {
    payload = text ? JSON.parse(text) : null;
  } catch {
    payload = { error: { code: "BAD_RESPONSE", message: text.slice(0, 200) } };
  }
  throw new ApiError(response.status, payload);
}

/** `PATCH /api/instrument`'s answer: the new instrument, and what the edit
 *  did to the hold and free registers. `ended` names each path whose old
 *  parameter the edit removed or redefined (a Chebyshev `c3` under a
 *  P-spline), where a pending edit no longer applies. */
export interface InstrumentEdit {
  /** the calls that set what the edit changed of the project's settings: its
   *  plan, where the geometry changed */
  calls?: string[];
  node_id: string | null;
  instrument: any;
  released: string[];
  freed: string[];
  /** built paths the free register still named and the new model fixes */
  fixed: string[];
  /** the release ran after the edit: the old model built no table (WP-2212) */
  release_after?: boolean;
  /** a manual background's renumbered points the register held, held again
   *  at their new paths after the edit (WP-2382) */
  held?: string[];
  /** each renumbered point's old path → its new one (WP-2382) */
  renamed?: Record<string, string>;
  ended: string[];
}

export const api = {
  capabilities: () => call("GET", "/api/capabilities"),
  /** The whole help corpus plus `docs_url` (WP-1202/1203).  Fetched once at
   *  boot beside capabilities: it is static for the life of the build, needs
   *  no project, and is therefore not behind the in-flight 409. */
  help: () => call("GET", "/api/help"),
  version: () => call("GET", "/api/version"),
  /** What one space-group symbol constrains (WP-1206).  Project-free, like the
   *  two above: the wizard's typed-cell step asks it before anything exists,
   *  and `free_cell` is the list of boxes the cell form then draws — the rule
   *  itself stays on the server. */
  spacegroup: (symbol: string) =>
    call("GET", `/api/spacegroup?space_group=${encodeURIComponent(symbol)}`),
  /** Every space-group setting, from gemmi's tables: number, `xhm`, the
   *  short symbol, the crystal system and any origin or axes choice. */
  spacegroups: () => call("GET", "/api/spacegroups"),
  recent: () => call("GET", "/api/recent"),
  /** The project bar's list (WP-2438), or null where nothing has changed since
   *  the answer `tag` came with. `files` names the listed projects whose files
   *  come too. */
  projects,
  /** Drop one entry from the recent list; the project itself is untouched. */
  removeRecent: (path: string) => call("POST", "/api/recent/remove", { path }),
  clearRecent: () => call("POST", "/api/recent/clear"),

  /** The example projects shipped in the wheel (WP-1204).  `built` says
   *  whether opening one is a plain open or a build first, which is what lets
   *  the empty state be honest about what a first click costs. */
  examples: () => call("GET", "/api/examples"),
  openExample: (name: string) => call("POST", "/api/examples/open", { name }),
  resetExample: (name: string) => call("POST", "/api/examples/reset", { name }),

  /** The app's own `ui` keys — the person's, not a project's (WP-1044).  Same
   *  grammar as `patchProject`'s `ui`: a top-level merge, `null` drops a key,
   *  and it persists on the verb rather than on a save. */
  settings: () => call("GET", "/api/settings"),
  patchSettings: (ui: Record<string, unknown>) => call("POST", "/api/settings", { ui }),

  /** The open project's kept unapplied edits (WP-2209): `draft` is `null`
   *  when there are none; `head` is the node they were made against and
   *  `head_now` the project's. */
  recovery: () => call("GET", "/api/recovery"),
  /** Keep a project's pending edits, or delete the copy with `null`.  The
   *  write names its project, so the last one for a project just left lands. */
  putRecovery: (project: string, head: string | null, draft: unknown) =>
    call("PUT", "/api/recovery", { project, head, draft }),
  /** The same write from a page being closed: `keepalive` lets it outlive the
   *  page, and nobody is left to read its answer. */
  putRecoveryOnHide: (project: string, head: string | null, draft: unknown) => {
    fetch("/api/recovery", {
      method: "PUT", keepalive: true, headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ project, head, draft }),
    }).catch(() => {});
  },

  /** Stage a file and get it back described — phase one of an import. */
  uploadFile: (kind: string, file: File, options: Record<string, string> = {}) =>
    upload(kind, file, options),
  /** Re-read a staged file with different reader options — no second upload. */
  restage: (kind: string, token: string, options: Record<string, string> = {}) =>
    upload(kind, null, options, token),
  /** What a staged multi-scan file holds, labelled — a second walk of the
   *  ranges, so it is fetched when the picker opens and never on the preview. */
  patternScans: (token: string) =>
    call("GET", `/api/upload/pattern/scans?upload=${encodeURIComponent(token)}`),
  /** Phase two: tokens become a project.  Nothing exists on disk until this. */
  newProject: (body: Record<string, unknown>) => call("POST", "/api/project/new", body),

  /** A read-only directory listing for the "Open…" browser (WP-1205), confined
   *  server-side to the home directory and the process's cwd. `path` omitted
   *  lists the home directory. */
  fs: (path?: string) =>
    call("GET", path ? `/api/fs?path=${encodeURIComponent(path)}` : "/api/fs"),

  project: () => call("GET", "/api/project"),
  /** `how`: a working copy, or taking the project over from the window that
   *  has it; without either a project in use is refused (WP-2397). `from_list`
   *  leaves the project bar on the folder it lists (WP-2438). */
  openProject: (path: string, how: OpenHow = {}) =>
    call("POST", "/api/project/open", { path, ...how }),
  patchProject: (settings: Record<string, unknown>) => call("POST", "/api/project", settings),
  /** A flush a client may call and never must: every settings verb already
   *  saved and the model was on disk the moment its node was appended. */
  save: () => call("POST", "/api/project/save"),
  /** The File menu's folder verbs (WP-2133): each refused while a run is in
   *  flight, and none replaces a folder that is already there. */
  copyProject: (directory: string, name: string) =>
    call("POST", "/api/project/copy", { directory, name }),
  renameProject: (name: string) => call("POST", "/api/project/rename", { name }),
  moveProject: (directory: string) => call("POST", "/api/project/move", { directory }),
  closeProject: () => call("POST", "/api/project/close"),
  /** Show the project's folder in the platform's file manager (WP-2378), or
   *  a project or a file the bar lists. */
  revealProject: (path?: string) => call("POST", "/api/project/reveal", path === undefined ? undefined : { path }),

  params: () => call("GET", "/api/params"),
  /** Values, vary flags and (WP-2126) holds, limits and value restraints, in
   *  one call; the server applies limits and restraints first, as one model
   *  edit, then unholds, values, positions, vary flags and holds, and applies
   *  all of it or none.  `positions` (WP-2248) maps an atom path to a typed
   *  `[x, y, z]`, null for an axis nobody typed, which the server reads as the
   *  atom's own where the values left it.  It projects the position onto the
   *  site's DOF basis, refuses an
   *  unreachable target naming the nearest one it can reach, and sets every
   *  moved atom's displacements as one `set_values` node; `changed.positions`
   *  names them per atom. */
  patchParams: (delta: {
    values?: Record<string, number>;
    vary?: Record<string, boolean>;
    hold?: Record<string, boolean>;
    limits?: Record<string, [number | null, number | null]>;
    restraints?: Record<string, { target: number; sigma: number } | null>;
    positions?: Record<string, readonly (number | null)[]>;
    /** WP-2378 row 94: a name → `{value}` declares a user variable, first;
     *  `null` removes it, last */
    variables?: Record<string, { value: number } | null>;
    /** a path → a typed formula (`= Bm`, `= 1 - La.occ`), set after the
     *  values; `null` unties it, before them */
    ties?: Record<string, string | null>;
    /** WP-2388: an atom path → the label and species typed in its row, last */
    atoms?: Record<string, { label?: string; species?: string }>;
  } | Record<string, unknown>) =>
    call("PATCH", "/api/params", delta, false),
  /** What a typed formula would do, on a copy, nothing committed: its kind
   *  (`value`, `linear`, `expression`), the `call` it makes and the `value`
   *  it gives `path`. `variables` are the pending declarations it may read. */
  checkFormula: (path: string, formula: string,
                 variables: Record<string, { value: number }> = {}) =>
    call("POST", "/api/params/formula", { path, formula, variables }),
  /** Whether Apply would take these atoms' labels and species, on a copy,
   *  nothing committed: a refusal names the field in `where` (WP-2388). */
  checkAtoms: (atoms: Record<string, { label?: string; species?: string }>) =>
    call("POST", "/api/params/atoms", { atoms }),
  plan: () => call("GET", "/api/plan"),
  /** Either `{preset: name}` or `{plan: spec}` — a preset is stored *expanded
   *  through the mode*, so what comes back is what will actually run. */
  putPlan: (body: { preset?: string; saved?: string; plan?: unknown }) => call("PUT", "/api/plan", body),
  plans: () => call("GET", "/api/plans"),
  /** The plans saved under a name, in the state directory (WP-2378 row 104). */
  savedPlans: () => call("GET", "/api/plans/saved"),
  savePlan: (name: string, plan: unknown, replace = false) =>
    call("POST", "/api/plans/saved", { name, plan, replace }),
  deleteSavedPlan: (name: string) => call("POST", "/api/plans/saved/delete", { name }),
  /** The stages resolved against the live parameter table (WP-1208): per stage
   *  what its globs reach, what it frees on top of the last, what it cannot
   *  free and why, and the Rwp of the node that ran it. */
  planResolve: () => call("GET", "/api/plan/resolve"),

  /** The structure **plus** three derived arms: `sites` (which `…dof.k` moves
   *  each atom, and which have none at all — a fully fixed special position),
   *  `symmetry` (one gemmi lookup per phase) and `causes` (the symmetry
   *  responsible for each held row). All three are free; the Wyckoff letter is
   *  not, and lives on `symmetry()` below. */
  structure: () => call("GET", "/api/structure"),
  /** One phase's symmetry in full — Wyckoff letters and oriented site-symmetry
   *  symbols, a spglib search per atom, memoised server-side on (space group,
   *  positions).  A route of its own because a **miss** is still 2.0-5.5 ms an
   *  atom (WP-1035, re-measured 1215) and folding that into `structure()` would
   *  put it in front of every consumer of that route.  Fetched on every head
   *  move since WP-1215: a repeat ask is 1-3 us, so the atom table's `site`
   *  column no longer waits behind a button. */
  symmetry: (phase = 0) =>
    call("GET", `/api/structure/symmetry?phase=${phase}`),
  /** What changing a phase's space group would do, applying nothing: the
   *  refusals a candidate parameter table raises, the entries that gain or lose
   *  a tie, and the notes for what a table diff cannot see. */
  symmetryPreview: (phase: number, spaceGroup: string) =>
    call("POST", "/api/structure/symmetry/preview",
         { phase, space_group: spaceGroup }),
  /** …and the apply, gated on that same preview server-side. One history node. */
  setSymmetry: (phase: number, spaceGroup: string) =>
    call("POST", "/api/structure/symmetry", { phase, space_group: spaceGroup }),
  /** The same model as *drawable geometry*: the symmetry orbit with each image's
   *  rotated displacement tensor, bonds over the 27 nearest lattice
   *  translations, and the cell frame — none of which a `Structure` dump says.
   *  The arguments are drawing thresholds, not settings, which is why they ride
   *  on the query string and are never persisted. */
  structure3d: (phase = 0, bondTolerance?: number, disorder?: "all" | "major",
                centres?: string[] | null, ligands?: string[] | null,
                values?: Record<string, number> | null) => {
    const query = new URLSearchParams({ phase: String(phase) });
    if (bondTolerance !== undefined) {
      query.set("bond_tolerance", String(bondTolerance));
    }
    if (disorder !== undefined) query.set("disorder", disorder);
    // present and empty asks for none, so only null leaves the chemistry's
    if (centres != null) query.set("centres", centres.join(","));
    if (ligands != null) query.set("ligands", ligands.join(","));
    // unapplied values ride in a POST body, as `POST /api/preview` takes them
    // (WP-2218): the Structure graph's preview, which writes nothing
    return values ? call("POST", `/api/structure3d?${query}`, { values })
      : call("GET", `/api/structure3d?${query}`);
  },
  instrument: () => call("GET", "/api/instrument"),
  /** A whole validated model, not a field patch — adding a phase or an ADP block
   *  changes what the parameter table *contains* (WP-1008).  One history node. */
  patchStructure: (structure: unknown, label?: string) =>
    call("PATCH", "/api/structure", { structure, label }),
  /** The server works out what the edit asks of the hold and free registers
   *  and answers it beside the instrument (`GuiSession.instrument_patch`,
   *  WP-2229): `released`, `freed`, and the `ended` paths whose pending edits
   *  a client drops. */
  patchInstrument: (instrument: unknown, label?: string): Promise<InstrumentEdit> =>
    call("PATCH", "/api/instrument", { instrument, label }),
  /** Add to the instrument or take off it what its ⋯ menu offers (WP-2378).
   *  `two_theta` and `height` place a peak, and `index` names one to delete. */
  instrumentFeature: (feature: string, on: boolean,
                      ask: { two_theta?: number; height?: number; index?: number } = {}) =>
    call("POST", "/api/instrument/feature", { feature, on, ...ask }),
  /** Opt one atom into anisotropic ADPs.  Its own verb because both directions
   *  are physics (the isotropic tensor is not Uiso·δ, and U_eq weights by the
   *  metric) and a client that computed either would get non-orthogonal cells
   *  wrong. */
  aniso: (path: string, on: boolean) =>
    call("POST", "/api/structure/aniso", { path, on }),
  /** Switch one of a phase's corrections on or off (WP-2378). The server seeds
   *  the block; `axis` is March-Dollase's h k l and `order` the harmonics'. */
  feature: (phase: number, feature: string, on: boolean,
            ask: { axis?: number[]; order?: number } = {}) =>
    call("POST", "/api/structure/feature", { phase, feature, on, ...ask }),
  /** Fit one phase by Rietveld or by Pawley (WP-2393).  The answer names what
   *  came back with it: `restored_from` the step an Adopt's structure was taken
   *  from, `ticks` the refine ticks, `plan` the stored preset. */
  setMethod: (phase: number, method: "rietveld" | "pawley") =>
    call("POST", "/api/structure/method", { phase, method }),
  run: (body: Record<string, unknown> = { kind: "fit" }) => call("POST", "/api/run", body),
  /** `run` is the one the person was asked about, in a watching window. */
  cancel: (run?: string) => call("POST", "/api/cancel", run ? { run } : undefined),
  runState: () => call("GET", "/api/run/state"),
  /** Show an older step in a watching window, or follow the newest with null. */
  watchShow: (nodeId: string | null) => call("POST", "/api/watch/show", { node_id: nodeId }),
  /** Show one run of a watched folder, or follow the newest with null. */
  watchRun: (run: string | null) => call("POST", "/api/watch/show", { run }),
  /** A watched folder's runs, as `projects` gives projects. */
  watchRuns: (tag: string | null) => polled<RunListing>("/api/watch/runs", tag),
  /** Start an editing window on a copy of the watched project. */
  /** The last curve of a run with no view of its own, as `curves` packs one. */
  watchCurve: () => arrays("/api/watch/curve"),
  watchCopy: () => call("POST", "/api/watch/copy"),

  result: () => call("GET", "/api/result"),
  /** The pattern's every channel and the fit's curves on the ones it kept, as
   *  `rxplot.mjs`'s `unpack` reads them; before a fit, the pattern alone. */
  curves: () => arrays("/api/result/curves"),
  /** The background curve, the observed pattern and the curve's esd at each
   *  fitted channel, packed as the curves are (WP-2129). Writes nothing. */
  background: (hold: readonly string[] = [], band = true) => {
    // WP-2218: paths held for this answer alone, a person's pending holds
    const query = hold.length ? [`hold=${encodeURIComponent(hold.join(","))}`] : [];
    // the curve alone, before the compile its band needs (WP-2431)
    if (!band) query.push("band=0");
    return arrays(["/api/background", ...(query.length ? [query.join("&")] : [])].join("?"));
  },
  /** The curves at values nobody has applied, writing nothing (WP-2125): the
   *  fitted channels, the model, its background, each phase, the three
   *  residuals and the ticks, with the Rwp there. */
  preview: (values: Record<string, number>) => arrays("/api/preview", { values }),
  /** The three layers **plus** an `apply` arm parallel to `suggested_actions`:
   *  whether the server would act on each one, and what it would run.  Idle-only
   *  (Layers 1-2 read the compiled model a stage would be rewriting), so this
   *  answers 409 `RUN_IN_FLIGHT` mid-run. */
  report: () => call("GET", "/api/report"),
  /** Carry out one suggestion, as one stage, through the run machinery.
   *  `paths` disambiguates when a report suggests one kind twice (two textured
   *  phases); the server refuses rather than guessing if it is omitted. */
  applyAction: (kind: string, paths?: string[]) =>
    call("POST", "/api/report/apply", paths ? { kind, paths } : { kind }),

  history: () => call("GET", "/api/history"),
  /** What an agent is doing and has offered, and the person's notes (WP-2392, WP-2398). */
  agent: () => call("GET", "/api/agent"),
  agentMode: (mode: "approval" | "auto") => call("POST", "/api/agent/mode", { mode }),
  agentAnswer: (nodeId: string, answer: "accept" | "decline" | "go_back", reason = "") =>
    call("POST", "/api/agent/answer", { node_id: nodeId, answer, reason }),
  /** `twoTheta` is the range in view, or null at full scale. */
  agentNote: (text: string, twoTheta: [number, number] | null) =>
    call("POST", "/api/agent/note", { text, ...(twoTheta ? { two_theta: twoTheta } : {}) }),
  /** What is on screen, for an agent asked about "this peak" (WP-2401): null
   *  as the page closes, so a `keepalive` request, which outlives the page.
   *  `withhold` keeps what this view has chosen from the agent. Answers what an
   *  agent reads now, or null where the server took no view. */
  agentView: async (project: string, view: OnScreen | null, withhold = false): Promise<Seen | null> => {
    try {
      const response = await fetch("/api/agent/view", {
        method: "POST", keepalive: true, headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ project, page: PAGE, view, withhold }),
      });
      return response.ok ? (await response.json()).view : null;
    } catch {
      return null; // the server is closing
    }
  },
  /** The fit running in the agent's copy; `since` is the curve the page holds. */
  agentLive: (since: number | null) =>
    call("GET", `/api/agent/live${since == null ? "" : `?since=${since}`}`),
  agentStop: (run: string) => call("POST", "/api/agent/stop", { run }),
  /** `keep` leaves the project's regions, range and mode as they are (⌘Z);
   *  else the step's come back with it, and `put_back` says which changed */
  checkout: (nodeId: string, keep = false) => call("POST", "/api/history/checkout",
    { node_id: nodeId, ...(keep ? { settings: "keep" } : {}) }),
  /** Checkout **plus** a tag: this DAG has only `head` and tags, so "branch"
   *  names a fork point rather than creating a ref (WP-1008). */
  branch: (nodeId: string, name: string) =>
    call("POST", "/api/history/branch", { node_id: nodeId, name }),
  tag: (nodeId: string, name: string) =>
    call("POST", "/api/history/tag", { node_id: nodeId, name }),
  annotate: (nodeId: string, body: { label?: string; notes?: Record<string, string> }) =>
    call("POST", "/api/history/annotate", { node_id: nodeId, ...body }),
  /** Parameter values that differ between two nodes — the question a compare view
   *  actually has, and the reason a node's ~10 kB state is not in `/api/history`. */
  historyDiff: (a: string, b: string) =>
    call("GET", `/api/history/diff?a=${encodeURIComponent(a)}&b=${encodeURIComponent(b)}`),
  historyCompare: (ids: string[]) =>
    call("GET", `/api/history/compare?ids=${encodeURIComponent(ids.join(","))}`),
  /** One node's calculated curve, recomputed at its own values on its own
   *  channels, packed as the curves are (WP-2211). Writes nothing. */
  historyCurves: (nodeId: string) =>
    arrays(`/api/history/curves?node=${encodeURIComponent(nodeId)}`),

  textdoc: () => call("GET", "/api/textdoc"),
  putTextdoc: async (text: string, baseRevision?: string, validateOnly = false) => {
    const answer = await call("PUT", "/api/textdoc", {
      text,
      base_revision: baseRevision,
      validate_only: validateOnly,
    }, !validateOnly);
    // every pause in typing checks the text, so a check says only what the last did not
    if (validateOnly) {
      const lines = warned(answer);
      const fresh = lines.filter((line) => !lastCheck.includes(line));
      lastCheck = lines;
      fresh.forEach((line) => heard.warning?.(line));
    }
    return answer;
  },

  /** The stored peak list plus the decimated raw pattern — the one payload the
   *  plot can draw before any fit exists (WP-1027). */
  peaks: () => call("GET", "/api/peaks"),
  /** `pick_peaks`'s three options (WP-2124); an absent one is the default. */
  pickPeaks: (body: { shoulders?: boolean; flag_contamination?: boolean;
                      two_theta_range?: [number, number] } = {}) =>
    call("POST", "/api/peaks", body),
  addPeak: (twoTheta: number) => call("POST", "/api/peaks/add", { two_theta: twoTheta }),
  movePeak: (index: number, twoTheta: number) =>
    call("POST", "/api/peaks/move", { index, two_theta: twoTheta }),
  removePeak: (index: number) => call("POST", "/api/peaks/remove", { index }),
  flagPeak: (index: number, body: { use_for_indexing?: boolean; flags?: string[] }) =>
    call("POST", "/api/peaks/flag", { index, ...body }),
  /** the peak list as it was before the last edit, and that edit again (WP-2240) */
  undoPeaks: () => call("POST", "/api/peaks/undo", {}),
  redoPeaks: () => call("POST", "/api/peaks/redo", {}),
  refitGroup: (group: number, nComponents?: number) =>
    call("POST", "/api/peaks/refit",
         nComponents === undefined ? { group } : { group, n_components: nComponents }),
  /** An indexing run on the one run state machine: same worker, same 409, the
   *  engines' own events on the same stream. */
  index: () => call("POST", "/api/index"),
  /** The last answer, with the sentence an adoption of each candidate records. */
  indexResult: () => call("GET", "/api/index/result"),
  /** One candidate's predicted positions, for the plot overlay (WP-1211).  Its
   *  own route rather than an arm of the answer above, because it is a cost the
   *  answer should not carry: hundreds of floats per candidate, wanted for one
   *  at a time.  Over the server's cap it is a sample — read `n_total`. */
  candidateTicks: (candidate: number) =>
    call("GET", `/api/index/ticks?candidate=${candidate}`),
  adoptCandidate: (candidate: number, spaceGroup?: string, mode?: "lebail" | "pawley") =>
    call("POST", "/api/index/adopt", {
      candidate, ...(spaceGroup ? { space_group: spaceGroup } : {}), ...(mode ? { mode } : {}) }),
  /** Rank one candidate's extinction classes — the same run machine, and a
   *  measurement any candidate may ask for. */
  screenExtinctions: (candidate: number) =>
    call("POST", "/api/index/extinction", { candidate }),
  extinctionResult: () => call("GET", "/api/index/extinction"),

  /** The staged series and its chain settings (WP-1016).  Answers before any
   *  file is staged — the empty list plus the defaults *is* the empty state. */
  series: () => call("GET", "/api/series"),
  /** Replace the list and/or the settings.  A whole-list PUT because the order
   *  **is** the series, and every file is read server-side here rather than at
   *  run time — a file that does not parse is a message about that file, not a
   *  chain that dies half way through. */
  putSeries: (body: Record<string, unknown>) => call("PUT", "/api/series", body, false),
  /** One run on the one run machine: same worker, same 409, and the per-pattern
   *  events on the same stream with `series_index` stamped on. */
  runSeries: (plan?: unknown) =>
    call("POST", "/api/series/run", plan ? { plan } : {}),
  /** Entries, trajectories with esds, and the fences. Each trajectory carries
   *  its largest forward/backward gap in esds (`n_sigma`) and where it sits. */
  seriesResult: () => call("GET", "/api/series/result"),
  /** One member's channels and curves, as `curves` sends the project's: built
   *  by the same function, so the σ and the residuals are the same arithmetic. */
  seriesCurves: (index: number) => arrays(`/api/series/curves?index=${index}`),
  /** One member by its place in a list, the run's or the staged one, with
   *  its fit wherever one has landed, mid-run too (WP-2243). */
  seriesPattern: (pattern: number, of: "run" | "staged") =>
    arrays(`/api/series/curves?pattern=${pattern}&of=${of}`),
  /** Every staged pattern's counts on one 2θ grid, and each fitted one's
   *  difference in esd, packed as the curves are (WP-2243). Before a run too. */
  seriesMap: () => arrays("/api/series/map"),
  /** That pattern's own history tree — **read-only**: a tree is pinned to its
   *  data fingerprint, so its nodes cannot be checked out into this project. */
  seriesHistory: (index: number) =>
    call("GET", `/api/series/history?index=${index}`),

  /** One export kind; with `directory` it is written there rather than into
   *  `exports/`, and an existing file is refused unless `overwrite` (WP-2133). */
  export: (kind: string, body: { directory?: string; filename?: string; overwrite?: boolean;
                                 script?: string; preview?: boolean } = {}) =>
    call("POST", `/api/export/${kind}`, body),
  events: (since: number) => call("GET", `/api/events?poll=1&since=${since}`),
};
