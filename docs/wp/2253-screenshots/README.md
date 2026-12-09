<!--
The review page for WP-2253. Pictures from ~/.cache/ghostshift/rietx/wp-2253/probe.py:
the rebuilt page at /next, 1440 x 900, crops at 2x, on the fap example.
-->
# WP-2253 — the last four panes at one type size: pictures for review

Review pictures for `../2253-the-last-four-panes-at-one-type-size.md`. Each picture is the
rebuilt page at `/next` in a 1440 × 900 window, on the `fap` example, GSAS's fluorapatite
tutorial pattern, a public teaching dataset that ships with rietx. The example ran its staged
plan. The Index and Judge steps show a made-up answer of three cells set on the session, as
`tests/test_gui_peaks_browser.py` does, since a real search takes minutes; the Judge step's
extinction screen is a real one. "Before" is `main` at 229a13556. "After" is this branch's
head. The Console's string naming the example's temporary folder is shortened in place to
`"…/fap.rex"`, so it keeps its colour.

The pattern's foot is the one exception: its "before" is this branch's build with `main`'s
13 px rules for the plot's labels put back by a style tag, because the chart draws its axis
numbers in a fallback face until it first redraws, and both sides were redrawn alike.

A combination is one family, size, weight, style and ink, counted as WP-2211 counted them
over the region each picture shows.

| Pane | Before | After |
|---|---|---|
| Parameters, the phase band | 18 combinations at 4 sizes | 14 at 4 |
| Parameters, the atom table | 6 at 2 | 4 at 1 |
| Pattern, the graph | 6 at 2 | 4 at 1 |
| The space-group dialog | 8 at 2 | 6 at 1 |
| Index | 10 at 2 | 9 at 2 |
| Judge, after an extinction screen | 17 at 2 | 15 at 2 |

The sizes left are 14 px everywhere, the band's name at 17 px (the maintainer's reversal of
2026-12-03, WP-2246 § Rulings), a number in a ring at 10.5 px (WP-2252 § Rulings 1), and
the browser's own sizes for an exponent and the space-group symbol's subscript. The Console adds one ink per kind of word and no
size.

## What to decide

1. **A Console call's brackets and dots: plain or muted?** Scheme B, ruled on 2026-12-03,
   puts names in the ink and comments and operators in the muted ink. It does not say where
   punctuation goes. A comma is muted here, because the Text tab's highlighter counts it as an
   operator. A: brackets and dots stay in the ink, as VS Code draws Python's punctuation.
   B: they are muted like operators, as Python's own tokenizer classes them and as the
   colour-scheme survey behind B dims punctuation (`docs/practice.md`). B makes the names
   stand out more and the call's shape less. A close call: the author leaned A and the blind
   check leaned B, so it comes to you. A is built.

   | Before (strings only) | A, as built | B |
   |---|---|---|
   | <img src="console-before-light.png" width="300"> | <img src="console-after-light.png" width="300"> | <img src="console-alt-light.png" width="300"> |

   <details>
   <summary>Dark theme</summary>

   | Before | A | B |
   |---|---|---|
   | <img src="console-before-dark.png" width="300"> | <img src="console-after-dark.png" width="300"> | <img src="console-alt-dark.png" width="300"> |

   </details>

## The panes, before and after

Settled by the rules WP-2252 applied to the other panes: every word, number, field and
control is 14 px. Column heads and atom names are at the words' weight. A note's "Warning."
takes the warning ink at the words' weight, as the Pick peaks step draws it. The Judge
step's "#1" takes a heading's weight (600), where the browser drew it at 700, as the series
navigator's name in the graphs' title does. The plot's key, phase label and scale mark are
now 14 px, while the axis numbers the chart draws on its canvas stay 11 px.

| Before | After |
|---|---|
| <img src="params-before-light.png" width="420"> | <img src="params-after-light.png" width="420"> |
| <img src="atoms-before-light.png" width="420"> | <img src="atoms-after-light.png" width="420"> |
| <img src="pattern-before-light.png" width="420"> | <img src="pattern-after-light.png" width="420"> |
| <img src="foot-before-light.png" width="420"> | <img src="foot-after-light.png" width="420"> |
| <img src="spacegroup-before-light.png" width="420"> | <img src="spacegroup-after-light.png" width="420"> |
| <img src="index-before-light.png" width="420"> | <img src="index-after-light.png" width="420"> |
| <img src="judge-before-light.png" width="420"> | <img src="judge-after-light.png" width="420"> |

<details>
<summary>Dark theme and whole windows</summary>

Each whole window boxes the region its crop shows.

| Before | After |
|---|---|
| <img src="window-params-before-light.png" width="420"> | <img src="window-params-after-light.png" width="420"> |
| <img src="window-judge-before-light.png" width="420"> | <img src="window-judge-after-light.png" width="420"> |
| <img src="window-console-before-light.png" width="420"> | <img src="window-console-after-light.png" width="420"> |
| <img src="params-before-dark.png" width="420"> | <img src="params-after-dark.png" width="420"> |
| <img src="atoms-before-dark.png" width="420"> | <img src="atoms-after-dark.png" width="420"> |
| <img src="pattern-before-dark.png" width="420"> | <img src="pattern-after-dark.png" width="420"> |
| <img src="foot-before-dark.png" width="420"> | <img src="foot-after-dark.png" width="420"> |
| <img src="spacegroup-before-dark.png" width="420"> | <img src="spacegroup-after-dark.png" width="420"> |
| <img src="index-before-dark.png" width="420"> | <img src="index-after-dark.png" width="420"> |
| <img src="judge-before-dark.png" width="420"> | <img src="judge-after-dark.png" width="420"> |

</details>
