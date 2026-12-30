import { describe, expect, it } from "vitest";

import { arrange, choosePeaks, fittedRange, gridShape, HALF_WIDTHS, holding, howChosen, peakList, peakWindows, widestFwhm, windowRange } from "./peakwin";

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

  it("fits columns of 240 px and rows of 190 px, and always one of each (WP-2218)", () => {
    // the default split at 1440 × 900: two columns of three
    expect(gridShape(623, 706)).toEqual({ cols: 2, rows: 3 });
    expect(gridShape(240, 190)).toEqual({ cols: 1, rows: 1 });
    expect(gridShape(496, 396)).toEqual({ cols: 2, rows: 2 });
    expect(gridShape(100, 50)).toEqual({ cols: 1, rows: 1 });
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

describe("a declared peak beside a phase (WP-2436, WP-2378)", () => {
  const withExtra = (at: number[], centres: number[], heights: number[]) => {
    const c = curves(centres, heights);
    c.header.ticks = { apatite: [20], "(extra)": at };
    c.header.tick_hkl = { apatite: [[1, 0, 1]] };
    return peakList(c).map((p) => [p.phase, p.center]);
  };
  it("stands where it was put while its area is zero, never at its Kα2 image", () => {
    // the image is nearer the neighbour's tail, so it is the higher of the two
    expect(withExtra([19.7, 19.75], [20], [100])).toEqual([["(extra)", 19.7], ["apatite", 20]]);
  });
  it("is one peak at its own top once it has an area", () => {
    expect(withExtra([30, 30.08], [20, 30, 30.08], [100, 50, 25])).toEqual([["apatite", 20], ["(extra)", 30]]);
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

/** A fit of several phases on 10-70°: each peak is [2θ, height], with a Kα2
 *  image at half the height where `ka2`, and `misfit` esds at each angle. The
 *  phase named `broad` has peaks 1.2° wide. */
function phases(of: Record<string, [number, number][]>, { ka2 = false, w = 0.1, broad = "", misfit = [] as [number, number][] } = {}): any {
  const n = 6001, tt = Float64Array.from({ length: n }, (_, i) => 10 + i * 0.01);
  const rad = Math.PI / 360, image = (c: number) => Math.asin(Math.sin(c * rad) * (1.54439 / 1.54056)) / rad;
  const ticks: Record<string, number[]> = {}, tick_hkl: Record<string, number[][]> = {};
  const lines: [number, number, number][] = [];
  for (const [phase, peaks] of Object.entries(of)) {
    const wide = phase === broad ? 1.2 : w;
    const row = peaks.flatMap(([c, h], k): { c: number; hkl: number[] }[] => {
      lines.push([c, h, wide], ...(ka2 ? [[image(c), h / 2, wide] as [number, number, number]] : []));
      return [c, ...(ka2 ? [image(c)] : [])].map((x) => ({ c: x, hkl: [k, 0, 1] }));
    }).sort((p, q) => p.c - q.c);
    ticks[phase] = row.map((r) => r.c);
    tick_hkl[phase] = row.map((r) => r.hkl);
  }
  const bkg = new Float64Array(n).fill(10);
  const calc = tt.map((t) => 10 + lines.reduce((s, [c, h, wide]) => s + h * Math.exp(-4 * Math.LN2 * ((t - c) / wide) ** 2), 0));
  let sum = 0;
  const cumulative_chi2 = tt.map((t) => (sum += 1 + misfit.reduce((s, [c, z]) => s + (Math.abs(t - c) < 0.05 ? z * z : 0), 0)));
  return { header: { fit: true, ticks, tick_hkl },
           arrays: { two_theta: tt, y_obs: calc, fitted: Int32Array.from({ length: n }, (_, i) => i),
                     y_calc: calc, y_background: bkg, cumulative_chi2 } };
}

const shown = (c: any, how: "across" | "worst" | "strongest" = "across") => {
  const peaks = peakList(c);
  return choosePeaks(peaks, how, fittedRange(c)).map((i) => `${peaks[i].phase} ${peaks[i].center.toFixed(2)}`);
};

const said = (c: any) => {
  const peaks = peakList(c), range = fittedRange(c);
  return howChosen("across", peaks, choosePeaks(peaks, "across", range), range);
};

describe("which peaks the windows open on (WP-2436)", () => {
  // 10-70°, so a sixth is 10° wide
  const major: [number, number][] = [[12, 100], [18, 900], [25, 500], [33, 400], [38, 800], [45, 300], [55, 200], [65, 90]];

  it("takes the strongest peak in each sixth of a one-phase pattern", () => {
    const c = phases({ quartz: major });
    expect(shown(c)).toEqual(["quartz 18.00", "quartz 25.00", "quartz 38.00", "quartz 45.00", "quartz 55.00", "quartz 65.00"]);
    expect(said(c)).toBe("The strongest peak in each sixth of the pattern.");
  });

  it("gives a weak minor phase the lowest window of the phase that has most", () => {
    const c = phases({ quartz: major, zincite: [[31, 6], [47, 9]] });
    // the quartz peak at 65° is the lowest of its six
    expect(shown(c)).toEqual(["quartz 18.00", "quartz 25.00", "quartz 38.00", "quartz 45.00", "zincite 47.00", "quartz 55.00"]);
    expect(said(c)).toBe("The strongest peak in each sixth of the pattern. 1 peak gave way to show every phase.");
  });

  it("keeps the tallest peak of the pattern when phases are added beside it", () => {
    // each minor phase's strongest line stands next to a tall quartz peak
    const one = phases({ quartz: major, zincite: [[19, 6]] });
    expect(shown(one)).toEqual(["quartz 18.00", "zincite 19.00", "quartz 25.00", "quartz 38.00", "quartz 45.00", "quartz 55.00"]);
    const two = phases({ quartz: major, zincite: [[19, 6]], corundum: [[37, 8]] });
    expect(shown(two)).toEqual(["quartz 18.00", "zincite 19.00", "quartz 25.00", "corundum 37.00", "quartz 38.00", "quartz 45.00"]);
    expect(said(two)).toBe("The strongest peak in each sixth of the pattern. 2 peaks gave way to show every phase.");
  });

  it("takes a window from no phase's last one, and from the lowest where phases hold as many", () => {
    // a and b hold three each: b's 60 is the lowest of the six
    const c = phases({ a: [[12, 900], [32, 100], [52, 90]], b: [[22, 800], [42, 70], [62, 60]], c: [[13, 5]] });
    expect(shown(c)).toEqual(["a 12.00", "c 13.00", "b 22.00", "a 32.00", "b 42.00", "a 52.00"]);
    // five minor phases leave quartz its tallest peak alone
    const many = phases({ quartz: major, ...Object.fromEntries("abcde".split("").map((p, k) => [p, [[21 + 9 * k, 5]]])) } as any);
    expect(shown(many).filter((s) => s.startsWith("quartz"))).toEqual(["quartz 18.00"]);
    // equal heights: the first stands for the tallest
    const level = phases({ quartz: [15, 25, 35, 45, 55, 65].map((x) => [x, 100]), zincite: [[16, 5]] });
    expect(shown(level)).toEqual(["quartz 15.00", "zincite 16.00", "quartz 25.00", "quartz 35.00", "quartz 45.00", "quartz 55.00"]);
  });

  it("says each phase has a window where none gave way", () => {
    // the last sixth is empty, so zincite's window is one more
    const c = phases({ quartz: major.slice(0, 7), zincite: [[47, 9]] });
    expect(shown(c)).toHaveLength(6);
    expect(said(c)).toBe("The strongest peak in each sixth of the pattern, with at least one for each phase.");
  });

  it("gives a phase hidden under another's peaks a window at its clearest line", () => {
    const c = phases({ quartz: major, zincite: [[18.02, 5], [25.08, 5]] });
    expect(shown(c).filter((s) => s.startsWith("zincite"))).toHaveLength(1);
  });

  it("adds a window where there are more phases than sixths", () => {
    const c = phases(Object.fromEntries("abcdefgh".split("").map((p, k) => [p, [[12 + 7 * k, 100]]])) as any);
    expect(new Set(shown(c).map((s) => s[0])).size).toBe(8);
  });

  it("shows fewer windows than six where there are fewer peaks", () => {
    const c = phases({ quartz: [[12, 100], [30, 50]] });
    for (const how of ["across", "worst", "strongest"] as const) expect(shown(c, how)).toEqual(["quartz 12.00", "quartz 30.00"]);
  });

  it("gives a phase with no line in range no window", () => {
    expect(shown(phases({ quartz: [[12, 100]], zincite: [[80, 100]] }))).toEqual(["quartz 12.00"]);
  });

  it("counts overlapped peaks once", () => {
    const c = phases({ quartz: [[20, 100], [40, 80]], zincite: [[20.02, 60], [50, 30]] });
    expect(peakList(c)).toHaveLength(3);
    expect(shown(c, "strongest")).toHaveLength(3);
    // a neighbour above half height does not widen the window
    const pair = peakList(phases({ quartz: [[15, 30], [20, 30], [30, 30], [40, 100], [40.12, 90], [50, 30], [60, 50]] }));
    expect(Math.max(...pair.map((p) => p.fwhm))).toBeLessThan(0.15);
  });

  it("frames a broad peak whole among sharp ones", () => {
    const sharp = Array.from({ length: 11 }, (_, i): [number, number] => [14 + 5 * i, 300]);
    const peaks = peakList(phases({ quartz: sharp, nano: [[36.5, 100]] }, { broad: "nano" }));
    expect(peaks.find((p) => p.phase === "nano")!.fwhm).toBeCloseTo(1.2, 1);
    for (const p of peaks) if (p.phase === "quartz") expect(p.fwhm).toBeLessThan(0.15);
    // a weak sharp peak on the broad one's flank keeps a sharp one's width
    const on = peakList(phases({ quartz: [...sharp, [36.9, 15]], nano: [[36.5, 100]] }, { broad: "nano" }));
    expect(on.find((p) => p.center === 36.9)!.fwhm).toBeLessThan(0.15);
  });

  it("names a shared peak after the phase whose own peaks are tallest", () => {
    // zincite's tick is the nearer one at 60°, and its own line is at 31°
    const c = phases({ quartz: [[20, 900], [59.97, 400]], zincite: [[31, 20], [60, 1]] });
    expect(peakList(c).map((p) => p.phase)).toEqual(["quartz", "zincite", "quartz"]);
    expect(shown(c)).toContain("zincite 31.00");
  });

  it("never takes a Kα2 line for a peak of its own", () => {
    // resolved at every angle but the first, and strongest as an image over
    // the weak peak at 65.2°
    const c = phases({ quartz: [[12, 100], [35, 60], [50, 400], [65, 900], [65.2, 5]] }, { ka2: true, w: 0.05 });
    expect(peakList(c).map((p) => p.center)).not.toContain(c.header.ticks.quartz[7]);
    for (const p of peakList(c)) expect([12, 35, 50, 65, 65.2]).toContain(p.center);
    // nor under a minor phase's reflection that falls on it
    const image = c.header.ticks.quartz[7];
    const mix = phases({ quartz: [[50, 400], [65, 900]], zincite: [[31, 20], [image + 0.01, 1]] }, { ka2: true, w: 0.05 });
    expect(peakList(mix).map((p) => `${p.phase} ${p.center}`)).toEqual(["zincite 31", "quartz 50", "quartz 65"]);
  });

  it("reads the primary line off every phase's reflections, so one tall peak on an image cannot move it", () => {
    // the tallest peak stands on zincite's 31° Kα2 image, and zincite has two lines
    const at = phases({ quartz: [[31, 1]] }, { ka2: true }).header.ticks.quartz[1];
    const c = phases({ quartz: [[at, 5000], [50, 200]], zincite: [[31, 20], [40, 30]] }, { ka2: true, w: 0.04 });
    expect(shown(c)).toContain("zincite 40.00");
    for (const p of peakList(c)) expect([31, at, 40, 50]).toContain(p.center);
  });

  it("keeps a reflection that stands on another's Kα2 image", () => {
    const image = phases({ quartz: [[50, 1]] }, { ka2: true }).header.ticks.quartz[1];
    // the image is the nearer tick to the top's channel, and the peak is the reflection's
    const c = phases({ quartz: [[20, 500], [30, 400], [50, 100], [image + 0.0015, 900]] }, { ka2: true, w: 0.05 });
    expect(peakList(c).map((p) => p.center)).toEqual([20, 30, 50, image + 0.0015]);
    expect(shown(c, "strongest")).toContain(`quartz ${(image + 0.0015).toFixed(2)}`);
  });

  it("ranks the worst fitted by the window's share of χ², and the strongest by height", () => {
    const c = phases({ quartz: major }, { misfit: [[65, 50], [12, 30]] });
    const peaks = peakList(c), by = [...peaks].sort((a, b) => b.share - a.share);
    expect(by.slice(0, 2).map((p) => p.center)).toEqual([65, 12]);
    expect(by[0].share).toBeGreaterThan(by[1].share);
    expect(peaks.reduce((s, p) => s + p.share, 0)).toBeLessThan(1);
    expect(shown(c, "worst")).toContain("quartz 12.00");
    expect(shown(c, "strongest")).not.toContain("quartz 12.00");
  });

  it("arranges six windows in the room there is, and lets the rows scroll past it", () => {
    expect(arrange(6, 623, 706)).toEqual({ cols: 2, rows: 3 });
    expect(arrange(6, 1200, 500)).toEqual({ cols: 3, rows: 2 });
    expect(arrange(6, 496, 300)).toEqual({ cols: 2, rows: 3 });
    expect(arrange(2, 1200, 500)).toEqual({ cols: 2, rows: 1 });
    expect(arrange(0, 1, 1)).toEqual({ cols: 1, rows: 1 });
  });
});
