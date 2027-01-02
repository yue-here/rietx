// @vitest-environment jsdom
// The Structure graph at /next (WP-2218, rows 69-82): its title says what is
// drawn (milestone acceptance row 6), a slider value that moves the structure
// is drawn as a preview and an instrument value is not, the title states the
// ellipsoids' probability while they show, and the hover line reaches the
// status bar. What the canvas paints is a real browser's question
// (`tests/test_gui_layout_browser.py`).
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { flushSync, mount, tick, unmount } from "svelte";
import { afterEach, describe, expect, it, vi } from "vitest";

// vitest runs from gui/, and jsdom's import.meta.url is not a file URL
const RUTILE = JSON.parse(readFileSync(resolve(process.cwd(), "../tests/data/gui/scene_cases.json"),
                                       "utf-8")).payloads.rutile;

const calls: Array<{ values: Record<string, number> | null | undefined }> = [];
let refuse: Error | null = null;
let broken: Error | null = null;
let atomless = false;
vi.mock("../api", async (original) => ({
  ...(await original<typeof import("../api")>()),
  api: {
    structure3d: (_phase: number, _tol?: number, _dis?: string, _c?: unknown, _l?: unknown,
                  values?: Record<string, number> | null) => {
      calls.push({ values });
      if (broken) return Promise.reject(broken);
      if (values && refuse) return Promise.reject(refuse);
      return Promise.resolve({ ...structuredClone(RUTILE),
        ...(atomless ? { sites: [], atoms: [], n_cell: 0, bonds: [], polyhedra: [],
                         polyhedra_dropped: [], note: "No atoms" } : {}) });
    },
  },
}));

import { frames, occlusionMaps } from "../test-gl3d";
import { GUARD } from "../test-guard";
import { structureReadout, structureValues } from "./structure";
import Structure from "./Structure.svelte";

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
  calls.length = 0;
  refuse = null;
  broken = null;
  occlusionMaps.refuse = false;
  atomless = false;
  document.body.innerHTML = "";
});

function show(props: Record<string, unknown>) {
  const target = document.createElement("div");
  document.body.append(target);
  app = mount(Structure, { target, props: { head: "n1", projectPath: "/p.rex", ...props } });
}

describe("the Structure graph", () => {
  it("says it draws the current values, and a structural slider value as a preview", async () => {
    show({});
    await settle(() => titleText() === "Structure at the current values");
    expect(calls.at(-1)!.values).toBeNull();
    unmount(app!);
    show({ values: { "phases.0.cell.a": 4.6 } });
    await settle(() => titleText().startsWith("Preview, not refined"));
    expect(calls.at(-1)!.values).toEqual({ "phases.0.cell.a": 4.6 });
  });

  it("draws an instrument value as the current values, since it moves no atom", async () => {
    show({ values: { "instrument.zero_shift": 0.01 } });
    await settle(() => titleText() === "Structure at the current values");
    expect(calls.every((c) => c.values == null)).toBe(true);
  });

  it("keeps the drawing and says so when the preview is refused", async () => {
    refuse = new Error("phases.0.cell.a: below its minimum");
    show({ values: { "phases.0.cell.a": -1 } });
    await settle(() => titleText().includes("Preview refused"));
    expect(document.querySelector(".gtitle")!.getAttribute("title")).toContain("below its minimum");
  });

  it("asks once for the working state when it fails under a refused preview", async () => {
    broken = new Error("the server failed");
    show({ values: { "phases.0.cell.a": 4.6 } });
    await settle(() => document.querySelector(".empty")?.textContent === "the server failed");
    await new Promise((done) => setTimeout(done, 100));
    // the refused preview, then one working-state request, and no loop
    expect(calls.map((c) => c.values)).toEqual([{ "phases.0.cell.a": 4.6 }, null]);
  });

  it("states the ellipsoids' probability in the title while they show", async () => {
    show({});
    await settle(() => !!document.querySelector(".key"));
    expect(titleText()).not.toContain("Ellipsoids at");
    const button = [...document.querySelectorAll("button")].find((b) => b.textContent === "Ellipsoids")!;
    button.click();
    flushSync();
    expect(titleText()).toContain("Ellipsoids at 50 %");
  });

  it("draws one colour-key switch per species", async () => {
    show({});
    await settle(() => !!document.querySelector(".key"));
    const keys = [...document.querySelectorAll(".key .entry")].map((b) => b.textContent!.trim());
    expect(keys).toEqual(expect.arrayContaining(["Ti", "O"]));
    const ti = [...document.querySelectorAll(".key .entry")].find((b) => b.textContent!.trim() === "Ti")!;
    expect(ti.getAttribute("aria-pressed")).toBe("true");
    (ti as HTMLButtonElement).click();
    flushSync();
    expect(ti.getAttribute("aria-pressed")).toBe("false");
  });

  it("sets the polyhedra apart from the species, their switch a box (round 3, item 8)", async () => {
    show({});
    await settle(() => !!document.querySelector(".key .polys"));
    const group = document.querySelector<HTMLElement>('.key [role="group"][aria-label="Polyhedra"]')!;
    // the species stay outside the group, and the group holds the box and
    // one switch per formula
    const outside = [...document.querySelectorAll('.key [aria-label="Atoms"] > .entry')]
      .map((b) => b.textContent!.trim());
    expect(outside).toEqual(expect.arrayContaining(["Ti", "O"]));
    expect(outside).not.toContain("Polyhedra");
    const box = group.querySelector<HTMLInputElement>('label input[type="checkbox"]')!;
    expect(box.closest("label")!.textContent!.trim()).toBe("Polyhedra");
    expect(box.checked).toBe(true);
    const formulas = [...group.querySelectorAll<HTMLButtonElement>("button.entry")];
    expect(formulas.length).toBeGreaterThan(0);
    expect(formulas.every((b) => !b.disabled)).toBe(true);
    // unticking the box greys every formula's switch, and ticking brings them back
    box.click();
    flushSync();
    expect(box.checked).toBe(false);
    expect(formulas.every((b) => b.disabled)).toBe(true);
    box.click();
    flushSync();
    expect(formulas.every((b) => !b.disabled)).toBe(true);
  });

  it("draws a phase with no atoms as its cell, with no Atoms box", async () => {
    atomless = true;
    show({});
    await settle(() => titleText() === "Structure at the current values No atoms" && frames.length > 0);
    expect(document.querySelector(".key")).toBeNull();
    expect(frames.at(-1)!.scene.lines.length).toBeGreaterThan(0);
  });

  it("switches the atoms off and leaves the bonds and polyhedra drawn (Yue, 2026-12-18)", async () => {
    // "structure viewer: are the atoms toggle-able? aside from balls or
    // ellipsoids, we should also be able to switch them on/off."
    show({});
    await settle(() => !!document.querySelector(".key") && frames.length > 0);
    const group = document.querySelector<HTMLElement>('.key [role="group"][aria-label="Atoms"]')!;
    const box = group.querySelector<HTMLInputElement>('label input[type="checkbox"]')!;
    // the box heads the species, as Polyhedra heads its group
    expect(group.firstElementChild!.textContent!.trim()).toBe("Atoms");
    expect([...group.querySelectorAll("button.entry")].map((b) => b.textContent!.trim()))
      .toEqual(expect.arrayContaining(["Ti", "O"]));
    expect(box.checked).toBe(true);
    const before = frames.at(-1)!.scene;
    expect(before.atoms.length).toBeGreaterThan(0);
    // rutile draws its TiO₆ polyhedra by default, so they stand for what stays
    expect(before.faces.length).toBeGreaterThan(0);
    box.click();
    await settle(() => frames.at(-1)!.scene.atoms.length === 0);
    const after = frames.at(-1)!.scene;
    expect(after.halves).toEqual(before.halves);
    expect(after.faces).toEqual(before.faces);
    expect(after.lines).toEqual(before.lines);
    box.click();
    await settle(() => frames.at(-1)!.scene.atoms.length === before.atoms.length);
  });

  /** The drawing choices open, and the ambient occlusion box in them. */
  async function occlusionBox(): Promise<HTMLInputElement> {
    await settle(() => !!document.querySelector(".key") && frames.length > 0);
    // as the View menu's row runs it
    (app as unknown as { runMenuRow: (id: string) => void }).runMenuRow("drawing");
    flushSync();
    return [...document.querySelectorAll("label")]
      .find((l) => l.textContent!.trim() === "Ambient occlusion")!.querySelector("input")!;
  }

  it("draws with ambient occlusion while its box is ticked, and starts without (WP-1538)", async () => {
    show({});
    const box = await occlusionBox();
    expect(box.checked).toBe(false);
    expect(frames.at(-1)!.ambientOcclusion).toBe(false);
    box.click();
    await settle(() => frames.at(-1)!.ambientOcclusion);
    box.click();
    await settle(() => !frames.at(-1)!.ambientOcclusion);
  });

  it("says once a tick when the GPU has no room for the occlusion maps (WP-1538)", async () => {
    const said: string[] = [];
    show({ say: (_kind: string, text: string) => said.push(text) });
    const box = await occlusionBox();
    occlusionMaps.refuse = true;
    const drawn = frames.length;
    box.click();
    await settle(() => frames.length > drawn);
    window.dispatchEvent(new Event("resize"));
    expect(said.filter((s) => s.includes("without ambient occlusion"))).toHaveLength(1);
    box.click();
    await settle(() => !frames.at(-1)!.ambientOcclusion);
    expect(said).toHaveLength(1);
    box.click();
    await settle(() => frames.at(-1)!.ambientOcclusion);
    expect(said).toHaveLength(2);
  });
});

describe("the helpers", () => {
  it("splits a hover line into the status bar's label and value", () => {
    expect(structureReadout("Ti1 (Ti)  (0.0000, 0.0000, 0.0000)")!.items[0])
      .toMatchObject({ label: "Ti1 (Ti)", value: "(0.0000, 0.0000, 0.0000)" });
    expect(structureReadout("Ti1–O1  1.948 Å")!.items[0])
      .toMatchObject({ label: "Ti1–O1", value: "1.948 Å" });
    expect(structureReadout("")).toBeNull();
  });

  it("keeps only the values that move the structure", () => {
    expect(structureValues({ "instrument.zero_shift": 0.1 })).toBeNull();
    expect(structureValues({ "instrument.zero_shift": 0.1, "phases.0.cell.a": 4 }))
      .toEqual({ "phases.0.cell.a": 4 });
    expect(structureValues(null)).toBeNull();
    expect(structureValues({ "phases.0.scale": 2, "phases.1.lor_size": 0.1,
                             "phases.0.texture.dof.0": 1 })).toBeNull();
    expect(structureValues({ "phases.0.atoms.O1.biso": 0.5, "vars.t": 1,
                             "phases.0.rigid_bodies.0.rot": 3 }))
      .toEqual({ "phases.0.atoms.O1.biso": 0.5, "vars.t": 1, "phases.0.rigid_bodies.0.rot": 3 });
  });
});
