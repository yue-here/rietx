import { describe, expect, it } from "vitest";
import { fanOut, misfit, offPattern, readAngle, RED_FROM, RED_FULL, shareText, typedEnd } from "./peakstrip";

describe("the overview's numbers", () => {
  it("stand over their windows where there is room", () => {
    expect(fanOut([20, 80, 140], 22, 200)).toEqual([20, 80, 140]);
    expect(fanOut([], 22, 200)).toEqual([]);
  });

  it("fan out about the middle of a close group, in the order of their angles", () => {
    expect(fanOut([100, 100, 100], 22, 200)).toEqual([78, 100, 122]);
    // given out of order, as a window that was stepped past another is
    expect(fanOut([101, 99], 22, 200)).toEqual([111, 89]);
    // a group that grows into a neighbour takes it in
    const x = fanOut([90, 95, 100, 125], 22, 300);
    for (let i = 1; i < x.length; i++) expect(x[i] - x[i - 1]).toBeGreaterThanOrEqual(22 - 1e-9);
    expect((x[0] + x[3]) / 2).toBeCloseTo((90 + 95 + 100 + 125) / 4, 9);
  });

  it("stay whole inside the strip, closer together only where it cannot hold them", () => {
    expect(fanOut([0, 3], 22, 200)).toEqual([11, 33]);
    expect(fanOut([200, 199], 22, 200)).toEqual([189, 167]);
    const tight = fanOut([10, 10, 10, 10], 22, 40);
    expect(tight).toEqual([5, 15, 25, 35]);
  });
});

describe("the red band", () => {
  const tt = Float64Array.from({ length: 40 }, (_, i) => i);

  it("marks nothing in a fit within its noise, and is full where one is bad", () => {
    expect([...misfit(tt, tt.map(() => 1), [0, 39], 4)]).toEqual([0, 0, 0, 0]);
    const bad = tt.map((t) => (t < 10 ? Math.sqrt(RED_FULL) : 0));
    expect(misfit(tt, bad, [0, 39], 4)[0]).toBeCloseTo(1, 12);
    const half = tt.map((t) => (t < 10 ? Math.sqrt((RED_FULL + RED_FROM) / 2) : 0));
    expect(misfit(tt, half, [0, 39], 4)[0]).toBeGreaterThan(0.5);
  });

  it("still shows where a poor fit is worst", () => {
    const poor = tt.map((t) => (t < 10 ? 40 : 10));
    const r = misfit(tt, poor, [0, 39], 4);
    expect(r[0]).toBe(1);
    expect(r[2]).toBeLessThan(0.35);
  });

  it("reads the channels in the range alone, and none that is not a number", () => {
    const d = tt.map((t) => (t === 5 ? NaN : t > 20 ? 100 : 0));
    expect([...misfit(tt, d, [0, 19], 2)]).toEqual([0, 0]);
  });
});

it("a share of χ² is written plain, however large or small", () => {
  expect([1, 0.996, 0.123, 0.0996, 0.00974, 0.0004, 0.00001, 0].map(shareText)).toEqual(
    ["100 %", "100 %", "12 %", "10 %", "0.97 %", "0.040 %", "under 0.01 %", "under 0.01 %"]);
});

describe("a typed 2θ", () => {
  it("is read with or without its sign", () => {
    expect([readAngle("28.28°"), readAngle(" 28.28 ° "), readAngle("28,28"), readAngle(""), readAngle("abc")])
      .toEqual([28.28, 28.28, NaN, NaN, NaN]);
  });

  it("is refused where the pattern has none, but for the ends as they are written", () => {
    const ends: [number, number] = [5.004, 149.996];
    expect(offPattern(5, ends)).toBe("");
    expect(offPattern(150, ends)).toBe("");
    expect(offPattern(4.9, ends)).toBe("The pattern runs from 5.00° to 150.00°.");
    expect(offPattern(NaN, ends)).toBe("Type a number of degrees.");
  });

  it("moves one end of the range, and says why where it cannot", () => {
    const all: [number, number] = [5, 150];
    expect(typedEnd("lo", 30, all, all)).toEqual({ view: [30, 150] });
    expect(typedEnd("hi", 60, [30, 150], all)).toEqual({ view: [30, 60] });
    expect(typedEnd("lo", 60, [30, 60], all)).toEqual({ why: "The start must be below 60.00°." });
    expect(typedEnd("hi", 20, [30, 60], all)).toEqual({ why: "The end must be above 30.00°." });
    expect(typedEnd("hi", 200, [30, 60], all)).toEqual({ why: "The pattern runs from 5.00° to 150.00°." });
    // both ends typed back are the whole pattern again
    expect(typedEnd("lo", 5, [30, 150], all)).toEqual({ view: null });
  });
});
