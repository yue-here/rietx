// @vitest-environment jsdom
// The series strip (WP-2243 task 8, variant B): the lead lane's menu, the
// warnings rug and axis rows, the drawer with every other number, and the
// slider's keys. What the canvases paint, and a drag, are
// `tests/test_gui_series_browser.py`'s.
import { flushSync, mount, unmount } from "svelte";
import { afterEach, describe, expect, it } from "vitest";

import type { SeriesAnswer } from "./seriesresults";
import SeriesStrip from "./SeriesStrip.svelte";
import type { TrendsView } from "./seriestrends";

const entry = (index: number) => ({
  index, label: `T${index}`, x: 900 - 10 * index, status: "converged",
  statistics: { rwp: 0.05, gof: 1.1 }, n_iterations: 7, reseeded: false, rwp_warm: null,
  rung: "warm", rungs_tried: [], node_id: null, tree_id: null, diagnostics: [],
});
const answer: SeriesAnswer = {
  entries: [entry(0), entry(1), entry(3)] as any,
  trajectories: [{
    path: "phases.0.cell.a", x: [900, 890, 870], x_label: "Temperature (K)", value: [4.1, 4.2, 4.3],
    stderr: [0.001, 0.001, 0.001], labels: ["T0", "T1", "T3"], backward: null, n_sigma: null, gap_at: null,
  }] as any,
  steps: null, gaps: null, codes: null, phaseNames: ["ABO3"], atomLabels: [[]],
  trace: {
    x_label: "Temperature (K)",
    points: [0, 1, 2, 3].map((i) => ({
      index: i, label: `T${i}`, x: 900 - 10 * i, status: i === 2 ? "failed" : "converged", rwp: null,
      marks: i === 2 ? ["SERIES_PATTERN_FAILED"] : [], findings: [],
    })),
    largest_steps: {},
    vocabulary: [{ key: "SERIES_PATTERN_FAILED", mark: "bar", label: "failed", source: "", means: "" }],
    other_mark: "tick",
  },
};
const view = (selected: number | null): TrendsView => ({
  answer, plotted: ["rwp", "phases.0.cell.a"], selected, name: "", x: null,
  canPrev: true, canNext: true, axis: "Temperature (K)",
});

let app: Record<string, any> | null = null;
afterEach(() => {
  if (app) unmount(app);
  app = null;
  document.body.innerHTML = "";
});

function show(props: Record<string, unknown>) {
  const target = document.createElement("div");
  document.body.appendChild(target);
  app = mount(SeriesStrip, { target, props });
  flushSync();
  return target;
}

describe("the series strip", () => {
  it("draws the lead lane on the coordinate, the warnings rug and the axis", () => {
    const t = show({ trends: view(1) });
    const labels = [...t.querySelectorAll(".lab")].map((e) => e.textContent!.trim());
    expect(labels).toEqual(["Temperature K", "Warnings", "Temperature"]);
    const slider = t.querySelector("[role=slider]")!;
    expect(slider.getAttribute("aria-valuenow")).toBe("2");
    expect(slider.getAttribute("aria-valuemax")).toBe("4");
    expect(slider.getAttribute("aria-valuetext")).toBe("T1, 2 of 4, Temperature 890");
    expect(t.querySelector(".drawer")).toBeNull();
  });

  it("reads the axis in pattern numbers where Against says so", () => {
    const t = show({ trends: view(1), against: "n" });
    expect(t.querySelector(".axis .lab")!.textContent!.trim()).toBe("Pattern");
  });

  it("switches the lead lane from its menu", () => {
    let lead = "x";
    const t = show({ trends: view(1), get lead() { return lead; }, set lead(v: string) { lead = v; } });
    (t.querySelector("button.menu") as HTMLButtonElement).click();
    flushSync();
    const items = [...document.querySelectorAll("[role=menuitemradio]")].map((e) => e.textContent!.trim());
    expect(items).toEqual(["Temperature", "ABO3 cell.a", "Rwp"]);
    (document.querySelectorAll("[role=menuitemradio]")[2] as HTMLElement).click();
    flushSync();
    expect(lead).toBe("rwp");
  });

  it("switches what every series graph is drawn against from the axis's menu", () => {
    let against: "x" | "n" = "x";
    const t = show({ trends: view(1), get against() { return against; },
                     set against(v: "x" | "n") { against = v; } });
    const button = t.querySelector(".axis button.menu") as HTMLButtonElement;
    expect(button.getAttribute("aria-label")).toBe("Against: Temperature");
    button.click();
    flushSync();
    const items = [...document.querySelectorAll("[role=menuitemradio]")].map((e) => e.textContent!.trim());
    expect(items).toEqual(["Temperature", "Pattern"]);
    (document.querySelectorAll("[role=menuitemradio]")[1] as HTMLElement).click();
    flushSync();
    expect(against).toBe("n");
  });

  it("opens a drawer with every other number and the key to the flags", () => {
    const t = show({ trends: view(1), open: true });
    const lanes = [...t.querySelectorAll(".drawer .lab")].map((e) => e.textContent!.trim());
    expect(lanes).toEqual(["ABO3 cell.a", "Rwp%", "GoF", "Iterations", "Starting model", "Warnings", "Flagged"]);
    expect(t.querySelector(".drawer .key")!.textContent).toContain("failed");
    expect(t.querySelector("button.expand")!.getAttribute("aria-expanded")).toBe("true");
  });

  it("moves the selection with the slider's keys", () => {
    const picked: number[] = [];
    const t = show({ trends: view(1), onselect: (i: number) => picked.push(i) });
    const slider = t.querySelector("[role=slider]")!;
    for (const key of ["ArrowRight", "End", "Home", "ArrowUp"]) {
      slider.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));
    }
    expect(picked).toEqual([2, 3, 0]);
  });

  it("draws nothing before a run has a record", () => {
    const t = show({ trends: null });
    expect(t.querySelector(".strip")).toBeNull();
  });
});
