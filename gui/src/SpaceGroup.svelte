<script lang="ts">
  /**
   * A space-group or extinction symbol, typeset (WP-2131; the maintainer's
   * ruling of 2026-11-08). Every place that draws a typeset symbol draws it
   * through this component (WP-2250): the start screen, the New project
   * dialog, both Parameters headers and the Judge step. The pieces are
   * `lib/spacegroup.ts:typesetSpaceGroup`'s, so the typesetting is tested
   * without a DOM; the face is app.css's `.sg`, one sheet for every place. The
   * setting (`:H`) is set small in the serif face after the symbol (the
   * maintainer, 2026-12-03, WP-2250 question 2). The bracket of a label for a
   * group with no standard name is upright, spaces kept (WP-2221). A caller sets only where the
   * symbol stands and its size, never its drawing.
   */
  import { typesetSpaceGroup } from "./lib/spacegroup";

  let { symbol }: { symbol: string } = $props();
  const tokens = $derived(typesetSpaceGroup(symbol));
</script>

<span class="sg" aria-label={symbol}>{#each tokens as t, i (i)}{#if t.kind === "bar"}<span
  class="bar">{t.text}</span>{:else if t.kind === "screw"}{t.text}<sub>{t.sub}</sub>{:else if t.kind
  === "italic"}<i>{t.text}</i>{:else if t.kind === "slash"}/{:else if t.kind === "dash"}–{:else if t.kind
  === "ext"}<small>{t.text}</small>{:else}{t.text}{/if}{/each}</span>
