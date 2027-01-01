// @vitest-environment jsdom
// The series workflow's Patterns and Run steps at /next (WP-2243): the list
// with its count and span, a typed coordinate and Sort by sending the whole
// list, Order, the foot's words, and the Run step's table filling from the
// run's own events. Real clicks are `tests/test_gui_layout_browser.py`'s.
import { flushSync, mount, tick, unmount } from "svelte";
import { fromStore, writable } from "svelte/store";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { SeriesPattern, SeriesSetup } from "../lib/series";
import type { EngineEvent, RunState } from "../lib/stream";
import { workflow } from "../lib/workflows";

const pattern = (label: string, x: number | null, lo = 5, hi = 50): SeriesPattern => ({
  upload: `tok-${label}`, filename: `${label}.xye`, label, x, reader: "xye",
  reader_options: {}, n_points: 22003, two_theta_range: [lo, hi], has_sigma: true,
});

let stored: SeriesSetup;
const setupOf = (patterns: SeriesPattern[], over: Partial<SeriesSetup["settings"]> = {}): SeriesSetup => ({
  patterns, n_patterns: patterns.length,
  settings: { carry: ["*"], refit: "single", direction: "forward", x_label: "T (K)", ...over },
  choices: { refit: ["single", "stages"], direction: ["forward", "backward", "both"] },
  carry_help: "", defaults: { carry: ["*"], refit: "single", direction: "forward", x_label: "index" },
  protocol: { mode: "rietveld", plan: "mccusker_default", n_stages: 5 },
  has_x: patterns.some((p) => p.x !== null), sigma_mixed: false, has_result: false, running: false,
});

const series = vi.fn(async () => stored);
const putSeries = vi.fn(async (body: any) => {
  const byToken = new Map(stored.patterns.map((p) => [p.upload, p]));
  const patterns = body.patterns
    ? body.patterns.map((m: any) => ({ ...byToken.get(m.upload)!, x: m.x ?? null }))
    : stored.patterns;
  const { patterns: _p, ...settings } = body;
  return (stored = setupOf(patterns, { ...stored.settings, ...settings }));
});
const seriesResult = vi.fn(async (): Promise<any> => { throw new Error("no series has completed"); });

vi.mock("../api", () => ({
  ApiError: class extends Error {},
  api: {
    series: () => series(),
    putSeries: (b: unknown) => putSeries(b),
    seriesResult: () => seriesResult(),
    seriesPattern: (i: number, of: string) => seriesPattern(i, of),
    uploadFile: vi.fn(),
  },
}));

/** A curves payload whose header says whether it carries a fit. */
const packed = (fitted: boolean) => {
  const head = new TextEncoder().encode(JSON.stringify({ fitted, arrays: [] }));
  const buffer = new ArrayBuffer(4 + head.length);
  new DataView(buffer).setUint32(0, head.length, true);
  new Uint8Array(buffer, 4).set(head);
  return buffer;
};
const seriesPattern = vi.fn(async (_i: number, _of: string) => packed(false));

import Series from "./Series.svelte";
import type { SeriesView } from "./seriespattern";
import type { TrendsView } from "./seriestrends";

const views: (SeriesView | null)[] = [];
const view = () => views[views.length - 1];
const trendViews: (TrendsView | null)[] = [];
const trendsView = () => trendViews[trendViews.length - 1];
const graphs: string[] = [];

let app: any = null;
const steps: number[] = [];
const runs: Array<[Record<string, unknown>, string]> = [];

async function settle() {
  for (let i = 0; i < 12; i++) await tick();
  flushSync();
}

const text = (el: Element | null) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();
const button = (words: string) => [...document.querySelectorAll<HTMLButtonElement>("button")]
  .find((b) => text(b) === words)!;
const cells = (row: number) => [...document.querySelectorAll("table.rows tbody tr")[row]
  .querySelectorAll("td")].map(text);

async function boot(step = 0, run: RunState | null = null) {
  app = mount(Series, { target: document.body, props: {
    step, steps: workflow("series").steps!, busy: run?.state === "running", run,
    onstep: (i: number) => steps.push(i),
    onrun: async (body: Record<string, unknown>, t: string) => { runs.push([body, t]); },
    onview: (v: SeriesView | null) => views.push(v),
    ontrends: (v: TrendsView | null) => trendViews.push(v),
    ongraph: (g: string) => graphs.push(g),
  } });
  await settle();
}

afterEach(() => {
  if (app) unmount(app);
  app = null;
  document.body.innerHTML = "";
  steps.length = 0;
  runs.length = 0;
  views.length = 0;
  vi.clearAllMocks();
});

describe("the Patterns step", () => {
  it("says it has no patterns, and that a run needs two", async () => {
    stored = setupOf([]);
    await boot();
    expect(text(document.querySelector("h3"))).toBe("Patterns");
    expect(text(document.querySelector(".empty"))).toBe("No patterns yet.");
    expect(button("Add files…").disabled).toBe(false);
    expect(text(document.querySelector(".foot .muted"))).toBe("Needs two patterns");
    expect(button("Run series").disabled).toBe(true);
  });

  it("takes no edit and claims no empty list before the server's list is here", async () => {
    let answer: (s: SeriesSetup) => void = () => {};
    series.mockImplementationOnce(() => new Promise((resolve) => { answer = resolve; }));
    await boot();
    expect(button("Add files…").disabled).toBe(true);
    expect(document.querySelector(".empty")).toBeNull();
    answer(setupOf([pattern("a", 1), pattern("b", 2)]));
    await settle();
    expect(document.querySelectorAll("table.rows tbody tr").length).toBe(2);
    expect(button("Add files…").disabled).toBe(false);
  });

  it("lists the files with their count and span, and sorts by the typed coordinate", async () => {
    stored = setupOf([pattern("T300", 300, 5, 49.9), pattern("T100", null, 4.5, 50)]);
    await boot();
    expect(text(document.querySelector("h3"))).toBe("Patterns2 files, 4.5–50.0° 2θ");
    // each file's 2θ range and σ source, as today's page shows them (WP-2214 row 178)
    expect(cells(0)).toEqual(["1", "T300.xye", "", "22,003", "5.0–49.9°", "file", ""]);
    // one member has no coordinate yet, and it is last: nothing to sort
    expect(button("Sort by T").disabled).toBe(true);
    const box = document.querySelectorAll<HTMLInputElement>("input.coord")[1];
    expect(box.getAttribute("aria-label")).toBe("T (K) of T100");
    box.value = "100";
    box.dispatchEvent(new Event("change", { bubbles: true }));
    await settle();
    expect(putSeries).toHaveBeenLastCalledWith({ patterns: [
      { upload: "tok-T300", label: "T300", x: 300 }, { upload: "tok-T100", label: "T100", x: 100 }] });
    button("Sort by T").click();
    await settle();
    expect(putSeries.mock.calls.at(-1)![0].patterns.map((p: any) => p.upload))
      .toEqual(["tok-T100", "tok-T300"]);
    expect(button("Sort by T").disabled).toBe(true);
  });

  it("sends a removal, an order and the carried globs, each as one PUT", async () => {
    stored = setupOf([pattern("a", 1), pattern("b", 2), pattern("c", 3)]);
    await boot();
    expect(text(document.querySelector(".foot .muted"))).toBe("3 patterns, one walk");
    document.querySelector<HTMLButtonElement>('button[aria-label="Remove b"]')!.click();
    await settle();
    expect(putSeries.mock.calls.at(-1)![0].patterns.map((p: any) => p.label)).toEqual(["a", "c"]);
    expect([...document.querySelectorAll(".segmented button")].map(text))
      .toEqual(["First to last", "Last to first", "Both, and compare"]);
    button("Both, and compare").click();
    await settle();
    expect(putSeries.mock.calls.at(-1)![0].direction).toBe("both");
    expect(text(document.querySelector(".foot .muted"))).toBe("2 patterns, two walks");
    const carry = document.querySelector<HTMLInputElement>("input.carry")!;
    carry.value = "phases.*, instrument.background.*";
    carry.dispatchEvent(new Event("change", { bubbles: true }));
    await settle();
    expect(putSeries.mock.calls.at(-1)![0].carry).toEqual(["phases.*", "instrument.background.*"]);
  });

  it("writes a carry glob that matches nothing to the Console, in the run's words (WP-2303)", async () => {
    stored = setupOf([pattern("a", 1), pattern("b", 2)]);
    const said: [string, string][] = [];
    app = mount(Series, { target: document.body, props: {
      step: 0, steps: workflow("series").steps!, busy: false, run: null,
      say: (kind: string, line: string) => said.push([kind, line]),
      onstep: () => {}, onrun: async () => {}, onview: () => {}, ontrends: () => {}, ongraph: () => {},
    } });
    await settle();
    const SAID = "carry moved nothing for 'phases.0.cel.*', which matches no parameter of this model.";
    const first = putSeries.getMockImplementation()!;
    putSeries.mockImplementationOnce(async (body: any) => ({ ...(await first(body)), warnings: [SAID] }));
    const carry = document.querySelector<HTMLInputElement>("input.carry")!;
    carry.value = "phases.0.cel.*";
    carry.dispatchEvent(new Event("change", { bubbles: true }));
    await settle();
    expect(said).toEqual([["output", `warning: ${SAID}`]]);
  });

  it("keeps the reader's words where the server refuses a scan (WP-2432)", async () => {
    stored = setupOf([pattern("a", 1), pattern("b", 2)]);
    await boot();
    putSeries.mockImplementationOnce(async () => {
      throw Object.assign(new Error("two.ras is not a 2θ scan. Choose the powder scan."),
        { details: [{ said: "two.ras: *MEAS_SCAN_AXIS_X is 'Omega'" }] });
    });
    document.querySelector<HTMLButtonElement>('button[aria-label="Remove b"]')!.click();
    await settle();
    const alert = document.querySelector('[role="alert"]')!;
    expect(text(alert.querySelector(".bad"))).toBe("two.ras is not a 2θ scan. Choose the powder scan.");
    expect(text(alert.querySelector("details p"))).toContain("Omega");
  });

  it("ticks what each pattern refines by group, and sends the unticked as held (task 10)", async () => {
    const groups = (held: string[]) => [
      { glob: "phases.0.scale", label: "CuO scale", members: ["scale"] },
      { glob: "phases.0.cell.*", label: "CuO cell", members: ["a", "b", "c", "beta"] },
      { glob: "instrument.background.*", label: "Background", members: ["c0", "c1", "c2"] },
      { glob: "instrument.zero_shift", label: "Zero shift", members: ["zero_shift"] },
      { glob: "instrument.profile.*", label: "Profile", members: ["u", "v", "w"] },
    ].map((g) => ({ ...g, held: held.includes(g.glob) }));
    const held0 = ["instrument.zero_shift", "instrument.profile.*"];
    stored = { ...setupOf([pattern("a", 1), pattern("b", 2)], { held: held0 }), refined: groups(held0) };
    putSeries.mockImplementationOnce(async (body: any) => (stored = {
      ...stored, settings: { ...stored.settings, held: body.held }, refined: groups(body.held) }));
    await boot();
    const rows = [...document.querySelectorAll("table.free tbody tr")];
    expect(rows.map((r) => [...r.children].slice(1).map(text).join(" · "))).toEqual([
      "CuO scale · ", "CuO cell · a b c beta", "Background · 3 terms",
      "Zero shift · ", "Profile · u v w"]);
    const boxes = [...document.querySelectorAll<HTMLInputElement>("table.free input")];
    expect(boxes.map((b) => b.checked)).toEqual([true, true, true, false, false]);
    expect(boxes[3].getAttribute("aria-label")).toBe("Refine Zero shift in each pattern");
    // a click on the row's name ticks it, as on the box
    (rows[3].children[1] as HTMLElement).click();
    await settle();
    expect(putSeries.mock.calls.at(-1)![0].held).toEqual(["instrument.profile.*"]);
    expect([...document.querySelectorAll<HTMLInputElement>("table.free input")][3].checked).toBe(true);
  });

  it("says what the series starts from, and gives a tied group nothing to tick (WP-2430)", async () => {
    stored = { ...setupOf([pattern("OH_00", 6), pattern("OH_04", 16)]),
      refined: [
        { glob: "phases.0.scale", label: "CuCr2O4 scale", members: ["scale"], held: false },
        { glob: "phases.1.scale", label: "CuO scale", members: [], held: false,
          follows: [{ member: "scale", rule: "0.1 × CuCr2O4 scale", sources: ["CuCr2O4 scale"] }] }],
      starts_from: { pattern: "OH_00", rwp: 0.4703, changed: false, ties: 1, variables: 0, fixed: 0 } };
    await boot();
    expect(text(document.querySelector(".starts"))).toMatch(
      /^Starts from\s+your last fit of OH_00, Rwp 47.03 %\s+with 1 tie$/);
    const rows = [...document.querySelectorAll("table.free tbody tr")];
    expect(rows.map((r) => r.querySelectorAll("input").length)).toEqual([1, 0]);
    expect(text(rows[1])).toMatch(/CuO scale\s*= 0.1 × CuCr2O4 scale/);
    (rows[1].children[1] as HTMLElement).click();
    await settle();
    expect(putSeries).not.toHaveBeenCalled();
    // the Python call the Console shows starts from the fit, so it keeps the tie as the run does
    button("Run series").click();
    await settle();
    expect(runs[0][1]).toMatch(/^rx\.refine_sequential\(patterns, p\.refinement, /);
    expect(runs[0][1]).not.toContain("constrain");
  });

  it("builds a second tick on the first while the first is on the wire, and reverts a refused one", async () => {
    const groups = (held: string[]) => [
      { glob: "instrument.zero_shift", label: "Zero shift", members: ["zero_shift"] },
      { glob: "instrument.profile.*", label: "Profile", members: ["u", "v", "w"] },
    ].map((g) => ({ ...g, held: held.includes(g.glob) }));
    const held0 = ["instrument.zero_shift", "instrument.profile.*"];
    stored = { ...setupOf([pattern("a", 1), pattern("b", 2)], { held: held0 }), refined: groups(held0) };
    const answer = async (body: any) => (stored = {
      ...stored, settings: { ...stored.settings, held: body.held }, refined: groups(body.held) });
    putSeries.mockImplementationOnce(answer).mockImplementationOnce(answer);
    await boot();
    const rows = () => [...document.querySelectorAll("table.free tbody tr")];
    // both clicks before either answer lands
    (rows()[0].children[1] as HTMLElement).click();
    (rows()[1].children[1] as HTMLElement).click();
    await settle();
    expect(putSeries.mock.calls.at(-1)![0].held).toEqual([]);
    expect([...document.querySelectorAll<HTMLInputElement>("table.free input")].map((b) => b.checked))
      .toEqual([true, true]);
    // a refused PUT puts the box back to what the server holds
    putSeries.mockImplementationOnce(async () => { throw new Error("refused"); });
    (rows()[0].children[1] as HTMLElement).click();
    await settle();
    expect([...document.querySelectorAll<HTMLInputElement>("table.free input")][0].checked).toBe(true);
  });

  it("pastes a column of coordinates from a cell down in one PUT, or refuses it whole (Q11)", async () => {
    stored = setupOf([pattern("a", null), pattern("b", null), pattern("c", null)], { x_label: "Voltage (V)" });
    await boot();
    const paste = (i: number, data: string) => {
      const ev = Object.assign(new Event("paste", { bubbles: true, cancelable: true }),
                               { clipboardData: { getData: () => data } });
      document.querySelectorAll<HTMLInputElement>("input.coord")[i].dispatchEvent(ev);
      return ev;
    };
    expect(paste(1, "3.1\n3.4\n").defaultPrevented).toBe(true);
    await settle();
    expect(putSeries).toHaveBeenCalledTimes(1);
    expect(putSeries.mock.calls[0][0].patterns.map((p: any) => p.x ?? null)).toEqual([null, 3.1, 3.4]);
    expect(button("Sort by Voltage")).toBeTruthy();
    paste(0, "1\n2\n3\n4");
    await settle();
    expect(putSeries).toHaveBeenCalledTimes(1);
    expect(text(document.querySelector("p.bad"))).toContain("4 values pasted, but 3 rows are left");
    // one line is typing: the cell takes it
    expect(paste(0, "2.9").defaultPrevented).toBe(false);
  });

  it("says why a header stating one value for every file filled no coordinate (Q11)", async () => {
    stored = { ...setupOf([pattern("a", null), pattern("b", null)], { x_label: "index" }),
               header_withheld: { axis: "Temperature (K)", value: 573, files: 2, rows: [1, 2], staged: 2 } };
    await boot();
    expect(text(document.querySelector("p.withheld")))
      .toBe("All 2 files state the same temperature in their headers, 573 K, so the axis stays the pattern number.");
  });

  it("keeps a coordinate typed while an earlier PUT is on the wire", async () => {
    stored = setupOf([pattern("a", null), pattern("b", null), pattern("c", null)]);
    await boot();
    // the first PUT's answer waits until the second edit is typed
    let release!: () => void;
    const held = new Promise<void>((r) => (release = r));
    putSeries.mockImplementationOnce(async (body: any) => {
      await held;
      const byToken = new Map(stored.patterns.map((p) => [p.upload, p]));
      return (stored = setupOf(body.patterns.map((m: any) => ({ ...byToken.get(m.upload)!, x: m.x ?? null })),
                               stored.settings));
    });
    const box = (i: number) => document.querySelectorAll<HTMLInputElement>("input.coord")[i];
    box(0).value = "300";
    box(0).dispatchEvent(new Event("change", { bubbles: true }));
    await settle();
    box(1).value = "400";
    box(1).dispatchEvent(new Event("change", { bubbles: true }));
    await settle();
    release();
    await settle();
    box(2).value = "500";
    box(2).dispatchEvent(new Event("change", { bubbles: true }));
    await settle();
    expect(putSeries.mock.calls.at(-1)![0].patterns.map((p: any) => p.x)).toEqual([300, 400, 500]);
    expect([...document.querySelectorAll<HTMLInputElement>("input.coord")].map((b) => b.value))
      .toEqual(["300", "400", "500"]);
  });

  it("reverts a refused PUT to the list an earlier PUT left on the server", async () => {
    stored = setupOf([pattern("a", null), pattern("b", null)]);
    await boot();
    let release!: () => void;
    const held = new Promise<void>((r) => (release = r));
    const first = putSeries.getMockImplementation()!;
    putSeries.mockImplementationOnce(async (body: any) => { await held; return first(body); });
    putSeries.mockImplementationOnce(async () => { throw new Error("refused"); });
    const box = (i: number) => document.querySelectorAll<HTMLInputElement>("input.coord")[i];
    box(0).value = "300";
    box(0).dispatchEvent(new Event("change", { bubbles: true }));
    await settle();
    box(1).value = "400";
    box(1).dispatchEvent(new Event("change", { bubbles: true }));
    await settle();
    release();
    await settle();
    // the server holds the first edit, so the panel shows it, and says why the second went
    expect(stored.patterns.map((p) => p.x)).toEqual([300, null]);
    expect([...document.querySelectorAll<HTMLInputElement>("input.coord")].map((b) => b.value))
      .toEqual(["300", ""]);
    expect(text(document.querySelector(".bad"))).toBe("refused");
  });

  it("fills First fit, with Run series beside it starting from the model", async () => {
    stored = setupOf([pattern("a", 1), pattern("b", 2)]);
    await boot();
    const first = button("First fit");
    expect(first.closest(".foot")).not.toBeNull();
    expect(first.classList.contains("ghost")).toBe(false);
    expect(button("Run series").classList.contains("ghost")).toBe(true);
    first.click();
    button("Run series").click();
    await settle();
    expect(steps).toEqual([1, 2]);
    expect(runs[0][0]).toEqual({ kind: "series" });
    expect(runs[0][1]).toContain('rx.refine_sequential(patterns, p.refinement, x=[...], x_label="T (K)"');
  });
});

describe("the project's protocol under More settings (Q8)", () => {
  it("quotes the 2θ range and excluded regions, with a link to where they are edited", async () => {
    const refine = vi.fn();
    stored = { ...setupOf([pattern("OH_00", 300), pattern("OH_01", 310)]),
               protocol: { mode: "rietveld", plan: "mccusker_default", n_stages: 5,
                           limits: [10, 80], excluded_regions: [[30.02, 30.04]] } } as SeriesSetup;
    app = mount(Series, { target: document.body, props: {
      step: 0, steps: workflow("series").steps!, onrefine: refine } });
    await settle();
    const more = document.querySelector<HTMLDetailsElement>("details.more")!;
    more.open = true;
    await settle();
    const rows = [...more.querySelectorAll(".field")].map(text);
    expect(rows).toContain("Excluded 30.02–30.04°");
    expect(rows[rows.length - 1]).toBe("Edit in Refinement");
    button("Edit in Refinement").click();
    expect(refine).toHaveBeenCalledOnce();
  });

  it("holds the link while a run is in flight", async () => {
    stored = setupOf([pattern("OH_00", 300), pattern("OH_01", 310)]);
    await boot(0, { state: "running", run: { kind: "fit" } } as RunState);
    expect(button("Edit in Refinement").disabled).toBe(true);
  });
});

describe("the First fit step (task 9)", () => {
  type Fit = NonNullable<NonNullable<SeriesSetup["first_fit"]>["fit"]>;
  const withFirst = (patterns: SeriesPattern[], fit: Partial<Fit> | null, own = true,
                     over: Partial<SeriesSetup["settings"]> = {}): SeriesSetup => {
    const s = setupOf(patterns, over);
    const at = s.settings.direction === "backward" ? patterns.length - 1 : 0;
    return { ...s, first_fit: {
      at, own, phases: ["CuCr2O4", "CuO"], plan: "Standard (profile only)", limits: null,
      fit: fit && { index: at, label: patterns[at].label, x: patterns[at].x, status: "converged",
                    rwp: 0.0841, gof: 1.53, iterations: 98, warnings: 0, stale: null, ...fit } } };
  };

  it("names the walk's first pattern and what it is fitted with, and fits it alone", async () => {
    const refine = vi.fn();
    stored = withFirst([pattern("OH_00", 300), pattern("OH_01", 310)], null);
    app = mount(Series, { target: document.body, props: {
      step: 1, steps: workflow("series").steps!, onrefine: refine,
      onrun: async (body: Record<string, unknown>, t: string) => { runs.push([body, t]); },
      onview: (v: SeriesView | null) => views.push(v) } });
    await settle();
    expect(text(document.querySelector("h3 .nt"))).toBe("OH_00 at 300 K");
    expect([...document.querySelectorAll(".kv dt")].map(text))
      .toEqual(["Model", "Plan", "2θ"]);
    expect([...document.querySelectorAll(".kv dd")].map(text))
      .toEqual(["CuCr2O4 + CuO, Rietveld", "Standard (profile only)", "the whole range"]);
    const fit = button("Fit OH_00");
    expect(fit.classList.contains("ghost")).toBe(false);
    fit.click();
    await settle();
    expect(runs[0][0]).toEqual({ kind: "series_first" });
    expect(runs[0][1]).toBe("first = rx.Refinement(p.refinement.structure, p.refinement.instrument)"
      + '; first.fit(patterns[0], mode="rietveld", plan=p.doc.plan)');
    // the graph draws the pattern being fitted
    expect(view()?.name).toBe("OH_00");
    button("Open in Refinement").click();
    expect(refine).toHaveBeenCalledOnce();
  });

  it("shows the progress while it runs, and the result after", async () => {
    stored = withFirst([pattern("OH_00", 300), pattern("OH_01", 310)], null);
    await boot(1, { state: "running", run: { kind: "series_first", stage_index: 2, n_stages: 5 } } as RunState);
    expect(text(document.querySelector(".status"))).toBe("Fitting OH_00, stage 2 of 5");
    expect(document.querySelector("[role=progressbar]")?.getAttribute("aria-valuenow")).toBe("20");
    expect(button("Fit OH_00").disabled).toBe(true);
    unmount(app);
    document.body.innerHTML = "";
    stored = withFirst([pattern("OH_00", 300), pattern("OH_01", 310)], {});
    await boot(1);
    expect([...document.querySelectorAll(".kv")[1].querySelectorAll("dd")].map(text))
      .toEqual(["8.41 %", "1.53", "98", "none"]);
    // after the fit Run series is the one filled action, and starts from it
    expect(button("Run series").classList.contains("ghost")).toBe(false);
    expect(button("Fit again").classList.contains("ghost")).toBe(true);
    expect(view()?.sub).toBe("at 300 K, 1 of 2, Rwp 8.41 %");
    button("Run series").click();
    await settle();
    expect(runs[0][0]).toEqual({ kind: "series" });
  });

  it("says a fit of another pattern no longer starts the walk", async () => {
    stored = withFirst([pattern("OH_00", 300), pattern("OH_01", 310)], { stale: "pattern", label: "OH_00" },
                       false, { direction: "backward" });
    await boot(1);
    expect(text(document.querySelector("h3 .nt"))).toBe("OH_01 at 310 K");
    expect(text(document.querySelector(".status"))).toBe("The fit is of OH_00; the walk now starts at OH_01.");
    expect(button("Fit OH_01").classList.contains("ghost")).toBe(false);
    // the pattern is not the project's, so Refinement would fit another one
    expect(button("Open in Refinement").disabled).toBe(true);
    unmount(app);
    document.body.innerHTML = "";
    stored = withFirst([pattern("OH_00", 300), pattern("OH_01", 310)], { stale: "model" });
    await boot(1);
    expect(text(document.querySelector(".status"))).toBe("The model has changed since the fit of OH_00.");
  });
});

describe("the Run step", () => {
  const ev = (seq: number, kind: string, index: number, pass: string, data: Record<string, unknown> = {}): EngineEvent =>
    ({ seq, kind, t: seq, data: { series_index: index, series_label: `T${index}`, series_n: 2,
                                   series_pass: pass, ...data } });

  it("says it has not run, with Run series in its foot", async () => {
    stored = setupOf([pattern("a", 1), pattern("b", 2)]);
    await boot(2);
    expect(text(document.querySelector(".empty"))).toBe("Not run yet.");
    expect(button("Run series").closest(".foot")).not.toBeNull();
  });

  it("fills the table as fits land, the pattern being fitted marked, with Stop", async () => {
    stored = setupOf([pattern("T0", 10), pattern("T1", 20)], { direction: "both" });
    await boot(2, { state: "running", run: { kind: "series" } } as RunState);
    app.event(ev(1, "fit_start", 0, "forward"));
    app.event(ev(2, "fit_end", 0, "forward", { rwp: 0.2241, gof: 1.9, status: "converged" }));
    app.event(ev(3, "fit_start", 1, "forward"));
    flushSync();
    // counted per walk, as the Console counts: the pattern's place in the series
    expect(text(document.querySelector(".status"))).toBe("Fitting T1 at 20 K, first walk, 2 of 2");
    expect([...document.querySelectorAll(".rows th")].map(text))
      .toEqual(["#", "Pattern", "T (K)", "Rwp (%)", "2nd Rwp (%)", "Started from", "Largest walk gap (esd)"]);
    expect(cells(0)).toEqual(["1", "T0", "10", "22.41", "", "starting model", "", ""]);
    expect(cells(1)).toEqual(["2", "T1", "20", "…", "", "", "", ""]);
    expect(document.querySelector(".gauge")!.getAttribute("aria-valuenow")).toBe("25");
    expect(button("Stop").title).toBe("Patterns already fitted keep their results");
    // between two fits the line still names the pattern that started last
    app.event(ev(4, "fit_end", 1, "forward", { rwp: 0.2302, gof: 2.0, status: "converged" }));
    flushSync();
    expect(text(document.querySelector(".status"))).toBe("Fitting T1 at 20 K, first walk, 2 of 2");
    // the second walk, backward from the last pattern, prints its Rwp
    app.event(ev(5, "fit_start", 1, "backward"));
    app.event(ev(6, "fit_end", 1, "backward", { rwp: 0.2299, gof: 2.0, status: "converged" }));
    app.event(ev(7, "fit_start", 0, "backward"));
    flushSync();
    expect(text(document.querySelector(".status"))).toBe("Fitting T0 at 10 K, second walk, 1 of 2");
    expect(cells(1)).toEqual(["2", "T1", "20", "23.02", "22.99", "previous", "", ""]);
    expect(cells(0)[4]).toBe("…");
  });

  it("reads no run into the moment before the next one starts (WP-2378)", async () => {
    // Refine was pressed: the page is busy, and `run` is still the last series
    stored = setupOf([pattern("T0", 10), pattern("T1", 20)], {});
    app = mount(Series, { target: document.body, props: {
      step: 2, steps: workflow("series").steps!, busy: true,
      run: { state: "idle", run: { kind: "series" } } as RunState } });
    await settle();
    expect(button("Stop")).toBeUndefined();
    expect(document.querySelector(".gauge")).toBeNull();
  });

  it("names the value with each pattern's largest walk gap (task 3c)", async () => {
    stored = { ...setupOf([pattern("T0", 10), pattern("T1", 20)], { direction: "both" }),
               has_result: true };
    const gap = (path: string, index: number, gap_esd: number | null) => ({
      path, label: `T${index}`, index, forward: 1, backward: 1, gap: 0, gap_esd,
      forward_rung: "warm", backward_rung: "warm" });
    seriesResult.mockImplementationOnce(async () => ({
      result: {
        entries: [0, 1].map((index) => ({
          index, label: `T${index}`, x: 10 * (index + 1), status: "converged",
          statistics: { rwp: 0.0419 + index / 1000, gof: 1.9 }, n_iterations: 8, reseeded: false,
          rwp_warm: null, rung: index ? "warm" : "cold", rungs_tried: [], node_id: null,
          tree_id: null, diagnostics: [] })),
        diagnostics: [], steps: [], code_counts: [], phase_names: ["LaB6"], atom_labels: [[]],
        // the record keeps the second walk whole, so a page opened after the
        // run prints its Rwp too
        backward: { entries: [0.0421, 0.0431].map((rwp, index) => ({ index, label: `T${index}`,
          statistics: { rwp, gof: 1.9 }, status: "converged", rung: "warm" })) },
        // the record sorts by size; the cell takes the largest at its pattern
        direction_gaps: [gap("phases.0.cell.a", 1, -3.14), gap("phases.0.scale", 1, 0.8),
                         gap("phases.0.scale", 0, null)],
      },
      trajectories: [{ path: "phases.0.cell.a", x: [10, 20], x_label: "T (K)", value: [4.1, 4.2],
                       stderr: [0.01, 0.01], labels: ["T0", "T1"], backward: [4.1, 4.2],
                       n_sigma: 3.14, gap_at: null }],
      has_backward: true,
    }) as any);
    await boot(2);
    expect([...document.querySelectorAll(".rows th")].map(text))
      .toEqual(["#", "Pattern", "T (K)", "Rwp (%)", "2nd Rwp (%)", "Started from", "Largest walk gap (esd)"]);
    // the first walk's Rwp and the second's sit side by side; a pattern with
    // no sized gap prints the Rwp alone
    expect(cells(0)).toEqual(["1", "T0", "10", "4.19", "4.21", "starting model", "", ""]);
    expect(cells(1)).toEqual(["2", "T1", "20", "4.29", "4.31", "previous", "3.1", "cell.a"]);
  });
});

describe("a page opened on a series that has run", () => {
  it.each([[2, "Run"], [3, "Results"]])("never says step %i (%s) has not run", async (step) => {
    let setupLands: (s: SeriesSetup) => void = () => {};
    series.mockImplementationOnce(() => new Promise((resolve) => { setupLands = resolve; }));
    let recordLands: (r: unknown) => void = () => {};
    seriesResult.mockImplementationOnce(() => new Promise((resolve) => { recordLands = resolve; }));
    await boot(step);
    expect(document.querySelector(".empty")).toBeNull();
    setupLands({ ...setupOf([pattern("T0", 10), pattern("T1", 20)]), has_result: true });
    await settle();
    expect(text(document.querySelector(".empty"))).toBe("Reading the results…");
    expect(view()!.sub).not.toContain("not fitted");
    expect(button("Run series").disabled).toBe(true);     // its fits would land under the old record
    recordLands({ result: { entries: [], diagnostics: [] }, x_label: "index" });
    await settle();
    expect(document.body.textContent).not.toContain("Reading the results…");
  });

  it("keeps saying so when a first fit ends, and reads the setup alone, meanwhile", async () => {
    stored = { ...setupOf([pattern("T0", 10), pattern("T1", 20)]), has_result: true };
    let recordLands: (r: unknown) => void = () => {};
    seriesResult.mockImplementationOnce(() => new Promise((resolve) => { recordLands = resolve; }));
    const at = writable({ state: "running", run: { kind: "series_first" } } as RunState), run = fromStore(at);
    app = mount(Series, { target: document.body, props: {
      step: 2, steps: workflow("series").steps!, busy: false, get run() { return run.current; } } });
    await settle();
    at.set({ state: "idle", run: { kind: "series_first" } } as RunState);
    await settle();
    expect(series).toHaveBeenCalledTimes(2);
    expect(text(document.querySelector(".empty"))).toBe("Reading the results…");
    expect(button("Run series").disabled).toBe(true);
    recordLands({ result: { entries: [], diagnostics: [] }, x_label: "index" });
    await settle();
    expect(document.body.textContent).not.toContain("Reading the results…");
  });
});

describe("the Results step", () => {
  const entry = (index: number, rwp: number, diagnostics: any[] = []) => ({
    index, label: `T${index}`, x: 10 * (index + 1), status: "converged",
    statistics: { rwp, gof: 1.9 }, n_iterations: 8, reseeded: false, rwp_warm: null,
    rung: index ? "warm" : "cold", rungs_tried: [], node_id: null, tree_id: null, diagnostics,
  });

  it("says it has not run, with Run series in its foot", async () => {
    stored = setupOf([pattern("T0", 10), pattern("T1", 20)]);
    await boot(3);
    expect(text(document.querySelector(".empty"))).toBe("Not run yet.");
    expect(button("Run series").closest(".foot")).not.toBeNull();
  });

  it("reads the record: the summary, a row per pattern, the values and warnings at the selected one", async () => {
    stored = { ...setupOf([pattern("T0", 10), pattern("T1", 20)]), has_result: true };
    seriesResult.mockImplementationOnce(async () => ({
      result: {
        entries: [entry(0, 0.0419), entry(1, 0.0434, [{ level: "warning", code: "BOUND_HIT", message: "a hit its bound" }])],
        diagnostics: [],
        steps: [{ path: "phases.0.cell.a", labels: ["T0", "T1"], indices: [0, 1], step: 0.002,
                  size_esd: 4.26, cold_ratio: null }],
        direction_gaps: null,
        code_counts: [{ code: "BOUND_HIT", path: "phases.0.cell.a", count: 1, n_patterns: 2, level: "warning" }],
        phase_names: ["LaB6"], atom_labels: [[]],
      },
      trajectories: [{ path: "phases.0.cell.a", x: [10, 20], x_label: "T (K)", value: [4.15692, 4.15901],
                       stderr: [0.00002, 0.00003], labels: ["T0", "T1"], backward: null,
                       n_sigma: null, gap_at: null }],
      has_backward: false,
    }) as any);
    await boot(3);
    expect([...document.querySelectorAll(".summary dt")].map(text)).toEqual(["Converged", "Largest step"]);
    expect([...document.querySelectorAll(".summary dd")].map(text))
      .toEqual(["2 of 2", "LaB6 cell.a from 10 K to 20 K, 4.3 esd Plot"]);
    expect(cells(0)).toEqual(["1", "10", "4.19", "1.90", "starting model", ""]);
    expect(cells(1)).toEqual(["2", "20", "4.34", "1.90", "previous", "1"]);
    const values = () => [...document.querySelectorAll(".values tbody tr")]
      .map((r) => [...r.querySelectorAll("td")].map(text).filter(Boolean).join(" "));
    expect(values()).toEqual(["Fit", "Rwp (%) 4.19", "GoF 1.90", "LaB6", "cell.a 4.15692"]);
    expect(text(document.querySelector(".body p.muted:not(.empty)"))).toBe("No warnings.");
    // a row click selects its pattern: its values and its warnings follow
    (document.querySelectorAll("table.rows tbody tr")[1] as HTMLElement).click();
    flushSync();
    expect(values()).toContain("cell.a 4.15901");
    expect(text(document.querySelector(".body .dg"))).toBe("BOUND_HIT a hit its bound");
    expect(text(document.querySelector("details.notes summary"))).toBe("Warnings across the series");
  });

  it("says a pattern failed and why, and never calls one the run did not reach failed", async () => {
    stored = { ...setupOf([pattern("T0", 10), pattern("T1", 20), pattern("T2", 30)]), has_result: true };
    seriesResult.mockImplementation(async () => ({
      result: { entries: [entry(0, 0.0419)], diagnostics: [], steps: [], direction_gaps: null, code_counts: [],
                failures: [{ index: 1, label: "T1", exception: "ValueError('every count is zero')" }], n_failed: 1,
                phase_names: ["LaB6"], atom_labels: [[]] },
      trajectories: [], has_backward: false,
    }) as any);
    await boot(3);
    expect(text(document.querySelector(".summary dd"))).toBe("1 of 1 fitted, 1 failed");
    expect(cells(1)).toEqual(["2", "20", "—", "", "failed", ""]);
    expect(cells(2)).toEqual(["3", "30", "—", "", "not fitted", ""]);
    (document.querySelectorAll("table.rows tbody tr")[1] as HTMLElement).click();
    flushSync();
    expect(view()!.sub).toBe("at 20 K, 2 of 3, failed");
    expect(text(document.querySelector(".body .dg"))).toBe("SERIES_PATTERN_FAILED every count is zero");
    expect([...document.querySelectorAll(".body h3")].map(text)).toContain("T120");
    (document.querySelectorAll("table.rows tbody tr")[2] as HTMLElement).click();
    flushSync();
    expect(view()!.sub).toBe("at 30 K, 3 of 3, not fitted");
    expect(document.querySelector(".body .dg")).toBeNull();
    unmount(app);
    document.body.innerHTML = "";
    await boot(2);
    expect(text(document.querySelector(".status"))).toBe("Finished, 1 of 3 converged, 1 failed");
    expect([1, 2].map((k) => cells(k)[4])).toEqual(["failed", ""]);
    seriesResult.mockImplementation(async () => { throw new Error("no series has completed"); });
  });

  it("plots on Trends: a tick per value under Plot, and each summary row's Plot (task 6)", async () => {
    stored = { ...setupOf([pattern("T0", 10), pattern("T1", 20)]), has_result: true };
    seriesResult.mockImplementationOnce(async () => ({
      result: {
        entries: [entry(0, 0.0419), entry(1, 0.0434)],
        diagnostics: [],
        steps: [{ path: "phases.0.scale", labels: ["T0", "T1"], indices: [0, 1], step: 0.1,
                  size_esd: 6.1, cold_ratio: null }],
        direction_gaps: [{ path: "phases.0.cell.a", label: "T1", index: 1, forward: 4.159,
                           backward: 4.158, gap: 0.001, gap_esd: 2.5, forward_rung: "warm",
                           backward_rung: "warm" }],
        code_counts: [], phase_names: ["LaB6"], atom_labels: [[]],
      },
      trajectories: [
        { path: "phases.0.cell.a", x: [10, 20], x_label: "T (K)", value: [4.15692, 4.15901],
          stderr: [0.00002, 0.00003], labels: ["T0", "T1"], backward: [4.15690, 4.158],
          n_sigma: 2.5, gap_at: null },
        { path: "phases.0.scale", x: [10, 20], x_label: "T (K)", value: [1.2, 1.3],
          stderr: [0.01, 0.01], labels: ["T0", "T1"], backward: null, n_sigma: null, gap_at: null },
      ],
      has_backward: true,
    }) as any);
    trendViews.length = 0;
    graphs.length = 0;
    await boot(3);
    // the list is headed Plot, and names the pattern its values are at
    const heads = () => [...document.querySelectorAll(".body h3")].map((h) => [h.firstChild?.textContent, text(h.querySelector(".nt"))].join(" ").trim());
    expect(heads()).toContain("Plot values at T0, 10 K");
    const box = (name: string) => document.querySelector<HTMLInputElement>(`input[aria-label="Plot ${name}"]`)!;
    // Rwp and the first phase's cell are plotted by default (call 12)
    expect([box("Rwp (%)").checked, box("GoF").checked, box("LaB6 cell.a").checked, box("LaB6 scale").checked])
      .toEqual([true, false, true, false]);
    expect(trendsView()).toMatchObject({ plotted: ["rwp", "phases.0.cell.a"], selected: 0, name: "T0", x: 10 });
    // a tick plots on Trends and shows it
    box("LaB6 scale").click();
    flushSync();
    expect(trendsView()!.plotted).toEqual(["rwp", "phases.0.cell.a", "phases.0.scale"]);
    expect(graphs).toEqual(["trends"]);
    box("Rwp (%)").click();
    flushSync();
    expect(trendsView()!.plotted).toEqual(["phases.0.cell.a", "phases.0.scale"]);
    expect(box("Rwp (%)").checked).toBe(false);
    // a summary row's Plot: the value plotted, its pattern selected, Trends shown
    const plots = [...document.querySelectorAll<HTMLButtonElement>(".summary button")];
    expect(plots.map(text)).toEqual(["Plot", "Plot"]);
    app.plot(["phases.0.cell.a"], false);
    flushSync();
    plots[0].click();
    flushSync();
    expect(trendsView()).toMatchObject({ plotted: ["phases.0.scale", "phases.0.cell.a"], selected: 1, name: "T1" });
    expect(graphs).toEqual(["trends", "trends", "trends"]);
    expect(document.querySelectorAll("table.rows tbody tr")[1].classList.contains("sel")).toBe(true);
    expect(heads()).toContain("Plot values at T1, 20 K");
    // a point click on Trends selects its pattern through `select`
    app.select(0);
    flushSync();
    expect(trendsView()!.selected).toBe(0);
  });
});

describe("the selected pattern", () => {
  const ev = (seq: number, kind: string, index: number, data: Record<string, unknown> = {}): EngineEvent =>
    ({ seq, kind, t: seq, data: { series_index: index, series_label: `T${index}`, series_n: 3,
                                   series_pass: "forward", ...data } });

  it("draws the first staged pattern, and a row click and the steps move it", async () => {
    stored = setupOf([pattern("T0", 10), pattern("T1", 20), pattern("T2", 30)]);
    await boot();
    expect(view()).toMatchObject({ name: "T0", sub: "at 10 K, 1 of 3, not fitted",
                                   canPrev: false, canNext: true });
    await view()!.source.load();
    expect(seriesPattern).toHaveBeenLastCalledWith(0, "staged");
    (document.querySelectorAll("table.rows tbody tr")[2] as HTMLElement).click();
    flushSync();
    expect(view()).toMatchObject({ name: "T2", canNext: false });
    expect(document.querySelectorAll("table.rows tbody tr")[2].classList.contains("sel")).toBe(true);
    // ‹ and ↑ step back, held at the ends
    app.move(-1);
    flushSync();
    expect(view()!.name).toBe("T1");
    app.move(-5);
    flushSync();
    expect(view()!.name).toBe("T0");
  });

  it("asks for a staged pattern only once the server holds the list", async () => {
    stored = setupOf([pattern("T0", 10), pattern("T1", 20)]);
    await boot();
    let release!: () => void;
    const held = new Promise<void>((r) => (release = r));
    const first = putSeries.getMockImplementation()!;
    putSeries.mockImplementationOnce(async (body: any) => { await held; return first(body); });
    const box = document.querySelectorAll<HTMLInputElement>("input.coord")[0];
    box.value = "300";
    box.dispatchEvent(new Event("change", { bubbles: true }));
    await settle();
    seriesPattern.mockClear();
    const loaded = view()!.source.load();
    await settle();
    expect(seriesPattern).not.toHaveBeenCalled();
    release();
    await loaded;
    expect(seriesPattern).toHaveBeenLastCalledWith(0, "staged");
  });

  it("keeps the last finished fit on the graph while the table follows the run, until a row click", async () => {
    stored = setupOf([pattern("T0", 10), pattern("T1", 20), pattern("T2", 30)]);
    await boot(2, { state: "running", run: { kind: "series" } } as RunState);
    app.event(ev(1, "fit_start", 0));
    flushSync();
    expect(view()).toMatchObject({ name: "T0", sub: "at 10 K, 1 of 3, fitting…" });
    app.event(ev(2, "fit_end", 0, { rwp: 0.2241, gof: 1.9, status: "converged" }));
    flushSync();
    // the fit has landed: the key moves, so the graph asks again, expecting it
    expect(view()!.sub).toBe("at 10 K, 1 of 3, Rwp 22.41 %");
    seriesPattern.mockImplementationOnce(async () => packed(true));
    await view()!.source.load();
    expect(seriesPattern).toHaveBeenLastCalledWith(0, "run");
    app.event(ev(3, "fit_start", 1));
    flushSync();
    // T1 is being fitted and marked; the graph keeps T0's fit (WP-2430)
    expect(view()).toMatchObject({ name: "T0", sub: "at 10 K, 1 of 3, Rwp 22.41 %" });
    const marked = () => document.querySelector("table.rows tr.sel")?.textContent ?? "";
    expect(marked()).toContain("T1");
    expect(button("Follow the run")).toBeUndefined();
    // a row click stops following
    (document.querySelectorAll("table.rows tbody tr")[0] as HTMLElement).click();
    flushSync();
    app.event(ev(4, "fit_end", 1, { rwp: 0.23, gof: 2, status: "converged" }));
    app.event(ev(5, "fit_start", 2));
    flushSync();
    expect(view()!.name).toBe("T0");
    button("Follow the run").click();
    flushSync();
    expect(view()).toMatchObject({ name: "T1", sub: "at 20 K, 2 of 3, Rwp 23.00 %" });
    expect(marked()).toContain("T2");
    // a restart fits T2 again: the fit it replaces is not a finished one
    app.event(ev(6, "fit_end", 2, { rwp: 0.9, gof: 9, status: "converged" }));
    app.event(ev(7, "fit_start", 2, { series_rung: "cold" }));
    flushSync();
    expect(view()!.name).toBe("T1");
    // Trends and the Map step from the row they mark, T2, never from the graph's
    app.move(-1, true);
    flushSync();
    expect(marked()).toContain("T1");
    button("Follow the run").click();
    flushSync();
    app.move(-1);
    flushSync();
    expect(marked()).toContain("T0");
  });

  it("reads the run's list off the record when the staged list was edited after it", async () => {
    // the run fitted T0, T1 and T2; T0 was removed, and the page reloaded
    stored = { ...setupOf([pattern("T1", 20), pattern("T2", 30)]), has_result: true };
    const fitted = (index: number) => ({ index, label: `T${index}`, x: 10 * (index + 1),
      status: "converged", statistics: { rwp: 0.04, gof: 1.9 }, rung: index ? "warm" : "cold",
      rungs_tried: [], diagnostics: [] });
    seriesResult.mockImplementationOnce(async () => ({
      result: { entries: [0, 1, 2].map(fitted), diagnostics: [], steps: [], direction_gaps: null,
                code_counts: [], phase_names: [], atom_labels: [] },
      trajectories: [], has_backward: false,
    }) as any);
    await boot(2);
    expect([...document.querySelectorAll("table.rows tbody tr")].map((r) => cells(
      [...document.querySelectorAll("table.rows tbody tr")].indexOf(r))[1])).toEqual(["T0", "T1", "T2"]);
    // the graph draws the run's first member, under its own name
    expect(view()).toMatchObject({ name: "T0" });
    await view()!.source.load();
    expect(seriesPattern).toHaveBeenLastCalledWith(0, "run");
  });
});
