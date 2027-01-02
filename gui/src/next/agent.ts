/** The words and the order of the agent panel's one list (WP-2392, WP-2398). */

import { METHOD_WORDS, type PhaseMethod } from "../lib/method";
import { phasesNamed } from "../lib/paramtree";
import { isBehind, LEFT, rwpText, stepName, type HistoryNode } from "./history";

export type AgentMode = "approval" | "auto";

/** What the person has on screen (`rietx.gui.View`, WP-2401). */
export interface OnScreen {
  graph: string | null;
  /** the zoom, null at full scale and on a graph with none */
  two_theta: [number, number] | null;
  /** the dot-paths selected */
  selected: string[];
  /** the selected picked peak's 2θ */
  selected_peak: number | null;
  /** the series' pattern drawn, null for the project's own */
  pattern_label: string | null;
}

/** What an agent reads of it, as the server answers each report: less what the
 *  person withholds. A field named in `withheld` is null, or for `selected`
 *  holds what they chose since. */
export interface Seen extends Omit<OnScreen, "selected"> {
  selected: string[] | null;
  withheld: string[];
  turned_off: boolean;
}

/** A thing selected in a panel: its dot-path, and its name on screen. */
export interface Picked {
  path: string;
  words: string;
}

/** One row for a stretch of the history (`rietx.gui.agent.turns`). */
export interface Turn {
  id: string;
  /** the last of `nodes`, which an answer is about */
  tip: string;
  nodes: string[];
  kind: "start" | "edits" | "fit" | "proposal";
  who: "person" | "agent" | null;
  /** its first step's place in the history */
  index: number;
  n_stages: number;
  rwp_before: number | null;
  rwp_after: number | null;
  freed: number;
  held: number;
  /** holds in force before it and not after */
  released: string[];
  /** it is on the way to the step the person stands at */
  current: boolean;
  title?: string | null;
  why?: string;
  /** name → the person's value and the proposal's */
  settings?: Record<string, [unknown, unknown]>;
  /** phase → how it is fitted after, for each phase whose method it changes */
  methods?: Record<string, PhaseMethod["method"]>;
  n_phases?: number;
  answer?: string | null;
  reason?: string | null;
}

/** A note of the person's. `after` is how many steps there were, and `seq`
 *  its place among the notes and the agent's rows. */
export interface Note {
  id: number;
  seq: number;
  after: number;
  text: string;
  two_theta: [number, number] | null;
  read: boolean;
}

/** Work of the agent's that added no step. */
export interface Row {
  id: number;
  seq: number;
  after: number;
  kind: "no_proposal" | "fit";
  /** what closed the try, or what the agent called its work as the fit ended */
  title?: string | null;
  state?: string;
  stopped?: boolean;
  rwp?: number | null;
}

export interface Doing {
  state: "working" | "read" | "waiting" | "away";
  title: string | null;
  /** under `read`, what it was given: an answer is Accept, Decline, Go back or Stop */
  heard?: "note" | "answer" | "both";
  /** when the window was last told of it, in seconds since 1970; 0 before
   *  that. The page counts its age, since a row carrying a clock could never
   *  be told it has not changed (WP-1427). */
  since?: number;
}

const HEARD = { note: "your note", answer: "your answer", both: "your note and answer" };

/** The proposal the window has something to say about, wherever the person is. */
export interface Notice {
  state: "waiting" | "current";
  node: string;
  title: string | null;
  why: string;
}

export interface Agent {
  mode: AgentMode;
  notice: Notice | null;
  /** the proposals that can be answered */
  waiting: string[];
  /** why auto did not take one of them: a key of the server's `WAITING` */
  held: Record<string, string>;
  /** the proposal the person's fit stands at, and the step to go back to */
  taken: { node: string; from: string; why: string;
           /** the calls that keep the settings a plain `checkout` would change */
           kept?: string[] } | null;
  attached: boolean;
  agent: Doing;
  notes: Note[];
  rows: Row[];
}

/** The fit running in the agent's copy (`GET /api/agent/live`). */
export interface Live {
  id: string;
  stage: string | null;
  index?: number | null;
  n_stages: number | null;
  stopping: boolean;
  written: number | null;
  drawn_rwp?: number;
  /** its 2θ range, where that is less than the fit on screen covers */
  range?: [number, number] | null;
  curve?: { two_theta: number[]; y_calc: number[]; y_background: (number | null)[]; delta: (number | null)[] };
}

export const MODES: { id: AgentMode; label: string; does: string; says: string }[] = [
  { id: "approval", label: "Approval", does: "proposals wait for you",
    says: "Each proposal waits for you to accept it" },
  { id: "auto", label: "Auto", does: "proposals become current",
    says: "Each proposal becomes the current step as it arrives. It asks you while you have unapplied edits, or once you have gone on" },
];

/** Why auto asks, in the person's own terms. `tests/test_gui_agent_modes.py`
 *  holds the keys equal to the server's. */
export const HELD_WORDS: Record<string, string> = {
  running: "Your fit was running.",
  unapplied: "You have unapplied edits.",
  moved: "You have gone on since.",
  declined: "You left this offer, or one it builds on.",
  unread: "It had not read what you sent.",
};

/** What a row's end says of it. `head` is the step the person stands at. */
export function stateText(t: Turn, head: string | null, waiting: boolean): string {
  if (t.tip === head) return "current";
  if (waiting) return "waiting";
  if (t.answer) return t.answer === "accepted" && !t.current ? LEFT : t.answer;
  return t.kind === "proposal" && !t.current ? "continued below" : "";
}

/** A proposal the person declined or left. Accept still takes it: a mind can
 *  change (Yue, 2026-12-23, WP-2417). */
export const isLeft = (t: Turn): boolean => t.kind === "proposal" && !!t.answer && !t.current;

/** What accepting costs a person who has gone on since the agent took its copy,
 *  or "" where the proposal goes on from the step they stand at. */
export function movedOnText(t: Turn, head: string | null, nodes: ReadonlyMap<string, HistoryNode>): string {
  return head && !isBehind(head, t.tip, nodes)
    ? "Accepting goes to this proposal's own fit. Your later steps stay in History." : "";
}

/** The status bar's line, for a person who does not have History on screen. */
export function noticeText(n: Notice): string {
  return `${n.state === "waiting" ? "Agent proposes" : "Agent's fit is current"}: ${n.title ?? n.why}`;
}

// -- the one list -------------------------------------------------------------

export type Item =
  | { key: string; turn: Turn }
  | { key: string; note: Note }
  | { key: string; rows: Row[] };

/** Every row, oldest first. A step's time is kept to the second, so a note
 *  takes its place by how many steps there were when it was written, and the
 *  notes and agent's rows with no step between them stand as they happened.
 *  Fits the agent made one after another, under one name, are one row. */
export function feed(turns: readonly Turn[], notes: readonly Note[], rows: readonly Row[]): Item[] {
  const placed: { at: number; seq: number; item: Item }[] = [
    // a step made after them comes below them all
    ...turns.map((turn) => ({ at: turn.index, seq: Infinity, item: { key: `t${turn.id}`, turn } })),
    ...notes.map((note) => ({ at: note.after, seq: note.seq, item: { key: `n${note.id}`, note } })),
    ...rows.map((row) => ({ at: row.after, seq: row.seq, item: { key: `r${row.id}`, rows: [row] } })),
  ];
  placed.sort((a, b) => a.at - b.at || (a.seq < b.seq ? -1 : a.seq > b.seq ? 1 : 0));
  const out: Item[] = [];
  for (const { item } of placed) {
    const last = out[out.length - 1];
    if ("rows" in item && last && "rows" in last && item.rows[0].kind === "fit"
        && last.rows[0].kind === "fit" && (item.rows[0].title ?? null) === (last.rows[0].title ?? null)) last.rows.push(...item.rows);
    else out.push(item);
  }
  return out;
}

export const WHO: Record<string, string> = { agent: "Agent", person: "You" };

/** What an attached agent can see now, for the status bar (WP-2401). `named`
 *  gives a path its name on screen and `graph` is the name of the tab up. */
export function seesText(seen: Seen, named: ReadonlyMap<string, string>, graph: string | null): string {
  const paths = seen.selected ?? [];
  const chosen = [
    seen.pattern_label === null ? "" : `pattern ${seen.pattern_label}`,
    seen.two_theta ? rangeText(seen.two_theta) : "",
    paths.length > 1 ? `${paths.length} selected` : paths.map((p) => named.get(p) ?? p)[0] ?? "",
    seen.selected_peak === null ? "" : `peak at ${seen.selected_peak.toFixed(2)}°`,
  ].filter(Boolean);
  const range = seen.withheld.includes("two_theta");
  const rest = seen.withheld.some((name) => name !== "two_theta");
  const kept = range && rest ? "range and selection withheld" : range ? "range withheld" : rest ? "selection withheld" : "";
  if (!chosen.length) chosen.push(graph ? `${graph} graph` : "no graph");
  return `Agent sees: ${[...chosen, kept].filter(Boolean).join(", ")}`;
}

/** Whether the line names something the person chose, which its × withholds. */
export function choseSomething(seen: Seen): boolean {
  return !!(seen.two_theta || seen.selected?.length || seen.selected_peak !== null || seen.pattern_label !== null);
}

/** What a turn did, in a few words. */
export function turnTitle(t: Turn, nodes: ReadonlyMap<string, HistoryNode>): string {
  const tip = nodes.get(t.tip);
  if (t.kind === "proposal") return t.title ?? t.why ?? "";
  if (t.kind === "fit" && t.n_stages > 1) return `Refined in ${t.n_stages} stages`;
  // the runner's own name for a plan it ran as one stage, since the model had converged
  if (t.kind === "fit" && tip?.name === "warm_refit") return "Refined in one stage";
  if (t.kind === "fit" && tip) return `Refined, ${stepName(tip)}`;
  if (t.kind === "edits" && t.nodes.length > 1) return `${t.nodes.length} edits`;
  return tip ? stepName(tip) : t.tip;
}

/** "9.25 → 8.51 %", or the one number where the two are not comparable. */
export function changeText(before: number | null, after: number | null): string {
  if (after === null) return "";
  return `${before === null ? "" : `${rwpText(before).replace(" %", "")} → `}${rwpText(after)}`;
}

export function rangeText([lo, hi]: readonly [number, number]): string {
  return `${lo.toFixed(1)}–${hi.toFixed(1)}° 2θ`;
}

const REGIONS = (v: unknown) => ((v as [number, number][] | null) ?? []).map(rangeText);

/** What accepting a proposal changes besides its steps, one line each. */
export function changes(t: Turn): string[] {
  const out: string[] = [];
  for (const [name, [was, now]] of Object.entries(t.settings ?? {})) {
    if (name === "two_theta_limits") out.push(now ? `Fits ${rangeText(now as [number, number])}` : "Fits the whole pattern");
    else if (name === "mode") continue; // said by phase, below
    else if (name === "excluded_regions") {
      const [a, b] = [REGIONS(was), REGIONS(now)];
      const added = b.filter((x) => !a.includes(x)), gone = a.filter((x) => !b.includes(x));
      if (added.length) out.push(`Excludes ${added.join(", ")}`);
      if (gone.length) out.push(`Includes ${gone.join(", ")} again`);
    } else out.push(`Changes ${name}`);
  }
  // in the words of the Parameters panel's switch, whichever way the agent set it
  const methods = Object.entries(t.methods ?? {});
  const one = methods.length === t.n_phases && new Set(methods.map(([, m]) => m)).size === 1;
  for (const [name, m] of one ? methods.slice(0, 1) : methods) {
    const how = m === "extracted" ? "with its extracted intensities" : `by ${METHOD_WORDS[m]}`;
    out.push(`Fits ${one ? "" : `${phasesNamed([name])} `}${how}`);
  }
  if (t.released.length) out.push(`Releases your hold on ${t.released.join(", ")}`);
  return out;
}

/** The agent's rows: fits it did not offer, or work it closed with a title. */
export function rowsText(rows: readonly Row[]): string {
  const last = rows[rows.length - 1];
  if (last.kind === "no_proposal") return last.title ?? "";
  if (last.stopped) return "Fit stopped";
  if (last.title) return last.title;
  if (rows.length > 1) return `${rows.length} fits`;
  return last.state === "done" ? "Fit" : "Fit ended early";
}

/** How old the head's words get before it says their age, in seconds.
 *  *(Chosen: WP-2409, 2026-12-21 — after a minute a script that has crashed and
 *  one that is thinking look alike; the brief's "about a minute")* */
export const HEARD_AGE_AFTER = 60;

/** The states whose words say what the agent last did, so their age is the
 *  age of `since`. `waiting` is a wait still open, and `away` began when a wait
 *  ended, which `since` does not record, so neither is aged (WP-2409). */
export const AGED: ReadonlySet<Doing["state"]> = new Set(["working", "read"]);

/** "6 min ago", then "2 h ago". Seconds are not said. */
export function ageText(seconds: number): string {
  return seconds < 3600 ? `${Math.floor(seconds / 60)} min ago` : `${Math.floor(seconds / 3600)} h ago`;
}

/** The age the head adds to its words, or "" while they are fresh. `now` is
 *  the page's clock, in seconds since 1970. */
export function heardAge(doing: Doing | null, now: number): string {
  if (!doing || !AGED.has(doing.state) || !doing.since) return "";
  const age = now - doing.since;
  return age < HEARD_AGE_AFTER ? "" : `last heard ${ageText(age)}`;
}

/** Whether the agent hears a note, and what it does now, with the words'
 *  age once they are a minute old (WP-2409). */
export function doingText(attached: boolean, doing: Doing | null, live: Live | null, now = 0): string {
  if (live) return "Agent is fitting";
  if (!attached || !doing) return "No agent yet";
  const words = { working: "Agent is working", read: `Agent has read ${HEARD[doing.heard ?? "note"]}`,
                  waiting: "Agent is waiting for you", away: "Agent checks notes when you message it" }[doing.state];
  const age = now ? heardAge(doing, now) : "";
  return age ? `${words}, ${age}` : words;
}

/** Whether a waiting row's answers are cut by the list's edge. A box partly
 *  outside the room counts as out of view. A pixel of slack absorbs the
 *  rounding of a fractional layout. */
export function outOfView(box: { top: number; bottom: number }, room: { top: number; bottom: number }): boolean {
  return box.top < room.top - 1 || box.bottom > room.bottom + 1;
}

/** "stage 2 of 5, Rwp 9.25 %" for the fit in the copy. */
export function liveText(l: Live): string {
  // a closing stage the plan does not count runs after its last one
  const parts = [l.index == null ? "starting"
    : l.n_stages && l.index < l.n_stages ? `stage ${l.index + 1} of ${l.n_stages}` : `stage ${l.index + 1}`];
  if (l.drawn_rwp != null) parts.push(`Rwp ${rwpText(l.drawn_rwp)}`);
  if (l.range) parts.push(`${rangeText(l.range)} only`);
  return parts.join(", ");
}
