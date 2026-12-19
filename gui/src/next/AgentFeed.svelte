<script lang="ts" module>
  export type LiveRun = { id: string; liveness: string; n_stages: number | null; done?: number;
                          snap_rwp?: number | null } | null;
</script>

<script lang="ts">
  /**
   * MVP (agent panel rework): the model panel's Agent tab. One feed, oldest
   * first: each turn of the history (a proposal, one press of Refine, a run
   * of hand edits), the person's notes at their time, and the agent's own
   * rows (work ended with no proposal, a fit that ended). Under it the
   * agent's live status and its fit, then the note box. The window shows the
   * agent's changes and short titles only, never its prose.
   */
  import { api } from "../api";
  import type { LineKind } from "./console";
  import Ask from "./Ask.svelte";
  import { overlay, rwpText, stepName, type HistoryNode, type HistoryPayload, type Overlay, type Turn } from "./history";

  type Note = { seq: number; t: number; text: string; range: [number, number] | null; read: boolean };
  type FeedRow = { seq: number; t: number; kind: "no_offer" | "fit_end"; title?: string; state?: string;
                   stopped?: boolean; rwp?: number | null };

  let {
    head,
    stamp = 0,
    busy = false,
    compared = null,
    live = null,
    say,
    oncompare,
    onmoved,
    oncount = () => {},
    viewRange = () => null,
  }: {
    head: string | null;
    stamp?: number;
    busy?: boolean;
    compared?: string | null;
    /** the agent's running fit, as the top bar's poll reads it */
    live?: LiveRun;
    say: (kind: LineKind, text: string, script?: string | null) => void;
    oncompare: (compare: Overlay | null) => void;
    onmoved: (node: string, from: string | null) => void;
    /** how many rows the feed holds, so the tab can mark new ones */
    oncount?: (n: number) => void;
    /** the Pattern graph's zoomed 2θ range, or null when it shows everything */
    viewRange?: () => [number, number] | null;
  } = $props();

  let payload = $state.raw<HistoryPayload | null>(null);
  let notes = $state.raw<Note[]>([]);
  let feed = $state.raw<FeedRow[]>([]);
  let status = $state.raw<{ title: string | null; t: number } | null>(null);
  let listening = $state(false);
  let attached = $state(false);
  let draft = $state("");
  let sending = $state(false);
  let refusal = $state("");
  let opened = $state.raw<Set<string>>(new Set());
  let declining = $state<{ at: { x: number; y: number }; turn: Turn } | null>(null);
  let stopping = $state(false);
  let known: Set<string> | null = null;
  let scroller: HTMLElement | undefined = $state();

  const byId = $derived(new Map((payload?.nodes ?? []).map((n) => [n.id, n])));

  type Item = { key: string; t: number; turn?: Turn; note?: Note; row?: FeedRow };
  const items = $derived.by((): Item[] => {
    const out: Item[] = [];
    for (const t of payload?.turns ?? []) out.push({ key: `turn:${t.id}`, t: t.t ?? 0, turn: t });
    for (const n of notes) out.push({ key: `note:${n.seq}`, t: n.t, note: n });
    for (const r of feed) out.push({ key: `feed:${r.seq}`, t: r.t, row: r });
    // stable: a turn and a note in one second keep the order they came in
    return out.map((x, i) => [x, i] as const).sort((a, b) => a[0].t - b[0].t || a[1] - b[1]).map((x) => x[0]);
  });

  $effect(() => oncount(items.length));

  let loading = 0;
  async function load() {
    const seq = ++loading;
    try {
      const [h, a] = await Promise.all([api.history(), api.agent()]);
      if (seq !== loading) return;
      const turns: Turn[] = h.turns ?? [];
      // a proposal that lands by itself (auto) opens on arrival (R4)
      if (known) {
        const add = turns.filter((t) => !known!.has(t.id) && t.kind === "proposal" && t.answer === "accepted");
        if (add.length) opened = new Set([...opened, ...add.map((t) => t.id)]);
      }
      known = new Set(turns.map((t) => t.id));
      const near = scroller ? scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 40 : true;
      payload = h;
      notes = a.notes ?? [];
      feed = a.feed ?? [];
      status = a.status ?? null;
      listening = !!a.listening;
      attached = !!a.attached;
      if (near) requestAnimationFrame(() => scroller && (scroller.scrollTop = scroller.scrollHeight));
    } catch {
      /* no project */
    }
  }

  $effect(() => {
    void head;
    void stamp;
    void load();
  });

  // whether an agent listens changes with no event (a loop that stopped)
  $effect(() => {
    const timer = setInterval(() => void load(), 2000);
    return () => clearInterval(timer);
  });

  async function sendNote() {
    const text = draft.trim();
    if (!text || sending) return;
    sending = true;
    try {
      const answer = await api.agentNote(text, viewRange());
      notes = answer.notes;
      draft = "";
      requestAnimationFrame(() => scroller && (scroller.scrollTop = scroller.scrollHeight));
    } catch (exc) {
      refusal = (exc as Error).message;
    } finally {
      sending = false;
    }
  }

  function noteKey(event: KeyboardEvent) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void sendNote();
    }
  }

  function toggle(id: string) {
    const next = new Set(opened);
    if (next.has(id)) next.delete(id); else next.add(id);
    opened = next;
  }

  let comparing = 0;
  async function compare(node: HistoryNode, title?: string | null) {
    const seq = ++comparing;
    if (compared === node.id) return oncompare(null);
    try {
      const drawn = await overlay(node);
      if (seq === comparing) oncompare(title ? { ...drawn, label: `Proposed: ${title}` } : drawn);
    } catch (exc) {
      refusal = `Compare refused: ${(exc as Error).message}`;
    }
  }

  async function answerTurn(turn: Turn, answer: "accept" | "decline", reason = "") {
    refusal = "";
    const from = head;
    try {
      await api.agentAnswer(turn.tip, answer, reason || undefined);
      if (compared === turn.tip) oncompare(null);
      if (answer === "accept") {
        say("call", `ref.checkout(${JSON.stringify(turn.tip)})`);
        onmoved(turn.tip, from);
      } else {
        say("call", `p.history.annotate(${JSON.stringify(turn.tip)}, notes={"proposal_answer": "declined"})`);
        await load();
      }
    } catch (exc) {
      refusal = (exc as Error).message;
    }
  }

  async function stopLive() {
    if (!live) return;
    stopping = true;
    try {
      await api.agentStop(live.id);
    } catch (exc) {
      refusal = (exc as Error).message;
    }
  }
  $effect(() => {
    if (!live) stopping = false;
  });

  const whoText = (t: Turn) => (t.who === "agent" ? "Agent" : t.who === "person" ? "You" : "");
  const rwpChange = (t: Turn) => t.rwp_after == null ? ""
    : t.rwp_before == null ? rwpText(t.rwp_after) : `${rwpText(t.rwp_before)} → ${rwpText(t.rwp_after)}`;
  function countText(t: Turn): string {
    const parts = [];
    if (t.n_freed) parts.push(`${t.n_freed} freed`);
    if (t.n_held) parts.push(`${t.n_held} held`);
    return parts.join(", ");
  }
  const liveText = $derived(!live ? "" : !live.done
    ? "Agent's fit: starting"
    : `Agent's fit: stage ${live.done} of ${live.n_stages ?? "?"} done${live.snap_rwp != null ? `, Rwp ${rwpText(live.snap_rwp)}` : ""}`);
</script>

<div class="agentfeed">
  <div class="rows" bind:this={scroller} role="log" aria-label="The agent's feed">
    {#if !items.length}
      <p class="empty muted">Nothing yet</p>
    {/if}
    {#each items as it (it.key)}
      {#if it.turn}
        {@const t = it.turn}
        {@const tip = byId.get(t.tip)}
        <div class="row turn" class:cur={t.current} data-turn={t.id} data-who={t.who ?? ""} role="button" tabindex="0"
          onclick={(e) => { if (!(e.target as HTMLElement).closest("button")) toggle(t.id); }}
          onkeydown={(e) => { if (e.key === "Enter" && e.target === e.currentTarget) toggle(t.id); }}>
          <span class="who muted">{whoText(t)}</span>
          <span class="what">
            <span class="title">{t.kind === "proposal" ? (t.title ?? t.why ?? "Proposal") : t.summary}</span>
            {#if t.current}<span class="state muted">current</span>{/if}
            {#if t.kind === "proposal" && t.answer}<span class="state muted">{t.answer}</span>
            {:else if t.waiting}<span class="state muted">waiting</span>{/if}
          </span>
          <span class="facts muted"><span class="mono">{rwpChange(t)}</span>{#if countText(t)}<span
            class="count">{countText(t)}</span>{/if}</span>
          {#if t.waiting && tip}
            <span class="acts">
              <button class="ghost" aria-pressed={compared === t.tip} disabled={busy && compared !== t.tip}
                title="Overlay the proposed fit on the pattern" onclick={() => compare(tip, t.title)}>Compare</button>
              <button class="ghost" disabled={busy} title={`Make it the current step\nref.checkout("${t.tip}")`}
                onclick={() => answerTurn(t, "accept")}>Accept</button>
              <button class="ghost" title="Keep your own fit, and tell the agent why"
                onclick={(e) => { const r = (e.currentTarget as HTMLElement).getBoundingClientRect(); declining = { at: { x: r.left - 200, y: r.bottom }, turn: t }; }}>Decline…</button>
            </span>
          {:else if t.kind === "proposal" && tip}
            <span class="acts">
              <button class="ghost" aria-pressed={compared === t.tip} disabled={busy && compared !== t.tip}
                title="Overlay this fit on the pattern" onclick={() => compare(tip, t.title)}>Compare</button>
            </span>
          {/if}
          {#if opened.has(t.id)}
            <div class="open">
              {#if t.why}<p class="why">{t.why}</p>{/if}
              {#if t.reason}<p class="muted">You declined: {t.reason}</p>{/if}
              {#each t.nodes as id (id)}
                {@const n = byId.get(id)}
                {#if n}<div class="step"><span class="muted mono">{id}</span><span>{stepName(n)}</span><span
                  class="mono muted">{rwpText(n.rwp)}</span></div>{/if}
              {/each}
            </div>
          {/if}
        </div>
      {:else if it.note}
        {@const n = it.note}
        <div class="row note" data-note={n.seq}>
          <span class="who muted">You</span>
          <span class="what">{n.text}</span>
          <span class="facts muted">{#if n.range}{n.range[0].toFixed(1)}–{n.range[1].toFixed(1)}° 2θ{/if}</span>
          <span class="state muted" data-state={n.read ? "picked" : "sent"}>{n.read ? "picked up" : "sent"}</span>
        </div>
      {:else if it.row}
        {@const r = it.row}
        <div class="row agentrow">
          <span class="who muted">Agent</span>
          <span class="what">{#if r.kind === "no_offer"}{r.title}, no proposal{:else}fit {r.stopped ? "stopped" : r.state === "done" ? "finished" : r.state}{#if r.rwp != null && !r.stopped}, Rwp <span
            class="mono">{rwpText(r.rwp)}</span>{/if}{/if}</span>
        </div>
      {/if}
    {/each}
  </div>

  {#if status || live}
    <div class="status" role="status">
      {#if status}
        <div class="sline"><span class="dot" aria-hidden="true"></span><span>Agent: {status.title ?? "working"}</span></div>
      {/if}
      {#if live}
        <div class="sline"><span class="mono-ish">{liveText}</span>
          <button class="ghost" disabled={stopping} title="Ask the agent's fit to stop after its current step"
            onclick={() => void stopLive()}>{stopping ? "Stopping" : "Stop"}</button></div>
      {/if}
    </div>
  {/if}

  <div class="notebox">
    <p class="listen muted" data-listening={listening}>{#if listening}Agent is listening{:else if attached}No agent
      is listening: your note will be read when it next looks{:else}No agent has reached this window{/if}</p>
    <div class="nrow">
      <input class="textfield nfield" placeholder="Note to the agent" aria-label="Note to the agent"
        bind:value={draft} onkeydown={noteKey} />
      <button class="ghost" disabled={!draft.trim() || sending} title="Send the note, with the 2θ range you have zoomed to"
        onclick={() => void sendNote()}>Send</button>
    </div>
    {#if refusal}<p class="refusal" role="alert">{refusal}</p>{/if}
  </div>
</div>

{#if declining}
  <Ask at={declining.at} label="Decline the proposal" fields={[{ id: "text", label: "Reason", value: "" }]} submit="Decline"
    onsubmit={async (v) => { const t = declining!.turn; declining = null; await answerTurn(t, "decline", (v.text ?? "").trim()); return ""; }}
    onclose={() => (declining = null)} />
{/if}

<style>
  .agentfeed {
    display: flex;
    flex-direction: column;
    height: 100%;
    min-height: 0;
  }

  .rows {
    flex: 1;
    min-height: 0;
    overflow: auto;
    padding: 6px 0;
  }

  .empty {
    margin: 0;
    padding: 8px 12px;
  }

  .row {
    display: grid;
    grid-template-columns: 6ch 1fr auto;
    column-gap: 10px;
    align-items: baseline;
    padding: 5px 12px;
  }

  .turn {
    cursor: default;
  }

  .turn.cur {
    background: color-mix(in srgb, var(--accent) 12%, var(--panel));
  }

  .turn:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }

  .note .what {
    font-style: normal;
  }

  .state {
    margin-left: 8px;
  }

  .note .state {
    grid-column: 3;
    grid-row: 1;
  }

  .note .facts {
    grid-column: 2;
    grid-row: 2;
  }

  .turn .facts {
    grid-column: 2;
  }

  .count {
    margin-left: 10px;
  }

  .acts {
    grid-column: 3;
    grid-row: 1 / span 2;
    display: flex;
    gap: 4px;
    align-self: center;
  }

  .acts button[aria-pressed="true"] {
    border-color: var(--line-strong);
    background: var(--hover);
  }

  .open {
    grid-column: 2 / -1;
    padding-top: 4px;
  }

  .open p {
    margin: 0 0 4px;
  }

  .step {
    display: grid;
    grid-template-columns: 6ch 1fr auto;
    column-gap: 10px;
  }

  .status {
    flex: none;
    border-top: 1px solid var(--line);
    padding: 6px 12px;
    background: color-mix(in srgb, var(--accent) 10%, var(--panel));
  }

  .sline {
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 28px;
  }

  .sline .mono-ish {
    flex: 1;
  }

  .dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--accent);
    animation: pulse 1.2s ease-in-out infinite;
  }

  @keyframes pulse {
    50% {
      opacity: 0.25;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .dot {
      animation: none;
    }
  }

  .notebox {
    flex: none;
    border-top: 1px solid var(--line);
    padding: 6px 12px 8px;
  }

  .listen {
    margin: 0 0 6px;
  }

  .nrow {
    display: flex;
    gap: 8px;
  }

  .nfield {
    flex: 1;
    min-width: 0;
  }

  .refusal {
    margin: 4px 0 0;
    color: var(--bad);
  }
</style>
