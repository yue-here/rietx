<script lang="ts">
  /** A file that was not loaded: what it is and what to do, with the reader's
   *  own words folded under it (WP-2432). */
  import type { Refusal } from "../lib/refusal";

  let { refusal }: { refusal: Refusal } = $props();
</script>

<div class="refused" role="alert">
  <p class="bad">{refusal.message}</p>
  {#if refusal.said}
    <details>
      <summary class="muted" title="Show or hide what the file's reader said">Details</summary>
      <p class="muted said">{refusal.said}</p>
    </details>
  {/if}
</div>

<style>
  .refused p {
    margin: 0;
    overflow-wrap: anywhere;
  }

  summary {
    width: max-content;
    cursor: pointer;
  }

  .refused .said {
    margin-top: 4px;
    max-height: 14em;
    overflow: auto;
  }
</style>
