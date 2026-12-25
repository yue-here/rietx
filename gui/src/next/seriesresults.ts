/**
 * The series workflow's Results step, as pure functions (WP-2243, task 4).
 *
 * Every number here is the record's, read and never recomputed (gui/CLAUDE.md
 * § Series): the largest walk gap is the first row of
 * `SeriesResult.direction_gaps` with a size, since the record sorts them
 * largest first, and the largest step is the first row of `SeriesResult.steps`
 * with a size, for the same reason. No verdict rides on either (round 12,
 * call 11): the step prints the size and stops.
 */
import { numText } from "../lib/numslot";
import type { DirectionGap, SeriesEntry, SeriesFailure, SeriesStep, Trace, Trajectory } from "../lib/series";

/** What the Results step reads off `GET /api/series/result`. */
export interface SeriesAnswer {
  entries: SeriesEntry[];
  /** the patterns with no entry because every attempt on them raised, in the
   *  first walk and in the second */
  failures?: SeriesFailure[];
  backFailures?: SeriesFailure[];
  /** the second walk's fits, where one ran */
  backEntries?: SeriesEntry[];
  trajectories: Trajectory[];
  steps: SeriesStep[] | null;
  gaps: DirectionGap[] | null;
  codes: SeriesCode[] | null;
  phaseNames: string[] | null;
  atomLabels: string[][] | null;
  /** every pattern on its own axis with the run's verdicts, a failed one
   *  included (`rietx.gui.series.trace`): what the strip under the graphs
   *  draws (task 8) */
  trace?: Trace | null;
  /** the run started from the First fit's models (task 9), so a cold first
   *  pattern started from that fit, not from the model */
  fromFirst?: boolean;
}

/** One row of `SeriesResult.code_counts`. */
export interface SeriesCode {
  code: string;
  path: string | null;
  count: number;
  n_patterns: number;
  level: string;
}

/** An agreement index in percent, as Rwp is beside it: the record keeps the
 *  fraction. A phase fraction arrives in percent already. */
function percent(t: Trajectory): Trajectory {
  if (!/^r_(bragg|f)\./.test(t.path)) return t;
  const by100 = (v: number | null) => (v == null ? v : v * 100);
  return { ...t, value: t.value.map(by100) as number[],
           backward: t.backward?.map(by100) ?? null,
           backward_only: t.backward_only?.map((p) => ({ ...p, value: p.value * 100 })) };
}

/** The answer route's payload, narrowed to what the step reads. */
export function answerOf(payload: any): SeriesAnswer {
  const r = payload?.result ?? {};
  return {
    entries: r.entries ?? [],
    failures: r.failures ?? [],
    backFailures: r.backward?.failures ?? [],
    backEntries: r.backward?.entries ?? [],
    trajectories: (payload?.trajectories ?? []).map(percent),
    steps: r.steps ?? null,
    gaps: r.direction_gaps ?? null,
    codes: r.code_counts ?? null,
    phaseNames: r.phase_names ?? null,
    atomLabels: r.atom_labels ?? null,
    trace: payload?.trace ?? null,
    fromFirst: !!payload?.first_fit,
  };
}

/** A group's heading: a phase by its name, an atom by its phase and label,
 *  anything else by its dot-path (the parameter table's headings). */
export function groupTitle(group: string, a: Pick<SeriesAnswer, "phaseNames" | "atomLabels">): string {
  const m = /^phases\.(\d+)(?:\.atoms\.(\w+))?$/.exec(group);
  if (!m) return group;
  const phase = a.phaseNames?.[Number(m[1])] ?? `phases.${m[1]}`;
  if (m[2] === undefined) return phase;
  // an answer saved before a path held the label counted its atoms (WP-2140)
  const label = /^\d+$/.test(m[2]) ? a.atomLabels?.[Number(m[1])]?.[Number(m[2])] ?? `atoms.${m[2]}` : m[2];
  return `${phase} ${label}`;
}

/** The group a trajectory's path sits under: an atom, a phase, or the
 *  path's first word (`instrument`, and the `qpa`/`r_bragg` metrics). */
export function groupOfPath(path: string): string {
  const m = /^phases\.\d+(?:\.atoms\.\w+)?/.exec(path);
  return m ? m[0] : path.split(".")[0];
}

/** What a path adds to its group's heading. */
export function leafOf(path: string): string {
  const group = groupOfPath(path);
  return path === group ? path : path.slice(group.length + 1);
}

/** A path as one line names it: its group's title and what it adds. */
export function pathName(path: string, a: Pick<SeriesAnswer, "phaseNames" | "atomLabels">): string {
  const { owner, rest } = nameParts(path, a);
  return owner ? `${owner} ${rest}` : rest;
}

/** The same name in two parts: the owner, which a narrow place may cut (a
 *  phase name has any length), and the rest, which says what the value is
 *  and is never cut. */
export function nameParts(path: string, a: Pick<SeriesAnswer, "phaseNames" | "atomLabels">):
    { owner: string; rest: string } {
  const group = groupOfPath(path);
  if (path === group) return { owner: "", rest: path };
  const atom = /^(phases\.\d+)\.atoms\.\w+$/.exec(group);
  if (!atom) return { owner: groupTitle(group, a), rest: leafOf(path) };
  const owner = groupTitle(atom[1], a);
  return { owner, rest: `${groupTitle(group, a).slice(owner.length + 1)} ${leafOf(path)}` };
}

/** A path in a column's width: its phase by number, counted from 1 as the
 *  Interactive step counts, since a phase name has any length (the
 *  maintainer, 2026-12-16). One phase alone needs no number. */
export function valueTag(path: string, a: Pick<SeriesAnswer, "phaseNames" | "atomLabels">): string {
  const m = /^phases\.(\d+)\./.exec(path);
  if (!m) {
    // a weight fraction's path holds the phase's name
    const k = path.startsWith("qpa.") ? a.phaseNames?.indexOf(path.slice(4)) ?? -1 : -1;
    return k >= 0 ? `phase ${k + 1} qpa` : pathName(path, a);
  }
  const { rest } = nameParts(path, a);
  return a.phaseNames?.length === 1 ? rest : `phase ${Number(m[1]) + 1} ${rest}`;
}

/** One value the step lists, with its value at one pattern. */
export interface ValueRow {
  /** the trajectory's path, or `rwp`/`gof` for the fit statistics */
  path: string;
  name: string;
  /** the patterns it has a point on, and the patterns in the series */
  count: number;
  n: number;
  /** its value at the selected pattern, as the table prints it; `""` where
   *  it has no point there */
  value: string;
}

export interface ValueGroup {
  /** the group's path prefix, unique where two titles may read alike */
  key: string;
  title: string;
  rows: ValueRow[];
}

/** The metric groups whose values are percentages, as "Rwp (%)" says. */
const PERCENT = new Set(["qpa", "r_bragg", "r_f"]);

/** The values the step lists: the fit statistics first, then every
 *  trajectory under its group, in the record's order. `at` is the selected
 *  pattern's series index. */
export function valueGroups(a: SeriesAnswer, at: number | null): ValueGroup[] {
  const n = a.entries.length;
  const entry = a.entries.find((e) => e.index === at) ?? null;
  const fitted = a.entries.filter((e) => e.statistics).length;
  const groups: ValueGroup[] = [{ key: "#fit", title: "Fit", rows: [
    { path: "rwp", name: "Rwp (%)", count: fitted, n,
      value: entry?.statistics ? (entry.statistics.rwp * 100).toFixed(2) : "" },
    { path: "gof", name: "GoF", count: fitted, n,
      value: entry?.statistics ? entry.statistics.gof.toFixed(2) : "" },
  ] }];
  const byGroup = new Map<string, ValueGroup>();
  for (const t of a.trajectories) {
    const key = groupOfPath(t.path);
    let g = byGroup.get(key);
    if (!g) {
      const unit = PERCENT.has(key) ? " (%)" : "";
      g = { key, title: groupTitle(key, a) + unit, rows: [] };
      byGroup.set(key, g);
      groups.push(g);
    }
    const k = entry ? t.labels.indexOf(entry.label) : -1;
    const v = k >= 0 ? t.value[k] : null;
    g.rows.push({
      path: t.path, name: leafOf(t.path), count: t.labels.length, n,
      value: v == null || !Number.isFinite(v) ? "" : numText(v, t.stderr[k], false),
    });
  }
  return groups;
}

/** The record's largest walk gap with a size, or null where none has one. */
export function largestGap(gaps: DirectionGap[] | null): DirectionGap | null {
  return gaps?.find((g) => g.gap_esd !== null) ?? null;
}

/** The largest walk gap with a size at one pattern, over every path, in
 *  combined esds: the Run step's walk-gap cell (Q1's ruling (b), 2026-12-01),
 *  with the path it is of (2026-12-16). Read off the record's rows, never
 *  recomputed; null where no path has a size there. */
export function gapAt(gaps: DirectionGap[] | null, index: number): DirectionGap | null {
  let top: DirectionGap | null = null;
  for (const g of gaps ?? []) {
    if (g.index !== index || g.gap_esd === null) continue;
    if (top === null || Math.abs(g.gap_esd) > Math.abs(top.gap_esd!)) top = g;
  }
  return top;
}

/** The record's steps that have a size, largest first as the record keeps them. */
export function sizedSteps(steps: SeriesStep[] | null): SeriesStep[] {
  return (steps ?? []).filter((s) => s.size_esd !== null);
}

/** A pattern's warnings: the diagnostics a fit raised at warning or error. */
export function warningsOf(entry: SeriesEntry | null | undefined) {
  return (entry?.diagnostics ?? []).filter((d) => d.level === "warning" || d.level === "error");
}

/** The record's failure for pattern `index` in a walk's list, or null: a
 *  pattern that failed is told from one a stopped run never reached. */
export const failureAt = (list: SeriesFailure[] | null | undefined, index: number | null) =>
  list?.find((f) => f.index === index) ?? null;

/** Why a pattern failed, in the exception's own words. `repr` wraps a message
 *  in its class (`ValueError('…')`); a sentence reads without the class, and
 *  anything else (`KeyError('phases')`) says nothing without it. */
export function failureText(f: SeriesFailure): string {
  const m = /^\w+\((['"])([\s\S]*)\1\)$/.exec(f.exception);
  if (!m || !/\s/.test(m[2])) return f.exception;
  return m[2].replace(/\\(['"\\n])/g, (_, c) => (c === "n" ? "\n" : c));
}

/** What pattern `index` says of its failures, where its warnings are: the
 *  first walk's, then the second's where it is another. */
export function failureLines(a: SeriesAnswer, index: number | null): string[] {
  const first = failureAt(a.failures, index), second = failureAt(a.backFailures, index);
  return [...(first ? [failureText(first)] : []),
          ...(second && second.exception !== first?.exception ? [`Second walk: ${failureText(second)}`] : [])];
}

/** `, 1 failed` after a count of patterns, or nothing. */
export const failedText = (failures: SeriesFailure[] | null | undefined) =>
  (failures?.length ? `, ${failures.length} failed` : "");

/** The series' warnings, in the record's order: every code that is not info,
 *  counted over the patterns. */
export function seriesWarnings(codes: SeriesCode[] | null): SeriesCode[] {
  return (codes ?? []).filter((c) => c.level !== "info");
}

/** How many patterns a code fired on, as a line says it. */
export const countText = (c: SeriesCode) =>
  (c.count === c.n_patterns ? "every pattern" : `${c.count} of ${c.n_patterns}`);
