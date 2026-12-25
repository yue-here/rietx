<script lang="ts">
  /**
   * Another program has the project (WP-2397). Asked when a project is opened
   * that another window or a script is saving to, and when this window's own
   * project is taken over or changed from outside.
   *
   * A modal dialog, because what comes next is the person's to choose: go to
   * the window that has it, work in a copy, or take over. The safe ways lead
   * and Take over is never the filled button. It is left out while a fit runs
   * there, which it would lose. Escape chooses nothing: the start screen
   * stays, or the project stays on screen to read.
   */
  import { inUseText, inUseTitle, type InUseFacts } from "./inuse";
  import { tip } from "../lib/keys";

  let {
    facts,
    stopped = false,
    onopen,
    onclose,
    onleave,
  }: {
    facts: InUseFacts;
    /** this window had the project open and no longer saves to it */
    stopped?: boolean;
    /** open the project: again, as a copy, or taking over; "" when it did */
    onopen: (how: { copy?: boolean; take_over?: boolean }) => Promise<string>;
    onclose: () => void;
    /** close the project this window no longer saves to */
    onleave: () => void;
  } = $props();

  let dialog = $state<HTMLElement | null>(null);
  let error = $state("");
  let sending = $state(false);

  const changed = $derived(facts.reason === "changed");

  async function choose(how: { copy?: boolean; take_over?: boolean }) {
    if (sending) return;
    sending = true;
    error = "";
    try {
      error = await onopen(how);
    } finally {
      sending = false;
    }
  }

  // the filled button, the safe way on, has the keyboard's focus
  $effect(() => {
    void facts;
    dialog?.querySelector<HTMLElement>("button:not(.ghost)")?.focus({ preventScroll: true });
  });

  /** Every key stops here, so no shortcut acts behind the question, and Tab
   *  stays among the buttons (`panels/Recovery.svelte`'s rule). */
  function keydown(event: KeyboardEvent) {
    if (event.key === "Escape") {
      event.preventDefault();
      onclose();
    } else if (event.key === "Tab" && dialog) {
      event.preventDefault();
      const buttons = [...dialog.querySelectorAll<HTMLButtonElement>("button")];
      const at = buttons.indexOf(document.activeElement as HTMLButtonElement);
      buttons[(at + (event.shiftKey ? -1 : 1) + buttons.length) % buttons.length]?.focus();
    }
    event.stopPropagation();
  }
</script>

<svelte:window onkeydowncapture={keydown} />

<div class="scrim">
  <div class="dlg" bind:this={dialog} role="dialog" aria-modal="true" aria-labelledby="inuse-title">
    <h2 id="inuse-title">{inUseTitle(facts, stopped)}</h2>
    <p>{inUseText(facts, stopped).join(" ")}</p>
    {#if error}<p class="bad" role="alert">{error}</p>{/if}
    <footer>
      {#if stopped}
        <button class="ghost" disabled={sending} onclick={onleave}
          title={tip("Close the project in this window", "close")}>Close project</button>
      {:else}
        <button class="ghost" disabled={sending} onclick={onclose}
          title={tip("Leave the project closed here", "close")}>Cancel</button>
      {/if}
      <span class="gap"></span>
      {#if changed}
        <button disabled={sending} onclick={() => choose({})} title="Open the project as it is on disk now">Open again</button>
      {:else}
        {#if facts.can_take_over}
          <button class="ghost" disabled={sending} onclick={() => choose({ take_over: true })} title="Write to the project from this window. The other can no longer save."
            >Take over</button>
        {/if}
        <button class:ghost={!!facts.url} disabled={sending} onclick={() => choose({ copy: true })} title="Open a copy to work on, and leave the project alone"
          >Open a working copy</button>
        {#if facts.url}
          <button disabled={sending} onclick={() => window.location.assign(facts.url!)} title="Go to the window that has the project open"
            >Go to that window</button>
        {/if}
      {/if}
    </footer>
  </div>
</div>

<style>
  .scrim {
    position: fixed;
    inset: 0;
    z-index: 40;
    display: flex;
    align-items: flex-start;
    justify-content: center;
    padding: 72px 16px 16px;
    background: color-mix(in srgb, var(--fg) 22%, transparent);
  }

  .dlg {
    width: min(600px, 100%);
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 18px;
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: 10px;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.18);
  }

  h2 {
    margin: 0 0 4px;
    overflow-wrap: anywhere;
  }

  p {
    margin: 0;
  }

  footer {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 16px;
  }

  .gap {
    flex: 1 1 auto;
  }
</style>
