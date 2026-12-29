/**
 * The series workflow's Patterns and Run steps, as pure functions (WP-2243,
 * piece R7 of WP-2214's plan).
 *
 * The Run step's table is folded out of the run's own events. A series stamps
 * `series_index`, `series_label`, `series_n` and `series_pass` onto every event
 * of each pattern's fit (`sequential._SeriesStream`), and a pattern's
 * `fit_end` carries its Rwp and GoF, so the step needs no route of its own
 * while the chain runs. A restart on the ladder stamps `series_rung` too.
 * When the run ends, the record's entries replace what the fold guessed
 * (`merged`), since the record is the authority on which rung each pattern
 * kept.
 */
import type { EngineEvent } from "../lib/stream";
import {
  sortByX, type Rung, type SeriesAgreement, type SeriesEntry, type SeriesPattern,
} from "../lib/series";

/** The 2θ span every member covers between them, low end first. */
export function spanOf(patterns: readonly SeriesPattern[]): [number, number] | null {
  if (!patterns.length) return null;
  return [Math.min(...patterns.map((p) => p.two_theta_range[0])),
          Math.max(...patterns.map((p) => p.two_theta_range[1]))];
}

/** Whether Sort by would change nothing: no member has a coordinate, or the
 *  members with one already rise and come first (`sortByX`'s order). */
export function inOrder(patterns: readonly SeriesPattern[]): boolean {
  const order = sortByX([...patterns]);
  return order.every((p, i) => p === patterns[i]);
}

/** The axis's name without its unit, for "Sort by Temperature": a label is
 *  typed as "Name (unit)", so the name is everything before a closing
 *  parenthesised part, and a name of several words keeps them all
 *  ("Applied load (MN)" sorts by "Applied load"). */
export function axisWord(label: string): string {
  return axisParts(label)[0] || "index";
}

/** The name and the unit of a typed axis label, "Voltage (V)" → ["Voltage", "V"];
 *  a label with no parenthesised unit has none. */
export function axisParts(label: string): [string, string | null] {
  const m = /^(.*?)\s*\(([^()]*)\)$/.exec(label.trim());
  return m && m[1] ? [m[1], m[2].trim() || null] : [label.trim(), null];
}

/** A coordinate where a line names it, with the unit its axis states: "46.97 K"
 *  on "Temperature (K)", the number alone where the axis states none. */
export function coordText(x: number | string, axis: string): string {
  const unit = axisParts(axis)[1];
  return unit ? `${x} ${unit}` : String(x);
}

/** A column of coordinates pasted into one row's cell: one value per line,
 *  filling that row and the ones after it, as a spreadsheet pastes a column.
 *  A blank line inside the column clears its row; blank lines at its end
 *  are dropped, since a copied column ends in one. Anything else refuses the whole paste and
 *  names the line, and so does a column longer than the rows left, so a
 *  paste never lands half way. Null when the text is one line, which the
 *  cell takes as typing. */
export function pastedColumn(text: string, rowsLeft: number):
    { values: (number | null)[] } | { error: string } | null {
  const lines = text.replace(/\r\n?/g, "\n").replace(/(\n[ \t]*)+$/, "").split("\n");
  if (lines.length < 2) return null;
  if (lines.length > rowsLeft) {
    return { error: `${lines.length} values pasted, but ${rowsLeft} `
      + `${rowsLeft === 1 ? "row is" : "rows are"} left from here. Nothing was changed.` };
  }
  const values: (number | null)[] = [];
  for (const [k, raw] of lines.entries()) {
    const t = raw.trim();
    const v = t === "" ? null : Number(t);
    if (v !== null && !Number.isFinite(v)) {
      return { error: `Line ${k + 1} of the paste, "${t}", is not a number. Nothing was changed.` };
    }
    values.push(v);
  }
  return { values };
}

/** Why no file took its header's coordinate: every staged file states one
 *  value (`GuiSession._header_coordinates`, GSAS-II's test), so the axis stays
 *  the pattern number. Where those files are not every staged one (a file
 *  with no header value, or one typed over), the line names them by row, as
 *  the agreement lines do; both counts are the server's. */
export function withheldLine(w: { axis: string; value: number; files: number; rows: number[]; staged: number }
                             | null | undefined): string | null {
  if (!w) return null;
  const [name, unit] = axisParts(w.axis);
  const who = w.files === w.staged ? `All ${w.files} files`
    : `${w.rows.map((r) => `#${r}`).join(", ")}`;
  return `${who} state the same ${name.toLowerCase()} in their headers, `
    + `${w.value}${unit ? ` ${unit}` : ""}, so the axis stays the pattern number.`;
}

/** Order's three choices, in the server's vocabulary, with the words and
 *  tooltips of round 12 (call 16: rietx's default, forward, comes first). */
export const ORDER: readonly { id: string; words: string; title: string }[] = [
  { id: "forward", words: "First to last",
    title: "Each pattern starts from the result of the one before it" },
  { id: "backward", words: "Last to first",
    title: "Walk from the last pattern to the first" },
  { id: "both", words: "Both, and compare",
    title: "Walk both ways. Where the two walks disagree, the answer depends on the order of the walk." },
];

/** How many walks a direction runs. */
export const walksOf = (direction: string) => (direction === "both" ? 2 : 1);

/** Where a pattern's fit started, in the Run and Results tables' words
 *  (round 12): the first pattern of a walk from the project's own values, the
 *  field's starting model (asked 2026-12-16: "not sure what starts from the
 *  model means"), a later one from
 *  its neighbour, and from its neighbour with the whole plan on the ladder's
 *  second rung. */
export function startedFrom(rung: Rung | string | null): string {
  if (rung === "cold") return "starting model";
  if (rung === "warm_staged") return "previous, whole plan";
  if (rung === "warm") return "previous";
  return "";
}

/** One pattern's fit in one walk, as the Run step shows it. */
export interface RunFit {
  rwp: number | null;
  gof: number | null;
  status: string | null;
  rung: Rung | null;
}

/** What the Run step knows of a series run in flight. */
export interface RunProgress {
  /** patterns in the series, from the first stamped event */
  n: number | null;
  /** the walks in the order they ran, "forward" or "backward" first */
  passes: string[];
  /** the fit running now; null between fits and after the last */
  current: { index: number; label: string; pass: string } | null;
  /** the fit that started last, kept between fits, so the status line still
   *  names a pattern while the next one starts */
  last: { index: number; label: string; pass: string } | null;
  /** the finished fit the run last moved on from, whose curves the server
   *  holds by then (WP-2430): what the graph draws while following. A fit a
   *  restart is about to replace is not one, since its pattern is still on.
   *  The server holds the first walk's curves alone, so a second walk's fit
   *  counts only where the first walk fitted that pattern too. */
  landed: { index: number; label: string; pass: string } | null;
  /** each walk's finished fits by series index */
  fits: Record<string, Record<number, RunFit>>;
  /** the rung each pattern's fit is on now, per walk */
  rungs: Record<string, Record<number, Rung>>;
}

export const emptyProgress = (): RunProgress =>
  ({ n: null, passes: [], current: null, last: null, landed: null, fits: {}, rungs: {} });

/**
 * Fold one event into the progress. An event with no `series_index` is not a
 * series pattern's and changes nothing, so the fold can take every event the
 * page follows. A `verify` pass (a post-walk refit, WP-1305) is not a walk
 * and is left out.
 */
export function fold(p: RunProgress, event: EngineEvent): RunProgress {
  const d = event.data ?? {};
  const index = d.series_index;
  const pass = d.series_pass;
  if (typeof index !== "number" || typeof pass !== "string" || pass === "verify") return p;
  const n = typeof d.series_n === "number" ? d.series_n : p.n;
  const passes = p.passes.includes(pass) ? p.passes : [...p.passes, pass];
  const label = String(d.series_label ?? index);
  if (event.kind === "fit_start") {
    // the first fit of a walk has nothing to warm from; a restart names its rung
    const known = p.rungs[pass] ?? {};
    const rung: Rung = d.series_rung ?? known[index]
      ?? (Object.keys(known).length === 0 ? "cold" : "warm");
    const current = { index, label, pass };
    const was = p.last;
    const landed = was && (was.index !== index || was.pass !== pass)
      && p.fits[was.pass]?.[was.index] && p.fits[p.passes[0]]?.[was.index] ? was : p.landed;
    return { ...p, n, passes, current, last: current, landed,
             rungs: { ...p.rungs, [pass]: { ...p.rungs[pass], [index]: rung } } };
  }
  if (event.kind === "fit_end") {
    const fit: RunFit = {
      rwp: typeof d.rwp === "number" ? d.rwp : null,
      gof: typeof d.gof === "number" ? d.gof : null,
      status: d.status ?? null,
      rung: (p.rungs[pass] ?? {})[index] ?? null,
    };
    return { ...p, n, passes, current: null,
             fits: { ...p.fits, [pass]: { ...p.fits[pass], [index]: fit } } };
  }
  return n === p.n && passes === p.passes ? p : { ...p, n, passes };
}

/** The status line while a series runs, counted as the Console counts: the
 *  pattern's place in the series over the series' length, per walk, never the
 *  fits finished across both walks (`lib/stream.ts:seriesPrefix`). Between two
 *  fits it names the pattern that started last. `xOf` is the coordinate a
 *  pattern's row prints, `firstPass` the walk that ran first. */
export function fittingText(p: RunProgress, walks: number, firstPass: string,
                            xOf: (index: number) => number | null | undefined, axis = ""): string {
  const c = p.current ?? p.last;
  if (!c) return "Fitting";
  const x = xOf(c.index);
  const walk = walks > 1 ? `, ${c.pass === firstPass ? "first walk" : "second walk"}` : "";
  const n = p.n ? `, ${c.index + 1} of ${p.n}` : "";
  return `Fitting ${c.label}${x == null ? "" : ` at ${coordText(x, axis)}`}${walk}${n}`;
}

/** How many fits have finished, across the walks. */
export const fitsDone = (p: RunProgress) =>
  Object.values(p.fits).reduce((sum, f) => sum + Object.keys(f).length, 0);

/** The record's entries over the fold's first walk: once the run has ended,
 *  each pattern's Rwp, GoF, status and rung are the record's. */
export function merged(p: RunProgress, entries: readonly SeriesEntry[] | null,
                       direction: string): RunProgress {
  if (!entries) return p;
  const first = direction === "backward" ? "backward" : "forward";
  const fits: Record<number, RunFit> = {};
  for (const e of entries) {
    fits[e.index] = { rwp: e.statistics?.rwp ?? null, gof: e.statistics?.gof ?? null,
                      status: e.status, rung: e.rung as Rung };
  }
  const passes = p.passes.includes(first) ? p.passes : [first, ...p.passes];
  return { ...p, passes, current: null, fits: { ...p.fits, [first]: fits } };
}

/** An Rwp as the tables print it: a percentage at two places. */
export const rwpText = (rwp: number | null | undefined) =>
  rwp == null || !Number.isFinite(rwp) ? "" : (rwp * 100).toFixed(2);

/** A 2θ in degrees as the Patterns step prints it: up to four places,
 *  trailing zeros dropped. */
const deg = (v: number) => String(Number(v.toFixed(4)));

/** Why a member has nothing to fit, as the Patterns step words it. */
const UNUSABLE = {
  range: "fewer than 10 usable channels in the fitted 2θ range",
  counts: "every count in the fitted 2θ range is zero",
} as const;

/** First, one line per reason some members have nothing to fit, naming them
 *  by number. Then one line per fact the members disagree on: the commonest
 *  value with its count of files, then each other value with the rows that
 *  carry it, so the odd file is found by its number. A range line ends with
 *  what every member covers. */
export function agreementLines(a: SeriesAgreement | null | undefined): string[] {
  const empty = (["range", "counts"] as const).flatMap((why) => {
    const rows = (a?.unusable ?? []).filter((u) => u.why === why).map((u) => `#${u.pattern + 1}`);
    return rows.length ? [`Nothing to fit in ${rows.join(", ")}: ${UNUSABLE[why]}`] : [];
  });
  return [...empty, ...(a?.differs ?? []).map((d) => {
    const text = (v: number | string | [number, number]) => d.what === "range"
      ? `${deg((v as [number, number])[0])}–${deg((v as [number, number])[1])}°`
      : d.what === "step" ? `${deg(v as number)}°` : `${v} Å`;
    const [most, ...rest] = d.values;
    const n = most.patterns.length;
    const parts = [`${text(most.value)} in ${n} ${n === 1 ? "file" : "files"}`,
                   ...rest.map((g) => `${text(g.value)} in ${g.patterns.map((i) => `#${i + 1}`).join(", ")}`)];
    const name = { range: "2θ range", step: "Step", wavelength: "Wavelength" }[d.what];
    const common = d.what !== "range" ? ""
      : a!.common_range ? `. All cover ${deg(a!.common_range[0])}–${deg(a!.common_range[1])}°`
        : ". No 2θ is common to all";
    return `${name} differs: ${parts.join(", ")}${common}`;
  })];
}

/** The project's excluded regions as the Patterns step quotes them, at the
 *  agreement lines' precision so a narrow region keeps two distinct ends. */
export function excludedText(regions: readonly (readonly [number, number])[] | null | undefined): string {
  if (!regions?.length) return "none";
  return regions.map(([lo, hi]) => `${deg(lo)}–${deg(hi)}°`).join(", ");
}

/**
 * How many `ch` of room each number of a right-aligned column needs after it
 * so the decimal points line up (`gui/STYLE.md` § Numbers: "Numbers are
 * aligned on the decimal point"). The digits are the mono face's.
 */
export function pointPads(texts: readonly string[]): number[] {
  const tail = texts.map((t) => (t.includes(".") ? t.length - t.indexOf(".") : 0));
  const most = Math.max(0, ...tail);
  return texts.map((t, i) => (t ? most - tail[i] : 0));
}
