<script lang="ts">
  /**
   * `SpaceGroup.svelte` and `lib/symmetry.ts:symbolTokens` as they stood on
   * c7fc24447, frozen in one file for `SpaceGroup.test.ts` (WP-2250): the
   * component's markup is held to this one's for every symbol the package
   * spells. The markup below is the old component's, byte for byte. Delete
   * this file when the maintainer rules on WP-2250's questions 1 and 2.
   */
  type SymbolToken =
    | { kind: "letter"; text: string }
    | { kind: "digit"; text: string }
    | { kind: "bar"; text: string }
    | { kind: "screw"; text: string; sub: string }
    | { kind: "slash"; text: "/" };

  function symbolTokens(symbol: string): { tokens: SymbolToken[]; ext: string } {
    const [body, ext = ""] = (symbol ?? "").split(":");
    const tokens: SymbolToken[] = [];
    for (const word of body.trim().split(/\s+/).filter(Boolean)) {
      word.split("/").forEach((part, i) => {
        if (i) tokens.push({ kind: "slash", text: "/" });
        if (/^-\d$/.test(part)) tokens.push({ kind: "bar", text: part[1] });
        else if (/^\d\d$/.test(part)) tokens.push({ kind: "screw", text: part[0], sub: part[1] });
        else if (/^\d$/.test(part)) tokens.push({ kind: "digit", text: part });
        else if (part) tokens.push({ kind: "letter", text: part });
      });
    }
    return { tokens, ext: ext.trim() };
  }

  let { symbol }: { symbol: string } = $props();
  const parts = $derived(symbolTokens(symbol));
</script>

<span class="sg">{#each parts.tokens as t, i (i)}{#if t.kind === "bar"}<span
  class="bar">{t.text}</span>{:else if t.kind === "screw"}{t.text}<sub>{t.sub}</sub>{:else if t.kind
  === "letter"}<i>{t.text}</i>{:else}{t.text}{/if}{/each}</span>{#if parts.ext}<span
  class="muted"> :{parts.ext}</span>{/if}
