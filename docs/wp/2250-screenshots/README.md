# WP-2250 — how each place draws a space-group symbol

The GUI draws a typeset space-group symbol at six places: the start screen (today's GUI and
`/next`), the New project dialog, both Parameters headers, and the Judge step's extinction list at
`/next`. Since this round one component draws all of them, under one stylesheet. Synthetic LaB₆
and the GUI tests' public structures, 1300 px wide, device scale 2, from this branch's build.
Local file paths are painted over in the ground colour.

## What to decide

Nothing. You answered "fine" on 2026-12-03 to both open leans, read as follows.

1. **Ruled A: a symbol's neighbouring letters are one piece of italic text, everywhere.** The
   start screen, the New project dialog and the Judge step now set P and m in Pm3̄m as the
   Parameters headers did.
2. *(Ruled earlier the same day: the setting is small in the serif face.)*
3. **Ruled: every place takes today's Parameters header's look.** That is an overline bar over a
   rotoinversion's digit and letters set 0.015 of the type size apart. It also brings the
   header's room after an italic letter (0.08 of the type size) and its subscript size (10.5 px).

Two things changed in the headers themselves, because one stylesheet now draws every place:

- The start screen's stylesheet also reached both headers, and drew a second, thinner bar under
  the overline and 0.5 px of room either side of the barred digit. Both are gone. A barred symbol
  is 1 px narrower in each header. A symbol with no bar draws the same pixels as before.
- The `/next` header takes main's spacing from WP-2246 (the merge from main): one step of space,
  8 px, before the symbol and before the system word. Measured on the drawn letters, the name
  stands 8 px from the symbol and the symbol 10 px from the system word, on LaB₆. Today's header
  measures the same, 8 px and 10 px. The 2 px are the symbol's own room after its last italic
  letter. The previous round's 9 px and 9 px came from margins in pixels, off the spacing scale,
  and main's ruling on that header replaced them.

## Before and after, light theme

What a user sees change: the start screen and the New project dialog draw the bar as an overline
and set each symbol 1 to 2 px wider. The Judge step sets letters as one piece, so P and m stand
about 1 px closer, and a screw axis's subscript is about 1 px smaller.

**Start screen, `/next`**

| | |
|---|---|
| Before | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-start-next-before.png" width="546"> |
| After | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-start-next-after.png" width="553"> |

**Start screen, today**

| | |
|---|---|
| Before | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-start-today-before.png" width="521"> |
| After | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-start-today-after.png" width="528"> |

**New project dialog, today**

| | |
|---|---|
| Before | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-newproject-today-before.png" width="533"> |
| After | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-newproject-today-after.png" width="533"> |

**Parameters header, today**

| | |
|---|---|
| Before | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-params-today-before.png" width="237"> |
| After | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-params-today-after.png" width="236"> |

**Parameters header, `/next`**

| | |
|---|---|
| Before | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-params-next-before.png" width="187"> |
| After | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-params-next-after.png" width="186"> |

**Judge step, `/next`**

| | |
|---|---|
| Before | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-judge-next-before.png" width="399"> |
| After | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-judge-next-after.png" width="394"> |

<details>
<summary>Dark theme, and whole windows with each region boxed</summary>

Dark theme, after:

| Start, `/next` | Start, today | New project |
|---|---|---|
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-start-next-after-dark.png" width="260"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-start-today-after-dark.png" width="260"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-newproject-today-after-dark.png" width="260"> |

| Header, today | Header, `/next` | Judge step |
|---|---|---|
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-params-today-after-dark.png" width="260"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-params-next-after-dark.png" width="260"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-judge-next-after-dark.png" width="260"> |

Whole windows, light:

| Before | After |
|---|---|
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-window-start-next-before.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-window-start-next-after.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-window-start-today-before.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-window-start-today-after.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-window-newproject-today-before.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-window-newproject-today-after.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-window-params-today-before.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-window-params-today-after.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-window-params-next-before.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-window-params-next-after.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-window-judge-next-before.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r3-window-judge-next-after.png" width="420"> |

</details>

<details>
<summary>Earlier rounds</summary>

### The second round's questions, as you saw them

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
   | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/q1-one-piece.png" width="300"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/q1-piece-per-letter.png" width="300"> |

2. **Ruled A: the setting is small in the serif face, everywhere.** The start screen and the New
   project dialog now set `:H` as the Parameters headers do.

   | Before (start screen) | After (start screen) |
   |---|---|
   | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r-start-next-R3cH.png" width="244"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/q2-start-after-light.png" width="420"> |

3. **Ruled: the `/next` header keeps its larger name, with the three words evenly spaced.** The
   name, the symbol and the system word now stand 9 px of blank apart on each side, measured on
   the drawn letters. Before, the symbol stood 8 px from the name and 14 px from the system word.
   Today's header stands at 8 px and 10 px. With corundum the setting `:H` ends the symbol, so its
   gaps are 10 px and 7.5 px, with the symbol nearer the system word.

   | Before (`/next`) | After (`/next`) |
   |---|---|
   | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/q3-header-before-light.png" width="410"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/q3-header-after-light.png" width="410"> |
   | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/q3-corundum-before-light.png" width="410"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/q3-corundum-after-light.png" width="410"> |

   | Today's header, for comparison |
   |---|
   | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/q3-header-today-light.png" width="410"> |

   **Still open from question 3: the bar and the letter spacing.** One stylesheet for every place
   also needs a choice of how the bar sits over the 3 and how far apart letters are set. You
   named today's Parameters header as the best looking. It draws the bar as an overline and sets
   letters 0.015 of the type size apart. Should every place take those two from it? Lean: yes.

<details>
<summary>Dark theme, whole windows, and the first round's pictures</summary>

Dark theme, after:

| | |
|---|---|
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/q3-header-after-dark.png" width="410"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/q3-corundum-after-dark.png" width="410"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/q2-start-after-dark.png" width="420"> | |

The `/next` window, both phase headers boxed:

| Before | After |
|---|---|
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/q3-window-before-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/q3-window-after-light.png" width="420"> |
| | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/q3-window-after-dark.png" width="420"> |

The first round's pictures, before the rulings. The local file paths are painted over in the
ground colour: the path after each Recent row on the start screen, and the New project dialog's
Where field.

| | |
|---|---|
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r-header-next-Pm3m.png" width="280"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r-start-next-Pm3m.png" width="300"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r-header-today-Pm3m.png" width="400"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r-judge-next-Pm3m.png" width="122"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/r-header-next-R3cH.png" width="386"> | |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/q1-header-today.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/q1-header-next.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/q1-start-next.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/q1-newproject-today.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/q1-judge-next.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/q2-header-next.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2250-screenshots/q2-start-next.png" width="420"> | |

</details>

</details>
