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
 * ruling (b) of 2026-12-17, which replaced (c) the same day). Each move of
 * the head is a step of the `HEAD` owner, in the order it was made, and
 * taking it back is a checkout of the node the head left. An Apply, a run, a
 * merge and an adopted cell are each one step (`forward`). A move made in
 * History is not taken back (`moved`'s `jump`): ⌘Z steps back from where it
 * left the head. Once this list holds no step, ⌘Z walks the tree from the
 * head (`stepBack`), one node at a time, so a node made before the page
 * loaded is reached too. At a merge it takes the first parent, the head the
 * merge was made on, as git's `HEAD^` does. Every node stays in the history:
 * a step back is a checkout.
 */

/** The owner of a head move: its states are node ids. */
export const HEAD = "head";

/** The two facts of a history node ⌘Z reads (`GET /api/history`'s nodes). */
export interface NodeFacts {
  id: string;
  kind: string;
  parents: string[];
}

/** ⌘Z on the tree, from `head`: the node's first parent, which for a merge
 *  is the head it was made on (`Refinement.merge` records `[ours, theirs]`).
 *  The root, or a node the tree does not hold, has nothing behind it. */
export function stepBack(nodes: readonly NodeFacts[], head: string): string | null {
  const node = nodes.find((n) => n.id === head);
  return node?.parents[0] ?? null;
}

/** Whether `after` lies ahead of `before` along first parents: the head
 *  moved by making nodes (an Apply, a run, a merge), so ⌘Z checks `before`
 *  out. A move to a node elsewhere in the tree (a branch, the report's Undo)
 *  is not such a move. */
export function forward(nodes: readonly NodeFacts[], before: string, after: string): boolean {
  const byId = new Map(nodes.map((n) => [n.id, n]));
  let at = byId.get(after);
  for (let hops = 0; at && hops < nodes.length; hops++) {
    const parent = at.parents[0];
    if (parent === undefined) return false;
    if (parent === before) return true;
    at = byId.get(parent);
  }
  return false;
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
  /** a head move made in History */
  jump?: true;
  /** the edits an Apply left pending, and the Apply's own node, whose head
   *  move is still to be reported */
  over?: string;
  /** a change of a view alone (`aside`), which belongs to no node */
  view?: true;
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
   *  own step: one step, never merged with another. `jump` marks a move made
   *  in History, which ⌘Z does not take back. */
  moved(before: string, after: string, jump = false): void {
    const entry: Entry = { owner: HEAD, before: JSON.stringify(before), after: JSON.stringify(after) };
    if (jump) entry.jump = true;
    // the Apply's own node reported after the edits it left pending were
    // recorded goes under them, since a pending edit is taken back first
    const over: Entry[][] = [];
    while (!jump && this.past.at(-1)?.[0].over) over.unshift(this.past.pop()!);
    this.push(entry, false);
    this.past.push(...over);
    // a move past the Apply's node, or one that jumps, ends the wait for it
    for (const [e] of this.past) if (jump || e.over === entry.after) delete e.over;
    this.last = { owner: "", keys: "", at: -Infinity };
  }

  /** The latest step, a head move to `after`, was made in History: mark it a
   *  jump. The run frame can report History's checkout before History says
   *  it made it, so `moved` has already recorded the move unmarked. */
  markJump(after: string): void {
    const top = this.past.filter((step) => !step[0].over).at(-1);
    if (top?.length === 1 && top[0].owner === HEAD && top[0].after === JSON.stringify(after)) {
      top[0].jump = true;
    }
  }

  /** ⌘Z took the head back from `after` to `before` by walking the tree,
   *  past every step this history holds: ⇧⌘Z brings it forward again. */
  walked(before: string, after: string): void {
    this.future.push([{ owner: HEAD, before: JSON.stringify(before), after: JSON.stringify(after) }]);
    this.last = { owner: "", keys: "", at: -Infinity };
  }

  /** The head step just taken back was a move made in History, or a move
   *  elsewhere in the tree: drop it, and every step older than it, which
   *  belong to where the head was before it. A view's step belongs to no
   *  node, and stays. */
  forgetBehind(): void {
    this.future.pop();
    this.past = this.past.filter((step) => step.every((e) => e.view));
    this.last = { owner: "", keys: "", at: -Infinity };
  }

  /** A view's own change, such as a window removed from the Peaks graph
   *  (WP-2436): a step in the order made, that leaves every other owner's
   *  steps to take forward where they are. The view changes no model, so a
   *  model edit ⌘Z took back can still come forward after it. */
  aside(owner: string, before: unknown, after: unknown): void {
    this.future = this.future.filter((step) => step.every((e) => e.owner !== owner));
    this.past.push([{ owner, before: JSON.stringify(before), after: JSON.stringify(after), view: true }]);
    this.last = { owner: "", keys: "", at: -Infinity };
  }

  /** Take back the owner's latest `aside` whatever came after it, for a toast's
   *  Undo, which names the change it takes back. */
  takeAside(owner: string): Turn | null {
    const at = this.past.map((step) => !!step[0].view && step[0].owner === owner).lastIndexOf(true);
    if (at < 0) return null;
    const [step] = this.past.splice(at, 1);
    this.future.push(step);
    return { owner, state: JSON.parse(step[0].before!) };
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

  /** An Apply took the owner's edits and `state` is what it left pending, made
   *  while it was on its way: one step, whatever the steps before it were.
   *  `node` is the head the Apply made, where that move is not recorded yet. */
  applied(owner: string, state: unknown, at: number, node: string | null = null): void {
    this.reset(owner, null);
    if (state == null) return;
    this.now.set(owner, JSON.stringify(state));
    this.record(owner, "null", JSON.stringify(state), at, false);
    if (node) this.past[this.past.length - 1][0].over = JSON.stringify(node);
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
          const state = { before: JSON.parse(e.before!), after: JSON.parse(e.after!) };
          return { owner: HEAD, state: e.jump ? { ...state, jump: true } : state };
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
