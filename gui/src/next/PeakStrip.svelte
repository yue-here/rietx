<script lang="ts">
  /**
   * The Peaks graph's overview (WP-2436, the maintainer's design of
   * 2026-12-30): the observed pattern on the Pattern graph's default
   * square-root scale, a number over each window's range, and a red band
   * beneath where the last fit is worst.
   *
   * It zooms as every rietx chart does: a drag zooms to what it crosses, the
   * wheel zooms about the pointer, Shift-wheel, a sideways scroll and Option-drag
   * pan, and a double-click shows everything (gui/STYLE.md, interaction rule 6).
   * A wheel turn that would show more than the whole pattern is left to the page,
   * so a scroll that crosses the strip goes on. A click shows and pins what is
   * under it, and a number is dragged to move its window.
   *
   * The bands, numbers and marks are DOM over the canvas, so moving a window
   * repaints nothing.
   */
  import type { Curves } from "rxplot";

  import { columnExtremes, niceTicks } from "../lib/background";
  import { type Win, winOf, winOfPeak } from "../lib/peakpins";
  import { fanOut, misfit, type Span, typedEnd } from "../lib/peakstrip";
  import type { Found } from "../lib/peakwin";
  import { curveColors } from "../lib/plot";
  import AngleBox from "./AngleBox.svelte";
  import { CLICK_PX, wheelZoom, within } from "./background";
  import { fontLoads } from "./fonts";

  let { curves, found, extent, wins, pinned, hot = null, theme = "light", words, onhot, onchoose, onshow, onplace,
        onrefused }: {
    curves: Curves;
    found: Found;
    /** the pattern's first and last 2θ */
    extent: Span;
    wins: readonly Win[];
    pinned: ReadonlySet<string>;
    /** the window under the pointer or the keyboard, here or in the grid */
    hot?: number | null;
    theme?: string;
    /** what stands at a window's angle, for the line underneath: its hkl, its
     *  phase and the rest */
    words: (w: Win) => [string, string, string];
    onhot: (slot: number | null) => void;
    /** show and pin this one. Answers with what takes that back */
    onchoose: (w: Win) => (() => void) | null;
    /** ring this window and bring it into view */
    onshow: (slot: number) => void;
    /** put this in the window: `done` once it is let go, null to put back what it held */
    onplace: (slot: number, w: Win | null, done: boolean) => void;
    onrefused: (why: string) => void;
  } = $props();

  /** The rows of the strip, in px: numbers, the lines down from them, the
   *  pattern, the red band and the 2θ labels. */
  const NUMBER = 18, LEAD = 8, PATTERN = 36, RED = 6, LABELS = 15;
  const TOP = NUMBER + LEAD, FOOT = TOP + PATTERN + 2 + RED, HEIGHT = FOOT + LABELS;
  /** Numbers stand this far apart, centre to centre, or more. */
  const APART = NUMBER + 4;
  /** How near the pointer a peak answers, in px. */
  const REACH = 9;
  /** Two clicks this close, in ms and px, are a double-click, as on the
   *  Pattern and Background graphs. */
  const DOUBLE_MS = 350, DOUBLE_PX = 6;

  let strip: HTMLElement | undefined = $state();
  let canvas: HTMLCanvasElement | undefined = $state();
  let width = $state(0);

  // ---- the range shown ----

  /** A zoom holds on the channels it was made on, a new fit of them included. */
  let zoom = $state.raw<{ of: string; span: Span } | null>(null);
  const of = $derived(extent.join());
  const zoomed = $derived(zoom?.of === of);
  const view = $derived<Span>(zoom && zoomed ? zoom.span : extent);

  /** Show this range. One with no two channels in it has nothing to show. */
  function showRange(span: Span): boolean {
    const tt = curves.arrays.two_theta;
    if (!(span[1] - span[0] > (extent[1] - extent[0]) / tt.length)) return false;
    const next = within(span, extent);
    zoom = next && { of, span: next };
    // the pointer is over another angle now, and says so when it next moves
    aim = null;
    return true;
  }

  const middle = () => (view[0] + view[1]) / 2;
  const pan = (by: number) => showRange([view[0] + by, view[1] + by]);
  const DOUBLE = Math.LN2 / 0.002;  // the wheel turn that halves or doubles the range

  function showAll() {
    // the button goes with the zoom, and the keyboard stays on the strip
    zoom = null;
    strip?.focus({ preventScroll: true });
  }

  function typed(side: "lo" | "hi", v: number): string {
    const next = typedEnd(side, v, view, extent);
    if ("why" in next) return next.why;
    if (!next.view) zoom = null;
    else if (!showRange(next.view)) return "No points lie in that range.";
    return "";
  }

  // ---- the pointer ----

  /** `strayed` once the pointer has left where it pressed, which is no click;
   *  `moved` once it has gone far enough along the strip to drag. `key` is what
   *  the window whose number it holds shows now. */
  type Press = { id: number; x: number; y: number; to: number; moved: boolean; strayed: boolean; found: Found;
                 span: Span; kind: "box" | "pan" | "number"; slot: number; key: string; at: Win | null };
  let press = $state.raw<Press | null>(null);
  let aim = $state.raw<Win | null>(null);
  /** the number under the pointer */
  let over = $state<number | null>(null);
  let lastClick: { t: number; x: number; undo: (() => void) | null } | null = null;

  const xOf = (e: MouseEvent) => e.clientX - strip!.getBoundingClientRect().left;
  const angleAt = (x: number) => view[0] + (x / width) * (view[1] - view[0]);
  const place = (t: number) => ((t - view[0]) / (view[1] - view[0])) * width;

  /** What a click at this pixel chooses. */
  function aimed(x: number): Win | null {
    if (!width || x < 0 || x > width) return null;
    const t = angleAt(x), peak = found.pick(t, (REACH * (view[1] - view[0])) / width);
    return peak ? winOfPeak(peak) : winOf(found, { phase: "", hkl: null, at: Math.round(t * 100) / 100 });
  }

  const slotOf = (e: Event) => {
    const n = (e.target as Element).closest<HTMLElement>("[data-slot]")?.dataset.slot;
    return n === undefined ? -1 : Number(n);
  };

  function down(e: PointerEvent) {
    if (e.button !== 0 || press || !width) return;
    const slot = slotOf(e), x = xOf(e);
    strip!.setPointerCapture?.(e.pointerId);
    press = { id: e.pointerId, x, y: e.clientY, to: x, moved: false, strayed: false, found, span: view, slot,
              key: wins[slot]?.key ?? "", at: null,
              kind: slot >= 0 ? "number" : e.altKey ? "pan" : "box" };
  }

  /** A fit landed under the gesture, or ⌘Z moved the windows: what it held is
   *  no longer there. */
  const stale = (p: Press) => p.found !== found || (p.slot >= 0 && wins[p.slot]?.key !== p.key);

  function move(e: PointerEvent) {
    const x = xOf(e);
    if (!press) {
      const slot = slotOf(e);
      over = slot >= 0 ? slot : null;
      onhot(over);
      aim = e.pointerType === "touch" || slot >= 0 ? null : aimed(x);
      return;
    }
    if (e.pointerId !== press.id) return;
    if (stale(press)) return cancel();
    const moved = press.moved || Math.abs(x - press.x) >= CLICK_PX;
    let at = press.at;
    if (moved && press.kind === "number") {
      const w = aimed(Math.min(width, Math.max(0, x)));
      // over a peak another window shows, it stays where it was
      if (w && !wins.some((o, i) => i !== press!.slot && (o.key === w.key || o.center === w.center))) at = w;
      if (at && at !== press.at) onplace(press.slot, at, false);
    } else if (moved && press.kind === "pan") {
      const by = ((press.x - x) / width) * (press.span[1] - press.span[0]);
      showRange([press.span[0] + by, press.span[1] + by]);
    }
    const strayed = press.strayed || moved || Math.abs(e.clientY - press.y) >= CLICK_PX;
    if (strayed) aim = null;
    press = { ...press, to: x, moved, strayed, at, key: at?.key ?? press.key };
  }

  function up(e: PointerEvent) {
    if (!press || e.pointerId !== press.id) return;
    const p = press;
    if (stale(p)) return cancel();
    press = null;
    if (p.moved) {
      lastClick = null;
      if (p.kind === "number" && p.at) onplace(p.slot, p.at, true);
      const x = [p.x, p.to].map((v) => Math.min(width, Math.max(0, v))).sort((a, b) => a - b);
      if (p.kind === "box" && x[1] - x[0] >= CLICK_PX) showRange([angleAt(x[0]), angleAt(x[1])]);
      return;
    }
    if (p.strayed) {
      lastClick = null;
      return;
    }
    if (lastClick && e.timeStamp - lastClick.t < DOUBLE_MS && Math.abs(p.x - lastClick.x) < DOUBLE_PX) {
      // the pair is one gesture, so what its first click pinned is let go
      lastClick.undo?.();
      lastClick = null;
      zoom = aim = null;
      return;
    }
    // with Option down a press pans, so it chooses nothing
    const w = p.kind === "box" ? aimed(p.x) : null;
    if (p.slot >= 0) onshow(p.slot);
    lastClick = { t: e.timeStamp, x: p.x, undo: w && onchoose(w) };
  }

  /** The gesture never happened: Esc, or the browser took the pointer away. */
  function cancel() {
    if (!press) return;
    const p = press;
    press = null;
    strip?.releasePointerCapture?.(p.id);
    if (p.kind === "number" && p.at) onplace(p.slot, null, true);
    if (p.kind === "pan" && p.moved && p.found === found) showRange(p.span);
  }

  function leave() {
    aim = over = null;
    onhot(null);
  }

  function wheel(e: WheelEvent) {
    if (press || !width) return;
    const sideways = !e.ctrlKey && (e.shiftKey || Math.abs(e.deltaX) > Math.abs(e.deltaY));
    // the whole pattern shows already, so a turn that would show more is the
    // page's. A pinch would zoom the page, and a sideways scroll can be the
    // browser's Back, so neither goes on
    if (!zoomed && !sideways && !e.ctrlKey && e.deltaY > 0) return;
    e.preventDefault();
    aim = null;
    if (sideways) pan(((view[1] - view[0]) * (e.deltaX || e.deltaY)) / 1000);
    else showRange(wheelZoom(view, angleAt(xOf(e)), e.deltaY));
  }

  function keydown(e: KeyboardEvent) {
    if (e.key === "Escape" && press) cancel();
    else if (e.metaKey || e.ctrlKey || e.altKey) return;
    // half the range at a time, as the Pattern graph's ‹ and › pan
    else if (e.key === "ArrowLeft") pan(-(view[1] - view[0]) / 2);
    else if (e.key === "ArrowRight") pan((view[1] - view[0]) / 2);
    else if (e.key === "+" || e.key === "=") showRange(wheelZoom(view, middle(), -DOUBLE));
    else if (e.key === "-" || e.key === "_") showRange(wheelZoom(view, middle(), DOUBLE));
    else return;
    e.preventDefault();
    e.stopPropagation();
  }

  // ---- what is drawn ----

  /** Each window's range and number, where it lies in the range shown. */
  const marks = $derived.by(() => {
    const seen = wins.map((w, slot) => ({ w, slot })).filter(({ w }) => w.hi > view[0] && w.lo < view[1]);
    const at = seen.map(({ w, slot }) => Math.min(width, Math.max(0,
      press?.kind === "number" && press.moved && press.slot === slot ? press.to : place(w.center))));
    const x = fanOut(at, APART, width);
    const share = (t: number) => Math.min(1, Math.max(0, (t - view[0]) / (view[1] - view[0])));
    return seen.map(({ w, slot }, i) => ({ w, slot, x: x[i], to: Math.min(width, Math.max(0, place(w.center))),
                                           left: share(w.lo), width: share(w.hi) - share(w.lo) }));
  });

  /** the line underneath: what the pointer is on, or the range a drag crosses */
  const readout = $derived.by((): [string, string, string] | null => {
    if (press?.moved && press.kind === "box") {
      const [a, b] = [press.x, press.to].map((x) => angleAt(Math.min(width, Math.max(0, x)))).sort((p, q) => p - q);
      return [`${a.toFixed(2)}° to ${b.toFixed(2)}°`, "", ""];
    }
    const w = press?.moved ? press.at : aim ?? (over !== null ? wins[over] : null);
    if (!w) return null;
    const [hkl, phase, rest] = words(w);
    return [`${w.center.toFixed(2)}° ${hkl}`, phase, rest];
  });

  /** The last fit's difference in esd, with its 2θ. */
  const fit = $derived.by(() => {
    const { two_theta: tt, fitted, delta } = curves.arrays;
    return fitted && delta ? { tt: Float64Array.from(fitted, (i) => tt[i]), delta } : null;
  });

  $effect(() => {
    void theme;
    void fontLoads();
    const cv = canvas, W = width, span = view, c = curves, f = fit;
    // one microtask: the shell stamps the theme in an effect of the same flush
    void Promise.resolve().then(() => cv && W && paint(cv, W, span, c, f));
  });

  function paint(cv: HTMLCanvasElement, W: number, span: Span, c: Curves, f: typeof fit) {
    const ctx = cv.getContext?.("2d");
    if (!ctx) return;
    const dpr = devicePixelRatio || 1, style = getComputedStyle(document.body);
    cv.width = Math.round(W * dpr);
    cv.height = Math.round(HEIGHT * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, HEIGHT);
    const { two_theta: tt, y_obs: obs } = c.arrays;
    // each pixel column as the extremes of the points under it, as the chart
    // module paints a dense pattern (gui/CLAUDE.md, WP-1461)
    const { lo, hi } = columnExtremes(tt, obs, span[0], span[1], W);
    const root = (v: number) => Math.sign(v) * Math.sqrt(Math.abs(v));
    let y0 = Infinity, y1 = -Infinity;
    for (let x = 0; x < lo.length; x++) {
      if (!(hi[x] >= lo[x])) continue;
      y0 = Math.min(y0, root(lo[x]));
      y1 = Math.max(y1, root(hi[x]));
    }
    if (y1 > y0) {
      const py = (v: number) => TOP + 1 + ((y1 - root(v)) / (y1 - y0)) * (PATTERN - 2);
      ctx.strokeStyle = curveColors((n) => style.getPropertyValue(n)).obs;
      ctx.lineWidth = 1;
      ctx.beginPath();
      let pen = false;
      for (let x = 0; x < lo.length; x++) {
        if (!(hi[x] >= lo[x])) continue;
        if (pen) ctx.lineTo(x + 0.5, py(hi[x])); else ctx.moveTo(x + 0.5, py(hi[x]));
        ctx.lineTo(x + 0.5, py(lo[x]));
        pen = true;
      }
      ctx.stroke();
    }
    if (f) {
      let n = 0;
      for (const t of f.tt) if (t >= span[0] && t <= span[1]) n++;
      // parts of 4 px, or wider where that would leave some with no channel
      const parts = Math.max(1, Math.min(Math.floor(W / 4), Math.floor(n / 2)));
      ctx.fillStyle = style.getPropertyValue("--bad").trim();
      misfit(f.tt, f.delta, span, parts).forEach((r, k) => {
        if (!(r > 0)) return;
        ctx.globalAlpha = 0.2 + 0.8 * r;
        ctx.fillRect((k * W) / parts, FOOT - RED, W / parts, RED);
      });
      ctx.globalAlpha = 1;
    }
    ctx.fillStyle = style.getPropertyValue("--muted").trim();
    ctx.font = `11px ${style.fontFamily}`;
    ctx.textAlign = "center";
    for (const t of niceTicks(span[0], span[1], Math.max(2, Math.floor(W / 90)))) {
      const x = ((t - span[0]) / (span[1] - span[0])) * W, text = `${t}°`, half = ctx.measureText(text).width / 2;
      if (x >= half && x <= W - half) ctx.fillText(text, x, HEIGHT - 3);
    }
  }
</script>

<!-- the pattern's own keys, as a slider has its own; the windows' numbers are
     read out with the windows, and typed there -->
<!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
<div class="overview" class:grabbing={press?.moved && press.kind !== "box"} style:height="{HEIGHT}px" role="application"
  tabindex="0" aria-label="Whole pattern, showing {view[0].toFixed(2)}° to {view[1].toFixed(2)}°"
  aria-keyshortcuts="ArrowLeft ArrowRight + -" bind:this={strip} bind:clientWidth={width}
  onpointerdown={down} onpointermove={move} onpointerup={up} onpointercancel={cancel} onpointerleave={leave}
  onwheel={wheel} onkeydown={keydown}>
  <canvas bind:this={canvas}></canvas>
  <svg class="leads" width="100%" height={TOP} aria-hidden="true">
    {#each marks as m (m.slot)}<line x1={m.x} y1={NUMBER} x2={m.to} y2={TOP} class:hot={m.slot === hot} />{/each}
  </svg>
  {#each marks as m (m.slot)}
    <span class="band" class:hot={m.slot === hot} style:top="{TOP}px" style:height="{PATTERN}px"
      style:left={`${m.left * 100}%`} style:width={`${m.width * 100}%`}></span>
    <span class="winno" class:on={pinned.has(m.w.key)} class:hot={m.slot === hot} data-slot={m.slot} aria-hidden="true"
      style:left="{m.x}px">{m.slot + 1}</span>
  {/each}
  {#if aim}
    <span class="aim" style:top="{TOP}px" style:height="{PATTERN}px" style:left="{place(aim.center)}px"></span>
  {/if}
  {#if press?.moved && press.kind === "box"}
    {@const a = Math.max(0, Math.min(press.x, press.to))}
    <span class="zooming" style:top="{TOP}px" style:height="{PATTERN}px" style:left="{a}px"
      style:width="{Math.min(width, Math.max(press.x, press.to)) - a}px"></span>
  {/if}
</div>

<div class="ends">
  <AngleBox value={view[0]} label="Start of the range shown" hint="Type where the range above starts"
    take={(v) => typed("lo", v)} {onrefused} />
  <span class="mid">
    <span class="read" class:unseen={!readout}>{#if readout}<span>{readout[0]}</span><span
      class="gives">{readout[1]}</span><span>{readout[2]}</span>{/if}</span>
    {#if zoomed}
      <button class="ghost" class:unseen={!!readout} onclick={showAll} title="Show the whole pattern above"
        >Show whole pattern</button>
    {/if}
  </span>
  <AngleBox value={view[1]} label="End of the range shown" hint="Type where the range above ends"
    take={(v) => typed("hi", v)} {onrefused} />
</div>

<style>
  .overview {
    position: relative;
    flex: none;
    margin: 0 16px;
    cursor: pointer;
    user-select: none;
    /* a finger drawn down the strip scrolls the page, and one drawn across zooms */
    touch-action: pan-y pinch-zoom;
  }

  .overview:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
    border-radius: 4px;
  }

  .overview.grabbing {
    cursor: grabbing;
  }

  canvas {
    display: block;
    width: 100%;
    height: 100%;
  }

  .leads {
    position: absolute;
    top: 0;
    left: 0;
    overflow: visible;
    pointer-events: none;
  }

  .leads line {
    stroke: color-mix(in srgb, var(--accent) 50%, transparent);
  }

  .leads line.hot {
    stroke: var(--accent);
  }

  /* a shown window's range: an accent wash, the accent marking a selection
     on a plot (gui/STYLE.md § Colour) */
  .band {
    position: absolute;
    background: color-mix(in srgb, var(--accent) 22%, transparent);
    pointer-events: none;
  }

  .band.hot {
    background: color-mix(in srgb, var(--accent) 42%, transparent);
  }

  .winno {
    position: absolute;
    top: 0;
    transform: translateX(-50%);
    cursor: grab;
  }

  .grabbing .winno {
    cursor: inherit;
  }

  /* where a click would put a window (gui/STYLE.md, interaction rule 9) */
  .aim {
    position: absolute;
    width: 10px;
    margin-left: -5px;
    border: 1px dashed var(--accent);
    pointer-events: none;
  }

  .zooming {
    position: absolute;
    border: solid var(--accent);
    border-width: 0 1px;
    background: color-mix(in srgb, var(--accent) 14%, transparent);
    pointer-events: none;
  }

  /* the range's ends stand under the strip's own, as a slider's do under its
     track (gui/STYLE.md § Interaction) */
  .ends {
    flex: none;
    display: flex;
    align-items: center;
    gap: 8px;
    height: 28px;
    margin: 0 16px 8px;
  }

  /* one cell for the readout and the button, so neither moves the other */
  .mid {
    flex: 1 1 0;
    min-width: 0;
    display: grid;
    align-items: center;
    justify-items: center;
  }

  .mid > * {
    grid-area: 1 / 1;
    max-width: 100%;
  }

  .read {
    display: flex;
    white-space: pre;
    color: var(--muted);
  }

  .read .gives {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .unseen {
    visibility: hidden;
  }
</style>
