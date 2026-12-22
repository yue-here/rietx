<script lang="ts">
  /** A file's warnings at the place it was imported, one short line each. */
  import Help from "../Help.svelte";
  import type { HelpCorpus } from "../lib/help";
  import { shortNotes, type ReadNote } from "../lib/readnotes";

  let { notes, corpus = null, structure = null }: {
    notes: readonly ReadNote[] | null | undefined;
    corpus?: HelpCorpus | null;
    /** the structure the notes' paths index, for an atom's label */
    structure?: any;
  } = $props();

  const lines = $derived(shortNotes(notes, corpus, structure));
</script>

{#each lines as line, i (i)}
  <p class={line.level === "error" ? "bad" : "warn"}><Help for="diagnostics:{line.code}">{line.text}</Help></p>
{/each}

<style>
  p {
    margin: 0;
  }
</style>
