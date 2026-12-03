<script lang="ts">
  /**
   * A space-group symbol, typeset (WP-2131; the maintainer's ruling of
   * 2026-11-08). The pieces are `lib/spacegroup.ts:typesetSpaceGroup`'s, the
   * GUI's one typesetter (WP-2250), so the typesetting is tested without a DOM;
   * the face is app.css's `.sg`. The setting (`:H`) is set small in the serif
   * face after the symbol, as the Parameters headers set it (the maintainer,
   * 2026-12-03, WP-2250 question 2). One italic run per word is this
   * component's drawing until he rules on question 1.
   */
  import { typesetSpaceGroup } from "./lib/spacegroup";

  let { symbol }: { symbol: string } = $props();
  const tokens = $derived(typesetSpaceGroup(symbol, { mergeItalics: false }));
  const ext = $derived(tokens.find((t) => t.kind === "ext")?.text.slice(1).trim() ?? "");
</script>

<span class="sg">{#each tokens as t, i (i)}{#if t.kind === "bar"}<span
  class="bar">{t.text}</span>{:else if t.kind === "screw"}{t.text}<sub>{t.sub}</sub>{:else if t.kind
  === "italic"}<i>{t.text}</i>{:else if t.kind === "slash"}/{:else if t.kind === "digit"}{t.text}{/if}{/each}{#if
  ext}<small>:{ext}</small>{/if}</span>
