# WP-2433 — a series among the example projects

Milestone: gui-overhaul · Status: ✅ 2026-12-29 — the CuCr₂O₄ temperature ramp opens from the start screen on Series; PRs #2699 and #2705
Depends on: 2376 (a series saved with its project); 2301 (the preset a series runs); 1986 (files downloaded on first use)

## Goal

The start screen and `list_examples()` offer a series of patterns. It opens with every pattern,
its temperature, both phases and the instrument in place, so the next click is Run.

## Context

### What the maintainer said

Yue, 2026-12-28: "should have a series dataset in the example gallery, come up with some options".
Yue picked option A, the CuCr₂O₄ temperature ramp measured at 11-BM.

### The data

`tests/data/seqrefine_cucr2o4/`: 17 APS 11-BM patterns from 6.778 to 288.7 K, one GSAS instrument
file (λ = 0.413263 Å) and two starting CIFs, 7.14 MB. Provenance, the per-file table and the
reference values are in `tests/data/README.md` § WP-2003 series family B. The structure changes
near 130 K, from tetragonal `I4₁/amd` when warm to orthorhombic `Fddd` when cold, and the specimen
holds 1.1 wt % CuO (Suchomel *et al.* 2012).

**Licence.** The GSAS-II Open Source License permits "use and redistribution, with or without
modification" where the notice goes along. The files stay in this repository. A user's machine
downloads them from it, with the notice, and the project keeps a copy of the notice.

### Seams

- `rietx.examples.SERIES` declares a series example. `viz.compare.STANDARDS` holds one pattern
  an entry, so a series does not fit there.
- `rietx.examples.fetch` downloads (WP-1986). `REMOTE_COMMIT` moved to a commit that holds the
  ramp and the notice. The two older files have the same bytes there.
- `rietx.gui.series_store` already saves a series in a project's `series/` folder (WP-2376), so
  the build writes that folder and no stored format changed.
- **Tier.** Nothing here reads data or decides for a fit, so no row joins `rietx._audit`.

### What was measured

2026-12-29, the whole series as the window runs it (17 patterns, forward, each warm from the
last), Windows 11, Ryzen 9 3900X, `[dev]` venv, one run each beside another session's tests.

| Preset | Seconds | b − c at 6.8 K (Å) | b − c at 111 K | b − c at 123 K | b − c at 289 K |
|---|---|---|---|---|---|
| `mccusker_default` | 23 | 0.0088 | 0.0057 | 0.0048 | 0.0027 |
| `series_sample_refine` | 30 | 0.0056 | 0.0017 | −0.00002 | −0.00001 |

The published cell at 10 K has its two longer axes 0.0075 Å apart, and they are equal in truth
above about 130 K. The default preset frees no width for the specimen, so it fits the missing
width as a split that never closes.

### Settled by Claude

1. **The example stores the `series_sample_refine` preset.** The maintainer ruled on 2026-12-23
   that an example stores no plan, because the window then called it "this project's plan". A
   stored preset is shown by its own name, so that reason does not apply here. The
   alternative, the default preset, never closes b and c.
2. **The project's own pattern is the coldest one**, where the series starts and where the
   tutorial's models were made. The alternative is the warmest.
3. **Oxygen starts at a Biso of 0.3 Å²**, the value `tests/test_series_preset_ramp.py` uses.
   The tutorial's CIF states a negative Uiso, −0.004 Å².
4. **The temperature axis is labelled `Temperature (K)`**, the words the window uses when it
   reads temperatures from file headers.

5. **What counts as a project with a series** (the ruling below). Staged patterns, a last run,
   or a saved series that did not read, whose reason only the Series workflow shows. It opens on
   the step Patterns, as choosing Series from the menu does. No key in the project's `ui` holds a
   workflow, so no stored choice competes. The alternative for the step is Results where a run is
   saved, which the maintainer did not ask for.

### Ruled

- **A project that holds a saved series opens on Series.** The maintainer, 2026-12-29: "The save
  series should open on series."
- **The example's words and pictures are approved.** The maintainer, 2026-12-29, on five pull
  requests, #2699 among them: "go to 100% of weekly, merge all 5".

## Non-goals

- No new stored format, and no second series example.
- The data does not enter the wheel.

## Tasks

- [x] The example's declaration, its build and the downloads
- [x] Tests: listed, ready to run, offline message, hashes
- [x] Manual lines, the licence record, the rulebook line
- [x] Pictures of the start screen, the Series page and the finished run, looked at

## Acceptance

`.venv/bin/python -m pytest tests/test_example_projects.py`

## Handover log

- **2026-12-29 (correction, after PR #2705)** — The slow suite on `main` had one failure left by that
  PR, and it is fixed. No fit or number was wrong. `structure_from_cif` now names a phase as its CIF
  does, and the stored text of `tests/test_acceptance_nac.py::test_nac_termination_view_golden_shape`
  still held the old name, `1000236`. The view now prints `Sodium calcium aluminium fluoride
  (2/3/2/14)`, which is the file's `_chemical_name_systematic`. That line is the only one that moved.
  The fast suite could not see it because the test is marked `slow`. #2705's slow run (52529247515)
  was still queued when that PR was written up.
  A comment in `examples/nac_11bm.py`, shown in the manual, gave the old name as its reason and is
  corrected. Next: nothing.

- **2026-12-29 (PR #2705)** — The example, and any project that holds a series, now opens on the
  Series page with its patterns listed. It took a choice from the workflow menu before. The next
  project without a series brings back the workflow the person was in. This WP closes.

  *Done.* `project_doc`'s `has_series`, and `openOn` in `gui/src/next/Frame.svelte`. A width that
  Refinement measures from its atom table was lost while Series hid the table, so the shell now
  waits for it. `test_gui_switch_browser.py` drives the start screen, the File menu and a reload
  with real clicks.

  *Left.* The manual's start-screen pictures show two examples: WP-1317's `### Inherited`.

  Next: the PR merges.

- **2026-12-29** — A person with no data can now try a temperature series from the start screen.
  One click opens 17 patterns with their temperatures, and one run of about half a minute shows
  the crystal's b and c axes meeting as it warms, 111 to 123 K against a published 130 K. The
  package does not grow: the files are downloaded on the first open.

  *Done.* `examples.SERIES` and its build, `cucr2o4` in `list_examples()` and `build_example()`,
  21 more downloadable files at one pinned commit, manual lines in `first-fit.md`,
  `gui-quickstart.md` and `gui-power.md`, the licence record in `ATTRIBUTION.md` and
  `tests/data/README.md`, a release note. No open WP owned a series example: 1204, 2243, 2376
  and 2386 are closed, and 1317 holds only an annotations ruling and screenshots.

  *Measured.* § What was measured. In a real browser the run took 29 s. Fast suite on this PC (Windows 11, `[dev]` venv plus playwright, 6 workers): 29,131 passed, 637 skipped, 30 xfailed and 1 failed. The failure is `test_gui_tooltip_browser.py::test_a_wide_strip_has_the_rails_icons_while_they_fit[chromium]`. It passed when run alone, and this branch changes no page source. The five added tests take 5.3 s in all, and none is skipped. The full suite with the slow tests did not run.

  *Review.* `/code-review low --fix`, at the low level for the shift's quota. It found two
  faults, both fixed with a test. `Open a fresh copy` deleted the person's copy before a download
  that could fail. A build that failed after the project was made left one that opened with no
  series.

  *Gotchas.* Above the transition b and c each carry an esd near 0.026 Å, because their peaks
  overlap and the data fix only their mean. The Trends graph draws those bars. The low-angle
  hump near 1.5° 2θ is not in the model and is left in the fitted range.

  *Left.* Every project opens in the Refinement workflow, a saved series included, so the example
  needs one choice, `Series`, before its Run button shows. Opening a project with a saved series
  on Series is a screen question for the maintainer. The manual's start-screen pictures show two
  examples.

  Next: the maintainer looks at the example's text on the start screen, then the PR merges. After
  that, the two items under *Left*. PR #2699.
