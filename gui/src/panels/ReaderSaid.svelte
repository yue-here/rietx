<script lang="ts">
  /** A reader's whole notes, one paragraph each, in the reader's own words. */
  import type { ReadNote } from "../lib/readnotes";

  let { notes }: { notes: readonly ReadNote[] } = $props();
</script>

{#each notes as note (note.code + note.message)}
  <p class={note.level === "error" ? "bad" : note.level === "warning" ? "warn" : "muted"}>
    <span class="mono">{note.code}</span> {note.message}
  </p>
{/each}

<style>
  p {
    margin: 6px 0 0;
  }
</style>
