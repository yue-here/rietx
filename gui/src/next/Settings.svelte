<script lang="ts">
  /**
   * Settings (WP-2215), a modal dialog opened from the top bar's cog or ⌘,.
   *
   * The theme is three choices, Match system first and the default (the
   * maintainer, 2026-11-09). Density and Numbers follow, as the prototype
   * draws them (ruled 2026-11-07; built on Yue's note of 2026-12-17), each
   * defaulting to today's look (`lib/prefs.svelte.ts`). The version, which
   * left the header with the wordmark (WP-2214 rows 3 and 4), is the About
   * line at the foot, as VS Code's About is.
   */
  import { DENSITIES, NUMBER_FORMATS, type Density, type NumberFormat } from "../lib/prefs.svelte";
  import type { ThemeChoice } from "../lib/theme";
  import { tip } from "../lib/keys";

  let {
    choice,
    density = "default",
    numbers = "sci",
    agentView = true,
    version = "",
    onchoose,
    ondensity = () => {},
    onnumbers = () => {},
    onagentview = () => {},
    onclose,
  }: {
    choice: ThemeChoice;
    density?: Density;
    numbers?: NumberFormat;
    /** an attached agent may read what is on screen (WP-2401) */
    agentView?: boolean;
    version?: string;
    onchoose: (choice: ThemeChoice) => void;
    ondensity?: (density: Density) => void;
    onnumbers?: (format: NumberFormat) => void;
    onagentview?: (on: boolean) => void;
    onclose: () => void;
  } = $props();

  const THEMES: Array<[ThemeChoice, string]> = [
    ["system", "Match system"],
    ["light", "Light"],
    ["dark", "Dark"],
  ];

  let done: HTMLButtonElement | undefined = $state();

  $effect(() => {
    done?.focus({ preventScroll: true });
  });

  function keydown(event: KeyboardEvent) {
    if (event.key !== "Escape") return;
    event.stopPropagation();
    event.preventDefault();
    onclose();
  }
</script>

<svelte:window onkeydowncapture={keydown} />

<div class="scrim" role="presentation" onpointerdown={(e) => e.target === e.currentTarget && onclose()}>
  <div class="dlg" role="dialog" aria-modal="true" aria-labelledby="settings-title">
    <h2 id="settings-title">Settings</h2>
    <div class="row">
      <span class="label">Theme</span>
      <div class="segmented" role="radiogroup" aria-label="Theme">
        {#each THEMES as [value, label] (value)}
          <button class:on={choice === value} role="radio" aria-checked={choice === value}
            onclick={() => onchoose(value)}
            title={value === "system" ? "Follow the computer's light or dark setting" : `Use the ${value} theme`}>{label}</button>
        {/each}
      </div>
    </div>
    <div class="row">
      <span class="label">Density</span>
      <div class="segmented" role="radiogroup" aria-label="Density">
        {#each DENSITIES as [value, label] (value)}
          <button class:on={density === value} role="radio" aria-checked={density === value}
            onclick={() => ondensity(value)}
            title={`Set the window's text and rows to ${label.toLowerCase()} size`}>{label}</button>
        {/each}
      </div>
    </div>
    <div class="row">
      <span class="label">Numbers</span>
      <div class="segmented" role="radiogroup" aria-label="Numbers">
        {#each NUMBER_FORMATS as [value, label] (value)}
          <button class:on={numbers === value} role="radio" aria-checked={numbers === value}
            onclick={() => onnumbers(value)}
            title={value === "plain" ? "Write every number out in full" : "Write very small and very large numbers with a power of ten"}>{label}</button>
        {/each}
      </div>
    </div>
    <div class="row">
      <span class="label">Agent</span>
      <label class="check"
        ><input type="checkbox" checked={agentView} onchange={(e) => onagentview(e.currentTarget.checked)}
          title="Let an attached agent read the graph, the 2θ range and the selection you have on screen" />
        Sees your 2θ range and selection</label>
    </div>
    <div class="foot">
      <span class="about">rietx <span class="num">{version}</span></span>
      <button class="ghost" bind:this={done} onclick={onclose} title={tip("Close", "close")}>Done</button>
    </div>
  </div>
</div>

<style>
  .scrim {
    position: fixed;
    inset: 0;
    z-index: 30;
    display: flex;
    align-items: flex-start;
    justify-content: center;
    padding-top: 72px;
    background: color-mix(in srgb, var(--fg) 22%, transparent);
  }

  .dlg {
    box-sizing: border-box;
    min-width: min(478px, 100vw - 16px);
    max-width: calc(100vw - 16px);
    padding: 18px;
    background: var(--panel);
    border: 1px solid var(--line);
    border-radius: 10px;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.18);
  }

  h2 {
    margin: 0 0 14px;
  }

  /* the prototype's settings row: at least 36 px, so the rows stack evenly */
  .row {
    display: flex;
    align-items: center;
    gap: 16px;
    min-height: 36px;
  }

  .label {
    flex: 0 0 92px;
    color: var(--muted);
  }

  /* narrower than a label beside its choice, each label stands over it */
  @media (max-width: 440px) {
    .row {
      flex-direction: column;
      align-items: flex-start;
      gap: 2px;
      margin-bottom: 10px;
    }

    .label {
      flex: none;
    }
  }

  .check {
    display: inline-flex;
    align-items: center;
    gap: var(--s2);
  }

  .foot {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-top: 22px;
  }

  .about {
    color: var(--muted);
  }

  /* a number, so mono (`gui/STYLE.md` § Type) */
  .about .num {
    font-family: var(--mono-family);
  }
</style>
