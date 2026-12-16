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

/** Up to four lines take the inks a shared Trends panel takes (WP-2243 Q5,
 *  ruled 2026-12-03); more take cividis in series order, as the Map does. */
const INKS = ["--plot-obs", "--plot-peak", "--plot-candidate", "--plot-peakfit"];

/** The ink of line `k` of `n`. The end of cividis nearest the page's ground is
 *  left out, where a thin line would vanish. */
export function togetherInk(k: number, n: number, dark: boolean, read: (name: string) => string): string {
  if (n <= INKS.length) return read(INKS[k]).trim();
  const f = k / (n - 1);
  return `rgb(${cividis(dark ? 0.35 + 0.65 * f : 0.8 * f).join(", ")})`;
}

/** Every pattern's points in one payload with no fit, in order of 2θ. */
export function mergedCurves(base: Curves, lines: readonly Pick<TogetherLine, "tt" | "y">[]): Curves {
  const n = lines.reduce((sum, l) => sum + l.tt.length, 0);
  const tt = new Float64Array(n), y = new Float64Array(n), at = lines.map(() => 0);
  for (let i = 0; i < n; i++) {
    let best = -1;
    lines.forEach((l, j) => {
      if (at[j] < l.tt.length && (best < 0 || l.tt[at[j]] < lines[best].tt[at[best]])) best = j;
    });
    tt[i] = lines[best].tt[at[best]];
    y[i] = lines[best].y[at[best]++];
  }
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
