# WP-2369 — The geometry-picked plan after its first cut: joint fits, importers and the open questions

Milestone: generality · Status: 🔄 2026-12-28 — the import form offers a capillary an X-ray tube, under `Radiation`, commonest first (PR #2678), and both windows write a tube as `Cu Kα1/Kα2` (PR #2692). Items 3, 4, 5, 7, 9 and 10, item 8, K = 0.99 and issue #1555 are closed; left: the recipe reader's geometry (item 2), the landing page's figure, and the approval of `SPECIMEN_DISPLACEMENT_HELD`
Track: The audits
Depends on: —
Priority: P2 2026-12-13 — the leftovers of a P2 WP (2015): a joint fit of Bragg-Brentano histograms on the default plan still holds the specimen displacement and nothing says so, on a path few fits run; three items wait on a ruling

## Goal

The geometry-picked default plan that WP-2015 shipped reaches every path that runs a plan,
and each question it left open has a ruling or a recorded answer. A joint fit picks each
histogram's position correction from that histogram's declared geometry and records what it
held at package defaults, and the importers, presets and stored plans read the geometry the
way the ruling on item 2 says.

## Context

**What WP-2015 shipped** (PR #1405, merged 2026-12-11, `d49eaadb9`). `Geometry.kind` has an
`unstated` member, the default for a hand-built instrument, and a fit on it raises
`GEOMETRY_UNSTATED`. On a declared Bragg-Brentano instrument the default plan frees the
specimen displacement in place of the zero, in all three modes (the maintainer's ruling of
2026-11-16; never both). `RefinementResult.instrument_at_defaults` lists the instrument
values held at a package default (`refine._instrument_at_defaults`, named by the ruling of
2026-12-09). The closed WP's file holds the measured families and both review rounds.

**Where the leftovers are recorded.** Issue #1409 holds the ten leftovers of PR #1405 in
full, by number, written by Michael Gaultois's agent; the maintainer's triage comment
(2026-11-05) says which are stale in part. Every item below is carried undecided from
WP-2015's `### Inherited`, which the close consumed. None was ruled here.

### Inherited

- **2026-12-13, from WP-2015's close (the bookkeeping PR #2217): carried undecided.** Each
  item was checked against the tree at `a38968482` only as far as the note says.
  - **Issue #1409 items 1 and 6, joint fits.** Item 1 is stale in part: WP-2102 (#1413)
    moved both `multi.py` call sites to `resolve_plan(plan, mode)`, so a joint fit takes the
    mode substitution. Still open: the geometry addition, a per-histogram fact whose
    displacement path differs per histogram, so routing it needs a design first. WP-2103
    (a joint fit's verbs) edits the same call sites. *Superseded in part 2026-12-15:* the
    module is now `joint.py` (WP-2305's rename), and item 6, `instrument_at_defaults`,
    landed in PR #2258 (see the handover log).
  - **Issue #1409 item 2, waits on a ruling.** The importers that state a geometry: the
    `.instprm` reader with no `Diff-type` (GSAS-II's fallback, Bragg-Brentano if a Kα2 line
    exists), the `.prm` reader, `io/recipe.py` (`debye_scherrer`, K = 0.99), `rietx index
    --geometry` (default `debye_scherrer`), the neutron presets, the GSAS TOF readers and
    `gui/imports.suggest_instrument`. Whether they read `unstated` instead changes what a
    stored calibration opens as. In review round 1 of PR #1405 Claude settled that they
    keep their stated fallbacks (WP-2015's question 6); that settlement is evidence, not a
    ruling.
  - **Issue #1409 item 8, waits on a ruling.** The geometry addition is keyed on the name the
    caller typed: on Bragg-Brentano, `fit(plan="mccusker_default", mode="lebail")` runs
    `profile_only` plus the displacement, while `fit(plan="profile_only", mode="lebail")`
    runs it without. Whether every preset that frees the zero gains the displacement on
    Bragg-Brentano is the question.
  - **Issue #1555, waits on a ruling: whether an X-ray plan frees axial asymmetry by
    default.** The maintainer's ruling of 2026-11-16 keeps it a separate question. The
    reporter proposes a last stage freeing FCJ S/L and H/L, tied equal, started at 0.02, on
    X-ray Bragg-Brentano and capillary data. Measured by the reporter at `a23d06e14`, never
    rerun: χ²_red falls on five X-ray families (SRM 660c 7.540 → 4.052, with
    `RESOLUTION_NOT_POSITIVE` appearing; SRM 1976a 5.430 → 4.139; FAP 2.798 → 2.551; 11-BM
    Si 640c 1.532 → 1.336; NAC + CaF₂ 9.402 → 7.884), and a synthetic null and HB-2A
    neutron data do not move. The 11-BM cells move: Si 640c 5.430877 → 5.431093 Å (+40 ppm,
    5-29× the FCJ fit's esd), NAC +46 ppm. A χ² table cannot be a new default's evidence
    (root CLAUDE.md, Rules 1 and 4); the cell shift can, once someone says which cell is
    nearer a certificate independent of the 11-BM wavelength calibration. WP-2015's B7
    keeps a calibrated instrument's axial terms fixed. McCusker et al. (1999), *J. Appl.
    Cryst.* 32, 36-50, p. 41, call an axial-divergence asymmetry function essential.
    Checked at `98d7ba8e3` (2026-11-15): `mccusker_structural` frees no axial path,
    `lab_bragg_brentano` and `lab_calibrate` free `axial_sl`, neither frees `axial_hl`.
  - **Issue #1409 items 3, 4, 5, 7, 9 and 10, open on the tree.** Not named by the triage
    that ordered this close; carried so the close loses none. Item 3: the preset goniometer
    radius (*done 2026-12-24, with items 9 and 10; the handover log has each*;
    `BRAGG_BRENTANO_RADIUS_MM`, 217.5 mm) rescales a reported displacement by
    R/217.5 on any other goniometer and is not in `instrument_at_defaults` (the function
    lists the geometry, polarisation and Kα2 ratio only, read at `a38968482`). Item 4: a
    calibrated profile is still freed by `mccusker_default`; WP-2365 (closed) made the
    loaders return every term `vary=False`, but a plan replaces vary flags, so only a hold
    keeps them (not re-measured here). Item 5: a QPA minor phase's structure is freed by
    the default plans. Item 7: a stored plan keeps the geometry it was stored under; PR
    #1405 made such a plan read as edited, and re-resolving it on a geometry change stays
    open. Item 9: `instrument_at_defaults` lists a held polarisation in Le Bail and Pawley
    fits, where the answer does not rest on K (no mode condition in the function at
    `a38968482`). Item 10: texture on an unstated geometry is refused at compile, not at
    build (`model/preferred_orientation.py`'s `TEXTURE_SAMPLE_PSI_DEG` comment, at
    `a38968482`). Items 3, 4 and 5 are cases (4), (1) and (2) of Michael Gaultois's second
    read of WP-2002's batch (PR #1050, 2026-10-20, agreed by the maintainer that day); his
    case (3), the `debye_scherrer` preset's polarisation K = 0.99 against a lab capillary
    with a Cu tube, now shows in `instrument_at_defaults` when held and is otherwise open.
  - **Issue #1233's two remaining suggestions.** Its main finding, a Bragg-Brentano plan
    freeing the zero where the displacement belongs, is what PR #1405 changed, in all three
    modes. Still open: a report finding when the free offset's angular form does not match
    the declared geometry, and manual text saying a cell's accuracy from a standard needs
    the instrument's aberration model. The issue stays open; nothing here closes it.

## Non-goals

- Re-deciding WP-2015's rulings: Bragg-Brentano frees the displacement in place of the
  zero, the name `unstated`, the field name `instrument_at_defaults`.
- A geometry inferred from the data or the file (WP-2015's non-goal).

## Tasks

- [ ] Bring item 2 to the maintainer with its measurement. Only the recipe reader is left of it, and the brief is
      written (2026-12-25).
- [x] Issue #1555: settled, the presets do not free the axial term (2026-12-25).
- [x] Joint fits: `instrument_at_defaults` (item 6). Every pattern's held defaults on the
      joint result, a pattern's own keyed `pattern.<h>.` as `parameters` keys its rows, and
      `for_pattern` unscoping them (PR #2258).
- [x] Joint fits: the per-histogram geometry addition (item 1), 2026-12-25.
- [x] Items 3, 9 and 10 (2026-12-24, the handover log has each).
- [x] Item 8: the maintainer said yes on 2026-12-26, and the change landed with the tutorials rebuilt (sixth entry).
- [ ] Redraw the landing page's fluorapatite figure (`docs/landing/img/fap-light.png`, `fap-dark.png`). It prints Rwp 0.0893,
      from the zero shift refined. The page's printed output beside it is the tutorial's and reads 0.0896 now. A new drawing
      also takes today's axis label, so it needs the maintainer's look.
- [ ] A joint fit says when its preset held a displacement for a shared zero. Built as the code
      `SPECIMEN_DISPLACEMENT_HELD`, which waits on the maintainer's approval (2026-12-25, fourth entry).
- [x] Items 4, 5 and 7 and the K = 0.99 case: each built, ruled, or recorded as declined with
      its reason (2026-12-25, the third entry).
- [x] The import form's anode for a capillary, ruled by Yue 2026-12-28 (seventh and eighth entries, PR #2678).
- [x] New project writes its tubes as the Instrument window does, ruled by Yue 2026-12-28 (ninth entry, PR #2692).
- [ ] Tests + obs/calc/diff PNGs to `tests/output/`.
- [x] Skill: the `lab_bragg_brentano` clause (#1555) and the `RECIPE_VALUE_DEFAULTED` row. The
      GUI plan and `TopasModel.geometry` need none: neither is a call an agent makes to fit.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_geometry_unstated.py tests/test_audit_table.py -q
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- WP-2015's file (closed 2026-12-13): the measured families, both review rounds, the rulings.
- Issue #1409 (the ten leftovers), issue #1555 (axial asymmetry), issue #1233 (the offset a
  preset frees).
- McCusker, L. B. et al. (1999). J. Appl. Cryst. 32, 36-50, § 5 and p. 41.

## Handover log

- **2026-12-28 (ninth entry)** — New project writes a tube's lines in full, by a ghostshift runner. PR #2692.
  Its `Radiation` list reads `Cu Kα1/Kα2 (1.54059, 1.54443 Å)` and `Cu Kα1 (1.54059 Å)`, as the Instrument window's does. It read `CuKa` and
  `CuKa1` before.
  - *Ruled by Yue 2026-12-28*, on the eighth entry's open question, with the lean to the Instrument window's form: "go with your lean".
  - *Done.* The list calls `gui/src/lib/wizard.ts:anodeLabel`, which the Instrument window already used. The option's value, the API,
    `capabilities()`, saved projects, the order and `Custom wavelength` stay.
  - *Siblings changed.* Two more texts the GUI shows printed `CuKa` alone. The help box on `Radiation` (`rietx.help`, so the manual's
    settings page too) gives the written name first and then the Python one. The suggestion of
    `POLARIZATION_DEFAULT_CONTRADICTED` says `Cu Kα1/Kα2, in Python radiation='CuKa'`.
  - *Left.* The refusal of an unknown anode lists the Python names, and no form can send one. The macros a TOPAS file names, such as
    `CuKa5`, are the file's words. Code in the Console and the manual is Python.
  - *Checked*, on Windows 11, Python 3.12. Vitest 1394 passed and svelte-check is clean. The help, manual, docs, GUI server and
    neighbouring test files: 1041 passed, 1 skipped. Both forms' open lists were looked at in Chromium, driven by real clicks. `/code-review high`
    found nothing. With PR #2688's branch merged in, the five browser test files that open New project: 42 passed. CI's lint steps
    pass, Vale included. The slow suite was not run: only screen text and one suggestion string changed.
  - *Next.* The merge. Then the recipe reader's geometry (item 2), the landing page's figure and `SPECIMEN_DISPLACEMENT_HELD`,
    each waiting on Yue.

- **2026-12-28 (eighth entry)** — The row is `Radiation` and its list opens with Cu, by a ghostshift runner. PR #2678 again,
  after Yue saw the seventh entry's pictures.
  - *Ruled by Yue 2026-12-28.* "It should be radiation. More common options (Cu, custom, then Mo. I'm hazier on the frequency of
    later ones) should be easier to find, or defaults."
  - *Done.* `Anode` reads `Radiation` on the three New project forms, in the Instrument window, in `rietx.help` (so in the manual's
    generated settings page too) and in the GUI quickstart. Names in the code, API arguments and "anode" for the metal target stay.
    `gui/src/lib/wizard.ts:radiationChoices` holds the order and both windows read it. `capabilities()` still lists by name.
  - *The order.* Cu, `Custom wavelength` where the list offers it, Mo, Co, Ag, Cr, Fe, each Kα1/Kα2 before Kα1 alone. An anode the
    order does not know goes last, with a test. Cu, custom and Mo are the ruling. The rest is the shift lead's order, and a count
    agrees with it. Of the 5329 entries the Crystallography Open Database marks `powder diffraction`
    (`sql.crystallography.net`, table `data`, read 2026-12-28), the stated wavelength is Cu's in 2083, Mo's in 97, Co's in 54,
    Ag's in 2, Cr's in 2 and Fe's in none. A further 1309 state no wavelength and 1782 state another. Two entries each cannot
    rank Ag against Cr, and published structures under-count Co, Cr and Fe tubes used for phase analysis.
  - *Starting choices, settled by the shift lead.* They stay: Cu Kα1/Kα2 on a flat plate, `Custom wavelength` on the capillary. A
    capillary form that started on Cu would give synchrotron data a wrong wavelength without a word, while an empty box asks.
    A tube or wavelength in the file's header still wins.
  - *Also.* The Instrument window's `Custom wavelength` was a disabled entry, white on pale grey once the list was open. It is
    listed only while it is the answer, so it is now an ordinary entry. Four tests that write a committed fixture wrote CRLF
    on Windows, and this PR had committed one such file. They write LF now.
  - *Open, for Yue.* New project spells its tubes `CuKa`, and the Instrument window `Cu Kα1/Kα2`. Both predate this WP. On the page.
  - *Next.* Yue's second look (https://github.com/yue-here/rietx-review/blob/60ff5b7616b0b18ed04e28e436683f8d155587ac/2369/README.md), then the merge.

- **2026-12-28 (seventh entry)** — The New project window offers an X-ray tube for a capillary, by a ghostshift runner.
  PR #2678, not to be merged before Yue has seen its pictures.
  A person with a laboratory capillary now picks the tube, and the project has both Kα lines and an unpolarised beam. Before,
  they could type one wavelength only, and got a synchrotron's polarisation. A synchrotron user gets the same project as before.
  - *Ruled by Yue 2026-12-28.* The form gets the anode list with the single wavelength kept as one entry: "Yes to the fact that a
    custom wave length should be allowed. I don't think typed wavelength is the right wording though. Something like custom
    wavelength or user wavelength." The shift lead settled the entry as `Custom wavelength`, the last of the list and its
    starting choice.
  - *Done.* An anode replaces the wavelength box. `Instrument.debye_scherrer(radiation=)` supplies the lines and K = 0.5, and the
    form states neither number. The Instrument dialog's `Other` entry, `rietx.help` and the `instrument_calibrate` plan's text now
    say "custom wavelength" too. The reference docstrings and `_audit.py` still say "typed", since no window draws them.
  - *A header that names Cu* behaves as on the flat plates. With no mount stated it opens on Bragg-Brentano, and choosing the
    capillary shows Cu there. An `.xrdml` that says `Capillary` opens on the capillary.
  - *Settled by Claude, each picked the same by a blind check (`decision-check`).* (1) That `Capillary` file opens on the capillary, as
    `Transmission` opens on transmission. (2) An anode the person picked on a flat plate does not carry to the capillary, which
    starts at `Custom wavelength` as ruled. This one is a lean. Where the header named the anode, a change the person made to it on
    the plate carries too. (3) A monochromator such a file states fills the `Polarization` box through
    `mosaic_crystal_polarization`, 0.5555 for graphite at Cu Kα. Choosing another source clears it. (4) The one wording everywhere.
  - *Measured.* On synthetic LaB6 the form's Cu project has the instrument the Python call builds, field for field, and a
    `mccusker_default` fit from each gives the same Rwp to the last digit. With a custom 0.4139 Å, main and this
    branch write the same project except for its creation times.
  - *Review.* `/code-review high --fix` found that the capillary proposal dropped the monochromator. Fixed, with a test. No heuristic
    was added, so the generality judge was not called.
  - *Not done.* The form has no Kα2/Kα1 ratio box for a capillary, and none was asked for. The build's output is left out of the
    commits, since `GUI_DIST_PUBLISH` is on. The slow suite was not run.
  - *Next.* Yue's look at the pictures
    (https://github.com/yue-here/rietx-review/blob/fb5176da1f37e2fedfcacbe92ddf5d753df75de5/2369/README.md), then the merge. After that
    the recipe reader's geometry (item 2), the landing page's figure and `SPECIMEN_DISPLACEMENT_HELD`, each waiting on Yue.

- **2026-12-26 (sixth entry)** — item 8 is ruled and landed, by a ghostshift runner on `yue-answers-1226`. No PR.
  - *The ruling.* Yue, 2026-12-26: "yes", to "On a laboratory flat plate, should every plan refine the specimen
    displacement and hold the zero?". That covers (a) a joint fit of a flat plate with another geometry, already on the
    stack, and (b) `mccusker_structural`, `profile_only` and `pawley_default`. It widens his ruling of 2026-11-16 on the
    default plan. `magnetic_structural` is not in it: its commit (`441d72bbac`) waits for Michael Gaultois.
  - *Evidence for the choice, planted before any fit* (hunt 10, one seed, simulated laboratory corundum, true a 4.7592 Å).
    A specimen 0.15 mm off, the zero true at 0: the skill's §10 path with `mccusker_structural` refining the zero gave a
    230 ppm low, 161 of its esds, at GoF 1.01. rietx said nothing: no warning, no report action, and `suggest()` was empty.
    `mccusker_default`, which refines the displacement and no atoms, brought the 0.15 mm back at GoF 1.07.
    The mirror case, a true zero shift and no displacement, recovers with the zero refined and goes into the displacement
    otherwise. So neither choice is right for both, the pattern fits equally well either way, and the plate's height is the
    one that changes with each mount. This is Rule 1's kind 3, settled by practice. Two refiners would act otherwise: one
    with an uncalibrated goniometer and a well-mounted specimen, and one who follows FullProf's sequence.
  - *Re-measured on this tree.* The guides cell, holder, interval, restrain and tie, and the four tutorials 01, 02, 02b
    and 03, rebuilt on Windows and their pictures looked at. The cell guide's recipe on SRM 660c is 100 ppm short of the
    certificate, 21 esds, where the zero gave 51 ppm and 8. The axial divergence the recipe leaves at 0 makes most of it:
    with S/L and H/L at 0.025 it is 23 ppm. The page says so.
  - *Tutorial 02b* no longer sets the zero shift to 0 before it holds it, since the plan leaves it there.

- **2026-12-25 (fifth entry)** — `mccusker_structural`, `profile_only` and `pawley_default` refine the specimen displacement in
  place of the zero on a declared Bragg-Brentano instrument, through `_GEOMETRY_SWAPS`. **Built ahead of Yue's answer on item 8,
  not ruled**, on branch `ahead-offset-presets` off stack 15. The branch is in no stack and has no PR (ghostshift runner).
  - *One commit on its own carries `magnetic_structural`.* Michael Gaultois's agent asked for it to follow the other presets
    whichever way item 8 goes (issue #1075, 2026-12-25). It says he has not ruled on the point himself. It is not ruled here either.
  - *A loaded calibration is where it matters most.* `load_instrument_profile` fixes the zero, so the three presets corrected no peak
    position. Fluorapatite's a was then 731(24) ppm from GSAS's, at Rwp 0.284. With the displacement it is −2(6) ppm, at 0.091. SRM 660c's a goes
    from −157(7) to −12(3) ppm of its certificate. A test plants 0.10 mm and gets it back within 0.001 mm, with the cell inside 1 ppm.
  - *Found while building.* (1) A preset named by the plan it runs as: on this geometry a `profile_only` plan and a Le Bail
    `mccusker_default` are now the same stages, so `PlanSpec.preset_name` asks the names that a mode replaces last. (2) The skill's
    worked example held the zero for its second fit and now holds both offsets, in one line that is safe on every geometry. (3) A plan
    object, a `PlanSpec` and a stored plan run as given and still free the zero. A project that stored one of these presets
    on this geometry now reads as edited, as PR #1405 did for `mccusker_default`. (4) The extinction screen's own first
    fit names `pawley_default` with no geometry, so it still frees the zero. Indexing is Michael Gaultois's area and it was left.
  - *Against the change.* On the fluorapatite file, the only real structure in the guides, Rwp rises by 0.0003 to 0.0007. That is
    no evidence for a default (Rule 4), but a reader will see it. With the axial divergence left out, SRM 660c is nearer its certificate with the
    zero: −40(6) against −89(5) ppm. And fluorapatite's agreement with GSAS turns on the axial divergence. At S/L = H/L = 0, a is −148(9) ppm
    with the zero and −2(8) with the displacement. At 0.02, which the landing page and tutorials 02 and 02b declare, it is −7(8) and +95(8). The brief
    to the maintainer gave the first pair only. GSAS's fit made the displacement's choice, so neither pair ranks the two.
  - *Guides re-pinned* on fluorapatite: cell, export, foreign, holder, indexing, interval, restrain and tie, and the switching page
    for TOPAS. The cell guide's a is now 2 ppm below GSAS's,
    where it was 148 ppm below, and the page says why that does not rank the two.
  - *A gap in `at_bound`, older than this change.* The holder guide declares a peak over empty background. Started at 60.0°, its width falls to
    its lower bound, and the area now ends at exactly 0 with `at_bound` False and no `FLOOR_HIT`. Eight other starts report it on both
    trees. The guide now starts at 60.1°. Nobody has looked at why a dead peak's area can end on its limit unreported.
  - *Owed at a yes:* the tutorials rebuilt on the Mac (`02_simple_rietveld`, `02b_steering_a_refinement`, `03_peaks_indexing_pawley` and
    `01_quickstart` print moved numbers, and 01, 02b and 06 say in their text that the plan frees the zero). Their scripts are
    untouched here, since a script and its notebook change together.

- **2026-12-25 (fourth entry)** — Two cases of a joint fit with tied zero shifts now refine the
  specimen displacement. A finding that names a displacement the preset held is written and waits on
  the maintainer (ghostshift runner, on the shared branch `stack/2026-12-24-c4aacd-14`).
  - *The call was blind-checked on 2026-12-25.* The call is the corner of the second entry: where a
    Bragg-Brentano pattern shares its zero with a pattern of another geometry, the preset refines
    the zero and holds the displacement. The checker picked the same, as a lean, on condition that
    the fit says so (`docs/DESIGN-RULES.md` Rule 4). It is Claude's settlement and not a ruling.
  - *The condition is not met yet.* No existing channel says it: `HOLD_BLOCKED_PLAN` reports the
    caller's own hold and advises releasing it, and `instrument_at_defaults` carries a value and no
    reason. The new code `SPECIMEN_DISPLACEMENT_HELD` does. The generality judge agreed that a new
    code is needed and put it at tier 3, since it voices the package's own act (WP-2005, Question E).
    Such a row enters with the maintainer's dated approval. The list of rows without one
    (`_audit.AWAITING_APPROVAL`) is full and only shrinks, so the code is not on this branch. It is
    written, tested and reworded as the judge asked, as one commit to apply after the approval.
  - *Two cases corrected.* A tie on one pattern's zero alone, and a shared zero the caller fixed,
    also withheld the displacement. In neither does a zero move with another geometry's, so the
    Bragg-Brentano pattern refines its displacement, as a single fit does. An equation
    (`Declaration.parametric`) that drives both zeros now withholds it, as a shared zero does. The
    judge read this change and it holds.
  - *Measured.* On a noiseless pair with a shared zero of 0.02° and a displacement of 0.10 mm, the
    preset leaves the Bragg-Brentano pattern at Rwp 0.19. With the zero fixed at 0.02° the same
    preset returns the 0.10 mm. A plan that frees both returns both, since the capillary pattern
    measures the zero.
  - *`RECIPE_VALUE_DEFAULTED` had its second reading* when `geometry-2369` joined this branch. The
    judge puts it at tier 1, so it needs no approval, and found a defect behind its stated gap. The
    recipe's plan named the polarisation `instrument.source.polarization`, which no row of the
    parameter table is called, so a recipe that flags it had it held. It is refined now
    (`tests/test_recipe.py::test_a_flagged_polarization_is_refined`). With every flag of both
    committed recipes set, bar the wavelength and the coordinates, each path the plan names is a row.
    On the LaB6 recipe a flagged K ends on its limit of 1 with an esd of 0.64 and `BOUND_HIT`,
    since those data do not measure it. The wording changes the judge asked for are in.
  - *Gates at `35b3d2f0a`* (Windows 11, Python 3.12, `[dev]`, beside another session): 436 fast
    files, 20809 passed, 631 skipped, 33 xfailed. Slow rows of the joint, parametric, report, solve,
    indexing, history and time-of-flight files, 115 passed, 1 skipped, 1 xfailed. The manual builds
    under `-W`, and `tests.reader_output` reads no change against `f7620a5e8`. No full suite.
  - *Gates after `geometry-2369` and `main` at 4b5beef1d joined*, at `701cf22ea` on the same machine: 456
    fast files, 21737 passed, 631 skipped, 34 xfailed, 1 failed. The failure was the page of
    file-reading codes, 6 characters over its cap. It is shorter now, and the manual, help, audit,
    recipe and skill files pass on that text (977 passed, 1 skipped). Slow rows of 188 files, the
    interval, Pawley, Le Bail, joint, magnetic and window files among them: 269 passed, 1 skipped,
    3 xfailed. `tests.reader_output` reads no change against `1e55ce7ad`. No full suite.

- **2026-12-25 (third entry)** — In the GUI, a preset plan now follows the geometry: switching a
  capillary to Bragg-Brentano makes the plan refine the specimen displacement and no longer the zero.
  Items 4, 5, 7 and K = 0.99 of issue #1409 are closed, and item 2 is down to one question
  (ghostshift runner, branch `geometry-2369`). No default of a fit changed.
  - *Item 7, built.* The premise held, and further than written: undo and checkout ignored a
    geometry-only change too, since `gui/method.follow_plan` returned early when the method was the
    same. `instrument_patch` now expands a stored preset again. An edited plan, and a plan object in
    the Python API, stay as given. Settled by Claude under the ruling that the declared geometry
    picks the plan (B7, 2026-10-19) and WP-2393's design. The alternative was to tell the user.
    One limit: `mccusker_default` stored under Pawley or Le Bail on a capillary is the same plan as
    `pawley_default` or `profile_only`, so it takes that name and keeps the zero. Item 8 closes it.
  - *Item 4, stale.* The loaders return every calibration term `False` (WP-2365), and a `False` holds
    through any plan (WP-2341). Checked with a saved profile, a `.prm` and a `.instprm`, and with
    the saved profile under eight presets: no width moved, and `HOLD_BLOCKED_PLAN` names the rows.
  - *Item 5, declined.* The premise was stale in part: `mccusker_default` frees no structure, so
    only a structural plan the caller names does. On round-robin sample 1, holding the phases under
    10 % moves a fraction by at most 0.09 wt %, cuts its esd by a third to a half, and lands no
    nearer the weighed value. An automatic hold needs a tuned threshold, which the ruling of
    2026-11-16 fences (`docs/rulings.md` § Triggers). `guides/qpa.md` teaches the manual one.
  - *K = 0.99, a ruling answers it.* "0.99 stays the preset's held value" (B9, 2026-10-19), and
    `instrument_at_defaults` lists it. `debye_scherrer(radiation="CuKa1")` gives 0.5 (WP-2358 R3).
    Simulated Cu Kα1 capillary, K and Biso both 0.5, fitted at 0.99: corundum Biso 1.15 to 140°,
    2.52 to 80°, 2.72 to 60°, with GoF 1.76, 1.025 and 1.014, so a short scan does not show it. The
    help entry now tells a tube user to type 0.5. The GUI's import form offers no anode for a
    capillary; that layout call is the maintainer's.
  - *Item 2, measured.* Cell a in ppm from the reference, with its esd (`mccusker_structural` with
    the geometry's own offset freed). "Capillary" and "not stated" give the same fit to the last
    digit, so a wrong capillary costs what "not stated" costs, less the warning:

    | Data | As it is | As the other |
    |---|---|---|
    | FAP, flat plate | -1.7(6.6) | -146.8(7.3) |
    | SRM 660c, flat plate, S/L 0.025 | -12.0(3.0) | +70.6(4.1) |
    | SRM 1976a, flat plate | +146.8(19.7) | +207.9(22.0) |
    | 11-BM LaB6 660a, capillary | -16.1(0.7) | -15.8(0.7) |
    | 11-BM Si 640c, capillary | -58.5(0.9) | -57.0(0.9) |

    Round-robin fractions move by at most 0.01 wt %, Biso by at most 0.03 Å². A wrong K on top
    moves a fraction by up to 2.2 wt % and Biso by 0.4 to 1.6 Å².

    | Importer | Outcome |
    |---|---|
    | `.prm`, `.instprm` without `Diff-type` | done: "a file that states no geometry reads as 'not stated'" (2026-12-22) |
    | `io/recipe.py`, geometry | the maintainer's: that ruling names two files, and widening it is his. Pick: "not stated" |
    | `io/recipe.py`, K with no `Polariz.` | built: `RECIPE_VALUE_DEFAULTED` warns, the value stays (Rule 1, "surfaced"). PowderLine's present schema requires the field |
    | `TopasModel.geometry` | built, a sibling the issue did not list: `None` where it answered `bragg_brentano` for a file stating none (root `CLAUDE.md`, WP-1076). No code read it |
    | `gui/imports.suggest_instrument` | surfaced already: "The geometry is assumed.", and the row is tagged |
    | the neutron presets | the caller names a constructor documented as Debye-Scherrer |
    | GSAS TOF readers | Mike's area; the TOF model refuses any other geometry, so nothing to pick |
    | `rietx index --geometry` | Mike's area; the same four candidates to every digit as capillary, plate or not stated, on FAP and SRM 660c |

  - *For item 8, a sharper case.* With a loaded calibration the zero is held, so on Bragg-Brentano
    `mccusker_structural`, `pawley_default` and `profile_only` refine no offset at all. FAP's a goes
    731(24) ppm off with Rwp 0.284, against -2(6) and 0.091 under `mccusker_default`. SRM 660c goes
    -157(7), against -12(3). `HOLD_BLOCKED_PLAN` fires and names the zero, not the displacement.
  - *Blind `decision-check`* over seven calls: its picks are the ones built or recorded above. It sent the recipe geometry and
    the import form to the maintainer, and found that checkout ignored the geometry.
  - *`generality-review`* of the `RECIPE_VALUE_DEFAULTED` row read "weak" until it had a silence
    pair, this file's K measurement and a named constant. All three are in. The row states its one
    gap: a recipe that flags K with no value refines it from 0.99 unreported.
  - *Gates* (Windows, `[dev]`): reader, recipe, preset, plan, geometry, joint and GUI files with
    their slow rows, 2480 passed, 1 skipped, 6 xfailed. Audit, tree-wide, docs and skill files,
    with the recipe reader, the silence pairs and the text document,
    fast rows, on the final code: 1290 passed, 9 skipped. The first run came before the
    named constant and two help texts. Ruff, Vale (0 errors), Sphinx `-W` and CI's lint reports pass.
    `tests.reader_output` prints the same text as the base (`e9bcab243`). The full suite was not
    run. The committed GUI build is older than its sources, as on the base, so its two freshness
    tests are skipped here as CI skips them. No fit's answer moves, so there is no new plot.
  - *Next.* The maintainer's answers on item 8, the recipe and the import form.

- **2026-12-25 (second entry)** — A joint fit that mixes a Bragg-Brentano pattern with another
  geometry now corrects each pattern's peak positions by that pattern's own geometry. Issue #1555
  is settled. Item 8 is measured, with nothing built (ghostshift runner, branch `displacement-2369`).
  - *Item 1, built.* The premise was stale in part: since `cfd83bc8d` (2026-12-22) a joint fit whose
    patterns all state Bragg-Brentano already ran the swap. A mixed one made no claim and freed the
    zero in every pattern. `joint._resolve_joint_plan` resolves the name once per geometry. Globs
    every pattern frees stay bare, and the others are written on their own pattern's row, in a stage
    named `zero_disp`. `use_preset` and `JointRefinement.report` read the same routing. A plan object
    or a stored `PlanSpec` runs as given. An unstated pattern keeps its zero and `GEOMETRY_UNSTATED`.
  - *One corner, settled by Claude under the ruling's "never both".* Where the geometries differ and
    the caller joined the zeros (`shared=` or a tie onto one variable), nothing swaps, since the
    other pattern's zero would move beside the displacement. The alternative was to refuse the fit.
  - *Measured* on Hill's PbSO₄ pair (neutron capillary, laboratory plate, `mccusker_default` with
    the neutron wavelength freed last): a +120 ppm (5 esd), b +120, c +121. The displacement
    refines to 0.083(2) mm. Against the round robin's mean X-ray cell the three axes go from
    -28, -138, -120 to +92, -18, +2 ppm. That mean carries about 45 ppm on a, and many of its fits
    share the choice under test, so it ranks neither. On a simulated pair the planted 0.10 mm and
    0.02° come back in their own patterns.
  - *Issue #1555, settled by Claude under Rule 1, blind check agreed.* The presets do not free the
    axial term. The skill's `lab_bragg_brentano` row now says to take S/L from a calibration or
    instrument file and to refine it only without one. Source: Toby's APS slides, "refine with care,
    if at all (I never do)" (`docs/practice.md` § Whether a sample fit refines the axial-divergence
    term). The alternative was a last tied stage in the general presets on X-ray data: it moves
    11-BM cells by 23 to 41 ppm and laboratory cells by 105 to 235 ppm, some away from the certificate.
  - *Item 8, measured.* Freed today on Bragg-Brentano, in every mode:

    | Preset | Freed |
    |---|---|
    | `mccusker_default`, `sample_refine`, `series_sample_refine` | displacement |
    | `mccusker_structural`, `magnetic_structural`, `profile_only`, `pawley_default` | zero |
    | `lab_bragg_brentano`, `instrument_calibrate` | both |
    | `magnetic_width` | neither |

    So a Le Bail or Pawley fit differs by the name typed: `mccusker_default` against `profile_only`
    or `pawley_default`. Cell a in ppm from the reference, with its esd (`mccusker_structural`; the
    structure-free presets land within 11 ppm of these; real data are development data):

    | Data | Zero | Displacement | Both |
    |---|---|---|---|
    | SRM 660c, S/L 0 (NIST's cell for these counts) | -40(6) | -89(5) | +2(26) |
    | SRM 660c, S/L held at the 0.025 `build_srm_inputs` declares | +71(4) | -12(3) | |
    | the same, S/L freed too (`lab_bragg_brentano`'s list) | +110(5) | +22(3) | -23(13) |
    | SRM 1976a | +208(22) | +147(20) | -421(274) |
    | FAP (GSAS's cell, itself fitted with the displacement) | -147(7) | -2(7) | -794(92) |
    | simulated, displacement 0.1 mm | -148(2) | 0(2) | -5(17) |
    | simulated, zero 0.02° | -1(2) | -54(2) | -15(17) |
    | simulated, both | -150(2) | -55(2) | +5(17) |

    An offset put in the wrong term costs about 27 ppm per 0.01° either way. On the eight
    round-robin mixtures, mounted on one goniometer, the offset read as a zero runs from -0.061 to
    +0.016° between mounts. Fractions move by at most 0.01 wt %, Biso by under 0.1 esd.
    A calibration needs both: with the certified cell held, a simulated 0.1 mm and 0.02° come back
    only when both refine, and the zero alone also returns a false S/L of 0.018.
  - *WP-2015's +70 to -12 ppm on SRM 660c is reproduced*, by the S/L of 0.025 its fixture declares.
    The order of the two arms on that pattern turns on the S/L held, so it does not rank them.
  - *Found on the way.* `use_preset("mccusker_default")` then `use_preset("mccusker_structural")` on
    Bragg-Brentano sets both offsets to refine, since the verb adds rows. Extending the swap to the
    second name closes it.
  - *Recommended to the maintainer, a lean:* `mccusker_structural`, `profile_only` and
    `pawley_default` follow the ruling, the two presets that free both stay, and
    `magnetic_structural` goes to Mike. The blind `decision-check` picked the same. It names what
    the change must carry: the skill's rule 4 and § 10, which fix only `zero_shift` after the
    Pawley fit; `PLAN_INFO`; and `indexing/extinction.py`, which resolves `pawley_default` with no
    geometry (Mike's area).
  - *Practice* surveyed into `docs/practice.md` § Which offset a fit refines on Bragg-Brentano.
  - *Gates* (Windows, `[dev]`): joint, plan and skill files with their slow rows, 1635 passed;
    audit, tree-wide and docs files, fast rows, 2468 passed, 2 skipped; geometry, preset, GUI plan
    and report files with their slow rows, 337 passed, 21 xfailed, 178 warnings. The full suite was not run. Ruff, Vale
    (0 errors), Sphinx `-W` and CI's lint reports pass. `tests.reader_output` prints the same text
    as the stack this branch sits on (`7e761aa05`).
  - Next: the maintainer's answer on item 8, then item 2's brief, items 4, 5, 7 and K = 0.99.

- **2026-12-25** — Issue #1555 measured against certificates, on a request to test its premise
  (ghostshift runner, branch `axial-1555`, docs only). No default changed. The brief is with the
  shift lead for the maintainer. Recommendation: the general presets do not free the axial term.
  - *The premise has aged.* No plan is a default now: `fit()` refines the rows set `True`
    (WP-2341). `lab_bragg_brentano` and `instrument_calibrate` free S/L with H/L tied to it
    (WP-2012). No other preset frees it on any geometry. A read-in calibration holds it.
  - *Measured* (tree `cc0fda2fb`, Windows, `[dev]`, compiled tier on; every dataset is
    development data). `mccusker_structural`, then the same with a last stage freeing the tied
    pair. Cell in ppm from the reference, with its esd:

    | Data | Offset freed | Without | With |
    |---|---|---|---|
    | SRM 660c | displacement | -88.6(4.8) | +16.0(3.1) |
    | SRM 660c | zero | -40.0(6.1) | +104.6(4.8) |
    | SRM 1976a, a | displacement | +147(20) | +307(19) |
    | SRM 1976a, a | zero | +208(22) | +443(22) |
    | FAP, a (GSAS's cell) | displacement | -2(7) | +103(7) |
    | FAP, a (GSAS's cell) | zero | -147(7) | +4(8) |
    | 11-BM Si 640c | zero | -58.5(0.9) | -30.4(1.1) |
    | 11-BM LaB6 660a | zero | -16.1(0.7) | +7.1(1.0) |
    | simulated capillary, S/L 0.0024 | zero | -24.5(0.7) | -0.7(1.3) |
    | simulated flat plate, S/L 0.03 | displacement | -159(5) | -3.8(1.7) |
    | simulated flat plate, no asymmetry | displacement | -1.0(1.5) | -0.1(2.5) |

  - *What it shows.* S/L returns 0.030 to 0.031 on the two NIST lab standards and 0.0022 to 0.0024
    on three 11-BM files, whose instrument file states 0.0011 (the factor of two is not
    explained). The lab cells do not land reliably nearer their references: the offset freed
    beside the term decides. The Si 640c header wavelength is 30 to 41 ppm off with the cell
    held (`test_acceptance_si640c.py`), so its certificate cannot rank the two arms. NAC moves
    +41 ppm. Round-robin fractions (cpd-1a to 1h) move by at most 0.12 wt %, Biso within about
    1.5 esd.
  - *Failure cases.* S/L falls to 0 on cpd-1b (the same goniometer gives about 0.03 on the other
    seven), on HB-2A neutrons and on some patterns cut to start at 45 to 60°. The cell stays put,
    its esd grows 3 to 5 times and `FLOOR_HIT` names the row. Si 640c cut to 15° and above
    returns 0.0034(1) with only `HIGH_CORRELATION`. Counts thinned to 1 % leave S/L at 0.026 to
    0.033 on SRM 660c.
  - *Grounds.* Rule 1's unanimity gate: a competent refiner who never frees the pair is on record
    (`docs/practice.md` § Whether a sample fit refines the axial-divergence term). The blind
    `decision-check` picked the same: presets unchanged, and one skill clause saying to take the
    term from a calibration or instrument file first.
  - *For item 8.* `mccusker_structural` frees the zero on Bragg-Brentano, and the skill's worked
    example uses it. On SRM 660c that choice decides whether the axial term helps the cell.
  - Next: the maintainer's answer, then the skill clause and closing #1555.

- **2026-12-24** — Items 3, 9 and 10 of issue #1409 are closed (ghostshift runner, branch
  `messages-1224`). Each choice was settled by Claude with a blind check.
  - *Item 3, built.* `instrument_at_defaults` lists `instrument.geometry.goniometer_radius_mm` at
    217.5 on Bragg-Brentano where the fit refined a specimen displacement or held one off zero.
    Measured on a synthetic LaB6 fit at 150 mm: the displacement reads 150/217.5 of its value, and
    the cell and Rwp are the same. With no displacement nothing rests on the radius, so it is not listed.
  - *Item 9, declined.* A held polarisation stays listed in Le Bail and Pawley. The field is
    defined by value, and it prints nowhere. A Pawley fit's K does reach something the caller takes
    away: `Refinement.extracted_phase` divides the intensities by a factor holding it. Dropping it
    would also narrow the ruled record ("the geometry, the polarisation and the Kα2/Kα1 ratio",
    2026-10-19), which needs the maintainer. Measured: K 0.5 to 0.8 leaves Rwp, cell and
    displacement bit-identical in both modes.
  - *Item 10, built.* `fit`, `run_stage`, `refine_sequential` and `refine_joint` refuse a texture
    block on an unstated geometry before any work. It is not refused where the block is built,
    since the geometry may be stated later and a Le Bail fit draws no texture. A series given a
    `prepare`, `constrain` or `declare` hook leaves the question to each pattern's fit, as it does
    for a phase with no atoms. The compile still refuses, for `predict` and `evaluate`.

- **2026-12-22** — The record of instrument values a fit held at a package default no longer
  lists a value the fit moved through a tie. The report also stops suggesting the zero shift
  on a fit that already frees the specimen displacement, since the two are nearly degenerate on
  Bragg-Brentano. Both came with PR #2267, now on `main`. Entry by a ghostshift runner, docs
  only, in PR #2468.
  - *Done* (PR #2267, Michael Gaultois, merged as `fcf81ca01`; follow-ups of WP-2015's PR
    #1405): `refine._instrument_at_defaults` skips the entries in `table.moving_paths`, where
    it read `free_paths`. Read on `main` at `2b8410c57`, so the clause asking for it is gone
    from Tasks. The joint listing of PR #2258 calls the same function, and the reviewer's
    probe showed it gains the correction. Layer 2 marks `refine_zero_shift` inactive beside a
    free displacement (`layer2._NOT_FREED_BESIDE`). The stage guide says where its
    fluorapatite cell lands and that the wavelength accounts for most of the offset.
  - *Measured by the PR's author, not rerun here:* over four Bragg-Brentano patterns in
    Rietveld and Le Bail mode, the zero suggestion was active on one fit, SRM 1976a in Le Bail
    mode, at confidence 0.023. It is inactive there now.
  - *For the brief on item 8.* The PR left the mirror case: a report suggesting the
    displacement on a fit whose plan frees the zero, such as `mccusker_structural` by name.
    Its options are to veto that too, to leave the suggestion active, or to settle it with
    item 8.
  - *One wording left, from the review:* the docstring of
    `test_a_zero_suggestion_is_vetoed_beside_a_freed_displacement` says every such plan holds
    the pair apart. `lab_bragg_brentano` and `lab_calibrate` free both.
  - *Next.* Unchanged: the brief on items 2 and 8 and issue #1555, then the joint geometry
    addition with WP-2103's owner.
- **2026-12-15** — A joint fit now says which instrument values it held at a package
  default, as a single fit already did. Before, its result read "not recorded" for this,
  so a joint fit on an unstated geometry or a held capillary polarisation gave no record
  of the assumption. Each pattern's held defaults now appear under that pattern's own
  path, and a one-pattern view of the result gets its own list. The geometry half of the
  joint-fit task is untouched and still needs a design with WP-2103's owner.
  - *Done* (PR #2258, ghostshift runner): `joint._joint_instrument_at_defaults` asks
    `refine._instrument_at_defaults` of each pattern's model and table. A pattern's own
    value is keyed `pattern.<h>.`, the spelling `_parameters` uses; a declared-shared row
    is bare, listed once by the first pattern whose table holds it; the geometry kind (no
    table entry) is always scoped. `RefinementResult.for_pattern` keeps pattern h's keys
    unscoped plus the bare ones, the rule it applies to `parameters`. Field comment,
    `help.py`, `concepts/plans.md`, `reference/joint.md` and release note
    `2258.changed.md` updated. Three tests in `tests/test_geometry_unstated.py` (scoped
    per-pattern keys with one pattern's polarisation freed; a shared polarisation listed
    once; a shared Kα2 weight pattern 0 lacks).
  - *Settled by Claude* (blind `decision-check` agreed on both): keying A, one top-level
    dict in the joint row spelling, over B, a `PatternResult` field with the top level
    mirroring pattern 0. Under B the top level would read `{}` ("checked, none") for a fit
    whose pattern 1 held a default (WP-1076's rule); a path-keyed dict follows the
    `parameters` convention (Rule 5, Convention). And the added content belongs in what a
    reader receives: it varies per fit, prints nowhere, and repeats no field.
  - *Review*: `/code-review high --fix` found one bug (a shared held row only a later
    pattern holds was dropped; fixed, `f7ca2c4ce`) and three doc nits (fixed). Declined:
    `_instrument_at_defaults` decides "held" from `free_paths`, so a row tied to a freed
    source counts as held if its value lands exactly on a default; pre-existing, single-fit
    behaviour too, and `moving_paths` is the fix. Carried to the items 3-10 task in Tasks.
  - *Measured* (Mac arm64, worktree venv `[dev]`, main merged at `c0b71305d`): fast
    selection 18351 passed, 565 skipped, 31 xfailed (this branch adds 3 tests, 1.58 s together in that run; main moved 62 commits, so no per-branch delta). `tests.reader_output` exit 0 (its standard fit is single-pattern);
    a joint result's field goes from `None` to a dict.
  - *Gotchas*: the WP's `multi.py` is `joint.py` since WP-2305. The blind check notes issue
    #1409 item 9 (polarisation listed in Le Bail/Pawley fits) now reaches joint results too.
  - **Lands through PR #2439** (2026-12-22, a ghostshift runner): #2258's head is merged into #2439's branch with five others, and merging #2439 merges it.
  - Next: the first task (the three-ruling brief), then the joint geometry addition with
    WP-2103's owner.
- **2026-12-13** — filed at WP-2015's close (bookkeeping PR #2217), carrying its
  `### Inherited` undecided. No open WP owns the geometry-picked plan's seam: WP-2103 owns
  a joint fit's verbs (hold, tie, set values) on the parametric milestone and edits the same
  `multi.py` call sites, so it is named in the joint-fit item rather than folded into. Next:
  the first task, since its three rulings decide the shape of the rest.
