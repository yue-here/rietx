<script lang="ts">
  /**
   * The tabs of a window too narrow for two panels side by side (WP-2410):
   * one column of icons for both sets, the graphs' above the model's, in
   * place of a strip over each pane. A side by side window keeps its words.
   *
   * It gives the height of two strips back to the panes for 44 px of width,
   * and stays put while a short window shows one pane at a time, so any tab
   * is one click away. A tab is current only while its pane is up, and a
   * click on the current one hides its pane, as VS Code's column does.
   */
  import type { Snippet } from "svelte";

  import Icon from "./Icon.svelte";
  import type { IconName } from "../lib/icons";
  import { withKey } from "../lib/keys";
  import { RAIL_WIDTH } from "../lib/resize";
  import { tabListKey, tabStop } from "../lib/tabstrip";

  /** an icon's least height, under which the rail scrolls */
  const LEAST = 28;

  export type RailTab = { id: string; label: string; count?: number; live?: boolean; key: string };
  export type RailGroup = {
    label: string;
    /** "graph" or "tab", as the tooltip says it */
    noun: string;
    tabs: readonly RailTab[];
    current: string | null;
    onpick: (id: string) => void;
    /** hide the group's pane */
    onhide: () => void;
    /** the group's `?` */
    help?: Snippet;
  };

  let { groups }: { groups: readonly RailGroup[] } = $props();
</script>

<nav class="rail" aria-label="Panels" data-tip-side="right" style:width="{RAIL_WIDTH}px" style:--least="{LEAST}px">
  {#each groups as group, k (group.label)}
    {#if k}<hr />{/if}
    <div class="set" role="tablist" aria-orientation="vertical" aria-label={group.label}
      tabindex="-1" onkeydown={tabListKey}
      style:min-height="{group.tabs.length * LEAST}px">
      {#each group.tabs as t (t.id)}
        {@const up = group.current === t.id}
        <button class="railtab" role="tab" aria-selected={up}
          tabindex={tabStop(group.current, t.id, group.tabs[0].id)}
          aria-label={t.count ? `${t.label}, ${t.count} waiting` : t.live ? `${t.label}, agent attached` : t.label}
          title={withKey(`${up ? "Hide" : "Show"} the ${t.label} ${group.noun}${t.count ? `: ${t.count} waiting` : t.live ? ", with an agent attached" : ""}`, t.key)}
          onclick={() => (up ? group.onhide() : group.onpick(t.id))}
          ><Icon name={t.id as IconName} />{#if t.count}<span class="tally" aria-hidden="true">{t.count}</span>{:else if t.live}<span
            class="tally dot" aria-hidden="true"></span>{/if}</button>
      {/each}
    </div>
    {@render group.help?.()}
  {/each}
</nav>

<style>
  .rail {
    flex: none;
    display: flex;
    flex-direction: column;
    align-items: stretch;
    box-sizing: border-box;
    padding: 4px 0;
    border-right: 1px solid var(--line);
    background: var(--bg);
    overflow: hidden auto;
    scrollbar-width: none;
  }

  .set {
    display: flex;
    flex-direction: column;
    flex: 0 1 auto;
  }

  /* 36 px where there is room, and down to `LEAST` before the rail scrolls */
  .railtab {
    position: relative;
    display: flex;
    align-items: center;
    justify-content: center;
    flex: 0 1 36px;
    min-height: var(--least);
    padding: 0;
    border: 0;
    border-left: 2px solid transparent;
    border-right: 2px solid transparent;
    border-radius: 0;
    background: none;
    color: var(--muted);
    cursor: pointer;
  }

  .railtab[aria-selected="true"] {
    color: var(--fg);
    border-left-color: var(--accent);
  }

  @media (hover: hover) {
    .railtab:hover {
      color: var(--fg);
    }
  }

  .railtab:focus-visible {
    outline-offset: -2px;
  }

  .tally {
    position: absolute;
    top: 2px;
    right: 1px;
    min-width: 12px;
    box-sizing: border-box;
    padding: 0 2px;
    border-radius: 6px;
    background: var(--accent-ink);
    color: var(--bg);
    font-size: var(--text-xs);
    line-height: 12px;
    text-align: center;
  }

  .tally.dot {
    top: 5px;
    right: 4px;
    width: 6px;
    min-width: 0;
    height: 6px;
    padding: 0;
    background: var(--muted);
  }

  hr {
    flex: none;
    width: 24px;
    margin: 4px auto;
    border: 0;
    border-top: 1px solid var(--line);
  }

  .rail > :global(.help) {
    flex: none;
    margin: 0 auto;
  }
</style>
