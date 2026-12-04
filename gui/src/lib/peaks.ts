/**
 * Peak-picker and candidate-table logic, as pure functions (WP-1027).
 *
 * The rules that must not be re-decided in a component live here, and two of
 * them are the server's: which flags make a peak unusable comes from the
 * `unusable_flags` arm of `/api/peaks`, and which caveats *refute* a candidate
 * comes from the `refuting_caveats` arm of `/api/index/result` — both quoted
 * from package constants, so the colouring cannot drift when a vocabulary
 * grows (the `held_because` rule, applied to chips).
 */

export interface PeakRow {
  index: number;
  two_theta: number;
  two_theta_esd: number;
  d: number;
  intensity: number;
  fwhm: number;
  group: number;
  n_in_group: number;
  chi2_red: number;
  flags: string[];
  origin: "fitted" | "manual" | "edited";
  usable: boolean;
  /** the picker's flags a person removed from this line, which the refits
   *  keep off; served on every row (WP-2329) */
  overruled?: string[];
}

export interface GroupCurve {
  group: number;
  two_theta: number[];
  /** the counts the group was fitted to, every channel of its window */
  y_obs?: number[];
  y_fit: number[];
  y_env: number[];
  delta: number[];
  chi2_red: number;
  n_components: number;
  /** each line's own curve over the window, model only, lowest 2θ first, with
   *  the row it draws (WP-2240); they sum to `y_fit − y_env` */
  lines?: Array<{ index: number; y: number[] }>;
}

export interface PeaksPayload {
  peaks: PeakRow[] | null;
  pattern: {
    two_theta: number[]; y_obs: number[]; n_total: number;
    /** the channels the protocol masks — this view is the only one a project
     *  has before its first fit, so it is where a fit range is first seen */
    excluded?: { two_theta: number[]; y_obs: number[] };
    n_excluded?: number;
  };
  groups?: GroupCurve[];
  diagnostics?: Array<{ level: string; code: string; message: string }>;
  flag_vocabulary: string[];
  unusable_flags: string[];
  n_total?: number;
  n_usable?: number;
  source?: "fitted" | "positions";
  wavelength?: number;
  api_call?: string;
  /** the options the stored list was picked with (WP-2124) */
  pick_options?: { shoulders?: boolean; flag_contamination?: boolean;
                   two_theta_range?: [number, number] | null };
  created_utc?: string;
  /** how many edits back ⌘Z reaches, and how many ⇧⌘Z can make again (WP-2240) */
  undo?: number;
  redo?: number;
}

/** One edit to the peak list, made on the plot or in the Pick step's table
 *  (WP-2240): each is one verb, and each can be undone. */
export type PeakEdit =
  | { kind: "add"; two_theta: number }
  | { kind: "move"; index: number; two_theta: number }
  | { kind: "remove"; index: number }
  | { kind: "use"; index: number; on: boolean };

/** The row nearest 2θ in `rows`, or null for an empty list: how a choice
 *  follows its line when an edit renumbers the list. */
export function nearestRow(rows: readonly PeakRow[], twoTheta: number): PeakRow | null {
  let best: PeakRow | null = null;
  for (const r of rows) {
    if (!best || Math.abs(r.two_theta - twoTheta) < Math.abs(best.two_theta - twoTheta)) best = r;
  }
  return best;
}

/** How near a click must land to a line left out of the search to choose
 *  that line rather than add a twin (round 11d call 33), in degrees 2θ. */
export const UNUSED_REACH_DEG = 0.02;

/**
 * A chip's tone, in the app's one tone vocabulary (`app.css`).
 *
 * `note` is the neutral member and the chip's own default, so a tone function
 * that cannot decide returns it rather than nothing.
 */
export type Tone = "note" | "ok" | "warn" | "bad" | "accent";

/** A flag chip's tone: the unusable set reads as "this line is out". */
export function flagTone(flag: string, unusable: readonly string[]): Tone {
  return unusable.includes(flag) ? "bad" : "note";
}

/**
 * A candidate's confidence as a tone.
 *
 * The grade is the server's — `high` requires zero caveats — and this only
 * says how it is drawn: the middle grade is a warning because a `medium` cell
 * is one a caveat has already been raised against, not a slightly worse
 * answer.
 */
export function confidenceTone(confidence: "high" | "medium" | "low"): Tone {
  return confidence === "high" ? "ok" : confidence === "medium" ? "warn" : "note";
}

// ----------------------------------------------------------------------
// the table's numbers (WP-1209)
// ----------------------------------------------------------------------
/**
 * Flags under which a row's intensity is not a measurement: the component
 * refined onto its zero bound (`no_intensity` — on certified corundum two
 * components land at 2.1e-49 and 5.5e-19, which is the bound, not an area),
 * or its group never converged (`fit_failed` — the number is the seed). Named
 * here rather than read off `unusable_flags`, because that set is about
 * *evidence of a lattice* and holds `excluded`, a human's decision about a
 * perfectly well measured line. `peaks.test.ts` holds both names to the
 * corpus vocabulary.
 */
export const INTENSITY_UNMEASURED_FLAGS: readonly string[] = ["no_intensity", "fit_failed"];

export function intensityMeasured(flags: readonly string[]): boolean {
  return !flags.some((f) => INTENSITY_UNMEASURED_FLAGS.includes(f));
}

/**
 * The strongest measured intensity, the 100 of the relative scale — or 0 when
 * no row carries a measurement, which `formatIntensity` renders as `—` on
 * every row rather than dividing by it.
 */
export function intensityScale(
  rows: readonly { intensity: number; flags: readonly string[] }[],
): number {
  let imax = 0;
  for (const r of rows) {
    if (intensityMeasured(r.flags) && Number.isFinite(r.intensity) && r.intensity > imax) {
      imax = r.intensity;
    }
  }
  return imax;
}

/**
 * `I/Imax × 100` at one decimal — the relative scale a peak table is read in
 * — or `—` where the number is not a measurement. A fitted area is in the
 * pattern's counting units and means nothing on its own; `1.2e+3` beside
 * `2.1e-49` is what the raw column looked like.
 */
export function formatIntensity(
  intensity: number, imax: number, flags: readonly string[],
): string {
  if (!intensityMeasured(flags) || !(imax > 0) || !Number.isFinite(intensity)) return "—";
  return (100 * intensity / imax).toFixed(1);
}

/**
 * From this σ(2θ) up a position's esd is not printed: the value is the
 * measurement and the row's flag says why it has no precision. A degree is
 * wider than any peak (the widest FWHM on the corundum pattern is 0.35°), so
 * an esd that large is a flat direction rather than a precision — the
 * degenerate ones measured there are 1e17° and 1e49° (WP-1110 item 14) —
 * (`esdSwallowsValue` in `table.ts` shares the literal 1 and nothing else:
 * it also asks whether the esd exceeds the value). The triage's 0.1° cut a real
 * line off: 51 of that pattern's 62 esds are under 0.01°, 8 sit in
 * [0.01, 0.1), and one asymmetric line is at 0.105°, which at 0.1° printed
 * bare beside a neighbour's `(875)`.
 */
export const POSITION_ESD_MAX_DEG = 1.0;

/**
 * A 2θ at four places, with its esd in units of the last place — `35.0912`
 * and `(3)` — or an empty esd when it is at or above `POSITION_ESD_MAX_DEG`.
 *
 * Four places always, rather than the place the esd justifies: a column is
 * scanned down, so its decimals must line up, and a peak's position is known
 * to its fourth place whenever it is known at all. An esd below half a unit
 * of that place prints `(0)`, which says "under the last digit" and is not
 * the same statement as none.
 */
export function formatPosition(
  twoTheta: number, esd: number | null | undefined,
): { value: string; esd: string } {
  const value = Number.isFinite(twoTheta) ? twoTheta.toFixed(4) : String(twoTheta);
  if (esd == null || !Number.isFinite(esd) || esd < 0 || esd >= POSITION_ESD_MAX_DEG) {
    return { value, esd: "" };
  }
  const digits = Math.round(esd * 1e4);
  // 0.99996° rounds to 10000 units of the fourth place: over the gate, not under it
  return { value, esd: digits >= 1e4 ? "" : `(${digits})` };
}

/**
 * The peak nearest `tt`, or null when none is within `tol` (° 2θ).
 *
 * Hit-testing for the plot's pointer interactions. The tolerance is handed in
 * as degrees because the caller owns the pixel↔2θ mapping — this function must
 * stay testable without a layout engine.
 */
export function nearestPeak(
  peaks: readonly { index: number; two_theta: number }[],
  tt: number,
  tol: number,
): number | null {
  let best: number | null = null;
  let dist = tol;
  for (const p of peaks) {
    const d = Math.abs(p.two_theta - tt);
    if (d <= dist) {
      best = p.index;
      dist = d;
    }
  }
  return best;
}

/**
 * The grab radius for the *move* gesture, in ° 2θ: the smaller of the pixel
 * radius and 1.5× the median fitted FWHM.
 *
 * A pixel radius alone is a screen constant applied to a physics axis, and at
 * the survey view it is destructive: on the corundum pattern (0.19°/px, 64
 * lines over 145°) 10 px is ±1.9°, the 9-px markers themselves tile ~75 % of
 * the axis, and a measured zoom drag starting 0.9° from a line silently moved
 * that line 11° instead of zooming. The FWHM cap says when a drag may *mean*
 * "move this line": once 10 px covers more than ~a line width, the line is
 * subpixel and precision-editing it is not what any drag can express — so the
 * drag falls through to the chart's zoom, which is the survey view's gesture.
 * The coarse pixel radius stays right for the non-destructive gestures
 * (shift-toggle, right-click refit target a *labelled* thing) and for
 * click-to-add, whose final position comes from the group refit, not the
 * pixel.
 */
export function grabToleranceDeg(
  peaks: readonly { fwhm: number }[],
  degPerPx: number,
  pxRadius = 10,
): number {
  const px = pxRadius * degPerPx;
  const widths = peaks.map((p) => p.fwhm).filter((w) => w > 0).sort((a, b) => a - b);
  if (!widths.length) return px;
  return Math.min(px, 1.5 * widths[widths.length >> 1]);
}

/**
 * Group-curve arrays joined into one plotable trace, windows separated by null.
 *
 * One trace instead of one per group: sixty groups as sixty scattergl traces is
 * a measurable legend and draw cost, and the gaps between fit windows are real
 * — a null point breaks the line exactly where the model ends.
 */
export function joinCurves(
  groups: readonly GroupCurve[],
  pick: (g: GroupCurve) => number[],
): { x: (number | null)[]; y: (number | null)[] } {
  const x: (number | null)[] = [];
  const y: (number | null)[] = [];
  for (const g of groups) {
    if (x.length) {
      x.push(null);
      y.push(null);
    }
    x.push(...g.two_theta);
    y.push(...pick(g));
  }
  return { x, y };
}

// ----------------------------------------------------------------------
// candidates
// ----------------------------------------------------------------------
export interface Candidate {
  cell: number[];
  cell_esd: number[];
  system: string;
  centring: string;
  lattice_group: string;
  volume: number;
  /** formula units the volume holds, when the run read a formula (WP-2030) */
  formula_units?: number | null;
  n_indexed: number;
  n_lines: number;
  fom: Array<{ name: string; value: number; n_lines: number; blind_spot: string }>;
  found_by: string[];
  confidence: "high" | "medium" | "low";
  confidence_caveats: string[];
  ambiguity: Array<{
    cell: number[];
    index: number;
    system: string;
    discriminating_two_theta: number[];
  }>;
  lebail: {
    rwp: number;
    /** null when the check's fit failed, so nothing was counted */
    predicted_but_absent: number | null;
    n_reflections: number;
    status: string;
    absent_source?: "line_screen" | "fitted_background";
    n_lines_screened?: number | null;
    predicted_but_absent_uncancellable_in_window?: number | null;
    /** observed peaks no calculated line explains */
    unmatched_observed?: number | null;
    /** the decomposition the check ran: "pawley" since WP-2011 */
    mode?: "lebail" | "pawley";
    /** the check's own notes: a failed fit's reason rides here, not on the
     *  candidate's `diagnostics` */
    diagnostics?: Array<{ level: string; code?: string; message: string; where?: string[] }>;
  } | null;
  diagnostics: Array<{ level: string; code: string; message: string }>;
  supercell_checks?: Array<{ parent_cell: number[]; index: number; relation?: string;
    verdict: string }> | null;
}

/**
 * One row of the adopt arm, parallel to the candidates (WP-2124).  Every row
 * can be adopted (Yue's ruling B, 2026-11-08): `picked` is whether
 * `best_or_none()` picks it, and `why` the sentence an adoption of any other
 * row writes into its history node, empty on the picked row.
 */
export interface AdoptVerdict {
  picked: boolean;
  why: string;
}

/**
 * What the search covered, read off the result's own two fields (WP-1042).
 *
 * `searched` is what was *tried*, `incomplete` the searched systems whose
 * domain was not exhausted, in the order the result lists them.  A system
 * never reached is in neither: `INDEX_BUDGET_EXHAUSTED` names it in its
 * `where`, which the panel prints beside the code.
 */
export function searchCoverage(result: {
  systems_searched?: readonly string[];
  search_complete?: Readonly<Record<string, boolean>>;
} | null | undefined): { searched: string[]; incomplete: string[] } {
  const searched = [...(result?.systems_searched ?? [])];
  const complete = result?.search_complete ?? {};
  const incomplete = Object.keys(complete).filter((s) => complete[s] === false);
  return { searched, incomplete };
}

/**
 * The FoM columns to show: the union of panel members over all candidates, in
 * first-seen order. A member can be absent on a candidate (what could be
 * computed varies), so the cell is looked up by name, never by position.
 */
export function fomColumns(candidates: readonly Candidate[]): string[] {
  const seen: string[] = [];
  for (const c of candidates) {
    for (const f of c.fom ?? []) {
      if (!seen.includes(f.name)) seen.push(f.name);
    }
  }
  return seen;
}

export function fomOf(candidate: Candidate, name: string): number | null {
  for (const f of candidate.fom ?? []) {
    if (f.name === name) return f.value;
  }
  return null;
}

/** Red for a caveat that refutes, amber for one that merely caps. */
export function caveatTone(caveat: string, refuting: readonly string[]): Tone {
  return refuting.includes(caveat) ? "bad" : "warn";
}

/**
 * The absent column: a share of the lines the count was taken over.  Since
 * indexing thresholds 1.12 the count is the line screen's, over merged lines
 * (`n_lines_screened`), not the Le Bail fit's reflections; the windowed
 * uncancellable count, the one the caveat caps on, rides beside it.  A
 * validation without a peak list keeps the fitted background's share.
 */
export function absentText(lebail: NonNullable<Candidate["lebail"]>): string {
  // a failed fit counted nothing, so the cell says what happened, not "0/0"
  if (lebail.predicted_but_absent == null) return lebail.status;
  if (lebail.absent_source === "line_screen" && lebail.n_lines_screened != null) {
    const w = lebail.predicted_but_absent_uncancellable_in_window;
    return `${lebail.predicted_but_absent}/${lebail.n_lines_screened} lines`
      + (w == null ? "" : ` · ${w} in window`);
  }
  return `${lebail.predicted_but_absent}/${lebail.n_reflections}`;
}

/** `4.7594(3) 4.7594(3) 12.992(1)` style cell summary — lengths only. */
export function cellText(cell: readonly number[]): string {
  const lengths = cell.slice(0, 3).map((v) => v.toFixed(4)).join(" ");
  const angles = cell.slice(3, 6).map((v) => v.toFixed(2)).join(" ");
  return `${lengths} Å · ${angles}°`;
}

/**
 * The furthest discriminating 2θ of a candidate's partners, or null.
 *
 * WP-1024: what survives ambiguity screening is separated only *beyond* the
 * measured range, so the actionable rendering is "collect to here".
 */
export function collectTo(candidate: Candidate): number | null {
  let hi: number | null = null;
  for (const partner of candidate.ambiguity ?? []) {
    for (const tt of partner.discriminating_two_theta ?? []) {
      if (hi === null || tt > hi) hi = tt;
    }
  }
  return hi;
}

/**
 * `(1 0 −4)` — a reflection's indices, spaced, with a real minus sign.
 *
 * Spaced because `(10-4)` is what `join("")` makes of `[1, 0, -4]`, and a
 * two-digit index makes it worse: the separator is not decoration. The minus is
 * U+2212, which is what the rest of the app's typography uses (`obs−calc`),
 * rather than the hyphen `toFixed` would give.
 */
export function formatHkl(hkl: readonly number[]): string {
  return `(${hkl.map((v) => (v < 0 ? `−${Math.abs(v)}` : String(v))).join(" ")})`;
}

// ----------------------------------------------------------------------
// the four steps (WP-2240); their names are `lib/workflows.ts`'s
// ----------------------------------------------------------------------

export type PeakFilter = "all" | "used" | "unused";

/**
 * The rows a filter shows, in 2θ order. `keep` holds the rows ticked or
 * unticked since the filter was chosen: they stay until it is chosen again,
 * because a row that left the list on a tick would move the layout on a click
 * that did not ask to (round 11b call 22; `gui/STYLE.md` principle 4).
 */
export function filterPeaks(rows: readonly PeakRow[], filter: PeakFilter,
                            keep: ReadonlySet<number> = new Set()): PeakRow[] {
  return rows
    .filter((p) => filter === "all" || keep.has(p.index)
      || (filter === "used") === p.usable)
    .sort((a, b) => a.two_theta - b.two_theta);
}

/** A group whose window fit is worth a look has a reduced χ² above this. */
export const LOOK_CHI2_RED = 10;

/**
 * The flags that say a group's window fit itself is in doubt (round 11 call
 * 13). Asymmetry is not one: measured on fluorapatite it is on 36 lines, so it
 * picks out nothing, and χ²ᵣ > 3 marks 84 of 117 groups for the same reason.
 * A duplicate, a weak line or a ghost is a fact about the line, not the fit.
 */
export const LOOK_FLAGS: readonly string[] = [
  "position_at_bound", "unresolved_shoulder", "unresolved_split", "width_capped",
  "not_separable", "kalpha2_residual",
];

export interface GroupRow {
  group: number;
  lo: number;
  hi: number;
  n: number;
  chi2_red: number;
  flags: string[];
  look: boolean;
}

/** One row per fitted group, in 2θ order, with whether it is worth a look. */
export function groupRows(groups: readonly GroupCurve[],
                          rows: readonly PeakRow[]): GroupRow[] {
  return groups.map((g) => {
    const members = rows.filter((p) => p.group === g.group);
    const flags = [...new Set(members.flatMap((p) => p.flags))];
    return {
      group: g.group,
      lo: g.two_theta[0],
      hi: g.two_theta[g.two_theta.length - 1],
      n: g.n_components,
      chi2_red: g.chi2_red,
      flags,
      look: g.chi2_red > LOOK_CHI2_RED || flags.some((f) => LOOK_FLAGS.includes(f)),
    };
  }).sort((a, b) => a.lo - b.lo);
}

/** A number with its esd in the last place, `9.3750(3)`, or bare without one. */
function withEsd(v: number, esd: number | undefined, places = 4): string {
  if (!esd || !(esd > 0)) return v.toFixed(places);
  return `${v.toFixed(places)}(${Math.max(1, Math.round(esd * 10 ** places))})`;
}

/**
 * A candidate's cell as a crystallographer writes it: only the lengths and
 * angles its system leaves free, `a = 9.3750, c = 6.8900 Å`.
 */
export function cellLine(c: Pick<Candidate, "cell" | "cell_esd" | "system">,
                         esd = false): string {
  const [a, b, cc, al, be, ga] = c.cell;
  const e = esd ? c.cell_esd ?? [] : [];
  const f = (i: number, v: number) => withEsd(v, e[i]);
  switch (c.system) {
    case "cubic": return `a = ${f(0, a)} Å`;
    case "hexagonal": case "trigonal": case "tetragonal":
      return `a = ${f(0, a)}, c = ${f(2, cc)} Å`;
    case "orthorhombic": return `a = ${f(0, a)}, b = ${f(1, b)}, c = ${f(2, cc)} Å`;
    case "monoclinic":
      return `a = ${f(0, a)}, b = ${f(1, b)}, c = ${f(2, cc)} Å, β = ${withEsd(be, e[4], 3)}°`;
    default:
      return `a = ${f(0, a)}, b = ${f(1, b)}, c = ${f(2, cc)} Å, `
        + `α = ${withEsd(al, e[3], 3)}°, β = ${withEsd(be, e[4], 3)}°, γ = ${withEsd(ga, e[5], 3)}°`;
  }
}

/** One of a cell's six columns: the value, the places it leaves out
 *  (`pad`), and whether symmetry sets it. */
export interface CellColumn { value: string; pad: string; fixed: boolean }

/**
 * A candidate's cell as six columns, a, b, c, α, β, γ (the maintainer,
 * 2026-11-23). Every length takes four places and a refined angle two. An
 * angle the system sets is written whole, `90` or `120` (the maintainer, the
 * third look, 2026-11-23). Its `pad` is the `.00` it leaves out, which the
 * table keeps as empty room: the integer part then sits under a refined
 * angle's, and the column stays aligned on the decimal point. A value the
 * system sets is `fixed`. A trigonal cell on rhombohedral axes ties b and c
 * to a and β and γ to α. A monoclinic cell's free angle is β, as `cellLine`
 * writes it.
 */
export function cellColumns(c: Pick<Candidate, "cell" | "system">): CellColumn[] {
  const cell = c.cell;
  const rhombohedral = c.system === "trigonal" && Math.abs(cell[5] - 120) > 1e-6;
  const tiedLengths: Record<string, number[]> = {
    cubic: [1, 2], tetragonal: [1], hexagonal: [1], trigonal: rhombohedral ? [1, 2] : [1],
  };
  const setAngles: Record<string, number[]> = {
    cubic: [3, 4, 5], tetragonal: [3, 4, 5], hexagonal: [3, 4, 5], orthorhombic: [3, 4, 5],
    trigonal: rhombohedral ? [] : [3, 4, 5], monoclinic: [3, 5], triclinic: [],
  };
  const tiedAngles = rhombohedral ? [4, 5] : [];
  return cell.map((v, k) => {
    const set = (setAngles[c.system] ?? []).includes(k);
    const fixed = set || (tiedLengths[c.system] ?? []).includes(k) || tiedAngles.includes(k);
    if (set) return { value: String(Math.round(v)), pad: ".00", fixed };
    return { value: v.toFixed(k < 3 ? 4 : 2), pad: "", fixed };
  });
}

const sameCell = (x: readonly number[], y: readonly number[]) =>
  x.length === y.length
  && x.every((v, i) => Math.abs(v - y[i]) <= 1e-9 * Math.max(1, Math.abs(v)));

/** The relations the candidate table names, each a `cell_relations` entry
 *  in `rietx.help`: `same_cell` is this page's own reading, the other two
 *  are `SupercellCheck.relation`'s values. */
export const RELATION_KINDS = ["same_cell", "sublattice", "containment"] as const;
export type RelationKind = (typeof RELATION_KINDS)[number];

/** How a candidate relates to another reported row, on the row's own line
 *  (the maintainer, 2026-11-23): the mark (`≡`, `⊇`, or the primitive-cell
 *  ratio `2×`), the row it points at as `#k` (`of`, counted from 1), the
 *  help key whose manual link its popover carries, and the summary the
 *  popover and Judge both print, the target filled in (the maintainer,
 *  2026-11-23: "just a summary of what it means"). */
export interface Relation { mark: string; of: number; kind: RelationKind; key: string;
                            text: string }

/** A sublattice index in words; `SupercellCheck.index` is 2 to 4. */
const TIMES: Record<number, string> = { 2: "twice", 3: "three times", 4: "four times" };

const relation = (kind: RelationKind, mark: string, of: number, text: string): Relation =>
  ({ mark, of, kind, key: `cell_relations:${kind}`, text });

/**
 * How candidate `i` relates to another reported row, or null.
 *
 * Marked, never merged (round 11 call 8): every candidate stays a row. Only
 * the relations rietx states are named. "Same cell" is the same numbers
 * printed under another lattice label, said of the lower row; a supercell is
 * a `supercell_checks` entry whose parent is another reported row, above or
 * below it. Relations rietx does not compute
 * ("c doubled", "a × √3") are a follow-up (WP-2240 § Inherited).
 */
export function candidateRelation(cands: readonly Candidate[], i: number): Relation | null {
  const c = cands[i];
  const text = cellText(c.cell);
  for (let k = 0; k < i; k++) {
    if (cellText(cands[k].cell) === text) {
      return relation("same_cell", "≡", k + 1,
                      `Same cell as #${k + 1}, another lattice label`);
    }
  }
  for (const check of c.supercell_checks ?? []) {
    const k = cands.findIndex((o) => sameCell(o.cell, check.parent_cell));
    if (k < 0 || k === i) continue;
    // a containment pair is no sublattice, so its index is 0 (SupercellCheck);
    // the index counts primitive cells, which the V column does not
    return check.relation !== "containment" && check.index >= 2
      ? relation("sublattice", `${check.index}×`, k + 1,
                 `Supercell of #${k + 1}, ${TIMES[check.index] ?? `${check.index} times`} its primitive cell`)
      : relation("containment", "⊇", k + 1,
                 `Indexes every line #${k + 1} does, and predicts more`);
  }
  return null;
}

/** Lines the search used that this cell leaves unindexed. */
export function unindexedOf(c: Candidate): number {
  return Math.max(0, c.n_lines - c.n_indexed);
}

/** The absent column's count and what it is a share of, or null unchecked:
 *  no check, or one whose fit failed and so counted nothing (WP-2329). */
export function absentOf(c: Candidate): { absent: number; of: number } | null {
  if (!c.lebail || c.lebail.predicted_but_absent == null) return null;
  const of = c.lebail.absent_source === "line_screen" && c.lebail.n_lines_screened != null
    ? c.lebail.n_lines_screened : c.lebail.n_reflections;
  return { absent: c.lebail.predicted_but_absent, of };
}

/** Seconds as `m:ss`, the search clock's format. */
export function clock(seconds: number): string {
  const s = Math.max(0, Math.round(seconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

/**
 * The Index step's coverage line (round 11 call 6): the systems the search
 * never reached, those it stopped early, and the whole-run ceiling when the
 * clock stopped it. Read off the result's own words: `INDEX_BUDGET_EXHAUSTED`
 * names what was not reached and what was truncated in its `where`, and is
 * written only when the clock, not a person, stopped the run. A system asked
 * for and neither searched nor named there (a person's Stop) is not searched
 * too. Empty arrays and a null ceiling mean the search covered what was asked.
 */
export function coverageLine(result: {
  systems_searched?: readonly string[];
  search_complete?: Readonly<Record<string, boolean>>;
  diagnostics?: ReadonlyArray<{ code: string; message: string; where?: readonly string[] }>;
} | null | undefined, asked: readonly string[]): {
  notSearched: string[]; stopped: string[]; ceiling: number | null;
} {
  const { searched, incomplete } = searchCoverage(result);
  const hit = result?.diagnostics?.find((d) => d.code === "INDEX_BUDGET_EXHAUSTED");
  const listed = (prefix: string) => (hit?.where ?? [])
    .filter((w) => w.startsWith(prefix))
    .flatMap((w) => w.slice(prefix.length).split(",").map((s) => s.trim()).filter(Boolean));
  const stopped = [...new Set([...incomplete, ...listed("truncated: ")])];
  const notSearched = [...new Set([...listed("not reached: "),
    ...asked.filter((s) => !searched.includes(s))])].filter((s) => !stopped.includes(s));
  const seconds = hit ? Number(/ceiling of ([\d.e+]+) s/.exec(hit.message)?.[1]) : NaN;
  return { notSearched, stopped, ceiling: Number.isFinite(seconds) ? seconds : null };
}

/** A whole-run ceiling said as a time: `2 minutes`, `90 s`, or `None`. */
export function limitWord(seconds: number | null | undefined): string {
  if (seconds == null) return "None";
  return seconds % 60 === 0 ? `${seconds / 60} minute${seconds === 60 ? "" : "s"}` : `${seconds} s`;
}
