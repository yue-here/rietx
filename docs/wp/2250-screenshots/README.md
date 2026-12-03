# WP-2250 — how each place draws a space-group symbol

The GUI draws a typeset space-group symbol at six places: the start screen and the New project
dialog (today's GUI and `/next`), both Parameters headers, and the Judge step's extinction list
at `/next`. This WP gave them one typesetter. You ruled questions 2 and 3 on 2026-12-03, and
this branch now draws them. Question 1 is open, rewritten below. Synthetic LaB₆ and the GUI
tests' public structures, 1300 px wide, device scale 2, from this branch's build.

## What to decide

1. **Are a symbol's neighbouring letters drawn as one piece of text, or one piece per letter?**
   A symbol such as Pm3̄m is stored as `P m -3 m`, with a space between its parts. The GUI drops
   the spaces when it draws the symbol, which leaves P and m side by side. It can draw them in
   two ways. A: as one piece of italic text, "Pm". The font then sets the space between the two
   letters as it would in a printed word. B: as two pieces, "P" and "m", one per stored part.
   The font cannot adjust the space between two separate pieces. The Judge step's stylesheet
   also adds a sliver of space after each italic piece, 0.08 of the type size (about 1 px). So
   under B the Judge step sets P and m about 1 px further apart than print does. On the start
   screen B differs from A by a fraction of a pixel. The Parameters headers draw A. The start
   screen, the New project dialog and the Judge step draw B. Lean: A, because print sets
   a symbol's letters as one word.

   The same symbol from the `/next` Parameters header, enlarged 6 times. A is the page as it
   draws. B is the same page with the two letters written into it as two pieces, which is the
   markup the Judge step writes. Look at the space between P and m.

   | A: one piece | B: one piece per letter |
   |---|---|
   | <img src="q1-one-piece.png" width="300"> | <img src="q1-piece-per-letter.png" width="300"> |

2. **Ruled A: the setting is small in the serif face, everywhere.** The start screen and the New
   project dialog now set `:H` as the Parameters headers do.

   | Before (start screen) | After (start screen) |
   |---|---|
   | <img src="r-start-next-R3cH.png" width="244"> | <img src="q2-start-after-light.png" width="420"> |

3. **Ruled: the `/next` header keeps its larger name, with the three words evenly spaced.** The
   name, the symbol and the system word now stand 9 px of blank apart on each side, measured on
   the drawn letters. Before, the symbol stood 8 px from the name and 14 px from the system word.
   Today's header stands at 8 px and 10 px. With corundum the setting `:H` ends the symbol, so its
   gaps are 10 px and 7.5 px, with the symbol nearer the system word.

   | Before (`/next`) | After (`/next`) |
   |---|---|
   | <img src="q3-header-before-light.png" width="410"> | <img src="q3-header-after-light.png" width="410"> |
   | <img src="q3-corundum-before-light.png" width="410"> | <img src="q3-corundum-after-light.png" width="410"> |

   | Today's header, for comparison |
   |---|
   | <img src="q3-header-today-light.png" width="410"> |

   **Still open from question 3: the bar and the letter spacing.** One stylesheet for every place
   also needs a choice of how the bar sits over the 3 and how far apart letters are set. You
   named today's Parameters header as the best looking. It draws the bar as an overline and sets
   letters 0.015 of the type size apart. Should every place take those two from it? Lean: yes.

<details>
<summary>Dark theme, whole windows, and the first round's pictures</summary>

Dark theme, after:

| | |
|---|---|
| <img src="q3-header-after-dark.png" width="410"> | <img src="q3-corundum-after-dark.png" width="410"> |
| <img src="q2-start-after-dark.png" width="420"> | |

The `/next` window, both phase headers boxed:

| Before | After |
|---|---|
| <img src="q3-window-before-light.png" width="420"> | <img src="q3-window-after-light.png" width="420"> |
| | <img src="q3-window-after-dark.png" width="420"> |

The first round's pictures, before the rulings. The local file paths are painted over in the
ground colour: the path after each Recent row on the start screen, and the New project dialog's
Where field.

| | |
|---|---|
| <img src="r-header-next-Pm3m.png" width="280"> | <img src="r-start-next-Pm3m.png" width="300"> |
| <img src="r-header-today-Pm3m.png" width="400"> | <img src="r-judge-next-Pm3m.png" width="122"> |
| <img src="r-header-next-R3cH.png" width="386"> | |
| <img src="q1-header-today.png" width="420"> | <img src="q1-header-next.png" width="420"> |
| <img src="q1-start-next.png" width="420"> | <img src="q1-newproject-today.png" width="420"> |
| <img src="q1-judge-next.png" width="420"> | <img src="q2-header-next.png" width="420"> |
| <img src="q2-start-next.png" width="420"> | |

</details>
