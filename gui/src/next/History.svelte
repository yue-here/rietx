<script lang="ts">
  /**
   * The right panel's History tab (WP-2211, WP-2398, WP-2417): what the person
   * and their agent did, and the way back to any of it. One list, in three
   * views the person chooses between (his ruling of 2026-12-23).
   *
   * - **Timeline**, the default: the runs, edits, offers and notes in the order
   *   they were made.
   * - **Graph**: the same rows, with the lines that show what came from what.
   *   The way to the current fit is drawn whole, and other tries fold under the
   *   row they started from (`./historyGraph.ts`).
   * - **Table**: one row for each step, to sort for the best fit.
   *
   * A row opens to its steps and a step to its details, in place. Its words
   * wrap, and its Rwp and buttons stand at the panel's right edge at every
   * width. The three views share all of these, and what is open.
   *
   * - **Compare** overlays a step's fit on the Pattern graph, through
   *   `GET /api/history/curves`, which replays the step. One step at a time;
   *   a second press clears it. It changes nothing, so it echoes nothing.
   * - **Restore** loads a step's values into the action bar as pending edits
   *   (`./history.ts:restorePlan`). Nothing is written until Apply. A step
   *   whose model differs from the working one cannot be loaded that way, and
   *   the refusal offers Make current instead.
   * - **Accept, Decline… and Go back…** answer an agent's offer.
   * - **A row's menu** (right-click, or the context-menu key) holds the verbs
   *   that act at once. Each tooltip says what the click does with the Python
   *   call on its second line, and the Console echoes the call. Make current
   *   and Compare values… are in an open step's details too, since a menu on
   *   right-click is found by nobody who was not told.
   *
   * While an agent is attached the tab says what it is doing, holds what its
   * offers do here (Approval or Auto) and takes notes to it. It never shows the
   * agent's replies (agent-access, rule 5). The server holds all of it, so a
   * reload loses nothing but a half-typed note. So the tab stays mounted while
   * another is up: it follows the agent's running fit for the graphs, and tells
   * the frame when auto has moved the person's fit.
   */
  import Facts from "../Facts.svelte";
  import { onDestroy, tick, untrack } from "svelte";
  import { api } from "../api";
  import type { LineKind } from "./console";
  import { normalize, type ParamRow } from "../lib/table";
  import { laneColor, passVerdict } from "../lib/history";
  import type { HistoryView } from "../lib/prefs.svelte";
  import Ask, { type AskField } from "./Ask.svelte";
  import Menu, { type MenuAt, type MenuEntry } from "./Menu.svelte";
  import HistoryDiff from "./HistoryDiff.svelte";
  import NoteBox from "./NoteBox.svelte";
  import {
    DIFF_W, answerText, freeText, gofText, nodeFacts, NARROW_W, nodeName, noteText, overlay, paneSpot,
    restoreCount, restorePlan, LANE_PX, ROW_PX, ROW_W, TIGHT_RAIL, rwpText, sortNodes, stepName, WIDE_W, whenText,
    type HistoryNode, type HistoryPayload, type Overlay, type RestorePlan, type SortBy,
  } from "./history";
  import {
    AGED, HELD_WORDS, MODES, WHO, changeText, changes, doingText, feed, isLeft, liveText, movedOnText, outOfView,
    rangeText, rowsText, stateText, turnTitle, type Agent, type AgentMode, type Doing, type Item, type Live, type Turn,
  } from "./agent";
  import { cameBackTo, foldsHolding, foldText, graph as graphOf, isNoted, laneX, parentage, rails, type Fold } from "./historyGraph";
  import type { Watch } from "./watch";

  let {
    head,
    stamp = 0,
    busy = false,
    applying = false,
    active = true,
    view = "timeline",
    compared = null,
    range = null,
    say,
    onview = () => {},
    oncompare,
    onrestore,
    onmoved,
    onanswered = () => {},
    onlive = () => {},
    onagent = () => {},
    onout = () => {},
    watch = null,
    onshow = () => {},
  }: {
    /** the working state's step: the list re-reads when it moves */
    head: string | null;
    /** the state frame's counter: rises when the server has something new to
     *  say of an agent */
    stamp?: number;
    busy?: boolean;
    /** the window's edits are on their way: a step taken now would move what
     *  they, or the run after them, start from (WP-2378) */
    applying?: boolean;
    /** the tab is on screen */
    active?: boolean;
    view?: HistoryView;
    /** the step whose fit is overlaid on the pattern */
    compared?: string | null;
    /** the 2θ range in view, which a note carries */
    range?: [number, number] | null;
    say: (kind: LineKind, text: string, script?: string | null) => void;
    onview?: (view: HistoryView) => void;
    /** overlay a step's curve, or clear it with null */
    oncompare: (compare: Overlay | null) => void;
    /** put a step's values into the pending edits */
    onrestore: (plan: RestorePlan) => void;
    /** the head moved from `from` to `node`: the window re-reads the
     *  project, and ⌘Z does not take this move back (`undo.ts`) */
    onmoved: (node: string, from: string | null) => void;
    /** an answer to an offer, or Auto, moved the head: ⌘Z takes it back */
    onanswered?: () => void;
    /** the agent's running fit at its last stage, for the graphs */
    onlive?: (live: Overlay | null) => void;
    onagent?: (agent: Agent) => void;
    /** the waiting offers whose answers are not in sight, while the tab is on
     *  screen (WP-2409) */
    onout?: (nodes: string[]) => void;
    /** set while the window watches another process's project (WP-2391):
     *  `head` is then the step on screen, the project's own is the current
     *  one, and a row offers Show where an editing window offers Restore.
     *  An agent works with an editing window alone */
    watch?: Watch | null;
    /** show one step, or follow the newest again with null */
    onshow?: (node: string | null) => void;
  } = $props();

  const VIEWS: [HistoryView, string, string][] = [
    ["timeline", "Timeline", "List what was done, oldest first"],
    ["graph", "Graph", "Draw what came from what"],
    ["table", "Table", "List every step with its numbers"],
  ];

  let payload = $state.raw<HistoryPayload | null>(null);
  let agent = $state.raw<Agent | null>(null);
  let live = $state.raw<Live | null>(null);
  let doing = $state.raw<Doing | null>(null);
  let error = $state("");
  let note = $state("");
  let acting = $state(false);
  let stopping = $state<string | null>(null);
  let menu = $state<{ at: MenuAt; node: HistoryNode; back: HTMLElement | null } | null>(null);
  let ask = $state<{ at: { x: number; y: number }; node: HistoryNode; verb: "name" | "note" | "branch" } | null>(null);
  let declining = $state<{ at: { x: number; y: number }; turn: Turn; answer: "decline" | "go_back" } | null>(null);
  let modeAt = $state<MenuAt | null>(null);
  let control = $state<HTMLButtonElement>();

  const nodes = $derived(payload?.nodes ?? []);
  const turns = $derived(payload?.turns ?? []);
  const current = $derived(payload?.head ?? null);
  const kin = $derived(parentage(nodes, turns));
  const byId = $derived(kin.byId);
  const waiting = $derived(new Set(agent?.waiting ?? []));
  const attached = $derived(!!agent?.attached);
  const mode = $derived(MODES.find((m) => m.id === agent?.mode) ?? MODES[0]);
  const working = $derived(!!live || doing?.state === "working");

  // -- what is open, which every view reads ------------------------------------

  let openTurns = $state.raw<ReadonlySet<string>>(new Set());
  let openSteps = $state.raw<ReadonlySet<string>>(new Set());
  let openFolds = $state.raw<ReadonlySet<string>>(new Set());
  /** the row opened last, which a change of view keeps in its place */
  let lastOpened: string | null = null;

  const flip = (set: ReadonlySet<string>, id: string, on = !set.has(id)) => {
    const next = new Set(set);
    if (on) next.add(id);
    else next.delete(id);
    return next;
  };

  function toggleTurn(t: Turn, on = !openTurns.has(t.id)) {
    openTurns = flip(openTurns, t.id, on);
    // a row of one step opens straight to its details
    if (t.nodes.length === 1) openSteps = flip(openSteps, t.tip, on);
    if (on) lastOpened = t.tip;
  }

  function toggleStep(id: string, on = !openSteps.has(id)) {
    openSteps = flip(openSteps, id, on);
    const t = kin.turnOf.get(id);
    if (t && (on || t.nodes.length === 1)) openTurns = flip(openTurns, t.id, on);
    if (on) lastOpened = id;
  }

  // -- the rows ----------------------------------------------------------------

  /** A row of the Timeline or the Graph: a turn, words that made no step, or a
   *  fold of the Graph's. */
  type Line = { key: string; item?: Item; fold?: Fold; from?: string };

  const g = $derived(graphOf({ nodes, turns, notes: agent?.notes ?? [], rows: agent?.rows ?? [], head: current,
                               waiting, opened: openFolds }));
  const lines = $derived.by((): Line[] => {
    if (view === "table") return [];
    if (view === "graph")
      return g.rows.flatMap((r): Line[] => ("fold" in r ? [{ key: r.key, fold: r.fold }]
        : [{ key: r.key, item: { key: r.key, turn: r.turn }, from: r.from },
           ...feed([], r.sits.notes, r.sits.rows).map((item) => ({ key: item.key, item }))]));
    let above: Turn | null = null;
    return feed(turns, agent?.notes ?? [], agent?.rows ?? []).map((item) => {
      if (!("turn" in item)) return { key: item.key, item };
      const from = cameBackTo(item.turn, above, kin.from(item.turn));
      above = item.turn;
      return { key: item.key, item, from };
    });
  });

  let sort = $state<{ by: SortBy; down: boolean }>({ by: "id", down: false });
  const sorted = $derived(view === "table" ? sortNodes(nodes, sort.by, sort.down) : []);

  /** The Graph's turns on screen. A fit that moves, or an answer, can leave a
   *  branch with nothing to keep it drawn; its fold then starts open, since a
   *  row the person is looking at never goes by itself. */
  let shown = new Set<string>();
  $effect(() => {
    if (view !== "graph") {
      shown = new Set();
      return;
    }
    const gone = g.folds.filter((f) => !f.open && f.turns.some((id) => shown.has(id)));
    if (gone.length) openFolds = new Set([...openFolds, ...gone.map((f) => f.at)]);
    else shown = new Set(g.rows.flatMap((r) => ("turn" in r ? [r.turn.id] : [])));
  });

  /** Folding closes the rows within, so opening it again shows the short list. */
  function setFolds(folds: readonly Fold[], open: boolean) {
    const at = new Set(openFolds), within = new Set(folds.flatMap((f) => f.turns));
    for (const f of folds) if (open) at.add(f.at); else at.delete(f.at);
    if (!open) {
      for (const id of within) shown.delete(id);
      const steps = new Set(turns.filter((t) => within.has(t.id)).flatMap((t) => t.nodes));
      openTurns = new Set([...openTurns].filter((id) => !within.has(id)));
      openSteps = new Set([...openSteps].filter((id) => !steps.has(id)));
    }
    openFolds = at;
  }
  const allOpen = $derived(g.folds.every((f) => f.open));

  // -- widths -------------------------------------------------------------------------

  /** the step the value diff is of */
  let diffOf = $state<string | null>(null);
  /** The tab's width, which says where the diff goes and how a row is drawn. */
  let tabW = $state(0);
  const spot = $derived(paneSpot(tabW));
  const listW = $derived(diffOf && spot === "beside" ? tabW - DIFF_W : tabW);
  /** no room for a title beside its numbers and buttons */
  const narrow = $derived(listW > 0 && listW < (view === "table" ? NARROW_W : ROW_W));
  /** nor for the Rwp a row started from */
  const tight = $derived(listW > 0 && listW < NARROW_W);
  /** A lane's width: narrower where many are open at once, so a row's words
   *  keep the width they have with three. */
  const lane = $derived(Math.min(LANE_PX, (tight ? TIGHT_RAIL : 8 * LANE_PX) / g.lanes));
  /** the numbers the Table has room for; a step's details hold them all */
  const wide = $derived(!listW || listW >= WIDE_W);

  // -- the drawn lines -----------------------------------------------------------

  /** The middle of each row's first line, measured, since a row is as tall as
   *  its words and its details; null until a browser has laid them out. */
  let rowAt = $state.raw<number[] | null>(null);
  const rowY = $derived((row: number) => (rowAt?.length === g.rows.length ? rowAt[row] : ROW_PX / 2 + row * ROW_PX));
  const drawn = $derived(view === "graph" ? rails(g, rowY, lane) : []);
  let rowsEl = $state<HTMLElement>();
  function measureRows() {
    if (!rowsEl?.offsetParent || view !== "graph") return; // folded away: nothing is laid out
    const at = [...rowsEl.querySelectorAll<HTMLElement>(":scope > [data-mark] > .id")].map((id) => id.offsetTop + id.offsetHeight / 2);
    if (!rowAt || at.length !== rowAt.length || at.some((y, i) => y !== rowAt![i])) rowAt = at;
  }
  $effect(() => {
    if (!rowsEl) return;
    // the words of one row can change without the list's height changing
    const sized = new ResizeObserver(measureRows);
    sized.observe(rowsEl);
    return () => sized.disconnect();
  });

  // -- where the list stands -------------------------------------------------------

  let list = $state<HTMLElement>();
  /** the current step whose row was last brought into view */
  let kept: string | null = null;
  /** the list stood at its end when last on screen */
  let atEnd = true;
  const nearEnd = () => !list || list.scrollHeight - list.scrollTop - list.clientHeight < 40;

  /** The row that shows a step in the view that is up. */
  function rowOf(id: string | null): HTMLElement | null {
    if (!list || !id) return null;
    return list.querySelector<HTMLElement>(`[data-node="${CSS.escape(id)}"]`)
      ?? list.querySelector<HTMLElement>(`[data-turn="${CSS.escape(kin.turnOf.get(id)?.id ?? "")}"]`);
  }

  function inSight(el: Element | null | undefined): boolean {
    if (!el || !list) return false;
    const box = el.getBoundingClientRect(), room = list.getBoundingClientRect();
    return box.bottom > room.top && box.top < room.bottom;
  }

  /** A long history opens at its end, with the current step in sight. After
   *  that a list left at its end follows it, and the current step is followed
   *  while its row is on screen, or where the person moved it from this list;
   *  a person reading elsewhere is left there. */
  let went = false;
  function land(end: boolean, seen: boolean) {
    if (!list?.clientHeight || !active) return;
    if (end) list.scrollTop = list.scrollHeight;
    if (current !== kept && (kept === null || seen || went)) rowOf(current)?.scrollIntoView({ block: "nearest" });
    if (current !== kept) went = false;
    if (current) kept = current;
  }

  $effect(() => {
    if (!active) return;
    // a tab that was hidden had no height to scroll
    untrack(() => land(atEnd, true));
  });

  /** The view changes under the row the person is at: the one they opened last
   *  while it is on screen, else the current step's, else the topmost. */
  async function setView(next: HistoryView) {
    if (next === view) return;
    const room = list?.getBoundingClientRect().top ?? 0;
    const top = [...(list?.querySelectorAll<HTMLElement>("[data-tip], [data-node]") ?? [])].find(inSight);
    const at = [lastOpened, current].find((id) => inSight(rowOf(id))) ?? top?.dataset.node ?? top?.dataset.tip ?? null;
    const was = rowOf(at)?.getBoundingClientRect().top ?? room;
    if (next === "table") {
      // a row open to its steps and to none of them is its last step here
      const tips = turns.filter((t) => openTurns.has(t.id) && !t.nodes.some((id) => openSteps.has(id))).map((t) => t.tip);
      if (tips.length) openSteps = new Set([...openSteps, ...tips]);
    } else if (next === "graph") {
      const hidden = foldsHolding(g.folds, openTurns);
      if (hidden.length) openFolds = new Set([...openFolds, ...hidden]);
    }
    onview(next);
    await tick();
    const row = rowOf(at);
    if (!row || !list) return;
    list.scrollTop += row.getBoundingClientRect().top - Math.max(was, room);
    row.scrollIntoView({ block: "nearest" });
  }

  /** The waiting offers whose answers are not in sight, as last told to the
   *  frame. A tab off screen cuts nothing: the frame says its offer anyway. */
  let out = "";
  function measureAnswers() {
    const cut: string[] = [];
    if (active && list) {
      const room = list.getBoundingClientRect();
      for (const id of waiting) {
        const el = list.querySelector<HTMLElement>(`[data-answers="${CSS.escape(id)}"]`);
        if (!el || outOfView(el.getBoundingClientRect(), room)) cut.push(id);
      }
    }
    const key = cut.join(" ");
    if (key === out) return;
    out = key;
    onout(cut);
  }
  let measuring = 0;
  function remeasure() {
    if (!measuring) measuring = requestAnimationFrame(() => ((measuring = 0), measureAnswers()));
  }
  // the list scrolls, changes size, or its rows change
  $effect(() => {
    const el = list;
    if (!el) return;
    const sized = new ResizeObserver(remeasure);
    sized.observe(el);
    const scrolled = () => {
      if (el.clientHeight) atEnd = nearEnd();
      remeasure();
    };
    el.addEventListener("scroll", scrolled, { passive: true });
    return () => {
      sized.disconnect();
      el.removeEventListener("scroll", scrolled);
      cancelAnimationFrame(measuring);
      measuring = 0;
    };
  });
  $effect(() => {
    void [lines, sorted, waiting, openTurns, openSteps, live, doing, note, active, narrow, current];
    void tick().then(() => (measureRows(), remeasure()));
  });

  /** Bring a waiting offer's row into view, its answers whole. */
  export async function reveal(node: string) {
    const find = () => list?.querySelector<HTMLElement>(`[data-answers="${CSS.escape(node)}"]`);
    if (!find()) toggleStep(node, true); // the Table has them in the opened row
    await tick();
    rowOf(node)?.scrollIntoView({ block: "nearest" });
    find()?.scrollIntoView({ block: "nearest" });
  }

  // -- reading -------------------------------------------------------------------

  let loading = 0;
  /** The agent's steps this page has told of; null before the first answer,
   *  since the page has then just read the project itself. */
  let told: Set<string> | null = null;

  /** Read the history and what an agent did. It still shows without the second. */
  async function load() {
    const seq = ++loading;
    try {
      const [h, a] = await Promise.all([api.history() as Promise<HistoryPayload>, watch ? null : api.agent().catch(() => null)]);
      // an answer on its way is read after it
      if (seq !== loading || acting) return;
      const end = nearEnd() && (!active || !!list?.clientHeight), seen = inSight(rowOf(kept));
      error = "";
      if (a) take(a, h);
      else payload = h;
      void tick().then(() => land(end, seen));
    } catch (exc) {
      if (seq !== loading) return;
      payload = null;
      error = (exc as Error).message;
    }
  }

  $effect(() => {
    void head;
    // the other process writes while an older step is shown
    void watch?.live_head;
    void watch?.reads;
    void stamp;
    void load();
  });

  /** Every answer comes through here, since auto may have moved the fit before
   *  any of them. `mine` is the person's own move, which `answer` reads. */
  function take(a: Agent, h: HistoryPayload | null = null, mine = false) {
    const at = a.taken?.node ?? null, first = told === null;
    const fresh = at !== null && !told?.has(at);
    told ??= new Set();
    if (at !== null) told.add(at);
    agent = a;
    doing = a.agent;
    if (h) payload = h;
    onagent(a);
    if (mine || first || !fresh) return;
    // it landed by itself, so it opens with its reason showing
    const turn = h?.turns.find((t) => t.tip === at);
    if (turn) openTurns = flip(openTurns, turn.id, true);
    say("comment", `# An agent's proposal became the current step: ${a.taken!.why}`);
    say("call", `ref.checkout(${JSON.stringify(at)})`);
    onanswered();
  }

  // a step the history no longer holds, after another project opened
  $effect(() => {
    if (compared && payload && !byId.has(compared)) oncompare(null);
  });

  /** The page's clock, in seconds, for the age of what the agent last did
   *  (WP-2409). It ticks only while the words shown can age. */
  const AGE_TICK_MS = 5000; // the age is said in minutes
  let now = $state(Date.now() / 1000);
  const aging = $derived(!live && attached && !!doing?.since && AGED.has(doing.state));
  $effect(() => {
    if (!aging) return;
    now = Date.now() / 1000;
    const clock = setInterval(() => (now = Date.now() / 1000), AGE_TICK_MS);
    return () => clearInterval(clock);
  });

  /** The fit in the agent's copy has no event here, so the page asks for it. */
  $effect(() => {
    if (!attached) return;
    let timer: ReturnType<typeof setTimeout>, gone = false;
    const look = async () => {
      let next = 1000;
      try {
        // untracked: this effect is the poll's own, and a curve would restart it
        const said = await api.agentLive(untrack(() => live?.written ?? null)) as { run: Live | null; agent: Doing };
        if (gone) return;
        follow(said.run);
        doing = said.agent;
        if (said.run) next = 400;
      } catch {
        // the server is closing, or the project did
      }
      if (!gone) timer = setTimeout(look, next);
    };
    void look();
    return () => {
      gone = true;
      clearTimeout(timer);
      untrack(() => follow(null));
    };
  });

  function follow(run: Live | null) {
    const was = live, end = nearEnd();
    if (run?.curve) {
      const { two_theta, y_calc, delta } = run.curve;
      onlive({ id: run.id, label: "Agent's fit", tt: Float64Array.from(two_theta), y: Float64Array.from(y_calc),
               delta: Float64Array.from(delta, (d) => d ?? NaN) });
    } else if (was?.written != null && (!run || run.written == null)) onlive(null);
    live = run;
    if (!was && run && end) void tick().then(() => land(true, false));
  }

  // -- Compare and Restore ---------------------------------------------------------

  /** Counts what makes a Compare still on its way stale: the next one, an
   *  answer, and another project. */
  let comparing = 0;
  onDestroy(() => comparing++);

  async function compare(node: HistoryNode) {
    note = "";
    const seq = ++comparing;
    if (compared === node.id) {
      oncompare(null);
      return;
    }
    try {
      const drawn = await overlay(node);
      if (seq !== comparing) return;
      const label = node.id === agent?.taken?.from ? "Your own fit" : waiting.has(node.id) ? "Proposed fit" : drawn.label;
      oncompare({ ...drawn, label });
    } catch (exc) {
      if (seq !== comparing) return;
      note = `Compare refused: ${(exc as Error).message}`;
    }
  }

  async function restore(node: HistoryNode) {
    note = "";
    if (!current || node.id === current) return;
    let plan: RestorePlan;
    try {
      const [diff, params] = await Promise.all([api.historyDiff(node.id, current), api.params()]);
      plan = restorePlan(diff.diff, normalize(params.parameters) as ParamRow[]);
    } catch (exc) {
      note = `Restore refused: ${(exc as Error).message}`;
      return;
    }
    if (plan.missing.length) {
      const n = plan.missing.length;
      note = `${node.id} has a different model: ${n} parameter${n === 1 ? "" : "s"} exist in only one of the two`
        + ` (${plan.missing.slice(0, 3).join(", ")}${n > 3 ? ", …" : ""}). Make current loads it whole.`;
      offer = node.id;
      return;
    }
    const count = restoreCount(plan);
    if (!count) {
      note = `${node.id} has the working values already.`;
      return;
    }
    onrestore(plan);
    // the edits land on a tab that is not up, so the list says what the press did
    note = `${node.id}'s values are ${count} pending edit${count === 1 ? "" : "s"} now. Apply or Refine sets them.`;
    say("comment", `# ${node.id}'s values loaded as ${count} pending edit${count === 1 ? "" : "s"}; Apply sets them`);
  }

  /** The step a refused Restore offers to make current, in the note's button. */
  let offer = $state<string | null>(null);
  $effect(() => {
    if (!note) offer = null;
  });

  async function makeCurrent(id: string) {
    note = "";
    // read before the call: the run frame may report the move first
    const from = head;
    try {
      await api.checkout(id);
      say("call", `ref.checkout(${JSON.stringify(id)})`);
      went = true;
      onmoved(id, from);
    } catch (exc) {
      note = (exc as Error).message;
    }
  }

  // -- the person's side of an agent's work ------------------------------------------

  async function answer(turn: Turn, what: "accept" | "decline" | "go_back", reason = ""): Promise<string> {
    if (acting) return "";
    acting = true;
    comparing++;
    note = "";
    const { tip } = turn, from = agent?.taken?.from;
    const overlaid = compared !== null && compared === (what === "go_back" ? from : tip);
    try {
      take(await api.agentAnswer(tip, what, reason), null, what !== "decline");
      // what it was held against is on screen now, or is no longer offered
      if (overlaid) oncompare(null);
      if (what === "decline") {
        say("call", `p.history.annotate(${JSON.stringify(tip)}, notes={"proposal_answer": "declined"})`);
      } else {
        went = true;
        say("call", `ref.checkout(${JSON.stringify(what === "accept" ? tip : from)})`);
        onanswered();
      }
      return "";
    } catch (exc) {
      return (note = (exc as Error).message);
    } finally {
      acting = false;
      // a frame that arrived meanwhile was not read
      void load();
    }
  }

  function askWhy(event: MouseEvent, turn: Turn, what: "decline" | "go_back") {
    const r = (event.currentTarget as HTMLElement).getBoundingClientRect();
    declining = { at: { x: r.left, y: r.bottom + 4 }, turn, answer: what };
  }

  async function send(text: string): Promise<boolean> {
    acting = true;
    note = "";
    try {
      take(await api.agentNote(text, range));
      void tick().then(() => land(true, false));
      return true;
    } catch (exc) {
      note = (exc as Error).message;
      return false;
    } finally {
      acting = false;
      void load();
    }
  }

  async function stop(run: string) {
    stopping = run;
    try {
      await api.agentStop(run);
    } catch (exc) {
      stopping = null;
      note = (exc as Error).message;
    }
  }

  async function setMode(id: string) {
    note = "";
    try {
      take(await api.agentMode(id as AgentMode));
    } catch (exc) {
      note = (exc as Error).message;
    }
  }

  function openMode() {
    if (modeAt) return (modeAt = null);
    const r = control!.getBoundingClientRect();
    modeAt = { x: r.left, y: r.bottom + 4 };
  }

  /** The mode menu's rows, for the palette too. */
  export function menuRows() {
    return MODES.map((m) => ({ id: m.id, label: `${m.label}: ${m.does}`, title: m.says, radio: true,
                               checked: m.id === mode.id }));
  }
  export function runMenuRow(id: string) {
    void setMode(id);
  }

  // -- the value diff ------------------------------------------------------------------

  /** how many were asked for: each starts against the current step */
  let diffs = $state(0);
  $effect(() => {
    if (diffOf && !byId.has(diffOf)) diffOf = null;
  });
  /** The step's details are open under it, so × returns to them. */
  function openDiff(node: HistoryNode) {
    toggleStep(node.id, true);
    diffOf = node.id;
    diffs += 1;
  }

  // -- a row's keys, click and menu --------------------------------------------------------

  /** A click on a row opens or closes it. A click on one of its buttons, in
   *  the details, where words are selected to copy, or on a step within it,
   *  does not. */
  function pick(event: MouseEvent, toggle: () => void) {
    const on = (event.target as HTMLElement).closest("button:not(.pick), .dt, .stp");
    if (!on || on === event.currentTarget) toggle();
  }

  function openMenu(event: MouseEvent | KeyboardEvent, node: HistoryNode | undefined) {
    if (!node) return;
    event.preventDefault();
    event.stopPropagation(); // a step's menu is not its row's
    const box = (event.currentTarget as HTMLElement).getBoundingClientRect();
    const at = event instanceof MouseEvent && event.clientX
      ? { x: event.clientX, y: event.clientY } : { x: box.left + 24, y: Math.min(box.bottom, box.top + ROW_PX) };
    // Esc puts a keyboard's focus back on the row it came from
    menu = { at, node, back: event instanceof MouseEvent ? null : (event.currentTarget as HTMLElement) };
  }

  const menuKey = (event: KeyboardEvent) => event.key === "ContextMenu" || (event.key === "F10" && event.shiftKey);

  function rowKey(event: KeyboardEvent, node: HistoryNode) {
    if (menuKey(event)) openMenu(event, node);
    else if ((event.key === "Enter" || event.key === " ") && event.target === event.currentTarget) {
      event.preventDefault();
      toggleStep(node.id);
    }
  }

  /** The newest step is followed, never pinned: the next one takes its place. */
  function show(node: HistoryNode) {
    onshow(node.id === current ? null : node.id);
  }

  const call = (id: string) => JSON.stringify(id);

  function menuItems(node: HistoryNode): MenuEntry[] {
    const isHead = node.id === current;
    if (watch) return [
      { id: "values", label: "Compare values…", disabled: isHead,
        title: isHead ? "This is the current state" : "Show which values differ from the current state" },
      { id: "show", label: "Show this step", disabled: node.id === head },
    ];
    return [
      { id: "values", label: "Compare values…", disabled: isHead,
        title: isHead ? "This is the current state"
          : `Show which values differ from the current state\np.history.diff(${call(node.id)}, ${call(current ?? "")})` },
      "-",
      { id: "current", label: "Make current", disabled: busy || applying || isHead,
        title: isHead ? "This is the current state"
          : `Make this the working state now\nref.checkout(${call(node.id)})` },
      { id: "branch", label: "Branch from here…", disabled: busy || applying,
        title: `Make this current and name it: the next run starts a branch here\nref.checkout(${call(node.id)})` },
      "-",
      { id: "name", label: "Name…", disabled: busy,
        title: `Give this step a name\np.history.tag(${call(node.id)}, "…")` },
      { id: "note", label: "Note…", disabled: busy,
        title: `Write a note on this step\np.history.annotate(${call(node.id)}, label="…")` },
    ];
  }

  function choose(id: string) {
    const target = menu;
    if (!target) return;
    if (id === "values") openDiff(target.node);
    else if (id === "show") show(target.node);
    else if (id === "current") void makeCurrent(target.node.id);
    else ask = { at: target.at, node: target.node, verb: id as "name" | "note" | "branch" };
  }

  const askFields = (a: NonNullable<typeof ask>): AskField[] =>
    a.verb === "note"
      ? [{ id: "text", label: "Note", value: a.node.label ?? "" }]
      : [{ id: "text", label: "Name", value: "" }];

  async function submitAsk(values: Record<string, string>): Promise<string> {
    const a = ask;
    if (!a) return "";
    const text = (values.text ?? "").trim();
    const id = a.node.id;
    try {
      if (a.verb === "note") {
        await api.annotate(id, { label: text });
        say("call", `p.history.annotate(${call(id)}, label=${JSON.stringify(text)})`);
        await load();
      } else if (a.verb === "name") {
        if (!text) return "A name is needed";
        await api.tag(id, text);
        say("call", `p.history.tag(${call(id)}, ${JSON.stringify(text)})`);
        await load();
      } else {
        const from = head;
        await api.branch(id, text);
        if (text) say("call", `p.history.tag(${call(id)}, ${JSON.stringify(text)})`);
        say("call", `ref.checkout(${call(id)})`);
        went = true;
        onmoved(id, from);
      }
      return "";
    } catch (exc) {
      return (exc as Error).message;
    }
  }

  // -- what a row says ------------------------------------------------------------------------

  function stateOf(t: Turn): string {
    if (t.tip !== current && t.nodes.includes(current ?? "")) return `current at ${current}`;
    // whether it still waits is known where it can be answered
    if (watch && t.kind === "proposal" && !t.answer && !t.current && t.tip !== current) return "proposed";
    const words = stateText(t, current, waiting.has(t.tip));
    return view === "graph" && words === "continued below" ? "" : words;
  }

  /** The words written on a closed row's steps. */
  function noteLines(t: Turn): string[] {
    const own = t.nodes.map((id) => byId.get(id)).filter((n) => n !== undefined);
    const words = t.kind !== "proposal" && own.length === 1 ? [noteText(own[0])]
      : own.filter((n) => isNoted(n, t.kind === "proposal")).map((n) => n.label);
    return words.filter((w) => w && w !== turnTitle(t, byId));
  }
  const tagsOf = (t: Turn) => t.nodes.flatMap((id) => byId.get(id)?.tags ?? []);

  const sortTitle = (label: string) => `Sort by ${label}`;
  function sortOn(by: SortBy) {
    sort = { by, down: sort.by === by ? !sort.down : false };
  }
</script>

{#snippet chev(open: boolean)}<svg class="chev" class:open viewBox="0 0 16 16" aria-hidden="true"><path
  d="M4.5 6.25 8 9.75l3.5-3.5" /></svg>{/snippet}

{#snippet actions(node: HistoryNode)}
  {#if node.kind !== "root"}
    <!-- a curve is a replay, refused while a run is in flight; taking one off is not -->
    <button class="ib words act" aria-pressed={compared === node.id} disabled={busy && !watch && compared !== node.id}
      title="Overlay this fit on the pattern" onclick={() => compare(node)}>Compare</button>
    {#if !watch}
    <button class="ib words act" disabled={busy || node.id === current} title={node.id === current
      ? "This is the current state" : "Load this fit's values as pending edits"}
      onclick={() => restore(node)}>Restore</button>
    {/if}
  {/if}
  {#if watch}
    <button class="ib words act" aria-pressed={node.id === head}
      title="Show this step in every panel" onclick={() => show(node)}>Show</button>
  {/if}
{/snippet}

{#snippet answers(t: Turn)}
  {#if waiting.has(t.tip) || isLeft(t)}
    {#if agent?.held[t.tip] && waiting.has(t.tip) && HELD_WORDS[agent.held[t.tip]]}<span class="line">{HELD_WORDS[agent.held[t.tip]]}</span>{/if}
    {#if movedOnText(t, current, byId)}<span class="line">{movedOnText(t, current, byId)}</span>{/if}
    {#if !watch}
    <!-- the status bar brings a waiting one's buttons into view -->
    <span class="answers" data-answers={waiting.has(t.tip) ? t.tip : undefined}>
      <button class="ghost" disabled={busy || applying || acting} onclick={() => answer(t, "accept")}
        title={`Make it the current step\nref.checkout("${t.tip}")`}>Accept</button>
      {#if waiting.has(t.tip)}
      <button class="ghost" disabled={acting} onclick={(e) => askWhy(e, t, "decline")}
        title="Keep your own fit, and say why if you like. You can still accept it later">Decline…</button>
      {/if}
    </span>
    {/if}
  {:else if agent?.taken && t.tip === agent.taken.node}
    {@const mine = byId.get(agent.taken.from)}
    <span class="answers">
      {#if mine}<button class="ghost" aria-pressed={compared === mine.id} disabled={busy && compared !== mine.id}
        title="Overlay your own fit on the pattern" onclick={() => compare(mine)}>Compare with yours</button>{/if}
      <button class="ghost" disabled={busy || applying || acting} onclick={(e) => askWhy(e, t, "go_back")}
        title={`Return to your own step. The agent's stays in History\nref.checkout("${agent.taken.from}")`}>Go back…</button>
    </span>
  {/if}
{/snippet}

<!-- `said` is what the row above says already -->
{#snippet details(n: HistoryNode, said: (string | null | undefined)[] = [])}
  <section class="dt" aria-label="Step details">
    {#if noteText(n) !== n.label && !said.includes(noteText(n))}<p class="whole">{noteText(n)}</p>{/if}
    {#if n.label && !said.includes(n.label)}<p class="whole">{n.label}</p>{/if}
    <div class="facts"><Facts facts={nodeFacts(n)} /></div>
    <p class="mono call">{n.api_call}</p>
    {#if passVerdict(n)}<p class="muted">{passVerdict(n)}.</p>{/if}
    {#each n.diagnostics as d, i (i)}
      <p class="dg"><span class="code" data-level={d.level}>{d.code}</span> {d.message}{#if d.where?.length}{" "}<span
        class="mono muted">{d.where.slice(0, 3).join(" ")}{d.where.length > 3 ? " …" : ""}</span>{/if}</p>
    {:else}
      <p class="muted">No diagnostics</p>
    {/each}
    {#if n.id !== current}
      <p class="more">
        {#if !watch}<button class="ghost" disabled={busy || applying} onclick={() => makeCurrent(n.id)}
          title={`Make this the working state now\nref.checkout(${call(n.id)})`}>Make current</button>{/if}
        <button class="ghost" onclick={() => openDiff(n)}
          title="Show which values differ from the current state">Compare values…</button>
      </p>
    {/if}
  </section>
{/snippet}

<!-- a step within its row -->
{#snippet stepRow(n: HistoryNode, t: Turn)}
  {@const open = openSteps.has(n.id)}
  {@const said = [t.title, t.why]}
  <div class="stp" class:cmp={n.id === compared && n.id !== current} role="presentation" data-node={n.id} title={n.api_call}
    onclick={(e) => pick(e, () => toggleStep(n.id))} oncontextmenu={(e) => openMenu(e, n)}>
    <span class="id">{n.id}</span>
    <span class="what"><button class="pick" aria-expanded={open} title={open ? "Hide its details" : "Show its details"}
      onkeydown={(e) => menuKey(e) && openMenu(e, n)}>{stepName(n)}{@render chev(open)}</button>{#each n.tags as tag (tag)}<span
        class="tag">{tag}</span>{/each}{#if n.id === current && n.id !== t.tip}<span class="tag">current</span>{/if}</span>
    <span class="num mono">{n.rwp == null ? "" : rwpText(n.rwp)}</span>
    <span class="acts">{@render actions(n)}</span>
    {#if !open && noteText(n) && !said.includes(noteText(n))}<span class="under note-text">{noteText(n)}</span>{/if}
    {#if open}{@render details(n, said)}{/if}
  </div>
{/snippet}

{#snippet turnRow(t: Turn, from: string)}
  {@const open = openTurns.has(t.id)}
  {@const one = t.nodes.length === 1}
  {@const tip = byId.get(t.tip)}
  {@const state = stateOf(t)}
  <div class="row" class:cur={t.nodes.includes(current ?? "")} class:cmp={t.tip === compared && t.tip !== current}
    class:off={!t.current && !waiting.has(t.tip)} role="presentation" data-turn={t.id} data-tip={t.tip}
    data-node={one ? t.tip : undefined} data-mark={view === "graph" ? "" : undefined}
    onclick={(e) => pick(e, () => toggleTurn(t))} oncontextmenu={(e) => openMenu(e, tip)}>
    <span class="id">{t.tip}</span>
    <span class="who">{WHO[t.who ?? ""] ?? ""}</span>
    <span class="what"><button class="pick" aria-expanded={open}
      title={`${open ? "Hide" : "Show"} its ${one ? "details" : "steps"}`} onkeydown={(e) => menuKey(e) && openMenu(e, tip)}
      ><span class="title">{turnTitle(t, byId)}</span>{@render chev(open)}</button>{#each tagsOf(t) as tag (tag)}<span
        class="tag">{tag}</span>{/each}{#if state}<span class="tag state">{state}</span>{/if}{#if from}<span
        class="tag from">from {from}</span>{/if}</span>
    <span class="num mono">{t.kind === "edits" ? "" : tight ? changeText(null, t.rwp_after) : changeText(t.rwp_before, t.rwp_after)}</span>
    <span class="acts">{#if tip}{@render actions(tip)}{/if}</span>
    <div class="under">
      {#if t.kind === "proposal"}{#each changes(t) as line (line)}<span class="line">{line}</span>{/each}{/if}
      {#if !open}{#each noteLines(t) as words, i (i)}<span class="note-text">{words}</span>{/each}{:else}
        {#if t.why && t.why !== t.title}<p class="why">{t.why}</p>{/if}
        {#if t.reason && t.answer}<p class="why">You said: {t.reason}</p>{/if}
        {#if t.freed || t.held}<span class="line">{[t.freed ? `${t.freed} freed` : "", t.held ? `${t.held} fixed` : ""]
          .filter(Boolean).join(", ")}</span>{/if}
      {/if}
      {@render answers(t)}
    </div>
    {#if open}
      {#if one}{#if tip}{@render details(tip, [t.title, t.why])}{/if}
      {:else}{#each t.nodes as id (id)}{#if byId.get(id)}{@render stepRow(byId.get(id)!, t)}{/if}{/each}{/if}
    {/if}
  </div>
{/snippet}

{#snippet foldRow(f: Fold)}
  <div class="row fold" role="presentation" data-fold={f.at} data-mark="" onclick={(e) => pick(e, () => setFolds([f], !f.open))}>
    <span class="id">&#8203;</span>
    <span class="what"><button class="pick" aria-expanded={f.open} title={f.open ? "Fold these rows" : "Show these rows"}
      >{foldText(f)}{@render chev(f.open)}</button></span>
  </div>
{/snippet}

{#snippet sayRow(item: Item)}
  {#if "note" in item}
    <div class="row says" data-note={item.note.id}>
      <span class="who">You</span>
      <div class="what"><span class="words">{item.note.text}</span>
        {#if item.note.two_theta}<span class="line">{rangeText(item.note.two_theta)}</span>{/if}</div>
      <span class="end"><span class="state" title={item.note.read ? "Your agent has it"
        : "Your agent gets it when it next looks"}>{item.note.read ? "read" : "sent"}</span></span>
    </div>
  {:else if "rows" in item}
    {@const last = item.rows[item.rows.length - 1]}
    <div class="row says off" data-row={item.rows[0].id}>
      <span class="who">Agent</span>
      <div class="what"><span class="words">{rowsText(item.rows)}</span>
        {#if last.title && last.stopped}<span class="line">{last.title}</span>{/if}</div>
      <span class="end">{#if last.rwp != null}<span class="num mono">{rwpText(last.rwp)}</span>{/if}<span
        class="state">{last.kind === "no_proposal" ? "no proposal" : "not proposed"}</span></span>
    </div>
  {/if}
{/snippet}

{#snippet nowRow()}
  <div class="row says now">
    <span class="who">Agent</span>
    <div class="what"><span class="words">{doing?.title ?? "Fitting"}</span>
      {#if live}<span class="line">{liveText(live)}</span>{/if}</div>
    <span class="end">{#if live}{@const run = live.id}<button class="ghost" disabled={live.stopping || stopping === run}
      title="Ask the agent's fit to stop" onclick={() => stop(run)}
      >{live.stopping || stopping === run ? "Stopping" : "Stop"}</button>{/if}</span>
  </div>
{/snippet}

{#snippet sortHead(by: SortBy, label: string, num = false)}
  <th class:num aria-sort={sort.by === by ? (sort.down ? "descending" : "ascending") : undefined}><button class="pick"
    title={sortTitle(label)} onclick={() => sortOn(by)}>{label}{#if sort.by === by}<span class="dir" aria-hidden="true">{sort.down ? "↓" : "↑"}</span>{/if}</button></th>
{/snippet}

<div class="htop">
  <span class="many">{nodes.length && !(tight && view === "graph" && g.folds.length) ? `${nodes.length} step${nodes.length === 1 ? "" : "s"}` : ""}</span>
  {#if view === "graph" && g.folds.length}
    <button class="ib words folds" title={allOpen ? "Fold every branch that ended" : "Show every branch"}
      onclick={() => setFolds(g.folds, !allOpen)}>{allOpen ? "Fold all" : "Unfold all"}</button>
  {/if}
  <span class="segmented hview" role="group" aria-label="History view">
    {#each VIEWS as [id, label, words] (id)}
      <button class:on={view === id} aria-pressed={view === id} title={words} onclick={() => void setView(id)}>{label}</button>
    {/each}
  </span>
</div>
{#if attached}
  <div class="atop">
    <span class="doing" role="status">{doingText(attached, doing, live, now)}</span>
    <button class="mbtn mode" bind:this={control} aria-haspopup="menu" aria-expanded={!!modeAt}
      title={`What an agent's proposal does in this window\n${mode.says}`} onclick={openMode}
      >{mode.label}<svg class="chev" viewBox="0 0 16 16" aria-hidden="true"
        ><path d="M4.5 6.25 8 9.75l3.5-3.5" /></svg></button>
  </div>
{/if}
<div class="hwrap" bind:clientWidth={tabW} style:--diff-w="{DIFF_W}px">
<div class="hlist" class:gone={diffOf && spot === "over"}>
<div class="history" class:narrow class:tight bind:this={list}>
  {#if error}
    <p class="empty muted">{error}</p>
  {:else if view === "table"}
    <table class="hist">
      <thead>
        <tr>{@render sortHead("id", "Node")}{@render sortHead("step", "Step")}{@render sortHead("rwp", "Rwp", true)}{#if wide}{@render
          sortHead("gof", "GoF", true)}{@render sortHead("free", "Free", true)}{@render sortHead("when", "When")}{/if}<th><span
          class="sr">Actions</span></th></tr>
      </thead>
      <tbody>
        {#each sorted as node (node.id)}
          {@const open = openSteps.has(node.id)}
          {@const said = answerText(node, byId, current)}
          {@const t = kin.turnOf.get(node.id)}
          <tr class:cur={node.id === current} class:cmp={node.id === compared && node.id !== current}
            class:sel={open} aria-selected={open}
            title={node.api_call} tabindex="0" data-node={node.id} onclick={(e) => pick(e, () => toggleStep(node.id))}
            oncontextmenu={(e) => openMenu(e, node)} onkeydown={(e) => rowKey(e, node)}>
            <td>{node.id}</td>
            <td class="what">{stepName(node)}{#each node.tags as tag (tag)}<span class="tag">{tag}</span>{/each}{#if node.id === current}<span
              class="tag state">current</span>{:else if waiting.has(node.id)}<span class="tag state">waiting</span>{:else if said}<span
              class="tag state">{said}</span>{/if}{#if noteText(node) && !open}<span class="note-text">{noteText(node)}</span>{/if}</td>
            <td class="num mono">{rwpText(node.rwp)}</td>
            {#if wide}<td class="num mono">{gofText(node.gof)}</td>
            <td class="num mono">{freeText(node.n_free)}</td>
            <td class="when mono">{whenText(node.created_utc)}</td>{/if}
            <td class="acts"><span>{@render actions(node)}</span></td>
          </tr>
          {#if open}<tr class="opened"><td colspan={wide ? 7 : 4}>{#if t && t.tip === node.id}<div class="under">{@render answers(t)}</div>{/if}{@render
            details(node)}</td></tr>{/if}
        {/each}
      </tbody>
    </table>
  {:else}
    <div class="feed" class:graph={view === "graph"} bind:this={rowsEl} role="log" aria-label="History"
      style:--lanes="{g.lanes * lane}px" style:--row="{ROW_PX}px">
      {#if view === "graph"}
        <svg class="rails" width={g.lanes * lane} height={g.rows.length ? rowY(g.rows.length - 1) + ROW_PX / 2 : 0} aria-hidden="true">
          {#each drawn as p (p.key)}
            <path d={p.d} stroke={p.color} class:merge={p.merge} />
          {/each}
          {#each g.rows as r, i (r.key)}
            {@const here = "turn" in r && r.turn.nodes.includes(current ?? "")}
            {@const color = laneColor(r.lane)}
            {#if "fold" in r}<circle cx={laneX(r.lane, lane) + 3} cy={rowY(i)} r="3" fill="var(--panel)" stroke={color} />{/if}
            <circle cx={laneX(r.lane, lane)} cy={rowY(i)} r={here ? 4.5 : "fold" in r ? 3 : 3.5}
              fill={here ? color : "var(--panel)"} stroke={color} />
          {/each}
        </svg>
      {/if}
      {#each lines as line (line.key)}
        {#if line.fold}{@render foldRow(line.fold)}
        {:else if line.item && "turn" in line.item}{@render turnRow(line.item.turn, line.from ?? "")}
        {:else if line.item}{@render sayRow(line.item)}{/if}
      {/each}
      {#if working}{@render nowRow()}{/if}
    </div>
  {/if}
</div>

{#if note}
  <!-- floats over the list, so a refusal appearing moves no row -->
  <div class="hnote" role="status">
    <span>{note}</span>
    {#if offer}
      <button class="ghost" disabled={busy || applying} onclick={() => offer && makeCurrent(offer)}
        title={`Make this the working state now\nref.checkout(${call(offer)})`}>Make current</button>
    {/if}
    <button class="ib words" aria-label="Dismiss" onclick={() => (note = "")} title="Dismiss this message">×</button>
  </div>
{/if}
</div>

{#if diffOf && payload}
  <aside class="side" class:over={spot === "over"} aria-label="Compare values">
    {#key diffs}<HistoryDiff of={diffOf} {payload} onclose={() => (diffOf = null)} />{/key}
  </aside>
{/if}
</div>
{#if attached}<NoteBox {range} waiting={acting} onsend={send} />{/if}

{#if menu}
  <Menu at={menu.at} items={menuItems(menu.node)} label="Node {menu.node.id}" anchor={menu.back}
    onchoose={choose} onclose={() => (menu = null)} />
{/if}

{#if modeAt}
  <Menu at={modeAt} label="What an agent's proposal does" anchor={control} onclose={() => (modeAt = null)}
    items={menuRows()} onchoose={runMenuRow} />
{/if}

{#if ask}
  <Ask at={ask.at} label={ask.verb === "note" ? "Note" : ask.verb === "name" ? "Name" : "Branch from here"}
    fields={askFields(ask)} submit={ask.verb === "branch" ? "Branch" : "Save"}
    onsubmit={submitAsk} onclose={() => (ask = null)} />
{/if}

{#if declining}
  {@const asked = declining}
  <Ask at={asked.at} label="Say why" fields={[{ id: "reason", label: "Reason, if any", value: "" }]}
    submit={asked.answer === "decline" ? "Decline" : "Go back"}
    onsubmit={(v) => answer(asked.turn, asked.answer, v.reason.trim())} onclose={() => (declining = null)} />
{/if}

<style>
  .htop {
    flex: none;
    display: flex;
    align-items: center;
    gap: var(--s2);
    padding: 4px 12px 4px 16px;
    border-bottom: 1px solid var(--line);
  }

  .many {
    flex: 1 1 0;
    min-width: 0;
    overflow: hidden;
    white-space: nowrap;
    color: var(--muted);
  }

  /* as wide with either word, so it does not move as it is pressed */
  .folds {
    min-width: 9ch;
  }

  .atop {
    flex: none;
    display: flex;
    align-items: center;
    gap: var(--s2);
    padding: 4px 12px 4px 16px;
    border-bottom: 1px solid var(--line);
  }

  .doing {
    flex: 1 1 0;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .hwrap {
    display: flex;
    flex: 1;
    min-height: 0;
  }

  /* the list and the note floating over it; the diff beside it never takes
     the width its rows need (`./history.ts:paneSpot`) */
  .hlist {
    position: relative;
    display: flex;
    flex-direction: column;
    flex: 1 1 auto;
    min-width: 0;
  }

  .hlist.gone {
    display: none;
  }

  .history {
    flex: 1;
    min-height: 0;
    overflow: hidden auto;
  }

  .empty {
    margin: 0;
    padding: 8px 12px;
  }

  table.hist {
    width: 100%;
    border-collapse: collapse;
  }

  .hist th {
    position: sticky;
    top: 0;
    z-index: 1;
    height: 30px;
    padding: 0 12px 0 0;
    background: var(--bg);
    font-weight: 400;
    color: var(--muted);
    text-align: left;
    white-space: nowrap;
    border-bottom: 1px solid var(--line);
  }

  .hist td {
    height: 30px;
    padding: 4px 12px 4px 0;
    border-top: 1px solid var(--line);
    vertical-align: baseline;
    white-space: nowrap;
  }

  .hist tr.opened td {
    padding: 0 12px;
    border-top: 0;
    white-space: normal;
  }

  .hist td:first-child,
  .hist th:first-child {
    padding-left: 12px;
  }

  .hist .num {
    text-align: right;
  }

  .hist tr.cur td,
  .row.cur {
    background: color-mix(in srgb, var(--accent) 12%, var(--panel));
  }

  .hist tr.cmp td,
  .row.cmp,
  .stp.cmp {
    background: color-mix(in srgb, var(--hover) 60%, transparent);
  }

  /* the words give and nothing beside them does, so no name or note can move
     a button (Yue, 2026-12-23, WP-2417) */
  .what,
  .hist td.what {
    min-width: 0;
    white-space: normal;
    overflow-wrap: anywhere;
  }

  .hist td.what {
    width: 100%;
  }

  .hist tr.sel td:first-child {
    box-shadow: inset 3px 0 0 var(--accent);
  }

  .when {
    color: var(--muted);
  }

  .acts,
  .acts > span {
    display: flex;
    justify-content: flex-end;
    gap: 2px;
  }

  .hist td.acts {
    display: table-cell;
    padding-right: 8px;
  }

  .narrow .hist .acts > span {
    flex-direction: column;
  }

  .act {
    white-space: nowrap;
  }

  .act[aria-pressed="true"] {
    border-color: var(--line-strong);
    background: var(--hover);
  }

  .tag {
    margin-left: 8px;
  }

  /* on its own line, so the step's name keeps the width */
  .narrow .hist .tag {
    display: block;
    margin-left: 0;
  }

  .hist .dir {
    margin-left: 4px;
  }

  /* a note under its step, three lines of it; an opened row gives it whole */
  .note-text {
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 3;
    line-clamp: 3;
    overflow: hidden;
    overflow-wrap: anywhere;
    color: var(--muted);
  }

  tr:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }

  .sr {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }

  /* One grid for every row and every step in one, each a subgrid of it. The
     title takes what is left, so Rwp and the buttons read down as columns at
     the panel's right edge, whatever is open.
     `--rail-in` keeps a dot clear of the row's own edge (Yue, 2026-12-18: "I
     don't like how the orange line highlight touches the graph node"). */
  .feed {
    --rail-in: 10px;
    --rail: 4px;
    position: relative;
    display: grid;
    grid-template-columns: var(--rail) 6ch 4em minmax(0, 1fr) auto auto;
    column-gap: 12px;
    padding: 4px 0;
  }

  .feed.graph {
    --rail: calc(12px + var(--rail-in) + var(--lanes));
  }

  .rails {
    position: absolute;
    top: 0;
    left: calc(12px + var(--rail-in));
    overflow: visible;
  }

  .rails path {
    fill: none;
    stroke-width: 1.5;
  }

  .rails path.merge {
    stroke-dasharray: 3 3;
  }

  .rails circle {
    stroke-width: 1.5;
  }

  .row,
  .stp {
    display: grid;
    grid-template-columns: subgrid;
    grid-column: 1 / -1;
    align-items: baseline;
    min-height: var(--row);
    box-sizing: border-box;
    padding: 1px 8px 1px 0;
  }

  .stp {
    padding: 0;
    color: var(--muted);
  }

  .row.off,
  .who,
  .line,
  .state,
  .tag,
  .fold {
    color: var(--muted);
  }

  /* the window's own words, all short: "you left it" never breaks */
  .state,
  .from {
    white-space: nowrap;
  }

  /* as tall as a button, so a row without any has its words where the rest do */
  .feed .id {
    grid-column: 2;
    min-height: calc(var(--row) - 2px);
    line-height: calc(var(--row) - 2px);
    color: var(--muted);
  }

  .feed .who {
    grid-column: 3;
  }

  .feed .what {
    grid-column: 4;
  }

  .feed .num {
    grid-column: 5;
    text-align: right;
    white-space: nowrap;
  }

  .feed .acts {
    grid-column: 6;
  }

  .feed .under,
  .feed .dt,
  .fold .what {
    grid-column: 4 / -1;
  }

  .says .end {
    grid-column: 5 / -1;
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    gap: 2px;
    padding-right: 8px;
    white-space: nowrap;
  }

  /* its lines have a row's height, as the rows with buttons do */
  .says {
    padding-block: 5px;
    min-height: 0;
  }

  .under {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 2px;
    min-width: 0;
  }

  .under.note-text {
    display: -webkit-box;
  }

  .under:not(:empty) {
    padding-bottom: 4px;
  }

  .line {
    display: block;
  }

  .why {
    margin: 2px 0;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }

  .says .words {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }

  .answers {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin: 4px 0 2px;
  }

  .answers button[aria-pressed="true"] {
    background: var(--hover);
  }

  /* the chevron follows the title's last word, so titles keep one left edge */
  .feed .pick {
    text-align: left;
    white-space: normal;
    overflow-wrap: anywhere;
  }

  .pick .chev {
    width: 14px;
    height: 14px;
    margin-left: 4px;
    vertical-align: -2px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.4;
    transform: rotate(-90deg);
  }

  .pick .chev.open {
    transform: none;
  }

  /* too narrow for a title beside its numbers and its buttons: who made it,
     Rwp and the buttons take the second line, at the same right edge */
  .narrow .feed {
    grid-template-columns: var(--rail) 6ch minmax(0, 1fr) auto auto;
    column-gap: 8px;
  }

  /* the narrowest window's row, whole at three lanes */
  .tight .feed.graph {
    --rail: calc(8px + var(--lanes));
  }

  .tight .rails {
    left: 8px;
  }

  .tight .feed .act {
    padding-inline: 4px;
  }

  .narrow .feed .what,
  .narrow .feed .under {
    grid-column: 3 / -1;
  }

  .narrow .feed .who {
    grid-column: 2;
    grid-row: 2;
  }

  .narrow .feed .num {
    grid-column: 4;
  }

  .narrow .feed .acts {
    grid-column: 5;
  }

  .narrow .feed .dt {
    grid-column: 2 / -1;
  }

  .narrow .says .who {
    grid-column: 2;
    grid-row: 1;
  }

  .narrow .says .end {
    grid-column: 3 / -1;
  }

  .hnote {
    position: absolute;
    right: 12px;
    bottom: 8px;
    left: 12px;
    z-index: 2;
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 4px 4px 4px 12px;
    border: 1px solid var(--line);
    border-radius: var(--r-control);
    background: var(--panel);
    box-shadow: 0 4px 14px color-mix(in srgb, var(--fg) 14%, transparent);
  }

  .hnote > span {
    flex: 1;
  }

  /* the value diff at the tab's right, at 640 px (question 7, ruled 2026-12-01) */
  .side {
    flex: 0 0 var(--diff-w);
    min-width: 0;
    overflow: hidden;
    border-left: 1px solid var(--line);
    background: var(--panel);
  }

  /* the diff in the list's place, where the two cannot sit side by side */
  .side.over {
    flex: 1 1 auto;
    border-left: 0;
  }

  .dt {
    min-width: 0;
    padding: 4px 0 8px;
    cursor: auto;
  }

  .dt .whole {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }

  .dt .more {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin: 8px 0 0;
  }

  .dt .facts {
    margin: 0 0 6px;
  }

  .dt p {
    margin: 0 0 4px;
    overflow-wrap: anywhere;
  }

  .call {
    overflow-wrap: anywhere;
  }

  .code[data-level="warning"] {
    color: var(--warn);
  }

  .code[data-level="error"] {
    color: var(--bad);
  }
</style>
