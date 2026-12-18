# WP-2246 — the band's name back at 17 px

The Parameters panel of the rebuilt page at `/next`, 1440 × 900. The one-phase pictures use
the `fap` example (the public fluorapatite tutorial pattern). The two-phase pictures use the
`nac` example (the public APS 11-BM pattern of NAC with a CaF₂ impurity). Crops are at 2× and
whole windows at 1×. A magenta box on a whole window marks the crop; it is not part of the
design. Before is the 14 px name you saw at `8e5de6500`, put back on this branch by an injected
stylesheet. After is this branch as built.

## What to decide

1. **Is the band's name right at 17 px again?** On 2026-12-03 you took back the 14 px name:
   "I take it back, the smaller name looks bad." The name is back at 17 px, bold (weight 600),
   on its ground under its 2 px rule. The space group and the crystal system after it stay at
   14 px, the size of the rows below. The band stays 44 px tall, so nothing under it moves.
   The Instrument band shares the rule and changes the same way. Accept as built, or say what
   should change. Lean: accept, since it is the size you asked to have back.

   | Before (14 px) | After (17 px) |
   |---|---|
   | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2246-screenshots/band-name-before-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2246-screenshots/band-name-after-light.png" width="420"> |

2. **Do consecutive bands still separate?** On `nac` with every band shut, the two phase bands
   and the Instrument band sit one under another, each with a 14 px gap above it, its own rule
   and its own ground. Lean: accept, since only the name's size changed.

   | Before (14 px) | After (17 px) |
   |---|---|
   | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2246-screenshots/two-phase-name-before-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2246-screenshots/two-phase-name-after-light.png" width="420"> |

<details>
<summary>Dark theme and whole windows</summary>

| Before | After |
|---|---|
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2246-screenshots/band-name-before-dark.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2246-screenshots/band-name-after-dark.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2246-screenshots/two-phase-name-before-dark.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2246-screenshots/two-phase-name-after-dark.png" width="420"> |

| Light | Dark |
|---|---|
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2246-screenshots/window-band-name-after-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2246-screenshots/window-band-name-after-dark.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2246-screenshots/window-two-phase-name-after-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2246-screenshots/window-two-phase-name-after-dark.png" width="420"> |

</details>

<details>
<summary>Settled on 2026-12-02: the space group, the unit and the symbol's gap</summary>

The space group dropped from 14.84 px to 14 px, the size of "hexagonal" beside it. The gap
between the symbol and "hexagonal" went from 12 px to 8 px, the step between the name and the
symbol. A unit such as Å grew from 12.18 px to 13 px, the size of its number in the value box.
Before is `main` at `00c0c30e4`; after is this branch at the time, with the band's name still
at 17 px.

| Before | After |
|---|---|
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2246-screenshots/band-before-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2246-screenshots/band-after-light.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2246-screenshots/unit-before-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2246-screenshots/unit-after-light.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2246-screenshots/band-before-dark.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2246-screenshots/band-after-dark.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2246-screenshots/unit-before-dark.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2246-screenshots/unit-after-dark.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2246-screenshots/window-before-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2246-screenshots/window-after-light.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2246-screenshots/window-before-dark.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2246-screenshots/window-after-dark.png" width="420"> |

</details>
