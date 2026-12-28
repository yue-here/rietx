import { describe, expect, it } from "vitest";
import { filesNotes, shortNotes, type ReadNote } from "./readnotes";

const entry = (title: string) => ({ title, description: "" });
const corpus: any = {
  diagnostics: {
    CIF_CELL_FILLED_FROM_SYMMETRY: entry("Missing cell parameter taken from the space group"),
    CIF_CELL_ANGLE_CORRECTED: entry("Lattice angle set to its symmetry value"),
    CIF_ANISO_COLLAPSED: entry("ADP read as isotropic"),
    DECLARED_RANGE_RESTORED: entry("Old parameter given its default range"),
  },
  parameters: [{ paths: ["instrument.profile.v"], title: "Caglioti V" }],
};
const note = (code: string, where: string[] = [], level = "warning"): ReadNote =>
  ({ code, level, message: `${code} said`, where });
const text = (notes: ReadNote[], structure: any = null) =>
  shortNotes(notes, corpus, structure).map((l) => l.text);

describe("a file's notes as short lines (Yue, 2026-12-23)", () => {
  it("names the thing, then what happened to it", () => {
    expect(text([note("CIF_CELL_FILLED_FROM_SYMMETRY", ["phases.0.cell.b"])]))
      .toEqual(["b: missing cell parameter taken from the space group"]);
    expect(text([note("CIF_CELL_ANGLE_CORRECTED", ["phases.0.cell.beta"])]))
      .toEqual(["β: lattice angle set to its symmetry value"]);
    expect(text([note("DECLARED_RANGE_RESTORED", ["instrument.profile.v"])]))
      .toEqual(["Caglioti V: old parameter given its default range"]);
  });

  it("says a code once however many things it is about", () => {
    const structure = { phases: [{ atoms: [{ label: "Ti1" }, { label: "O1" }] }] };
    expect(text([note("CIF_ANISO_COLLAPSED", ["phases.0.atoms.Ti1.aniso"]),
                 note("CIF_ANISO_COLLAPSED", ["phases.0.atoms.O1.aniso"])], structure))
      .toEqual(["Ti1, O1: ADP read as isotropic"]);   // an acronym keeps its capitals
  });

  it("leaves an info to the fold, and says nothing of a clean file", () => {
    expect(text([note("CIF_ANISO_COLLAPSED", [], "info")])).toEqual([]);
    expect(shortNotes(undefined, corpus)).toEqual([]);
    expect(shortNotes([], corpus)).toEqual([]);
  });

  it("prints the code where the help has not landed", () => {
    expect(shortNotes([note("CIF_X")], null)).toEqual([{ code: "CIF_X", level: "warning", text: "CIF_X" }]);
  });

  it("names the files of a series, and counts the rest", () => {
    const files = ["a", "b", "c", "d", "e"].map((f) =>
      ({ filename: `${f}.xye`, diagnostics: [note("CIF_CELL_ANGLE_CORRECTED")] }));
    expect(filesNotes(files, corpus).map((l) => l.text))
      .toEqual(["a.xye, b.xye, c.xye and 2 more: lattice angle set to its symmetry value"]);
    expect(filesNotes([{ filename: "clean.xye" }], corpus)).toEqual([]);
  });
});
