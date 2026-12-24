/**
 * The Graph view of the History tab (WP-2417): one row for each Timeline row,
 * and the lines that show what came from what.
 *
 * The maintainer's concern of 2026-12-23 is that "with lots of backtracking,
 * the graph mode becomes unwieldy". Two things keep it small.
 *
 * - **A row is a turn, never a step**: a plan's run, a stretch of edits or an
 *   offer has one dot (`src/rietx/gui/agent.py:turns`).
 * - **A try stands under the row it started from**, a lane to its right, where
 *   a git graph would put it in order of time. A lane is then held only while
 *   its own try is drawn, so the lanes are as many as tries are nested, however
 *   often the person came back.
 *
 * What is drawn whole is the way to the current fit, and every branch that
 * holds an offer waiting for an answer or a note or a name of the person's. The
 * other branches from one row are one folded row under it. VisTrails keeps
 * branch points, ends and named versions and folds the runs between them; the
 * survey is `docs/practice.md`.
 */
import { laneColor } from "../lib/history";
import type { Note, Row, Turn } from "./agent";
import { LANE_PX, roundedPolyline, rwpText, TURN_PX, type HistoryNode } from "./history";

/** The tries from one row that lead to nothing drawn. */
export interface Fold {
  /** the turn they start from */
  at: string;
  /** every turn in it, in the order drawn when open */
  turns: string[];
  /** its fits and offers, with the agent's fits that were not offered */
  tries: number;
  steps: number;
  /** the lowest Rwp a step of it reached */
  rwp: number | null;
  open: boolean;
}

/** What sits under a row: written, or done by the agent, after it and before
 *  the next step. Neither made a step, so neither has a dot. */
export interface Sitting {
  notes: Note[];
  rows: Row[];
}

export type GraphRow =
  | { key: string; lane: number; turn: Turn; sits: Sitting; from: string }
  | { key: string; lane: number; fold: Fold };

export interface Link {
  /** rows, by index */
  from: number;
  to: number;
  fromLane: number;
  toLane: number;
  /** the second parent of a merge */
  merge: boolean;
}

export interface Graph {
  rows: GraphRow[];
  links: Link[];
  lanes: number;
  /** every fold, open or not, by the turn it is at */
  folds: Fold[];
}

export interface GraphInput {
  nodes: readonly HistoryNode[];
  turns: readonly Turn[];
  notes: readonly Note[];
  rows: readonly Row[];
  head: string | null;
  /** the offers that can be answered, by their last step */
  waiting: ReadonlySet<string>;
  /** the folds the person has open */
  opened: ReadonlySet<string>;
}

/** The person's own words on a step: a name, or a note. An edit's `label` is
 *  the window's, and an offer's is its reason, so a label counts only on a fit
 *  or where the window marked who wrote it. */
export function isNoted(node: HistoryNode, offered: boolean): boolean {
  return !!node.tags?.length
    || (!!node.label && (node.notes?.noted_by === "person" || (node.kind === "stage" && !offered)));
}

/** Which turn each step is in, and the step each turn went on from. */
export function parentage(nodes: readonly HistoryNode[], turns: readonly Turn[]) {
  const byId = new Map(nodes.map((n) => [n.id, n]));
  const turnOf = new Map<string, Turn>();
  for (const t of turns) for (const id of t.nodes) turnOf.set(id, t);
  const from = (t: Turn): string | null => byId.get(t.nodes[0])?.parents[0] ?? null;
  return { byId, turnOf, from };
}

/** The step a row started from, where the row above does not end at it: a
 *  person came back to it. "" otherwise. */
export function cameBackTo(t: Turn, above: Turn | null, from: string | null): string {
  return from && above?.tip !== from ? from : "";
}

export function graph(input: GraphInput): Graph {
  const { nodes, turns, notes, rows: desk, head, waiting, opened } = input;
  const { byId, turnOf, from } = parentage(nodes, turns);
  const byTurn = new Map(turns.map((t) => [t.id, t]));
  const kids = new Map<string, Turn[]>(turns.map((t) => [t.id, []]));
  const parent = new Map<string, string>();
  /** a merge's other parents: [the parent's turn, the merge's] */
  const merges: Array<[string, string]> = [];
  for (const t of turns) {
    const up = turnOf.get(from(t) ?? "");
    if (up) {
      parent.set(t.id, up.id);
      kids.get(up.id)!.push(t);
    }
    for (const id of t.nodes)
      for (const p of byId.get(id)?.parents.slice(1) ?? []) {
        const other = turnOf.get(p);
        if (other && other !== t) merges.push([other.id, t.id]);
      }
  }

  const sits = new Map<string, Sitting>(turns.map((t) => [t.id, { notes: [], rows: [] }]));
  const under = (after: number) =>
    sits.get(turnOf.get(nodes[Math.min(Math.max(after, 1), nodes.length) - 1]?.id ?? "")?.id ?? "");
  for (const n of notes) under(n.after)?.notes.push(n);
  for (const r of desk) under(r.after)?.rows.push(r);

  // the way to a step, through every parent of a merge
  const kept = new Set<string>();
  const keep = (id: string | undefined) => {
    const todo = id ? [id] : [];
    while (todo.length) {
      const at = todo.pop()!;
      if (kept.has(at)) continue;
      kept.add(at);
      const up = parent.get(at);
      if (up) todo.push(up);
      for (const [other, t] of merges) if (t === at) todo.push(other);
    }
  };
  const here = turnOf.get(head ?? "")?.id;
  keep(here);
  const line = new Set(kept);
  for (const t of turns)
    if (waiting.has(t.tip) || sits.get(t.id)!.notes.length
        || t.nodes.some((id) => isNoted(byId.get(id)!, t.kind === "proposal"))) keep(t.id);
  // such a branch stays open to its end; what follows the current fit does not
  for (const t of turns) {
    const up = parent.get(t.id);
    if (up && !kept.has(t.id) && kept.has(up) && !line.has(up)
        && !kids.get(up)!.some((k) => kept.has(k.id))) kept.add(t.id);
  }

  const out: GraphRow[] = [], links: Link[] = [], folds: Fold[] = [];
  const at = new Map<string, number>();
  let lanes = 1;
  const place = (row: GraphRow, up: string | null, upLane: number) => {
    lanes = Math.max(lanes, row.lane + 1);
    out.push(row);
    const to = out.length - 1;
    if (up !== null) links.push({ from: at.get(up)!, to, fromLane: upLane, toLane: row.lane, merge: false });
    return to;
  };

  /** Everything after a turn, itself first. */
  const subtree = (t: Turn): Turn[] => {
    const all: Turn[] = [], todo = [t];
    while (todo.length) {
      const x = todo.pop()!;
      all.push(x);
      todo.push(...[...kids.get(x.id)!].reverse());
    }
    return all;
  };

  const draw = (start: Turn, startLane: number, up: string | null, upLane: number, whole: boolean) => {
    // a branch goes on down its own lane in this loop, so a long history does
    // not go deep in calls
    let t: Turn | undefined = start, before = up, beforeLane = upLane;
    while (t) {
      const turn: Turn = t, below = kids.get(turn.id)!;
      const step = from(turn);
      at.set(turn.id, place({ key: `t${turn.id}`, lane: startLane, turn, sits: sits.get(turn.id)!,
                              // the line ends at the row, so a step inside it is named
                              from: step && turnOf.get(step)!.tip !== step ? step : "" }, before, beforeLane));
      const shown = whole ? below : below.filter((k) => kept.has(k.id));
      const hidden = whole ? [] : below.filter((k) => !kept.has(k.id));
      // the current fit's line keeps its lane, and any other branch its first try
      const next = line.has(turn.id) ? shown.find((k) => line.has(k.id) && parent.get(k.id) === turn.id) : shown[0];
      // the tries from one row stand in the order they were made, a fold at its first
      const tries: Array<[Turn, () => void]> = shown.filter((k) => k !== next)
        .map((k) => [k, () => draw(k, startLane + 1, turn.id, startLane, whole)]);
      const all = hidden.flatMap(subtree);
      const [n, m] = [all.length, all.reduce((sum, x) => sum + sits.get(x.id)!.rows.length, 0)];
      if (n + m > 1) {
        const found = all.flatMap((x) => x.nodes).map((id) => byId.get(id)?.rwp).filter((r): r is number => r != null);
        const fold: Fold = {
          at: turn.id, turns: all.map((x) => x.id), steps: all.reduce((sum, x) => sum + x.nodes.length, 0),
          tries: all.filter((x) => x.kind !== "edits").length + m,
          rwp: found.length ? Math.min(...found) : null, open: opened.has(turn.id),
        };
        tries.push([hidden[0], () => {
          folds.push(fold);
          place({ key: `f${turn.id}`, lane: startLane + 1, fold }, turn.id, startLane);
          if (fold.open) for (const k of hidden) draw(k, startLane + 1, turn.id, startLane, true);
          else for (const x of all) at.set(x.id, out.length - 1);
        }]);
      } else for (const k of hidden) tries.push([k, () => draw(k, startLane + 1, turn.id, startLane, true)]);
      for (const [, go] of tries.sort(([a], [b]) => turns.indexOf(a) - turns.indexOf(b))) go();
      [before, beforeLane, t] = [turn.id, startLane, next];
    }
  };
  for (const t of turns) if (!parent.has(t.id)) draw(t, 0, null, 0, false);

  // a merge's other parent, down a lane of its own past everything drawn
  const drawn = lanes;
  for (const [other, t] of merges) {
    const [a, b] = [at.get(other)!, at.get(t)!];
    if (a === b) continue;
    lanes = drawn + 1;
    links.push({ from: a, to: b, fromLane: out[a].lane, toLane: out[b].lane, merge: true });
  }
  return { rows: out, links, lanes, folds };
}

const count = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

/** What a folded row says: how much it holds, where it starts and the lowest
 *  Rwp in it. "Other" is than the line it hangs from. */
export function foldText(f: Fold): string {
  const what = f.tries ? count(f.tries, "other try", "other tries") : count(f.steps, "other edit", "other edits");
  return [`${what} from here`, f.tries ? count(f.steps, "step", "steps") : "",
          f.rwp === null ? "" : `lowest Rwp ${rwpText(f.rwp)}`].filter(Boolean).join(", ");
}

/** The folds to open so that `turns` stay on screen. */
export function foldsHolding(folds: readonly Fold[], turns: Iterable<string>): string[] {
  const wanted = new Set(turns);
  return folds.filter((f) => !f.open && f.turns.some((id) => wanted.has(id))).map((f) => f.at);
}

// -- the drawing --------------------------------------------------------------

export const laneX = (lane: number, width = LANE_PX) => width / 2 + lane * width;

export interface Rail {
  key: string;
  d: string;
  color: string;
  merge: boolean;
}

/** The lines as paths, `y` giving each row's middle. A row's line runs down
 *  its lane to the last row that started from it, and each of those turns off
 *  it into its own lane. */
export function rails(g: Graph, y: (row: number) => number, width = LANE_PX): Rail[] {
  const X = (lane: number) => laneX(lane, width);
  const out: Rail[] = [];
  const stems = new Map<number, Link[]>();
  for (const l of g.links) if (!l.merge) stems.set(l.from, [...(stems.get(l.from) ?? []), l]);
  for (const [from, links] of stems) {
    const last = Math.max(...links.map((l) => l.to)), { fromLane: lane } = links[0];
    const straight = links.some((l) => l.to === last && l.toLane === lane);
    const x = X(lane), end = straight ? y(last) : y(last) - TURN_PX;
    out.push({ key: `s${g.rows[from].key}`, d: `M${x} ${y(from)} L${x} ${end}`, color: laneColor(lane), merge: false });
    for (const l of links) {
      if (l.toLane === lane) continue;
      const to = y(l.to);
      out.push({ key: `b${g.rows[l.to].key}`, color: laneColor(l.toLane), merge: false,
                 d: roundedPolyline([[x, to - TURN_PX], [x, to], [X(l.toLane), to]], TURN_PX) });
    }
  }
  for (const l of g.links) {
    if (!l.merge) continue;
    const x = X(g.lanes - 1);
    out.push({ key: `m${g.rows[l.from].key}-${g.rows[l.to].key}`, color: laneColor(l.fromLane), merge: true,
               d: roundedPolyline([[X(l.fromLane), y(l.from)], [x, y(l.from)], [x, y(l.to)], [X(l.toLane), y(l.to)]],
                                  TURN_PX) });
  }
  return out;
}
