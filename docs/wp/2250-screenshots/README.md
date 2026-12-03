# WP-2250 — how each place draws a space-group symbol

The GUI draws a typeset space-group symbol at six places: the start screen and the New project
dialog (today's GUI and `/next`), both Parameters headers, and the Judge step's extinction list
at `/next`. This WP gave them one typesetter, and every place still draws the same pixels as
before. The places still draw the symbol three different ways, and each way follows a different
reading of the 2026-11-06 to 11-08 rulings. Synthetic LaB₆ and the GUI tests' public structures,
1300 px wide, device scale 2, from this branch's build.

## What to decide

1. **One italic run, or one per word?** The Parameters headers set the letters of `Pm3̄m` as
   one italic run. The start screen, the New project dialog and the Judge step set one run per
   word. In the start screen's face the difference is a fraction of a pixel of kerning.
   In the Judge step each run carries a 0.08 em right margin, so `P` and `m` stand about 1 px
   apart. A: one run everywhere, as print sets a symbol. B: one run per word everywhere.
   Lean: A, because a symbol is one word in print.

   | A: one run (Parameters header, `/next`) | B: one run per word (start screen, `/next`) |
   |---|---|
   | <img src="r-header-next-Pm3m.png" width="280"> | <img src="r-start-next-Pm3m.png" width="300"> |
   | <img src="r-header-today-Pm3m.png" width="400"> | <img src="r-judge-next-Pm3m.png" width="122"> |

2. **Where the setting goes.** `R -3 c:H` ends in a setting, `:H`. The Parameters headers set it
   small in the serif face after the symbol. The start screen and the New project dialog set it
   in the muted colour and the window's sans face. A: small in the serif face, the 2026-11-07
   form. B: beside the symbol in the sans face, the 2026-11-08 form. Lean: A.

   | A: small, serif (Parameters header) | B: beside, sans (start screen) |
   |---|---|
   | <img src="r-header-next-R3cH.png" width="386"> | <img src="r-start-next-R3cH.png" width="244"> |

3. **One look for every place.** Four stylesheets draw the symbol. The start screen's sheet
   draws a rotoinversion's bar as a rule 0.07 em above the digit and spaces letters by 0.015 em.
   The three component sheets draw the bar as an overline and add 0.08 em after each italic run.
   They also differ in letter spacing and in the subscript's size. One component with one sheet
   follows from questions 1 and 2, and needs your pick of the bar and the spacing. No lean.

   | Start screen and New project (`app.css`) | Parameters header, today |
   |---|---|
   | <img src="r-start-next-Pm3m.png" width="300"> | <img src="r-header-today-Pm3m.png" width="400"> |

   | Parameters header, `/next` | Judge step, `/next` |
   |---|---|
   | <img src="r-header-next-Pm3m.png" width="280"> | <img src="r-judge-next-Pm3m.png" width="122"> |

Nothing waits on these answers: each place draws as it did before this WP.

<details>
<summary>Whole windows, the symbol boxed in red, its row at 4x below</summary>

The local file paths are painted over in the ground colour: the path after each Recent row
on the start screen, and the New project dialog's Where field.

| | |
|---|---|
| <img src="q1-header-today.png" width="420"> | <img src="q1-header-next.png" width="420"> |
| <img src="q1-start-next.png" width="420"> | <img src="q1-newproject-today.png" width="420"> |
| <img src="q1-judge-next.png" width="420"> | <img src="q2-header-next.png" width="420"> |
| <img src="q2-start-next.png" width="420"> | |

</details>
