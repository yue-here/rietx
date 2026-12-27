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
   * instrument edit, as Terms does. The bar's Held and Refined are the hold
   * verb, pending like a chip. A point's path is its place in 2θ order, so an
   * add or a delete renumbers the points after it: the server carries their
   * holds to the new paths (`gui/session.py:_manual_moves`) and names the
   * renumbering, and the pending holds follow it here (`movedHolds`). An end
   * point stays at its end, since the points must cover the fitted range, and
   * a drag stays between its neighbours, so a move renumbers nothing.
   *
   * Nothing a click here changes may move the layout (interaction rule 8):
   * the controls keep their rows, and a refusal is the title's state. While
   * points are edited the y frame stays where it was, so the axes do not move
   * under the pointer between one click and the next.
   */
  import type { Picked } from "./agent";
  import { instrumentScript, type Say } from "./console";
  import { fontLoads } from "./fonts";
  import { ApiError, api, type InstrumentEdit } from "../api";
  import { isShortcutTarget } from "../lib/palette";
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
  import { LAMBDA_STOPS, TERMS_MAX, TERMS_MIN, addEcho, curveEcho, deleteEcho, deleteRefusal,
           dragSpan, heldWith, kindEcho, lambdaStop, moveEcho, movedHolds, pendingHolds,
           pixelRound, switchKind, termsEcho, withCurve, withPointAdded,
           withPointDeleted, withPointMoved, withTerms, type Curve, type Kind,
           type ManualPoint } from "./background";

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
  let loadedKey = "";
  let multiplier = $state<Multiplier>(1);
  /** the instrument edits on their way, which go one at a time */
  let sending = $state(0);
  const pending = $derived(sending > 0);
  let lastEdit: Promise<unknown> = Promise.resolve();
  let seq = 0;

  /** Every pending hold: the band is fetched with them. */
  const sentHolds = $derived(pendingHolds(holds));
  const header = $derived(answer?.header ?? null);
  const esd = $derived(answer?.arrays.band_esd ?? null);
  const terms = $derived(header ? coefficientTerms(header.terms) : []);
  const kind = $derived(header?.kind ?? "");
  /** the holds the band on screen was drawn with, from its answer */
  const drawnHolds = $derived(header?.pending_holds ?? []);
  const previewing = $derived(drawnHolds.length > 0);

  async function load(key: string, hold: string[]) {
    const mine = ++seq;
    try {
      const { unpack } = await import("./rxplot.mjs");
      const next = unpack(await api.background(hold)) as unknown as Answer;
      if (mine !== seq) return;
      // a point edit keeps the frame it was made in, over the same channels,
      // and so does a refetch at the same head (a hold pressed): only a head
      // another verb moved (a run, a checkout) frames the curve again
      const kept = keepFrame || next.header.head === answer?.header.head;
      frozen = kept && frozen && next.header.kind === "manual"
        && next.arrays.two_theta.length === answer?.arrays.two_theta.length ? frozen : null;
      keepFrame = false;
      answer = next;
      loadedKey = key;
      loadError = "";
      if (!pending) termsSent = stopSent = null;
    } catch (exc) {
      if (mine !== seq) return;
      loadError = exc instanceof ApiError ? exc.message : String(exc);
      // no answer will come to clear a point edit's wait, so the graph takes
      // gestures again rather than staying locked on the failed reload
      keepFrame = false;
    }
  }

  // the head is the reload signal, the protocol beside it (a mode, range or
  // region change moves the channels and the free set but not the head), and
  // the pending holds the band is drawn for. A run in flight answers 409, so
  // wait for idle.
  $effect(() => {
    if ((busy && !watching) || !head) return;
    const hold = sentHolds;
    const key = JSON.stringify([head, protocol, hold]);
    if (key === loadedKey) return;
    void load(key, hold);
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
                          echo: string | ((instrument: any) => string)): Promise<boolean> {
    sending += 1;
    const mine = lastEdit.then(() => sendEdit(build, label, echo)).finally(() => (sending -= 1));
    lastEdit = mine;
    return mine;
  }

  async function sendEdit(build: (instrument: any) => any, label: string | (() => string),
                          echo: string | ((instrument: any) => string)): Promise<boolean> {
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
      // before the ended paths drop it
      const follow = movedHolds(holds, answer.renamed ?? {}, serverHeld);
      const ended = endedBy(answer);
      if (ended) ondropped(ended);
      for (const [path, held, was] of follow) onhold(path, held, was);
      onmoved();
      return true;
    } catch (exc) {
      error = (exc as Error).message;
      return false;
    }
  }

  /** The register's hold on a path, as the answer on screen serves it. */
  function serverHeld(path: string): boolean {
    return header?.terms.find((t) => t.path === path)?.held ?? false;
  }

  function chooseKind(next: Kind) {
    if (!answer || next === kind) return;
    const tt = answer.arrays.two_theta;
    const lo = tt[0], hi = tt[tt.length - 1];
    const seed = next === "manual" ? header?.manual_seed : undefined;
    if (next === "manual" && !seed) return;
    selected = null;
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

  /** the y frame a point edit keeps across its reload */
  let frozen: [number, number] | null = null;
  /** a point edit was sent and its answer is not drawn yet */
  let keepFrame = $state(false);

  const points = $derived<ManualPoint[]>(header?.kind === "manual" ? header.points ?? [] : []);
  const curve = $derived<Curve>(header?.curve ?? "cubic");
  /** the graph takes no gesture between an edit and the answer drawing it,
   *  so a click on a point just placed lands on it */
  const editable = $derived(kind === "manual" && !busy && !pending && !keepFrame);

  /** The plot's frame as last drawn: what turns a pixel into 2θ and counts. */
  type Geom = { L: number; T: number; pw: number; ph: number; x0: number; x1: number;
                lo: number; hi: number };
  let geom = $state.raw<Geom | null>(null);

  let selected = $state<number | null>(null);
  let hover = $state<number | null>(null);
  let ghost = $state<{ x: number; y: number } | null>(null);
  let altHeld = $state(false);
  type Drag = { k: number; pointer: number; sx: number; sy: number; moved: boolean;
                tt: number; h: number };
  let drag = $state<Drag | null>(null);
  /** the move just made, which the first Esc takes back while the point is
   *  still selected and nothing but its bar was pressed since (rule 2) */
  let lastMove: { k: number; tt: number; h: number } | null = null;
  let ctx = $state<{ at: MenuAt; k: number } | null>(null);
  let plotEl = $state<HTMLDivElement | null>(null);

  // a selection whose point went, or a type that has none, clears itself
  $effect(() => {
    if (selected !== null && selected >= points.length) selected = null;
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

  /** Is the event on the point's bar, which takes its own clicks? */
  const onBar = (ev: Event) => !!(ev.target as Element | null)?.closest?.(".selbar");

  function down(ev: PointerEvent) {
    if (kind !== "manual" || ev.button !== 0 || onBar(ev)) return;
    const g = geom, at = pointer(ev);
    if (!g || !at || !inPlot(g, at) || !editable) return;
    ev.preventDefault();
    const hit = hitAt(at);
    lastMove = null;
    if (ev.altKey) {
      if (hit !== null) remove(hit);
      return;
    }
    if (hit !== null) {
      selected = hit;
      drag = { k: hit, pointer: ev.pointerId, sx: at.x, sy: at.y, moved: false,
               tt: points[hit].two_theta, h: points[hit].height };
      plotEl?.setPointerCapture?.(ev.pointerId);
    } else if (selected !== null) {
      selected = null;  // a click elsewhere closes the bar (rule 3)
    } else {
      add(ttOf(g, at.x), yOf(g, at.y));
    }
  }

  function move(ev: PointerEvent) {
    altHeld = ev.altKey;
    const g = geom, at = pointer(ev);
    if (!g || !at) return;
    const d = drag;
    if (d) {
      if (!d.moved && Math.hypot(at.x - d.sx, at.y - d.sy) < DRAG_START_PX) return;
      const step = (g.x1 - g.x0) / g.pw, rise = (g.hi - g.lo) / g.ph;
      const [a, b] = dragSpan(points, d.k, 10 ** -Math.max(0, Math.ceil(-Math.log10(step))));
      const tt = a === b ? a : Math.min(b, Math.max(a, pixelRound(ttOf(g, at.x), step)));
      const h = pixelRound(Math.min(g.hi, Math.max(g.lo, yOf(g, at.y))), rise);
      drag = { ...d, moved: true, tt, h };
      return;
    }
    if (kind !== "manual" || !editable || !inPlot(g, at) || onBar(ev)) {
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
    const d = drag;
    if (!d || d.pointer !== ev.pointerId) return;
    drag = null;
    plotEl?.releasePointerCapture?.(ev.pointerId);
    if (!d.moved) return;
    const was = points[d.k];
    const before = { k: d.k, tt: was.two_theta, h: was.height };
    void movePoint(d.k, d.tt, d.h).then((ok) => { if (ok) lastMove = before; });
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
    selected = hit;
    ctx = { at: { x: ev.clientX, y: ev.clientY }, k: hit };
  }

  const ctxItems = $derived<MenuEntry[]>(ctx && points[ctx.k] ? [
    { id: "held", label: "Held", radio: true, checked: isHeld(points[ctx.k].path, points[ctx.k].held),
      title: "Hold this height", disabled: !editable },
    { id: "refined", label: "Refined", radio: true,
      checked: !isHeld(points[ctx.k].path, points[ctx.k].held),
      title: "Refine this height", disabled: !editable },
    "-",
    { id: "delete", label: "Delete", disabled: !editable || !!deleteRefusal(points.length, ctx.k),
      title: deleteRefusal(points.length, ctx.k) ?? "Delete this point" },
  ] : []);

  function act(id: string) {
    const k = ctx?.k;
    ctx = null;
    if (k === undefined || !points[k]) return;
    if (id === "held" || id === "refined") setHeld(k, id === "held");
    else if (id === "delete") remove(k);
  }

  function setHeld(k: number, held: boolean) {
    const p = points[k];
    if (!p || isHeld(p.path, p.held) === held) return;
    onhold(p.path, held, p.held);
  }

  async function edited(build: (instrument: any) => any, label: string,
                        echo: string | ((instrument: any) => string)): Promise<boolean> {
    keepFrame = true;
    frozen = geom ? [geom.lo, geom.hi] : null;
    const ok = await editInstrument(build, label, echo);
    // a refused or empty edit moves no head, so no answer comes to clear it
    if (!ok) keepFrame = false;
    return ok;
  }

  function add(rawTT: number, rawH: number) {
    const g = geom;
    if (!g) return;
    const tt = pixelRound(rawTT, (g.x1 - g.x0) / g.pw);
    const h = pixelRound(rawH, (g.hi - g.lo) / g.ph);
    let at = -1;
    void edited((ins) => {
      const made = withPointAdded(ins, tt, h);
      if (!made) return null;
      at = made.index;
      return made.next;
    }, `background: point at ${tt}°`, () => addEcho(at, tt, h));
  }

  function movePoint(k: number, tt: number, h: number): Promise<boolean> {
    return edited((ins) => withPointMoved(ins, k, tt, h), `background: point ${k} moved`,
      moveEcho(k, tt, h));
  }

  function remove(k: number) {
    if (deleteRefusal(points.length, k)) return;
    if (selected === k) selected = null;
    void edited((ins) => withPointDeleted(ins, k), `background: point ${k} deleted`,
      deleteEcho(k));
  }

  function chooseCurve(next: Curve) {
    if (next === curve) return;
    void edited((ins) => withCurve(ins, next), `background: ${next} curve`, curveEcho(next));
  }

  function keydown(ev: KeyboardEvent) {
    if (ev.key === "Alt") altHeld = true;
    if (!onscreen || kind !== "manual" || !isShortcutTarget(ev)) return;
    if (ev.key === "Escape" && drag) {
      // a drag backs out: the point goes back where it was (rule 2)
      plotEl?.releasePointerCapture?.(drag.pointer);
      drag = null;
      ev.preventDefault();
    } else if (ev.key === "Escape" && lastMove && selected === lastMove.k && editable) {
      // right after a drag, the first Esc takes the move back (rule 2)
      const m = lastMove;
      lastMove = null;
      ev.preventDefault();
      void movePoint(m.k, m.tt, m.h);
    } else if (ev.key === "Escape" && selected !== null) {
      selected = null;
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
    const below = s.y - 10 - barHeight < 0;
    const half = barWidth / 2;
    return { left: Math.max(half, Math.min(width - half, s.x)),
             top: below ? s.y + 10 : s.y - 10, below };
  });
  const barPoint = $derived(selected !== null ? points[selected] ?? null : null);

  /** The selected point, for the agent (WP-2401). */
  export function selectedItems(): Picked[] {
    return barPoint ? [{ path: barPoint.path, words: `point at ${barPoint.two_theta.toFixed(2)}°` }] : [];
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
  const bandOwed = $derived(!!header && !loadError && !error && !busy
    && noBandYet(header, esd, watching));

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
    header && bandOwed ? bandTitle(header, esd) : "",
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
    void [selected, hover, ghost, drag, altHeld, holds];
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
    const x0 = tt[0], x1 = tt[tt.length - 1];
    const [lo, hi] = frozen ?? frame(bg);
    const px = (x: number) => L + ((x - x0) / (x1 - x0)) * pw;
    const py = (y: number) => T + ((hi - y) / (hi - lo)) * ph;
    const g: Geom = { L, T, pw, ph, x0, x1, lo, hi };
    if (!geom || Object.entries(g).some(([k, v]) => geom![k as keyof Geom] !== v)) geom = g;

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
    for (let i = 0; i < tt.length; i++) {
      const x = px(tt[i]), y = py(bg[i]);
      if (i) ctx.lineTo(x, y);
      else ctx.moveTo(x, y);
    }
    ctx.stroke();
    if (a.header.kind === "manual") drawPoints(ctx, g, ink.bkg, style);
    ctx.restore();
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
      ctx.fillStyle = danger ? bad : isHeld(points[k].path, points[k].held) ? colour : panel;
      ctx.fill();
      ctx.strokeStyle = danger ? bad : colour;
      ctx.lineWidth = 1.6;
      ctx.stroke();
    }
    if (ghost && !drag) {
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
      {#if kind === "chebyshev" || kind === "pspline" || kind === "manual"}
        <span class="vg">Type
          <span class="segmented" role="group" aria-label="Type">
            <button class:on={kind === "chebyshev"} aria-pressed={kind === "chebyshev"}
              disabled={busy} title="A Chebyshev polynomial, its terms refined"
              onclick={() => chooseKind("chebyshev")}>Chebyshev</button>
            <button class:on={kind === "pspline"} aria-pressed={kind === "pspline"}
              disabled={busy} title="A smooth spline co-refined under a stiffness penalty"
              onclick={() => chooseKind("pspline")}>P-spline</button>
            <button class:on={kind === "manual"} aria-pressed={kind === "manual"}
              disabled={busy} title="A curve through points placed on the graph, their heights refined"
              onclick={() => chooseKind("manual")}>Manual</button>
          </span>
        </span>
      {/if}
      <!-- each choice names the half-width it draws (Yue, 2026-12-18: "The
           total reads ± 3 ESD, but band drawn is indicated at X1. What does
           that mean?"), the ± written once before them (Yue, 2026-12-18:
           "Either use it once or not at all") -->
      <span class="vg" title={header ? bandTitle(header, esd, watching) : null}>Band ±
        <span class="segmented" role="group" aria-label="Band">
          {#each BAND_MULTIPLIERS as m (m)}
            <button class:on={multiplier === m} aria-pressed={multiplier === m} disabled={!esd}
              aria-label={`±${BAND_LEVEL * m} esd`}
              onclick={() => (multiplier = m)} title={`Draw the band at ±${BAND_LEVEL * m} esd`}>{BAND_LEVEL * m}</button>
          {/each}
        </span>
        esd
      </span>
    </div>
  </div>

  <div class="view">
    <!-- a manual background's points are edited here with the pointer; the
         bar, its menu and the keys are the routes that need none -->
    <div class="plot" bind:this={plotEl} bind:clientWidth={width} bind:clientHeight={height}
      class:onmark={hover !== null && !drag} class:dragging={!!drag?.moved}
      role="presentation" onpointerdown={down} onpointermove={move} onpointerup={up}
      onpointercancel={up} onpointerleave={leave} oncontextmenu={context}>
      <canvas bind:this={canvas} aria-label="The background curve and its band over the observed pattern"></canvas>
      {#if bar && barPoint}
        {@const on = isHeld(barPoint.path, barPoint.held)}
        {@const refusal = deleteRefusal(points.length, selected ?? 0)}
        {@const lockedWhy = barTerm && !holdable(barTerm) ? barTerm.held_because : null}
        <div class="selbar" class:below={bar.below} style:left="{bar.left}px" style:top="{bar.top}px"
          bind:clientWidth={barWidth} bind:clientHeight={barHeight} role="toolbar"
          aria-label="Background point">
          <span class="segmented" role="group" aria-label="Height">
            <button class:on aria-pressed={on} disabled={!editable || !!lockedWhy}
              title={lockedWhy ?? "Hold this height"} onclick={() => setHeld(selected!, true)}>Held</button>
            <button class:on={!on} aria-pressed={!on} disabled={!editable || !!lockedWhy}
              title={lockedWhy ?? "Refine this height"} onclick={() => setHeld(selected!, false)}>Refined</button>
          </span>
          <button class="ib" aria-label="Delete the point" title={refusal ?? "Delete the point"}
            disabled={!editable || !!refusal} onclick={() => remove(selected!)}>
            <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 4.5h10M6.5 4.5V3h3v1.5M4.5 4.5l.7 8.5h5.6l.7-8.5" /></svg>
          </button>
          <button class="ib" aria-label="Close" title="Close" onclick={() => (selected = null)}>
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

  /* and the line keeps no room for a title, so beside a model panel as wide
     as the atom table needs its controls stay inside the graph (WP-2388) */
  .gtitle {
    min-width: 0;
  }

  /* Narrower than the two choices side by side, Type stands over the band's
     choice, and the state word takes the room left beside one of them. A line
     kept for the word would be empty until a preview, and one that came with
     it would move the plot (WP-2378) */
  .bggraph {
    container-type: inline-size;
  }

  @container (max-width: 38em) {
    .gctl {
      display: contents;
    }

    .gctl > .vg {
      color: var(--muted);
    }

    .gctl > .vg:first-child:not(:last-child) {
      order: -1;
    }

    .gtitle {
      min-width: 5em;
    }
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
  }

  canvas {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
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
