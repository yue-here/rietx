# WP-2246 — the band's name at the words' size, before and after

The Parameters panel of the rebuilt page at `/next`, 1440 × 900. The one-phase pictures use
the `fap` example (the public fluorapatite tutorial pattern). The two-phase pictures use the
`nac` example (the public APS 11-BM pattern of NAC with a CaF₂ impurity). Crops are at 2× and
whole windows at 1×. A magenta box on a whole window marks the crop; it is not part of the
design. Before is this branch with the old band rule put back by an injected stylesheet;
after is this branch as built.

## What to decide

1. **Does the band read right with its name at 14 px?** You ruled on 2026-12-03 that the name
   should be the same size as everything else, because its bold and its darker ground already
   set it apart. The name drops from 17 px to 14 px, the size of the space group, the crystal
   system and the rows below. It keeps its bold (weight 600), its 2 px rule above and its
   ground. The band stays 44 px tall, so nothing under it moves. The Instrument band shares
   the rule and changes the same way. A group's name inside a phase, such as Cell, was already
   14 px bold, so the band and the group now differ by the ground and the rule alone. Accept
   as built, or say what should change. Lean: accept, since it is your ruling as drawn.

   | Before | After |
   |---|---|
   | <img src="band-name-before-light.png" width="420"> | <img src="band-name-after-light.png" width="420"> |

2. **Do consecutive bands still separate?** On `nac` with every band shut, the two phase bands
   and the Instrument band sit one under another. Each still has a 14 px gap above it, its own
   rule and its own ground. Accept, or ask for more separation. Lean: accept, since the gap,
   rule and ground did not change.

   | Before | After |
   |---|---|
   | <img src="two-phase-name-before-light.png" width="420"> | <img src="two-phase-name-after-light.png" width="420"> |

<details>
<summary>Dark theme and whole windows</summary>

| Before | After |
|---|---|
| <img src="band-name-before-dark.png" width="420"> | <img src="band-name-after-dark.png" width="420"> |
| <img src="two-phase-name-before-dark.png" width="420"> | <img src="two-phase-name-after-dark.png" width="420"> |

| Light | Dark |
|---|---|
| <img src="window-band-name-after-light.png" width="420"> | <img src="window-band-name-after-dark.png" width="420"> |
| <img src="window-two-phase-name-after-light.png" width="420"> | <img src="window-two-phase-name-after-dark.png" width="420"> |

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
| <img src="band-before-light.png" width="420"> | <img src="band-after-light.png" width="420"> |
| <img src="unit-before-light.png" width="420"> | <img src="unit-after-light.png" width="420"> |
| <img src="band-before-dark.png" width="420"> | <img src="band-after-dark.png" width="420"> |
| <img src="unit-before-dark.png" width="420"> | <img src="unit-after-dark.png" width="420"> |
| <img src="window-before-light.png" width="420"> | <img src="window-after-light.png" width="420"> |
| <img src="window-before-dark.png" width="420"> | <img src="window-after-dark.png" width="420"> |

</details>
