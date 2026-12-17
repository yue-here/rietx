/**
 * The window's undo (WP-2214 rows 117 and 236; `gui/STYLE.md` interaction
 * rule 10, every edit can be undone). ⌘Z and ⇧⌘Z walk one history in the
 * order the edits were made, whichever panel made them, as one document's
 * undo does in any editor.
 *
 * A step belongs to one of two kinds of owner:
 *
 * - a **state** owner hands its state over after each change, and the history
 *   keeps the state before and after each step: the Parameters panel's and the
 *   sliders' pending edits, through the drafts the recovery copy already reads
 *   (WP-2209), and the Pattern graph's fitted range and excluded regions;
 * - a **stack** owner keeps its own stack, and the history keeps only whose
 *   turn each step is: the Plan tab's, and the peak list's on the server
 *   (WP-2240).
 *
 * Changes to one owner's same keys within `mergeMs` of each other are one
 * step, so a slider's drag or a value retyped is undone in one go. Changes
 * made together (the action bar's Revert across panels) are one step when the
 * caller says so with `join`.
 *
 * Past the pending edits, ⌘Z reaches the history nodes (the maintainer's
 * ruling (c) of 2026-12-17). Each move of the head is a step of the `HEAD`
 * owner, in the order it was made, and taking it back is a checkout of the
 * node the head left. Only a chain of applied edits is taken back
 * (`EDIT_KINDS`); a run, a merge or a move made in History is a stop
 * (`headStep`). Once this list holds no step, ⌘Z walks the tree from the
 * head the same way (`stepBack`), so an edit applied before the page loaded
 * is reached too. Every node stays in the history: a step back is a checkout.
 */

/** The owner of a head move: its states are node ids. */
export const HEAD = "head";

/** The node kinds an applied edit makes, each one verb's node (`NodeKind` in
 *  `schemas/history.py`). A `stage` is a run; a `merge` and the `root` are
 *  neither, so ⌘Z stops at all three. */
export const EDIT_KINDS: ReadonlySet<string> = new Set([
  "set_vary", "set_value", "set_tie", "set_variable", "set_hold", "edit_model",
]);

/** The two facts of a history node ⌘Z reads (`GET /api/history`'s nodes). */
export interface NodeFacts {
  id: string;
  kind: string;
  parents: string[];
}

/** Where ⌘Z goes from the head: the node to check out, or why it stops. */
export type NodeStep =
  | { to: string }
  | { stop: "run" | "merge" }
  | null;

/** ⌘Z on the tree, from `head`: an applied edit is taken back to its parent;
 *  a run and a merge stop it; the root has nothing behind it. */
export function stepBack(nodes: readonly NodeFacts[], head: string): NodeStep {
  const node = nodes.find((n) => n.id === head);
  if (!node || node.kind === "root" || !node.parents.length) return null;
  if (node.kind === "stage") return { stop: "run" };
  if (node.kind === "merge") return { stop: "merge" };
  return EDIT_KINDS.has(node.kind) ? { to: node.parents[0] } : null;
}

/** Whether a recorded head move from `before` to `after` is applied edits
 *  only, each the child of the one before: then ⌘Z checks `before` out. A
 *  run on the way, or a move that is no such chain (History's Make current,
 *  a branch, the report's Undo), is not taken back by this step. */
export function editChain(nodes: readonly NodeFacts[], before: string, after: string): boolean {
  const byId = new Map(nodes.map((n) => [n.id, n]));
  let at = byId.get(after);
  for (let hops = 0; at && hops < nodes.length; hops++) {
    if (!EDIT_KINDS.has(at.kind) || at.parents.length !== 1) return false;
    if (at.parents[0] === before) return true;
    at = byId.get(at.parents[0]);
  }
  return false;
}

/** The status bar's sentence at a stop: one clause, pointing to History. */
export function stopText(stop: "run" | "merge"): string {
  return stop === "run" ? "Use History to undo past a refinement run."
    : "Use History to undo past a merge.";
}

/** A state to put back, or a stack owner's turn (no `state`). */
export interface Turn {
  owner: string;
  state?: unknown;
}

interface Entry {
  owner: string;
  before?: string;
  after?: string;
}

/** The keys whose values differ between two states, as one comparable string:
 *  a state's top-level keys, one level down where a value is an object (a
 *  draft's maps). */
export function changedKeys(before: string, after: string): string {
  const flat = (text: string): Map<string, string> => {
    const out = new Map<string, string>();
    const value = JSON.parse(text);
    if (value === null) return out;
    if (typeof value !== "object") return out.set("", text);
    for (const [k, v] of Object.entries(value)) {
      if (v !== null && typeof v === "object" && !Array.isArray(v)) {
        for (const [k2, v2] of Object.entries(v)) out.set(`${k}/${k2}`, JSON.stringify(v2));
      } else {
        out.set(k, JSON.stringify(v));
      }
    }
    return out;
  };
  const a = flat(before), b = flat(after);
  const keys = new Set([...a.keys(), ...b.keys()]);
  return [...keys].filter((k) => a.get(k) !== b.get(k)).sort().join("\n");
}

export class WindowUndo {
  private past: Entry[][] = [];
  private future: Entry[][] = [];
  /** each state owner's state as last seen */
  private now = new Map<string, string>();
  private last = { owner: "", keys: "", at: -Infinity };

  constructor(private readonly mergeMs = 1000) {}

  /** A state owner's state as it stands. The first sight of an owner is its
   *  baseline. True when a change was recorded. */
  observe(owner: string, state: unknown, at: number, join = false): boolean {
    const next = JSON.stringify(state ?? null);
    const prev = this.now.get(owner);
    this.now.set(owner, next);
    if (prev === undefined || prev === next) return false;
    this.record(owner, prev, next, at, join);
    return true;
  }

  /** A change a state owner made, with the states either side of it, for an
   *  owner whose state is not watched (a verb's patch). */
  change(owner: string, before: unknown, after: unknown, at: number, join = false): void {
    const prev = JSON.stringify(before ?? null), next = JSON.stringify(after ?? null);
    if (prev !== next) this.record(owner, prev, next, at, join);
  }

  private record(owner: string, before: string, after: string, at: number, join: boolean) {
    const keys = changedKeys(before, after);
    const top = this.past[this.past.length - 1];
    const same = this.last.owner === owner && this.last.keys === keys && at - this.last.at < this.mergeMs;
    if (!join && same && top?.length === 1 && top[0].owner === owner && top[0].after === before) {
      top[0].after = after;
      this.future = [];
    } else {
      this.push({ owner, before, after }, join);
    }
    this.last = { owner, keys, at };
  }

  /** A stack owner made an edit on its own stack. */
  edited(owner: string, join = false): void {
    this.push({ owner }, join);
    this.last = { owner: "", keys: "", at: -Infinity };
  }

  private push(entry: Entry, join: boolean) {
    const top = this.past[this.past.length - 1];
    if (join && top) top.push(entry);
    else this.past.push([entry]);
    this.future = [];
  }

  /** The head moved from `before` to `after`, by anything but this history's
   *  own step: one step, never merged with another. */
  moved(before: string, after: string): void {
    this.push({ owner: HEAD, before: JSON.stringify(before), after: JSON.stringify(after) }, false);
    this.last = { owner: "", keys: "", at: -Infinity };
  }

  /** ⌘Z took the head back from `after` to `before` by walking the tree,
   *  past every step this history holds: ⇧⌘Z brings it forward again. */
  walked(before: string, after: string): void {
    this.future.push([{ owner: HEAD, before: JSON.stringify(before), after: JSON.stringify(after) }]);
    this.last = { owner: "", keys: "", at: -Infinity };
  }

  /** The head step just taken back was not a chain of applied edits (a run,
   *  a move made in History): drop it, and every step older than it, which
   *  ⌘Z can reach only across it. */
  forgetBehind(): void {
    this.future.pop();
    this.past = [];
    this.last = { owner: "", keys: "", at: -Infinity };
  }

  /** Take `state` as the owner's baseline and drop its steps: its edits were
   *  applied and are history nodes now, or another project opened. */
  reset(owner: string, state?: unknown): void {
    if (state === undefined) this.now.delete(owner);
    else this.now.set(owner, JSON.stringify(state ?? null));
    const keep = (steps: Entry[][]) => steps
      .map((step) => step.filter((e) => e.owner !== owner)).filter((step) => step.length);
    this.past = keep(this.past);
    this.future = keep(this.future);
    this.last = { owner: "", keys: "", at: -Infinity };
  }

  /** Take `state` as what a state owner now holds, recording nothing: the
   *  owner put a step back and kept less of it than the step held (a pending
   *  edit on a path the rows no longer have), so the difference is not a new
   *  edit, and redo stays. */
  settle(owner: string, state: unknown): void {
    if (this.now.has(owner)) this.now.set(owner, JSON.stringify(state ?? null));
  }

  /** Drop the latest step of a stack owner, which the owner took back by
   *  itself (an Esc right after a drag, `gui/STYLE.md` interaction rule 2). */
  dropLatest(owner: string): void {
    for (let i = this.past.length - 1; i >= 0; i--) {
      const at = this.past[i].findIndex((e) => e.owner === owner && e.before === undefined);
      if (at < 0) continue;
      this.past[i].splice(at, 1);
      if (!this.past[i].length) this.past.splice(i, 1);
      return;
    }
  }

  /** Whether a step can be taken back now: `can` says whether an owner can
   *  act, in the direction asked. */
  canUndo(can: (owner: string) => boolean): boolean {
    return this.past.some((step) => step.every((e) => can(e.owner)));
  }

  canRedo(can: (owner: string) => boolean): boolean {
    return this.future.some((step) => step.every((e) => can(e.owner)));
  }

  /** The latest step every owner of which can act now, taken off the history:
   *  each state owner's state before it, and each stack owner's turn. A step
   *  whose owner cannot act now (the peak list while its workflow is down)
   *  keeps its place. */
  undo(can: (owner: string) => boolean): Turn[] | null {
    return this.travel(this.past, this.future, can, "before");
  }

  redo(can: (owner: string) => boolean): Turn[] | null {
    return this.travel(this.future, this.past, can, "after");
  }

  private travel(from: Entry[][], to: Entry[][], can: (owner: string) => boolean,
                 side: "before" | "after"): Turn[] | null {
    for (let i = from.length - 1; i >= 0; i--) {
      const step = from[i];
      if (!step.every((e) => can(e.owner))) continue;
      from.splice(i, 1);
      to.push(step);
      this.last = { owner: "", keys: "", at: -Infinity };
      // a step joined across owners is put back last first
      return [...step].reverse().map((e) => {
        // a head step carries both nodes: which one to check out depends on
        // where the head stands when the step is taken
        if (e.owner === HEAD) {
          return { owner: HEAD, state: { before: JSON.parse(e.before!), after: JSON.parse(e.after!) } };
        }
        const text = e[side];
        if (text === undefined) return { owner: e.owner };
        if (this.now.has(e.owner)) this.now.set(e.owner, text);
        return { owner: e.owner, state: JSON.parse(text) };
      });
    }
    return null;
  }
}
