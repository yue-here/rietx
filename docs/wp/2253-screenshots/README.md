<!--
The review page for WP-2253. Pictures from ~/.cache/ghostshift/rietx/wp-2253/probe.py
(the panes, 2026-12-09) and ~/.cache/ghostshift/rietx/gui-visual/2151/probe.py (the
Console, re-shot 2026-12-12 after the merge of main): the rebuilt page at /next,
1440 x 900, crops at 2x, on the fap example.
-->
# WP-2253 — the last four panes at one type size: pictures for review

Review pictures for `../2253-the-last-four-panes-at-one-type-size.md`. Each picture is the
rebuilt page at `/next` in a 1440 × 900 window, on the `fap` example. That is GSAS's
fluorapatite tutorial pattern, a public teaching dataset that ships with rietx. The example
ran its staged plan, then one parameter was freed and applied, so the Console holds calls.
The Console pictures were re-shot on 2026-12-12 from this branch at b2ed0eaef, after
`main` was merged in. The Console's string naming the example's temporary folder is
shortened in place to `"…/fap.rex"`, so it keeps its colour.

## What to decide

Ruled 2026-12-12: A stays, brackets and dots in the ink. The maintainer: "I cannot tell the
difference between A and B".

1. **A Console call's brackets and dots: plain or muted?** The Console shows each action
   as the Python call that does it. Scheme B, ruled on 2026-12-03, draws names in the ink
   and comments and operators in the muted ink. It does not say where punctuation goes. A
   comma is muted here, because the Text tab's highlighter counts it as an operator.
   - A: brackets and dots stay in the ink, as VS Code draws Python's punctuation. A is
     built on this branch.
   - B: brackets and dots are muted like operators, as Python's own tokenizer classes them
     and as the colour-scheme survey behind scheme B dims punctuation (`docs/practice.md`).
     B was drawn for this picture by restyling the page in the browser. It is not on the
     branch.

   B makes the names stand out more and the call's shape less. Lean: A, because it is the
   editor convention most Python readers see daily. It is a close call: the author leaned
   A and the blind check leaned B, so it comes to you. Choosing B is a one-line change to
   the operator class in `gui/src/next/console.ts` and one vitest line.

   | Before (strings only) | A, as built | B |
   |---|---|---|
   | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/console-before-light.png" width="300"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/console-after-light.png" width="300"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/console-alt-light.png" width="300"> |

   "Before" is `main` at 229a13556, from the first pass on 2026-12-09.

   <details>
   <summary>Dark theme and whole windows</summary>

   Each whole window boxes the region its crop shows.

   | Before | A | B |
   |---|---|---|
   | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/console-before-dark.png" width="300"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/console-after-dark.png" width="300"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/console-alt-dark.png" width="300"> |
   | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/window-console-before-light.png" width="300"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/window-console-after-light.png" width="300"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/window-console-alt-light.png" width="300"> |

   </details>

## The panes, before and after

No question here: this is the record of what the branch changed. The pictures are from the
first pass on 2026-12-09. "Before" is `main` at 229a13556 and "after" is the branch as it
stood then. The Index and Judge steps show a made-up answer of three cells set on the
session, as `tests/test_gui_peaks_browser.py` does, since a real search takes minutes. The
Judge step's extinction screen is a real one.

The pattern's foot is the one exception: its "before" is this branch's build with `main`'s
13 px rules for the plot's labels put back by a style tag. The chart draws its axis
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
the browser's own sizes for an exponent and the space-group symbol's subscript. The Console
adds one ink per kind of word and no size.

These follow the rules WP-2252 applied to the other panes: every word, number, field and
control is 14 px. Column heads and atom names are at the words' weight. A note's "Warning."
takes the warning ink at the words' weight, as the Pick peaks step draws it. The Judge
step's "#1" takes a heading's weight (600), where the browser drew it at 700, as the series
navigator's name in the graphs' title does. The plot's key, phase label and scale mark are
now 14 px, while the axis numbers the chart draws on its canvas stay 11 px.

| Before | After |
|---|---|
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/params-before-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/params-after-light.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/atoms-before-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/atoms-after-light.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/pattern-before-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/pattern-after-light.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/foot-before-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/foot-after-light.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/spacegroup-before-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/spacegroup-after-light.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/index-before-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/index-after-light.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/judge-before-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/judge-after-light.png" width="420"> |

<details>
<summary>Dark theme and whole windows</summary>

Each whole window boxes the region its crop shows.

| Before | After |
|---|---|
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/window-params-before-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/window-params-after-light.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/window-judge-before-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/window-judge-after-light.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/params-before-dark.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/params-after-dark.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/atoms-before-dark.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/atoms-after-dark.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/pattern-before-dark.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/pattern-after-dark.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/foot-before-dark.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/foot-after-dark.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/spacegroup-before-dark.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/spacegroup-after-dark.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/index-before-dark.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/index-after-dark.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/judge-before-dark.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2253-screenshots/judge-after-dark.png" width="420"> |

</details>
