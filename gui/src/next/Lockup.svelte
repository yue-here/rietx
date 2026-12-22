<script lang="ts">
  /**
   * The brand lockup: the site's mark beside the `rietx` wordmark, as the
   * landing page and the manual draw it in their headers. The start screen
   * shows it over the version (Yue, 2026-12-17: "I think it's okay to have the
   * lockup and the version number on the start screen"), where the prototype
   * draws its wordmark.
   *
   * The mark is `docs/landing/src/favicon.svg`'s drawing, copied inline so it
   * takes the theme's accent; `tests/test_manual.py` holds the copy to the
   * favicon, so it is never redrawn. The lengths are the site's `--mark-*`
   * (WP-2122), in the wordmark's em: the Kα2 tip on the x-height, the bar a
   * stem thick, its top edge on the baseline, and one x-height of ink between
   * the bar's end and the `r`. The wordmark's size and weight are app.css's
   * `.wordmark`, the start screen's name since WP-2131 and the one type size
   * outside the scale; they are the prototype's.
   */
</script>

<div class="wordmark lockup" role="img" aria-label="rietx">
  <svg viewBox="0 0 32 32" aria-hidden="true"><path d="M2 26 C7 26 9 23 11.5 3.5 C14 23 16 26 21 26 Z"/><path d="M17 26 C20 26 21.5 24 23 13 C24.5 24 26 26 29 26 Z"/><rect x="1.5" y="25.5" width="29" height="3.1"/></svg>
  <span aria-hidden="true">rietx</span>
</div>

<style>
  .lockup {
    --mark-unit: calc(0.51em / 12.5);
    display: inline-flex;
    align-items: baseline;
    gap: calc(0.51em - 1.5 * var(--mark-unit) - 0.0667em);
    color: var(--fg);
  }

  svg {
    flex: none;
    position: relative;
    top: calc(6.5 * var(--mark-unit));
    width: calc(32 * var(--mark-unit));
    height: calc(32 * var(--mark-unit));
    fill: var(--accent);
  }
</style>
