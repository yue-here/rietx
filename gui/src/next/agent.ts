/** The words and shapes of an agent's proposal on the page (WP-2392). */

import { rwpText } from "./history";

export type AgentMode = "approval" | "auto";

/** `GET /api/agent`'s notice (`GuiSession._agent_notice`). */
export interface Notice {
  state: "waiting" | "current";
  node: string;
  /** the step the person is at, or was at before it became current */
  from: string;
  /** the proposals this one stands for: an agent may offer each fit it makes */
  count: number;
  /** other lines of proposals that wait too */
  more: number;
  why: string;
  /** MVP: the proposal's title, which the bar shows in place of the reason */
  title?: string | null;
  /** why auto did not take it: a key of the server's `WAITING` */
  held: string | null;
  rwp_before: number | null;
  rwp: number | null;
}

export interface Agent {
  mode: AgentMode;
  notice: Notice | null;
  /** the proposal the person's fit stands at, whatever the notice is about */
  taken: { node: string; why: string } | null;
  /** MVP: an attach() reached this window, so the note box shows */
  attached?: boolean;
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
  declined: "It builds on one you left.",
};

export function noticeTitle(n: Notice): string {
  const several = n.count > 1 ? ` (${n.count} proposals)` : "";
  return n.state === "waiting" ? `Agent proposes${several}` : `Agent's fit is current${several}`;
}

/** "9.25 → 8.51 %", or the one number where the two are not comparable. */
export function changeText(n: Notice): string {
  if (n.rwp === null) return "";
  return `${n.rwp_before === null ? "" : `${rwpText(n.rwp_before).replace(" %", "")} → `}${rwpText(n.rwp)}`;
}
