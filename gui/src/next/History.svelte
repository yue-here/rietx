<script lang="ts">
  /**
   * The right panel's History tab (WP-2211, WP-2417): every node of the
   * project's history, oldest first and the newest at the bottom, as a graph of
   * lanes or as a table (the maintainer's ruling of 2026-11-21 on question 1,
   * Graph by default). Both views share the row actions and the node's menu.
   *
   * A row's words wrap and its Rwp and buttons do not: they stand at the
   * panel's right edge at every width, and a note runs under them.
   *
   * - **Compare** overlays a node's fit on the Pattern graph, through
   *   `GET /api/history/curves`, which replays the node. One node at a time;
   *   a second press clears it. It changes nothing, so it echoes nothing.
   * - **Restore** loads a node's values into the action bar as pending edits
   *   (`./history.ts:restorePlan`). Nothing is written until Apply. A node
   *   whose model differs from the working one cannot be loaded that way, and
   *   the refusal offers Make current instead.
   * - **The node's menu** (right-click, or the context-menu key on a focused
   *   row) holds the verbs that act at once, in plain words (question 5):
   *   Make current, Name…, Note… and Branch from here. Each tooltip says what
   *   the click does with the Python call on its second line, and the Console
   *   echoes the call. Compare values… opens the diff pane.
   * - **A click on a row opens it**, as in the Agent tab: its details under
   *   it, with Make current and Compare values… in the open, since a menu on
   *   right-click is found by nobody who was not told. Compare values… opens
   *   the values that differ between that node and another, the current one by
   *   default, beside the list at 640 px (question 7, ruled 2026-12-01) or in
   *   its place; × returns to the list. Neither writes anything, so neither
   *   echoes.
   */
  import Facts from "../Facts.svelte";
  import { tick } from "svelte";
  import { api } from "../api";
  import type { LineKind } from "./console";
  import { normalize, type ParamRow } from "../lib/table";
  import Ask, { type AskField } from "./Ask.svelte";
  import Menu, { type MenuAt, type MenuEntry } from "./Menu.svelte";
  import {
    DIFF_W, answerText, diffMetrics, freeText, gofText, lanes, nodeFacts, NARROW_W, noteText, paneSpot, restoreCount, restorePlan, ROW_PX,
    nodeName, overlay, rwpText, stepName, WIDE_W, whenText, type HistoryNode, type HistoryPayload, type Overlay, type RestorePlan,
  } from "./history";
  import {
    DIFF_CAP, diffRows, formatDelta, formatPercent, formatSide, laneColor, passVerdict,
  } from "../lib/history";
  import type { Watch } from "./watch";

  let {
    head,
    stamp = 0,
    busy = false,
    applying = false,
    compared = null,
    say,
    oncompare,
    onrestore,
    onmoved,
    watch = null,
    onshow = () => {},
  }: {
    /** the working state's node: the list re-reads when it moves */
    head: string | null;
    /** rises when an agent's proposal adds steps, or is answered */
    stamp?: number;
    busy?: boolean;
    /** the window's edits are on their way: a step taken now would move what
     *  they, or the run after them, start from (WP-2378) */
    applying?: boolean;
    /** the node whose fit is overlaid on the pattern */
    compared?: string | null;
    say: (kind: LineKind, text: string, script?: string | null) => void;
    /** overlay a node's curve, or clear it with null */
    oncompare: (compare: Overlay | null) => void;
    /** put a node's values into the pending edits */
    onrestore: (plan: RestorePlan) => void;
    /** the head moved from `from` to `node`: the window re-reads the
     *  project, and ⌘Z does not take this move back (`undo.ts`) */
    onmoved: (node: string, from: string | null) => void;
    /** set while the window watches another process's project (WP-2391):
     *  `head` is then the node on screen, the project's own is the current
     *  one, and a row offers Show where an editing window offers Restore */
    watch?: Watch | null;
    /** show one node, or follow the newest again with null */
    onshow?: (node: string | null) => void;
  } = $props();

  /** a view choice kept for the session, like the panels' layout */
  let view = $state<"graph" | "table">("graph");
  let payload = $state.raw<HistoryPayload | null>(null);
  let error = $state("");
  let note = $state("");
  let menu = $state<{ at: MenuAt; node: HistoryNode } | null>(null);
  let ask = $state<{ at: { x: number; y: number }; node: HistoryNode; verb: "name" | "note" | "branch" } | null>(null);
  let loading = 0;

  const nodes = $derived(payload?.nodes ?? []);
  const current = $derived(payload?.head ?? null);
  /** The middle of each row's first line, measured, since a row is as tall as
   *  its words and its details; null until a browser has laid them out. */
  let rowAt = $state.raw<number[] | null>(null);
  const drawn = $derived(lanes(nodes, rowAt));
  const byId = $derived(new Map(nodes.map((n) => [n.id, n])));

  /** The opened row, whose details show under it. */
  let picked = $state<string | null>(null);

  /** The diff pane: `diffOf` against `against`, the current node when null. */
  let diffOf = $state<string | null>(null);
  let against = $state<string | null>(null);
  let diff = $state.raw<Record<string, Array<number | string | null>> | null>(null);
  /** The pair the drawn rows answer, which the table's header names: until a
   *  new pair's answer arrives, the rows are still the old pair's. */
  let pair = $state<[string, string]>(["", ""]);
  let diffError = $state("");
  let query = $state("");
  const other = $derived(against ?? current);
  const drows = $derived(diff ? diffRows(diff, query) : []);
  let diffing = 0;

  // a node the history no longer holds, after another project opened; and a
  // diffed node made current, whose diff against itself would be empty
  $effect(() => {
    if (!payload) {
      if (diffOf) closeDiff();
      return;
    }
    if (picked && !byId.has(picked)) picked = null;
    if (against && !byId.has(against)) against = null;
    if (diffOf && (!byId.has(diffOf) || diffOf === other)) closeDiff();
  });

  /** The list, and the current step whose row it last brought into view. */
  let list = $state<HTMLElement>();
  let kept: string | null = null;

  // a long history opens at the current step, and follows it while its row is
  // on screen; a person reading elsewhere in the list is left there
  $effect(() => {
    void nodes;
    if (!list || !tabW || !current || current === kept) return;
    const row = (id: string | null) => list!.querySelector(`[data-node="${id}"]`);
    const was = kept && row(kept)?.getBoundingClientRect();
    const box = list.getBoundingClientRect();
    kept = current;
    if (!was || (was.bottom > box.top && was.top < box.bottom)) row(current)?.scrollIntoView({ block: "nearest" });
  });

  // the pair re-reads when either side changes, or the current node moves
  $effect(() => {
    const a = diffOf, b = other;
    void payload;
    if (a && b && a !== b) void loadDiff(a, b);
  });

  async function loadDiff(a: string, b: string) {
    const seq = ++diffing;
    try {
      const answer = await api.historyDiff(a, b);
      if (seq !== diffing) return;
      diff = answer.diff;
      pair = [a, b];
      diffError = "";
    } catch (exc) {
      if (seq !== diffing) return;
      diff = null;
      diffError = (exc as Error).message;
    }
  }

  /** The diffed node is picked too, so × returns to its details. */
  function openDiff(node: HistoryNode) {
    const same = diffOf === node.id && against === null;
    picked = node.id;
    diffOf = node.id;
    against = null;
    diff = null;
    diffError = "";
    query = "";
    // the same pair again changes no state the effect reads, so it asks here
    if (same && current && current !== node.id) void loadDiff(node.id, current);
  }

  function closeDiff() {
    ++diffing;
    diffOf = null;
    against = null;
    diff = null;
    diffError = "";
  }

  /** The tab's width, which says where the diff goes and how a row is drawn. */
  let tabW = $state(0);
  const spot = $derived(paneSpot(tabW));
  const listW = $derived(diffOf && spot === "beside" ? tabW - DIFF_W : tabW);
  const narrow = $derived(listW > 0 && listW < NARROW_W);
  /** the numbers a row has room for; its details hold them all */
  const wide = $derived(!listW || listW >= WIDE_W);

  let graph = $state<HTMLElement | undefined>();
  function measure() {
    if (!graph?.offsetParent) return; // folded away: nothing is laid out
    const at = [...graph.querySelectorAll<HTMLElement>(":scope > .grow > .id")].map((id) => id.offsetTop + id.offsetHeight / 2);
    if (!rowAt || at.length !== rowAt.length || at.some((y, i) => y !== rowAt![i])) rowAt = at;
  }
  $effect(() => {
    if (!graph) return;
    // the words of one row can change without the list's height changing
    const sized = new ResizeObserver(measure);
    sized.observe(graph);
    return () => sized.disconnect();
  });
  $effect(() => {
    void [nodes, picked, current, narrow];
    void tick().then(measure);
  });

  const toggle = (node: HistoryNode) => (picked = picked === node.id ? null : node.id);

  /** A click on a row opens or closes it. A click on one of its buttons, or in
   *  the details, where words are selected to copy, does neither. */
  function pick(event: MouseEvent, node: HistoryNode) {
    if ((event.target as HTMLElement).closest("button, .dt")) return;
    toggle(node);
  }

  async function load() {
    const seq = ++loading;
    try {
      const answer = (await api.history()) as HistoryPayload;
      if (seq !== loading) return;
      payload = answer;
      error = "";
    } catch (exc) {
      if (seq !== loading) return;
      payload = null;
      error = (exc as Error).message;
    }
  }

  $effect(() => {
    void head;
    // the other process writes while an older step is shown
    void watch?.live_head;
    void watch?.reads;
    void stamp;
    load();
  });

  // a compared node the history no longer holds, after another project opened
  $effect(() => {
    if (compared && payload && !payload.nodes.some((n) => n.id === compared)) oncompare(null);
  });

  /** The last Compare pressed: an earlier press's answer arriving after it
   *  is dropped, or it would draw a node the buttons do not show pressed. */
  let comparing = 0;

  async function compare(node: HistoryNode) {
    note = "";
    const seq = ++comparing;
    if (compared === node.id) {
      oncompare(null);
      return;
    }
    try {
      const drawn = await overlay(node);
      if (seq !== comparing) return;
      oncompare(drawn);
    } catch (exc) {
      if (seq !== comparing) return;
      note = `Compare refused:${(exc as Error).message}`;
    }
  }

  async function restore(node: HistoryNode) {
    note = "";
    if (!current || node.id === current) return;
    let plan: RestorePlan;
    try {
      const [diff, params] = await Promise.all([api.historyDiff(node.id, current), api.params()]);
      plan = restorePlan(diff.diff, normalize(params.parameters) as ParamRow[]);
    } catch (exc) {
      note = `Restore refused: ${(exc as Error).message}`;
      return;
    }
    if (plan.missing.length) {
      const n = plan.missing.length;
      note = `${node.id} has a different model: ${n} parameter${n === 1 ? "" : "s"} exist in only one of the two`
        + ` (${plan.missing.slice(0, 3).join(", ")}${n > 3 ? ", …" : ""}). Make current loads it whole.`;
      offer = node.id;
      return;
    }
    const count = restoreCount(plan);
    if (!count) {
      note = `${node.id} has the working values already.`;
      return;
    }
    onrestore(plan);
    // the edits land on a tab that is not up, so the list says what the press did
    note = `${node.id}'s values are ${count} pending edit${count === 1 ? "" : "s"} now. Apply or Refine sets them.`;
    say("comment", `# ${node.id}'s values loaded as ${count} pending edit${count === 1 ? "" : "s"}; Apply sets them`);
  }

  /** The node a refused Restore offers to make current, in the note's button. */
  let offer = $state<string | null>(null);
  $effect(() => {
    if (!note) offer = null;
  });

  async function makeCurrent(id: string) {
    note = "";
    // read before the call: the run frame may report the move first
    const from = head;
    try {
      await api.checkout(id);
      say("call", `ref.checkout(${JSON.stringify(id)})`);
      onmoved(id, from);
    } catch (exc) {
      note = (exc as Error).message;
    }
  }

  function openMenu(event: MouseEvent | KeyboardEvent, node: HistoryNode) {
    event.preventDefault();
    const box = (event.currentTarget as HTMLElement).getBoundingClientRect();
    const at = event instanceof MouseEvent && event.clientX
      ? { x: event.clientX, y: event.clientY } : { x: box.left + 24, y: box.bottom };
    menu = { at, node };
  }

  function rowKey(event: KeyboardEvent, node: HistoryNode) {
    if (event.key === "ContextMenu" || (event.key === "F10" && event.shiftKey)) openMenu(event, node);
    else if ((event.key === "Enter" || event.key === " ") && event.target === event.currentTarget) {
      event.preventDefault();
      toggle(node);
    }
  }

  /** The newest step is followed, never pinned: the next one takes its place. */
  function show(node: HistoryNode) {
    onshow(node.id === current ? null : node.id);
  }

  const call = (id: string) => JSON.stringify(id);

  function menuItems(node: HistoryNode): MenuEntry[] {
    const isHead = node.id === current;
    if (watch) return [
      { id: "values", label: "Compare values…", disabled: isHead,
        title: isHead ? "This is the current state" : "Show which values differ from the current state" },
      { id: "show", label: "Show this step", disabled: node.id === head },
    ];
    return [
      { id: "values", label: "Compare values…", disabled: isHead,
        title: isHead ? "This is the current state"
          : `Show which values differ from the current state\np.history.diff(${call(node.id)}, ${call(current ?? "")})` },
      "-",
      { id: "current", label: "Make current", disabled: busy || applying || isHead,
        title: isHead ? "This is the current state"
          : `Make this the working state now\nref.checkout(${call(node.id)})` },
      { id: "branch", label: "Branch from here…", disabled: busy || applying,
        title: `Make this current and name it: the next run starts a branch here\nref.checkout(${call(node.id)})` },
      "-",
      { id: "name", label: "Name…", disabled: busy,
        title: `Give this node a name\np.history.tag(${call(node.id)}, "…")` },
      { id: "note", label: "Note…", disabled: busy,
        title: `Write a note on this node\np.history.annotate(${call(node.id)}, label="…")` },
    ];
  }

  function choose(id: string) {
    const target = menu;
    if (!target) return;
    if (id === "values") openDiff(target.node);
    else if (id === "show") show(target.node);
    else if (id === "current") void makeCurrent(target.node.id);
    else ask = { at: target.at, node: target.node, verb: id as "name" | "note" | "branch" };
  }

  const askFields = (a: NonNullable<typeof ask>): AskField[] =>
    a.verb === "note"
      ? [{ id: "text", label: "Note", value: a.node.label ?? "" }]
      : [{ id: "text", label: "Name", value: "" }];

  async function submitAsk(values: Record<string, string>): Promise<string> {
    const a = ask;
    if (!a) return "";
    const text = (values.text ?? "").trim();
    const id = a.node.id;
    try {
      if (a.verb === "note") {
        await api.annotate(id, { label: text });
        say("call", `p.history.annotate(${call(id)}, label=${JSON.stringify(text)})`);
        await load();
      } else if (a.verb === "name") {
        if (!text) return "A name is needed";
        await api.tag(id, text);
        say("call", `p.history.tag(${call(id)}, ${JSON.stringify(text)})`);
        await load();
      } else {
        const from = head;
        await api.branch(id, text);
        if (text) say("call", `p.history.tag(${call(id)}, ${JSON.stringify(text)})`);
        say("call", `ref.checkout(${call(id)})`);
        onmoved(id, from);
      }
      return "";
    } catch (exc) {
      return (exc as Error).message;
    }
  }
</script>

{#snippet actions(node: HistoryNode)}
  {#if node.kind !== "root"}
    <!-- a curve is a replay, refused while a run is in flight; taking one off is not -->
    <button class="ib words act" aria-pressed={compared === node.id} disabled={busy && !watch && compared !== node.id}
      title="Overlay this fit on the pattern" onclick={() => compare(node)}>Compare</button>
    {#if !watch}
    <button class="ib words act" disabled={busy || node.id === current} title={node.id === current
      ? "This is the current state" : "Load this fit's values as pending edits"}
      onclick={() => restore(node)}>Restore</button>
    {/if}
  {/if}
  {#if watch}
    <button class="ib words act" aria-pressed={node.id === head}
      title="Show this step in every panel" onclick={() => show(node)}>Show</button>
  {/if}
{/snippet}

{#snippet step(node: HistoryNode)}
  {@const said = answerText(node, byId, current)}
  {stepName(node)}{#each node.tags as tag (tag)}<span class="tag muted">{tag}</span>{/each}{#if node.id === current}<span
    class="cur-mark muted">current</span>{/if}{#if said}<span class="cur-mark muted">{said}</span>{/if}
{/snippet}

{#snippet details(n: HistoryNode)}
  <section class="dt" aria-label="Node details">
    {#if noteText(n) !== n.label}<p class="whole">{noteText(n)}</p>{/if}
    {#if n.label}<p class="whole">{n.label}</p>{/if}
    <div class="facts"><Facts facts={nodeFacts(n)} /></div>
    <p class="mono call">{n.api_call}</p>
    {#if passVerdict(n)}<p class="muted">{passVerdict(n)}.</p>{/if}
    {#each n.diagnostics as d, i (i)}
      <p class="dg"><span class="code" data-level={d.level}>{d.code}</span> {d.message}{#if d.where?.length}{" "}<span
        class="mono muted">{d.where.slice(0, 3).join(" ")}{d.where.length > 3 ? " …" : ""}</span>{/if}</p>
    {:else}
      <p class="muted">No diagnostics</p>
    {/each}
    {#if n.id !== current}
      <p class="more">
        {#if !watch}<button class="ghost" disabled={busy || applying} onclick={() => makeCurrent(n.id)}
          title={`Make this the working state now\nref.checkout(${call(n.id)})`}>Make current</button>{/if}
        <button class="ghost" onclick={() => openDiff(n)}
          title="Show which values differ from the current state">Compare values…</button>
      </p>
    {/if}
  </section>
{/snippet}

{#snippet diffPane(a: HistoryNode | null)}
  <div class="dv">
    <div class="dvhead">
      <span class="pair">{a ? nodeName(a) : diffOf} against</span>
      <select aria-label="Compare against" value={other ?? ""}
        onchange={(e) => { const v = (e.currentTarget as HTMLSelectElement).value; against = v === current ? null : v; }}
        title="Choose the state to compare against">
        {#each nodes as n (n.id)}
          {#if n.id !== diffOf}
            <option value={n.id}>{nodeName(n)}{n.id === current ? " (current)" : ""}</option>
          {/if}
        {/each}
      </select>
      <span class="spacer"></span>
      <input class="filt" placeholder="filter" bind:value={query} aria-label="Filter parameters"
        title="Show only the parameters whose name has these letters" />
      <button class="ib words" aria-label="Close" title="Back to the list"
        onclick={closeDiff}>×</button>
    </div>
    {#if diffError}
      <p class="muted dvm">{diffError}</p>
    {:else if diff}
      <div class="dvm"><Facts inline facts={diffMetrics(byId.get(pair[0]) ?? null, byId.get(pair[1]) ?? null,
        drows.length, DIFF_CAP)} /></div>
      <div class="dscroll">
        <table class="dtab">
          <thead><tr><th>Parameter</th><th class="num">{pair[0]}</th><th class="num">{pair[1]}</th>
            <th class="num">Δ</th><th class="num">Δ %</th></tr></thead>
          <tbody>
            {#each drows.slice(0, DIFF_CAP) as r (r.path)}
              <tr><td class="mono path" title={r.path}><span>{r.path}</span></td>
                <td class="num mono muted">{formatSide(r.path, r.a)}</td>
                <td class="num mono">{formatSide(r.path, r.b)}</td>
                <td class="num mono">{formatDelta(r.path, r.delta)}</td>
                <td class="num mono muted">{formatPercent(r.a, r.delta)}</td></tr>
            {/each}
          </tbody>
        </table>
      </div>
    {/if}
  </div>
{/snippet}

<div class="htop">
  <span class="many">{nodes.length ? `${nodes.length} step${nodes.length === 1 ? "" : "s"}` : ""}</span>
  <span class="segmented hview" role="group" aria-label="History view">
    {#each [["graph", "Graph", "Draw the nodes as lanes"], ["table", "Table", "List the nodes with their numbers"]] as [id, label, words] (id)}
      <button class:on={view === id} aria-pressed={view === id} title={words}
        onclick={() => (view = id as "graph" | "table")}>{label}</button>
    {/each}
  </span>
</div>
<div class="hwrap" bind:clientWidth={tabW} style:--diff-w="{DIFF_W}px">
<div class="hlist" class:gone={diffOf && spot === "over"}>
<div class="history" class:narrow bind:this={list}>
  {#if error}
    <p class="empty muted">{error}</p>
  {:else if view === "table"}
    <table class="hist">
      <thead>
        <tr><th>Node</th><th>Step</th><th class="num">Rwp</th>{#if wide}<th class="num">GoF</th>
          <th class="num">Free</th><th>When</th>{/if}<th><span class="sr">Actions</span></th></tr>
      </thead>
      <tbody>
        {#each nodes as node (node.id)}
          <tr class:cur={node.id === current} class:cmp={node.id === compared && node.id !== current}
            class:sel={node.id === picked} aria-selected={node.id === picked}
            title={node.api_call} tabindex="0" data-node={node.id} onclick={(e) => pick(e, node)}
            oncontextmenu={(e) => openMenu(e, node)} onkeydown={(e) => rowKey(e, node)}>
            <td>{node.id}</td>
            <td class="what">{@render step(node)}{#if noteText(node) && node.id !== picked}<span class="note-text">{noteText(node)}</span>{/if}</td>
            <td class="num mono">{rwpText(node.rwp)}</td>
            {#if wide}<td class="num mono">{gofText(node.gof)}</td>
            <td class="num mono">{freeText(node.n_free)}</td>
            <td class="when mono">{whenText(node.created_utc)}</td>{/if}
            <td class="acts"><span>{@render actions(node)}</span></td>
          </tr>
          {#if node.id === picked}<tr class="opened"><td colspan={wide ? 7 : 4}>{@render details(node)}</td></tr>{/if}
        {/each}
      </tbody>
    </table>
  {:else}
    <div class="graph" bind:this={graph} style:--lanes="{drawn.width}px" style:--row="{ROW_PX}px">
      <svg class="rails" width={drawn.width} height={drawn.height} aria-hidden="true">
        {#each drawn.paths as p (p.key)}
          <path d={p.d} stroke={laneColor(p.lane)} class:merge={p.merge} />
        {/each}
        {#each nodes as node (node.id)}
          {@const dot = drawn.dots.get(node.id)}
          {#if dot}
            <circle cx={dot.x} cy={dot.y} r={node.id === current ? 4.5 : 3.5}
              fill={node.id === current ? laneColor(dot.lane) : "var(--panel)"} stroke={laneColor(dot.lane)} />
          {/if}
        {/each}
      </svg>
      {#each nodes as node (node.id)}
        <div class="grow" class:cur={node.id === current} class:cmp={node.id === compared && node.id !== current}
          class:sel={node.id === picked} aria-selected={node.id === picked}
          title={node.api_call} tabindex="0" role="row" data-node={node.id} onclick={(e) => pick(e, node)}
          oncontextmenu={(e) => openMenu(e, node)} onkeydown={(e) => rowKey(e, node)}>
          <span class="id">{node.id}</span>
          <span class="what">{@render step(node)}</span>
          <span class="num mono">{rwpText(node.rwp)}</span>
          {#if node.kind !== "root" || watch}<span class="acts">{@render actions(node)}</span>{/if}
          {#if node.id === picked}{@render details(node)}{:else if noteText(node)}<span class="note-text">{noteText(node)}</span>{/if}
        </div>
      {/each}
    </div>
  {/if}
</div>

{#if note}
  <!-- floats over the list, so a refusal appearing moves no row -->
  <div class="hnote" role="status">
    <span>{note}</span>
    {#if offer}
      <button class="ghost" disabled={busy || applying} onclick={() => offer && makeCurrent(offer)}
        title={`Make this the working state now\nref.checkout(${call(offer)})`}>Make current</button>
    {/if}
    <button class="ib words" aria-label="Dismiss" onclick={() => (note = "")} title="Dismiss this message">×</button>
  </div>
{/if}
</div>

{#if diffOf}
  <aside class="side" class:over={spot === "over"} aria-label="Compare values">{@render
    diffPane(byId.get(diffOf) ?? null)}</aside>
{/if}
</div>

{#if menu}
  <Menu at={menu.at} items={menuItems(menu.node)} label="Node {menu.node.id}"
    onchoose={choose} onclose={() => (menu = null)} />
{/if}

{#if ask}
  <Ask at={ask.at} label={ask.verb === "note" ? "Note" : ask.verb === "name" ? "Name" : "Branch from here"}
    fields={askFields(ask)} submit={ask.verb === "branch" ? "Branch" : "Save"}
    onsubmit={submitAsk} onclose={() => (ask = null)} />
{/if}

<style>
  .htop {
    flex: none;
    display: flex;
    align-items: center;
    gap: var(--s2);
    padding: 4px 12px 4px 16px;
    border-bottom: 1px solid var(--line);
  }

  .many {
    flex: 1 1 0;
    min-width: 0;
    color: var(--muted);
  }

  .hwrap {
    display: flex;
    flex: 1;
    min-height: 0;
  }

  /* the list and the note floating over it; the diff beside it never takes
     the width its rows need (`./history.ts:paneSpot`) */
  .hlist {
    position: relative;
    display: flex;
    flex-direction: column;
    flex: 1 1 auto;
    min-width: 0;
  }

  .hlist.gone {
    display: none;
  }

  .history {
    flex: 1;
    min-height: 0;
    overflow: hidden auto;
  }

  .empty {
    margin: 0;
    padding: 8px 12px;
  }

  table.hist {
    width: 100%;
    border-collapse: collapse;
  }

  .hist th {
    position: sticky;
    top: 0;
    z-index: 1;
    height: 30px;
    padding: 0 12px 0 0;
    background: var(--bg);
    font-weight: 400;
    color: var(--muted);
    text-align: left;
    white-space: nowrap;
    border-bottom: 1px solid var(--line);
  }

  .hist td {
    height: 30px;
    padding: 4px 12px 4px 0;
    border-top: 1px solid var(--line);
    vertical-align: baseline;
    white-space: nowrap;
  }

  .hist tr.opened td {
    padding: 0 12px;
    border-top: 0;
    white-space: normal;
  }

  .hist td:first-child,
  .hist th:first-child {
    padding-left: 12px;
  }

  .hist .num {
    text-align: right;
  }

  .hist tr.cur td,
  .graph .grow.cur {
    background: color-mix(in srgb, var(--accent) 12%, var(--panel));
  }

  .hist tr.cmp td,
  .graph .grow.cmp {
    background: color-mix(in srgb, var(--hover) 60%, transparent);
  }

  /* the words give and nothing beside them does, so no name or note can move
     a button (Yue, 2026-12-23, WP-2417) */
  .what,
  .hist td.what {
    min-width: 0;
    white-space: normal;
    overflow-wrap: anywhere;
  }

  .hist td.what {
    width: 100%;
  }

  .hist tr.sel td:first-child,
  .graph .grow.sel {
    box-shadow: inset 3px 0 0 var(--accent);
  }

  .when {
    color: var(--muted);
  }

  .acts,
  .acts > span {
    display: flex;
    justify-content: flex-end;
    gap: 2px;
  }

  .hist td.acts {
    display: table-cell;
    padding-right: 8px;
  }

  .narrow .hist .acts > span {
    flex-direction: column;
  }

  .act[aria-pressed="true"] {
    border-color: var(--line-strong);
    background: var(--hover);
  }

  .cur-mark,
  .tag {
    margin-left: 8px;
  }

  /* on its own line, so the step's name keeps the width */
  .narrow :is(.cur-mark, .tag) {
    display: block;
    margin-left: 0;
  }

  /* a note under its step, three lines of it; an opened row gives it whole */
  .note-text {
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 3;
    line-clamp: 3;
    overflow: hidden;
    overflow-wrap: anywhere;
    color: var(--muted);
  }

  tr:focus-visible,
  .grow:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: -2px;
  }

  .sr {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }

  /* One grid for every row, each row a subgrid of it. The step name takes what
     is left, so Rwp and the buttons read down as columns at the panel's right
     edge. */
  /* `--rail-in` sets the rails in from the row's edge, where a picked row's
     accent bar stands (3px), so a node never touches the bar: 10px leaves the
     current node's ring 8px clear of it (Yue, 2026-12-18: "I don't like how
     the orange line highlight touches the graph node. There should definitely
     be some space between them") */
  .graph {
    --rail-in: 10px;
    position: relative;
    display: grid;
    grid-template-columns: calc(12px + var(--rail-in) + var(--lanes)) 6ch minmax(0, 1fr) auto auto;
    column-gap: 12px;
  }

  .rails {
    position: absolute;
    top: 0;
    left: calc(12px + var(--rail-in));
    overflow: visible;
  }

  .rails path {
    fill: none;
    stroke-width: 1.5;
  }

  .rails path.merge {
    stroke-dasharray: 3 3;
  }

  .rails circle {
    stroke-width: 1.5;
  }

  .grow {
    display: grid;
    grid-template-columns: subgrid;
    grid-column: 1 / -1;
    align-items: baseline;
    min-height: var(--row);
    box-sizing: border-box;
    padding: 1px 8px 1px 0;
  }

  /* as tall as a button, so a row without any has its words where the rest do */
  .grow > .id {
    grid-column: 2;
    line-height: calc(var(--row) - 2px);
  }

  .grow > .num {
    text-align: right;
    white-space: nowrap;
  }

  .grow > .note-text,
  .grow > .dt {
    grid-column: 3 / -1;
    margin-bottom: 4px;
  }

  /* too narrow for a step's name beside its numbers and its buttons: the
     buttons take the second line, at the same right edge */
  .narrow .graph {
    grid-template-columns: calc(12px + var(--rail-in) + var(--lanes)) 6ch minmax(0, 1fr) auto;
  }

  .narrow .grow > .acts {
    grid-column: 2 / -1;
  }

  .narrow .grow > .note-text,
  .narrow .grow > .dt {
    grid-column: 2 / -1;
  }

  .hnote {
    position: absolute;
    right: 12px;
    bottom: 8px;
    left: 12px;
    z-index: 2;
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 4px 4px 4px 12px;
    border: 1px solid var(--line);
    border-radius: var(--r-control);
    background: var(--panel);
    box-shadow: 0 4px 14px color-mix(in srgb, var(--fg) 14%, transparent);
  }

  .hnote > span {
    flex: 1;
  }

  /* the value diff at the tab's right, at 640 px (question 7, ruled 2026-12-01) */
  .side {
    flex: 0 0 var(--diff-w);
    min-width: 0;
    overflow: hidden;
    border-left: 1px solid var(--line);
    background: var(--panel);
  }

  /* the diff in the list's place, where the two cannot sit side by side */
  .side.over {
    flex: 1 1 auto;
    border-left: 0;
  }

  .dt {
    min-width: 0;
    padding: 4px 0 8px;
    cursor: auto;
  }

  .dt .whole {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }

  .dt .more {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin: 8px 0 0;
  }

  .dt .facts {
    margin: 0 0 6px;
  }

  .dt p {
    margin: 0 0 4px;
    overflow-wrap: anywhere;
  }

  .call {
    overflow-wrap: anywhere;
  }

  .code[data-level="warning"] {
    color: var(--warn);
  }

  .code[data-level="error"] {
    color: var(--bad);
  }

  .dv {
    display: flex;
    flex-direction: column;
    height: 100%;
    min-height: 0;
  }

  .dvhead {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 6px 12px 2px;
    white-space: nowrap;
  }

  .spacer {
    flex: 1;
  }

  /* a form field is control-sized in app.css; here it sits in a line of
     words, so it takes the words' size and ink */
  .dvhead select,
  .dvhead input {
    font-size: var(--text);
    color: inherit;
  }

  .filt {
    width: 14ch;
  }

  .dvm {
    margin: 0;
    padding: 2px 12px 6px;
  }

  .dscroll {
    flex: 1;
    min-height: 0;
    overflow: auto;
  }

  .dtab {
    border-collapse: collapse;
  }

  .dtab th {
    position: sticky;
    top: 0;
    height: 26px;
    padding: 0 12px 0 0;
    background: var(--panel);
    font-weight: 400;
    color: var(--muted);
    text-align: left;
    border-bottom: 1px solid var(--line);
  }

  .dtab td {
    height: 26px;
    padding: 0 12px 0 0;
    border-top: 1px solid var(--line);
    white-space: nowrap;
  }

  .dtab td:first-child,
  .dtab th:first-child {
    padding-left: 12px;
  }

  .dtab .num {
    text-align: right;
  }

  /* a table cell ignores max-width, so the span carries it; the path gives
     from its left, drawn rtl so its leaf survives (gui/CLAUDE.md, WP-1217) */
  .dtab .path > span {
    display: block;
    max-width: 30ch;
    overflow: hidden;
    text-overflow: ellipsis;
    direction: rtl;
    text-align: left;
  }
</style>
