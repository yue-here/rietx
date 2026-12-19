<script lang="ts">
  /**
   * An agent beside this window (WP-2392): what happens to its proposals, and
   * the one proposal there is something to say about.
   *
   * It takes the top bar's empty middle, whose ends never move, so a proposal
   * that arrives moves nothing and covers nothing. One notice is drawn at a
   * time and changed in place, however many proposals an agent makes:
   *
   * - **waiting**, for Accept or Decline. In auto it says why it waits.
   * - **current**, after Accept or in auto, with Go back to the step the
   *   person was at. It ends with their next step, or at ×.
   *
   * The server holds all of it (`GuiSession.agent`), so a reload loses nothing.
   */
  import { api } from "../api";
  import type { LineKind } from "./console";
  import { HELD_WORDS, MODES, changeText, noticeTitle, type Agent, type AgentMode, type Notice } from "./agent";
  import { overlay, type HistoryNode, type Overlay } from "./history";
  import Menu, { type MenuAt } from "./Menu.svelte";

  let {
    stamp,
    head,
    busy = false,
    compared = null,
    say,
    oncompare,
    onmoved,
    onlive = () => {},
  }: {
    /** the state frame's counter: the server has something new to say */
    stamp: number;
    head: string | null;
    busy?: boolean;
    compared?: string | null;
    say: (kind: LineKind, text: string) => void;
    /** overlay a step on the pattern, or take it off with null */
    oncompare: (compare: Overlay | null) => void;
    /** the working state is another step now: read the project again */
    onmoved: () => void;
    /** MVP: the agent's running fit's curve, or null when none runs */
    onlive?: (c: { id: string; label: string; tt: Float64Array; y: Float64Array } | null) => void;
  } = $props();

  // ---- MVP (agent panel): the agent's fit, live from its copy ----
  type Live = { id: string; liveness: string; index: number | null; n_stages: number | null;
                rwp: number | null; snap_rwp?: number | null; written?: number; stage?: string | null };
  let live = $state.raw<Live | null>(null);
  let since = 0;
  let curveOf = "";
  let stopping = $state(false);

  async function poll() {
    let answer: any;
    try {
      answer = await api.agentLive(since);
    } catch {
      return;
    }
    const run: Live | null = answer.run;
    const running = run?.liveness === "running";
    live = running ? run : null;
    if (!running) {
      if (curveOf) { curveOf = ""; since = 0; onlive(null); }
      stopping = false;
      return;
    }
    if (answer.curve) {
      since = run!.written ?? 0;
      curveOf = run!.id;
      onlive({ id: `agent:${run!.id}`, label: "Agent, fitting",
               tt: Float64Array.from(answer.curve.two_theta), y: Float64Array.from(answer.curve.y_calc) });
    }
  }

  $effect(() => {
    if (!agent?.attached) return;
    const timer = setInterval(() => void poll(), 500);
    void poll();
    return () => clearInterval(timer);
  });

  async function stopLive() {
    if (!live) return;
    stopping = true;
    try {
      await api.agentStop(live.id);
    } catch (error) {
      refusal = (error as Error).message;
      stopping = false;
    }
  }

  const liveText = $derived(live ? `Agent: fitting${live.index != null && live.n_stages
    ? `, stage ${live.index + 1} of ${live.n_stages}` : ""}${(live.rwp ?? live.snap_rwp) != null
    ? `, Rwp ${(100 * (live.rwp ?? live.snap_rwp)!).toFixed(2)} %` : ""}` : "");

  let agent = $state.raw<Agent | null>(null);
  let refusal = $state("");
  let acting = $state(false);
  let menuAt = $state<MenuAt | null>(null);
  let control: HTMLButtonElement | undefined = $state();

  const notice = $derived<Notice | null>(agent?.notice ?? null);
  const mode = $derived(MODES.find((m) => m.id === agent?.mode) ?? MODES[0]);
  /** What Compare draws: the proposal, or once it is current, the step before. */
  const other = $derived(notice && (notice.state === "waiting" ? notice.node : notice.from));
  const change = $derived(notice ? changeText(notice) : "");
  const held = $derived(notice?.state === "waiting" && agent?.mode === "auto"
    ? HELD_WORDS[notice.held ?? ""] ?? "" : "");

  let asking = 0;
  /** The step this page last drew as the agent's; undefined before the first
   *  answer, since the page has then just read the project itself. */
  let drawn: string | null | undefined;

  async function load() {
    const seq = ++asking;
    let answer: Agent;
    try {
      answer = await api.agent();
    } catch {
      return; // no project, or the server is closing: the next frame asks again
    }
    if (seq !== asking || acting) return;
    take(answer);
  }

  /** Every answer comes through here, since auto may have moved the fit before
   *  any of them, under a notice about another proposal too. `mine` is the
   *  person's own move, which `reply` says and reads. */
  function take(answer: Agent, mine = false) {
    const was = drawn;
    agent = answer;
    drawn = answer.taken?.node ?? null;
    if (mine || was === undefined || drawn === null || drawn === was) return;
    say("comment", `# An agent's proposal became the current step: ${answer.taken!.why}`);
    say("call", `ref.checkout(${JSON.stringify(drawn)})`);
    onmoved();
  }

  $effect(() => {
    void stamp;
    void head;
    void load();
  });

  async function compare() {
    refusal = "";
    if (compared === other) return oncompare(null);
    const wanted = other;
    try {
      const nodes: HistoryNode[] = (await api.history()).nodes;
      const drawn = await overlay(nodes.find((n) => n.id === wanted)!);
      if (wanted === other) oncompare(drawn);
    } catch (error) {
      refusal = (error as Error).message;
    }
  }

  async function reply(answer: "accept" | "decline" | "go_back" | "keep") {
    if (!notice || acting) return;
    const { node, from } = notice, overlaid = compared !== null && compared === other;
    acting = true;
    refusal = "";
    try {
      take(await api.agentAnswer(node, answer), answer === "accept" || answer === "go_back");
      // what it was held against is on screen now, or is no longer offered
      if (overlaid) oncompare(null);
      if (answer === "decline") {
        say("call", `p.history.annotate(${JSON.stringify(node)}, notes={"proposal_answer": "declined"})`);
      } else if (answer !== "keep") {
        say("call", `ref.checkout(${JSON.stringify(answer === "accept" ? node : from)})`);
        onmoved();
      }
    } catch (error) {
      refusal = (error as Error).message;
    } finally {
      acting = false;
      // a frame that arrived meanwhile was not read
      void load();
    }
  }

  async function choose(id: string) {
    refusal = "";
    try {
      take(await api.agentMode(id as AgentMode));
    } catch (error) {
      refusal = (error as Error).message;
    }
  }

  function openMenu() {
    if (menuAt) return (menuAt = null);
    const r = control!.getBoundingClientRect();
    menuAt = { x: r.left, y: r.bottom + 4 };
  }
</script>

<div class="middle" class:empty={!notice && !refusal && !live}>
  {#if live}
    <div class="notice live" role="status" aria-label="The agent's fit">
      <span class="said">{liveText}</span>
      <button class="ghost" disabled={stopping} title="Ask the agent's fit to stop after its current step"
        onclick={() => void stopLive()}>{stopping ? "Stopping" : "Stop"}</button>
    </div>
  {/if}
  {#if notice}
    <div class="notice" role="group" aria-label="An agent's proposal">
      <span class="said" role="status"
        title={[noticeTitle(notice), held, notice.why, change].filter(Boolean).join("\n")}>
        <b>{noticeTitle(notice)}</b>
        {#if held}<span class="held">{held}</span>{/if}
        <span class="why">{notice.title ?? notice.why}</span>
      </span>
      {#if change}<span class="change">Rwp <span class="mono">{change}</span></span>{/if}
      {#if notice.more}<span class="held">{notice.more} more</span>{/if}
      <button class="ghost compare" aria-pressed={compared === other} disabled={busy && compared !== other}
        title={notice.state === "waiting" ? "Overlay the proposed fit on the pattern" : "Overlay your own fit on the pattern"}
        onclick={compare}>Compare</button>
      {#if notice.state === "waiting"}
        <button class="ghost" disabled={busy || acting} onclick={() => reply("accept")}
          title={`Make it the current step\nref.checkout("${notice.node}")`}>Accept</button>
        <button class="ghost" disabled={acting} onclick={() => reply("decline")}
          title="Keep your own fit. The proposal stays in History">Decline</button>
      {:else}
        <button class="ghost" disabled={busy || acting} onclick={() => reply("go_back")}
          title={`Return to your own step. The agent's stays in History\nref.checkout("${notice.from}")`}>Go back</button>
        <button class="ib" aria-label="Put this away" disabled={acting} onclick={() => reply("keep")}
          title="Put this away. The agent's fit stays current"><svg viewBox="0 0 16 16" aria-hidden="true"
            ><path d="m4.5 4.5 7 7m0-7-7 7" /></svg></button>
      {/if}
    </div>
  {/if}
  {#if refusal}<span class="refusal" role="alert" title={refusal}>{refusal}</span>{/if}
</div>

{#if agent}
  <span class="modebox">
    <button class="mbtn mode" bind:this={control} aria-haspopup="menu" aria-expanded={!!menuAt}
      title={`What an agent's proposal does in this window\n${mode.says}`} onclick={openMenu}
      ><span class="wide">Agent:{" "}</span>{mode.label}<svg class="chev" viewBox="0 0 16 16" aria-hidden="true"
        ><path d="M4.5 6.5 8 10l3.5-3.5" /></svg></button>
    {#if menuAt}
      <Menu at={menuAt} label="What an agent's proposal does" anchor={control} onclose={() => (menuAt = null)}
        items={MODES.map((m) => ({ id: m.id, label: `${m.label}: ${m.does}`, title: m.says, radio: true, checked: m.id === mode.id }))}
        onchoose={(id) => void choose(id)} />
    {/if}
  </span>
{/if}

<style>
  /* holds the menu too, so opening it adds nothing to the bar's row */
  .modebox {
    display: inline-flex;
    flex: none;
  }

  .middle {
    flex: 1 1 0;
    min-width: 0;
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 8px;
  }

  .notice {
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
    padding: 0 4px 0 10px;
    border-radius: 8px;
    background: color-mix(in srgb, var(--accent) 14%, var(--bar));
  }

  .said {
    display: flex;
    gap: 8px;
    min-width: 0;
  }

  /* shorter than the bar, so the notice's own ground shows round them */
  .notice button.ghost:not(.x) {
    height: 26px;
  }

  .said b,
  .held,
  .change,
  button {
    flex: none;
    white-space: nowrap;
  }

  .held {
    color: var(--muted);
  }

  .why,
  .refusal {
    min-width: 0;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }

  .refusal {
    color: var(--bad);
  }

  /* the sentence gives way first, then what the hover also says */
  @media (max-width: 1100px) {
    .change,
    .held {
      display: none;
    }
  }

  @media (max-width: 800px) {
    .compare {
      display: none;
    }
  }

  /* a phone's bar holds no more than its buttons: the notice takes a row */
  @media (max-width: 640px) {
    .wide {
      display: none;
    }

    :global(header.topbar) {
      gap: 2px;
    }

    :global(header.topbar:has(.notice)) {
      position: relative;
      margin-bottom: 38px;
    }

    .middle:not(.empty) {
      position: absolute;
      inset: calc(100% + 4px) 8px auto;
    }

    .notice {
      flex: 1 1 0;
    }

    .said {
      flex: 1 1 0;
    }
  }
</style>
