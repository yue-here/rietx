import { describe, expect, it } from "vitest";
import { numberFormat } from "../lib/prefs.svelte";
import { formulaExamples, formulaName, fragmentAt, hintValue, insertName, isFormula, nameList, namedPaths,
         renamePath, resolveName, storedNames, tieFormula, tieSources, variableFor,
         variableNameProblem } from "./formula";

const one = { labels: [["La", "B"]], variables: new Set(["Bm"]) };
const two = { labels: [["La", "O1"], ["O1", "Si"]], variables: new Set<string>() };

describe("the hint's examples (the maintainer's question of 2026-12-17)", () => {
  it("names another atom of the phase, since a value cannot follow itself", () => {
    expect(formulaExamples("phases.0.atoms.La.biso", one)).toEqual(["2*B.biso", "1 - B.occ"]);
    expect(formulaExamples("phases.0.atoms.B.occ", one)).toEqual(["2*La.biso", "1 - La.occ"]);
  });

  it("names the phase's first atom for any other value, as the reader names it", () => {
    expect(formulaExamples("phases.0.cell.a", one))
      .toEqual(["2*La.biso", "(La.biso + B.biso)/2", "1 - La.occ"]);
    expect(formulaExamples("phases.1.atoms.O1.biso", two))
      .toEqual(["2*Si.biso", "1 - Si.occ"]);
  });

  it("shows a sum of two parameters where the phase has two other atoms (round 3)", () => {
    const three = { labels: [["CA1", "CA2", "P3"]], variables: new Set<string>() };
    expect(formulaExamples("phases.0.atoms.P3.biso", three))
      .toEqual(["2*CA1.biso", "(CA1.biso + CA2.biso)/2", "1 - CA1.occ"]);
    expect(formulaExamples("phases.0.atoms.CA1.occ", three))
      .toEqual(["2*CA2.biso", "(CA2.biso + P3.biso)/2", "1 - CA2.occ"]);
  });

  it("gives none where there is no other atom to name", () => {
    expect(formulaExamples("phases.0.atoms.La.biso", { labels: [["La"]], variables: new Set<string>() }))
      .toBeNull();
    expect(formulaExamples("instrument.zero", { labels: [], variables: new Set<string>() })).toBeNull();
  });
});

describe("the names a formula uses (WP-2378 row 94)", () => {
  it("writes the shortest name the server's reader takes back", () => {
    expect(formulaName("vars.Bm", one)).toBe("Bm");
    expect(formulaName("phases.0.atoms.La.biso", one)).toBe("La.biso");
    expect(formulaName("phases.0.cell.a", one)).toBe("cell.a");
    expect(formulaName("instrument.zero", one)).toBe("instrument.zero");
  });

  it("keeps the full path where a short name is ambiguous", () => {
    // O1 is in both phases, and with two phases nothing drops its prefix
    expect(formulaName("phases.1.atoms.O1.occ", two)).toBe("phases.1.atoms.O1.occ");
    expect(formulaName("phases.1.atoms.Si.occ", two)).toBe("Si.occ");
    expect(formulaName("phases.0.scale", two)).toBe("phases.0.scale");
    // a label that is not one word cannot be read back as a name
    expect(formulaName("phases.0.atoms.1a.biso", { labels: [["1a"]], variables: new Set<string>() }))
      .toBe("atoms.1a.biso");
    // a bare word that is a variable's name would read as the variable
    expect(formulaName("phases.0.scale", { ...one, variables: new Set(["scale"]) }))
      .toBe("phases.0.scale");
  });
});

describe("an instrument value's short name (Yue, 2026-12-18)", () => {
  // "go on all", answering round 3's question on item 54: the name list
  // writes an instrument value by the short name the reader already takes
  const known = new Set(["instrument.zero", "instrument.geometry.sample_displacement",
                         "instrument.profile.w", "phases.0.cell.a", "phases.0.zero"]);
  it("drops the instrument prefix where the reader takes the short name back", () => {
    const ctx = { ...one, known };
    for (const path of ["instrument.geometry.sample_displacement", "instrument.profile.w"]) {
      const name = formulaName(path, ctx);
      expect(name).toBe(path.slice(11));
      expect(resolveName(name, ctx)).toBe(path);
    }
  });

  it("keeps the prefix where the short name would mean something else", () => {
    // the only phase's own path comes first in the reader's order
    expect(formulaName("instrument.zero", { ...one, known })).toBe("instrument.zero");
    // an atom labelled as the first word comes after the instrument, so the
    // short name still reads back; a user variable of the name comes first
    const known2 = new Set(["instrument.profile.w"]);
    expect(formulaName("instrument.profile.w", { labels: [["profile"]], variables: new Set(["w"]), known: known2 }))
      .toBe("profile.w");
    expect(formulaName("instrument.zero", { labels: [], variables: new Set(["zero"]),
                                            known: new Set(["instrument.zero"]) }))
      .toBe("instrument.zero");
    // without the table's paths nothing shows the short name resolves
    expect(formulaName("instrument.profile.w", one)).toBe("instrument.profile.w");
  });

  it("writes a stored tie on an instrument value by its short name", () => {
    expect(tieFormula({ terms: [["instrument.profile.w", 2]] }, { ...one, known }))
      .toBe("= 2*profile.w");
  });
});

describe("a stored tie, written back as its formula", () => {
  it("spells each tie the way a person would type it", () => {
    expect(tieFormula({ terms: [["vars.Bm", 1]], const: 0 }, one)).toBe("= Bm");
    expect(tieFormula({ terms: [["phases.0.atoms.La.occ", -1]], const: 1 }, one))
      .toBe("= 1 - La.occ");
    expect(tieFormula({ terms: [["vars.Bm", 2], ["phases.0.atoms.La.biso", -0.5]], const: 0 }, one))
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

describe("the formula editor's names (WP-2378, the prototype's round 10b)", () => {
  const known = new Set(["phases.0.atoms.La.biso", "phases.0.atoms.B.biso", "phases.0.atoms.B.occ",
                         "phases.0.cell.a", "phases.0.scale", "instrument.zero", "vars.Bm"]);
  const ctx = { ...one, known };

  it("resolves a name as the server's reader does, in its order", () => {
    expect(resolveName("Bm", ctx)).toBe("vars.Bm");
    expect(resolveName("phases.0.cell.a", ctx)).toBe("phases.0.cell.a");
    expect(resolveName("cell.a", ctx)).toBe("phases.0.cell.a");
    expect(resolveName("zero", ctx)).toBe("instrument.zero");
    expect(resolveName("La.biso", ctx)).toBe("phases.0.atoms.La.biso");
    expect(resolveName("la.biso", ctx)).toBe("phases.0.atoms.La.biso");   // case, where unique
    expect(resolveName("Q.biso", ctx)).toBeNull();
    expect(resolveName("nothing", ctx)).toBeNull();
    // a label in two phases means nothing without its path
    const both = { ...two, known: new Set(["phases.0.atoms.O1.occ", "phases.1.atoms.O1.occ"]) };
    expect(resolveName("O1.occ", both)).toBeNull();
  });

  it("finds the values a formula names, never a function's name", () => {
    expect([...namedPaths("= 1 - B.occ + 2*Bm", ctx)].sort())
      .toEqual(["phases.0.atoms.B.occ", "vars.Bm"]);
    expect([...namedPaths("= exp(Bm)", ctx)]).toEqual(["vars.Bm"]);
    expect(namedPaths("0.5", ctx).size).toBe(0);   // a number names nothing
  });

  it("reads what a stored tie follows", () => {
    expect([...tieSources({ terms: [["phases.0.atoms.La.biso", 1]] }, one.variables)])
      .toEqual(["phases.0.atoms.La.biso"]);
    expect([...tieSources({ expression: "Bm * exp(Bm) + Bo" }, one.variables)]).toEqual(["vars.Bm"]);
  });

  const all = [
    { insert: "Bm", what: "User variable", value: 0.5 },
    { insert: "La.biso", what: "La Biso", value: 0.31234 },
    { insert: "B.biso", what: "B Biso", value: 0.4 },
    { insert: "cell.a", what: "a", value: 4.15 },
    { insert: "exp(", what: "Function", value: null },
  ];

  it("lists every name right after the =, and waits for a letter after that", () => {
    expect(nameList("= ", 2, all)).toHaveLength(5);
    expect(nameList("= Bm + ", 7, all)).toEqual([]);
    // what is typed first, then what contains it, in the name or what it is
    expect(nameList("= bi", 4, all).map((c) => c.insert)).toEqual(["La.biso", "B.biso"]);
    expect(nameList("= B", 3, all).map((c) => c.insert)).toEqual(["Bm", "B.biso", "La.biso"]);
    // a list holding only what is typed is no list
    expect(nameList("= Bm", 4, all)).toEqual([]);
    // a name typed whole comes first, so Enter keeps it
    const xs = [{ insert: "xa", what: "User variable", value: 1 },
                { insert: "x", what: "User variable", value: 2 }];
    expect(nameList("= 2*x", 5, xs).map((c) => c.insert)).toEqual(["x", "xa"]);
    expect(fragmentAt("= 2*La.bi + 1", 9)).toEqual({ start: 4, fragment: "La.bi" });
  });

  it("inserts a name in place of the one being typed", () => {
    expect(insertName("= 2*La + 1", 6, "La.biso")).toEqual({ text: "= 2*La.biso + 1", caret: 11 });
    expect(insertName("= ", 2, "Bm")).toEqual({ text: "= Bm", caret: 4 });
  });

  it("names the variable a parameter becomes, and renames it in the formula", () => {
    expect(variableFor("La.biso", new Set(), new Set())).toBe("La_biso");
    expect(variableFor("La.biso", new Set(["La_biso"]), new Set())).toBe("La_biso_");
    expect(variableFor("exp", new Set(), new Set(["exp"]))).toBe("exp_");
    // every spelling of the parameter, never a longer name nor a function
    expect(renamePath("= La.biso * la.biso + phases.0.atoms.La.biso + La.biso2",
                      "phases.0.atoms.La.biso", "La_biso", ctx))
      .toBe("= La_biso * La_biso + La_biso + La.biso2");
    expect(renamePath("= exp(Bm)", "vars.Bm", "x", ctx)).toBe("= exp(x)");
    expect(hintValue(0.312345)).toBe("0.3123");
    expect(hintValue(null)).toBe("");
  });

  it("reads an atom by the label it is about to take, in the name it has now", () => {
    const at = { labels: [["La", "B", "O1"]], variables: new Set(["Bm"]),
      known: new Set(["phases.0.scale", "phases.0.atoms.La.biso", "phases.0.atoms.B.biso",
                      "phases.0.atoms.O1.biso", "vars.Bm"]) };
    const to = (pairs: [string, string][]) => new Map(pairs.map(([l, n]) => [`phases.0.atoms.${l}`, n]));
    expect(storedNames("= 2*La9.biso + La.biso + Bm", to([["La", "La9"]]), at))
      .toBe("= 2*La.biso + La.biso + Bm");
    expect(storedNames("= phases.0.atoms.La9.biso - la9.biso", to([["La", "La9"]]), at))
      .toBe("= La.biso - La.biso");
    // a name an atom still has is that atom, so a pending swap is never guessed
    expect(storedNames("= B.biso", to([["La", "B"], ["B", "La"]]), at)).toBe("= B.biso");
    // nothing else is touched: a function, an unknown name, no rename, a number
    expect(storedNames("= exp(Bm) + La8.biso", to([["La", "exp"]]), at)).toBe("= exp(Bm) + La8.biso");
    expect(storedNames("= La9.biso", new Map(), at)).toBe("= La9.biso");
    expect(storedNames("0.5", to([["La", "La9"]]), at)).toBe("0.5");
  });

  it("writes a value in the list by the person's Numbers choice", () => {
    const was = numberFormat.value;
    try {
      numberFormat.value = "sci";
      expect(hintValue(0.00050071)).toBe("5.007×10⁻⁴");
      expect(hintValue(-0.000999996)).toBe("−1×10⁻³");
      numberFormat.value = "plain";
      expect(hintValue(0.00050071)).toBe("0.0005007");
      expect(hintValue(-12345.6)).toBe("−12350");
    } finally {
      numberFormat.value = was;
    }
  });
});
