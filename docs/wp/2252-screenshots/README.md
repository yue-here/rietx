<!--
The review page for WP-2252. Pictures from the sweep in the WP's handover:
the rebuilt page at /next, 1440 x 900, at 2x, on the fap example.
-->
# WP-2252 — the panes at one type size: pictures for review

Review pictures for `../2252-one-type-size-across-the-panes.md`. Each picture is the rebuilt
page at `/next` in a 1440 × 900 window, on the `fap` example, GSAS's fluorapatite tutorial
pattern, a public teaching dataset that ships with rietx. The example ran its staged plan. The
peaks steps show its picked and fitted peaks, and Series shows its empty first step. "Before" is
`main` at 607676ecb. "After" is this branch. The console's line naming the example's temporary
folder is painted over.

A combination is one family, size, weight, style, ink and case, as WP-2211 counted them. A
tickbox and a slider draw no text, so they are no longer counted, and the "before" numbers here
are re-measured that way.

| Pane | Before | After |
|---|---|---|
| Interactive | 12 combinations at 3 sizes | 8 at 2 |
| Plan | 13 at 3 | 8 at 2 |
| Text | 14 at 2 | 9 at 1 |
| Console | 5 at 2 | 5 at 1 |
| Pick peaks | 13 at 3 | 7 at 2 |
| Fit peaks | 11 at 3 | 6 at 2 |
| Series, first step | 15 at 3 | 8 at 2 |
| Index form (file untouched, shared fixes only) | 15 at 3 | 7 at 2 |
| Parameters (file untouched, shared fixes only) | 22 at 6 | 20 at 6 |

The second size left in most panes is a number in a ring (question 1) or an exponent's
superscript, which is typesetting.

## What to decide

Four choices a reviewer could make the other way. The rest follows WP-2211's rules for History
and is shown under the fold.

1. **The number in a ring stays a step smaller.** A stage's badge in Plan and a step's number in
   the step strip are 10.5 px digits in an 18 px ring. Everything else is now 14 px. Option A
   keeps them small, as a mark rather than words. Option B sets them at 14 px, which needs a
   ring about 22 px across and makes the strip and each stage row taller. Lean: A, because the
   ring is drawn like an icon and a 14 px digit fills it.

   | Before | After |
   |---|---|
   | <img src="plan-before-light.png" width="420"> | <img src="plan-after-light.png" width="420"> |

2. **Code is told apart by ink alone.** In the Text tab, keywords were bold, the vary mark `@`
   was heavier, and comments and `locked` flags were italic. In the Console, comments were
   italic. Option A drops the weight and the italic, and keeps each token's colour. Common code
   editors' default themes do the same. Option B keeps the emphasis, four more styles in the Text
   tab. Lean: A, because the colours already separate the tokens.

   | Before | After |
   |---|---|
   | <img src="text-before-light.png" width="420"> | <img src="text-after-light.png" width="420"> |

3. **The Text tab's document at 14 px.** The editor drew 13 px in the system's monospace. It now
   draws 14 px in IBM Plex Mono, the page's face for numbers and code. A line holds about 7 %
   fewer characters, so a long comment is cut sooner at the pane's edge (lines 3, 9 and 10 in
   the picture above). Option A keeps 14 px. Option B keeps code one step smaller than the words.
   Lean: A, because the ruling asks for one size and the editor scrolls sideways.

4. **The graphs' title line and the action bar at the words' size.** The title line's facts
   (Rwp, GoF, "In stages"), its controls, every segmented choice and the action bar's Refine
   choice, Rwp and GoF were 13 px, and the segmented options medium weight. They are 14 px at
   the words' weight. This reaches the Pattern, Peaks and Background graphs and every model
   pane. Option A is the change. Option B keeps a 13 px control step on these bars. Lean: A,
   because the bars sit beside 14 px words and the same choice looked smaller there.

   | Before | After |
   |---|---|
   | <img src="q4-title-before-light.png" width="420"> | <img src="q4-title-after-light.png" width="420"> |
   | <img src="q4-bar-before-light.png" width="420"> | <img src="q4-bar-after-light.png" width="420"> |

## The panes, before and after

Settled by WP-2211's rules: every field is 14 px in the text ink, with a muted placeholder.
Column heads, step names, segmented options and a note's "Warning." are at the words' weight,
and "Warning." takes the warning ink, as a diagnostic code does in History. The `?` is no longer
bold.

| Before | After |
|---|---|
| <img src="interactive-before-light.png" width="420"> | <img src="interactive-after-light.png" width="420"> |
| <img src="pick-peaks-before-light.png" width="420"> | <img src="pick-peaks-after-light.png" width="420"> |
| <img src="fit-peaks-before-light.png" width="420"> | <img src="fit-peaks-after-light.png" width="420"> |
| <img src="series-before-light.png" width="420"> | <img src="series-after-light.png" width="420"> |
| <img src="console-before-light.png" width="420"> | <img src="console-after-light.png" width="420"> |
| <img src="index-form-before-light.png" width="420"> | <img src="index-form-after-light.png" width="420"> |

<details>
<summary>Dark theme and whole windows</summary>

The whole window boxes the graphs' title line and the action bar of question 4.

| Before | After |
|---|---|
| <img src="window-before-light.png" width="420"> | <img src="window-after-light.png" width="420"> |
| <img src="plan-before-dark.png" width="420"> | <img src="plan-after-dark.png" width="420"> |
| <img src="text-before-dark.png" width="420"> | <img src="text-after-dark.png" width="420"> |
| <img src="q4-title-before-dark.png" width="420"> | <img src="q4-title-after-dark.png" width="420"> |
| <img src="q4-bar-before-dark.png" width="420"> | <img src="q4-bar-after-dark.png" width="420"> |
| <img src="interactive-before-dark.png" width="420"> | <img src="interactive-after-dark.png" width="420"> |
| <img src="pick-peaks-before-dark.png" width="420"> | <img src="pick-peaks-after-dark.png" width="420"> |
| <img src="fit-peaks-before-dark.png" width="420"> | <img src="fit-peaks-after-dark.png" width="420"> |
| <img src="series-before-dark.png" width="420"> | <img src="series-after-dark.png" width="420"> |
| <img src="console-before-dark.png" width="420"> | <img src="console-after-dark.png" width="420"> |
| <img src="index-form-before-dark.png" width="420"> | <img src="index-form-after-dark.png" width="420"> |

</details>
