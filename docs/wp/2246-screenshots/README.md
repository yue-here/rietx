# WP-2246 — question 3's two sizes and the symbol's gap, before and after

The Parameters panel of the rebuilt page at `/next`, 1440 × 900, on the `fap` example (the
public fluorapatite tutorial pattern). Crops are at 2× and whole windows at 1×. A magenta box
marks the two places that changed; it is not part of the design. Before is `main` at
`00c0c30e4`; after is this branch.

## What to decide

1. **Do the phase band and the unit read right on the type scale?** The space group drops from
   14.84 px to 14 px, the size of "hexagonal" beside it. The space between the symbol and
   "hexagonal" goes from 12 px to 8 px, the step between the name and the symbol. Measured
   from ink to ink it closes from 13.2 px to 9.1 px. Today's page already sets that gap at
   8 px. A unit such as Å grows from 12.18 px to 13 px. Its number is 13 px too: the value box sets the digits at
   `--text-sm` (`.ink` in `next/Params.svelte`). So the unit is now the same size as its
   number and differs only in colour and typeface. Before, it was 0.8 px under the number. The
   ruling of 2026-12-01 assumed a 14 px number, with the unit a pixel under it. The same rule
   also sets the unit in the value popover (the limits row), where it grows from 11.3 px to
   13 px, beside 13 px words; the screenshots do not show that popover. Accept as built, or
   keep the unit smaller than its number; practice would then add a step under `--text-sm`
   to the type scale rather than a literal. Lean: accept, because both sizes now sit on the
   scale you asked for and the gap matches its neighbour.

   | Before | After |
   |---|---|
   | <img src="band-before-light.png" width="420"> | <img src="band-after-light.png" width="420"> |
   | <img src="unit-before-light.png" width="420"> | <img src="unit-after-light.png" width="420"> |

<details>
<summary>Dark theme and whole windows</summary>

| Before | After |
|---|---|
| <img src="band-before-dark.png" width="420"> | <img src="band-after-dark.png" width="420"> |
| <img src="unit-before-dark.png" width="420"> | <img src="unit-after-dark.png" width="420"> |
| <img src="window-before-light.png" width="420"> | <img src="window-after-light.png" width="420"> |
| <img src="window-before-dark.png" width="420"> | <img src="window-after-dark.png" width="420"> |

</details>
