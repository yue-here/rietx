# WP-2419 — one set of rules for every figure function

Milestone: unscheduled · Status: 🔄 2026-12-24 — built, with one default page, type and resolution; the file as wide as `figsize` says (item 9) is left
Track: Render what the fit already knows
Depends on: 1318 soft (adds `plot_strain_surface`, the first function with `annotate=`)
Priority: P3 2026-12-23 — a workaround covers it: each figure draws today, and a caller learns each function's keywords from its own docstring

## Goal

A person or an agent who has called one figure function in `rx.viz` can call the next one
without reading its docstring. `path`, `style`, `title`, `figsize`, `font_size`, `dpi` and
`annotate` mean the same thing on each and have one default. A figure of one panel can be
drawn into the caller's own axes with `ax=`. A test over the whole package fails when a new
figure function breaks the rules.

## Context

### The ruling

Yue, 2026-12-23, reviewing the strain figure of WP-1318 (PR #1620): "1 looks good. Note, if
this is a function that just draws the figure, there should be the option to draw it without
the comment. Further note, our figure generation API should have internal consistency. I
haven't worked on this yet, so have a think about that."

The shift lead answered the same day with a brief that proposed the rules below. Yue replied
"yes on any clear calls". The brief had called one shared set of rules a clear call, and the
name `annotate` a lean. Yue then said "go on both" to two names, `annotate` being one. So the
rules and the name are ruled. The section *What was open* was not.

### The rules, as ruled

1. **Shared keywords.** `path`, `style`, `title`, `figsize`, `font_size` and `dpi` are on
   every figure function, with one meaning and one default.
2. **`annotate=False` removes any text rietx adds about the result**: the Rwp line, region
   labels, trajectory flags, the strain figure's sentence. Axis labels, tick labels, legends
   and colour bars stay. The default is `True`.
3. **`ax=` on single-panel figures**, as seaborn's axes-level functions have. A figure of
   several panels manages its own.
4. **The structure figure is an image.** `render_structure` takes no `ax=` and follows the
   other rules where they apply.
5. **A test over the whole package** fails when a new figure function breaks the rules.

### What the functions take today

Read off the signatures on `main` at `05b436ec1` by `2419-survey/figure_signatures.py`, which
prints this table. The `plot_strain_surface` row comes from the same script on branch
`wp1318-strain-surface-annotate`, since that function is not on `main` yet. "—" means the
function does not take the keyword.

| function | `path` | `style` | `title` | `figsize` | `font_size` | `dpi` | `annotate` | `ax` |
|---|---|---|---|---|---|---|---|---|
| `plot_result` | `None` | `'light'` | `None` | `None` | `11.0` | `300` | — | — |
| `plot_pattern` | `None` | `'light'` | `None` | `None` | `11.0` | `300` | — | — |
| `plot_strain_surface` | `None` | `'light'` | `None` | — | `11.0` | `150` | `True` | — |
| `plot_trajectory` | `None` | `'light'` | `None` | — | — | `150` | — | — |
| `plot_peak_list` | `None` | `'light'` | `None` | — | — | `150` | — | — |
| `plot_candidates` | `None` | `'light'` | `None` | — | — | `150` | — | — |
| `plot_validation` | `None` | `'light'` | `None` | — | — | `150` | — | — |
| `plot_indexing` | `None` | `'light'` | — | — | — | `150` | — | — |
| `plot_for_vlm` | required | — | — | — | — | `140` | — | — |
| `render_structure` | `None` | — | — | — (`size=`, in pixels) | — | `None` | — | — |
| `write_html` | required | — | — | — | — | — | — | — |

`RefinementResult.plot`, `PatternData.plot` and `SeriesResult.plot` forward every keyword to
`plot_result`, `plot_pattern` and `plot_trajectory`, so they inherit whatever lands there.

The page and type sizes a caller cannot change are literals in the source. The script's second
table prints them.

| function | page, in | default PNG width before the tight crop, px | type, pt |
|---|---|---|---|
| `plot_result` | 7.6 × 4.4, or 5.6 tall with a second panel | 2280 | 11 |
| `plot_pattern` | 7.6 × 4.4 | 2280 | 11 |
| `plot_strain_surface` | 6.4 × 6.2, wider when its text needs it | 960 | 11 |
| `plot_trajectory` | 8 × 2.4 per panel | 1200 | 7 to 10 |
| `plot_peak_list` | 11 × 4.5 | 1650 | 8 to 10 |
| `plot_candidates` | 11 × (2.2 + 0.62 per candidate) | 1650 | 7.5 to 10 |
| `plot_validation` | 11 × 6.4, or 3.2 without a fit | 1650 | 8 to 10 |
| `plot_for_vlm` | 12.8 × 8.5 with four regions | 1792 | 8 to 10 |

An 11 in page placed in a 7.6 in column shrinks its 8 pt type to 5.5 pt. That is the case
`plot_result`'s docstring warns about: build the figure at the width it is read at.

### What the signatures hide

The same word does different work today in five places. Each is a way for a person's second call
to go wrong.

- **`title=` adds on some and replaces on others.** On `plot_result`, `plot_pattern`,
  `plot_trajectory` and `plot_strain_surface` it writes the caller's words above the figure.
  On `plot_peak_list`, `plot_candidates` and `plot_validation` it replaces rietx's own line
  (`title or (...)` in `viz/indexing.py`). So naming a validation figure drops its Rwp and its
  count of absent reflections without a word.
- **`path=` is a file name, except on `plot_indexing`**, where it is a stem:
  `path="nac.png"` writes `nac.png_peaks.png`.
- **`dpi=` sets the pixels on a matplotlib figure.** On `render_structure`, `size=` sets the
  pixels, and `dpi=` only records a physical size in the file.
- **A figure of one panel can become two.** `plot_result` draws a second panel under
  `weighted=True` or a nonlinear `y_scale=`, and `plot_validation` draws one when it is given the fit.
- **`mark_diagnostics=` on `plot_trajectory` drops marks and no text.** The ring round a
  pattern refitted cold and the cross on a diverged one are marks. The one flag written as text
  is the panel title's "[largest forward-backward gap 3.1σ]", which it does not control.

### Practice

The survey is in `docs/practice.md` § The keywords a library's figure functions share. In short:

- seaborn draws the line this WP adopts. An axes-level function takes `ax=` and changes nothing
  outside those axes. A figure-level function owns its figure
  ([seaborn's overview](https://seaborn.pydata.org/tutorial/function_overview.html)).
- Carroll, Aizenman and Caswell advise a keyword-only `ax=None`
  ([yourplotlib](https://colcarroll.github.io/yourplotlib/)). `None` there means the current
  axes. Here it keeps today's meaning, a new figure, because a rietx figure is built at its own
  size and carries its own dark copy into a notebook. pymatgen's `get_plot` reads `None` the
  same way.
- pymatgen's diffraction plot has `annotate_peaks=` and seaborn's `heatmap` has `annot=`, so a
  keyword that turns the library's own text off is a known shape.
- **Considered and dropped: scikit-learn's display objects**
  ([its guide](https://scikit-learn.org/stable/developers/plotting.html)). A class holds the
  computed data and `.plot(ax=)` draws it, so a figure can be redrawn without recomputing. In
  rietx the result object is that class already: `RefinementResult.plot()` draws from stored
  curves and recomputes nothing. A second object per figure would add ten types for no new
  ability.

### How the three odd ones fit

- **`plot_for_vlm`** is a montage drawn for a vision model to read. It is a figure function of
  several panels. It gains the shared keywords and no `ax=`. `path` becomes optional, since the
  figure is returned like any other. PNG stays its only format. Two things in its record meet
  the ruling:
  - It refuses `title=` by name (WP-1444), since words put in front of a panel's numbers would
    push those numbers down the line. A title on its own line above the montage does not, so
    the refusal goes.
  - Its text is what it is for. `annotate=False` still does what the rule says and leaves the
    panels without region labels and numbers. The docstring says that a model reading the
    result has then nothing exact to read. `Refinement.summary(plot=...)` draws it with the default.
- **`write_html`** writes an interactive page and returns nothing. A page has no inches, no
  dots per inch and no axes. It is outside the rules, and the test lists it as such with this
  reason. The words it does share, `path` and `weighted`, mean what they mean on `plot_result`.
- **`render_structure`** returns an image. `path` already agrees, apart from its extra formats.
  `size=` in pixels is its page size, and `background=` its ground. *What was open*,
  item 3, has the rest.

### What was open

The review page put items 1 to 3 to Yue as four questions, with pictures side by side:
[the page](https://github.com/yue-here/rietx-review/blob/a558c678fb73d79f8120a0bf15835c9a76b1d391/2419/README.md),
pushed 2026-12-23. The shift lead reports that on 2026-12-24 he answered a brief naming the picks
below with "Figures all your call". So the four are settled by Claude on that delegation, and no
value is his own choice. He then saw the saved files side by side, before and after, light
and dark, and the shift lead relays his answer of the same day: "Figures look good". That approves
how the figures look. The four values stay settled by Claude.

- **Question 1, item 1:** 300 dpi. The other options were 150 and 600.
- **Question 2, item 2:** 7.6 in and 11 pt, heights following the content. The other options were
  the old mix, and 7.0 in with 9 pt.
- **Question 3, item 3:** `style="dark"` beside `background=`. Given both, the ground is
  `background`'s and the colours are `style`'s, as `ax=` with `style=` does on the others.
- **Question 4, item 3:** `title=`, drawn only when asked.

The text of items 1 to 3 is as it was put to him.

1. **Which `dpi` becomes the one default.** Today it is 300 on two functions, 150 on six and 140
   on one. Lean: 300. Measured on the NAC fit (`plot_result`, 7.6 in page, median of five runs on
   a shared Windows PC):

   | `dpi` | px | PNG, kB | draw and save, s | dots per inch at 7.0 in | at 3.48 in |
   |---|---|---|---|---|---|
   | 150 | 1051 × 657 | 82 | 0.33 | 150 | 302 |
   | 300 | 2100 × 1314 | 185 | 0.44 | 300 | 603 |
   | 600 | 4201 × 2628 | 409 | 1.12 | 600 | 1207 |

   A notebook is untouched: its PNG is byte for byte the same at 150 and 600, since
   `_notebook_png` has its own density. The montage at 300 is 3840 × 2550 px. By Claude's
   [published rule](https://platform.claude.com/docs/en/build-with-claude/vision-coordinates) a
   high-resolution model shrinks that to 2361 × 1568 and reads it for 4760 tokens, against 2752
   at today's 140. A standard one sees 1350 × 896 for 1568 tokens at either. So the montage needs
   no exception from rule 1. *(Reversed in the build: the log's entry on the defaults.)*
2. **Which page and type size become the default.** `figsize=None` means "this figure's own page"
   on every function. Lean: 7.6 in and 11 pt, as `plot_result` has it. The other two on the page
   are today's mix and 7.0 in with 9 pt. The smallest type on `plot_candidates` (fluorapatite,
   five rows), in points as read:

   | page | notebook | two columns, 7.0 in | one column, 3.48 in | slide |
   |---|---|---|---|---|
   | 11 in, 7.5 to 10 pt (today) | 7.5 | 4.9 | 2.4 | 8.6 |
   | 7.6 in, 11 pt | 11 | 10.1 | 5.0 | 10.9 |
   | 7.0 in, 9 pt | 9 | 9.0 | 4.5 | 11.2 |

   No default suits one column. `figsize=(3.0, 2.75), font_size=8` does, for `plot_result`.
   Under every option two figures keep their own page: the strain figure at 6.4 in, being nearly
   square, and the montage at 12.8 in, since a model reads it and nobody prints it.
3. **What `render_structure` calls its ground and its title.** Lean: `style="dark"` picks the
   ground the notebook's dark copy has (`NOTEBOOK_DARK_GROUND`), and `background=` stays and wins
   when both are given. Lean, close: `title=` writes a line above the picture. This file first
   leaned to no title, on the ground that the picture has no text layer. It has one: `atom_labels=`
   writes words in the same Hershey strokes. That font holds 95 ASCII characters and draws any
   other as "?", so a title needs °, Å and the subscript digits added.

**For the session that builds it**, each with the answer this file proposes:

4. `title=` always adds the caller's words and never removes rietx's own. `annotate=False` is
   what removes those. The two then work together on every function.
5. What counts as text about the result, function by function:

   | function | goes with `annotate=False` | stays |
   |---|---|---|
   | `plot_result` | the mode, Rwp and GoF line | curve names and phase names in the margin (its legend), the wavelength in the axis label |
   | `plot_pattern` | nothing today | the same |
   | `plot_trajectory` | the gap in a panel's title | the parameter's name there, the legend, the marks `mark_diagnostics=` draws |
   | `plot_peak_list` | the line above it: count, source, wavelength, median σ | the legend and its counts |
   | `plot_candidates` | the sentence above it; on each row the counts, M₂₀ and the confidence with its caveats | on each row the rank, system, centring, a and V, which say which row it is |
   | `plot_validation` | the line above it: Rwp, GoF, absences, status | the legend |
   | `plot_for_vlm` | region labels and the numbers in panel titles | axis labels, legends |
   | `plot_strain_surface` | the sentence under it (built in WP-1318) | axis letters, the colour bar |
   | `render_structure` | nothing: `axis_labels=` and `atom_labels=` are the caller's | |

   A function with nothing to remove still takes the keyword, so one call works on all.
   `annotate=` refuses a string and points to `title=`, as `plot_strain_surface` does.
6. `ax=` goes on `plot_pattern`, `plot_peak_list`, `plot_strain_surface` (a `projection="3d"`
   axes, else refused), `plot_result` and `plot_validation`. The last two refuse it by name in the form
   that draws two panels, and the message says which argument asked for the second.
   `plot_trajectory` stays a stack of panels, one path or many, and takes none.
7. With `ax=`, the page is the caller's. `figsize=`, `dpi=` and `path=` are refused beside it,
   since each would be ignored or would act on a figure rietx did not make. The return value
   stays the figure (`ax.figure`), so a call has one return type.
8. `path=` on `plot_indexing` stays one name for up to three files, and its suffix picks the
   format: `path="nac.png"` writes `nac_peaks.png`. A stem with no suffix writes PNG as today.
9. **`figsize=` does not give the file's width, and by how much depends on the function.** The
   house style crops a saved file to its ink. A phase name in the margin can also run past the
   page. So `plot_result(figsize=(7.6, 4.4))` on NAC writes 7.12 in, and `figsize=(3.48, 2.9),
   font_size=8` writes 3.87 in, which a 3.48 in column shrinks again. The indexing figures are not
   cropped and write their 11.0 in. Proposed: every file is as wide as `figsize` says. The margin
   is sized from the widest name in it, as `plot_strain_surface` sizes its page from its words,
   and the crop goes. This moves the default fit's right edge, so Yue sees it before and after.
10. `dpi=` on `render_structure` takes the shared default. It then writes that number into the
    PNG, so the 1000 px picture is placed at 3.3 in and not at a program's guess. A `.pov` or
    `.glb` path refuses `dpi=` only when it differs from the default, as `supersample=` already does.

### Where the code is

- `src/rietx/viz/plots.py`: `plot_result`, `plot_pattern`, `plot_for_vlm`, `plot_trajectory`,
  and the shared helpers. `_style_context(plt, style, font_size)` sets the type and ground,
  `_title` places a title, `_figure_class` and `_handed_back` give the figure its notebook dark
  copy. `BASE` is the 11 pt.
- `src/rietx/viz/indexing.py`: the four indexing figures. They open `_context`, whose type sizes
  are literals at each call.
- `src/rietx/viz/strain.py` (WP-1318), `src/rietx/viz/figure3d/render.py`, `src/rietx/viz/html.py`.
- `plot_result` places its margins, gutter names and tick rows from the figure's height in
  inches. With `ax=` that has to come from the axes' own height. The names in the right-hand
  margin sit outside the axes, so they run into a neighbouring panel unless the caller leaves
  room. The docstring says so.
- The notebook's dark copy recolours a figure rietx made. A caller's figure from `ax=` is an
  ordinary matplotlib figure and gets none.
- `style=` with `ax=` picks the palette of what is drawn. The ground is the caller's.

No other program's code is ported.

**Tier.** No rule about a refinement is added, and no fitted number moves. The defaults in items
1 and 2 are the look of a figure, so they are Yue's.

### Inherited

## Non-goals

- The strain figure's renderer (WP-2340) and the structure figure's (WP-1536, 1537, 1538, 2111).
- Moving the structure figure into its own package (WP-1505). The re-export stays in `rx.viz`,
  so the test here still reads it.
- The GUI's plots, `rietx watch` and `rietx compare`. They are pages, drawn by
  `viz/static/rxplot.mjs`.
- The colours (`viz.plots.PALETTES`) and the house layout (WP-1075).
- A new figure, or a new object to hold one.

## Tasks

- [x] The review page of items 1 to 3, in `yue-here/rietx-review`, folder 2419. It draws
      `plot_result`, `plot_candidates`, `plot_strain_surface` and `render_structure`, the four
      whose looks differ between the options. The answers are Yue's, and go into the items above.
- [x] The test, first: `tests/test_figure_rules.py`. It sorts every callable in
      `rx.viz.__all__` into figure functions and the rest, each of the rest with a reason, so a
      new name fails until it is sorted. `write_html` is of the rest, and so are `recolour`,
      `LiveSession` and the atom masks. For each figure function it checks that the shared
      keywords are there, are keyword-only and have the one default. Functions not yet converted
      are listed as expected failures, and the list only shrinks.
- [x] `annotate=` on every function (item 5), through one helper that refuses a string.
      Test: with `False`, the text of the figure is the *stays* column and nothing else, and
      `True` draws today's figure pixel for pixel.
- [x] `title=` adds and never replaces (item 4), `plot_for_vlm` and `plot_indexing` included.
- [x] `style=`, `figsize=`, `font_size=` and `dpi=` where they are missing, at today's values. The literals in `viz/indexing.py`,
      `plot_trajectory` and `plot_for_vlm` become ratios of `font_size`, each ratio today's
      literal over 11, so a call with no arguments is unchanged by this commit. On light those
      figures open no style (`_ground_context` returns a null context), so their tick and axis
      type is matplotlib's own. `_ground_context` scales those too.
- [x] Those figures move to `_style_context(plt, style, font_size)`, which brings the open frame.
- [x] `plot_candidates` wraps each row's sentence to a page the caller set, before its own page narrows. At 7.6 in
      and 11 pt the longest of the five fluorapatite rows takes three lines, and unwrapped the
      saved figure came out 17.5 in wide. The row's height follows from the number of lines, about
      0.85 in for three, so the figure is 6.3 in tall for five rows (5.3 today). The line above it
      and the one above `plot_validation` wrap too. Test: no text ends outside the page.
- [x] The `dpi`, page and type defaults, read from `viz/_page.py`. A line for users says
      what changed. `docs/docs/make_figures.py` saves at its own 200 dpi, so a new `dpi` moves no
      figure of the manual. A new page or type size would redraw `nac-fit`, `nac-pattern`
      and `strain-surface`, which already had these. No page of the manual shows an indexing figure.
- [ ] The file is as wide as `figsize` says (item 9), after Yue has seen the default fit both ways.
- [x] `path=` on `plot_indexing` (item 8). `path` becomes optional on `plot_for_vlm`.
- [x] `ax=` on the single-panel functions (items 6 and 7). Test: drawn into the second of two
      axes, each leaves the first, the page size and the global `rcParams` untouched.
- [x] `render_structure` takes what item 3 settled, and the shared `dpi` (item 10). With a title, the
      `atoms` and `letters` positions move down by its strip, the SVG writes it as text, and a
      `.pov` or `.glb` path refuses it.
- [x] Manual: `docs/docs/reference/figures.md` has one table of the shared keywords.
- [x] Skill: the generated `api.md` and `api-figure.md` carry the new signatures. One sentence
      there names the shared keywords, inside the files' size caps. No row in the body.
- [x] PNGs of every function, both `annotate` values, to `tests/output/`, and look at them.

## Acceptance

```sh
.venv/bin/python docs/wp/2419-survey/figure_signatures.py
.venv/bin/python -m pytest tests/test_figure_rules.py tests/test_strain_surface.py \
    tests/test_events_viz_history.py tests/test_manual_api.py tests/test_skill.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

The bar: the first table has no "—" in a shared column, except where this file or a ruling
names the exception, and each shared column holds one value. `test_figure_rules.py` has no
expected failure left. A figure function added to `rx.viz` without the keywords fails it, which
a test shows on a stand-in.

## References

- `docs/practice.md` § The keywords a library's figure functions share, with every link.
- WP-1075 (the house layout, `figsize`, `font_size`, 300 dpi), WP-1444 (`title=`), WP-1970 (the
  notebook's dark copy), WP-1318 (`annotate=`, the first).

## Handover log

- **2026-12-24, the defaults** — A figure nobody sized is 7.6 in wide, 11 pt and 300 dpi.
  `src/rietx/viz/_page.py` holds the three numbers. `render_structure` takes `style=`, `title=` and
  the shared `dpi`. Branch `wp2419-figure-defaults`, no PR yet. Yue
  saw the before and after pictures and said "Figures look good" (2026-12-24, relayed by the shift
  lead).
  - *What moves for a caller who sets nothing:* the peak-list, candidate and validation figures go
    from 11 in to 7.6 in, `plot_trajectory` from 8 in, and all of them from 150 to 300 dpi and to the
    open frame. `plot_result` and `plot_pattern` draw the same pixels (compared on
    one Windows PC). The strain figure draws the same picture at twice the dots. The structure
    picture draws 2280 px on its long side, from 1000, and its PNG records 300 dpi.
  - *The structure picture's size, on the shift lead's bar of 2 s:* one width for every figure means
    7.6 in at 300 dpi. On this 24-thread PC a render took 0.5 s at 2280 px against 0.2 s at 1000, for
    NAC (173 atoms drawn) and for LaB6 (116). With the file it took 0.7 to 0.9 s. A notebook cell
    takes 1.7 to 1.9 s more for its light and dark pictures, against 0.5 s, and shows them 760 px
    wide, as it does a fit. A model reading the default picture pays more tokens, so the manual says
    to give such a picture its own `size=`.
  - *Settled by Claude, on a documented limit:* `plot_for_vlm` keeps 12.8 in and 140 dpi. The review
    page had said it would follow the shared number. At 300 it is 3840 px wide. The
    [vision guide](https://platform.claude.com/docs/en/build-with-claude/vision), read 2026-12-24,
    refuses more than 3000 px in a request of over 20 images and scales a picture down to 2576 px or
    less. The 140 dates from v0.2 and rests on no measurement of ours. Its type did move to 11 pt.
  - *Settled by Claude, by looking:* a legend stands above its panel in one or two rows. Inside, at
    11 pt, it crossed the marks or hid them. Region labels on the montage that would print over each
    other are stacked. A panel of `plot_trajectory` names its axis by the last part
    of the path, since the whole path stands above the panel.
  - *Settled by Claude:* a title sits inside `size=`, so an image keeps the pixels asked for. The
    alternative was a taller image. The strokes gained °, Å, and sub- and superscript digits. A
    character they lack raises in a title, where it used to draw "?".
  - *Found by the test:* the notebook's dark copy gave a transparent edge the alpha of its patch,
    so an edge that was not there appeared. `_darkened` now leaves a transparent colour transparent.
  - *The manual:* no committed figure changes, since `nac-fit`, `nac-pattern` and `strain-surface`
    already had this page and type, and the script saves at its own 200 dpi.
  - *Next:* item 9 alone, which moves the default fit's right edge, so Yue sees it before and after.

- **2026-12-24, the build** — Every figure function takes the shared keywords, and the five that
  draw one panel take `ax=`. A call that sets nothing draws the pixels it drew at `bcd5ba139`:
  181 arrays compared on one Windows PC (matplotlib 3.11.2), all identical. Branch
  `wp2419-figure-rules-build`, no PR.
  - *Waits for Yue, as strict expected failures in `tests/test_figure_rules.py`:* one default
    `dpi` (question 1); one default page and type size, with the open frame (question 2);
    `style=` and `title=` on `render_structure` (questions 3 and 4). Items 9 and 10 are not started,
    since the first moves the default fit's edge and the second needs question 1.
  - *Settled by Claude under item 5's table:* `mark_diagnostics=` stays. It controls marks, and
    `annotate=` controls text. The alternative was one keyword for both.
  - *Settled by Claude under item 3 and the ruling that an image follows the rules where they
    apply:* `size=` on `render_structure` stays, in pixels. Turning it into `figsize=` needs a
    default `dpi`. So nothing was renamed, and no old name needs refusing.
  - *Settled by Claude, a measurement:* on a page or in a type the caller sets, long lines wrap.
    On the figure's own page they do not, or a default figure would change.
  - *Found by the test:* rietx selects matplotlib's Agg canvas before it draws. On a caller's
    figure that left `plt.show()` with nothing to show, so with `ax=` the backend is left alone.
  - *`ax=` and room:* the names in the right-hand margin run into a neighbour on a plain
    `plt.subplots`. A figure made with `layout="constrained"` leaves room, and the manual says so.
  - *Next:* Yue's four answers. Each removes its entries from the test's `WAITING` list.
- **2026-12-23, the review page** — The first task is done: a page of pictures on which Yue
  chooses the default resolution, page and type size, and what `render_structure` calls its ground
  and its title. Nothing in the package changed. The build steps were checked against the tree at
  `034123f17` and rewritten where it disagreed with them.
  - *Found:* `figsize=` is not the width of the file (item 9), and a page of 7.6 in needs
    `plot_candidates` to wrap its rows.
  - *On the page by hand:* the wrapped rows at 7.6 and 7.0 in, and the structure figure's title,
    were drawn by a script that changed the returned figure. The rest is the package's own output.
  - *Not read:* the IUCr's artwork guide answers an automatic reader with a refusal, so its row
    comes from a search engine's extract.
  - *Next:* Yue's answers. The test, `annotate=`, `title=`, `path=` and `ax=` wait on none of them.
- **2026-12-23** — created (PR #2580), from Yue's ruling on the strain figure (quoted in Context). rietx's
  ten figure functions grew one at a time, so the same keyword is missing on one, means
  something else on another and has three defaults across them. This file holds the rules Yue
  approved, a measured table of where each function stands, and the questions left. Nothing is
  built, apart from `annotate=` on the strain figure in WP-1318.
  - *Owner check:* no open WP owns the figure functions' shared surface. WP-1536, 1537, 1538 and
    2111 are the structure figure's drawing, 2340 is the strain figure's renderer, and 1505 moves a
    module. WP-1075 and 1545 are closed.
  - *Checked by a run:* `title=` on `plot_peak_list` replaces the line above it, and
    `plot_indexing(path="nac.png")` writes `nac.png_peaks.png`. *Checked in the source only:* the
    same replacement on the other two indexing figures, and the text table of item 5.
  - *Next:* the review page of the first task, since the defaults decide the literals the other
    tasks write. The test and `annotate=` depend on no answer and can land before it.
