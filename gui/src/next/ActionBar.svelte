<script lang="ts">
  /**
   * The model panel's one row of actions in the rebuild (WP-2216, rows 18-24
   * of WP-2214's inventory): Run plan on the left, and on the right the
   * pending count, Revert, Apply, In stages and Refine ticked. Two buttons, so
   * what a click refines never depends on a choice made earlier (WP-2341, the
   * maintainer 2026-12-22).
   *
   * Both are orange, since both start a refinement, and one is filled: Run plan
   * while nothing is ticked, when Refine ticked would refine nothing, and
   * Refine ticked from the first tick on. Each keeps its weight and its width,
   * so nothing moves as the fill does.
   *
   * It is today's `panels/ActionBar.svelte` with one addition, which is why
   * it is a copy (WP-2214 § Two front ends: a shared panel is not edited for
   * the new page's sake). While the graphs are hidden the bar carries Rwp and
   * GoF before the pending count (the maintainer's ruling of 2026-11-09, "try
   * B"), each in a slot as wide as its widest value, and "Not a fit yet" in the
   * danger colour where the report's gate says so (#1518's slot device).
   *
   * Run plan is a split button: its arrow opens the list of plans, and picking
   * one holds it without running it (the maintainer, 2026-12-22). The list is
   * the Plan tab's own, which `Frame.svelte` opens over this row.
   *
   * It is one row at every width the panel has beside the graphs. As the panel narrows, Revert and Apply fold
   * into one menu button, then the plan's name leaves the button for its hover
   * and its list, then the fit's numbers go. Each width is a container query
   * below, so it is the panel's width alone that decides and never an edit or
   * the length of a plan's name.
   *
   * Every slot is reserved, so a first edit, a run landing or the graphs
   * hiding moves no neighbour (`gui/STYLE.md` principle 4). The plan's name is
   * a person's to choose, so it is cut with an ellipsis inside its button
   * (WP-2389).
   */
  import Menu, { type MenuAt } from "./Menu.svelte";
  import { tip } from "../lib/keys";
  import { PLAN, TICKED, tickedCall, type RefineChoice } from "../lib/refine";

  let {
    ticked = null,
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
    planMenu = false,
    onplanmenu = () => {},
  }: {
    /** how many parameters are ticked, a pending tick among them; null until
     *  that is known, and then neither run is filled */
    ticked?: number | null;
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
    /** whether the list of plans is open */
    planMenu?: boolean;
    /** the arrow beside Run plan was pressed: `at` is where its list opens */
    onplanmenu?: (at: MenuAt, anchor: HTMLElement) => void;
  } = $props();

  const planSize = $derived(stages ? ` It has ${stages} stage${stages === 1 ? "" : "s"}.` : "");
  const off = $derived(busy || !!invalid || !!blocked);
  const first = $derived(touched ? "Apply the edits, then " : "");
  const said = (words: string) => first ? first + words : words[0].toUpperCase() + words.slice(1);

  const count = $derived(touched ? `${touched} pending` : "");
  const note = $derived(invalid ? "invalid edit" : count);
  const folded = $derived(invalid ? "Invalid" : touched ? `${touched} edit${touched === 1 ? "" : "s"}` : "No edits");
  const REVERT = "Put back every value you have edited and not applied";
  const APPLY = "Write the edits into the project without refining";

  /** Over the button, its left edges in line: the row sits at the window's foot. */
  function over(el: Element): MenuAt {
    const r = el.getBoundingClientRect();
    return { x: r.left, y: r.top - 4, up: true };
  }

  let split: HTMLElement | undefined = $state();
  let editsButton: HTMLButtonElement | undefined = $state();
  let editsAt = $state<MenuAt | null>(null);
</script>

<div class="actions" class:fit={!!stats} role="toolbar" aria-label="Actions">
  <span class="vg" bind:this={split}>
    <button class="plan" class:pale={ticked !== 0} disabled={off} onclick={() => onrefine("plan")}
      title={blocked ?? `${said("run the project's plan, which chooses the parameters.")}${planSize}${planName ? `\n${planName}` : ""}\n${call}`}>{#if planName}<span class="verb">{refining === "plan" ? "Running" : PLAN.word}<span class="colon">:&nbsp;</span></span><span class="name">{planName}</span>{:else}{refining === "plan" ? "Running…" : PLAN.word}{/if}</button>
    <button class="arrow" class:pale={ticked !== 0} disabled={busy} aria-label="Choose a plan" title="Choose the plan that Run plan runs"
      aria-haspopup="menu" aria-expanded={planMenu}
      onclick={(e) => onplanmenu(over(split!), e.currentTarget)}>{@render caret()}</button>
  </span>
  <span class="go">
    {#if stats}
      <span class="stat r">Rwp <span class="num rwp">{stats.rwp == null ? "" : `${(stats.rwp * 100).toFixed(2)} %`}</span></span>
      <span class="stat g">GoF <span class="num gof">{stats.gof == null ? "" : stats.gof.toFixed(2)}</span></span>
      <span class="judge">{stats.immature ? "Not a fit yet" : ""}</span>
    {/if}
    <span class="pending" class:bad={!!invalid} title={invalid || null}>{note}</span>
    <button class="ghost wide" disabled={!touched} onclick={onrevert} title={REVERT}>Revert</button>
    <button class="ghost wide" disabled={busy || !touched || !!invalid} onclick={onapply} title={APPLY}>Apply</button>
    <button class="ghost edits" class:bad={!!invalid} bind:this={editsButton} disabled={!touched}
      title={invalid || "Apply or revert the pending edits"} aria-haspopup="menu" aria-expanded={!!editsAt}
      onclick={(e) => (editsAt = editsAt ? null : over(e.currentTarget))}><span>{folded}</span>{@render caret()}</button>
    <label class="stages" title={`In stages: rietx frees the ticked parameters step by step, scale and background first.\nCleared: all at once.`}>
      <input type="checkbox" checked={inStages} disabled={busy}
        onchange={(e) => onstages((e.currentTarget as HTMLInputElement).checked)} />In stages</label>
    <button class="refine" class:pale={!ticked} disabled={off}
      title={blocked ?? tip(`${said("refine every ticked parameter and nothing else")}\n${tickedCall(inStages)}`, "refine", "refineLetter")} onclick={() => onrefine("ticked")}>{refining === "ticked" ? "Refining…" : TICKED.word}</button>
  </span>
</div>

{#if editsAt && touched}
  <Menu at={editsAt} label="Pending edits" anchor={editsButton} onclose={() => (editsAt = null)}
    items={[{ id: "apply", label: "Apply", title: invalid || APPLY, disabled: busy || !!invalid },
            { id: "revert", label: "Revert", title: REVERT }]}
    onchoose={(id) => (id === "apply" ? onapply() : onrevert())} />
{/if}

{#snippet caret()}<svg class="caret" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 4.5l3 3 3-3" /></svg>{/snippet}

<style>
  .actions {
    container-type: inline-size;
    flex: none;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 12px;
    min-height: var(--actions-h);
    /* the rule's pixel again at the foot, so the row sits on whole pixels */
    padding: 6px 12px 7px;
    border-top: 1px solid var(--line);
    white-space: nowrap;
  }

  /* the plan's button takes what room the rest leaves */
  .vg {
    flex: 1 1 0;
    display: flex;
    align-items: center;
    gap: 0;
    min-width: 0;
  }

  /* the run that is not filled: the ticked box's tint (`next.css`), so it reads
     as a run and not as Revert's outline */
  .pale {
    border-color: color-mix(in srgb, var(--accent) 55%, var(--panel));
    background: color-mix(in srgb, var(--accent) 12%, var(--panel));
    color: var(--accent-ink);
  }

  .pale:hover:not(:disabled) {
    background: color-mix(in srgb, var(--accent) 18%, var(--panel));
  }

  .plan {
    display: inline-flex;
    align-items: center;
    min-width: 0;
    font-weight: 400;
    border-top-right-radius: 0;
    border-bottom-right-radius: 0;
  }

  /* one button in two parts, which share the line between them */
  .arrow {
    flex: none;
    display: inline-flex;
    align-items: center;
    align-self: stretch;
    margin-left: -1px;
    padding: 0 7px;
    border-top-left-radius: 0;
    border-bottom-left-radius: 0;
  }

  .arrow:not(.pale) {
    border-left-color: color-mix(in srgb, var(--panel) 45%, var(--accent-ink));
  }

  .caret {
    flex: none;
    width: 12px;
    height: 12px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.6;
    stroke-linecap: round;
    stroke-linejoin: round;
  }

  /* beside its words, so towards their capitals, which sit above the middle */
  .edits .caret {
    transform: translateY(-0.5px);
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
    flex: none;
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

  /* Revert, Apply and the count in one button, as wide as "99 edits" */
  .edits {
    display: none;
    align-items: center;
    justify-content: space-between;
    gap: 4px;
    padding: 0 8px;
  }

  .edits > span {
    min-width: 7.5ch;
    text-align: left;
  }

  .edits.bad {
    color: var(--bad);
  }

  /* What gives way as the row narrows (Yue, 2026-12-22), and the width where
     each does. In em, so it follows Density's words; measured in chromium at
     the three stops, 2026-12-22. The fit's numbers add 21.4em. */
  @container (width < 53.7em) {
    .actions:not(.fit) .wide,
    .actions:not(.fit) .pending { display: none; }
    .actions:not(.fit) .edits { display: inline-flex; }
  }

  @container (width < 38.3em) {
    .actions:not(.fit) .name,
    .actions:not(.fit) .colon { display: none; }
    /* the button is as wide as its words, so a panel under its floor (a
       stacked window under 470 px) breaks the row in two, never cuts it */
    .vg { flex-basis: auto; }
    .go { flex-shrink: 1; flex-wrap: wrap; justify-content: flex-end; }
  }

  @container (width < 29em) {
    .go { gap: 5px; }
  }

  @container (width < 75.1em) {
    .fit .wide,
    .fit .pending { display: none; }
    .fit .edits { display: inline-flex; }
  }

  @container (width < 59.7em) {
    .fit .name,
    .fit .colon { display: none; }
  }

  /* "Not a fit yet" outlasts the numbers it judges */
  @container (width < 53.9em) {
    .g { display: none; }
  }

  @container (width < 48.2em) {
    .r { display: none; }
  }

  @container (width < 40.6em) {
    .judge { display: none; }
  }
</style>
