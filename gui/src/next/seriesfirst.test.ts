// The First fit step's pure helpers (WP-2243 task 9).
import { describe, expect, it } from "vitest";

import type { FirstFit } from "../lib/series";
import {
  fittingLine, modelText, planText, rangeText, seeds, startedFromAt, walkStart, warningsText,
} from "./seriesfirst";

const first = (stale: "pattern" | "model" | null): FirstFit => ({
  at: 0, own: true, phases: ["LaB6"], plan: null, limits: null,
  fit: { index: 0, label: "T300", x: 300, status: "converged", rwp: 0.08, gof: 1.2,
         iterations: 40, warnings: 0, stale },
});

describe("the First fit step's rows", () => {
  it("names the phases and the mode", () => {
    expect(modelText(["CuCr₂O₄", "CuO"], "rietveld")).toBe("CuCr₂O₄ + CuO, Rietveld");
    expect(modelText(["LaB6"], "lebail")).toBe("LaB6, Le Bail");
    expect(modelText([], "pawley")).toBe("no phases, Pawley");
    // a phase of a Rietveld fit can take intensities of its own (WP-2321)
    expect(modelText(["CuCr₂O₄", "Al"], "rietveld", ["structure", "structure"])).toBe("CuCr₂O₄ + Al, Rietveld");
    expect(modelText(["CuCr₂O₄", "Al"], "rietveld", ["structure", "pawley"]))
      .toBe("CuCr₂O₄ (Rietveld) + Al (Pawley)");
  });

  it("names a preset by its title and an edited plan by its stages", () => {
    expect(planText("IUCr guidelines (profile only)", 5)).toBe("IUCr guidelines (profile only)");
    expect(planText(null, 1)).toBe("Custom, 1 stage");
    expect(planText(null, 3)).toBe("Custom, 3 stages");
  });

  it("says the range, or that it is the whole one", () => {
    expect(rangeText(null)).toBe("the whole range");
    expect(rangeText([5, 49.94])).toBe("5.0–49.9°");
    expect(warningsText(0)).toBe("none");
    expect(warningsText(2)).toBe("2");
  });

  it("counts stages while the fit runs", () => {
    expect(fittingLine("T300", 2, 5)).toBe("Fitting T300, stage 2 of 5");
    expect(fittingLine("T300", null, 5)).toBe("Fitting T300");
  });
});

describe("the fit that seeds the series", () => {
  it("seeds only while it is not stale", () => {
    expect(seeds(null)).toBe(false);
    expect(seeds({ ...first(null), fit: null })).toBe(false);
    expect(seeds(first(null))).toBe(true);
    expect(seeds(first("pattern"))).toBe(false);
    expect(seeds(first("model"))).toBe(false);
  });

  it("starts the walk at an end of the list", () => {
    expect(walkStart("forward", 5)).toBe(0);
    expect(walkStart("both", 5)).toBe(0);
    expect(walkStart("backward", 5)).toBe(4);
    expect(walkStart("backward", 0)).toBe(0);
  });

  it("reads a seeded run's cold fits as started from the first fit", () => {
    expect(startedFromAt("cold", true)).toBe("first fit");
    expect(startedFromAt("cold", false)).toBe("starting model");
    // a cold restart later in the walk starts from the chain's initial
    // models too, which are the First fit's (the generality review, 12-01)
    expect(startedFromAt("warm", true)).toBe("previous");
  });
});
