// @vitest-environment jsdom
// No pending edit outlives its path (WP-2229). An instrument edit answers the
// paths whose old parameter it ended, the Parameters panel drops every kind of
// pending edit on them, and the Instrument dialog and the Background graph
// pass the answer on and echo what the server did to the hold and free
// registers. What a person sees after a real click is a real browser's
// question (`tests/test_gui_layout_browser.py`).
import { flushSync, mount, tick, unmount } from "svelte";
import { afterEach, describe, expect, it, vi } from "vitest";

const row = (path: string, value = 0.5) => ({
  path, value, esd: null, lo: -Infinity, hi: Infinity, vary: false, refinable: true, locked: false,
  tie: null, held: false, held_because: "", help_key: "", mode_fixed: false, needs_held_cell: false,
});
const ROWS = ["instrument.background.c4", "instrument.background.c5", "phases.0.atoms.Ca1.x",
              "phases.0.atoms.O1.x", "phases.0.atoms.O1.y", "phases.0.atoms.O1.z",
              "phases.0.atoms.O1.biso"].map((path) => row(path));

/** What `GET /api/params` answers, for a test whose Apply changes the paths. */
const SERVED = { rows: ROWS };

const p = (value: number, vary = false) => ({ value, vary });
/** A Cu doublet on a flat plate, as `GET /api/instrument` sends one. */
const LAB = {
  source: { kind: "xray_cw", polarization: p(0.8),
            lines: [{ wavelength: p(1.5405), weight: p(1) }, { wavelength: p(1.5443), weight: p(0.5) }] },
  geometry: { kind: "bragg_brentano", goniometer_radius_mm: 217.5, mu_t: null, thickness_mm: null,
              packing_fraction: 0.6, mu_r: null, capillary_radius_mm: null,
              sample_displacement: p(0), sample_transparency: p(0), axial_sl: p(0.02), axial_hl: p(0.02) },
  zero_shift: p(0),
  profile: { shape: "tchz_pv", u: p(0), v: p(0), w: p(0.01), x: p(0), y: p(0) },
  background: { kind: "chebyshev", coefficients: [p(1, true), p(2, true), p(3, true)] },
};
/** What the server answers a profile of another background kind with. */
const EDIT = {
  node_id: "n2", instrument: LAB, released: ["instrument.background.c1"],
  freed: ["instrument.background.c0", "instrument.background.c1"],
  ended: ["instrument.background.c0", "instrument.background.c1", "instrument.background.c2"],
};
const patchInstrument = vi.fn(async (_instrument: unknown, _label?: string): Promise<any> => EDIT);
const patchParams = vi.fn(async (_delta: unknown) => ({}));

vi.mock("../api", async (original) => {
  const real = await original<typeof import("../api")>();
  return {
    ...real,
    api: {
      params: async () => ({ parameters: SERVED.rows, n_free: 0 }),
      structure: async () => ({ structure: { phases: [] }, sites: [], symmetry: [] }),
      symmetry: async () => ({ letters: [] }),
      instrument: async () => ({ instrument: LAB }),
      uploadFile: async () => ({ upload: "u1", reader: "rx.load_instrument_profile" }),
      patchInstrument: (instrument: unknown, label?: string) => patchInstrument(instrument, label),
      patchParams: (delta: unknown) => patchParams(delta),
    },
  };
});

import Instrument from "./Instrument.svelte";
import Params from "./Params.svelte";

let app: ReturnType<typeof mount> | null = null;

async function settle() {
  for (let i = 0; i < 24; i++) await tick();
  await new Promise((r) => requestAnimationFrame(() => r(null)));
  for (let i = 0; i < 4; i++) await tick();
  flushSync();
}

afterEach(() => {
  if (app) unmount(app);
  app = null;
  document.body.innerHTML = "";
  SERVED.rows = ROWS;
  patchInstrument.mockClear();
  patchParams.mockClear();
});

describe("the Parameters panel's pending edits (WP-2229 case 3)", () => {
  it("drops every kind of pending edit on a gone path, positions and restraints included", async () => {
    const lines: string[] = [];
    app = mount(Params, { target: document.body, props: {
      head: "n1", onmoved: () => {}, say: (_kind: string, line: string) => lines.push(line) } });
    await settle();
    const panel = app as any;
    panel.restoreDraft({
      edits: { "instrument.background.c5": "1.5", "instrument.background.c4": "2" },
      vary: { "instrument.background.c5": true },
      hold: { "instrument.background.c5": true },
      limits: { "instrument.background.c5": [0, 10] },
      restraints: { "instrument.background.c5": { target: 1, sigma: 0.1 },
                    "phases.0.atoms.O1.biso": { target: 1, sigma: 0.1 } },
      positions: { "phases.0.atoms.O1": { x: "0.25" }, "phases.0.atoms.Ca1": { x: "0.1" } },
    });
    flushSync();
    // the cut of c5 and the removal of atom 1, as an edit elsewhere ends them
    const gone = (key: string) => key === "instrument.background.c5" || key.startsWith("phases.0.atoms.O1.");
    const dropped = panel.dropPending(gone);
    expect([...new Set(dropped)].sort()).toEqual(
      ["instrument.background.c5", "phases.0.atoms.O1", "phases.0.atoms.O1.biso"]);
    const left = panel.draft();
    expect(left.edits).toEqual({ "instrument.background.c4": "2" });
    expect([left.vary, left.hold, left.limits]).toEqual([{}, {}, {}]);
    expect(left.restraints).toEqual({});
    expect(left.positions).toEqual({ "phases.0.atoms.Ca1": { x: "0.1" } });
    expect(lines.at(-1)).toContain("pending edits dropped");
  });

  it("keeps a pending position whose atom the reload still has", async () => {
    app = mount(Params, { target: document.body, props: { head: "n1", onmoved: () => {} } });
    await settle();
    const panel = app as any;
    panel.restoreDraft({ edits: {}, vary: {}, hold: {}, limits: {}, restraints: {},
                         positions: { "phases.0.atoms.O1": { y: "0.3" } } });
    flushSync();
    // the reload's own question: is the key's path among the rows?
    const known = ROWS.map((r) => r.path);
    expect(panel.dropPending((key: string) => !known.includes(key))).toEqual([]);
    expect(panel.draft().positions).toEqual({ "phases.0.atoms.O1": { y: "0.3" } });
  });
});

describe("a restored draft (review of #1683, finding 1)", () => {
  it("drops a pending edit on a path the head no longer has", async () => {
    const lines: string[] = [];
    app = mount(Params, { target: document.body, props: {
      head: "n1", onmoved: () => {}, say: (_kind: string, line: string) => lines.push(line) } });
    await settle();
    const panel = app as any;
    // kept while the background had eight terms; the head now has c4 and c5
    panel.restoreDraft({ edits: {}, vary: {}, limits: {}, restraints: {}, positions: {},
                         hold: { "instrument.background.c7": true,
                                 "instrument.background.c4": true } });
    flushSync();
    expect(panel.draft().hold).toEqual({ "instrument.background.c4": true });
    expect(lines.at(-1)).toContain("instrument.background.c7");
  });
});

describe("the Instrument dialog's Load profile (WP-2229 case 1)", () => {
  it("echoes the registers' part and drops the pending edits on the paths it ended", async () => {
    const lines: string[] = [];
    const ondropped = vi.fn();
    app = mount(Instrument, { target: document.body, props: {
      rows: ROWS, anodes: [], say: (_kind: string, line: string) => lines.push(line), ondropped,
      onlanded: () => {}, onclose: () => {} } });
    await settle();
    const input = document.querySelector<HTMLInputElement>('input[type="file"]')!;
    const file = new File(["{}"], "spline.json", { type: "application/json" });
    Object.defineProperty(input, "files", { value: [file], configurable: true });
    input.dispatchEvent(new Event("change", { bubbles: true }));
    await settle();
    expect(patchInstrument).toHaveBeenCalledWith({ upload: "u1" }, "instrument from spline.json");
    expect(lines).toEqual([
      'ref.unhold(["instrument.background.c1"])',
      'ref.edit(instrument=rx.load_instrument_profile("spline.json"))',
      'ref.set_vary(["instrument.background.c0", "instrument.background.c1"], True)',
    ]);
    expect(ondropped).toHaveBeenCalledTimes(1);
    const ended = ondropped.mock.calls[0][0] as (path: string) => boolean;
    expect(["instrument.background.c2", "instrument.background.c3", "instrument.background.*"]
      .map(ended)).toEqual([true, false, false]);
  });
});

describe("the Instrument dialog's Apply (WP-2229 review)", () => {
  it("sends no typed value on a path its own model edit ended", async () => {
    const lines: string[] = [];
    const rows = [row("instrument.geometry.axial_sl", 0.02), row("instrument.geometry.axial_hl", 0.02)];
    patchInstrument.mockImplementationOnce(async () => ({
      ...EDIT, released: [], freed: [], ended: ["instrument.geometry.axial_sl"] }));
    app = mount(Instrument, { target: document.body, props: {
      rows, anodes: [], say: (_kind: string, line: string) => lines.push(line), ondropped: () => {},
      onlanded: () => {}, onclose: () => {} } });
    await settle();
    const typeInto = (field: string, value: string) => {
      const input = document.querySelector<HTMLInputElement>(`input[data-field="${field}"]`)!;
      input.value = value;
      input.dispatchEvent(new Event("input", { bubbles: true }));
    };
    // one model field and two typed parameter values; the edit ends one of them
    typeInto("geometry.goniometer_radius_mm", "200");
    typeInto("geometry.axial_sl", "0.03");
    typeInto("geometry.axial_hl", "0.04");
    await settle();
    const apply = [...document.querySelectorAll("button")].find((b) => b.textContent === "Apply")!;
    apply.click();
    await settle();
    expect(patchInstrument).toHaveBeenCalledTimes(1);
    expect(patchParams).toHaveBeenCalledWith({ values: { "instrument.geometry.axial_hl": 0.04 } });
    expect(lines).toContain("# typed values dropped: instrument.geometry.axial_sl");
  });
});

describe("the Parameters Apply is one request (WP-2248)", () => {
  /** A pending Biso and a pending y for atom 1, as a person leaves them. */
  async function twoEdits(lines: string[]) {
    app = mount(Params, { target: document.body, props: {
      head: "n1", onmoved: () => {}, say: (_kind: string, line: string) => lines.push(line) } });
    await settle();
    const panel = app as any;
    panel.restoreDraft({ edits: { "phases.0.atoms.O1.biso": "0.77" }, vary: {}, hold: {},
                         limits: {}, restraints: {},
                         positions: { "phases.0.atoms.O1": { y: "0.3" } } });
    flushSync();
    return panel;
  }

  it("sends the values and the typed position in one PATCH, an untyped axis as null", async () => {
    const lines: string[] = [];
    patchParams.mockResolvedValueOnce({ parameters: ROWS, n_free: 0, changed: {
      positions: { "phases.0.atoms.O1": { "phases.0.atoms.O1.dof.0": -0.2 } } } } as any);
    const panel = await twoEdits(lines);
    expect(await panel.apply()).toBe(true);
    expect(patchParams).toHaveBeenCalledTimes(1);
    expect(patchParams.mock.calls[0][0]).toMatchObject({
      values: { "phases.0.atoms.O1.biso": 0.77 },
      positions: { "phases.0.atoms.O1": [null, 0.3, null] } });
    // the console repeats what landed: one set_values for the position's node
    expect(lines.some((l) => l.includes("phases.0.atoms.O1.dof.0")
      && l.includes("phases.0.atoms.O1 to"))).toBe(true);
    expect(panel.draft()).toBeNull();
  });

  it("keeps an edit made while the PATCH was on its way, and echoes only what went (WP-2378)", async () => {
    const lines: string[] = [];
    let answer!: (value: any) => void;
    patchParams.mockImplementationOnce(() => new Promise((resolve) => (answer = resolve)));
    const panel = await twoEdits(lines);
    const done = panel.apply();
    await settle();
    panel.restoreDraft({ edits: { "phases.0.atoms.O1.biso": "0.77", "phases.0.atoms.Ca1.x": "0.6" }, vary: {},
                         hold: {}, limits: {}, restraints: {},
                         positions: { "phases.0.atoms.O1": { y: "0.4" } } });
    flushSync();
    answer({ parameters: ROWS, n_free: 0, changed: {} });
    expect(await done).toBe(true);
    expect(panel.draft()).toMatchObject({ edits: { "phases.0.atoms.Ca1.x": "0.6" },
                                          positions: { "phases.0.atoms.O1": { y: "0.4" } } });
    expect(Object.keys(panel.draft().edits)).toEqual(["phases.0.atoms.Ca1.x"]);
    expect(lines.some((l) => l.includes("0.6"))).toBe(false);
  });

  it("carries an edit made meanwhile onto the atom's new label (WP-2140)", async () => {
    const lines: string[] = [];
    let answer!: (value: any) => void;
    patchParams.mockImplementationOnce(() => new Promise((resolve) => (answer = resolve)));
    const panel = await twoEdits(lines);
    const names = { "phases.0.atoms.O1": { label: "O9" } };
    panel.restoreDraft({ ...panel.draft(), atoms: names });
    flushSync();
    const done = panel.apply();
    await settle();
    panel.restoreDraft({ ...panel.draft(), edits: { "phases.0.atoms.O1.biso": "0.9" } });
    flushSync();
    // the answer's rows are named by the new label
    const rows = ROWS.map((r) => ({ ...r, path: r.path.replace(".O1.", ".O9.") }));
    SERVED.rows = rows;
    answer({ parameters: rows, n_free: 0, changed: {
      positions: { "phases.0.atoms.O1": { "phases.0.atoms.O1.dof.0": -0.2 } } } });
    expect(await done).toBe(true);
    expect(panel.draft()).toMatchObject({ edits: { "phases.0.atoms.O9.biso": "0.9" } });
    expect(lines.find((l) => l.includes("phases.0.atoms.O1 to"))).toContain("[0.5, 0.5, 0.5]");
  });

  it("keeps every edit and echoes nothing when the PATCH is refused", async () => {
    const lines: string[] = [];
    patchParams.mockRejectedValueOnce(new Error("phases.0.atoms.O1 moves only along [1 0 0]"));
    const panel = await twoEdits(lines);
    expect(await panel.apply()).toBe(false);
    expect(patchParams).toHaveBeenCalledTimes(1);
    expect(panel.draft()).toMatchObject({ edits: { "phases.0.atoms.O1.biso": "0.77" },
                                          positions: { "phases.0.atoms.O1": { y: "0.3" } } });
    expect(lines.filter((l) => l.startsWith("ref."))).toEqual([]);
  });
});

describe("a verb's warning reaches the Console under its call (WP-2303)", () => {
  const SAID = "hold held nothing for 'phases.0.cel.*', which matches no parameter of this model.";

  it("writes what Apply's answer warned as output, after the calls it ran", async () => {
    const lines: [string, string][] = [];
    app = mount(Params, { target: document.body, props: {
      head: "n1", onmoved: () => {}, say: (kind: string, line: string) => lines.push([kind, line]) } });
    await settle();
    const panel = app as any;
    // a restored draft keeps only the rows' own paths, so the hold is a path;
    // the server's sentence is whatever its verbs warned
    panel.restoreDraft({ edits: {}, vary: {}, hold: { "instrument.background.c4": true },
                         limits: {}, restraints: {}, positions: {} });
    flushSync();
    patchParams.mockResolvedValueOnce({ parameters: ROWS, n_free: 0, warnings: [SAID],
      changed: { hold: { "instrument.background.c4": ["instrument.background.c4"] } } } as any);
    expect(await panel.apply()).toBe(true);
    expect(patchParams.mock.calls[0][0]).toMatchObject({ hold: { "instrument.background.c4": true } });
    expect(lines).toEqual([["call", 'ref.hold("instrument.background.c4")'],
                           ["output", `warning: ${SAID}`]]);
  });

  it("writes the bulk free's warning under its call, and nothing for a clean answer", async () => {
    const lines: [string, string][] = [];
    app = mount(Params, { target: document.body, props: {
      head: "n1", onmoved: () => {}, say: (kind: string, line: string) => lines.push([kind, line]) } });
    await settle();
    const panel = app as any;
    patchParams.mockResolvedValueOnce({ parameters: ROWS, n_free: 0, warnings: [SAID] } as any);
    await panel.freeSelection();
    expect(lines).toEqual([["call", 'ref.set_vary("*", True)'], ["output", `warning: ${SAID}`]]);
    lines.length = 0;
    patchParams.mockResolvedValueOnce({ parameters: ROWS, n_free: 0, warnings: [] } as any);
    await panel.freeSelection();
    expect(lines).toEqual([["call", 'ref.set_vary("*", True)']]);
  });
});
