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

  it("gives four patterns the Trends inks and more the Map's colours, all different", () => {
    const read = (name: string) => ` ${name}`;
    expect([0, 1, 2, 3].map((k) => togetherInk(k, 4, false, read)))
      .toEqual(["--plot-obs", "--plot-peak", "--plot-candidate", "--plot-peakfit"]);
    for (const dark of [true, false]) {
      const inks = Array.from({ length: 12 }, (_, k) => togetherInk(k, 12, dark, read));
      expect(new Set(inks).size).toBe(12);
      expect(inks.every((c) => c.startsWith("rgb("))).toBe(true);
    }
  });
});
