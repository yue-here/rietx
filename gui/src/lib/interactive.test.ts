import { describe, expect, it } from "vitest";

import {
  buildSliders, channelIndex, defaults, fixFormat, formatParts, labSource, parseTyped,
  plainText, posFrac, PreviewQueue, rangeText, readNumber, roundRange, STEPS, valueAt,
} from "./interactive";
import { editText } from "./numslot";

const CTX = { fwhm: 0.1, thetaMaxDeg: 60 };
const OPEN: [number, number] = [-Infinity, Infinity];

function row(path: string, value: number, extra: Record<string, unknown> = {}): any {
  return { path, value, vary: false, lo: -Infinity, hi: Infinity, tie: null, locked: false,
           held: false, esd: null, mode_fixed: false, needs_held_cell: false,
           refinable: true, held_because: "", help_key: null, ...extra };
}

describe("the range a slider opens on (WP-2128)", () => {
  it("halves and doubles a scale on a logarithmic track", () => {
    expect(defaults("scale", 3, [0, Infinity], CTX)).toEqual({ lo: 1.5, hi: 6, track: "log" });
  });

  it("moves a zero shift two peak widths either way", () => {
    const r = defaults("zero", 0.01, OPEN, CTX);
    expect(r.lo).toBeCloseTo(-0.19, 12);
    expect(r.hi).toBeCloseTo(0.21, 12);
    expect(r.track).toBe("lin");
  });

  it("gives a cell length the change that moves the last peak two widths", () => {
    // Δ2θ = 2 tanθ · Δd/d, so 2 × 0.1° at θ = 60° is this share of a
    const share = (0.2 * Math.PI / 180) / (2 * Math.tan(Math.PI / 3));
    const r = defaults("cell", 10, OPEN, CTX);
    expect(r.hi / 10 - 1).toBeCloseTo(share, 12);
    expect(1 - r.lo / 10).toBeCloseTo(share, 12);
  });

  it("scales a width term by its own power of the peak width", () => {
    // U, V, W are deg², so half to double the width is a quarter to four times
    expect(defaults("gauss", 0.01, [0, Infinity], CTX)).toEqual({ lo: 0.0025, hi: 0.04, track: "log" });
    expect(defaults("lor", 0.02, [0, Infinity], CTX)).toEqual({ lo: 0.01, hi: 0.04, track: "log" });
  });

  it("opens a width term at zero on a linear track a width's worth wide", () => {
    const r = defaults("lor", 0, [0, Infinity], CTX);
    expect(r).toEqual({ lo: 0, hi: 0.1, track: "lin" });
  });

  it("stays inside the row's bounds, and turns linear where a log track would reach zero", () => {
    const r = defaults("zero", 0, [-0.05, 0.05], CTX);
    expect([r.lo, r.hi]).toEqual([-0.05, 0.05]);
    const s = defaults("scale", 0, [0, Infinity], CTX);
    expect(s.track).toBe("lin");
  });
});

describe("the range under a laboratory source (WP-2378)", () => {
  const LAB = { ...CTX, lab: true };

  it("opens a width term on help.py's typical range, however small the last fit", () => {
    // ×¼ to ×4 of U = 0.0011 moved the fluorapatite peak at 31.9° by 3 % of its height
    expect(defaults("gauss", 0.0011, [-Infinity, Infinity], LAB, "instrument.profile.u"))
      .toEqual({ lo: 0, hi: 0.05, track: "lin" });
    expect(defaults("lor", 0.001, [0, 180], LAB, "instrument.profile.x"))
      .toEqual({ lo: 0.001, hi: 0.05, track: "lin" });
    expect(defaults("lor", 0.02, [0, Infinity], LAB, "phases.1.lor_size"))
      .toEqual({ lo: 0, hi: 0.3, track: "lin" });
  });

  it("widens the typical range to take in a last fit outside it", () => {
    const r = defaults("disp", 0.0693, OPEN, LAB, "instrument.geometry.sample_displacement");
    expect([r.lo, r.hi]).toEqual([-0.05, 0.0693]);
  });

  it("moves a cell length by help.py's 1000 ppm either way", () => {
    const r = defaults("cell", 10, OPEN, LAB, "phases.0.cell.a");
    expect(r.lo).toBeCloseTo(9.99, 12);
    expect(r.hi).toBeCloseTo(10.01, 12);
  });

  it("keeps the measured ranges for a scale, and for every family off a laboratory source", () => {
    expect(defaults("scale", 3, [0, Infinity], LAB, "phases.0.scale")).toEqual({ lo: 1.5, hi: 6, track: "log" });
    expect(defaults("gauss", 0.01, [0, Infinity], CTX, "instrument.profile.u"))
      .toEqual({ lo: 0.0025, hi: 0.04, track: "log" });
  });

  it("calls a source laboratory when its lines, in order, are an anode's", () => {
    const cu = [1.5405929, 1.5444274];
    const match = (w: number[]) => w.length === cu.length && w.every((x, i) => Math.abs(x - cu[i]) < 2e-4);
    const lines = [row("instrument.source.lines.1.wavelength", 1.5443),
                   row("instrument.source.lines.0.wavelength", 1.5405), row("instrument.zero_shift", 0)];
    expect(labSource(lines, match)).toBe(true);
    expect(labSource([row("instrument.source.lines.0.wavelength", 0.413909)], match)).toBe(false);
    expect(labSource([row("instrument.zero_shift", 0)], match)).toBe(false);
  });

  it("builds every slider of a laboratory pattern on its typical range", () => {
    const rows = [row("instrument.profile.w", 0.0028, { lo: 1e-8, hi: 32400 }), row("phases.0.gauss_size", 0)];
    const [w, g] = buildSliders(rows, null, LAB);
    expect([w.lo, w.hi, w.track]).toEqual([0.001, 0.02, "lin"]);
    expect([g.lo, g.hi]).toEqual([0, 0.05]);
  });
});

describe("the number's one format", () => {
  it("is fixed by the range, so no drag inside it changes the digits' layout", () => {
    const f = fixFormat(1.5, 6, 3);
    expect(f).toEqual({ exp: null, decimals: 4 });
    // the same four decimals at both ends: nothing shifts while dragging
    expect(formatParts(f, 1.5)).toEqual({ int: "1", frac: ".5000", exp: "" });
    expect(formatParts(f, 5.99999)).toEqual({ int: "6", frac: ".0000", exp: "" });
  });

  it("goes scientific under 0.01 and from 10 000 up, at the last fit's exponent", () => {
    const f = fixFormat(0.0005, 0.008, 0.002);
    expect(f).toEqual({ exp: -3, decimals: 4 });
    expect(formatParts(f, 0.0031)).toEqual({ int: "3", frac: ".1000", exp: "−3" });
    // a range reaching 0.04 is plain, with the decimals five figures need
    expect(fixFormat(0.0025, 0.04, 0.01)).toEqual({ exp: null, decimals: 6 });
    expect(fixFormat(5e3, 2e4, 1e4).exp).toBe(4);
  });

  it("writes a negative value with a typographic minus, and never −0", () => {
    const f = { exp: null, decimals: 3 };
    expect(formatParts(f, -0.0123).int).toBe("−0");
    expect(formatParts(f, -0.00001).int).toBe("0");
  });

  it("types back without slots and refuses what the row cannot hold", () => {
    // the box opens on the stored value to its last digit (WP-2223)
    expect(editText(0.1 + 0.2)).toBe("0.30000000000000004");
    expect(editText(2.7725887222397814e-7)).toBe("2.7725887222397814e-7");
    expect(parseTyped({ bound: [0, 1] }, editText(0.1 + 0.2))).toEqual({ value: 0.1 + 0.2 });
    // the old page's Last fit line keeps its 12 digits
    expect(plainText(0.1 + 0.2)).toBe("0.3");
    expect(parseTyped({ bound: [0, 1] }, "0.25")).toEqual({ value: 0.25 });
    // the three forms the range fields read (WP-2223)
    expect(parseTyped({ bound: [0, 1] }, "1.5×10⁻³")).toEqual({ value: 1.5e-3 });
    expect(parseTyped({ bound: [0, 1] }, "1.5x10^-3")).toEqual({ value: 1.5e-3 });
    expect(parseTyped({ bound: [0, 1] }, "1.5e-3")).toEqual({ value: 1.5e-3 });
    expect(parseTyped({ bound: [0, 1] }, " ")).toEqual({ why: "not a number" });
    expect(parseTyped({ bound: [0, 1] }, "−0.5")).toEqual({ why: "below the lower bound 0" });
    expect(parseTyped({ bound: [0, 1] }, "2")).toEqual({ why: "above the upper bound 1" });
    expect(parseTyped({ bound: [0, 1] }, "x")).toEqual({ why: "not a number" });
  });
});

describe("the range pop-up's From and To (WP-2218)", () => {
  // Caglioti U at the fluorapatite example's last fit, ×¼ to ×4
  const U = 0.0011090354888959;
  const slider = (lo: number, hi: number, ref: number, bound: [number, number] = OPEN,
                  track: "lin" | "log" = "log") => ({ lo, hi, ref, bound, track, ...fixFormat(lo, hi, ref) });

  it("rounds a computed range outward to the value box's digits and power of ten", () => {
    const s = roundRange(slider(U / 4, U * 4, U));
    expect(rangeText(s, s.lo)).toBe("0.2772×10⁻³");
    expect(rangeText(s, s.hi)).toBe("4.4362×10⁻³");
    expect(formatParts(s, U)).toEqual({ int: "1", frac: ".1090", exp: "−3" });
    // a plain slider rounds at its own decimals
    const a = roundRange(slider(9.37123456, 9.38876543, 9.38, OPEN, "lin"));
    expect([rangeText(a, a.lo), rangeText(a, a.hi)]).toEqual(["9.3712", "9.3888"]);
  });

  it("rounds inward at a bound, and keeps a range rounding would spoil", () => {
    const s = roundRange(slider(0.12345678, 0.98765432, 0.5, [0.12345678, 0.98765432], "lin"));
    expect([s.lo, s.hi]).toEqual([0.12346, 0.98765]);
    // a range inside one of the box's digits widens to that digit
    const w = roundRange(slider(1.00001, 1.00002, 1.000015, OPEN, "lin"));
    expect([w.lo, w.hi]).toEqual([1, 1.0001]);
    // a logarithmic track that rounding would start at zero stays as computed
    const t = slider(0.000004, 0.5, 0.1);
    expect(roundRange(t)).toBe(t);
  });

  it("reads back every end it writes, and a typed range to the last digit", () => {
    const s = roundRange(slider(U / 4, U * 4, U));
    for (const v of [s.lo, s.hi]) expect(readNumber(rangeText(s, v))).toBe(v);
    // a range typed with more digits than the box keeps them all
    expect(readNumber(rangeText(s, 0.000123456789))).toBe(0.000123456789);
    expect(readNumber("1.5x10^-3")).toBe(1.5 * 10 ** -3);
    expect(readNumber("−2e-4")).toBe(-2e-4);
    expect(readNumber("0.5×10⁻³")).toBe(0.5 * 10 ** -3);
    expect(readNumber("1×10")).toBeNaN();
    expect(readNumber("")).toBeNaN();
  });
});

describe("the track", () => {
  it("maps the middle of a logarithmic track to the geometric mean", () => {
    const s = { lo: 1, hi: 4, track: "log" as const };
    expect(valueAt(s, 0.5)).toBeCloseTo(2, 12);
    expect(posFrac(s, 2)).toBeCloseTo(0.5, 12);
    // every step of the input lands back on itself
    for (const k of [0, 1, 250, 999, STEPS]) {
      expect(Math.round(posFrac(s, valueAt(s, k / STEPS)) * STEPS)).toBe(k);
    }
  });

  it("clamps a value outside the range to the ends", () => {
    const s = { lo: 0, hi: 1, track: "lin" as const };
    expect(posFrac(s, 2)).toBe(1);
    expect(posFrac(s, -1)).toBe(0);
  });
});

describe("which parameters get a slider", () => {
  it("takes refinable rows of the families, instrument first, and names each group", () => {
    const rows = [
      row("phases.0.cell.a", 9.4), row("phases.0.cell.b", 9.4, { refinable: false }),
      row("phases.0.scale", 2), row("instrument.profile.u", 0.01),
      row("phases.0.atoms.0.biso", 0.5), row("instrument.zero_shift", 0),
    ];
    const s = buildSliders(rows, null, CTX, ["fluorapatite"]);
    expect(s.map((x) => x.path)).toEqual([
      "instrument.profile.u", "instrument.zero_shift", "phases.0.scale", "phases.0.cell.a"]);
    expect(s.at(-1)?.group).toBe("fluorapatite");
    // one corpus entry covers a, b and c, so a cell slider is named by its edge
    expect(s.at(-1)?.name).toBe("Lattice parameter a");
  });

  it("keeps a range the person set across a rebuild, and rebases the rest", () => {
    const first = buildSliders([row("phases.0.scale", 2)], null, CTX);
    const mine = new Map([[first[0].path, { ...first[0], lo: 0.1, hi: 10, custom: true }]]);
    const kept = buildSliders([row("phases.0.scale", 4)], null, CTX, [], mine);
    expect([kept[0].lo, kept[0].hi, kept[0].custom]).toEqual([0.1, 10, true]);
    const rebased = buildSliders([row("phases.0.scale", 4)], null, CTX, [], new Map([[first[0].path, first[0]]]));
    expect([rebased[0].lo, rebased[0].hi]).toEqual([2, 8]);
  });
});

describe("the preview queue", () => {
  function deferred<T>() {
    let resolve!: (v: T) => void;
    const promise = new Promise<T>((r) => (resolve = r));
    return { promise, resolve };
  }

  it("keeps one request in flight and sends only the newest values next", async () => {
    const sent: Record<string, number>[] = [], landed: number[] = [];
    const replies: ReturnType<typeof deferred<number>>[] = [];
    const q = new PreviewQueue<number>(
      (v) => { sent.push(v); const d = deferred<number>(); replies.push(d); return d.promise; },
      (a) => landed.push(a), () => {}, () => 0);
    q.push({ x: 1 });
    q.push({ x: 2 });
    q.push({ x: 3 });
    expect(sent).toEqual([{ x: 1 }]);
    replies[0].resolve(1);
    await Promise.resolve(); await Promise.resolve();
    // the drag's middle value was never sent: the route sets the pace
    expect(sent).toEqual([{ x: 1 }, { x: 3 }]);
    replies[1].resolve(3);
    await Promise.resolve(); await Promise.resolve();
    expect(landed).toEqual([1, 3]);
  });

  it("drops an answer whose values were reverted while it was out", async () => {
    const landed: number[] = [];
    const d = deferred<number>();
    const q = new PreviewQueue<number>(() => d.promise, (a) => landed.push(a), () => {}, () => 0);
    q.push({ x: 1 });
    q.clear();
    d.resolve(1);
    await Promise.resolve(); await Promise.resolve();
    expect(landed).toEqual([]);
  });
});

describe("finding the preview's channels in a decimated payload", () => {
  it("matches equal 2θ and marks what the payload dropped", () => {
    const grid = [10, 10.02, 10.04, 10.06];
    expect([...channelIndex(grid, [10.02, 10.03, 10.06])]).toEqual([1, -1, 3]);
  });
});
