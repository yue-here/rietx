// The series workflow's Results step helpers (WP-2243, task 4): the record's
// numbers read in its own order, the values at one pattern, the names.
import { describe, expect, it } from "vitest";

import type { SeriesEntry, Trajectory } from "../lib/series";
import {
  answerOf, countText, failedText, failureAt, failureLines, failureText, gapAt, groupOfPath, largestGap, nameParts, pathName, seriesWarnings, sizedSteps,
  valueGroups, valueTag, warningsOf,
} from "./seriesresults";

const entry = (index: number, rwp: number | null, diagnostics: SeriesEntry["diagnostics"] = []): SeriesEntry => ({
  index, label: `T${index}`, x: 300 + 100 * index, status: "converged",
  statistics: rwp === null ? null : { rwp, gof: 1.5 + index / 10 }, n_iterations: 10,
  reseeded: false, rwp_warm: null, rung: index ? "warm" : "cold", rungs_tried: [],
  node_id: null, tree_id: null, diagnostics,
});

const traj = (path: string, labels: string[], value: number[], stderr: number[]): Trajectory => ({
  path, x: labels.map((_, i) => i), x_label: "T (K)", value, stderr, labels,
  backward: null, n_sigma: null, gap_at: null,
});

const payload = {
  result: {
    entries: [entry(0, 0.0419), entry(1, 0.0434, [
      { level: "warning", code: "BOUND_HIT", message: "a hit its bound" },
      { level: "info", code: "NOTE", message: "an aside" }])],
    steps: [
      { path: "instrument.zero_shift", labels: ["T0", "T1"], indices: [0, 1], step: 0.01,
        size_esd: null, cold_ratio: null },
      { path: "phases.0.cell.a", labels: ["T0", "T1"], indices: [0, 1], step: 0.0021,
        size_esd: 4.26, cold_ratio: null },
    ],
    direction_gaps: [
      { path: "phases.0.atoms.B1.biso", label: "T1", index: 1, forward: 0.5, backward: 0.4,
        gap: 0.1, gap_esd: null, forward_rung: "warm", backward_rung: "warm" },
      { path: "phases.0.cell.a", label: "T1", index: 1, forward: 4.1, backward: 4.1,
        gap: 1e-4, gap_esd: -0.83, forward_rung: "warm", backward_rung: "warm" },
    ],
    code_counts: [
      { code: "BOUND_HIT", path: "phases.0.cell.a", count: 1, n_patterns: 2, level: "warning" },
      { code: "NOTE", path: null, count: 2, n_patterns: 2, level: "info" },
      { code: "FLAT_DIRECTION", path: null, count: 2, n_patterns: 2, level: "warning" },
    ],
    phase_names: ["LaB6"],
    atom_labels: [["La1", "B1"]],
  },
  trajectories: [
    traj("phases.0.cell.a", ["T0", "T1"], [4.15692, 4.15901], [0.00002, 0.00003]),
    traj("phases.0.atoms.B1.biso", ["T1"], [0.41], [0.05]),
    traj("qpa.LaB6", ["T0", "T1"], [100, 100], [0, 0]),
  ],
};

describe("the Results step's helpers", () => {
  const a = answerOf(payload);

  it("takes the record's largest gap and step with a size, in the record's order", () => {
    expect(largestGap(a.gaps)?.path).toBe("phases.0.cell.a");
    expect(sizedSteps(a.steps).map((s) => s.path)).toEqual(["phases.0.cell.a"]);
    expect(largestGap(null)).toBeNull();
  });

  it("prints an agreement index in percent, as Rwp is, on every surface", () => {
    // the record keeps R_Bragg as a fraction and a phase fraction in percent
    const b = answerOf({ ...payload, trajectories: [
      ...payload.trajectories, { ...traj("r_bragg.LaB6", ["T0", "T1"], [0.0787521, 0.05], []),
                                 backward: [0.08, 0.05] }] });
    const row = valueGroups(b, 0).find((g) => g.key === "r_bragg")!;
    expect([row.title, row.rows[0].value]).toEqual(["r_bragg (%)", "7.87521"]);
    expect(b.trajectories.find((t) => t.path === "r_bragg.LaB6")!.backward).toEqual([8, 5]);
    expect(b.trajectories.find((t) => t.path === "qpa.LaB6")!.value).toEqual([100, 100]);
  });

  it("takes the largest sized gap at one pattern, whatever its sign", () => {
    const g = (path: string, index: number, gap_esd: number | null) => ({
      path, label: `T${index}`, index, forward: 1, backward: 1, gap: 0, gap_esd,
      forward_rung: "warm" as const, backward_rung: "warm" as const });
    const gaps = [g("a", 1, 0.8), g("b", 1, -3.1), g("a", 0, null), g("b", 2, 5)];
    expect(gapAt(gaps, 1)).toMatchObject({ path: "b", gap_esd: -3.1 });
    expect(gapAt(gaps, 0)).toBeNull();
    expect(gapAt(gaps, 3)).toBeNull();
    expect(gapAt(null, 1)).toBeNull();
  });

  it("names a path by its phase, its atom and its leaf", () => {
    expect(pathName("phases.0.cell.a", a)).toBe("LaB6 cell.a");
    expect(pathName("phases.0.atoms.B1.biso", a)).toBe("LaB6 B1 biso");
    // the phase is the part a narrow place may cut; the rest says which value
    expect(nameParts("phases.0.atoms.B1.biso", a)).toEqual({ owner: "LaB6", rest: "B1 biso" });
    expect(nameParts("phases.0.cell.a", a)).toEqual({ owner: "LaB6", rest: "cell.a" });
  });

  it("names a path by its phase's number, counted from 1, whatever the name's length", () => {
    const two = { phaseNames: ["x".repeat(300), "CuO"], atomLabels: [["Cu1"], []] };
    expect(valueTag("phases.0.cell.c", two)).toBe("phase 1 cell.c");
    expect(valueTag("phases.1.cell.beta", two)).toBe("phase 2 cell.beta");
    expect(valueTag("phases.0.atoms.Cu1.biso", two)).toBe("phase 1 Cu1 biso");
    expect(valueTag("instrument.profile.v", two)).toBe("instrument profile.v");
    // one phase alone needs no number
    expect(valueTag("phases.0.cell.a", a)).toBe("cell.a");
    expect(pathName("instrument.zero_shift", a)).toBe("instrument zero_shift");
    expect(groupOfPath("qpa.LaB6")).toBe("qpa");
    expect(pathName("qpa.LaB6", a)).toBe("qpa LaB6");
  });

  it("lists every value at the selected pattern, the statistics first, and counts a partial one", () => {
    const groups = valueGroups(a, 0);
    expect(groups.map((g) => g.title)).toEqual(["Fit", "LaB6", "LaB6 B1", "qpa (%)"]);
    expect(groups[0].rows.map((r) => [r.name, r.value])).toEqual([["Rwp (%)", "4.19"], ["GoF", "1.50"]]);
    expect(groups[1].rows[0]).toMatchObject({ name: "cell.a", value: "4.15692", count: 2, n: 2 });
    // refined on one pattern of two, with no point at the first
    expect(groups[2].rows[0]).toMatchObject({ name: "biso", value: "", count: 1, n: 2 });
    expect(valueGroups(a, 1)[2].rows[0].value).toBe("0.41");
  });

  it("counts a pattern's warnings and the series' non-info codes", () => {
    expect(warningsOf(a.entries[1]).map((d) => d.code)).toEqual(["BOUND_HIT"]);
    expect(warningsOf(a.entries[0])).toEqual([]);
    expect(seriesWarnings(a.codes).map((c) => [c.code, countText(c)]))
      .toEqual([["BOUND_HIT", "1 of 2"], ["FLAT_DIRECTION", "every pattern"]]);
  });
});

describe("a weight fraction's second walk", () => {
  it("scales an agreement index's to percent, and names a fraction by its phase's number", () => {
    const t = { ...traj("r_bragg.LaB6", ["T0"], [0.05], []), backward: [0.07, null],
                backward_only: [{ index: 2, value: 0.5 }] };
    const a = answerOf({ result: { phase_names: ["LaB6", "a long phase name"], backward: { entries: [entry(0, 0.2)] } },
                         trajectories: [t] });
    expect(a.trajectories[0].backward!.map((v) => v && Math.round(v))).toEqual([7, null]);
    expect(a.trajectories[0].backward_only).toEqual([{ index: 2, value: 50 }]);
    expect(a.backEntries).toHaveLength(1);
    expect(valueTag("qpa.a long phase name", a)).toBe("phase 2 qpa");
  });
});

describe("a pattern that failed", () => {
  const fail = (index: number, exception: string) => ({ index, label: `T${index}`, exception });

  it("is told from one the run never reached, in either walk", () => {
    const a = answerOf({ result: { entries: [entry(0, 0.05)], failures: [fail(1, "ValueError('every count is zero')")],
                                   backward: { failures: [fail(0, "LinAlgError('SVD did not converge')")] } } });
    expect(failureAt(a.failures, 1)?.label).toBe("T1");
    expect(failureAt(a.failures, 2)).toBeNull();
    expect(failureLines(a, 1)).toEqual(["every count is zero"]);
    expect(failureLines(a, 0)).toEqual(["Second walk: SVD did not converge"]);
    expect(failureLines(a, 2)).toEqual([]);
    // both walks raising one thing on it is one reason
    a.backFailures = a.failures;
    expect(failureLines(a, 1)).toEqual(["every count is zero"]);
    expect([failedText(a.failures), failedText([]), failedText(undefined)]).toEqual([", 1 failed", "", ""]);
  });

  it("gives a sentence without its class, and keeps what says nothing alone", () => {
    expect(failureText(fail(0, `ValueError("the file's range is empty")`))).toBe("the file's range is empty");
    expect(failureText(fail(0, "ValueError('it\\'s \"empty\"')"))).toBe(`it's "empty"`);
    expect(failureText(fail(0, "KeyError('phases')"))).toBe("KeyError('phases')");
    expect(failureText(fail(0, "RuntimeError()"))).toBe("RuntimeError()");
    expect(failureText(fail(0, "OSError(2, 'No such file')"))).toBe("OSError(2, 'No such file')");
  });
});

describe("an answer saved before a path held the atom's label (WP-2140)", () => {
  it("reads the place in the answer's own list, and a label as itself", () => {
    const a = { phaseNames: ["zincite"], atomLabels: [["Zn1", "O1"]] };
    expect(pathName("phases.0.atoms.1.biso", a)).toBe("zincite O1 biso");
    expect(pathName("phases.0.atoms.O1.biso", a)).toBe("zincite O1 biso");
  });
});
