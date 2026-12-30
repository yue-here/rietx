<script lang="ts">
  /**
   * The Peaks graph at `/next` (WP-2218, inventory rows 59-62): today's
   * Single peaks graph (`panels/PeakWindows.svelte`, WP-2128), moved here and
   * drawn to the prototype.
   *
   * The maintainer's rulings of 2026-11-07: the single-peak comparison plots
   * are liked (third review), and the comparison scale is fixed at the last
   * fit while a preview changes, "the logical expectation of someone trying to
   * compare something" (fourth review). So the windows and their y ranges come
   * from the last fit's curves alone (`lib/peakwin.ts`), and a preview that
   * grows a peak runs off the top of its window.
   *
   * The prototype's screen, restated in WP-2218 § Context: a title line saying
   * what the graph shows, with what each window draws; windows in a grid of
   * columns at least 240 px wide, each titled ‹, the 2θ in mono, the hkl and
   * phase muted, ›. They stand under an overview of the whole pattern that
   * shades each shown window's range (the maintainer's look of 2026-11-19).
   * "Show" chooses which peaks the windows open on, with a line that says how
   * (WP-2436, approved 2026-12-30). Six open, in place of as many as fit, and
   * the grid scrolls where it has no room for them. "Data and model" draws the crosses, the last fit and any
   * preview over a 44 px residual strip with its ±3 esd band. "Peak shape
   * alone" draws the model over its background, the last fit and the preview.
   * Under a preview the last fit is the grey `--plot-last`, solid (the
   * maintainer, 2026-11-18: "not dashed").
   *
   * The graph fetches the last fit's curves itself, keyed on the frame's
   * `plotKey`, because the Pattern graph is unmounted while this tab shows; it
   * hands each payload up, so the sliders' ranges follow a fit landed here.
   */
  import type { Curves } from "rxplot";

  import type { PreviewAnswer } from "../lib/interactive";
  import { formatHkl } from "../lib/peaks";
  import { arrange, choosePeaks, type Choosing, FIGURE_MIN, fittedRange, holding, howChosen, netCurve, peakList,
           shapeRange, windowRange, type PeakWindow } from "../lib/peakwin";
  import { curveColors } from "../lib/plot";
  import Choice from "./Choice.svelte";
  import Menu, { type MenuAt, type MenuItem } from "./Menu.svelte";
  import { midline } from "./words";
  import { fontLoads } from "./fonts";
  import type { Drawn } from "./pattern";

  let {
    plotKey = 0,
    preview = null,
    previewError = "",
    rwp = null,
    named = null,
    theme = "light",
    overlays = [],
    oncurves = () => {},
  }: {
    /** bumped by the frame whenever the last fit's curves moved */
    plotKey?: number;
    preview?: PreviewAnswer | null;
    previewError?: string;
    /** the last fit's Rwp, a fraction */
    rwp?: number | null;
    /** what the fit is called, where it is not the last one */
    named?: string | null;
    theme?: string;
    /** other fits drawn over the last one: a compared step, the agent's
     *  running fit (WP-2398) */
    overlays?: { drawn: Drawn; dashed: boolean }[];
    oncurves?: (curves: Curves | null) => void;
  } = $props();

  type Show = "data" | "shape";
  const SHOWS: { id: Show; label: string; title: string }[] = [
    { id: "data", label: "Data and model", title: "Draw the data, the model and the difference" },
    { id: "shape", label: "Peak shape alone", title: "Draw the model over its background, without the data" },
  ];
  /** A view choice, session-local like the Pattern graph's knobs. */
  let show = $state<Show>("data");

  let curves = $state.raw<Curves | null>(null);
  let loadError = $state("");
  let loaded = $state(false);
  let seq = 0;

  async function load() {
    const mine = ++seq;
    try {
      const { fetchCurves } = await import("./pattern");
      const c = await fetchCurves();
      if (mine !== seq) return;
      curves = c;
      loadError = "";
      oncurves(c);
    } catch (exc) {
      if (mine !== seq) return;
      curves = null;
      // an empty project is the empty state below, not a failure
      loadError = (exc as { empty?: boolean }).empty ? "" : (exc as Error).message;
      oncurves(null);
    } finally {
      if (mine === seq) loaded = true;
    }
  }

  $effect(() => {
    void plotKey;
    void load();
  });

  const windows = $derived(curves ? peakList(curves) : []);

  // which peaks the windows open on (WP-2436): a view choice, session-local
  let choosing = $state<Choosing>("across");
  let chooser: HTMLButtonElement | undefined = $state();
  let chooserAt = $state<MenuAt | null>(null);
  const unranked = $derived(curves?.arrays.cumulative_chi2 && windows.length ? ""
    : "Run a fit first, since this ranks by χ²");
  let refused = $state("");
  $effect(() => {
    if (!unranked) refused = "";
  });

  const CHOICES: { id: Choosing; label: string; title: string }[] = [
    { id: "across", label: "Peaks across the pattern", title: "Show the strongest peak in each sixth of the pattern" },
    { id: "worst", label: "Worst fitted peaks", title: "Show the peaks that add most to χ²" },
    { id: "strongest", label: "Strongest peaks", title: "Show the tallest peaks in the fit" },
  ];
  const chosen = $derived(CHOICES.find((c) => c.id === choosing)!);
  const choices = $derived<MenuItem[]>(CHOICES.map((c) => {
    const why = c.id === "worst" ? unranked : "";
    return { ...c, radio: true, checked: c.id === choosing, dimmed: !!why, title: why || c.title };
  }));

  /** The menu's rows for the palette, which has no greyed row to refuse. */
  export function menuRows(): MenuItem[] {
    return choices.map((c) => ({ ...c, disabled: c.dimmed }));
  }

  export function runMenuRow(id: string) {
    refused = id === "worst" ? unranked : "";
    if (refused) return;
    choosing = id as Choosing;
    // the choice made again brings its own windows back
    stepped = null;
  }

  function openChooser() {
    if (chooserAt) return (chooserAt = null);
    const r = chooser!.getBoundingClientRect();
    chooserAt = { x: r.left, y: r.bottom + 4 };
  }

  function closeChooser() {
    if (document.activeElement?.closest(".rx-menu")) chooser?.focus({ preventScroll: true });
    chooserAt = null;
  }

  // a new set of peaks (a fit landed) or a new choice starts again from the
  // chosen ones; a payload with the same peaks keeps the windows the person
  // stepped to. Derived rather than reset in an effect, so a render never
  // indexes a shorter set with the last set's picks
  const range = $derived(curves ? fittedRange(curves) : null);
  const opening = $derived(choosePeaks(windows, choosing, range));
  const windowsKey = $derived(`${opening.join(",")}:${windows.map((w) => w.center).join(",")}`);
  let stepped = $state<{ key: string; picks: number[] } | null>(null);
  const picks = $derived(stepped?.key === windowsKey ? stepped.picks : opening);
  /** Each choice's line. All are laid out in one cell and one is shown, so a
   *  choice never rewraps the row and moves the windows (gui/STYLE.md,
   *  principle 4). */
  const lines = $derived(windows.length ? CHOICES.map(({ id }) => ({ id, text: howChosen(id, windows,
    id === choosing ? opening : choosePeaks(windows, id, range), range) })) : []);

  // the grid's room, less its padding
  let width = $state(0);
  let height = $state(0);
  const grid = $derived(arrange(picks.length, Math.max(1, width - 32), Math.max(1, height - 12)));
  const cols = $derived(grid.cols);
  const rows = $derived(grid.rows);

  /** The last fit's model on the pattern's channels, its channels' 2θ, and
   *  the model over its background there. */
  const lastFit = $derived.by(() => {
    if (!curves) return null;
    const { two_theta: tt, fitted, y_calc: calc, y_background: bkg } = curves.arrays;
    const on: (number | null)[] = new Array(tt.length).fill(null);
    if (fitted && calc) for (let q = 0; q < fitted.length; q++) on[fitted[q]] = calc[q];
    return { on, tt: fitted ? Float64Array.from(fitted, (i) => tt[i]) : null,
             net: calc ? netCurve(calc, bkg) : null };
  });

  /** The preview's model over its background, built once per answer rather
   *  than once per window per frame. */
  const previewNet = $derived.by(() => {
    const pv = preview?.curves.arrays;
    return pv ? netCurve(pv.y_calc, pv.y_background) : null;
  });

  const previewing = $derived(!!preview && windows.length > 0);
  const pct = (x: number | null | undefined) => (x == null ? "" : `${(x * 100).toFixed(2)} %`);
  const titleTip = $derived(previewing ? "Preview, not refined"
    : previewError ? `${named ?? "Last fit"}. Preview refused: ${previewError}` : windows.length ? named ?? "Last fit" : "");

  let canvases: HTMLCanvasElement[] = $state([]);
  let overview: HTMLCanvasElement | undefined = $state();

  function step(slot: number, by: number) {
    const next = [...picks];
    next[slot] = Math.min(windows.length - 1, Math.max(0, next[slot] + by));
    stepped = { key: windowsKey, picks: next };
  }

  $effect(() => {
    void theme;
    void fontLoads();
    void width;
    void height;
    void picks;
    void preview;
    void overlays;
    void windows;
    void show;
    // one microtask: the shell stamps the theme in an effect of the same flush
    void Promise.resolve().then(() => canvases.forEach((cv, i) => cv && draw(cv, windows[picks[i]])));
  });

  // the overview follows the pattern, the theme and its width; the bands are
  // DOM over it, so stepping a window repaints nothing
  $effect(() => {
    void theme;
    void fontLoads();
    void width;
    const cv = overview, c = curves;
    void Promise.resolve().then(() => cv && c && drawOverview(cv, c));
  });

  /** The whole pattern's 2θ extent, which the overview spans. */
  const extent = $derived.by((): [number, number] | null => {
    const tt = curves?.arrays.two_theta;
    return tt && tt.length > 1 ? [tt[0], tt[tt.length - 1]] : null;
  });

  /** Where a window sits on the overview, as shares of its width. */
  function bandOf(w: PeakWindow | undefined): { left: number; width: number } | null {
    if (!w || !extent) return null;
    const [t0, t1] = extent;
    const a = Math.max(0, (w.lo - t0) / (t1 - t0)), b = Math.min(1, (w.hi - t0) / (t1 - t0));
    return b > a ? { left: a, width: b - a } : null;
  }

  /**
   * The overview: the observed pattern on the Pattern graph's default square-root
   * scale, each pixel column drawn as the extremes of the points under it, as
   * the chart module paints a dense pattern (gui/CLAUDE.md, WP-1461).
   */
  function drawOverview(cv: HTMLCanvasElement, c: Curves) {
    const ctx = cv.getContext?.("2d");
    const tt = c.arrays.two_theta, obs = c.arrays.y_obs;
    if (!ctx || !extent || !obs) return;
    const W = cv.clientWidth, H = cv.clientHeight, dpr = devicePixelRatio || 1;
    if (!W || !H) return;
    cv.width = Math.round(W * dpr);
    cv.height = Math.round(H * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    const f = (v: number) => Math.sign(v) * Math.sqrt(Math.abs(v));
    const [t0, t1] = extent;
    const lo = new Float64Array(W).fill(Infinity), hi = new Float64Array(W).fill(-Infinity);
    let y0 = Infinity, y1 = -Infinity;
    for (let i = 0; i < tt.length; i++) {
      const v = f(obs[i]);
      if (!Number.isFinite(v)) continue;
      const col = Math.min(W - 1, Math.max(0, Math.floor(((tt[i] - t0) / (t1 - t0)) * W)));
      lo[col] = Math.min(lo[col], v);
      hi[col] = Math.max(hi[col], v);
      y0 = Math.min(y0, v);
      y1 = Math.max(y1, v);
    }
    if (!(y1 > y0)) return;
    const T = 2, B = 2, py = (v: number) => T + ((y1 - v) / (y1 - y0)) * (H - T - B);
    const style = getComputedStyle(document.body);
    ctx.strokeStyle = curveColors((n) => style.getPropertyValue(n)).obs;
    ctx.lineWidth = 1;
    ctx.beginPath();
    let pen = false;
    for (let x = 0; x < W; x++) {
      if (!(hi[x] >= lo[x])) { pen = false; continue; }
      if (pen) ctx.lineTo(x + 0.5, py(hi[x])); else ctx.moveTo(x + 0.5, py(hi[x]));
      ctx.lineTo(x + 0.5, py(lo[x]));
      pen = true;
    }
    ctx.stroke();
  }

  function draw(cv: HTMLCanvasElement, w: PeakWindow | undefined) {
    const ctx = cv.getContext?.("2d");
    if (!ctx || !curves || !lastFit || !w) return;
    const W = cv.clientWidth, H = cv.clientHeight, dpr = devicePixelRatio || 1;
    if (!W || !H) return;
    cv.width = Math.round(W * dpr);
    cv.height = Math.round(H * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    const style = getComputedStyle(document.body);
    const c = curveColors((n) => style.getPropertyValue(n));
    const muted = style.getPropertyValue("--muted").trim();
    const band = style.getPropertyValue("--hover").trim();
    const { arrays } = curves, tt = arrays.two_theta, obs = arrays.y_obs;
    const calc = arrays.y_calc, delta = arrays.delta;
    const data = show === "data";
    const STRIP = data ? 44 : 0;
    const L = 8, R = 8, T = 8, B = 18 + STRIP;
    const ph = H - T - B, pw = W - L - R;
    const px = (x: number) => L + ((x - w.lo) / (w.hi - w.lo)) * pw;
    const fitTT = lastFit.tt;
    const pv = preview?.curves.arrays;
    // the y range is the last fit's and the fits' drawn over it, so a preview
    // never rescales it
    const [y0, y1] = data
      ? windowRange(tt, obs, lastFit.on, w.lo, w.hi, overlays.map((o) => o.drawn))
      : fitTT && lastFit.net ? shapeRange(fitTT, lastFit.net, w.lo, w.hi) : [0, 1];
    const py = (y: number) => T + ((y1 - y) / (y1 - y0)) * ph;
    ctx.save();
    ctx.beginPath();
    ctx.rect(L, T, pw, ph);
    ctx.clip();
    if (data) {
      // observed points: crosses, as every rietx pattern draws them
      ctx.strokeStyle = c.obs;
      ctx.lineWidth = 1;
      ctx.beginPath();
      for (let i = 0; i < tt.length; i++) {
        if (tt[i] < w.lo || tt[i] > w.hi) continue;
        const x = px(tt[i]), y = py(obs[i]), r = 2.6;
        ctx.moveTo(x - r, y - r); ctx.lineTo(x + r, y + r);
        ctx.moveTo(x - r, y + r); ctx.lineTo(x + r, y - r);
      }
      ctx.stroke();
    }
    const line = (xs: ArrayLike<number>, ys: ArrayLike<number>, ink: string, lw: number, dash: number[] = []) => {
      ctx.strokeStyle = ink;
      ctx.lineWidth = lw;
      ctx.setLineDash(dash);
      ctx.beginPath();
      let pen = false;
      for (let q = 0; q < xs.length; q++) {
        if (xs[q] < w.lo || xs[q] > w.hi) { pen = false; continue; }
        const x = px(xs[q]), y = py(ys[q]);
        if (pen) ctx.lineTo(x, y); else ctx.moveTo(x, y);
        pen = true;
      }
      ctx.stroke();
    };
    // under a preview the last fit turns grey, and stays solid (the
    // maintainer, 2026-11-18); the preview takes the model's ink
    const fitY = data ? calc : lastFit.net;
    if (fitTT && fitY) line(fitTT, fitY, pv ? c.last : c.calc, pv ? 1.2 : 1.3);
    if (pv) line(pv.two_theta, data ? pv.y_calc : previewNet ?? pv.y_calc, c.calc, 1.5);
    // an overlay carries no background of its own, so it needs the data's axis
    if (data) for (const o of overlays) line(o.drawn.tt, o.drawn.y, c.compare, 1.4, o.dashed ? [4, 3] : []);
    ctx.setLineDash([]);
    ctx.restore();
    if (data) {
      // the residual strip: the preview's when there is one, else the last fit's
      const rx = pv ? pv.two_theta : fitTT, ry = pv ? pv.delta : delta;
      const top = T + ph + 6, h = STRIP - 12;
      // the strip's scale is the last fit's too, as the pattern graph's
      // residual pane keeps its y range under a preview (WP-2128 call 10); a
      // preview residual past it is clipped to the strip. A fit drawn over the
      // last one is held whole
      let m = 5;
      if (fitTT && delta)
        for (let q = 0; q < fitTT.length; q++)
          if (fitTT[q] >= w.lo && fitTT[q] <= w.hi && Number.isFinite(delta[q])) m = Math.max(m, Math.abs(delta[q]));
      for (const { drawn } of overlays) {
        const [a, b] = holding(-m, m, drawn.tt, drawn.delta, w.lo, w.hi) as [number, number];
        m = Math.max(-a, b);
      }
      const qy = (r: number) => top + h / 2 - (r / m) * (h / 2);
      // the ±3 esd band, in the pattern graph's band ink
      ctx.fillStyle = band;
      ctx.fillRect(L, qy(3), pw, qy(-3) - qy(3));
      if (rx && ry) {
        ctx.save();
        ctx.beginPath();
        ctx.rect(L, top, pw, h);
        ctx.clip();
        ctx.lineWidth = 0.9;
        const strip = (xs: ArrayLike<number>, rs: ArrayLike<number>, ink: string, dash: number[] = []) => {
          ctx.strokeStyle = ink;
          ctx.setLineDash(dash);
          ctx.beginPath();
          let pen = false;
          for (let q = 0; q < xs.length; q++) {
            if (xs[q] < w.lo || xs[q] > w.hi) { pen = false; continue; }
            const x = px(xs[q]), y = qy(rs[q]);
            if (pen) ctx.lineTo(x, y); else ctx.moveTo(x, y);
            pen = true;
          }
          ctx.stroke();
        };
        strip(rx, ry, c.diff);
        for (const o of overlays) strip(o.drawn.tt, o.drawn.delta, c.compare, o.dashed ? [4, 3] : []);
        ctx.restore();
      }
    }
    ctx.fillStyle = muted;
    ctx.font = `11px ${style.fontFamily}`;
    ctx.textAlign = "center";
    for (const f of [0.25, 0.75]) {
      const t = w.lo + f * (w.hi - w.lo);
      ctx.fillText(`${t.toFixed(2)}°`, px(t), H - 5);
    }
  }
</script>

<div class="peaksgraph">
  <div class="ghead">
    <!-- the whole line as its tooltip, since the title is what gives way (B1) -->
    <div class="gtitle" title={titleTip}>
      {#if previewing}
        <b class="pv">Preview, not refined</b>
        <span class="stat">Rwp <span class="num">{pct(preview?.curves?.header?.rwp)}</span>{#if rwp != null},
          {midline(named ?? "Last fit")} <span class="num">{pct(rwp)}</span>{/if}</span>
      {:else if windows.length}
        <b>{named ?? "Last fit"}</b>
        {#if previewError}<span class="bad">Preview refused</span>{/if}
        {#if rwp != null}<span class="stat">Rwp <span class="num">{pct(rwp)}</span></span>{/if}
      {/if}
    </div>
    <div class="gctl">
      <Choice label="Draw" options={SHOWS} value={show} onchoose={(id) => (show = id)}
        disabled={!windows.length} hint="Choose what each window draws" />
    </div>
  </div>

  <div class="how">
    <span class="vg">Show
      <span class="stack"><button class="mbtn" bind:this={chooser} aria-haspopup="menu" aria-expanded={!!chooserAt}
        aria-label="Show: {chosen.label}" title="Choose which peaks the windows show" onclick={openChooser}
        >{@render face(chosen.label)}</button>
        {#each CHOICES as c (c.id)}<span class="mbtn unseen" aria-hidden="true">{@render face(c.label)}</span>{/each}</span></span>
    <span class="said stack">
      {#if lines.length && !refused}
        {#each lines as l (l.id)}<span class:unseen={l.id !== choosing}>{l.text}</span>{/each}
      {:else}
        <span role="status">{refused ? `${refused}.` : ""}</span>
        {#if unranked}<span class="unseen">{unranked}.</span>{/if}
      {/if}
    </span>
  </div>

  {#if windows.length}
    <!-- the whole pattern, with each shown window's 2θ range shaded -->
    <div class="overview" aria-hidden="true">
      <canvas bind:this={overview}></canvas>
      {#each picks as k, slot (slot)}
        {@const b = bandOf(windows[k])}
        {#if b}
          <span class="band"
            style:left={`${b.left * 100}%`} style:width={`${b.width * 100}%`}></span>
        {/if}
      {/each}
    </div>
  {/if}

  <div class="wins" bind:clientWidth={width} bind:clientHeight={height}
    style:grid-template-columns={`repeat(${cols}, minmax(0, 1fr))`}
    style:grid-template-rows={`repeat(${rows}, minmax(${FIGURE_MIN}px, 1fr))`}>
    {#if loadError}
      <p class="empty bad">{loadError}</p>
    {:else if loaded && !windows.length}
      <p class="empty">No fitted peaks to frame yet.</p>
    {:else}
      {#each picks as k, slot (slot)}
        {@const w = windows[k]}
        <figure>
          <figcaption>
            <button class="ib step" aria-label="Previous peak" title="Frame the next peak down in 2θ"
              disabled={k <= 0} onclick={() => step(slot, -1)}>‹</button>
            <span class="num">{w.center.toFixed(2)}°</span>
            <span class="sub">{w.hkl ? formatHkl(w.hkl) : ""} {w.phase}</span>
            <button class="ib step" aria-label="Next peak" title="Frame the next peak up in 2θ"
              disabled={k >= windows.length - 1} onclick={() => step(slot, 1)}>›</button>
          </figcaption>
          <canvas bind:this={canvases[slot]}
            aria-label={`Peak window at ${w.center.toFixed(2)} degrees`}></canvas>
        </figure>
      {/each}
    {/if}
  </div>
</div>

{#if chooserAt}
  <Menu at={chooserAt} label="Show" anchor={chooser} items={choices} onchoose={runMenuRow} onclose={closeChooser} />
{/if}

{#snippet face(label: string)}{label}<svg class="chev" viewBox="0 0 16 16" aria-hidden="true"
  ><path d="M4.5 6.25 8 9.75l3.5-3.5" /></svg>{/snippet}

<style>
  .peaksgraph {
    flex: 1 1 auto;
    min-height: 0;
    display: flex;
    flex-direction: column;
  }

  /* the counts are the script's (cols, rows), so the grid holds what was picked */
  .wins {
    flex: 1 1 auto;
    min-height: 0;
    overflow-y: auto;
    display: grid;
    gap: 16px;
    padding: 0 16px 12px;
  }

  /* the line that says how sits beside the menu, and under it where the graph
     is narrow */
  .how {
    flex: none;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0 8px;
    padding: 0 16px 8px;
  }

  .how .said {
    color: var(--muted);
  }

  /* every text in one cell, so the place kept is the largest one's */
  .stack {
    display: inline-grid;
    justify-items: start;
  }

  .stack > * {
    grid-area: 1 / 1;
  }

  .unseen {
    visibility: hidden;
  }

  .overview {
    position: relative;
    flex: none;
    height: 36px;
    margin: 0 16px 12px;
  }

  .overview canvas {
    height: 100%;
    border-radius: 0;
    background: none;
  }

  /* a shown window's range: an accent wash, the accent marking a selection
     on a plot (gui/STYLE.md § Colour) */
  .band {
    position: absolute;
    top: 0;
    bottom: 0;
    background: color-mix(in srgb, var(--accent) 22%, transparent);
    pointer-events: none;
  }

  .empty {
    grid-column: 1 / -1;
    margin: 0;
    color: var(--muted);
  }

  .empty.bad {
    color: var(--bad);
  }

  figure {
    margin: 0;
    min-width: 0;
    min-height: 0;
    display: flex;
    flex-direction: column;
  }

  figcaption {
    display: flex;
    align-items: center;
    gap: 6px;
    min-height: 26px;
    margin-bottom: 4px;
    white-space: nowrap;
  }

  figcaption .num {
    font-family: var(--mono-family);
    font-weight: 600;
  }

  .sub {
    flex: 1 1 auto;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    color: var(--muted);
    font-size: var(--text-sm);
  }

  /* ‹ and › stay where they are while the hkl and phase give way */
  .step {
    flex: none;
    min-width: 24px;
    height: 24px;
  }

  /* each window is a card on the window's ground, as the pattern's plot is */
  canvas {
    display: block;
    width: 100%;
    border-radius: 6px;
    background: var(--panel);
  }

  /* a window's plot takes what its row leaves under the caption */
  figure canvas {
    flex: 1 1 0;
    min-height: 0;
  }
</style>
