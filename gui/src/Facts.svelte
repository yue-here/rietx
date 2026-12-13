<script lang="ts">
  /**
   * A few facts about one thing, each with its label: what a line of values
   * joined by centre dots used to be (`STYLE.md` § Components). `inline` runs
   * the pairs along one line and wraps them, for a place one line high;
   * otherwise they stand in two columns, so labels and values line up.
   */
  let { facts, inline = false }: { facts: readonly (readonly [string, string])[]; inline?: boolean } = $props();
</script>

<dl class:inline>
  {#each facts as [label, value] (label)}
    <div><dt>{label}</dt><dd>{value}</dd></div>
  {/each}
</dl>

<style>
  dl {
    display: grid;
    grid-template-columns: max-content auto max-content auto;
    gap: 2px 16px;
    margin: 0;
  }

  /* a pair is one element, so it never breaks across two lines */
  div {
    display: grid;
    grid-column: span 2;
    grid-template-columns: subgrid;
  }

  dt {
    color: var(--muted);
  }

  dd {
    margin: 0;
    font-variant-numeric: tabular-nums;
  }

  .inline {
    display: flex;
    flex-wrap: wrap;
  }

  .inline div {
    display: flex;
    gap: 6px;
  }
</style>
