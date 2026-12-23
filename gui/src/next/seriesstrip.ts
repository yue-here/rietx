/**
 * The series strip under the Pattern, Trends and Map graphs (WP-2243 task 8,
 * variant B, ruled 2026-12-04: "I like B for 2002."), as pure functions.
 *
 * The strip lays the series out along one axis, one column per pattern, a
 * failed pattern included. Closed, it is a lead lane and a rug: the lead lane
 * plots one number per pattern, the coordinate by default, switched by the
 * menu on its label to a value Trends plots or to Rwp; a pattern the run
 * flagged draws a line through it; the rug beneath counts each fit's
 * warnings. Opened, a drawer over the bottom of the graph gives every other
 * per-pattern number the record carries a lane of its own.
 *
 * Every number is the record's, read and never recomputed (gui/CLAUDE.md
 * § Series): the coordinate, the flags and the largest step are the served
 * trace's (`rietx.gui.series.trace`), the fit statistics, iterations, rung and
 * warnings the entry's. "Warnings" counts the warning and error levels, as
 * the Results table's column does (`warningsOf`).
 *
 * A series denser than two px a pattern is drawn per pixel column: a line
 * lane draws each column's lowest to highest value (an envelope), a mark lane
 * marks a column where any pattern in it is marked, and a count lane draws
 * the column's largest count. A single flag among many patterns in a pixel
 * stays visible.
 */
import type { Trace } from "../lib/series";
import { startedFromAt } from "./seriesfirst";
import { axisParts } from "./seriesrun";
import { trendOf } from "./seriestrends";
import { warningsOf, type SeriesAnswer } from "./seriesresults";
import type { HelpCorpus } from "../lib/help";

/** One pattern on the strip, a failed one included. */
export interface StripPoint {
  index: number;
  label: string;
  x: number | null;
  /** `"failed"` for a pattern with no fit */
  status: string;
  rwp: number | null;
  gof: number | null;
  iterations: number | null;
  rung: string | null;
  /** the fit's warning- and error-level diagnostics, as the Results table counts them */
  warnings: number;
  /** the codes of the series verdicts naming this pattern (the trace's marks) */
  marks: string[];
}

/** Every pattern the run was given, in series order: the trace's points,
 *  each with its entry's numbers. Without a trace (an older payload) the
 *  entries alone. */
export function stripPoints(a: SeriesAnswer): StripPoint[] {
  const byIndex = new Map(a.entries.map((e) => [e.index, e]));
  const base = a.trace?.points.length ? a.trace.points
    : a.entries.map((e) => ({ index: e.index, label: e.label, x: e.x, status: e.status, marks: [] as string[] }));
  return base.map((p) => {
    const e = byIndex.get(p.index);
    return {
      index: p.index, label: p.label, x: p.x ?? e?.x ?? null, status: p.status,
      rwp: e?.statistics ? e.statistics.rwp * 100 : null,
      gof: e?.statistics ? e.statistics.gof : null,
      iterations: e ? e.n_iterations : null,
      rung: e ? e.rung : null,
      warnings: warningsOf(e).length,
      marks: [...p.marks],
    };
  });
}

/** The verdict marks, worst first: the one a crowded column draws. */
export const MARK_ORDER = ["SERIES_PATTERN_FAILED", "SEQUENTIAL_UNRECOVERED", "SEQUENTIAL_RESEED"];

/** A pattern's worst verdict code, or null: an unlisted code ranks last but
 *  is still drawn, since the codes are an open vocabulary (`TRACE_VOCABULARY`). */
export function worstMark(marks: readonly string[]): string | null {
  if (!marks.length) return null;
  const rank = (c: string) => { const k = MARK_ORDER.indexOf(c); return k < 0 ? MARK_ORDER.length : k; };
  return [...marks].sort((p, q) => rank(p) - rank(q))[0];
}

/** A verdict's word, the vocabulary's label (`failed`, `unrecovered`,
 *  `reseeded`), or its code where the table has no row. */
export function markWord(trace: Trace | null | undefined, code: string): string {
  return trace?.vocabulary.find((r) => r.key === code)?.label ?? code;
}

/** What one lane draws. */
export type LaneKind = "line" | "marks" | "count";

/** One lane: its key, its words, its kind, and the number per pattern. */
export interface Lane {
  /** `x`, `rwp`, `gof`, `iterations`, `model`, `warnings`, `flags`, or `v:<path>` */
  key: string;
  label: string;
  unit: string | null;
  kind: LaneKind;
  /** the number per pattern, by position in the strip's points; `null` where none */
  values: Array<number | null>;
  /** for a value lane: its path, whose largest step the lane shades */
  path?: string;
}

/** The series coordinate's name and unit, from `Temperature (K)`: the
 *  Patterns step's parse (`seriesrun.axisParts`), so the two never disagree. */
export function splitAxis(axis: string): { name: string; unit: string | null } {
  const [name, unit] = axisParts(axis);
  return { name, unit };
}

/** Whether every pattern on the strip carries a coordinate: without one on
 *  each, a coordinate lane would read as a gap. */
export const stripHasX = (pts: readonly StripPoint[]) =>
  pts.length > 0 && pts.every((p) => p.x !== null && Number.isFinite(p.x));

/** The lead lane's choices: the coordinate (when every pattern has one),
 *  each value Trends plots, and Rwp. */
export function leadChoices(a: SeriesAnswer, plotted: readonly string[], axis: string,
                            corpus: HelpCorpus | null): Array<{ key: string; label: string }> {
  const out: Array<{ key: string; label: string }> = [];
  if (stripHasX(stripPoints(a))) out.push({ key: "x", label: splitAxis(axis).name });
  for (const path of plotted) {
    if (path === "rwp" || path === "gof") continue;
    const t = trendOf(a, path, corpus);
    if (t) out.push({ key: `v:${path}`, label: valueLabel(t.groupTitle, t.group, t.name) });
  }
  out.push({ key: "rwp", label: "Rwp" });
  return out;
}

/** A value's short name on a lane: the phase or atom it belongs to and its
 *  leaf, as Trends' panel titles name it. */
function valueLabel(groupTitle: string, group: string, name: string): string {
  return group === "instrument" || group === "#fit" ? name : `${groupTitle} ${name}`;
}

/** One lane of the strip, by its key. */
export function laneOf(key: string, a: SeriesAnswer, pts: readonly StripPoint[], axis: string,
                       corpus: HelpCorpus | null, fromFirst = false): Lane | null {
  const fin = (v: number | null) => (v !== null && Number.isFinite(v) ? v : null);
  switch (key) {
    case "x": {
      const { name, unit } = splitAxis(axis);
      return { key, label: name, unit, kind: "line", values: pts.map((p) => fin(p.x)) };
    }
    case "rwp": return { key, label: "Rwp", unit: "%", kind: "line", values: pts.map((p) => p.rwp) };
    case "gof": return { key, label: "GoF", unit: null, kind: "line", values: pts.map((p) => p.gof) };
    case "iterations":
      return { key, label: "Iterations", unit: null, kind: "line", values: pts.map((p) => p.iterations) };
    case "model":
      // the Results table's "Started from" column, where it reads "starting model"
      return { key, label: "Starting model", unit: null, kind: "marks",
               values: pts.map((p) => (p.rung !== null && startedFromAt(p.rung, fromFirst) === "starting model"
                 ? 1 : 0)) };
    case "warnings":
      return { key, label: "Warnings", unit: null, kind: "count", values: pts.map((p) => p.warnings) };
    case "flags":
      return { key, label: "Flagged", unit: null, kind: "marks",
               values: pts.map((p) => (p.marks.length ? 1 : 0)) };
  }
  if (!key.startsWith("v:")) return null;
  const path = key.slice(2);
  const t = trendOf(a, path, corpus);
  if (!t) return null;
  const at = new Map(t.points.map((q) => [q.index, q.value]));
  return { key, label: valueLabel(t.groupTitle, t.group, t.name), unit: t.unit, kind: "line",
           values: pts.map((p) => at.get(p.index) ?? null), path };
}

/** The drawer's lanes, in order, less the lead: the coordinate, the values
 *  Trends plots, the fit statistics, iterations, where a fit started from the
 *  model, warnings and the run's flags. */
export function drawerKeys(choices: ReadonlyArray<{ key: string }>, lead: string): string[] {
  const keys = [...choices.map((c) => c.key).filter((k) => k !== "rwp"), "rwp", "gof", "iterations",
                "model", "warnings", "flags"];
  return [...new Set(keys)].filter((k) => k !== lead);
}

/** The pixel column a pattern lands in, of `cols` across `n` patterns. */
export const columnOf = (i: number, n: number, cols: number) =>
  Math.min(cols - 1, Math.max(0, Math.floor(((i + 0.5) / n) * cols)));

/** A line lane's per-column envelope: each column's lowest and highest value,
 *  `null` where no pattern in it has one. */
export function envelope(values: ReadonlyArray<number | null>, cols: number):
    Array<[number, number] | null> {
  const out: Array<[number, number] | null> = new Array(cols).fill(null);
  const n = values.length;
  values.forEach((v, i) => {
    if (v === null || !Number.isFinite(v)) return;
    const c = columnOf(i, n, cols);
    const e = out[c];
    out[c] = e ? [Math.min(e[0], v), Math.max(e[1], v)] : [v, v];
  });
  return out;
}

/** A count or mark lane per column: the largest number any pattern in it
 *  carries, so one mark among many patterns stays drawn. */
export function columnMax(values: ReadonlyArray<number | null>, cols: number): number[] {
  const out = new Array<number>(cols).fill(0);
  const n = values.length;
  values.forEach((v, i) => {
    if (!v) return;
    const c = columnOf(i, n, cols);
    if (v > out[c]) out[c] = v;
  });
  return out;
}

/** A pattern's worst mark per column, for the lead lane's flag lines. */
export function columnMarks(pts: readonly StripPoint[], cols: number): Array<string | null> {
  const out: Array<string | null> = new Array(cols).fill(null);
  const n = pts.length;
  pts.forEach((p, i) => {
    const m = worstMark(p.marks);
    if (!m) return;
    const c = columnOf(i, n, cols);
    out[c] = out[c] === null ? m : worstMark([out[c]!, m]);
  });
  return out;
}

/** The strip draws per pixel column once a pattern is narrower than this. */
export const DENSE_PX = 2;

/** The lowest and highest finite value, padded a little, or null. */
export function laneSpan(values: ReadonlyArray<number | null>): [number, number] | null {
  let lo = Infinity, hi = -Infinity;
  for (const v of values) {
    if (v === null || !Number.isFinite(v)) continue;
    if (v < lo) lo = v;
    if (v > hi) hi = v;
  }
  if (lo === Infinity) return null;
  const pad = (hi - lo) * 0.08 || Math.abs(hi) * 0.05 || 1;
  return [lo - pad, hi + pad];
}

/** The pattern position under a pointer `px` from the plot's left edge,
 *  `w` px wide, of `n` patterns; clamped to the series. */
export function positionAt(px: number, w: number, n: number): number {
  if (n <= 0 || w <= 0) return -1;
  return Math.max(0, Math.min(n - 1, Math.floor((px / w) * n)));
}

/** Where a key moves the strip's selection (S6): ← → a pattern, Page keys a
 *  tenth of the series, Home and End its ends; null for any other key. ↑ ↓
 *  are the frame's, which move the selection on every series view. */
export function keyStep(key: string, at: number | null, n: number): number | null {
  if (n <= 0) return null;
  const big = Math.max(1, Math.round(n / 10));
  // with nothing selected, → and Page Up start at the first pattern
  const from = at ?? -1;
  const to = ({ ArrowLeft: from - 1, ArrowRight: from + 1, PageDown: from - big, PageUp: from + big, Home: 0, End: n - 1 } as Record<string, number>)[key];
  return to === undefined ? null : Math.max(0, Math.min(n - 1, to));
}

/** About `want` evenly spaced positions for the axis's labels, ends included. */
export function axisPositions(n: number, want: number): number[] {
  if (n <= 0) return [];
  if (n === 1) return [0];
  const k = Math.max(1, Math.min(n - 1, want));
  const out = new Set<number>();
  for (let t = 0; t <= k; t++) out.add(Math.round((t / k) * (n - 1)));
  return [...out];
}

/** A coordinate as an axis label: whole above 100, three figures below. */
export function axisText(v: number): string {
  const s = Math.abs(v) >= 100 ? String(Math.round(v)) : String(Number(v.toPrecision(3)));
  return s.replace("-", "−");
}

/** What the status bar reads for the pattern under the pointer (S7): its
 *  name and number, coordinate, Rwp, warnings and verdicts. */
export function stripReadout(p: StripPoint, n: number, axis: string,
                             trace: Trace | null | undefined) {
  const verdicts = p.marks.map((c) => markWord(trace, c)).join(", ");
  return {
    items: [
      { id: "pattern", label: "Pattern", value: `${p.label} (${p.index + 1} of ${n})`, slot: 22, left: true },
      { id: "x", label: splitAxis(axis).name || "x", value: p.x === null ? "—" : String(p.x), slot: 8 },
      { id: "rwp", label: "Rwp", value: p.rwp === null ? "—" : `${p.rwp.toFixed(2)} %`, slot: 8 },
      { id: "warnings", label: "Warnings", value: String(p.warnings), slot: 3 },
      ...(verdicts ? [{ id: "marks", label: "Flagged", value: verdicts, slot: 12, left: true }] : []),
    ],
    dropOrder: ["warnings", "rwp"],
  };
}

/** The slider's spoken value (S9): the pattern's name, place and coordinate,
 *  and a verdict where the run flagged it. */
export function valueText(p: StripPoint, n: number, axis: string,
                          trace: Trace | null | undefined): string {
  const at = p.x === null ? "" : `, ${splitAxis(axis).name} ${p.x}`;
  const verdicts = p.marks.map((c) => markWord(trace, c)).join(", ");
  return `${p.label}, ${p.index + 1} of ${n}${at}${verdicts ? `, ${verdicts}` : ""}`;
}
