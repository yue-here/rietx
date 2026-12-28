<script lang="ts">
  /**
   * The Agent tab (WP-2398): the person and their agent work from one list in
   * time order. Its rows are the history's turns, the person's notes and the
   * agent's tries that added no step. The last row is the agent's work now.
   *
   * It shows what the agent changed and the short titles it gives its work, and
   * never its replies (agent-access, rule 5). The server holds all of it, so a
   * reload loses nothing but a half-typed note.
   *
   * Mounted while another tab is up, since it also follows the agent's running
   * fit for the graphs and tells the frame when auto has moved the person's fit.
   */
  import { onDestroy, tick, untrack } from "svelte";
  import { api } from "../api";
  import { AGED, MODES, HELD_WORDS, WHO, changeText, changes, doingText, feed, liveText, outOfView, rangeText,
           rowsText, turnTitle, type Agent, type AgentMode, type Doing, type Live, type Turn } from "./agent";
  import Ask from "./Ask.svelte";
  import { py } from "../lib/py";
  import type { LineKind } from "./console";
  import { nodeName, overlay, rwpText, type HistoryPayload, type Overlay } from "./history";
  import Menu, { type MenuAt } from "./Menu.svelte";
  import { tip } from "../lib/keys";

  let {
    stamp,
    head,
    busy = false,
    applying = false,
    active = false,
    compared = null,
    range = null,
    say,
    oncompare,
    onlive,
    onagent,
    onmoved,
    onout = () => {},
  }: {
    /** the state frame's counter: the server has something new to say */
    stamp: number;
    head: string | null;
    busy?: boolean;
    /** the window's edits are on their way: a step taken now would move what
     *  they, or the run after them, start from (WP-2378) */
    applying?: boolean;
    /** the tab is on screen */
    active?: boolean;
    compared?: string | null;
    /** the 2θ range in view, which a note carries */
    range?: [number, number] | null;
    say: (kind: LineKind, text: string) => void;
    /** overlay a step on the pattern, or take it off with null */
    oncompare: (compare: Overlay | null) => void;
    /** the agent's running fit at its last stage, for the graphs */
    onlive: (live: Overlay | null) => void;
    onagent: (agent: Agent) => void;
    /** the working state is another step now: read the project again */
    onmoved: () => void;
    /** the waiting proposals whose answers the list's edge cuts, while the tab
     *  is on screen (WP-2409) */
    onout?: (nodes: string[]) => void;
  } = $props();

  let agent = $state.raw<Agent | null>(null);
  let history = $state.raw<HistoryPayload | null>(null);
  let live = $state.raw<Live | null>(null);
  let doing = $state.raw<Doing | null>(null);
  let opened = $state.raw<ReadonlySet<string>>(new Set());
  let refusal = $state("");
  let acting = $state(false);
  let stopping = $state<string | null>(null);
  let draft = $state("");
  let declining = $state<{ at: { x: number; y: number }; turn: Turn; answer: "decline" | "go_back" } | null>(null);
  let menuAt = $state<MenuAt | null>(null);
  let control: HTMLButtonElement | undefined = $state();
  let list: HTMLElement | undefined = $state();

  const nodes = $derived(new Map((history?.nodes ?? []).map((n) => [n.id, n])));
  const items = $derived(feed(history?.turns ?? [], agent?.notes ?? [], agent?.rows ?? []));
  const mode = $derived(MODES.find((m) => m.id === agent?.mode) ?? MODES[0]);
  const waiting = $derived(new Set(agent?.waiting ?? []));
  /** Where the person stands, which is one row of the list. */
  const here = $derived((history?.turns ?? []).find((t) => t.nodes.includes(head ?? ""))?.id ?? null);
  const working = $derived(!!live || doing?.state === "working");

  let asking = 0;
  /** The agent's steps this page has told of; null before the first answer,
   *  since the page has then just read the project itself. */
  let told: Set<string> | null = null;

  async function load() {
    const seq = ++asking;
    try {
      const [a, h] = await Promise.all([api.agent(), api.history()]);
      if (seq !== asking || acting) return;
      const follow = !list || list.scrollHeight - list.scrollTop - list.clientHeight < 40;
      take(a, h);
      if (follow) void toEnd();
    } catch {
      return; // no project, or the server is closing: the next frame asks again
    }
  }

  async function toEnd() {
    await tick();
    if (list) list.scrollTop = list.scrollHeight;
  }

  /** Every answer comes through here, since auto may have moved the fit before
   *  any of them. `mine` is the person's own move, which `answer` reads. */
  function take(a: Agent, h: HistoryPayload | null = null, mine = false) {
    const at = a.taken?.node ?? null, first = told === null;
    const fresh = at !== null && !told?.has(at);
    told ??= new Set();
    if (at !== null) told.add(at);
    agent = a;
    doing = a.agent;
    if (h) history = h;
    onagent(a);
    if (mine || first || !fresh) return;
    // it landed by itself, so it opens with its reason showing
    const turn = h?.turns.find((t) => t.tip === at);
    if (turn) opened = new Set([...opened, turn.id]);
    say("comment", `# An agent's proposal became the current step: ${a.taken!.why}`);
    say("call", `ref.checkout(${JSON.stringify(at)})`);
    for (const line of a.taken!.kept ?? []) say("call", line);
    onmoved();
  }

  $effect(() => {
    void stamp;
    void head;
    void load();
  });

  // a tab that was hidden had no height to scroll
  $effect(() => {
    if (active) void toEnd();
  });

  /** The waiting proposals the list's edge cuts, as last told to the frame. */
  let out = "";
  /** Measure each waiting row's answers against the list's room. A tab off
   *  screen cuts nothing: the frame says its proposal anyway. */
  function measure() {
    const cut: string[] = [];
    if (active && list) {
      const room = list.getBoundingClientRect();
      for (const el of list.querySelectorAll<HTMLElement>("[data-answers]"))
        if (outOfView(el.getBoundingClientRect(), room)) cut.push(el.dataset.answers!);
    }
    const key = cut.join(" ");
    if (key === out) return;
    out = key;
    onout(cut);
  }
  let measuring = 0;
  function remeasure() {
    if (!measuring) measuring = requestAnimationFrame(() => ((measuring = 0), measure()));
  }
  // the list scrolls, changes size, or its rows change
  $effect(() => {
    const el = list;
    if (!el) return;
    const sized = new ResizeObserver(remeasure);
    sized.observe(el);
    el.addEventListener("scroll", remeasure, { passive: true });
    return () => {
      sized.disconnect();
      el.removeEventListener("scroll", remeasure);
      cancelAnimationFrame(measuring);
      measuring = 0;
    };
  });
  $effect(() => {
    void [items, waiting, opened, live, doing, refusal, active];
    void tick().then(remeasure);
  });

  /** Bring a waiting proposal's row into view, its answers whole. */
  export function reveal(node: string) {
    const answers = list?.querySelector<HTMLElement>(`[data-answers="${CSS.escape(node)}"]`);
    answers?.closest(".row")?.scrollIntoView({ block: "nearest" });
    answers?.scrollIntoView({ block: "nearest" });
  }

  /** The fit in the agent's copy has no event here, so the page asks for it. */
  const attached = $derived(!!agent?.attached);

  /** The page's clock, in seconds, for the head's age (WP-2409). It ticks only
   *  while the head shows words that can age. */
  const AGE_TICK_MS = 5000; // the age is said in minutes
  let now = $state(Date.now() / 1000);
  const aging = $derived(!live && attached && !!doing?.since && AGED.has(doing.state));
  $effect(() => {
    if (!aging) return;
    now = Date.now() / 1000;
    const clock = setInterval(() => (now = Date.now() / 1000), AGE_TICK_MS);
    return () => clearInterval(clock);
  });
  $effect(() => {
    if (!attached) return;
    let timer: ReturnType<typeof setTimeout>, gone = false;
    const look = async () => {
      let next = 1000;
      try {
        // untracked: this effect is the poll's own, and a curve would restart it
        const said = await api.agentLive(untrack(() => live?.written ?? null)) as { run: Live | null; agent: Doing };
        if (gone) return;
        follow(said.run);
        doing = said.agent;
        if (said.run) next = 400;
      } catch {
        // the server is closing, or the project did
      }
      if (!gone) timer = setTimeout(look, next);
    };
    void look();
    return () => {
      gone = true;
      clearTimeout(timer);
      untrack(() => follow(null));
    };
  });

  function follow(run: Live | null) {
    const was = live;
    if (run?.curve) {
      const { two_theta, y_calc, delta } = run.curve;
      onlive({ id: run.id, label: "Agent's fit", tt: Float64Array.from(two_theta), y: Float64Array.from(y_calc),
               delta: Float64Array.from(delta, (d) => d ?? NaN) });
    } else if (was?.written != null && (!run || run.written == null)) onlive(null);
    live = run;
    if (!was && run && list && list.scrollHeight - list.scrollTop - list.clientHeight < 40) void toEnd();
  }

  function toggle(id: string) {
    const next = new Set(opened);
    if (!next.delete(id)) next.add(id);
    opened = next;
  }

  /** Counts what makes a Compare still on its way stale: the next one, an
   *  answer, and another project. */
  let comparing = 0;
  onDestroy(() => comparing++);

  /** The proposal, or once the person stands at it, the step they left. */
  async function compare(turn: Turn) {
    refusal = "";
    const id = other(turn), node = nodes.get(id), seq = ++comparing;
    if (compared === id) return oncompare(null);
    if (!node) return;
    try {
      const drawn = await overlay(node);
      if (seq !== comparing) return;
      oncompare({ ...drawn, label: id === turn.tip ? "Proposed fit" : "Your own fit" });
    } catch (error) {
      if (seq === comparing) refusal = (error as Error).message;
    }
  }

  function other(turn: Turn): string {
    return turn.tip === agent?.taken?.node ? agent.taken.from : turn.tip;
  }

  async function answer(turn: Turn, what: "accept" | "decline" | "go_back", reason = ""): Promise<string> {
    if (acting) return "";
    acting = true;
    comparing++;
    refusal = "";
    const { tip } = turn, from = agent?.taken?.from, overlaid = compared === other(turn);
    try {
      const answered = await api.agentAnswer(tip, what, reason);
      take(answered, null, what !== "decline");
      // what it was held against is on screen now, or is no longer offered
      if (overlaid) oncompare(null);
      const noted = () => {
        for (const step of answered.declined ?? [])
          say("call", `p.history.annotate(${JSON.stringify(step.node)}, notes=${py(step.notes)})`);
      };
      if (what === "decline") noted();
      else {
        say("call", `ref.checkout(${JSON.stringify(what === "accept" ? tip : from)})`);
        for (const line of answered.kept ?? []) say("call", line);
        noted();
        onmoved();
      }
      return "";
    } catch (error) {
      return (refusal = (error as Error).message);
    } finally {
      acting = false;
      // a frame that arrived meanwhile was not read
      void load();
    }
  }

  function askWhy(event: MouseEvent, turn: Turn, what: "decline" | "go_back") {
    const r = (event.currentTarget as HTMLElement).getBoundingClientRect();
    declining = { at: { x: r.left, y: r.bottom + 4 }, turn, answer: what };
  }

  async function send() {
    const text = draft.trim();
    if (!text || acting) return;
    acting = true;
    refusal = "";
    draft = ""; // now, since the box takes the next words while this is sent
    try {
      take(await api.agentNote(text, range));
      void toEnd();
    } catch (error) {
      draft = draft ? `${text}\n${draft}` : text;
      refusal = (error as Error).message;
    } finally {
      acting = false;
      void load();
    }
  }

  async function stop(run: string) {
    stopping = run;
    try {
      await api.agentStop(run);
    } catch (error) {
      stopping = null;
      refusal = (error as Error).message;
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

  /** The mode menu's rows, for the palette too. */
  export function menuRows() {
    return MODES.map((m) => ({ id: m.id, label: `${m.label}: ${m.does}`, title: m.says, radio: true,
                               checked: m.id === mode.id }));
  }
  export function runMenuRow(id: string) {
    void choose(id);
  }

  function stateOf(t: Turn): string {
    if (t.tip === head) return "current";
    if (waiting.has(t.tip)) return "waiting";
    if (t.answer) return t.answer;
    return t.kind === "proposal" && !t.current ? "continued below" : "";
  }
</script>

<div class="agent">
  <div class="top">
    <span class="doing" role="status">{doingText(attached, doing, live, now)}</span>
    <button class="mbtn mode" bind:this={control} aria-haspopup="menu" aria-expanded={!!menuAt}
      title={`What an agent's proposal does in this window\n${mode.says}`} onclick={openMenu}
      >{mode.label}<svg class="chev" viewBox="0 0 16 16" aria-hidden="true"
        ><path d="M4.5 6.25 8 9.75l3.5-3.5" /></svg></button>
  </div>

  <div class="list" bind:this={list} role="log" aria-label="You and your agent">
    {#each items as item (item.key)}
      {#if "turn" in item}
        {@const t = item.turn}
        {@const open = opened.has(t.id)}
        {@const state = stateOf(t)}
        {@const lines = t.kind === "proposal" ? changes(t) : []}
        <div class="row" class:here={t.id === here} class:off={!t.current && !waiting.has(t.tip)} data-turn={t.id}>
          <span class="who">{WHO[t.who ?? ""] ?? ""}</span>
          <div class="what">
            <button class="pick" aria-expanded={open} title={open ? "Hide its steps" : "Show its steps"}
              onclick={() => toggle(t.id)}><span class="title">{turnTitle(t, nodes)}</span><svg class="chev" class:open
                viewBox="0 0 16 16" aria-hidden="true"><path d="M4.5 6.25 8 9.75l3.5-3.5" /></svg></button>
            {#each lines as line (line)}<span class="line">{line}</span>{/each}
            {#if waiting.has(t.tip) && agent?.held[t.tip] && HELD_WORDS[agent.held[t.tip]]}
              <span class="line">{HELD_WORDS[agent.held[t.tip]]}</span>
            {/if}
            {#if open}
              {#if t.why && t.why !== t.title}<p class="why">{t.why}</p>{/if}
              {#if t.reason}<p class="why">You said: {t.reason}</p>{/if}
              {#if t.freed || t.held}<span class="line">{[t.freed ? `${t.freed} freed` : "", t.held ? `${t.held} fixed` : ""]
                .filter(Boolean).join(", ")}</span>{/if}
              <ul class="made">
                {#each t.nodes as id (id)}
                  {@const n = nodes.get(id)}
                  {#if n}<li><span>{nodeName(n)}</span>{#if n.rwp != null}<span class="num">{rwpText(n.rwp)}</span>{/if}</li>{/if}
                {/each}
              </ul>
            {/if}
            {#if waiting.has(t.tip)}
              <span class="acts" data-answers={t.tip}>
                <button class="ghost" aria-pressed={compared === t.tip} disabled={busy && compared !== t.tip}
                  title="Overlay the proposed fit on the pattern" onclick={() => compare(t)}>Compare</button>
                <button class="ghost" disabled={busy || applying || acting} onclick={() => answer(t, "accept")}
                  title={`Make it the current step\nref.checkout("${t.tip}")`}>Accept</button>
                <button class="ghost" disabled={acting} onclick={(e) => askWhy(e, t, "decline")}
                  title="Keep your own fit, and say why if you like. The proposal stays in History">Decline…</button>
              </span>
            {:else if t.tip === agent?.taken?.node}
              <span class="acts">
                <button class="ghost" aria-pressed={compared === other(t)} disabled={busy && compared !== other(t)}
                  title="Overlay your own fit on the pattern" onclick={() => compare(t)}>Compare</button>
                <button class="ghost" disabled={busy || applying || acting} onclick={(e) => askWhy(e, t, "go_back")}
                  title={`Return to your own step. The agent's stays in History\nref.checkout("${agent.taken.from}")`}>Go back…</button>
              </span>
            {/if}
          </div>
          <span class="end">{#if t.rwp_after !== null}<span class="num">{changeText(t.rwp_before, t.rwp_after)}</span>{/if}
            {#if state}<span class="state">{state}</span>{/if}</span>
        </div>
      {:else if "note" in item}
        <div class="row note" data-note={item.note.id}>
          <span class="who">You</span>
          <div class="what"><span class="words">{item.note.text}</span>
            {#if item.note.two_theta}<span class="line">{rangeText(item.note.two_theta)}</span>{/if}</div>
          <span class="end"><span class="state" title={item.note.read ? "Your agent has it"
            : "Your agent gets it when it next looks"}>{item.note.read ? "read" : "sent"}</span></span>
        </div>
      {:else}
        {@const last = item.rows[item.rows.length - 1]}
        <div class="row off" data-row={item.rows[0].id}>
          <span class="who">Agent</span>
          <div class="what"><span class="words">{rowsText(item.rows)}</span>
            {#if last.title && last.stopped}<span class="line">{last.title}</span>{/if}</div>
          <span class="end">{#if last.rwp != null}<span class="num">{rwpText(last.rwp)}</span>{/if}<span
            class="state">{last.kind === "no_proposal" ? "no proposal" : "not proposed"}</span></span>
        </div>
      {/if}
    {/each}
    {#if working}
      <div class="row now">
        <span class="who">Agent</span>
        <div class="what"><span class="words">{doing?.title ?? "Fitting"}</span>
          {#if live}<span class="line">{liveText(live)}</span>{/if}</div>
        <span class="end">{#if live}{@const run = live.id}<button class="ghost" disabled={live.stopping || stopping === run}
          title="Ask the agent's fit to stop" onclick={() => stop(run)}
          >{live.stopping || stopping === run ? "Stopping" : "Stop"}</button>{/if}</span>
      </div>
    {/if}
  </div>

  {#if refusal}<p class="refusal" role="alert">{refusal}</p>{/if}
  {#if attached}
    <form class="say" onsubmit={(e) => { e.preventDefault(); void send(); }}>
      <textarea class="textfield" rows="2" aria-label="Note to the agent" placeholder="Note to the agent"
        bind:value={draft} onkeydown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); void send(); }
        }} title={tip("Type a note for the agent to read", "enter")}></textarea>
      <!-- its own line always, so a zoom moves nothing -->
      <span class="with">{range ? `Goes with ${rangeText(range)}, the range in view` : ""}</span>
      <button class="ghost" disabled={!draft.trim() || acting} title={"Send the note\nEnter"}>Send</button>
    </form>
  {:else if agent}
    <p class="start">Ask your coding agent to work in this window.
      It reaches it with <code>rietx.gui.attach()</code>.</p>
  {/if}
</div>

{#if menuAt}
  <Menu at={menuAt} label="What an agent's proposal does" anchor={control} onclose={() => (menuAt = null)}
    items={menuRows()} onchoose={runMenuRow} />
{/if}

{#if declining}
  {@const asked = declining}
  <Ask at={asked.at} label="Say why" fields={[{ id: "reason", label: "Reason, if any", value: "" }]}
    submit={asked.answer === "decline" ? "Decline" : "Go back"}
    onsubmit={(v) => answer(asked.turn, asked.answer, v.reason.trim())} onclose={() => (declining = null)} />
{/if}

<style>
  .agent {
    display: flex;
    flex-direction: column;
    height: 100%;
    min-height: 0;
  }

  .top {
    flex: none;
    display: flex;
    align-items: center;
    gap: var(--s2);
    padding: 4px 8px 4px 16px;
    border-bottom: 1px solid var(--line);
  }

  .doing {
    flex: 1 1 0;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .list {
    flex: 1 1 0;
    min-height: 0;
    overflow-y: auto;
    padding: 4px 0;
  }

  .row {
    display: grid;
    grid-template-columns: 4em minmax(0, 1fr) auto;
    column-gap: var(--s2);
    align-items: baseline;
    padding: 5px 12px 5px 16px;
  }

  .row.here {
    background: color-mix(in srgb, var(--accent) 12%, var(--panel));
  }

  .who,
  .state,
  .line,
  .with,
  .start,
  .row.off {
    color: var(--muted);
  }

  .what {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 2px;
    min-width: 0;
  }

  /* the chevron follows the title's last word, so titles keep one left edge */
  .pick {
    text-align: left;
    white-space: normal;
    overflow-wrap: anywhere;
  }

  .pick .chev {
    width: 14px;
    height: 14px;
    margin-left: 4px;
    vertical-align: -2px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.4;
    transform: rotate(-90deg);
  }

  .pick .chev.open {
    transform: none;
  }

  .words {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }

  .why {
    margin: 2px 0;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }

  .made {
    align-self: stretch;
    margin: 0;
    padding: 0;
    list-style: none;
    color: var(--muted);
  }

  .made li {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: var(--s2);
  }

  .end {
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    gap: 2px;
    white-space: nowrap;
  }

  .acts {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin: 4px 0 2px;
  }

  .acts button[aria-pressed="true"] {
    background: var(--hover);
  }

  .say {
    flex: none;
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    align-items: center;
    gap: 6px var(--s2);
    padding: 8px 12px 8px 16px;
    border-top: 1px solid var(--line);
  }

  .say textarea {
    grid-column: 1 / -1;
    resize: none;
  }

  .with {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .start,
  .refusal {
    flex: none;
    margin: 0;
    padding: 8px 12px 8px 16px;
    border-top: 1px solid var(--line);
  }

  .refusal {
    color: var(--bad);
  }
</style>
