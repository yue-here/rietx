import { describe, expect, it } from "vitest";

import { folds } from "./foldline";

// the Background graph's line at the default density: the state, Type and Band
const title = { width: 80 }, type = { width: 276, menu: 106, rank: 1 }, band = { width: 188, menu: 125, rank: 2 };
const at = (room: number, items = [title, type, band]) => folds(items, room, 10);

describe("which choices on a title line fold", () => {
  it("none where all fit, then the lowest rank first, whatever the order drawn", () => {
    expect(at(565)).toEqual([false, false, false]);
    expect(at(564)).toEqual([false, true, false]);
    expect(at(394)).toEqual([false, true, true]);
    expect(at(564, [title, band, type])).toEqual([false, false, true]);
  });
  it("none where the menus save no row, since the second row has the room", () => {
    const more = { width: 150 };
    expect(at(480, [title, type, band, more])).toEqual([false, false, false, false]);
    // and here they save the third
    expect(at(320)).toEqual([false, true, false]);
  });
  it("never one its menu would widen", () => {
    expect(at(300, [title, { width: 50, menu: 300, rank: 1 }, band])).toEqual([false, false, true]);
  });
});
