import { describe, expect, it } from "vitest";
import { buildTree, cellFoldText, triState, type AtomTable, type Group } from "./paramtree";
import type { ParamRow } from "./table";

function r(path: string, extra: Partial<ParamRow> = {}): ParamRow {
  return {
    path, value: 1, vary: false, lo: -Infinity, hi: Infinity, tie: null, locked: false,
    held: false, esd: null, mode_fixed: false, needs_held_cell: false, refinable: true,
    held_because: "", help_key: null, ...extra,
  };
}

const tied = (source: string) => ({ refinable: false, tie: { sources: [source] },
                                     held_because: `tied: = 1·${source}` });
const locked = { refinable: false, locked: true, held_because: "structurally fixed" };

// fluorapatite's shape: hexagonal P 63/m, one atom on a 3-fold axis (one DOF, z)
const ROWS: ParamRow[] = [
  r("phases.0.cell.a"), r("phases.0.cell.b", tied("phases.0.cell.a")), r("phases.0.cell.c"),
  r("phases.0.cell.alpha", { ...locked, value: 90 }), r("phases.0.cell.beta", { ...locked, value: 90 }),
  r("phases.0.cell.gamma", { ...locked, value: 120 }),
  r("phases.0.scale"), r("phases.0.lor_size"), r("phases.0.gauss_strain"),
  r("phases.0.atoms.0.x", locked), r("phases.0.atoms.0.y", locked),
  r("phases.0.atoms.0.z", tied("phases.0.atoms.0.dof.0")), r("phases.0.atoms.0.dof.0"),
  r("phases.0.atoms.0.occ"), r("phases.0.atoms.0.biso"),
  r("phases.0.preferred_orientation.r", { help_key: "phases.*.preferred_orientation.r" }),
  r("instrument.zero_shift"), r("instrument.profile.u"), r("instrument.profile.w"),
  r("instrument.background.c0"), r("instrument.background.c1"), r("instrument.polarization"),
];

const INFO = {
  phases: [{ name: "fluorapatite", space_group: "P 63/m", crystal_system: "hexagonal",
             ties: { b: "a" }, fixed_angles: { alpha: 90, beta: 90, gamma: 120 },
             atoms: [{ label: "CA1", species: "Ca" }] }],
  sites: [{ path: "phases.0.atoms.0", dof_paths: ["phases.0.atoms.0.dof.0"],
            dof_directions: [[0, 0, 1]] }],
  letters: [{ path: "phases.0.atoms.0", wyckoff: "4f", multiplicity: 4, site_symmetry: "3.." }],
  titleOf: (key: string | null) => (key ? "March-Dollase r" : null),
};

describe("the Parameters panel tree (WP-2126)", () => {
  it("folds what the setting holds into the crystallographer's line", () => {
    expect(cellFoldText({ b: "a", c: "a" }, { alpha: 90, beta: 90, gamma: 90 }))
      .toBe("a = b = c, α = β = γ = 90°");
    expect(cellFoldText({ b: "a" }, { alpha: 90, beta: 90, gamma: 120 }))
      .toBe("a = b, α = β = 90°, γ = 120°");
    // rhombohedral axes: the lengths and the angles are each one free value
    expect(cellFoldText({ b: "a", c: "a", beta: "alpha", gamma: "alpha" }, {}))
      .toBe("a = b = c, α = β = γ");
    expect(cellFoldText({}, {})).toBe("");
  });

  it("puts single parameters first, then groups in refinement order, then the atoms", () => {
    const [phase, instrument] = buildTree(ROWS, INFO);
    expect(phase.title).toBe("fluorapatite");
    expect(phase.items.map((it) => it.kind === "row" ? it.label
      : it.kind === "group" ? it.title : "atoms"))
      .toEqual(["Scale", "March-Dollase r", "Cell", "Size and strain", "atoms"]);
    expect(instrument.items.map((it) => it.kind === "row" ? it.label
      : it.kind === "group" ? it.title : "atoms"))
      .toEqual(["Zero shift", "Background", "Peak shape", "Source and geometry"]);
  });

  it("shows the cell's free rows and folds the held ones", () => {
    const cell = buildTree(ROWS, INFO)[0].items.find(
      (it): it is Group => it.kind === "group" && it.title === "Cell")!;
    expect(cell.lines.map((l) => l.label)).toEqual(["a", "c"]);
    expect(cell.fold?.text).toBe("a = b, α = β = 90°, γ = 120°");
    expect(cell.fold?.lines.map((l) => l.label)).toEqual(["b", "α", "β", "γ"]);
    expect(cell.members.map((m) => m.path)).toEqual(["phases.0.cell.a", "phases.0.cell.c"]);
  });

  it("draws the background as one group with no coefficient rows", () => {
    const bg = buildTree(ROWS, INFO)[1].items.find(
      (it): it is Group => it.kind === "group" && it.title === "Background")!;
    expect(bg.lines).toEqual([]);
    expect(bg.summary).toBe("2 terms");
    expect(bg.members.length).toBe(2);
  });

  it("makes one atom one row, its box beside the coordinate the DOF moves", () => {
    const table = buildTree(ROWS, INFO)[0].items.at(-1) as AtomTable;
    expect(table.atoms.length).toBe(1);
    const atom = table.atoms[0];
    expect([atom.label, atom.species, atom.wyckoff, atom.multiplicity])
      .toEqual(["CA1", "Ca", "4f", 4]);
    expect(atom.x.dof).toBeNull();
    expect(atom.y.dof).toBeNull();
    expect(atom.z.dof?.path).toBe("phases.0.atoms.0.dof.0");
    expect(atom.dofs.map((d) => d.path)).toEqual(["phases.0.atoms.0.dof.0"]);
  });

  it("tells two members of one family apart by the index their path names", () => {
    const rows = [r("instrument.source.lines.0.weight", { help_key: "w" }),
                  r("instrument.source.lines.1.weight", { help_key: "w" }),
                  r("instrument.polarization", { help_key: "p" })];
    const titles: Record<string, string> = { w: "Emission line weight", p: "Polarisation factor" };
    const source = buildTree(rows, { ...INFO, titleOf: (k) => (k ? titles[k] : null) })[0]
      .items.find((it): it is Group => it.kind === "group")!;
    expect(source.lines.map((l) => l.label))
      .toEqual(["Emission line weight 0", "Emission line weight 1", "Polarisation factor"]);
  });

  it("keeps every row reachable: a row the filter keeps is somewhere in the tree", () => {
    const tree = buildTree(ROWS, { ...INFO, keep: (p) => p.includes("profile") });
    expect(tree.length).toBe(1);
    expect(tree[0].items.length).toBe(1);
  });

  it("reads a set of boxes as on, off or mixed", () => {
    expect(triState([true, true])).toBe(true);
    expect(triState([false, false])).toBe(false);
    expect(triState([true, false])).toBeNull();
  });
});

describe("an anisotropic atom's U^ij lines (WP-2378, inventory row 130)", () => {
  // the table's rows for a tensor: six components tied to the site's ADP
  // DOFs or held at zero, and the DOFs themselves (`ParameterTable`)
  const tensor = (base: string, dofs: number, zero: string[]) => [
    ...["u11", "u22", "u33", "u12", "u13", "u23"].map((u) => r(`${base}.${u}`,
      zero.includes(u) ? { ...locked, value: 0, help_key: `phases.*.atoms.*.${u}` }
        : { ...tied(`${base}.adp.0`), help_key: `phases.*.atoms.*.${u}` })),
    ...Array.from({ length: dofs }, (_, k) => r(`${base}.adp.${k}`, { help_key: "phases.*.atoms.*.adp.*" })),
  ];
  const aniso = (patterns: number[][], zero: string[]) => {
    const base = "phases.0.atoms.0";
    const rows = [...ROWS.filter((x) => !x.path.startsWith(`${base}.biso`)),
                  r(`${base}.biso`, locked), ...tensor(base, patterns.length, zero)];
    const info = { ...INFO, sites: [{ ...INFO.sites[0],
      adp_paths: patterns.map((_, k) => `${base}.adp.${k}`), adp_patterns: patterns }] };
    const tree = buildTree(rows, info);
    return { tree, atom: (tree[0].items.at(-1) as AtomTable).atoms[0] };
  };

  it("opens one line per DOF under the atom and folds the rest as the cell's are", () => {
    // fluorapatite's 4f site, on a 3-fold axis: U11 = U22 = 2·U12 and U33
    const { tree, atom } = aniso([[0, 0, 1, 0, 0, 0], [2, 2, 0, 1, 0, 0]], ["u13", "u23"]);
    expect(atom.adp!.lines.map((l) => [l.label, l.dof.path])).toEqual([
      ["U₃₃", "phases.0.atoms.0.adp.0"], ["U₁₂", "phases.0.atoms.0.adp.1"]]);
    expect(atom.adp!.fold).toBe("U₁₁ = U₂₂ = 2U₁₂, U₁₃ = U₂₃ = 0");
    // the fold opens the tied components; the zeroes are its last clause
    expect(atom.adp!.folded.map((l) => l.label)).toEqual(["U₁₁", "U₂₂"]);
    // none of the tensor's rows lands anywhere but under its atom
    const elsewhere = tree.flatMap((s) => s.items).filter((it) => it.kind !== "atoms")
      .flatMap((it) => (it.kind === "row" ? [it.row.path] : it.kind === "group"
        ? [...it.lines, ...(it.fold?.lines ?? [])].map((l) => l.row.path) : []));
    expect(elsewhere.filter((p) => /\.(u\d\d|adp\.\d+)$/.test(p))).toEqual([]);
  });

  it("writes a cubic site's one DOF as an equality, and a general one with no fold", () => {
    expect(aniso([[1, 1, 1, 0, 0, 0]], ["u12", "u13", "u23"]).atom.adp!.fold)
      .toBe("U₁₁ = U₂₂ = U₃₃, U₁₂ = U₁₃ = U₂₃ = 0");
    const general = aniso([0, 1, 2, 3, 4, 5].map((i) => [0, 0, 0, 0, 0, 0].map((_, j) => +(i === j))), []);
    expect(general.atom.adp!.lines.map((l) => l.label)).toEqual(["U₁₁", "U₂₂", "U₃₃", "U₁₂", "U₁₃", "U₂₃"]);
    expect(general.atom.adp!.fold).toBe("");
  });

  it("calls no component zero that a filtered-out DOF moves", () => {
    const base = "phases.0.atoms.0";
    const rows = [...ROWS.filter((x) => !x.path.startsWith(`${base}.biso`)),
                  r(`${base}.biso`, locked), ...tensor(base, 2, ["u13", "u23"])];
    const info = { ...INFO, keep: (p: string) => !p.endsWith(".adp.0"), sites: [{ ...INFO.sites[0],
      adp_paths: [`${base}.adp.0`, `${base}.adp.1`],
      adp_patterns: [[0, 0, 1, 0, 0, 0], [2, 2, 0, 1, 0, 0]] }] };
    const atom = (buildTree(rows, info)[0].items.at(-1) as AtomTable).atoms[0];
    expect(atom.adp!.fold).toBe("U₁₁ = U₂₂ = 2U₁₂, U₁₃ = U₂₃ = 0");
  });

  it("places the tensor's rows by family while the site's ADP facts are absent", () => {
    const base = "phases.0.atoms.0";
    const rows = [...ROWS, ...tensor(base, 1, ["u12", "u13", "u23"])];
    const tree = buildTree(rows, INFO);
    expect((tree[0].items.at(-1) as AtomTable).atoms[0].adp).toBeNull();
    const shown = tree.flatMap((s) => s.items).filter((it) => it.kind !== "atoms")
      .flatMap((it) => (it.kind === "row" ? [it.row.path] : it.kind === "group"
        ? [...it.lines, ...(it.fold?.lines ?? [])].map((l) => l.row.path) : []));
    expect(shown).toContain(`${base}.adp.0`);
    expect(shown).toContain(`${base}.u11`);
  });

  it("opens nothing under an isotropic atom", () => {
    expect((buildTree(ROWS, INFO)[0].items.at(-1) as AtomTable).atoms[0].adp).toBeNull();
  });
});
