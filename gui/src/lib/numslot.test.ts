import { afterEach, describe, expect, it } from "vitest";
import { editText, expWidth, numParts, slotWidth, slotsFor, wantsSci } from "./numslot";
import { numberFormat } from "./prefs.svelte";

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
