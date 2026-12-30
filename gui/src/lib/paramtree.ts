/**
 * The Parameters panel as a tree: sections, rows, groups and atom tables (WP-2126).
 *
 * Grouping B, ruled 2026-11-07: a family of parameters for one effect is a
 * group, a single parameter is a row; rows come first, then groups in the
 * order a refinement frees them. One atom is one row (2026-11-06). The cell's
 * rows that cannot be freed fold into one line in the crystallographer's
 * notation, `a = b = c, α = β = γ = 90°`, built from the setting's own ties and
 * fixed angles (`crystallography.symmetry.cell_constraints`, served on `GET
 * /api/structure`'s `symmetry` arm) rather than from the crystal system's name,
 * which cannot tell a rhombohedral setting from a hexagonal one.
 *
 * Nothing here decides what a row *is*: the families are the server's
 * `help_key` globs, the held reasons the server's fields. A path no rule below
 * places still lands somewhere, grouped by its family, so no parameter of the
 * old table becomes unreachable.
 */
import { leafName, type ParamRow } from "./table";
import { atomBase, atomIndex, splitAtom } from "./atompath";
import { formatHkl } from "./peaks";
import { plainFigures } from "./numslot";

export interface PhaseInfo {
  name: string;
  space_group: string;
  crystal_system?: string;
  /** the setting's cell ties, `{b: "a", c: "a"}` */
  ties?: Record<string, string>;
  /** the setting's fixed angles, `{alpha: 90, beta: 90, gamma: 120}` */
  fixed_angles?: Record<string, number>;
  /** March-Dollase's axis, the hkl of the plane the grains lie on */
  axis?: readonly number[] | null;
  atoms: Array<{ label: string; species: string }>;
}

export interface SiteInfo {
  path: string;
  dof_paths: string[];
  dof_directions: number[][];
  /** the ADP DOFs, empty unless the atom is anisotropic */
  adp_paths?: string[];
  /** each ADP DOF's U^ij pattern, in U11 U22 U33 U12 U13 U23 order */
  adp_patterns?: number[][];
}

export interface LetterInfo {
  path: string;
  wyckoff?: string;
  multiplicity?: number;
  site_symmetry?: string;
}

export interface TreeInfo {
  phases: PhaseInfo[];
  sites: SiteInfo[];
  letters: LetterInfo[];
  /** the corpus title of a family, or null */
  titleOf: (helpKey: string | null) => string | null;
  /** keep only these rows (the filter); everything when absent */
  keep?: (path: string) => boolean;
}

export interface Line {
  kind: "row";
  key: string;
  row: ParamRow;
  label: string;
  /** the slot column this row's number shares */
  column: string;
  /** a fact of the row's that is no parameter, drawn where a unit is */
  note?: string;
  /** what the row shows is `factor` times its parameter, as a free U^ij
   *  element is (`AdpCell`); 1 where absent */
  factor?: number;
  /** the parameter this row stands for, whose unit and help it takes: a strain
   *  direction is drawn as the coefficient that names it */
  as?: ParamRow;
}

export interface Fold {
  text: string;
  lines: Line[];
}

export interface Group {
  kind: "group";
  key: string;
  title: string;
  lines: Line[];
  /** what the group's toggle frees and fixes: its rows a user may free */
  members: ParamRow[];
  fold?: Fold;
  /** a group drawn without its rows (the background's coefficients) */
  summary?: string;
  /** the group is one member of `Instrument.extra_components`, whose head
   *  carries the menu that deletes it */
  component?: Component;
}

/** One broad background peak or extra peak (WP-2378). */
export interface Component {
  /** its place in `Instrument.extra_components`, which its paths carry */
  index: number;
  kind: "hump" | "peak";
  /** `Extra peak at 31.2°` */
  title: string;
}

export interface AtomCell {
  row: ParamRow | null;
  /** the DOF whose box sits beside this coordinate, if this is the first
   *  coordinate that DOF moves (a box sits by what it controls, never by a
   *  follower — second review, 2026-11-07) */
  dof: ParamRow | null;
}

/** One element of an anisotropic atom's U^ij tensor. An element the site
 *  leaves free shows its value and its DOF's box; an element the site ties
 *  shows the relation instead, `= U₁₁`, `= ½U₁₁` or `0` (the maintainer's
 *  ruling of 2026-12-17: the 3 × 3 matrix, tied elements greyed and named). */
export interface AdpCell {
  /** the element's place in U11 U22 U33 U12 U13 U23 order */
  index: number;
  /** `U₁₁` and the like */
  label: string;
  /** the element's own row, a tie onto the DOFs or locked at zero */
  component: ParamRow | null;
  /** a free element: the DOF that moves it; null for a tied one, and for a
   *  free one whose DOF the filter left out */
  dof: ParamRow | null;
  /** a free element is `factor` times its DOF (2 where the integer basis
   *  carries U₁₁ = 2·DOF), so its value and an edit convert through it */
  factor: number;
  /** a tied element's relation, `= U₁₁` or `0`; "" for a free one */
  relation: string;
}

/** An anisotropic atom's tensor as the six upper-triangle elements, and the
 *  DOFs in the order the matrix reads them (row by row). */
export interface AtomAdp {
  cells: AdpCell[];
  dofs: ParamRow[];
}

/** Where each element sits in the 3 × 3 matrix: `MATRIX[i][j]` is its index
 *  in U11 U22 U33 U12 U13 U23 order, null below the diagonal, since U is
 *  symmetric and U₂₁ is U₁₂ by definition. */
export const MATRIX: ReadonlyArray<ReadonlyArray<number | null>> = [
  [0, 3, 4],
  [null, 1, 5],
  [null, null, 2],
];

export interface AtomRow {
  key: string;
  /** `phases.0.atoms.O1` */
  path: string;
  index: number;
  label: string;
  species: string;
  wyckoff: string;
  siteSymmetry: string;
  multiplicity: number | null;
  x: AtomCell;
  y: AtomCell;
  z: AtomCell;
  occ: ParamRow | null;
  biso: ParamRow | null;
  /** every DOF row of the site, for the padlock */
  dofs: ParamRow[];
  /** the U^ij matrix, opened under the atom while it is anisotropic */
  adp: AtomAdp | null;
}

export interface AtomTable {
  kind: "atoms";
  key: string;
  phase: number;
  atoms: AtomRow[];
}

export type Item = Line | Group | AtomTable;

export interface Section {
  key: string;
  kind: "phase" | "instrument" | "variables" | "other";
  title: string;
  spaceGroup: string;
  system: string;
  items: Item[];
}

const GREEK: Record<string, string> = { alpha: "α", beta: "β", gamma: "γ" };
const LENGTHS = ["a", "b", "c"];
const ANGLES = ["alpha", "beta", "gamma"];

/** The folded line for a cell's held rows: `a = b = c, α = β = γ = 90°`.
 *
 * Built from the setting's ties and fixed angles: each source with what is tied
 * to it is one equality (`a = b`, or `α = β = γ` on rhombohedral axes, where
 * α is free); fixed angles group by value, in α β γ order. Empty when the
 * setting holds nothing (triclinic). */
export function cellFoldText(ties: Record<string, string> = {},
                             fixed: Record<string, number> = {}): string {
  const parts: string[] = [];
  const glyph = (name: string) => GREEK[name] ?? name;
  for (const family of [LENGTHS, ANGLES]) {
    for (const source of family) {
      const tied = family.filter((name) => ties[name] === source);
      if (tied.length) parts.push([source, ...tied].map(glyph).join(" = "));
    }
  }
  const byValue = new Map<string, string[]>();
  for (const name of ANGLES) {
    if (!(name in fixed)) continue;
    const value = `${Number(fixed[name].toFixed(4))}`;
    byValue.set(value, [...(byValue.get(value) ?? []), glyph(name)]);
  }
  for (const [value, names] of byValue) parts.push(`${names.join(" = ")} = ${value}°`);
  return parts.join(", ");
}

const SUBSCRIPTS = "₀₁₂₃₄₅₆₇₈₉";

/** `s400` as the literature writes it, S₄₀₀. */
const strainName = (path: string): string =>
  leaf(path).replace(/^s/, "S").replace(/\d/g, (d) => SUBSCRIPTS[Number(d)]);

/** The anisotropic strain as one group (WP-2378). The rows that refine are the
 *  directions the symmetry allows, and each goes by the first coefficient that
 *  is a multiple of it alone. The other coefficients fold into one line in the
 *  cell's notation, `S₄₀₀ = S₀₄₀, S₃₁₀ = S₁₃₀ = 2S₄₀₀`, read off the server's
 *  own ties. `kept` is what the filter shows of `all`. */
function strainGroup(key: string, all: readonly ParamRow[], kept: readonly ParamRow[]): Group {
  const parts = all.filter((r) => !r.path.includes(".dof."));
  const termsOf = (r: ParamRow) => (r.tie?.terms ?? []).filter(([, c]) => c !== 0);
  const own = new Map<string, { row: ParamRow; factor: number }>();
  for (const unit of [true, false]) {
    for (const r of parts) {
      const terms = termsOf(r);
      if (terms.length !== 1 || own.has(terms[0][0]) || (unit && terms[0][1] !== 1)) continue;
      own.set(terms[0][0], { row: r, factor: terms[0][1] });
    }
  }
  const shown = new Set(kept.map((r) => r.path));
  const lines = kept.filter((r) => r.path.includes(".dof.")).map((r): Line => {
    const o = own.get(r.path);
    return { ...line(r, o ? strainName(o.row.path) : leafName(r.path), key),
             ...(o ? { as: o.row } : {}), ...(o && o.factor !== 1 ? { factor: o.factor } : {}) };
  });
  // a coefficient that names a direction is that direction's row, and stands
  // for it where a filter kept the coefficient alone
  const naming = new Set([...own.values()].map((o) => o.row.path));
  for (const [dof, o] of own) {
    if (!shown.has(dof) && shown.has(o.row.path)) lines.push(line(o.row, strainName(o.row.path), key));
  }
  const hidden = kept.filter((r) => !r.path.includes(".dof.") && !naming.has(r.path));
  const relation = (r: ParamRow) => {
    const terms = termsOf(r);
    if (!terms.length) return "0";
    return terms.map(([dof, c], n) => {
      const o = own.get(dof);
      const text = `${factor(c / (o?.factor ?? 1))}${o ? strainName(o.row.path) : leafName(dof)}`;
      return n === 0 ? text : text.startsWith("−") ? ` − ${text.slice(1)}` : ` + ${text}`;
    }).join("");
  };
  const equal = new Map<string, string[]>();
  for (const r of hidden) {
    const to = relation(r);
    equal.set(to, [...(equal.get(to) ?? []), strainName(r.path)]);
  }
  // a row's own equals first and read from it, as the cell's `a = b` does;
  // zeros last
  const heads = new Set(lines.map((l) => l.label));
  const place = (to: string) => (heads.has(to) ? 0 : to === "0" ? 2 : 1);
  const text = [...equal].sort(([a], [b]) => place(a) - place(b))
    .map(([to, names]) => (heads.has(to) ? [to, ...names] : [...names, to]).join(" = "));
  const g = group(key, "Stephens strain", lines, [...kept]);
  if (hidden.length) {
    g.fold = { text: text.join(", "), lines: hidden.map((r) => line(r, strainName(r.path), key)) };
  }
  return g;
}

function leaf(path: string): string {
  return path.slice(path.lastIndexOf(".") + 1);
}

/** Where a phase-relative path lands. */
const PHASE_GROUPS: Array<{ key: string; title: string; test: (rest: string) => boolean }> = [
  { key: "cell", title: "Cell", test: (r) => r.startsWith("cell.") },
  { key: "size", title: "Size and strain",
    test: (r) => /^(lor|gauss)_(size|strain)$/.test(r) },
];

const PHASE_ROWS: Record<string, string> = { scale: "Scale", extinction: "Extinction" };

/** The instrument, in the prototype's order: zero and displacement rows, then
 *  the background, the peak shape, the axial divergence, and the rest of the
 *  source and geometry. */
const INSTRUMENT_ROWS: Record<string, string> = {
  zero_shift: "Zero shift",
  "geometry.sample_displacement": "Sample displacement",
  "geometry.sample_transparency": "Sample transparency",
  "geometry.capillary_offset_along_beam": "Capillary offset, along the beam",
  "geometry.capillary_offset_across_beam": "Capillary offset, across the beam",
};

const INSTRUMENT_GROUPS: Array<{ key: string; title: string; test: (rest: string) => boolean;
                                  rowless?: boolean }> = [
  { key: "background", title: "Background", test: (r) => r.startsWith("background."),
    rowless: true },
  { key: "profile", title: "Peak shape", test: (r) => r.startsWith("profile.") },
  { key: "axial", title: "Axial divergence", test: (r) => r.startsWith("geometry.axial_") },
  { key: "roughness", title: "Surface roughness",
    test: (r) => r.startsWith("geometry.surface_roughness.") },
  { key: "source", title: "Source and geometry",
    test: (r) => r.startsWith("source.") || r.startsWith("geometry.") || r === "polarization" },
];

function line(row: ParamRow, label: string, column: string): Line {
  return { kind: "row", key: row.path, row, label, column };
}

/** A group's lines under their corpus titles. Two members of one family share a
 *  title (each emission line's weight is "Emission line weight"), so a title
 *  that repeats carries the index its path names, counted from 0 as the help
 *  corpus counts them ("line 0 is locked at 1"). */
function titledLines(members: ParamRow[], info: TreeInfo, column: string): Line[] {
  const titles = members.map((r) => info.titleOf(r.help_key) ?? leaf(r.path));
  return members.map((r, k) => {
    const repeated = titles.filter((t) => t === titles[k]).length > 1;
    const index = /\.(\d+)(\.|$)/.exec(r.path);
    return line(r, repeated && index ? `${titles[k]} ${index[1]}` : titles[k], column);
  });
}

function group(key: string, title: string, lines: Line[], rows: ParamRow[]): Group {
  return { kind: "group", key, title, lines, members: rows.filter((r) => r.refinable || r.vary) };
}

/** Rows no fixed rule placed, by family: a family of one is a row, of more a
 *  group (grouping B applied to whatever a later build adds). */
function families(rows: ParamRow[], prefix: string, info: TreeInfo): Item[] {
  const byKey = new Map<string, ParamRow[]>();
  for (const row of rows) {
    const key = row.help_key ?? row.path.slice(0, row.path.lastIndexOf("."));
    const bucket = byKey.get(key);
    if (bucket) bucket.push(row);
    else byKey.set(key, [row]);
  }
  const singles: Item[] = [];
  const groups: Item[] = [];
  for (const [key, members] of byKey) {
    const title = info.titleOf(members[0].help_key) ?? leaf(key.replace(/\.\*$/, ""));
    if (members.length === 1) {
      singles.push(line(members[0], title, `${prefix}${members[0].path}`));
    } else {
      const gkey = `${prefix}${key}`;
      groups.push(group(gkey, title,
        members.map((row) => line(row, leafName(row.path), gkey)), members));
    }
  }
  return [...singles, ...groups];
}

/** The six U^ij components in the order the patterns list them (the Voigt
 *  order of `crystallography/wyckoff.py`), as path leaves and as labels. */
const U_LEAVES = ["u11", "u22", "u33", "u12", "u13", "u23"];
const U_LABELS = ["U₁₁", "U₂₂", "U₃₃", "U₁₂", "U₁₃", "U₂₃"];

/** A coefficient in front of a name: nothing for 1, `½` for a half, as
 *  the site-symmetry tables write U₁₂ = ½U₁₁. */
function factor(k: number): string {
  const sign = k < 0 ? "−" : "";
  const a = Math.abs(k);
  if (a === 1) return sign;
  if (a === 0.5) return `${sign}½`;
  return `${sign}${Number(a.toFixed(4))}`;
}

/** An anisotropic atom's tensor, from its site's patterns (the live
 *  `wyckoff.adp_basis`, served on `GET /api/structure`'s `sites`). Each DOF
 *  is named by the first element it moves in U11 U22 U33 U12 U13 U23 order,
 *  so the diagonal comes first, as the site-symmetry tables write it
 *  (U₂₂ = U₁₁, U₁₂ = ½U₁₁). That element is free; every other element is
 *  written against the named ones, or as 0 where no DOF moves it. */
export function atomAdp(path: string, fields: Map<string, ParamRow>,
                        site: SiteInfo | undefined): AtomAdp | null {
  const paths = site?.adp_paths ?? [];
  const patterns = site?.adp_patterns ?? [];
  if (!paths.length) return null;
  // each DOF's named element; a DOF the filter left out still names one, so
  // no element it moves is called 0 (a filtered table keeps the relations)
  const named = paths.map((_, k) => (patterns[k] ?? []).findIndex((c) => c !== 0));
  const dofOf = paths.map((dofPath) => fields.get(dofPath.slice(path.length + 1)) ?? null);
  if (!dofOf.some((d) => d)) return null;
  const cells: AdpCell[] = U_LEAVES.map((leaf, i) => {
    const terms = paths.map((_, k) => ({ k, c: patterns[k]?.[i] ?? 0 }))
      .filter(({ k, c }) => c !== 0 && named[k] >= 0);
    const base = { index: i, label: U_LABELS[i], component: fields.get(leaf) ?? null };
    const own = terms.length === 1 && named[terms[0].k] === i ? terms[0] : null;
    if (own) return { ...base, dof: dofOf[own.k], factor: own.c, relation: "" };
    const relation = terms.length === 0 ? "0" : `= ${terms.map(({ k, c }, n) => {
      const f = factor(c / patterns[k][named[k]]);
      const term = `${f}${U_LABELS[named[k]]}`;
      return n === 0 ? term : term.startsWith("−") ? `− ${term.slice(1)}` : `+ ${term}`;
    }).join(" ")}`;
    return { ...base, dof: null, factor: 1, relation };
  });
  const order = MATRIX.flat().filter((i): i is number => i !== null);
  const dofs = order.map((i) => cells[i].dof).filter((d): d is ParamRow => !!d);
  return { cells, dofs };
}

function atomTable(phase: number, rows: ParamRow[], info: TreeInfo): AtomTable | null {
  const byAtom = new Map<string, Map<string, ParamRow>>();
  for (const row of rows) {
    const at = splitAtom(row.path);
    if (!at?.rest) continue;
    if (!byAtom.has(at.label)) byAtom.set(at.label, new Map());
    byAtom.get(at.label)!.set(at.rest, row);
  }
  if (!byAtom.size) return null;
  const pinfo = info.phases[phase];
  const atoms: AtomRow[] = [];
  const placed = [...byAtom].map(([label, fields]) =>
    ({ label, fields, j: atomIndex(pinfo?.atoms, label) }));
  // the model's order; an atom the read model lacks yet (a rename whose
  // structure is still on its way) stays where its rows are
  if (placed.every((a) => a.j >= 0)) placed.sort((a, b) => a.j - b.j);
  for (const { label, fields, j } of placed) {
    const path = atomBase(phase, label);
    const site = info.sites.find((s) => s.path === path);
    const letter = info.letters.find((l) => l.path === path);
    const cells: Record<string, AtomCell> = {
      x: { row: fields.get("x") ?? null, dof: null },
      y: { row: fields.get("y") ?? null, dof: null },
      z: { row: fields.get("z") ?? null, dof: null },
    };
    const dofs: ParamRow[] = [];
    const claimed = new Set<string>();
    (site?.dof_paths ?? []).forEach((dofPath, k) => {
      const dof = fields.get(dofPath.slice(path.length + 1));
      if (!dof) return;
      dofs.push(dof);
      const direction = site!.dof_directions[k] ?? [];
      const axis = ["x", "y", "z"].find((a, i) => direction[i] && !claimed.has(a));
      if (axis) {
        claimed.add(axis);
        cells[axis].dof = dof;
      }
    });
    atoms.push({
      key: path, path, index: j,
      label,
      species: pinfo?.atoms[j]?.species ?? "",
      wyckoff: letter?.wyckoff ?? "",
      siteSymmetry: letter?.site_symmetry ?? "",
      multiplicity: letter?.multiplicity ?? null,
      x: cells.x, y: cells.y, z: cells.z,
      occ: fields.get("occ") ?? null,
      biso: fields.get("biso") ?? null,
      dofs,
      adp: atomAdp(path, fields, site),
    });
  }
  return { kind: "atoms", key: `phases.${phase}.atoms`, phase, atoms };
}

/** The atom table's own fields, the U^ij lines under an anisotropic atom
 *  among them; anything else under an atom is placed by family. */
const ATOM_FIELDS = /^phases\.\d+\.atoms\.\w+\.(x|y|z|occ|biso|dof\.\d+|u(11|22|33|12|13|23)|adp\.\d+)$/;
/** A U^ij component or an ADP DOF, with its atom's path. */
const ADP_FIELD = /^(phases\.\d+\.atoms\.\w+)\.(u(11|22|33|12|13|23)|adp\.\d+)$/;

/** What the page calls phase `i`: the model's own name, or "Phase 1" where it
 *  has none. Every place that names a phase reads the structure through this,
 *  never a fit's reflection ticks, which a checkout or an unfitted project
 *  does not have (WP-2378, the second review). */
export function phaseTitle(name: string | null | undefined, i: number): string {
  return name || `Phase ${i + 1}`;
}

/** Phases named inside a sentence, as the server names them
 *  (`gui/method.py::_named`): `phase 'NAC'`, `phases 'a', 'b'`. The word and
 *  the quotes stay together, since a bare name reads as part of the sentence
 *  ("No atoms in cell only"). A heading or a list needs neither. */
export function phasesNamed(names: readonly string[]): string {
  return `phase${names.length === 1 ? "" : "s"} ${names.map((n) => `'${n}'`).join(", ")}`;
}

function phaseSection(i: number, rows: ParamRow[], info: TreeInfo): Section {
  const pinfo = info.phases[i];
  const prefix = `phases.${i}.`;
  const items: Item[] = [];
  const placed = new Set<string>();
  const kept = rows.filter((r) => !info.keep || info.keep(r.path));
  for (const [name, title] of Object.entries(PHASE_ROWS)) {
    const row = kept.find((r) => r.path === `${prefix}${name}`);
    if (row) {
      items.push(line(row, title, row.path));
      placed.add(row.path);
    }
  }
  const groups: Item[] = [];
  for (const spec of PHASE_GROUPS) {
    const members = kept.filter((r) => spec.test(r.path.slice(prefix.length)));
    if (!members.length) continue;
    members.forEach((r) => placed.add(r.path));
    const key = `${prefix}${spec.key}`;
    if (spec.key === "cell") {
      const ties = pinfo?.ties ?? {};
      const fixed = pinfo?.fixed_angles ?? {};
      const folded = (r: ParamRow) => {
        const name = leaf(r.path);
        return !r.refinable && !r.vary && !r.held && (name in ties || name in fixed);
      };
      const label = (r: ParamRow) => GREEK[leaf(r.path)] ?? leaf(r.path);
      const lines = members.filter((r) => !folded(r)).map((r) => line(r, label(r), key));
      const hidden = members.filter(folded).map((r) => line(r, label(r), key));
      const g = group(key, spec.title, lines, members);
      const text = cellFoldText(ties, fixed);
      if (hidden.length && text) g.fold = { text, lines: hidden };
      else g.lines.push(...hidden);
      groups.push(g);
    } else {
      groups.push(group(key, spec.title, titledLines(members, info, key), members));
    }
  }
  // a U^ij or ADP DOF row sits under its atom only while the atom opens its
  // U^ij lines; else (no site facts yet, or the search kept no DOF) it is
  // placed by family, as it was before row 130
  const candidates = kept.filter((r) => ATOM_FIELDS.test(r.path));
  const opened = new Set((atomTable(i, candidates, info)?.atoms ?? [])
    .filter((a) => a.adp).map((a) => a.path));
  const atomRows = candidates.filter((r) => {
    const m = ADP_FIELD.exec(r.path);
    return !m || opened.has(m[1]);
  });
  atomRows.forEach((r) => placed.add(r.path));
  const rest = kept.filter((r) => !placed.has(r.path));
  const strain = `${prefix}microstrain.`;
  const extra = families(rest.filter((r) => !r.path.startsWith(strain)), prefix, info);
  for (const it of extra) {
    if (it.kind === "row" && it.row.path === `${prefix}preferred_orientation.r` && pinfo?.axis) {
      it.note = `axis ${formatHkl(pinfo.axis)}`;
    }
  }
  const strained = rest.filter((r) => r.path.startsWith(strain));
  if (strained.length) {
    groups.push(strainGroup(strain.slice(0, -1), rows.filter((r) => r.path.startsWith(strain)),
                            strained));
  }
  items.push(...extra.filter((it) => it.kind === "row"));
  items.push(...groups, ...extra.filter((it) => it.kind !== "row"));
  const table = atomTable(i, atomRows, info);
  if (table) items.push(table);
  return {
    key: `phases.${i}`, kind: "phase", title: phaseTitle(pinfo?.name, i),
    spaceGroup: pinfo?.space_group ?? "", system: pinfo?.crystal_system ?? "", items,
  };
}

const COMPONENT = /^instrument\.extra_components\.(\d+)\.(\w+)$/;
/** Each kind's rows. `COMPONENT_FIELDS` in `schemas/instrument.py` has the fields,
 *  and only a broad background peak has a `position`. */
const COMPONENT_TITLES = { hump: "Broad background peak", peak: "Extra peak" };
const COMPONENT_ROWS: Record<string, string> = {
  position: "2θ", center: "2θ", height: "Height", area: "Area", fwhm: "Width", eta: "Mixing" };

/** The broad background peaks and extra peaks in the table, each named by its
 *  kind and its place in the pattern. */
export function componentsOf(rows: readonly ParamRow[]): Component[] {
  return rows.flatMap((r) => {
    const m = COMPONENT.exec(r.path);
    if (!m || (m[2] !== "position" && m[2] !== "center")) return [];
    const kind = m[2] === "position" ? "hump" as const : "peak" as const;
    return [{ index: Number(m[1]), kind,
              title: `${COMPONENT_TITLES[kind]} at ${plainFigures(r.value, 5)}°` }];
  });
}

/** `path` once component `index` is deleted: null for its own, and one place up
 *  for each after it (`gui/instrument_features.py:without_component`). */
export function withoutComponent(path: string, index: number): string | null {
  const m = COMPONENT.exec(path);
  if (!m || Number(m[1]) < index) return path;
  return Number(m[1]) === index ? null : path.replace(/\d+/, String(Number(m[1]) - 1));
}

/** One group for each, its rows under its own name. The table numbers them by
 *  place, so a family's rows alone would mix one peak's numbers with another's. */
function componentGroups(rows: readonly ParamRow[], kept: readonly ParamRow[]): Group[] {
  return componentsOf(rows).flatMap((component) => {
    const key = `instrument.extra_components.${component.index}`;
    const members = kept.filter((r) => r.path.startsWith(`${key}.`));
    if (!members.length) return [];
    const lines = members.map((r) => line(r, COMPONENT_ROWS[leaf(r.path)] ?? leafName(r.path), key));
    return [{ ...group(key, component.title, lines, members), component }];
  });
}

function instrumentSection(rows: ParamRow[], info: TreeInfo): Section {
  const prefix = "instrument.";
  const kept = rows.filter((r) => !info.keep || info.keep(r.path));
  const items: Item[] = [];
  const placed = new Set<string>();
  for (const [name, title] of Object.entries(INSTRUMENT_ROWS)) {
    const row = kept.find((r) => r.path === `${prefix}${name}`);
    if (row) {
      items.push(line(row, title, row.path));
      placed.add(row.path);
    }
  }
  const groups: Item[] = [];
  for (const spec of INSTRUMENT_GROUPS) {
    const members = kept.filter((r) => !placed.has(r.path)
      && spec.test(r.path.slice(prefix.length)));
    if (!members.length) continue;
    members.forEach((r) => placed.add(r.path));
    const key = `${prefix}${spec.key}`;
    if (spec.rowless) {
      const g = group(key, spec.title, [], members);
      g.summary = `${members.length} ${members.length === 1 ? "term" : "terms"}`;
      groups.push(g);
    } else {
      groups.push(group(key, spec.title, titledLines(members, info, key), members));
    }
  }
  // after the background, which a broad peak is a part of
  const components = componentGroups(rows, kept);
  components.forEach((g) => g.lines.forEach((l) => placed.add(l.row.path)));
  groups.splice(groups.some((g) => g.key === `${prefix}background`) ? 1 : 0, 0, ...components);
  const extra = families(kept.filter((r) => !placed.has(r.path)), prefix, info);
  items.push(...extra.filter((it) => it.kind === "row"), ...groups,
             ...extra.filter((it) => it.kind !== "row"));
  return { key: "instrument", kind: "instrument", title: "Instrument", spaceGroup: "",
           system: "", items };
}

/** The panel's sections: every phase, the instrument, then user variables and
 *  anything else the table holds, each section only when it has a row. */
export function buildTree(rows: readonly ParamRow[], info: TreeInfo): Section[] {
  const phases = new Map<number, ParamRow[]>();
  const instrument: ParamRow[] = [];
  const variables: ParamRow[] = [];
  const other: ParamRow[] = [];
  for (const row of rows) {
    const m = /^phases\.(\d+)\./.exec(row.path);
    if (m) {
      const i = Number(m[1]);
      const bucket = phases.get(i);
      if (bucket) bucket.push(row);
      else phases.set(i, [row]);
    } else if (row.path.startsWith("instrument.")) instrument.push(row);
    else if (row.path.startsWith("vars.")) variables.push(row);
    else other.push(row);
  }
  const sections: Section[] = [];
  for (const i of [...phases.keys()].sort((a, b) => a - b)) {
    sections.push(phaseSection(i, phases.get(i)!, info));
  }
  if (instrument.length) sections.push(instrumentSection(instrument, info));
  const keep = (r: ParamRow) => !info.keep || info.keep(r.path);
  const vars = variables.filter(keep);
  if (vars.length) {
    sections.push({ key: "vars", kind: "variables", title: "User variables", spaceGroup: "",
                    system: "", items: vars.map((r) => line(r, r.path.slice(5), r.path)) });
  }
  const rest = other.filter(keep);
  if (rest.length) {
    sections.push({ key: "other", kind: "other", title: "Other", spaceGroup: "", system: "",
                    items: families(rest, "", info) });
  }
  return sections.filter((s) => s.items.some((it) =>
    it.kind !== "atoms" || it.atoms.length));
}

/** The tri-state of a set of boxes: all on, none, or mixed (`null`). */
export function triState(flags: readonly boolean[]): boolean | null {
  if (!flags.length) return false;
  const on = flags.filter(Boolean).length;
  return on === 0 ? false : on === flags.length ? true : null;
}
