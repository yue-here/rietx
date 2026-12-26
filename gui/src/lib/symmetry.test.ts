import { describe, expect, it } from "vitest";

import {
  entryLines,
  noteTone,
  shortPath,
  siteLines,
  symbolChanged,
  wyckoffLabel,
} from "./symmetry";

describe("noteTone", () => {
  it("separates the one kind that blocks from the ones that only warn", () => {
    expect(noteTone("orbit_collision")).toBe("bad");
    for (const kind of ["setting_change", "centring_change",
                        "multiplicity_change", "free_paths_dropped",
                        "free_paths_renumbered"]) {
      expect(noteTone(kind)).toBe("warn");
    }
    // a shared site is legal modelling and a pre-existing collision is not this
    // edit's — both are facts about the change, not complaints about it
    expect(noteTone("orbit_collision_shared")).toBe("info");
    expect(noteTone("orbit_collision_existing")).toBe("info");
    expect(noteTone("something_a_later_wp_adds")).toBe("info");
  });
});

describe("entryLines", () => {
  it("leads with the count, because that is the part a reader acts on", () => {
    expect(entryLines({ added: [], removed: [], tied: [],
                        untied: ["phases.0.cell.c"], locked: [], unlocked: [] }))
      .toEqual(["1 stop being tied and refine on their own: cell.c"]);
  });

  it("truncates the paths and never the count", () => {
    const added = ["a", "b", "c", "d", "e", "f"].map((n) => `phases.0.atoms.La.${n}`);
    const [line] = entryLines({ added });
    expect(line.startsWith("6 parameter(s) appear: ")).toBe(true);
    expect(line.endsWith(" … +2")).toBe(true);
  });

  it("says nothing at all when nothing moves", () => {
    expect(entryLines(undefined)).toEqual([]);
    expect(entryLines({ added: [], removed: [] })).toEqual([]);
  });
});

describe("siteLines", () => {
  it("reports the order change and holds the DOF count steady when it is", () => {
    expect(siteLines([{ label: "B",
                        from: { order: 8, dofs: 1, multiplicity: 6 },
                        to: { order: 4, dofs: 1, multiplicity: 6 } }]))
      .toEqual(["B: site symmetry order 8 → 4, 1 coordinate DOF(s)"]);
    expect(siteLines([{ label: "La",
                        from: { order: 48, dofs: 0, multiplicity: 1 },
                        to: { order: 1, dofs: 3, multiplicity: 48 } }]))
      .toEqual(["La: site symmetry order 48 → 1, multiplicity 1 → 48, "
                + "0 → 3 coordinate DOF(s)"]);
    expect(siteLines(undefined)).toEqual([]);
  });

  it("says the multiplicity moved even when nothing else did", () => {
    // NAC's I 21 3 → I 41 3 2, found in a browser: same order, same DOFs, same
    // ties, same centring — and twice as many atoms in the cell.
    expect(siteLines([{ label: "Ca1",
                        from: { order: 2, dofs: 1, multiplicity: 12 },
                        to: { order: 2, dofs: 1, multiplicity: 24 } }]))
      .toEqual(["Ca1: site symmetry order 2 → 2, multiplicity 12 → 24, "
                + "1 coordinate DOF(s)"]);
  });
});

describe("wyckoffLabel", () => {
  const letters = [
    { path: "phases.0.atoms.La", atom: 0, label: "La", wyckoff: "1a",
      site_symmetry: "m-3m", multiplicity: 1 },
    { path: "phases.0.atoms.B", atom: 1, label: "B", error: "spglib disagreed" },
  ];

  it("is empty until the letters are fetched, and stays empty on a failure", () => {
    expect(wyckoffLabel(letters, "phases.0.atoms.La")).toBe("1a, m-3m");
    expect(wyckoffLabel(letters, "phases.0.atoms.B")).toBe("");
    expect(wyckoffLabel(letters, "phases.0.atoms.Gone")).toBe("");
    expect(wyckoffLabel(undefined, "phases.0.atoms.La")).toBe("");
  });
});

describe("symbolChanged", () => {
  it("asks whether the text differs and nothing else", () => {
    // deliberately not a symbol grammar: gemmi's table is the authority and it
    // is on the other side of the wire, so a client-side regex would refuse
    // perfectly legal settings — the second-copy trap in miniature
    expect(symbolChanged("P 4/m m m", "P m -3 m")).toBe(true);
    expect(symbolChanged("  P m -3 m  ", "P m -3 m")).toBe(false);
    expect(symbolChanged("", "P m -3 m")).toBe(false);
    expect(symbolChanged("R -3 c:R", "R -3 c:H")).toBe(true);
    expect(symbolChanged("230", "I a -3 d")).toBe(true);
  });
});

describe("shortPath", () => {
  it("drops the prefix the panel is already inside", () => {
    expect(shortPath("phases.0.atoms.B.dof.0")).toBe("atoms.B.dof.0");
    expect(shortPath("instrument.profile.w")).toBe("profile.w");
    expect(shortPath("phases.12.cell.c")).toBe("cell.c");
  });
});
