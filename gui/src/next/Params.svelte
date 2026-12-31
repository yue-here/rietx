<script lang="ts">
  import type { Picked } from "./agent";
  import { tick, untrack } from "svelte";

  /**
   * The Parameters panel at `/next` (WP-2216): `panels/Params.svelte` (WP-2126),
   * moved into the rebuild because the rebuild changes it (gui/CLAUDE.md, a
   * shared panel moves into `gui/src/next/` first), so today's page does not
   * move. What differs from today's, each as the prototype writes it: the
   * filter's placeholder and face, units with a degree sign (`° 2θ`, never
   * `deg 2θ`), and the broadening rows' short names (`Lorentzian size`, one
   * line). The polish PR (2026-11-11, "Merge, then polish") draws it to the
   * prototype: the filter box, the row under it whose links jump to each
   * band, the band, 32 px rows that indent once under a group, the group's
   * free count, the quiet checkbox, 22 px value boxes and the atom table's
   * header. Everything else is today's panel, and the swap deletes that one.
   *
   * Every row of the θ vector, read as a crystallographer reads a refinement.
   *
   * Per phase, single parameters are rows and each family for one effect is
   * a group, in the order a refinement frees them (grouping B, 2026-11-07);
   * the cell's held rows fold into one line; one atom is one row. The tree is
   * `lib/paramtree.ts`, the numbers `lib/numslot.ts`, so nothing here decides
   * what a row is or how a number is written.
   *
   * Rules carried from the old table. A row that cannot be freed gets **no
   * checkbox**: its mark says which of the five reasons holds it, and
   * `held_because` is its help text (WP-1004, WP-1214). A hold is the one
   * reason a user can lift, so its mark is the padlock and pressing it
   * unholds. A bulk free/fix sends the filter's **glob**, one `set_vary` and
   * one history node (WP-1011). Edits gather until the action bar's Apply
   * (WP-2123), which sends one `PATCH /api/params`.
   *
   * Structural edits live in two menus (the maintainer's ruling of
   * 2026-11-11, WP-2214 rows 121-131): a phase band's ⋯ holds Rename…,
   * Add atom… and Replace from CIF…, and an atom row's
   * context menu holds Anisotropic ADPs and Delete. A phase's space group and
   * its method are changed on the band, by the word that states each (the
   * maintainer, 2026-12-20, WP-2393). An atom's label and
   * species are typed in its row, as its numbers are, and wait for Apply
   * with them (WP-2388).
   * Each acts at once, one history node through today's verb (interaction
   * rules 11 and 12), and waits while edits are pending, since a deleted atom
   * renumbers the paths a pending edit names. The filter row's ⋯ holds the
   * bulk Free and Fix. The Instrument band's ⋯ holds Source and geometry…,
   * which opens the Instrument dialog (WP-2218, rows 133-136), and the
   * surface roughness and peaks the instrument can carry (WP-2378).
   *
   * The layout rule (2026-11-07): no click moves the layout unless it asks
   * to. So the editor and its popover float (`position: fixed`), a pending
   * edit is a tint, a box and a padlock share one 18 px slot, and every
   * number sits in slots sized from the last fit, never from what is typed.
   */
  import { instrumentScript, modelsScript, structureScript, type Say } from "./console";
  import { methodNotes, methodRows, methodWord, type Method,
           type PhaseMethod } from "../lib/method";
  import { FEATURE_LABELS, featureHints, featureRows, orientationOf, type Feature, type Hint,
           type PhaseFeatures } from "../lib/features";
  import { instrumentCommands, instrumentHints, instrumentRows, type InstrumentFeatures,
           type InstrumentHint, type Roughness } from "../lib/instrumentfeatures";
  import { ApiError, api } from "../api";
  import { refusalOf, type Refusal } from "../lib/refusal";
  import FileRefusal from "../panels/FileRefusal.svelte";
  import Help from "../Help.svelte";
  import HeldMark from "../HeldMark.svelte";
  import Padlock from "../Padlock.svelte";
  import { fnmatch } from "../lib/fnmatch";
  import { py, warned } from "../lib/py";
  import { clone, newAtom } from "../lib/model";
  import { paramKey, resolve, type HelpCorpus } from "../lib/help";
  import { drawnU, editText, expText, numParts, slotWidth, slotsFor, type NumParts,
           type Slots } from "../lib/numslot";
  import { buildTree, componentsOf, MATRIX, phasesNamed, phaseTitle, triState, withoutComponent,
           type AtomRow, type Component, type Group, type Line,
           type Section } from "../lib/paramtree";
  import type { AtomNames, ParamsDraft, VariableSpec } from "../lib/recovery";
  import { asGlob, editState, matches, panelRows, selection,
           validateEdit, varyEdit, varyOf, type ParamRow } from "../lib/table";
  import Ask, { type AskField } from "./Ask.svelte";
  import { tableFonts } from "./fonts";
  import Instrument from "./Instrument.svelte";
  import type { Anode } from "./instrument";
  import Menu, { type MenuAt, type MenuEntry } from "./Menu.svelte";
  import SpaceGroup from "./SpaceGroup.svelte";
  // the typeset symbol, named apart from the symmetry editor above
  import SymbolText from "../SpaceGroup.svelte";
  import { shortTitle, unitText } from "./words";
  import { put, unsent, unsentFields } from "../lib/pending";
  import { formulaExamples, formulaName, hintValue, insertName, isFormula, nameList, namedPaths, renamePath, storedNames,
           tieFormula, tieSources, variableFor, variableNameProblem, type Candidate,
           type NameContext, type ResolveContext } from "./formula";
  import { tip } from "../lib/keys";
  import { atomAt, atomBase, atomIndex, splitAtom } from "../lib/atompath";

  let {
    head = null,
    busy = false,
    busyWhy = "A run is in flight",
    corpus = null,
    anodes = [],
    say = () => {},
    onpending = (_touched: number, _invalid: string) => {},
    onticked = (_n: number | null) => {},
    onholds = (_holds: ReadonlyMap<string, boolean>) => {},
    onmoved = () => {},
    onatomwidth = (_extra: { drawn: number; fitted: number } | null, _head: string | null) => {},
  }: {
    head?: string | null;
    busy?: boolean;
    /** why an edit waits while `busy` */
    busyWhy?: string;
    corpus?: HelpCorpus | null;
    /** `GET /api/capabilities`'s anodes, for the Instrument dialog */
    anodes?: readonly Anode[];
    say?: Say;
    /** the pending edits, reported to the shell's action bar (WP-2123): how
     *  many, and the first invalid one's reason or "" */
    onpending?: (touched: number, invalid: string) => void;
    /** how many parameters are ticked, a pending tick among them, so the action
     *  bar fills the run that has something to do; null until the table loads */
    onticked?: (n: number | null) => void;
    /** the pending holds and releases, path or glob → held, reported so the
     *  Background graph's term chips share them (WP-2218) */
    onholds?: (holds: ReadonlyMap<string, boolean>) => void;
    /** a structural edit landed: the head moved under the shell */
    onmoved?: () => void;
    /** a load landed and drew the atom tables: the px the widest needs beyond
     *  its box, which may be negative, and the head it was drawn at; null when
     *  the panel is hidden or holds no atom table. The shell opens the panel
     *  at the width this asks for (WP-2378, "panel width"). */
    onatomwidth?: (extra: { drawn: number; fitted: number } | null, head: string | null) => void;
  } = $props();

  type Limits = [number | null, number | null];
  type Restraint = { target: number; sigma: number } | null;

  /** the table as the server sent it; `rows` adds the user variables an
   *  edit declares and leaves out those it removes (WP-2378 row 94) */
  let served = $state<ParamRow[]>([]);
  let nFree = $state(0);
  let structure = $state<any>(null);
  /** the head `structure` was loaded at, `head` as the load began */
  let structureAt = $state<string | null>(null);
  let sites = $state<any[]>([]);
  let symmetry = $state<any[]>([]);
  /** each phase's method and what it can be switched to (WP-2393) */
  let methods = $state<PhaseMethod[]>([]);
  let features = $state<PhaseFeatures[]>([]);
  let instrumentFeatures = $state<InstrumentFeatures | null>(null);
  let letters = $state<any[]>([]);
  let query = $state("");
  let error = $state("");
  /** A verb's refusal, in its own words. Its own field, because the reload a
   *  moved head triggers clears `error`, and an apply that lands its first
   *  call and fails its second moves the head (gui/CLAUDE.md, WP-1014). */
  let refusal = $state("");
  /** the last CIF that was not loaded, drawn while `refusal` is its sentence */
  let fileRefused = $state.raw<Refusal | null>(null);
  let loading = $state(true);
  /** user-closed sections and groups; everything starts open, and nothing
   *  closes itself (first review: a section never folds itself) */
  let closed = $state(new Set<string>());
  /** fold lines the user opened */
  let unfolded = $state(new Set<string>());
  let edits = $state(new Map<string, string>());
  let varyEdits = $state(new Map<string, boolean>());
  let holdEdits = $state(new Map<string, boolean>());
  let limitEdits = $state(new Map<string, Limits>());
  let restraintEdits = $state(new Map<string, Restraint>());
  /** typed coordinates, per atom path: a position is one verb (WP-1215) */
  let positionEdits = $state(new Map<string, Record<string, string>>());
  /** an atom's label and species typed in its row, by atom path (WP-2388) */
  let nameEdits = $state(new Map<string, AtomNames>());
  /** what the server refuses in `nameEdits`, by the dot-path it names */
  let nameRefused = $state<{ where: string; why: string } | null>(null);
  /** typed formulas by path, `null` to untie (the value popover's `=`) */
  let tieEdits = $state(new Map<string, string | null>());
  /** user variables declared (`{value, min?, max?}`) or removed (`null`);
   *  a declared one's entry carries its new limits (`_redeclare_variable`) */
  let varEdits = $state(new Map<string, VariableSpec | null>());
  /** Make equal (the popover, several values): each follower and the path it
   *  follows, sent as `tie_equal` groups */
  let equalEdits = $state(new Map<string, string>());
  /** Every pending edit, by kind. A setter replaces its map and never writes
   *  into one, so what this returns stays as it was read. */
  const pendingMaps = () => ({ edits, vary: varyEdits, hold: holdEdits, limits: limitEdits,
    restraints: restraintEdits, positions: positionEdits, names: nameEdits, ties: tieEdits,
    vars: varEdits, equal: equalEdits });
  const noEdits = untrack(pendingMaps);
  /** the edits an Apply on its way carries (`lib/pending.ts`), else null */
  let sent = $state.raw<ReturnType<typeof pendingMaps> | null>(null);
  /** the functions a formula may call, from `GET /api/params` */
  let functions = $state<string[]>([]);
  /** the formula editor's name list: the highlighted entry, whether Escape
   *  put it away, and the caret it reads the name at */
  let nameAt = $state(0);
  let namesHidden = $state(false);
  let caret = $state(0);
  /** the value a checked formula gives, shown in its cell until Apply */
  let tieValues = $state(new Map<string, number>());
  /** the Add user variable line: open, its two fields and its refusal */
  let addVar = $state<{ name: string; value: string; error: string } | null>(null);
  /** the editor's text before the `=` button turned it into a formula */
  let preFormula: string | null = null;
  /** the popover's drawn width, so it stays inside the window */
  let popWidth = $state(0);
  let popHeight = $state(0);
  let picked = $state(new Set<string>());
  let anchor = $state<{ key: string; column: string } | null>(null);
  let boxAnchor = $state<{ key: string; column: string } | null>(null);

  interface Editor {
    keys: string[];
    /** the text the editor opened on: committing it is no edit (WP-2223) */
    opened: string;
    left: number;
    top: number;
    width: number;
    height: number;
    below: boolean;
    error: string;
    /** the fix a refusal offers as a button: `Create <name>` declares the
     *  user variable the formula names, `Make <name> a user variable` ties
     *  the parameter it names to a new one (the prototype, round 10) */
    offer?: { kind: "create"; name: string } | { kind: "make"; path: string } | null;
  }
  let editor = $state<Editor | null>(null);
  let editorInput = $state<HTMLInputElement | null>(null);
  /** The editor's text, outside `editor`: the input's binding writes it after
   *  the event that closed the editor, so it must not hang off that object. */
  let editorText = $state("");
  let scroller = $state<HTMLElement | null>(null);
  let skipClick = false;

  const rows = $derived.by(() => {
    if (!varEdits.size) return served;
    const kept = served.filter((r) => !(r.path.startsWith("vars.")
      && varEdits.get(r.path.slice(5)) === null));
    const declared = [...varEdits].filter(([name, spec]) => spec
      && !served.some((r) => r.path === `vars.${name}`))
      .map(([name, spec]): ParamRow => ({
        path: `vars.${name}`, value: spec!.value, vary: false,
        lo: spec!.min ?? -Infinity, hi: spec!.max ?? Infinity,
        tie: null, locked: false, held: false, esd: null, mode_fixed: false,
        needs_held_cell: false, refinable: true, held_because: "", help_key: null }));
    return [...kept, ...declared];
  });
  /** what a formula's names mean here: atom labels, user variables and the
   *  table's paths, which let an instrument path go by its short name */
  const names = $derived<NameContext>({
    labels: (structure?.phases ?? []).map((p: any) => (p.atoms ?? []).map((a: any) => a.label)),
    variables: new Set(rows.filter((r) => r.path.startsWith("vars.")).map((r) => r.path.slice(5))),
    known: new Set(rows.map((r) => r.path)),
  });

  const glob = $derived(asGlob(query));
  const matched = $derived(new Set(matches(rows, glob).map((r) => r.path)));
  /** the free ones of the rows the filter shows. With no filter it is the
   *  server's own count, which leaves out what the run mode fixes. */
  const shownFree = $derived(query.trim()
    ? rows.filter((r) => matched.has(r.path) && r.vary && !r.mode_fixed).length : nFree);
  const AXES = ["x", "y", "z"] as const;
  const byPath = $derived(new Map(rows.map((r) => [r.path, r])));
  const bulk = $derived(selection(rows, glob));

  const tree = $derived<Section[]>(buildTree(rows, {
    phases: (structure?.phases ?? []).map((p: any, i: number) => ({
      name: p.name, space_group: p.space_group,
      crystal_system: symmetry[i]?.crystal_system,
      ties: symmetry[i]?.ties, fixed_angles: symmetry[i]?.fixed_angles,
      axis: p.preferred_orientation?.axis,
      atoms: (p.atoms ?? []).map((a: any) => ({ label: a.label, species: a.species })),
    })),
    sites,
    letters,
    titleOf: (key) => {
      const entry = resolve(corpus, paramKey(key) ?? "");
      return entry?.title ? shortTitle(entry.title) : null;
    },
    keep: query.trim() ? (path) => matched.has(path) : undefined,
  }));
  /** the User variables band drawn with only its Add line, before any
   *  variable exists: under the bands, never while a filter is typed */
  const varsBandShown = $derived(rows.length > 0 && tree.length > 0
    && !tree.some((s) => s.kind === "variables") && !query.trim());

  /** the slots each column's numbers share, from the last fit's values */
  const slots = $derived.by(() => {
    const out = new Map<string, Slots>();
    const columns = new Map<string, Array<{ value: number; esd: number | null }>>();
    const add = (column: string, row: ParamRow | null) => {
      if (!row) return;
      const list = columns.get(column);
      if (list) list.push({ value: row.value, esd: row.esd });
      else columns.set(column, [{ value: row.value, esd: row.esd }]);
    };
    for (const section of tree) {
      for (const item of section.items) {
        if (item.kind === "row") add(item.column, item.row);
        else if (item.kind === "group") {
          for (const l of [...item.lines, ...(item.fold?.lines ?? [])]) add(l.column, l.row && scaled(l.row, l.factor ?? 1));
        }
      }
    }
    for (const [column, values] of columns) out.set(column, slotsFor(values, true));
    for (const section of tree) {
      for (const item of section.items) {
        if (item.kind !== "atoms") continue;
        for (const field of ["x", "y", "z", "occ", "biso"] as const) {
          const values = item.atoms.map((a) => (field === "occ" || field === "biso"
            ? a[field] : a[field].row)).filter((r): r is ParamRow => !!r)
            .map((r) => ({ value: r.value, esd: r.esd }));
          out.set(`${item.key}:${field}`, slotsFor(values, false));
        }
        // every U^ij number of the phase shares one column, plain as the
        // atom table's numbers are, each at the element's own scale
        const us = item.atoms.flatMap((a) => a.adp?.cells ?? [])
          .filter((c) => c.dof).map((c) => scaled(c.dof!, c.factor))
          .map((r) => ({ value: drawnU(r.value, r.esd), esd: r.esd }));
        if (us.length) out.set(`${item.key}:u`, slotsFor(us, false));
      }
    }
    return out;
  });

  /** A free U^ij element is `factor` times its DOF (U₁₁ = 2·DOF on a
   *  three-fold axis, where the integer basis names U₁₂), so what it shows,
   *  what its editor opens on and what a typed number sets all convert
   *  through that factor. The pending edit stays in the DOF's own units,
   *  which is what `PATCH /api/params` sets. */
  const scaleOf = $derived.by(() => {
    const out = new Map<string, number>();
    for (const section of tree) {
      for (const item of section.items) {
        if (item.kind === "group") {
          for (const l of item.lines) if (l.factor) out.set(l.row!.path, l.factor);
        }
        if (item.kind !== "atoms") continue;
        for (const atom of item.atoms) {
          for (const c of atom.adp?.cells ?? []) if (c.dof && c.factor !== 1) out.set(c.dof.path, c.factor);
        }
      }
    }
    return out;
  });

  function scaled(row: ParamRow, factor: number): ParamRow {
    return factor === 1 ? row : { ...row, value: row.value * factor,
                                   esd: row.esd === null ? null : row.esd * Math.abs(factor) };
  }

  /** one value-box width for every scalar row, so units form one column
   *  (round 6, 2026-11-07) */
  const inkWidth = $derived.by(() => {
    let widest = 6;
    for (const [column, s] of slots) {
      if (!column.includes(":")) widest = Math.max(widest, slotWidth(s));
    }
    return widest;
  });

  const restraintsOf = $derived.by(() => {
    const out = new Map<string, { target: number; sigma: number }>();
    for (const phase of structure?.phases ?? []) {
      for (const r of phase.restraints ?? []) {
        if (typeof r.path === "string" && "target" in r && "sigma" in r && !("atoms" in r)) {
          out.set(r.path, { target: r.target, sigma: r.sigma });
        }
      }
    }
    return out;
  });

  /** The rows with their pending limits in place: a value typed with its new
   *  limit is checked against that limit, as the server applies them (the
   *  limit first, in the same model edit). */
  const limitedRows = $derived(limitEdits.size ? rows.map((r) => {
    const pair = limitEdits.get(r.path);
    return pair ? { ...r, lo: pair[0] ?? -Infinity, hi: pair[1] ?? Infinity } : r;
  }) : rows);
  const limitedByPath = $derived(new Map(limitedRows.map((r) => [r.path, r])));
  const valueState = $derived(editState(limitedRows, edits, 0, "stored"));
  const limitInvalid = $derived([...limitEdits].filter(([, [lo, hi]]) =>
    lo !== null && hi !== null && lo > hi)
    .map(([path]) => ({ path, why: "lower limit above the upper one" })));
  const positionInvalid = $derived.by(() => {
    const bad: Array<{ path: string; why: string }> = [];
    for (const [atom, fields] of positionEdits) {
      for (const [axis, text] of Object.entries(fields)) {
        if (text.trim() === "" || !Number.isFinite(Number(text))) {
          bad.push({ path: `${atom}.${axis}`, why: "not a number" });
        }
      }
    }
    return bad;
  });
  const touched = $derived([...nameEdits.values()].reduce((n, f) => n + Object.keys(f).length, 0)
    + valueState.touched + varyEdits.size + holdEdits.size
    + limitEdits.size + restraintEdits.size + positionEdits.size + tieEdits.size
    + varEdits.size + equalEdits.size);
  const nameInvalid = $derived(nameRefused ? [{ path: nameRefused.where, why: nameRefused.why }] : []);
  const invalid = $derived([...valueState.invalid, ...positionInvalid, ...limitInvalid, ...nameInvalid]);

  // the typed names are asked about as they change, whatever changed them (an
  // edit left by a click elsewhere, a restored copy, ⌘Z), so a refused one
  // turns red where it stands and Apply waits on it. They are asked about
  // again as the model is re-read, since a label another atom held may be free
  $effect(() => {
    void structure;
    const asked = nameEdits;
    if (!asked.size) {
      nameRefused = null;
      return;
    }
    let current = true;
    void askNames(asked).then((answer) => {
      if (current) nameRefused = answer;
    });
    return () => { current = false; };
  });

  $effect(() => {
    const first = invalid[0];
    onpending(touched, first ? `${first.path.split(".").pop()}: ${first.why}` : "");
  });

  $effect(() => {
    onticked(served.length ? rows.filter((r) => varyOf(r, varyEdits) && !isHeld(r)).length : null);
  });

  $effect(() => {
    onholds(holdEdits);
  });

  /** What the atom tables need, measured after each load draws them: each
   *  table's own width with its columns at their content, against its box, as
   *  drawn and again with each coordinate a fit can move at the width its
   *  fitted form takes (`.asfitted`). With that room a refinement widens no
   *  table past the panel it opened in (WP-2388).
   *  The table is laid out once more at `max-content` and put back in the
   *  same task, so nothing is painted in between. A U^ij matrix counts only
   *  where an atom has one, since it is drawn only there. The report goes as
   *  the structure lands, before the Wyckoff letters, so the panel opens in
   *  the frame the table first draws in. */
  $effect(() => {
    void tree;
    const at = structureAt;
    if (!structure) return;
    const boxes = [...(scroller?.querySelectorAll<HTMLElement>(".atomsw") ?? [])];
    if (!scroller?.clientWidth || !boxes.length) {
      onatomwidth(null, at);
      return;
    }
    const extra = { drawn: -Infinity, fitted: -Infinity };
    for (const box of boxes) {
      const table = box.querySelector<HTMLElement>("table.atomtab");
      if (!table) continue;
      const over = () => table.getBoundingClientRect().width - box.clientWidth;
      table.classList.add("atcontent");
      extra.drawn = Math.max(extra.drawn, over());
      table.classList.add("asfitted");
      extra.fitted = Math.max(extra.fitted, over());
      table.classList.remove("atcontent", "asfitted");
    }
    onatomwidth(Number.isFinite(extra.drawn) ? extra : null, at);
  });

  async function load() {
    loading = true;
    const at = head;
    try {
      // the tables' faces too, since the panel takes its width as they first
      // draw and never again (WP-2378)
      const [p, s, ins] = await Promise.all([api.params(), api.structure(),
        // its menu alone reads this, so the table never fails with it
        Promise.resolve().then(() => api.instrument()).catch(() => null), tableFonts()]);
      // the atom a phase with a cell and no atoms stores is none of the
      // specimen's, so it has no row here (WP-2004)
      const placeholders: string[] = s.placeholders ?? [];
      served = panelRows(p.parameters).filter((r) =>
        !placeholders.some((path) => r.path.startsWith(`${path}.`)));
      nFree = p.n_free;
      live = !!p.live;
      functions = p.functions ?? [];
      // a pending edit on a path the working state no longer has can never
      // apply, and would get every Apply refused (and the Background band, a
      // hold): the head moved under it, by a checkout, the text editor or a
      // structural edit (WP-2218 review)
      dropUnknown();
      structure = s.structure;
      structureAt = at;
      sites = s.sites ?? [];
      symmetry = s.symmetry ?? [];
      methods = s.methods ?? [];
      features = s.features ?? [];
      instrumentFeatures = ins?.features ?? null;
      error = "";
      const n = s.structure?.phases?.length ?? 0;
      // the Wyckoff letters are their own route (WP-1035: a miss costs
      // milliseconds an atom), so the site column fills in behind the table
      const sets = await Promise.all(
        Array.from({ length: n }, (_, i) => api.symmetry(i).catch(() => null)));
      letters = sets.flatMap((set: any) => set?.letters ?? []);
    } catch (exc) {
      served = [];
      error = exc instanceof ApiError && exc.empty ? "" : (exc as Error).message;
    } finally {
      loading = false;
    }
  }

  // reload when the working state moved: the head *is* the working state
  $effect(() => {
    void head;
    load();
  });

  /** The rows were read while a run held the model. Its last node lands before
   *  its result does, so they can be the fitted values with no esds (WP-2388). */
  let live = $state(false);
  // the head will not move again for that run, so its end reads them once more
  $effect(() => {
    if (live && !busy) void untrack(load);
  });

  function clearPending() {
    edits = new Map();
    varyEdits = new Map();
    holdEdits = new Map();
    limitEdits = new Map();
    restraintEdits = new Map();
    positionEdits = new Map();
    nameEdits = new Map();
    tieEdits = new Map();
    varEdits = new Map();
    equalEdits = new Map();
    tieValues = new Map();
  }

  /** The Apply carrying `went` landed: what it took is no longer pending, and
   *  an edit made since it was sent stays. */
  function settle(went: ReturnType<typeof pendingMaps>) {
    edits = unsent(edits, went.edits);
    varyEdits = unsent(varyEdits, went.vary);
    holdEdits = unsent(holdEdits, went.hold);
    limitEdits = unsent(limitEdits, went.limits);
    restraintEdits = unsent(restraintEdits, went.restraints);
    positionEdits = unsentFields(positionEdits, went.positions);
    nameEdits = unsentFields(nameEdits, went.names, Object.is);
    tieEdits = unsent(tieEdits, went.ties);
    varEdits = unsent(varEdits, went.vars);
    equalEdits = unsent(equalEdits, went.equal);
    tieValues = new Map([...tieValues].filter(([path]) => tieEdits.has(path)));
  }

  /** `path` once the Apply carrying `names` has renamed its atom, whose label
   *  is part of the path (WP-2140). */
  function renamedPath(path: string, names: typeof nameEdits): string {
    const at = splitAtom(path);
    const label = at && names.get(at.base)?.label;
    return label ? `${atomBase(at.phase, label)}${at.rest && `.${at.rest}`}` : path;
  }

  /** An edit made while that Apply was on its way, and a picked value, follow
   *  their atom to its new name. */
  function follow(names: typeof nameEdits) {
    if (![...names.values()].some((fields) => fields.label)) return;
    moveKeys((path) => renamedPath(path, names));
  }

  /** Read the path of every pending edit and picked value through `to`, and
   *  drop those it answers null for. */
  function moveKeys(to: (path: string) => string | null) {
    const rekey = <V>(map: Map<string, V>) => new Map([...map].flatMap(([path, v]) => {
      const now = to(path);
      return now === null ? [] : [[now, v] as const];
    }));
    edits = rekey(edits);
    varyEdits = rekey(varyEdits);
    holdEdits = rekey(holdEdits);
    limitEdits = rekey(limitEdits);
    restraintEdits = rekey(restraintEdits);
    positionEdits = rekey(positionEdits);
    nameEdits = rekey(nameEdits);
    tieEdits = rekey(tieEdits);
    tieValues = rekey(tieValues);
    equalEdits = new Map([...rekey(equalEdits)].flatMap(([path, source]) => {
      const now = to(source);
      return now === null ? [] : [[path, now] as const];
    }));
    picked = new Set([...picked].map(to).filter((path) => path !== null));
  }

  /** One `PATCH /api/params`: the route's answer when it landed, null when it
   *  was refused, which is drawn as `refusal`. */
  async function patch(body: Record<string, unknown>): Promise<any | null> {
    try {
      const payload = await api.patchParams(body);
      served = panelRows(payload.parameters);
      nFree = payload.n_free;
      functions = payload.functions ?? functions;
      refusal = "";
      return payload;
    } catch (exc) {
      // a refusal is the useful answer, in the verb's own words; a 409 says a
      // run owns the table
      refusal = exc instanceof ApiError && exc.busy
        ? "a run is in flight — the table is read-only until it ends"
        : (exc as Error).message;
      return null;
    }
  }

  /** A cleared box in Python: `False` stops the row refining, then `None`
   *  leaves it to the plan. The rows are named, since a glob would release
   *  the padlocked ones the page passed over. */
  function sayCleared(paths: string[]) {
    if (!paths.length) return;
    say("call", `ref.set_vary(${py(paths)}, False)`);
    say("call", `ref.set_vary(${py(paths)}, None)`);
  }

  async function bulkVary(vary: boolean) {
    // echoed once it lands: the console is what ran, and the script repeats it
    const landed = await patch({ vary: { [glob]: vary } });
    if (!landed) return;
    if (vary) say("call", `ref.set_vary(${JSON.stringify(glob)}, True)`);
    else sayCleared(landed.changed?.vary?.[glob] ?? []);
    for (const line of warned(landed)) say("output", line);
  }

  /** Apply the pending edits; true when there were none or they all landed,
   *  which is what "Apply and refine" waits on before it runs anything. */
  export async function apply(): Promise<boolean> {
    closeEditor(true);
    if (editor) return false;   // it stayed open on what it refuses
    if (!touched) return true;
    if (invalid.length) return false;
    const { values } = valueState;
    // everything below reads `went`: an edit made from here on is not in this
    // request, so it is neither echoed nor dropped
    const went = pendingMaps();
    const body: Record<string, unknown> = { values, vary: Object.fromEntries(varyEdits) };
    if (holdEdits.size) body.hold = Object.fromEntries(holdEdits);
    if (limitEdits.size) body.limits = Object.fromEntries(limitEdits);
    if (restraintEdits.size) body.restraints = Object.fromEntries(restraintEdits);
    // a typed position rides in the same request (WP-2248), so a site that
    // cannot reach it refuses the whole Apply rather than what came after
    // the rest had landed. An axis nobody typed goes as null, the atom's own
    // where the values before it leave it, never this table's older copy.
    const positions = Object.fromEntries([...positionEdits].map(([atom, fields]) =>
      [atom, ["x", "y", "z"].map((axis) => axis in fields ? Number(fields[axis]) : null)]));
    if (positionEdits.size) body.positions = positions;
    if (nameEdits.size) body.atoms = Object.fromEntries(nameEdits);
    if (varEdits.size) body.variables = variablesBody();
    if (tieEdits.size) body.ties = Object.fromEntries(tieEdits);
    if (equalEdits.size) body.equal = equalGroups();
    // a refused patch ran nothing, so nothing is echoed and every edit stays
    sent = went;
    const landed = await patch(body);
    // `patch` brought the rows; the names and the restraints are the
    // structure's, which stands as it was until the read below
    sent = landed ? { ...noEdits, names: went.names, restraints: went.restraints } : null;
    if (!landed) {
      dropMoot();
      return false;
    }
    // landed, so echoed, in the order the route ran them
    // (`session._apply_param_arms`): limits and restraints, the releases,
    // values, positions, the vary flags, the holds. The script repeats this
    // order, and `set_vary` refuses a path still held. A user variable is
    // declared before all of it and removed after; a tie is released before
    // the values and set after the positions.
    const declared: Record<string, unknown> = landed.changed?.variables ?? {};
    for (const [name, spec] of went.vars) {
      const done = declared[name] as true | { calls: string[] } | null | undefined;
      if (!spec || !done) continue;
      // a declared variable's new limits are a removal and a declaration,
      // with the ties that read it released and declared again
      if (done !== true) for (const call of done.calls) say("call", call);
      else say("call", `ref.add_variable(${JSON.stringify(name)}, ${py(spec.value)}${
        spec.min != null ? `, min=${py(spec.min)}` : ""}${spec.max != null ? `, max=${py(spec.max)}` : ""})`);
    }
    if (went.limits.size || went.restraints.size) {
      const onInstrument = [...went.limits.keys()].some((p) => p.startsWith("instrument."));
      const onStructure = went.restraints.size > 0
        || [...went.limits.keys()].some((p) => !p.startsWith("instrument."));
      const args = [onStructure ? "structure=..." : "", onInstrument ? "instrument=..." : ""]
        .filter(Boolean).join(", ");
      say("call", `ref.edit(${args})  # limits and restraints`, modelsScript(landed.changed.edited));
    }
    for (const [path, flag] of went.hold) {
      if (!flag) say("call", `ref.unhold(${JSON.stringify(path)})`);
    }
    const tied: Record<string, any> = landed.changed?.ties ?? {};
    // a formula typed over a user tie released the old one first
    const released = Object.keys(tied).filter((path) => tied[path] === null || tied[path].untied);
    if (released.length) say("call", `ref.untie(${py(released)})`);
    // a value typed with its limit went inside that edit
    const plain = Object.fromEntries(Object.entries(values).filter(([path]) => !went.limits.has(path)));
    if (Object.keys(plain).length) say("call", `ref.set_values(${py(plain)})`);
    // the server projected each position onto its site's DOFs and set them
    // as one node; its answer names the values, which is the call to repeat
    const moved: Record<string, Record<string, number>> = landed.changed?.positions ?? {};
    if (Object.keys(moved).length) {
      const set = Object.assign({}, ...Object.values(moved));
      // where each atom landed, read off the rows the answer carried
      const where = Object.keys(moved).map((atom) => `${atom} to ${py(["x", "y", "z"]
        .map((axis) => byPath.get(renamedPath(`${atom}.${axis}`, went.names))?.value ?? null))}`);
      say("call", `ref.set_values(${py(set)})  # ${where.join("; ")}`);
    }
    for (const reading of Object.values(tied)) if (reading) say("call", reading.call);
    for (const group of landed.changed?.equal ?? []) {
      if (group.untied.length) say("call", `ref.untie(${py(group.untied)})`);
      say("call", `ref.tie_equal(${py(group.followers)}, source=${JSON.stringify(group.source)})`);
    }
    for (const [path, flag] of went.vary) {
      if (flag) say("call", `ref.set_vary(${JSON.stringify(path)}, True)`);
      else sayCleared([path]);
    }
    for (const [path, flag] of went.hold) {
      if (flag) say("call", `ref.hold(${JSON.stringify(path)})`);
    }
    for (const name of Object.keys(declared).filter((n) => declared[n] === null)) {
      say("call", `ref.remove_variable(${JSON.stringify(name)})`);
    }
    const renamed = [...went.names].flatMap(([atom, fields]) => {
      const { phase, label } = splitAtom(atom)!;
      const j = atomIndex(structure?.phases?.[phase]?.atoms, label);
      return Object.entries(fields).map(([field, text]) =>
        `structure.phases[${phase}].atoms[${j}].${field} = ${JSON.stringify(text)}`);
    });
    // what the verbs warned, under the calls (WP-2303)
    const warnings = warned(landed);
    settle(went);
    follow(went.names);
    // a limit, a restraint and a position change the structure as well as the
    // rows, so the whole panel re-reads
    await load();
    sent = null;
    if (renamed.length) {
      // the last node of the Apply, and a whole-model edit as the menus' are:
      // the script repeats it with the structure as it now stands
      const echo = `${renamed.join("; ")}  # ref.edit(structure=…)`;
      say("call", echo, structureScript(structure));
      onmoved();
    }
    for (const line of warnings) say("output", line);
    return true;
  }

  /** An Apply was refused, so an untie or a removal made while it was on its
   *  way (`willTie`, `removeVariable`) may name a tie or a variable that never
   *  came to be, and would get the next Apply refused. */
  function dropMoot() {
    tieEdits = new Map([...tieEdits].filter(([path, text]) => text !== null || byPath.get(path)?.tie?.user));
    varEdits = new Map([...varEdits].filter(([name, spec]) => spec !== null
      || served.some((r) => r.path === `vars.${name}`)));
  }

  export function revert() {
    closeEditor(false);
    clearPending();
    picked = new Set();
    error = "";
    refusal = "";
  }

  /** Drop every pending edit whose key `gone` names: an edit on another
   *  surface removed or redefined those paths (the Background graph's Type
   *  and Terms, WP-2218 review; any instrument edit's `ended`, WP-2229), so
   *  Apply would be refused on them, or land on the new model's path of the
   *  same name. Every kind goes: values, flags, holds, limits, restraints,
   *  ties, and positions and names, which are keyed by atom and asked about
   *  by the atom's coordinate paths. Returns the keys dropped. */
  export function dropPending(gone: (key: string) => boolean): string[] {
    const dropped: string[] = [];
    const keep = <V,>(m: Map<string, V>, ended = (key: string, _v: V) => gone(key)
                     ): Map<string, V> => {
      const hit = [...m].filter(([k, v]) => ended(k, v)).map(([k]) => k);
      if (!hit.length) return m;
      dropped.push(...hit);
      return new Map([...m].filter(([k]) => !hit.includes(k)));
    };
    edits = keep(edits);
    varyEdits = keep(varyEdits);
    holdEdits = keep(holdEdits);
    limitEdits = keep(limitEdits);
    restraintEdits = keep(restraintEdits);
    positionEdits = keep(positionEdits,
                         (atom, fields) => Object.keys(fields).some((axis) => gone(`${atom}.${axis}`)));
    nameEdits = keep(nameEdits, (atom) => gone(`${atom}.x`));
    tieEdits = keep(tieEdits);
    equalEdits = keep(equalEdits, (follower, source) => gone(follower) || gone(source));
    if (dropped.length) say("comment", `# pending edits dropped: ${[...new Set(dropped)].sort().join(", ")}`);
    return dropped;
  }

  /** An Apply on its way carries an edit of this path, such as a value typed
   *  for a variable it removes. */
  function inFlight(key: string): boolean {
    return !!sent && [sent.edits, sent.vary, sent.hold, sent.limits, sent.restraints, sent.ties,
                      sent.equal].some((m: ReadonlyMap<string, unknown>) => m.has(key));
  }

  /** Drop the pending edits on paths the loaded rows no longer have: the
   *  reload's question, asked also of a restored draft. Before the first
   *  load the rows are empty and say nothing about any path. */
  function dropUnknown() {
    if (!rows.length) return;
    const known = rows.map((r) => r.path);
    dropPending((key) => !inFlight(key) && !known.some((path) => fnmatch(path, key)));
    // a declaration the head already has, or a removal of one it no longer
    // has, would get every Apply refused the same way
    const stored = new Set(served.map((r) => r.path));
    // (an entry carrying limits for a stored one is its limits changing)
    // (nor one an Apply on its way carries: it has landed, and `settle` drops it)
    const stale = [...varEdits].filter(([name, spec]) => !sent?.vars.has(name) &&
      stored.has(`vars.${name}`) === (spec !== null) && !(spec && "min" in spec))
      .map(([name]) => name);
    if (stale.length) {
      varEdits = new Map([...varEdits].filter(([name]) => !stale.includes(name)));
      say("comment", `# pending variable edits dropped: ${stale.sort().join(", ")}`);
    }
  }

  /** The pending edits as plain data, for the recovery copy (WP-2209), or
   *  `null` when nothing is pending.  Reading the six maps here is what lets
   *  the shell's writer follow every change, a retyped value included. */
  export function draft(): ParamsDraft | null {
    const all = [edits, varyEdits, holdEdits, limitEdits, restraintEdits, positionEdits,
                 nameEdits, tieEdits, varEdits, equalEdits];
    if (all.every((m) => m.size === 0)) return null;
    return {
      edits: Object.fromEntries(edits),
      vary: Object.fromEntries(varyEdits),
      hold: Object.fromEntries(holdEdits),
      limits: Object.fromEntries(limitEdits),
      restraints: Object.fromEntries(restraintEdits),
      positions: Object.fromEntries(positionEdits),
      atoms: Object.fromEntries(nameEdits),
      ties: Object.fromEntries(tieEdits),
      variables: Object.fromEntries(varEdits),
      equal: Object.fromEntries(equalEdits),
    };
  }

  /** Put recovered edits back as pending edits, in place of any on screen,
   *  less those on a path the rows no longer have. */
  export function restoreDraft(d: ParamsDraft) {
    closeEditor(false);
    edits = new Map(Object.entries(d.edits ?? {}));
    varyEdits = new Map(Object.entries(d.vary ?? {}));
    holdEdits = new Map(Object.entries(d.hold ?? {}));
    limitEdits = new Map(Object.entries(d.limits ?? {})) as Map<string, Limits>;
    restraintEdits = new Map(Object.entries(d.restraints ?? {})) as Map<string, Restraint>;
    positionEdits = new Map(Object.entries(d.positions ?? {}));
    nameEdits = new Map(Object.entries(d.atoms ?? {}));
    varEdits = new Map(Object.entries(d.variables ?? {}));
    tieEdits = new Map(Object.entries(d.ties ?? {}));
    equalEdits = new Map(Object.entries(d.equal ?? {}));
    tieValues = new Map();
    // a draft kept across a head move can name a path the head no longer
    // has, such as a hold on a cut background term; left pending, it gets
    // the band and every Apply refused (review of #1683, finding 1)
    dropUnknown();
  }

  /** A hold or release on one path from another panel: the Background graph's
   *  "Hold at last fit" chips (WP-2218). One pending set, so the action bar
   *  counts it once, Apply sends it once, and the recovery copy carries it. */
  export function setHold(path: string, held: boolean, serverHeld: boolean) {
    holdEdits = put(holdEdits, path, held, held === serverHeld, sent?.hold);
  }

  /** The phases' names, and the two dialogs the palette opens (WP-2214 row
   *  242: the first GUI's "model" command became Edit the instrument… and
   *  Change space group…). Each waits as its menu row does. */
  export function phaseNames(): string[] {
    return (structure?.phases ?? []).map((p: any, i: number) => phaseTitle(p.name, i));
  }

  export function structureWait(): string {
    return structuralWait || "";
  }

  export function openInstrument() {
    if (!structuralWait) instrumentOpen = true;
  }

  export function changeSpaceGroup(phase: number) {
    if (!structuralWait && structure?.phases?.[phase]) sgFor = phase;
  }

  export function focusFilter() {
    document.querySelector<HTMLInputElement>("#param-filter")?.focus();
  }

  export const freeSelection = () => bulkVary(true);
  export const fixSelection = () => bulkVary(false);
  /** A filter is typed and it matches a row the verb would change, so `f` or
   *  `x` has rows to act on (WP-2214 row 85). The filter menu's Free and Fix
   *  rows are disabled on the same counts, since `set_vary` commits a node
   *  even when it changes nothing. */
  export const bulkable = (vary: boolean) =>
    query.trim() !== "" && (vary ? bulk.toFree : bulk.toFix) > 0;

  // ---------------------------------------------------------------- menus

  /** The menu open: the filter row's, a phase band's, the Instrument band's,
   *  an atom row's, or an atom's U^ij matrix's. */
  type Open =
    | { kind: "filter"; at: MenuAt; anchor: HTMLElement }
    | { kind: "instrument"; at: MenuAt; anchor: HTMLElement }
    | { kind: "component"; component: Component; at: MenuAt; anchor: HTMLElement | null }
    | { kind: "phase"; phase: number; at: MenuAt; anchor: HTMLElement }
    | { kind: "method"; phase: number; at: MenuAt; anchor: HTMLElement }
    | { kind: "atom"; phase: number; atom: number; at: MenuAt; anchor: HTMLElement | null }
    | { kind: "adp"; phase: number; atom: number; path: string; at: MenuAt;
        anchor: HTMLElement | null };
  let menu = $state<Open | null>(null);
  /** The small form a menu row opened, and the space-group dialog. */
  let ask = $state<{ at: { x: number; y: number }; label: string; fields: AskField[];
                     submit: string; send: (v: Record<string, string>) => Promise<string> } | null>(null);
  let sgFor = $state<number | null>(null);
  let instrumentOpen = $state(false);
  let cifInput: HTMLInputElement | undefined = $state();

  /** Why a structural edit waits, or "" when it can go. */
  const structuralWait = $derived(busy ? busyWhy
    : touched ? "Apply or revert the pending edits first" : "");

  function below(el: HTMLElement, alignRight = false): MenuAt {
    const r = el.getBoundingClientRect();
    return alignRight ? { x: r.right, y: r.bottom + 4, align: "right" } : { x: r.left, y: r.bottom + 4 };
  }

  /** A click on the button that opened a menu closes it; the menu itself
   *  ignores that click, so this is the one toggle. */
  function toggleMenu(next: Open) {
    menu = menu && menu.anchor === next.anchor ? null : next;
  }

  /** The space group on a band, clicked: its dialog, or why it waits. */
  function openSpaceGroup(phase: number) {
    refusal = structuralWait;
    changeSpaceGroup(phase);
  }

  function phaseOf(section: Section): number {
    return Number(section.key.split(".")[1]);
  }

  function atomMenu(event: MouseEvent, phase: number, atom: number) {
    event.preventDefault();
    const row = event.currentTarget as HTMLElement;
    // a keyboard's menu key fires at the focused cell with no pointer position
    const at = event.clientX || event.clientY ? { x: event.clientX, y: event.clientY }
      : below(row);
    menu = { kind: "atom", phase, atom, at, anchor: null };
  }

  /** A broad or extra peak's own menu, opened by a right-click on its row. */
  function componentMenu(event: MouseEvent, component: Component) {
    event.preventDefault();
    const at = event.clientX || event.clientY ? { x: event.clientX, y: event.clientY }
      : below(event.currentTarget as HTMLElement);
    menu = { kind: "component", component, at, anchor: null };
  }

  /** The matrix's own menu, opened by a right-click on its rows, as the
   *  atom row's is. */
  function adpMenu(event: MouseEvent, phase: number, atom: number, path: string) {
    event.preventDefault();
    const at = event.clientX || event.clientY ? { x: event.clientX, y: event.clientY }
      : below(event.currentTarget as HTMLElement);
    menu = { kind: "adp", phase, atom, path, at, anchor: null };
  }

  /** Every U^ij DOF of an atom, filtered or not: exactly what the site
   *  symmetry lets move (`phases.0.atoms.O1.adp.*`), which the matrix's one
   *  box frees or fixes together. */
  function adpRows(atom: AtomRow): ParamRow[] {
    const prefix = `${atom.path}.adp.`;
    return rows.filter((r) => r.path.startsWith(prefix) && (r.refinable || r.vary));
  }

  /** The free elements of an atom's matrix, each with the DOF it names. */
  function adpCells(path: string): { label: string; dof: ParamRow }[] {
    for (const section of tree) {
      for (const item of section.items) {
        if (item.kind !== "atoms") continue;
        const atom = item.atoms.find((a) => a.path === path);
        if (atom) {
          return (atom.adp?.cells ?? []).filter((c) => c.dof)
            .map((c) => ({ label: c.label, dof: c.dof! }));
        }
      }
    }
    return [];
  }

  const bulkLabel = (verb: string, n: number) =>
    query.trim() ? `${verb} ${n} matching` : `${verb} all ${n}`;

  function siteOf(phase: number, atom: number): any {
    const label = structure?.phases?.[phase]?.atoms?.[atom]?.label;
    return sites.find((s: any) => s.path === atomBase(phase, label)) ?? null;
  }

  const menuItems = $derived.by<MenuEntry[]>(() => {
    const m = menu;
    if (!m) return [];
    const wait = structuralWait;
    const gate = { disabled: !!wait, title: wait || undefined };
    if (m.kind === "filter") {
      const why = `One set_vary on ${glob}, one history node`;
      return [
        { id: "free", label: bulkLabel("Free", bulk.toFree), disabled: busy || !bulk.toFree, title: why },
        { id: "fix", label: bulkLabel("Stop refining", bulk.toFix), disabled: busy || !bulk.toFix, title: why },
      ];
    }
    if (m.kind === "instrument") {
      return [{ id: "instrument", label: "Source and geometry…", ...gate }, "-",
              ...instrumentRows(instrumentFeatures, wait)];
    }
    if (m.kind === "component") return [{ id: "delete", label: "Delete", ...gate }];
    if (m.kind === "phase") {
      return [
        { id: "rename", label: "Rename…", ...gate },
        { id: "add", label: "Add atom…", ...gate },
        "-",
        ...featureRows(features[m.phase], wait),
        "-",
        { id: "cif", label: "Replace from CIF…", disabled: !!wait,
          title: wait || "Replace the whole structure, every phase, with a CIF's" },
      ];
    }
    if (m.kind === "method") return methodRows(methods[m.phase], wait);
    if (m.kind === "adp") {
      // one row per free element, ticked while it refines; a menu of
      // checkboxes stays open while you tick (`gui/STYLE.md` § Components)
      // an element the table will not free (held, locked, fixed by the mode)
      // is shown greyed with the server's reason, never as a live row that
      // does nothing when ticked
      return adpCells(m.path).map(({ label, dof }) => {
        const stuck = !boxed([dof]).length;
        return {
          id: dof.path, label: `Refine ${label}`, checked: varyOf(dof, varyEdits),
          disabled: busy || stuck, title: stuck ? dof.held_because || "held" : undefined,
        };
      });
    }
    const aniso = siteOf(m.phase, m.atom)?.aniso ?? false;
    return [
      { id: "aniso", label: "Anisotropic ADPs", checked: aniso, ...gate },
      "-",
      { id: "delete", label: "Delete", ...gate },
    ];
  });

  function chooseMenu(id: string) {
    const m = menu;
    if (!m) return;
    if (m.kind === "adp") {
      const cell = adpCells(m.path).find((c) => c.dof.path === id);
      if (cell) setVary([cell.dof], !varyOf(cell.dof, varyEdits));
      return;
    }
    // the Anisotropic ADPs row is a checkbox, which keeps a menu open; this
    // one acts on the model and the panel reloads, so every row closes it
    menu = null;
    if (m.kind === "filter") {
      if (id === "free") void bulkVary(true);
      else if (id === "fix") void bulkVary(false);
      return;
    }
    if (m.kind === "component") {
      // a peak is named by its place, which an agent's edit can give to another
      // while this menu is open
      if (!componentsOf(rows).some((c) => c.index === m.component.index && c.title === m.component.title)) {
        refusal = "The peaks changed while this menu was open. Open it again.";
        return;
      }
      void switchInstrument(m.component.kind, false, { index: m.component.index })
        .then((why) => { refusal = why; });
      return;
    }
    const r = m.anchor?.getBoundingClientRect();
    const at = r ? { x: Math.max(4, r.right - 260), y: r.bottom + 4 } : { x: m.at.x, y: m.at.y };
    if (m.kind === "instrument") {
      if (id === "instrument") instrumentOpen = true;
      else chooseInstrument(id, at);
      return;
    }
    if (m.kind === "phase") {
      const phase = m.phase, current = structure?.phases?.[phase];
      if (id.startsWith("feature:")) {
        chooseFeature(phase, id.slice("feature:".length), at);
        return;
      }
      if (id === "rename") {
        ask = { at, label: "Rename the phase", submit: "Rename",
                fields: [{ id: "name", label: "Name", value: current?.name ?? "" }],
                send: (v) => editStructure((s) => { s.phases[phase].name = v.name.trim(); },
                  `renamed phase ${phase}`,
                  `structure.phases[${phase}].name = ${JSON.stringify(v.name.trim())}  # ref.edit(structure=…)`,
                  phaseNameWrong(v.name.trim(), phase)) };
      } else if (id === "add") {
        ask = { at, label: "Add an atom", submit: "Add",
                fields: [{ id: "label", label: "Label", value: "", mono: true },
                         { id: "species", label: "Species", value: "", mono: true },
                         { id: "x", label: "x", value: "0", mono: true },
                         { id: "y", label: "y", value: "0", mono: true },
                         { id: "z", label: "z", value: "0", mono: true }],
                send: (v) => addAtom(phase, v) };
      } else if (id === "cif") {
        cifInput?.click();
      }
      return;
    }
    if (m.kind === "method") {
      void switchMethod(m.phase, id.slice("method:".length) as Method);
      return;
    }
    const { phase, atom } = m;
    const a = structure?.phases?.[phase]?.atoms?.[atom];
    if (!a) return;
    if (id === "aniso") {
      void toggleAniso(atomBase(phase, a.label), !(siteOf(phase, atom)?.aniso ?? false));
    } else if (id === "delete") {
      void deleteAtom(phase, atom, a.label);
    }
  }

  /** Why phase `at` cannot take `name`, in New project's words, or "". */
  function phaseNameWrong(name: string, at: number): string {
    if (!name) return "A phase needs a name.";
    return (structure?.phases ?? []).some((p: any, i: number) => i !== at && p.name === name)
      ? `Another phase is named ${name}.` : "";
  }

  /** A whole-model edit through `PATCH /api/structure`, built on a fresh read:
   *  the model on screen may predate the last apply (today's `Model.svelte`). */
  async function editStructure(change: (s: any, read: any) => void, label: string, echo: string,
                               refused = ""): Promise<string> {
    if (refused) return refused;
    try {
      const read = await api.structure();
      const next = clone(read.structure);
      change(next, read);
      const answer: any = await api.patchStructure(next, label);
      say("call", echo, structureScript(next));
      for (const line of answer.calls ?? []) say("call", line);
      refusal = "";
      await landed();
      return "";
    } catch (exc) {
      return exc instanceof ApiError && exc.busy ? "A run is in flight." : (exc as Error).message;
    }
  }

  async function addAtom(phase: number, v: Record<string, string>): Promise<string> {
    const label = v.label.trim(), species = v.species.trim();
    if (!label || !species) return "A new atom needs a label and a species.";
    const xyz = [v.x, v.y, v.z].map(Number);
    if (xyz.some((n) => !Number.isFinite(n))) return "A position is three numbers.";
    const atom = newAtom(label, species, xyz);
    return editStructure((s, read) => {
      const atoms = s.phases[phase].atoms;
      // the first atom of a phase with none takes the placeholder's place
      if (atoms[0] && read.placeholders?.includes(atomBase(phase, atoms[0].label))) atoms.length = 0;
      atoms.push(atom);
    }, `added ${label}`,
      `structure.phases[${phase}].atoms.append(Atom(${JSON.stringify(label)}, ${JSON.stringify(species)}, ${xyz.join(", ")}))`);
  }

  /** The atom row a click selected, by its path; Delete on it deletes the
   *  atom (WP-2214 row 131, interaction rule 1). The row holds the keyboard
   *  focus while it is selected, so a click elsewhere clears it. */
  let selectedAtom = $state<string | null>(null);

  function selectAtom(event: MouseEvent, path: string) {
    // a value, a box or the padlock is a control of its own
    if ((event.target as HTMLElement).closest("button, input, label")) return;
    selectedAtom = path;
    (event.currentTarget as HTMLElement).focus({ preventScroll: true });
  }

  /** What is selected here, for the agent (WP-2401): the values ⌘ and Shift
   *  added, or the atom row. An undo or a checkout can take a selected row
   *  away, and a path the model no longer has is not said. */
  export function selectedItems(): Picked[] {
    const at = selectedAtom && byPath.has(`${selectedAtom}.x`) ? splitAtom(selectedAtom) : null;
    return [...(at ? [{ path: at.base, words: `atom ${at.label}` }] : []),
            ...[...picked].filter((path) => byPath.has(path)).map((path) => ({ path, words: describe(path) }))];
  }

  /** Going to another window is no click elsewhere: the page's focus stays on
   *  the row, and so does its selection, or it would be gone by the time the
   *  person asks their agent about it (WP-2401). */
  function atomLeft(event: FocusEvent, path: string) {
    if (document.activeElement === event.currentTarget) return;
    if (selectedAtom === path) selectedAtom = null;
  }

  /** Delete (Backspace on a Mac keyboard) deletes the selected atom at once,
   *  as the atom menu's Delete does (interaction rules 11 and 12); Esc
   *  clears the selection (rule 2). */
  function atomKey(event: KeyboardEvent, phase: number, atom: number, label: string) {
    // a key pressed in one of the row's own controls (a box, the padlock, a
    // value) bubbles here too, and is that control's, never the row's
    if (event.target !== event.currentTarget) return;
    if (event.key === "Escape") {
      selectedAtom = null;
      (event.currentTarget as HTMLElement).blur();
      return;
    }
    if (event.key !== "Delete" && event.key !== "Backspace") return;
    event.preventDefault();
    if (structuralWait) {
      refusal = `${label} is not deleted: ${structuralWait.charAt(0).toLowerCase()}${structuralWait.slice(1)}.`;
      return;
    }
    selectedAtom = null;
    void deleteAtom(phase, atom, label);
  }

  /** Delete acts at once (interaction rule 12); History's Restore brings it back.
   *  The atom is found by its label: the fresh read may list the atoms otherwise
   *  than the table on screen. */
  async function deleteAtom(phase: number, atom: number, label: string) {
    refusal = await editStructure((s) => {
      const atoms = s.phases[phase].atoms, at = atomIndex(atoms, label);
      if (at < 0) throw new Error(`${label} is no longer in the model.`);
      atoms.splice(at, 1);
    },
      `removed ${label}`, `del structure.phases[${phase}].atoms[${atom}]  # ${label}`);
  }

  async function toggleAniso(base: string, on: boolean) {
    try {
      const answer: any = await api.aniso(base, on);
      say("comment", `# ${base}: aniso ${on ? "on, AnisoU.isotropic(Uiso, cell)" : "off, Biso from U_eq"}`,
          structureScript(answer.structure));
      refusal = "";
      await landed();
    } catch (exc) {
      refusal = (exc as Error).message;
    }
  }

  /** Fit one phase by Rietveld or by Pawley, in one step that ⌘Z takes back.
   *  A choice the phase cannot take is refused in the words its row gives. */
  async function switchMethod(phase: number, method: Method) {
    const now = methods[phase], choice = now?.choices[method];
    if (!choice || (now.method === method && !choice.restores_from)) return;
    if (!choice.available) {
      refusal = choice.reason ?? "";
      return;
    }
    try {
      const answer = await api.setMethod(phase, method);
      const value = method === "pawley" ? "pawley" : "structure";
      say("call", answer.restored_from
        ? `ref.edit(structure=ref.history[${JSON.stringify(answer.restored_from)}].state.structure)`
        : `structure.phases[${phase}].intensities = ${JSON.stringify(value)}  # ref.edit(structure=…)`,
        structureScript(answer.structure));
      for (const line of answer.calls ?? []) say("call", line);
      for (const line of methodNotes(answer)) say("output", line);
      refusal = "";
      await landed();
    } catch (exc) {
      refusal = (exc as Error).message;
    }
  }

  /** A row of the phase menu's corrections, chosen from the menu, the command
   *  list or the filter's hint. A ticked one, or None, comes off (WP-2378). One
   *  that needs a number asks for it. */
  function chooseFeature(phase: number, id: string, at: { x: number; y: number }) {
    const now = features[phase];
    if (!now || structuralWait) return;
    const feature = (id === "none" || id === "orientation" ? orientationOf(now) : id) as Feature | null;
    if (feature && now[feature].on) {
      void switchFeature(phase, feature, false).then((why) => { refusal = why; });
      return;
    }
    if (id === "none") return;
    const reason = now[feature ?? "march_dollase"].reason;
    if (!feature || reason) {
      refusal = reason ?? "";
      return;
    }
    // an empty box is not a zero
    const whole = (text: string) => (text.trim() === "" ? NaN : Number(text));
    if (feature === "march_dollase") {
      ask = { at, label: "March–Dollase axis", submit: "Add",
              fields: ["h", "k", "l"].map((k) => ({ id: k, label: k, value: k === "l" ? "1" : "0", mono: true })),
              send: (v) => switchFeature(phase, feature, true, { axis: [whole(v.h), whole(v.k), whole(v.l)] }) };
    } else if (feature === "spherical_harmonics_texture") {
      ask = { at, label: "Spherical harmonics order", submit: "Add",
              fields: [{ id: "order", label: "Order", value: "4", mono: true }],
              send: (v) => switchFeature(phase, feature, true, { order: whole(v.order) }) };
    } else {
      void switchFeature(phase, feature, true).then((why) => { refusal = why; });
    }
  }

  /** One switch, one step that ⌘Z takes back. Resolves to "" or the refusal. */
  async function switchFeature(phase: number, feature: Feature, on: boolean,
                               given: { axis?: number[]; order?: number } = {}): Promise<string> {
    try {
      const answer: any = await api.feature(phase, feature, on, given);
      if (answer.changed) say("call", `${answer.api_call}  # ref.edit(structure=…)`, structureScript(answer.structure));
      refusal = "";
      await landed();
      return "";
    } catch (exc) {
      return (exc as Error).message;
    }
  }

  /** A row of the Instrument menu but its first, chosen from the menu, the
   *  command list or the filter's hint. A ticked roughness, or None, comes off,
   *  and a peak asks where it goes. */
  function chooseInstrument(id: string, at: { x: number; y: number }) {
    const now = instrumentFeatures?.roughness;
    if (!now || structuralWait) return;
    const [what, kind] = id.split(":");
    if (what === "roughness") {
      if (now.reason) refusal = now.reason;
      else if (kind === "none" || kind === now.on) {
        if (now.on) void switchInstrument(now.on, false).then((why) => { refusal = why; });
      } else void switchInstrument(kind as Roughness, true).then((why) => { refusal = why; });
      return;
    }
    // an empty box is not a zero
    const number = (text: string) => (text.trim() === "" ? NaN : Number(text));
    const hump = kind === "hump";
    ask = { at, label: hump ? "Broad background peak" : "Extra peak", submit: "Add",
            fields: [{ id: "two_theta", label: "2θ", value: "", mono: true },
                     ...(hump ? [{ id: "height", label: "Height", value: "", mono: true }] : [])],
            send: (v) => switchInstrument(kind, true, { two_theta: number(v.two_theta),
              ...(hump ? { height: number(v.height) } : {}) }) };
  }

  /** One change to the instrument, one step that ⌘Z takes back. Resolves to ""
   *  or the refusal. */
  async function switchInstrument(feature: string, on: boolean,
      given: { two_theta?: number; height?: number; index?: number } = {}): Promise<string> {
    try {
      const answer: any = await api.instrumentFeature(feature, on, given);
      if (answer.changed) say("call", `${answer.api_call}  # ref.edit(instrument=…)`,
          (answer.mark ? `${answer.mark}; ` : "") + instrumentScript(answer.instrument));
      refusal = "";
      // the peaks after a deleted one move up a place, and what was picked or
      // edited on them while the request was on its way goes with them
      const gone = given.index;
      if (!on && gone !== undefined) moveKeys((path) => withoutComponent(path, gone));
      await landed();
      return "";
    } catch (exc) {
      return (exc as Error).message;
    }
  }

  function followInstrumentHint(event: MouseEvent, hint: InstrumentHint) {
    if (hint.glob !== undefined) query = hint.glob;
    else chooseInstrument(hint.id, below(event.currentTarget as HTMLElement));
  }

  /** The Instrument menu's rows as palette rows, but the dialog's, which is
   *  the window's own command. */
  export const instrumentMenuRows = (): MenuEntry[] => instrumentCommands(instrumentFeatures, structuralWait);
  export async function runInstrumentRow(id: string) {
    chooseInstrument(id, await besideMore("instrument"));
  }

  /** The filter's hint: the correction's rows once it is on, else its menu row. */
  function followHint(event: MouseEvent, hint: Hint) {
    if (hint.on) query = hint.glob;
    else chooseFeature(hint.phase, hint.feature, below(event.currentTarget as HTMLElement));
  }
  const hintText = (h: Hint) => `${h.on ? "Show" : "Add"} ${FEATURE_LABELS[h.feature].replace(/^[AE]/, (c) => c.toLowerCase())}`
    + (!h.on && (h.feature === "march_dollase" || h.feature === "spherical_harmonics_texture") ? "…" : "")
    + (features.length > 1 ? ` (${phaseTitle(structure?.phases?.[h.phase]?.name, h.phase)})` : "");

  /** The phase menu's switches as palette rows: for each phase, the method it
   *  is not on, then its corrections. */
  export function menuRows(): MenuEntry[] {
    const of = (i: number) => (features.length === 1 ? ""
      : ` of ${phasesNamed([phaseTitle(structure?.phases?.[i]?.name, i)])}`);
    const corrections = features.flatMap((f, i) => featureRows(f, structuralWait)
      .map((r) => ({ ...r, id: `${i}:${r.id}`, label: `${r.label}${of(i)}`, disabled: r.disabled || r.dimmed,
        ...(r.sub ? { sub: r.sub.filter((s) => s !== "-" && !(s.id === "feature:none" && s.checked))
          .map((s) => (s === "-" ? s : { ...s, id: `${i}:${s.id}`, disabled: s.disabled || s.dimmed })) } : {}) })));
    return [...methodCommands(), ...corrections];
  }
  function methodCommands(): MenuEntry[] {
    return methods.flatMap((m, i) => methodRows(m, structuralWait)
      .filter((r) => !r.checked).map((r) => ({
        id: `${i}:${r.id}`, disabled: r.disabled || r.dimmed, title: r.title,
        label: methods.length === 1 ? `Fit by ${r.label}`
          : `Fit ${phasesNamed([phaseTitle(structure?.phases?.[i]?.name, i)])} by ${r.label}` })));
  }
  export function runMenuRow(id: string) {
    const [phase, kind, what] = id.split(":");
    if (kind === "feature") void featureFromPalette(Number(phase), what);
    else void switchMethod(Number(phase), what as Method);
  }

  async function featureFromPalette(phase: number, what: string) {
    chooseFeature(phase, what, await besideMore(`phases.${phase}`));
  }

  /** The command list has no button to hang a form from, so it hangs from the
   *  section's ⋯, scrolled into view. */
  async function besideMore(section: string): Promise<{ x: number; y: number }> {
    await tick();
    jumpTo(section);
    const more = scroller?.querySelector<HTMLElement>(`[data-section="${section}"] [data-more]`);
    const r = (more ?? scroller)?.getBoundingClientRect();
    return r ? { x: r.right - 260, y: more ? r.bottom + 4 : r.top } : { x: 0, y: 0 };
  }

  /** Replace from CIF…: the whole structure, in one node (today's verb). */
  async function replaceFromCif(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;
    try {
      const preview = await api.uploadFile("cif", file);
      const answer: any = await api.patchStructure({ upload: preview.upload }, `structure from ${file.name}`);
      // the browser gives the file's name and no folder, so the script carries
      // the structure it held
      const named = JSON.stringify(answer.structure.phases[0]?.name ?? "");
      say("call", `ref.edit(structure=structure_from_cif(${JSON.stringify(file.name)}, phase_name=${named}))`,
          structureScript(answer.structure));
      for (const line of answer.calls ?? []) say("call", line);
      refusal = "";
      await landed();
    } catch (exc) {
      fileRefused = refusalOf(exc);
      refusal = fileRefused.message;
    } finally {
      input.value = "";
    }
  }

  async function landed() {
    onmoved();
    await load();
  }

  // ---------------------------------------------------------------- display

  const COORD = /^(phases\.\d+\.atoms\.\w+)\.(x|y|z)$/;

  /** a U^ij element, as its component or its DOF */
  const U_PATH = /^phases\.\d+\.atoms\.\w+\.(u\d\d|adp\.\d+)$/;

  function pendingText(key: string): string | undefined {
    const m = COORD.exec(key);
    if (m) return positionEdits.get(m[1])?.[m[2]];
    return edits.get(key);
  }

  function partsFor(row: ParamRow, sci: boolean): { parts: NumParts; edited: boolean; bad: string } {
    const source = equalEdits.get(row.path);
    if (source !== undefined) {
      // a value made equal shows its source's, pending or stored
      const text = pendingText(source);
      const v = text !== undefined && Number.isFinite(Number(text)) ? Number(text)
        : byPath.get(source)?.value ?? row.value;
      return { parts: numParts(v, null, sci), edited: true, bad: "" };
    }
    const formula = tieEdits.get(row.path);
    if (formula) {
      const v = tieValues.get(row.path);
      return v === undefined
        ? { parts: { int: formula, frac: "", tail: "", exp: null }, edited: true, bad: "" }
        : { parts: numParts(v, null, sci), edited: true, bad: "" };
    }

    const text = pendingText(row.path);
    const factor = scaleOf.get(row.path) ?? 1;
    if (text !== undefined) {
      const bad = COORD.test(row.path)
        ? (Number.isFinite(Number(text)) && text.trim() !== "" ? "" : "not a number")
        : validateEdit(limitedByPath.get(row.path) ?? row, text);
      if (!bad) return { parts: numParts(Number(text) * factor, null, sci), edited: true, bad };
      return { parts: { int: text, frac: "", tail: "", exp: null }, edited: true, bad };
    }
    const shown = scaled(row, factor);
    const drawn = U_PATH.test(row.path) ? drawnU(shown.value, shown.esd) : shown.value;
    return { parts: numParts(drawn, shown.esd, sci), edited: false, bad: "" };
  }

  function unitOf(row: ParamRow): string {
    return unitText(resolve(corpus, paramKey(row.help_key) ?? "")?.unit ?? "");
  }

  /** A value the user may type: not tied, not structurally fixed. A coordinate
   *  is typed when its site has a DOF to move it; the server projects it. */
  function editable(row: ParamRow): boolean {
    if (COORD.test(row.path)) return !!row.tie;
    // a tie the user declared opens as its formula, so it can be untied
    return (!row.tie || !!row.tie.user) && !row.locked;
  }

  function limitsOf(row: ParamRow): Limits {
    const pending = limitEdits.get(row.path);
    if (pending) return pending;
    return [Number.isFinite(row.lo) ? row.lo : null, Number.isFinite(row.hi) ? row.hi : null];
  }

  /** "at or near a limit": a free or just-typed value within 2 esd of one
   *  (constraints round, 2026-11-08); held and fixed values say nothing */
  function limitCue(row: ParamRow): "" | "lo" | "hi" {
    const text = pendingText(row.path);
    const free = varyOf(row, varyEdits);
    if (!free && text === undefined) return "";
    const value = text !== undefined ? Number(text) : row.value;
    if (!Number.isFinite(value)) return "";
    const [lo, hi] = limitsOf(row);
    const near = text !== undefined ? 0 : 2 * (row.esd ?? 0);
    const slack = (limit: number) => Math.max(1e-9 * Math.max(1, Math.abs(limit)), near);
    if (lo !== null && value <= lo + slack(lo)) return "lo";
    if (hi !== null && value >= hi - slack(hi)) return "hi";
    return "";
  }

  function isOpen(key: string): boolean {
    return query.trim() !== "" || !closed.has(key);
  }

  function toggleOpen(key: string) {
    const next = new Set(closed);
    if (!next.delete(key)) next.add(key);
    closed = next;
  }

  function toggleFold(key: string) {
    const next = new Set(unfolded);
    if (!next.delete(key)) next.add(key);
    unfolded = next;
  }

  /** A group's head reads how many of its rows are free, as a band's does. */
  function freeIn(members: ParamRow[]): string {
    const n = members.filter((m) => varyOf(m, varyEdits)).length;
    return n ? `${n} free` : "";
  }

  /** Scroll a band to the top of the list: the links row's jump. */
  function jumpTo(key: string) {
    const anchor = scroller?.querySelector<HTMLElement>(`[data-anchor="${CSS.escape(key)}"]`);
    if (!anchor || !scroller) return;
    scroller.scrollTop += anchor.getBoundingClientRect().top - scroller.getBoundingClientRect().top;
  }

  function freeCount(section: Section): number {
    let n = 0;
    for (const r of rows) {
      if ((r.path.startsWith(`${section.key}.`) || (section.key === "instrument"
        && r.path.startsWith("instrument."))) && varyOf(r, varyEdits)) n += 1;
    }
    return n;
  }

  // ---------------------------------------------------------------- vary, hold

  function holdPending(glob: string): boolean | undefined {
    return holdEdits.get(glob);
  }

  /** Is this path held, counting a pending hold or unhold? */
  function isHeld(row: ParamRow, atomGlob = ""): boolean {
    const pending = holdPending(atomGlob || row.path);
    return pending !== undefined ? pending : row.held;
  }

  function setVary(targets: ParamRow[], flag: boolean) {
    let next = varyEdits;
    for (const row of targets) {
      if (row.refinable || row.vary) next = varyEdit(next, row, flag, sent?.vary);
    }
    varyEdits = next;
  }

  function toggleHold(glob: string, current: boolean, serverHeld: boolean) {
    holdEdits = put(holdEdits, glob, !current, !current === serverHeld, sent?.hold);
  }

  /** A head's padlock: every row it stands for goes the same way. */
  function toggleHolds(members: ParamRow[], current: boolean) {
    for (const r of members) toggleHold(r.path, current, r.held);
  }

  function atomGlob(atom: AtomRow): string {
    return `${atom.path}.dof.*`;
  }

  function atomHeld(atom: AtomRow): boolean {
    const pending = holdEdits.get(atomGlob(atom));
    if (pending !== undefined) return pending;
    return atom.dofs.length > 0 && atom.dofs.every((d) => d.held);
  }

  /** Does this row wear the padlock where its box would be? A pending release
   *  keeps it, drawn open, so it can be pressed back until Apply. */
  function padlocked(row: ParamRow): boolean {
    return row.held || holdEdits.has(row.path);
  }

  /** The rows that show a refine box, which are the ones a head's box or a
   *  shift-click range acts on: it never ticks a row the page draws with a
   *  padlock or a mark. */
  function boxed(members: ParamRow[]): ParamRow[] {
    return members.filter((r) => (r.refinable || r.vary) && !padlocked(r));
  }

  /** `boxed` for an atom's position DOFs. The atom's own padlock covers them
   *  all, so a release of it that waits for Apply gives each its box back. */
  function boxedDofs(atom: AtomRow, dofs = atom.dofs): ParamRow[] {
    if (atomHeld(atom)) return [];
    if (!holdEdits.has(atomGlob(atom))) return boxed(dofs);
    return dofs.filter((d) => d.refinable || d.vary);
  }

  function indeterminate(node: HTMLInputElement, value: boolean | null) {
    node.indeterminate = value === null;
    return { update(v: boolean | null) { node.indeterminate = v === null; } };
  }

  /** The boxes of one column, in document order: what a shift-click range
   *  runs over (round 6, 2026-11-07). */
  function boxColumn(column: string): ParamRow[] {
    const out: ParamRow[] = [];
    for (const section of tree) {
      for (const item of section.items) {
        if (column === "r") {
          if (item.kind === "row") out.push(...boxed([item.row]));
          else if (item.kind === "group" && isOpen(item.key)) out.push(...boxed(item.lines.map((l) => l.row)));
        } else if (item.kind === "atoms" && column.startsWith(`${item.key}:`)) {
          const field = column.slice(item.key.length + 1);
          for (const atom of item.atoms) {
            const dof = field === "occ" || field === "biso" ? null : (atom as any)[field].dof;
            const cell = field === "occ" ? atom.occ : field === "biso" ? atom.biso : null;
            out.push(...(cell ? boxed([cell]) : dof ? boxedDofs(atom, [dof]) : []));
          }
        }
      }
    }
    return out;
  }

  /** Shift on a box acts on mouse-down, so the browser's own shift-click text
   *  selection never starts and an open editor's commit cannot swallow the
   *  click (round 8, 2026-11-07). */
  function boxDown(event: MouseEvent, row: ParamRow, column: string) {
    if (!event.shiftKey || !boxAnchor || boxAnchor.column !== column) return;
    event.preventDefault();
    skipClick = true;
    const list = boxColumn(column);
    const a = list.findIndex((r) => r.path === boxAnchor!.key);
    const b = list.findIndex((r) => r.path === row.path);
    if (a < 0 || b < 0) return;
    const flag = !varyOf(row, varyEdits);
    setVary(list.slice(Math.min(a, b), Math.max(a, b) + 1), flag);
    boxAnchor = { key: row.path, column };
  }

  function boxClick(event: MouseEvent, row: ParamRow, column: string) {
    if (skipClick) {
      skipClick = false;
      event.preventDefault();
      return;
    }
    setVary([row], (event.currentTarget as HTMLInputElement).checked);
    boxAnchor = { key: row.path, column };
  }

  // ---------------------------------------------------------------- selection, editor

  /** The values of one column in document order: plain rows are one column
   *  ("r"), and in an atom table each field is its own. */
  function valueColumn(column: string): string[] {
    const out: string[] = [];
    for (const section of tree) {
      for (const item of section.items) {
        if (column === "r") {
          if (item.kind === "row" && editable(item.row)) out.push(item.row.path);
          else if (item.kind === "group" && isOpen(item.key)) {
            out.push(...item.lines.filter((l) => editable(l.row)).map((l) => l.row.path));
          }
        } else if (item.kind === "atoms" && column.startsWith(`${item.key}:`)) {
          const field = column.slice(item.key.length + 1);
          for (const atom of item.atoms) {
            if (field === "u") {
              out.push(...(atom.adp?.dofs ?? []).filter((r) => editable(r)).map((r) => r.path));
              continue;
            }
            const row = field === "occ" ? atom.occ : field === "biso" ? atom.biso
              : (atom as any)[field].row;
            if (row && editable(row)) out.push(row.path);
          }
        }
      }
    }
    return out;
  }

  /** ⌘ adds to a selection on a Mac and Ctrl elsewhere (`gui/STYLE.md`
   *  § Interaction). On a Mac, Control-click is the context menu, so it picks
   *  nothing here and the row's menu opens. */
  const mac = typeof navigator !== "undefined" && /Mac|iP/.test(navigator.platform ?? "");

  function valueDown(event: MouseEvent, row: ParamRow, column: string) {
    // point mode: while a formula is typed, a click on another value inserts
    // its name, as in a spreadsheet; the editor keeps the focus
    if (editor && formulaOn && editor.keys.length === 1 && row.path !== editor.keys[0]) {
      event.preventDefault();
      skipClick = true;
      putName(formulaName(row.path, names));
      return;
    }
    const meta = mac ? event.metaKey : event.ctrlKey;
    if (!meta && !event.shiftKey) return;
    event.preventDefault();
    skipClick = true;
    closeEditor(true);
    const next = new Set(picked);
    if (event.shiftKey && anchor && anchor.column === column) {
      const list = valueColumn(column);
      const a = list.indexOf(anchor.key);
      const b = list.indexOf(row.path);
      if (a >= 0 && b >= 0) list.slice(Math.min(a, b), Math.max(a, b) + 1).forEach((k) => next.add(k));
    } else if (next.has(row.path) && meta) {
      next.delete(row.path);
    } else {
      next.add(row.path);
    }
    picked = next;
    anchor = { key: row.path, column };
  }

  function valueClick(event: MouseEvent, row: ParamRow, column: string) {
    if (skipClick) {
      skipClick = false;
      return;
    }
    if (busy) return;
    const keys = picked.has(row.path) && picked.size > 1 ? [...picked] : [row.path];
    if (!picked.has(row.path)) picked = new Set();
    anchor = { key: row.path, column };
    openEditor(event.currentTarget as HTMLElement, keys);
  }

  type NameField = "label" | "species";
  const NAME = /^(phases\.\d+\.atoms\.\w+)\.(label|species)$/;
  /** the editor is on an atom's label or species */
  const nameOpen = $derived(!!editor && NAME.test(editor.keys[0]));

  /** The pending names with `text` typed into `key`; the stored text is no edit. */
  function withName(key: string, text: string): Map<string, AtomNames> {
    const [, atom, field] = NAME.exec(key)!;
    const fields: AtomNames = { ...(nameEdits.get(atom) ?? {}) };
    if (text === atomAt(structure, atom)?.[field]
        && !(field in (sent?.names.get(atom) ?? {}))) delete fields[field as NameField];
    else fields[field as NameField] = text;
    const next = new Map(nameEdits);
    if (Object.keys(fields).length) next.set(atom, fields);
    else next.delete(atom);
    return next;
  }

  /** What the server refuses in these names, on a copy, or null. A run in
   *  flight answers nothing about them, and Apply waits on it anyway. */
  async function askNames(asked: Map<string, AtomNames>): Promise<{ where: string; why: string } | null> {
    if (!asked.size) return null;
    try {
      await api.checkAtoms(Object.fromEntries(asked));
      return null;
    } catch (exc) {
      if (exc instanceof ApiError && exc.busy) return null;
      return { where: (exc instanceof ApiError && exc.where[0]) || "", why: (exc as Error).message };
    }
  }

  /** Enter or Tab on a name: ask the server first, so a refusal keeps the
   *  editor open with the reason, as a formula's does. A refusal of another
   *  pending name is drawn at that name's cell and keeps no editor open. Tab
   *  then opens the row's other name, and Enter puts the focus back on the
   *  cell. */
  async function enterName(tab: -1 | 0 | 1) {
    if (!editor) return;
    const key = editor.keys[0], text = editorText.trim();
    const answer = text === editor.opened ? null : await askNames(withName(key, text));
    if (!editor || editor.keys[0] !== key || editorText.trim() !== text) return;
    if (answer && (answer.where === key || !NAME.test(answer.where))) {
      editor.error = answer.why;
      return;
    }
    closeEditor(true);
    const other = tab === 1 ? key.replace(/\.label$/, ".species") : key.replace(/\.species$/, ".label");
    const cell = (path: string) =>
      scroller?.querySelector<HTMLElement>(`button.ink[data-path="${CSS.escape(path)}"]`);
    if (tab && other !== key) openEditor(cell(other)!, [other]);
    else if (tab) {
      // past the row's names, Tab goes where it would have from the cell
      const stops = [...scroller!.querySelectorAll<HTMLElement>("button, input, [tabindex='0']")]
        .filter((e) => e.tabIndex >= 0 && !(e as HTMLButtonElement).disabled);
      stops[stops.indexOf(cell(key)!) + tab]?.focus();
    } else queueMicrotask(() => cell(key)?.focus());
  }

  function currentText(key: string): string {
    const name = NAME.exec(key);
    if (name) {
      const field = name[2] as NameField;
      return nameEdits.get(name[1])?.[field]
        ?? atomAt(structure, name[1])?.[field] ?? "";
    }
    const source = equalEdits.get(key);
    if (source !== undefined) return `= ${formulaName(source, names)}`;
    const formula = tieEdits.get(key);
    if (formula) return formula;
    const own = byPath.get(key)?.tie;
    if (own?.user && formula === undefined) return tieFormula(own, names);
    const pending = pendingText(key);
    const factor = scaleOf.get(key) ?? 1;
    if (pending !== undefined) {
      return factor === 1 || pending.trim() === "" || !Number.isFinite(Number(pending))
        ? pending : String(Number(pending) * factor);
    }
    const row = byPath.get(key);
    if (!row) return "";
    return editText(row.value * factor);
  }

  function openEditor(target: HTMLElement, keys: string[]) {
    closeEditor(true);
    const rect = target.getBoundingClientRect();
    const texts = keys.map(currentText);
    // one value opens on its own text, a formula included; several on their
    // shared number, or blank ("Mixed")
    const text = keys.length === 1 || texts.every((t) => Number(t) === Number(texts[0]))
      ? texts[0] : "";
    const width = Math.max(rect.width + 10, (Math.max(text.length + 4, 12)) * 8);
    const left = Math.min(Math.max(8, rect.left), window.innerWidth - width - 8);
    editorText = text;
    caret = text.length;
    nameAt = 0;
    namesHidden = false;
    editor = { keys, opened: text, left, top: rect.top, width, height: rect.height,
               below: rect.bottom + 180 < window.innerHeight,
               // a name refused earlier opens on its reason
               error: nameRefused?.where === keys[0] ? nameRefused.why : "", offer: null };
    queueMicrotask(() => {
      editorInput?.focus();
      editorInput?.select();
    });
  }

  /** Write the editor's text into every key it edits, as pending edits. The
   *  text it opened on is no edit (WP-1009's rule, WP-2223), and a text that
   *  reads as a key's stored value drops that key's edit. */
  function commit(): boolean {
    if (!editor) return true;
    const text = editorText.trim();
    if (text === editor.opened) return true;                  // untouched
    if (nameOpen) {
      nameEdits = withName(editor.keys[0], text);
      return true;
    }
    if (editor.keys.length > 1 && text === "") return true;   // "Mixed", untouched
    const tiedKey = (k: string) => !!tieEdits.get(k) || !!byPath.get(k)?.tie?.user
      || equalEdits.has(k);
    if (isFormula(text) || (editor.keys.length === 1 && tiedKey(editor.keys[0]))) {
      return commitFormula(text);
    }
    if (editor.keys.some(tiedKey)) {
      // a number typed over several values, some tied: each tie goes, as one
      // value's does in `commitFormula`, and the number lands on every key
      const ties = new Map(tieEdits);
      const given = new Map(tieValues);
      dropEqual(editor.keys);
      for (const key of editor.keys) {
        if (willTie(key)) ties.set(key, null);
        else if (ties.get(key)) ties.delete(key);
        given.delete(key);
      }
      tieEdits = ties;
      tieValues = given;
    }
    let nextEdits = edits;
    let nextPositions = positionEdits;
    for (const key of editor.keys) {
      const row = byPath.get(key);
      if (!row) continue;
      // a U^ij element's number is typed at the element's scale and kept at
      // the DOF's (`scaleOf`); text that is not a number is kept as typed
      const factor = scaleOf.get(key) ?? 1;
      const own = factor !== 1 && text !== "" && Number.isFinite(Number(text))
        ? String(Number(text) / factor) : text;
      const same = own !== "" && Number(own) === row.value;
      const m = COORD.exec(key);
      if (m) {
        const fields = { ...(nextPositions.get(m[1]) ?? {}) };
        if (same && !(m[2] in (sent?.positions.get(m[1]) ?? {}))) delete fields[m[2]];
        else fields[m[2]] = text;
        nextPositions = new Map(nextPositions);
        if (Object.keys(fields).length) nextPositions.set(m[1], fields);
        else nextPositions.delete(m[1]);
      } else {
        nextEdits = put(nextEdits, key, own, same, sent?.edits);
      }
    }
    edits = nextEdits;
    positionEdits = nextPositions;
    if (editor.keys.length > 1) say("comment", `# ${editor.keys.length} values set to ${text}`);
    return true;
  }

  /** Whether the person's tie on `key` is there to release: the project's, or
   *  one an Apply on its way is making. */
  function willTie(key: string): boolean {
    return !!byPath.get(key)?.tie?.user || !!sent?.ties.get(key) || !!sent?.equal.has(key);
  }

  /** A typed formula, or a number typed over a tie: the tie side of
   *  `commit`. A formula is a pending tie; a number over a tie unties it and
   *  sets the value, in that order on the server. */
  function commitFormula(text: string): boolean {
    if (!editor) return true;
    if (editor.keys.length > 1) {
      if (!isFormula(text)) return true;
      editor.error = "A formula sets one value.";
      return false;
    }
    const key = editor.keys[0];
    text = inStoredNames(text);
    // a value made equal in this Apply and now typed over leaves its group
    dropEqual([key]);
    const ties = new Map(tieEdits);
    const values = new Map(tieValues);
    const stored = byPath.get(key)?.tie;
    values.delete(key);
    if (isFormula(text)) {
      if (stored?.user && text === tieFormula(stored, names)
          && !sent?.ties.has(key) && !sent?.equal.has(key)) ties.delete(key);
      else ties.set(key, text);
      const next = new Map(edits);
      next.delete(key);
      edits = next;
    } else {
      if (willTie(key)) ties.set(key, null);
      else ties.delete(key);
      if (text !== "") edits = new Map(edits).set(key, text);
    }
    tieEdits = ties;
    tieValues = values;
    return true;
  }

  /** The pending declarations a formula may read, for the check. */
  function declaredVariables(): Record<string, VariableSpec> {
    return Object.fromEntries([...varEdits].filter(([, spec]) => spec !== null)) as
      Record<string, VariableSpec>;
  }

  /** `Create <name>`: declare the variable the formula names, then check
   *  the formula again. Its starting value is the edited value's where the
   *  formula is that name alone, so nothing moves, and 1 otherwise (the
   *  prototype). */
  function createOffered(name: string) {
    if (!editor) return;
    const problem = variableNameProblem(name, names.variables);
    if (problem) {
      editor.error = problem;
      editor.offer = null;
      return;
    }
    const alone = editorText.replace(/\s/g, "") === `=${name}`;
    const value = alone ? byPath.get(editor.keys[0])?.value ?? 1 : 1;
    varEdits = new Map(varEdits).set(name, { value });
    editor.offer = null;
    editor.error = "";
    void enterFormula();
  }

  /** `Make La.biso a user variable`: a new variable at that parameter's
   *  value, the parameter tied to it, and the formula reading the variable
   *  in its place, all pending (the prototype). */
  function makeOffered(path: string) {
    if (!editor) return;
    const typed = formulaName(path, names);
    const row = byPath.get(path);
    // a value no formula may set (canFormula's test) cannot follow a variable
    // either: the tie would be refused at Apply, with the edits left pending
    // the prototype's words for a coordinate and a symmetry tie
    const why = !row ? `There is no parameter called ${typed}.`
      : COORD.test(path) ? "A position is a step from where the fit began, so a formula can't set it."
      : row.tie && !row.tie.user ? `${describe(path)} is tied by symmetry, so it carries no freedom of its own.`
      : row.locked ? `${describe(path)} is fixed by the model, so it can't follow a user variable.`
      : "";
    if (why) {
      editor.error = why;
      editor.offer = null;
      return;
    }
    if (sourcesOf(path).size || readers.get(path)?.length) {
      editor.error = `${describe(path)} is already part of a tie; untie it first.`;
      editor.offer = null;
      return;
    }
    const name = variableFor(typed, names.variables, new Set(functions));
    varEdits = new Map(varEdits).set(name, { value: byPath.get(path)?.value ?? 1 });
    tieEdits = new Map(tieEdits).set(path, `= ${name}`);
    // every spelling that means the parameter, not only the one the list
    // writes: `zero_shift` for `instrument.zero_shift`, `la.biso` for `La.biso`
    editorText = renamePath(editorText, path, name, resolveCtx);
    editor.offer = null;
    editor.error = "";
    say("comment", `# ${describe(path)} now follows the user variable ${name}`);
    void enterFormula();
  }

  /** Enter on a formula: ask the server what it does first, so a refusal
   *  keeps the editor open with the reason, and the cell shows the value. */
  async function enterFormula() {
    if (!editor) return;
    const key = editor.keys[0];
    // the text too, since an offer below rewrites the names in it
    const text = editorText = inStoredNames(editorText.trim());
    let answer: any;
    try {
      answer = await api.checkFormula(key, text, declaredVariables());
    } catch (exc) {
      if (!editor) return;
      editor.error = (exc as Error).message;
      // the two refusals with a fix name the path it makes, second
      const made = exc instanceof ApiError ? exc.where[1] : undefined;
      editor.offer = !made ? null
        : (exc as ApiError).code === "UNKNOWN_VARIABLE" ? { kind: "create", name: made.slice(5) }
        : (exc as ApiError).code === "PARAMETER_IN_FORMULA" ? { kind: "make", path: made }
        : null;
      return;
    }
    if (!editor || editor.keys[0] !== key) return;
    if (answer.kind === "value") {
      // numbers alone set the value, as a spreadsheet does
      editorText = String(answer.value);
      closeEditor(true);
      return;
    }
    closeEditor(true);
    if (typeof answer.value === "number") tieValues = new Map(tieValues).set(key, answer.value);
  }

  /** The popover's `=`: the editor becomes the formula editor, and back.
   *  A tied value already opens as its formula. */
  function toggleFormula() {
    if (!editor) return;
    if (isFormula(editorText)) {
      editorText = preFormula ?? (byPath.get(editor.keys[0])?.tie?.user ? ""
        : editText(byPath.get(editor.keys[0])?.value ?? 0));
      preFormula = null;
    } else {
      preFormula = editorText;
      editorText = "= ";
    }
    caret = editorText.length;
    nameAt = 0;
    namesHidden = false;
    editor.error = "";
    editor.offer = null;
    queueMicrotask(() => {
      editorInput?.focus();
      const end = editorText.length;
      editorInput?.setSelectionRange(end, end);
    });
  }

  /** Take `keys` out of a pending Make equal. */
  function dropEqual(keys: readonly string[]) {
    if (!keys.some((k) => equalEdits.has(k))) return;
    equalEdits = new Map([...equalEdits].filter(([k]) => !keys.includes(k)));
  }

  /** The pending Make equal as `tie_equal` groups, each source first. */
  function equalGroups(): string[][] {
    const groups = new Map<string, string[]>();
    for (const [follower, source] of equalEdits) {
      groups.set(source, [...(groups.get(source) ?? []), follower]);
    }
    return [...groups].map(([source, followers]) => [source, ...followers]);
  }

  /** Make equal (several picked values): the first in table order that
   *  follows nothing carries the freedom, the others follow it
   *  (`tie_equal`, the prototype's round 10). A value others follow cannot
   *  follow in turn, so that is refused here, in the prototype's words. */
  function makeEqual() {
    if (!editor || editor.keys.length < 2) return;
    const order = new Map(rows.map((r, i) => [r.path, i]));
    const keys = [...editor.keys].sort((a, b) => (order.get(a) ?? 0) - (order.get(b) ?? 0));
    const tied = (k: string) => !!sourcesOf(k).size;
    const source = keys.find((k) => !tied(k)) ?? keys[0];
    const followers = keys.filter((k) => k !== source);
    for (const k of followers) {
      const theirs = readers.get(k) ?? [];
      if (theirs.length) {
        editor.error = `${theirs.map(describe).join(", ")} already follow ${describe(k)}.`;
        return;
      }
    }
    const next = new Map(equalEdits);
    const ties = new Map(tieEdits);
    for (const k of followers) {
      next.set(k, source);
      // a pending formula on a follower gives way to the group
      if (ties.has(k) && ties.get(k) !== null) ties.delete(k);
    }
    equalEdits = next;
    tieEdits = ties;
    say("comment", `# ${followers.length} ${followers.length > 1 ? "values follow" : "value follows"} ${describe(source)}`);
    picked = new Set();
    closeEditor(false);
  }

  /** Untie: the value stays where its tie last put it, held (`untie`). */
  function untieRow(path: string) {
    dropEqual([path]);
    const ties = new Map(tieEdits);
    if (willTie(path)) ties.set(path, null);
    else ties.delete(path);
    tieEdits = ties;
    const values = new Map(tieValues);
    values.delete(path);
    tieValues = values;
    closeEditor(false);
  }

  function openAddVariable() {
    addVar = { name: "", value: "", error: "" };
    queueMicrotask(() => (document.getElementById("new-var-name") as HTMLInputElement | null)?.focus());
  }

  function confirmAddVariable() {
    if (!addVar) return;
    const name = addVar.name.trim();
    const problem = variableNameProblem(name, names.variables);
    const value = Number(addVar.value);
    if (problem || addVar.value.trim() === "" || !Number.isFinite(value)) {
      addVar.error = problem || "Give it a starting value.";
      return;
    }
    // the server declares before it removes, so a name deleted in this Apply
    // cannot be declared again in it
    if (varEdits.get(name) === null) {
      addVar.error = `${name} is deleted in this Apply. Apply first, then add it again.`;
      return;
    }
    const next = new Map(varEdits);
    next.set(name, { value });
    varEdits = next;
    addVar = null;
  }

  function removeVariable(path: string) {
    const name = path.slice(5);
    const next = new Map(varEdits);
    // or declared by an Apply on its way
    const stored = served.some((r) => r.path === path) || !!sent?.vars.get(name);
    if (stored) next.set(name, null);
    else next.delete(name);
    varEdits = next;
    closeEditor(false);
    // a variable never declared takes its pending value and flag with it, or
    // Apply would name a path that does not exist
    if (!stored) dropPending((key) => key === path);
  }

  /** Close the editor and its popover, which are one. With `save` they keep
   *  what is typed in them: the popover's boxes are read here, since a key
   *  that closes it comes before their `change`. A box that cannot be kept
   *  leaves both open on the reason. Without it, the text still being typed
   *  goes. */
  function closeEditor(save: boolean) {
    if (!editor) return;
    if (save && !(takeBoxes() && commit())) return;
    editor = null;
    preFormula = null;
  }

  /** `name` in place of the name being typed, from the list or a click on a
   *  value; the editor keeps the focus and the caret lands after it. */
  function putName(name: string) {
    if (!editor) return;
    const at = editorInput?.selectionStart ?? editorText.length;
    const next = insertName(editorText, at, name);
    editorText = next.text;
    caret = next.caret;
    nameAt = 0;
    namesHidden = false;
    editor.error = "";
    editor.offer = null;
    queueMicrotask(() => {
      editorInput?.focus();
      editorInput?.setSelectionRange(next.caret, next.caret);
    });
  }

  /** The editor's text or caret moved: the name list reads the new name. */
  function editorMoved() {
    const at = editorInput?.selectionStart ?? editorText.length;
    if (at === caret) return;
    caret = at;
    // a caret moved to another name reads another list, which can be shorter
    // than the entry highlighted in the old one
    nameAt = 0;
  }

  function editorInputEvent() {
    editorMoved();
    nameAt = 0;
    namesHidden = false;
    if (editor) editor.offer = null;
  }

  function editorKey(event: KeyboardEvent) {
    if (nameOpen && (event.key === "Enter" || event.key === "Tab")) {
      event.preventDefault();
      void enterName(event.key === "Enter" ? 0 : event.shiftKey ? -1 : 1);
      return;
    }
    // the name list's keys go first, before the editor's own Enter and Escape
    if (nameEntries.length) {
      const typed = (editorText.slice(0, caret).match(/[A-Za-z_][\w.]*$/) ?? [""])[0];
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        const n = nameEntries.length;
        nameAt = (nameAt + (event.key === "ArrowDown" ? 1 : n - 1)) % n;
        queueMicrotask(() => document.querySelector("#formula-names .on")
          ?.scrollIntoView?.({ block: "nearest" }));
        return;
      }
      if (event.key === "Tab" || (event.key === "Enter" && nameEntries[nameAt].insert !== typed)) {
        event.preventDefault();
        putName(nameEntries[nameAt].insert);
        return;
      }
      if (event.key === "Escape") {
        event.preventDefault();
        namesHidden = true;
        return;
      }
    }
    if (event.key === "Enter" && editor && editor.keys.length === 1
        && isFormula(editorText) && editorText.trim() !== editor.opened) {
      event.preventDefault();
      void enterFormula();
    } else if (event.key === "Enter") {
      event.preventDefault();
      closeEditor(true);
    } else if (event.key === "Escape") {
      event.preventDefault();
      closeEditor(false);
    }
  }

  function editorBlur(event: FocusEvent) {
    const next = event.relatedTarget as HTMLElement | null;
    if (next && document.getElementById("value-popover")?.contains(next)) {
      // going to one of the boxes keeps the value, as going to the next box
      // keeps a limit: Escape there drops that box's text alone
      if (editor && next.dataset.box && commit()) editor.opened = editorText.trim();
      return;
    }
    closeEditor(true);
  }

  function panelKey(event: KeyboardEvent) {
    if (event.key === "Escape" && !editor && picked.size) picked = new Set();
  }

  /** A real scroll of the pane commits an open editor, which floats and would
   *  otherwise be left over the wrong row. A formula being written stays
   *  open, since a person scrolls to the value to click (point mode): the
   *  editor and its popover follow the row, kept inside the pane. */
  function scrolled() {
    if (!editor) return;
    const cell = formulaOn && editor.keys.length === 1
      ? scroller?.querySelector<HTMLElement>(`.ink[data-path="${CSS.escape(editor.keys[0])}"]`) : null;
    if (!cell || !scroller) {
      closeEditor(true);
      return;
    }
    const box = scroller.getBoundingClientRect();
    editor.top = Math.min(Math.max(cell.getBoundingClientRect().top, box.top), box.bottom - editor.height);
  }

  const editRow = $derived(editor && editor.keys.length === 1 ? byPath.get(editor.keys[0]) ?? null : null);
  /** limits live on the model; a DOF (an ADP one too, whose positive-definiteness
   *  no box bound can hold), a coordinate and a user variable (which
   *  lives on the refinement, not the model) store none */
  // the popover opens below its value when 180 px fit there; the formula's
  // name list makes it taller, so a popover that then runs past the window's
  // foot moves above the value, once, where it fits (found 2026-12-17: a
  // value 200 px from the foot put the list's last lines off screen)
  $effect(() => {
    const e = editor;
    // `popHeight` reruns this on a resize; the height itself is read live,
    // since a popover reopened on another value keeps the element, and the
    // binding holds the last value's height until its observer fires
    if (!e || !e.below || !popHeight) return;
    const tall = document.getElementById("value-popover")?.offsetHeight ?? popHeight;
    const foot = e.top + e.height + 4 + tall;
    if (foot > window.innerHeight - 8 && e.top - 4 - tall >= 8) {
      editor = { ...e, below: false };
    }
  });

  const hasLimits = $derived(!!editRow && !/\.(dof|adp)\.\d+$/.test(editRow.path)
    && !COORD.test(editRow.path) && !editRow.path.startsWith("vars.") && !editRow.tie);
  /** the `=` applies where a tie can go: not a coordinate, which its site
   *  sets, and not a user variable, which a formula reads */
  const canFormula = $derived(!!editRow && !COORD.test(editRow.path)
    && !editRow.path.startsWith("vars.") && (!editRow.tie || !!editRow.tie.user));
  const formulaOn = $derived(isFormula(editorText) && !nameOpen);
  /** the formula editor is wider, the prototype's 32ch (round 10b) at the
   *  editor's own 8 px a character */
  const editorWidth = $derived(editor ? (formulaOn ? Math.max(editor.width, 32 * 8) : editor.width) : 0);
  const userTied = $derived(!!editRow && (!!tieEdits.get(editRow.path)
    || equalEdits.has(editRow.path)
    || (!!editRow.tie?.user && tieEdits.get(editRow.path) !== null)));

  /** what a formula's names resolve to here, as the server's reader does */
  const resolveCtx = $derived<ResolveContext>({ ...names, known: names.known! });

  /** A typed formula in the names the server has. An atom's typed label waits
   *  for Apply, and a formula may use it meanwhile. */
  function inStoredNames(text: string): string {
    return storedNames(text, new Map([...nameEdits].flatMap(([atom, { label }]) =>
      label ? [[atom, label] as const] : [])), resolveCtx);
  }

  /** The paths `path` follows once the pending edits land: a value made
   *  equal follows its source, a typed formula the paths it names, a
   *  stored user tie its own, and a released one nothing. */
  function sourcesOf(path: string): Set<string> {
    const source = equalEdits.get(path);
    if (source !== undefined) return new Set([source]);
    const typed = tieEdits.get(path);
    if (typed === null) return new Set();
    if (typed !== undefined) return namedPaths(typed, resolveCtx);
    const tie = byPath.get(path)?.tie;
    return tie?.user ? tieSources(tie, names.variables) : new Set();
  }

  /** Per path, the values that follow it, in table order: the popover's
   *  "Followed by" line and a variable's "used by N". */
  const readers = $derived.by(() => {
    const out = new Map<string, string[]>();
    for (const r of rows) {
      for (const source of sourcesOf(r.path)) out.set(source, [...(out.get(source) ?? []), r.path]);
    }
    return out;
  });

  const FIELD: Record<string, string> = { biso: "Biso", occ: "occupancy" };

  /** A path as a person reads it in a list of names: a variable by its
   *  name, an atom's value by its label and field (`La Biso`), anything
   *  else by its help title, else the name a formula writes. */
  function describe(path: string): string {
    if (path.startsWith("vars.")) return path.slice(5);
    const atom = splitAtom(path);
    if (atom && /^\w+$/.test(atom.rest)) return `${atom.label} ${FIELD[atom.rest] ?? atom.rest}`;
    const entry = resolve(corpus, paramKey(byPath.get(path)?.help_key ?? null) ?? "");
    return entry?.title ? shortTitle(entry.title) : formulaName(path, names);
  }

  /** Everything a formula may name, for the list: the user variables, the
   *  values a tie may follow, and the functions. A site's DOF, an ADP
   *  element and a background term are left out, as in the prototype. */
  const candidates = $derived.by<Candidate[]>(() => [
    ...rows.filter((r) => r.path.startsWith("vars."))
      .map((r) => ({ insert: r.path.slice(5), what: "User variable", value: r.value })),
    ...rows.filter((r) => r.refinable && !r.path.startsWith("vars.")
      && !/\.(dof|adp)\.|\.background\./.test(r.path))
      .map((r) => ({ insert: formulaName(r.path, names), what: describe(r.path), value: r.value })),
    ...functions.map((f) => ({ insert: `${f}(`, what: "Function", value: null })),
  ]);
  /** every name the list may show for this value, the edited value itself
   *  left out: the list's width is set from these, so typing never resizes it */
  const allNames = $derived(editor && editor.keys.length === 1
    ? candidates.filter((c) => c.insert !== formulaName(editor!.keys[0], names)) : []);
  /** the list under the formula editor */
  const nameEntries = $derived(editor && editor.keys.length === 1 && formulaOn && !namesHidden
    ? nameList(editorText, caret, allNames) : []);
  /** the values the formula being typed names, outlined (Excel colours the
   *  cells a formula refers to) */
  const refs = $derived(editor && formulaOn ? namedPaths(inStoredNames(editorText), resolveCtx) : new Set<string>());

  const NOT_A_LIMIT = "A limit is a number, or empty for none.";
  const LIMITS_CROSSED = "The lower limit is above the upper one.";

  /** Two limit boxes as a pair, a box that holds no number keeping `current`'s. */
  function typedLimits(texts: readonly string[], current: Limits): { pair: Limits; why: string } {
    const typed = texts.map((t) => (t.trim() === "" ? null : Number(t)));
    const bad = typed.map((v) => v !== null && !Number.isFinite(v));
    // NaN would travel as JSON null, which the server reads as "no limit"
    const pair: Limits = [bad[0] ? current[0] : typed[0], bad[1] ? current[1] : typed[1]];
    return { pair, why: bad[0] || bad[1] ? NOT_A_LIMIT
      : pair[0] !== null && pair[1] !== null && pair[0] > pair[1] ? LIMITS_CROSSED : "" };
  }

  /** The popover's boxes, read together into the pending edits: on a box's
   *  own `change`, and as the popover closes (`closeEditor`). The two limits
   *  are one pair, so a lower limit typed above the old upper one waits for
   *  the new upper one. Returns whether they could all be kept, the reason
   *  under them where not. */
  function takeBoxes(): boolean {
    const row = editRow;
    if (!editor || !row) return true;
    const text = (box: string) =>
      document.querySelector<HTMLInputElement>(`#value-popover [data-box="${box}"]`)?.value;
    const whys: string[] = [];
    const lo = text("lo"), hi = text("hi");
    if (lo !== undefined && hi !== undefined) {
      const variable = row.path.startsWith("vars.");
      const current = variable ? variableLimits(row) : limitsOf(row);
      const { pair, why } = typedLimits([lo, hi], current);
      if (pair[0] !== current[0] || pair[1] !== current[1]) {
        if (!variable) setLimits(row, pair);
        else if (!why) setVariableLimits(row, pair);
      }
      whys.push(why);
    }
    const restraint = restraintOf(row.path);
    const target = text("target"), sigma = text("sigma");
    if (restraint && target !== undefined && sigma !== undefined) {
      const t = Number(target), s = Number(sigma);
      // an empty box is no number: `Number("")` would pull the value to zero
      const noTarget = target.trim() === "" || !Number.isFinite(t);
      const noSigma = !(Number.isFinite(s) && s > 0);
      const next = { target: noTarget ? restraint.target : t, sigma: noSigma ? restraint.sigma : s };
      if (next.target !== restraint.target || next.sigma !== restraint.sigma) setRestraint(row.path, next);
      whys.push(noTarget ? "A target is a number. Untick Restrain to take the restraint away."
        : noSigma ? "σ must be above zero." : "");
    }
    editor.error = whys.find(Boolean) ?? "";
    return !editor.error;
  }

  function setLimits(row: ParamRow, pair: Limits) {
    const stored: Limits = [Number.isFinite(row.lo) ? row.lo : null,
                            Number.isFinite(row.hi) ? row.hi : null];
    limitEdits = put(limitEdits, row.path, pair,
                     pair[0] === stored[0] && pair[1] === stored[1], sent?.limits);
  }

  /** A user variable's limits as the next Apply leaves them. */
  function variableLimits(row: ParamRow): Limits {
    const spec = varEdits.get(row.path.slice(5));
    if (spec && "min" in spec) return [spec.min ?? null, spec.max ?? null];
    return [Number.isFinite(row.lo) ? row.lo : null, Number.isFinite(row.hi) ? row.hi : null];
  }

  /** A user variable's limits, typed. A variable this Apply declares carries
   *  it in its declaration. A declared one's limits go as a declaration of
   *  the same name, which the server makes as `remove_variable` and
   *  `add_variable`, the ties that read it kept (`_redeclare_variable`:
   *  no verb sets a declared variable's bounds). */
  function setVariableLimits(row: ParamRow, pair: Limits) {
    const name = row.path.slice(5);
    const stored = served.find((r) => r.path === row.path);
    varEdits = !stored
      ? new Map(varEdits).set(name, { ...varEdits.get(name)!, min: pair[0], max: pair[1] })
      : put(varEdits, name, { value: stored.value, min: pair[0], max: pair[1] },
            pair[0] === (Number.isFinite(stored.lo) ? stored.lo : null)
            && pair[1] === (Number.isFinite(stored.hi) ? stored.hi : null), sent?.vars);
  }

  /** The `variables` arm as Apply sends it. A declared variable whose limits
   *  change is declared again at the value this Apply leaves it at, the
   *  pending one where it is typed, so the new limits are checked against
   *  that, else the stored one as it stands now: the value taken when the
   *  limit was typed is stale once a run or a checkout has moved it. */
  function variablesBody(): Record<string, VariableSpec | null> {
    return Object.fromEntries([...varEdits].map(([name, spec]) => {
      const stored = served.find((r) => r.path === `vars.${name}`);
      if (!spec || !stored) return [name, spec];
      const typed = edits.get(`vars.${name}`);
      const moved = typed !== undefined && typed.trim() !== "" && Number.isFinite(Number(typed));
      return [name, { ...spec, value: moved ? Number(typed) : stored.value }];
    }));
  }

  function restraintOf(path: string): Restraint {
    return restraintEdits.has(path) ? restraintEdits.get(path)! : restraintsOf.get(path) ?? null;
  }

  function setRestraint(path: string, next: Restraint) {
    const stored = restraintsOf.get(path) ?? null;
    const same = (next === null && stored === null) || (next && stored
      && next.target === stored.target && next.sigma === stored.sigma);
    restraintEdits = put(restraintEdits, path, next, !!same, sent?.restraints);
  }

  function toggleRestrain(row: ParamRow, on: boolean) {
    // what a box refused was the restraint this replaces; a limit's is read again
    if (editor) editor.error = "";
    if (!on) return setRestraint(row.path, null);
    const target = Number(row.value.toPrecision(4));
    const sigma = row.esd && row.esd > 0 ? Number(row.esd.toPrecision(2))
      : Number((Math.abs(row.value) * 0.05 || 0.01).toPrecision(2));
    setRestraint(row.path, { target, sigma });
  }

  /** Mouse-down inside the popover keeps focus in the editor, so pressing a
   *  button, or Restrain by its box or its word, never commits first; its own
   *  fields still take focus. The click that follows still ticks the box. */
  function popoverDown(event: MouseEvent) {
    const target = event.target as HTMLElement;
    if (target instanceof HTMLInputElement && target.type !== "checkbox") return;
    event.preventDefault();
  }

  function popoverKey(event: KeyboardEvent) {
    // on a button, Enter presses it
    if (event.key === "Enter" && !(event.target as HTMLElement).closest("button")) {
      event.preventDefault();
      closeEditor(true);
    } else if (event.key === "Escape") {
      event.preventDefault();
      closeEditor(false);
    }
  }

  /** The focus left a box for something outside the editor: a click
   *  elsewhere keeps what is typed, as it does from the value itself. Going
   *  to another window is no click elsewhere. */
  function popoverLeft(event: FocusEvent) {
    const from = event.target as HTMLElement, to = event.relatedTarget as Node | null;
    if (document.activeElement === from || (from as HTMLInputElement).disabled) return;
    if (to && (to === editorInput || (event.currentTarget as HTMLElement).contains(to))) return;
    closeEditor(true);
  }
</script>

{#snippet number(parts: NumParts, s: Slots | undefined, edited: boolean)}
  <span class="int" style:width="{s?.int ?? 1}ch">{parts.int}</span><span class="pt"
    >{parts.frac || parts.tail ? "." : (s?.frac ? " " : "")}</span><span class="frac"
    style:width="{s?.frac ?? 0}ch">{parts.frac}<span class="tail">{parts.tail}</span></span
  >{#if s?.exp}<span class="exp" class:edited style:width="{s.exp}ch"
    >{#if parts.exp !== null}×10<sup>{expText(parts.exp)}</sup>{/if}</span>{/if}
{/snippet}

{#snippet value(row: ParamRow, column: string, sci: boolean)}
  {@const shown = partsFor(row, sci)}
  {@const cue = limitCue(row)}
  {#if editable(row) && !busy}
    <button class="ink" class:edited={shown.edited} class:bad={shown.bad !== ""}
      class:picked={picked.has(row.path)} class:open={editor?.keys.includes(row.path)}
      class:cue-lo={cue === "lo"} class:cue-hi={cue === "hi"} class:ref={refs.has(row.path)}
      data-path={row.path}
      title={shown.bad || (cue ? (cue === "lo" ? "At or near its lower limit" : "At or near its upper limit") : "Edit this value")}
      onmousedown={(e) => valueDown(e, row, column)}
      onclick={(e) => valueClick(e, row, column)}
      >{@render number(shown.parts, slots.get(column), shown.edited)}</button>
  {:else}
    <span class="ink fixed" class:ref={refs.has(row.path)} data-path={row.path}
      >{@render number(shown.parts, slots.get(column), false)}</span>
  {/if}
{/snippet}

{#snippet box(row: ParamRow, column: string)}
  {#if padlocked(row)}
    <button class="lock" class:on={isHeld(row)} aria-pressed={isHeld(row)}
      disabled={busy}
      onclick={() => toggleHold(row.path, isHeld(row), row.held)} title={isHeld(row) ? "Let a plan free this parameter" : "Keep this parameter fixed, whatever a plan frees"}
      ><Padlock on={isHeld(row)} /><span class="sr">{isHeld(row) ? "release" : "hold"}</span></button>
  {:else if row.refinable || row.vary}
    <input type="checkbox" class="vary" checked={varyOf(row, varyEdits)} disabled={busy}
      aria-label="refine"
      onmousedown={(e) => boxDown(e, row, column)}
      onclick={(e) => boxClick(e, row, column)}
      title={varyOf(row, varyEdits) ? "Stop refining this parameter" : "Refine this parameter"} />
  {:else}
    <!-- no checkbox: a control that errors on click is worse than an absent
         one, and the mark says which reason holds it (WP-1214) -->
    {@render heldMark(row)}
  {/if}
{/snippet}

<!-- the box over several rows: a group's, a matrix's, an atom table column's.
     It acts on the rows that show a box. Where every row wears the padlock the
     head wears it too, and pressing it acts on them all, as a row's does -->
{#snippet headBox(members: ParamRow[], name: string, all: string, boxes = boxed(members))}
  {#if boxes.length}
    {@const state = triState(boxes.map((r) => varyOf(r, varyEdits)))}
    <input type="checkbox" class="vary" checked={state === true} disabled={busy}
      aria-label="refine {name}" use:indeterminate={state}
      onclick={(e) => setVary(boxes, (e.currentTarget as HTMLInputElement).checked)}
      title={state === true ? `Stop refining ${all}` : `Refine ${all}`} />
  {:else if members.length}
    {@const on = members.every((r) => isHeld(r))}
    <button class="lock" class:on aria-pressed={on} disabled={busy}
      onclick={() => toggleHolds(members, on)}
      title={on ? `Let a plan free ${all}` : `Keep ${all} fixed, whatever a plan frees`}
      ><Padlock {on} /><span class="sr">{on ? "release" : "hold"} {name}</span></button>
  {/if}
{/snippet}

{#snippet heldMark(row: ParamRow)}
  <span class="mark muted">
    <Help text={row.held_because} title="This row is held"
      label="why this row is held"><HeldMark {row} /></Help>
  </span>
{/snippet}

{#snippet followedBy(path: string)}
  {#if readers.get(path)?.length}
    <div class="pp muted">Followed by {readers.get(path)!.map(describe).join(", ")}</div>
  {/if}
{/snippet}

{#snippet addVariable()}
  <!-- the user variables' own line (the maintainer, 2026-11-08): a value of
       the user's own, which a formula or a tie can read -->
  {#if addVar}
    <div class="addvar">
      <input id="new-var-name" class="vi mono" aria-label="variable name" placeholder="name"
        autocomplete="off" spellcheck="false" bind:value={addVar.name}
        onkeydown={(e) => { if (e.key === "Enter") confirmAddVariable(); else if (e.key === "Escape") addVar = null; }}
        title="Name the variable, for use in formulas" />
      <input class="vi mono" aria-label="variable value" placeholder="value" bind:value={addVar.value}
        onkeydown={(e) => { if (e.key === "Enter") confirmAddVariable(); else if (e.key === "Escape") addVar = null; }}
        title={tip("Set its starting value", "enter")} />
      <button class="ghost" onclick={confirmAddVariable} title={tip("Add the variable", "enter")}>Add</button>
      <button class="ghost" onclick={() => (addVar = null)} title={tip("Add nothing", "close")}>Cancel</button>
      {#if addVar.error}<span class="bad">{addVar.error}</span>{/if}
    </div>
  {:else}
    <div class="addvar">
      <button class="link" disabled={busy} onclick={openAddVariable}
        title="Add a variable of your own that parameters can follow">Add user variable</button>
    </div>
  {/if}
{/snippet}

{#snippet dots()}
  <svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="3.5" cy="8" r="1" /><circle cx="8" cy="8" r="1" /><circle cx="12.5" cy="8" r="1" /></svg>
{/snippet}

{#snippet down()}
  <svg class="caret" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 4.5l3 3 3-3" /></svg>
{/snippet}

{#snippet rowLine(l: Line, top: boolean, sci = true)}
  {@const row = l.row}
  <div class="row" class:top class:held={!row.refinable && !row.vary} data-row={row.path}>
    <span class="label">
      <Help for={paramKey((l.as ?? row).help_key)}>{l.label}</Help>
    </span>
    <span class="slot">{@render box(row, "r")}</span>
    <span class="vc">{@render value(row, l.column, sci)}<span class="unit muted">{unitOf(l.as ?? row) || l.note || ""}</span></span>
    {#if row.path.startsWith("vars.") && readers.get(row.path)?.length}
      <span class="why">used by {readers.get(row.path)!.length}</span>
    {/if}
  </div>
{/snippet}

{#snippet groupBlock(g: Group)}
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <div class="head" data-group={g.key}
    oncontextmenu={g.component ? (e) => componentMenu(e, g.component!) : undefined}>
    <button class="pick ht" aria-expanded={g.lines.length || g.fold ? isOpen(g.key) : undefined}
      onclick={() => toggleOpen(g.key)} title={isOpen(g.key) ? "Fold this group" : "Unfold this group"}>
      <span class="chev" class:down={isOpen(g.key)} aria-hidden="true">›</span>{g.title}
    </button>
    <span class="slot">{@render headBox(g.members, `the ${g.title.toLowerCase()} group`, "the whole group")}</span>
    <span class="muted hs">{g.summary ?? (g.members.length ? freeIn(g.members) : "")}</span>
    {#if g.component}
      {@const component = g.component}
      <button class="ib more" aria-label="{g.title} actions" aria-haspopup="menu"
        aria-expanded={menu?.kind === "component" && menu.component.index === component.index}
        title="Delete this peak"
        onclick={(e) => toggleMenu({ kind: "component", component, at: below(e.currentTarget, true),
          anchor: e.currentTarget })}>{@render dots()}</button>
    {/if}
  </div>
  {#if isOpen(g.key)}
    {#each g.lines as l (l.key)}{@render rowLine(l, false)}{/each}
    {#if g.fold}
      <button class="pick fold" aria-expanded={unfolded.has(g.key)} onclick={() => toggleFold(g.key)}
        title={unfolded.has(g.key) ? "Fold these rows" : "Unfold these rows"}>
        <span class="chev" class:down={unfolded.has(g.key)} aria-hidden="true">›</span>{g.fold.text}
      </button>
      {#if unfolded.has(g.key)}
        {#each g.fold.lines as l (l.key)}{@render rowLine(l, false)}{/each}
      {/if}
    {/if}
  {/if}
{/snippet}

<!-- an atom's label or species: a tinted cell that opens the panel's editor,
     as its numbers are (the maintainer, 2026-12-19) -->
{#snippet nameCell(atom: AtomRow, field: NameField)}
  {@const key = `${atom.path}.${field}`}
  {@const typed = nameEdits.get(atom.path)?.[field]}
  {@const bad = nameRefused?.where === key ? nameRefused.why : ""}
  {#if busy}
    <span class="ink name fixed" data-path={key}>{typed ?? atom[field]}</span>
  {:else}
    <button class="ink name" class:edited={typed !== undefined} class:bad={bad !== ""}
      class:open={editor?.keys.includes(key)} data-path={key} title={bad || `Change the ${field}`}
      onclick={(e) => { picked = new Set(); openEditor(e.currentTarget, [key]); }}
      >{typed ?? atom[field]}</button>
  {/if}
{/snippet}

{#snippet cellBox(atom: AtomRow, dof: ParamRow | null, column: string)}
  {#if dof && !atomHeld(atom) && !boxedDofs(atom, [dof]).length}
    <!-- one direction held on its own, or by the mode, while the atom is not -->
    {#if dof.mode_fixed}{@render heldMark(dof)}{:else}{@render box(dof, column)}{/if}
  {:else if dof && !atomHeld(atom)}
    <input type="checkbox" class="vary" checked={varyOf(dof, varyEdits)} disabled={busy}
      aria-label="refine {atom.label} position"
      onmousedown={(e) => boxDown(e, dof, column)}
      onclick={(e) => boxClick(e, dof, column)}
      title={varyOf(dof, varyEdits) ? "Stop refining this position" : "Refine this position"} />
  {/if}
{/snippet}

{#snippet atomTable(item: { key: string; phase: number; atoms: AtomRow[] })}
  {@const allDofs = item.atoms.flatMap((a) => boxedDofs(a))}
  {@const occs = item.atoms.map((a) => a.occ).filter((r): r is ParamRow => !!r && (r.refinable || r.vary))}
  {@const bisos = item.atoms.map((a) => a.biso).filter((r): r is ParamRow => !!r && (r.refinable || r.vary))}
  <div class="atomsw">
    <table class="atomtab">
      <!-- two header rows, as a table with grouped heads sets them: the
           group's head and its box span the three axes above, and every
           column's own head sits on the lower row, so x, y and z each name
           their column (the maintainer, 2026-12-17) -->
      <thead>
        <tr class="group">
          <th class="aname"></th>
          <th></th>
          <th></th>
          <th class="lk"></th>
          <th colspan="3"><span class="thc">
            <span class="slot">{@render headBox(allDofs, "every position", "every position", allDofs)}</span>Position
          </span></th>
          <th></th>
          <th></th>
        </tr>
        <tr>
          <th class="aname">Atom</th>
          <th>Species</th>
          <th>Wyckoff</th>
          <th class="lk" aria-label="hold"></th>
          {#each AXES as axis (axis)}
            <th class="axis"><span class="thc"><span class="slot"></span>{axis}</span></th>
          {/each}
          <th><span class="thc">
            <span class="slot">{@render headBox(occs, "every occupancy", "every occupancy")}</span>Occ
          </span></th>
          <th><span class="thc">
            <span class="slot">{@render headBox(bisos, "every Biso", "every Biso")}</span>Biso Å²
          </span></th>
        </tr>
      </thead>
      <tbody>
        {#each item.atoms as atom (atom.key)}
          <tr data-atom={atom.path} tabindex="-1" class:sel={selectedAtom === atom.path}
            aria-selected={selectedAtom === atom.path}
            onclick={(e) => selectAtom(e, atom.path)}
            onkeydown={(e) => atomKey(e, item.phase, atom.index, atom.label)}
            onfocusout={(e) => atomLeft(e, atom.path)}
            oncontextmenu={(e) => atomMenu(e, item.phase, atom.index)}>
            <!-- the row's menu, as a Start row's and a phase band's ⋯: shown
                 on hover, on selection and while open, in the gutter where a
                 group's chevron hangs, so it costs the table no width; right-
                 click and Control-click open the same menu (the maintainer's
                 question of 2026-12-17) -->
            <td class="aname"><button class="ib more" aria-label="{atom.label} actions" aria-haspopup="menu"
                aria-expanded={menu?.kind === "atom" && menu.phase === item.phase && menu.atom === atom.index}
                title="Anisotropic ADPs, delete"
                onclick={(e) => toggleMenu({ kind: "atom", phase: item.phase, atom: atom.index,
                  at: below(e.currentTarget), anchor: e.currentTarget })}>{@render dots()}</button>{@render nameCell(atom, "label")}</td>
            <td>{@render nameCell(atom, "species")}</td>
            <td class="site" title={atom.siteSymmetry ? `site symmetry ${atom.siteSymmetry}` : null}>{atom.wyckoff}</td>
            <td class="lk">
              {#if atom.dofs.length}
                <button class="lock" class:on={atomHeld(atom)} aria-pressed={atomHeld(atom)}
                  disabled={busy}
                  title={atomHeld(atom) ? `release ${atom.label}'s position` : `hold ${atom.label}'s position`}
                  onclick={() => toggleHold(atomGlob(atom), atomHeld(atom),
                    atom.dofs.length > 0 && atom.dofs.every((d) => d.held))}
                  ><Padlock on={atomHeld(atom)} /></button>
              {/if}
            </td>
            {#each AXES as axis (axis)}
              {@const cell = atom[axis]}
              <td class="v pos" class:faint={atomHeld(atom)}><span class="cv">
                <span class="slot">{@render cellBox(atom, cell.dof, `${item.key}:${axis}`)}</span>
                {#if cell.row}{@render value(cell.row, `${item.key}:${axis}`, false)}{/if}
              </span></td>
            {/each}
            <td class="v"><span class="cv">
              <span class="slot">{#if atom.occ}{@render box(atom.occ, `${item.key}:occ`)}{/if}</span>
              {#if atom.occ}{@render value(atom.occ, `${item.key}:occ`, false)}{/if}
            </span></td>
            <td class="v"><span class="cv">
              <span class="slot">{#if atom.biso}{@render box(atom.biso, `${item.key}:biso`)}{/if}</span>
              {#if atom.biso}{@render value(atom.biso, `${item.key}:biso`, false)}{/if}
            </span></td>
          </tr>
          {#if atom.adp}
            {@const adp = atom.adp}
            {@const tensor = adpRows(atom)}
            {@const foldKey = `${atom.path}.adp`}
            {@const shown = isOpen(foldKey)}
            <!-- an anisotropic atom's U^ij is a child of its atom (the
                 maintainer, 2026-12-19): its head is a group's head, once
                 indented, with the chevron in the gutter, the box that
                 frees every element the site allows, and the free count. The matrix opens beside it (WP-2214
                 row 130), its rows and columns under x, y and z. The upper
                 triangle only, since U is symmetric by definition. Each
                 element is named, a free one carries its number and a tied
                 one names what it equals (the maintainer's rulings of
                 2026-12-17). Brackets set the six as one matrix; one element
                 at a time is the matrix's own menu -->
            {#each shown ? MATRIX : MATRIX.slice(0, 1) as line, r (r)}
              <tr class="uij" data-adp={r === 0 ? atom.path : undefined}
                oncontextmenu={(e) => adpMenu(e, item.phase, atom.index, atom.path)}>
                <td class="aname">{#if r === 0}<button class="ib more" aria-label="{atom.label} Uij actions"
                    aria-haspopup="menu"
                    aria-expanded={menu?.kind === "adp" && menu.path === atom.path}
                    title="Refine one element at a time"
                    onclick={(e) => toggleMenu({ kind: "adp", phase: item.phase, atom: atom.index,
                      path: atom.path, at: below(e.currentTarget), anchor: e.currentTarget })}
                    >{@render dots()}</button><button class="pick ut" aria-expanded={shown}
                    aria-label="{atom.label} Uij" onclick={() => toggleOpen(foldKey)}
                    title={shown ? "Fold the six Uij" : "Show the six Uij"}><span class="chev"
                    class:down={shown} aria-hidden="true">›</span><span>U<sub>ij</sub></span></button>{/if}</td>
                <td colspan="3">{#if r === 0}<span class="cv">{@render headBox(tensor, `${atom.label}'s whole Uij`, "all of this Uij")}<span
                  class="muted">{freeIn(adp.dofs)}</span></span>{/if}</td>
                {#if shown}
                  {#each line as at, j (j)}
                    <td class="v m" class:top={r === 0} class:end={r === 2} class:open={j === 0}
                      class:shut={j === 2}>{#if at !== null}
                      {@const cell = adp.cells[at]}
                      <span class="cv" data-u={cell.label} data-row={cell.dof?.path}>
                        <span class="ul"><Help for={paramKey(cell.component?.help_key
                          ?? cell.dof?.help_key ?? null)}>{cell.label}</Help></span>
                        {#if cell.dof}{@render value(cell.dof, `${item.key}:u`, false)}
                        {:else if cell.relation}<span class="rel" class:mono={cell.relation === "0"}>{cell.relation}</span>
                        {:else if cell.component}{@render value(cell.component, `${item.key}:u`, false)}{/if}
                      </span>
                    {/if}</td>
                  {/each}
                  <!-- the unit stands beside the whole matrix, centred on its
                       three rows (the maintainer, round 3, 2026-12-18) -->
                  {#if r === 0}<td class="uunit" rowspan="3"><span class="muted">Å²</span></td>{/if}
                  <td></td>
                {:else}
                  <td colspan="5"></td>
                {/if}
              </tr>
            {/each}
          {/if}
        {/each}
      </tbody>
    </table>
  </div>
{/snippet}

<!-- an editor that stayed open on a refusal, with the focus gone elsewhere -->
<svelte:window onkeydown={(e) => {
  if (e.key === "Escape" && editor && document.activeElement === document.body) closeEditor(false);
}} />

<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
<section class="params" class:fxmode={!!editor && formulaOn} onkeydown={panelKey}
  aria-label="parameters">
  <header>
    <div class="qrow">
      <!-- typed in while the rows are still on their way too: `/` puts the
           keyboard here, and a greyed box dropped it, so the next letters ran as
           the window's one-letter keys -->
      <input id="param-filter" placeholder="Filter, for example biso or Ca1"
        bind:value={query} disabled={!rows.length && !loading}
        title={tip("Show only the parameters whose name matches", "filter")} />
      <span class="muted count">{shownFree} free of {matched.size}</span>
      <button class="ib" aria-label="Free or fix" aria-haspopup="menu"
        aria-expanded={menu?.kind === "filter"} disabled={!rows.length}
        title="Free or fix what the filter matches"
        onclick={(e) => toggleMenu({ kind: "filter", at: below(e.currentTarget, true), anchor: e.currentTarget })}
        >{@render dots()}</button>
    </div>
    <!-- a link per band, as the prototype's: a jump asks to move the view -->
    <nav class="jump" aria-label="Go to">
      {#each tree as section (section.key)}
        <button class="link" onclick={() => jumpTo(section.key)} title={`Go to ${section.title}`}>{section.title}</button>
      {/each}
      <!-- the empty User variables band has a heading, so it has a link too
           (the maintainer, round 3, 2026-12-18) -->
      {#if varsBandShown}
        <button class="link" onclick={() => jumpTo("vars")} title="Go to User variables">User variables</button>
      {/if}
    </nav>
  </header>

  {#if fileRefused && fileRefused.message === refusal}<FileRefusal refusal={fileRefused} />
  {:else if error || refusal}<p class="bad">{refusal || error}</p>{/if}

  <div class="scroller" bind:this={scroller} onscroll={scrolled} style:--inkw="{inkWidth + 1}ch">
    {#if structure && !(structure.phases ?? []).length && rows.length}
      <p class="muted pad">No phase yet. <button class="link" disabled={!!structuralWait}
        onclick={() => cifInput?.click()} title="Read a phase from a CIF">Add one from a CIF…</button></p>
    {/if}
    {#if loading && !rows.length}
      <p class="muted pad">Loading the table…</p>
    {:else if !rows.length}
      <p class="muted pad">No parameters. Open a project.</p>
    {:else if !tree.length}
      <p class="muted pad">Nothing matches <span class="mono">{glob}</span>.
        {#each featureHints(query, features) as hint (`${hint.phase} ${hint.feature}`)}
          <button class="link hint" disabled={!hint.on && !!structuralWait} title={hint.on ? "Show its rows"
            : structuralWait || hint.reason || "Switch it on, as the phase's ⋯ menu does"}
            onclick={(e) => followHint(e, hint)}>{hintText(hint)}</button>
        {/each}
        {#each instrumentHints(query, instrumentFeatures, componentsOf(rows)) as hint (hint.glob ?? hint.id)}
          <button class="link hint" disabled={!hint.glob && !!structuralWait} title={hint.glob ? "Show its rows"
            : structuralWait || hint.reason || "Add it, as the instrument's ⋯ menu does"}
            onclick={(e) => followInstrumentHint(e, hint)}>{hint.text}</button>
        {/each}</p>
    {:else}
      {#each tree as section, si (section.key)}
        <span class="anc" data-anchor={section.key}></span>
        <div class="band" class:first={si === 0} data-section={section.key}>
          <!-- on one baseline (the maintainer, 2026-12-02) -->
          <div class="lead">
            <button class="pick bt" aria-expanded={isOpen(section.key)} onclick={() => toggleOpen(section.key)}
              title="{isOpen(section.key) ? "Fold" : "Unfold"} {section.title}">
              <span class="chev" class:down={isOpen(section.key)} aria-hidden="true">›</span>
              <span class="title">{section.title}</span>
            </button>
            {#if section.kind === "phase" && section.spaceGroup}
              <button class="mbtn sgb" aria-haspopup="dialog" aria-expanded={sgFor === phaseOf(section)}
                aria-label="{section.title} space group, {section.spaceGroup}"
                title={structuralWait || "Change the space group"}
                onclick={() => openSpaceGroup(phaseOf(section))}>
                <span class="run"><SymbolText symbol={section.spaceGroup} />{#if section.system}<span
                  class="muted">{section.system}</span>{/if}</span>{@render down()}</button>
            {/if}
          </div>
          <span class="sp"></span>
          {#if section.kind === "phase" && methodWord(methods[phaseOf(section)])}
            {@const phase = phaseOf(section)}
            <button class="mbtn method" aria-haspopup="menu"
              aria-expanded={menu?.kind === "method" && menu.phase === phase}
              aria-label="{section.title} method, {methodWord(methods[phase])}"
              title="Fit this phase by Rietveld or Pawley"
              onclick={(e) => toggleMenu({ kind: "method", phase,
                at: below(e.currentTarget, true), anchor: e.currentTarget })}>
              {methodWord(methods[phase])}{@render down()}</button>
          {/if}
          <span class="muted nfree">{freeCount(section)} free</span>
          {#if section.kind === "phase"}
            <button class="ib" aria-label="{section.title} actions" aria-haspopup="menu"
              aria-expanded={menu?.kind === "phase" && menu.phase === phaseOf(section)}
              data-more
              title="Rename, add an atom or a correction, replace from a CIF"
              onclick={(e) => toggleMenu({ kind: "phase", phase: phaseOf(section),
                at: below(e.currentTarget, true), anchor: e.currentTarget })}>{@render dots()}</button>
          {:else if section.kind === "instrument"}
            <button class="ib" aria-label="Instrument actions" aria-haspopup="menu"
              aria-expanded={menu?.kind === "instrument"} data-more
              title="Source and geometry, surface roughness, add a peak"
              onclick={(e) => toggleMenu({ kind: "instrument", at: below(e.currentTarget, true),
                anchor: e.currentTarget })}>{@render dots()}</button>
          {:else}
            <!-- the ⋯'s slot, kept so every band's count sits in one column -->
            <span class="ibslot" aria-hidden="true"></span>
          {/if}
        </div>
        {#if isOpen(section.key)}
          {#each section.items as item (item.key)}
            {#if item.kind === "row"}{@render rowLine(item, true)}
            {:else if item.kind === "group"}{@render groupBlock(item)}
            {:else}{@render atomTable(item)}{/if}
          {/each}
          {#if section.kind === "variables"}{@render addVariable()}{/if}
        {/if}
      {/each}
      {#if varsBandShown}
        <span class="anc" data-anchor="vars"></span>
        <div class="band" data-section="vars">
          <span class="bt"><span class="run"><span class="title">User variables</span></span></span>
        </div>
        {@render addVariable()}
      {/if}
    {/if}
  </div>
</section>

{#if menu}
  <Menu at={menu.at} label={menu.kind === "filter" ? "Free or fix" : menu.kind === "phase" ? "Phase"
    : menu.kind === "method" ? "Method"
    : menu.kind === "instrument" ? "Instrument"
    : menu.kind === "component" ? menu.component.title : "Atom"}
    anchor={menu.anchor} items={menuItems} onchoose={chooseMenu} onclose={() => (menu = null)} />
{/if}

{#if instrumentOpen}
  <Instrument {rows} {anodes} {corpus} {busy} {say} onlanded={landed} ondropped={dropPending}
    onclose={() => (instrumentOpen = false)} />
{/if}

{#if ask}
  <Ask at={ask.at} label={ask.label} fields={ask.fields} submit={ask.submit}
    onsubmit={ask.send} onclose={() => (ask = null)} />
{/if}

{#if sgFor !== null && structure?.phases?.[sgFor]}
  <SpaceGroup phase={sgFor} name={structure.phases[sgFor].name}
    current={structure.phases[sgFor].space_group} {say}
    onchanged={() => void landed()} onclose={() => (sgFor = null)} />
{/if}

<input type="file" accept=".cif" class="filepick" bind:this={cifInput} onchange={replaceFromCif}
  tabindex="-1" aria-hidden="true" title="Replace the phase with one from a CIF" />

{#if editor}
  <input class="editor" class:mono={!nameOpen} class:fx={formulaOn} bind:this={editorInput} bind:value={editorText}
    placeholder={editor.keys.length > 1 ? "Mixed" : ""}
    style:left="{Math.max(8, Math.min(editor.left, window.innerWidth - editorWidth - 8))}px"
    style:top="{editor.top}px"
    style:width="{editorWidth}px"
    style:height="{editor.height}px"
    onkeydown={editorKey} onblur={editorBlur} oninput={editorInputEvent}
    onkeyup={editorMoved} onclick={editorMoved} autocomplete="off" spellcheck="false"
    aria-label={nameOpen ? NAME.exec(editor.keys[0])![2] : "value"}
    title={tip("Type a value, or = and a formula", "enter")} />
  <!-- an atom's name has no settings, so its popover holds a refusal alone -->
  {#if !nameOpen || editor.error}
  <!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
  <div id="value-popover" class="popover-panel" class:wide={formulaOn && nameEntries.length > 0}
    role="group" aria-label="value settings"
    bind:offsetWidth={popWidth}
    bind:offsetHeight={popHeight}
    style:left="{Math.max(8, Math.min(editor.left, window.innerWidth - popWidth - 8))}px"
    style:top={editor.below ? `${editor.top + editor.height + 4}px` : null}
    style:bottom={editor.below ? null : `${window.innerHeight - editor.top + 4}px`}
    onmousedown={popoverDown} onkeydown={popoverKey} onfocusout={popoverLeft}>
    {#if editor.keys.length > 1}
      <div class="pp"><span class="muted">{editor.keys.length} values</span><span class="grow"></span>
        <button class="ghost" title="Make these values equal. The first in table order stays free. The others follow it."
          onclick={makeEqual}>Make equal</button></div>
    {:else if editRow}
      {#if canFormula}
        <div class="pp">
          <span class="pl">Formula</span>
          <button class="ib fxb" class:on={formulaOn} aria-pressed={formulaOn}
            aria-keyshortcuts="="
            aria-label={formulaOn ? "Back to a plain value" : userTied ? "Edit as a formula" : "Use a formula"}
            title={formulaOn ? "Back to a plain value" : "Use a formula. Or type = in the value."}
            onclick={toggleFormula}>=</button>
          {#if userTied}
            <span class="grow"></span>
            <button class="ghost" onclick={() => untieRow(editRow!.path)}
              title="Remove the formula and keep the value">Untie</button>
          {/if}
        </div>
      {/if}
      {#if formulaOn && nameEntries.length}
        <!-- the name list (round 10b): arrows move, Tab or Enter inserts -->
        <div id="formula-names" class="names" role="listbox" aria-label="Names">
          {#each nameEntries as entry, i (entry.insert)}
            <!-- svelte-ignore a11y_click_events_have_key_events -->
            <div class="name" class:on={i === nameAt} role="option" aria-selected={i === nameAt}
              tabindex="-1" title={entry.insert.replace(/\($/, "( )")}
              onmousedown={(e) => { e.preventDefault(); putName(entry.insert); }}>
              <span class="mono nm">{entry.insert.replace(/\($/, "( )")}</span>
              <span class="what">{entry.what}</span>
              <span class="mono hint">{hintValue(entry.value)}</span>
            </div>
          {/each}
          <!-- every name at no height: the columns, and so the popover, take
               the width the whole list needs, never the width of what the
               typing has left (the maintainer, round 3, 2026-12-18) -->
          {#each allNames as entry (entry.insert)}
            <div class="sizer" aria-hidden="true"><span class="mono">{entry.insert.replace(/\($/, "( )")}</span><span
              >{entry.what}</span><span class="mono">{hintValue(entry.value)}</span></div>
          {/each}
        </div>
      {/if}
      {#if editRow.path.startsWith("vars.")}
        {#if !formulaOn}
          {@const pair = variableLimits(editRow)}
          <div class="pp">
            <span class="pl">Limits</span>
            <input class="vi mono" aria-label="lower limit" placeholder="none" value={pair[0] ?? ""}
              data-box="lo" onchange={takeBoxes}
              title="Never let the value go below this" />
            <span class="muted">to</span>
            <input class="vi mono" aria-label="upper limit" placeholder="none" value={pair[1] ?? ""}
              data-box="hi" onchange={takeBoxes}
              title="Never let the value go above this" />
          </div>
          {@render followedBy(editRow.path)}
        {/if}
        <div class="pp">
          <span class="pl muted">User variable</span>
          <span class="grow"></span>
          <button class="ghost" onclick={() => removeVariable(editRow!.path)}
            title="Delete the variable. What followed it keeps its value.">Delete variable</button>
        </div>
      {:else if formulaOn}
        <!-- the formula's rule in short sentences, with examples built from
             the phase's own atoms (the maintainer read "a straight sum" as
             barring 2 × another Biso, 2026-12-17) -->
        {@const examples = formulaExamples(editRow.path, names)}
        <div class="pp muted fxhint">{#if examples}<span>A linear formula may name parameters, such as
          {#each examples as example, i (example)}{#if i}{i === examples.length - 1 ? " or " : ", "}{/if}<span
          class="mono">{example}</span>{/each}.</span>{:else}<span>A
          linear formula may name parameters.</span>{/if} <span>Any other formula may name user variables only.</span></div>
      {:else if hasLimits}
        {@const pair = limitsOf(editRow)}
        {@const restraint = restraintOf(editRow.path)}
        <div class="pp">
          <span class="pl">Limits</span>
          <input class="vi mono" aria-label="lower limit" placeholder="none" value={pair[0] ?? ""}
            data-box="lo" onchange={takeBoxes}
            title="Never let the value go below this" />
          <span class="muted">to</span>
          <input class="vi mono" aria-label="upper limit" placeholder="none" value={pair[1] ?? ""}
            data-box="hi" onchange={takeBoxes}
            title="Never let the value go above this" />
          <span class="unit muted">{unitOf(editRow)}</span>
        </div>
        <div class="pp">
          <label class="pl"><input type="checkbox" class="vary" checked={restraint !== null}
            onchange={(e) => toggleRestrain(editRow!, (e.currentTarget as HTMLInputElement).checked)} title={restraint === null ? "Pull the value towards a target as it refines" : "Remove the restraint"}
            />Restrain</label>
          <input class="vi mono" aria-label="restraint target" disabled={restraint === null}
            value={restraint?.target ?? ""}
            data-box="target" onchange={takeBoxes}
            title="Set the value the restraint pulls towards" />
          <span class="muted">±</span>
          <input class="vi mono" aria-label="restraint sigma" disabled={restraint === null}
            value={restraint?.sigma ?? ""}
            data-box="sigma" onchange={takeBoxes}
            title="Set how far from the target the value may sit. Smaller pulls harder." />
        </div>
        {@render followedBy(editRow.path)}
      {:else}
        <div class="pp muted">{editRow.tie?.user ? "This value follows a formula."
          : editRow.tie ? "This value follows its site's position." : "No limits are stored for this value."}</div>
      {/if}
    {/if}
    {#if editor.error}<div class="pp bad" role="alert"><span>{editor.error}
      {#if editor.offer?.kind === "create"}{@const name = editor.offer.name}<button class="link"
        onclick={() => createOffered(name)} title={`Add ${name} to your variables`}>Create {name}</button>{/if}
      {#if editor.offer?.kind === "make"}{@const path = editor.offer.path}<button class="link"
        onclick={() => makeOffered(path)} title="Give this parameter a name a formula can use">Make {formulaName(path, names)} a user variable</button>{/if}
    </span></div>{/if}
  </div>
  {/if}
{/if}

<style>
  .params {
    display: flex;
    flex-direction: column;
    min-height: 0;
    flex: 1 1 auto;
    /* the prototype's geometry at its default density: a label column that
       ends at --L for every row, a 26 px box column, 32 px rows. A row's
       --pad is its indent: top-level rows and group names sit at 26 px with
       the chevrons in the gutter, a group's rows once further in */
    --L: calc(26px + 12.5em);
    --box-w: 26px;
    --pad: 44px;
  }

  header {
    padding: 8px 12px 4px;
  }

  .qrow {
    display: flex;
    gap: 10px;
    align-items: center;
  }

  .qrow input {
    flex: 1 1 auto;
    min-width: 0;
    height: 32px;
    box-sizing: border-box;
    padding: 0 10px;
    border: 1px solid var(--line-strong);
    border-radius: 8px;
    background: var(--panel);
    color: var(--fg);
    font-size: var(--text);
  }

  .count {
    white-space: nowrap;
  }

  /* the links row: a word per band, each a jump to it */
  .jump {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 14px;
    min-height: 26px;
    margin-top: 4px;
    padding-top: 3px;
    box-sizing: border-box;
  }

  .scroller {
    flex: 1 1 auto;
    overflow: auto;
    min-height: 120px;
    padding-bottom: 12px;
  }

  .anc {
    display: block;
    height: 0;
  }

  .pad {
    padding: 10px;
  }

  /* the offers after an empty filter stand as far apart as the band links */
  .pad .hint {
    margin-right: 14px;
  }

  .bad {
    color: var(--bad);
    padding: 0 8px;
    margin: 2px 0;
  }

  /* a phase band: where the next phase starts, findable at a glance */
  .band {
    position: sticky;
    top: 0;
    z-index: 2;
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 44px;
    margin-top: 14px;
    padding: 0 12px 0 0;
    border-top: 2px solid var(--line-strong);
    background: var(--hover);
  }

  .band.first {
    margin-top: 0;
  }

  .lead {
    display: flex;
    align-items: baseline;
    min-width: 0;
  }

  .bt {
    display: flex;
    align-items: center;
    gap: 8px;
    flex: 0 1 auto;
    min-width: 0;
    min-height: 42px;
    padding-left: 8px;
    font-size: var(--text-band);
    font-weight: 600;
  }

  .bt .chev {
    color: var(--fg);
  }

  /* the whole band folds the section: the fold button's box covers it, and
     the band's other buttons stand on top */
  .bt::after {
    content: "";
    position: absolute;
    inset: 0;
  }

  .band button:not(.bt) {
    position: relative;
    z-index: 1;
  }

  .band .mbtn {
    flex: none;
    white-space: nowrap;
  }

  .band .mbtn .caret {
    flex: none;
    width: 12px;
    height: 12px;
    fill: none;
    stroke: var(--muted);
    stroke-width: 1.4;
  }

  /* the space group and the crystal system after the name, at the words' size,
     one step of space between them (WP-2246 § Rulings) */
  /* short of room, the crystal system gives way first and the name after it,
     each cut with an ellipsis: they were drawn one over the other (WP-2410) */
  .band .sgb {
    flex: 0 1000 auto;
    min-width: 9ch;
  }

  .sgb .run,
  .bt .title {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .sgb .muted {
    margin-left: var(--s3);
    color: color-mix(in srgb, var(--fg) 82%, var(--muted));
  }

  .nfree {
    white-space: nowrap;
    color: color-mix(in srgb, var(--fg) 82%, var(--muted));
  }

  .band .sp {
    flex: 1 1 0;
  }

  .ibslot {
    flex: none;
    width: 28px;
  }

  /* the file picker Replace from CIF… opens: never drawn */
  .filepick {
    display: none;
  }

  .chev {
    display: inline-block;
    width: 12px;
    color: var(--muted);
    transition: transform 0.1s;
  }

  .chev.down {
    transform: rotate(90deg);
  }

  .row,
  .head {
    display: grid;
    grid-template-columns: calc(var(--L) - var(--pad)) var(--box-w) max-content minmax(0, 1fr);
    align-items: center;
    min-height: var(--row-h);
    padding: 0 12px 0 var(--pad);
  }

  .row.top {
    --pad: 26px;
  }

  /* overflow is wrap, never truncation (WP-1034): a long name takes a second
     line and its row grows, which a reader expects of a name */
  .row .label {
    padding-block: 3px;
    overflow-wrap: anywhere;
    min-width: 0;
  }

  .row.held .label {
    color: var(--muted);
  }

  /* a gap and a rule above each group: grouping B (2026-11-07). The name sits
     at 26 px, its chevron hanging in the gutter before it */
  .head {
    --pad: 8px;
    margin-top: 10px;
    border-top: 1px solid var(--line);
  }

  .ht {
    display: flex;
    align-items: center;
    gap: 6px;
    min-height: var(--row-h);
    font-weight: 600;
  }

  .hs {
    padding-left: 4px;
  }

  .fold {
    display: flex;
    align-items: center;
    gap: 6px;
    width: 100%;
    min-height: var(--row-h);
    padding-left: 26px;
    color: var(--muted);
  }

  .slot {
    display: inline-flex;
    width: 18px;
    height: 18px;
    align-items: center;
    justify-content: center;
    flex: 0 0 18px;
  }

  .vc {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }

  /* a unit is quieter than the number it qualifies; it is the value box's
     size, the words' (WP-2253), so the colour carries the difference */
  .unit {
    color: var(--muted);
    white-space: nowrap;
  }

  /* an editable number is tinted (second review, 2026-11-07), the whole box
     the click target; a fixed one is bare and faint */
  .ink {
    display: inline-flex;
    align-items: baseline;
    min-width: var(--inkw);
    /* a button: next.css's 30 px control height is not a value box's */
    height: auto;
    box-sizing: border-box;
    padding: 1px 4px;
    border: 1px solid transparent;
    border-radius: 4px;
    line-height: 1.35;
    background: color-mix(in srgb, var(--hover) 55%, var(--panel));
    color: var(--fg);
    font-family: var(--mono-family);
    font-weight: 400;
    white-space: pre;
    text-align: left;
    cursor: text;
    user-select: none;
  }

  /* an atom's label and species, in the words' face, each as wide as its
     column, so the boxes line up as the numbers' do. The tint reaches into
     the columns' gap, so the text keeps its column's left edge and the cells
     cost the table no width. The label's box starts where the row's ⋯ ends */
  .atomtab .ink.name {
    display: flex;
    width: calc(100% + 10px);
    margin: 0 -5px;
    padding: 1px 4px;
    font-family: inherit;
  }

  .atomtab .aname .ink.name {
    width: calc(100% + 7px);
    margin-left: -2px;
    padding-left: 1px;
  }

  .ink.name.fixed {
    color: var(--fg);
  }

  .ink:hover {
    background: var(--hover);
  }

  .ink.fixed {
    background: transparent;
    color: var(--muted);
    cursor: default;
  }

  .ink.edited {
    background: color-mix(in srgb, var(--accent) 12%, var(--panel));
    color: var(--accent-ink, var(--accent));
  }

  .ink.bad {
    color: var(--bad);
    border-color: var(--bad);
  }

  .ink.picked {
    outline: 2px solid var(--accent);
    outline-offset: -1px;
  }

  .ink.open {
    visibility: hidden;
  }

  /* at or near a limit: red text and a 2 px bar on the limit's side
     (round 10b, 2026-11-08) */
  .ink.cue-lo,
  .ink.cue-hi {
    color: var(--bad);
  }

  .ink.cue-lo {
    box-shadow: inset 2px 0 0 var(--bad);
  }

  .ink.cue-hi {
    box-shadow: inset -2px 0 0 var(--bad);
  }

  .int {
    display: inline-block;
    text-align: right;
  }

  .frac {
    display: inline-block;
    text-align: left;
  }

  .tail {
    color: var(--muted);
  }

  .exp {
    display: inline-block;
    padding-left: 0.3ch;
    box-sizing: border-box;
    color: var(--muted);
  }

  /* the exponent at the browser's superscript size, as Interactive sets it;
     a line height of 0 keeps it from opening the row (WP-2253) */
  .exp sup {
    color: var(--fg);
    line-height: 0;
  }

  .exp.edited sup {
    color: var(--accent-ink, var(--accent));
  }

  /* a ticked box is a pale accent tint with an accent tick (round 6, and the
     quiet ticks of 2026-11-07): drawn, since a native box fills itself */
  input.vary {
    appearance: none;
    -webkit-appearance: none;
    display: inline-grid;
    place-content: center;
    flex: none;
    width: 16px;
    height: 16px;
    margin: 0;
    box-sizing: border-box;
    border: 1.5px solid var(--muted);
    border-radius: 4px;
    background: var(--bg);
    cursor: pointer;
  }

  input.vary::before {
    content: "";
    width: 12px;
    height: 12px;
    background: var(--accent-ink);
    -webkit-mask: var(--tick) center / 12px 12px no-repeat;
    mask: var(--tick) center / 12px 12px no-repeat;
    visibility: hidden;
  }

  input.vary:checked,
  input.vary:indeterminate {
    border-color: var(--accent);
    background: color-mix(in srgb, var(--accent) 12%, var(--panel));
  }

  input.vary:checked::before {
    visibility: visible;
  }

  input.vary:indeterminate::before {
    --tick: var(--dash);
    visibility: visible;
  }

  input.vary:disabled {
    opacity: 0.45;
    cursor: default;
  }

  .params,
  .popover-panel {
    --tick: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 12 12'%3E%3Cpath d='M2.5 6.2l2.3 2.3 4.7-5' fill='none' stroke='black' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E");
    --dash: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 12 12'%3E%3Cpath d='M3 6h6' fill='none' stroke='black' stroke-width='1.8' stroke-linecap='round'/%3E%3C/svg%3E");
  }

  .mark {
    display: inline-flex;
    width: 18px;
    justify-content: center;
  }

  /* the padlock has a checkbox cell's geometry, so holding moves no number
     (fourth review, 2026-11-07) */
  .lock {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 22px;
    height: 20px;
    padding: 0;
    border: 1px solid transparent;
    border-radius: 5px;
    background: transparent;
    color: var(--muted);
  }

  .lock:hover:not(:disabled) {
    border-color: var(--line);
  }

  .lock.on {
    color: var(--accent-ink, var(--accent));
  }

  .sr {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip: rect(0 0 0 0);
  }

  .atomsw {
    margin-top: 10px;
    border-top: 1px solid var(--line);
    overflow-x: auto;
  }

  table.atomtab {
    width: 100%;
    border-collapse: collapse;
    white-space: nowrap;
  }

  /* as the panel's opening width measures it (the effect that calls
     `onatomwidth`): the columns at their content, and a movable coordinate
     with room for four decimals and a two-figure esd, 0.3395(12), which a
     powder's esd of 1e-4 to 1e-3 gives. A U^ij, 0.0188(39), is no wider */
  .atomtab:global(.atcontent) {
    width: max-content;
  }

  .atomtab:global(.asfitted) .pos .ink:not(.fixed) .frac {
    min-width: 8ch;
  }

  /* the prototype's table: 32 px rows, 18 px between columns, the header in
     the muted colour at the words' size and weight (WP-2253) */
  .atomtab th,
  .atomtab td {
    height: var(--row-h);
    padding: 0 18px 0 0;
    text-align: left;
    font-weight: 400;
  }

  .atomtab th {
    color: var(--muted);
  }

  .atomtab th:last-child,
  .atomtab td:last-child {
    padding-right: 12px;
  }


  .atomtab .aname {
    position: sticky;
    left: 0;
    z-index: 1;
    padding-right: 13px;
    padding-left: 26px;
    background: var(--bg);
  }

  /* 5 px of the gap is the Species cell's own, so the sticky name cell does
     not cover the left end of its tint */
  .atomtab .aname + * {
    padding-left: 5px;
  }

  /* a selected atom row takes the selection tint the other tables' rows do;
     opaque, since the name cell is sticky over the scrolled ones */
  .atomtab tr[data-atom] {
    outline: none;
  }

  .atomtab tr.sel td {
    background: color-mix(in srgb, var(--accent) 14%, var(--bg));
  }

  /* the U^ij head sits once in from its atom, as a group's rows do from
     their head: the chevron under the atom's name, the name at 44 px */
  .atomtab .ut {
    display: flex;
    align-items: center;
    gap: 6px;
    min-height: var(--row-h);
  }

  /* a tied U^ij element names what it equals, greyed as a held value is */
  .atomtab .rel {
    color: var(--muted);
  }

  /* the atom row's ⋯ hangs in the name's gutter, over the sticky cell's
     own left padding, and shows on hover, on selection, on keyboard focus
     and while its menu is open, by opacity, so its appearing moves nothing.
     The splitter's grip reaches 4 px into the panel, so the button starts
     there and stops 2 px short of the name, and it is no taller than a
     compact row (measured 2026-12-17, WP-2378). At the icon button's 28 px
     its first 4 px were the grip's, it covered the name's first pixel and
     it overhung a compact row by 2 px. 20 px is Apple's macOS minimum; WCAG
     2.2's 24 px (SC 2.5.8) does not fit the gutter, a question for the
     maintainer */
  .atomtab .more {
    position: absolute;
    left: 4px;
    top: 50%;
    min-width: 20px;
    width: 20px;
    height: 24px;
    padding: 0;
    transform: translateY(-50%);
    opacity: 0;
  }

  /* a peak's ⋯ stands under its band's, and shows as an atom's does */
  .head .more {
    grid-column: 4;
    justify-self: end;
    height: 24px;
    opacity: 0;
  }

  .head .more:focus-visible,
  .head .more[aria-expanded="true"] {
    opacity: 1;
  }

  @media (hover: hover) {
    .head:hover .more {
      opacity: 1;
    }
  }

  .atomtab tr.sel .more,
  .atomtab .more:focus-visible,
  .atomtab .more[aria-expanded="true"] {
    opacity: 1;
  }

  /* the matrix's ⋯ sits on its first row and shows while any of its three
     rows is under the pointer */
  @media (hover: hover) {
    .atomtab tr[data-atom]:hover .more,
    .atomtab tr.uij:hover .more,
    .atomtab tr.uij:has(+ tr.uij:hover) .more,
    .atomtab tr.uij:has(+ tr.uij + tr.uij:hover) .more {
      opacity: 1;
    }
  }

  /* the group head's row carries only Position; the columns' own heads sit
     on the row below, x, y and z over their numbers */
  .atomtab thead tr.group th {
    height: auto;
    padding-top: 6px;
  }

  .atomtab td.uunit {
    vertical-align: middle;
  }

  /* an element's name, muted as the table's heads are */
  .atomtab .ul {
    color: var(--muted);
  }

  /* square brackets set the six elements as one matrix (the maintainer asked
     for the tensor to read as one, 2026-12-17). Drawn in the columns'
     padding, so they cost the table no width */
  /* an element's name is a little wider than the box it stands in for, so
     its gap is smaller: the matrix then asks no more width than the
     coordinates above it, and opening one never widens the table */
  .atomtab td.m .cv {
    gap: 4px;
  }

  .atomtab td.m {
    position: relative;
  }

  .atomtab td.m.open::before,
  .atomtab td.m.shut::after {
    content: "";
    position: absolute;
    top: 0;
    bottom: 0;
    width: 4px;
    border: 0 solid var(--line-strong);
    pointer-events: none;
  }

  .atomtab td.m.open::before {
    left: -6px;
    border-left-width: 1px;
  }

  .atomtab td.m.shut::after {
    right: 8px;
    border-right-width: 1px;
  }

  .atomtab td.m.top::before,
  .atomtab td.m.top::after {
    top: 4px;
    border-top-width: 1px;
  }

  .atomtab td.m.end::before,
  .atomtab td.m.end::after {
    bottom: 4px;
    border-bottom-width: 1px;
  }

  .atomtab td.site {
    color: var(--muted);
  }

  /* a cell is a box slot and its number, as a row's are; a header is a box
     slot and its word */
  .atomtab .cv,
  .atomtab .thc {
    display: flex;
    align-items: center;
    gap: 6px;
  }

  .atomtab td.faint .ink {
    color: var(--muted);
  }

  /* a column's boxes take its own numbers' width, never the rows' one width */
  .atomtab .ink {
    min-width: 0;
  }

  .atomtab .lk {
    padding-right: 10px;
  }

  /* the editor floats over its cell, so opening it moves nothing, and is wide
     enough to show the whole number (fourth review, 2026-11-07) */
  .editor {
    position: fixed;
    z-index: 31;
    box-sizing: border-box;
    padding: 1px 4px;
    border: 1px solid var(--accent);
    border-radius: 4px;
    background: var(--bg);
    color: var(--fg);
    outline: none;
  }

  .popover-panel {
    position: fixed;
    z-index: 30;
    min-width: 250px;
    max-width: min(420px, calc(100vw - 16px));
    box-sizing: border-box;
    padding: 6px 8px;
    border: 1px solid var(--line);
    border-radius: 6px;
    background: var(--panel);
    box-shadow: 0 6px 20px color-mix(in srgb, var(--fg) 18%, transparent);
  }

  /* with the name list open the popover takes the width its whole list
     needs, up to 50em (the maintainer, round 3, 2026-12-18: "Can we
     auto-scale the width up to a maximum? Otherwise, the value is very far
     from the name"). The list's longest name, longest words and widest value
     ask 42.2em together on the two-phase example and 48.9em on fluorapatite,
     whose instrument paths are longer (measured 2026-12-18, WP-2378). The
     list's sizer rows hold every name, so typing never resizes it. Its other
     lines take the list's width and never set it. The window clamps it */
  .popover-panel.wide {
    width: max-content;
    max-width: min(50em, calc(100vw - 16px));
  }

  .popover-panel.wide > :not(.names) {
    width: 0;
    min-width: 100%;
  }

  .pp {
    display: flex;
    align-items: center;
    gap: 6px;
    min-height: 28px;
  }

  .pl {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    min-width: 72px;
    cursor: default;
  }

  label.pl {
    /* Chromium drops a click on a label that can be selected while text is
       selected, as the value in the editor is */
    user-select: none;
    cursor: pointer;
  }

  /* formula mode shows (round 10b, 2026-11-08): wider and thicker-edged */
  .editor.fx {
    border-width: 2px;
    background: color-mix(in srgb, var(--accent) 12%, var(--panel));
  }

  .fxb {
    width: 22px;
    height: 22px;
  }

  .fxb.on {
    border-color: var(--accent);
    background: color-mix(in srgb, var(--accent) 12%, var(--panel));
    color: var(--accent-ink);
  }

  .grow {
    flex: 1;
  }

  /* the values a formula names, outlined as Excel colours the cells a
     formula refers to (the prototype, round 10b) */
  .ink.ref {
    outline: 2px dashed var(--accent);
    outline-offset: 1px;
  }

  /* point mode: while a formula is typed, a click on a value inserts its
     name, and the pointer says so */
  .params.fxmode button.ink {
    cursor: copy;
  }

  /* a user variable's "used by N", in the row's free last column, at the
     words' size (the maintainer, 2026-12-03), quiet by colour alone */
  .why {
    padding-left: 16px;
    color: var(--muted);
    white-space: nowrap;
  }

  /* the name list under the formula editor: name, what it is, its value,
     eight rows before it scrolls (the prototype's). The name may take up to
     half where the prototype gave it 38 %: with two phases a name is a full
     path, and the name is what a person picks by */
  .names {
    display: grid;
    grid-template-columns: fit-content(50%) minmax(0, max-content) max-content;
    column-gap: 14px;
    align-content: start;
    max-height: calc(8 * 28px);
    overflow-y: auto;
    margin: 0 -8px 4px;
    border-bottom: 1px solid var(--line);
  }

  .name {
    display: grid;
    grid-column: 1 / -1;
    grid-template-columns: subgrid;
    align-items: center;
    height: 28px;
    padding: 0 8px;
    cursor: pointer;
  }

  .name:hover {
    background: var(--hover);
  }

  .sizer {
    display: grid;
    grid-column: 1 / -1;
    grid-template-columns: subgrid;
    height: 0;
    padding: 0 8px;
    overflow: hidden;
    visibility: hidden;
    white-space: nowrap;
  }

  .name.on {
    background: color-mix(in srgb, var(--accent) 12%, var(--panel));
  }

  .name .nm,
  .name .what {
    min-width: 0;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }

  .name .what,
  .name .hint {
    color: var(--muted);
  }

  .name .hint {
    text-align: right;
  }

  /* the formula's rule runs as text, an example never broken across lines */
  .pp.fxhint {
    display: block;
    padding: 4px 0;
  }

  .fxhint .mono {
    white-space: nowrap;
  }

  .pp.bad .link {
    margin-left: 6px;
  }

  .addvar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
    min-height: var(--row-h);
    padding: 0 12px 0 26px;
  }

  .vi {
    width: 9ch;
    border: 1px solid var(--line);
    background: var(--bg);
    color: var(--fg);
  }
</style>
