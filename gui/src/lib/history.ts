/** A history step's labels, numbers and lane colours, as pure functions
 *  (WP-1008). The Graph's rows and lines are `next/historyGraph.ts`'s.
 *
 * A node of `GET /api/history` carries no state: `rwp`/`gof`/`n_free` are its
 * cached metrics and a parameter value is not in the payload at all, which is
 * why the compare view asks `/api/history/diff` instead of subtracting two node
 * states the client does not have.
 */

import { TICKED, TICKED_STAGE } from "./refine";
import { fnmatch } from "./fnmatch";
import { plainFigures, sciAllowed } from "./numslot";
import { num } from "./table";

export interface HistoryNode {
  id: string;
  parents: string[];
  children: string[];
  label: string;
  created_utc: string;
  kind: string;
  name: string;
  action: Record<string, any>;
  api_call: string;
  status: string | null;
  n_iterations: number | null;
  rwp: number | null;
  gof: number | null;
  n_free: number | null;
  n_diagnostics: number;
  diagnostics: Array<{ level: string; code: string; message: string; where: string[] }>;
  tags: string[];
  scores: Record<string, number>;
  notes: Record<string, string>;
}

/**
 * The hues a lane's ink rotates through, in degrees of OKLCh.
 *
 * Five, 72° apart from `--accent`'s blue, and the count *is* the separation:
 * rotating hue at constant lightness and chroma (WP-1029's rule — sRGB has no
 * distance, so the rotation happens where one is approximately perceptual) puts
 * two lanes 2·C·sin(Δh/2) apart, which at `app.css`'s `--lane-c` clears the
 * phase palette's 0.13 floor at 72° and misses it at 60°.  Six lanes would have
 * been six colours a reader cannot tell apart; a sixth lane repeats the first
 * instead, which is a collision the reader can see is one.
 * `tests/test_gui_palette.py` holds the arithmetic, in Python because
 * `structure3d._oklab_distance` is the one distance this package has.
 *
 * The lightness and chroma are `app.css`'s, per theme, so nothing here learns a
 * colour: this module owns the rotation and not the ink.
 */
export const LANE_HUES = [250, 322, 34, 106, 178] as const;

/** A lane's ink — {@link LANE_HUES} composed against the theme's L and C. */
export function laneColor(lane: number): string {
  const n = LANE_HUES.length;
  return `oklch(var(--lane-l) var(--lane-c) ${LANE_HUES[((lane % n) + n) % n]})`;
}

/** What a node's row says it is — the action, not the id.
 *
 * `set_vary` prints how many paths it moved rather than the paths themselves: a
 * bulk free is one node carrying a glob's worth of hits (WP-1011), and the glob
 * is on the node's `api_call` for anyone who wants it. */
export function nodeLabel(node: HistoryNode): string {
  const action = node.action ?? {};
  const on = (action.turn_on ?? []).length;
  const off = (action.turn_off ?? []).length;
  switch (node.kind) {
    case "root":
      return "root";
    case "stage":
      // a run of the action bar's first choice
      if (!on && !off && node.name === TICKED_STAGE) return TICKED.word;
      return node.name || "stage";
    case "set_vary":
      return on ? `free ${on} path${on === 1 ? "" : "s"}`
                : `fix ${off} path${off === 1 ? "" : "s"}`;
    case "set_value": {
      const n = Object.keys(action.values ?? {}).length;
      return `set ${n} value${n === 1 ? "" : "s"}`;
    }
    case "edit_model":
      return node.name || node.label || "model edited";
    default:
      return node.kind;
  }
}

/** A chip's tone, from the app's one vocabulary (`app.css`). */
export type Tone = "note" | "ok" | "warn" | "bad" | "accent";

/**
 * The Le Bail alternation's mark on a node (WP-1323), as a chip.
 *
 * `Refinement.fit` writes it into the node's own `notes`: `lebail_pass` on
 * every node a pass created, then `lebail_kept` (`"k of N"`) or
 * `lebail_discarded` once the passes have stopped.  So this reads a fact the
 * tree already carries and invents no history semantics.  One chip, its
 * **tone** saying what became of the pass (`ok` kept, `warn` discarded, `note`
 * while the run is still going): a second chip for the verdict took the
 * name column's room on every node of a six-stage pass, and the words are in
 * the chip's `title` and {@link passVerdict}.  The text is plain rather than a
 * `help.py` entry because it names a *note key* on a node, which is no
 * parameter, flag or field vocabulary, and nothing else reads it.  A node with
 * no such note answers an empty list, which is every node of every fit that
 * was not an alternation.
 */
export function passChips(node: HistoryNode): Array<{ text: string; tone: Tone; title: string }> {
  const notes = node.notes ?? {};
  if (!notes.lebail_pass) return [];
  const tone: Tone = notes.lebail_kept ? "ok" : notes.lebail_discarded ? "warn" : "note";
  return [{ text: `pass ${notes.lebail_pass}`, tone, title: passVerdict(node) }];
}

/** What became of the node's pass, in words, or `""` for a node no pass made. */
export function passVerdict(node: HistoryNode): string {
  const notes = node.notes ?? {};
  if (!notes.lebail_pass) return "";
  if (notes.lebail_kept) {
    return `pass ${notes.lebail_pass} of the Le Bail alternation, kept (${notes.lebail_kept}); the head stands in it`;
  }
  if (notes.lebail_discarded) {
    return `pass ${notes.lebail_pass} of the Le Bail alternation, not kept; its nodes stay in the tree`;
  }
  return `pass ${notes.lebail_pass} of the Le Bail alternation`;
}

/** True for a node of a pass the alternation did not keep. */
export function isDiscarded(node: HistoryNode): boolean {
  return Boolean(node.notes?.lebail_discarded);
}

/**
 * Rwp change against the node's first parent, or `null` when either lacks one.
 *
 * Against the *first* parent because that is the lineage `Refinement.lineage`
 * follows, and because a merge's second parent is a rival strategy rather than a
 * predecessor — reading "improved by 0.03" against a branch nobody was on would
 * be a comparison of two different things.
 *
 * A node's metrics are **as-optimised**: measured on the model the stage *started*
 * from (CLAUDE.md), so a small disagreement with a replay is a staleness signal
 * and not a regression — which is why this returns the difference and nothing
 * about whether it is significant.
 */
export function rwpDelta(node: HistoryNode,
                         by: Map<string, HistoryNode>): number | null {
  if (node.rwp === null || node.rwp === undefined) return null;
  const parent = by.get(node.parents[0] ?? "");
  if (!parent || parent.rwp === null || parent.rwp === undefined) return null;
  return num(node.rwp) - num(parent.rwp);
}

export interface DiffRow {
  path: string;
  a: number | null;
  b: number | null;
  delta: number | null;
  /** |Δ| relative to the larger magnitude — what the rows are ranked by */
  relative: number;
}

/**
 * `GET /api/history/diff`'s payload as ranked rows.
 *
 * The route returns **only** the paths that differ (`RefinementTree.diff` at
 * rtol 1e-12), so there is no changed-only filter to offer here — every row is a
 * change, and the panel says so rather than showing a toggle that does nothing.
 * A path present in one node and absent in the other (a phase added, an ADP block
 * declared) comes back with a `null` on that side and sorts to the top, because
 * a parameter appearing is a bigger event than one moving.
 */
export function diffRows(diff: Record<string, Array<number | string | null>>,
                         query = ""): DiffRow[] {
  const want = query.trim().toLowerCase();
  const rows: DiffRow[] = [];
  for (const [path, pair] of Object.entries(diff ?? {})) {
    if (want && !path.toLowerCase().includes(want)) continue;
    const a = pair?.[0] == null ? null : num(pair[0]);
    const b = pair?.[1] == null ? null : num(pair[1]);
    const delta = a === null || b === null ? null : b - a;
    const scale = Math.max(Math.abs(a ?? 0), Math.abs(b ?? 0), 1e-30);
    rows.push({
      path, a, b, delta,
      relative: delta === null ? Infinity : Math.abs(delta) / scale,
    });
  }
  return rows.sort((x, y) => y.relative - x.relative || x.path.localeCompare(y.path));
}

/** How many rows the compare table draws, however many differ. */
export const DIFF_CAP = 200;

/** How a family's numbers are written: decimal places, or `"exp"`. */
export type Format = number | "exp";

/**
 * The decimal places each parameter family is written to (WP-1217).
 *
 * The complaint was that the numbers do not hold their columns, and the cause
 * is that `toPrecision` chooses fixed or exponential **per value**: two rows of
 * one family came out at two widths, so a decimal point and a mantissa shared a
 * column.  A place count per family fixes the width, and the count is chosen to
 * resolve the smallest move the family actually makes — a cell length shifts
 * 10-1000 ppm on 3-40 Å, so five places show a 2 ppm move and a sixth would show
 * the solver's noise.  The two families whose values span orders of magnitude
 * instead — a phase scale and an extinction coefficient, both of which reach
 * 1e-6 and neither of which has a natural place count — are exponential, which
 * is a fixed width too.  A background term is *not*: measured on the FAP
 * example its six coefficients run 159 to -15, and `-1.5321e+1` is a worse way
 * to write -15.321 than three places are.
 *
 * The keys are `rietx.help.PARAMETER_HELP`'s own family globs, and
 * `history.test.ts` crosses them against `tests/data/gui/help_keys.json` **both
 * ways** — so a new parameter family fails here until it is given a format, and
 * a renamed one cannot leave an entry behind describing a name that is gone.
 * That is the only reason a client matches a path to a family at all: the server
 * owns the match wherever it *decides* something (`help_key_for`, and
 * `ParameterRow.help_key` carries the answer), and the diff payload is paths and
 * numbers.  A wrong match here shows a digit too many, which is why a preview
 * matcher (`lib/fnmatch.ts`, held to Python by its own corpus) is enough.
 */
export const PLACES: Readonly<Record<string, Format>> = {
  "instrument.background.air": 3,
  "instrument.background.c*": 3,
  "instrument.background.h*": 3,
  "instrument.background.scale": 4,
  "instrument.extra_components.*.area": 3,
  "instrument.extra_components.*.center": 4,
  "instrument.extra_components.*.eta": 4,
  "instrument.extra_components.*.fwhm": 4,
  "instrument.extra_components.*.height": 3,
  "instrument.extra_components.*.position": 4,
  "instrument.geometry.axial_hl": 5,
  "instrument.geometry.axial_sl": 5,
  "instrument.geometry.capillary_offset_across_beam": 5,
  "instrument.geometry.capillary_offset_along_beam": 5,
  "instrument.geometry.sample_displacement": 5,
  "instrument.geometry.sample_transparency": 5,
  "instrument.geometry.surface_roughness.a": 4,
  "instrument.geometry.surface_roughness.b": 4,
  "instrument.geometry.surface_roughness.c": 4,
  "instrument.geometry.surface_roughness.tau": 5,
  // WP-2107: see the phase's peak equation family below
  "instrument.peak_equations.*.*": "exp",
  "instrument.polarization": 4,
  "instrument.profile.box_a": 4,
  "instrument.profile.box_b": 4,
  "instrument.profile.u": 6,
  "instrument.profile.v": 6,
  "instrument.profile.w": 6,
  "instrument.profile.x": 6,
  "instrument.profile.y": 6,
  // A time-of-flight bank's calibration (µs/Å, µs/Å², µs, µs·Å): DIFC runs to
  // tens of thousands, so three places show a ppm move in it; DIFA is of order
  // one.  The profile rates and the incident-spectrum coefficients span orders
  // of magnitude between banks and have no natural place count, like a phase
  // scale.  The σ² and γ terms are µs² and µs, of order 1-1000.
  "instrument.source.difa": 4,
  "instrument.source.difb": 3,
  "instrument.source.difc": 3,
  "instrument.source.incident_spectrum.p*": "exp",
  "instrument.source.lines.*.wavelength": 6,
  "instrument.source.lines.*.weight": 4,
  "instrument.source.profile_tof.alpha0": "exp",
  "instrument.source.profile_tof.alpha1": "exp",
  "instrument.source.profile_tof.beta0": "exp",
  "instrument.source.profile_tof.beta1": "exp",
  "instrument.source.profile_tof.gam0": 3,
  "instrument.source.profile_tof.gam1": 3,
  "instrument.source.profile_tof.gam2": 3,
  "instrument.source.profile_tof.sig0": 3,
  "instrument.source.profile_tof.sig1": 3,
  "instrument.source.profile_tof.sig2": 3,
  "instrument.source.tzero": 3,
  "instrument.zero_shift": 5,
  "phases.*.atoms.*.adp.*": 5,
  "phases.*.atoms.*.biso": 3,
  "phases.*.atoms.*.dof.*": 5,
  // WP-1327: crystal-axis components and the modulus in μ_B, whose esd is a
  // few hundredths on real data (2.078 ± 0.066 on Cr₂WO₆ at 4 K), so three
  // places show a move the fit resolves; the angle DOFs are radians, which
  // four places write to 0.006°
  "phases.*.atoms.*.moment.crystalaxis_*": 3,
  "phases.*.atoms.*.moment.dof*": 4,
  "phases.*.atoms.*.occ": 4,
  "phases.*.atoms.*.u11": 5,
  "phases.*.atoms.*.u12": 5,
  "phases.*.atoms.*.u13": 5,
  "phases.*.atoms.*.u22": 5,
  "phases.*.atoms.*.u23": 5,
  "phases.*.atoms.*.u33": 5,
  "phases.*.atoms.*.x": 5,
  "phases.*.atoms.*.y": 5,
  "phases.*.atoms.*.z": 5,
  "phases.*.cell.a": 5,
  "phases.*.cell.alpha": 5,
  "phases.*.cell.b": 5,
  "phases.*.cell.beta": 5,
  "phases.*.cell.c": 5,
  "phases.*.cell.gamma": 5,
  // WP-1419: a mode amplitude is in Å, the scale of a bond-length shift
  "phases.*.distortion_modes.modes.*.amplitude": 4,
  "phases.*.extinction": "exp",
  "phases.*.gauss_size": 6,
  "phases.*.gauss_strain": 6,
  "phases.*.lor_size": 5,
  "phases.*.lor_strain": 5,
  // WP-1343: the magnetic component's own Lorentzian pair, in the same deg 2θ
  // as the nuclear one above, so the same five places
  "phases.*.magnetic_lor_size": 5,
  "phases.*.magnetic_lor_strain": 5,
  // WP-2420: a component of a modulation vector, reciprocal lattice units: its
  // esd is 1e-5 to 1e-3, so six places show it
  "phases.*.modulation.vectors.*.q*": 6,
  "phases.*.microstrain.dof.*": 3,
  "phases.*.microstrain.s*": 3,
  // WP-1419: a parent-cell strain is a dimensionless amplitude of 1e-4 to 1e-2
  "phases.*.parent_cell.strain.*": 5,
  // WP-2107: a peak equation's coefficient takes whatever unit its expression
  // gives it, so, like a named variable, it has no natural place count
  "phases.*.peak_equations.*.*": "exp",
  "phases.*.preferred_orientation.r": 4,
  "phases.*.texture.*": 4,
  // WP-1805: a rigid body's origin is fractional like an atom's x, y, z, and
  // its rotation increment is radians, which four places write to 0.006°
  "phases.*.rigid_bodies.*.origin.dof.*": 5,
  "phases.*.rigid_bodies.*.origin.x": 5,
  "phases.*.rigid_bodies.*.origin.y": 5,
  "phases.*.rigid_bodies.*.origin.z": 5,
  "phases.*.rigid_bodies.*.rotation.*": 4,
  // WP-1808: a torsion's increment is degrees, like a cell angle
  "phases.*.rigid_bodies.*.torsions.*.twist": 3,
  // WP-1814: a Z-matrix length is Å like a cell edge; its angles are degrees
  "phases.*.rigid_bodies.*.zmatrix.*.r": 5,
  "phases.*.rigid_bodies.*.zmatrix.*.angle": 3,
  "phases.*.rigid_bodies.*.zmatrix.*.dihedral": 3,
  "phases.*.scale": "exp",
  // WP-1981: a named variable is whatever quantity its caller declared, a Biso
  // or a cell edge, so it has no natural place count
  "vars.*": "exp",
};

/**
 * The column's promise, in characters — and the formatters keep it.
 *
 * The value columns are `VALUE_CHARS` wide in `ch`, which is one digit of the
 * mono family, so a rendering longer than this would push the column rather than
 * sit in it.  A family's fixed form can be longer than its place count suggests
 * (a background term of 1e5 at three places is thirteen characters), so
 * {@link formatSide} falls back to exponential rather than overflowing, and
 * `history.test.ts` checks every family against a spread of magnitudes.  Eleven
 * is what the widest declared rendering needs: a signed exponential
 * (`-1.2345e-7`) or a signed angle at five places (`-123.45678`).
 */
export const VALUE_CHARS = 11;

/** The same promise for the `Δ %` column: `+1.23e+2%` is nine. */
export const PERCENT_CHARS = 10;

/**
 * How much of the path is kept when the panel is too narrow for all of it.
 *
 * The three widths together are the row's floor, which is why all three are
 * stated here and handed to the CSS rather than written in it (WP-1215's rule,
 * WP-1216's arithmetic): 12 + 3·11 + 10 characters and four gaps is wider than
 * the sidebar's 340 px clamp, so past that the rows scroll sideways instead of
 * squeezing the numbers out of their columns.  The path is the column that
 * gives, because it is the one whose ends are still readable when it does —
 * it is drawn `rtl`, so what survives is the leaf, and the whole path is on the
 * row's `title`.
 */
export const PATH_CHARS = 12;

/** The format the path's family declares, exponential where none does.
 *
 * A path outside `PLACES` cannot arrive from a `ParameterTable` — the corpus
 * test is what makes that true — so the fallback is for a payload from a build
 * this one does not know.  Exponential, because it is the form that states its
 * own precision and cannot silently round a value it has no place count for. */
export function formatFor(path: string): Format {
  const exact = PLACES[path];
  if (exact !== undefined) return exact;
  for (const glob of Object.keys(PLACES)) if (fnmatch(path, glob)) return PLACES[glob];
  return "exp";
}

/** The widest exponential form of `value` that fits `chars`, from `most` down. */
function exponentialAt(value: number, chars: number, most = 4): string {
  for (let digits = most; digits > 0; digits -= 1) {
    const text = value.toExponential(digits);
    if (text.length <= chars) return text;
  }
  return value.toExponential(0);
}

/** The plain form of `value` with the most significant figures, from `most`
 *  down to two, that fits `chars`; at two figures where none fits. Settings'
 *  Numbers choice of Plain asks for no exponent anywhere, so the column's
 *  width gives way before the form does. */
function plainAt(value: number, chars: number, most = 5): string {
  for (let figures = most; figures > 2; figures -= 1) {
    const text = plainFigures(value, figures);
    if (text.length <= chars) return text;
  }
  return plainFigures(value, 2);
}

/** One side of a compare row — `—` where the parameter is absent on that side.
 *
 * Under Settings' Numbers choice of Plain (`lib/numslot.ts:sciAllowed`) no
 * number is exponential: a family's fixed form stands at any length, and an
 * exponential family is written plain at up to five significant figures. */
export function formatSide(path: string, value: number | null | undefined,
                           chars = VALUE_CHARS): string {
  if (value === null || value === undefined) return "—";
  if (!Number.isFinite(value)) return String(value);
  const how = formatFor(path);
  const sci = sciAllowed();
  if (how !== "exp") {
    const text = value.toFixed(how);
    if (text.length <= chars || (!sci && !/e/i.test(text))) return text;
  }
  return sci ? exponentialAt(value, chars) : plainAt(value, chars);
}

/** The absolute difference, signed, in the family's own format.
 *
 * `new` where one side is absent: a parameter that appeared has no difference,
 * and a difference against nothing would be the value wearing a `+`. */
export function formatDelta(path: string, delta: number | null | undefined): string {
  if (delta === null || delta === undefined) return "new";
  const text = formatSide(path, delta, VALUE_CHARS - 1);
  return delta > 0 ? `+${text}` : text;
}

/**
 * The difference as a percentage of the **first** node's value.
 *
 * Of `a` rather than of the larger of the two, because the pair is read left to
 * right and "b is 0.1 % above a" is the sentence: the ranking's own scale
 * (`DiffRow.relative`, the larger magnitude) exists to keep a near-zero `a` from
 * dominating the order, which is a different job.  `—` where there is no such
 * percentage to state: a parameter absent on one side, or an `a` of zero, where
 * every move is an infinite fraction of it.
 *
 * Of |a|, so the sign is the difference's own.  Measured in a browser on a
 * Caglioti V that refined from −0.0002 to +0.0024: against a signed `a` the row
 * read `+0.002601` beside `-1.30e+3%`, two marks disagreeing about which way a
 * parameter went.  The magnitude is the fraction of its own size either way.
 *
 * Three significant figures rather than two decimal places: a cell length
 * moving 12 ppm is a real refinement result and `0.00%` is not a way to say it.
 */
export function formatPercent(a: number | null | undefined,
                              delta: number | null | undefined,
                              chars = PERCENT_CHARS): string {
  if (a === null || a === undefined || !a) return "—";
  if (delta === null || delta === undefined) return "—";
  const percent = (100 * delta) / Math.abs(a);
  if (!Number.isFinite(percent)) return "—";
  const magnitude = Math.abs(percent);
  const body = !(magnitude >= 1000 || (percent !== 0 && magnitude < 1e-3))
    ? String(Number(percent.toPrecision(3)))
    : sciAllowed() ? exponentialAt(percent, chars - 2, 2)   // three significant figures here too
    : plainFigures(percent, 3);
  return `${percent > 0 ? "+" : ""}${body}%`;
}
