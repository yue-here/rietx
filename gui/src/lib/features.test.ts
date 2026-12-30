import { describe, expect, it } from "vitest";
import { featureHints, featureRows, type PhaseFeatures } from "./features";
import { menuCommands, rank } from "./palette";
import type { MenuItem } from "../next/Menu.svelte";

const off = { on: false, reason: null };
const on = { on: true, reason: null };
const NONE: PhaseFeatures = { stephens_strain: off, march_dollase: off,
                              spherical_harmonics_texture: off, primary_extinction: off };
const items = (f: PhaseFeatures, wait = "") => featureRows(f, wait) as MenuItem[];
const subs = (row: MenuItem) => (row.sub ?? []) as MenuItem[];

describe("the phase menu's corrections (WP-2378)", () => {
  it("ticks what is on, and None where neither orientation is", () => {
    const [strain, po, ext] = items({ ...NONE, stephens_strain: on });
    expect([strain, po, ext].map((r) => [r.label, r.checked])).toEqual([
      ["Anisotropic strain", true], ["Preferred orientation", undefined], ["Extinction", false]]);
    expect(subs(po).map((r) => [r.label, r.checked])).toEqual([
      ["March–Dollase…", false], ["Spherical harmonics…", false], ["None", true]]);
    expect(subs(items({ ...NONE, march_dollase: on })[1]).map((r) => r.checked)).toEqual([true, false, false]);
  });

  it("greys what cannot be added with the reason, and still takes off what is on", () => {
    const no = { on: false, reason: "Fitted by Pawley." };
    const f = { ...NONE, march_dollase: no, spherical_harmonics_texture: no, primary_extinction: { on: true, reason: "x" } };
    const [strain, po, ext] = items(f);
    expect([strain.dimmed, po.dimmed, ext.dimmed]).toEqual([false, true, false]);
    expect(po.title).toBe("Fitted by Pawley.");
    expect(po.sub).toBeUndefined();
    // one kind is on, so the list opens and None takes it off
    const list = subs(items({ ...f, march_dollase: { on: true, reason: "x" } })[1]);
    expect(list.map((r) => !!r.dimmed)).toEqual([false, true, false]);
  });

  it("holds every row while the structure waits", () => {
    for (const row of items(NONE, "A run is going")) {
      expect([row.disabled, row.title]).toEqual([true, "A run is going"]);
    }
  });

  it("answers the filter's text by name, a hyphen for the dash", () => {
    const names = (q: string) => featureHints(q, [NONE]).map((h) => h.feature);
    expect(names("anisotropic")).toEqual(["stephens_strain"]);
    expect(names("Stephens")).toEqual(["stephens_strain"]);
    expect(names("march-dollase")).toEqual(["march_dollase"]);
    expect(names("texture")).toEqual(["march_dollase", "spherical_harmonics_texture"]);
    expect(names("extinct")).toEqual(["primary_extinction"]);
    expect(names("an")).toEqual([]);
    expect(names("zzz")).toEqual([]);
    expect(featureHints("anisotropic", [NONE, { ...NONE, stephens_strain: on }])
      .map((h) => [h.phase, h.on, h.glob])).toEqual([
      [0, false, "phases.0.microstrain.*"], [1, true, "phases.1.microstrain.*"]]);
  });

  it("is found in the command list by name", () => {
    const commands = menuCommands("Phase", items(NONE), () => {});
    expect(commands.map((c) => c.label)).toContain("Phase: Preferred orientation › March–Dollase…");
    expect(rank(commands, "march-dollase")[0].label).toContain("March–Dollase");
    expect(rank(commands, "anisotropic strain")[0].label).toBe("Phase: Anisotropic strain");
  });
});
