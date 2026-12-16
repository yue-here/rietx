// Several patterns drawn together as pure functions (WP-2243): the one payload
// the chart ranges and reads, the inks, and what Copy data copies.
import { describe, expect, it } from "vitest";

import { mergedCurves, togetherInk, togetherTable } from "./together";

const line = (name: string, tt: number[], y: number[]) => ({ key: name, name, tt, y, colour: "#000" });

describe("patterns drawn together", () => {
  const a = line("a", [10, 12, 14], [1, 2, 3]), b = line("b", [11, 12], [8, 9]);

  it("hands the chart every point in order of 2θ, with no fit", () => {
    const c = mergedCurves({ header: { fit: true, fitted: true }, arrays: {} }, [a, b]);
    expect([...c.arrays.two_theta]).toEqual([10, 11, 12, 12, 14]);
    expect([...c.arrays.y_obs]).toEqual([1, 8, 2, 9, 3]);
    expect([...c.arrays.kept]).toEqual([0, 1, 2, 3, 4]);
    expect(c.header.fit).toBe(false);
    expect(c.arrays.y_calc).toBeUndefined();
  });

  it("copies the points in view, each with its pattern's name", () => {
    expect(togetherTable([a, b], 11, 12).rows).toEqual([["a", 12, 2], ["b", 11, 8], ["b", 12, 9]]);
  });

  it("steps evenly through the Map's colours, however many patterns", () => {
    for (const dark of [true, false]) {
      for (const n of [2, 3, 5, 17]) {
        const inks = Array.from({ length: n }, (_, k) => togetherInk(k, n, dark));
        expect(new Set(inks).size).toBe(n);
        // the same two ends for any count, and the middle of an odd one
        expect([inks[0], inks[n - 1]]).toEqual([togetherInk(0, 2, dark), togetherInk(1, 2, dark)]);
        if (n % 2) expect(inks[(n - 1) / 2]).toBe(togetherInk(1, 3, dark));
      }
    }
  });
});
