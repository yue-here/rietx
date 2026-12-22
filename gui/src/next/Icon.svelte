<script lang="ts">
  /** One of `lib/icons.ts`'s drawings. It carries no name: the control it sits
   *  in has the words, as its label and its tooltip. */
  import { ICONS, type IconName } from "../lib/icons";

  let { name }: { name: IconName } = $props();
</script>

<svg class="icon" viewBox="0 0 16 16" aria-hidden="true"><path d={ICONS[name]} /></svg>

<style>
  .icon {
    flex: none;
    width: 16px;
    height: 16px;
    fill: none;
    stroke: currentColor;
    stroke-width: 1.3;
    stroke-linecap: round;
    stroke-linejoin: round;
  }
</style>
