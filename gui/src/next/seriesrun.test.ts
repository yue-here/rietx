// The series workflow's pure helpers (WP-2243): the Patterns step's span,
// order and axis word, and the Run step's fold of the run's own events.
import { describe, expect, it } from "vitest";

import type { SeriesEntry, SeriesPattern } from "../lib/series";
import type { EngineEvent } from "../lib/stream";
import {
  agreementLines, axisParts, axisWord, coordText, emptyProgress, excludedText, fitsDone, fittingText, fold, inOrder, merged,
  pastedColumn, pointPads, rwpText, spanOf,
  startedFrom, withheldLine,
} from "./seriesrun";

const pattern = (x: number | null, lo = 5, hi = 50): SeriesPattern => ({
  upload: `u${x}`, filename: `T${x}.xye`, label: `T${x}`, x, reader: "xye",
  reader_options: {}, n_points: 2000, two_theta_range: [lo, hi], has_sigma: true,
});

let seq = 0;
const ev = (kind: string, data: Record<string, unknown>): EngineEvent =>
  ({ seq: ++seq, kind, t: seq, data });
const stamp = (index: number, pass = "forward", extra: Record<string, unknown> = {}) =>
  ({ series_index: index, series_label: `T${index}`, series_n: 3, series_pass: pass, ...extra });

describe("the Patterns step's helpers", () => {
  it("spans every member's range", () => {
    expect(spanOf([])).toBeNull();
    expect(spanOf([pattern(1, 5, 40), pattern(2, 7, 49.9)])).toEqual([5, 49.9]);
  });

  it("calls a list in order when Sort by would change nothing", () => {
    expect(inOrder([pattern(null), pattern(null)])).toBe(true);
    expect(inOrder([pattern(10), pattern(20), pattern(null)])).toBe(true);
    expect(inOrder([pattern(20), pattern(10)])).toBe(false);
    // a member with no coordinate goes after every one with a coordinate
    expect(inOrder([pattern(null), pattern(10)])).toBe(false);
  });

  it("sorts by the axis's name without its unit", () => {
    expect(axisWord("T (K)")).toBe("T");
    expect(axisWord("  ")).toBe("index");
    // any quantity, its name of several words kept whole (WP-2243 Q11)
    expect(axisWord("Applied load (MN)")).toBe("Applied load");
    expect(axisWord("Cell voltage")).toBe("Cell voltage");
    expect(axisParts("Voltage (V)")).toEqual(["Voltage", "V"]);
    expect(axisParts("Time")).toEqual(["Time", null]);
  });

  it("pastes a column into the rows from the cell down, or refuses it whole", () => {
    expect(pastedColumn("3.1", 5)).toBeNull();
    expect(pastedColumn("3.10\r\n3.25\r\n\r\n4.2\r\n", 4)).toEqual({ values: [3.1, 3.25, null, 4.2] });
    expect(pastedColumn("1\n2\n3", 2)).toEqual(
      { error: "3 values pasted, but 2 rows are left from here. Nothing was changed." });
    expect(pastedColumn("1\n2 V\n3", 3)).toEqual(
      { error: 'Line 2 of the paste, "2 V", is not a number. Nothing was changed.' });
  });

  it("says why a header that states one value fills no coordinate", () => {
    expect(withheldLine(null)).toBeNull();
    expect(withheldLine({ axis: "Temperature (K)", value: 573, files: 6, rows: [1, 2, 3, 4, 5, 6], staged: 6 })).toBe(
      "All 6 files state the same temperature in their headers, 573 K, so the axis stays the pattern number.");
    // three of five files carry the header; "All" would misstate the list
    expect(withheldLine({ axis: "Temperature (K)", value: 573, files: 3, rows: [1, 3, 4], staged: 5 })).toBe(
      "#1, #3, #4 state the same temperature in their headers, 573 K, so the axis stays the pattern number.");
  });
});

describe("the Run step's fold", () => {
  it("takes each walk's fits as they land, the first from the model", () => {
    let p = emptyProgress();
    p = fold(p, ev("fit_start", stamp(0)));
    expect(p.current).toEqual({ index: 0, label: "T0", pass: "forward" });
    expect(p.n).toBe(3);
    p = fold(p, ev("eval", stamp(0)));
    p = fold(p, ev("fit_end", stamp(0, "forward", { rwp: 0.2241, gof: 1.9, status: "converged" })));
    expect(p.current).toBeNull();
    expect(p.last).toEqual({ index: 0, label: "T0", pass: "forward" });
    expect(fittingText(p, 1, "forward", (i) => 300 + 100 * i)).toBe("Fitting T0 at 300, 1 of 3");
    expect(p.fits.forward[0]).toEqual({ rwp: 0.2241, gof: 1.9, status: "converged", rung: "cold" });
    p = fold(p, ev("fit_start", stamp(1)));
    p = fold(p, ev("fit_end", stamp(1, "forward", { rwp: 0.22, gof: 1.8, status: "converged" })));
    expect(p.fits.forward[1].rung).toBe("warm");
    // a restart on the ladder names its rung
    p = fold(p, ev("fit_start", stamp(2)));
    p = fold(p, ev("fit_start", stamp(2, "forward", { series_rung: "warm_staged" })));
    p = fold(p, ev("fit_end", stamp(2, "forward", { rwp: 0.23, gof: 2, status: "converged" })));
    expect(p.fits.forward[2].rung).toBe("warm_staged");
    // the second walk starts from the model again
    p = fold(p, ev("fit_start", stamp(2, "backward")));
    expect(p.passes).toEqual(["forward", "backward"]);
    expect(p.rungs.backward[2]).toBe("cold");
    // the second walk counts its own place in the series, as the Console does
    expect(fittingText(p, 2, "forward", () => null)).toBe("Fitting T2, second walk, 3 of 3");
    expect(fitsDone(p)).toBe(3);
  });

  it("lands a second walk's fit only where the first walk's curves are held", () => {
    // the first walk failed on T1, so the server has no curve for it
    let p = emptyProgress();
    const fit = (i: number, pass: string) => {
      p = fold(p, ev("fit_start", stamp(i, pass)));
      p = fold(p, ev("fit_end", stamp(i, pass, { rwp: 0.2, gof: 2, status: "converged" })));
    };
    fit(0, "forward");
    p = fold(p, ev("fit_start", stamp(1)));
    fit(2, "forward");
    expect(p.landed?.index).toBe(0);
    fit(2, "backward");
    expect(p.landed).toMatchObject({ index: 2, pass: "forward" });
    fit(1, "backward");
    p = fold(p, ev("fit_start", stamp(0, "backward")));
    expect(p.landed).toMatchObject({ index: 2, pass: "backward" });
  });

  it("ignores an event that is not a series pattern's, and a verify refit", () => {
    const p = emptyProgress();
    expect(fold(p, ev("fit_start", {}))).toBe(p);
    expect(fold(p, ev("fit_start", stamp(0, "verify")))).toBe(p);
  });

  it("gives way to the record's entries once the run has ended", () => {
    let p = fold(emptyProgress(), ev("fit_start", stamp(0)));
    const entries = [{ index: 0, statistics: { rwp: 0.25, gof: 2 }, status: "converged",
                       rung: "cold" }] as unknown as SeriesEntry[];
    p = merged(p, entries, "forward");
    expect(p.current).toBeNull();
    expect(p.fits.forward[0].rwp).toBe(0.25);
    expect(merged(p, null, "forward")).toBe(p);
  });

  it("names a coordinate with the unit its axis states", () => {
    expect(coordText(46.97, "Temperature (K)")).toBe("46.97 K");
    expect(coordText(0.25, "Composition")).toBe("0.25");
    const p = fold(emptyProgress(), ev("fit_start", stamp(0)));
    expect(fittingText(p, 1, "forward", () => 300, "Temperature (K)")).toContain("at 300 K");
  });

  it("words the rungs and the Rwp as the tables print them", () => {
    expect(["cold", "warm", "warm_staged", null].map(startedFrom))
      .toEqual(["starting model", "previous", "previous, whole plan", ""]);
    expect(rwpText(0.22414)).toBe("22.41");
    expect(rwpText(null)).toBe("");
  });
});

describe("the check before the run (task 11)", () => {
  it("names each fact the members disagree on, the odd files by their number", () => {
    const lines = agreementLines({
      differs: [
        { what: "range", values: [{ value: [5, 49.9], patterns: [0, 1, 3] },
                                  { value: [5, 50.05], patterns: [2] }] },
        { what: "step", values: [{ value: 0.01, patterns: [0, 1, 2] },
                                 { value: 0.02, patterns: [3] }] },
        { what: "wavelength", values: [{ value: 1.54056, patterns: [0, 1, 2] },
                                       { value: 0.7093, patterns: [3] }] },
      ],
      common_range: [5, 49.9],
    });
    expect(lines).toEqual([
      "2θ range differs: 5–49.9° in 3 files, 5–50.05° in #3. All cover 5–49.9°",
      "Step differs: 0.01° in 3 files, 0.02° in #4",
      "Wavelength differs: 1.54056 Å in 3 files, 0.7093 Å in #4",
    ]);
    expect(agreementLines({ differs: [{ what: "range", values: [
      { value: [5, 10], patterns: [0] }, { value: [20, 30], patterns: [1] }] }],
      common_range: null })).toEqual(["2θ range differs: 5–10° in 1 file, 20–30° in #2. No 2θ is common to all"]);
    expect(agreementLines(null)).toEqual([]);
    expect(agreementLines({ differs: [], common_range: [5, 50] })).toEqual([]);
  });

  it("names the members with nothing to fit first, grouped by why", () => {
    expect(agreementLines({
      differs: [{ what: "step", values: [{ value: 0.01, patterns: [0, 1, 2, 4] },
                                         { value: 0.02, patterns: [3] }] }],
      common_range: [5, 49.9],
      unusable: [{ pattern: 4, why: "counts" }, { pattern: 1, why: "range" },
                 { pattern: 3, why: "range" }],
    })).toEqual([
      "Nothing to fit in #2, #4: fewer than 10 usable channels in the fitted 2θ range",
      "Nothing to fit in #5: every count in the fitted 2θ range is zero",
      "Step differs: 0.01° in 4 files, 0.02° in #4",
    ]);
    expect(agreementLines({ differs: [], common_range: [5, 50], unusable: [] })).toEqual([]);
  });

  it("quotes the project's excluded regions", () => {
    expect(excludedText([[10, 11.25], [30, 30.5]])).toBe("10–11.25°, 30–30.5°");
    expect(excludedText([[30.02, 30.04]])).toBe("30.02–30.04°");
    expect(excludedText([])).toBe("none");
    expect(excludedText(undefined)).toBe("none");
  });
});

describe("a right-aligned column of numbers", () => {
  it("pads each number so the decimal points line up", () => {
    expect(pointPads(["6.778", "46.97", "203", ""])).toEqual([0, 1, 4, 0]);
    expect(pointPads(["300", "400"])).toEqual([0, 0]);
  });
});
