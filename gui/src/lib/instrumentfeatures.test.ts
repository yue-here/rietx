import { describe, expect, it } from "vitest";
import { instrumentCommands, instrumentHints, instrumentRows, type InstrumentFeatures } from "./instrumentfeatures";
import { menuCommands, rank } from "./palette";
import { componentsOf } from "./paramtree";
import type { ParamRow } from "./table";
import type { MenuItem } from "../next/Menu.svelte";

const OFF: InstrumentFeatures = { roughness: { on: null, reason: null } };
const ON: InstrumentFeatures = { roughness: { on: "suortti", reason: null } };
const NO: InstrumentFeatures = { roughness: { on: null, reason: "Needs a flat plate." } };
const subs = (row: MenuItem) => (row.sub ?? []) as MenuItem[];

describe("the instrument menu's rows (WP-2378)", () => {
  it("ticks the roughness that is on, and None where none is", () => {
    const [rough, hump, peak] = instrumentRows(OFF, "");
    expect([rough, hump, peak].map((r) => r.label)).toEqual([
      "Surface roughness", "Add a broad background peak…", "Add an extra peak…"]);
    expect(subs(rough).map((r) => [r.label, r.checked, r.radio])).toEqual([
      ["Suortti", false, true], ["Pitschke", false, true], ["None", true, true]]);
    expect(subs(instrumentRows(ON, "")[0]).map((r) => r.checked)).toEqual([true, false, false]);
  });

  it("greys roughness alone with the server's reason, and every row while an edit waits", () => {
    const [rough, hump] = instrumentRows(NO, "");
    expect([rough.dimmed, rough.title, rough.sub, hump.disabled]).toEqual([
      true, "Needs a flat plate.", undefined, false]);
    for (const f of [OFF, NO]) {
      expect(instrumentRows(f, "A run is going").map((r) => [r.disabled, r.title])).toEqual(
        Array(3).fill([true, "A run is going"]));
    }
    expect(instrumentRows(null, "").every((r) => r.disabled)).toBe(true);
  });

  it("is found in the command list by name", () => {
    const list = (f: InstrumentFeatures) => menuCommands("Instrument", instrumentCommands(f, ""), () => {});
    expect(list(OFF).map((c) => c.label)).toEqual([
      "Instrument: Surface roughness › Suortti", "Instrument: Surface roughness › Pitschke",
      "Instrument: Add a broad background peak…", "Instrument: Add an extra peak…"]);
    expect(list(ON).map((c) => c.label)).toContain("Instrument: Surface roughness › None");
    expect(list(NO).map((c) => [c.label, !!c.disabled])).toEqual([
      ["Instrument: Surface roughness", true], ["Instrument: Add a broad background peak…", false],
      ["Instrument: Add an extra peak…", false]]);
    expect(rank(list(OFF), "pitschke")[0].label).toContain("Pitschke");
    expect(rank(list(OFF), "extra peak")[0].label).toContain("extra peak");
  });

  it("answers the filter's text by name", () => {
    const rows = [["0.center", 31.2], ["0.area", 5], ["1.position", 25]].map(([leaf, value]) => (
      { path: `instrument.extra_components.${leaf}`, value }) as ParamRow);
    const say = (q: string, f = OFF, table: ParamRow[] = []) =>
      instrumentHints(q, f, componentsOf(table)).map((h) => [h.text, h.glob ?? h.id]);
    expect(say("Suortti")).toEqual([["Add Suortti surface roughness", "roughness:suortti"]]);
    expect(say("surface rough")).toHaveLength(2);
    expect(say("suortti", ON)).toEqual([
      ["Show Suortti surface roughness", "instrument.geometry.surface_roughness.*"]]);
    expect(instrumentHints("pitschke", NO, [])[0].reason).toBe("Needs a flat plate.");
    expect(say("hump")).toEqual([["Add a broad background peak…", "add:hump"]]);
    expect(say("extra peak", OFF, rows)).toEqual([
      ["Show the extra peak at 31.2°", "instrument.extra_components.0.*"],
      ["Add an extra peak…", "add:peak"]]);
    expect(say("background peak", OFF, rows)[0]).toEqual([
      "Show the broad background peak at 25°", "instrument.extra_components.1.*"]);
    expect(say("ex")).toEqual([]);
    expect(say("zzz")).toEqual([]);
  });
});
