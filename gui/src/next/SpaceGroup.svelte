<script lang="ts">
  /**
   * Change space group… (WP-2216, WP-2214 row 125): a dialog holding the
   * preview, opened from a phase's ⋯ menu.
   *
   * The preview is today's (WP-1035): what the typed symbol would do, applying
   * nothing, as a diff of two `ParameterTable`s the server builds. This dialog
   * formats it with `lib/symmetry.ts` and decides nothing. Change is the
   * dialog's one filled button and is enabled only by a preview that changes
   * the setting and is not blocked; the server re-runs the preview and gates
   * on it, so the button is a convenience and never the check.
   *
   * The field searches gemmi's table as it is typed (the maintainer's ruling
   * of 2026-12-17): a number or a symbol fragment narrows the list, and each
   * row gives the number, the typeset symbol, any origin or axes choice and
   * the crystal system. A symbol the tables hold in two settings is two rows,
   * each naming its setting, so a pick never settles the setting silently
   * (design Rule 1). A click on a row previews it; ↓ and ↑ walk the list.
   * Enter previews the row walked to, or else the row the typed text names.
   * Text that names two settings (`227`, `Fd-3m`) previews nothing: Enter
   * walks to the list and asks for a pick. Text the table does not hold goes
   * to the server as typed, which judges it. Esc closes the dialog (interaction rule 2), as
   * a click on the scrim does.
   *
   * Two filters narrow the list by crystal system and by lattice letter, and
   * a system typed in the field narrows it too (the maintainer, 2026-12-20,
   * WP-2399). The dialog opens holding the phase's own symbol, so text the
   * person did not type steps aside when a filter is set: the two together
   * would leave an empty list.
   */
  import { structureScript, type Say } from "./console";
  import { api } from "../api";
  import { entryLines, noteTone, siteLines, symbolChanged } from "../lib/symmetry";
  import SymbolText from "../SpaceGroup.svelte";
  import { filterGroups, latticeLetter, matchGroups, namedRows, readQuery,
    type SpaceGroupRow } from "./spacegroups";
  import { tip } from "../lib/keys";
  import { phasesNamed } from "../lib/paramtree";

  let {
    phase,
    name,
    current,
    say,
    onchanged,
    onclose,
  }: {
    phase: number;
    name: string;
    current: string;
    say: Say;
    onchanged: () => void;
    onclose: () => void;
  } = $props();

  /** the symbol the dialog opened on, typed over from there */
  const opened = () => current;
  let typed = $state(opened());
  let preview = $state<any>(null);
  let shown = $state("");
  let error = $state("");
  let busy = $state(false);
  let field: HTMLInputElement | undefined = $state();
  let table = $state.raw<SpaceGroupRow[]>([]);
  /** the row ↓ and ↑ walked to, or -1 for the typed text */
  let active = $state(-1);
  let list: HTMLElement | undefined = $state();
  /** set when the typed text names several settings and Enter asked for one */
  let choose = $state(false);

  /** the text that narrows the list, and whether the person typed it */
  let search = $state(opened());
  let searched = false;
  let system = $state("");
  let letter = $state("");

  const systems = $derived([...new Set(table.map((r) => r.system))]);
  const letters = $derived([...new Set(table.map(latticeLetter))].sort());
  const kept = $derived(filterGroups(table, system, letter));
  const matches = $derived(matchGroups(kept, search));

  $effect(() => {
    void api.spacegroups().then((r: any) => { table = r.space_groups ?? []; })
      .catch(() => { table = []; });
  });

  const changed = $derived(symbolChanged(typed, current));
  /** a preview answers the symbol it was asked about, and no other */
  const fresh = $derived(preview !== null && shown === typed.trim());
  const entries = $derived(fresh && !preview.blocked ? entryLines(preview.entries) : []);
  const sites = $derived(fresh && !preview.blocked ? siteLines(preview.sites) : []);

  $effect(() => {
    field?.focus({ preventScroll: true });
    field?.select();
  });

  function pick(row: SpaceGroupRow) {
    typed = row.xhm;
    choose = false;
    // the field holds the pick now, so the next filter starts from no text
    searched = false;
    // a filtered list stays as it stands, so its rows can be tried in turn
    if (system || letter) {
      active = matches.indexOf(row);
    } else {
      search = row.xhm;
      active = -1;
    }
    void previewIt();
  }

  function typing() {
    search = typed;
    searched = true;
    active = -1;
    choose = false;
  }

  function filtered() {
    if (!searched) search = "";
    active = -1;
    choose = false;
  }

  function fieldKey(event: KeyboardEvent) {
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
    event.preventDefault();
    if (!matches.length) return;
    const step = event.key === "ArrowDown" ? 1 : -1;
    active = Math.max(-1, Math.min(matches.length - 1, active + step));
    queueMicrotask(() => list?.querySelector(`[data-index="${active}"]`)
      ?.scrollIntoView({ block: "nearest" }));
  }

  function submit() {
    if (active >= 0 && matches[active]) return pick(matches[active]);
    search = typed;
    let named = namedRows(kept, typed);
    if (!named.length && (named = namedRows(table, typed)).length) {
      // the text names a group the filters hide, so they give way to it
      system = letter = "";
    }
    if (named.length === 1) return pick(named[0]);
    // a crystal system alone is no symbol, so it is never sent as one
    if (named.length > 1 || readQuery(table, typed).systems.length) {
      preview = null;
      choose = matches.length > 1;
      active = matches.length ? Math.max(0, matches.indexOf(named[0])) : -1;
      return;
    }
    void previewIt();
  }

  async function previewIt() {
    const wanted = typed.trim();
    if (!wanted || busy) return;
    busy = true;
    error = "";
    try {
      preview = await api.symmetryPreview(phase, wanted);
      shown = wanted;
    } catch (exc) {
      preview = null;
      error = (exc as Error).message;
    } finally {
      busy = false;
    }
  }

  async function change() {
    const wanted = typed.trim();
    if (!fresh || preview.blocked || !preview.changed || busy) return;
    busy = true;
    error = "";
    try {
      const answer: any = await api.setSymmetry(phase, wanted);
      say("call", `structure.phases[${phase}].space_group = ${JSON.stringify(wanted)}  # ref.edit(structure=…)`,
          structureScript(answer.structure));
      onchanged();
      onclose();
    } catch (exc) {
      error = (exc as Error).message;
    } finally {
      busy = false;
    }
  }

  function keydown(event: KeyboardEvent) {
    if (event.key !== "Escape") return;
    event.stopPropagation();
    event.preventDefault();
    onclose();
  }
</script>

<svelte:window onkeydowncapture={keydown} />

<!-- the menu buttons' chevron (Frame's), since the browser's own arrow sits
     on the box's edge (the maintainer, 2026-12-20) -->
{#snippet chevron()}
  <svg class="chev" viewBox="0 0 16 16" aria-hidden="true"><path d="M4.5 6.25 8 9.75l3.5-3.5" /></svg>
{/snippet}

<div class="scrim" role="presentation" onpointerdown={(e) => e.target === e.currentTarget && onclose()}>
  <div class="dlg" role="dialog" aria-modal="true" aria-labelledby="sg-title">
    <h2 id="sg-title">Change the space group of {phasesNamed([name])}</h2>
    <form class="row" onsubmit={(e) => { e.preventDefault(); submit(); }}>
      <input class="textfield mono" bind:this={field} bind:value={typed} aria-label="Space group"
        placeholder="Number, symbol or crystal system" role="combobox" aria-expanded={matches.length > 0}
        aria-controls="sg-list" aria-autocomplete="list"
        aria-activedescendant={active >= 0 ? `sg-row-${active}` : undefined}
        autocomplete="off" spellcheck="false" disabled={busy}
        oninput={typing} onkeydown={fieldKey} title="Type a number, a symbol or a crystal system" />
      <button type="submit" class="ghost" disabled={busy || !typed.trim()}
        title={tip("See what the change would do", "enter")}>Preview</button>
    </form>
    <div class="filters">
      <span class="choice"><select class="textfield" aria-label="Crystal system" bind:value={system} onchange={filtered}
        title="List only one crystal system">
        <option value="">Any crystal system</option>
        {#each systems as name (name)}<option value={name}>{name}</option>{/each}
      </select>{@render chevron()}</span>
      <span class="choice"><select class="textfield" aria-label="Centring" bind:value={letter} onchange={filtered}
        title="List only one lattice centring">
        <option value="">Any centring</option>
        {#each letters as name (name)}<option value={name}>{name}</option>{/each}
      </select>{@render chevron()}</span>
    </div>
    <!-- the list's columns carry heads (the maintainer, round 3,
         2026-12-18), which stay in view as it scrolls. It sits on the
         dialog's own ground between two rules, so no box stands inside the
         dialog's box. A setting is a muted word after the symbol it sets -->
    <div class="list" id="sg-list" role="listbox" aria-label="Space groups" bind:this={list}>
      <div class="sgrow head" aria-hidden="true">
        <span class="num">No.</span><span>Symbol</span><span>Crystal system</span>
      </div>
      {#each matches as row, i (row.xhm)}
        <button class="pick sgrow" id="sg-row-{i}" data-index={i} role="option"
          aria-selected={i === active} class:active={i === active} tabindex="-1"
          disabled={busy} onclick={() => pick(row)} title="See what this group would change">
          <span class="num mono">{row.number}</span>
          <span class="sym"><SymbolText symbol={row.xhm.split(":")[0]} />{#if row.setting}<span
            class="muted set">{row.setting}</span>{/if}</span>
          <span class="sys">{row.system}</span>
        </button>
      {:else}
        {#if table.length}<p class="muted none">No space group matches.</p>{/if}
      {/each}
    </div>
    {#if choose}<p class="warn">This names more than one setting. Pick one from the list.</p>{/if}
    {#if error}<p class="bad">{error}</p>{/if}
    {#if fresh}
      <div class="preview">
        <p><span class="mono">{preview.to?.xhm ?? "?"}</span>
          {#if !preview.changed}: the same setting, so nothing would change.
          {:else if preview.blocked}: this model cannot carry it.
          {:else if preview.to?.constraints}: {preview.to.constraints}{/if}</p>
        {#each preview.refusals ?? [] as refusal (refusal.where)}
          <p class="bad">{refusal.message}</p>
        {/each}
        {#each preview.notes ?? [] as note (note.kind + note.where.join())}
          <p class={noteTone(note.kind)}>{note.message}</p>
        {/each}
        {#each [...entries, ...sites] as line (line)}
          <p class="muted">{line}</p>
        {/each}
        {#if !preview.blocked && preview.changed && !entries.length && !sites.length}
          <p class="muted">No parameter gains or loses a tie. The reflection list is what moves.</p>
        {/if}
      </div>
    {/if}
    <div class="foot">
      <button class="ghost" onclick={onclose} title={tip("Close without changing anything", "close")}>Cancel</button>
      <button disabled={!fresh || preview.blocked || !preview.changed || busy || !changed}
        onclick={change} title="Give the phase this space group">Change</button>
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
  }

  .row {
    display: flex;
    gap: 8px;
  }

  /* drawn as every dialog field is (`textfield`, next.css) */
  .row input {
    flex: 1 1 auto;
    min-width: 0;
  }

  /* two equal boxes, as wide together as the field and its button above */
  .filters {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(12em, 1fr));
    gap: 8px;
    margin-top: 8px;
  }

  .choice {
    position: relative;
  }

  .choice select {
    width: 100%;
    padding-right: 30px;
    appearance: none;
    -webkit-appearance: none;
  }

  /* as far from the box's right edge as the words are from its left, and the
     click falls through to the select */
  .chev {
    position: absolute;
    top: 9px;
    right: 10px;
    width: 12px;
    height: 12px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.4;
    pointer-events: none;
  }

  /* the search's rows: number, symbol (with any setting) and system in
     three columns under their heads. The list is a fixed height, so typing
     never moves the preview below it, and a rule closes it at each end */
  .list {
    height: 220px;
    margin-top: 12px;
    overflow-y: auto;
    border-bottom: 1px solid var(--line);
    /* the sticky heads' height (a line, 8px of padding and their rule), so
       a row ↑ walks to is scrolled clear of them, never under them */
    scroll-padding-top: calc(1lh + 9px);
  }

  .sgrow {
    display: grid;
    grid-template-columns: 4ch minmax(0, 1fr) 8.5em;
    gap: 12px;
    align-items: baseline;
    width: 100%;
    padding: 4px 8px;
    text-align: left;
  }

  /* the heads, muted as the atom table's are, over the rule that opens the
     list, held in view while it scrolls */
  .sgrow.head {
    position: sticky;
    top: 0;
    z-index: 1;
    box-sizing: border-box;
    border-bottom: 1px solid var(--line);
    background: var(--panel);
    color: var(--muted);
  }

  .set {
    margin-left: 8px;
  }

  .sgrow.active {
    background: color-mix(in srgb, var(--accent) 14%, var(--panel));
  }

  @media (hover: hover) {
    .sgrow:hover:not(:disabled) {
      background: var(--hover);
    }
  }

  .num {
    text-align: right;
  }

  .none {
    padding: 4px 8px;
  }

  .preview {
    margin-top: 12px;
    max-height: 40vh;
    overflow: auto;
  }

  p {
    margin: 4px 0;
  }

  .muted {
    color: var(--muted);
  }

  .bad {
    color: var(--bad);
  }

  .warn {
    color: var(--warn);
  }

  .foot {
    display: flex;
    justify-content: flex-end;
    gap: 8px;
    margin-top: 18px;
  }
</style>
