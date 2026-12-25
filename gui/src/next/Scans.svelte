<script lang="ts">
  /**
   * Which scans of one file join the series (WP-2243 Q12, ruled 2026-12-16).
   *
   * A reader refuses a file of several scans with none named (WP-2006), so Add
   * files… stops here and lists them, every one ticked. Add names the ticked
   * ones; Cancel, Escape and a click beside the dialog leave the file out.
   */
  import type { ScanFacts } from "./seriesscans";
  import { tip } from "../lib/keys";

  let { filename, scans, onadd, onclose }: {
    filename: string;
    scans: readonly ScanFacts[];
    onadd: (chosen: ScanFacts[]) => void;
    onclose: () => void;
  } = $props();

  let off = $state(new Set<number>());
  const chosen = $derived(scans.filter((s) => !off.has(s.index)));
  let add: HTMLButtonElement | undefined = $state();

  $effect(() => {
    add?.focus({ preventScroll: true });
  });

  function set(index: number, on: boolean) {
    const next = new Set(off);
    if (on) next.delete(index);
    else next.add(index);
    off = next;
  }

  function keydown(event: KeyboardEvent) {
    if (event.key !== "Escape") return;
    event.stopPropagation();
    event.preventDefault();
    onclose();
  }
</script>

<svelte:window onkeydowncapture={keydown} />

<div class="scrim" role="presentation" onpointerdown={(e) => e.target === e.currentTarget && onclose()}>
  <div class="dlg" role="dialog" aria-modal="true" aria-labelledby="scans-title">
    <h2 id="scans-title">Scans in {filename}</h2>
    <div class="list">
      <table>
        <thead>
          <tr>
            <th class="ck"><input type="checkbox" aria-label="Every scan"
              checked={chosen.length === scans.length}
              indeterminate={chosen.length > 0 && chosen.length < scans.length}
              onchange={(e) => (off = new Set(e.currentTarget.checked ? [] : scans.map((s) => s.index)))}
              title={chosen.length === scans.length ? "Untick every scan" : "Tick every scan"} /></th>
            <th class="r">#</th><th>Scan</th><th class="r">Points</th>
          </tr>
        </thead>
        <tbody>
          {#each scans as s (s.index)}
            <tr onclick={(e) => {
              if (!(e.target as HTMLElement).closest("input")) set(s.index, off.has(s.index)); }}>
              <td class="ck"><input type="checkbox" checked={!off.has(s.index)}
                aria-label="Scan {s.index + 1}, {s.label}"
                onchange={(e) => set(s.index, e.currentTarget.checked)}
                title={off.has(s.index) ? "Add this scan" : "Leave this scan out"} /></td>
              <td class="r num muted">{s.index + 1}</td>
              <td>{s.label}</td>
              <td class="r num">{s.n_points.toLocaleString("en")}</td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
    <div class="foot">
      <button class="ghost" onclick={onclose} title={tip("Add none of them", "close")}>Cancel</button>
      <button bind:this={add} disabled={!chosen.length} onclick={() => onadd(chosen)} title="Add the ticked scans as patterns"
        >Add {chosen.length} scan{chosen.length === 1 ? "" : "s"}</button>
    </div>
  </div>
</div>

<style>
  .scrim {
    position: fixed;
    inset: 0;
    z-index: 30;
    display: flex;
    align-items: flex-start;
    justify-content: center;
    padding-top: 72px;
    background: color-mix(in srgb, var(--fg) 22%, transparent);
  }

  .dlg {
    width: 480px;
    max-width: calc(100vw - 32px);
    padding: 18px;
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: 10px;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.18);
  }

  h2 {
    margin: 0 0 14px;
    overflow-wrap: anywhere;
  }

  .list {
    max-height: 50vh;
    overflow: auto;
  }

  table {
    width: 100%;
    border-collapse: collapse;
  }

  th {
    position: sticky;
    top: 0;
    z-index: 1;
    height: 28px;
    padding: 0 6px;
    background: var(--panel);
    border-bottom: 1px solid var(--line);
    text-align: left;
    font-weight: 400;
    color: var(--muted);
  }

  td {
    height: 26px;
    padding: 0 6px;
    overflow-wrap: anywhere;
  }

  .ck {
    width: 30px;
    padding: 0 0 0 2px;
  }

  .r {
    text-align: right;
  }

  tbody tr {
    cursor: pointer;
  }

  @media (hover: hover) {
    tbody tr:hover td {
      background: var(--hover);
    }
  }

  .foot {
    display: flex;
    justify-content: flex-end;
    gap: 8px;
    margin-top: 18px;
  }
</style>
