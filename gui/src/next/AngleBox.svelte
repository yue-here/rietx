<script lang="ts">
  /**
   * A 2θ that is read and typed in one place (WP-2436): each Peaks window's
   * angle, and the two ends of the overview's range. Enter takes what is typed,
   * and so does leaving the box. Escape drops it. A refused text stays under
   * Enter, marked, until it is changed, and is dropped on leaving. The reason is
   * said either way, by `onrefused`.
   */
  import { tick } from "svelte";
  import { readAngle } from "../lib/peakstrip";

  let { value, of = "", label, hint, take, onrefused }: {
    value: number;
    /** what the angle belongs to: what was typed for another is dropped */
    of?: string;
    label: string;
    hint: string;
    /** put the typed 2θ to use, or say why not */
    take: (v: number) => string;
    onrefused: (why: string) => void;
  } = $props();

  const shown = $derived(`${value.toFixed(2)}°`);
  let draft = $state.raw<{ of: string; text: string; why: string } | null>(null);
  /** what is typed, or null while the box shows its value */
  const typed = $derived(draft?.of === of ? draft.text : null);
  /** why it was refused */
  const why = $derived(typed === null ? "" : draft!.why);
  let box: HTMLInputElement | undefined = $state();

  /** Show the value again. The box is written too, since a text typed and given
   *  up in one turn leaves nothing for the page to redraw. */
  function rest() {
    draft = null;
    void tick().then(() => { if (typed === null && box) box.value = shown; });
  }

  function commit() {
    if (typed === null) return;
    // the text as it stood is no edit
    const text = typed;
    const no = text.trim().replace(/°$/, "") === shown.slice(0, -1) ? "" : take(readAngle(text));
    if (!no) return rest();
    draft = { of, text, why: no };
    onrefused(no);
  }

  async function keydown(event: KeyboardEvent) {
    if (event.key === "Enter") {
      event.preventDefault();
      commit();
      await tick();
      box?.select();
    } else if (event.key === "Escape") {
      event.stopPropagation();
      rest();
      box?.blur();
    }
  }

  function blur() {
    // a text Enter refused has had its reason said
    if (!why) commit();
    rest();
  }
</script>

<input class="at mono" class:bad={!!why} bind:this={box} value={typed ?? shown} aria-label={label} aria-invalid={!!why}
  title={why || hint} inputmode="decimal" autocomplete="off" spellcheck="false"
  onfocus={() => box?.select()} oninput={() => (draft = { of, text: box!.value, why: "" })} onkeydown={keydown} onblur={blur} />

<style>
  /* the tint of a value that can be typed in (gui/STYLE.md § Components). A
     constant width, so what follows stays put as the angle gains a digit */
  .at {
    flex: none;
    box-sizing: content-box;
    width: 7ch;
    height: 20px;
    padding: 0 2px;
    border: 1px solid transparent;
    border-radius: 4px;
    background: color-mix(in srgb, var(--hover) 55%, var(--panel));
    color: var(--fg);
    font-size: var(--text);
    font-weight: inherit;
    text-align: center;
  }

  .at:focus {
    outline: 2px solid var(--accent);
    outline-offset: -1px;
  }

  .at.bad {
    outline-color: var(--bad);
  }
</style>
