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

1. **Q2 again: code colours.** Which colour scheme the Text tab and the Console use for code.
   The maintainer, 2026-12-03, on the branch as first reviewed: "it's much too difficult to
   distinguish the keywords and values." On VS Code's colours, drawn since: they "make it much
   easier to read, but they're extremely ugly". He asked for colours that tell the kinds of
   word apart by best practice and belong to rietx's own palette. VS Code's values stay drawn
   until a pick lands. The branch does not merge with them.

   **What is coloured.** The Text tab's scanner (`gui/src/lib/rxt.ts`) sorts every word of the
   `.rxt` document into one of nine kinds. A *keyword* opens a line (`phase`, `stage`). An
   *annotation word* labels the number after it (`min`, `max`, `esd`, `free`). A *flag* states
   a parameter's condition (`locked`, `held`, a peak's flags). The *vary mark* is the `@` of a
   refined parameter. Then a *number*, a *string*, a *comment*, a parameter's *name* (a
   dot-path such as `cell.a`) and an *operator* (`=`, `+`, `·`). The scanner has no kind for a
   unit. The Console colours only its strings and comments. Each kind now has its own token in
   `src/rietx/viz/theme.py`, so a scheme is nine values per theme and switching is one edit there.

   **Why the first version failed.** Annotation words were grey and numbers black. The two are
   far apart in OKLab (0.286), but nearly all of that is lightness, and neither carries a hue.
   A plausible reading (unmeasured): a lighter word reads as quieter text, and a reader looks
   for a hue to name a kind. Every option below puts the format's words and the numbers on
   opposite sides of the colour wheel, orange against blue. That pair also survives red-green
   colour blindness.

   **The options.** All three take their hues from rietx's palette: the accent's text colour
   for the format's words (`--accent-ink`), the peak marks' Okabe-Ito blue for numbers, the
   first phase colour's bluish green for strings, and a violet beside the fitted-peak marks'
   periwinkle for a parameter's state. Comments and operators take the muted ink, names the page's ink. Every
   word stays upright and at the normal weight. The kinds a reader holds grow from A to C.

   - **A, three hues.** Keywords, annotation words, flags and `@` in the accent's orange;
     numbers blue; strings green. Names stay in the ink. Closest to Tonsky's advice to colour
     few kinds and leave the bulk plain.
   - **B, four hues.** A, plus a parameter's state in violet: `@` and `locked`, `held` and the
     peak flags. Closest to Nord's and Catppuccin's one colour per kind. `free` on a stage line
     stays an annotation word in orange. Moving it to violet is a scanner change.
   - **C, five hues.** B, plus names in a dark slate blue (light) or a pale blue (dark), as VS
     Code colours a variable. The darkest and palest of the hues, so a name stays close to the
     ink.

   | | Hues | Worst contrast, light / dark | Smallest ΔE, normal | Smallest ΔE, deuteranopia or protanopia | Words against numbers, ΔE (hue apart) |
   |---|---|---|---|---|---|
   | As first reviewed | 3 | 4.95 / 6.06 | 0.055 (`@` and a string) | 0.032 | 0.286 / 0.267 (no hue) |
   | VS Code, drawn now | 6 | 4.52 / 5.28 | 0.076 (a number and a comment) | 0.042 | 0.372 / 0.208 (103° / 111°) |
   | **A** | 3 | 5.60 / 6.06 | 0.118 (a keyword and a comment) | 0.056 (a keyword and a string, dark) | 0.256 / 0.231 (166° / 176°) |
   | **B** | 4 | 5.60 / 5.46 | 0.118 (a keyword and a comment) | 0.073 (a keyword and a string, light) | 0.256 / 0.231 (166° / 176°) |
   | **C** | 5 | 5.60 / 5.46 | 0.118 (a keyword and a comment; a string and a name, dark) | 0.073 | 0.256 / 0.231 (166° / 176°) |

   ΔE is the OKLab distance between two of the scheme's colours, over every pair in both
   themes; 0.13 is the floor `tests/test_gui_palette.py` holds plot marks to. Contrast is
   WCAG's ratio on the page and the panel; text needs 4.5:1. The colour-blind column passes
   both colours through Machado's simulation (2009). A pair of 0.06 to 0.07 is still told
   apart by its position and its punctuation: a string has quotes, a comment its `#`. Every
   colour was read back off the drawn page with `getComputedStyle` and matched its value. The
   survey is `docs/practice.md` § How a colour scheme keeps token kinds apart.

   | Colour | Light | Dark | In |
   |---|---|---|---|
   | The format's words (`--accent-ink`) | `#a34c06` | `#ffb679` | A, B, C |
   | Numbers | `#0168a3` | `#77bff9` | A, B, C |
   | Strings | `#00563c` | `#6fc5a1` in A, `#82d9b4` in B and C | A, B, C |
   | A parameter's state | `#4f3189` | `#8b85de` | B, C |
   | Names | `#01314c` | `#bce6f7` | C |
   | Comments and operators (`--muted`) | `#6b6259` | `#a0968a` | A, B, C |

   Lean: **B**, a lean rather than a clear call. The crux is how many kinds a reader can hold
   before the colour stops naming anything. B adds the one kind the maintainer listed beside
   keywords and values, "free/locked", and stays inside Tonsky's four. C colours the most
   frequent word, the name, which Tonsky and Nord leave plain and VS Code colours. If the
   maintainer finds VS Code easier to read because its names are coloured, C is the pick.
   A is the calmest and loses only the state colour.

   | As first reviewed | VS Code, drawn now |
   |---|---|
   | <img src="q2-phase-reviewed-light.png" width="420"> | <img src="q2b-head-phase-light.png" width="420"> |

   | A | B |
   |---|---|
   | <img src="q2b-A-phase-light.png" width="420"> | <img src="q2b-B-phase-light.png" width="420"> |
   | <img src="q2b-A-top-light.png" width="420"> | <img src="q2b-B-top-light.png" width="420"> |

   | C | C, the file's top |
   |---|---|
   | <img src="q2b-C-phase-light.png" width="420"> | <img src="q2b-C-top-light.png" width="420"> |

   <details>
   <summary>Dark theme, the Console and whole windows</summary>

   | A | B |
   |---|---|
   | <img src="q2b-A-phase-dark.png" width="420"> | <img src="q2b-B-phase-dark.png" width="420"> |
   | <img src="q2b-A-top-dark.png" width="420"> | <img src="q2b-B-top-dark.png" width="420"> |
   | <img src="q2b-A-console-light.png" width="420"> | <img src="q2b-B-console-light.png" width="420"> |
   | <img src="q2b-A-console-dark.png" width="420"> | <img src="q2b-B-console-dark.png" width="420"> |
   | <img src="q2b-A-window-light.png" width="420"> | <img src="q2b-B-window-light.png" width="420"> |

   | C | VS Code, drawn now |
   |---|---|
   | <img src="q2b-C-phase-dark.png" width="420"> | <img src="q2b-head-phase-dark.png" width="420"> |
   | <img src="q2b-C-top-dark.png" width="420"> | <img src="q2b-head-top-dark.png" width="420"> |
   | <img src="q2b-C-console-light.png" width="420"> | <img src="q2b-head-console-light.png" width="420"> |
   | <img src="q2b-C-console-dark.png" width="420"> | <img src="q2b-head-console-dark.png" width="420"> |
   | <img src="q2b-C-window-light.png" width="420"> | <img src="q2b-head-window-light.png" width="420"> |
   | | <img src="q2b-head-top-light.png" width="420"> |

   The pictures are the rebuilt page at `/next` on the `fap` example after its staged fit, at
   2× in a 1440 × 900 window, with the Console open. Each option is the nine `--code-*` values
   set on the page, which is what the `theme.py` edit would emit. The Console's string naming
   the example's temporary folder is shortened in place to `"…/examples/fap.rex"`, so it keeps
   its colour. The whole windows box the two regions shown.

   </details>

## The rulings of 2026-12-03

Recorded in `../2252-one-type-size-across-the-panes.md` § Rulings. "Before" is `main` at
607676ecb. "After" is the head.

1. **The number in a ring stays 10.5 px** (A). A stage's badge in Plan and a step's number in
   the step strip are 10.5 px digits in an 18 px ring, drawn like an icon.

   | Before | After |
   |---|---|
   | <img src="plan-before-light.png" width="420"> | <img src="plan-after-light.png" width="420"> |

2. **Code follows VS Code's defaults**, ruled on 2026-12-03 and then narrowed the same day:
   VS Code was the maintainer's example, and he asked for colours chosen by practice in
   rietx's own palette (the question above). Code is still told apart by colour alone, with no
   bold keywords and no italic comments.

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
| <img src="q2-top-reviewed-dark.png" width="420"> | <img src="q2-phase-reviewed-dark.png" width="420"> |
| <img src="q2-top-reviewed-light.png" width="420"> | |
| <img src="q4-title-before-dark.png" width="420"> | <img src="q4-title-after-dark.png" width="420"> |
| <img src="q4-bar-before-dark.png" width="420"> | <img src="q4-bar-after-dark.png" width="420"> |
| <img src="interactive-before-dark.png" width="420"> | <img src="interactive-after-dark.png" width="420"> |
| <img src="pick-peaks-before-dark.png" width="420"> | <img src="pick-peaks-after-dark.png" width="420"> |
| <img src="fit-peaks-before-dark.png" width="420"> | <img src="fit-peaks-after-dark.png" width="420"> |
| <img src="series-before-dark.png" width="420"> | <img src="series-after-dark.png" width="420"> |
| <img src="console-before-dark.png" width="420"> | <img src="console-after-dark.png" width="420"> |
| <img src="index-form-before-dark.png" width="420"> | <img src="index-form-after-dark.png" width="420"> |

</details>
