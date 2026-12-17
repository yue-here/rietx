// The window's undo (WP-2214 rows 117 and 236): one history across panels,
// in the order the edits were made.
import { describe, expect, it } from "vitest";

import { WindowUndo, changedKeys } from "./undo";

const yes = () => true;

describe("the window's undo", () => {
  it("takes back state edits and stack edits in the order they were made", () => {
    const u = new WindowUndo();
    u.observe("params", null, 0);                           // the baseline
    u.observe("params", { edits: { a: "1" } }, 10);
    u.edited("plan");
    u.observe("params", { edits: { a: "1", b: "2" } }, 5000);
    expect(u.undo(yes)).toEqual([{ owner: "params", state: { edits: { a: "1" } } }]);
    expect(u.undo(yes)).toEqual([{ owner: "plan" }]);
    expect(u.undo(yes)).toEqual([{ owner: "params", state: null }]);
    expect(u.undo(yes)).toBeNull();
    expect(u.redo(yes)).toEqual([{ owner: "params", state: { edits: { a: "1" } } }]);
    expect(u.redo(yes)).toEqual([{ owner: "plan" }]);
  });

  it("records no step for a state its own undo put back", () => {
    const u = new WindowUndo();
    u.observe("params", null, 0);
    u.observe("params", { edits: { a: "1" } }, 10);
    const [turn] = u.undo(yes)!;
    expect(u.observe("params", turn.state, 20)).toBe(false);
    expect(u.canRedo(yes)).toBe(true);
  });

  it("makes one step of a drag on one key, and two of edits to two keys", () => {
    const u = new WindowUndo();
    u.observe("sliders", null, 0);
    for (const [v, at] of [[1, 10], [2, 30], [3, 60]] as const) u.observe("sliders", { values: { s: v } }, at);
    u.observe("sliders", { values: { s: 3, t: 1 } }, 70);
    expect(u.undo(yes)).toEqual([{ owner: "sliders", state: { values: { s: 3 } } }]);
    expect(u.undo(yes)).toEqual([{ owner: "sliders", state: null }]);
    // the same key again after a pause is a step of its own
    const v = new WindowUndo();
    v.observe("p", { k: 1 }, 0);
    v.observe("p", { k: 2 }, 10);
    v.observe("p", { k: 3 }, 5000);
    expect(v.undo(yes)).toEqual([{ owner: "p", state: { k: 2 } }]);
  });

  it("joins edits made together into one step, put back together", () => {
    const u = new WindowUndo();
    u.observe("params", { edits: { a: "1" } }, 0);
    u.observe("sliders", { values: { s: 1 } }, 0);
    u.edited("plan");
    u.observe("params", null, 100, true);
    u.observe("sliders", null, 100, true);
    expect(u.undo(yes)!.map((t) => t.owner).sort()).toEqual(["params", "plan", "sliders"]);
  });

  it("leaves a step in place while its owner cannot act, and takes the one before", () => {
    const u = new WindowUndo();
    u.observe("params", null, 0);
    u.observe("params", { edits: { a: "1" } }, 10);
    u.edited("peaks");
    const notPeaks = (o: string) => o !== "peaks";
    expect(u.canUndo(notPeaks)).toBe(true);
    expect(u.undo(notPeaks)).toEqual([{ owner: "params", state: null }]);
    expect(u.undo(yes)).toEqual([{ owner: "peaks" }]);
  });

  it("forgets an owner's steps once they are applied, and a step its owner took back", () => {
    const u = new WindowUndo();
    u.observe("params", null, 0);
    u.observe("params", { edits: { a: "1" } }, 10);
    u.edited("peaks");
    u.edited("peaks");
    u.reset("params", null);
    u.dropLatest("peaks");
    expect(u.undo(yes)).toEqual([{ owner: "peaks" }]);
    expect(u.undo(yes)).toBeNull();
    // the reset is the new baseline, so the next edit undoes to it
    u.observe("params", { edits: { b: "2" } }, 20);
    expect(u.undo(yes)).toEqual([{ owner: "params", state: null }]);
  });

  it("records no step when a restored state comes back short, and keeps redo", () => {
    const u = new WindowUndo();
    u.observe("params", null, 0);
    u.observe("params", { edits: { a: "1", gone: "2" } }, 10);
    u.observe("params", { edits: { a: "1" } }, 5000);
    u.undo(yes);
    // the panel dropped the edit on a path its rows no longer have
    u.settle("params", { edits: { a: "1" } });
    expect(u.observe("params", { edits: { a: "1" } }, 5010)).toBe(false);
    expect(u.canRedo(yes)).toBe(true);
    expect(u.undo(yes)).toEqual([{ owner: "params", state: null }]);
  });

  it("records a verb's change with the states either side", () => {
    const u = new WindowUndo();
    u.change("protocol", { regions: [] }, { regions: [[10, 12]] }, 0);
    u.change("protocol", { regions: [] }, { regions: [] }, 0);
    expect(u.undo(yes)).toEqual([{ owner: "protocol", state: { regions: [] } }]);
    expect(u.redo(yes)).toEqual([{ owner: "protocol", state: { regions: [[10, 12]] } }]);
  });

  it("names the keys two states differ in, one level down a draft's maps", () => {
    expect(changedKeys(JSON.stringify({ edits: { a: "1", b: "2" } }),
                       JSON.stringify({ edits: { a: "1", b: "3" }, vary: {} }))).toBe("edits/b");
    expect(changedKeys("null", JSON.stringify({ values: { s: 1 } }))).toBe("values/s");
  });
});
