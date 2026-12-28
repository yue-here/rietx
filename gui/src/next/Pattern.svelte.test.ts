// @vitest-environment jsdom
// The Pattern graph's rows the swap's inventory walk found unbuilt (WP-2378):
// File › Export › Pattern plot saves the figure as drawn (row 36), a chosen
// candidate has its key entry (row 38), ‹ › pan a zoomed view (row 49), the
// empty state offers Refine (row 54), and a hovered candidate's lines reach
// the chart (row 56). What the chart paints is a real browser's question
// (`tests/test_gui_inventory_browser.py`).
import { flushSync, mount, tick, unmount } from "svelte";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../api";

const f64 = (...v: number[]) => Float64Array.from(v);
const CURVES = {
  header: { fit: true, weighted: true, ticks: {}, tick_hkl: {} },
  arrays: {
    two_theta: f64(10, 20, 30), y_obs: f64(1, 2, 3), kept: Int32Array.from([0, 1, 2]),
    fitted: Int32Array.from([0, 1, 2]), y_calc: f64(1, 2, 3), y_background: f64(0, 0, 0),
    delta: f64(0, 0, 0), delta_raw: f64(0, 0, 0), cumulative_chi2: f64(0, 0, 0),
  },
};
const setX = vi.fn();
const updates: any[] = [];
let fetchCurves: () => Promise<unknown> = async () => CURVES;
let chartMade: any = null;
const pane = () => ({ root: { offsetTop: 0 }, bbox: { top: 0, height: 100, width: 100 },
                      over: document.createElement("div"), scales: { x: { min: 10, max: 30 } },
                      valToPos: () => 0, axes: [] });

vi.mock("./pattern", async (original) => ({
  ...(await original<typeof import("./pattern")>()),
  fetchCurves: () => fetchCurves(),
  PatternChart: class {
    fig = { panes: { main: pane(), ticks: pane(), resid: pane() }, setMode() {},
            setX(lo: number, hi: number) {
              setX(lo, hi);
              this.panes.main.scales.x = { min: lo, max: hi };
            },
            reset() {}, setHidden() {}, setResidual() {}, setY() {},
            redraw() {}, chi2Base: () => 0, onCursor: null, onSelect: null };
    opts: any;
    constructor(...a: any[]) { chartMade = this; this.opts = a[3]; }
    setCurves() {}
    update(o: unknown) { updates.push(o); }
    setPreview() {}
    setCompared() {}
    setTogether() {}
    destroy() {}
    retheme() {}
  },
}));

const exportFigure = vi.fn(async () => "saved a PNG");
vi.mock("../lib/exports", () => ({ exportFigure: (...a: unknown[]) => (exportFigure as any)(...a) }));

import Pattern from "./Pattern.svelte";

const RESULT = { statistics: { rwp: 0.0928, gof: 1.66 }, maturity: { immature: false } };
let app: ReturnType<typeof mount> | null = null;

async function frames(n = 3) {
  for (let i = 0; i < n; i++) await new Promise((r) => requestAnimationFrame(() => r(null)));
  flushSync();
}

async function draw(extra: Record<string, unknown> = {}) {
  const props: any = $state({ result: RESULT, plotKey: 0, ...extra });
  app = mount(Pattern, { target: document.body, props });
  await vi.waitFor(() => {
    flushSync();
    if (!document.querySelector(".gtitle b, .empty")) throw new Error("not drawn yet");
  }, { timeout: 15000, interval: 20 });
  await tick();
  await frames();
  return props;
}

afterEach(() => {
  if (app) unmount(app);
  app = null;
  document.body.innerHTML = "";
  setX.mockClear();
  exportFigure.mockClear();
  updates.length = 0;
  fetchCurves = async () => CURVES;
  chartMade = null;
});

describe("File › Export › Pattern plot (row 36)", () => {
  it("saves the figure once per new request, never for one standing at mount", async () => {
    const props = await draw({ pictureAt: { seq: 4 } });
    await frames();
    expect(exportFigure).not.toHaveBeenCalled();
    props.pictureAt = { seq: 5 };
    flushSync();
    await frames();
    expect(exportFigure).toHaveBeenCalledTimes(1);
    expect(exportFigure).toHaveBeenCalledWith("png", chartMade.fig, "pattern");
  });

  it("has its axis titles while the picture is made, and none on screen", async () => {
    const props = await draw({ pictureAt: null });
    const { titled, labels } = chartMade.opts;
    const titles = () => [titled(), labels.y(), labels.resid()];
    let during: unknown[] = [];
    exportFigure.mockImplementationOnce(async () => { during = titles(); return "saved a PNG"; });
    props.pictureAt = { seq: 1 };
    flushSync();
    await frames();
    expect(during).toEqual([true, "intensity (√)", "(obs−calc)/σ"]);
    expect(titles()).toEqual([false, "", ""]);
  });
});

describe("a picture asked of a graph with nothing drawn", () => {
  it("is dropped, never saved unasked when a later run draws the pattern", async () => {
    fetchCurves = async () => { throw new ApiError(409, { error: { code: "NO_RESULT", message: "none" } }); };
    const props = await draw({ pictureAt: null });
    props.pictureAt = { seq: 1 };
    flushSync();
    await frames();
    fetchCurves = async () => CURVES;
    props.plotKey = 1;
    flushSync();
    await vi.waitFor(() => { flushSync(); if (!chartMade) throw new Error("not drawn yet"); },
                     { timeout: 15000, interval: 20 });
    await frames();
    expect(exportFigure).not.toHaveBeenCalled();
  });
});

describe("a chosen candidate's key entry (row 38)", () => {
  const lines = (label: string) => ({ label, two_theta: [12, 18], n_total: 2 });

  it("lists #n after the curves, and its press hides the lines", async () => {
    const props = await draw();
    const labels = () => [...document.querySelectorAll(".legend .key button.gut")]
      .map((b) => b.textContent!.trim());
    expect(labels()).not.toContain("#2");
    props.candidate = lines("#2");
    flushSync();
    await frames();
    expect(labels().at(-1)).toBe("#2");
    const entry = [...document.querySelectorAll<HTMLButtonElement>(".legend .key button.gut")]
      .find((b) => b.textContent!.trim() === "#2")!;
    entry.click();
    flushSync();
    expect(entry.getAttribute("aria-pressed")).toBe("false");
    expect(updates.at(-1).hidden).toContain("candidate");
    // another candidate chosen arrives drawn
    props.candidate = lines("#3");
    flushSync();
    await frames();
    expect(updates.at(-1).hidden).not.toContain("candidate");
  });
});

describe("‹ › while zoomed (row 49)", () => {
  const button = (name: string) =>
    document.querySelector<HTMLButtonElement>(`button.pz[aria-label="${name}"]`)!;

  it("are there only while they can move the view, and pan by half of it", async () => {
    await draw();
    expect(button("Scroll left").disabled).toBe(true);
    expect(button("Scroll right").disabled).toBe(true);
    chartMade.fig.setX(15, 20);
    flushSync();
    await frames();
    expect(button("Scroll left").disabled).toBe(false);
    button("Scroll right").click();
    expect(setX).toHaveBeenLastCalledWith(17.5, 22.5);
    // the pattern's end stops it
    chartMade.fig.setX(26, 29);
    flushSync();
    await frames();
    button("Scroll right").click();
    expect(setX).toHaveBeenLastCalledWith(27, 30);
    flushSync();
    await frames();
    expect(button("Scroll right").disabled).toBe(true);
  });

  // Yue, 2026-12-17: "in line with the tick labels and sit at the left and
  // right edge of the plot … it shouldn't sit outside the plot"
  it("sit inside the plot area's two edges, in line with the tick labels", async () => {
    await draw();
    chartMade.fig.setX(15, 20);
    flushSync();
    await frames();
    // the stub's plot area starts at the host's left and is 100 px wide
    expect(button("Scroll left").style.left).toBe("0px");
    expect(button("Scroll right").style.left).toBe("72px");
    expect(button("Scroll left").style.top).toBe(button("Scroll right").style.top);
  });

  it("blank a tick label only under a shown button", async () => {
    const { panCovered } = await import("./pattern");
    const at = [3, 20, 50, 85, 97];
    const chars = [2, 2, 2, 2, 2];
    expect(panCovered(at, chars, 100, { left: true, right: true }, 28, 6.6))
      .toEqual([true, true, false, true, true]);
    expect(panCovered(at, chars, 100, { left: false, right: true }, 28, 6.6))
      .toEqual([false, false, false, true, true]);
    expect(panCovered(at, chars, 100, { left: false, right: false }, 28, 6.6).some(Boolean)).toBe(false);
  });
});

describe("the empty state (row 54)", () => {
  it("offers Run plan in its one line", async () => {
    fetchCurves = async () => { throw new ApiError(409, { error: { code: "NO_RESULT", message: "none" } }); };
    const onrefine = vi.fn();
    await draw({ onrefine });
    const refine = [...document.querySelectorAll<HTMLButtonElement>(".empty button")]
      .find((b) => b.textContent === "Run plan")!;
    expect(refine.disabled).toBe(false);
    refine.click();
    expect(onrefine).toHaveBeenCalledTimes(1);
  });

  it("offers none for a series member, and none while refining is refused", async () => {
    fetchCurves = async () => { throw new ApiError(409, { error: { code: "NO_RESULT", message: "none" } }); };
    const props = await draw({ onrefine: () => {}, refineDisabled: true });
    expect(document.querySelector<HTMLButtonElement>(".empty button")!.disabled).toBe(true);
    props.source = { key: "m", load: async () => { throw new ApiError(409, { error: { code: "NO_RESULT" } }); } };
    flushSync();
    await vi.waitFor(() => { flushSync(); if (document.querySelector(".empty button")) throw new Error("still offered"); });
  });
});

describe("a hovered candidate (row 56)", () => {
  it("reaches the chart beside the chosen one", async () => {
    const props = await draw({ candidate: { label: "#1", two_theta: [12], n_total: 1 } });
    props.candidateHover = { label: "#2", two_theta: [14, 16], n_total: 2 };
    flushSync();
    expect(updates.at(-1)).toMatchObject({ candidate: { label: "#1" }, hovered: { label: "#2" } });
    props.candidateHover = null;
    flushSync();
    expect(updates.at(-1).hovered).toBeNull();
  });
});

describe("the channels a bar counts", () => {
  it("counts each once, whatever the last fit kept and the next one leaves out", async () => {
    const { windowOf } = await import("./pattern");
    const { channelsIn } = await import("../lib/plot");
    const after = (kept: number[]) => windowOf({ header: CURVES.header,
      arrays: { ...CURVES.arrays, kept: Int32Array.from(kept) } } as any);
    // 20 left out since the fit: on the fitted arm and on the masked one
    expect(channelsIn(after([0, 2]), 20, 30)).toBe(2);
    expect(after([0, 2]).channels).toHaveLength(3);
    // a region deleted since a fit without 20: on neither arm
    const back = windowOf({ header: CURVES.header, arrays: { ...CURVES.arrays,
      fitted: Int32Array.from([0, 2]) } } as any);
    expect(channelsIn(back, 10, 30)).toBe(3);
    expect(channelsIn(null, 10, 30)).toBe(0);
  });
});
