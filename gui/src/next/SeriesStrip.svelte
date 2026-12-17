<script lang="ts">
  /**
   * The series strip under the Pattern, Trends and Map graphs (WP-2243 task
   * 8; variant B of the 2026-12-04 review page, ruled "I like B for 2002.").
   *
   * Closed it is three rows: the lead lane, the warnings rug and the axis.
   * The lead lane plots the coordinate by default, and the menu on its label
   * switches it to a value Trends plots or to Rwp; a pattern the run flagged
   * draws a line through it (S1, S2). The rug counts each fit's warnings (S3).
   * A value lane shades its largest step between two patterns, the record's,
   * with its size in esd (S4). A drag along the strip, a click, ← →, Page
   * keys, Home and End move the selected pattern, and the graph above follows
   * it (S5, S6); the pointer's pattern is read in the status bar, the
   * readout's one place (S7; gui/CLAUDE.md § Plot); the strip is a slider to
   * a screen reader (S9). The ⌃ at its right opens a drawer over the bottom
   * of the graph, a lane for every other per-pattern number, with the key to
   * the flags (S8). The axis's label is the switch between the coordinate and
   * the pattern number, held by the frame for the strip, Trends and the Map
   * alike (settled 2026-12-04 under Yue's delegation, "your call").
   *
   * The rules are `seriesstrip.ts`'s; this file draws them, on canvases as
   * Trends does.
   */
  import { untrack } from "svelte";
  import type { HelpCorpus } from "../lib/help";
  import { curveColors } from "../lib/plot";
  import { esdText } from "../lib/series";
  import { fontLoads } from "./fonts";
  import Menu, { type MenuAt, type MenuEntry } from "./Menu.svelte";
  import type { StatusReadout } from "./readout";
  import {
    axisPositions, axisText, columnMarks, columnMax, columnOf, DENSE_PX, drawerKeys, envelope, keyStep, laneOf,
    laneSpan, leadChoices, markWord, positionAt, stripHasX, stripPoints, stripReadout, valueText,
    worstMark, type Lane,
  } from "./seriesstrip";
  import { axisWord } from "./seriesrun";
  import { hasCoordinates, type Against, type TrendsView } from "./seriestrends";

  let {
    trends = null,
    against = $bindable<Against>("x"),
    corpus = null,
    theme = "light",
    open = $bindable(false),
    lead = $bindable("x"),
    onselect = () => {},
    onreadout = () => {},
  }: {
    trends?: TrendsView | null;
    against?: Against;
    corpus?: HelpCorpus | null;
    theme?: string;
    /** the drawer is open */
    open?: boolean;
    /** the lead lane's key, kept by the frame so a tab switch keeps it */
    lead?: string;
    onselect?: (index: number) => void;
    onreadout?: (r: StatusReadout | null) => void;
  } = $props();

  /** the labels' column, the same in every row, and a little room right */
  const LEFT = 120, RIGHT = 30;
  const LEAD_H = 52, RUG_H = 12, LANE_H = 34, MARK_H = 14;

  const answer = $derived(trends?.answer ?? null);
  const trace = $derived(answer?.trace ?? null);
  const axis = $derived(trends?.axis ?? "index");
  const pts = $derived(answer ? stripPoints(answer) : []);
  const n = $derived(pts.length);
  const posOf = $derived(new Map(pts.map((p, k) => [p.index, k])));
  const choices = $derived(answer ? leadChoices(answer, trends!.plotted, axis, corpus) : []);
  const leadKey = $derived(choices.some((c) => c.key === lead) ? lead : choices[0]?.key ?? "rwp");
  const lane = (key: string) => (answer ? laneOf(key, answer, pts, axis, corpus, !!answer.fromFirst) : null);
  const leadLane = $derived(lane(leadKey));
  const rug = $derived(lane("warnings"));
  const drawer = $derived(open && answer
    ? drawerKeys(choices, leadKey).map(lane).filter((l): l is Lane => !!l) : []);
  const along = $derived<Against>(against === "x" && stripHasX(pts) ? "x" : "n");
  const sel = $derived(trends?.selected == null ? null : posOf.get(trends.selected) ?? null);
  const usedMarks = $derived([...new Set(pts.flatMap((p) => p.marks))]);

  let width = $state(0);
  let hover = $state<number | null>(null);
  let leadCv: HTMLCanvasElement | undefined = $state();
  let rugCv: HTMLCanvasElement | undefined = $state();
  let axisCv: HTMLCanvasElement | undefined = $state();
  let drawerCvs: HTMLCanvasElement[] = $state([]);

  $effect(() => {
    void theme; void fontLoads(); void width; void leadLane; void rug; void drawer; void sel; void hover; void along;
    void leadCv; void rugCv; void axisCv; void drawerCvs.length;
    // one microtask: the frame stamps the theme in an effect of the same flush
    void Promise.resolve().then(paint);
  });

  /** Every canvas, from the lanes' numbers. Returns the script time in ms. */
  export function paint(): number {
    const t0 = performance.now();
    if (leadCv && leadLane) drawLane(leadCv, leadLane, true);
    if (rugCv && rug) drawLane(rugCv, rug, false);
    drawer.forEach((l, k) => drawerCvs[k] && drawLane(drawerCvs[k], l, false));
    if (axisCv) drawAxis(axisCv);
    return performance.now() - t0;
  }

  function begin(cv: HTMLCanvasElement) {
    const ctx = cv.getContext?.("2d");
    if (!ctx) return null;
    const W = cv.clientWidth, H = cv.clientHeight, dpr = devicePixelRatio || 1;
    if (!W || !H || !n) return null;
    cv.width = Math.round(W * dpr);
    cv.height = Math.round(H * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    const style = getComputedStyle(cv);
    const read = (k: string) => style.getPropertyValue(k).trim();
    const ink = {
      obs: curveColors(read).obs, fg: read("--fg") || "#222", muted: read("--muted") || "#888",
      line: read("--line") || "#ddd", accent: read("--accent") || "#c65d0a",
      bad: read("--bad") || "#c00", warn: read("--warn") || "#a80", strong: read("--line-strong") || "#bbb",
      mono: read("--mono-family") || "monospace", panel: read("--panel") || "#fff",
    };
    const w = W - RIGHT;
    const colW = w / n;
    return { ctx, W, H, w, colW, ink, dense: colW < DENSE_PX, cols: Math.max(1, Math.floor(w)) };
  }

  /** a pattern's centre in px */
  const cx = (k: number, colW: number) => (k + 0.5) * colW;

  /** The ink and dash a flag draws with: failed solid red, unrecovered
   *  dashed red, reseeded and anything else dashed in the text's ink. */
  function flagStyle(code: string, ink: { bad: string; fg: string }): [string, number[]] {
    if (code === "SERIES_PATTERN_FAILED") return [ink.bad, []];
    if (code === "SEQUENTIAL_UNRECOVERED") return [ink.bad, [3, 2]];
    return [ink.fg, [2, 2]];
  }

  function drawLane(cv: HTMLCanvasElement, L: Lane, isLead: boolean) {
    const b = begin(cv);
    if (!b) return;
    const { ctx, H, w, colW, ink, dense, cols } = b;
    const top = 3, bot = H - 3;
    // the selected pattern: a band, and on the lead lane the thumb a drag holds
    if (sel !== null) {
      const sx = cx(sel, colW), bw = Math.max(colW, 3);
      ctx.fillStyle = ink.accent;
      ctx.globalAlpha = 0.18;
      ctx.fillRect(sx - bw / 2, 0, bw, H);
      ctx.globalAlpha = 1;
      if (isLead) {
        ctx.beginPath();
        ctx.moveTo(sx - 5, 0);
        ctx.lineTo(sx + 5, 0);
        ctx.lineTo(sx, 6);
        ctx.closePath();
        ctx.fill();
      }
    }
    // the value's largest step, the record's, hatched with its size
    const step = L.path ? trace?.largest_steps?.[L.path] : undefined;
    if (step) {
      const [ia, ib] = step.indices.map((i) => posOf.get(i) ?? i);
      const xa = Math.min(ia, ib) * colW, xb = (Math.max(ia, ib) + 1) * colW;
      const mid = (xa + xb) / 2, wa = Math.min(xa, mid - 3), wb = Math.max(xb, mid + 3);
      ctx.save();
      ctx.beginPath();
      ctx.rect(wa, 0, wb - wa, H);
      ctx.clip();
      ctx.strokeStyle = ink.strong; // chrome ink: the band carries no quantity (gui/CLAUDE.md, WP-1210)
      ctx.globalAlpha = 1;
      ctx.lineWidth = 1;
      for (let k = -H; k < wb - wa + H; k += 4) {
        ctx.beginPath();
        ctx.moveTo(wa + k, H);
        ctx.lineTo(wa + k + H, 0);
        ctx.stroke();
      }
      ctx.restore();
    }
    if (L.kind === "line") drawLine(ctx, L, top, bot, colW, dense, cols, ink.obs);
    else if (L.kind === "count") drawCount(ctx, L, top, bot, colW, dense, cols, ink.warn);
    else if (L.key === "flags") drawFlags(ctx, top, bot, colW, dense, cols, ink, false);
    else drawMarks(ctx, L, top, bot, colW, dense, cols, ink.fg);
    if (step) {
      // the step's size beside its band, on the panel's ground over the points
      const [ia, ib] = step.indices.map((i) => posOf.get(i) ?? i);
      const xa = Math.min(ia, ib) * colW, xb = (Math.max(ia, ib) + 1) * colW;
      const mid = (xa + xb) / 2, wa = Math.min(xa, mid - 3), wb = Math.max(xb, mid + 3);
      ctx.font = `10px ${ink.mono}`;
      const label = `${esdText(Math.abs(step.size_esd))} esd`;
      const tw = ctx.measureText(label).width;
      const lx = wb + 4 + tw > w ? wa - 4 - tw : wb + 4;
      ctx.fillStyle = ink.panel;
      ctx.fillRect(lx - 2, top - 1, tw + 4, 12);
      ctx.fillStyle = ink.muted;
      ctx.textAlign = "left";
      ctx.fillText(label, lx, top + 8);
    }
    // the lead lane carries the run's flags as lines through it
    if (isLead) drawFlags(ctx, top, bot, colW, dense, cols, ink, true);
    if (hover !== null) {
      const X = Math.round(cx(hover, colW)) + 0.5;
      ctx.strokeStyle = ink.fg;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(X, 0);
      ctx.lineTo(X, H);
      ctx.stroke();
    }
  }

  function drawLine(ctx: CanvasRenderingContext2D, L: Lane, top: number, bot: number, colW: number,
                    dense: boolean, cols: number, color: string) {
    const span = laneSpan(L.values);
    if (!span) return;
    const [lo, hi] = span;
    const py = (v: number) => bot - ((v - lo) / (hi - lo || 1)) * (bot - top);
    ctx.fillStyle = color;
    ctx.strokeStyle = color;
    if (dense) {
      // each pixel column's lowest to highest value
      envelope(L.values, cols).forEach((e, c) => {
        if (!e) return;
        const ya = py(e[1]), yb = py(e[0]);
        ctx.fillRect(c, ya - 0.6, 1, Math.max(1.2, yb - ya + 1.2));
      });
      return;
    }
    // dots joined faintly in order, the pen lifted where a pattern has none
    ctx.globalAlpha = 0.35;
    ctx.lineWidth = 1;
    ctx.beginPath();
    let pen = false;
    L.values.forEach((v, k) => {
      if (v === null) { pen = false; return; }
      if (pen) ctx.lineTo(cx(k, colW), py(v));
      else ctx.moveTo(cx(k, colW), py(v));
      pen = true;
    });
    ctx.stroke();
    ctx.globalAlpha = 1;
    const r = Math.max(1.2, Math.min(2.4, colW * 0.3));
    L.values.forEach((v, k) => {
      if (v === null) return;
      ctx.beginPath();
      ctx.arc(cx(k, colW), py(v), k === sel ? r + 1 : r, 0, 2 * Math.PI);
      ctx.fill();
    });
  }

  function drawCount(ctx: CanvasRenderingContext2D, L: Lane, top: number, bot: number, colW: number,
                     dense: boolean, cols: number, color: string) {
    // a loop, not a spread: a spread of every pattern overflows the stack on a long series
    let top_ = 1;
    for (const v of L.values) if (v !== null && v > top_) top_ = v;
    ctx.fillStyle = color;
    if (dense) {
      columnMax(L.values, cols).forEach((v, c) => {
        if (!v) return;
        const h = Math.max(2, (v / top_) * (bot - top));
        ctx.fillRect(c, bot - h, 1, h);
      });
      return;
    }
    const bw = Math.max(1, Math.min(8, colW * 0.6));
    L.values.forEach((v, k) => {
      if (!v) return;
      const h = Math.max(2, (v / top_) * (bot - top));
      ctx.fillRect(cx(k, colW) - bw / 2, bot - h, bw, h);
    });
  }

  function drawMarks(ctx: CanvasRenderingContext2D, L: Lane, top: number, bot: number, colW: number,
                     dense: boolean, cols: number, color: string) {
    ctx.fillStyle = color;
    if (dense) {
      columnMax(L.values, cols).forEach((v, c) => { if (v) ctx.fillRect(c, top, 2, bot - top); });
      return;
    }
    const bw = Math.max(2, Math.min(5, colW * 0.5));
    L.values.forEach((v, k) => { if (v) ctx.fillRect(cx(k, colW) - bw / 2, top, bw, bot - top); });
  }

  /** The run's flags: a line per flagged pattern, by its worst verdict. */
  function drawFlags(ctx: CanvasRenderingContext2D, top: number, bot: number, colW: number, dense: boolean,
                     cols: number, ink: { bad: string; fg: string }, through: boolean) {
    const at: Array<[number, string]> = dense
      ? columnMarks(pts, cols).flatMap((m, c) => (m ? [[c + 0.5, m] as [number, string]] : []))
      : pts.flatMap((p, k) => { const m = worstMark(p.marks); return m ? [[cx(k, colW), m] as [number, string]] : []; });
    ctx.lineWidth = through ? 2 : Math.max(2, Math.min(4, colW * 0.5));
    for (const [X, code] of at) {
      const [color, dash] = flagStyle(code, ink);
      ctx.strokeStyle = color;
      ctx.setLineDash(dash);
      ctx.beginPath();
      ctx.moveTo(X, top);
      ctx.lineTo(X, bot);
      ctx.stroke();
    }
    ctx.setLineDash([]);
  }

  function drawAxis(cv: HTMLCanvasElement) {
    const b = begin(cv);
    if (!b) return;
    const { ctx, H, w, colW, ink } = b;
    ctx.fillStyle = ink.muted;
    ctx.font = `11px ${ink.mono}`;
    ctx.textAlign = "center";
    const want = Math.max(2, Math.floor(w / 90));
    for (const k of axisPositions(n, want)) {
      const p = pts[k];
      const words = along === "x" && p.x !== null ? axisText(p.x) : String(k + 1);
      const tw = ctx.measureText(words).width;
      const X = Math.min(Math.max(cx(k, colW), tw / 2 + 1), w - tw / 2 - 1);
      ctx.fillText(words, X, H - 5);
    }
  }

  // -- the pointer: hover, click and drag (S5, S7) ----------------------------

  let dragging = false;

  function posAt(ev: PointerEvent): number {
    const cv = ev.currentTarget as HTMLElement;
    const r = cv.getBoundingClientRect();
    return positionAt(ev.clientX - r.left, r.width - RIGHT, n);
  }

  function choose(k: number) {
    const p = pts[k];
    if (p && p.index !== trends?.selected) onselect(p.index);
  }

  function down(ev: PointerEvent) {
    if (ev.button !== 0) return;
    const k = posAt(ev);
    if (k < 0) return;
    dragging = true;
    (ev.currentTarget as HTMLElement).setPointerCapture?.(ev.pointerId);
    choose(k);
  }

  function move(ev: PointerEvent) {
    const k = posAt(ev);
    if (k < 0) return;
    if (dragging) choose(k);
    if (k === hover) return;
    hover = k;
    onreadout(stripReadout(pts[k], n, axis, trace));
  }

  function up(ev: PointerEvent) {
    dragging = false;
    (ev.currentTarget as HTMLElement).releasePointerCapture?.(ev.pointerId);
  }

  function leave() {
    if (dragging || hover === null) return;
    hover = null;
    onreadout(null);
  }

  // a strip taken down under the pointer gets no pointerleave
  $effect(() => () => {
    if (untrack(() => hover) !== null) onreadout(null);
  });

  function key(ev: KeyboardEvent) {
    const to = keyStep(ev.key, sel, n);
    if (to === null) return;
    ev.preventDefault();
    ev.stopPropagation();
    choose(to);
  }

  // -- the lead lane's menu ---------------------------------------------------

  let leadAt = $state<MenuAt | null>(null);
  let leadButton: HTMLButtonElement | undefined = $state();

  function openLead() {
    if (leadAt) return (leadAt = null);
    const r = leadButton!.getBoundingClientRect();
    leadAt = { x: r.left, y: r.top - 4, align: "left" };
  }

  const leadItems = $derived<MenuEntry[]>(choices.map((c) => ({
    id: c.key, label: c.label, radio: true, checked: c.key === leadKey,
  })));

  // -- the axis's menu: what every series graph is drawn against -------------

  let axisAt = $state<MenuAt | null>(null);
  let axisButton: HTMLButtonElement | undefined = $state();
  /** the graphs' own test for a coordinate (Trends' `hasCoordinates`), so the
   *  menu always says, and can change, what Trends and the Map draw */
  const coords = $derived(answer ? hasCoordinates(answer) : false);
  const shown = $derived<Against>(against === "x" && coords ? "x" : "n");
  const axisName = $derived(axisWord(axis));

  function openAxis() {
    if (axisAt) return (axisAt = null);
    const r = axisButton!.getBoundingClientRect();
    axisAt = { x: r.left, y: r.top - 4, align: "left" };
  }

  const axisItems = $derived<MenuEntry[]>([
    { id: "x", label: axisName, radio: true, checked: shown === "x", disabled: !coords },
    { id: "n", label: "Pattern", radio: true, checked: shown === "n" },
  ]);

  const unitOf = (L: Lane | null) => (L?.unit ? L.unit : "");
  const selPoint = $derived(sel === null ? null : pts[sel] ?? null);
  const flagWords: Record<string, string> = {
    SERIES_PATTERN_FAILED: "solid", SEQUENTIAL_UNRECOVERED: "dashed", SEQUENTIAL_RESEED: "dotted",
  };
</script>

{#if answer && n}
  <div class="strip" bind:clientWidth={width} style:--left="{LEFT}px" style:--right="{RIGHT}px">
    {#if open}
      <!-- the drawer, over the bottom of the graph: every other number -->
      <div class="drawer" aria-label="Every number per pattern">
        {#if usedMarks.length}
          <p class="key">Flagged:
            {#each usedMarks as code (code)}
              <span class="kw" class:bad={code === "SERIES_PATTERN_FAILED" || code === "SEQUENTIAL_UNRECOVERED"}
                >{markWord(trace, code)}</span><span class="muted">{" "}({flagWords[code] ?? "dotted"}){" "}</span>
            {/each}
          </p>
        {/if}
        {#each drawer as L, k (L.key)}
          <div class="row" style:height="{L.kind === 'line' ? LANE_H : L.kind === 'count' ? 22 : MARK_H}px">
            <span class="lab muted" title={L.label}>{L.label}{#if L.unit}<small> {L.unit}</small>{/if}</span>
            <!-- svelte-ignore a11y_no_static_element_interactions -->
            <canvas bind:this={drawerCvs[k]} aria-label="{L.label} across the series"
              onpointerdown={down} onpointermove={move} onpointerup={up} onpointerleave={leave}></canvas>
          </div>
        {/each}
      </div>
    {/if}
    <div class="row lead" style:height="{LEAD_H}px">
      <span class="lab">
        <button class="menu" bind:this={leadButton} aria-haspopup="menu" aria-expanded={!!leadAt}
          title="What the lead lane plots" onclick={openLead}>{leadLane?.label ?? ""}<svg class="caret"
          viewBox="0 0 12 12" aria-hidden="true"><path d="M3 4.5l3 3 3-3" /></svg></button>
        {#if unitOf(leadLane)}<small class="muted unit">{unitOf(leadLane)}</small>{/if}
      </span>
      <div class="track" role="slider" tabindex="0" aria-label="Pattern in the series"
        aria-valuemin={1} aria-valuemax={n} aria-valuenow={sel === null ? undefined : sel + 1}
        aria-valuetext={selPoint ? valueText(selPoint, n, axis, trace) : "none selected"}
        onkeydown={key}>
        <canvas bind:this={leadCv} aria-hidden="true"
          onpointerdown={down} onpointermove={move} onpointerup={up} onpointerleave={leave}></canvas>
      </div>
      <button class="ib expand" aria-expanded={open} aria-label={open ? "Hide every number" : "Show every number"}
        title={open ? "Hide every number" : "Show every number"} onclick={() => (open = !open)}>
        <svg viewBox="0 0 16 16" aria-hidden="true">
          {#if open}<path d="M4 6l4 4 4-4" />{:else}<path d="M4 10l4-4 4 4" />{/if}
        </svg>
      </button>
    </div>
    <div class="row" style:height="{RUG_H}px">
      <span class="lab muted rug">Warnings</span>
      <!-- svelte-ignore a11y_no_static_element_interactions -->
      <canvas bind:this={rugCv} aria-hidden="true"
        onpointerdown={down} onpointermove={move} onpointerup={up} onpointerleave={leave}></canvas>
    </div>
    <div class="row axis">
      <span class="lab">
        <button class="menu" bind:this={axisButton} aria-haspopup="menu" aria-expanded={!!axisAt}
          aria-label="Against: {shown === 'x' ? axisName : 'Pattern'}"
          title="What the series graphs are drawn against" onclick={openAxis}>{shown === "x"
          ? axisName : "Pattern"}<svg class="caret" viewBox="0 0 12 12"
          aria-hidden="true"><path d="M3 4.5l3 3 3-3" /></svg></button>
      </span>
      <canvas bind:this={axisCv} aria-hidden="true"></canvas>
    </div>
  </div>
{/if}

{#if leadAt}
  <Menu at={leadAt} label="Lead lane" anchor={leadButton} items={leadItems}
    onchoose={(id) => { lead = id; leadAt = null; }} onclose={() => (leadAt = null)} />
{/if}

{#if axisAt}
  <Menu at={axisAt} label="Against" anchor={axisButton} items={axisItems}
    onchoose={(id) => { against = id as Against; axisAt = null; }} onclose={() => (axisAt = null)} />
{/if}

<style>
  .strip {
    position: relative;
    flex: none;
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 6px 0 2px;
    border-top: 1px solid var(--line);
    background: var(--panel);
  }

  .row {
    position: relative;
    display: flex;
    align-items: stretch;
  }

  .lab {
    flex: none;
    width: var(--left);
    box-sizing: border-box;
    padding: 0 10px 0 8px;
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    justify-content: center;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
    font-size: var(--text-sm);
  }

  .lab.rug,
  .lab small {
    font-size: var(--text-xs);
  }

  .lead .lab .unit {
    color: var(--muted);
  }

  .menu {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    max-width: 100%;
    padding: 1px 2px;
    border: 0;
    border-radius: 4px;
    background: none;
    color: var(--fg);
    font: inherit;
    cursor: pointer;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  @media (hover: hover) {
    .menu:hover {
      background: var(--hover);
    }
  }

  .caret {
    flex: none;
    width: 10px;
    height: 10px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.6;
    stroke-linecap: round;
    stroke-linejoin: round;
  }

  .track {
    flex: 1 1 auto;
    min-width: 0;
    display: flex;
    border-radius: 2px;
  }

  .track:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 1px;
  }

  canvas {
    display: block;
    flex: 1 1 auto;
    min-width: 0;
    height: 100%;
    cursor: pointer;
    touch-action: none;
  }

  .axis {
    height: 18px;
  }

  .axis canvas {
    cursor: default;
  }

  .expand {
    position: absolute;
    top: -4px;
    right: 2px;
  }

  .expand svg {
    width: 14px;
    height: 14px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.5;
  }

  /* the drawer opens over the bottom of the graph and keeps the strip short */
  .drawer {
    position: absolute;
    left: 0;
    right: 0;
    bottom: 100%;
    z-index: 4;
    display: flex;
    flex-direction: column;
    gap: 6px;
    max-height: 60vh;
    overflow-y: auto;
    padding: 8px 0;
    border-top: 1px solid var(--line-strong);
    background: var(--panel);
    box-shadow: 0 -6px 14px color-mix(in srgb, var(--fg) 12%, transparent);
  }

  .key {
    margin: 0 var(--right) 2px var(--left);
    font-size: var(--text-sm);
    color: var(--muted);
  }

  .kw {
    color: var(--fg);
  }

  .kw.bad {
    color: var(--bad);
  }

  .muted {
    color: var(--muted);
  }
</style>
