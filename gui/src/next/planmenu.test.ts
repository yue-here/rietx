// The Plan menu's built-in plans (WP-2378, plan menu). Yue, 2026-12-18: "we
// should order the plans by usefulness. general-purpose first, then lab only,
// then series, then magnetic. can we auto-hide plans that aren't applicable to
// the loaded data/instrument?" The route orders them and says why the project
// cannot use one (`rietx.gui.plan_menu`, held by tests/test_gui_plan_menu.py).
// He then ruled, the same day: "dim unavailable items".
// These hold the menu to that: it keeps the route's order, greys a plan the
// project cannot use with the reason as its hover, and hides it instead under
// the one switch.
import { describe, expect, it } from "vitest";

import { type PresetRow, UNAVAILABLE_PLANS, presetItems, presetRefusal } from "./plan";

const SERIES = "For a series. Stage two patterns or more under Series first.";
const TUBE = "For an X-ray tube. This project's source is neutrons.";
/** What the route answers on a neutron project, cut to one plan a group. */
const ROUTE: PresetRow[] = [
  { name: "mccusker_default", title: "Standard (profile only)", description: "IUCr order",
    modes: ["rietveld"], group: "general", unavailable: null },
  { name: "pawley_default", title: "Pawley whole-pattern", description: "Pawley",
    modes: ["pawley"], group: "general", unavailable: null },
  { name: "instrument_calibrate", title: "Calibrate the instrument on a standard", description: "Step 1",
    modes: ["rietveld"], group: "lab", unavailable: TUBE },
  { name: "series_sample_refine", title: "Series: refine each specimen", description: "Series",
    modes: ["rietveld"], group: "series", unavailable: SERIES },
];
const at = { mode: "rietveld", busy: false, current: "mccusker_default" };

describe("the Plan menu's built-in plans", () => {
  it("keeps the route's order, general-purpose first", () => {
    expect(presetItems(ROUTE, at).map((i) => i.id)).toEqual(
      ["preset:mccusker_default", "preset:pawley_default", "preset:instrument_calibrate",
       "preset:series_sample_refine"]);
  });

  it("greys a plan the project cannot use, and its hover says why", () => {
    expect(UNAVAILABLE_PLANS).toBe("dim");
    const items = presetItems(ROUTE, at);
    expect(items.map((i) => i.dimmed)).toEqual([false, false, true, true]);
    expect(items[2].title).toBe(TUBE);
    // greyed is not disabled: the keyboard still reaches it
    expect(items[2].disabled).toBe(false);
    // a plan for another mode keeps its description, prefixed
    expect(items[1].title).toBe("Not for rietveld: Pawley");
    expect(items[0].checked).toBe(true);
  });

  it("never greys or refuses the preset the project holds, edited or not", () => {
    const held = presetItems(ROUTE, { ...at, current: null, held: "instrument_calibrate" });
    const row = held.find((i) => i.id === "preset:instrument_calibrate")!;
    expect(row.dimmed).toBe(false);
    expect(row.title).toBe("Step 1");
    expect(presetRefusal(ROUTE, "instrument_calibrate", "instrument_calibrate")).toBeNull();
    expect(presetRefusal(ROUTE, "instrument_calibrate", "mccusker_default")).toBe(TUBE);
  });

  it("hides it under the other setting of the switch, unless the project holds it", () => {
    expect(presetItems(ROUTE, { ...at, show: "hide" }).map((i) => i.id))
      .toEqual(["preset:mccusker_default", "preset:pawley_default"]);
    const held = presetItems(ROUTE, { ...at, current: "instrument_calibrate", show: "hide" });
    expect(held.map((i) => i.id)).toContain("preset:instrument_calibrate");
  });
});
