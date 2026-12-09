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
maintainer's rulings on the four questions this page asked. Nothing on it waits on him. The
console's string naming the example's temporary folder is painted over.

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

## No open question

This page asks nothing. [WP-2252](../2252-one-type-size-across-the-panes.md) is closed, and its handover log says what the pictures were for.

## The rulings of 2026-12-03

Recorded in `../2252-one-type-size-across-the-panes.md` § Rulings. "Before" is `main` at
607676ecb. "After" is the head.

1. **The number in a ring stays 10.5 px** (A). A stage's badge in Plan and a step's number in
   the step strip are 10.5 px digits in an 18 px ring, drawn like an icon.

   | Before | After |
   |---|---|
   | <img src="plan-before-light.png" width="420"> | <img src="plan-after-light.png" width="420"> |

2. **Code in four hues from rietx's palette** (B, ruled on 2026-12-03). The maintainer first
   found the keywords and the values "much too difficult to distinguish", then found VS
   Code's colours easier to read but "extremely ugly". Of three schemes in rietx's own hues
   (the page at 8d0e5bbf2 drew them), he chose B: the format's words orange, numbers blue,
   strings green, and a parameter's state (`@`, `locked`, `held`, a peak's flags) violet.
   Names stay in the ink, and comments and operators in the muted ink. Code is still told
   apart by colour alone, with no bold keywords and no italic comments.

   | Colour | Light | Dark |
   |---|---|---|
   | The format's words (`--accent-ink`) | `#a34c06` | `#ffb679` |
   | Numbers | `#0168a3` | `#77bff9` |
   | Strings | `#00563c` | `#82d9b4` |
   | A parameter's state | `#4f3189` | `#8b85de` |
   | Comments and operators (`--muted`) | `#6b6259` | `#a0968a` |

   The hues are the accent's, the peak marks' Okabe-Ito blue, the first phase colour's
   bluish green and a violet beside the fitted-peak marks. The lowest contrast is the dark
   violet on the panel, 5.46:1 (text needs 4.5:1). The format's words and the numbers sit on
   opposite sides of the colour wheel, 0.256 apart in OKLab in light and 0.231 in dark, so
   they stay apart under red-green colour blindness. Every colour was read back off the
   built page with `getComputedStyle`, 20 readings over both themes, and each matched its
   value.

   | As first reviewed | B, as built |
   |---|---|
   | <img src="q2-phase-reviewed-light.png" width="420"> | <img src="q2b-B-phase-light.png" width="420"> |
   | <img src="q2-top-reviewed-light.png" width="420"> | <img src="q2b-B-top-light.png" width="420"> |

   <details>
   <summary>Dark theme, the Console and the whole window</summary>

   | As first reviewed | B, as built |
   |---|---|
   | <img src="q2-phase-reviewed-dark.png" width="420"> | <img src="q2b-B-phase-dark.png" width="420"> |
   | <img src="q2-top-reviewed-dark.png" width="420"> | <img src="q2b-B-top-dark.png" width="420"> |
   | | <img src="q2b-B-console-light.png" width="420"> |
   | | <img src="q2b-B-console-dark.png" width="420"> |
   | | <img src="q2b-B-window-light.png" width="420"> |

   The pictures are the rebuilt page at `/next` on the `fap` example after its staged fit,
   with the Console open. The Console's string naming the example's temporary folder is
   shortened in place to `"…/examples/fap.rex"`, so it keeps its colour. The whole window
   boxes the two regions shown.

   </details>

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
| <img src="q4-title-before-dark.png" width="420"> | <img src="q4-title-after-dark.png" width="420"> |
| <img src="q4-bar-before-dark.png" width="420"> | <img src="q4-bar-after-dark.png" width="420"> |
| <img src="interactive-before-dark.png" width="420"> | <img src="interactive-after-dark.png" width="420"> |
| <img src="pick-peaks-before-dark.png" width="420"> | <img src="pick-peaks-after-dark.png" width="420"> |
| <img src="fit-peaks-before-dark.png" width="420"> | <img src="fit-peaks-after-dark.png" width="420"> |
| <img src="series-before-dark.png" width="420"> | <img src="series-after-dark.png" width="420"> |
| <img src="console-before-dark.png" width="420"> | <img src="console-after-dark.png" width="420"> |
| <img src="index-form-before-dark.png" width="420"> | <img src="index-form-after-dark.png" width="420"> |

</details>
