<script lang="ts">
  /**
   * The plan as a recipe at `/next` (WP-2231, R4; moved from
   * `panels/Plan.svelte`, WP-2127, whose rules it keeps). One stage per block,
   * read top to bottom: first the plan frees these, then those, and here it
   * fixes these. A last block names what no stage frees.
   *
   * What it keeps from today's panel, each a rule of gui/CLAUDE.md:
   *
   * - **The numbers are the server's.** What a stage frees is
   *   `GET /api/plan/resolve`'s answer (WP-1208), and an edited stage, with
   *   every stage below it, has none (`lib/plan.ts:resolvedPrefix`).
   * - **The plan's edits are the action bar's.** An edited plan is one pending
   *   edit there; Apply stores it (`save`), Revert drops it (`revert`).
   * - **Every edit can be undone**, on the panel's own stack, since a plan edit
   *   is a setting and makes no history node. The window's ⌘Z and ⇧⌘Z reach
   *   it (`undo.ts`), told of each step through `onedit`.
   *
   * What the rebuild changes, from the prototype and WP-2214 rows 104-117: the
   * preset select becomes the plan menu on the plan's name; a glob is a named
   * chip on a Free or Fix row, added from a grouped picker rather than typed;
   * Run this stage and the stage's settings sit on its ⋯ menu and its context
   * menu; the closing stage and "Never freed" end the list.
   */
  import { type Say } from "./console";
  import { tick } from "svelte";

  import Help from "../Help.svelte";
  import { py, warned } from "../lib/py";
  import { ApiError, api } from "../api";
  import type { HelpCorpus } from "../lib/help";
  import { resolve as helpEntry } from "../lib/help";
  import {
    type Stage, Undo, asStored, dropIndex, moveStage, newStageName, planDiffers, resolvedPrefix, slideOffset,
  } from "../lib/plan";
  import type { PlanDraft } from "../lib/recovery";
  import { STAGE_INT_WORDS, STAGE_NULLABLE_WORDS, STAGE_WORD_KEYS, STAGE_WORDS } from "../lib/rxt";
  import Ask from "./Ask.svelte";
  import Menu, { type MenuAt, type MenuLine } from "./Menu.svelte";
  import {
    type PickOption, type PlanRow, type PresetRow, freeBy, globName, matchesQuery, namedIn, pct, pickOptions,
    presetItems, presetRefusal, withGlob,
  } from "./plan";
  import { tip } from "../lib/keys";

  let {
    mode = "rietveld",
    head = null,
    busy = false,
    busyWhy = "A run is in flight",
    noPhasesReason = null,
    corpus = null,
    phaseNames = [],
    say = () => {},
    onrun = (_stage: any, _echo: string) => {},
    onpending = (_edited: boolean) => {},
    onsaved = () => {},
    onedit = () => {},
    onname = (_name: string) => {},
  }: {
    mode?: string;
    head?: string | null;
    busy?: boolean;
    /** why an edit waits while `busy` */
    busyWhy?: string;
    /** why a run is refused right now (the shell's sentence, WP-1207), or null */
    noPhasesReason?: string | null;
    corpus?: HelpCorpus | null;
    phaseNames?: readonly string[];
    say?: Say;
    /** run `stage`; `echo` is its Python, for the shell to print once the run starts */
    onrun?: (stage: any, echo: string) => void;
    /** whether the plan on screen differs from the one the project holds */
    onpending?: (edited: boolean) => void;
    /** the project now holds another plan (Apply, or a preset picked) */
    onsaved?: () => void;
    /** a step went on the undo stack, so the window's undo knows its turn */
    onedit?: () => void;
    /** `GET /api/plan/resolve`'s answer for the plan the project holds, each
     *  time it is read: the Parameters panel's stage badges read it */
    /** the name of the plan the project holds, for the action bar's choice */
    onname?: (name: string) => void;
  } = $props();

  /** Every `StageSpec` field a stage's settings hold: all but its globs. */
  const FIELDS = STAGE_WORDS.filter((word) => word !== "free");

  /** The plan the project holds, as `GET /api/plan` last answered. */
  let saved = $state<Stage[]>([]);
  let savedGuard = $state(0.98);
  /** The plan on screen. */
  let stages = $state<Stage[]>([]);
  let guard = $state(0.98);
  let preset = $state<string | null>(null);
  /** The built-in plans in the menu's order, each with why the open project
   *  cannot use it (`GET /api/plans`, WP-2378 plan menu). */
  let presets = $state<PresetRow[]>([]);
  /** The plans saved under a name, in rietx's settings (WP-2378 row 104; the
   *  maintainer's ruling of 2026-12-17), and why none can be read, if so. */
  let savedPlans = $state<any[]>([]);
  let savedRefused = $state<string | null>(null);
  let resolved = $state.raw<any>(null);
  let resolvedFor = $state<Stage[]>([]);
  /** The parameter rows, for the picker and the names of what no stage frees. */
  let rows = $state.raw<PlanRow[]>([]);
  let error = $state("");
  /** which stage the `.` key and the palette run */
  let selected = $state(0);
  /** the stages whose lists are open, by index; a disclosure stays open until
   *  its own control closes it (`gui/STYLE.md` § Components) */
  let open = $state<Set<number>>(new Set());
  let asideOpen = $state(false);
  let list = $state<HTMLDivElement | null>(null);

  /** The plan fields this panel has no control for, carried through a save. */
  let extra = $state<Record<string, unknown>>({});
  function otherFields(plan: Record<string, unknown>) {
    const { stages: _s, correlation_guard: _g, ...rest } = plan;
    return rest;
  }

  const edited = $derived(planDiffers(saved, stages) || guard !== savedGuard);
  $effect(() => onpending(edited));

  const prefix = $derived(
    resolved?.stages?.length === resolvedFor.length ? resolvedPrefix(resolvedFor, stages) : 0,
  );
  /** Whether the whole-plan facts (the closing Rwp, Never freed, the set-aside
   *  list) describe the plan on screen. */
  const current = $derived(!edited && !planDiffers(resolvedFor, saved));
  const closing = $derived(resolved?.closing ?? null);
  /** A one-stage re-fit of this plan (WP-2224): its node stands in for the
   *  stages as one row after them (WP-2227, the maintainer's ruling 2). */
  const oneStage = $derived(current ? resolved?.one_stage ?? null : null);
  const setAside = $derived((resolved?.set_aside ?? []) as string[]);
  const neverFreed = $derived((resolved?.never_freed ?? []) as string[]);
  const chosen = $derived(presets.find((p) => p.name === preset) ?? null);
  /** The saved plan the project holds a copy of, when no preset matches: every
   *  field of it, compared as the server serialises them, so two plans that
   *  differ only in a setting this tab has no control for are two plans. */
  const named = $derived(chosen ? null : savedPlans.find((p) => sameAsSaved(p.plan)) ?? null);
  const planName = $derived(chosen ? chosen.title : named ? named.name : "This project's plan");

  // as it reads inside the bar's brackets, where a sentence does not begin
  $effect(() => onname(chosen || named ? planName : "this project's plan"));

  function sameAsSaved(plan: any): boolean {
    if (!plan) return false;
    const held: Record<string, unknown> = { ...extra, stages: saved, correlation_guard: savedGuard };
    const keys = new Set([...Object.keys(plan), ...Object.keys(held)]);
    return [...keys].every((k) => JSON.stringify(plan[k] ?? null) === JSON.stringify(held[k] ?? null));
  }

  /** What no stage frees, one read-only chip per family: its name, its count
   *  and the paths it stands for, which the chip's tooltip lists. */
  const neverChips = $derived.by(() => {
    const byPath = new Map(rows.map((r) => [r.path, r]));
    const named = new Map<string, string[]>();
    for (const path of neverFreed) {
      const key = byPath.get(path)?.help_key ?? null;
      const name = (key && globName(key, corpus)) || path;
      const paths = named.get(name);
      if (paths) paths.push(path);
      else named.set(name, [path]);
    }
    return [...named].map(([name, paths]) => ({
      words: paths.length > 1 ? `${name} (${paths.length})` : name,
      mono: name === paths[0],
      paths,
    }));
  });

  /* ---- undo ------------------------------------------------------------ */

  const history = new Undo<{ stages: Stage[]; guard: number }>();
  let undoTick = $state(0);
  /** the field being typed into, so one burst of typing is one undo step */
  let typing = "";

  function snapshot() {
    return { stages: $state.snapshot(stages) as Stage[], guard };
  }

  function remember(key = "") {
    if (key && key === typing) return;
    typing = key;
    history.record(snapshot());
    undoTick += 1;
    onedit();
  }

  function restore(state: { stages: Stage[]; guard: number } | null) {
    if (!state) return;
    stages = state.stages;
    guard = state.guard;
    typing = "";
    undoTick += 1;
    clampSelected();
  }

  function clampSelected() {
    selected = Math.min(selected, Math.max(0, stages.length - 1));
  }

  export function undo() {
    if (!busy) restore(history.undo(snapshot()));
  }

  export function redo() {
    if (!busy) restore(history.redo(snapshot()));
  }

  export function canUndo(): boolean {
    void undoTick;
    return !busy && history.canUndo;
  }

  export function canRedo(): boolean {
    void undoTick;
    return !busy && history.canRedo;
  }

  /* ---- the server's plan ----------------------------------------------- */

  function adopt(plan: any) {
    const keep = edited;
    saved = plan.plan.stages;
    savedGuard = plan.plan.correlation_guard;
    extra = otherFields(plan.plan);
    preset = plan.preset;
    if (!keep) {
      stages = structuredClone(plan.plan.stages);
      guard = plan.plan.correlation_guard;
      clampSelected();
    }
  }

  /** Bumped by every load and every save, so an overtaken answer is dropped
   *  (the bar's Apply moves the head, a load, and then saves the plan). */
  let generation = 0;

  async function load() {
    const mine = ++generation;
    const listAt = savedGeneration;
    try {
      const [plan, registry, answer, params, stored] = await Promise.all([
        api.plan(), api.plans(), api.planResolve(), api.params(),
        // the saved plans are the person's, not the project's: a list that
        // cannot be fetched leaves the menu without them, never the tab empty
        Promise.resolve().then(() => api.savedPlans()).catch(() => null),
      ]);
      presets = registry.plans;
      // a save or a delete answered while this load was in flight holds the
      // newer list; a list that could not be fetched keeps the one on screen
      if (stored && listAt === savedGeneration) takeSaved(stored);
      if (mine !== generation) return;
      adopt(plan);
      resolved = answer;
      resolvedFor = structuredClone(plan.plan.stages);
      rows = params.parameters ?? [];
      error = "";
    } catch (exc) {
      if (!(exc instanceof ApiError && exc.empty)) error = (exc as Error).message;
    }
  }

  $effect(() => {
    void mode;
    void head;
    load();
  });

  /** The Text tab applied another plan, which moves no head: read it again. */
  export function reread() {
    void load();
  }

  /** The plan on screen as the last request left it. An edit since then differs. */
  let asSent = "";

  /** what the last put's answer said, which goes under its call */
  let putSaid: string[] = [];
  /** the mode and geometry a preset's name was resolved under: the last put's
   *  answer, since the page's own reading can be older than the project */
  let putUnder = { mode: "rietveld", geometry: "" };

  /** Store a plan, and bring the stored one up on screen: with `picked`, as one
   *  undo step. A plan edited while the request was on its way stays on screen
   *  instead, pending over the stored one. False when the server refused it. */
  async function put(body: Record<string, unknown>, picked = false): Promise<boolean> {
    ++generation;
    asSent = JSON.stringify(snapshot());
    let payload: any;
    try {
      payload = await api.putPlan(body);
    } catch (exc) {
      error = exc instanceof ApiError && exc.busy
        ? "A run is in flight, so the plan cannot change until it ends."
        : (exc as Error).message;
      return false;
    }
    putSaid = warned(payload);
    putUnder = { mode: payload.mode, geometry: payload.geometry };
    saved = payload.plan.stages;
    savedGuard = payload.plan.correlation_guard;
    const before = snapshot();
    if (JSON.stringify(before) === asSent) {
      stages = structuredClone(payload.plan.stages);
      guard = payload.plan.correlation_guard;
      asSent = JSON.stringify(snapshot());
      if (picked) {
        history.record(before);
        typing = "";
        undoTick += 1;
        onedit();
      }
    } else if (body.plan) {
      const fill = asStored((body.plan as { stages: Stage[] }).stages, payload.plan.stages);
      stages = fill(before.stages);
      history.rewrite((held) => ({ ...held, stages: fill(held.stages) }));
    }
    extra = otherFields(payload.plan);
    preset = payload.preset;
    error = "";
    clampSelected();
    onsaved();
    try {
      resolved = await api.planResolve();
      resolvedFor = structuredClone(payload.plan.stages);
    } catch (exc) {
      error = (exc as Error).message;
    }
    return true;
  }

  /** Bumped by each save and delete, so a load that set out before one never
   *  puts the older list back. */
  let savedGeneration = 0;

  function takeSaved(payload: any) {
    savedPlans = payload?.plans ?? [];
    savedRefused = payload?.refused ?? null;
  }

  /** A stored plan's call. `...` stands for its stages, which the runnable form holds. */
  function planEcho(n: number, guarding: unknown): string {
    return `rx.PlanSpec(stages=[...], correlation_guard=${py(guarding)})  # ${n} stage${n === 1 ? "" : "s"}`;
  }

  /** Load a saved plan into the project, as a preset pick does: one undo step. */
  async function pickSaved(name: string): Promise<boolean> {
    const held = await put({ saved: name }, true);
    if (held) {
      const plan = { ...extra, stages: $state.snapshot(saved), correlation_guard: savedGuard };
      say("call", `p.doc.plan = ${planEcho(saved.length, savedGuard)}, ${JSON.stringify(name)}`,
          `p.doc.plan = rx.PlanSpec.model_validate_json(${JSON.stringify(JSON.stringify(plan))})`);
      for (const line of putSaid) say("output", line);
    }
    return held;
  }

  /** Save as new plan…: the name form, beside the menu that opened it. */
  let naming = $state<{ at: MenuAt } | null>(null);

  async function saveAs(values: Record<string, string>): Promise<string> {
    const name = (values.name ?? "").trim();
    if (!name) return "A plan needs a name.";
    const plan = { ...extra, stages: $state.snapshot(stages), correlation_guard: guard };
    try {
      const answer = await api.savePlan(name, plan);
      savedGeneration += 1;
      takeSaved(answer);
    } catch (exc) {
      return (exc as Error).message;
    }
    say("comment", `# plan saved in rietx's settings as ${JSON.stringify(name)}`);
    return "";
  }

  /** Delete this plan: the saved plan the project holds a copy of. The
   *  project keeps its copy, so Save as new plan… brings it back. */
  async function deleteSaved() {
    const name = named?.name;
    if (!name) return;
    try {
      const answer = await api.deleteSavedPlan(name);
      savedGeneration += 1;
      takeSaved(answer);
      say("comment", `# saved plan ${JSON.stringify(name)} deleted; this project keeps its copy`);
    } catch (exc) {
      error = (exc as Error).message;
    }
  }

  async function pick(name: string): Promise<boolean> {
    const held = await put({ preset: name }, true);
    if (held) {
      say("call", `p.doc.plan = rx.PlanSpec.from_plan(rx.strategy.staged.resolve_plan(${JSON.stringify(name)}, ${JSON.stringify(putUnder.mode)}, ${JSON.stringify(putUnder.geometry)}))`);
    }
    return held;
  }

  /** The action bar's Apply: store the plan on screen. True when there was
   *  nothing to store or the server took it. */
  export async function save(): Promise<boolean> {
    if (!edited) return true;
    const plan = { ...extra, stages: $state.snapshot(stages), correlation_guard: guard };
    const echo = `p.doc.plan = ${planEcho(stages.length, guard)}`;
    if (!(await put({ plan }))) return false;
    // echoed once stored: a refused plan ran nothing the script could repeat
    say("call", echo, `p.doc.plan = rx.PlanSpec.model_validate_json(${JSON.stringify(JSON.stringify(plan))})`);
    return true;
  }

  /** The edited plan, for the recovery copy (WP-2209), or `null`. */
  export function draft(): PlanDraft | null {
    return edited ? { stages: $state.snapshot(stages) as Stage[], guard } : null;
  }

  /** Put a recovered plan back on screen as the pending edit; one undo step. */
  export function restoreDraft(d: PlanDraft) {
    if (!Array.isArray(d.stages)) return;
    remember();
    stages = structuredClone(d.stages) as Stage[];
    guard = typeof d.guard === "number" ? d.guard : guard;
    clampSelected();
  }

  /** Another project is opening: drop the edit and the undo stack, which
   *  hold this project's plan and would put it on the next one's screen. */
  export function leave() {
    stages = $state.snapshot(saved) as Stage[];
    guard = savedGuard;
    error = "";
    history.clear();
    typing = "";
    undoTick += 1;
    open = new Set();
    selected = 0;
    picker = null;
    settings = null;
    menu = null;
    naming = null;
  }

  /** The action bar's Revert: the plan the project holds, back on screen. */
  export function revert() {
    if (!edited) return;
    remember();
    stages = $state.snapshot(saved) as Stage[];
    guard = savedGuard;
    error = "";
    clampSelected();
  }

  /* ---- edits ----------------------------------------------------------- */

  function move(from: number, to: number) {
    if (from === to || to < 0 || to >= stages.length) return;
    remember();
    const order = moveStage(stages.map((_, i) => i), from, to);
    stages = moveStage(stages, from, to);
    selected = Math.max(0, order.indexOf(selected));
    open = new Set([...open].map((i) => order.indexOf(i)));
  }

  function removeStage(index: number) {
    if (stages.length <= 1) return;
    remember();
    stages = stages.filter((_, i) => i !== index);
    open = new Set([...open].filter((i) => i !== index).map((i) => (i > index ? i - 1 : i)));
    // the selected stage keeps its selection when one above it goes
    selected = Math.min(selected > index ? selected - 1 : selected, stages.length - 1);
  }

  async function addStage() {
    remember();
    const name = newStageName(stages);
    stages = [...stages, { name, turn_on: [], turn_off: [] }];
    selected = stages.length - 1;
    await tick();
    const input = list?.querySelector<HTMLInputElement>(`[data-stage="${stages.length - 1}"] input.sn`);
    input?.focus({ preventScroll: true });
    input?.select();
    input?.scrollIntoView?.({ block: "nearest" });
  }

  function rename(index: number, value: string) {
    remember(`name:${index}`);
    stages[index].name = value;
  }

  function removeGlob(index: number, side: "free" | "fix", glob: string) {
    remember();
    if (side === "free") stages[index].turn_on = stages[index].turn_on.filter((g) => g !== glob);
    else stages[index].turn_off = (stages[index].turn_off ?? []).filter((g) => g !== glob);
  }

  function toggleOpen(index: number) {
    const next = new Set(open);
    if (next.has(index)) next.delete(index);
    else next.add(index);
    open = next;
  }

  /* ---- reorder: the three-line handle ---------------------------------- */

  let drag = $state<{ from: number; to: number; dy: number; height: number;
                      centres: number[]; y0: number } | null>(null);

  function grab(event: PointerEvent, index: number) {
    if (busy || event.button !== 0 || !list) return;
    const blocks = [...list.querySelectorAll<HTMLElement>(":scope > .stg")];
    const rects = blocks.map((b) => b.getBoundingClientRect());
    drag = { from: index, to: index, dy: 0, height: rects[index].height,
             centres: rects.map((r) => r.top + r.height / 2), y0: event.clientY };
    (event.currentTarget as HTMLElement).setPointerCapture?.(event.pointerId);
    event.preventDefault();
  }

  function drift(event: PointerEvent) {
    if (!drag) return;
    const dy = event.clientY - drag.y0;
    drag.dy = dy;
    drag.to = dropIndex(drag.centres, drag.from, drag.centres[drag.from] + dy);
  }

  async function drop() {
    if (!drag) return;
    const { from, to } = drag;
    drag = null;
    move(from, to);
    await tick();
    handleAt(to)?.focus({ preventScroll: true });
  }

  /** Esc during a drag puts the stage back (interaction rule 2). */
  function dragKey(event: KeyboardEvent) {
    if (drag && event.key === "Escape") {
      event.stopPropagation();
      event.preventDefault();
      drag = null;
    }
  }

  function handleAt(index: number) {
    return list?.querySelector<HTMLElement>(`[data-handle="${index}"]`) ?? null;
  }

  async function nudge(event: KeyboardEvent, index: number) {
    const step = ({ ArrowUp: -1, ArrowDown: 1 } as Record<string, number>)[event.key];
    if (!step || busy) return;
    event.preventDefault();
    const to = index + step;
    if (to < 0 || to >= stages.length) return;
    move(index, to);
    await tick();
    handleAt(to)?.focus({ preventScroll: true });
  }

  function shift(index: number): string {
    if (!drag) return "";
    if (index === drag.from) return `translateY(${drag.dy}px)`;
    const by = slideOffset(index, drag.from, drag.to, drag.height);
    return by ? `translateY(${by}px)` : "";
  }

  /* ---- runs ------------------------------------------------------------ */

  export function runStage(index = selected) {
    const stage = stages[index];
    if (!stage || busy || noPhasesReason) return;
    selected = index;
    const off = stage.turn_off?.length ? `, turn_off=${py(stage.turn_off)}` : "";
    // the shell prints it once the run starts: it can still refuse
    onrun($state.snapshot(stage),
          `p.run_stage(rx.Stage(${py(stage.name)}, ${py(stage.turn_on)}${off}))`);
  }

  /** The stage `.` would run, for the palette's label: "" when there is none. */
  export function selectedName(): string {
    return stages[selected]?.name ?? "";
  }

  /* ---- menus and popovers ---------------------------------------------- */

  type Open =
    | { kind: "plan"; at: MenuAt; anchor: HTMLElement }
    | { kind: "stage"; index: number; at: MenuAt; anchor: HTMLElement | null };
  let menu = $state<Open | null>(null);

  function below(el: HTMLElement, alignRight = false): MenuAt {
    const r = el.getBoundingClientRect();
    return alignRight ? { x: r.right, y: r.bottom + 4, align: "right" } : { x: r.left, y: r.bottom + 4 };
  }

  function toggleMenu(next: Open) {
    menu = menu && menu.anchor && menu.anchor === next.anchor ? null : next;
    // what the project can use moves without a node (a series staged), so
    // the plan menu asks again each time it opens
    if (menu?.kind === "plan") void refreshPresets();
  }

  async function refreshPresets() {
    try {
      presets = (await api.plans()).plans;
    } catch {
      // the list on screen stands; the next load reads it again
    }
  }

  function stageMenu(event: MouseEvent, index: number) {
    if ((event.target as HTMLElement).closest("input")) return;
    event.preventDefault();
    selected = index;
    const at = event.clientX || event.clientY ? { x: event.clientX, y: event.clientY }
      : below(event.currentTarget as HTMLElement);
    menu = { kind: "stage", index, at, anchor: null };
  }

  const runWhy = $derived(busy ? busyWhy : noPhasesReason ?? "");

  /** The plans to choose from: this tab's menu and the action bar's both list them. */
  const planRows = $derived.by<MenuLine[]>(() => {
    const mine: MenuLine[] = savedPlans.map((p) => ({
      id: `saved:${p.name}`, label: p.name, radio: true,
      checked: !edited && named?.name === p.name, disabled: busy,
      title: `A plan you saved, with ${p.plan.stages.length} stage${p.plan.stages.length === 1 ? "" : "s"}`,
    }));
    // two groups, each under its heading (the maintainer, 2026-12-18); "Saved plans" only
    // while a saved plan exists
    return [
      ...(mine.length ? [{ heading: "Saved plans" }, ...mine] : []),
      { heading: "Built-in plans" },
      ...presetItems(presets, { mode, busy, current: edited ? null : preset, held: preset }),
    ];
  });

  export function planChoices(): MenuLine[] {
    return planRows;
  }

  /** Ask again what the project can use, as each opening of a plan menu does. */
  export function rereadChoices() {
    void refreshPresets();
  }

  /** Hold the plan a row of `planChoices` names. False where it was refused,
   *  with the reason on this tab. */
  export async function choosePlan(id: string): Promise<boolean> {
    if (id.startsWith("saved:")) return pickSaved(id.slice("saved:".length));
    const name = id.slice("preset:".length);
    // a greyed plan is refused with the reason its hover gave
    const why = presetRefusal(presets, name, preset);
    if (why) error = why;
    return why ? false : pick(name);
  }

  const menuItems = $derived.by<MenuLine[]>(() => {
    const m = menu;
    if (!m) return [];
    if (m.kind === "plan") {
      return [
        ...planRows,
        "-",
        { id: "save-as", label: "Save as new plan…", disabled: !!savedRefused,
          title: savedRefused ?? "Keep the plan on screen under a name, for every project" },
        { id: "revert", label: `Revert to “${planName}”`, disabled: !edited || busy },
        { id: "delete-saved", label: "Delete this plan", disabled: !named,
          title: named ? "Delete it from the saved plans. This project keeps its copy."
            : "Only a plan you saved can be deleted" },
        { id: "settings", label: "Plan settings…", disabled: busy },
      ];
    }
    return [
      { id: "run", label: "Run this stage", disabled: !!runWhy,
        title: runWhy || "Run this stage as it stands here, from where the model stands" },
      { id: "settings", label: "Stage settings…", disabled: busy },
      "-",
      { id: "delete", label: "Delete stage", disabled: busy || stages.length <= 1,
        title: stages.length <= 1 ? "A plan needs at least one stage" : undefined },
    ];
  });

  function chooseMenu(id: string) {
    const m = menu;
    if (!m) return;
    menu = null;
    if (m.kind === "plan") {
      if (id.startsWith("preset:") || id.startsWith("saved:")) void choosePlan(id);
      else if (id === "save-as") naming = { at: m.at };
      else if (id === "delete-saved") void deleteSaved();
      else if (id === "revert") revert();
      else if (id === "settings") openSettings(null, m.at);
      return;
    }
    if (id === "run") runStage(m.index);
    else if (id === "settings") openSettings(m.index, m.at);
    else if (id === "delete") removeStage(m.index);
  }

  /** The stage's settings, or the plan's (`index` null), in a small form. */
  let settings = $state<{ index: number | null; at: MenuAt;
                          values: Record<string, string | number | null>;
                          error: string } | null>(null);
  let settingsEl: HTMLFormElement | undefined = $state();

  function openSettings(index: number | null, at: MenuAt) {
    const values: Record<string, string> = {};
    if (index === null) values.correlation_guard = String(guard);
    else for (const key of FIELDS) {
      const now = stages[index][key];
      values[key] = now == null || now === false ? "" : String(now);
    }
    settings = { index, at: { x: at.x, y: at.y }, values, error: "" };
    void tick().then(() => settingsEl?.querySelector<HTMLInputElement>("input")?.focus({ preventScroll: true }));
  }

  /** A box's text: `bind:value` on a number input holds a number once typed
   *  into, and `null` once emptied, where the form opened on strings. */
  function boxText(value: string | number | null | undefined): string {
    return value == null ? "" : String(value).trim();
  }

  function submitSettings(event: SubmitEvent) {
    event.preventDefault();
    const s = settings;
    if (!s) return;
    if (s.index === null) {
      const raw = boxText(s.values.correlation_guard);
      const value = Number(raw);
      if (raw === "" || !Number.isFinite(value) || value < 0 || value > 1) {
        s.error = "The correlation guard is a number from 0 to 1.";
        return;
      }
      if (value !== guard) {
        remember();
        guard = value;
      }
      settings = null;
      return;
    }
    const next: Record<string, unknown> = {};
    for (const key of FIELDS) {
      const raw = boxText(s.values[key]);
      if (key in STAGE_WORD_KEYS) {
        next[key] = raw === "" ? false : raw;
        continue;
      }
      if (raw === "") {
        if (!STAGE_NULLABLE_WORDS.includes(key)) {
          s.error = `${titleOf(key)} needs a value.`;
          return;
        }
        next[key] = null;
        continue;
      }
      const value = Number(raw);
      if (!Number.isFinite(value) || (STAGE_INT_WORDS.includes(key) && !Number.isInteger(value))) {
        s.error = `${titleOf(key)} is not a number.`;
        return;
      }
      if (key === "max_iter" && value < 1) {
        s.error = `${titleOf(key)} is at least 1.`;
        return;
      }
      next[key] = value;
    }
    const stage = stages[s.index];
    if (FIELDS.some((key) => (stage[key] ?? null) !== next[key])) {
      remember();
      stages[s.index] = { ...stage, ...next };
    }
    settings = null;
  }

  function titleOf(key: string): string {
    return helpEntry(corpus, `stage_fields:${key}`)?.title ?? key;
  }

  /** The `+ Add` picker: one stage, one side, a search. */
  let picker = $state<{ index: number; side: "free" | "fix"; from: "free" | "fix";
                        query: string; left: number; top: number } | null>(null);
  let pickerEl: HTMLDivElement | undefined = $state();

  /** Open the picker on `side`: the Free row's `+ Add` opens it on Free, the
   *  Fix row's on Fix (WP-2214 row 110). Pressing the `+ Add` that opened it
   *  shuts it. */
  async function openPicker(event: MouseEvent, index: number, side: "free" | "fix" = "free") {
    if (picker?.index === index && picker.from === side) {
      picker = null;
      return;
    }
    const r = (event.currentTarget as HTMLElement).getBoundingClientRect();
    const roomBelow = window.innerHeight - r.bottom > 400;
    picker = { index, side, from: side, query: "",
               left: Math.max(8, Math.min(r.left, window.innerWidth - 330)),
               top: roomBelow ? r.bottom + 6 : Math.max(8, r.top - 396) };
    selected = index;
    await tick();
    pickerEl?.querySelector<HTMLInputElement>("input")?.focus({ preventScroll: true });
  }

  /** Every option for the picker's stage and side, before the search: kept
   *  apart so a keystroke filters them rather than matching every glob again. */
  const unfiltered = $derived.by(() => {
    const index = picker?.index;
    const side = picker?.side;
    if (index === undefined || !side) return null;
    const pool = side === "fix" ? freeBy(stages, index) : null;
    return pickOptions(rows, corpus, phaseNames, pool);
  });

  const options = $derived.by(() => {
    const p = picker;
    const all = unfiltered;
    if (!p || !all) return { typed: [] as PickOption[], groups: [] as PickOption[], parameters: [] as PickOption[] };
    const groups = all.groups.filter((o) => matchesQuery(o, p.query));
    const parameters = all.parameters.filter((o) => matchesQuery(o, p.query));
    // a typed dot-path glob is offered as itself, so a glob no group names can
    // still be added, as the old panel's typed field allowed (WP-2208)
    const q = p.query.trim();
    const typed = /^[\w*?.]+$/.test(q) && /[.*]/.test(q)
      && ![...groups, ...parameters].some((o) => o.glob === q)
      ? [{ glob: q, name: q, detail: "", count: 0 }] : [];
    return { typed, groups, parameters };
  });

  /** Enter in the search box takes the first option that can be chosen. */
  function pickFirst(event: KeyboardEvent) {
    if (event.key !== "Enter") return;
    event.preventDefault();
    const first = [...options.typed, ...options.groups, ...options.parameters]
      .find((o) => !noteFor(o).here);
    if (first) choose(first);
  }

  function noteFor(option: PickOption): { here: boolean; note: string } {
    const p = picker!;
    const globs = p.side === "free" ? stages[p.index].turn_on : (stages[p.index].turn_off ?? []);
    if (globs.includes(option.glob)) return { here: true, note: "in this stage" };
    if (p.side === "fix") return { here: false, note: "" };
    const elsewhere = namedIn(stages, option.glob, "free", p.index);
    return { here: false, note: elsewhere.length ? `moves from stage ${elsewhere.join(", ")}` : "" };
  }

  function choose(option: PickOption) {
    const p = picker;
    if (!p) return;
    remember();
    stages = withGlob($state.snapshot(stages) as Stage[], p.index, option.glob, p.side);
  }

  function floatKey(event: KeyboardEvent) {
    if (event.key !== "Escape" || !(picker || settings)) return;
    event.stopPropagation();
    event.preventDefault();
    picker = null;
    settings = null;
  }

  function away(event: PointerEvent) {
    const target = event.target as Node | null;
    if (picker && target && !pickerEl?.contains(target)
        && !(target as HTMLElement).closest?.(`[data-add="${picker.index}"], [data-add-fix="${picker.index}"]`)) picker = null;
    if (settings && target && !settingsEl?.contains(target)) settings = null;
  }

  function chipWords(glob: string): string | null {
    return globName(glob, corpus, phaseNames);
  }
</script>

<svelte:window onkeydowncapture={(e) => { dragKey(e); floatKey(e); }}
  onpointerdowncapture={away} onresize={() => { picker = null; settings = null; }} />

{#snippet grip()}
  <svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2 3.5h8M2 6h8M2 8.5h8" /></svg>
{/snippet}
{#snippet dots()}
  <svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="3.5" cy="8" r="1" /><circle cx="8" cy="8" r="1" /><circle cx="12.5" cy="8" r="1" /></svg>
{/snippet}
{#snippet trash()}
  <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 4.5h10M6.5 4.5V3h3v1.5M4.5 4.5l.6 8.5h5.8l.6-8.5" /></svg>
{/snippet}
{#snippet cross()}
  <svg viewBox="0 0 10 10" aria-hidden="true"><path d="M2.5 2.5l5 5M7.5 2.5l-5 5" /></svg>
{/snippet}
{#snippet rwp(value: number | null)}
  <span class="rwp">{#if value !== null}<span class="muted">{"Rwp "}</span>{/if}<span class="num">{value === null ? "" : pct(value)}</span></span>
{/snippet}
{#snippet chev(on: boolean)}
  <svg class="chev" class:on viewBox="0 0 12 12" aria-hidden="true"><path d="M4.5 3l3 3-3 3" /></svg>
{/snippet}

{#snippet chips(index: number, side: "free" | "fix", globs: readonly string[], fixes: readonly string[] | null)}
  {#each globs as glob (glob)}
    {@const words = chipWords(glob)}
    {@const idle = side === "fix" && fixes !== null && !fixes.length}
    <span class="pt" class:mono={!words} class:idle title={idle
      ? `${glob}: nothing it reaches is free at this point in the plan` : glob}>
      {words ?? glob}<button class="x" disabled={busy}
        aria-label="Remove {words ?? glob} from stage {index + 1}"
        title="Remove from this stage" onclick={() => removeGlob(index, side, glob)}>{@render cross()}</button>
    </span>
  {/each}
{/snippet}

<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
<section class="plan" aria-label="plan">
  <header>
    <button class="mbtn name" aria-haspopup="menu" aria-expanded={menu?.kind === "plan"}
      title={chosen && !edited ? chosen.description : "Choose a plan"}
      onclick={(e) => toggleMenu({ kind: "plan", at: below(e.currentTarget), anchor: e.currentTarget })}>
      {planName}<span class="edot" title="Edited since it was applied"
        style:visibility={edited ? "visible" : "hidden"}></span>
      <svg class="caret" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 4.5l3 3 3-3" /></svg>
    </button>
    <span class="sp"></span>
    <button class="ib words" disabled={busy} title="Add a stage at the end" onclick={addStage}>+ Stage</button>
  </header>

  {#if error}<p class="bad">{error}</p>{/if}

  <div class="scroller">
    <div class="stages" bind:this={list}>
      {#each stages as stage, index (index)}
        {@const step = index < prefix ? resolved.stages[index] : null}
        <!-- svelte-ignore a11y_no_static_element_interactions -->
        <div class="stg" data-stage={index} class:lift={drag?.from === index}
          class:slide={!!drag && drag.from !== index} class:selected={selected === index}
          style:transform={shift(index)} oncontextmenu={(e) => stageMenu(e, index)}>
          <div class="stg1">
            <span class="grip" role="button" tabindex={busy ? -1 : 0} data-handle={index}
              aria-label="Move stage {index + 1}" aria-disabled={busy}
              title="Drag to reorder, or press ↑ and ↓"
              onpointerdown={(event) => grab(event, index)} onpointermove={drift}
              onpointerup={drop} onpointercancel={() => (drag = null)}
              onkeydown={(event) => nudge(event, index)}>{@render grip()}</span>
            <span class="badge">{index + 1}</span>
            <input class="sn" value={stage.name} disabled={busy} aria-label="Name of stage {index + 1}"
              oninput={(event) => rename(index, (event.currentTarget as HTMLInputElement).value)}
              onfocus={() => (selected = index)} onblur={() => (typing = "")} title="Rename the stage" />
            {#if step}
              <button class="facts" aria-expanded={open.has(index)}
                title={open.has(index) ? "Hide what this stage frees" : "Show what this stage frees"}
                onclick={() => toggleOpen(index)}>
                <span class="muted">{step.n_free} free</span>
                {@render rwp(step.rwp)}
                {@render chev(open.has(index))}
              </button>
            {:else}
              <span class="facts muted" title="Apply the plan to see what this stage frees">not applied</span>
            {/if}
            <button class="ib" aria-label="Stage {index + 1} actions" aria-haspopup="menu"
              aria-expanded={menu?.kind === "stage" && menu.index === index}
              title="Run this stage, its settings"
              onclick={(e) => { selected = index; toggleMenu({ kind: "stage", index,
                at: below(e.currentTarget, true), anchor: e.currentTarget }); }}>{@render dots()}</button>
            <button class="ib" disabled={busy || stages.length <= 1}
              aria-label="Delete stage {index + 1}"
              title={stages.length <= 1 ? "A plan needs at least one stage" : "Delete this stage"}
              onclick={() => removeStage(index)}>{@render trash()}</button>
          </div>
          <div class="stg2">
            <span class="verb"><Help for="stage_fields:turn_on">Free</Help></span>
            {@render chips(index, "free", stage.turn_on, null)}
            <button class="ib words" data-add={index} disabled={busy} aria-haspopup="dialog"
              aria-expanded={picker?.index === index && picker.from === "free"}
              title="Free or fix more at this stage"
              onclick={(e) => openPicker(e, index)}>+ Add</button>
          </div>
          {#if stage.turn_off?.length}
            <div class="stg2">
              <span class="verb"><Help for="stage_fields:turn_off">Fix</Help></span>
              {@render chips(index, "fix", stage.turn_off, step ? step.fixes ?? [] : null)}
              <button class="ib words" data-add-fix={index} disabled={busy} aria-haspopup="dialog"
                aria-expanded={picker?.index === index && picker.from === "fix"}
                title="Fix more at this stage"
                onclick={(e) => openPicker(e, index, "fix")}>+ Add</button>
            </div>
          {/if}
          {#if step && open.has(index)}
            <div class="lists">
              {#if step.frees.length}
                <p class="muted">Freed here</p>
                <ul class="mono">{#each step.frees as path (path)}<li>{path}</li>{/each}</ul>
              {/if}
              {#if step.fixes?.length}
                <p class="muted">Fixed here</p>
                <ul class="mono">{#each step.fixes as path (path)}<li>{path}</li>{/each}</ul>
              {/if}
              {#if step.already.length}
                <p class="muted">Already free</p>
                <ul class="mono">{#each step.already as path (path)}<li>{path}</li>{/each}</ul>
              {/if}
              {#if step.held.length}
                <p class="muted">Matched and held</p>
                <ul class="mono">
                  {#each step.held as row (row.path)}<li><Help text={row.held_because}>{row.path}</Help></li>{/each}
                </ul>
              {/if}
              {#if !step.n_matched}<p class="muted">No parameter matches.</p>{/if}
            </div>
          {/if}
        </div>
      {/each}
    </div>

    {#if oneStage}
      <!-- a re-fit of a converged model ran the plan in one stage (WP-2224):
           one row stands in for the stages, drawn like the closing stage, and
           the stage rows keep their counts with no Rwp of their own (WP-2227) -->
      <div class="stg out" data-one-stage>
        <div class="stg1">
          <span class="gripslot"></span>
          <span class="badge none">1</span>
          <b class="title">One stage</b>
          <span class="facts">
            <span class="muted">{oneStage.n_free} free</span>
            {@render rwp(oneStage.rwp)}
          </span>
        </div>
        <div class="stg2">
          <span class="verb">Free</span><span class="muted">Everything above, at once</span>
        </div>
      </div>
    {/if}

    {#if closing}
      <!-- the stage every plan ends with (WP-2002): not editable, and its Rwp
           is the answer's, which the last declared stage's is not -->
      <div class="stg out">
        <div class="stg1">
          <span class="gripslot"></span>
          <span class="badge none">✓</span>
          <b class="title">{closing.name}</b>
          <span class="facts" title="Every stage's frees once more, at windows that drop {pct(closing.window_area_tol)} of each peak">
            {@render rwp(current ? closing.rwp : null)}
          </span>
        </div>
        <div class="stg2">
          <span class="verb">Free</span><span class="muted">Everything above{#if closing.fixes?.length}, keeping {closing.fixes.length} fixed{/if}</span>
        </div>
      </div>
    {/if}

    <div class="stg out">
      <div class="stg1">
        <span class="gripslot"></span>
        <span class="badge none">–</span>
        <b class="title">Never freed</b>
      </div>
      <div class="stg2">
        <span class="verb"></span>
        {#if !current}
          <span class="muted">not applied</span>
        {:else if !neverChips.length}
          <span class="muted">Nothing</span>
        {:else}
          <span class="bag">
            {#each neverChips as chip (chip.words)}
              <span class="pt still" class:mono={chip.mono} title={chip.paths.join("\n")}>{chip.words}</span>
            {/each}
          </span>
        {/if}
      </div>
    </div>

    {#if setAside.length}
      <div class="aside">
        <button class="facts" aria-expanded={asideOpen} onclick={() => (asideOpen = !asideOpen)}
          title="No stage of this plan frees these. Run plan does not start while a parameter you ticked is among them. Refine ticked refines them.">
          {@render chev(asideOpen)}
          <span class="muted">{current ? `${setAside.length} ticked, freed by no stage` : "Ticked, freed by no stage: not applied"}</span>
        </button>
        {#if asideOpen && current}
          <ul class="mono">{#each setAside as path (path)}<li>{path}</li>{/each}</ul>
        {/if}
      </div>
    {/if}
  </div>
</section>

{#if menu}
  <Menu at={menu.at} label={menu.kind === "plan" ? "Plan" : "Stage"} anchor={menu.anchor}
    items={menuItems} onchoose={chooseMenu} onclose={() => (menu = null)} />
{/if}

{#if naming}
  <Ask at={naming.at} label="Save as new plan" submit="Save"
    fields={[{ id: "name", label: "Name", value: "My plan" }]}
    onsubmit={saveAs} onclose={() => (naming = null)} />
{/if}

{#if picker}
  {@const p = picker}
  <div class="float pick" role="dialog" aria-label="Add to stage {p.index + 1}" bind:this={pickerEl}
    style="left: {p.left}px; top: {p.top}px">
    <div class="segmented" role="radiogroup" aria-label="Free or fix">
      <button role="radio" aria-checked={p.side === "free"} class:on={p.side === "free"}
        onclick={() => (picker && (picker.side = "free"))} title="Choose what this stage frees">Free</button>
      <button role="radio" aria-checked={p.side === "fix"} class:on={p.side === "fix"}
        onclick={() => (picker && (picker.side = "fix"))} title="Choose what this stage fixes">Fix</button>
    </div>
    <input class="q" placeholder="Search, for example biso or cell" aria-label="Search parameters"
      bind:value={picker.query} onkeydown={pickFirst}
      title={tip("Type to list matching parameters. The first is added.", "enter")} />
    <div class="opts">
      {#each options.typed as option (option.glob)}
        {@const n = noteFor(option)}
        <p class="og">Glob</p>
        <button class="op" disabled={n.here} title={option.glob} onclick={() => choose(option)}>
          <span class="mono">{option.glob}</span><span class="w">{n.note}</span>
        </button>
      {/each}
      {#if options.groups.length}
        <p class="og">Groups</p>
        {#each options.groups as option (option.glob)}
          {@const n = noteFor(option)}
          <button class="op" disabled={n.here} title={option.glob} onclick={() => choose(option)}>
            <span>{option.name} ({option.count})</span><span class="w">{n.note}</span>
          </button>
        {/each}
      {/if}
      {#if options.parameters.length}
        <p class="og">Parameters</p>
        {#each options.parameters as option (option.glob)}
          {@const n = noteFor(option)}
          <button class="op" disabled={n.here} title={option.glob} onclick={() => choose(option)}>
            <span>{option.name} <span class="mono muted">{option.detail}</span></span><span class="w">{n.note}</span>
          </button>
        {/each}
      {/if}
      {#if !options.typed.length && !options.groups.length && !options.parameters.length}
        <p class="og">{p.side === "fix" && !p.query.trim() ? "Nothing is free yet at this stage." : "Nothing matches."}</p>
      {/if}
    </div>
  </div>
{/if}

{#if settings}
  {@const s = settings}
  <form class="float settings" aria-label={s.index === null ? "Plan settings" : `Stage ${s.index + 1} settings`}
    bind:this={settingsEl} style="left: {Math.min(s.at.x, window.innerWidth - 320)}px; top: {s.at.y}px"
    onsubmit={submitSettings}>
    <div class="grid">
      {#if s.index === null}
        <label for="plan-guard">Correlation guard</label>
        <input id="plan-guard" class="textfield mono" type="number" step="0.01" min="0" max="1"
          bind:value={settings.values.correlation_guard}
          title="Warn when two parameters are correlated more than this" />
      {:else}
        {#each FIELDS as key (key)}
          <label for="stage-{key}"><Help for="stage_fields:{key}">{titleOf(key)}</Help></label>
          {#if key in STAGE_WORD_KEYS}
            <select id="stage-{key}" bind:value={settings.values[key]} title="Set this for the stage">
              <option value="">off</option>
              {#each STAGE_WORD_KEYS[key] as word (word)}<option value={word}>{word}</option>{/each}
            </select>
          {:else}
          <input id="stage-{key}" class="textfield mono" type="number" step={STAGE_INT_WORDS.includes(key) ? 1 : "any"}
            min={key === "max_iter" ? 1 : undefined} placeholder={STAGE_NULLABLE_WORDS.includes(key) ? "default" : undefined}
            bind:value={settings.values[key]} title="Set this for the stage" />
          {/if}
        {/each}
      {/if}
    </div>
    {#if s.error}<p class="bad">{s.error}</p>{/if}
    <div class="foot">
      <button type="button" class="ghost" onclick={() => (settings = null)}
        title={tip("Close without changing anything", "close")}>Cancel</button>
      <button type="submit" title={tip("Keep these settings", "enter")}>Done</button>
    </div>
  </form>
{/if}

<style>
  .plan {
    display: flex;
    flex-direction: column;
    min-height: 0;
    flex: 1 1 auto;
  }

  header {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 8px 12px 6px;
  }

  .sp {
    flex: 1 1 auto;
  }

  .mbtn.name {
    font-weight: 600;
  }

  .edot {
    width: 6px;
    height: 6px;
    border-radius: 3px;
    background: var(--accent-ink);
  }

  .caret,
  .chev {
    width: 10px;
    height: 10px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.6;
    stroke-linecap: round;
    stroke-linejoin: round;
    color: var(--muted);
    flex: none;
  }

  .chev.on {
    transform: rotate(90deg);
  }

  .bad {
    color: var(--bad);
    margin: 2px 12px;
  }

  .scroller {
    flex: 1 1 auto;
    overflow: auto;
    min-height: 0;
    padding-bottom: 12px;
  }

  .stg {
    padding: 10px 12px;
    border-top: 1px solid var(--line);
    background: var(--panel);
  }

  .stg.slide {
    transition: transform 120ms ease;
  }

  .stg.lift {
    position: relative;
    z-index: 2;
    box-shadow: 0 6px 18px color-mix(in srgb, var(--fg) 16%, transparent);
  }

  /* in the narrowest window the facts and buttons take a second line, so the
     name keeps its floor */
  .stg1 {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0 8px;
    min-height: 28px;
  }

  .grip,
  .gripslot {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 18px;
    height: 24px;
    flex: none;
    color: var(--muted);
    cursor: grab;
    touch-action: none;
  }

  .gripslot {
    cursor: default;
  }

  .grip svg {
    width: 12px;
    height: 12px;
    stroke: currentColor;
    stroke-width: 1.4;
    stroke-linecap: round;
  }

  .grip[aria-disabled="true"] {
    cursor: default;
    opacity: 0.45;
  }

  .sn {
    flex: 1 1 0;
    min-width: 9em;
    height: 28px;
    box-sizing: border-box;
    margin-left: -7px;
    padding: 0 6px;
    border: 1px solid transparent;
    border-radius: 6px;
    background: none;
    color: var(--fg);
    font: inherit;
    font-weight: 600;
  }

  @media (hover: hover) {
    .sn:hover:not(:disabled) {
      border-color: var(--line-strong);
    }
  }

  .sn:focus {
    border-color: var(--accent);
    background: var(--bg);
    outline: none;
  }

  .title {
    flex: 1 1 auto;
    font-weight: 600;
  }

  .stg1 > .facts {
    margin-left: auto;
  }

  .facts {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 0 4px;
    height: 24px;
    border: 0;
    background: none;
    color: var(--fg);
    font-weight: 400;
    white-space: nowrap;
  }

  button.facts {
    cursor: pointer;
  }

  .facts .rwp {
    display: inline-flex;
    gap: 4px;
  }

  .facts .num {
    font-family: var(--mono-family);
    min-width: 7ch;
    text-align: right;
  }

  .stg2 {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
    margin: 6px 0 0 26px;
  }

  .verb {
    width: 3.2em;
    color: var(--muted);
  }

  .pt {
    display: inline-flex;
    align-items: center;
    gap: 2px;
    height: 24px;
    padding: 0 2px 0 8px;
    border-radius: 12px;
    background: color-mix(in srgb, var(--fg) 7%, var(--panel));
    color: var(--fg);
  }

  /* Never freed's chips wrap under each other, never under the verb column */
  .bag {
    display: flex;
    flex: 1 1 0;
    flex-wrap: wrap;
    gap: 6px;
    min-width: 0;
  }

  /* a read-only chip (Never freed): no × to make room for */
  .pt.still {
    padding: 0 8px;
  }

  .pt.mono {
    font-family: var(--mono-family);
  }

  .pt.idle {
    color: var(--muted);
    text-decoration: line-through;
    text-decoration-color: var(--muted);
  }

  .pt .x {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 20px;
    height: 20px;
    padding: 0;
    border: 0;
    border-radius: 10px;
    background: none;
    color: var(--muted);
    cursor: pointer;
  }

  .pt .x svg {
    width: 10px;
    height: 10px;
    stroke: currentColor;
    stroke-width: 1.4;
    stroke-linecap: round;
  }

  @media (hover: hover) {
    .pt .x:hover:not(:disabled) {
      background: var(--line-strong);
      color: var(--fg);
    }
  }

  .lists {
    margin: 8px 0 0 26px;
  }

  .lists p {
    margin: 6px 0 2px;
  }

  ul {
    margin: 0;
    padding: 0 0 0 12px;
    list-style: none;
  }

  .mono {
    font-family: var(--mono-family);
  }

  .stg.out .stg2 {
    color: var(--muted);
  }

  .aside {
    padding: 8px 12px;
    border-top: 1px solid var(--line);
  }

  .float {
    position: fixed;
    z-index: 20;
    box-sizing: border-box;
    padding: 10px 12px;
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: 8px;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.18);
  }

  .pick {
    width: 320px;
    max-height: 380px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .pick .segmented {
    flex: none;
    align-self: flex-start;
  }

  .q {
    flex: none;
    height: 30px;
    box-sizing: border-box;
    padding: 0 8px;
    border: 1px solid var(--line-strong);
    border-radius: 6px;
    background: var(--bg);
    color: var(--fg);
    font: inherit;
  }

  .opts {
    overflow-y: auto;
    min-height: 0;
  }

  .og {
    margin: 0;
    padding: 6px 2px 2px;
    color: var(--muted);
  }

  /* `button.op`, an option row, is drawn in `next.css` (WP-2246) */
  /* a parameter's path is one long word: it breaks before the row outgrows
     the list */
  .op > :first-child {
    min-width: 0;
    overflow-wrap: anywhere;
  }

  .op .w {
    flex: none;
    margin-left: auto;
    color: var(--muted);
    white-space: nowrap;
  }

  .settings {
    width: 320px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }

  .grid {
    display: grid;
    grid-template-columns: 1fr 96px;
    gap: 6px 10px;
    align-items: center;
  }

  /* drawn as every dialog field is (`textfield`, next.css) */
  .grid input,
  .grid select {
    width: 100%;
  }

  .foot {
    display: flex;
    justify-content: flex-end;
    gap: 8px;
  }
</style>
