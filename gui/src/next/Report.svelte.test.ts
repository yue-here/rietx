// @vitest-environment jsdom
// The Report tab at /next (WP-2247): the report is read only while the tab
// shows; the summary leads, the flags are words with no chip and no thresholds
// version; a vetoed suggestion stays, greyed with its reason; Apply hands the
// call up and the toast puts the predicted Δχ² beside the observed one once the
// run's result arrives; Undo checks out the node it came from; a region frames
// its padded window. That no click moves the layout is a real browser's
// question (`tests/test_gui_layout_browser.py`).
import { flushSync, mount, tick, unmount } from "svelte";
import { afterEach, describe, expect, it, vi } from "vitest";

const REPORT = {
  summary: "Rwp 9.1 %.\nTwo regions hold most of the misfit.",
  rwp: 0.091, gof: 1.8, thresholds_version: 7, abstained_reason: null,
  attribution: [
    { two_theta_lo: 20, two_theta_hi: 22, gates_passed: true, r2: 0.9, gram_condition: 12,
      coefficients: [{ kind: "zero", value: 0.01, significant: true }], gate_failures: [] },
    { two_theta_lo: 40, two_theta_hi: 42, gates_passed: false, r2: 0.2, gram_condition: 300,
      coefficients: [], gate_failures: [{ code: "VALIDITY", message: "too far off" }] },
  ],
  suggested_actions: [
    { kind: "refine_zero_shift", confidence: 0.82, rationale: "Peaks lean one way.",
      parameter_paths: ["instrument.zero"], alternatives: ["refine_sample_displacement"],
      expected_delta_chi2: 16.19, two_theta_range: [20, 22] },
    { kind: "refine_background", confidence: 0.4, rationale: "The foot is bent.",
      parameter_paths: ["instrument.background.c3"], alternatives: [],
      expected_delta_chi2: 16.19, two_theta_range: null },
  ],
  regions: [
    { two_theta_lo: 20, two_theta_hi: 22, chi2_share: 0.4, local_rwp: 0.2,
      max_abs_delta_over_sigma: 14, n_reflections: 3 },
  ],
  residual_peaks: [
    { two_theta: 31.5, height_over_sigma: -12.2, phase: "LaB6", hkl: [2, 1, 1],
      reflection_two_theta: 31.45, reflection_offset_fwhm: 0.52, flank: null },
    { two_theta: 44.66, height_over_sigma: 9, phase: null, hkl: null,
      reflection_two_theta: null, reflection_offset_fwhm: null, flank: null },
  ],
  trends: [], texture: [], strain: [],
};
const APPLY = [
  { can_apply: true, how: "stage", api_call: 'ref.run_stage(Stage("zero"))', refusal: null },
  { can_apply: false, how: "stage", api_call: null, refusal: "vetoed: the engine already holds it" },
];
const report = vi.fn(async () => ({ report: REPORT, apply: APPLY }));
const checkout = vi.fn(async (_id: string) => ({}));

vi.mock("../api", () => ({
  ApiError: class extends Error { get empty() { return false; } get busy() { return false; } },
  api: { report: () => report(), checkout: (id: string) => checkout(id) },
}));

import Report from "./Report.svelte";
import { followApplied, type Applied } from "../lib/report";

let app: any = null;

async function settle() {
  for (let i = 0; i < 24; i++) await tick();
  flushSync();
}

const text = (el: Element | null) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();

function open(extra: Record<string, unknown> = {}) {
  const calls = { applied: [] as any[], framed: [] as number[][], moved: 0, said: [] as string[] };
  const props: any = $state({
    head: "n0004", busy: false, shown: true, chi2: 120,
    diagnostics: [{ level: "warning", code: "BOUND_HIT", message: "zero sits on its bound", where: ["instrument.zero"] }],
    say: (_kind: string, l: string) => calls.said.push(l),
    onapply: async (kind: string, paths: string[], call: string) => {
      calls.applied.push([kind, paths, call]);
      return { applied: { kind, expected_delta_chi2: 16.19, stage: { name: "zero" } },
               chi2_before: 120, undo: "n0004" };
    },
    onframe: (lo: number, hi: number) => calls.framed.push([lo, hi]),
    onmoved: () => (calls.moved += 1),
    ...extra,
  });
  app = mount(Report, { target: document.body, props });
  return { calls, props };
}

afterEach(() => {
  if (app) unmount(app);
  app = null;
  document.body.innerHTML = "";
  report.mockClear();
  checkout.mockClear();
});

describe("the Report tab", () => {
  it("prints a texture axis only where the report names one", async () => {
    const row = { detected: true, r2: 0.94, candidates: [] };
    report.mockResolvedValueOnce({ apply: APPLY, report: { ...REPORT, texture: [
      { ...row, phase_index: 0, best_axis: [0, 0, 1], march_coefficient: 0.7 },
      { ...row, phase_index: 1, best_axis: null, march_coefficient: null }] } } as any);
    open();
    await settle();
    expect(text(document.body)).toContain("Texture: phase 1 along 001, r = 0.700, R² 0.94");
    expect(text(document.body)).toContain("Texture: phase 2, axis not settled, R² 0.94");
  });
  it("lists each residual peak with its side and its nearest reflection", async () => {
    open();
    await settle();
    const rows = [...document.querySelectorAll(".rtable.peaks tbody tr")]
      .map((tr) => [...tr.querySelectorAll("td")].map((td) => text(td)));
    expect(rows).toEqual([["31.500°", "−12σ", "LaB6 (2 1 1)", "+0.5 FWHM"],
      ["44.660°", "+9σ", "", ""]]);
  });
  it("prints a dash for the Rwp of a region with no counts", async () => {
    report.mockResolvedValueOnce({ apply: APPLY, report: { ...REPORT, regions: [
      REPORT.regions[0], { ...REPORT.regions[0], two_theta_lo: 40, two_theta_hi: 41, local_rwp: null }] } } as any);
    open();
    await settle();
    const rwp = [...document.querySelectorAll(".rtable.regions tbody tr")]
      .map((tr) => text(tr.querySelectorAll("td")[2]));
    expect(rwp).toEqual(["20.0 %", "—"]);
  });
  it("prints a width ratio only where the report quotes one", async () => {
    const row = { settled: true, r2: 0.871, delta_bic: 41.6, n_reflections_used: 23,
      anisotropy: null, broadest_hkl: null, narrowest_hkl: null };
    report.mockResolvedValueOnce({ apply: APPLY, report: { ...REPORT, strain: [
      { ...row, phase_index: 0, anisotropy: 3.41, broadest_hkl: [0, 0, 2], narrowest_hkl: [1, 1, 0] },
      { ...row, phase_index: 1, broadest_hkl: [0, 4, 0], delta_bic: -12.3, r2: 0.04 },
      { ...row, phase_index: 2 },
      { ...row, phase_index: 3, settled: false },
      { ...row, phase_index: 4, settled: null, r2: null, delta_bic: null }] } } as any);
    open();
    await settle();
    const lines = [...document.querySelectorAll("p")].map((p) => text(p))
      .filter((line) => line.startsWith("Strain:"));
    expect(lines).toEqual([
      "Strain: phase 1, broadest (0 0 2) over narrowest (1 1 0) 3.41×, R² 0.87, ΔBIC 42, 23 reflections",
      "Strain: phase 2, broadest (0 4 0), R² 0.04, ΔBIC -12, 23 reflections",
      "Strain: phase 3, R² 0.87, ΔBIC 42, 23 reflections"]);
  });
  it("reads nothing while hidden, and reads once it shows", async () => {
    const { props } = open({ shown: false });
    await settle();
    expect(report).not.toHaveBeenCalled();
    props.shown = true;
    await settle();
    expect(report).toHaveBeenCalledTimes(1);
    // the same head shown again reads nothing new
    props.shown = false;
    await settle();
    props.shown = true;
    await settle();
    expect(report).toHaveBeenCalledTimes(1);
  });

  it("leads with the summary and says its flags in words, with no version", async () => {
    open();
    await settle();
    expect(report).toHaveBeenCalledTimes(1);
    const first = document.querySelector(".report > p");
    expect(first?.className).toContain("summary");
    const head = text(document.querySelector(".head"));
    expect(head).toContain("9.100 %");
    expect(head).toContain("2 residual peaks");
    expect(document.body.textContent).not.toContain("v7");
    expect(document.querySelector(".chip")).toBeNull();
    expect(text(document.querySelector(".fitdiag summary"))).toContain("BOUND_HIT");
  });

  it("says a step was fitted over other channels, and reads again when they change", async () => {
    const { props } = open({ channels: "[[60,62]]" });
    await settle();
    const head = () => text(document.querySelector(".head"));
    expect(head()).toContain("9.100 % GoF 1.800 fitted over other channels");
    props.channels = null;
    await settle();
    expect(report).toHaveBeenCalledTimes(2);
    expect(head()).not.toContain("channels");
  });

  it("keeps a vetoed suggestion, greyed with the veto, and prints the prediction once", async () => {
    open();
    await settle();
    const actions = document.querySelectorAll(".action");
    expect(actions).toHaveLength(2);
    expect(actions[1].classList.contains("off")).toBe(true);
    expect(text(actions[1])).toContain("vetoed: the engine already holds it");
    expect([...actions[1].querySelectorAll("button")].map((b) => b.textContent)).not.toContain("Apply");
    expect((document.body.textContent?.match(/16\.19/g) ?? []).length).toBe(1);
  });

  it("applies through the frame, then shows the observed Δχ² once the result arrives", async () => {
    const { calls, props } = open();
    await settle();
    const apply = [...document.querySelectorAll<HTMLButtonElement>(".action button")]
      .find((b) => b.textContent === "Apply")!;
    apply.click();
    await settle();
    expect(calls.applied).toEqual([["refine_zero_shift", ["instrument.zero"], 'ref.run_stage(Stage("zero"))']]);
    expect(text(document.querySelector(".toast"))).toContain("running…");
    props.busy = true;
    await settle();
    // the run ended and its result arrived: 120 − 104
    props.busy = false;
    props.head = "n0005";
    props.chi2 = 104;
    await settle();
    expect(text(document.querySelector(".toast"))).toContain("observed 16.00");
    const undo = [...document.querySelectorAll<HTMLButtonElement>(".toast button")]
      .find((b) => b.textContent === "Undo")!;
    undo.click();
    await settle();
    expect(checkout).toHaveBeenCalledWith("n0004");
    expect(calls.said).toEqual(['ref.checkout("n0004")']);
    expect(calls.moved).toBe(1);
    expect(document.querySelector(".toast")).toBeNull();
  });

  it("keeps a refusal apart from the report's own load", async () => {
    const { props } = open({ onapply: async () => { throw new Error("vetoed by the engine"); } });
    await settle();
    [...document.querySelectorAll<HTMLButtonElement>(".action button")]
      .find((b) => b.textContent === "Apply")!.click();
    await settle();
    expect(document.body.textContent).toContain("vetoed by the engine");
    // a reload at a new head leaves the refusal standing
    props.head = "n0005";
    await settle();
    expect(report).toHaveBeenCalledTimes(2);
    expect(document.body.textContent).toContain("vetoed by the engine");
  });

  it("frames a region at its padded window", async () => {
    const { calls } = open();
    await settle();
    document.querySelector<HTMLButtonElement>(".regions tbody button")!.click();
    expect(calls.framed).toHaveLength(1);
    const [lo, hi] = calls.framed[0];
    expect(lo).toBeCloseTo(19.3);
    expect(hi).toBeCloseTo(22.7);
  });
});

describe("what reading the project repaired (WP-1522)", () => {
  // as the server sends them: `full` and `warning_under` from the filter the
  // result's rows go through (`diagnostic_view`), so they fold as a fit's do
  const READ = [
    { level: "error", code: "SOME_READ_ERROR", where: [], message: "could not read",
      suggestion: null, full: true, warning_under: [] },
    { level: "warning", code: "DECLARED_RANGE_RESTORED", where: ["phases.0.scale"],
      message: "phases.0.scale had no declared range in n0000; restored", suggestion: null,
      full: false, warning_under: ["qpa", "structure"] },
    { level: "info", code: "PATTERN_SIGMA_CONSTANT", where: [], message: "every esd is one number",
      full: false, warning_under: [] },
  ];
  const rows = () => [...document.querySelectorAll<HTMLDetailsElement>(".readdiag")];

  it("leads the tab, folded as the server says, with its level, code, paths and message", async () => {
    open({ read: READ });
    await settle();
    const heads = [...document.querySelectorAll(".report h3")].map((h) => h.textContent);
    expect(heads.slice(0, 2)).toEqual(["Diagnostics on open", "Fit diagnostics"]);
    // the server's `full` opens the error alone, as on the fit's rows
    expect(rows().map((r) => r.open)).toEqual([true, false, false]);
    const warn = text(rows()[1]);
    expect(warn).toContain("warning");
    expect(warn).toContain("DECLARED_RANGE_RESTORED");
    expect(warn).toContain("phases.0.scale");
    expect(warn).toContain("restored");
    // a folded warning names the purposes it bears on in its summary, the
    // server's list joined and never re-derived; the info row names none
    expect(text(rows()[1].querySelector("summary"))).toContain("warning under qpa, structure");
    expect(text(rows()[2])).not.toContain("warning under");
  });

  it("shows before any fit, above the empty report's sentence", async () => {
    const { ApiError } = await import("../api");
    report.mockImplementationOnce(async () => {
      throw Object.defineProperty(new (ApiError as any)("none"), "empty", { value: true });
    });
    open({ read: READ });
    await settle();
    expect(rows()).toHaveLength(3);
    expect(text(document.querySelector(".report"))).toContain("No fit to report on");
  });

  it("says why where the model was edited after the fit still drawn (WP-2140)", async () => {
    const { ApiError } = await import("../api");
    report.mockImplementationOnce(async () => {
      throw Object.defineProperty(new (ApiError as any)("none"), "empty", { value: true });
    });
    open({ outdated: "The model was edited after the last fit, step n0005." });
    await settle();
    expect(text(document.querySelector(".report"))).toContain("after the last fit, step n0005");
    expect(text(document.querySelector(".report"))).not.toContain("No fit to report on");
  });

  it("draws nothing for a project that needed no repair", async () => {
    open({ read: [] });
    await settle();
    expect(rows()).toHaveLength(0);
    expect(text(document.querySelector(".report"))).not.toContain("Diagnostics on open");
  });
});

describe("the applied toast follows the head (followApplied)", () => {
  const A: Applied = { kind: "refine_zero_shift", chi2_before: 120, predicted: 16.19,
                       undo: "n0004", after: null, ran: false };

  it("takes the run's node as its own, and goes once the head moves past it", () => {
    const running = followApplied(A, "n0004", true)!;
    expect(running.ran).toBe(true);
    const ended = followApplied(running, "n0005", false)!;
    expect(ended.after).toBe("n0005");
    expect(followApplied(ended, "n0005", false)).toBe(ended);
    expect(followApplied(ended, "n0006", false)).toBeNull();
  });

  it("goes when the run ended where it started: cancelled, with nothing to undo", () => {
    const running = followApplied(A, "n0004", true)!;
    expect(followApplied(running, "n0004", false)).toBeNull();
  });

  it("waits, before the run is seen in flight", () => {
    expect(followApplied(A, "n0004", false)).toBe(A);
  });
});
