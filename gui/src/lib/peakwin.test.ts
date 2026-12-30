import { describe, expect, it } from "vitest";

import { BINS, firstPicks, gridShape, HALF_WIDTHS, holding, peakWindows, widestFwhm, windowRange } from "./peakwin";

/** A fitted payload: Gaussians of FWHM `w` at `centres` with `heights`, on 10 counts of background. */
function curves(centres: number[], heights: number[], w = 0.1, fit = true): any {
  const n = 4001, tt = new Float64Array(n), calc = new Float64Array(n), bkg = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    tt[i] = 10 + i * 0.01;
    bkg[i] = 10;
    calc[i] = 10 + centres.reduce((s, c, k) =>
      s + heights[k] * Math.exp(-4 * Math.LN2 * ((tt[i] - c) / w) ** 2), 0);
  }
  const fitted = Int32Array.from({ length: n }, (_, i) => i);
  return { header: { fit, ticks: { apatite: centres }, tick_hkl: { apatite: centres.map((_, k) => [k, 0, 1]) } },
           arrays: { two_theta: tt, y_obs: calc, fitted, y_calc: calc, y_background: bkg } };
}

describe("the single-peak windows (WP-2128)", () => {
  it("frames the strongest reflection of each bin, measured on the last fit", () => {
    // 10-50°, so a bin is 40/12 ≈ 3.3° wide; 12° and 12.5° share the first one
    const w = peakWindows(curves([12, 12.5, 30, 45], [100, 400, 50, 80]));
    expect(w.map((x) => x.center)).toEqual([12.5, 30, 45]);
    expect(w[0].hkl).toEqual([1, 0, 1]);
    expect(w[0].phase).toBe("apatite");
    // the half-maximum walk lands within a channel of the true FWHM
    expect(w[0].fwhm).toBeGreaterThan(0.08);
    expect(w[0].fwhm).toBeLessThan(0.13);
    expect(w[0].hi - w[0].lo).toBeCloseTo(2 * HALF_WIDTHS * w[0].fwhm, 12);
    expect(widestFwhm(w)).toBe(Math.max(...w.map((x) => x.fwhm)));
  });

  it("frames nothing before a fit", () => {
    expect(peakWindows(curves([12], [100], 0.1, false))).toEqual([]);
    expect(widestFwhm([])).toBe(0);
  });

  it("opens on a low, a middle and a high window", () => {
    expect(firstPicks(BINS)).toEqual([1, 6, 10]);
    expect(firstPicks(2)).toEqual([0, 1]);
    // four windows: three distinct ones, never the third named twice
    expect(firstPicks(4)).toEqual([0, 2, 3]);
  });

  it("fits columns of 240 px and rows of 190 px, and always one of each (WP-2218)", () => {
    // the default split at 1440 × 900: two columns of three
    expect(gridShape(623, 706)).toEqual({ cols: 2, rows: 3 });
    expect(gridShape(240, 190)).toEqual({ cols: 1, rows: 1 });
    expect(gridShape(496, 396)).toEqual({ cols: 2, rows: 2 });
    expect(gridShape(100, 50)).toEqual({ cols: 1, rows: 1 });
  });

  it("spreads any count of windows across 2θ, each named once (WP-2218)", () => {
    expect(firstPicks(BINS, 6)).toEqual([1, 3, 5, 6, 8, 10]);
    expect(firstPicks(7, 6)).toEqual([0, 1, 2, 4, 5, 6]);
    expect(firstPicks(5, 6)).toEqual([0, 1, 2, 3, 4]);
    expect(firstPicks(BINS, 1)).toEqual([6]);
    for (let n = 1; n <= BINS; n++)
      for (let k = 1; k <= 9; k++) {
        const p = firstPicks(n, k);
        expect(p.length).toBe(Math.min(n, k));
        expect(new Set(p).size).toBe(p.length);
        expect(p.every((i, j) => i >= 0 && i < n && (j === 0 || i > p[j - 1]))).toBe(true);
      }
  });

  it("draws a window from zero to a tenth above the last fit, whatever a preview does", () => {
    const xs = [1, 2, 3, 4], obs = [10, 50, 100, 20], fit = [12, 48, 90, null];
    const [lo, hi] = windowRange(xs, obs, fit, 1.5, 3.5);
    expect(lo).toBe(0);
    expect(hi).toBeCloseTo(110, 12);
  });

  it("holds a fit drawn over the last one, on channels of its own (WP-2434)", () => {
    const xs = [1, 2, 3, 4], obs = [10, 50, 100, 20], fit = [12, 48, 90, null];
    const over = { tt: [1, 2.2, 2.8, 4], y: [900, 200, NaN, 900] };
    expect(windowRange(xs, obs, fit, 1.5, 3.5, [over])[1]).toBeCloseTo(220, 12);
    // a lower one leaves the last fit's range
    expect(windowRange(xs, obs, fit, 1.5, 3.5, [{ tt: [2], y: [60] }])[1]).toBeCloseTo(110, 12);
    // uPlot's "nothing drawn", and what a log scale cannot place
    expect(holding(null, null, over.tt, over.y, 1.5, 3.5)).toEqual([200, 200]);
    expect(holding(5, 6, [1, 2], [-3, 8], 0, 9, true)).toEqual([5, 8]);
    expect(holding(5, 6, [1, 2], [-3, 8], 0, 9)).toEqual([-3, 8]);
  });
});

describe("peak shape alone (WP-2218)", () => {
  it("draws the model over its background and frames it from zero", async () => {
    const { netCurve, shapeRange } = await import("./peakwin");
    const c = curves([12], [100]);
    const net = netCurve(c.arrays.y_calc, c.arrays.y_background);
    expect(net[200]).toBeCloseTo(100, 9);
    expect(net[0]).toBeCloseTo(0, 9);
    const [lo, hi] = shapeRange(c.arrays.two_theta, net, 11.5, 12.5);
    expect(lo).toBe(0);
    expect(hi).toBeCloseTo(110, 9);
    // a window with no peak still has a range to draw on
    expect(shapeRange(c.arrays.two_theta, net, 40, 41)[1]).toBeGreaterThan(0);
    // no background: the model itself
    expect(netCurve([1, 2], undefined)).toEqual(Float64Array.from([1, 2]));
  });
});
