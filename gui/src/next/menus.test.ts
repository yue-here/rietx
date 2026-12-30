// @vitest-environment jsdom
// The rebuilt page's axes and its structural menus (WP-2216, the third PR).
//
// The axes carry no titles: a muted hint by each axis's ticks, an explanation
// on hover, and a menu of that axis's choices on a click, kept in the
// project's `ui` keys (the maintainer's ruling of 2026-11-11, "Yes, build
// it"). The Parameters panel's structural edits live in a phase band's ⋯ and
// an atom row's context menu (WP-2214 rows 121-131), and Free and Fix in the
// filter row's ⋯. Where the hints sit and how they look is a real browser's
// question (`tests/test_gui_layout_browser.py`); this pins the wiring.
import { flushSync, mount, tick, unmount } from "svelte";
import { fromStore, writable } from "svelte/store";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { pack } from "../test-curves";
import { GUARD } from "../test-guard";

const i32 = (a: number[]) => Int32Array.from(a);
let weighted = true;
const patchStructure = vi.fn(async (_s: unknown, _label?: string) => ({}));
const aniso = vi.fn(async (_p: string, _on: boolean) => ({}));
const patchParams = vi.fn(async (_b: unknown) => ({ parameters: ROWS, n_free: 1 }));
/** the phase's `methods` arm, and what a switch answers (WP-2393) */
const OPEN_CHOICES = { rietveld: { available: true, reason: null as string | null, restores_from: null as string | null },
                       pawley: { available: true, reason: null as string | null } };
let method: any = { phase: 0, method: "rietveld", choices: OPEN_CHOICES };
/** the phase's `features` arm (WP-2378) */
const OFF = { on: false, reason: null as string | null };
const NONE_ON = { stephens_strain: OFF, march_dollase: OFF, spherical_harmonics_texture: OFF, primary_extinction: OFF };
let features: any = NONE_ON;
const feature = vi.fn(async (_p: number, _f: string, _on: boolean, _ask?: unknown): Promise<any> => ({
  changed: true, structure: STRUCTURE, api_call: "structure.phases[0].extinction = 0.0" }));
/** the instrument's `features` arm, and whether its table holds a peak */
const SMOOTH = { on: null as string | null, reason: null as string | null };
let roughness = SMOOTH;
let withPeak = false;
const instrumentFeature = vi.fn(async (_f: string, _on: boolean, _ask?: unknown): Promise<any> => ({
  changed: true, instrument: {}, api_call: "instrument.geometry.surface_roughness = RoughnessSuortti()" }));
const setMethod = vi.fn(async (_phase: number, _m: string): Promise<any> => ({
  structure: STRUCTURE, restored_from: null, ticks: [], plan: null }));
const checkAtoms = vi.fn(async (_a: unknown) => ({}));
const patchInstrument = vi.fn(async (_m: unknown, _label?: string) => ({}));

const STRUCTURE = {
  phases: [{ name: "fluorapatite", space_group: "P 63/m",
             atoms: [{ label: "Ca1", species: "Ca", x: { value: 0.333 }, y: { value: 0.667 }, z: { value: 0 } },
                     { label: "F1", species: "F", x: { value: 0 }, y: { value: 0 }, z: { value: 0.25 } }] }],
};
const row = (path: string, vary = false) => ({
  path, value: 1, esd: null, lo: -Infinity, hi: Infinity, vary, refinable: true, locked: false,
  tie: null, held: false, held_because: "", help_key: "", mode_fixed: false,
});
const ROWS = [row("phases.0.scale", true), row("phases.0.atoms.Ca1.biso"), row("phases.0.atoms.F1.biso"),
              row("instrument.zero_shift")];
/** an extra peak in the table, where `withPeak` puts one */
const PEAK_ROWS = ["center", "area"].map((f) => row(`instrument.extra_components.0.${f}`));
let morePeaks: ReturnType<typeof row>[] = [];
/** F1 anisotropic on its 6-fold axis: two ADP DOFs (U33; U11 = U22 = 2U12) */
let withAdp = false;
const ADP_ROWS = [row("phases.0.atoms.F1.adp.0"), row("phases.0.atoms.F1.adp.1")];
/** the atoms' x rows, by which a reload knows an atom is still there */
let withX = false;
const X_ROWS = [row("phases.0.atoms.Ca1.x"), row("phases.0.atoms.F1.x")];
/** the stored atom of a phase with a cell and no atoms */
let placeholders: string[] = [];
/** a run holds the model: its rows carry no esd until it ends */
let running = false;
const rowsNow = () => [...ROWS, ...(withPeak ? PEAK_ROWS : []), ...morePeaks, ...(withX ? X_ROWS : []), ...(withAdp ? ADP_ROWS : [])]
  .filter((r) => !/atoms\.F1\./.test(r.path) || STRUCTURE.phases[0].atoms.length > 1);

vi.mock("../api", () => ({
  ApiError: class extends Error { code = ""; empty = false; busy = false; },
  api: {
    curves: async () => pack({ fit: true, weighted, stale: false, n_channels: 3, n_fitted: 3,
                               ticks: {}, tick_hkl: {} },
                             { two_theta: [10, 20, 30], y_obs: [5, 9, 4], kept: i32([0, 1, 2]),
                               fitted: i32([0, 1, 2]), y_calc: [5, 8, 4], delta: [0, 1, 0],
                               delta_raw: [0, 1, 0], cumulative_chi2: [0, 1, 1] }),
    spacegroups: async () => ({ space_groups: [] }),
    params: async () => ({ parameters: rowsNow(), n_free: 1, live: running }),
    patchParams: (b: unknown) => patchParams(b),
    checkAtoms: (a: unknown) => checkAtoms(a),
    structure: async () => ({ structure: STRUCTURE, sites: [
      { path: "phases.0.atoms.Ca1", aniso: false }, { path: "phases.0.atoms.F1", aniso: true,
        ...(withAdp ? { adp_paths: ADP_ROWS.map((r) => r.path),
                        adp_patterns: [[0, 0, 1, 0, 0, 0], [2, 2, 0, 1, 0, 0]] } : {}) }],
      symmetry: [], methods: [method], features: [features], placeholders }),
    setMethod: (phase: number, m: string) => setMethod(phase, m),
    symmetry: async () => ({ letters: [] }),
    patchStructure: (s: unknown, label?: string) => patchStructure(s, label),
    aniso: (p: string, on: boolean) => aniso(p, on),
    feature: (p: number, f: string, on: boolean, ask?: unknown) => feature(p, f, on, ask),
    patchInstrument: (m: unknown, label?: string) => patchInstrument(m, label),
    instrumentFeature: (f: string, on: boolean, ask?: unknown) => instrumentFeature(f, on, ask),
    instrument: async () => ({ features: { roughness }, instrument: {
      source: { kind: "xray_cw", polarization: { value: 0.5, vary: false },
                lines: [{ wavelength: { value: 1.5405, vary: false }, weight: { value: 1, vary: false } }] },
      geometry: { kind: "debye_scherrer", mu_r: null, capillary_radius_mm: null, packing_fraction: 0.6,
                  sample_displacement: { value: 0, vary: false },
                  axial_sl: { value: 0, vary: false }, axial_hl: { value: 0, vary: false } },
      zero_shift: { value: 0, vary: false } } }),
  },
}));

import { api, ApiError } from "../api";
import Instrument from "./Instrument.svelte";
import Params from "./Params.svelte";
import Pattern from "./Pattern.svelte";

let app: ReturnType<typeof mount> | null = null;

async function settle() {
  for (let i = 0; i < 24; i++) await tick();
  await new Promise((r) => requestAnimationFrame(() => r(null)));
  for (let i = 0; i < 4; i++) await tick();
  flushSync();
}

const named = (name: string) => [...document.querySelectorAll<HTMLElement>("button, [role=menuitem], [role=menuitemradio], [role=menuitemcheckbox]")]
  .find((b) => (b.getAttribute("aria-label") ?? b.textContent ?? "").trim() === name);
const menuLabels = () => [...document.querySelectorAll(".rx-menu [role^=menuitem]")]
  .map((b) => b.textContent!.trim());

beforeEach(() => {
  weighted = true;
  withAdp = false;
  withX = false;
  placeholders = [];
  running = false;
  patchStructure.mockClear();
  aniso.mockClear();
  feature.mockClear();
  features = NONE_ON;
  instrumentFeature.mockClear();
  roughness = SMOOTH;
  withPeak = false;
  morePeaks = [];
  patchParams.mockClear();
  checkAtoms.mockClear();
  patchInstrument.mockClear();
});

afterEach(() => {
  if (app) unmount(app);
  app = null;
  document.body.innerHTML = "";
});

describe("the Pattern graph's axes", () => {
  const onui = vi.fn();
  async function draw(ui: Record<string, unknown> | null = null) {
    onui.mockClear();
    app = mount(Pattern, { target: document.body,
      props: { result: { statistics: { rwp: 0.1, gof: 1.2 } }, plotKey: 1, projectPath: "/p.rex", ui, onui } });
    // the chart module is a chunk fetched on first draw, slower under the
    // whole suite's load than alone: wait for the axes it places
    await vi.waitFor(() => expect(document.querySelector("button.axis")).not.toBeNull(), GUARD);
    await settle();
  }

  it("draws no Intensity control on the title line", async () => {
    await draw();
    expect(document.querySelector(".ghead")!.textContent).not.toMatch(/Intensity|Square root/);
  });

  it("hints each axis's unit, the intensity's on square root at first", async () => {
    await draw();
    const hints = [...document.querySelectorAll(".hint")].map((h) => h.textContent!.trim());
    expect(hints).toEqual(["√", "Δ/σ", "° 2θ"]);
  });

  it("opens the intensity's three scales on a click and keeps the choice with the project", async () => {
    await draw();
    named("Intensity scale")!.click();
    flushSync();
    expect(menuLabels()).toEqual(["Linear", "Square root", "Log"]);
    named("Log")!.click();
    flushSync();
    expect(onui).toHaveBeenCalledWith({ intensity_scale: "log" });
    expect(document.querySelector(".rx-menu")).toBeNull();
    expect(document.querySelector("button.axis .hint")!.textContent).toBe("log");
  });

  it("offers the three differences today's page draws, and hints counts for Δ", async () => {
    await draw();
    named("Difference axis")!.click();
    flushSync();
    expect(menuLabels()).toEqual(["Difference in esd (Δ/σ)", "Difference in counts (Δ)", "Cumulative χ²"]);
    named("Difference in counts (Δ)")!.click();
    flushSync();
    expect(onui).toHaveBeenCalledWith({ difference: "delta" });
    expect(document.querySelectorAll(".hint")[1].textContent!.trim()).toBe("Δ");
  });

  it("opens on the project's remembered choices", async () => {
    await draw({ intensity_scale: "linear", difference: "cumulative" });
    const hints = [...document.querySelectorAll(".hint")].map((h) => h.textContent!.trim());
    expect(hints).toEqual(["", "Σχ²", "° 2θ"]);
  });

  it("says where σ comes from on focus, off the route's flag", async () => {
    await draw();
    named("Difference axis")!.dispatchEvent(new FocusEvent("focus"));
    flushSync();
    expect(document.querySelector("#axis-tip")!.textContent).toContain("σ from the file.");
    unmount(app!);
    weighted = false;
    await draw();
    named("Difference axis")!.dispatchEvent(new FocusEvent("focus"));
    flushSync();
    expect(document.querySelector("#axis-tip")!.textContent).toContain("σ from Poisson counting statistics.");
  });
});

describe("the Parameters panel's menus", () => {
  const onmoved = vi.fn();
  async function open() {
    onmoved.mockClear();
    app = mount(Params, { target: document.body, props: { head: "n1", onmoved } });
    await settle();
  }

  it("holds Free and Fix in the filter row's ⋯", async () => {
    await open();
    expect(named("Free 2")).toBeUndefined();
    named("Free or fix")!.click();
    flushSync();
    expect(menuLabels()).toEqual(["Free all 3", "Stop refining all 1"]);
    named("Stop refining all 1")!.click();
    for (let i = 0; i < 4; i++) await tick();
    expect(patchParams).toHaveBeenCalledWith({ vary: { "*": false } });
  });

  it("puts the structural edits in the phase band's ⋯", async () => {
    await open();
    named("fluorapatite actions")!.click();
    flushSync();
    expect(menuLabels()).toEqual(["Rename…", "Add atom…", "Anisotropic strain", "Preferred orientation",
                                  "Extinction", "Replace from CIF…"]);
    // a phase band and the Instrument band carry one each
    expect(document.querySelectorAll(".band button.ib").length).toBe(2);
  });

  /** Add atom… from the phase band, filled in and sent; the atoms it left */
  async function addAl1(): Promise<string[]> {
    named("fluorapatite actions")!.click();
    flushSync();
    named("Add atom…")!.click();
    flushSync();
    for (const [name, value] of [["Label", "Al1"], ["Species", "Al"]]) {
      const box = [...document.querySelectorAll<HTMLInputElement>("label input")]
        .find((i) => i.closest("label")!.textContent!.trim() === name)!;
      box.value = value;
      box.dispatchEvent(new Event("input", { bubbles: true }));
    }
    flushSync();
    named("Add")!.click();
    await settle();
    return (patchStructure.mock.calls.at(-1)![0] as any).phases[0].atoms.map((a: any) => a.label);
  }

  it("adds an atom after the ones the phase has", async () => {
    await open();
    expect(await addAl1()).toEqual(["Ca1", "F1", "Al1"]);
  });

  it("shows no row for a placeholder atom, and the first atom added takes its place", async () => {
    placeholders = ["phases.0.atoms.Ca1"];
    const atoms = STRUCTURE.phases[0].atoms;
    const real = atoms.splice(1);          // the placeholder alone, as the server stores it
    try {
      await open();
      expect(document.body.textContent).toContain("Zero shift");
      expect(document.body.textContent).not.toMatch(/Wyckoff|Species/);
      expect([...document.querySelectorAll<HTMLInputElement>("input")].map((i) => i.value)).not.toContain("Ca1");
      expect(await addAl1()).toEqual(["Al1"]);
    } finally {
      atoms.push(...real);
    }
  });

  describe("the method on the phase band (WP-2393)", () => {
    afterEach(() => { method = { phase: 0, method: "rietveld", choices: OPEN_CHOICES }; setMethod.mockClear(); });
    const word = () => document.querySelector<HTMLElement>(".band .method")!;
    const radios = () => [...document.querySelectorAll<HTMLElement>("[role=menuitemradio]")];

    it("tick the phase's method and switch it on a click", async () => {
      await open();
      expect(word().textContent!.trim()).toBe("Rietveld");
      word().click();
      flushSync();
      expect(radios().map((r) => r.getAttribute("aria-checked"))).toEqual(["true", "false"]);
      method = { ...method, method: "pawley" };
      radios()[1].click();
      await settle();
      expect(setMethod).toHaveBeenCalledWith(0, "pawley");
      expect(onmoved).toHaveBeenCalled();
      expect(word().textContent!.trim()).toBe("Pawley");
    });

    it("leave the phase alone when its own method is chosen again", async () => {
      await open();
      word().click();
      flushSync();
      radios()[0].click();
      await settle();
      expect(setMethod).not.toHaveBeenCalled();
    });

    it("grey Rietveld for a cell with no atoms, and refuse it in the server's words", async () => {
      const reason = "This phase has a cell and no atoms. Add them from a CIF.";
      method = { phase: 0, method: "pawley", choices: {
        rietveld: { available: false, reason, restores_from: null }, pawley: { available: true, reason: null } } };
      await open();
      word().click();
      flushSync();
      expect(radios()[0].getAttribute("aria-disabled")).toBe("true");
      expect(radios()[0].title).toBe(reason);
      radios()[0].click();
      await settle();
      expect(setMethod).not.toHaveBeenCalled();
      expect(document.querySelector("p.bad")!.textContent).toBe(reason);
    });

    it("reach the palette as the method the phase is not on", async () => {
      await open();
      expect((app as any).menuRows().map((r: any) => r.label)).toEqual([
        "Fit by Pawley", "Anisotropic strain", "Preferred orientation", "Extinction"]);
      (app as any).runMenuRow("0:method:pawley");
      await settle();
      expect(setMethod).toHaveBeenCalledWith(0, "pawley");
    });
  });

  describe("the space group on the phase band (WP-2393)", () => {
    const symbol = () => document.querySelector<HTMLElement>(".band .sgb")!;

    it("opens the dialog that changes it, and folds nothing", async () => {
      await open();
      const fold = document.querySelector<HTMLElement>(".band .bt")!;
      const was = fold.getAttribute("aria-expanded");
      symbol().click();
      await settle();
      expect(document.querySelector("[role=dialog] h2")!.textContent).toContain("space group of phase 'fluorapatite'");
      expect(fold.getAttribute("aria-expanded")).toBe(was);
    });

    it("says why it waits while an edit is pending", async () => {
      await open();
      document.querySelector<HTMLInputElement>('.row[data-row="phases.0.scale"] input.vary')!.click();
      flushSync();
      symbol().click();
      await settle();
      expect(document.querySelector("[role=dialog]")).toBeNull();
      expect(document.querySelector("p.bad")!.textContent).toBe("Apply or revert the pending edits first");
    });
  });

  it("opens the Instrument dialog from the Instrument band's ⋯ (WP-2218)", async () => {
    await open();
    named("Instrument actions")!.click();
    flushSync();
    expect(menuLabels()).toEqual(["Source and geometry…", "Surface roughness",
                                  "Add a broad background peak…", "Add an extra peak…"]);
    named("Source and geometry…")!.click();
    await settle();
    expect(document.querySelector("[role=dialog] h2")!.textContent).toBe("Instrument");
    expect(document.querySelector("[data-field='geometry.axial_sl']")).not.toBeNull();
  });

  describe("the instrument's surface roughness and peaks (WP-2378)", () => {
    const pick = (name: string) => {
      named("Instrument actions")!.click();
      flushSync();
      named(name)!.click();
      flushSync();
    };
    const fill = (values: string[]) => {
      const form = document.querySelector<HTMLFormElement>("form.ask")!;
      const inputs = [...form.querySelectorAll("input")];
      expect(inputs).toHaveLength(values.length);
      inputs.forEach((box, i) => { box.value = values[i]; box.dispatchEvent(new Event("input", { bubbles: true })); });
      form.requestSubmit();
    };
    const wait = async () => { for (let i = 0; i < 8; i++) await tick(); };

    it("switch a roughness on, change it, and take it off by its tick or None", async () => {
      await open();
      pick("Surface roughness");
      named("Suortti")!.click();
      await settle();
      expect(instrumentFeature).toHaveBeenLastCalledWith("suortti", true, {});
      expect(onmoved).toHaveBeenCalled();
      (app as any).runInstrumentRow("roughness:none");
      await wait();
      expect(instrumentFeature).toHaveBeenCalledTimes(1);   // it is off already
    });

    it("take it off by its own tick or by None", async () => {
      roughness = { on: "pitschke", reason: null };
      await open();
      for (const name of ["Pitschke", "None"]) {
        pick("Surface roughness");
        named(name)!.click();
        await settle();
        expect(instrumentFeature).toHaveBeenLastCalledWith("pitschke", false, {});
      }
      pick("Surface roughness");
      named("Suortti")!.click();
      await settle();
      expect(instrumentFeature).toHaveBeenLastCalledWith("suortti", true, {});
    });

    it("refuse a roughness this instrument has none of, in the server's words", async () => {
      roughness = { on: null, reason: "Needs a flat plate." };
      await open();
      named("Instrument actions")!.click();
      flushSync();
      const item = named("Surface roughness")!;
      expect([item.getAttribute("aria-disabled"), item.title]).toEqual(["true", "Needs a flat plate."]);
      item.click();
      flushSync();
      expect(instrumentFeature).not.toHaveBeenCalled();
      expect(document.querySelector("p.bad")!.textContent).toBe("Needs a flat plate.");
    });

    it("ask where a peak goes, keep a refusal in the form, and send no empty box as 0", async () => {
      await open();
      pick("Add a broad background peak…");
      expect([...document.querySelectorAll("form.ask label span")].map((l) => l.textContent)).toEqual(["2θ", "Height"]);
      instrumentFeature.mockRejectedValueOnce(new Error("2θ must be a number of degrees."));
      fill(["", "300"]);
      await wait();
      expect(instrumentFeature).toHaveBeenLastCalledWith("hump", true, { two_theta: NaN, height: 300 });
      expect(document.querySelector("form.ask .bad")!.textContent).toBe("2θ must be a number of degrees.");
      fill(["25", "300"]);
      await settle();
      expect(instrumentFeature).toHaveBeenLastCalledWith("hump", true, { two_theta: 25, height: 300 });
      expect(document.querySelector("form.ask")).toBeNull();
      pick("Add an extra peak…");
      fill(["31.2"]);
      await settle();
      expect(instrumentFeature).toHaveBeenLastCalledWith("peak", true, { two_theta: 31.2 });
    });

    it("delete a peak from its own row's ⋯ and its right-click", async () => {
      withPeak = true;
      await open();
      const head = document.querySelector<HTMLElement>('[data-group="instrument.extra_components.0"]')!;
      named("Extra peak at 1° actions")!.click();
      flushSync();
      expect(menuLabels()).toEqual(["Delete"]);
      named("Delete")!.click();
      await settle();
      expect(instrumentFeature).toHaveBeenLastCalledWith("peak", false, { index: 0 });
      head.dispatchEvent(new MouseEvent("contextmenu", { bubbles: true, cancelable: true, clientX: 9, clientY: 9 }));
      flushSync();
      expect(menuLabels()).toEqual(["Delete"]);
      // no other group has a menu
      expect(document.querySelectorAll(".head .more")).toHaveLength(1);
    });

    it("carry a tick made while a delete is on its way to the peak it was made on", async () => {
      withPeak = true;
      const later = (i: number, value: number) => ["center", "area"].map((f) => ({
        ...row(`instrument.extra_components.${i}.${f}`), value }));
      morePeaks = [...later(1, 2), ...later(2, 3)];
      await open();
      let land = (_: unknown) => {};
      instrumentFeature.mockImplementationOnce(() => new Promise((r) => { land = r; }));
      named("Extra peak at 1° actions")!.click();
      flushSync();
      named("Delete")!.click();
      flushSync();
      const box = (i: number) => document.querySelector<HTMLInputElement>(
        `.row[data-row="instrument.extra_components.${i}.area"] input.vary`)!;
      box(1).click();
      flushSync();
      withPeak = false;
      morePeaks = [...later(0, 2), ...later(1, 3)];
      land({ changed: true, instrument: {}, api_call: "del instrument.extra_components[0]" });
      await settle();
      expect([box(0).checked, box(1).checked]).toEqual([true, false]);
    });

    it("delete nothing where the peaks changed while the menu was open", async () => {
      withPeak = true;
      await open();
      named("Extra peak at 1° actions")!.click();
      flushSync();
      withPeak = false;
      void (app as any).runInstrumentRow("roughness:suortti");   // it reloads the table
      await settle();
      instrumentFeature.mockClear();
      named("Delete")!.click();
      flushSync();
      expect(instrumentFeature).not.toHaveBeenCalled();
      expect(document.querySelector("p.bad")!.textContent).toContain("Open it again");
    });

    it("wait for a pending edit, which a renumbered peak would take", async () => {
      withPeak = true;
      await open();
      document.querySelector<HTMLInputElement>('.row[data-row="phases.0.scale"] input.vary')!.click();
      flushSync();
      named("Extra peak at 1° actions")!.click();
      flushSync();
      expect((named("Delete") as HTMLButtonElement).disabled).toBe(true);
      expect(named("Delete")!.title).toBe("Apply or revert the pending edits first");
    });

    it("answer the filter by name", async () => {
      await open();
      const box = document.querySelector<HTMLInputElement>("#param-filter")!;
      box.value = "suortti";
      box.dispatchEvent(new Event("input", { bubbles: true }));
      await settle();
      named("Add Suortti surface roughness")!.click();
      await settle();
      expect(instrumentFeature).toHaveBeenLastCalledWith("suortti", true, {});
    });
  });

  describe("the Instrument dialog's Apply (WP-2218)", () => {
    const onclose = vi.fn();
    const onlanded = vi.fn();
    function dialog() {
      onclose.mockClear();
      onlanded.mockClear();
      app = mount(Instrument, { target: document.body,
        props: { rows: [row("instrument.polarization") as any], onclose, onlanded } });
    }
    function typeInto(path: string, value: string) {
      const input = document.querySelector<HTMLInputElement>(`[data-field='${path}']`)!;
      input.value = value;
      // svelte delegates `oninput` to the root, so the event must bubble
      input.dispatchEvent(new Event("input", { bubbles: true }));
      flushSync();
    }
    const submit = () => document.querySelector<HTMLFormElement>("[role=dialog] form")!.requestSubmit();
    const escape = () => window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));

    it("sends what landed once: a refused set_values leaves only the values to send again", async () => {
      dialog();
      await settle();
      typeInto("geometry.axial_sl", "0.015");
      typeInto("source.polarization", "0.6");
      patchParams.mockRejectedValueOnce(new Error("refused"));
      submit();
      await settle();
      expect(patchInstrument).toHaveBeenCalledTimes(1);
      expect(document.querySelector("[role=dialog] .reason")!.textContent).toBe("refused");
      expect(onlanded).toHaveBeenCalled();
      expect(onclose).not.toHaveBeenCalled();
      expect(document.querySelector("[data-field='geometry.axial_sl']")!.classList
        .contains("edited")).toBe(false);
      submit();
      await settle();
      expect(patchInstrument).toHaveBeenCalledTimes(1);
      expect(patchParams).toHaveBeenCalledTimes(2);
      expect(onclose).toHaveBeenCalled();
    });

    it("stays open while a verb is in flight, so its refusal has somewhere to land", async () => {
      dialog();
      await settle();
      let release = () => {};
      patchInstrument.mockImplementationOnce(() => new Promise((r) => { release = () => r({}); }));
      typeInto("geometry.axial_sl", "0.015");
      submit();
      await settle();
      escape();
      expect(onclose).not.toHaveBeenCalled();
      expect(document.querySelector<HTMLButtonElement>("[role=dialog] button.ghost")!.disabled)
        .toBe(true);
      release();
      await settle();
      expect(onclose).toHaveBeenCalledTimes(1);
    });
  });

  it("renames a phase through one whole-model edit", async () => {
    await open();
    named("fluorapatite actions")!.click();
    flushSync();
    named("Rename…")!.click();
    flushSync();
    const input = document.querySelector<HTMLInputElement>("form.ask input")!;
    input.value = "apatite";
    input.dispatchEvent(new Event("input"));
    document.querySelector<HTMLFormElement>("form.ask")!.requestSubmit();
    for (let i = 0; i < 8; i++) await tick();
    expect(patchStructure).toHaveBeenCalledTimes(1);
    expect((patchStructure.mock.calls[0][0] as any).phases[0].name).toBe("apatite");
    expect(onmoved).toHaveBeenCalled();
  });

  it("switches a phase's corrections from its ⋯ menu (WP-2378)", async () => {
    features = { ...NONE_ON, stephens_strain: { on: true, reason: null },
                 primary_extinction: { on: false, reason: "No intensities." } };
    await open();
    named("fluorapatite actions")!.click();
    flushSync();
    expect(menuLabels()).toEqual(["Rename…", "Add atom…", "Anisotropic strain", "Preferred orientation",
                                  "Extinction", "Replace from CIF…"]);
    expect(named("Anisotropic strain")!.getAttribute("aria-checked")).toBe("true");
    named("Anisotropic strain")!.click();
    for (let i = 0; i < 8; i++) await tick();
    expect(feature).toHaveBeenCalledWith(0, "stephens_strain", false, {});

    // one that cannot be added says why and sends nothing
    feature.mockClear();
    named("fluorapatite actions")!.click();
    flushSync();
    named("Extinction")!.click();
    flushSync();
    expect(feature).not.toHaveBeenCalled();
    expect(document.querySelector("p.bad")!.textContent).toBe("No intensities.");
  });

  it("offers the correction a filter names and no row matches", async () => {
    await open();
    const type = async (text: string) => {
      const box = document.querySelector<HTMLInputElement>("#param-filter")!;
      box.value = text;
      box.dispatchEvent(new Event("input", { bubbles: true }));
      await settle();
    };
    await type("anisotropic");
    expect(document.querySelector("p.pad")!.textContent).toContain("Nothing matches");
    named("Add anisotropic strain")!.click();
    for (let i = 0; i < 8; i++) await tick();
    expect(feature).toHaveBeenCalledWith(0, "stephens_strain", true, {});
    await type("march-dollase");
    named("Add March–Dollase…")!.click();
    flushSync();
    const form = document.querySelector<HTMLFormElement>("form.ask")!;
    expect([...form.querySelectorAll("input")].map((i) => i.value)).toEqual(["0", "0", "1"]);
    form.requestSubmit();
    for (let i = 0; i < 8; i++) await tick();
    expect(feature).toHaveBeenLastCalledWith(0, "march_dollase", true, { axis: [0, 0, 1] });
  });

  it("opens an atom's menu on right-click, with its ADP state ticked", async () => {
    await open();
    const rows = document.querySelectorAll<HTMLTableRowElement>("tr[data-atom]");
    rows[1].dispatchEvent(new MouseEvent("contextmenu", { bubbles: true, cancelable: true, clientX: 50, clientY: 60 }));
    flushSync();
    expect(menuLabels()).toEqual(["Anisotropic ADPs", "Delete"]);
    expect(named("Anisotropic ADPs")!.getAttribute("aria-checked")).toBe("true");
    named("Anisotropic ADPs")!.click();
    for (let i = 0; i < 4; i++) await tick();
    expect(aniso).toHaveBeenCalledWith("phases.0.atoms.F1", false);
  });

  it("opens the same atom menu from the row's ⋯, the clue a one-button trackpad needs", async () => {
    await open();
    const more = named("F1 actions")!;
    expect(more.getAttribute("aria-haspopup")).toBe("menu");
    more.click();
    flushSync();
    expect(menuLabels()).toEqual(["Anisotropic ADPs", "Delete"]);
    expect(more.getAttribute("aria-expanded")).toBe("true");
    // a second press on the same ⋯ closes it, as every menu button does
    more.click();
    flushSync();
    expect(menuLabels()).toEqual([]);
  });

  it("draws an anisotropic atom's U^ij as the upper triangle, tied elements named", async () => {
    withAdp = true;
    await open();
    const cell = (u: string) => document.querySelector<HTMLElement>(`.atomtab [data-u="${u}"]`)!;
    // U₁₁ is free at twice its DOF (the basis is (2, 2, 0, 1, 0, 0)), U₃₃ free
    expect(cell("U₁₁").querySelector("button.ink")!.getAttribute("data-path")).toBe("phases.0.atoms.F1.adp.1");
    expect(cell("U₁₁").querySelector("button.ink")!.textContent!.replace(/\s/g, "")).toBe("2");
    // each element is named on screen, and no element carries a box of its
    // own: the matrix's one box frees the tensor (2026-12-17)
    expect(cell("U₃₃").querySelector(".ul")!.textContent).toBe("U₃₃");
    expect(cell("U₂₂").querySelector(".ul")!.textContent).toBe("U₂₂");
    expect(document.querySelector(".atomtab tr.uij input.vary:not([aria-label*='whole'])")).toBeNull();
    expect(cell("U₂₂").querySelector(".rel")!.textContent).toBe("= U₁₁");
    expect(cell("U₁₂").querySelector(".rel")!.textContent).toBe("= ½U₁₁");
    expect(cell("U₂₃").querySelector(".rel")!.textContent).toBe("0");
    // tied elements carry no value to edit
    expect(cell("U₂₂").querySelector("input, button")).toBeNull();
    // the lower triangle is empty: three rows of three cells under x, y, z
    const rows = [...document.querySelectorAll<HTMLTableRowElement>("tr.uij")];
    expect(rows.map((r) => [...r.querySelectorAll("td.v")].map((td) => td.querySelector("[data-u]")?.getAttribute("data-u") ?? "")))
      .toEqual([["U₁₁", "U₁₂", "U₁₃"], ["", "U₂₂", "U₂₃"], ["", "", "U₃₃"]]);
    // the unit is one cell spanning the three rows, so it stands centred
    // beside the whole matrix (round 3, 2026-12-18), and every row keeps the
    // atom row's column count
    const units = [...document.querySelectorAll<HTMLTableCellElement>("tr.uij td")]
      .filter((td) => td.textContent!.trim() === "Å²");
    expect(units.map((td) => td.rowSpan)).toEqual([3]);
    const width = (tr: HTMLTableRowElement) => [...tr.cells].reduce((n, td) => n + td.colSpan, 0);
    const atomRow = rows[0].previousElementSibling as HTMLTableRowElement;
    expect(rows.map((r, i) => width(r) + (i ? 1 : 0))).toEqual([width(atomRow), width(atomRow), width(atomRow)]);
  });

  it("types a U^ij element at its own scale and sends its DOF's value", async () => {
    withAdp = true;
    await open();
    const ink = () => document.querySelector<HTMLElement>('.atomtab [data-u="U₁₁"] button.ink')!;
    ink().click();
    flushSync();
    const editor = document.querySelector<HTMLInputElement>("input.editor")!;
    // the editor opens on the element's value, twice the DOF's 1
    expect(editor.value).toBe("2");
    editor.value = "0.03";
    editor.dispatchEvent(new Event("input"));
    editor.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    flushSync();
    expect(ink().textContent!.replace(/\s/g, "")).toBe("0.03");
    // reopening shows what was typed, not the DOF's half of it
    ink().click();
    flushSync();
    expect(document.querySelector<HTMLInputElement>("input.editor")!.value).toBe("0.03");
    document.querySelector<HTMLInputElement>("input.editor")!.dispatchEvent(
      new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    flushSync();
    const params = app as unknown as { apply: () => Promise<boolean> };
    await params.apply();
    expect((patchParams.mock.calls[0][0] as any).values).toEqual({ "phases.0.atoms.F1.adp.1": 0.015 });
  });

  it("deletes an atom at once", async () => {
    await open();
    document.querySelector("tr[data-atom]")!.dispatchEvent(
      new MouseEvent("contextmenu", { bubbles: true, cancelable: true, clientX: 5, clientY: 5 }));
    flushSync();
    named("Delete")!.click();
    for (let i = 0; i < 8; i++) await tick();
    const sent = patchStructure.mock.calls[0][0] as any;
    expect(sent.phases[0].atoms.map((a: any) => a.label)).toEqual(["F1"]);
  });

  it("selects an atom row on a click, and Delete deletes that atom (row 131)", async () => {
    await open();
    const rows = () => document.querySelectorAll<HTMLTableRowElement>("tr[data-atom]");
    rows()[1].querySelector<HTMLElement>("td.aname")!.click();
    flushSync();
    expect(rows()[1].classList.contains("sel")).toBe(true);
    expect(document.activeElement).toBe(rows()[1]);
    // Esc clears the selection, and Delete on no selection deletes nothing
    rows()[1].dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    flushSync();
    expect(rows()[1].classList.contains("sel")).toBe(false);
    rows()[1].querySelector<HTMLElement>("td.aname")!.click();
    flushSync();
    // a Mac keyboard's delete key sends Backspace
    rows()[1].dispatchEvent(new KeyboardEvent("keydown", { key: "Backspace", bubbles: true, cancelable: true }));
    for (let i = 0; i < 8; i++) await tick();
    expect(patchStructure).toHaveBeenCalledTimes(1);
    const sent = patchStructure.mock.calls[0][0] as any;
    expect(sent.phases[0].atoms.map((a: any) => a.label)).toEqual(["Ca1"]);
    expect(patchStructure.mock.calls[0][1]).toBe("removed F1");
  });

  it("deletes the atom it named where the fresh read lists them otherwise (WP-2140)", async () => {
    await open();
    const moved = structuredClone(await api.structure());
    moved.structure.phases[0].atoms.reverse();
    vi.spyOn(api, "structure").mockResolvedValueOnce(moved);
    const row = document.querySelectorAll<HTMLTableRowElement>("tr[data-atom]")[1];
    row.querySelector<HTMLElement>("td.aname")!.click();
    flushSync();
    row.dispatchEvent(new KeyboardEvent("keydown", { key: "Delete", bubbles: true, cancelable: true }));
    for (let i = 0; i < 8; i++) await tick();
    const sent = patchStructure.mock.calls[0][0] as any;
    expect(sent.phases[0].atoms.map((a: any) => a.label)).toEqual(["Ca1"]);
  });

  it("heads the position's three columns x, y and z under Position", async () => {
    await open();
    const head = document.querySelector(".atomtab thead")!;
    const rows = [...head.querySelectorAll("tr")];
    expect(rows).toHaveLength(2);
    expect(rows[0].textContent!.trim()).toBe("Position");
    expect([...rows[1].querySelectorAll("th.axis")].map((th) => th.textContent!.trim()))
      .toEqual(["x", "y", "z"]);
    expect([...rows[1].querySelectorAll("th")].map((th) => th.textContent!.trim()))
      .toEqual(["Atom", "Species", "Wyckoff", "", "x", "y", "z", "Occ", "Biso Å²"]);
  });

  it("frees or fixes the whole tensor with the matrix's one box", async () => {
    withAdp = true;
    await open();
    const box = () => document.querySelector<HTMLInputElement>('.atomtab tr.uij input[aria-label="refine F1\'s whole Uij"]')!;
    expect(box().checked).toBe(false);
    box().click();
    flushSync();
    expect(box().checked).toBe(true);
    const params = app as unknown as { apply: () => Promise<boolean> };
    await params.apply();
    // exactly the site's DOFs, phases.0.atoms.F1.adp.*, and nothing else
    expect(Object.keys((patchParams.mock.calls[0][0] as any).vary).sort())
      .toEqual(ADP_ROWS.map((r) => r.path).sort());
    expect(Object.values((patchParams.mock.calls[0][0] as any).vary).every((v) => v === true)).toBe(true);
  });

  it("folds the matrix away under its head, which keeps the box (WP-2388)", async () => {
    withAdp = true;
    await open();
    const head = () => named("F1 Uij")!;
    expect(head().getAttribute("aria-expanded")).toBe("true");
    head().click();
    flushSync();
    expect(head().getAttribute("aria-expanded")).toBe("false");
    expect(document.querySelectorAll("tr.uij")).toHaveLength(1);
    expect(document.querySelector(".atomtab [data-u]")).toBeNull();
    const box = document.querySelector<HTMLInputElement>('input[aria-label="refine F1\'s whole Uij"]')!;
    box.click();
    flushSync();
    expect(document.querySelector("tr.uij")!.textContent).toContain("2 free");
    head().click();
    flushSync();
    expect(document.querySelectorAll("tr.uij")).toHaveLength(3);
  });

  it("frees one element at a time from the matrix's own menu", async () => {
    withAdp = true;
    await open();
    const more = named("F1 Uij actions")!;
    expect(more.getAttribute("aria-haspopup")).toBe("menu");
    more.click();
    flushSync();
    expect(menuLabels()).toEqual(["Refine U₁₁", "Refine U₃₃"]);
    named("Refine U₃₃")!.click();
    flushSync();
    // a menu of checkboxes stays open while you tick
    expect(named("Refine U₃₃")!.getAttribute("aria-checked")).toBe("true");
    expect(named("Refine U₁₁")!.getAttribute("aria-checked")).toBe("false");
    const box = document.querySelector<HTMLInputElement>('.atomtab tr.uij input.vary')!;
    expect(box.indeterminate).toBe(true);
    // a right-click on any of the matrix's rows opens the same menu
    more.click();
    flushSync();
    document.querySelectorAll("tr.uij")[2].dispatchEvent(
      new MouseEvent("contextmenu", { bubbles: true, cancelable: true, clientX: 40, clientY: 40 }));
    flushSync();
    expect(menuLabels()).toEqual(["Refine U₁₁", "Refine U₃₃"]);
  });

  it("leaves a held or unfreeable element out of the tensor's box, and greys it in the menu", async () => {
    withAdp = true;
    // U₃₃'s DOF is held; U₁₁'s is fixed by the mode, so the table will not free it
    ADP_ROWS[0].held = true;
    ADP_ROWS[0].held_because = "held";
    ADP_ROWS[1].refinable = false;
    ADP_ROWS[1].held_because = "fixed by the intensity mode";
    try {
      await open();
      // nothing left for the box to free: the matrix carries none
      expect(document.querySelector(".atomtab tr.uij input.vary")).toBeNull();
      named("F1 Uij actions")!.click();
      flushSync();
      const item = (label: string) => named(label)!;
      expect(item("Refine U₁₁").getAttribute("aria-disabled") === "true"
        || (item("Refine U₁₁") as HTMLButtonElement).disabled).toBe(true);
      expect(item("Refine U₁₁").title).toBe("fixed by the intensity mode");
      expect(item("Refine U₃₃").title).toBe("held");
    } finally {
      ADP_ROWS[0].held = false;
      ADP_ROWS[0].held_because = "";
      ADP_ROWS[1].refinable = true;
      ADP_ROWS[1].held_because = "";
    }
  });

  it("takes a shift-range down the U^ij lines' values", async () => {
    withAdp = true;
    await open();
    const ink = (k: number) => document.querySelector<HTMLElement>(`button.ink[data-path="phases.0.atoms.F1.adp.${k}"]`)!;
    ink(0).click();
    flushSync();
    // a real shift-click: the press, then the click it swallows
    ink(1).dispatchEvent(new MouseEvent("mousedown", { shiftKey: true, bubbles: true, cancelable: true }));
    ink(1).dispatchEvent(new MouseEvent("click", { shiftKey: true, bubbles: true, cancelable: true }));
    flushSync();
    expect(ink(0).classList.contains("picked") && ink(1).classList.contains("picked")).toBe(true);
  });

  it("leaves a key pressed in a row's own control to that control", async () => {
    await open();
    const row = document.querySelectorAll<HTMLTableRowElement>("tr[data-atom]")[1];
    const control = row.querySelector<HTMLElement>("input, button")!;
    control.dispatchEvent(new KeyboardEvent("keydown", { key: "Backspace", bubbles: true, cancelable: true }));
    for (let i = 0; i < 4; i++) await tick();
    expect(patchStructure).not.toHaveBeenCalled();
  });

  it("deletes no atom by key while edits are pending, and says why", async () => {
    await open();
    document.querySelector<HTMLButtonElement>("button.ink")!.click();
    flushSync();
    const editor = document.querySelector<HTMLInputElement>("input.editor")!;
    editor.value = "3";
    editor.dispatchEvent(new Event("input"));
    editor.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    flushSync();
    const atom = document.querySelector<HTMLTableRowElement>("tr[data-atom]")!;
    atom.querySelector<HTMLElement>("td.aname")!.click();
    flushSync();
    atom.dispatchEvent(new KeyboardEvent("keydown", { key: "Delete", bubbles: true, cancelable: true }));
    for (let i = 0; i < 4; i++) await tick();
    expect(patchStructure).not.toHaveBeenCalled();
    expect(document.querySelector(".params p.bad")!.textContent)
      .toBe("Ca1 is not deleted: apply or revert the pending edits first.");
  });

  it("waits while edits are pending, and says why", async () => {
    await open();
    document.querySelector<HTMLButtonElement>("button.ink")!.click();
    flushSync();
    const editor = document.querySelector<HTMLInputElement>("input.editor")!;
    editor.value = "3";
    editor.dispatchEvent(new Event("input"));
    editor.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    flushSync();
    named("fluorapatite actions")!.click();
    flushSync();
    const rename = named("Rename…") as HTMLButtonElement;
    expect(rename.disabled).toBe(true);
    expect(rename.title).toBe("Apply or revert the pending edits first");
  });
});

// The maintainer, 2026-12-19: "Why do we make it so that we have to click the
// 3 dots to change the atom species and label? Would it be better to just make
// these editable fields?"
describe("an atom's label and species, typed in its row (WP-2388)", () => {
  async function open(props: Record<string, unknown> = {}) {
    app = mount(Params, { target: document.body, props: Object.defineProperties(
      { head: "n1", onmoved: () => {} }, Object.getOwnPropertyDescriptors(props)) });
    await settle();
  }
  const F1 = "phases.0.atoms.F1";
  const cell = (path: string) => document.querySelector<HTMLElement>(`.ink.name[data-path="${path}"]`)!;
  const editor = () => document.querySelector<HTMLInputElement>("input.editor");
  const panel = () => app as unknown as { apply: () => Promise<boolean>; revert: () => void; draft: () => any };
  async function type(path: string, text: string, key: string, shiftKey = false) {
    if (editor()?.getAttribute("aria-label") !== path.split(".").at(-1)) cell(path).click();
    await settle();
    editor()!.value = text;
    editor()!.dispatchEvent(new Event("input"));
    editor()!.dispatchEvent(new KeyboardEvent("keydown", { key, shiftKey, bubbles: true, cancelable: true }));
    await settle();
  }

  it("is pending until Apply, and lands with the numbers in one request", async () => {
    await open();
    await type(`${F1}.label`, "F2", "Enter");
    expect(editor()).toBeNull();
    expect(cell(`${F1}.label`).textContent).toBe("F2");
    expect(cell(`${F1}.label`).classList.contains("edited")).toBe(true);
    expect(patchStructure).not.toHaveBeenCalled();
    expect(panel().draft().atoms).toEqual({ [F1]: { label: "F2" } });
    expect(await panel().apply()).toBe(true);
    expect(patchParams).toHaveBeenCalledTimes(1);
    expect(patchParams.mock.calls[0][0]).toMatchObject({ values: {}, atoms: { [F1]: { label: "F2" } } });
  });

  it("moves from the label to the species on Tab, and back on Shift-Tab", async () => {
    await open();
    await type(`${F1}.label`, "Cl1", "Tab");
    expect(editor()!.getAttribute("aria-label")).toBe("species");
    await type(`${F1}.species`, "Cl", "Tab", true);
    expect(editor()!.getAttribute("aria-label")).toBe("label");
    expect(editor()!.value).toBe("Cl1");
    expect(panel().draft().atoms).toEqual({ [F1]: { label: "Cl1", species: "Cl" } });
  });

  it("keeps the editor open with the server's reason when the name is refused", async () => {
    await open();
    checkAtoms.mockRejectedValueOnce(new Error("No form factor for 'Xx'."));
    await type(`${F1}.species`, "Xx", "Enter");
    expect(checkAtoms).toHaveBeenCalledWith({ [F1]: { species: "Xx" } });
    expect(editor()!.value).toBe("Xx");
    expect(document.querySelector("#value-popover")!.textContent).toContain("No form factor for 'Xx'.");
    // Escape leaves the atom as it was
    editor()!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await settle();
    expect(cell(`${F1}.species`).textContent).toBe("F");
    expect(panel().draft()).toBeNull();
  });

  it("takes a good name while another's is refused, and asks again when the model is re-read", async () => {
    const CA = "phases.0.atoms.Ca1.species";
    let known = false;
    withX = true;
    checkAtoms.mockImplementation(async (a: any) => {
      if (known || a["phases.0.atoms.Ca1"]?.species !== "Xx") return {};
      throw Object.assign(new ApiError(400, null), { message: "No form factor for 'Xx'.", where: [CA] });
    });
    try {
      const head = writable("n1"), at = fromStore(head);
      await open({ get head() { return at.current; } });
      // left by a click elsewhere, a refused name stays pending and turns red
      cell(CA).click();
      await settle();
      editor()!.value = "Xx";
      editor()!.dispatchEvent(new Event("input"));
      editor()!.dispatchEvent(new FocusEvent("blur"));
      await settle();
      expect(cell(CA).classList.contains("bad")).toBe(true);
      await type(`${F1}.label`, "F2", "Enter");
      expect(editor()).toBeNull();
      expect(panel().draft().atoms).toEqual({ "phases.0.atoms.Ca1": { species: "Xx" }, [F1]: { label: "F2" } });
      expect(cell(CA).classList.contains("bad")).toBe(true);
      known = true;
      head.set("n2");
      await settle();
      expect(cell(CA).classList.contains("bad")).toBe(false);
      expect(panel().draft().atoms["phases.0.atoms.Ca1"]).toEqual({ species: "Xx" });
    } finally {
      checkAtoms.mockImplementation(async () => ({}));
    }
  });

  // a run commits its last node before its result, so the head moves first and
  // the rows read then are the fitted values with no esds
  it("reads the rows again at a run's end when the last read came during it", async () => {
    running = true;
    const on = writable(true), busy = fromStore(on);
    await open({ get busy() { return busy.current; } });
    const read = () => document.querySelector("section.params, .params, body")!.textContent!;
    const before = ROWS[1].esd;
    try {
      (ROWS[1] as any).esd = 0.012;
      expect(read()).not.toContain("1.00(1)");
      running = false;
      on.set(false);
      await settle();
      expect(read()).toContain("1.00(1)");
    } finally {
      (ROWS[1] as any).esd = before;
    }
  });

  it("is no edit when the stored text is typed back, and Revert drops one", async () => {
    await open();
    await type(`${F1}.label`, "F2", "Enter");
    await type(`${F1}.label`, "F1", "Enter");
    expect(panel().draft()).toBeNull();
    await type(`${F1}.label`, "F2", "Enter");
    panel().revert();
    flushSync();
    expect(cell(`${F1}.label`).textContent).toBe("F1");
  });

  it("is text, not a field, while a run is in flight", async () => {
    await open({ busy: true });
    expect(cell(`${F1}.label`).tagName).toBe("SPAN");
    expect(cell(`${F1}.label`).textContent).toBe("F1");
  });
});
