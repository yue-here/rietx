<script lang="ts">
  /**
   * The top bar's part in a window that watches (WP-2391), where an editing
   * window has its workflow and File menus: the mode, the project's name, what
   * is on screen, and the two things a person can do about it. A watched folder
   * has runs where a project has steps, and nothing to open a copy of.
   *
   * Looking at an older step stops the view from following, and Back to live
   * follows again. VS Code's Live Share, Grafana's live tail and Figma's
   * observation mode all work this way. The line keeps its place while its
   * words change, and the button after it keeps its slot.
   */
  import type { Watch } from "./watch";

  let {
    watch,
    name = "",
    shown = null,
    wf = "refine",
    onworkflow = () => {},
    onlive = async () => {},
    oncopy = async () => "",
  }: {
    watch: Watch;
    /** the project's name, or its folder's while there is none */
    name?: string;
    /** the node on screen */
    shown?: string | null;
    /** the view up, and choosing the other while a series runs in a project */
    wf?: string;
    onworkflow?: (id: string) => void;
    onlive?: () => Promise<void>;
    /** opens the copy's window; resolves to the refusal, or "" */
    oncopy?: () => Promise<string>;
  } = $props();

  let opening = $state(false);
  let refusal = $state("");
  const fresh = $derived(watch.fresh);
  const step = $derived(watch.folder ? "run" : "step");

  async function copy() {
    if (opening) return;
    opening = true;
    try {
      refusal = await oncopy();
    } finally {
      opening = false;
    }
  }
</script>

<svelte:head><title>Watching {name}</title></svelte:head>

<b class="mode"><svg viewBox="0 0 16 16" aria-hidden="true"><path
    d="M1.5 8S4 3.8 8 3.8 14.5 8 14.5 8 12 12.2 8 12.2 1.5 8 1.5 8Z" /><circle cx="8" cy="8" r="1.9" /></svg
  >Watching</b>
<span class="name" title={watch.path}>{name}</span>
{#if watch.run?.kind === "series" && !watch.folder}
  <span class="segmented" role="group" aria-label="View">
    {#each [["series", "Series"], ["refine", "Refinement"]] as [id, label] (id)}
      <button class:on={wf === id} aria-pressed={wf === id} onclick={() => onworkflow(id)}
        title={`Show the ${label} view`}>{label}</button>
    {/each}
  </span>
{/if}
{#if !watch.waiting}
  <span class="what" role="status">{#if watch.following}Following the newest {step}{:else}Showing {watch.folder ? "this run" : shown}{fresh
    ? `, ${fresh} new ${step}${fresh === 1 ? "" : "s"}` : ""}{/if}</span>
  <button class="ghost live" class:gone={watch.following} disabled={watch.following}
    onclick={() => void onlive()} title={watch.folder ? "Follow the newest run again" : "Follow the run's newest step again"}>Back to live</button>
{/if}
<span class="gap"></span>
{#if refusal}<span class="bad" role="status" title={refusal}>{refusal}</span>{/if}
{#if !watch.waiting && !watch.folder}
  <button class="ghost" disabled={opening} onclick={copy}
    title={`Open an editing window on a copy, as the project stands now\nrietx gui --scratch ${watch.path}`}
    >{opening ? "Opening…" : "Open a working copy"}</button>
{/if}

<style>
  /* the mode at a glance: the one bar no editing window draws this way */
  :global(header.topbar:has(> .mode)) {
    background: color-mix(in srgb, var(--accent) 14%, var(--bar));
  }

  .mode {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    flex: none;
    padding: 0 8px;
  }

  .mode svg {
    width: 16px;
    height: 16px;
    fill: none;
    stroke: var(--accent);
    stroke-width: 1.3;
  }

  .name {
    flex: 0 1 auto;
    min-width: 4ch;
    padding: 0 8px;
  }

  .what {
    flex: 0 1 auto;
    min-width: 0;
    color: var(--muted);
  }

  .name,
  .what,
  .bad {
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }

  .bad {
    min-width: 0;
    color: var(--bad);
  }

  .gap {
    flex: 1 1 0;
  }

  button {
    flex: none;
  }

  /* its slot is kept, so following again moves nothing */
  .live.gone {
    visibility: hidden;
  }
</style>
