// The workflow menu's data (WP-2204, carried into the rebuild by WP-2215).
import { describe, expect, it } from "vitest";

import { WORKFLOWS, isNotBuilt, menuLabel, panelWidth, stepGraph, workflow } from "./workflows";

describe("the workflows", () => {
  it("are the five of the design round, in its order", () => {
    expect(WORKFLOWS.map((w) => w.name)).toEqual(
      ["Refinement", "Peaks and indexing", "Series", "Structure solution", "Rigid bodies"]);
  });

  it("open the panel wide enough for the candidate table, where the frame has room", () => {
    // 952 px holds the candidate table unscrolled (Yue, 2026-11-23)
    expect(panelWidth("index", 1440, 785, 360)).toBe(952);
    expect(panelWidth("refine", 1440, 785, 360)).toBe(785);
    // a narrower window keeps the graphs their 360 px, never below the default
    expect(panelWidth("index", 1200, 785, 360)).toBe(840);
    expect(panelWidth("index", 1000, 785, 360)).toBe(785);
    expect(panelWidth("index", Infinity, 785, 360)).toBe(952);
  });

  it("open wide enough for the project's atom table, never narrower than the default", () => {
    // fluorapatite at Reading wants 823 px (WP-2378, "panel width")
    expect(panelWidth("refine", 1440, 785, 360, 823)).toBe(823);
    // a table that fits at 785 changes nothing
    expect(panelWidth("refine", 1440, 785, 360, 700)).toBe(785);
    // the graphs keep their floor, and the default holds below it
    expect(panelWidth("refine", 1100, 785, 360, 823)).toBe(785);
    expect(panelWidth("refine", 1170, 785, 360, 823)).toBe(810);
    // a workflow's own width and the table's: the wider
    expect(panelWidth("index", 1440, 785, 360, 823)).toBe(952);
    // the room for refined coordinates, from graphs that can spare it
    expect(panelWidth("refine", 1440, 785, 382, 793, 843)).toBe(843);
    expect(panelWidth("refine", 1280, 785, 382, 793, 843)).toBe(793);
    expect(panelWidth("refine", 1350, 785, 382, 793, 843)).toBe(815);
    expect(panelWidth("index", 1440, 785, 360, 1000)).toBe(1000);
  });

  it("open a series graphs first, and its table with the rest", () => {
    // the Map's 668 px, then the run table between 516 and its whole 745 (WP-2411)
    expect(panelWidth("series", 1228, 785, 382)).toBe(560);
    expect(panelWidth("series", 1512, 785, 382)).toBe(745);
    expect(panelWidth("series", 1150, 785, 382)).toBe(516);
    expect(panelWidth("series", 880, 785, 382)).toBe(498);
    expect(panelWidth("series", Infinity, 785, 382)).toBe(745);
    // no atom table shows here, so its need widens nothing
    expect(panelWidth("series", 1228, 785, 382, 823, 843)).toBe(560);
    // at Reading both do not fit in 1228 px, and the table keeps its least
    expect(panelWidth("series", 1228, 785, 398, 0, 0, "reading")).toBe(546);
    expect(panelWidth("series", 1228, 785, 366, 0, 0, "compact")).toBe(588);
  });

  it("mark every one not built in the rebuilt page, and only those", () => {
    expect(WORKFLOWS.filter((w) => isNotBuilt(w.id)).map((w) => w.id))
      .toEqual(["solve", "rigid"]);
    expect(menuLabel(workflow("series"))).toBe("Series");
    expect(menuLabel(workflow("index"))).toBe("Peaks and indexing");
    expect(menuLabel(workflow("refine"))).toBe("Refinement");
    expect(menuLabel(workflow("solve"))).toBe("Structure solution (not built yet)");
  });

  it("open each peaks-and-indexing step on its graph", () => {
    expect([0, 1, 2, 3].map((i) => stepGraph("index", i)))
      .toEqual(["pattern", "peaks", "pattern", "pattern"]);
    expect(stepGraph("series", 1)).toBeNull();
    for (const i of [0, 1, 2, 3]) expect(workflow("index").graphs).toContain(stepGraph("index", i));
  });

  it("give each workflow with steps words for every step", () => {
    for (const w of WORKFLOWS.filter((w) => w.steps)) {
      expect(w.steps!.length, w.id).toBeGreaterThan(2);
      for (const s of w.steps!) expect(s.name && s.body, `${w.id}: ${s.name}`).toBeTruthy();
    }
  });
});
