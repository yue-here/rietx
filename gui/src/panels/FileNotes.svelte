<script lang="ts">
  /** What reading a CIF or an instrument file changed or left out: a short line
   *  each, and the reader's words in a fold. Nothing where it changed nothing
   *  (Yue, 2026-12-23). */
  import ReaderSaid from "./ReaderSaid.svelte";
  import ReadNotes from "./ReadNotes.svelte";
  import { shortNotes, type ReadNote } from "../lib/readnotes";
  import type { HelpCorpus } from "../lib/help";

  let { notes = [], corpus = null, structure = null }: {
    notes?: readonly ReadNote[] | null;
    corpus?: HelpCorpus | null;
    /** the structure the notes' paths index */
    structure?: any;
  } = $props();
</script>

{#if notes?.length}
  <ReadNotes lines={shortNotes(notes, corpus, structure)} />
  <details>
    <summary class="muted" title="Show or hide what the reader changed">How the file was read</summary>
    <ReaderSaid {notes} />
  </details>
{/if}

<style>
  summary {
    cursor: pointer;
  }
</style>
