<!--
The review page for WP-2252. Pictures from the sweep in the WP's handover:
the rebuilt page at /next, 1440 x 900, at 2x, on the fap example.
-->
# WP-2252 — the panes at one type size: pictures for review

Review pictures for `../2252-one-type-size-across-the-panes.md`. Each picture is the rebuilt
page at `/next` in a 1440 × 900 window, on the `fap` example, GSAS's fluorapatite tutorial
pattern, a public teaching dataset that ships with rietx. The example ran its staged plan. The
peaks steps show its picked and fitted peaks, and Series shows its empty first step. "Before" is
`main` at 607676ecb. "After" is this branch's head, which since 2026-12-03 carries the
maintainer's rulings on the four questions this page first asked. The console's string naming
the example's temporary folder is painted over.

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
superscript, which is typesetting. The counts were measured at 13b48a2aa. The code colours of
2026-12-03 add inks to the Text tab, one per kind of token, and no size, weight or style.

## What to decide

One look, at the code colours drawn after the rulings of 2026-12-03 (next section). "As
reviewed" is this branch at 13b48a2aa, the state the four questions showed. "Now" is the head.

1. **Code in VS Code's default colours.** The Text tab and the Console now colour code as VS
   Code's Default Light Modern and Default Dark Modern themes do, every token upright and at
   the normal weight. The values and their source are in `src/rietx/viz/theme.py` and
   `docs/practice.md` § How a code editor colours and sets code. Two consequences reverse
   earlier looks. A string is now VS Code's red (light) or orange (dark), where the Console's
   green was accepted on 2026-11-21. And `min`, `esd`, `free` and `locked` are now the keyword
   blue, where they were muted, because they are the format's reserved words. Option A keeps
   the colours as drawn. Option B keeps those words muted and the strings green, and takes
   VS Code's colours for the rest. Lean: A, because the ruling asks for what VS Code users
   already know, and B would leave two departures from it.

   | As reviewed | Now |
   |---|---|
   | <img src="q2-top-reviewed-light.png" width="420"> | <img src="text-after-light.png" width="420"> |
   | <img src="q2-phase-reviewed-light.png" width="420"> | <img src="q2-phase-now-light.png" width="420"> |

## The rulings of 2026-12-03

Recorded in `../2252-one-type-size-across-the-panes.md` § Rulings. "Before" is `main` at
607676ecb. "After" is the head.

1. **The number in a ring stays 10.5 px** (A). A stage's badge in Plan and a step's number in
   the step strip are 10.5 px digits in an 18 px ring, drawn like an icon.

   | Before | After |
   |---|---|
   | <img src="plan-before-light.png" width="420"> | <img src="plan-after-light.png" width="420"> |

2. **Code follows VS Code's defaults.** The maintainer: people know the colour schemes and
   formatting of IDEs such as VS Code. So code is told apart by colour alone, in VS Code's
   colours (the question above), with no bold keywords and no italic comments.

3. **The Text tab's document stays at 14 px.** It is set in IBM Plex Mono, the page's face for
   numbers and code, with lines 1.5 times the size apart, VS Code's default on macOS. The GUI
   has no text-scaling setting yet. Settings offers the theme and About. The density choice
   that moves the type sizes is ruled (`gui/STYLE.md` § Spacing and density) and waits in the
   milestone's Settings row. Until it lands, the browser's own zoom (⌘+ and ⌘−) scales the
   whole page.

   | Before | After |
   |---|---|
   | <img src="text-before-light.png" width="420"> | <img src="text-after-light.png" width="420"> |

4. **The graphs' title line and the action bar at 14 px** (A, Claude's call when the
   maintainer could not tell the two apart). The maintainer's ruling of 2026-12-03 asks for
   one size across the panes, and these bars sit beside 14 px words.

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
| <img src="q2-top-reviewed-dark.png" width="420"> | <img src="text-after-dark.png" width="420"> |
| <img src="q2-phase-reviewed-dark.png" width="420"> | <img src="q2-phase-now-dark.png" width="420"> |
| <img src="q4-title-before-dark.png" width="420"> | <img src="q4-title-after-dark.png" width="420"> |
| <img src="q4-bar-before-dark.png" width="420"> | <img src="q4-bar-after-dark.png" width="420"> |
| <img src="interactive-before-dark.png" width="420"> | <img src="interactive-after-dark.png" width="420"> |
| <img src="pick-peaks-before-dark.png" width="420"> | <img src="pick-peaks-after-dark.png" width="420"> |
| <img src="fit-peaks-before-dark.png" width="420"> | <img src="fit-peaks-after-dark.png" width="420"> |
| <img src="series-before-dark.png" width="420"> | <img src="series-after-dark.png" width="420"> |
| <img src="console-before-dark.png" width="420"> | <img src="console-after-dark.png" width="420"> |
| <img src="index-form-before-dark.png" width="420"> | <img src="index-form-after-dark.png" width="420"> |

</details>
