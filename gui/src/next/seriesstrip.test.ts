// The series strip's rules (WP-2243 task 8, variant B): its points from the
// trace and the entries, the lead lane's choices, the drawer's lanes, the
// per-pixel binning of a dense series, the keys and the readout. What the
// canvases paint, and a drag, are `tests/test_gui_series_browser.py`'s.
import { describe, expect, it } from "vitest";

import type { Trace } from "../lib/series";
import type { SeriesAnswer } from "./seriesresults";
import {
  axisPositions, columnMarks, columnMax, columnOf, drawerKeys, envelope, keyStep, laneOf, leadChoices,
  positionAt, splitAxis, stripPoints, stripReadout, valueText, worstMark,
} from "./seriesstrip";

const diag = (level: string, code = "X") => ({ level, code, message: "" });
const entry = (index: number, over: Record<string, unknown> = {}) => ({
  index, label: `T${index}`, x: 900 - 10 * index, status: "converged",
  statistics: { rwp: 0.05 + 0.001 * index, gof: 1.1 }, n_iterations: 7, reseeded: false, rwp_warm: null,
  rung: "warm", rungs_tried: [], node_id: null, tree_id: null, diagnostics: [], ...over,
});
const vocabulary = [
  { key: "SERIES_PATTERN_FAILED", mark: "bar", label: "failed", source: "", means: "" },
  { key: "SEQUENTIAL_UNRECOVERED", mark: "cross", label: "unrecovered", source: "", means: "" },
  { key: "SEQUENTIAL_RESEED", mark: "ring", label: "reseeded", source: "", means: "" },
];
// four patterns: the third failed, so the record has no entry for it
const trace: Trace = {
  x_label: "Temperature (K)",
  points: [0, 1, 2, 3].map((i) => ({
    index: i, label: `T${i}`, x: 900 - 10 * i, status: i === 2 ? "failed" : "converged",
    rwp: null, marks: i === 2 ? ["SERIES_PATTERN_FAILED"] : i === 3 ? ["SEQUENTIAL_RESEED"] : [],
    findings: [],
  })),
  largest_steps: { "phases.0.cell.a": { indices: [0, 1], size_esd: -19.9, cold_ratio: null } },
  vocabulary, other_mark: "tick",
};
const answer: SeriesAnswer = {
  entries: [
    entry(0, { rung: "cold", diagnostics: [diag("info")] }),
    entry(1, { diagnostics: [diag("warning"), diag("error", "Y"), diag("info")] }),
    entry(3, { rung: "cold" }),
  ] as any,
  trajectories: [{
    path: "phases.0.cell.a", x: [900, 890, 870], x_label: "Temperature (K)", value: [4.1, 4.2, 4.3],
    stderr: [0.001, 0.001, 0.001], labels: ["T0", "T1", "T3"], backward: null, n_sigma: null, gap_at: null,
  }] as any,
  steps: null, gaps: null, codes: null, phaseNames: ["ABO3"], atomLabels: [[]], trace,
};
const corpus = { parameters: [{ title: "a", unit: "Å", paths: ["phases.*.cell.a"] }] } as any;

describe("the strip's points", () => {
  it("are every pattern the run was given, a failed one included, with its entry's numbers", () => {
    const pts = stripPoints(answer);
    expect(pts.map((p) => p.index)).toEqual([0, 1, 2, 3]);
    expect(pts[2]).toMatchObject({ status: "failed", rwp: null, iterations: null, x: 880 });
    expect(pts[1].rwp).toBeCloseTo(5.1);
  });

  it("count warnings as the Results table does: the warning and error levels", () => {
    expect(stripPoints(answer).map((p) => p.warnings)).toEqual([0, 2, 0, 0]);
  });

  it("fall back to the entries where the payload has no trace", () => {
    const pts = stripPoints({ ...answer, trace: null });
    expect(pts.map((p) => p.index)).toEqual([0, 1, 3]);
  });
});

describe("the lanes", () => {
  const pts = stripPoints(answer);

  it("offer the coordinate, each value Trends plots, and Rwp", () => {
    expect(leadChoices(answer, ["rwp", "phases.0.cell.a"], "Temperature (K)", corpus))
      .toEqual([{ key: "x", label: "Temperature" }, { key: "v:phases.0.cell.a", label: "ABO3 cell.a" },
                { key: "rwp", label: "Rwp" }]);
  });

  it("offer no coordinate where a pattern lacks one", () => {
    const bare = { ...answer, trace: { ...trace, points: trace.points.map((p, i) => ({ ...p, x: i ? p.x : null })) },
                   entries: answer.entries.map((e) => ({ ...e, x: e.index ? e.x : null })) };
    expect(leadChoices(bare, [], "Temperature (K)", corpus).map((c) => c.key)).toEqual(["rwp"]);
  });

  it("read a value on its own patterns and name the path whose step they shade", () => {
    const l = laneOf("v:phases.0.cell.a", answer, pts, "Temperature (K)", corpus)!;
    expect(l.values).toEqual([4.1, 4.2, null, 4.3]);
    expect(l).toMatchObject({ unit: "Å", path: "phases.0.cell.a", kind: "line" });
  });

  it("split the coordinate's name from its unit", () => {
    expect(splitAxis("Cell voltage (V)")).toEqual({ name: "Cell voltage", unit: "V" });
    expect(splitAxis("index")).toEqual({ name: "index", unit: null });
    expect(laneOf("x", answer, pts, "Temperature (K)", corpus)).toMatchObject({ label: "Temperature", unit: "K" });
  });

  it("mark a fit started from the model, as the Results table's column says it", () => {
    expect(laneOf("model", answer, pts, "T", corpus)!.values).toEqual([1, 0, 0, 1]);
    // a run started from the First fit: a cold first pattern started from that fit
    expect(laneOf("model", answer, pts, "T", corpus, true)!.values).toEqual([0, 0, 0, 0]);
  });

  it("give the drawer every other number, the lead left out", () => {
    const choices = [{ key: "x" }, { key: "v:phases.0.cell.a" }, { key: "rwp" }];
    expect(drawerKeys(choices, "x"))
      .toEqual(["v:phases.0.cell.a", "rwp", "gof", "iterations", "model", "warnings", "flags"]);
    expect(drawerKeys(choices, "rwp"))
      .toEqual(["x", "v:phases.0.cell.a", "gof", "iterations", "model", "warnings", "flags"]);
  });
});

describe("a dense series", () => {
  it("lands each pattern in one pixel column", () => {
    expect([0, 1, 9999].map((i) => columnOf(i, 10000, 655))).toEqual([0, 0, 654]);
  });

  it("draws a line lane as each column's lowest to highest value", () => {
    expect(envelope([1, 5, null, 3, 2, null], 2)).toEqual([[1, 5], [2, 3]]);
    expect(envelope([null, null], 2)).toEqual([null, null]);
  });

  it("keeps one flag or count among many patterns in a column", () => {
    const vals = new Array(18).fill(0);
    vals[7] = 1;
    expect(columnMax(vals, 1)).toEqual([1]);
    expect(columnMax([0, 2, 0, 3], 2)).toEqual([2, 3]);
  });

  it("draws a crowded column's worst verdict", () => {
    const pts = stripPoints(answer);
    expect(columnMarks(pts, 1)).toEqual(["SERIES_PATTERN_FAILED"]);
    expect(worstMark(["SEQUENTIAL_RESEED", "SOMETHING_NEW", "SEQUENTIAL_UNRECOVERED"]))
      .toBe("SEQUENTIAL_UNRECOVERED");
    expect(worstMark(["SOMETHING_NEW"])).toBe("SOMETHING_NEW");
  });
});

describe("the pointer and the keys", () => {
  it("find the pattern under the pointer, clamped to the series", () => {
    expect(positionAt(0, 400, 40)).toBe(0);
    expect(positionAt(205, 400, 40)).toBe(20);
    expect(positionAt(900, 400, 40)).toBe(39);
    expect(positionAt(-3, 400, 40)).toBe(0);
  });

  it("step with ← →, a tenth with the Page keys, to the ends with Home and End", () => {
    expect(keyStep("ArrowRight", 3, 40)).toBe(4);
    expect(keyStep("ArrowLeft", 0, 40)).toBe(0);
    expect(keyStep("PageUp", 3, 40)).toBe(7);
    expect(keyStep("End", 3, 40)).toBe(39);
    expect(keyStep("Home", null, 40)).toBe(0);
    expect(keyStep("ArrowRight", null, 40)).toBe(0);
    expect(keyStep("ArrowLeft", null, 40)).toBe(0);
    // ↑ ↓ are the frame's
    expect(keyStep("ArrowUp", 3, 40)).toBeNull();
  });

  it("label the axis at evenly spaced patterns, the ends included", () => {
    expect(axisPositions(40, 6)).toEqual([0, 7, 13, 20, 26, 33, 39]);
    expect(axisPositions(3, 6)).toEqual([0, 1, 2]);
  });

  it("read the pattern, its coordinate, Rwp, warnings and verdict in the status bar", () => {
    const pts = stripPoints(answer);
    const r = stripReadout(pts[2], 4, "Temperature (K)", trace);
    expect(r.items.map((i) => [i.label, i.value])).toEqual([
      ["Pattern", "T2 · 3 of 4"], ["Temperature", "880"], ["Rwp", "—"], ["Warnings", "0"], ["Flagged", "failed"],
    ]);
    expect(valueText(pts[3], 4, "Temperature (K)", trace)).toBe("T3, 4 of 4, Temperature 870, reseeded");
  });
});
