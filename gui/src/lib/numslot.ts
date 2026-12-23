/**
 * Number slots: a value drawn so its column never moves (WP-2126).
 *
 * The maintainer's rulings (2026-11-07): numbers default to scientific notation
 * with aligned decimal points; switching a number between scientific and plain
 * moves nothing; atom-table numbers stay plain. The thresholds are the
 * prototype's, which the maintainer saw and did not object to: scientific below
 * 0.01 and from 10 000 up, plain in between, so a cell length reads 10.2514 and
 * not 1.02514×10¹.
 *
 * A number is four parts (sign and integer, fraction, the esd's tail, an
 * exponent), and a column is three widths in `ch`: the integer slot is
 * right-aligned, the fraction slot left-aligned, so the points line up, and the
 * exponent slot is reserved for every number in a column that could need one.
 * The widths come from the **last fit's** values, never from a typed edit, so an
 * edit resizes nothing.
 *
 * Settings' Numbers choice (`lib/prefs.svelte.ts`) can turn scientific notation
 * off everywhere a value is slotted: under "Plain" no number takes an exponent
 * and no column reserves one.
 *
 * This module is the one place that decides how a refined value is written.
 * A display with a format of its own asks it (`sciAllowed`, `wantsSci`,
 * `plainFigures`, `numText`), so the choice reaches every display.
 * `numslot.test.ts` lists each file that writes a number itself, and why that
 * number is not a refined value.
 */
import { numberFormat } from "./prefs.svelte";
import { esdSwallowsValue, formatEsd, formatValue } from "./table";

/** Below this magnitude a number is written with an exponent. */
export const SCI_LOW = 0.01;
/** From this magnitude up, likewise. */
export const SCI_HIGH = 10_000;

/** Typographic minus for drawn numbers; the edit text keeps the ASCII one. */
const MINUS = "−";

export interface NumParts {
  /** sign and integer digits, `−0`, `10` */
  int: string;
  /** the digits after the point, "" for none */
  frac: string;
  /** the esd in the last place, `(2)`, or ` ±110` where it swallowed the value */
  tail: string;
  /** the power of ten, or null when the number is written plain */
  exp: number | null;
}

/** Whether a value is written with an exponent: outside [0.01, 10 000), and
 *  only while the person's Numbers choice is the scientific one. */
export function wantsSci(value: number): boolean {
  const mag = Math.abs(value);
  return numberFormat.value === "sci" && Number.isFinite(value) && value !== 0
    && (mag < SCI_LOW || mag >= SCI_HIGH);
}

/** JavaScript's e-form (`2.77259e-7`, `1.23456e+21`) spelled out with the
 *  same digits, so a plain column never carries an exponent. */
function spellOut(text: string): string {
  const m = /^(-?)(\d+)(?:\.(\d*))?e([+-]\d+)$/i.exec(text);
  if (!m) return text;
  const digits = m[2] + (m[3] ?? "");
  const point = m[2].length + Number(m[4]);
  const body = point <= 0 ? `0.${"0".repeat(-point)}${digits}`
    : point >= digits.length ? digits + "0".repeat(point - digits.length)
    : `${digits.slice(0, point)}.${digits.slice(point)}`;
  return m[1] + body;
}

/** A value and its esd tail written plain, at the precision `formatValue` and
 *  `formatEsd` give. Two places they cannot serve plain are widened: their
 *  e-form (under 1e-6, or from 1e21 up, with no esd) is spelled out, and an
 *  esd past their twelve places sets the last place itself, so a nonzero
 *  value with a tiny esd is never drawn as `0.000000000000(0)`. */
function plainParts(value: number, esd: number | null | undefined):
    { text: string; tail: string } {
  const known = esd != null && Number.isFinite(esd) && esd > 0
    && !esdSwallowsValue(value, esd);
  const places = known ? -Math.floor(Math.log10(esd!)) : 0;
  if (places > 12) {
    const at = Math.min(100, places);
    return { text: spellOut(value.toFixed(at)), tail: `(${Math.round(esd! * 10 ** at)})` };
  }
  return { text: spellOut(formatValue(value, esd)), tail: formatEsd(value, esd) };
}

function split(text: string): { int: string; frac: string } {
  const at = text.indexOf(".");
  const int = at < 0 ? text : text.slice(0, at);
  return { int: int.replace("-", MINUS), frac: at < 0 ? "" : text.slice(at + 1) };
}

/** A value with its esd, as slot parts. `sci` false writes it plain. */
export function numParts(value: number, esd: number | null | undefined,
                         sci = true): NumParts {
  if (!Number.isFinite(value)) return { int: String(value), frac: "", tail: "", exp: null };
  if (!(sci && wantsSci(value))) {
    const { text, tail } = plainParts(value, esd);
    return { ...split(text), tail, exp: null };
  }
  let exp = Math.floor(Math.log10(Math.abs(value)));
  const known = esd != null && Number.isFinite(esd) && esd > 0;
  for (let pass = 0; pass < 2; pass++) {
    const scale = 10 ** exp;
    const mant = value / scale;
    // the esd in the exponent's frame, the swallowed `±` form included: it is
    // drawn before the `×10ⁿ`, so a raw-unit `±1.2` would read as ±1.2×10ⁿ
    const e = known ? esd! / scale : null;
    const text = formatValue(mant, e);
    if (Math.abs(Number(text)) >= 10 && pass === 0) {
      exp += 1;               // 9.9996e-3 rounds to 10.000: renormalise once
      continue;
    }
    return { ...split(text), tail: formatEsd(mant, e), exp };
  }
  return { int: String(value), frac: "", tail: "", exp: null };
}

/** The exponent as drawn, `−3`. */
export function expText(exp: number): string {
  return String(exp).replace("-", MINUS);
}

/** Whether the person's Numbers choice lets a number take an exponent at
 *  all. A display with a format of its own (a slider's, fixed from its range;
 *  History's, fixed per family) asks this before it writes one. */
export function sciAllowed(): boolean {
  return numberFormat.value === "sci";
}

/** `value` at `figures` significant figures, written plain: no e-form, even
 *  where JavaScript would print one (`1.2e-7` is `0.00000012`). */
export function plainFigures(value: number, figures: number): string {
  if (!Number.isFinite(value)) return String(value);
  return spellOut(String(Number(value.toPrecision(figures))));
}

const SUPERSCRIPT = "⁰¹²³⁴⁵⁶⁷⁸⁹";

/** A power of ten as a cell of text writes it, `×10⁻³`. */
export function powerText(exp: number): string {
  const digits = String(Math.abs(exp)).split("").map((c) => SUPERSCRIPT[+c]).join("");
  return `×10${exp < 0 ? "⁻" : ""}${digits}`;
}

/** A value with its esd as one string, by the person's Numbers choice:
 *  `1.234(5)×10⁻³`, or `0.001234(5)` under Plain. A cell that is not
 *  slotted draws this, so it writes what a Parameters slot writes. With
 *  `tail` false the esd sets the last place and is not written. */
export function numText(value: number, esd: number | null | undefined,
                        tail = true): string {
  const p = numParts(value, esd);
  const body = `${p.int}${p.frac ? `.${p.frac}` : ""}${tail ? p.tail : ""}`;
  return p.exp === null ? body : `${body}${powerText(p.exp)}`;
}

/** The decimal places an ADP without an esd is written to, in Å². A step of
 *  1e-6 Å² in U is 8e-5 Å² in Biso (8π²·U), under any esd a powder gives, and
 *  it makes a U^ij as wide as a coordinate, so the matrix under an atom never
 *  widens the atom table (WP-2388). Six significant figures wrote U₁₃'s
 *  round-off, −7e-19, with 24 decimal places. */
export const U_PLACES = 6;

/** A U^ij as the atom table draws it: the value itself where an esd sets its
 *  last place, else rounded to `U_PLACES`, a round-off zero as 0. The editor
 *  still opens on the stored value. */
export function drawnU(value: number, esd: number | null | undefined): number {
  if (!Number.isFinite(value) || (esd != null && Number.isFinite(esd) && esd > 0)) return value;
  return Number(value.toFixed(U_PLACES)) || 0;
}

/** Width in `ch` of the `×10ⁿ` slot: three cells of "×10", then the exponent
 *  at 0.8 em, plus a 0.3 ch gap before it. */
export function expWidth(exp: number | null): number {
  return exp === null ? 0 : 3.3 + 0.8 * expText(exp).length;
}

export interface Slots {
  int: number;
  frac: number;
  exp: number;
}

/** The slot widths a column needs for these last-fit values.
 *
 * The switch-point guard: in a scientific column, a value at zero, under 0.1 or
 * from 1000 up is near a threshold, so the column reserves an exponent slot of
 * `−3`'s width even while every value in it is plain. A refinement crossing 0.01
 * then changes the format and moves nothing. */
export function slotsFor(values: ReadonlyArray<{ value: number; esd: number | null }>,
                         sci = true): Slots {
  const slots: Slots = { int: 1, frac: 0, exp: 0 };
  for (const { value, esd } of values) {
    const parts = numParts(value, esd, sci);
    slots.int = Math.max(slots.int, parts.int.length);
    slots.frac = Math.max(slots.frac, parts.frac.length + parts.tail.length);
    slots.exp = Math.max(slots.exp, expWidth(parts.exp));
    const mag = Math.abs(value);
    if (sci && numberFormat.value === "sci" && Number.isFinite(value)
        && (mag === 0 || mag < 0.1 || mag >= 1000)) {
      slots.exp = Math.max(slots.exp, expWidth(-3));
    }
  }
  return slots;
}

/** The whole width of a slotted number, in `ch`: integer, point, fraction,
 *  exponent. One such width per panel makes every value box the same size, so
 *  the units after them form one column (round 6, 2026-11-07). */
export function slotWidth(slots: Slots): number {
  return slots.int + 1 + slots.frac + slots.exp;
}

/** The text a value editor opens with: the stored value to its last digit, as
 *  the shortest text that reads back as the same double (`String(v)`: plain
 *  where JavaScript prints plain, `2.7725887222397814e-7` where it prints
 *  e-form). A cell is drawn rounded and edited in full, as a spreadsheet's is
 *  (WP-2223). An editor compares what was typed with the text it opened on,
 *  never with the drawn number, so a click in and out, or Enter on the text
 *  as opened, is no edit (WP-1009's rule). */
export function editText(value: number): string {
  return Number.isFinite(value) ? String(value) : "";
}
