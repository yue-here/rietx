import { describe, expect, it } from "vitest";
import { formulaName, isFormula, tieFormula, variableNameProblem } from "./formula";

const one = { labels: [["La", "B"]], variables: new Set(["Bm"]) };
const two = { labels: [["La", "O1"], ["O1", "Si"]], variables: new Set<string>() };

describe("the names a formula uses (WP-2378 row 94)", () => {
  it("writes the shortest name the server's reader takes back", () => {
    expect(formulaName("vars.Bm", one)).toBe("Bm");
    expect(formulaName("phases.0.atoms.0.biso", one)).toBe("La.biso");
    expect(formulaName("phases.0.cell.a", one)).toBe("cell.a");
    expect(formulaName("instrument.zero", one)).toBe("instrument.zero");
  });

  it("keeps the full path where a short name is ambiguous", () => {
    // O1 is in both phases, and with two phases nothing drops its prefix
    expect(formulaName("phases.1.atoms.0.occ", two)).toBe("phases.1.atoms.0.occ");
    expect(formulaName("phases.1.atoms.1.occ", two)).toBe("Si.occ");
    expect(formulaName("phases.0.scale", two)).toBe("phases.0.scale");
    // a label that is not one word cannot be read back as a name
    expect(formulaName("phases.0.atoms.0.biso", { labels: [["O1'"]], variables: new Set<string>() }))
      .toBe("atoms.0.biso");
    // a bare word that is a variable's name would read as the variable
    expect(formulaName("phases.0.scale", { ...one, variables: new Set(["scale"]) }))
      .toBe("phases.0.scale");
  });
});

describe("a stored tie, written back as its formula", () => {
  it("spells each tie the way a person would type it", () => {
    expect(tieFormula({ terms: [["vars.Bm", 1]], const: 0 }, one)).toBe("= Bm");
    expect(tieFormula({ terms: [["phases.0.atoms.0.occ", -1]], const: 1 }, one))
      .toBe("= 1 - La.occ");
    expect(tieFormula({ terms: [["vars.Bm", 2], ["phases.0.atoms.0.biso", -0.5]], const: 0 }, one))
      .toBe("= 2*Bm - 0.5*La.biso");
    expect(tieFormula({ expression: "Bm * exp(Bm)" }, one)).toBe("= Bm * exp(Bm)");
  });

  it("tells a formula from a number and checks a new variable's name", () => {
    expect(isFormula("  = Bm")).toBe(true);
    expect(isFormula("0.5")).toBe(false);
    expect(variableNameProblem("B_1", new Set())).toBe("");
    expect(variableNameProblem("1B", new Set())).toMatch(/not a name/);
    expect(variableNameProblem("Bm", one.variables)).toMatch(/already exists/);
    expect(variableNameProblem("", new Set())).toMatch(/Give the variable a name/);
  });
});
