/**
 * Several patterns of a series drawn together on the Pattern graph (WP-2243;
 * the maintainer, 2026-12-16: "if you select more than one, it should plot
 * those together").
 *
 * Their observed counts are drawn as lines on one intensity scale, with no
 * offset, so a shifted or growing peak reads straight off. No fit, difference
 * or reflection tick is drawn: each belongs to one pattern, and the Map's
 * Waterfall is the offset view. The chart holds every pattern's points as one
 * payload that it ranges, zooms and shades, and paints none of it; the lines
 * are a layer (`pattern.ts:PatternChart.drawTogether`).
 */
import type { Curves } from "../lib/pattern";
import { cividis } from "./seriesmap";

/** One pattern of several: its counts on its own channels, and its ink. */
export interface TogetherLine {
  key: string;
  name: string;
  tt: ArrayLike<number>;
  y: ArrayLike<number>;
  colour: string;
}

/** The ink of line `k` of `n`: even steps through the Map's cividis in series
 *  order, however many there are (the maintainer, 2026-12-16). The end nearest
 *  the page's ground is left out, where a thin line would vanish. */
export function togetherInk(k: number, n: number, dark: boolean): string {
  const f = k / Math.max(1, n - 1);
  return `rgb(${cividis(dark ? 0.35 + 0.65 * f : 0.8 * f).join(", ")})`;
}

type Run = { tt: Float64Array; y: Float64Array };

/** Two runs in order of 2θ as one; the first's point leads where two agree. */
function merged(a: Run, b: Run): Run {
  const n = a.tt.length + b.tt.length;
  const tt = new Float64Array(n), y = new Float64Array(n);
  for (let i = 0, p = 0, q = 0; i < n; i++) {
    const first = q >= b.tt.length || (p < a.tt.length && a.tt[p] <= b.tt[q]);
    tt[i] = first ? a.tt[p] : b.tt[q];
    y[i] = first ? a.y[p++] : b.y[q++];
  }
  return { tt, y };
}

/** Every pattern's points in one payload with no fit, in order of 2θ. Merged
 *  in pairs, so a point is compared once per halving of the list: walking all
 *  the lines at once held the page for seconds at 300 patterns. */
export function mergedCurves(base: Curves, lines: readonly Pick<TogetherLine, "tt" | "y">[]): Curves {
  let runs: Run[] = lines.map((l) => ({ tt: Float64Array.from(l.tt), y: Float64Array.from(l.y) }));
  while (runs.length > 1) {
    const next: Run[] = [];
    for (let k = 0; k < runs.length; k += 2) next.push(k + 1 < runs.length ? merged(runs[k], runs[k + 1]) : runs[k]);
    runs = next;
  }
  const { tt, y } = runs[0], n = tt.length;
  return {
    header: { ...base.header, fit: false, ticks: {}, tick_hkl: {} },
    arrays: { two_theta: tt, y_obs: y, kept: Int32Array.from({ length: n }, (_, i) => i) },
  };
}

/** Every drawn point in view, named by its pattern: what Copy data copies. */
export function togetherTable(lines: readonly TogetherLine[], lo: number, hi: number) {
  const rows: unknown[][] = [];
  for (const l of lines) {
    for (let i = 0; i < l.tt.length; i++) {
      if (l.tt[i] >= lo && l.tt[i] <= hi) rows.push([l.name, l.tt[i], l.y[i]]);
    }
  }
  return { names: ["pattern", "two_theta", "y_obs"], rows };
}
