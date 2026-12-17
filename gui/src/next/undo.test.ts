// The window's undo (WP-2214 rows 117 and 236): one history across panels,
// in the order the edits were made.
import { describe, expect, it } from "vitest";

import { HEAD, WindowUndo, changedKeys, editChain, stepBack, stopText } from "./undo";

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

// The maintainer's ruling (c) of 2026-12-17: past the pending edits, ⌘Z checks
// out the parent of an applied edit, ⇧⌘Z the child again, and a run stops it.
const node = (id: string, kind: string, ...parents: string[]) => ({ id, kind, parents });
// root ← fit (a run) ← v1 (a value) ← v2 (a vary flag) ← m (a model edit);
// and a branch at v1: v1 ← s2 (a stage run from it)
const TREE = [node("n0", "root"), node("n1", "stage", "n0"), node("n2", "set_value", "n1"),
              node("n3", "set_vary", "n2"), node("n4", "edit_model", "n3"),
              node("n5", "stage", "n2"), node("n6", "merge", "n4", "n5")];

describe("⌘Z past the pending edits: the history nodes", () => {
  it("takes an applied edit back to its parent, and stops at a run, a merge and the root", () => {
    expect(stepBack(TREE, "n4")).toEqual({ to: "n3" });
    expect(stepBack(TREE, "n3")).toEqual({ to: "n2" });
    expect(stepBack(TREE, "n2")).toEqual({ to: "n1" });
    expect(stepBack(TREE, "n1")).toEqual({ stop: "run" });
    expect(stepBack(TREE, "n5")).toEqual({ stop: "run" });
    expect(stepBack(TREE, "n6")).toEqual({ stop: "merge" });
    expect(stepBack(TREE, "n0")).toBeNull();
    expect(stepBack(TREE, "gone")).toBeNull();
    expect(stopText("run")).toBe("Use History to undo past a refinement run.");
  });

  it("takes a recorded head move back only when it is a chain of applied edits", () => {
    expect(editChain(TREE, "n2", "n4")).toBe(true);   // one Apply, two nodes
    expect(editChain(TREE, "n3", "n4")).toBe(true);
    expect(editChain(TREE, "n0", "n2")).toBe(false);  // a run on the way
    expect(editChain(TREE, "n2", "n5")).toBe(false);  // a run
    expect(editChain(TREE, "n4", "n2")).toBe(false);  // a move back in History
    expect(editChain(TREE, "n5", "n4")).toBe(false);  // a move across a branch
    expect(editChain(TREE, "n4", "n6")).toBe(false);  // a merge
  });

  it("orders head moves with the panels' steps, and carries both nodes", () => {
    const u = new WindowUndo();
    u.edited("plan");
    u.moved("n2", "n4");
    expect(u.undo(yes)).toEqual([{ owner: HEAD, state: { before: "n2", after: "n4" } }]);
    expect(u.redo(yes)).toEqual([{ owner: HEAD, state: { before: "n2", after: "n4" } }]);
    expect(u.undo(yes)).toEqual([{ owner: HEAD, state: { before: "n2", after: "n4" } }]);
    expect(u.undo(yes)).toEqual([{ owner: "plan" }]);
  });

  it("forgets every step behind a run, and redoes a step walked off the tree", () => {
    const u = new WindowUndo();
    u.edited("plan");
    u.moved("n2", "n5");                              // a run
    expect(u.undo(yes)).toEqual([{ owner: HEAD, state: { before: "n2", after: "n5" } }]);
    u.forgetBehind();
    expect(u.canUndo(yes)).toBe(false);               // the plan edit is behind the run
    expect(u.canRedo(yes)).toBe(false);
    u.walked("n3", "n4");
    expect(u.redo(yes)).toEqual([{ owner: HEAD, state: { before: "n3", after: "n4" } }]);
    // a new edit after a step back drops the way forward: a new branch
    u.undo(yes);
    u.edited("plan");
    expect(u.canRedo(yes)).toBe(false);
  });
});
