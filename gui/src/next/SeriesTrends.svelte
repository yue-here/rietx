<script lang="ts">
  /**
   * The series' Trends graph at `/next` (WP-2243 task 6), shown in its graph
   * tab while the series workflow is up.
   *
   * Round 12's design, restated in WP-2243 § The design: one small panel per
   * plotted value, sharing the coordinate axis, points with esd bars,
   * unjoined unless the Lines toggle is on (calls 3, 6; task 6a); the second walk as rings over the first walk's
   * dots, and each panel's largest gap between the walks in its title band
   * (call 4); a y span over the values and their bars that reaches at most
   * one value-spread past the values (call 23); a sparse value only at its
   * own points (call 22). The Plot menu lists every value, one submenu per
   * group, and stays open while ticking; × removes a panel; the x axis reads
   * the coordinate or the pattern number as the strip's axis menu says
   * (call 21; its home settled 2026-12-04 under Yue's delegation). The
   * title names the selected pattern only, with the Pattern graph's ‹ ›
   * (call 26), and a point click selects its pattern. The rules are
   * `seriestrends.ts`'s; this file draws them.
   *
   * The panels are canvases drawn by hand, as the Peak fits windows are
   * (`PeakFits.svelte`), each under a title band in the page's own type; the
   * last one carries the shared axis. The hovered pattern is read in the
   * status bar, the readout's one place (gui/CLAUDE.md § Plot).
   */
  import { untrack } from "svelte";
  import type { HelpCorpus } from "../lib/help";
  import { curveColors } from "../lib/plot";
  import type { Say } from "./console";
  import { fontLoads } from "./fonts";
  import { deliver, IMAGE_ITEMS, picture } from "./graphimage";
  import Menu, { type MenuAt, type MenuEntry } from "./Menu.svelte";
  import type { StatusReadout } from "./readout";
  import type { SeriesAnswer } from "./seriesresults";
  import {
    fittedPatterns, gappedSegment, hasCoordinates, lineRuns, nearestPattern, panelGap, panelsOf, plotGroups, powerOf, spanOf, ticks,
    tickText, trendOf, unitOf, unitText, xValues, type Against, type Panel, type Trend,
    type TrendPoint, type TrendsView,
  } from "./seriestrends";
  import { coordText } from "./seriesrun";
  import { esdText } from "../lib/series";

  let {
    trends = null,
    running = false,
    filling = false,
    corpus = null,
    theme = "light",
    against = "x",
    hidden = $bindable<string[]>([]),
    joined = $bindable(false),
    onplot = () => {},
    onselect = () => {},
    onstep = () => {},
    onreadout = () => {},
    say = () => {},
  }: {
    trends?: TrendsView | null;
    running?: boolean;
    /** the record grows as each pattern lands (a watched series, WP-2391) */
    filling?: boolean;
    corpus?: HelpCorpus | null;
    theme?: string;
    against?: Against;
    /** the walks not drawn: "first", "second" */
    hidden?: string[];
    /** each walk's points joined in order, a line from point to point; off
     *  by default (call 6), on by the maintainer's note of 2026-12-01 */
    joined?: boolean;
    /** plot the paths, or remove them */
    onplot?: (paths: string[], on: boolean) => void;
    onselect?: (index: number) => void;
    onstep?: (delta: number) => void;
    onreadout?: (r: StatusReadout | null) => void;
    say?: Say;
  } = $props();

  const answer = $derived(trends?.answer ?? null);
  const plottedTrends = $derived(answer
    ? (trends!.plotted.map((p) => trendOf(answer, p, corpus)).filter(Boolean) as Trend[]) : []);
  const panels = $derived(panelsOf(plottedTrends));
  const coords = $derived(answer ? hasCoordinates(answer) : false);
  const along = $derived<Against>(coords ? against : "n");
  const xs = $derived(answer ? xValues(answer, along) : new Map<number, number>());
  const twoWalks = $derived(!!(answer?.backEntries?.length || answer?.trajectories.some((t) => t.backward)));
  const showFirst = $derived(!hidden.includes("first"));
  const showSecond = $derived(twoWalks && !hidden.includes("second"));
  const xLabel = $derived(along === "x" ? trends?.axis ?? "" : "Pattern");

  /** the panels' shared margins: tick labels left, a little room right */
  const LEFT = 64, RIGHT = 10, AXIS = 26, GUTTER = 112;
  /** ink per value of a panel holding several: the observed points' ink, then
   *  three plot colours the page already draws (WP-2243 Q5, ruled 2026-12-03:
   *  "colors need to be consistent with our design style"), held apart from
   *  what this panel draws by `tests/test_gui_palette.py`; one value takes
   *  the observed points' ink */
  const INKS = ["--plot-obs", "--plot-peak", "--plot-candidate", "--plot-peakfit"];
  const inkOf = (p: Panel, j: number) => (p.trends.length > 1 ? INKS[j % INKS.length] : "--plot-obs");

  let canvases: HTMLCanvasElement[] = $state([]);
  let width = $state(0);
  let height = $state(0);
  let hover = $state<number | null>(null);

  /** each pattern's place in px, across the plot area every panel shares */
  const xPx = $derived.by(() => {
    const vals = [...xs.values()];
    const out = new Map<number, number>();
    if (!vals.length || !width) return out;
    const lo = Math.min(...vals), hi = Math.max(...vals);
    const pad = (hi - lo) * 0.04 || 1;
    const w = width - LEFT - RIGHT;
    for (const [i, v] of xs) out.set(i, LEFT + ((v - (lo - pad)) / (hi - lo + 2 * pad)) * w);
    return out;
  });
  const xTicks = $derived.by(() => {
    const vals = [...xs.values()];
    if (!vals.length || !width) return [] as Array<{ px: number; text: string }>;
    const lo = Math.min(...vals), hi = Math.max(...vals);
    const pad = (hi - lo) * 0.04 || 1;
    const w = width - LEFT - RIGHT;
    const px = (v: number) => LEFT + ((v - (lo - pad)) / (hi - lo + 2 * pad)) * w;
    if (along === "n") {
      const every = Math.max(1, Math.ceil(vals.length / Math.max(1, Math.floor(w / 36))));
      return vals.filter((v) => (v - 1) % every === 0).map((v) => ({ px: px(v), text: String(v) }));
    }
    // at least two numbers, as up the side (round 12b)
    const inside = (v: number) => v >= lo - pad && v <= hi + pad;
    let n = Math.max(2, Math.floor(w / 90)), t = ticks(lo, hi, n);
    while (t.values.filter(inside).length < 2 && n < 12) t = ticks(lo, hi, (n += 1));
    return t.values.filter(inside).map((v) => ({ px: px(v), text: tickText(v, t.step, 0) }));
  });

  $effect(() => {
    void theme; void fontLoads(); void width; void height; void panels; void xPx; void hover; void hidden; void joined;
    void trends?.selected;
    // one microtask: the frame stamps the theme in an effect of the same flush
    void Promise.resolve().then(() =>
      canvases.forEach((cv, k) => cv && panels[k] && draw(cv, panels[k], k === panels.length - 1)));
  });

  function draw(cv: HTMLCanvasElement, p: Panel, last: boolean) {
    const ctx = cv.getContext?.("2d");
    if (!ctx) return;
    const W = cv.clientWidth, H = cv.clientHeight, dpr = devicePixelRatio || 1;
    if (!W || !H) return;
    cv.width = Math.round(W * dpr);
    cv.height = Math.round(H * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    paint(ctx, cv, W, H, p, last, true);
  }

  /** One panel onto `ctx`, `W` × `H` from its origin, in `cv`'s tokens. The
   *  page's marks, the selected pattern's and the pointer's, go on the live
   *  canvas alone. */
  function paint(ctx: CanvasRenderingContext2D, cv: HTMLCanvasElement, W: number, H: number,
                 p: Panel, last: boolean, live: boolean) {
    const style = getComputedStyle(cv);
    const read = (n: string) => style.getPropertyValue(n).trim();
    const c = curveColors(read);
    const muted = read("--muted"), line = read("--line");
    const accent = read("--accent"), strong = read("--line-strong");
    const mono = read("--mono-family");
    const top = 6, bot = H - (last ? AXIS : 6);
    const span = spanOf(p.trends);
    // the selected pattern, a band across every panel, and the hovered one
    const sel = live ? trends?.selected : null;
    if (sel != null && xPx.has(sel)) {
      ctx.fillStyle = accent;
      ctx.globalAlpha = 0.14;
      ctx.fillRect(xPx.get(sel)! - 5, 0, 10, bot);
      ctx.globalAlpha = 1;
    }
    if (live && hover != null && hover !== sel && xPx.has(hover)) {
      const X = Math.round(xPx.get(hover)!) + 0.5;
      ctx.strokeStyle = strong;
      ctx.setLineDash([3, 3]);
      ctx.beginPath();
      ctx.moveTo(X, 0);
      ctx.lineTo(X, bot);
      ctx.stroke();
      ctx.setLineDash([]);
    }
    ctx.font = `11px ${mono}`;
    if (last) {
      ctx.fillStyle = muted;
      ctx.textAlign = "center";
      for (const t of xTicks) ctx.fillText(t.text, t.px, H - 8);
    }
    if (!span) return;
    const [lo, hi] = span;
    const py = (v: number) => bot - ((v - lo) / (hi - lo || 1)) * (bot - top);
    // at least two labelled ticks (round 12b)
    let n = bot - top > 110 ? 4 : 3, yt = ticks(lo, hi, n);
    while (yt.values.filter((v) => v >= lo && v <= hi).length < 2 && n < 12) yt = ticks(lo, hi, (n += 2));
    const power = powerOf(lo, hi);
    ctx.strokeStyle = line;
    ctx.lineWidth = 1;
    ctx.fillStyle = muted;
    ctx.textAlign = "right";
    for (const v of yt.values) {
      if (v < lo || v > hi) continue;
      const q = Math.round(py(v)) + 0.5;
      ctx.beginPath();
      ctx.moveTo(LEFT, q);
      ctx.lineTo(W - RIGHT, q);
      ctx.stroke();
      ctx.fillText(tickText(v, yt.step, power), LEFT - 6, q + 4);
    }
    ctx.save();
    ctx.beginPath();
    ctx.rect(LEFT - 6, top - 4, W - LEFT - RIGHT + 12, bot - top + 8);
    ctx.clip();
    p.trends.forEach((t, j) => {
      const ink = read(inkOf(p, j)) || c.obs;
      ctx.strokeStyle = ink;
      ctx.fillStyle = ink;
      if (joined) {
        // each walk's points in order along the axis, solid under the first
        // walk's dots and dashed under the second's rings, lifting the pen
        // where the value has no point (`lineRuns`); each segment stops a
        // small gap short of both markers (`gappedSegment`, Q6)
        const order = [...xPx.keys()].sort((a, b) => xPx.get(a)! - xPx.get(b)!);
        // a marker's outer edge: a dot is filled, a ring adds half its stroke
        const dot = (i: number) => (i === sel ? 3.6 : 2.8);
        const ring = () => 4.6 + 1.2 / 2;
        const walks: Array<[boolean, (pt: TrendPoint) => number | null, number[], (i: number) => number]> =
          [[showFirst, (pt) => pt.value, [], dot], [showSecond, (pt) => pt.back, [4, 3], ring]];
        ctx.lineWidth = 1;
        for (const [shown, valueOf, dash, radius] of walks) {
          if (!shown) continue;
          ctx.setLineDash(dash);
          ctx.beginPath();
          for (const run of lineRuns(order, t.points, valueOf)) {
            for (let k = 1; k < run.length; k++) {
              const [i, a] = run[k - 1], [m, b] = run[k];
              const seg = gappedSegment(xPx.get(i)!, py(a), radius(i), xPx.get(m)!, py(b), radius(m));
              if (!seg) continue;
              ctx.moveTo(seg[0], seg[1]);
              ctx.lineTo(seg[2], seg[3]);
            }
          }
          ctx.stroke();
        }
        ctx.setLineDash([]);
      }
      for (const pt of t.points) {
        const X = xPx.get(pt.index);
        if (X === undefined) continue;
        if (showFirst && pt.value !== null) {
          ctx.lineWidth = 1;
          if (pt.esd) {
            ctx.beginPath();
            ctx.moveTo(X, py(pt.value - pt.esd));
            ctx.lineTo(X, py(pt.value + pt.esd));
            ctx.stroke();
          }
          ctx.beginPath();
          ctx.arc(X, py(pt.value), pt.index === sel ? 3.6 : 2.8, 0, 2 * Math.PI);
          ctx.fill();
        }
        if (showSecond && pt.back !== null) {
          ctx.lineWidth = 1.2;
          ctx.beginPath();
          ctx.arc(X, py(pt.back), 4.6, 0, 2 * Math.PI);
          ctx.stroke();
        }
      }
    });
    ctx.restore();
  }

  // -- the image (task 16) ------------------------------------------------------

  let gutter = $state<HTMLDivElement>();
  let ctxAt = $state<MenuAt | null>(null);

  /** Text at `x` in the type and colour `el` shows it in; the pen's new x. */
  function letter(ctx: CanvasRenderingContext2D, el: Element, text: string, x: number, y: number): number {
    const s = getComputedStyle(el);
    ctx.font = `${s.fontWeight} ${s.fontSize} ${s.fontFamily}`;
    ctx.fillStyle = s.color;
    ctx.textAlign = "left";
    ctx.fillText(text, x, y);
    return x + ctx.measureText(text).width;
  }

  /** Every panel, scrolled out of view or not, with its title, the walks
   *  drawn and the axis's name. */
  function image(): HTMLCanvasElement {
    const shown = canvases.slice(0, panels.length);
    const first = shown[0].parentElement!.getBoundingClientRect();
    const total = shown[shown.length - 1].getBoundingClientRect().bottom - first.top;
    const label = gutter!.querySelector(".xlabel")!;
    const keys = [...gutter!.querySelectorAll<HTMLElement>(".gut[data-walk][aria-pressed=true]")];
    const wide = document.createElement("canvas").getContext("2d")!;
    const named = letter(wide, label, xLabel, 0, 0);
    const ground = getComputedStyle(gutter!.parentElement!).backgroundColor;
    return picture(width + Math.max(GUTTER, named + 16), total, ground, (ctx) => {
      shown.forEach((cv, k) => {
        const at = cv.getBoundingClientRect(), y = at.top - first.top;
        if (k) {
          ctx.fillStyle = getComputedStyle(cv).getPropertyValue("--line-strong").trim();
          ctx.fillRect(0, Math.round(cv.parentElement!.getBoundingClientRect().top - first.top), width, 1);
        }
        // each word where the page has it, so a title on two lines stays on two
        for (const el of cv.parentElement!.querySelectorAll("figcaption > b, figcaption > span")) {
          const r = el.getBoundingClientRect();
          letter(ctx, el, el.textContent!.trim(), r.left - first.left, (r.top + r.bottom) / 2 - first.top + 4);
        }
        ctx.save();
        ctx.translate(0, y);
        paint(ctx, cv, cv.clientWidth, cv.clientHeight, panels[k], k === shown.length - 1, false);
        ctx.restore();
      });
      const ink = getComputedStyle(gutter!).getPropertyValue("--plot-obs").trim();
      if (twoWalks) {
        keys.forEach((el, k) => {
          const y = 14 + 22 * k, ring = el.dataset.walk === "second";
          ctx.beginPath();
          ctx.arc(width + 16, y, ring ? 4.2 : 3, 0, 2 * Math.PI);
          ctx.fillStyle = ctx.strokeStyle = ink;
          ctx.lineWidth = 1.2;
          if (ring) ctx.stroke();
          else ctx.fill();
          letter(ctx, el, el.textContent!.trim(), width + 30, y + 4);
        });
      }
      letter(ctx, label, xLabel, width + 8, total - 8);
    });
  }

  /** A panel's power of ten, for its title's unit. */
  function powerFor(p: Panel): number {
    const s = spanOf(p.trends);
    return s ? powerOf(s[0], s[1]) : 0;
  }

  /** The group a panel's title names: a phase or an atom, never the fit or
   *  the instrument, whose values name themselves. */
  const groupWord = (t: Trend) => (t.group === "#fit" || t.group === "instrument" ? "" : t.groupTitle);

  // -- the pointer ------------------------------------------------------------

  function patternAt(ev: PointerEvent): number | null {
    const r = (ev.currentTarget as HTMLElement).getBoundingClientRect();
    return nearestPattern(xPx, ev.clientX - r.left);
  }

  function move(ev: PointerEvent) {
    const i = patternAt(ev);
    if (i === hover) return;
    hover = i;
    onreadout(i === null || !answer ? null : readoutOf(i));
  }

  function leave() {
    if (hover === null) return;
    hover = null;
    onreadout(null);
  }

  // a graph taken down under the pointer (⌘1, a tab switch by key) gets no
  // pointerleave, so its line would stay in the status bar (Structure's rule)
  $effect(() => () => {
    if (untrack(() => hover) !== null) onreadout(null);
  });

  function click(ev: MouseEvent) {
    const i = patternAt(ev as PointerEvent);
    if (i !== null) onselect(i);
  }

  /** The hovered pattern in the status bar: its name, coordinate and Rwp. */
  function readoutOf(i: number): StatusReadout {
    const e = fittedPatterns(answer!).find((x) => x.index === i);
    const own = answer!.entries.find((x) => x.index === i);
    const items = [
      { id: "pattern", label: "Pattern", value: e?.label ?? `#${i + 1}`, slot: 16, left: true },
      { id: "x", label: trends?.axis ?? "x", value: e?.x == null ? "—" : String(e.x), slot: 8 },
      { id: "rwp", label: "Rwp", value: own?.statistics ? `${(own.statistics.rwp * 100).toFixed(2)} %` : "—", slot: 8 },
    ];
    return { items, dropOrder: ["rwp"] };
  }

  // -- the Plot menu ----------------------------------------------------------

  let plotAt = $state<MenuAt | null>(null);
  let plotButton: HTMLButtonElement | undefined = $state();

  function openPlot() {
    if (plotAt) return (plotAt = null);
    const r = plotButton!.getBoundingClientRect();
    plotAt = { x: r.right, y: r.bottom + 4, align: "right" };
  }

  const plotItems = $derived.by<MenuEntry[]>(() => {
    if (!answer) return [];
    const on = new Set(trends!.plotted);
    const groups: MenuEntry[] = plotGroups(answer).map((g) => {
      const n = g.paths.filter((p) => on.has(p)).length;
      return {
        id: `g:${g.key}`, label: g.title, note: n ? String(n) : undefined,
        sub: g.paths.map((path) => {
          const t = trendOf(answer, path, corpus);
          const unit = unitOf(path, corpus);
          return {
            id: `p:${path}`, label: `${t?.name ?? path}${unit ? ` (${unit})` : ""}`,
            checked: on.has(path),
            note: t && t.count < t.n ? `${t.count} of ${t.n}` : undefined,
          };
        }),
      };
    });
    return [...groups, "-", { id: "p:-", label: "Remove all", disabled: !on.size }];
  });

  function choosePlot(id: string) {
    if (id === "p:-") {
      onplot(trends?.plotted ?? [], false);
      plotAt = null;
      return;
    }
    const path = id.slice(2);
    onplot([path], !trends?.plotted.includes(path));
  }
</script>

<div class="trends">
  <div class="ghead">
    <div class="gtitle" title={trends ? `${trends.name}${trends.x == null ? "" : ` at ${coordText(trends.x, trends.axis)}`}` : null}>
      {#if trends && trends.selected !== null}
        <!-- the selected pattern only (call 26), with the Pattern graph's ‹ › -->
        <span class="sstep">
          <button class="ib" aria-label="Previous pattern" title="Previous pattern (↑)"
            disabled={!trends.canPrev} onclick={() => onstep(-1)}>‹</button>
          <button class="ib" aria-label="Next pattern" title="Next pattern (↓)"
            disabled={!trends.canNext} onclick={() => onstep(1)}>›</button>
        </span>
        <b>{trends.name}</b>{#if trends.x != null}<span class="stat">{coordText(trends.x, trends.axis)}</span>{/if}
      {:else}
        <b>Trends</b>
      {/if}
    </div>
    <div class="gctl">
      <button class="ghost plotbtn" bind:this={plotButton} aria-haspopup="menu"
        aria-expanded={!!plotAt} disabled={!answer} onclick={openPlot} title="Choose what the graph plots">Plot
        <svg class="caret" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 4.5l3 3 3-3" /></svg></button>
    </div>
  </div>

  <div class="view">
    {#if !answer}
      <p class="empty">{running ? `Plotted ${filling ? "as each pattern lands" : "when the run ends"}.` : "Run the series to plot its results."}</p>
    {:else if !panels.length}
      <p class="empty">Nothing plotted. Choose values with Plot.</p>
    {:else}
      <div class="plot" style:--gutter="{GUTTER}px" style:--left="{LEFT}px">
        <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
        <div class="stack" class:over={hover !== null} bind:clientWidth={width} bind:clientHeight={height}
          oncontextmenu={(ev) => { ev.preventDefault(); ctxAt = { x: ev.clientX, y: ev.clientY }; }}
          onpointermove={move} onpointerleave={leave} onclick={click}>
          {#each panels as p, k (p.trends.map((t) => t.path).join(" "))}
            {@const gap = twoWalks ? panelGap(p) : null}
            {@const power = powerFor(p)}
            <figure class:last={k === panels.length - 1}>
              <figcaption>
                {#if groupWord(p.trends[0])}<b>{groupWord(p.trends[0])}</b>{/if}
                {#each p.trends as t, j (t.path)}
                  <span class="name" style:color={p.trends.length > 1 ? `var(${inkOf(p, j)})` : null}
                    >{t.name}{j < p.trends.length - 1 ? "," : ""}</span>
                  {#if t.count < t.n}<span class="muted num">{t.count} of {t.n}</span>{/if}
                {/each}
                {#if unitText(p.unit, power)}<span class="muted">({unitText(p.unit, power)})</span>{/if}
                {#if gap !== null}<span class="muted">walks differ by up to <span class="num">{esdText(gap)}</span> esd</span>{/if}
                <button class="ib x" aria-label="Remove this panel" title="Remove this panel"
                  onclick={(ev) => { ev.stopPropagation(); onplot(p.trends.map((t) => t.path), false); }}>
                  <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4.5 4.5l7 7M11.5 4.5l-7 7" /></svg>
                </button>
              </figcaption>
              <canvas bind:this={canvases[k]} aria-label={`${p.trends.map((t) => t.name).join(", ")} across the series`}></canvas>
            </figure>
          {/each}
        </div>
        <div class="gutter" aria-label="Walks" bind:this={gutter}>
          <button class="gut" data-walk="first" style:top="4px" aria-pressed={showFirst}
            title="{showFirst ? 'Hide' : 'Show'} the first walk"
            onclick={() => (hidden = showFirst ? [...hidden, "first"] : hidden.filter((h) => h !== "first"))}>
            <svg class="sw" viewBox="0 0 16 12" aria-hidden="true"><circle class="dot" cx="8" cy="6" r="3" /></svg>
            <span class="t">First walk</span>
          </button>
          {#if twoWalks}
            <button class="gut" data-walk="second" style:top="26px" aria-pressed={showSecond}
              title="{showSecond ? 'Hide' : 'Show'} the second walk"
              onclick={() => (hidden = showSecond ? [...hidden, "second"] : hidden.filter((h) => h !== "second"))}>
              <svg class="sw" viewBox="0 0 16 12" aria-hidden="true"><circle cx="8" cy="6" r="4.2" /></svg>
              <span class="t">Second walk</span>
            </button>
          {/if}
          <button class="gut" style:top={twoWalks ? "48px" : "26px"} aria-pressed={joined}
            title="{joined ? 'Unjoin' : 'Join'} each walk's points"
            onclick={() => (joined = !joined)}>
            <svg class="sw" viewBox="0 0 16 12" aria-hidden="true"><path d="M2 9L8 4L14 7" />
              <circle class="dot" cx="2" cy="9" r="1.8" /><circle class="dot" cx="8" cy="4" r="1.8" />
              <circle class="dot" cx="14" cy="7" r="1.8" /></svg>
            <span class="t">Lines</span>
          </button>
          <span class="xlabel" title={xLabel}>{xLabel}</span>
        </div>
      </div>
    {/if}
  </div>
</div>

{#if ctxAt}
  <Menu at={ctxAt} label="Trends" items={IMAGE_ITEMS} onclose={() => (ctxAt = null)}
    onchoose={async (id) => say("comment", await deliver(id, image(), "trends"))} />
{/if}

{#if plotAt}
  <Menu at={plotAt} label="Plot" anchor={plotButton} items={plotItems}
    onchoose={choosePlot} onclose={() => (plotAt = null)} />
{/if}

<style>
  .trends {
    flex: 1 1 auto;
    min-height: 0;
    display: flex;
    flex-direction: column;
  }

  /* ‹ › before the selected pattern's name, as the Pattern graph's title */
  .gtitle > .sstep {
    display: inline-flex;
    gap: 2px;
    margin: 0 8px 0 0;
    color: var(--fg);
    vertical-align: middle;
  }

  .caret {
    width: 10px;
    height: 10px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.6;
    stroke-linecap: round;
    stroke-linejoin: round;
  }

  .plotbtn {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }

  .view {
    flex: 1 1 auto;
    min-height: 0;
    display: flex;
    flex-direction: column;
    padding: 0 16px 12px;
  }

  .empty {
    margin: 0 0 8px;
    color: var(--muted);
  }

  /* the panels are one card on the window's ground, as the Pattern graph's */
  .plot {
    position: relative;
    flex: 1 1 auto;
    min-height: 300px;
    border-radius: 6px;
    background: var(--panel);
  }

  .stack {
    position: absolute;
    inset: 0 var(--gutter) 0 0;
    display: flex;
    flex-direction: column;
    overflow-y: auto;
  }

  .stack.over {
    cursor: pointer;
  }

  /* no shorter than its title and its canvas's floor */
  figure {
    flex: 1 1 0;
    min-height: auto;
    display: flex;
    flex-direction: column;
    margin: 0;
  }

  figure.last canvas {
    min-height: 128px;
  }

  /* a hairline between panels, as the prototype draws them */
  figure + figure {
    border-top: 1px solid var(--line-strong);
  }

  /* the panel's title band, above its plot, starting where the plot does; a
     title wider than the plot takes another line, clear of the × */
  figcaption {
    position: relative;
    flex: none;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0 6px;
    min-height: 26px;
    padding: 2px 32px 0 var(--left);
  }

  figcaption .name {
    font-weight: 600;
  }

  figcaption .x {
    position: absolute;
    top: 2px;
    right: 4px;
  }

  .muted {
    color: var(--muted);
  }

  .num {
    font-family: var(--mono-family);
  }

  /* its drawn size is no size of its own, or each draw would set the next */
  canvas {
    display: block;
    flex: 1 1 0;
    min-height: 102px;
    width: 100%;
    contain: size;
  }

  .gutter {
    position: absolute;
    top: 0;
    right: 0;
    bottom: 0;
    width: var(--gutter);
  }

  /* the walks' key, drawn as the Pattern graph's legend: the label is the
     switch (2026-11-07), symbol first */
  .gut {
    position: absolute;
    left: 4px;
    display: flex;
    align-items: center;
    gap: 6px;
    max-width: calc(var(--gutter) - 4px);
    height: 20px;
    padding: 0 4px;
    border: 0;
    border-radius: 4px;
    background: none;
    color: var(--fg);
    font: inherit;
    font-size: var(--text-sm);
    white-space: nowrap;
    cursor: pointer;
  }

  @media (hover: hover) {
    .gut:hover:not(:disabled) {
      background: var(--hover);
    }
  }

  .gut[aria-pressed="false"] {
    color: var(--muted);
  }

  .gut[aria-pressed="false"] .t {
    text-decoration: line-through;
  }

  .gut[aria-pressed="false"] .sw {
    opacity: 0.3;
  }

  .sw {
    flex: none;
    width: 16px;
    height: 12px;
    fill: none;
    stroke: var(--plot-obs);
    stroke-width: 1.2;
  }

  .sw .dot {
    fill: var(--plot-obs);
    stroke: none;
  }

  /* the shared axis's name, beside its tick labels at the foot; a long one
     takes more lines, upwards */
  .xlabel {
    position: absolute;
    left: 6px;
    right: 0;
    bottom: 6px;
    overflow-wrap: anywhere;
    color: var(--muted);
    font-size: var(--text-sm);
  }
</style>
