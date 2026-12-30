// The series' Trends rules (WP-2243 task 6): what each value draws, which
// values share a panel, the y span, the walks' gap per panel, the axis and the
// default set. What the canvases paint is `tests/test_gui_series_browser.py`'s.
import { describe, expect, it } from "vitest";

import type { HelpCorpus } from "../lib/help";
import type { SeriesAnswer } from "./seriesresults";
import {
  defaultPlotted, gappedSegment, hasCoordinates, lineRuns, nearestPattern, panelGap, panelsOf, plotGroups, powerOf,
  spanOf, tickText, ticks, trendOf, unitOf, unitText, xValues, type Trend,
} from "./seriestrends";

const entry = (index: number, x: number | null, rwp = 0.05) => ({
  index, label: `T${index}`, x, status: "converged", statistics: { rwp, gof: 1.5 },
  n_iterations: 5, reseeded: false, rwp_warm: null, rung: "warm", rungs_tried: [],
  node_id: null, tree_id: null, diagnostics: [],
});
const traj = (path: string, labels: string[], value: number[], over: Record<string, unknown> = {}) => ({
  path, x: labels.map((_, k) => k), x_label: "T (K)", value, stderr: value.map(() => 0.001),
  labels, backward: null, n_sigma: null, gap_at: null, ...over,
});
const answerOf = (trajectories: any[], xs: Array<number | null> = [100, 200, 300]): SeriesAnswer => ({
  entries: xs.map((x, i) => entry(i, x, 0.05 + 0.01 * i)) as any,
  trajectories: trajectories as any, steps: null, gaps: null, codes: null,
  phaseNames: ["Cu", "CuO"], atomLabels: [[], []],
});
const corpus = { parameters: [
  { title: "Lattice parameter a, b, c", unit: "Å", paths: ["phases.*.cell.a", "phases.*.cell.b", "phases.*.cell.c"] },
  { title: "Phase scale", unit: null, paths: ["phases.*.scale"] },
  { title: "Zero-point shift", unit: "deg 2θ", paths: ["instrument.zero_shift"] },
] } as unknown as HelpCorpus;

const trend = (path: string, unit: string | null, values: number[], group = "phases.0"): Trend => ({
  path, name: path, group, groupTitle: group, unit, n: values.length, count: values.length, gap: null,
  points: values.map((value, index) => ({ index, value, esd: 0.001, back: null })),
});

describe("a value across the series", () => {
  it("reads the fit statistics off the entries, Rwp in percent", () => {
    const t = trendOf(answerOf([]), "rwp", null)!;
    expect(t.points.map((p) => Number(p.value!.toFixed(9)))).toEqual([5, 6, 7]);
    expect([t.name, t.unit, t.groupTitle, t.count, t.n]).toEqual(["Rwp", "%", "Fit", 3, 3]);
    expect(trendOf(answerOf([]), "gof", null)!.unit).toBeNull();
  });

  it("lands a sparse value on its own patterns only (call 22), with its second walk", () => {
    const a = answerOf([traj("phases.1.cell.a", ["T0", "T2"], [4.68, 4.69],
                             { backward: [4.681, 4.692], n_sigma: 3.1 })]);
    const t = trendOf(a, "phases.1.cell.a", corpus)!;
    expect(t.points).toEqual([{ index: 0, value: 4.68, esd: 0.001, back: 4.681 },
                              { index: 2, value: 4.69, esd: 0.001, back: 4.692 }]);
    expect([t.count, t.n, t.unit, t.groupTitle, t.name, t.gap]).toEqual([2, 3, "Å", "CuO", "cell.a", 3.1]);
  });

  it("draws the second walk of a statistic and of a derived curve, on its own patterns", () => {
    const a = answerOf([traj("qpa.CuO", ["T0", "T1"], [11, 40],
                             { backward: [0, null], backward_only: [{ index: 3, value: 55 }], n_sigma: 27.5 })]);
    a.backEntries = [entry(0, 100, 0.21), entry(2, 300, 0.07), entry(3, 400, 0.08)] as any;
    const w = trendOf(a, "qpa.CuO", corpus)!;
    expect(w.points.map((p) => [p.index, p.value, p.back])).toEqual([[0, 11, 0], [1, 40, null], [3, null, 55]]);
    expect(w.gap).toBe(27.5);
    const r = trendOf(a, "rwp", null)!;
    expect(r.points.map((p) => [p.index, p.value === null ? null : Math.round(p.value), p.back && Math.round(p.back)]))
      .toEqual([[0, 5, 21], [1, 6, null], [2, 7, 7], [3, null, 8]]);
    // the count is the first walk's, and no size in esds is made up for it
    expect([r.count, r.n, r.gap]).toEqual([3, 3, null]);
    // the second walk's own pattern has a place on the axis, and the span takes both walks
    expect([...xValues(a, "x")]).toEqual([[0, 100], [1, 200], [2, 300], [3, 400]]);
    expect(spanOf([r])![1]).toBeGreaterThan(21);
  });

  it("matches a label two files share to each in turn", () => {
    const a = answerOf([traj("phases.0.scale", ["T0", "T0"], [1, 2])]);
    a.entries[1] = { ...a.entries[1], label: "T0" };
    expect(trendOf(a, "phases.0.scale", corpus)!.points.map((p) => p.index)).toEqual([0, 1]);
  });

  it("takes each unit from the help corpus's family glob; QPA is percent; others none", () => {
    expect(unitOf("phases.3.cell.c", corpus)).toBe("Å");
    expect(unitOf("instrument.zero_shift", corpus)).toBe("deg 2θ");
    expect(unitOf("phases.0.scale", corpus)).toBeNull();
    expect(unitOf("qpa.CuO", corpus)).toBe("%");
    expect(unitOf("r_bragg.CuO", corpus)).toBe("%");
    expect(unitOf("phases.0.cell.a", null)).toBeNull();
  });

  it("plots Rwp and the first phase's a, b and c by default, as far as the record has them (call 12)", () => {
    const a = answerOf([traj("phases.0.cell.a", ["T0"], [1]), traj("phases.0.cell.c", ["T0"], [1]),
                        traj("phases.1.cell.a", ["T0"], [1])]);
    expect(defaultPlotted(a)).toEqual(["rwp", "phases.0.cell.a", "phases.0.cell.c"]);
  });

  it("offers every value in the menu, the fit first, then each group in the record's order", () => {
    const a = answerOf([traj("phases.1.scale", ["T0"], [1]), traj("instrument.zero_shift", ["T0"], [0]),
                        traj("phases.1.cell.a", ["T0"], [1])]);
    expect(plotGroups(a)).toEqual([
      { key: "#fit", title: "Fit", paths: ["rwp", "gof"] },
      { key: "phases.1", title: "CuO", paths: ["phases.1.scale", "phases.1.cell.a"] },
      { key: "instrument", title: "instrument", paths: ["instrument.zero_shift"] },
    ]);
  });
});

describe("the panels", () => {
  it("puts two values in one panel when group and unit agree and the ranges overlap (call 3)", () => {
    const b = trend("b", "Å", [5.80, 5.81]), c = trend("c", "Å", [5.805, 5.82]);
    const a = trend("a", "Å", [8.2, 8.3]), s = trend("s", null, [1, 2]), s2 = trend("s2", null, [1, 2]);
    const other = trend("b1", "Å", [5.80, 5.81], "phases.1");
    expect(panelsOf([b, a, c, s, s2, other]).map((p) => p.trends.map((t) => t.path)))
      .toEqual([["b", "c"], ["a"], ["s"], ["s2"], ["b1"]]);
  });

  it("holds at most four values in a panel", () => {
    const ts = [0, 1, 2, 3, 4].map((k) => trend(`v${k}`, "Å", [1, 2]));
    expect(panelsOf(ts).map((p) => p.trends.length)).toEqual([4, 1]);
  });

  it("spans the values and their bars, but at most one value-spread past the values (call 23)", () => {
    const t = trend("v", "Å", [1, 2]);
    // short bars: the span is the bars' reach, plus the margin
    t.points[0].esd = 0.1;
    let [lo, hi] = spanOf([t])!;
    expect(lo).toBeCloseTo(0.9 - 1.101 * 0.06, 9);
    expect(hi).toBeCloseTo(2.001 + 1.101 * 0.06, 9);
    // a bar longer than the spread is cut one spread past the values
    t.points[0].esd = 50;
    [lo, hi] = spanOf([t])!;
    expect(lo).toBeCloseTo(0 - 0.18, 9);
    expect(hi).toBeCloseTo(3 + 0.18, 9);
    expect(spanOf([trend("none", null, [])])).toBeNull();
  });

  it("names the largest of the record's walk gaps over a panel's values (call 4)", () => {
    const b = { ...trend("b", "Å", [1]), gap: 1.2 }, c = { ...trend("c", "Å", [1]), gap: 5.8 };
    expect(panelGap({ trends: [b, c], unit: "Å" })).toBe(5.8);
    expect(panelGap({ trends: [trend("a", "Å", [1])], unit: "Å" })).toBeNull();
  });
});

describe("the axes", () => {
  it("reads the coordinate, or the pattern number when a pattern has none (call 21)", () => {
    expect([...xValues(answerOf([]), "x").values()]).toEqual([100, 200, 300]);
    expect([...xValues(answerOf([]), "n").values()]).toEqual([1, 2, 3]);
    const bare = answerOf([], [100, null, 300]);
    expect(hasCoordinates(bare)).toBe(false);
    expect([...xValues(bare, "x").values()]).toEqual([1, 2, 3]);
  });

  it("ticks at 1, 2, 2.5 or 5 times a power of ten, labelled at the step's decimals", () => {
    expect(ticks(0, 1, 4)).toEqual({ values: [0, 0.25, 0.5, 0.75, 1], step: 0.25 });
    expect(tickText(-0.25, 0.25, 0)).toBe("−0.25");
    expect(tickText(3e-7, 1e-7, powerOf(1e-7, 5e-7))).toBe("3");
    expect(unitText(null, -7)).toBe("×10⁻⁷");
    expect(unitText("Å", 0)).toBe("Å");
  });

  it("finds the pattern nearest the pointer within reach", () => {
    const xs = new Map([[0, 100], [1, 200]]);
    expect(nearestPattern(xs, 190)).toBe(1);
    expect(nearestPattern(xs, 150)).toBeNull();
  });

  it("lifts Lines' pen at a pattern the value skips (call 22)", () => {
    const pts = [0, 1, 2, 6, 7].map((index) => ({ index, value: index * 10, esd: null,
                                                  back: index === 7 ? null : index }));
    const order = [0, 1, 2, 3, 4, 5, 6, 7];
    expect(lineRuns(order, pts, (p) => p.value))
      .toEqual([[[0, 0], [1, 10], [2, 20]], [[6, 60], [7, 70]]]);
    // a null second-walk value lifts it too
    expect(lineRuns(order, pts, (p) => p.back)).toEqual([[[0, 0], [1, 1], [2, 2]], [[6, 6]]]);
    // the axis order rules, not the points' order
    expect(lineRuns([7, 6, 2], pts, (p) => p.value)).toEqual([[[7, 70], [6, 60], [2, 20]]]);
  });

  it("stops each Lines segment a gap short of both markers (Q6)", () => {
    // 3-4-5: each end pulled back by its radius plus the 3 px gap
    const seg = gappedSegment(0, 0, 2, 30, 40, 4)!;
    expect(seg[0]).toBeCloseTo(3);
    expect(seg[1]).toBeCloseTo(4);
    expect(seg[2]).toBeCloseTo(30 - 0.6 * 7);
    expect(seg[3]).toBeCloseTo(40 - 0.8 * 7);
    // markers nearer than their two gaps: the gap shrinks to a third of the room
    const near = gappedSegment(0, 0, 2.8, 10, 0, 2.8)!;
    expect(near[0]).toBeCloseTo(2.8 + 4.4 / 3);
    expect(near[2]).toBeCloseTo(10 - 2.8 - 4.4 / 3);
    // markers that touch or overlap stay unjoined
    expect(gappedSegment(0, 0, 2.8, 5.6, 0, 2.8)).toBeNull();
    expect(gappedSegment(0, 0, 2.8, 5, 0, 2.8)).toBeNull();
  });
});
