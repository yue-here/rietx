import { readdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { afterEach, describe, expect, it } from "vitest";
import { drawnU, editText, expWidth, numParts, numText, plainFigures, slotWidth, slotsFor,
         wantsSci } from "./numslot";
import { numberFormat } from "./prefs.svelte";
import { fixFormat, formatParts, rangeText } from "./interactive";
import { formatDelta, formatPercent, formatSide } from "./history";

describe("number slots (WP-2126)", () => {
  it("writes scientific below 0.01 and from 10 000 up, plain between", () => {
    expect(wantsSci(0.0099)).toBe(true);
    expect(wantsSci(0.01)).toBe(false);
    expect(wantsSci(9999)).toBe(false);
    expect(wantsSci(10_000)).toBe(true);
    expect(wantsSci(0)).toBe(false);
  });

  it("splits a value at its point and keeps the esd in the last place", () => {
    expect(numParts(10.25143, 0.00002)).toEqual({ int: "10", frac: "25143", tail: "(2)", exp: null });
    expect(numParts(-0.5, null)).toEqual({ int: "−0", frac: "5", tail: "", exp: null });
    // an esd in the exponent's frame: 1.52(3)×10⁻³
    expect(numParts(0.00152, 0.00003)).toEqual({ int: "1", frac: "52", tail: "(3)", exp: -3 });
    expect(numParts(25000, 300)).toEqual({ int: "2", frac: "50", tail: "(3)", exp: 4 });
  });

  it("writes a swallowing esd in the exponent's frame, since the ×10ⁿ follows it", () => {
    // 0.005 ± 2 is 5 ± 2000 ×10⁻³, never 5 ± 2 ×10⁻³
    expect(numParts(0.005, 2)).toMatchObject({ int: "5", tail: " ±2000", exp: -3 });
    expect(numParts(20000, 30000)).toMatchObject({ int: "2", tail: " ±3", exp: 4 });
  });

  it("renormalises a mantissa that rounds up to ten", () => {
    expect(numParts(0.0099996, 0.0001)).toMatchObject({ int: "1", frac: "00", exp: -2 });
  });

  it("writes plain when asked, as the atom table always is", () => {
    expect(numParts(0.001913, null, false)).toEqual({ int: "0", frac: "001913", tail: "", exp: null });
  });

  it("reserves an exponent slot near a switch point, so crossing it moves nothing", () => {
    const plainNear = slotsFor([{ value: 0.05, esd: null }]);
    const crossed = slotsFor([{ value: 0.005, esd: null }]);
    expect(plainNear.exp).toBe(expWidth(-3));
    expect(crossed.exp).toBe(expWidth(-3));
    // far from both thresholds there is no slot to reserve
    expect(slotsFor([{ value: 9.37, esd: 0.001 }]).exp).toBe(0);
  });

  it("aligns a column on the point: the widest integer and the widest fraction", () => {
    const slots = slotsFor([{ value: 9.371724, esd: 0.00002 }, { value: 120.5, esd: null }]);
    expect(slots).toEqual({ int: 3, frac: 8, exp: 0 });   // "37172(2)" is the widest fraction
    expect(slotWidth(slots)).toBe(12);
  });

  it("opens the editor on the stored value to its last digit, as a spreadsheet does (WP-2223)", () => {
    // drawn as 4.1568(2), edited in full
    expect(numParts(4.15678, 0.0002).frac).toBe("1568");
    expect(editText(4.15678)).toBe("4.15678");
    // a ×10ⁿ cell opens in e-form where JavaScript prints one, plain where it prints plain
    expect(editText(2.7725887222397814e-7)).toBe("2.7725887222397814e-7");
    expect(editText(0.00152)).toBe("0.00152");
    expect(editText(-1234.5)).toBe("-1234.5");
    // the text reads back as the same double, so Enter on it moves nothing
    for (const v of [0.1 + 0.2, 1 / 3, 2.7725887222397814e-7, 9.371724e5, -0.0011090354888959]) {
      expect(Number(editText(v))).toBe(v);
    }
    expect(editText(Infinity)).toBe("");
  });
});

describe("a U^ij in the atom table (WP-2388)", () => {
  it("takes at most a coordinate's width, its round-off written as 0", () => {
    // U₁₃ of an isotropic start on a hexagonal cell is −7.1e-19, not 0
    expect(drawnU(-7.11964e-19, null)).toBe(0);
    expect(Object.is(drawnU(-7.11964e-19, null), 0)).toBe(true);
    expect(drawnU(0.00761926123, null)).toBe(0.007619);
    // plain, as the atom table draws a U: sign and six decimals, no exponent
    const p = numParts(drawnU(-0.00761926123, null), null, false);
    expect([p.int, p.frac, p.exp]).toEqual(["−0", "007619", null]);
  });

  it("keeps a fitted value whole, since its esd sets the last place", () => {
    expect(drawnU(0.00761926123, 0.00031)).toBe(0.00761926123);
    expect(drawnU(0.00761926123, 0)).toBe(0.007619);   // an esd of 0 measures nothing
  });
});

describe("Settings' Numbers choice (Yue, 2026-12-17: \"look into … the number format\")", () => {
  afterEach(() => {
    numberFormat.value = "sci";
  });

  it("is scientific when small or large by default, today's look", () => {
    expect(numberFormat.value).toBe("sci");
    expect(numParts(0.00152, 0.00003).exp).toBe(-3);
  });

  it("writes every slotted number plain under Plain, and reserves no exponent", () => {
    numberFormat.value = "plain";
    expect(wantsSci(0.0099)).toBe(false);
    expect(wantsSci(25_000)).toBe(false);
    expect(numParts(0.00152, 0.00003)).toEqual({ int: "0", frac: "00152", tail: "(3)", exp: null });
    expect(numParts(25000, 300)).toEqual({ int: "25000", frac: "", tail: "(300)", exp: null });
    expect(slotsFor([{ value: 0.05, esd: null }, { value: 0.005, esd: null }]).exp).toBe(0);
  });

  it("spells out a magnitude JavaScript would print in e-form", () => {
    numberFormat.value = "plain";
    expect(numParts(2.7725887e-7, null)).toEqual({ int: "0", frac: "000000277259", tail: "", exp: null });
    expect(numParts(1.23456e21, null)).toEqual(
      { int: "1234560000000000000000", frac: "", tail: "", exp: null });
  });

  it("keeps a tiny value's digits when its esd is past twelve places", () => {
    numberFormat.value = "plain";
    expect(numParts(1.5e-13, 2e-15)).toEqual(
      { int: "0", frac: "000000000000150", tail: "(2)", exp: null });
  });
});

describe("every display of a refined value follows the Numbers choice (WP-2378)", () => {
  afterEach(() => {
    numberFormat.value = "sci";
  });

  it("writes one string as a Parameters slot writes it", () => {
    expect(numText(0.00152, 0.00003)).toBe("1.52(3)×10⁻³");
    expect(numText(4.15692, 0.00002)).toBe("4.15692(2)");
    expect(numText(0.00152, 0.00003, false)).toBe("1.52×10⁻³");
    numberFormat.value = "plain";
    expect(numText(0.00152, 0.00003)).toBe("0.00152(3)");
    expect(plainFigures(1.23456e-7, 3)).toBe("0.000000123");
  });

  it("reaches the Interactive tab's sliders", () => {
    const small = fixFormat(0.0001, 0.0004, 0.00028);
    expect(small.exp).toBe(-4);
    numberFormat.value = "plain";
    const plain = fixFormat(0.0001, 0.0004, 0.00028);
    expect(plain.exp).toBeNull();
    // five significant figures at the range's largest value, as in range
    expect(formatParts(plain, 0.00027726)).toEqual({ int: "0", frac: ".00027726", exp: "" });
    expect(fixFormat(9e4, 2e5, 1.1e5).exp).toBeNull();
    // five figures however small, as a Parameters slot keeps them
    const tiny = fixFormat(1e-13, 4e-13, 2e-13);
    expect(formatParts(tiny, 2.7726e-13)).toEqual({ int: "0", frac: ".00000000000027726", exp: "" });
    // a range end takes the fewest figures that read back as itself
    expect(rangeText(tiny, 4e-13)).toBe("0.0000000000004");
  });

  it("reaches History's comparison", () => {
    const scale = "phases.0.scale";
    expect(formatSide(scale, 1.2345e-7)).toMatch(/e-7$/);
    expect(formatPercent(1, 20)).toMatch(/e\+3%$/);
    numberFormat.value = "plain";
    expect(formatSide(scale, 1.2345e-7)).toBe("0.000000123");
    expect(formatSide(scale, 0.5)).toBe("0.5");
    expect(formatDelta(scale, 2.5e-9)).not.toMatch(/e/);
    expect(formatPercent(1, 20)).toBe("+2000%");
    expect(formatPercent(1, 1e-7)).toBe("+0.00001%");
  });
});

/**
 * Where the page writes a number itself rather than through this module, and
 * why that number is not a refined value (WP-2378: Settings' Numbers choice
 * reached only Parameters, since the sliders and History wrote their own).
 * A file not listed here that writes a number fails, and so does a listed
 * file that writes more than its count. The count may fall.
 */
const OWN_FORMAT: Record<string, [number, string]> = {
  "lib/background.ts": [1, "tick steps"],
  "lib/controls.ts": [2, "an indexing form's prior cell, typed by the person"],
  "lib/gl3d.ts": [1, "a shader constant"],
  "lib/history.ts": [4, "a family's fixed places, asking sciAllowed first"],
  "lib/interactive.ts": [5, "a slider's format, from fixFormat, which asks wantsSci"],
  "lib/model.ts": [3, "atom coordinates, always plain (STYLE.md), and a dialog field's typed text"],
  "lib/paramtree.ts": [2, "a symmetry-fixed angle and a tie's factor, not refined values"],
  "lib/peakpins.ts": [1, "a pinned 2θ inside a key, never shown"],
  "lib/peaks.ts": [7, "peak positions and intensities, a scanned column at fixed places"],
  "lib/plot.ts": [9, "the hover readout's 2θ, d and intensities, not refined values"],
  "lib/recovery.ts": [1, "a date"],
  "lib/report.ts": [1, "the report's predicted Δχ²"],
  "lib/series.ts": [4, "Rwp, and the first GUI's step table"],
  "lib/stream.ts": [1, "the console's event lines, the run's own words"],
  "lib/structure3d.ts": [13, "drawing scales and the 3D readout's atom coordinates, always plain"],
  "lib/wizard.ts": [7, "a pattern file's range and step, and an SVG path"],
  "next/ActionBar.svelte": [2, "Rwp and GoF"],
  "next/agent.ts": [3, "the ends of a 2θ range, and a picked peak's 2θ"],
  "next/Background.svelte": [1, "a background point's 2θ, named for the agent's line"],
  "next/Candidates.svelte": [10, "indexing figures of merit and a candidate's cell volume"],
  "next/formula.ts": [1, "a tie's constant and factors in formula text the server reads back"],
  "next/Frame.svelte": [1, "Rwp in the console"],
  "next/history.ts": [2, "Rwp and GoF"],
  "next/Indexing.svelte": [4, "peak groups' 2θ, χ² and d"],
  "next/Instrument.svelte": [1, "an anode's wavelengths, constants"],
  "next/Params.svelte": [3, "a restraint's suggested target, typed into its box"],
  "next/Pattern.svelte": [5, "Rwp, GoF and a region's 2θ ends"],
  "next/PeakFits.svelte": [7, "2θ ticks and a group's χ²"],
  "next/AngleBox.svelte": [1, "a 2θ that is typed in place"],
  "next/PeakStrip.svelte": [5, "the 2θ under the pointer and the range shown"],
  "next/Peaks.svelte": [6, "Rwp, 2θ ticks and a window's 2θ"],
  "lib/peakstrip.ts": [6, "the 2θ a refused one had to stay within, and a peak's share of χ²"],
  "next/lastrun.ts": [4, "the last run's Rwp, its time and its largest shift in esd"],
  "next/plan.ts": [1, "Rwp"],
  "next/readout.ts": [1, "the hover readout's places"],
  "next/Report.svelte": [27, "the report's statistics and template coefficients"],
  "next/rxplot.mjs": [3, "axis tick labels"],
  "next/Scans.svelte": [1, "a point count"],
  "next/Series.svelte": [7, "a 2θ range, progress, GoF and point counts"],
  "next/seriesfirst.ts": [2, "a 2θ range"],
  "next/SeriesMap.svelte": [9, "2θ ticks, the cut's 2θ, a coordinate and Rwp"],
  "next/seriesmap.ts": [3, "axis ticks and a series coordinate"],
  "next/seriespattern.ts": [1, "Rwp"],
  "next/seriesresults.ts": [2, "Rwp and GoF"],
  "next/seriesrun.ts": [2, "Rwp and a 2θ"],
  "next/seriesstrip.ts": [2, "axis ticks and Rwp"],
  "next/SeriesTrends.svelte": [1, "Rwp"],
  "next/seriestrends.ts": [2, "axis ticks"],
  "next/Structure.svelte": [6, "drawing scales"],
};

/** A number written by hand, or the precision formatter called past this module. */
const WRITES = /\.(toFixed|toPrecision|toExponential|toLocaleString)\(|Intl\.NumberFormat|\bformat(Value|Esd)\(/g;
const SRC = fileURLToPath(new URL("../", import.meta.url));

function sources(dir: string): string[] {
  return readdirSync(`${SRC}${dir}`)
    .filter((f) => /\.(ts|svelte|mjs)$/.test(f) && !/\.test\.|^test-/.test(f))
    .map((f) => `${dir}/${f}`);
}

describe("no display writes a refined value past this module (WP-2378)", () => {
  // the module itself, and the precision rule it is built on
  const formatters = new Set(["lib/numslot.ts", "lib/table.ts", "lib/prefs.svelte.ts"]);

  it("lists every file that writes a number itself, with its reason", () => {
    const over: string[] = [];
    for (const file of [...sources("lib"), ...sources("next")]) {
      if (formatters.has(file)) continue;
      const code = readFileSync(`${SRC}${file}`, "utf-8").replace(/^\s*(\/\/|\*).*$/gm, "");
      const n = code.match(WRITES)?.length ?? 0;
      if (n > (OWN_FORMAT[file]?.[0] ?? 0)) over.push(`${file}: ${n}`);
    }
    expect(over, "route a refined value through lib/numslot.ts, or list the file here with why").toEqual([]);
  });

  it("names no file that has gone", () => {
    const all = new Set([...sources("lib"), ...sources("next")]);
    expect(Object.keys(OWN_FORMAT).filter((f) => !all.has(f))).toEqual([]);
  });
});
