<script lang="ts">
  /**
   * The rebuild's Pattern graph (WP-2216, piece R2 of WP-2214's plan).
   *
   * One title line and the plot, its legend inside it, with every
   * rarer control one gesture away (WP-2214 rows 25-58):
   *
   * - the title line says what the graph shows, with Rwp and GoF, and holds
   *   the view's own controls: Show all (enabled while zoomed) and ⋯, the
   *   view menu;
   * - the view menu holds Show only the data and the two range gestures;
   * - the axes carry no titles. Each carries a muted unit hint by its tick
   *   labels (`° 2θ`, `√` or `log` on the intensity, `Δ/σ` on the difference),
   *   a hover explains the hint, and a click on the intensity or the
   *   difference axis opens a small menu of that axis's choices, the one
   *   place each is chosen. The choice is kept per project in
   *   `ProjectDoc.ui` (the maintainer's ruling of 2026-11-11, "Yes, build it");
   * - the legend lies on the plot (WP-2245, question 1, ruled 2026-12-01):
   *   the curves in one key at the main pane's top right, and each phase's
   *   label in the left margin beside its own row of ticks (question 3,
   *   ruled 2026-12-02). Each label is its curve's switch
   *   (`gui/STYLE.md` § Plots). The excluded points have no
   *   label: the shading marks where they are (interaction rule 4), and the
   *   Observed switch shows and hides them with the rest of the data (the
   *   maintainer's ruling of 2026-11-13);
   * - the fitted range and each excluded region is an object on the plot
   *   (interaction rules 1, 3, 4, 12): a click on its shading selects it, its
   *   selection bar holds the typed bounds and the channel count, Delete or
   *   Option-click removes it, and right-click opens its menu;
   * - the plot's context menu holds the exports and the range gestures;
   * - the hover readout is handed to the frame, which shows it in the status
   *   bar's right half (the maintainer's ruling of 2026-11-11, question 5), in
   *   the legend's words (`./readout.ts`, ruled "try b" the same day);
   * - the intensity opens on square root, as the prototype's does, until the
   *   project remembers another choice.
   *
   * The chart is today's `lib/pattern.ts` figure, through its `/next` copy
   * (`next/pattern.ts`, drawn to the prototype by the polish). Its peak layer
   * shows while the peaks-and-indexing workflow is up (R6, WP-2240): the
   * picked lines' lenses and their fitted curve, the line chosen in the Pick
   * step's table, and a frame request that zooms to a line. The three-effect split
   * (fetch, knob, mode) is `panels/Plot.svelte`'s, for the same reasons.
   *
   * While the workflow has lines, the plot is their editing surface under
   * interaction rules 1 to 12: a click on empty space adds a line (after
   * 300 ms, so a double-click can still show everything, round 11c call 27),
   * a hover shows where it would land, a click on a lens selects it and opens
   * its bar, a drag moves it with the mark under the pointer, Option-click
   * removes it, right-click opens its menu, Esc puts a drag back or takes a
   * just-finished move back, and the main pane keeps 96 px clear above the
   * data for the lenses and the bar (call 28). The hover mark, the dragged
   * mark and the danger mark are DOM marks, so pointing repaints no pane
   * (gui/CLAUDE.md § Plot). The verbs are the workflow panel's (`onpeakedit`).
   */
  import { PLAN } from "../lib/refine";
  import { onDestroy, untrack } from "svelte";

  import { ApiError } from "../api";
  import { exportFigure, type ExportKind } from "../lib/exports";
  import { isShortcutTarget } from "../lib/palette";
  import { phasesNamed } from "../lib/paramtree";
  import {
    curveColors, curveToggles, dataOnlyHidden, isDataOnly, LENS_HEIGHT, LENS_WIDTH, mergeRegions,
    normalizeRegion,
    residual, shows, toggleCurve,
    type CandidateOverlay, type Protocol, type ResidualKind, type Scale, type Window,
  } from "../lib/plot";
  import type { PreviewAnswer } from "../lib/interactive";
  import {
    formatPosition, UNUSED_REACH_DEG, type GroupCurve, type PeakEdit, type PeakRow,
  } from "../lib/peaks";
  import { differsMost } from "./compare";
  import type { Curves, Drawn, Overlay, PatternChart } from "./pattern";
  import type { Theme } from "../lib/theme";
  import Menu, { type MenuAt, type MenuEntry } from "./Menu.svelte";
  import type { Member } from "./seriespattern";
  import { mergedCurves, togetherInk, type TogetherLine } from "./together";
  import { statusReadout, type StatusReadout } from "./readout";
  import { CURVE_WORDS, UNFITTED, midline } from "./words";
  import { tip as withKey } from "../lib/keys";
  import { escapeDrops } from "../lib/typedbox";

  let {
    result,
    plotKey,
    theme = "light",
    protocol = { limits: null, regions: [] },
    extent = null,
    wavelengths = null,
    busy = false,
    protocolError = "",
    onprotocol = () => {},
    onreadout = () => {},
    projectPath = null,
    ui = null,
    onui = () => {},
    preview = null,
    previewError = "",
    noAtoms = [],
    compared = null,
    live = null,
    onview = () => {},
    oncurves = () => {},
    howText = "",
    peaks = null,
    groups = null,
    peaksActive = false,
    candidate = null,
    candidateHover = null,
    selectedPeak = $bindable(null),
    hoveredPeak = $bindable(null),
    frameAt = null,
    onpeakedit = async () => false,
    onpeakundo = async () => false,
    source = null,
    nav = null,
    zoom = null,
    onzoom = null,
    pictureAt = null,
    onrefine = null,
    refineDisabled = false,
    onscreen = true,
    named = null,
  }: {
    result: any;
    /** false while a maximised bottom panel covers the graph, which stays
     *  mounted: its window keys then wait, so Delete never removes a region
     *  or a line nobody can see (WP-2387) */
    onscreen?: boolean;
    /** what the fit is called where "Last fit" would be untrue, in the title,
     *  the key and the readout: a watching window's older step, or a model
     *  edited since its fit */
    named?: string | null;
    /** bumped when the curves moved: a run landed or the history moved */
    plotKey: number;
    theme?: Theme;
    protocol?: Protocol;
    extent?: [number, number] | null;
    wavelengths?: number[] | null;
    busy?: boolean;
    /** the last refusal of a range or a region, in the verb's own words */
    protocolError?: string;
    /** may return the verb's promise, so a typed edit can follow the
     *  region it moved */
    onprotocol?: (patch: {
      two_theta_limits?: [number, number] | null;
      excluded_regions?: [number, number][];
    }) => void | Promise<void>;
    /** the hover readout, or null when the pointer leaves the plot */
    onreadout?: (reading: StatusReadout | null) => void;
    /** the open project's path: the axes' remembered choices are read when it changes */
    projectPath?: string | null;
    /** the project's `ui` keys, where the axes' choices are kept */
    ui?: Record<string, unknown> | null;
    /** persist an axis choice in the project's `ui` keys */
    onui?: (patch: Record<string, unknown>) => void;
    /** the Interactive tab's preview, drawn over the last fit at its scale (WP-2128) */
    preview?: PreviewAnswer | null;
    /** the preview route's refusal, in its own words */
    previewError?: string;
    /** the phases with a cell and no atoms, which a calculated curve leaves out */
    noAtoms?: readonly string[];
    /** the curves each fetch drew, which the sliders' ranges are measured from */
    oncurves?: (curves: Curves | null) => void;
    /** the History tab's compared node: its number and step, and its curve on its
     *  own channels (WP-2211), or null */
    compared?: ({ label: string } & Drawn) | null;
    /** the fit running in an agent's copy, at its last stage (WP-2398) */
    live?: ({ label: string } & Drawn) | null;
    /** the 2θ range in view, or null while the whole pattern is */
    onview?: (range: [number, number] | null) => void;
    /** how the last fit ran, in words (`./howran.ts`, WP-2227), said beside its Rwp */
    howText?: string;
    /** the peak list's rows and its group fits (WP-2240), drawn while `peaksActive` */
    peaks?: readonly PeakRow[] | null;
    groups?: readonly GroupCurve[] | null;
    /** the peaks-and-indexing workflow is up: the peak layer is drawn */
    peaksActive?: boolean;
    /** the candidate cell chosen in the Index step: its lines (round 11, call 9) */
    candidate?: CandidateOverlay | null;
    /** the candidate row under the pointer in the Index step's table: its
     *  lines, dashed, before a click chooses it (inventory row 56) */
    candidateHover?: CandidateOverlay | null;
    /** the line chosen, in the Pick step's table or by a click on its lens */
    selectedPeak?: number | null;
    /** the line a pointer is over, on its lens here or on its row in the
     *  Pick step's table: each lights the other (inventory row 55) */
    hoveredPeak?: number | null;
    /** one edit to the peak list, through the workflow panel's verbs */
    onpeakedit?: (edit: PeakEdit) => Promise<boolean>;
    /** take the last peak edit back (Esc right after a drag, rule 2) */
    onpeakundo?: () => Promise<boolean>;
    /** a request to frame a line: 2θ, with a count so the same line asked
     *  twice frames twice; `span`, when given, is the window's whole width
     *  (the report's regions, WP-2247) */
    frameAt?: { two_theta: number; seq: number; span?: number } | null;
    /** where the curves come from instead of the project's: a series member
     *  (WP-2243). The graph fetches again when its `key` moves. */
    source?: { key: string; load: () => Promise<ArrayBuffer> } | null;
    /** the title line for a member of a series: its name, the rest of the
     *  line, and ‹ › stepping the selection (round 12, call 2) */
    nav?: { name: string; sub: string; canPrev: boolean; canNext: boolean;
      /** one curve with no neighbours, so no ‹ › */
      alone?: boolean;
            onstep: (delta: number) => void;
            /** several patterns chosen: their observed counts drawn together
             *  in place of the one (the maintainer, 2026-12-16) */
            together?: readonly Member[] } | null;
    /** a 2θ zoom this graph shares with another (the series' Map, WP-2243
     *  task 7a): null shows it all. Read only while `onzoom` is given */
    zoom?: [number, number] | null;
    /** the zoom moved here, by a drag, a wheel or Show all; null while the
     *  graph shares no zoom */
    onzoom?: ((zoom: [number, number] | null) => void) | null;
    /** File › Export › Pattern plot (WP-2378, inventory row 36): a request to
     *  save the figure as drawn, as the context menu's Save as PNG… does, with
     *  a count so the same request made twice saves twice */
    pictureAt?: { seq: number } | null;
    /** the empty state's Run plan (inventory row 54): a project not yet fitted
     *  may have nothing ticked */
    onrefine?: (() => void) | null;
    refineDisabled?: boolean;
  } = $props();

  /** The difference axis's choices: the three today's page draws
   *  (`lib/plot.ts`'s `RESIDUAL_KINDS`, in its order), in the view menu's
   *  words they had here before the axis took them. */
  const DIFFERENCES: { id: ResidualKind; label: string }[] = [
    { id: "weighted", label: "Difference in esd (Δ/σ)" }, { id: "delta", label: "Difference in counts (Δ)" },
    { id: "cumulative", label: "Cumulative χ²" },
  ];
  const SCALES: { id: Scale; label: string }[] = [
    { id: "linear", label: "Linear" }, { id: "sqrt", label: "Square root" }, { id: "log", label: "Log" },
  ];
  /** The `ProjectDoc.ui` keys the axes' choices are kept under. */
  const UI_SCALE = "intensity_scale";
  const UI_DIFFERENCE = "difference";
  /** A legend label's height. The legend sits inside the plot (WP-2245,
   *  question 1, ruled 2026-12-01), so the plot spans the whole card. */
  const LEGEND_ROW = 20;
  /** A phase label in the left margin ends this far left of the plot area.
   *  The tick band draws no tick marks, so the label needs no room for them. */
  const ROW_GAP = 4;

  let host: HTMLDivElement | undefined = $state();
  let chart: PatternChart | null = null;
  let chartModule: typeof import("./pattern") | null = null;
  let curves: Curves | null = null;
  let held: Window | null = $state.raw(null);
  /** the patterns drawn together, or none */
  let together: TogetherLine[] = $state.raw([]);
  /** their counts as fetched, so adding one asks for one */
  let fetched = new Map<string, { tt: ArrayLike<number>; y: ArrayLike<number> }>();
  let loadError = $state("");
  let empty = $state(false);
  let kind = $state<ResidualKind>("weighted");
  /** square root first, as the prototype opens: the weak peaks a strong one
   *  hides are the ones a refinement is judged on */
  let scale = $state<Scale>("sqrt");
  let hidden = $state<string[]>([]);
  let beforeDataOnly = $state<string[] | null>(null);
  let hoverAt = $state<number | null>(null);
  let arm = $state<null | "limits" | "exclude">(null);
  let zoomed = $state(false);
  /** Each pane's plot area in the host: its top, height and top padding, and
   *  where its top labelled tick and its zero sit from the plot area's top
   *  (`mark`, `zero`; null where there is none in view). */
  type PaneGeom = { top: number; height: number; pad: number; mark: number | null; zero: number | null };
  let geom = $state.raw<Record<"main" | "ticks" | "resid", PaneGeom> | null>(null);
  /** The plot area's left edge and width in the host, shared by every pane. */
  let plotX = $state.raw<{ left: number; width: number } | null>(null);
  /** The axis whose menu is open, and where. */
  let axisAt = $state<{ axis: "y" | "resid"; at: MenuAt } | null>(null);
  let axisButtons: Record<"y" | "resid", HTMLButtonElement | undefined> = $state({ y: undefined, resid: undefined });
  /** A hint's explanation, floating beside it while it is hovered or focused. */
  let tip = $state<{ axis: "x" | "y" | "resid"; left: number; top: number } | null>(null);
  /** The phase label whose whole name floats over it while it is hovered or
   *  focused. The tip is placed from `layout`, so it follows a relayout. */
  let rowTip = $state<string | null>(null);
  /** The x axis's tick labels take this height under the plot, and the strip
   *  uPlot keeps for a title sits under them (`rxplot.mjs`, X_LABELS, TITLE). */
  const X_TICKS = 24;
  /** A scale mark's line height, and half a tick label plus the gap kept
   *  under the mark, in CSS px; the axis labels are 11 px type. */
  const MARK_LINE = 14;
  const LABEL_HALF = 12;
  /** The y tick labels end this far left of the plot area: uPlot's tick length
   *  (10 px) and its label gap (5 px), neither of which the chart changes. */
  const LABEL_INSET = 15;
  const X_STRIP = 18;
  /** ‹ › in line with the x tick labels, inside the plot area's two edges
   *  (Yue, 2026-12-17): an icon button's width (`next.css` `.ib`), and the
   *  middle of the tick labels' line below the plot, which uPlot sets
   *  `LABEL_INSET` down in 11 px type. A label under a shown button gives
   *  way (`pattern.ts:panCovered`), so no plot shrinks to make room. */
  const PAN_WIDTH = 28;
  const X_LABEL_MID = 15 + 11 / 2;
  /** The axis type's advance per character: IBM Plex Mono at 11 px is 0.6 em. */
  const X_CHAR = 11 * 0.6;
  let tipTimer: ReturnType<typeof setTimeout> | undefined;
  let rowTipTimer: ReturnType<typeof setTimeout> | undefined;
  /** An SVG export redraws the panes from their spec, and a figure that
   *  leaves the window keeps its axis titles: the label functions return them
   *  only while one is being made. */
  let exporting = false;
  let colors = $state.raw<ReturnType<typeof curveColors> | null>(null);
  let viewAt = $state<MenuAt | null>(null);
  let viewButton: HTMLButtonElement | undefined = $state();
  let ctx = $state<{ at: MenuAt; region: Selection | null; peak?: number | null } | null>(null);
  /** The plot object selected: the fitted range, or one excluded region. */
  type Selection = { kind: "range" } | { kind: "region"; index: number };
  let selection = $state<Selection | null>(null);
  let note = $state("");

  // the excluded points are no curve of their own here: their shading marks
  // them, so the legend lists no "Excluded" (ruled 2026-11-13), and `drawn`
  // hides them with the observed points
  const toggles = $derived(held
    ? curveToggles(held, residual(kind, held).label).filter((t) => t.id !== "masked") : []);
  /** Patterns drawn together whose names no longer fit down the plot: the key
   *  is then their colours as one bar between the first name and the last (the
   *  maintainer, 2026-12-16). It has no switches, so every one is drawn. */
  const keyBar = $derived(!!geom && together.length * LEGEND_ROW + 4 > geom.main.height - 8);
  /** What the chart and the readout leave out: `hidden`, plus the excluded
   *  points while the observed ones are hidden. */
  const drawn = $derived(keyBar ? [] : hidden.includes("obs") && !together.length ? [...hidden, "masked"]
    : together.length ? hidden.filter((id) => id !== "obs") : hidden);
  const stats = $derived(result?.statistics ?? null);
  const immature = $derived(Boolean(result?.maturity?.immature));

  /** What the graph shows, in words (`gui/STYLE.md` § Layout: the title says it). */
  const title = $derived.by(() =>
    loadError ? "The pattern could not be drawn"
    : !held ? "" : held.raw ? "Observed pattern" : named ?? CURVE_WORDS.calc);

  /** Whether the title line describes the last fit, its Rwp and GoF. */
  const fitShown = $derived(!!held && !(held as Window).raw && !!stats);

  /** Whether a preview is in hand: values nobody has applied (WP-2128). */
  const hasPreview = $derived(!!preview && !!held && !loadError);
  /** Which of the two the graph draws while a preview is in hand: a view
   *  choice, session-local like the knobs, back to the preview whenever the
   *  preview goes (the maintainer's look, 2026-11-21, item 4: "a toggle
   *  between last refined and preview"). The last fit is drawn whole, as with
   *  no preview, so its difference, ticks and Rwp are the fit's. */
  let shown = $state<"preview" | "last">("preview");
  $effect(() => {
    if (!hasPreview) untrack(() => (shown = "preview"));
  });
  const base = $derived(named ?? CURVE_WORDS.calc);
  const SHOWN = $derived<{ id: "preview" | "last"; label: string; title: string }[]>([
    { id: "preview", label: "Preview", title: "Draw the pattern at the values not yet applied" },
    { id: "last", label: base, title: `Draw the ${midline(base)}, as ${named === UNFITTED ? "they were" : "it was"} before the edit` },
  ]);
  /** Whether the graph draws the preview. */
  const previewing = $derived(hasPreview && shown === "preview");
  /** Data only also hides the preview, which has no toggle in `toggles`. */
  const dataOnly = $derived(isDataOnly(toggles, hidden)
    && (!previewing || hidden.includes("preview"))
    && (!compared || hidden.includes("compare"))
    && (!live || hidden.includes("live"))
    && (!candidate || hidden.includes("candidate")));
  const pct = (x: number | null | undefined) => (x == null ? "" : `${(x * 100).toFixed(2)} %`);
  /** The phases the calculated curve leaves out, for the title line. */
  const noAtomsText = $derived(noAtoms.length
    ? `P${phasesNamed(noAtoms).slice(1)} ${noAtoms.length > 1 ? "have" : "has"} no atoms` : "");
  const noAtomsTip = $derived(noAtomsText && (previewing || fitShown) && !nav
    ? `. ${noAtomsText}. ${noAtoms.length > 1 ? "Their" : "Its"} reflection ticks alone are drawn.` : "");
  /** The whole title line as its tooltip, since the title is what gives way
   *  (B1); a refused preview's reason is said there, in the route's words. */
  const titleTip = $derived(nav?.together?.length ? nav.together.map((m) => m.name).join(", ")
    : nav ? `${nav.name}, ${nav.sub}`
    : previewing ? `Preview, not refined${noAtomsTip}`
    : previewError ? `${title}. Preview refused: ${previewError}`
    : (held as Window | null)?.stale ? `${title}, fitted over other channels`
    : `${title}${fitShown && howText ? `. ${howText}` : ""}${noAtomsTip}`);

  // -- the chart ---------------------------------------------------------

  function overlayNow(): Overlay {
    return { protocol, extent, peaks, groups, peaksActive, selected: selectedPeak,
             dragging: drag?.moved ? drag.index : landing?.index ?? null,
             candidate, hovered: candidateHover, hidden: drawn, held: untrack(() => held) };
  }

  // the peak layer is a repaint, never a refetch (gui/CLAUDE.md § Plot)
  $effect(() => {
    void peaks; void groups; void peaksActive; void selectedPeak; void candidate; void candidateHover;
    void drag?.moved; void landing;
    untrack(() => {
      chart?.update(overlayNow());
      relayout();
    });
  });

  /** A row click frames its line at 2° of 2θ, or keeps a narrower zoom
   *  centred on it (round 11b), and leaves the line where it was asked for. */
  const FRAME_DEG = 2;
  /** the last request framed, so a request made before the chart was built
   *  (the Report tab brought the graph forward, WP-2247) frames once it is.
   *  A request already standing when the graph mounts is an old one, and
   *  framing it again would undo the view the tab came back to. */
  let framed = untrack(() => frameAt?.seq ?? 0);
  function frameTo(f: { two_theta: number; seq: number; span?: number }) {
    if (!chart) return;
    framed = f.seq;
    const { min, max } = chart.fig.panes.main.scales.x;
    const span = f.span ?? Math.min(FRAME_DEG, Math.abs(max - min) || FRAME_DEG);
    chart.fig.setX(f.two_theta - span / 2, f.two_theta + span / 2);
  }
  $effect(() => {
    const f = frameAt;
    if (!f) return;
    untrack(() => frameTo(f));
  });

  /** Bumped after each draw, so the DOM marks re-read where the lenses went. */
  let painted = $state(0);

  let fetchSeq = 0;
  let applied: { kind: ResidualKind; scale: Scale; theme: Theme } | null = null;

  async function drawChart() {
    if (!host) return;
    const seq = ++fetchSeq;
    let mod: typeof import("./pattern");
    let c: Curves;
    let lines: { base: Curves; all: TogetherLine[] } | null = null;
    try {
      mod = chartModule ??= await import("./pattern");
      const from = untrack(() => source);
      const many = untrack(() => nav?.together ?? []);
      if (many.length) {
        lines = await fetchTogether(mod, many);
        c = mergedCurves(lines.base, lines.all);
      } else c = from ? mod.unpackCurves(await from.load()) : await mod.fetchCurves();
    } catch (exc) {
      if (seq !== fetchSeq) return;
      dropChart();
      // no curves: the sliders' ranges and phase names must not stay the
      // previous pattern's
      oncurves(null);
      empty = exc instanceof ApiError && exc.empty;
      loadError = empty ? "" : (exc as Error).message;
      savePicture();
      return;
    }
    if (seq !== fetchSeq || !host) return;
    loadError = "";
    empty = false;
    held = mod.windowOf(c);
    together = lines?.all ?? [];
    // the new payload is `curves` before the figure takes it: `watchZoom`
    // reads it inside the figure's own `setX`, which `setCurves` calls
    const keep = mod.sameGrid(curves, c);
    curves = c;
    if (!chart) {
      chart = new mod.PatternChart(host, c, overlayNow(), {
        scale: untrack(() => scale),
        kind: untrack(() => kind),
        // no titles on screen (2026-11-11): each axis carries a hint instead,
        // and the y axes keep no strip for one (the look of 2026-11-21, item 1)
        titled: () => exporting,
        labels: {
          y: () => (!exporting ? "" : scale === "linear" ? "intensity"
            : `intensity (${scale === "sqrt" ? "√" : "log"})`),
          resid: () => (exporting && held && !held.raw ? residual(kind, held).title : ""),
        },
      });
      // the x title is the chart module's own string, and uPlot reads the
      // live pane's axis at each draw: blank it there. Its strip stays, so
      // nothing under the plot moves, and the x hint sits in it
      const xAxis = chart.fig.panes.ticks?.axes?.[0];
      if (xAxis) {
        xAxis.label = () => (exporting ? "2θ (°)" : "");
        // a tick label and its tick under a shown ‹ or › give way, on screen
        // only: an exported figure has no buttons (`relabel`)
        const values = xAxis.values, ticks = xAxis.ticks?.filter;
        const covered = (u: any, splits: number[], rest: unknown[]): boolean[] => {
          const labels: unknown[] = values(u, splits, ...rest);
          const ends = spanned(), sc = u.scales.x;
          if (exporting || wholeAxis || !ends || !sc) return splits.map(() => false);
          return mod.panCovered(splits.map((v) => u.valToPos(v, "x")),
            labels.map((l) => (l == null ? 0 : String(l).length)), u.bbox.width / devicePixelRatio,
            { left: sc.min > ends[0] + 1e-9, right: sc.max < ends[1] - 1e-9 }, PAN_WIDTH, X_CHAR);
        };
        xAxis.values = (u: any, splits: number[], ...rest: unknown[]) => {
          const hit = covered(u, splits, rest);
          return values(u, splits, ...rest).map((l: unknown, i: number) => (hit[i] ? null : l));
        };
        if (ticks) {
          xAxis.ticks.filter = (u: any, splits: number[], ...rest: unknown[]) => {
            const hit = covered(u, splits, rest);
            return ticks(u, splits, ...rest).map((v: unknown, i: number) => (hit[i] ? null : v));
          };
        }
        chart.fig.panes.ticks.redraw(false, false);
      }
      applied = untrack(() => ({ kind, scale, theme }));
      chart.fig.onCursor = (hit) => (hoverAt = hit ? hit.x : null);
      chart.fig.onSelect = (lo, hi) => { if (arm) armed(lo, hi); };
      chart.fig.setMode(arm ? "select" : "zoom");
      watchZoom(chart);
      // a chart built under a preview (the graph tab came back to Pattern)
      // has no view yet to keep: keeping one drew an empty plot (WP-2218)
      const p = untrack(() => (shown === "preview" ? preview : null));
      if (p) chart.setPreview(p.curves, false);
      const [cmp, fitting] = untrack(() => [compared, live]);
      if (cmp || fitting) chart.setCompared(cmp, fitting);
      if (together.length) chart.setTogether(together);
      const z = untrack(sharedZoom);
      if (z) chart.fig.setX(z[0], z[1]);
      const f = untrack(() => frameAt);
      if (f && f.seq !== framed) frameTo(f);
    } else {
      // a shared zoom outlives a change of pattern, whatever its 2θ points
      // are. It is kept, never set again after a reset: uPlot applies a reset
      // in the next microtask, over a range set in this one
      chart.setTogether(together);
      chart.setCurves(c, keep || !!untrack(sharedZoom));
      chart.update(overlayNow());
    }
    oncurves(c);
    relayout();
    savePicture();
  }

  /** The counts of each pattern chosen, asked for once each, with its ink. */
  async function fetchTogether(mod: typeof import("./pattern"), many: readonly Member[]) {
    let base: Curves = { header: {}, arrays: {} };
    const got = await Promise.all(many.map(async (m) => {
      const have = fetched.get(m.key);
      if (have) return [m.key, have] as const;
      const { header, arrays } = mod.unpackCurves(await m.load());
      base = { header, arrays: {} };
      return [m.key, { tt: arrays.two_theta, y: arrays.y_obs }] as const;
    }));
    fetched = new Map(got);
    const all = got.map(([key, v], k) => ({ key, name: many[k].name, ...v, colour: inkOf(k, many.length) }));
    return { base, all };
  }

  const inkOf = (k: number, n: number) =>
    togetherInk(k, n, document.documentElement.dataset.theme === "dark");

  function dropChart() {
    fetchSeq++;
    chart?.destroy();
    chart = null;
    curves = null;
    applied = null;
    held = null;
    geom = null;
    zoomed = false;
  }

  /** Whether the view is narrower than the pattern: every x move passes
   *  through the group's `setX`, a drag, a wheel, a reset and Show all alike. */
  function watchZoom(c: PatternChart) {
    const fig = c.fig, setX = fig.setX.bind(fig);
    fig.setX = (lo: number, hi: number) => {
      setX(lo, hi);
      const x = curves?.arrays?.two_theta ?? held?.two_theta;
      const n = x?.length ?? 0;
      zoomed = n > 1 && (lo > x![0] + 1e-9 || hi < x![n - 1] - 1e-9);
      reported = zoomed ? [lo, hi] : null;
      onzoom?.(reported);
      // the y range follows the x range, and the scale marks its top tick
      relayout();
    };
  }

  /** The shared zoom, while one is shared. */
  const sharedZoom = () => (onzoom ? zoom : null);
  /** The zoom this graph last handed out, as it was asked for. */
  let reported: [number, number] | null = null;
  const sameZoom = (a: [number, number] | null, b: [number, number] | null) =>
    a === b || (!!a && !!b && Math.abs(a[0] - b[0]) < 1e-9 && Math.abs(a[1] - b[1]) < 1e-9);

  // A zoom set on the other graph is this one's too (WP-2243 task 7a): Map
  // and Pattern share one 2θ zoom. This graph's own moves go out through
  // `onzoom` and come back here as the zoom it reported, which moves nothing.
  // The test is against what was reported, never the scale's own min and
  // max, which the chart may round: that loop set the zoom without end.
  $effect(() => {
    const z = sharedZoom();
    untrack(() => {
      if (!chart || !curves || !onzoom || sameZoom(z, reported)) return;
      if (z) chart.fig.setX(z[0], z[1]);
      else chart.fig.reset();
    });
  });

  /** Where `v` sits from the plot area's top in CSS px, or null out of view. */
  function inView(u: any, v: number): number | null {
    const y = u.valToPos(v, "y");
    return Number.isFinite(y) && y >= -0.5 && y <= u.bbox.height / devicePixelRatio + 0.5 ? y : null;
  }

  /** The top labelled y tick's place, from the splits and labels uPlot drew. */
  function topTick(u: any): number | null {
    const axis = u.axes?.[1], splits: number[] = axis?._splits ?? [], values: unknown[] = axis?._values ?? [];
    let top: number | null = null;
    splits.forEach((v, i) => {
      if (values[i] == null || values[i] === "") return;
      const y = inView(u, v);
      if (y != null && (top == null || y < top)) top = y;
    });
    return top;
  }

  /** Each pane's plot area from the top of the host, which places the legend
   *  on the plot. Read after a draw, since a scale
   *  switch builds a new pane. A preview redraws at every slider answer, so
   *  an unchanged layout is not published again. */
  function relayout() {
    requestAnimationFrame(() => {
      if (!chart) return;
      painted++;
      const dpr = devicePixelRatio, out: any = {};
      for (const key of ["main", "ticks", "resid"] as const) {
        const u = chart.fig.panes[key];
        if (!u) continue;
        out[key] = { top: (u.root as HTMLElement).offsetTop + u.bbox.top / dpr,
                     height: u.bbox.height / dpr, pad: u.bbox.top / dpr,
                     mark: topTick(u), zero: inView(u, 0) };
      }
      if (JSON.stringify(out) !== JSON.stringify(geom)) geom = out;
      const main = chart.fig.panes.main;
      if (main && host) {
        const x = { left: (main.over as HTMLElement).getBoundingClientRect().left
                      - host.getBoundingClientRect().left,
                    width: main.bbox.width / dpr };
        if (x.left !== plotX?.left || x.width !== plotX?.width) plotX = x;
      }
    });
  }

  $effect(() => {
    if (!host) return;
    const observer = new ResizeObserver(() => relayout());
    observer.observe(host);
    return () => observer.disconnect();
  });

  $effect(() => () => {
    clearTimeout(tipTimer);
    clearTimeout(rowTipTimer);
    fetchSeq++;
    chart?.destroy();
    chart = null;
  });

  const protocolKey = $derived(JSON.stringify([protocol.limits, protocol.regions]));
  const extentKey = $derived(JSON.stringify(extent));

  const sourceKey = $derived(nav?.together?.length ? nav.together.map((m) => m.key).join("\n")
    : source?.key ?? null);

  // fetch on what moves the curves: a run, a move in the history, the mask,
  // another series member or its fit landing
  $effect(() => {
    void plotKey;
    void protocolKey;
    void result;
    void sourceKey;
    untrack(() => drawChart());
  });

  // a knob applies what moved, and fetches nothing
  $effect(() => {
    const k = kind, s = scale, h = drawn, t = theme;
    void protocolKey;
    void extentKey;
    const o = untrack(overlayNow);
    untrack(() => {
      if (!chart || !applied) return;
      if (applied.kind !== k) {
        chart.kind = k;
        chart.fig.setResidual(k);
        relayout();
      }
      if (applied.scale !== s) {
        chart.fig.setY(s === "linear" ? "lin" : s);
        relayout();
      }
      if (applied.theme !== t) void chart.retheme();
      applied = { kind: k, scale: s, theme: t };
      chart.fig.setHidden(h);
      chart.update(o);
      // a hidden curve can move the y range, and the scale mark its top tick
      relayout();
    });
  });

  // the legend's swatches read the plot's own colours, after the theme lands
  $effect(() => {
    void theme;
    queueMicrotask(() => {
      const css = getComputedStyle(document.documentElement);
      colors = curveColors((name) => css.getPropertyValue(name).trim());
      untrack(() => {
        if (!together.length) return;
        together = together.map((l, k) => ({ ...l, colour: inkOf(k, together.length) }));
        chart?.setTogether(together);
      });
    });
  });

  $effect(() => {
    const mode = arm ? "select" : "zoom";
    untrack(() => chart?.fig.setMode(mode));
  });

  // The preview is a repaint over the payload in hand, never a refetch
  // (WP-2128). Each one drawn leaves an `rx-preview-redraw` User Timing entry
  // from the moment its values were set to the frame after it painted: the
  // drag-to-redraw latency the browser test reads, as on today's page.
  $effect(() => {
    const p = shown === "preview" ? preview : null;
    untrack(() => {
      if (!chart) return;
      chart.setPreview(p?.curves ?? null);
      relayout();
      if (!p) performance.clearMeasures?.("rx-preview-redraw");
      else requestAnimationFrame(() => requestAnimationFrame(() =>
        performance.measure("rx-preview-redraw", { start: p.sentAt })));
    });
  });

  // A compared node is a repaint too (WP-2211). A new one arrives drawn, as a
  // curve a later build adds does: a hidden curve is not remembered.
  $effect(() => {
    void compared?.label;
    untrack(() => (hidden = hidden.filter((id) => id !== "compare")));
  });
  $effect(() => {
    const [cmp, fitting] = [compared, live];
    untrack(() => chart?.setCompared(cmp, fitting));
  });
  // its next stage arrives under the switch as the person left it
  const fitting = $derived(!!live);
  $effect(() => {
    if (fitting) untrack(() => (hidden = hidden.filter((id) => id !== "live")));
  });

  /** What the person has zoomed to goes with a note to their agent. */
  $effect(() => {
    void painted;
    const x = zoomed ? chart?.fig.panes.main.scales.x : null;
    // a chart just built has no ends until it draws
    const range: [number, number] | null = x && x.min != null && x.max != null ? [x.min, x.max] : null;
    untrack(() => onview(range));
  });
  onDestroy(() => onview(null));

  // -- the readout, handed to the frame's status bar ----------------------

  $effect(() => {
    const reading = statusReadout(held, hoverAt, {
      // several patterns have no one count at a 2θ: the position alone is read
      kind, wavelengths, fit: named, hidden: together.length ? [...drawn, "obs"] : drawn,
      chi2Base: untrack(() => chart?.fig.chi2Base() ?? 0),
    });
    untrack(() => onreadout(reading));
  });

  // -- the view's controls ------------------------------------------------

  function showAll() {
    chart?.fig.reset();
  }

  /** Where the overlaid fit differs most from the last one, or null. */
  const differs = $derived(differsMost(curves, compared ?? live));
  function showDiffers() {
    const ends = spanned();
    if (!differs || !ends) return;
    chart?.fig.setX(Math.max(differs[0], ends[0]), Math.min(differs[1], ends[1]));
  }

  /** The 2θ the pattern spans, which a pan stays inside. */
  function spanned(): [number, number] | null {
    const x = curves?.arrays?.two_theta ?? held?.two_theta;
    return x && x.length > 1 ? [x[0], x[x.length - 1]] : null;
  }
  /** Where the view sits in the pattern, for ‹ ›: read after each x move. */
  const panRoom = $derived.by(() => {
    void painted; void zoomed;
    const ends = spanned(), sc = chart?.fig.panes.main.scales.x;
    if (!zoomed || !ends || !sc) return { left: false, right: false };
    return { left: sc.min > ends[0] + 1e-9, right: sc.max < ends[1] - 1e-9 };
  });
  /** ‹ and › move the zoomed view by half its width, as the prototype's do,
   *  and stop at the pattern's ends (inventory row 49). */
  function pan(dir: -1 | 1) {
    const ends = spanned(), sc = chart?.fig.panes.main.scales.x;
    if (!chart || !ends || !sc) return;
    const w = sc.max - sc.min;
    const lo = Math.min(ends[1] - w, Math.max(ends[0], sc.min + dir * w / 2));
    chart.fig.setX(lo, lo + w);
  }

  function toggleDataOnly() {
    if (dataOnly && beforeDataOnly) {
      hidden = beforeDataOnly;
      beforeDataOnly = null;
    } else {
      beforeDataOnly = hidden;
      // the preview and a compared node have no toggle of their own but are
      // no data either
      hidden = [...dataOnlyHidden(toggles), "preview", "compare", "live", "candidate"];
    }
  }

  function toggle(id: string) {
    hidden = toggleCurve(hidden, id);
    beforeDataOnly = null;
  }

  // another candidate chosen arrives drawn: a hidden curve is not remembered
  // (`gui/STYLE.md` § Plots)
  let candidateKept = untrack(() => candidate?.label ?? null);
  $effect(() => {
    const label = candidate?.label ?? null;
    if (label === candidateKept) return;
    candidateKept = label;
    untrack(() => {
      if (hidden.includes("candidate")) hidden = hidden.filter((id) => id !== "candidate");
    });
  });

  function openView() {
    if (viewAt) return (viewAt = null);
    const r = viewButton!.getBoundingClientRect();
    viewAt = { x: r.right, y: r.bottom + 4, align: "right" };
  }

  const viewItems = $derived<MenuEntry[]>([
    { id: "data", label: "Show only the data", checked: dataOnly, disabled: !held || !!together.length },
    "-",
    ...rangeItems(),
  ]);

  function rangeItems(): MenuEntry[] {
    return [
      { id: "arm:limits", label: "Set the fitted range…", disabled: !held || busy },
      { id: "arm:exclude", label: "Exclude a region…", disabled: !held || busy },
      { id: "whole", label: "Fit the whole pattern", disabled: !protocol.limits || busy },
    ];
  }

  function chooseView(id: string) {
    if (id === "data") toggleDataOnly();
    else act(id);
  }

  // -- the axes: hints, their explanations and their menus -------------------

  // the project's remembered choices, read when another project opens; a
  // value this page does not know (an older page's, a hand edit) is ignored
  $effect(() => {
    void projectPath;
    untrack(() => {
      const s = ui?.[UI_SCALE], k = ui?.[UI_DIFFERENCE];
      scale = SCALES.some((o) => o.id === s) ? (s as Scale) : "sqrt";
      kind = DIFFERENCES.some((o) => o.id === k) ? (k as ResidualKind) : "weighted";
    });
  });

  /** A scale mark's top in its axis button (which starts at the pane's top):
   *  its line's height plus half a tick label and a gap above the top labelled
   *  tick, right-aligned with the labels, so it sits in their column and never
   *  on one. `MARK_ROOM` (rxplot) is the padding that keeps a tick at the plot's
   *  top edge clear of it; no tick in view puts it at the plot's top. */
  function markTop(g: PaneGeom): number {
    return Math.max(0, g.pad + (g.mark ?? 0) - MARK_LINE - LABEL_HALF);
  }

  /** What each axis's hint says: a unit, or a scale's mark. Linear intensity
   *  has no mark, since counts are what an intensity axis is read in. */
  const hints = $derived({
    x: "° 2θ",
    y: scale === "sqrt" ? "√" : scale === "log" ? "log" : "",
    resid: kind === "cumulative" ? "Σχ²" : kind === "delta" ? "Δ" : "Δ/σ",
  });

  /** Where σ comes from, read off the route's `weighted` flag (WP-1029):
   *  the file's esd column, or Poisson's √max(y, 1). Never re-derived. */
  const sigmaFrom = $derived((held as Window | null)?.weighted === false
    ? "σ from Poisson counting statistics." : "σ from the file.");

  /** Each hint's explanation, in plain words, and what a click does. */
  const tips = $derived<Record<"x" | "y" | "resid", [string, string]>>({
    x: ["2θ in degrees.", ""],
    y: [scale === "sqrt" ? "Intensity on a square-root scale. The ticks are counts."
        : scale === "log" ? "Intensity on a log scale. Points at or below zero are not drawn."
        : "Intensity on a linear scale, in counts.", "Click to choose the scale"],
    resid: [kind === "cumulative" ? "Cumulative χ², summed from the left edge of the view."
            : kind === "delta" ? "Δ = observed − calculated, in counts."
            : `Δ/σ = (observed − calculated)/σ. ${sigmaFrom}`,
            "Click to choose what the difference shows"],
  });

  function showTip(axis: "x" | "y" | "resid", target: HTMLElement, now: boolean) {
    clearTimeout(tipTimer);
    if (axisAt) return;
    const r = target.getBoundingClientRect(), hr = host!.getBoundingClientRect();
    // under a y hint, and above the x hint, which sits at the foot
    const at = { axis, left: (axis === "x" ? r.right : r.left) - hr.left,
                 top: (axis === "x" ? r.top - 4 : r.bottom + 4) - hr.top };
    if (now) tip = at;
    else tipTimer = setTimeout(() => (tip = at), 450);
  }

  function hideTip() {
    clearTimeout(tipTimer);
    tip = null;
  }

  /** A phase label's tip sits over the label, starting at its left edge, at
   *  once on keyboard focus and after the axis hints' delay on hover. A click
   *  focuses the label too, and waits for the hover's delay like any pointer. */
  function showRowTip(id: string, now: boolean) {
    clearTimeout(rowTipTimer);
    if (now) rowTip = id;
    else rowTipTimer = setTimeout(() => (rowTip = id), 450);
  }

  function hideRowTip() {
    clearTimeout(rowTipTimer);
    rowTip = null;
  }

  function openAxis(axis: "y" | "resid") {
    hideTip();
    if (axisAt?.axis === axis) return (axisAt = null);
    const r = axisButtons[axis]!.getBoundingClientRect();
    axisAt = { axis, at: { x: r.right + 4, y: r.top } };
  }

  const axisItems = $derived<MenuEntry[]>(axisAt?.axis === "y"
    ? SCALES.map((o) => ({ id: o.id, label: o.label, checked: scale === o.id, radio: true }))
    : DIFFERENCES.map((o) => ({ id: o.id, label: o.label, checked: kind === o.id, radio: true })));

  function chooseAxis(id: string) {
    if (axisAt?.axis === "y") {
      if (id === scale) return;
      scale = id as Scale;
      onui({ [UI_SCALE]: id });
    } else {
      if (id === kind) return;
      kind = id as ResidualKind;
      onui({ [UI_DIFFERENCE]: id });
    }
  }

  /** The verbs the view menu and the context menu share. */
  function act(id: string) {
    if (id === "arm:limits" || id === "arm:exclude") {
      selection = null;
      arm = id === "arm:limits" ? "limits" : "exclude";
    } else if (id === "whole") {
      onprotocol({ two_theta_limits: null });
      selection = null;
    } else if (id === "delete" && ctx?.region) {
      remove(ctx.region);
    } else if (id === "peak:delete" && ctx?.peak != null) {
      removePeak(ctx.peak);
    } else if (id === "peak:use" && ctx?.peak != null) {
      const row = peakRow(ctx.peak);
      if (row) void peakEdit({ kind: "use", index: row.index, on: !row.usable });
    } else if (id.startsWith("export:")) {
      void exportAs(id.slice(7) as ExportKind);
    }
  }

  async function exportAs(what: ExportKind) {
    exporting = what === "svg";
    // a PNG and a copied image are the live canvases, which carry no ‹ ›:
    // draw every tick label first, at once, so the capture inside this
    // press sees them (Safari refuses a clipboard write after an await)
    const live = what === "png" || what === "image";
    if (live) relabel(true);
    try {
      note = await exportFigure(what, chart?.fig ?? null, "pattern");
    } finally {
      exporting = false;
      if (live) relabel(false);
    }
    setTimeout(() => (note = ""), 2500);
  }

  /** Draw the x axis with every tick label (`whole`), or with those under a
   *  shown ‹ › given way, now rather than at the next frame. */
  let wholeAxis = false;
  function relabel(whole: boolean) {
    wholeAxis = whole;
    const u = chart?.fig.panes.ticks;
    u?.batch?.(() => u.redraw(false, true));
  }

  /** The last picture request saved. One standing when the graph mounts is
   *  an old one, as with `framed`: the File menu brings the graph forward
   *  first and asks after (`Frame.svelte`, `savePicture`). */
  let pictured = untrack(() => pictureAt?.seq ?? 0);
  function savePicture() {
    const r = pictureAt;
    if (!r || r.seq === pictured) return;
    if (!chart) {
      // a graph with nothing to draw drops the request: kept, it would save
      // a picture unasked when a later run draws the pattern
      if (empty || loadError) pictured = r.seq;
      return;
    }
    pictured = r.seq;
    // the panes paint in the frame after a build, and the picture is of them
    requestAnimationFrame(() => requestAnimationFrame(() => void exportAs("png")));
  }
  $effect(() => {
    void pictureAt;
    untrack(savePicture);
  });

  // -- the fitted range and the excluded regions as objects ----------------

  function armed(a: number, b: number) {
    const pair = normalizeRegion([a, b]);
    const which = arm;
    arm = null;
    if (!pair || !which) return;
    if (which === "limits") {
      onprotocol({ two_theta_limits: pair });
      selection = { kind: "range" };
    } else {
      onprotocol({ excluded_regions: mergeRegions(protocol.regions, pair) });
    }
  }

  /** The object under 2θ `x`: an excluded region first, then the shading
   *  outside the fitted range. */
  function objectAt(x: number): Selection | null {
    const i = protocol.regions.findIndex(([lo, hi]) => x >= lo && x <= hi);
    if (i >= 0) return { kind: "region", index: i };
    const l = protocol.limits;
    if (l && (x < l[0] || x > l[1])) return { kind: "range" };
    return null;
  }

  function remove(s: Selection) {
    if (s.kind === "region") {
      onprotocol({ excluded_regions: protocol.regions.filter((_, i) => i !== s.index) });
    } else {
      onprotocol({ two_theta_limits: null });
    }
    selection = null;
  }

  let downAt: { x: number; y: number } | null = null;

  // -- the peak lines as objects (WP-2240) ---------------------------------

  /** A press must travel this far, in CSS px, to be a drag, as for a region. */
  const DRAG_PX = 3;
  /** A click on empty space adds its line this long after, so a second
   *  click can make it a double-click, which shows everything (call 27). */
  const ADD_DELAY_MS = 300;
  const DOUBLE_MS = 350;

  /** Whether the plot edits peak lines: the workflow is up with a list, its
   *  layer is shown (a hidden layer would take lines nobody can see), and no
   *  range gesture is armed. */
  const peakMode = $derived(peaksActive && !!peaks?.length && !arm && !drawn.includes("peaks"));
  /** A lens being dragged: its line, where it started and where it is. */
  let drag = $state<{ index: number; from: number; at: number; x0: number; y0: number;
                      moved: boolean; pointer: number } | null>(null);
  /** A dropped lens waiting for the move's answer, drawn where it landed. */
  let landing = $state<{ index: number; at: number } | null>(null);
  /** The move a drag just made, while its line stays chosen: Esc takes it
   *  back (rule 2, call 35), and any other press ends that chance. */
  let moved: { after: number; before: number } | null = null;
  /** A click on empty space, waiting its 300 ms to add a line. */
  let pending = $state<{ at: number; x: number; y: number; t: number;
                         timer: ReturnType<typeof setTimeout> } | null>(null);
  /** The lens under the pointer, and whether Option is held over it. */
  let overMark = $state<number | null>(null);
  let altHeld = $state(false);

  const peakRow = (i: number | null | undefined) =>
    i == null ? null : peaks?.find((p) => p.index === i) ?? null;

  /** The unused line within reach of 2θ `x`, which a click there chooses
   *  rather than adding its twin (call 33). */
  function unusedNear(x: number): PeakRow | null {
    let best: PeakRow | null = null;
    for (const p of peaks ?? []) {
      if (p.usable || Math.abs(p.two_theta - x) > UNUSED_REACH_DEG) continue;
      if (!best || Math.abs(p.two_theta - x) < Math.abs(best.two_theta - x)) best = p;
    }
    return best;
  }

  /** Any edit ends Esc's chance to take a drag's move back, since Esc
   *  undoes the stack's last step, which is then this edit's. */
  async function peakEdit(e: PeakEdit): Promise<boolean> {
    moved = null;
    return onpeakedit(e);
  }

  function removePeak(index: number) {
    if (selectedPeak === index) selectedPeak = null;
    void peakEdit({ kind: "remove", index });
  }

  function down(ev: PointerEvent) {
    downAt = ev.button === 0 ? { x: ev.clientX, y: ev.clientY } : null;
    moved = null;
    if (!peakMode || !chart || ev.button !== 0 || busy) return;
    const m = chart.markAt(ev.clientX, ev.clientY);
    const row = peakRow(m);
    if (m == null || !row) return;
    // the press is the lens's: no box zoom starts under it (preventing the
    // pointerdown withholds the mouse events the chart listens to)
    ev.preventDefault();
    ev.stopPropagation();
    host?.setPointerCapture?.(ev.pointerId);
    drag = { index: m, from: row.two_theta, at: row.two_theta, x0: ev.clientX, y0: ev.clientY,
             moved: false, pointer: ev.pointerId };
  }

  function move(ev: PointerEvent) {
    altHeld = ev.altKey;
    if (drag && chart) {
      if (!drag.moved && Math.hypot(ev.clientX - drag.x0, ev.clientY - drag.y0) > DRAG_PX) {
        drag.moved = true;
      }
      if (drag.moved) drag.at = chart.thetaOf(ev.clientX) ?? drag.at;
      return;
    }
    overMark = peakMode && chart && !busy ? chart.markAt(ev.clientX, ev.clientY) : null;
    // the pointer is on the plot, so no row is hovered: the lens is the one
    if (hoveredPeak !== overMark) hoveredPeak = overMark;
  }

  function leave() {
    hoverAt = null;
    if (!drag) {
      overMark = null;
      hoveredPeak = null;
    }
  }

  /** End a drag: a press that did not travel is a click on the lens. */
  async function dropLens(ev: PointerEvent) {
    const d = drag!;
    drag = null;
    host?.releasePointerCapture?.(d.pointer);
    if (!d.moved) {
      if (ev.altKey) removePeak(d.index);
      else {
        selection = null;
        selectedPeak = d.index;
      }
      return;
    }
    if (Math.abs(d.at - d.from) < 1e-9) return;
    landing = { index: d.index, at: d.at };
    try {
      if (await peakEdit({ kind: "move", index: d.index, two_theta: d.at }) && selectedPeak != null) {
        moved = { after: selectedPeak, before: d.index };
      }
    } finally {
      landing = null;
    }
  }

  /** A click, not a drag: select the object under it, or clear the selection. */
  function up(ev: PointerEvent) {
    if (drag) {
      downAt = null;
      void dropLens(ev);
      return;
    }
    const d = downAt;
    downAt = null;
    if (arm || !d || !chart || Math.hypot(ev.clientX - d.x, ev.clientY - d.y) > 3) return;
    const x = chart.thetaOf(ev.clientX);
    const hit = x === null ? null : objectAt(x);
    if (hit && ev.altKey) {
      remove(hit);
      return;
    }
    if (!peakMode || hit || x === null) {
      selection = hit;
      // the chosen line is the workflow's: outside it a click leaves it be
      if (peaksActive) selectedPeak = null;
      return;
    }
    // a click elsewhere closes a region's bar and does nothing more (rule 3)
    if (selection) {
      selection = null;
      return;
    }
    // a second click on the spot is a double-click: no line, and the chart
    // shows everything
    if (pending && ev.timeStamp - pending.t < DOUBLE_MS
        && Math.hypot(ev.clientX - pending.x, ev.clientY - pending.y) < 6) {
      clearTimeout(pending.timer);
      pending = null;
      return;
    }
    // with a line chosen, a click on empty space only lets it go (round 11b)
    if (selectedPeak != null) {
      selectedPeak = null;
      return;
    }
    const near = unusedNear(x);
    if (near) {
      selectedPeak = near.index;
      return;
    }
    if (busy) return;
    if (pending) clearTimeout(pending.timer);
    const at = x;
    pending = { at, x: ev.clientX, y: ev.clientY, t: ev.timeStamp, timer: setTimeout(async () => {
      try {
        await peakEdit({ kind: "add", two_theta: at });
      } finally {
        if (pending?.at === at) pending = null;
      }
    }, ADD_DELAY_MS) };
  }

  function context(ev: MouseEvent) {
    if (!chart || arm) return;
    ev.preventDefault();
    const m = peakMode ? chart.markAt(ev.clientX, ev.clientY) : null;
    if (m != null) {
      selection = null;
      selectedPeak = m;
      ctx = { at: { x: ev.clientX, y: ev.clientY }, region: null, peak: m };
      return;
    }
    const x = chart.thetaOf(ev.clientX);
    const hit = x === null ? null : objectAt(x);
    if (hit) selection = hit;
    ctx = { at: { x: ev.clientX, y: ev.clientY }, region: hit, peak: null };
  }

  /** The chosen line's row, its lens, and where its bar sits over the plot. */
  const chosenPeak = $derived(peakMode ? peakRow(selectedPeak) : null);
  const peakSpot = $derived.by(() => {
    void painted;
    if (!chosenPeak || !chart || !geom || !plotX) return null;
    const mark = chart.markOf(chosenPeak.index);
    const x = mark?.x ?? chart.xOf(chosenPeak.two_theta);
    if (x == null) return null;
    // above its lens, or at the plot's top for a line with no lens
    const top = mark ? Math.max(2, mark.y - mark.h / 2 - 6) : 2;
    return { left: plotX.left + x, bottom: geom.main.top + top };
  });
  let barWidth = $state(0);
  let hostWidth = $state(0);
  let peakBarWidth = $state(0);
  const peakBarLeft = $derived(peakSpot
    ? Math.max(peakBarWidth / 2, Math.min(hostWidth - peakBarWidth / 2, peakSpot.left)) : 0);

  /** The DOM marks: a dashed lens where a click would add a line (rule 9),
   *  the dragged or pending lens, and the danger lens under Option. */
  const lensOf = (tt: number) => {
    void painted;
    const at = chart?.lensAt(tt);
    return at && plotX && geom ? { left: plotX.left + at.x, top: geom.main.top + at.y } : null;
  };
  const hoverLens = $derived.by(() => {
    if (!peakMode || busy || drag || landing || pending || overMark != null || hoverAt == null
        || selectedPeak != null || objectAt(hoverAt) || unusedNear(hoverAt)) return null;
    return lensOf(hoverAt);
  });
  const movingLens = $derived.by(() => {
    const at = drag?.moved ? drag.at : landing?.at ?? pending?.at ?? null;
    return at == null ? null : lensOf(at);
  });
  /** The hovered line's preview of a click (rule 9, row 55): a ring in the
   *  text ink round its lens, as the chosen line's ring is drawn, or for a
   *  line with no lens the line a click frames it with (rule 5). A DOM mark,
   *  so a hover repaints no pane (gui/CLAUDE.md § Plot). */
  const litPeak = $derived.by(() => {
    void painted;
    if (!peakMode || hoveredPeak == null || hoveredPeak === selectedPeak || drag || altHeld
        || !chart || !plotX || !geom) return null;
    const m = chart.markOf(hoveredPeak);
    if (m) return { lens: true, left: plotX.left + m.x, top: geom.main.top + m.y, h: m.h };
    const row = peakRow(hoveredPeak);
    const x = row ? chart.xOf(row.two_theta) : null;
    return x == null ? null
      : { lens: false, left: plotX.left + x, top: geom.main.top, h: geom.main.height };
  });
  const dangerLens = $derived.by(() => {
    void painted;
    if (!altHeld || overMark == null || drag || !chart || !plotX || !geom) return null;
    const m = chart.markOf(overMark);
    return m ? { left: plotX.left + m.x, top: geom.main.top + m.y, h: m.h } : null;
  });

  const ctxItems = $derived<MenuEntry[]>([
    ...(ctx?.peak != null && peakRow(ctx.peak)
      ? [{ id: "peak:use", label: peakRow(ctx.peak)!.usable ? "Leave out of the search" : "Use in the search" },
         { id: "peak:delete", label: "Delete the line" }, "-" as const]
      : []),
    ...(ctx?.region
      ? [{ id: "delete", label: ctx.region.kind === "region" ? "Delete the region" : "Fit the whole pattern" }, "-" as const]
      : []),
    { id: "export:image", label: "Copy image" },
    { id: "export:data", label: "Copy data" },
    { id: "export:png", label: "Save as PNG…" },
    { id: "export:svg", label: "Save as SVG…" },
    "-",
    ...rangeItems().filter((e) => e === "-" || e.id !== "whole"),
  ]);

  /** The View menu's rows and the plot menu's, for the palette (WP-2214 row
   *  242: every view-menu and context-menu entry joins it). With no menu open
   *  the plot menu holds only the rows that need no line or region under the
   *  pointer. `runMenuRow` is what a click on the row runs. */
  export function menuRows(): MenuEntry[] {
    return [...viewItems, ...ctxItems];
  }

  export function runMenuRow(id: string) {
    if (id === "data") toggleDataOnly();
    else act(id);
  }

  function keydown(ev: KeyboardEvent) {
    if (ev.key === "Alt") altHeld = true;
    if (!onscreen || !isShortcutTarget(ev)) return;
    if (ev.key === "Escape" && drag) {
      // a drag backs out: the lens goes back where it started (rule 2)
      host?.releasePointerCapture?.(drag.pointer);
      drag = null;
      ev.preventDefault();
    } else if (ev.key === "Escape" && moved && selectedPeak === moved.after) {
      // right after a drag, the first Esc takes the move back (call 35)
      const m = moved;
      moved = null;
      ev.preventDefault();
      void onpeakundo().then((ok) => { if (ok) selectedPeak = m.before; });
    } else if (ev.key === "Escape" && arm) {
      arm = null;
      ev.preventDefault();
    } else if (ev.key === "Escape" && selection) {
      selection = null;
    } else if (ev.key === "Escape" && peakMode && selectedPeak != null) {
      selectedPeak = null;
    } else if ((ev.key === "Delete" || ev.key === "Backspace") && selection && !busy) {
      ev.preventDefault();
      remove(selection);
    } else if ((ev.key === "Delete" || ev.key === "Backspace") && chosenPeak && !busy) {
      ev.preventDefault();
      removePeak(chosenPeak.index);
    }
  }

  /** The selected object's bounds and where its bar sits over the plot. */
  const chosen = $derived.by(() => {
    const s = selection;
    if (!s) return null;
    if (s.kind === "region") {
      const r = protocol.regions[s.index];
      return r ? { lo: r[0], hi: r[1] } : null;
    }
    return protocol.limits ? { lo: protocol.limits[0], hi: protocol.limits[1] } : null;
  });

  // a selection whose object went (a refit, a removal elsewhere) clears itself
  $effect(() => {
    if (selection && !chosen) selection = null;
  });

  /** The bounds as the boxes show them: one place more than the data
   *  resolves, as the old pills said them. Strings, so a new-but-equal
   *  protocol (every reload of the project) leaves a half-typed box alone. */
  const loShown = $derived(chosen ? chosen.lo.toFixed(3) : "");
  const hiShown = $derived(chosen ? chosen.hi.toFixed(3) : "");
  let loText = $state("");
  let hiText = $state("");
  $effect(() => {
    loText = loShown;
    hiText = hiShown;
  });

  /** The channels in [lo, hi], fitted and excluded together. */
  function count(lo: number, hi: number): number {
    let n = 0;
    for (const xs of [held?.two_theta, held?.excluded?.two_theta]) {
      if (!xs) continue;
      for (let i = 0; i < xs.length; i++) if (xs[i] >= lo && xs[i] <= hi) n++;
    }
    return n;
  }

  const counted = $derived.by(() => {
    if (!chosen || !selection) return "";
    const total = (held?.two_theta?.length ?? 0) + (held?.excluded?.two_theta?.length ?? 0);
    const n = count(chosen.lo, chosen.hi);
    return selection.kind === "range" ? `${n} of ${total} channels` : `${n} channels`;
  });

  /** Send the typed bounds. Enter and the box's change both land here, so
   *  an unedited pair sends nothing: the shown text is rounded, and sending it
   *  back would move the bound by the rounding. */
  let sending = false;
  async function typed() {
    const s = selection;
    const lo = Number(loText), hi = Number(hiText);
    if (!s || sending || !loText.trim() || !hiText.trim()) return;
    if (loText === loShown && hiText === hiShown) return;
    sending = true;
    try {
      if (s.kind === "range") {
        await onprotocol({ two_theta_limits: [lo, hi] });
        return;
      }
      const pair = normalizeRegion([lo, hi]);
      if (!pair) return;
      const before = protocol.regions;
      await onprotocol({ excluded_regions: mergeRegions(before.filter((_, i) => i !== s.index), pair) });
      // the merge sorts the list, so the region moved has a new index; a
      // refused edit leaves the list, and the selection, as they were
      if (protocol.regions === before) return;
      const i = protocol.regions.findIndex(([a, b]) => a <= pair[0] && b >= pair[1]);
      selection = i >= 0 ? { kind: "region", index: i } : null;
    } finally {
      sending = false;
    }
  }

  /** Where a selected object's bar sits: over the object's middle, at the top
   *  of the plot area, kept inside the plot. */
  const span = $derived.by(() => {
    if (!chosen || !chart || !geom) return null;
    void zoomed;
    const u = chart.fig.panes.main, dpr = devicePixelRatio;
    // the plot area's left edge from the host's, read off the DOM: the pane's
    // own offsets do not include where the chart module placed it
    const left = (u.over as HTMLElement).getBoundingClientRect().left - host!.getBoundingClientRect().left;
    const width = u.bbox.width / dpr;
    const lo = Math.max(chosen.lo, u.scales.x.min), hi = Math.min(chosen.hi, u.scales.x.max);
    if (hi <= lo) return null;
    const a = left + Math.max(0, Math.min(width, u.valToPos(lo, "x")));
    const b = left + Math.max(0, Math.min(width, u.valToPos(hi, "x")));
    return { left: a, width: b - a, top: geom.main.top,
             height: (geom.resid?.top ?? geom.main.top) + (geom.resid?.height ?? geom.main.height) - geom.main.top };
  });
  /** The bar sits over the object's middle, kept inside the plot's column. */
  const barLeft = $derived.by(() => {
    if (!span) return 0;
    const mid = span.left + span.width / 2;
    return Math.max(barWidth / 2, Math.min(hostWidth - barWidth / 2, mid));
  });

  // -- the legend ------------------------------------------------------------

  /** the bar's colours: the lines' own, at nine places down the list */
  const barInk = $derived(Array.from({ length: 9 }, (_, i) =>
    together[Math.round(i / 8 * (together.length - 1))]?.colour).join(", "));

  /** The legend (WP-2245): the curves listed in one key at the main pane's
   *  top right (question 1, ruled 2026-12-01), and each phase's label in the
   *  plot's left margin at the height of its own row of reflection ticks
   *  (question 3, ruled 2026-12-02), so a row is told apart by where it is and
   *  no label covers a tick. A label is as tall as its row, at most a legend
   *  label's height, so three rows' labels do not overlap. */
  const layout = $derived.by(() => {
    const key: { id: string; label: string; absent?: string; reserved?: boolean }[] = [];
    const rows: { id: string; label: string; top: number; height: number }[] = [];
    if (together.length) {
      for (const l of together) key.push({ id: l.key, label: l.name });
      return { key, rows };
    }
    const phases = toggles.filter((t) => t.id.startsWith("ticks:")).length;
    let tick = 0;
    for (const t of toggles) {
      const label = (t.id === "calc" && named) || (CURVE_WORDS[t.id] ?? t.label);
      if (t.id.startsWith("ticks:")) {
        if (!geom) continue;
        const row = geom.ticks.height / Math.max(phases, 1), height = Math.min(row, LEGEND_ROW);
        rows.push({ id: t.id, label, top: geom.ticks.top + row * (tick + 0.5) - height / 2, height });
        tick++;
        continue;
      }
      key.push({ id: t.id, label, absent: t.absent });
    }
    // the compared node after the curves, so one appearing moves no other label
    if (compared) key.push({ id: "compare", label: compared.label });
    if (live) key.push({ id: "live", label: live.label });
    // a chosen candidate's lines, by its number in the table (inventory row
    // 38, the prototype's indexing key), after the curves as the compared node is
    if (candidate) key.push({ id: "candidate", label: candidate.label });
    // the Preview label joins at the key's foot while a preview is in hand, so
    // the key keeps no blank row and a preview arriving moves no label above it
    // (task 5, ruled 2026-12-03). While the Show choice under it draws the last
    // fit, its slot stays, blank, so that choice does not move under the pointer
    if (hasPreview) key.push({ id: "preview", label: CURVE_WORDS.preview, reserved: !previewing });
    return { key, rows };
  });

  function swatchColor(id: string): string {
    const line = together.find((l) => l.key === id);
    if (line) return line.colour;
    if (id === "candidate") return "var(--line-strong)";
    const c = colors;
    if (!c) return "currentColor";
    return ({ obs: c.obs, calc: previewing ? c.last : c.calc, preview: c.calc, bkg: c.bkg,
              diff: c.diff, compare: c.compare, live: c.compare } as any)[id]
      ?? "currentColor";
  }
</script>

<svelte:window onkeydown={keydown} onkeyup={(e) => { if (e.key === "Alt") altHeld = false; }}
  onblur={() => (altHeld = false)} />

<!-- a lens as a DOM mark, the canvas's `lens` (`lib/plot.ts`) at 18 by 4.5 px -->
{#snippet lensMark(cls: string, left: number, top: number, scale: number)}
  <svg class="lensmark {cls}" style:left="{left}px" style:top="{top}px"
    width={2 * LENS_WIDTH * scale + 4} height={LENS_HEIGHT * scale + 4} aria-hidden="true">
    <path d="M {LENS_WIDTH * scale + 2} 2 Q {2 * LENS_WIDTH * scale + 2} {LENS_HEIGHT * scale / 2 + 2} {LENS_WIDTH * scale + 2} {LENS_HEIGHT * scale + 2} Q 2 {LENS_HEIGHT * scale / 2 + 2} {LENS_WIDTH * scale + 2} 2 Z" />
  </svg>
{/snippet}

<div class="pattern">
  <div class="ghead">
    <!-- the whole line as its tooltip, since the title is what gives way (B1) -->
    <div class="gtitle" title={titleTip}>
      {#if previewing}
        <!-- a preview never reads as a changed fit (`gui/STYLE.md` § Layout):
             its Rwp is said beside the last fit's, as the prototype's is -->
        <b class="pv">Preview, not refined</b>
        <span class="stat">Rwp <span class="num">{pct(preview?.curves?.header?.rwp)}</span>{#if stats?.rwp != null},
          {midline(base)} <span class="num">{pct(stats.rwp)}</span>{/if}</span>
        {#if noAtomsText}<span>{noAtomsText}</span>{/if}
      {:else if nav}
        <!-- a series member: ‹ › step the one selection every view shares,
             then its name and the prototype's line (round 12, call 2) -->
        {#if !nav.alone}<span class="sstep">
          <button class="ib" aria-label="Previous pattern" title="Previous pattern (↑)"
            disabled={!nav.canPrev} onclick={() => nav.onstep(-1)}>‹</button>
          <button class="ib" aria-label="Next pattern" title="Next pattern (↓)"
            disabled={!nav.canNext} onclick={() => nav.onstep(1)}>›</button>
        </span>{/if}
        {#if nav.together?.length}
          <b>{nav.together.length} patterns</b><span class="stat">observed, {nav.together.map((m) => m.name).join(", ")}</span>
        {:else}
          <b>{nav.name}</b><span class="stat">{nav.sub}</span>
        {/if}
      {:else}
      {#if title}<b>{title}</b>{/if}
      {#if previewError}<span class="bad">Preview refused</span>{/if}
      {#if fitShown}
        <span class="stat">Rwp <span class="num">{stats.rwp == null ? "" : `${(stats.rwp * 100).toFixed(2)} %`}</span></span>
        <span class="stat">GoF <span class="num">{stats.gof?.toFixed(2)}</span></span>
        <!-- how the fit ran (WP-2227): one stage, or in stages and why -->
        {#if howText}<span class="how">{howText}</span>{/if}
      {/if}
      {#if fitShown && noAtomsText}<span>{noAtomsText}</span>{/if}
      {#if held && !held.raw && immature}<span class="bad">Not a fit yet</span>{/if}
      {#if held?.stale}<span>fitted over other channels</span>{/if}
      {/if}
    </div>
    <div class="gctl">
      <button class="ghost" disabled={!zoomed} onclick={showAll}
        title="Show the whole pattern">Show all</button>
      <button class="ib" bind:this={viewButton} aria-label="View" aria-haspopup="menu"
        aria-expanded={!!viewAt} disabled={!held} onclick={openView} title="Choose what the plot shows">
        <svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="3.5" cy="8" r="1" /><circle cx="8" cy="8" r="1" /><circle cx="12.5" cy="8" r="1" /></svg>
      </button>
    </div>
  </div>

  <div class="view">
    {#if empty}
      <!-- one line and the action bar's verb (inventory row 54, after VS
           Code's empty views): a series member is no fit to refine -->
      <p class="empty">No pattern to draw.{#if onrefine && !source}
        <button class="ghost" disabled={refineDisabled || busy} onclick={() => onrefine?.()}
          title="Run the project's plan, which chooses the parameters">{PLAN.word}</button>{/if}</p>
    {:else if loadError}
      <p class="empty bad">{loadError}</p>
    {/if}
    <div class="plot" class:armed={!!arm} style:--inset="{LABEL_INSET}px" style:--mark-line="{MARK_LINE}px">
      <!-- svelte-ignore a11y_no_static_element_interactions -->
      <div class="host" class:onmark={overMark != null && !altHeld} class:dragging={!!drag?.moved}
        bind:this={host} bind:clientWidth={hostWidth} onpointerdowncapture={down}
        onpointerupcapture={up} onpointermove={move} oncontextmenu={context}
        onpointerleave={leave}></div>
      {#if hoverLens}{@render lensMark("ghost", hoverLens.left, hoverLens.top, 1)}{/if}
      {#if movingLens}{@render lensMark("moving", movingLens.left, movingLens.top, drag || landing ? 1.4 : 1)}{/if}
      {#if dangerLens}{@render lensMark("danger", dangerLens.left, dangerLens.top, dangerLens.h / LENS_HEIGHT)}{/if}
      {#if litPeak?.lens}{@render lensMark("lit", litPeak.left, litPeak.top, (litPeak.h * 1.4 + 6) / LENS_HEIGHT)}
      {:else if litPeak}<div class="litline" style:left="{litPeak.left}px" style:top="{litPeak.top}px"
        style:height="{litPeak.h}px" aria-hidden="true"></div>{/if}
      {#if geom && plotX && held}
        <!-- each axis is its own control: its tick labels and its hint open its
             choices, the hint's explanation shows on hover and on focus -->
        <button class="axis" bind:this={axisButtons.y} style:--pad="{geom.main.pad}px"
          style:top="{geom.main.top - geom.main.pad}px" style:height="{geom.main.height + geom.main.pad}px"
          style:width="{plotX.left}px"
          aria-label="Intensity scale" aria-haspopup="menu" aria-expanded={axisAt?.axis === "y"}
          aria-describedby={tip?.axis === "y" ? "axis-tip" : undefined}
          onclick={() => openAxis("y")}
          onpointerenter={(e) => showTip("y", e.currentTarget.firstElementChild as HTMLElement, false)}
          onpointerleave={hideTip}
          onfocus={(e) => showTip("y", e.currentTarget.firstElementChild as HTMLElement, true)}
          onblur={hideTip}>
          <span class="hint" class:blank={!hints.y} style:top="{markTop(geom.main)}px"
            >{hints.y || "\u00a0"}</span>
        </button>
        {#if !held.raw}
          <button class="axis" bind:this={axisButtons.resid}
            style:--pad="{geom.resid.pad}px"
            style:top="{geom.resid.top - geom.resid.pad}px" style:height="{geom.resid.height + geom.resid.pad}px"
            style:width="{plotX.left}px"
            aria-label="Difference axis" aria-haspopup="menu" aria-expanded={axisAt?.axis === "resid"}
            aria-describedby={tip?.axis === "resid" ? "axis-tip" : undefined}
            onclick={() => openAxis("resid")}
            onpointerenter={(e) => showTip("resid", e.currentTarget.firstElementChild as HTMLElement, false)}
            onpointerleave={hideTip}
            onfocus={(e) => showTip("resid", e.currentTarget.firstElementChild as HTMLElement, true)}
            onblur={hideTip}>
            <span class="hint" style:top="{markTop(geom.resid)}px">{hints.resid}</span>
          </button>
        {/if}
        <!-- the axis's hint ends where › begins, so the button's hover
             border never crosses it; always, so a zoom moves nothing -->
        <!-- svelte-ignore a11y_no_static_element_interactions -->
        <span class="hint xhint"
          style:top="{geom.ticks.top + geom.ticks.height + X_TICKS}px"
          style:height="{X_STRIP}px" style:right="calc(100% - {plotX.left + plotX.width - PAN_WIDTH}px)"
          onpointerenter={(e) => showTip("x", e.currentTarget, false)} onpointerleave={hideTip}
          >{hints.x}</span>
        <!-- ‹ › pan while zoomed (inventory row 49): in line with the x tick
             labels, inside the plot area's two edges, hidden where they
             cannot move, so their coming and going moves nothing (Yue,
             2026-12-17: "it shouldn't sit outside the plot") -->
        {#each [-1, 1] as const as dir (dir)}
          <button class="ib pz" aria-label={dir < 0 ? "Scroll left" : "Scroll right"}
            title={`${dir < 0 ? "Scroll left" : "Scroll right"}\nScrolling sideways on the plot does the same`}
            disabled={dir < 0 ? !panRoom.left : !panRoom.right}
            style:top="{geom.ticks.top + geom.ticks.height + X_LABEL_MID}px"
            style:left="{dir < 0 ? plotX.left : plotX.left + plotX.width - PAN_WIDTH}px"
            onclick={() => pan(dir)}>{dir < 0 ? "‹" : "›"}</button>
        {/each}
      {/if}
      {#if tip && !axisAt}
        <div id="axis-tip" class="tip" class:above={tip.axis === "x"} role="tooltip"
          style:left="{tip.left}px" style:top="{tip.top}px">
          <span>{tips[tip.axis][0]}</span>
          {#if tips[tip.axis][1]}<span class="muted">{tips[tip.axis][1]}</span>{/if}
        </div>
      {/if}
      {#snippet label(l: { id: string; label: string })}
        <svg class="sw" viewBox="0 0 16 12" aria-hidden="true" style:color={swatchColor(l.id)}>
          {#if l.id === "obs"}
            <path d="M5 3l6 6M11 3l-6 6" />
          {:else if l.id === "bkg" || l.id === "live"}
            <path d="M0 6h4M6 6h4M12 6h4" />
          {:else if l.id === "candidate"}
            <!-- a line the plot's full height, as the candidate's are drawn -->
            <path d="M8 0v12" />
          {:else}
            <path d="M0 6h16" />
          {/if}
        </svg><span class="t">{l.label}</span>
      {/snippet}
      {#if geom && plotX}
        <!-- the legend on the plot (WP-2245): each label is its curve's switch,
             the curves in one key at the top right, each phase on its row -->
        <div class="legend" aria-label="Curves">
          {#if keyBar}
            {@const ends = [together[0].name, together[together.length - 1].name]}
            <div class="key bar" role="img" aria-label="Colour by pattern, from {ends[0]} to {ends[1]}"
              style:top="{geom.main.top + 4}px"
              style:right="calc(100% - {plotX.left + plotX.width - 4}px)">
              <i style:background="linear-gradient(90deg, {barInk})"></i>
              <span class="ends"><span>{ends[0]}</span><span>{ends[1]}</span></span>
            </div>
          {:else}
          <div class="key" style:top="{geom.main.top + 4}px" style:max-height="{geom.main.height - 8}px"
            style:right="calc(100% - {plotX.left + plotX.width - 4}px)">
            {#each layout.key as l (l.id)}
              <button class="gut" class:reserved={!!l.reserved}
                aria-pressed={shows(hidden, l.id)} aria-hidden={l.reserved ? "true" : undefined}
                disabled={!!l.absent || !!l.reserved} title={l.absent ?? `${shows(hidden, l.id) ? "Hide" : "Show"} ${l.label}`}
                onclick={() => toggle(l.id)}>{@render label(l)}</button>
            {/each}
            {#if hasPreview}
              <!-- the choice between the preview and the last fit, under the
                   curves it chooses between, so the title line keeps its room
                   for the fit's words (WP-2227; the maintainer's fallback of
                   2026-11-22). Placed by the key, it moves nothing as it comes -->
              <span class="vg">Show
                <span class="segmented" role="group" aria-label="Show">
                  {#each SHOWN as s (s.id)}
                    <button class:on={shown === s.id} aria-pressed={shown === s.id} title={s.title}
                      onclick={() => (shown = s.id)}>{s.label}</button>
                  {/each}
                </span>
              </span>
            {/if}
            {#if differs}
              <!-- under the key as well, since it comes with the compared fit -->
              <span class="vg far"><button class="ghost" onclick={showDiffers}
                title="Zoom to where the two fits differ most, in esd">Largest difference</button></span>
            {/if}
          </div>
          {/if}
          <!-- each phase in the left margin, beside its row of ticks (question 3,
               ruled 2026-12-02): cut with an ellipsis to the margin's measured
               width, its whole name in the tip on hover or focus -->
          {#each layout.rows as l (l.id)}
            <button class="gut row" style:top="{l.top}px" style:height="{l.height}px"
              style:width="{Math.max(plotX.left - ROW_GAP, 0)}px"
              aria-pressed={shows(hidden, l.id)}
              aria-describedby={rowTip === l.id ? "row-tip" : undefined}
              onclick={() => toggle(l.id)}
              onpointerenter={() => showRowTip(l.id, false)} onpointerleave={hideRowTip}
              onfocus={(e) => { if (e.currentTarget.matches(":focus-visible")) showRowTip(l.id, true); }}
              onblur={hideRowTip}
              onkeydown={(e) => { if (e.key === "Escape") hideRowTip(); }}
              ><span class="t">{l.label}</span></button>
          {/each}
        </div>
        {#if rowTip}
          {@const l = layout.rows.find((r) => r.id === rowTip)}
          {#if l}
            <div id="row-tip" class="tip over" role="tooltip" style:left="0px" style:top="{l.top - 4}px">
              <span>{l.label}</span>
              <span class="muted">Click to {shows(hidden, l.id) ? "hide" : "show"} its reflection ticks</span>
            </div>
          {/if}
        {/if}
      {/if}
      {#if arm}
        <div class="armnote" role="status">Drag across the plot to {arm === "limits" ? "set the fitted range" : "exclude a region"}. Esc cancels.</div>
      {/if}
      {#if span && selection}
        <!-- the selected object's outline: a DOM mark, so selecting repaints no pane -->
        <div class="chosen" style:left="{span.left}px" style:width="{span.width}px"
          style:top="{span.top}px" style:height="{span.height}px"></div>
      {/if}
      {#if chosen && selection}
        <div class="selbar" style:left="{barLeft}px" bind:clientWidth={barWidth} role="toolbar"
          aria-label={selection.kind === "range" ? "Fitted range" : "Excluded region"}>
          <input class="num" aria-label="From" bind:value={loText} disabled={busy} use:escapeDrops
            onchange={typed} onkeydown={(e) => e.key === "Enter" && typed()}
            title={withKey("Move the lower edge", "enter")} />
          <span>–</span>
          <input class="num" aria-label="To" bind:value={hiText} disabled={busy} use:escapeDrops
            onchange={typed} onkeydown={(e) => e.key === "Enter" && typed()}
            title={withKey("Move the upper edge", "enter")} />
          <span class="unit">° 2θ</span>
          <span class="muted num">{counted}</span>
          <button class="ib" aria-label={selection.kind === "range" ? "Fit the whole pattern" : "Delete the region"}
            title={selection.kind === "range" ? "Fit the whole pattern" : "Delete the region"}
            disabled={busy} onclick={() => remove(selection!)}>
            <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 4.5h10M6.5 4.5V3h3v1.5M4.5 4.5l.7 8.5h5.6l.7-8.5" /></svg>
          </button>
          <button class="ib" aria-label="Close" title="Close" onclick={() => (selection = null)}>
            <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4.5 4.5l7 7M11.5 4.5l-7 7" /></svg>
          </button>
        </div>
      {/if}
      {#if chosenPeak && peakSpot}
        <div class="selbar peakbar" style:left="{peakBarLeft}px" style:top="{peakSpot.bottom}px"
          bind:clientWidth={peakBarWidth} role="toolbar" aria-label="Peak line">
          <span class="num">{formatPosition(chosenPeak.two_theta, null).value}</span><span class="unit">° 2θ</span>
          <span class="segmented" role="group" aria-label="In the search">
            <button class:on={chosenPeak.usable} aria-pressed={chosenPeak.usable} disabled={busy}
              onclick={() => !chosenPeak!.usable && peakEdit({ kind: "use", index: chosenPeak!.index, on: true })}
              title="Use this line in the search">Used</button>
            <button class:on={!chosenPeak.usable} aria-pressed={!chosenPeak.usable} disabled={busy}
              onclick={() => chosenPeak!.usable && peakEdit({ kind: "use", index: chosenPeak!.index, on: false })}
              title="Leave this line out of the search">Not used</button>
          </span>
          <button class="ib" aria-label="Delete the line" title="Delete the line" disabled={busy}
            onclick={() => removePeak(chosenPeak!.index)}>
            <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 4.5h10M6.5 4.5V3h3v1.5M4.5 4.5l.7 8.5h5.6l.7-8.5" /></svg>
          </button>
          <button class="ib" aria-label="Close" title="Close" onclick={() => (selectedPeak = null)}>
            <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4.5 4.5l7 7M11.5 4.5l-7 7" /></svg>
          </button>
        </div>
      {/if}
      {#if note || protocolError}
        <div class="toast" role="status" class:bad={!note && !!protocolError}>{note || protocolError}</div>
      {/if}
    </div>
  </div>
</div>

{#if viewAt}
  <Menu at={viewAt} label="View" anchor={viewButton} items={viewItems}
    onchoose={chooseView} onclose={() => (viewAt = null)} />
{/if}

{#if ctx}
  <Menu at={ctx.at} label="Plot" items={ctxItems} onchoose={act} onclose={() => (ctx = null)} />
{/if}

{#if axisAt}
  <Menu at={axisAt.at} label={axisAt.axis === "y" ? "Intensity scale" : "Difference axis"}
    anchor={axisButtons[axisAt.axis]} items={axisItems} onchoose={chooseAxis}
    onclose={() => (axisAt = null)} />
{/if}

<style>
  /* ‹ › before a series member's name, the prototype's place for them */
  .gtitle > .sstep {
    display: inline-flex;
    gap: 2px;
    margin: 0 8px 0 0;
    color: var(--fg);
    vertical-align: middle;
  }

  .pattern {
    flex: 1 1 auto;
    min-height: 0;
    display: flex;
    flex-direction: column;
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

  .empty.bad {
    color: var(--bad);
  }

  /* the plot is a card on the window's ground, as the prototype draws it */
  .plot {
    position: relative;
    flex: 1 1 auto;
    min-height: 300px;
    border-radius: 6px;
    background: var(--panel);
  }

  .host {
    position: absolute;
    inset: 0;
  }

  .plot.armed .host :global(.u-over) {
    cursor: col-resize;
  }

  /* an axis's tick labels and its hint, as one target over the margin the
     chart leaves at the plot's left: transparent, so the chart's own ticks
     show through it */
  .axis {
    position: absolute;
    left: 0;
    z-index: 1;
    display: block;
    padding: 0;
    border: 0;
    border-radius: 4px;
    background: none;
    color: inherit;
    font: inherit;
    text-align: left;
    cursor: pointer;
  }

  @media (hover: hover) {
    .axis:hover {
      background: color-mix(in srgb, var(--hover) 60%, transparent);
    }
  }

  .axis[aria-expanded="true"] {
    background: color-mix(in srgb, var(--hover) 60%, transparent);
  }

  /* the hint: muted, by the tick labels. A y axis's sits in its
     tick-label column over the top labelled tick, in room the chart keeps
     above the plot (`MARK_ROOM`), so it never lands on a label and costs no
     column of its own (the maintainer's look, 2026-11-21, item 1); the x
     axis's sits after its last label in the strip under them */
  .hint {
    display: inline-block;
    padding: 0 2px;
    color: var(--muted);
    line-height: 18px;
    white-space: nowrap;
  }

  /* a scale mark: in the tick-label column, right-aligned with the labels,
     its top set from the top labelled tick (`markTop`) */
  .axis .hint {
    position: absolute;
    right: var(--inset);
    margin: 0;
    line-height: var(--mark-line);
  }

  .hint.blank {
    visibility: hidden;
  }

  .xhint {
    position: absolute;
    z-index: 1;
    cursor: default;
  }

  /* ‹ › centred on the x tick labels' line; a button that cannot move the
     view keeps its place, unseen (the prototype's) */
  .pz {
    position: absolute;
    z-index: 1;
    transform: translateY(-50%);
  }

  .pz:disabled {
    visibility: hidden;
  }

  .empty button {
    margin-left: var(--s2);
  }

  .tip {
    position: absolute;
    z-index: 4;
    display: flex;
    flex-direction: column;
    gap: 2px;
    max-width: 280px;
    padding: 5px 8px;
    border: 1px solid var(--line);
    border-radius: 6px;
    background: var(--panel);
    box-shadow: 0 4px 14px color-mix(in srgb, var(--fg) 14%, transparent);
    pointer-events: none;
  }

  .tip.above {
    transform: translate(-100%, -100%);
  }

  .tip.over {
    transform: translateY(-100%);
  }

  /* the legend lies over the plot and takes only the pointer its labels
     cover, so the plot under the rest of it keeps every gesture */
  .legend {
    position: absolute;
    inset: 0;
    pointer-events: none;
  }

  /* the key sits on the plot's own ground, a little see-through, so a curve
     under it stays in sight; it keeps that ground under the pointer, as the
     plotting libraries' legends do (task 5, ruled 2026-12-03; docs/practice.md
     § A key drawn over the data, and hover) */
  .key {
    position: absolute;
    border-radius: 4px;
    background: color-mix(in srgb, var(--panel) 85%, transparent);
  }

  /* only a control takes the pointer: the key's padding and the Preview
     label's hidden slot pass it to the plot under them */
  .key > *,
  .gut.row {
    pointer-events: auto;
  }

  /* a phase label in the left margin, its right edge by the plot: a short
     name sits against its row and a long one ends in an ellipsis. No
     symbol, since the margin holds a few characters and the row beside it
     is the phase's own ticks */
  .gut.row {
    position: absolute;
    left: 0;
    justify-content: flex-end;
    max-width: none;
    padding: 0 2px;
    line-height: 1;
  }

  .gut.row .t {
    min-width: 0;
  }

  /* one width whatever it lists, since the key hangs from its right edge: a
     wider label arriving (a compared node, the Show choice) would otherwise
     widen it and move every label in it */
  .key {
    display: flex;
    flex-direction: column;
    align-items: stretch;
    width: 132px;
    padding: 2px 0;
    /* a long list of patterns drawn together scrolls inside the plot */
    overflow-y: auto;
  }

  /* many patterns' colours as one bar, its two names under its ends. Nothing
     in it is clicked, so a drag over it reaches the plot */
  .key.bar {
    width: max-content;
    min-width: 132px;
    max-width: 240px;
    padding: 4px;
    overflow: hidden;
  }

  .key.bar > * {
    pointer-events: none;
  }

  .key.bar i {
    height: 8px;
  }

  .ends {
    display: flex;
    justify-content: space-between;
    gap: 12px;
    color: var(--muted);
    white-space: nowrap;
  }

  .ends span {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  /* a legend reads symbol first: symbols in one column, labels aligned after
     them (2026-11-08); the label is the switch (2026-11-07) */
  .gut {
    display: flex;
    align-items: center;
    gap: 6px;
    flex: none;
    max-width: 132px;
    height: 20px;
    padding: 0 4px;
    border: 0;
    border-radius: 4px;
    background: none;
    color: var(--fg);
    font: inherit;
    white-space: nowrap;
    cursor: pointer;
  }

  .gut .t {
    overflow: hidden;
    text-overflow: ellipsis;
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

  .gut:disabled {
    color: var(--muted);
    cursor: default;
  }

  /* the Show choice in the key: its word over the two views, stacked to
     the key's width, the labels' left edge its own */
  .key .vg {
    margin: 4px 4px 2px;
    flex-direction: column;
    align-items: stretch;
    gap: 4px;
    color: var(--muted);
  }

  .key .vg .segmented {
    flex-direction: column;
  }

  /* wider than the key: it reaches left over the plot, so no label moves */
  .key:has(.far) {
    overflow: visible;
  }

  .key .far .ghost {
    align-self: flex-end;
    white-space: nowrap;
    background: var(--panel);
  }

  /* the Preview label's slot while no preview is drawn: laid out, unseen */
  .gut.reserved {
    visibility: hidden;
  }

  .sw {
    flex: none;
    width: 16px;
    height: 12px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.6;
  }

  /* floating layers: the panel ground, a hairline and one shadow */
  .armnote,
  .selbar,
  .toast {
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
  }

  .armnote {
    top: 8px;
    left: 50%;
    transform: translateX(-50%);
  }

  .selbar {
    top: 4px;
    transform: translateX(-50%);
  }

  /* a line's bar stands on its lens: `top` is the bar's foot */
  .selbar.peakbar {
    transform: translate(-50%, -100%);
  }

  .lensmark {
    position: absolute;
    z-index: 2;
    transform: translate(-50%, -50%);
    pointer-events: none;
    overflow: visible;
  }

  .lensmark path {
    fill: var(--plot-peak);
  }

  /* where a click would add a line (rule 9) */
  .lensmark.ghost path {
    fill: none;
    stroke: var(--plot-peak);
    stroke-width: 1.2;
    stroke-dasharray: 2 2;
  }

  /* the lens Option-click would remove (rule 9) */
  .lensmark.danger path {
    fill: var(--bad);
  }

  /* the hovered line's ring, as the chosen line's is drawn (row 55) */
  .lensmark.lit path {
    fill: none;
    stroke: var(--fg);
    stroke-width: 1.2;
  }

  /* a hovered line with no lens: the line a click frames it with (rule 5) */
  .litline {
    position: absolute;
    z-index: 2;
    width: 0;
    border-left: 1px solid var(--plot-calc);
    pointer-events: none;
  }

  .host.onmark :global(.u-over) {
    cursor: grab;
  }

  .host.dragging :global(.u-over) {
    cursor: grabbing;
  }

  .chosen {
    position: absolute;
    z-index: 2;
    border: 1px solid var(--accent);
    border-radius: 2px;
    pointer-events: none;
  }

  .selbar input {
    width: 9ch;
    height: 24px;
    padding: 0 4px;
    border: 1px solid var(--line-strong);
    border-radius: var(--r-control);
    background: var(--bg);
    color: var(--fg);
    font-family: var(--mono-family);
  }

  .selbar .num {
    font-family: var(--mono-family);
  }

  .toast {
    bottom: 12px;
    left: 50%;
    transform: translateX(-50%);
  }

  .toast.bad {
    color: var(--bad);
  }
</style>
