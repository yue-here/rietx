<script lang="ts">
  /** What a file's reader changed, at the place the file is chosen: one short
   *  line each (`lib/readnotes.ts`), whose term opens the explanation. */
  import Help from "../Help.svelte";
  import type { NoteLine } from "../lib/readnotes";

  let { lines }: { lines: NoteLine[] } = $props();
</script>

{#each lines as line (line.code)}
  <p class={line.level === "error" ? "bad" : "warn"}><Help for="diagnostics:{line.code}">{line.text}</Help></p>
{/each}

<style>
  p {
    margin: 0;
  }
</style>
