// The words the Parameters panel puts on a phase's method (WP-2393).
import { describe, expect, it } from "vitest";

import { methodNotes, methodRows, methodWord, planMode, type PhaseMethod } from "./method";

const phase = (method: PhaseMethod["method"], from: string | null = null): PhaseMethod => ({
  phase: 0, method, choices: { rietveld: { available: true, reason: null, restores_from: from },
                               pawley: { available: true, reason: null } } });

describe("a phase's method", () => {
  it("is a word on the band only where it is not Rietveld", () => {
    expect((["rietveld", "pawley", "lebail", "extracted"] as const).map((m) => methodWord(phase(m))))
      .toEqual(["", "Pawley", "Le Bail", "Extracted intensities"]);
    expect(methodWord(undefined)).toBe("");
  });

  it("names the step the atoms come back from", () => {
    expect(methodRows(phase("pawley", "n0004"), "")[0].title).toBe("Bring back the atoms from step n0004");
    expect(methodRows(phase("pawley", "n0004"), "A run is in flight")[0])
      .toMatchObject({ disabled: true, title: "A run is in flight" });
  });

  it("resolves a plan under Rietveld where only some phases are Pawley", () => {
    expect(["mixed", undefined, "pawley", "lebail"].map(planMode))
      .toEqual(["rietveld", "rietveld", "pawley", "lebail"]);
  });

  it("says what came back, and nothing where nothing did", () => {
    expect(methodNotes({ restored_from: null, ticks: [], plan: null })).toEqual([]);
    expect(methodNotes({ restored_from: "n0004", ticks: ["a"], plan: "mccusker_default" })).toEqual([
      "the atoms of step n0004 are back", "1 refine tick is back", "the plan is now mccusker_default"]);
  });
});
