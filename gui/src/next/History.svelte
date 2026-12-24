<script lang="ts">
  /**
   * The bottom panel's History tab (WP-2211): every node of the project's
   * history, oldest first and the newest at the bottom, as a graph of lanes
   * or as a table (the maintainer's ruling of 2026-11-21 on question 1, Graph
   * by default). Both views share the row actions and the node's menu.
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
   * - **The pane at the tab's right** (questions 6 and 7, ruled 2026-12-01)
   *   shows the clicked node's details, 440 px wide, the current node until a
   *   row is clicked (WP-2214 inventory row 155). Compare values… swaps it for
   *   the values that differ between that node and another, the current one
   *   by default, 640 px wide; × returns to the details (row 158). Neither
   *   writes anything, so neither echoes.
   */
  import Facts from "../Facts.svelte";
  import { tick } from "svelte";
  import { api } from "../api";
  import type { LineKind } from "./console";
  import { normalize, type ParamRow } from "../lib/table";
  import Ask, { type AskField } from "./Ask.svelte";
  import Menu, { type MenuAt, type MenuEntry } from "./Menu.svelte";
  import {
    DETAILS_W, DIFF_W, diffMetrics, freeText, gofText, lanes, nodeFacts, paneSpot, restoreCount, restorePlan,
    nodeName, overlay, rwpText, stepName, whenText, type HistoryNode, type HistoryPayload, type Overlay, type RestorePlan, ROW_PX,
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
    view = "graph",
    compared = null,
    say,
    oncount = () => {},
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
    view?: "graph" | "table";
    /** the node whose fit is overlaid on the pattern */
    compared?: string | null;
    say: (kind: LineKind, text: string, script?: string | null) => void;
    /** the node count, for the tab's label */
    oncount?: (n: number) => void;
    /** overlay a node's curve, or clear it with null */
    oncompare: (compare: Overlay | null) => void;
    /** put a node's values into the pending edits */
    onrestore: (plan: RestorePlan) => void;
    /** the head moved from `from` to `node`: the window re-reads the
     *  project, and ⌘Z does not take this move back (`undo.ts`) */
    /** `said`: the settings that came back with the step, in words */
    onmoved: (node: string, from: string | null, said: string) => void;
    /** set while the window watches another process's project (WP-2391):
     *  `head` is then the node on screen, the project's own is the current
     *  one, and a row offers Show where an editing window offers Restore */
    watch?: Watch | null;
    /** show one node, or follow the newest again with null */
    onshow?: (node: string | null) => void;
  } = $props();

  let payload = $state.raw<HistoryPayload | null>(null);
  let error = $state("");
  let note = $state("");
  let menu = $state<{ at: MenuAt; node: HistoryNode } | null>(null);
  let ask = $state<{ at: { x: number; y: number }; node: HistoryNode; verb: "name" | "note" | "branch" } | null>(null);
  let loading = 0;

  const nodes = $derived(payload?.nodes ?? []);
  const current = $derived(payload?.head ?? null);
  const drawn = $derived(lanes(nodes));
  const byId = $derived(new Map(nodes.map((n) => [n.id, n])));

  /** The node the details pane shows: the clicked one, else the current one. */
  let picked = $state<string | null>(null);
  const shown = $derived(byId.get(picked ?? "") ?? byId.get(current ?? "") ?? null);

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

  /** The tab's width, and the list's floor: the width its rows take whole,
   *  read off the rows drawn (their content laid out at its own width, then
   *  put back), so a longer step name raises it. */
  let tabW = $state(0);
  let floor = $state(0);
  let scroller = $state<HTMLElement | undefined>();
  const spot = $derived(paneSpot(tabW, floor, diffOf !== null));

  function measureFloor() {
    const rows = scroller?.firstElementChild as HTMLElement | null | undefined;
    // a list folded away has no width to read; it keeps the floor it had
    if (!rows || !rows.offsetParent) return;
    const { width, minWidth } = rows.style;
    rows.style.width = "max-content";
    rows.style.minWidth = "0";
    floor = Math.ceil(rows.getBoundingClientRect().width);
    rows.style.width = width;
    rows.style.minWidth = minWidth;
  }

  // the rows change, or the tab first gets a width (it mounts hidden while the
  // bottom panel is closed) or a new one
  $effect(() => {
    void nodes;
    void view;
    void current;
    void compared;
    void tabW;
    void tick().then(measureFloor);
  });

  $effect(() => {
    void document.fonts?.ready.then(measureFloor);
  });

  /** A click on a row shows its details; a click on one of its buttons does not. */
  function pick(event: MouseEvent, node: HistoryNode) {
    if ((event.target as HTMLElement).closest("button")) return;
    picked = node.id;
  }

  async function load() {
    const seq = ++loading;
    try {
      const answer = (await api.history()) as HistoryPayload;
      if (seq !== loading) return;
      payload = answer;
      error = "";
      oncount(answer.n_nodes);
    } catch (exc) {
      if (seq !== loading) return;
      payload = null;
      error = (exc as Error).message;
      oncount(0);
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
      const out = await api.checkout(id);
      say("call", `ref.checkout(${JSON.stringify(id)})`);
      onmoved(id, from, out.put_back ?? "");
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
      picked = node.id;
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
        const out = await api.branch(id, text);
        if (text) say("call", `p.history.tag(${call(id)}, ${JSON.stringify(text)})`);
        say("call", `ref.checkout(${call(id)})`);
        onmoved(id, from, out.put_back ?? "");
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
  {stepName(node)}{#each node.tags as tag (tag)}<span class="tag muted">{tag}</span>{/each}{#if node.label}<span
    class="note-text muted">{node.label}</span>{/if}{#if node.id === current}<span class="cur-mark muted">current</span>{/if}{#if node.notes?.proposal_answer === "declined"}<span
    class="cur-mark muted">declined</span>{/if}
{/snippet}

{#snippet details(n: HistoryNode)}
  <div class="dt">
    <h3 class="dth">{stepName(n)}{#if n.id === current}<span class="cur-mark muted">current</span>{/if}</h3>
    <div class="facts"><Facts facts={nodeFacts(n)} /></div>
    <p class="mono call">{n.api_call}</p>
    {#if passVerdict(n)}<p class="muted">{passVerdict(n)}.</p>{/if}
    {#if n.label}<p>Note: {n.label}</p>{/if}
    {#each n.diagnostics as d, i (i)}
      <p class="dg"><span class="code" data-level={d.level}>{d.code}</span> {d.message}{#if d.where?.length}{" "}<span
        class="mono muted">{d.where.slice(0, 3).join(" ")}{d.where.length > 3 ? " …" : ""}</span>{/if}</p>
    {:else}
      <p class="muted">No diagnostics</p>
    {/each}
  </div>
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
      <button class="ib words" aria-label="Close" title={spot === "over" ? "Back to the list" : "Back to the node's details"}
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

<div class="hwrap" bind:clientWidth={tabW} style:--details-w="{DETAILS_W}px" style:--diff-w="{DIFF_W}px">
<div class="hlist" class:gone={spot === "over"}>
<div class="history" bind:this={scroller}>
  {#if error}
    <p class="empty muted">{error}</p>
  {:else if view === "table"}
    <table class="hist">
      <thead>
        <tr><th>Node</th><th>Step</th><th class="num">Rwp</th><th class="num">GoF</th>
          <th class="num">Free</th><th>When</th><th><span class="sr">Actions</span></th></tr>
      </thead>
      <tbody>
        {#each nodes as node (node.id)}
          <tr class:cur={node.id === current} class:cmp={node.id === compared && node.id !== current}
            class:sel={node.id === shown?.id} aria-selected={node.id === shown?.id}
            title={node.api_call} tabindex="0" data-node={node.id} onclick={(e) => pick(e, node)}
            oncontextmenu={(e) => openMenu(e, node)} onkeydown={(e) => rowKey(e, node)}>
            <td>{node.id}</td>
            <td class="what">{@render step(node)}</td>
            <td class="num mono">{rwpText(node.rwp)}</td>
            <td class="num mono">{gofText(node.gof)}</td>
            <td class="num mono">{freeText(node.n_free)}</td>
            <td class="when mono">{whenText(node.created_utc)}</td>
            <td class="acts">{@render actions(node)}</td>
          </tr>
        {/each}
      </tbody>
    </table>
  {:else}
    <div class="graph" style:--lanes="{drawn.width}px">
      <svg class="rails" width={drawn.width} height={nodes.length * ROW_PX} aria-hidden="true">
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
          class:sel={node.id === shown?.id} aria-selected={node.id === shown?.id}
          title={node.api_call} tabindex="0" role="row" data-node={node.id} onclick={(e) => pick(e, node)}
          oncontextmenu={(e) => openMenu(e, node)} onkeydown={(e) => rowKey(e, node)}>
          <span class="id">{node.id}</span>
          <span class="what">{@render step(node)}</span>
          <span class="num mono">{rwpText(node.rwp)}</span>
          <span class="acts">{@render actions(node)}</span>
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
  <aside class="side wide" class:over={spot === "over"} aria-label="Compare values">{@render
    diffPane(byId.get(diffOf) ?? null)}</aside>
{:else if shown && spot === "beside"}
  <aside class="side" aria-label="Node details">{@render details(shown)}</aside>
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
  .hwrap {
    display: flex;
    flex: 1;
    min-height: 0;
  }

  /* the list and the note floating over it; the pane beside it never takes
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
    overflow: auto;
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
    padding: 0 12px 0 0;
    border-top: 1px solid var(--line);
    white-space: nowrap;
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

  .what {
    white-space: nowrap;
  }

  table.hist,
  .graph {
    min-width: max-content;
  }

  .hist tr.sel td:first-child,
  .graph .grow.sel {
    box-shadow: inset 3px 0 0 var(--accent);
  }

  .when {
    color: var(--muted);
  }

  .acts {
    text-align: right;
  }


  .act[aria-pressed="true"] {
    border-color: var(--line-strong);
    background: var(--hover);
  }

  .cur-mark,
  .tag,
  .note-text {
    margin-left: 8px;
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

  /* One grid for every row, each row a subgrid of it, so a column is as wide
     as its widest cell and Rwp and the row's actions sit beside the step name.
     Two rows then read across at a glance; the free width is the last track. */
  /* `--rail-in` sets the rails in from the row's edge, where a picked row's
     accent bar stands (3px), so a node never touches the bar: 10px leaves the
     current node's ring 8px clear of it (Yue, 2026-12-18: "I don't like how
     the orange line highlight touches the graph node. There should definitely
     be some space between them") */
  .graph {
    --rail-in: 10px;
    position: relative;
    display: grid;
    grid-template-columns: calc(var(--rail-in) + var(--lanes)) 6ch fit-content(48ch) 9ch auto 1fr;
    grid-auto-rows: 30px;
    column-gap: 12px;
    padding-left: 12px;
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
    align-items: center;
  }

  .grow > .id {
    grid-column: 2;
  }

  .grow > .num {
    text-align: right;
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

  /* the pane at the tab's right: a node's details at 440 px, the value diff
     at 640 px (questions 6 and 7, ruled 2026-12-01) */
  .side {
    flex: 0 0 var(--details-w);
    min-width: 0;
    overflow: auto;
    border-left: 1px solid var(--line);
    background: var(--panel);
  }

  .side.wide {
    flex-basis: var(--diff-w);
    overflow: hidden;
  }

  /* the diff in the list's place, where the two cannot sit side by side */
  .side.wide.over {
    flex: 1 1 auto;
    border-left: 0;
  }

  .dt {
    padding: 8px 12px;
  }

  .dt .facts {
    margin: 0 0 6px;
  }

  .dt p,
  .dt h3 {
    margin: 0 0 4px;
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
