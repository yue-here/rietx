import { describe, expect, it } from "vitest";
import { buildTree, cellFoldText, MATRIX, phasesNamed, phaseTitle, triState, type AtomAdp, type AtomTable,
         type Group, withoutComponent } from "./paramtree";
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
  r("phases.0.atoms.CA1.x", locked), r("phases.0.atoms.CA1.y", locked),
  r("phases.0.atoms.CA1.z", tied("phases.0.atoms.CA1.dof.0")), r("phases.0.atoms.CA1.dof.0"),
  r("phases.0.atoms.CA1.occ"), r("phases.0.atoms.CA1.biso"),
  r("phases.0.preferred_orientation.r", { help_key: "phases.*.preferred_orientation.r" }),
  r("instrument.zero_shift"), r("instrument.profile.u"), r("instrument.profile.w"),
  r("instrument.background.c0"), r("instrument.background.c1"), r("instrument.polarization"),
];

const INFO = {
  phases: [{ name: "fluorapatite", space_group: "P 63/m", crystal_system: "hexagonal",
             ties: { b: "a" }, fixed_angles: { alpha: 90, beta: 90, gamma: 120 },
             atoms: [{ label: "CA1", species: "Ca" }] }],
  sites: [{ path: "phases.0.atoms.CA1", dof_paths: ["phases.0.atoms.CA1.dof.0"],
            dof_directions: [[0, 0, 1]] }],
  letters: [{ path: "phases.0.atoms.CA1", wyckoff: "4f", multiplicity: 4, site_symmetry: "3.." }],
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
    expect(atom.z.dof?.path).toBe("phases.0.atoms.CA1.dof.0");
    expect(atom.dofs.map((d) => d.path)).toEqual(["phases.0.atoms.CA1.dof.0"]);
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

  it("gives each broad or extra peak a group of its own, after the background (WP-2378)", () => {
    const at = (i: number, fields: Record<string, number>) => Object.entries(fields).map(([f, value]) =>
      r(`instrument.extra_components.${i}.${f}`, { value, help_key: `instrument.extra_components.*.${f}` }));
    const rows = [...ROWS, ...at(0, { center: 31.204567, area: 4, fwhm: 0.1, eta: 0.5 }),
                  ...at(1, { position: 25, height: 300, fwhm: 5 })];
    const groups = (keep?: (p: string) => boolean) => buildTree(rows, { ...INFO, keep })
      .find((s) => s.key === "instrument")!.items.filter((it): it is Group => it.kind === "group");
    const [bg, peak, hump, shape] = groups();
    expect([bg, peak, hump, shape].map((g) => g.title)).toEqual([
      "Background", "Extra peak at 31.205°", "Broad background peak at 25°", "Peak shape"]);
    expect(peak.lines.map((l) => l.label)).toEqual(["2θ", "Area", "Width", "Mixing"]);
    expect(hump.lines.map((l) => [l.label, l.row.path])).toEqual([
      ["2θ", "instrument.extra_components.1.position"], ["Height", "instrument.extra_components.1.height"],
      ["Width", "instrument.extra_components.1.fwhm"]]);
    expect([peak, hump].map((g) => [g.component?.index, g.component?.kind])).toEqual([[0, "peak"], [1, "hump"]]);
    // a filter that hides a peak's 2θ still knows which peak the row is of
    expect(groups((p) => p === "instrument.extra_components.1.fwhm").map((g) => [g.title, g.lines.length]))
      .toEqual([["Broad background peak at 25°", 1]]);
  });

  it("reads a path past a deleted peak, which moves the later ones up (WP-2378)", () => {
    const at = (i: number) => `instrument.extra_components.${i}.area`;
    expect([at(0), at(1), at(2), at(10), "instrument.zero_shift"].map((p) => withoutComponent(p, 1)))
      .toEqual([at(0), null, at(1), at(9), "instrument.zero_shift"]);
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
    const base = "phases.0.atoms.CA1";
    const rows = [...ROWS.filter((x) => !x.path.startsWith(`${base}.biso`)),
                  r(`${base}.biso`, locked), ...tensor(base, patterns.length, zero)];
    const info = { ...INFO, sites: [{ ...INFO.sites[0],
      adp_paths: patterns.map((_, k) => `${base}.adp.${k}`), adp_patterns: patterns }] };
    const tree = buildTree(rows, info);
    return { tree, atom: (tree[0].items.at(-1) as AtomTable).atoms[0] };
  };

  /** the matrix as text, row by row, upper triangle: a free element as
   *  `U₁₁:adp.k` (×factor where it is not 1), a tied one as its relation */
  const matrix = (adp: AtomAdp) => MATRIX.map((line) => line.map((at) => {
    if (at === null) return "";
    const c = adp.cells[at];
    if (!c.dof) return c.relation;
    return `${c.label}:${c.dof.path.split(".").slice(-2).join(".")}${c.factor === 1 ? "" : `×${c.factor}`}`;
  }));

  it("draws the 3 × 3 matrix, free elements named by the diagonal first (2026-12-17 ruling)", () => {
    // fluorapatite's 4f site, on a 3-fold axis: the integer basis is U33 and
    // (2, 2, 0, 1, 0, 0), so U₁₁ is free at twice its DOF and U₁₂ = ½U₁₁
    const { tree, atom } = aniso([[0, 0, 1, 0, 0, 0], [2, 2, 0, 1, 0, 0]], ["u13", "u23"]);
    expect(matrix(atom.adp!)).toEqual([
      ["U₁₁:adp.1×2", "= ½U₁₁", "0"],
      ["", "= U₁₁", "0"],
      ["", "", "U₃₃:adp.0"]]);
    // the free elements in reading order: what a shift-range runs over
    expect(atom.adp!.dofs.map((d) => d.path)).toEqual(["phases.0.atoms.CA1.adp.1", "phases.0.atoms.CA1.adp.0"]);
    // none of the tensor's rows lands anywhere but under its atom
    const elsewhere = tree.flatMap((s) => s.items).filter((it) => it.kind !== "atoms")
      .flatMap((it) => (it.kind === "row" ? [it.row.path] : it.kind === "group"
        ? [...it.lines, ...(it.fold?.lines ?? [])].map((l) => l.row.path) : []));
    expect(elsewhere.filter((p) => /\.(u\d\d|adp\.\d+)$/.test(p))).toEqual([]);
  });

  it("writes a cubic site's one DOF as equalities, and a general one all free", () => {
    expect(matrix(aniso([[1, 1, 1, 0, 0, 0]], ["u12", "u13", "u23"]).atom.adp!)).toEqual([
      ["U₁₁:adp.0", "0", "0"], ["", "= U₁₁", "0"], ["", "", "= U₁₁"]]);
    const general = aniso([0, 1, 2, 3, 4, 5].map((i) => [0, 0, 0, 0, 0, 0].map((_, j) => +(i === j))), []);
    expect(matrix(general.atom.adp!)).toEqual([
      ["U₁₁:adp.0", "U₁₂:adp.3", "U₁₃:adp.4"], ["", "U₂₂:adp.1", "U₂₃:adp.5"], ["", "", "U₃₃:adp.2"]]);
  });

  it("writes a sign and a factor against the named element", () => {
    // a trigonal site with U₁₃ = −U₂₃ beside U₁₂, and a monoclinic-like U₂₃ = ½U₁₃
    const { atom } = aniso([[1, 1, 1, 0, 0, 0], [0, 0, 0, 1, -1, -1]], []);
    expect(matrix(atom.adp!)).toEqual([
      ["U₁₁:adp.0", "U₁₂:adp.1", "= −U₁₂"], ["", "= U₁₁", "= −U₁₂"], ["", "", "= U₁₁"]]);
    expect(matrix(aniso([[1, 0, 0, 0, 0, 0], [0, 1, 1, 0, 0, 0], [0, 0, 0, 0, 2, 1]], []).atom.adp!))
      .toEqual([["U₁₁:adp.0", "0", "U₁₃:adp.2×2"], ["", "U₂₂:adp.1", "= ½U₁₃"], ["", "", "= U₂₂"]]);
  });

  it("calls no element zero that a filtered-out DOF moves", () => {
    const base = "phases.0.atoms.CA1";
    const rows = [...ROWS.filter((x) => !x.path.startsWith(`${base}.biso`)),
                  r(`${base}.biso`, locked), ...tensor(base, 2, ["u13", "u23"])];
    const info = { ...INFO, keep: (p: string) => !p.endsWith(".adp.0"), sites: [{ ...INFO.sites[0],
      adp_paths: [`${base}.adp.0`, `${base}.adp.1`],
      adp_patterns: [[0, 0, 1, 0, 0, 0], [2, 2, 0, 1, 0, 0]] }] };
    const atom = (buildTree(rows, info)[0].items.at(-1) as AtomTable).atoms[0];
    const u33 = atom.adp!.cells[2];
    expect([u33.dof, u33.relation, u33.component?.path]).toEqual([null, "", `${base}.u33`]);
    expect(atom.adp!.cells[3].relation).toBe("= ½U₁₁");
  });

  it("places the tensor's rows by family while the site's ADP facts are absent", () => {
    const base = "phases.0.atoms.CA1";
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

describe("phaseTitle (WP-2378, the second review)", () => {
  it("names a phase by the model's name, and by its place where it has none", () => {
    expect(phaseTitle("fluorapatite", 0)).toBe("fluorapatite");
    expect(phaseTitle("", 1)).toBe("Phase 2");
    expect(phaseTitle(undefined, 0)).toBe("Phase 1");
    // in a sentence the word and the quotes mark where the name starts and ends
    expect(phasesNamed(["cell only"])).toBe("phase 'cell only'");
    expect(phasesNamed(["a", "b"])).toBe("phases 'a', 'b'");
  });

  const s = (name: string, terms: [string, number][] | null, value = 1) =>
    r(`phases.0.microstrain.${name}`, { value, ...(terms ? { refinable: false,
      tie: { terms: terms.map(([d, c]) => [`phases.0.microstrain.${d}`, c]) } } : locked) });
  const strainOf = (rows: ParamRow[], keep?: (p: string) => boolean) =>
    buildTree(rows, { ...INFO, keep })[0].items.find((it): it is Group =>
      it.kind === "group" && it.key.endsWith("microstrain"))!;

  it("shows the strain directions that refine and folds the rest (WP-2378)", () => {
    // fluorapatite, 6/m
    const rows = [r("phases.0.scale"),
      s("s400", [["dof.0", 1]]), s("s310", [["dof.0", 2]]), s("s301", null, 0), s("s220", [["dof.0", 3]]),
      s("s211", null, 0), s("s202", [["dof.1", 1]]), s("s130", [["dof.0", 2]]), s("s112", [["dof.1", 1]]),
      s("s040", [["dof.0", 1]]), s("s022", [["dof.1", 1]]), s("s004", [["dof.2", 1]]),
      r("phases.0.microstrain.dof.0"), r("phases.0.microstrain.dof.1"), r("phases.0.microstrain.dof.2")];
    const g = strainOf(rows);
    expect(g.lines.map((l) => [l.label, l.row!.path.split(".").pop()])).toEqual([
      ["S₄₀₀", "0"], ["S₂₀₂", "1"], ["S₀₀₄", "2"]]);
    // drawn as the coefficient, so its unit and help are the coefficient's
    expect(g.lines[0].as!.path).toBe("phases.0.microstrain.s400");
    expect(g.fold!.text).toBe("S₂₀₂ = S₁₁₂ = S₀₂₂, S₄₀₀ = S₀₄₀, S₃₁₀ = S₁₃₀ = 2S₄₀₀, S₂₂₀ = 3S₄₀₀, S₃₀₁ = S₂₁₁ = 0");
    // every row stays reachable: drawn, or named by the row that carries it
    expect(g.lines.length + g.fold!.lines.length).toBe(rows.length - 1 - 3);
    // a filter that names one coefficient shows it
    const one = strainOf(rows, (p) => p.endsWith("s400"));
    expect(one.lines.map((l) => l.row!.path)).toEqual(["phases.0.microstrain.s400"]);
    expect(one.fold).toBeUndefined();
  });

  it("names a strain direction by the coefficient it carries, whatever the factor", () => {
    // no coefficient is dof.0 once over, so S₃₀₁ is typed at twice it
    const g = strainOf([r("phases.0.scale"), s("s301", [["dof.0", 2]]), s("s220", [["dof.0", 3]]),
                        s("s121", [["dof.0", 1], ["dof.1", -1]]), s("s004", [["dof.1", 1]]),
                        r("phases.0.microstrain.dof.0"), r("phases.0.microstrain.dof.1")]);
    expect(g.lines.map((l) => [l.label, l.factor])).toEqual([["S₃₀₁", 2], ["S₀₀₄", undefined]]);
    expect(g.fold!.text).toBe("S₂₂₀ = 1.5S₃₀₁, S₁₂₁ = ½S₃₀₁ − S₀₀₄");
  });

  it("puts March-Dollase's axis beside its number", () => {
    const [phase] = buildTree(ROWS, { ...INFO, phases: [{ ...INFO.phases[0], axis: [0, 0, -1] }] });
    const line = phase.items.find((it) => it.kind === "row" && it.label === "March-Dollase r")!;
    expect((line as any).note).toBe("axis (0 0 −1)");
  });
});
