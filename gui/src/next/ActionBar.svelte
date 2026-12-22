<script lang="ts">
  /**
   * The model panel's one row of actions in the rebuild (WP-2216, rows 18-24
   * of WP-2214's inventory), drawn as the prototype draws it: the word
   * Refine and the choice of what it runs on the left; the pending
   * count, Revert, Apply and the one filled button on the right.
   *
   * It is today's `panels/ActionBar.svelte` with one addition, which is why
   * it is a copy (WP-2214 § Two front ends: a shared panel is not edited for
   * the new page's sake). While the graphs are hidden the bar carries Rwp and
   * GoF before the pending count (the maintainer's ruling of 2026-11-09, "try
   * B"), each in a slot as wide as its widest value, and "Not a fit yet" in the
   * danger colour where the report's gate says so (#1518's slot device).
   *
   * Every slot is reserved, so a first edit, a run landing or the graphs
   * hiding moves no neighbour (`gui/STYLE.md` principle 4). The plan's name is
   * a person's to choose, so it is cut with an ellipsis inside its brackets,
   * and where the row wraps never depends on it (WP-2389).
   */
  import { tip } from "../lib/keys";
  import { TICKED, TICKED_CALL, type RefineChoice } from "../lib/refine";
  import { bracketed } from "./words";

  let {
    touched = 0,
    invalid = "",
    busy = false,
    blocked = null,
    stats = null,
    stages = null,
    planName = "",
    call = "p.fit()",
    refining = false,
    mode = "staged",
    onmode = () => {},
    onapply = () => {},
    onrevert = () => {},
    onrefine = () => {},
  }: {
    touched?: number;
    invalid?: string;
    busy?: boolean;
    blocked?: string | null;
    /** the fit's statistics, shown only while the graphs are hidden; null otherwise */
    stats?: { rwp: number | null; gof: number | null; immature: boolean } | null;
    /** how many stages the project's plan declares; null where it declares none */
    stages?: number | null;
    /** the name of the plan Staged runs */
    planName?: string;
    /** the Python call Staged stands for */
    call?: string;
    /** a refinement is in flight, or ended less than half a second after it
     *  was asked for (`lastrun.ts:MIN_RUN_MS`) */
    refining?: boolean;
    mode?: RefineChoice;
    onmode?: (mode: RefineChoice) => void;
    onapply?: () => void;
    onrevert?: () => void;
    onrefine?: () => void;
  } = $props();

  const inStages = $derived(stages ? ` in ${stages} stage${stages === 1 ? "" : "s"}` : "");

  const count = $derived(touched ? `${touched} pending` : "");
  const note = $derived(invalid ? "invalid edit" : count);
</script>

<div class="actions" role="toolbar" aria-label="Actions">
  <span class="vg">Refine
    <span class="segmented" role="group" aria-label="Refine">
      <button class:on={mode === "ticked"} aria-pressed={mode === "ticked"}
        title={`Refine every ticked parameter together until it converges.\n${TICKED_CALL}`}
        onclick={() => onmode("ticked")}>{TICKED.word}</button>
      <button class="staged" class:on={mode === "staged"} aria-pressed={mode === "staged"}
        title={`Run the project's plan${inStages}.${planName ? `\n${planName}` : ""}\n${call}`}
        onclick={() => onmode("staged")}>{#if planName}<span>Staged (</span><span
          class="name">{bracketed(planName)}</span><span>)</span>{:else}Staged{/if}</button>
    </span>
  </span>
  <span class="go">
    {#if stats}
      <span class="stat">Rwp <span class="num rwp">{stats.rwp == null ? "" : `${(stats.rwp * 100).toFixed(2)} %`}</span></span>
      <span class="stat">GoF <span class="num gof">{stats.gof == null ? "" : stats.gof.toFixed(2)}</span></span>
      <span class="judge">{stats.immature ? "Not a fit yet" : ""}</span>
    {/if}
    <span class="pending" class:bad={!!invalid} title={invalid || null}>{note}</span>
    <button class="ghost" disabled={!touched} onclick={onrevert}
      title="Put back every value you have edited and not applied">Revert</button>
    <button class="ghost" disabled={busy || !touched || !!invalid} onclick={onapply}
      title="Write the edits into the project without refining">Apply</button>
    <button class="refine" disabled={busy || !!invalid || !!blocked}
      title={blocked ?? tip(touched ? "Apply the edits, then refine" : "Refine the model against the pattern", "refine", "refineLetter")} onclick={onrefine}>{refining ? "Refining…" : touched ? "Apply and refine" : "Refine"}</button>
  </span>
</div>

<style>
  .actions {
    flex: none;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 12px;
    min-height: var(--actions-h);
    padding: 6px 12px;
    border-top: 1px solid var(--line);
    white-space: nowrap;
  }

  /* the group's shape is next.css's; the bar's label reads secondary */
  /* a fixed basis: whether the row wraps is the panel's width alone, never
     the length of the plan's name, which takes what room is left */
  .vg {
    flex: 1 1 250px;
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
    color: var(--muted);
  }

  .segmented {
    min-width: 0;
  }

  .segmented button {
    flex: none;
  }

  .segmented .staged {
    flex: 0 1 auto;
    display: inline-flex;
    align-items: center;
    min-width: 0;
  }

  .staged .name {
    min-width: 0;
    max-width: 28ch;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .go {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-left: auto;
  }

  .stat {
    color: var(--muted);
  }

  /* each number's slot as wide as its widest value, so a run landing moves nothing */
  .num {
    display: inline-block;
    font-family: var(--mono-family);
    color: var(--fg);
    text-align: right;
  }

  .rwp {
    width: 8ch;
  }

  .gof {
    width: 5ch;
  }

  .judge {
    width: 11ch;
    color: var(--bad);
  }

  /* as wide as "99 pending", so the first edit grows nothing */
  .pending {
    width: 11ch;
    min-height: 1lh;
    text-align: right;
    color: var(--muted);
  }

  .pending.bad {
    color: var(--bad);
  }

  /* the longer label's width, so the first edit moves no neighbour */
  .refine {
    min-width: 16ch;
  }
</style>
