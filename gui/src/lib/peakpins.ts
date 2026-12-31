/**
 * The Peaks graph's windows as a person sets them (WP-2436, the maintainer's
 * design of 2026-12-30): pinned, stepped, clicked onto and removed.
 *
 * A pin names a reflection by its phase and hkl, so it follows the reflection
 * and not the angle. A declared peak has no hkl, and an angle where nothing is
 * calculated has no phase either, so those are named by where they stand. A pin
 * whose reflection the fit on screen does not calculate (its phase deleted, or
 * its angle outside the fitted range) keeps its window at the angle it last
 * stood at, and says so.
 *
 * Everything here is a pure function of the last fit's peaks (`Found`) and a
 * `PeakView`, which the frame holds, since the graph unmounts with its tab.
 */

import { choosePeaks, type Choosing, type Found, type Kept, type Peak, SHOWN } from "./peakwin";

/** A pinned reflection, declared peak or angle. */
export interface Pin {
  /** empty for an angle alone */
  phase: string;
  /** null for a declared peak and for an angle */
  hkl: number[] | null;
  /** the 2θ it last stood at */
  at: number;
}

/** A window the person removed. */
export interface Removed extends Pin {
  pinned: boolean;
  /** its place is still empty; false once a peak the person chose took it */
  empty: boolean;
}

/** What the person set, which outlives the graph's tab. */
export interface PeakView {
  choosing: Choosing;
  /** in the order they were pinned */
  pins: Pin[];
  removed: Removed[];
  /** the fit's phases, in order, when the pins were last looked up: a name that
   *  gave way to a new one in its place is a rename */
  phases: string[];
}

/** One window: a peak, or an angle no peak stands at. */
export interface Win extends Peak {
  /** what tells one window from another */
  key: string;
  /** nothing is calculated here in this fit */
  lost: boolean;
  /** an angle the person chose, whatever a fit puts there */
  angle: boolean;
}

/** The project's `ui` key that keeps the pins. */
export const UI_PINS = "peak_pins";

export const emptyView = (): PeakView => ({ choosing: "across", pins: [], removed: [], phases: [] });

/** An angle as a key and the project spell it: one rounding for both, or
 *  `pinsDiffer` would find a kept pin changed each time it is read. */
const spelt = (at: number) => at.toFixed(4);

const keyOf = (p: { phase: string; hkl: readonly number[] | null }, at: number) =>
  (p.hkl ? `${p.phase}|${p.hkl.join(" ")}` : `${p.phase}@${spelt(at)}`);

export const winOfPeak = (p: Peak): Win => ({ ...p, key: keyOf(p, p.center), lost: false, angle: false });

/** A pin's window in this fit. */
export function winOf(found: Found, pin: Pin): Win {
  const peak = found.locate(pin);
  if (peak) return winOfPeak(peak);
  const at = found.place(pin.at), key = keyOf(pin, pin.at);
  if (pin.phase) return { ...at, phase: pin.phase, hkl: pin.hkl, key, lost: true, angle: false };
  // an angle keeps its own window, and names the peak a later fit puts there
  const here = found.pick(pin.at, 0);
  return here ? { ...at, phase: here.phase, hkl: here.hkl, key, lost: false, angle: true }
    : { ...at, key, lost: true, angle: true };
}

/** A window as another fit of the same peaks has it: its angle stands, while the
 *  peak's width, height or name may have changed. */
export function refreshed(found: Found, w: Win): Win {
  const same = !w.lost && !w.angle && found.peaks.find((p) => keyOf(p, p.center) === w.key);
  return same ? winOfPeak(same) : winOf(found, pinOf(w));
}

/** The pin that names a window. */
export const pinOf = (w: Win): Pin => (w.angle ? { phase: "", hkl: null, at: w.center }
  : { phase: w.phase, hkl: w.hkl, at: w.center });

/** The keys of the pinned windows. */
export const pinnedKeys = (found: Found, view: PeakView) => new Set(view.pins.map((p) => winOf(found, p).key));

/** What the choice of the other windows works round. */
export function keptOf(found: Found, view: PeakView): Kept {
  const of = (list: readonly Pin[]) => list.map((p) => winOf(found, p));
  return { pinned: of(view.pins), emptied: of(view.removed.filter((r) => r.empty)),
           gone: of(view.removed.filter((r) => !r.empty)) };
}

const inOrder = (wins: Win[]) => wins.sort((a, b) => a.center - b.center);

/** The windows a fit, a choice in `Show` or a project opens on, in 2θ order. */
export function openWindows(found: Found, view: PeakView, range: readonly [number, number] | null): Win[] {
  if (!found.peaks.length) return [];
  const pinned = new Map(view.pins.map((p) => winOf(found, p)).map((w) => [w.key, w]));
  const rest = choosePeaks(found.peaks, view.choosing, range, SHOWN, keptOf(found, view));
  return inOrder([...pinned.values(), ...rest.map((i) => winOfPeak(found.peaks[i]))]);
}

/** The next peak up (`by` 1) or down (−1) from a window, past those already
 *  shown. Null at the end. */
export function nextPeak(found: Found, wins: readonly Win[], slot: number, by: number): Peak | null {
  const from = wins[slot].center;
  const next = found.peaks.filter((p) => (p.center - from) * by > 1e-9
    && !wins.some((w) => w.center === p.center || w.key === keyOf(p, p.center)));
  return next.length ? next[by > 0 ? 0 : next.length - 1] : null;
}

/** The windows and what the person set, after one of their acts. */
export interface Act {
  wins: Win[];
  view: PeakView;
  /** where the window the act was about stands now */
  slot: number;
}

const without = (found: Found, pins: readonly Pin[], key: string) => pins.filter((p) => winOf(found, p).key !== key);

/** Pin a window, or let it go. It keeps its place either way. */
export function togglePin(found: Found, wins: Win[], view: PeakView, slot: number): Act {
  const w = wins[slot], rest = without(found, view.pins, w.key);
  return { wins, slot, view: { ...view, pins: rest.length < view.pins.length ? rest : [...view.pins, pinOf(w)] } };
}

/** Put a peak in a window and pin it. The window keeps its place, so an arrow
 *  pressed again is still the same window's. A peak removed before is removed no
 *  longer, unless its own place is still empty. */
export function putAt(found: Found, wins: Win[], view: PeakView, slot: number, w: Win): Act {
  return { wins: wins.map((o, i) => (i === slot ? w : o)), slot,
           view: { ...view, pins: [...without(found, view.pins, wins[slot].key), pinOf(w)],
                   removed: view.removed.filter((r) => r.empty || winOf(found, r).key !== w.key) } };
}

/** Show a peak or an angle the person chose, pinned: in its own window where it
 *  has one, in the place of a removed one, or in the unpinned window nearest to
 *  it. Null where every window is pinned. A peak removed before and chosen again
 *  is removed no longer, so a later fit may show it once it is unpinned. */
export function take(found: Found, wins: Win[], view: PeakView, w: Win): Act | null {
  const pins = pinnedKeys(found, view), at = wins.findIndex((o) => o.key === w.key || o.center === w.center);
  if (at >= 0) return pins.has(wins[at].key) ? { wins, view, slot: at } : togglePin(found, wins, view, at);
  if (wins.length < SHOWN) {
    // a peak chosen again takes its own empty place, before another's
    const own = view.removed.some((r) => r.empty && winOf(found, r).key === w.key);
    const removed = without(found, view.removed, w.key) as Removed[];
    const last = own ? -1 : removed.map((r) => r.empty).lastIndexOf(true);
    const next = inOrder([...wins, w]);
    return { wins: next, slot: next.indexOf(w),
             view: { ...view, pins: [...view.pins, pinOf(w)],
                     removed: removed.map((r, i) => (i === last ? { ...r, empty: false } : r)) } };
  }
  const off = (i: number) => Math.abs(wins[i].center - w.center);
  const free = wins.map((_, i) => i).filter((i) => !pins.has(wins[i].key));
  return free.length ? putAt(found, wins, view, free.reduce((a, b) => (off(b) < off(a) ? b : a)), w) : null;
}

/** Remove a window. Nothing takes its place. */
export function remove(found: Found, wins: Win[], view: PeakView, slot: number): Act & { gone: Removed } {
  const w = wins[slot], pins = without(found, view.pins, w.key);
  const gone: Removed = { ...pinOf(w), pinned: pins.length < view.pins.length, empty: true };
  return { wins: wins.filter((_, i) => i !== slot), slot: Math.min(slot, wins.length - 2), gone,
           view: { ...view, pins, removed: [...without(found, view.removed, w.key) as Removed[], gone] } };
}

/** Remove the window again, where it is shown (⇧⌘Z). */
export function removeAgain(found: Found, wins: Win[], view: PeakView, gone: Removed): Act {
  const slot = wins.findIndex((w) => w.key === winOf(found, gone).key);
  return slot < 0 ? { wins, view, slot } : remove(found, wins, view, slot);
}

/** Bring a removed window back, pinned if it was. The windows chosen since
 *  stay, so there can be one more than six. */
export function bringBack(found: Found, wins: Win[], view: PeakView, gone: Removed): Act {
  const w = winOf(found, gone), here = wins.some((o) => o.key === w.key);
  const next = here ? wins : inOrder([...wins, w]);
  const { pinned, empty: _, ...pin } = gone;
  const pins = without(found, view.pins, w.key);
  return { wins: next, slot: next.findIndex((o) => o.key === w.key),
           view: { ...view, removed: without(found, view.removed, w.key) as Removed[],
                   pins: pinned ? [...pins, pin] : view.pins } };
}

/** Every pin let go. The windows stay as they are. */
export const unpinAll = (view: PeakView): PeakView => ({ ...view, pins: [] });

/** The pins let go together, back, with those made since. A fit may have
 *  closed one's window, and then the windows open afresh. */
export function pinBack(found: Found, wins: Win[], view: PeakView, pins: readonly Pin[],
                        range: readonly [number, number] | null): { wins: Win[]; view: PeakView } {
  const held = pinnedKeys(found, view);
  const next = { ...view, pins: [...pins.filter((p) => !held.has(winOf(found, p).key)), ...view.pins] };
  const all = pins.every((p) => wins.some((w) => w.key === winOf(found, p).key));
  return { view: next, wins: all ? wins : openWindows(found, next, range) };
}

/**
 * The view as this fit has it: each pin at the angle its reflection stands at
 * now, and under its phase's new name where that was changed. A name that gave
 * way in place is followed only where the new phase has the same reflection
 * inside the pin's window, so another phase put in its place is not taken for
 * it. The same object where nothing moved.
 */
export function follow(found: Found, view: PeakView): PeakView {
  if (!found.peaks.length) return view;
  const { phases } = found, was = view.phases;
  const renamed = new Map(was.length === phases.length
    ? was.map((old, i): [string, string] => [old, phases[i]])
      .filter(([old, now]) => old !== now && !phases.includes(old) && !was.includes(now)) : []);
  let moved = phases.length !== was.length || phases.some((p, i) => p !== was[i]);
  const on = <T extends Pin>(pin: T): T => {
    const now = renamed.get(pin.phase);
    let peak = found.locate(pin);
    if (!peak && now) {
      peak = found.locate({ ...pin, phase: now });
      if (peak && (pin.at < peak.lo || pin.at > peak.hi)) peak = null;
    }
    if (!peak || (peak.phase === pin.phase && peak.center === pin.at && !!pin.hkl === !!peak.hkl)) return pin;
    moved = true;
    return { ...pin, phase: peak.phase, hkl: peak.hkl, at: peak.center };
  };
  const pins = view.pins.map(on), removed = view.removed.map(on);
  return moved ? { ...view, pins, removed, phases: [...phases] } : view;
}

/** What the project keeps of the view, or null for nothing (`UI_PINS`). */
export function writePins(view: PeakView): { phases: string[]; pins: Pin[] } | null {
  return view.pins.length ? { phases: view.phases, pins: view.pins.map(({ phase, hkl, at }) =>
    ({ phase, hkl, at: Number(spelt(at)) })) } : null;
}

const isPin = (p: any): p is Pin => typeof p?.phase === "string" && Number.isFinite(p.at)
  && (p.hkl === null || (Array.isArray(p.hkl) && p.hkl.length > 0 && p.hkl.every(Number.isInteger)));

/** The kept pins as a view. What is not a pin is left out, so a value another
 *  build wrote never stops the graph. */
export function readPins(kept: unknown): PeakView {
  const { phases, pins } = (kept ?? {}) as { phases?: unknown; pins?: unknown };
  return { ...emptyView(),
           phases: Array.isArray(phases) ? phases.filter((p) => typeof p === "string") : [],
           pins: Array.isArray(pins) ? pins.filter(isPin).map(({ phase, hkl, at }) => ({ phase, hkl, at })) : [] };
}

/** Whether the project should be told: a pin was made, dropped or renamed, or
 *  one that only its angle names moved. A reflection's angle moves with every
 *  fit and names nothing, so it is not written each time. */
export function pinsDiffer(view: PeakView, kept: unknown): boolean {
  const facts = (v: PeakView) => JSON.stringify([v.pins.map((p) => keyOf(p, p.at)), v.pins.length ? v.phases : []]);
  return facts(view) !== facts(readPins(kept));
}
