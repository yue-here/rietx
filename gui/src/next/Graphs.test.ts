// @vitest-environment jsdom
// The Peaks and Background graphs at /next (WP-2218, rows 59-68): each title
// line says what the graph shows (milestone acceptance row 6), the Peaks graph
// frames up to three windows or says it has none, and the Background graph's
// term chips are pending holds that the band is fetched with. What a canvas
// paints is a real browser's question (`tests/test_gui_layout_browser.py`).
import { flushSync, mount, tick, unmount } from "svelte";
import { afterEach, describe, expect, it, vi } from "vitest";

/** A fitted payload: Gaussians at `centres` on 10 counts of background. */
function curves(centres: number[], fit = true, fwhm = 0.1): any {
  const n = 4001, tt = new Float64Array(n), calc = new Float64Array(n), bkg = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    tt[i] = 10 + i * 0.01;
    bkg[i] = 10;
    calc[i] = 10 + centres.reduce((s, c) => s + 100 * Math.exp(-4 * Math.LN2 * ((tt[i] - c) / fwhm) ** 2), 0);
  }
  const fitted = Int32Array.from({ length: n }, (_, i) => i);
  return { header: { fit, ticks: { apatite: centres }, tick_hkl: { apatite: centres.map((_, k) => [k, 0, 1]) } },
           arrays: { two_theta: tt, y_obs: calc, fitted, y_calc: calc, y_background: bkg,
                     delta: new Float64Array(n) } };
}

let payload: any = curves([12, 20, 30, 40, 48]);
vi.mock("./pattern", () => ({ fetchCurves: async () => payload }));

const background = vi.fn();
const answer = {
  header: { head: "n1", kind: "chebyshev", n_free: 3, n_background_free: 3, n_other_free: 0,
            chi2_red: 1, esd_inflation: 1, band_from: "working state",
            band_absent: null, pending_holds: [],
            terms: [0, 1, 2].map((k) => ({ path: `instrument.background.c${k}`, value: 1, esd: 0.1,
                                           vary: true, held: false, refinable: true, held_because: null })) },
  arrays: { two_theta: Float64Array.from([10, 20]), y_obs: Float64Array.from([5, 6]),
            y_background: Float64Array.from([4, 4]), band_esd: Float64Array.from([0.1, 0.1]) },
};
/** the holds the last band was fetched with: the answer echoes them, as the
 *  server's `pending_holds` does; a hold on "refused.*" is answered 400 */
let lastHold: string[] = [];
/** an instrument edit, answered as the server answers a Type switch (WP-2229) */
const patchInstrument = vi.fn(async (_instrument: any, _label?: string) => ({
  node_id: "n2", instrument: {}, released: ["instrument.background.c1"],
  freed: ["instrument.background.c0", "instrument.background.c1"],
  ended: ["instrument.background.c0", "instrument.background.c1", "instrument.background.c2"],
}));
vi.mock("../api", async (original) => {
  const real = await original<typeof import("../api")>();
  return {
    ...real,
    api: { background: (hold: string[]) => {
      background(hold);
      lastHold = hold;
      return hold.some((h) => h.startsWith("refused."))
        ? Promise.reject(new real.ApiError(400, { error: { message: "no parameter to hold: refused.x" } }))
        : Promise.resolve(new ArrayBuffer(0));
    },
    instrument: async () => ({ instrument: { background: {
      kind: "chebyshev", coefficients: [0, 1, 2].map(() => ({ value: 1, vary: true })) } } }),
    patchInstrument: (instrument: any, label?: string) => patchInstrument(instrument, label) },
  };
});
vi.mock("./rxplot.mjs", async (original) => ({
  ...(await original<typeof import("./rxplot.mjs")>()),
  unpack: () => ({ ...answer, header: { ...answer.header, pending_holds: lastHold } }),
}));

import Background from "./Background.svelte";
import { emptyView, type PeakView } from "../lib/peakpins";
import { curveColors } from "../lib/plot";
import { GUARD } from "../test-guard";
import Peaks from "./Peaks.svelte";

let app: ReturnType<typeof mount> | null = null;
const titleText = () => document.querySelector(".gtitle")!.textContent!.replace(/\s+/g, " ").trim();

async function settle(ready: () => boolean) {
  await vi.waitFor(() => { flushSync(); if (!ready()) throw new Error("not yet"); },
                   GUARD);
  await tick();
  flushSync();
}

afterEach(() => {
  if (app) unmount(app);
  app = null;
  document.body.innerHTML = "";
  background.mockClear();
  patchInstrument.mockClear();
  payload = curves([12, 20, 30, 40, 48]);
});

describe("the Peaks graph (rows 59-62)", () => {
  it("frames the last fit's peaks, and the Show menu's tooltip says how they were chosen", async () => {
    app = mount(Peaks, { target: document.body, props: { rwp: 0.0928 } });
    await settle(() => document.querySelectorAll("figure").length > 0);
    expect(titleText()).toBe("Last fit Rwp 9.28 %");
    expect(document.querySelectorAll("figure")).toHaveLength(5);
    expect(document.querySelector<HTMLElement>(".how .mbtn")!.title)
      .toBe("Choose which peaks the windows show\nShow the strongest peak in each sixth of the pattern");
    const caption = document.querySelector("figcaption")!.textContent!.replace(/\s+/g, " ");
    expect(document.querySelector<HTMLInputElement>("figure .at")!.value).toMatch(/^\d+\.\d\d°$/);
    // a pattern of one phase names no phase
    expect(caption.trim()).toMatch(/^1 ‹ › \(\d+ \d+ \d+\)/);
    expect(caption).not.toContain("apatite");
    // the two views, on the title line
    const show = [...document.querySelectorAll('[aria-label="Draw"] button')].map((b) => b.textContent);
    expect(show).toEqual(["Data and model", "Peak shape alone"]);
  });

  it("shades each shown window's range on the overview, and a step moves its band", async () => {
    payload = curves([12, 14, 20, 30, 40, 48]);
    app = mount(Peaks, { target: document.body, props: { rwp: 0.0928 } });
    await settle(() => document.querySelectorAll("figure").length > 0);
    const bands = () => [...document.querySelectorAll<HTMLElement>(".overview .band")].map((b) => b.style.left);
    const before = bands();
    expect(before).toHaveLength(document.querySelectorAll("figure").length);
    (document.querySelector('[aria-label="Previous peak"]:not(:disabled)') as HTMLButtonElement).click();
    await settle(() => bands().join() !== before.join());
    expect(bands()).toHaveLength(before.length);
  });

  it("pins, removes and lets go of windows, each act named and said (WP-2436)", async () => {
    const { fromStore, writable } = await import("svelte/store");
    const box = writable<PeakView>(emptyView()), held = fromStore(box);
    const steps: { owner: string; before: unknown }[] = [];
    let graph: any;
    app = graph = mount(Peaks, { target: document.body, props: {
      get view() { return held.current; }, onview: (v: PeakView) => box.set(v),
      onstep: (owner: string, before: unknown) => steps.push({ owner, before }),
      ontakeback: (owner: string) => graph.turn(owner, steps.pop()!.before) } });
    const windows = () => [...document.querySelectorAll<HTMLInputElement>("figure .at")].map((e) => e.value);
    const button = (name: string) => [...document.querySelectorAll("button")]
      .find((b) => (b.getAttribute("aria-label") ?? b.textContent) === name) as HTMLButtonElement;
    const press = async (name: string) => { button(name).focus(); button(name).click(); await tick(); await tick(); flushSync(); };
    const toast = () => document.querySelector(".toast")!;
    await settle(() => windows().length === 5);
    const all = windows();
    expect(button("Unpin all (1)").classList.contains("unseen")).toBe(true);

    await press("Pin 30.00°");
    expect(button("Pin 30.00°").getAttribute("aria-pressed")).toBe("true");
    expect(button("Unpin all (1)").classList.contains("unseen")).toBe(false);

    await press("Remove 30.00°");
    expect(windows()).toEqual(all.filter((w) => w !== "30.00°"));
    expect(toast().getAttribute("role")).toBe("status");
    expect(toast().textContent).toContain("Removed 30.00°.");
    // the keyboard goes to the next window's ×, not to the top of the page
    expect(document.activeElement?.getAttribute("aria-label")).toBe("Remove 40.00°");
    await press("Undo");
    expect(windows()).toEqual(all);
    expect(button("Pin 30.00°").getAttribute("aria-pressed")).toBe("true");
    expect(toast().textContent!.trim()).toBe("");

    await press("Unpin all (1)");
    expect(button("Pin 30.00°").getAttribute("aria-pressed")).toBe("false");
    expect(toast().textContent).toContain("Unpinned 1 window.");
    expect(document.activeElement?.getAttribute("aria-label")).toBe("Show: Peaks across the pattern");
    expect(steps.map((s) => s.owner)).toEqual(["peaks.unpinned"]);
    // the last window cannot be removed
    for (const w of all.slice(1)) await press(`Remove ${w}`);
    expect(document.querySelectorAll("figure .remove")).toHaveLength(0);
  });

  it("steps a pinned window past the peaks others show, and offers no step where none is left (WP-2436)", async () => {
    const { fromStore, writable } = await import("svelte/store");
    const box = writable<PeakView>(emptyView()), held = fromStore(box);
    // six sixths of the pattern hold a window each, and 26° is the peak between
    payload = curves([12, 18, 24, 26, 30, 36, 45]);
    app = mount(Peaks, { target: document.body, props: {
      get view() { return held.current; }, onview: (v: PeakView) => box.set(v) } });
    const at = () => [...document.querySelectorAll<HTMLInputElement>("figure .at")].map((b) => parseFloat(b.value));
    const arrow = (slot: number, name: string) =>
      document.querySelectorAll("figure")[slot].querySelector<HTMLButtonElement>(`[aria-label="${name} peak"]`)!;
    const press = async (b: HTMLButtonElement) => { b.click(); await tick(); await tick(); flushSync(); };
    await settle(() => at().length > 0);
    const all = [12, 18, 24, 26, 30, 36, 45], hidden = () => all.filter((t) => !at().includes(t));
    expect(hidden()).toHaveLength(all.length - at().length);
    const [free] = hidden();
    // the first window goes straight to the one peak nobody shows, and is pinned there
    const first = at()[0];
    expect(arrow(0, "Previous").disabled).toBe(true);
    await press(arrow(0, "Next"));
    expect(at()[0]).toBe(free);
    expect(held.current.pins.map((p) => p.at)).toEqual([free]);
    // stepped back, it is one pin still, on the peak it shows now
    await press(arrow(0, "Previous"));
    expect([at()[0], held.current.pins.map((p) => p.at)]).toEqual([first, [first]]);

    // a pattern whose every peak has a window has nowhere to step to
    unmount(app);
    payload = curves([12, 24, 36]);
    app = mount(Peaks, { target: document.body, props: {} });
    await settle(() => at().length === 3);
    expect([0, 1, 2].flatMap((s) => [arrow(s, "Previous").disabled, arrow(s, "Next").disabled]))
      .toEqual(Array(6).fill(true));
  });

  it("moves a window to the 2θ typed in it, or says why not (WP-2436)", async () => {
    const { fromStore, writable } = await import("svelte/store");
    const box = writable<PeakView>(emptyView()), held = fromStore(box);
    app = mount(Peaks, { target: document.body, props: {
      get view() { return held.current; }, onview: (v: PeakView) => box.set(v) } });
    const boxes = () => [...document.querySelectorAll<HTMLInputElement>("figure .at")];
    const pins = () => held.current.pins.map((p) => p.at);
    const said = () => document.querySelector(".toast")!.textContent!.trim();
    const type = async (at: HTMLInputElement, text: string, key = "Enter") => {
      at.focus();
      at.value = text;
      at.dispatchEvent(new Event("input", { bubbles: true }));
      at.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true }));
      for (let i = 0; i < 3; i++) await tick();
      flushSync();
    };
    await settle(() => boxes().length === 5);
    const all = boxes().map((b) => b.value);

    // its own text is no edit, so nothing is pinned
    await type(boxes()[1], all[1]);
    await type(boxes()[1], "25", "Escape");
    expect([boxes()[1].value, pins()]).toEqual([all[1], []]);
    for (const [text, why] of [["", "Type a number of degrees."], ["abc", "Type a number of degrees."],
                               ["900", "The pattern runs from"], ["30", "Window 3 already shows 30.00°."]]) {
      await type(boxes()[1], text);
      expect(boxes()[1].getAttribute("aria-invalid")).toBe("true");
      expect(said()).toContain(why);
      expect(pins()).toEqual([]);
    }
    boxes()[1].blur();
    await tick();
    expect([boxes()[1].value, boxes()[1].getAttribute("aria-invalid")]).toEqual([all[1], "false"]);

    // an angle where nothing is calculated is pinned as it is
    await type(boxes()[1], "25");
    expect([boxes()[1].value, pins(), said()]).toEqual(["25.00°", [25], ""]);
    expect(document.querySelectorAll("figure .sub")[1].textContent).toBe("No calculated peak");
    // near a peak, it is that peak
    await type(boxes()[1], `${parseFloat(all[1]) + 0.01}`);
    expect(boxes()[1].value).toBe(all[1]);
    expect(held.current.pins).toMatchObject([{ phase: "apatite" }]);
  });

  it("widens a kept window with its peak, where a fit moves no angle (WP-2436)", async () => {
    const { fromStore, writable } = await import("svelte/store");
    const box = writable<PeakView>(emptyView()), held = fromStore(box);
    const key = writable(0), plot = fromStore(key);
    let graph: any;
    app = graph = mount(Peaks, { target: document.body, props: {
      get view() { return held.current; }, onview: (v: PeakView) => box.set(v),
      get plotKey() { return plot.current; } } });
    // ⌘Z's step waits for the fit to be read
    expect(graph.canTurn()).toBe(false);
    const widths = () => [...document.querySelectorAll<HTMLElement>(".overview .band")].map((b) => parseFloat(b.style.width));
    await settle(() => widths().length === 5);
    expect(graph.canTurn()).toBe(true);
    document.querySelector<HTMLButtonElement>("figure .pin")!.click();
    await tick();
    const before = widths();
    payload = curves([12, 20, 30, 40, 48], true, 0.2);
    key.set(1);
    await settle(() => widths()[1] > 1.5 * before[1]);
    expect(widths().every((w, i) => w > 1.5 * before[i])).toBe(true);
  });

  it("says a preview is not refined, with both Rwp values", async () => {
    const preview = { curves: { header: { rwp: 0.3001 }, arrays: payload.arrays }, sentAt: 0 };
    app = mount(Peaks, { target: document.body, props: { rwp: 0.0928, preview } });
    await settle(() => document.querySelectorAll("figure").length > 0);
    expect(titleText()).toBe("Preview, not refined Rwp 30.01 %, last fit 9.28 %");
    expect(document.querySelector(".gtitle b.pv")).not.toBeNull();
  });

  it("draws an agent's running fit under everything and a compared step over it, in both views", async () => {
    // the strokes the last window was last drawn with, in order: jsdom has no canvas or layout
    let strokes: string[] = [], dash: number[] = [];
    const ink = curveColors(() => ""), name = (c: string) => Object.entries(ink).find(([, v]) => v === c)![0];
    const pen: any = new Proxy({}, { get: (own: any, k: string) => own[k] ?? (() => {}) });
    pen.clearRect = () => { strokes = []; };
    pen.setLineDash = (d: number[]) => { dash = d; };
    pen.stroke = () => strokes.push(name(pen.strokeStyle) + (dash.length ? " dashed" : ""));
    const canvas = HTMLCanvasElement.prototype;
    const spies = [vi.spyOn(canvas, "getContext").mockReturnValue(pen),
                   vi.spyOn(canvas, "clientWidth", "get").mockReturnValue(300),
                   vi.spyOn(canvas, "clientHeight", "get").mockReturnValue(200)];
    try {
      const { two_theta: tt, y_calc: y, y_background: bkg, delta } = payload.arrays, drawn = { tt, y, bkg, delta };
      app = mount(Peaks, { target: document.body, props: {
        overlays: [{ drawn, dashed: false }, { drawn, dashed: true }] } });
      await settle(() => strokes.length > 0);
      expect(strokes).toEqual(["compare dashed", "obs", "calc", "compare", "compare dashed", "diff", "compare"]);
      strokes = [];
      [...document.querySelectorAll<HTMLButtonElement>('[aria-label="Draw"] button')]
        .find((b) => b.textContent === "Peak shape alone")!.click();
      await settle(() => strokes.length > 0);
      expect(strokes).toEqual(["compare dashed", "calc", "compare"]);
    } finally {
      spies.forEach((s) => s.mockRestore());
    }
  });

  it("has a one-line empty state before a fit", async () => {
    payload = curves([12], false);
    app = mount(Peaks, { target: document.body, props: {} });
    await settle(() => !!document.querySelector(".empty"));
    expect(document.querySelector(".empty")!.textContent).toBe("No fitted peaks to frame yet.");
    expect(document.querySelectorAll("figure")).toHaveLength(0);
  });
});

describe("the Background graph (rows 63-68)", () => {
  it("draws the band for the pending holds and says it is a preview", async () => {
    const onhold = vi.fn();
    const holds = new Map([["instrument.background.c1", true], ["phases.0.cell.a", true]]);
    app = mount(Background, { target: document.body, props: { head: "n1", holds, onhold } });
    await settle(() => document.querySelectorAll(".chips .term").length === 3);
    expect(background).toHaveBeenLastCalledWith(["instrument.background.c1", "phases.0.cell.a"]);
    expect(titleText()).toBe("Preview");
    const chips = [...document.querySelectorAll<HTMLButtonElement>(".chips .term")];
    expect(chips.map((c) => c.getAttribute("aria-pressed"))).toEqual(["false", "true", "false"]);
    // a chip is a pending edit: it asks the shell, and writes nothing itself
    chips[0].click();
    expect(onhold).toHaveBeenCalledWith("instrument.background.c0", true, false);
    expect([...document.querySelectorAll('[aria-label="Type"] button')].map((b) => b.getAttribute("aria-pressed")))
      .toEqual(["true", "false", "false"]);
    expect(document.querySelector<HTMLInputElement>('input[aria-label="Terms"]')!.value).toBe("3");
  });

  it("reads a pending glob hold on the chips and fetches the band with it", async () => {
    const holds = new Map([["instrument.background.*", true]]);
    app = mount(Background, { target: document.body, props: { head: "n1", holds } });
    await settle(() => document.querySelectorAll(".chips .term").length === 3);
    expect(background).toHaveBeenLastCalledWith(["instrument.background.*"]);
    expect([...document.querySelectorAll(".chips .term")].map((c) => c.getAttribute("aria-pressed")))
      .toEqual(["true", "true", "true"]);
    expect(titleText()).toBe("Preview");
  });

  it("never calls a band drawn without the holds a preview", async () => {
    // the band at rest, then a pending hold whose fetch is refused: the band
    // on screen is still the one without it, and the title says so
    app = mount(Background, { target: document.body, props: { head: "n1" } });
    await settle(() => document.querySelectorAll(".chips .term").length === 3);
    unmount(app);
    app = mount(Background, { target: document.body,
                              props: { head: "n1", holds: new Map([["refused.x", true]]) } });
    await settle(() => titleText().includes("Band refused"));
    expect(titleText()).toBe("Band refused");
  });

  it("offers no dimensionless stiffness stop on a λ in intensity units", async () => {
    const saved = answer.header;
    answer.header = { ...saved, kind: "pspline", lambda_smooth: 1e-6, lambda_units: "intensity" } as any;
    try {
      app = mount(Background, { target: document.body, props: { head: "n1" } });
      await settle(() => !!document.querySelector('input[aria-label="Stiffness"]'));
      const slider = document.querySelector<HTMLInputElement>('input[aria-label="Stiffness"]')!;
      expect(slider.disabled).toBe(true);
      expect(slider.closest(".bgctl")!.textContent).toContain("intensity⁻²");
    } finally {
      answer.header = saved;
    }
  });

  it("sends a Type switch alone and passes the server's answer on", async () => {
    // the server works out the registers' part (WP-2229): the graph sends no
    // arms, echoes what was released and freed, and drops what was ended
    const lines: string[] = [];
    const ondropped = vi.fn();
    app = mount(Background, { target: document.body, props: {
      head: "n1", say: (_kind: string, line: string) => lines.push(line), ondropped } });
    await settle(() => document.querySelectorAll(".chips .term").length === 3);
    const spline = [...document.querySelectorAll<HTMLButtonElement>('[aria-label="Type"] button')]
      .find((b) => b.textContent === "P-spline")!;
    spline.click();
    await settle(() => ondropped.mock.calls.length > 0);
    const [sent, label] = patchInstrument.mock.calls[0];
    expect(sent.background.kind).toBe("pspline");
    expect(label).toBe("background: pspline");
    expect(lines[0]).toBe('ref.unhold(["instrument.background.c1"])');
    expect(lines[1]).toMatch(/^instrument\.background = BackgroundPSpline\.for_range/);
    expect(lines[2]).toBe('ref.set_vary(["instrument.background.c0", "instrument.background.c1"], True)');
    const ended = ondropped.mock.calls[0][0] as (path: string) => boolean;
    expect(["instrument.background.c2", "instrument.background.c3"].map(ended)).toEqual([true, false]);
  });

  it("keeps the slider for the next arrow key, and sends the keys in between as one edit", async () => {
    // it was disabled while its own edit was on its way, which dropped the focus
    const before = patchInstrument.mock.calls.length;
    const lines: string[] = [];
    let land = () => {};
    patchInstrument.mockImplementationOnce(async () => {
      await new Promise<void>((r) => (land = r));
      return { node_id: "n2", instrument: {}, released: [], freed: [], ended: [] };
    });
    app = mount(Background, { target: document.body, props: {
      head: "n1", say: (_kind: string, line: string) => lines.push(line) } });
    await settle(() => document.querySelectorAll(".chips .term").length === 3);
    const slider = document.querySelector<HTMLInputElement>('input[aria-label="Terms"]')!;
    const press = (n: number) => {
      slider.value = String(n);
      slider.dispatchEvent(new Event("input", { bubbles: true }));
      slider.dispatchEvent(new Event("change", { bubbles: true }));
      flushSync();
    };
    const calls = () => patchInstrument.mock.calls.slice(before);
    press(4);
    await settle(() => calls().length === 1);
    expect([slider.disabled, slider.value]).toEqual([false, "4"]);
    press(5);
    press(6);
    expect([slider.disabled, slider.value]).toEqual([false, "6"]);
    expect(calls()).toHaveLength(1);
    land();
    await settle(() => calls().length === 2);
    expect(calls().map(([sent, label]) => [sent.background.coefficients.length, label]))
      .toEqual([[4, "background: 4 terms"], [6, "background: 6 terms"]]);
    await settle(() => lines.some((l) => l.includes("range(3)")));
  });

  it("names the current values at rest, and waits for a run", async () => {
    app = mount(Background, { target: document.body, props: { head: "n1" } });
    await settle(() => document.querySelectorAll(".chips .term").length === 3);
    expect(background).toHaveBeenLastCalledWith([]);
    expect(titleText()).toBe("");
    unmount(app);
    app = mount(Background, { target: document.body, props: { head: "n1", busy: true } });
    flushSync();
    expect(titleText()).toBe("waiting for the run");
  });

  it("carries no title, and writes the band's ± once (Yue, 2026-12-18)", async () => {
    // "drop the title completely, since it's aleady in the tab. Can we drop
    // the +- in the band size too? looks cluttered. Either use it once or not
    // at all."
    app = mount(Background, { target: document.body, props: { head: "n1" } });
    await settle(() => document.querySelectorAll(".chips .term").length === 3);
    expect(titleText()).toBe("");
    expect(document.querySelector(".bggraph")!.textContent).not.toContain("Background");
    const choices = () => [...document.querySelectorAll<HTMLButtonElement>('[aria-label="Band"] button')];
    const choice = (m: string) => choices().find((b) => b.textContent === m)!;
    // each choice names the half-width it draws (Yue, 2026-12-18: "The total
    // reads ± 3 ESD, but band drawn is indicated at X1. What does that mean?")
    expect(choices().map((b) => b.textContent)).toEqual(["3", "15", "60"]);
    expect(choices().map((b) => b.getAttribute("aria-label"))).toEqual(["±3 esd", "±15 esd", "±60 esd"]);
    const group = choice("3").closest(".vg")!;
    expect(group.textContent!.replace(/\s+/g, " ").trim()).toBe("Band ± 31560 esd");
    expect(group.textContent!.split("±")).toHaveLength(2);
    expect(group.getAttribute("title")).toContain("±3 esd");
    expect(choice("3").getAttribute("aria-pressed")).toBe("true");
    choice("15").click();
    flushSync();
    expect(choice("15").getAttribute("aria-pressed")).toBe("true");
    expect(titleText()).toBe("");
  });

  it("switches Type to a manual background through the server's seed (WP-2382)", async () => {
    const lines: string[] = [];
    const saved = answer.header;
    answer.header = { ...saved, manual_seed: { two_theta: [10, 15, 20], heights: [90, 80.5, 70] } } as any;
    try {
      app = mount(Background, { target: document.body, props: {
        head: "n1", say: (_kind: string, line: string) => lines.push(line) } });
      await settle(() => document.querySelectorAll(".chips .term").length === 3);
      const manual = [...document.querySelectorAll<HTMLButtonElement>('[aria-label="Type"] button')]
        .find((b) => b.textContent === "Manual")!;
      manual.click();
      await settle(() => patchInstrument.mock.calls.length > 0);
      const [sent, label] = patchInstrument.mock.calls[0];
      expect(label).toBe("background: manual");
      expect(sent.background).toEqual({
        kind: "manual", curve: "cubic", two_theta: [10, 15, 20],
        heights: [90, 80.5, 70].map((value) => ({ value, vary: true })) });
      await settle(() => lines.length > 1);
      expect(lines).toContain(
        "instrument.background = BackgroundManual.from_points([10.0, 15.0, 20.0], [90.0, 80.5, 70.0], vary=True)");
    } finally {
      answer.header = saved;
    }
  });

  it("offers a manual background's curve and carries a renumbered pending hold (WP-2382)", async () => {
    const saved = answer.header;
    const points = [10, 15, 20].map((two_theta, k) => ({
      path: `instrument.background.h${k}`, two_theta, height: 4, held: k === 1 }));
    answer.header = { ...saved, kind: "manual", curve: "cubic", points,
      terms: points.map((p) => ({ path: p.path, value: 4, esd: 0.1, vary: !p.held, held: p.held,
                                  refinable: true, held_because: null })) } as any;
    patchInstrument.mockImplementationOnce(async () => ({
      node_id: "n2", instrument: {}, released: ["instrument.background.h1"], freed: [],
      held: ["instrument.background.h2"],
      renamed: { "instrument.background.h1": "instrument.background.h2" },
      ended: ["instrument.background.h1", "instrument.background.h2"] }) as any);
    const lines: string[] = [];
    const onhold = vi.fn();
    const ondropped = vi.fn();
    try {
      app = mount(Background, { target: document.body, props: {
        head: "n1", holds: new Map([["instrument.background.h1", false]]), onhold, ondropped,
        say: (_kind: string, line: string) => lines.push(line) } });
      await settle(() => !!document.querySelector('[aria-label="Curve"]'));
      // a manual background offers no term chips, and its Type reads Manual
      expect(document.querySelector(".chips")).toBeNull();
      const pressed = document.querySelector<HTMLButtonElement>('[aria-label="Type"] [aria-pressed="true"]')!;
      expect(pressed.textContent).toBe("Manual");
      const words = [...document.querySelectorAll<HTMLButtonElement>('[aria-label="Curve"] button')];
      expect(words.map((b) => b.textContent)).toEqual(["Cubic spline", "Straight lines"]);
      expect(words[0].getAttribute("aria-pressed")).toBe("true");
      words[1].click();
      await settle(() => onhold.mock.calls.length > 0);
      const [sent, label] = patchInstrument.mock.calls[0];
      expect([sent.background.curve, label]).toEqual(["linear", "background: linear curve"]);
      expect(lines).toEqual(['ref.unhold(["instrument.background.h1"])',
                             'instrument.background.curve = "linear"',
                             'ref.hold(["instrument.background.h2"])']);
      // the pending release on h1 follows its point to h2, after the drop
      expect(ondropped).toHaveBeenCalledTimes(1);
      expect(onhold).toHaveBeenCalledWith("instrument.background.h2", false, true);
    } finally {
      answer.header = saved;
    }
  });

  it("says No band yet on a Pawley fit until the next Refine (Yue, 2026-12-24, WP-2368)", async () => {
    const saved = answer.header, band = answer.arrays.band_esd;
    answer.header = { ...saved, band_from: "fit", band_absent: "no finished fit" } as any;
    (answer.arrays as any).band_esd = null;
    const show = async (props: Record<string, unknown>, words: string) => {
      if (app) unmount(app);
      app = mount(Background, { target: document.body, props: { head: "n1", ...props } });
      await settle(() => document.querySelectorAll(".chips .term").length === 3);
      expect(titleText()).toBe(words);
    };
    try {
      await show({}, "No band yet");
      // the tooltip says the line whole, with the reason
      expect(document.querySelector(".gtitle")!.getAttribute("title"))
        .toMatch(/^No band until the next Refine\. /);
      // a pending hold keeps its Preview alone, and a watching window promises none
      await show({ holds: new Map([["instrument.background.c1", true]]) }, "Preview");
      await show({ watching: true }, "");
      // the fit's own band, once there is one
      answer.header = { ...saved, band_from: "fit" } as any;
      answer.arrays.band_esd = band;
      await show({}, "");
    } finally {
      answer.header = saved;
      answer.arrays.band_esd = band;
    }
  });

  it("gives No band yet up to a refused edit", async () => {
    const saved = answer.header, band = answer.arrays.band_esd;
    answer.header = { ...saved, band_from: "fit", band_absent: "no finished fit" } as any;
    (answer.arrays as any).band_esd = null;
    patchInstrument.mockImplementationOnce(async () => { throw new Error("refused"); });
    try {
      app = mount(Background, { target: document.body, props: { head: "n1" } });
      await settle(() => titleText() === "No band yet");
      [...document.querySelectorAll<HTMLButtonElement>('[aria-label="Type"] button')]
        .find((b) => b.textContent === "P-spline")!.click();
      await settle(() => titleText() === "Edit refused");
    } finally {
      answer.header = saved;
      answer.arrays.band_esd = band;
    }
  });

  it("draws no title and offers no band when the answer has none", async () => {
    const band = answer.arrays.band_esd;
    (answer.arrays as any).band_esd = null;
    try {
      app = mount(Background, { target: document.body, props: { head: "n1" } });
      await settle(() => document.querySelectorAll(".chips .term").length === 3);
      expect(titleText()).toBe("");
      expect([...document.querySelectorAll<HTMLButtonElement>('[aria-label="Band"] button')]
        .every((b) => b.disabled)).toBe(true);
    } finally {
      answer.arrays.band_esd = band;
    }
  });
});
