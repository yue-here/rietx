<script lang="ts">
  /**
   * The Background graph at `/next` (WP-2218, inventory rows 63-68): today's
   * Background tab (`panels/Background.svelte`, WP-2129), moved here and drawn
   * to the prototype.
   *
   * The band is the server's (`GET /api/background`, `gui/background.py`): the
   * curve's esd at each channel through the whole covariance, so this graph
   * computes no statistic. On a Pawley fit it is the finished fit's own esd,
   * from the data alone (WP-2368), so it is gone until the next Refine once
   * that fit no longer describes the curve, a pending hold included. The
   * control's tooltip then says why, and the title line says "No band yet"
   * where the next Refine brings one (`noBandYet`). It draws the band at
   * `BAND_LEVEL` esd times the multiplier chosen on the title line
   * ("Band ± 3 15 60 esd": the ± once, so the choices read as half-widths
   * without the sign on each, Yue, 2026-12-18: "Either use it once or not at
   * all"), and says both apart in that control's tooltip.
   *
   * The prototype's screen, restated in WP-2218 § Context: the title line
   * holds Type and "Band", and no title, since the tab names the graph (Yue,
   * 2026-12-18: "drop the title completely"); the data are greyed
   * min-max bars with the band and the curve over them; a 72 px block under
   * the plot holds Terms and "Hold at last fit" for a Chebyshev, or Stiffness
   * for a P-spline.
   *
   * Two kinds of edit, two paths, as on the rest of the page:
   *
   * - **A hold is a pending edit.** A chip is `Refinement.hold`, a parameter
   *   flag, so it joins the Parameters panel's pending set through `onhold`
   *   (one set: the action bar counts it once, Apply sends it once, the
   *   recovery copy carries it). The band is fetched with every pending
   *   hold, globs and other parameters' included (`?hold=`), so it shows
   *   where the curve may move once they apply, and the title line says
   *   "Preview" while the band drawn is one fetched with holds:
   *   the answer's own `pending_holds`, never the request's, so a refused
   *   or late fetch cannot put the word over a band drawn without them.
   * - **Type, Terms and Stiffness change the model's shape**, so each is one
   *   instrument edit committed at once, as a structural edit is
   *   (gui/CLAUDE.md: a background family goes as a whole validated model).
   *   The hold and free registers keep their paths across it, so the server
   *   releases the holds the edit removes or redefines and frees the terms it
   *   adds (`GuiSession.instrument_patch`, WP-2229), and the Parameters panel
   *   drops its pending edits on the paths the answer says it `ended`
   *   (`ondropped`). The head moves and the band refetches.
   *
   * A manual background (WP-2382) is edited on the plot, by the grammar every
   * placed object shares (`gui/STYLE.md` § Interaction): a click on empty
   * space adds a refined point, a click selects one and a drag moves it, and
   * Option-click, Delete or the point's bar removes one. Each lands as one
   * instrument edit, as Terms does, in its turn on the window's queue
   * (`edits.ts`), and shows before any answer (`ops`, WP-2431). The bar's Held and Refined are the hold
   * verb, pending like a chip. A point's path is its place in 2θ order, so an
   * add or a delete renumbers the points after it: the server carries their
   * holds to the new paths (`gui/session.py:_manual_moves`) and names the
   * renumbering, and the pending holds follow it here (`movedHolds`). An end
   * point stays at its end, since the points must cover the fitted range, and
   * a drag stays between its neighbours, so a move renumbers nothing.
   *
   * The curve is fetched alone first and its band after it (`load`), and an
   * undone step's curve is drawn from the last time it was here (`ahead`), so
   * no edit waits for the compile the band needs. A band is only ever drawn
   * over the curve of its own answer.
   *
   * The view answers the gestures the charts share (`rxplot.panes`, rule 6): a
   * drag from empty space zooms to its box, the wheel zooms 2θ about the
   * pointer, Shift-wheel and Option-drag pan, and a double-click or Show all
   * shows everything. A press that stays put is still a click, which places a
   * point. The first click of a double-click has placed one, so the double-click
   * takes it back as ⌘Z would.
   *
   * Nothing a click here changes may move the layout (interaction rule 8):
   * the controls keep their rows, and a refusal is the title's state. While
   * points are edited the y frame stays where it was, so the axes do not move
   * under the pointer between one click and the next.
   */
  import { untrack } from "svelte";
  import type { Picked } from "./agent";
  import { instrumentScript, type Say } from "./console";
  import { fontLoads } from "./fonts";
  import { ApiError, api, type InstrumentEdit } from "../api";
  import { edits } from "./edits";
  import { isShortcutTarget } from "../lib/palette";
  import Choice from "./Choice.svelte";
  import Menu, { type MenuAt, type MenuEntry } from "./Menu.svelte";
  import {
    BAND_LEVEL,
    BAND_MULTIPLIERS,
    bandRuns,
    bandTitle,
    coefficientTerms,
    columnExtremes,
    frame,
    halfWidth,
    holdable,
    holdsApply,
    niceTicks,
    noBandYet,
    termIndex,
    withLambda,
    type BackgroundHeader,
    type Multiplier,
  } from "../lib/background";
  import { endedBy, registerEcho } from "../lib/model";
  import { curveColors } from "../lib/plot";
  import { CLICK_PX, LAMBDA_STOPS, TERMS_MAX, TERMS_MIN, addEcho, curveEcho, deleteEcho, deleteRefusal,
           dragSpan, heldWith, kindEcho, lambdaStop, moveEcho, movedHolds, pendingHolds,
           pixelRound, pointAt, switchKind, termsEcho, wheelZoom, withCurve, withOps, withPointAdded,
           withPointDeleted, withPointMoved, withTerms, within, zoomBox, type Curve, type Kind,
           type PlotFrame, type PointOp, type ShownPoint, type Span } from "./background";

  let {
    head = null,
    busy = false,
    watching = false,
    step = null,
    theme = "light",
    protocol = "",
    holds = new Map(),
    say = () => {},
    onhold = (_path: string, _held: boolean, _serverHeld: boolean) => {},
    ondropped = (_gone: (path: string) => boolean) => {},
    onmoved = () => {},
    onundo = () => {},
    onlead = (_on: boolean) => {},
    onscreen = true,
  }: {
    head?: string | null;
    busy?: boolean;
    /** another process refines: `busy` for good, and every finished step reads */
    watching?: boolean;
    /** the older step a watching window shows, or null for the newest */
    step?: string | null;
    theme?: string;
    /** the document's mode, fit range and excluded regions: settings that
     *  change the answer's channels and free set without moving the head */
    protocol?: string;
    /** the Parameters panel's pending holds and releases, path → held */
    holds?: ReadonlyMap<string, boolean>;
    say?: Say;
    /** a chip pressed: hold or release one term, pending until Apply */
    onhold?: (path: string, held: boolean, serverHeld: boolean) => void;
    /** an instrument edit removed or redefined these paths: the pending
     *  values, flags, holds and limits on them can no longer apply */
    ondropped?: (gone: (path: string) => boolean) => void;
    /** an instrument edit landed: the head moved under the shell */
    onmoved?: () => void;
    /** take the last edit back, as ⌘Z does */
    onundo?: () => void;
    /** an edit made here is on its way, and its curve goes first: the browser
     *  sends six requests at a time, and a new head asks for some fifteen */
    onlead?: (on: boolean) => void;
    /** false while a maximised bottom panel covers the graph, as on the
     *  Pattern graph: the window keys wait (WP-2387) */
    onscreen?: boolean;
  } = $props();

  type Answer = { header: BackgroundHeader; arrays: Record<string, Float64Array> };
  let answer = $state.raw<Answer | null>(null);
  // a verb's refusal and the load's failure are two fields (gui/CLAUDE.md,
  // WP-1014): a reload must not wipe the sentence a press just earned
  let error = $state("");
  let loadError = $state("");
  /** what the last answer was asked for: the head, the protocol and the holds */
  let askedKey = "";
  /** the first two of those, for the curve on screen */
  let drawnCurve = "";
  let multiplier = $state<Multiplier>(1);
  /** the instrument edits on their way, which go one at a time */
  let sending = $state(0);
  const pending = $derived(sending > 0);
  let seq = 0;

  const KINDS: { id: Kind; label: string; title: string }[] = [
    { id: "chebyshev", label: "Chebyshev", title: "A Chebyshev polynomial, its terms refined" },
    { id: "pspline", label: "P-spline", title: "A smooth spline co-refined under a stiffness penalty" },
    { id: "manual", label: "Manual", title: "A curve through points placed on the graph, their heights refined" },
  ];
  const BANDS = BAND_MULTIPLIERS.map((m) => ({
    id: m, label: `${BAND_LEVEL * m}`, alone: `±${BAND_LEVEL * m} esd`, title: `Draw the band at ±${BAND_LEVEL * m} esd` }));

  /** Every pending hold: the band is fetched with them. */
  const sentHolds = $derived(pendingHolds(holds));
  const header = $derived(answer?.header ?? null);
  const esd = $derived(answer?.arrays.band_esd ?? null);
  const terms = $derived(header ? coefficientTerms(header.terms) : []);
  const kind = $derived(header?.kind ?? "");
  /** the holds the band on screen was drawn with, from its answer */
  const drawnHolds = $derived(header?.pending_holds ?? []);
  const previewing = $derived(drawnHolds.length > 0);

  const curveKey = (at: string | null) => JSON.stringify([at, protocol]);
  const keyOf = (at: string | null) => JSON.stringify([at, protocol, sentHolds]);

  /** Ask for the state at head `at`: its curve alone, then the whole answer,
   *  whose band took a compile. `own` says a person's edit here moved the head.
   *  Settles once the curve is drawn, and the band follows. */
  async function load(at: string | null, own = false) {
    const mine = ++seq, hold = sentHolds, curveAt = curveKey(at);
    owed = null;
    // an edit that has landed is in every answer asked for from now on
    const landed = new Set(ops.filter((op) => op.landed));
    askedKey = keyOf(at);
    try {
      const { unpack } = await import("./rxplot.mjs");
      const ask = async (withBand: boolean) => {
        const next = unpack(await api.background(hold, withBand)) as unknown as Answer;
        if (mine !== seq) return false;
        publish(next, own, landed);
        loadError = "";
        return true;
      };
      // a hold alone moves no curve, so its band is asked for at once
      if (curveAt !== drawnCurve) {
        if (!(await ask(false))) return;
        drawnCurve = curveAt;
      }
      void band().catch(failed);
      async function band() {
        // an edit on its way will ask again, so the band waits for the last
        while (!edits.idle) {
          await edits.settled();
          if (mine !== seq) return;
        }
        await ask(true);
      }
    } catch (exc) {
      failed(exc);
    }
    function failed(exc: unknown) {
      if (mine !== seq) return;
      askedKey = "";
      // a run began first: nothing is refused, and its end asks again
      if (exc instanceof ApiError && exc.busy && !watching) return;
      loadError = exc instanceof ApiError ? exc.message : String(exc);
    }
  }

  /** Draw `next`. A point edit keeps the y frame it was made in, and so does a
   *  step of ⌘Z and a refetch at the same head: only a head another verb moved
   *  (a run, a checkout) frames the curve again. A zoom stays while the
   *  channels do. */
  function publish(next: Answer, own: boolean, landed: ReadonlySet<PointOp>) {
    const was = answer;
    const tt = next.arrays.two_theta, before = was?.arrays.two_theta;
    ops = ops.filter((op) => !landed.has(op));
    if (!sending) termsSent = stopSent = null;
    const sameHead = next.header.head === was?.header.head;
    const sameGrid = before?.length === tt.length && before[0] === tt[0]
      && before[tt.length - 1] === tt[tt.length - 1];
    // the same curve again: its band stands until the whole answer replaces it
    if (next.header.band_pending && sameHead && sameGrid && was?.arrays.band_esd) return;
    if (!sameGrid) view = { x: null, y: null };
    frozen = sameGrid && next.header.kind === "manual" && was?.header.kind === "manual"
      && (own || sameHead || next.header.head === steppedTo)
      ? frozen ?? (geom && geomOf === was ? [geom.lo, geom.hi] : null) : null;
    if (!own && !sameHead) hover = ghost = null;
    if (!next.header.band_pending) told = next.header;
    else if (next.header.head) {
      const key = curveKey(next.header.head);
      drawn.delete(key);
      drawn.set(key, next);
      if (drawn.size > DRAWN_MAX) drawn.delete(drawn.keys().next().value!);
    }
    answer = next;
  }

  /** The curves drawn lately, without their bands, by head and protocol, so a
   *  step of ⌘Z shows its curve before the server has moved. */
  const drawn = new Map<string, Answer>();
  const DRAWN_MAX = 32;
  /** the node ⌘Z last moved to */
  let steppedTo: string | null = null;
  /** the last whole answer's header: whose band the title's words are about */
  let told = $state.raw<BackgroundHeader | null>(null);

  /** ⌘Z is about to check `node` out: draw its curve now if it was here
   *  before. Null: the step was refused, so ask what stands. */
  export function ahead(node: string | null) {
    if (node === null) {
      drawnCurve = "";
      void load(head);
      return;
    }
    steppedTo = node;
    hover = ghost = null;
    const known = drawn.get(curveKey(node));
    if (!known) return;
    seq += 1; // an answer on its way is about the step being left
    askedKey = drawnCurve = "";
    publish(known, false, new Set(ops.filter((op) => op.landed)));
  }

  /** The checkout landed. The page's own head may say so later, or never
   *  have moved, so the answer is asked for here. */
  export function arrived(node: string) {
    if (!busy && keyOf(node) !== askedKey) void load(node);
  }

  /** The page's key as an edit made here landed: until the page hears of the
   *  new head, this one is behind the answer already asked for. */
  let leftKey = "";
  /** the node of an edit that landed with another waiting, its curve not asked for */
  let owed: string | null = null;
  // the head is the reload signal, the protocol beside it (a mode, range or
  // region change moves the channels and the free set but not the head), and
  // the pending holds the band is drawn for. A run in flight answers 409, so
  // wait for idle.
  $effect(() => {
    // while an edit made here is on its way, its own answer asks
    if ((busy && !watching) || !head || pending) return;
    const key = keyOf(head);
    if (key !== leftKey) leftKey = "";
    if (key === askedKey || key === leftKey) return;
    const at = head;
    untrack(() => void load(at));
  });

  /** Is this term held, counting a pending hold or release, a glob's too? */
  function isHeld(path: string, serverHeld: boolean): boolean {
    return heldWith(path, serverHeld, holds);
  }

  /** Type, Terms and Stiffness: one instrument edit, committed at once. The
   *  server answers what it asked of the registers. Once it lands, the
   *  pending edits on the paths it ended are dropped, or the band and Apply
   *  would both be refused on a path the table no longer has, or land on the
   *  new model's path of the same name. An edit waits for the one before it.
   *  Its control stays enabled meanwhile, since disabling the control that has
   *  the focus sends the focus to the page, and the next arrow key nowhere. */
  function editInstrument(build: (instrument: any) => any, label: string | (() => string),
                          echo: string | ((instrument: any) => string), op?: PointOp): Promise<boolean> {
    sending += 1;
    onlead(true);
    return edits.turn(() => sendEdit(build, label, echo, op).finally(() => {
      sending -= 1;
      if (sending) return;
      onlead(false);
      // the edit that was to draw this one's curve was refused
      if (owed) void load(owed, true);
    }));
  }

  async function sendEdit(build: (instrument: any) => any, label: string | (() => string),
                          echo: string | ((instrument: any) => string), op?: PointOp): Promise<boolean> {
    try {
      const { instrument } = await api.instrument();
      const next = build(instrument);
      if (next === null) return false;
      const said = typeof echo === "string" ? echo : echo(instrument);
      const answer: InstrumentEdit = await api.patchInstrument(next,
        typeof label === "string" ? label : label());
      for (const line of registerEcho(answer, said))
        say("call", line, line === said ? instrumentScript(next) : undefined);
      error = "";
      // a renumbered point's pending hold follows it to its new path: read
      // before the ended paths drop it. A pending hold is always the opposite of
      // the server's, whose rows here are numbered as before the edits queued
      const follow = movedHolds(holds, answer.renamed ?? {}, (path) => !holds.get(path));
      const ended = endedBy(answer);
      if (ended) ondropped(ended);
      for (const [path, held, was] of follow) onhold(path, held, was);
      if (op) op.landed = true;
      // the curve is asked for ahead of all the page reads again (`onlead`).
      // Where another edit waits, the next curve is that one's
      leftKey = keyOf(head);
      if (sending === 1) await load(answer.node_id ?? head, true);
      else owed = answer.node_id ?? head;
      onmoved();
      return true;
    } catch (exc) {
      error = (exc as Error).message;
      return false;
    }
  }

  function chooseKind(next: Kind) {
    if (!answer || next === kind) return;
    const tt = answer.arrays.two_theta;
    const lo = tt[0], hi = tt[tt.length - 1];
    const seed = next === "manual" ? header?.manual_seed : undefined;
    if (next === "manual" && !seed) return;
    selectedAt = null;
    void editInstrument((ins) => switchKind(ins, next, lo, hi, seed), `background: ${next}`,
      kindEcho(next, lo, hi, seed));
  }

  // ------------------------------------------------------------------
  // the manual background's points (WP-2382)
  // ------------------------------------------------------------------

  /** A point within this many pixels of the pointer is under it: the
   *  prototype's reach. */
  const HIT_PX = 11;
  /** A press moves a point only past this many pixels, the prototype's, so a
   *  click that selects never nudges it. */
  const DRAG_START_PX = 3;
  /** Two clicks this close, in ms and pixels, are a double-click: the Pattern
   *  graph's `DOUBLE_MS` and reach. */
  const DOUBLE_MS = 350, DOUBLE_PX = 6;

  /** the y frame a point edit keeps across its reload */
  let frozen: Span | null = null;
  /** what the reader zoomed to; null shows it all */
  let view = $state.raw<{ x: Span | null; y: Span | null }>({ x: null, y: null });
  const zoomed = $derived(!!view.x || !!view.y);

  /** the point edits on their way, already drawn */
  let ops = $state.raw<PointOp[]>([]);
  const points = $derived<ShownPoint[]>(header?.kind === "manual" ? withOps(header.points ?? [], ops) : []);
  const curve = $derived<Curve>(header?.curve ?? "cubic");
  const editable = $derived(kind === "manual" && !busy);
  /** a hold names a point by its path, which an edit on its way may renumber */
  const canHold = $derived(editable && !pending);

  /** The plot's frame as last drawn: what turns a pixel into 2θ and counts. */
  type Geom = PlotFrame;
  let geom = $state.raw<Geom | null>(null);
  /** The answer that frame was drawn for: none is drawn while the graph is
   *  hidden, so it can be older than the answer held. */
  let geomOf: Answer | null = null;

  /** The selected point by its 2θ, since an edit before it renumbers it. */
  let selectedAt = $state<number | null>(null);
  const selected = $derived.by(() => {
    const k = selectedAt === null ? -1 : points.findIndex((p) => p.two_theta === selectedAt);
    return k < 0 ? null : k;
  });
  let hover = $state<number | null>(null);
  let ghost = $state<{ x: number; y: number } | null>(null);
  let altHeld = $state(false);
  type Drag = { k: number; from: number; pointer: number; sx: number; sy: number; moved: boolean;
                tt: number; h: number; again: boolean };
  let drag = $state<Drag | null>(null);
  /** A press on empty space: a click that may place a point, a box to zoom to,
   *  or under Option a pan from the 2θ range it began at. */
  type Press = { pointer: number; ax: number; ay: number; bx: number; by: number; moved: boolean;
                 places: boolean; again: boolean; pan: Span | null };
  let press = $state<Press | null>(null);
  /** The click before, for a double-click, and the point it placed. */
  let lastClick: { x: number; y: number; t: number; placed: PointOp | null } | null = null;
  /** the move just made, which the first Esc takes back while the point is
   *  still selected and nothing but its bar was pressed since (rule 2) */
  let lastMove: { from: number; tt: number; h: number } | null = null;
  let ctx = $state<{ at: MenuAt; tt: number } | null>(null);
  const ctxK = $derived(ctx ? points.findIndex((p) => p.two_theta === ctx!.tt) : -1);
  let plotEl = $state<HTMLDivElement | null>(null);

  // a selection whose point went, or a type that has none, clears itself
  $effect(() => {
    if (selectedAt !== null && selected === null) selectedAt = null;
  });

  const ttOf = (g: Geom, x: number) => g.x0 + ((x - g.L) / g.pw) * (g.x1 - g.x0);
  const yOf = (g: Geom, y: number) => g.hi - ((y - g.T) / g.ph) * (g.hi - g.lo);
  const xAt = (g: Geom, tt: number) => g.L + ((tt - g.x0) / (g.x1 - g.x0)) * g.pw;
  const yAt = (g: Geom, h: number) => g.T + ((g.hi - h) / (g.hi - g.lo)) * g.ph;

  /** Where point k is drawn: where a drag holds it, else at its height. */
  function spot(g: Geom, k: number): { x: number; y: number } {
    const d = drag;
    const p = points[k];
    return d && d.k === k && d.moved ? { x: xAt(g, d.tt), y: yAt(g, d.h) }
      : { x: xAt(g, p.two_theta), y: yAt(g, p.height) };
  }

  function pointer(ev: PointerEvent | MouseEvent): { x: number; y: number } | null {
    const r = plotEl?.getBoundingClientRect();
    return r ? { x: ev.clientX - r.left, y: ev.clientY - r.top } : null;
  }

  function hitAt(at: { x: number; y: number }): number | null {
    const g = geom;
    if (!g) return null;
    let best: number | null = null, reach = HIT_PX;
    for (let k = 0; k < points.length; k++) {
      const s = spot(g, k);
      const d = Math.hypot(s.x - at.x, s.y - at.y);
      if (d < reach) { reach = d; best = k; }
    }
    return best;
  }

  const inPlot = (g: Geom, at: { x: number; y: number }) =>
    at.x >= g.L && at.x <= g.L + g.pw && at.y >= g.T && at.y <= g.T + g.ph;

  /** Is the event on the point's bar or Show all, which take their own clicks? */
  const onBar = (ev: Event) => !!(ev.target as Element | null)?.closest?.(".selbar, .showall");

  function down(ev: PointerEvent) {
    if (ev.button !== 0 || onBar(ev)) return;
    const g = geom, at = pointer(ev);
    if (!g || !at || !inPlot(g, at)) return;
    const hit = editable ? hitAt(at) : null;
    const c = lastClick;
    const again = !!c && ev.timeStamp - c.t < DOUBLE_MS && Math.hypot(at.x - c.x, at.y - c.y) < DOUBLE_PX;
    lastMove = null;
    if (ev.altKey && hit !== null) {
      remove(hit);
      return;
    }
    plotEl?.setPointerCapture?.(ev.pointerId);
    if (hit !== null) {
      const { two_theta: tt, height: h } = points[hit];
      // the second press of a double-click is on the point the first placed
      if (!again) selectedAt = tt;
      drag = { k: hit, from: tt, pointer: ev.pointerId, sx: at.x, sy: at.y, moved: false, tt, h, again };
    } else {
      press = { pointer: ev.pointerId, ax: at.x, ay: at.y, bx: at.x, by: at.y, moved: false, again,
                places: editable && !again && !ev.altKey && selected === null,
                pan: ev.altKey ? [g.x0, g.x1] : null };
    }
    hover = ghost = null;
  }

  function move(ev: PointerEvent) {
    altHeld = ev.altKey;
    const g = geom, at = pointer(ev);
    if (!g || !at) return;
    const d = drag, p = press;
    if (d) {
      if (points[d.k]?.two_theta !== d.from) {
        drag = null; // a step of ⌘Z took the point away under the drag
        return;
      }
      if (!d.moved && Math.hypot(at.x - d.sx, at.y - d.sy) < DRAG_START_PX) return;
      const step = (g.x1 - g.x0) / g.pw, rise = (g.hi - g.lo) / g.ph;
      const [a, b] = dragSpan(points, d.k, 10 ** -Math.max(0, Math.ceil(-Math.log10(step))));
      const x = Math.min(g.L + g.pw, Math.max(g.L, at.x));
      const tt = a === b ? a : Math.min(b, Math.max(a, pixelRound(ttOf(g, x), step)));
      const h = pixelRound(Math.min(g.hi, Math.max(g.lo, yOf(g, at.y))), rise);
      selectedAt = d.from;
      drag = { ...d, moved: true, tt, h };
      return;
    }
    if (p) {
      const moved = p.moved || Math.hypot(at.x - p.ax, at.y - p.ay) >= CLICK_PX;
      press = { ...p, bx: at.x, by: at.y, moved };
      if (moved && p.pan) {
        const by = ((at.x - p.ax) / g.pw) * (p.pan[1] - p.pan[0]);
        showX([p.pan[0] - by, p.pan[1] - by]);
      }
      return;
    }
    if (!editable || !inPlot(g, at) || onBar(ev)) {
      hover = null;
      ghost = null;
      return;
    }
    hover = hitAt(at);
    // where a click would place a point (rule 9); none while a click would
    // only close the bar
    ghost = hover === null && selected === null ? at : null;
  }

  function up(ev: PointerEvent) {
    const d = drag, p = press, g = geom;
    if (ev.pointerId !== (d ?? p)?.pointer) return;
    drag = press = null;
    plotEl?.releasePointerCapture?.(ev.pointerId);
    const click = (x: number, y: number, again: boolean, placed: PointOp | null) => {
      const c = lastClick;
      lastClick = again ? null : { x, y, t: ev.timeStamp, placed };
      if (!again) return;
      showAll();
      // a point that was refused is not there to take back, and ⌘Z would take
      // the step before it. One still on its way is ⌘Z's to wait for
      if (c?.placed && !(c.placed.kind === "add" && c.placed.refused)) onundo();
    };
    if (d) {
      if (!d.moved) return click(d.sx, d.sy, d.again, null);
      lastClick = null;
      const was = points[d.k];
      if (was?.two_theta !== d.from) return;
      const before = { from: d.tt, tt: d.from, h: was.height };
      void movePoint(d.from, d.tt, d.h).then((ok) => { if (ok) lastMove = before; });
    } else if (p && g) {
      if (p.moved) {
        lastClick = null;
        if (p.pan) return;
        const box = zoomBox(g, p.ax, p.ay, p.bx, p.by);
        if (box.y) view = { ...view, y: [yOf(g, box.y[1]), yOf(g, box.y[0])] };
        if (box.x) showX([ttOf(g, box.x[0]), ttOf(g, box.x[1])]);
        return;
      }
      const placed = p.places ? add(ttOf(g, p.ax), yOf(g, p.ay)) : null;
      click(p.ax, p.ay, p.again, placed);
      // a click elsewhere closes the bar (rule 3)
      if (!p.places && !p.again) selectedAt = null;
    }
  }

  /** The browser took the pointer away: the gesture never happened. */
  function cancel() {
    drag = press = null;
  }

  /** Show this 2θ range. The y range is framed on the curve in it again,
   *  unless the reader has zoomed to one. A range narrower than one channel has
   *  nothing in it to show, and one of no width cannot be drawn. */
  function showX(span: Span) {
    const tt = answer?.arrays.two_theta;
    if (!tt?.length || !(span[1] - span[0] > (tt[tt.length - 1] - tt[0]) / tt.length)) return;
    view = { ...view, x: within(span, [tt[0], tt[tt.length - 1]]) };
    frozen = null;
  }

  function showAll() {
    view = { x: null, y: null };
    frozen = null;
  }

  function wheel(ev: WheelEvent) {
    const g = geom, at = pointer(ev);
    if (!g || !at || !inPlot(g, at) || drag || press) return;
    ev.preventDefault();
    if (ev.shiftKey || Math.abs(ev.deltaX) > Math.abs(ev.deltaY)) {
      const by = ((g.x1 - g.x0) * (ev.deltaX || ev.deltaY)) / 1000;
      showX([g.x0 + by, g.x1 + by]);
    } else {
      showX(wheelZoom([g.x0, g.x1], ttOf(g, at.x), ev.deltaY));
    }
    hover = null;
  }

  /** The 2θ range in view, or null while it shows it all, for the agent. */
  export function zoomedTo(): Span | null {
    return view.x;
  }

  function leave() {
    hover = null;
    ghost = null;
  }

  function context(ev: MouseEvent) {
    if (kind !== "manual" || onBar(ev)) return;
    const at = pointer(ev);
    const hit = at ? hitAt(at) : null;
    if (hit === null) return;
    ev.preventDefault();
    selectedAt = points[hit].two_theta;
    ctx = { at: { x: ev.clientX, y: ev.clientY }, tt: selectedAt };
  }

  /** A point still on its way has no path to hold: it is placed refined. */
  function pointHeld(p: ShownPoint): boolean {
    return !!p.path && isHeld(p.path, p.held);
  }

  const ctxItems = $derived<MenuEntry[]>(points[ctxK] ? [
    { id: "held", label: "Held", radio: true, checked: pointHeld(points[ctxK]),
      title: "Hold this height", disabled: !canHold || !points[ctxK].path },
    { id: "refined", label: "Refined", radio: true, checked: !pointHeld(points[ctxK]),
      title: "Refine this height", disabled: !canHold || !points[ctxK].path },
    "-",
    { id: "delete", label: "Delete", disabled: !editable || !!deleteRefusal(points.length, ctxK),
      title: deleteRefusal(points.length, ctxK) ?? "Delete this point" },
  ] : []);

  function act(id: string) {
    const k = ctxK;
    ctx = null;
    if (!points[k]) return;
    if (id === "held" || id === "refined") setHeld(k, id === "held");
    else if (id === "delete") remove(k);
  }

  function setHeld(k: number, held: boolean) {
    const p = points[k];
    if (!canHold || !p?.path || isHeld(p.path, p.held) === held) return;
    onhold(p.path, held, p.held);
  }

  /** One point edit: drawn now, sent in its turn. */
  async function edited(op: PointOp | undefined, build: (instrument: any) => any, label: string,
                        echo: string | ((instrument: any) => string)): Promise<boolean> {
    if (op) ops = [...ops, op];
    if (geom) frozen = [geom.lo, geom.hi];
    const ok = await editInstrument(build, label, echo, op);
    // a refused edit moves no head, so no answer comes to take it off
    if (!ok) ops = ops.filter((o) => o !== op);
    return ok;
  }

  function add(rawTT: number, rawH: number): PointOp | null {
    const g = geom;
    if (!g) return null;
    const tt = pixelRound(rawTT, (g.x1 - g.x0) / g.pw);
    const h = pixelRound(rawH, (g.hi - g.lo) / g.ph);
    let at = -1;
    const op: PointOp = { kind: "add", tt, h };
    void edited(op, (ins) => {
      const made = ins.background.two_theta ? withPointAdded(ins, tt, h) : null;
      if (!made) return null;
      at = made.index;
      return made.next;
    }, `background: point at ${tt}°`, () => addEcho(at, tt, h)).then((ok) => { op.refused = !ok; });
    return op;
  }

  async function movePoint(from: number, tt: number, h: number): Promise<boolean> {
    let k = -1;
    selectedAt = tt;
    const ok = await edited({ kind: "move", from, tt, h }, (ins) => {
      k = pointAt(ins, from);
      return k < 0 ? null : withPointMoved(ins, k, tt, h);
    }, `background: point at ${from}° moved`, () => moveEcho(k, tt, h));
    if (!ok && selectedAt === tt) selectedAt = from;
    return ok;
  }

  function remove(index: number) {
    if (deleteRefusal(points.length, index)) return;
    const from = points[index].two_theta;
    let k = -1;
    if (selectedAt === from) selectedAt = null;
    void edited({ kind: "delete", from }, (ins) => {
      k = pointAt(ins, from);
      return k < 0 ? null : withPointDeleted(ins, k);
    }, `background: point at ${from}° deleted`, () => deleteEcho(k));
  }

  function chooseCurve(next: Curve) {
    if (next === curve) return;
    void edited(undefined, (ins) => withCurve(ins, next), `background: ${next} curve`, curveEcho(next));
  }

  function keydown(ev: KeyboardEvent) {
    if (ev.key === "Alt") altHeld = true;
    if (!onscreen || !isShortcutTarget(ev)) return;
    if (ev.key === "Escape" && press) {
      // a box or a pan backs out, and places nothing (rule 2)
      plotEl?.releasePointerCapture?.(press.pointer);
      if (press.pan && press.moved) showX(press.pan);
      press = null;
      ev.preventDefault();
      return;
    }
    if (kind !== "manual") return;
    if (ev.key === "Escape" && drag) {
      // a drag backs out: the point goes back where it was (rule 2)
      plotEl?.releasePointerCapture?.(drag.pointer);
      drag = null;
      ev.preventDefault();
    } else if (ev.key === "Escape" && lastMove && selectedAt === lastMove.from && editable) {
      // right after a drag, the first Esc takes the move back (rule 2)
      const m = lastMove;
      lastMove = null;
      ev.preventDefault();
      void movePoint(m.from, m.tt, m.h);
    } else if (ev.key === "Escape" && selected !== null) {
      selectedAt = null;
    } else if ((ev.key === "Delete" || ev.key === "Backspace") && selected !== null && editable) {
      ev.preventDefault();
      remove(selected);
    }
  }

  /** The selected point's bar: on the point, or under it where the plot's
   *  top leaves no room above (rule 7: a control never covers its object). */
  let barWidth = $state(0);
  let barHeight = $state(0);
  const bar = $derived.by(() => {
    const g = geom, k = selected;
    if (!g || k === null || !points[k] || drag?.moved || kind !== "manual") return null;
    const s = spot(g, k);
    // zoomed away from the point, the bar has nothing to stand on
    if (!inPlot(g, s)) return null;
    const below = s.y - 10 - barHeight < 0;
    const half = barWidth / 2;
    return { left: Math.max(half, Math.min(width - half, s.x)),
             top: below ? s.y + 10 : s.y - 10, below };
  });
  const barPoint = $derived(selected !== null ? points[selected] ?? null : null);

  /** The selected point, for the agent (WP-2401). */
  export function selectedItems(): Picked[] {
    return barPoint?.path ? [{ path: barPoint.path, words: `point at ${barPoint.two_theta.toFixed(2)}°` }] : [];
  }
  const barTerm = $derived(barPoint ? terms.find((t) => t.path === barPoint.path)
    ?? header?.terms.find((t) => t.path === barPoint.path) ?? null : null);

  /** The Terms slider's value while it is dragged; committed on release, and
   *  on each arrow key. */
  let termsDrag = $state<number | null>(null);
  /** the value committed, shown until the answer that has it, so the next
   *  arrow key steps from it */
  let termsSent = $state<number | null>(null);
  const termCount = $derived(termsDrag ?? termsSent ?? terms.length);

  /** Keys pressed while an edit is on its way go as one edit, at the last value. */
  async function commitTerms(n: number) {
    termsDrag = null;
    if (n === (termsSent ?? terms.length)) return;
    const waiting = termsWait;
    termsSent = n;
    termsWait = true;
    if (waiting) return;
    let to = n;
    const count = (ins: any) => ins.background.coefficients?.length;
    const landed = await editInstrument((ins) => {
      termsWait = false;
      to = termsSent ?? n;
      return count(ins) === undefined || count(ins) === to ? null : withTerms(ins, to);
    }, () => `background: ${to} terms`, (ins) => termsEcho(count(ins), to));
    // no answer comes to take the committed value's place
    if (!landed && !termsWait) termsSent = null;
  }
  let termsWait = false;

  let stopDrag = $state<number | null>(null);
  let stopSent = $state<number | null>(null);
  const lambda = $derived(header?.lambda_smooth ?? 1);
  const stop = $derived(stopDrag ?? stopSent ?? lambdaStop(lambda));
  const lambdaShown = $derived((stopDrag ?? stopSent) !== null ? LAMBDA_STOPS[(stopDrag ?? stopSent)!] : lambda);
  const intensityUnits = $derived(header?.lambda_units === "intensity");

  async function commitStop(k: number) {
    stopDrag = null;
    if (stopSent === null ? LAMBDA_STOPS[k] === lambda : stopSent === k) return;
    const waiting = stopWait;
    stopSent = k;
    stopWait = true;
    if (waiting) return;
    let next = LAMBDA_STOPS[k];
    const landed = await editInstrument((ins) => {
      stopWait = false;
      next = LAMBDA_STOPS[stopSent ?? k];
      return [undefined, next].includes(ins.background.lambda_smooth) ? null : withLambda(ins, next);
    }, () => `background λ = ${next}`, () => `instrument.background.lambda_smooth = ${next}`);
    if (!landed && !stopWait) stopSent = null;
  }
  let stopWait = false;

  /** A watching window holds nothing: its chips say which terms are held. */
  const holdsLabel = $derived(watching ? "Held terms" : "Hold at last fit");

  /** The words "No band yet" stand where a refusal or a wait would, and give
   *  way to either (Yue, 2026-12-24, WP-2368). */
  const bandOwed = $derived(!!told && !loadError && !error && !busy
    && noBandYet(told, esd, watching));

  /** The title line carries no title: the tab names the graph (Yue,
   *  2026-12-18: "drop the title completely, since it's aleady in the tab").
   *  What is left is the state, a preview, a refusal, a wait or a missing
   *  band, and its tooltip says it whole. */
  const titleTip = $derived([
    step ? `Background at step ${step}` : "",
    previewing ? `Preview: the band once ${drawnHolds.length} pending hold`
      + `${drawnHolds.length === 1 ? "" : "s"} apply` : "",
    error ? `Edit refused: ${error}` : "",
    loadError ? `Band refused: ${loadError}` : "",
    told && bandOwed ? bandTitle(told, esd) : "",
  ].filter(Boolean).join(". ") || null);

  let canvas = $state<HTMLCanvasElement | null>(null);
  let width = $state(0);
  let height = $state(0);

  $effect(() => {
    void theme;
    void fontLoads();
    void width;
    void height;
    void multiplier;
    // the points' marks: a pointer gesture repaints them
    void [selected, hover, ghost, drag, altHeld, holds, points, press, view];
    const a = answer;
    if (!a || !canvas) return;
    const cv = canvas;
    // one microtask: the shell stamps the theme in an effect of the same flush
    void Promise.resolve().then(() => draw(cv, a));
  });

  function draw(cv: HTMLCanvasElement, a: Answer) {
    const ctx = cv.getContext?.("2d");
    if (!ctx) return;
    const W = cv.clientWidth, H = cv.clientHeight, dpr = devicePixelRatio || 1;
    if (!W || !H) return;
    cv.width = Math.round(W * dpr);
    cv.height = Math.round(H * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    const style = getComputedStyle(document.body);
    const ink = curveColors((n) => style.getPropertyValue(n));
    const muted = style.getPropertyValue("--muted").trim();
    const tt = a.arrays.two_theta, obs = a.arrays.y_obs, bg = a.arrays.y_background;
    if (!tt.length) return;
    const L = 52, R = 10, T = 8, B = 22;
    const pw = W - L - R, ph = H - T - B;
    const [x0, x1] = view.x ?? [tt[0], tt[tt.length - 1]];
    // the channels in view, and one more each side so the curve runs off it
    const i0 = Math.max(0, lower(tt, x0) - 1), i1 = Math.min(tt.length - 1, lower(tt, x1) + 1);
    const [lo, hi] = view.y ?? frozen ?? frame(bg.subarray(i0, i1 + 1));
    const px = (x: number) => L + ((x - x0) / (x1 - x0)) * pw;
    const py = (y: number) => T + ((hi - y) / (hi - lo)) * ph;
    const g: Geom = { L, T, pw, ph, x0, x1, lo, hi };
    if (!geom || Object.entries(g).some(([k, v]) => geom![k as keyof Geom] !== v)) geom = g;
    geomOf = a;

    // tick labels and no gridlines (`gui/STYLE.md` § Plots)
    ctx.font = `11px ${style.fontFamily}`;
    ctx.fillStyle = muted;
    ctx.textAlign = "right";
    for (const v of niceTicks(lo, hi, Math.max(2, Math.floor(ph / 48)))) {
      ctx.fillText(String(v), L - 6, Math.round(py(v)) + 4);
    }
    ctx.textAlign = "center";
    for (const v of niceTicks(x0, x1, Math.max(2, Math.floor(pw / 80)))) {
      ctx.fillText(`${v}°`, px(v), H - 6);
    }

    ctx.save();
    ctx.beginPath();
    ctx.rect(L, T, pw, ph);
    ctx.clip();
    // the data greyed: each pixel column's extremes, faded under the curve
    const cols = columnExtremes(tt, obs, x0, x1, pw);
    ctx.strokeStyle = ink.obs;
    ctx.globalAlpha = 0.45;
    ctx.lineWidth = 1;
    ctx.beginPath();
    for (let c = 0; c < cols.lo.length; c++) {
      if (Number.isNaN(cols.lo[c])) continue;
      const x = L + c + 0.5;
      ctx.moveTo(x, py(cols.lo[c]) + 0.5);
      ctx.lineTo(x, py(cols.hi[c]) - 0.5);
    }
    ctx.stroke();
    // zoomed until a pixel column holds a few points, a dot is too small
    // to judge a curve by, so each is the square the Pattern graph draws
    if (i1 - i0 < 3 * pw) {
      ctx.fillStyle = ink.obs;
      for (let i = i0; i <= i1; i++) ctx.fillRect(px(tt[i]) - 1.5, py(obs[i]) - 1.5, 3, 3);
    }
    // the band, then the curve over it
    if (a.arrays.band_esd) {
      const half = halfWidth(a.arrays.band_esd, multiplier);
      ctx.fillStyle = ink.bkg;
      ctx.globalAlpha = 0.3;
      ctx.beginPath();
      for (const [first, last] of bandRuns(half)) {
        ctx.moveTo(px(tt[first]), py(bg[first] + half[first]));
        for (let i = first + 1; i <= last; i++) ctx.lineTo(px(tt[i]), py(bg[i] + half[i]));
        for (let i = last; i >= first; i--) ctx.lineTo(px(tt[i]), py(bg[i] - half[i]));
        ctx.closePath();
      }
      ctx.fill();
    }
    ctx.globalAlpha = 1;
    ctx.strokeStyle = ink.bkg;
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    for (let i = i0; i <= i1; i++) {
      const x = px(tt[i]), y = py(bg[i]);
      if (i > i0) ctx.lineTo(x, y);
      else ctx.moveTo(x, y);
    }
    ctx.stroke();
    if (a.header.kind === "manual") drawPoints(ctx, g, ink.bkg, style);
    // the box a drag zooms to, in the wash the charts give theirs
    if (press?.moved && !press.pan) {
      const box = zoomBox(g, press.ax, press.ay, press.bx, press.by);
      const [xa, xb] = box.x ?? [L, L + pw], [ya, yb] = box.y ?? [T, T + ph];
      ctx.globalAlpha = 0.1;
      ctx.fillStyle = style.getPropertyValue("--fg").trim();
      if (box.x || box.y) ctx.fillRect(xa, ya, xb - xa, yb - ya);
      ctx.globalAlpha = 1;
    }
    ctx.restore();
  }

  /** The first channel at or past `v`. */
  function lower(x: Float64Array, v: number): number {
    let a = 0, b = x.length;
    while (a < b) {
      const m = (a + b) >> 1;
      if (x[m] < v) a = m + 1;
      else b = m;
    }
    return a;
  }

  /** A manual background's points over its curve, as the prototype draws
   *  them: a held point filled, a refined one hollow, in the curve's colour.
   *  The selected point is larger with a ring in the text ink and a hovered
   *  one has a thinner ring (`gui/STYLE.md` § Plots). Under Option the
   *  point a click would delete takes the danger colour, and a dashed mark
   *  shows where a click would add one (rule 9). */
  function drawPoints(ctx: CanvasRenderingContext2D, g: Geom, colour: string,
                      style: CSSStyleDeclaration) {
    const fg = style.getPropertyValue("--fg").trim();
    const panel = style.getPropertyValue("--panel").trim();
    const bad = style.getPropertyValue("--bad").trim();
    ctx.globalAlpha = 1;
    for (let k = 0; k < points.length; k++) {
      const { x, y } = spot(g, k);
      const sel = k === selected, hov = k === hover;
      const danger = hov && altHeld && !deleteRefusal(points.length, k);
      if (sel || hov) {
        ctx.beginPath();
        ctx.arc(x, y, sel ? 9 : 8, 0, 2 * Math.PI);
        ctx.strokeStyle = fg;
        ctx.lineWidth = sel ? 2 : 1;
        ctx.stroke();
      }
      ctx.beginPath();
      ctx.arc(x, y, 5, 0, 2 * Math.PI);
      ctx.fillStyle = danger ? bad : pointHeld(points[k]) ? colour : panel;
      ctx.fill();
      ctx.strokeStyle = danger ? bad : colour;
      ctx.lineWidth = 1.6;
      ctx.stroke();
    }
    // the point under a press shows before the button is up
    if (press?.places && !press.moved) {
      ctx.beginPath();
      ctx.arc(press.ax, press.ay, 5, 0, 2 * Math.PI);
      ctx.fillStyle = panel;
      ctx.fill();
      ctx.strokeStyle = colour;
      ctx.lineWidth = 1.6;
      ctx.stroke();
    }
    if (ghost && !drag && !press) {
      ctx.beginPath();
      ctx.arc(ghost.x, ghost.y, 5, 0, 2 * Math.PI);
      ctx.strokeStyle = colour;
      ctx.globalAlpha = 0.45;
      ctx.setLineDash([2, 2]);
      ctx.lineWidth = 1.4;
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.globalAlpha = 1;
    }
  }
</script>

<div class="bggraph">
  <div class="ghead">
    <!-- the state alone, its whole text as the tooltip, since this is what
         gives way (B1) -->
    <div class="gtitle" title={titleTip}>
      {#if step}<b>Step {step}</b>{/if}
      {#if previewing}<b class="pv">Preview</b>{/if}
      {#if loadError}<span class="bad">Band refused</span>
      {:else if error}<span class="bad">Edit refused</span>
      {:else if busy && !watching}<span>waiting for the run</span>
      {:else if bandOwed}<span>No band yet</span>{/if}
    </div>
    <div class="gctl">
      <!-- where the line runs out of room Type folds first, because people set it
           once. Band folds last, because people go between 3, 15 and 60 while
           they judge the curve (WP-2368) -->
      {#if kind === "chebyshev" || kind === "pspline" || kind === "manual"}
        <Choice label="Type" before="Type" rank={1} options={KINDS} value={kind} onchoose={chooseKind}
          disabled={busy} hint="Choose the kind of background" />
      {/if}
      <!-- each choice names the half-width it draws (Yue, 2026-12-18: "The
           total reads ± 3 ESD, but band drawn is indicated at X1. What does
           that mean?"), the ± written once before them (Yue, 2026-12-18:
           "Either use it once or not at all") -->
      <Choice label="Band" before="Band ±" after="esd" lead="Band" rank={2} options={BANDS} value={multiplier}
        onchoose={(m) => (multiplier = m)} disabled={!esd && !header?.band_pending} hint="Choose how wide the band is drawn"
        about={header ? bandTitle(header, esd, watching) : ""} />
    </div>
  </div>

  <div class="view">
    <!-- a manual background's points are edited here with the pointer; the
         bar, its menu and the keys are the routes that need none -->
    <div class="plot" bind:this={plotEl} bind:clientWidth={width} bind:clientHeight={height}
      class:onmark={hover !== null && !drag} class:dragging={!!drag?.moved}
      role="presentation" onpointerdown={down} onpointermove={move} onpointerup={up}
      onpointercancel={cancel} onpointerleave={leave} oncontextmenu={context} onwheel={wheel}>
      <canvas bind:this={canvas} aria-label="The background curve and its band over the observed pattern"></canvas>
      <!-- on the plot and only while zoomed: the title line has no room for it,
           where it would fold Type at a laptop's width and wrap at a narrower -->
      {#if zoomed}
        <button class="ghost showall" onclick={showAll} title="Show the whole curve">Show all</button>
      {/if}
      {#if bar && barPoint}
        {@const on = pointHeld(barPoint)}
        {@const refusal = deleteRefusal(points.length, selected ?? 0)}
        {@const lockedWhy = !barPoint.path ? "This point is still being placed" : barTerm && !holdable(barTerm) ? barTerm.held_because : null}
        <div class="selbar" class:below={bar.below} style:left="{bar.left}px" style:top="{bar.top}px"
          bind:clientWidth={barWidth} bind:clientHeight={barHeight} role="toolbar"
          aria-label="Background point">
          <span class="segmented" role="group" aria-label="Height">
            <button class:on aria-pressed={on} disabled={!canHold || !!lockedWhy}
              title={lockedWhy ?? "Hold this height"} onclick={() => setHeld(selected!, true)}>Held</button>
            <button class:on={!on} aria-pressed={!on} disabled={!canHold || !!lockedWhy}
              title={lockedWhy ?? "Refine this height"} onclick={() => setHeld(selected!, false)}>Refined</button>
          </span>
          <button class="ib" aria-label="Delete the point" title={refusal ?? "Delete the point"}
            disabled={!editable || !!refusal} onclick={() => remove(selected!)}>
            <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 4.5h10M6.5 4.5V3h3v1.5M4.5 4.5l.7 8.5h5.6l.7-8.5" /></svg>
          </button>
          <button class="ib" aria-label="Close" title="Close" onclick={() => (selectedAt = null)}>
            <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4.5 4.5l7 7M11.5 4.5l-7 7" /></svg>
          </button>
        </div>
      {/if}
    </div>
    <!-- one block of fixed height, whichever type is drawn, so a type
         choice moves nothing under it (principle 4) -->
    <div class="bgctls">
      {#if kind === "chebyshev"}
        <div class="bgctl">
          <span class="lab">Terms</span>
          <input type="range" min={TERMS_MIN} max={TERMS_MAX} step="1" aria-label="Terms"
            value={termCount} disabled={busy}
            oninput={(e) => (termsDrag = Number((e.currentTarget as HTMLInputElement).value))}
            onchange={(e) => commitTerms(Number((e.currentTarget as HTMLInputElement).value))}
            title="Drag to set how many terms the background has" />
          <span class="num">{String(termCount).padStart(2, " ")}</span>
        </div>
      {/if}
      {#if holdsApply(kind)}
        <div class="bgctl">
          <span class="lab">{holdsLabel}</span>
          <span class="chips" role="group" aria-label={holdsLabel}>
            {#each terms as term (term.path)}
              {@const k = termIndex(term.path)}
              {@const on = isHeld(term.path, term.held)}
              <button class="term" aria-pressed={on} aria-label={`Hold term ${k}`}
                disabled={!holdable(term) || busy || pending}
                title={holdable(term) ? `${on ? "Release" : "Hold"} term ${k}` : term.held_because}
                onclick={() => onhold(term.path, !on, term.held)}>{k}</button>
            {/each}
          </span>
        </div>
      {:else if kind === "manual"}
        <div class="bgctl">
          <span class="lab">Curve</span>
          <span class="segmented" role="group" aria-label="Curve">
            <button class:on={curve === "cubic"} aria-pressed={curve === "cubic"}
              disabled={busy} title="A natural cubic spline through the points"
              onclick={() => chooseCurve("cubic")}>Cubic spline</button>
            <button class:on={curve === "linear"} aria-pressed={curve === "linear"}
              disabled={busy} title="Straight lines between neighbouring points"
              onclick={() => chooseCurve("linear")}>Straight lines</button>
          </span>
        </div>
      {:else if kind === "pspline"}
        <div class="bgctl">
          <span class="lab">Stiffness</span>
          <!-- the stops are dimensionless: on a λ kept in intensity units
               (`BackgroundPSpline.lambda_units`) one would move the
               stiffness by orders of magnitude, so the slider is shown, not offered -->
          <input type="range" min="0" max={LAMBDA_STOPS.length - 1} step="1" aria-label="Stiffness"
            value={stop} disabled={busy || intensityUnits}
            title={intensityUnits ? "λ is in intensity units here, and the stops are dimensionless" : "Drag to set how stiff the background is"}
            oninput={(e) => (stopDrag = Number((e.currentTarget as HTMLInputElement).value))}
            onchange={(e) => commitStop(Number((e.currentTarget as HTMLInputElement).value))} />
          <span class="num">λ {lambdaShown}{#if intensityUnits} intensity⁻²{/if}</span>
        </div>
      {/if}
    </div>
  </div>
</div>

{#if ctx}
  <Menu at={ctx.at} label="Background point" items={ctxItems} onchoose={act}
    onclose={() => (ctx = null)} />
{/if}

<!-- a press anywhere but the point's bar ends the drag's Esc-to-undo (rule 2) -->
<svelte:window onkeydown={keydown} onkeyup={(e) => { if (e.key === "Alt") altHeld = false; }}
  onpointerdowncapture={(e) => { if (!onBar(e)) lastMove = null; }} />

<style>
  .bggraph {
    flex: 1 1 auto;
    min-height: 0;
    display: flex;
    flex-direction: column;
  }

  /* no title before it, so a state word starts the line */
  .gtitle > :first-child {
    margin-left: 0;
  }

  /* and the line keeps room for a state alone ("No band yet" is the widest
     that stays). The room is kept while no state shows, so a click that brings
     one moves nothing. */
  .gtitle {
    min-width: 5.6em;
  }

  .view {
    flex: 1 1 auto;
    min-height: 0;
    display: flex;
    flex-direction: column;
    padding: 0 16px 12px;
  }

  /* the plot is a card on the window's ground, as the pattern's is */
  .plot {
    position: relative;
    flex: 1 1 auto;
    min-height: 300px;
    border-radius: 6px;
    background: var(--panel);
    overflow: hidden;
    cursor: crosshair;
    user-select: none;
  }

  canvas {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
  }

  .showall {
    position: absolute;
    z-index: 2;
    top: 14px;
    right: 16px;
    background: var(--panel);
  }

  .plot.onmark {
    cursor: grab;
  }

  .plot.dragging {
    cursor: grabbing;
  }

  /* the selected point's bar, drawn as the Pattern graph's peak bar is: a
     floating layer standing on its point (`top` is the bar's foot), or
     hanging under it near the plot's top */
  .selbar {
    position: absolute;
    z-index: 3;
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 4px 8px;
    border: 1px solid var(--line);
    border-radius: 8px;
    background: var(--panel);
    box-shadow: 0 4px 14px color-mix(in srgb, var(--fg) 14%, transparent);
    white-space: nowrap;
    cursor: default;
    transform: translate(-50%, -100%);
  }

  .selbar.below {
    transform: translate(-50%, 0);
  }

  .bgctls {
    flex: none;
    height: 72px;
    margin-top: 8px;
  }

  .bgctl {
    display: flex;
    align-items: center;
    gap: 6px 14px;
    min-height: 32px;
    font-size: var(--text-sm);
    color: var(--muted);
  }

  .lab {
    flex: none;
    width: 8.5em;
  }

  .bgctl input[type="range"] {
    flex: 1 1 auto;
    min-width: 110px;
    max-width: 420px;
    accent-color: var(--accent);
  }

  .num {
    font-family: var(--mono-family);
    color: var(--fg);
    white-space: pre;
  }

  .chips {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 3px;
  }

  /* a term's hold: a toggle, pressed while held, as the prototype draws it */
  .chips .term {
    min-width: 24px;
    height: 24px;
    padding: 0 4px;
    border: 1px solid var(--line-strong);
    border-radius: 5px;
    background: none;
    font-family: var(--mono-family);
    font-size: var(--text-sm);
    font-weight: 400;
    color: var(--muted);
  }

  .chips .term[aria-pressed="true"] {
    border-color: var(--fg);
    background: var(--hover);
    color: var(--fg);
  }

  .chips .term:disabled {
    opacity: 0.45;
  }
</style>
