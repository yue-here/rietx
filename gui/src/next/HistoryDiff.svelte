<script lang="ts">
  /**
   * The values that differ between a step and another, the current one unless
   * the person picks a different one (WP-2211, question 7 of its review). It
   * writes nothing, so the Console echoes nothing.
   */
  import Facts from "../Facts.svelte";
  import { api } from "../api";
  import { DIFF_CAP, diffRows, formatDelta, formatPercent, formatSide } from "../lib/history";
  import { diffMetrics, nodeName, type HistoryNode, type HistoryPayload } from "./history";

  let { of, payload, onclose }: {
    /** the step compared */
    of: string;
    payload: HistoryPayload;
    onclose: () => void;
  } = $props();

  const nodes = $derived(payload.nodes);
  const byId = $derived(new Map(nodes.map((n) => [n.id, n])));
  /** the step it is held against, or null for the current one, whichever that is */
  let against = $state<string | null>(null);
  const other = $derived(against ?? payload.head);
  let diff = $state.raw<Record<string, Array<number | string | null>> | null>(null);
  /** The pair the drawn rows answer, which the table's header names: until a
   *  new pair's answer arrives, the rows are still the old pair's. */
  let pair = $state<[string, string]>(["", ""]);
  let error = $state("");
  let query = $state("");
  const rows = $derived(diff ? diffRows(diff, query) : []);
  let asking = 0;

  $effect(() => {
    if (against && !byId.has(against)) against = null;
    // it became the current step, and a diff against itself is empty
    else if (of === other) onclose();
  });

  // the pair re-reads when either side changes, or the current step moves
  $effect(() => {
    const [a, b] = [of, other];
    void payload;
    if (b && a !== b) void load(a, b);
  });

  async function load(a: string, b: string) {
    const seq = ++asking;
    try {
      const answer = await api.historyDiff(a, b);
      if (seq !== asking) return;
      diff = answer.diff;
      pair = [a, b];
      error = "";
    } catch (exc) {
      if (seq !== asking) return;
      diff = null;
      error = (exc as Error).message;
    }
  }

  const named = (id: string) => (byId.has(id) ? nodeName(byId.get(id) as HistoryNode) : id);
</script>

<div class="dv">
  <div class="dvhead">
    <span class="pair">{named(of)} against</span>
    <select aria-label="Compare against" value={other ?? ""}
      onchange={(e) => { const v = (e.currentTarget as HTMLSelectElement).value; against = v === payload.head ? null : v; }}
      title="Choose the state to compare against">
      {#each nodes as n (n.id)}
        {#if n.id !== of}
          <option value={n.id}>{nodeName(n)}{n.id === payload.head ? " (current)" : ""}</option>
        {/if}
      {/each}
    </select>
    <span class="spacer"></span>
    <input class="filt" placeholder="filter" bind:value={query} aria-label="Filter parameters"
      title="Show only the parameters whose name has these letters" />
    <button class="ib words" aria-label="Close" title="Back to the list" onclick={onclose}>×</button>
  </div>
  {#if error}
    <p class="muted dvm">{error}</p>
  {:else if diff}
    <div class="dvm"><Facts inline facts={diffMetrics(byId.get(pair[0]) ?? null, byId.get(pair[1]) ?? null,
      rows.length, DIFF_CAP)} /></div>
    <div class="dscroll">
      <table class="dtab">
        <thead><tr><th>Parameter</th><th class="num">{pair[0]}</th><th class="num">{pair[1]}</th>
          <th class="num">Δ</th><th class="num">Δ %</th></tr></thead>
        <tbody>
          {#each rows.slice(0, DIFF_CAP) as r (r.path)}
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

<style>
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
