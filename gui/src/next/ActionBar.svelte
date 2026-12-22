<script lang="ts">
  /**
   * The model panel's one row of actions in the rebuild (WP-2216, rows 18-24
   * of WP-2214's inventory): Run plan on the left, and on the right the
   * pending count, Revert, Apply, In stages and the one filled button, Refine
   * ticked. Two buttons, so what a click refines never depends on a choice
   * made earlier (WP-2341, the maintainer 2026-12-22).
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
   * a person's to choose, so it is cut with an ellipsis inside its button,
   * and where the row wraps never depends on it (WP-2389).
   */
  import { tip } from "../lib/keys";
  import { PLAN, TICKED, tickedCall, type RefineChoice } from "../lib/refine";

  let {
    touched = 0,
    invalid = "",
    busy = false,
    blocked = null,
    stats = null,
    stages = null,
    planName = "",
    call = "p.fit()",
    refining = null,
    inStages = true,
    onstages = () => {},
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
    /** the name of the plan Run plan runs */
    planName?: string;
    /** the Python call Run plan makes */
    call?: string;
    /** which refinement is in flight, or ended less than half a second after
     *  it was asked for (`lastrun.ts:MIN_RUN_MS`); null for none */
    refining?: RefineChoice | null;
    /** Refine ticked walks the stages; cleared, it refines all at once */
    inStages?: boolean;
    onstages?: (stages: boolean) => void;
    onapply?: () => void;
    onrevert?: () => void;
    onrefine?: (choice: RefineChoice) => void;
  } = $props();

  const planSize = $derived(stages ? ` It has ${stages} stage${stages === 1 ? "" : "s"}.` : "");
  const off = $derived(busy || !!invalid || !!blocked);
  const first = $derived(touched ? "Apply the edits, then " : "");
  const said = (words: string) => first ? first + words : words[0].toUpperCase() + words.slice(1);

  const count = $derived(touched ? `${touched} pending` : "");
  const note = $derived(invalid ? "invalid edit" : count);
</script>

<div class="actions" role="toolbar" aria-label="Actions">
  <span class="vg">
    <button class="ghost plan" disabled={off} onclick={() => onrefine("plan")}
      title={blocked ?? `${said("run the project's plan, which chooses the parameters.")}${planSize}${planName ? `\n${planName}` : ""}\n${call}`}>{#if planName}<span>{refining === "plan" ? "Running" : PLAN.word}:&nbsp;</span><span class="name">{planName}</span>{:else}{refining === "plan" ? "Running…" : PLAN.word}{/if}</button>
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
    <label class="stages" title={`In stages: rietx frees the ticked parameters step by step, scale and background first.\nCleared: all at once.`}>
      <input type="checkbox" checked={inStages} disabled={busy}
        onchange={(e) => onstages((e.currentTarget as HTMLInputElement).checked)} />In stages</label>
    <button class="refine" disabled={off}
      title={blocked ?? tip(`${said("refine every ticked parameter and nothing else")}\n${tickedCall(inStages)}`, "refine", "refineLetter")} onclick={() => onrefine("ticked")}>{refining === "ticked" ? "Refining…" : TICKED.word}</button>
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

  /* a fixed basis: whether the row wraps is the panel's width alone, never
     the length of the plan's name, which takes what room is left */
  .vg {
    flex: 1 1 250px;
    display: flex;
    align-items: center;
    min-width: 0;
  }

  /* the name takes what room is left, and is cut before the row wraps */
  .plan {
    display: inline-flex;
    align-items: center;
    min-width: 0;
  }

  .plan .name {
    min-width: 0;
    max-width: 28ch;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .stages {
    display: inline-flex;
    align-items: center;
    gap: 4px;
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

  /* the label's width, so "Refining…" moves no neighbour */
  .refine {
    min-width: 13ch;
  }
</style>
