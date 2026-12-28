# WP-1455 — a TOPAS TCHZ profile reads in

Milestone: unscheduled · Status: 🔄 2026-12-28 — every task has landed: `TCHZ_Peak_Type` and `Rs` read into an `Instrument` (PR #1646, merged through #2598), an equation reads as its own value with `existing_prm` applied (#2608, #2609, PR #2618), one the reader cannot evaluate is refused behind a bare `: 0` (PR #2624), a name in an equation is never read as a keyword (PR #2630), a stated value the reader cannot read is refused, all of a file's in one error (PR #2631), and a number may end at its point (PR #2652); a cell value an `.inp` leaves out and the space group leaves free is named (2026-12-28); open for one `### Inherited` item for Yue, whether such a file is refused; what is left to measure is issue #1650
Track: Coming from another code
Depends on: — (1433 soft: the `.inp` grammar the reader still refuses)

## Goal

An instrument profile stated in TOPAS's `TCHZ_Peak_Type` form becomes an
`Instrument` without a hand translation, `Z` term included. So does the
goniometer radius, if the file's `Rs` is that radius. Each profile
parameter's help entry names its TOPAS equivalent.

## Context

**The evidence.** A 2026-09-24 transcript review read an agent session on a
private synchrotron in-situ series: `in-situ series 1` in the private
`yue-here/rietx-corpus-map`. Quote only what the runs did (CONTRIBUTING,
WP-1450). The instrument file came in TOPAS form: `prm` lines for U, V, W, Z,
X and Y, a zero shift, an axial term, and two radii (`Rp`, `Rs`). rietx has
no reader for it.

The agent spent six tool calls grepping the source for the width convention
and for what happens to a negative variance. `help_for` gave
Γ_G² = U·tan²θ + V·tanθ + W, but not how a Z term folds in. The file's own
W + Z is negative, so Γ_G² < 0 at low angle. `RESOLUTION_NOT_POSITIVE` fired
on the first fit, where U, V and W were free, and that finding was correct.
The agent then replaced them with (0, 0, 10⁻⁶) for the rest of the session,
reasoning that TOPAS clamps the negative variance to about zero. Nobody has
checked that.

`CAPILLARY_OFFSET_UNAVAILABLE` asked for a goniometer radius on 48 of 48
patterns of each final chain, and the agent never set one. TOPAS's `Rs` is
the secondary radius, which is probably the number that finding wants. Verify
the meaning before reading it in.

**The translation.** Take TOPAS's TCHZ Gaussian FWHM² as
U·tan²θ + V·tanθ + W + Z/cos²θ. Then Z/cos²θ = Z + Z·tan²θ, so Z folds
exactly into U + Z and W + Z, and rietx needs no new parameter. rietx's own
1/cos²θ Gaussian term is the per-phase sample size `P` (`gauss_size`,
`docs/manual/profiles.md` eq `prof-caglioti-g`), which is λ-scaled across
histograms (WP-1131). It is the wrong home for an instrument term.

For the Lorentzian, rietx's X is the 1/cosθ term and Y the tanθ term
(`help_for("instrument.profile.x")`). TOPAS appears to name them the other
way round, and the agent's translation swapped the letters to keep the
physics. **Every letter and unit here is to be measured against TOPAS's own
output, never adopted from its prose** (root CLAUDE.md, comparing against
another code).

**The seams.** `src/rietx/io/instrument_profile.py` holds the instrument-file
readers: GSAS-I `.prm` (`read_gsas_prm`) and GSAS-II `.instprm`. The TOPAS
`.inp` reader (`src/rietx/io/projects/topas.py`, `read_topas_inp`) builds a
`Structure` only. Its docstring says `to_structure` never builds an
`Instrument`, and the emission profile and geometry stay on `TopasModel`.
How to add a format, and what a reader may repair:
`src/rietx/io/CLAUDE.md`.

**Scope question.** A TOPAS profile arrives two ways. One is a
`TCHZ_Peak_Type(…)` macro call in an `.inp`. The other is a bare fragment of
named `prm` lines, which is what this session had. The fragment has no fixed
grammar, since the names are the user's. So the first cut is probably the
macro, with the fragment left to the caller and the help entries.

### The measurement and the two reviews (folded from Inherited, 2026-11-17)

- **The second review (2026-09-25)** read the same instrument file and made the
  same translation in one `help_for` call: Z folded into U and W, the file's
  1/cosθ Lorentzian term as rietx X, the tanθ one dropped as about zero, and
  `Rs` taken as the goniometer radius, after which
  `CAPILLARY_OFFSET_UNAVAILABLE` fired on 0 of 48 results against 48 of 48 in
  the first session. Both sessions zeroed the Gaussian by hand because the
  folded W + Z was negative, so **what TOPAS does with a negative Gaussian
  variance is still unmeasured**; the reader refuses it (Tasks, item 4).
- **The letters are measured** (issue #732, 2026-10-08): a black-box TOPAS 6
  run of our own `case_nacl_xray` written with `TCHZ_Peak_Type`, every value
  distinct and fixed, `iters 0`. By position the six value slots act as (U, V,
  W, Z, X, Y) in the formula's letters: Γ_G² += v1·tan²θ + v2·tanθ + v3 +
  v4/cos²θ, Γ_L += v5·tanθ + v6/cosθ, each factor 1. Rewritten as `pv_fwhm`/
  `pv_lor` equations under that reading, TOPAS reproduces its own TCHZ Y_calc
  to 2.5e-9 and 1.1e-7; the Technical Reference's printed signature
  `(u, uv, v, vv, w, wv, x, xv, y, yv, z, zv)` by position misses by 0.69 and
  0.091. TOPAS 6 refuses the ten-argument form. A reader maps by position,
  never by the file's names (`pkx` in some tutorial inputs, `pkz` in others).
  The run's inputs and outputs are this WP's fixtures
  (`tests/data/topas_tchz_nacl_xray_run1[01]*`, README rows); the report is in
  the maintainer-local planning tree.
- **#732's reader half is this WP; its writer half is WP-1911.** #815 writes
  the profile as `peak_type pv` with `pv_fwhm`/`pv_lor` equations, so this
  reader does not read back what rietx writes; it reads the macro, which is
  what users bring. Reading the writer's equations back is left to WP-1911's
  round trip.

### Inherited

- **2026-12-22, from [1933](1933-the-cif-module-beyond-the-structure-block.md) (PR #2499): a cell value
  absent from an `.inp`, the part that is Yue's.** Since 2026-12-28 `to_structure` names each value the file
  lacks and the space group leaves free (`TOPAS_CELL_VALUE_MISSING`), and builds what it always built: an edge as
  `a`, an angle as 90. Two questions are left, and `main` reads every file they concern.
  1. Refuse `P21/c` with no `be`, `Pmmm` with no `b` and `P-1` with no angles, as the CIF reader does
     (Yue's ruling of 2026-12-22, `docs/rulings.md`, given for a CIF)?
  2. Fill in 120 for `P63/mmc` with no `ga`? It is stored as 90 and refused at first use, naming the 120.

  What TOPAS does with a missing angle in a `str` is **inferred, and was not run**. Its Technical Reference lists `al`,
  `be` and `ga` as optional, and the v8 table of charge-flipping keywords gives "al = be = ga = 90".
  That the default also holds for a structure block is the inference.

## Non-goals

- Fundamental parameters beyond one radius (`Rp`, TOPAS's full axial model).
  FPA is fenced to v2.
- Writing TOPAS profiles out.

## Tasks

- [x] Measure the letters and units against TOPAS's own output. Archive
      file 8 in the private corpus map is a TCHZ `.inp`; cite it by number
      (WP-1450). Where the archive holds no TOPAS output, say so and measure
      against the published TCHZ definition instead.
      *Done 2026-11-17 against TOPAS 6's own output, a better bar than either:
      the #732 black-box runs of our own synthetic case (Context, the
      measurement), committed as fixtures with README rows. Archive file 8 was
      not needed: its own TOPAS output would measure the same slots on private
      numbers, and a synthetic input can be shipped.*
- [x] Verify what `Rs` means against the TOPAS Technical Reference, and read
      it into `goniometer_radius_mm` if it is that radius.
      *Done: the v6 TR (2015) names `Rs` the secondary radius (§ 2.11, p. 15;
      keyword `[Rp #] [Rs #]`, p. 139, default 217.5 mm) and divides a
      specimen displacement by it (`th2_offset = -2 Rad (c) Cos(Th) / Rs;`,
      p. 144), which is what `goniometer_radius_mm` does. Read from `Rs`,
      `Radius(r)` and `Radius(r, r)` into `TopasModel.secondary_radii`; one
      value is the radius, two different ones are refused by `to_instrument`.
      `Radius(a, b)` with a ≠ b is not read: its printed order is
      `(rp, rs)`, but the TCHZ macro's printed order proved wrong, and no run
      measures this one (`TopasModel.radius_unread`). The old reader took
      `Radius`'s first argument, which is `Rp` by the printed order.*
- [x] Help entries: each `instrument.profile.*` entry names its TOPAS and
      GSAS-II equivalent, and U and W say how a Z term folds into them.
      `tests/test_help.py` crosses the vocabulary both ways.
      *Done: the TCHZ slot by position and the GSAS-II letter with its unit
      factor (`instprm_factor`), pinned against `TCHZ_SLOT_TERMS` by
      `test_topas_tchz.py::test_each_profile_entry_names_its_topas_and_gsas2_equivalent`.*
- [x] Read `TCHZ_Peak_Type(…)` from an `.inp` into an `Instrument`, beside
      the GSAS readers or through `read_topas_inp`. Decide which, and write it
      here.
      *Decided: through `read_topas_inp`, which already parses the file's
      symbols, blocks and phases. It records every call on `TopasModel.tchz`
      (`TopasTCHZ`: args, six values by position, refine flags, owning phase)
      and judges nothing, so a structure import never fails on a profile;
      `rietx.io.projects.topas.to_instrument(model, instrument, *, phase=None,
      dataset=None, radius_mm=None, diagnostics=None)` maps and refuses, beside
      `to_structure`. The caller's `instrument`
      supplies the source and geometry kind (as `TopasModel.geometry` already
      advises); the five profile terms come back `vary=False`. Refused by
      name: no call, a call without twelve arguments, a slot that does not
      resolve, differing calls without `phase=`, W = v3 + v4 < 0 or X < 0
      (the GSAS-II reader's rule; TOPAS's behaviour is unmeasured), a
      Gaussian variance or a Lorentzian width negative below 2θ = 180°, two
      secondary radii, and (round 2) a file whose datasets or phases do not
      all state the profile or the radius, read with neither `dataset=` nor
      `phase=`. Reads the macro
      only: the writer's `pv_fwhm`/`pv_lor` equations stay WP-1911's.*
- [x] Tests: a synthetic `.inp` with a nonzero Z round-trips to the same
      Γ_G(θ) to 1e-12 across 5-150°. The Z fold is algebra, so this tolerance
      is exactness, not a measured spread.
      *Done: `tests/test_topas_tchz.py`. Γ_G and Γ_L to 1e-12 over 2901
      angles, Z dropped misses by > 1e-3; and against TOPAS's own Y_calc,
      runs 10 and 11 at 2.1e-3 and 2.5e-3 with the signature-order arm at
      0.41 and 0.087, and run 10's slots against run 11 missing.*
- [x] Skill: one line in `references/api.md`'s reader list, generated.
      *Done in `api-io.md`, where the readers moved: one sentence in the
      instrument-files row and `to_instrument`'s generated entry (+571 B).*

- [x] Read an equation as its own value, whatever number stands after `;:`, and
      apply `existing_prm` edits (issues #2608 and #2609).
      *Done 2026-12-24: every keyword that takes an equation, through the one
      grammar, with `TOPAS_VALUE_UNSETTLED` for what the reader cannot settle.*
- [x] Refuse a slot whose equation the reader cannot evaluate, followed by a
      bare `: 0`. Yue, 2026-12-24: "Topas: refuse. Let the user remove/refactor
      it themselves".
      *Done 2026-12-24: the refusal the slot already gave with nothing after the
      equation, naming the line, the equation and what stopped it.*
- [x] Never read a name inside an equation as a keyword.
      *Done 2026-12-24: keywords are located on a mask with every equation blank,
      and the value is read off the file's text at that offset.*
- [x] Refuse every value the file states, the model uses and the reader cannot
      read, in one error. Yue, 2026-12-26: "Use your best judgment based on
      anticipating what callers would need."
      *Done 2026-12-26: occupancy, B, coordinate, scale and cell, whatever the
      form. A wavelength line warns and never refuses without a `: 0`.*
- [x] Read a number written with a point and no digit before its exponent.
      `scale 1.e-3` read as 1.0 with no word, since `_NUM` stopped at the 1.
      *Done 2026-12-26: in every place a number stands, the time-of-flight
      reader's own copy of the pattern included.*

## Acceptance

A TCHZ `.inp` reads to an `Instrument` whose Γ_G and Γ_L match the bar task
1 established: TOPAS's own output where the archive holds one, the published
definition otherwise. The WP says which bar was used.

```sh
.venv/bin/python -m pytest tests/test_help.py tests/test_projects_topas.py tests/test_topas_tchz.py -q
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- Thompson, P., Cox, D. E. & Hastings, J. B. (1987). *J. Appl. Cryst.*
  **20**, 79.
- Coelho, A. A. TOPAS-Academic Technical Reference, `TCHZ_Peak_Type` and the
  goniometer radii.
- WP-1118 (the TOPAS reader), WP-1437 (the help formulas' audit), WP-1454
  (the diagnostic flood that hid the radius finding).

## Handover log

- **2026-12-28** — A TOPAS structure that leaves out a cell angle or length used to read with no message. A monoclinic
  phase with no `be` became one with β = 90°, and a fit started there can stop at a wrong cell. The build now names
  each missing value and what stands in its place. It builds the same cell as before, so no fitted number moves. PR #2673,
  shared with WP-1933 (ghostshift runner).
  - *Done.* `topas._cell_values_missing`, called by `to_structure`, raises one `TOPAS_CELL_VALUE_MISSING` per phase. It asks
    `symmetry.free_cell_names` for the phase's own setting. So `P 1 1 21/b` is asked for `ga`, and a cubic block
    with `a` alone is silent. A time-of-flight build and a magnetic phase go through the same call.
  - *Settled by Claude* under `docs/rulings.md` (2026-12-22) and Rule 1, blind-checked: warn and keep the value. Alternatives,
    both Yue's: refuse the file, or fill in 120. They stay in `### Inherited`, with what is known of TOPAS.
  - *Measured* (Windows 11, Python 3.12, `[dev]`): 15 of 24 `.inp` files (`tests/data` and
    public tutorials) build, each to the same model before and after, and none sets it off.
  - *Who sees it.* A caller who passes `diagnostics=` to `to_structure`. Without it the build says nothing. The GUI
    opens no `.inp`.
  - *Siblings.* The GSAS, GSAS-II, Jana and recipe readers refuse a missing cell. A `.pcr` states all six.
  - *Next.* Yue's two answers. Then the WP closes, with issue #1650 for what is left to measure.
- **2026-12-26 (second session)** — A number in a TOPAS input file may be written `1.e-3`, with nothing between the
  point and the exponent. rietx read it as 1.0 and gave no message, so a scale, a cell or an occupancy
  could arrive a thousand times too large. It now reads as 0.001 wherever a number can stand. Two public tutorial
  files do write numbers this way. They do so only for a limit rietx does not take, so no value read from a
  real file has changed. PR #2652.
  - *The cause.* `topas._NUM` wanted a digit after the point and stopped at the 1. More than the exponent
    was lost. `` 5.` `` lost the refine flag its backtick states. `min 3. max 5.` lost its `max`.
    `LP_Factor(26.)` was not read. `ADPs { 0. … }` was refused. A `bkg` list ended at its first such number.
  - *Siblings fixed.* `topas_tof._keyword_values` held its own copy of the pattern. `_stated_ends` held a
    correct one. Both now use `_NUM`. `_EQUATION_NAME` took the `e` of `1.e-3` for a parameter called `e`,
    so the equation counted as a reference to it. The `existing_prm` substitution and `_refined_in` had
    patterns of their own with that fault, and now use `_EQUATION_NAME`.
  - *Siblings checked and sound*, each run on the same spellings: `_HASH_TOKEN`, `_Eq._TOKEN`, Jana's
    `_NUMBER`, the peak-list gate, `_FORTRAN_F`, the GSAS `BANK` record and `.EXP` fields, FullProf's χ²
    and R_Bragg comments, the pdCIF esd pattern, and the `lambda =` gate of `fullprof_ins8`.
  - *Left: `formats/dif.py`'s `_HKL_ROW`.* It decides that a `.dif` file is a peak list, and it wants a digit
    after the point. A list whose every number ends at its point (`20. 100. 4. 1 0 0`) is not refused. It
    opens as a scan, with `PATTERN_COLUMNS_IGNORED`. It misreads no number, and refusing a file main reads is
    Yue's (`docs/rulings.md` § Triggers, 2026-12-22). No such file is in `tests/data`.
  - *Left: `2k` in an equation.* Its value is right. The name `k` is not seen by `_resolve`'s `refs`, so a tie
    or a doubt that rests on it is not reported. Main does the same, and `2 k` is seen.
  - *The TCHZ test.* `=0.004;: 5.e-3` stood for a slot that is not read whole, and said nothing about TOPAS.
    The slot now reads 0.004, and the case holds `=0.004;: n`.
  - *How TOPAS reads it* was not run here. The two Durham files limit a scale with `min 1e-14 max 1.e+14`, and 1e14 is
    the plain reading of that. The reader already read the spelling so inside an equation.
  - *Real files.* 540 files under `tests/data`, `examples`, `docs` and `src/rietx/data` went through the
    project and pattern readers before and after, and every result is the same. So is every value in 32 local
    files, the public Durham tutorials among them. One of those writes its occupancies `1.`, which read as 1 before too.
  - *Review.* A fresh agent read the diff, in place of `/code-review`. It found one regression, a refined `k`
    lost from `2k` in a time-of-flight law, and two false sentences in the release note. All three are fixed.
    It found no slow backtracking and no keyword taken by the wider pattern. No heuristic was added, so no
    generality judge ran.
  - *Mutations.* The old `_NUM` fails 68 of the new cases, the old `_EQUATION_NAME` 3, an exponent with no
    digits 2, and the old time-of-flight reader 1.
  - *Measured* (Windows 11, `[dev]` venv, this branch on main `da5ee9035`). The fast selection with `-n 4`: 25165 passed,
    647 skipped, 35 xfailed. The TOPAS reader files with their slow rows: 3100 passed, 1 xfailed. Main was
    not run for a baseline. The added tests cost 3 s in all. `tests.reader_output` exits 0.
  - *Next.* The absent cell line in `### Inherited` is Yue's, and alone keeps this file open.

- **2026-12-26** — A TOPAS input file can state a number in a form rietx cannot read, such as a
  macro of the user's own. rietx put its default in that place with a warning or with no word. An
  occupancy of 1 for a stated 0.5 changes B and the weight fractions, and nothing in the result
  shows it. Such a file is now refused. One error lists every value to change, with its line, what
  stopped it and what to type, so a person or an agent mends the file once. The cost is that a file
  which opened with a wrong default now needs an edit first. No real file on this machine that opened
  before is refused. PR #2631.
  - *The ruling.* Yue, 2026-12-26, asked which values to refuse: "Use your best judgment based on
    anticipating what callers would need." It is in `docs/rulings.md` § Delegations. The five items of
    2026-12-24 that waited in `### Inherited` are settled by Claude under it, and are gone from there.
  - *Refused at the read* (`_refuse_unreadable`): occupancy, B with `ADPs` and `u_ij`, coordinate, moment,
    scale and cell, stated as an equation the reader cannot evaluate, a macro call, a name alone, or an
    equation with no `;`. Also a macro the file defines that states one of these, a `site` or a whole
    `str`, where the block states none (`_macro_cards`). *Refused by `to_structure`:* a skipped `str`
    block with a cell in any form.
  - *Said and read on:* `la` and `lo` with no `: 0`. `TopasModel.wavelength` is None where it depends on
    the unread one. No code in `src/` reads that field, so nothing else had to change. A
    `weight_percent`, a cell limit, and an occupancy that may or may not be stated (`occ Ni n` with `n`
    declared nowhere, `occ Ni q 0.5` under `prm q`) are said too.
  - *Settled by Claude under the delegation, checked blind by a decision-check agent.* The scale refuses
    at the read as a cell does. It is a starting value, but it is also the weight fraction before a
    fit, and main already refused one whose equation did not evaluate. `la` with a `: 0` still
    refuses, by Yue's words of 2026-12-24, though a line without one now warns. The error explains 20 values
    in full and the first of every other kind, then gives line numbers. The checker agreed on every call and
    found gaps in the first version: a named value before a macro, a macro that states a whole card,
    `occ Ni @ beq 0.4` read as both numbers, and three sentences that led to a wrong edit. All are fixed.
  - *Generality* (the generality-review agent, before the fixes named here). `TOPAS_VALUE_UNSETTLED`: weak, `responds` named no
    wavelength. *Answer:* it does now. Its `.suggestion`: weak, wrong for an occupancy. *Answer:* those
    carry their own. The refusal set and `_macro_cards`: weak, a moment and a skipped block's cell inside a macro
    were lost. *Answer:* both refuse. `_occupancy_stated`: weak, `occ Ni q @ 0.5` and `q = 0.5;` had no
    word. *Answer:* they have. `_reference_wavelength` and the 20: hold. The rows were not judged again.
  - *Review.* A fresh agent read the diff and probed it, in place of `/code-review`. It reported eleven
    findings, each reproduced. Nine are fixed with tests. The worst were in this session's own code: a file with its
    own `macro Cubic`, and a macro that opens another block, were refused. Declined: `occ Ni @ num_posns 4`
    reads 4, since a flag is followed by a value (settled in #2630). Left: `scale 1.e-3`, the open task.
    Its random edits of small files raised only `TopasInpError`, on the final code too (16 784 files).
  - *Not generalised.* `to_instrument` and the time-of-flight readers still name the first value only.
    The sites of a skipped block are read once it is named. Directives and loops refuse on their own. An `la`
    or `lo` inside a macro is not looked for. A chain of about 1000 macros or parameters, each naming the
    next, ends in a `RecursionError`.
  - *Real files.* 19 `.inp` files were read before and after: 8 in `tests/data` and 11 public Durham
    tutorials on this disk. One was refused before and still is. It places every atom through macros of its own, and its
    error now lists 222 values in about 6 kB.
  - *Measured* (Windows 11, `[dev]` venv, this branch with main `e007a73ce` merged in, which holds #2630).
    The fast selection: 25017 passed, 647 skipped, 35 xfailed. Main was not run for a baseline. The
    TOPAS, project-reader, pattern-reader, recipe, export and GUI-import files with slow rows: 3818
    passed, 4 xfailed. Main `764ec53f3` (#2627, rigid bodies) was merged after both, and neither was
    run again. On that tree the help, skill, audit, silence, manual and docs files: 676 passed, 1 skipped.
    `tests.reader_output` exits 0. The time the added tests take was not measured. Main `d5fe6adc6`
    (#2625, the GUI's phase header) was merged last, and only the docs and TOPAS tests ran after it.
  - *Next.* The `1.e-3` task. Yue's item in `### Inherited`, an absent cell line, decides whether this file
    can close. The shift lead starts the nightly on this branch after it is synced.

- **2026-12-24 (fourth session)** — A TOPAS input file can name its parameters as it likes, and
  rietx took some of those names for keywords. An occupancy written `= q;`, with `q` declared as
  0.5, read as a full site in silence, because `q` is also a word TOPAS uses inside a site. Such a
  name is now read as the parameter it is, in every place an equation can stand. Two more silent
  readings, a wavelength line and the cell of a block rietx skips, are Yue's to rule on, and their
  refusals wait in a draft. No real TOPAS file was read for this, because the private corpus is not on
  this machine. PR #2630, and the draft PR #2631 on top of it.
  - *Before and after.* `occ Ni = q;` with `prm q 0.5` read 1.0 and reads 0.5. The same held for `s`, `g`, `co`
    and every keyword name in the reader's lists, tried in seven slots. Other forms of the fault:
    `x = y -0.05;` set `y`, `beq = mlx 2;` added a moment, `prm scale 7` was read as a scale, and
    `space_group "P c a 21"` declared a parameter `a`.
  - *The cause.* Each scan looked for its keyword in the text, equations included. `_outside_equations`
    blanks strings, names and equation bodies offset for offset, and `_masked` adds macro arguments,
    declarations and words that are names by their place. `_read` finds the keyword on the mask and
    reads the value from the text. `Get` no longer needs its own view. The time-of-flight reader uses
    the same masks, and its rules are unchanged.
  - *Siblings fixed.* An equation over several lines is read (TOPAS takes a newline as a space); an
    occupancy read 1.0 there. `occ Ni` above a line `scale 0.02` took 0.02. `occ Ni @ q 0.5` read 1.0. `occ Ni beq
    0.4` declared a parameter `beq`. A cell edge's `min` and `max` are evaluated (`= 0.5*6;` read 0.5) and
    belong to the edge they follow. An equation with its `;` missing hides no card below it.
  - *Siblings said, in `TOPAS_VALUE_UNSETTLED`.* A `weight_percent` or a cell limit whose equation does
    not evaluate, a wavelength line with no value, a scale or an occupancy that holds no number, and
    `occ Ni q 0.5` where `q` is a declared parameter.
  - *A file main reads that now refuses.* The existing refusal of an occupancy, B, coordinate or scale
    now sees two spellings it missed: an equation broken over lines or naming a keyword-like
    parameter, where it cannot be evaluated; and an equation over a name nothing declares, which main
    bound by mistake to a word in another equation or in a space group.
  - *Left.* The five for Yue in `### Inherited`. `LP_Factor(!lp, 26.4)` reads as none, and
    `scale="rietx"` then refuses saying the file states neither. A limit over `Val` alone is read as no
    limit without a word, since TOPAS recalculates it each iteration (`docs/practice.md`). A scope per
    phase for `local`.
  - *Settled by Claude, checked blind by a decision-check agent; the picks agreed.* `weight_percent` and an unreadable cell limit
    warn, since no pattern is computed from them. A line break in an equation is a space.
    The agent also picked refusing the five in `### Inherited`, and named the written rule that sends
    them to Yue. The shift lead had asked for the first two under the ruling, and withdrew that on this
    evidence.
  - *Generality* (the generality-review agent's verdicts, before the fixes below).
    `TOPAS_VALUE_UNSETTLED`: weak, on wording that did not fit the new causes; the case for warning
    much the stronger, since these values were read in silence. Its `.suggestion`: weak, the row and help
    said "equation or name" where the code said macro too. *Answer:* reworded, `grounds` names the
    macro and the missing `;`, and a lost limit's `where` ends in `.min` or `.max`. The two refusals: weak, outside
    the ruling's words. *Answer:* split off. Ending an unterminated equation at the next card: weak, since `b @ 4.1`
    and `la`, `lo`, `bkg` and `Rs` were not seen as cards. *Answer:* they are now. The occupancy test: holds, with a false
    alarm on `A1(…)` and a silent `occ Ni q 0.5`. *Answer:* both fixed. `Val`: weak, since the number TOPAS wrote after such a limit became a
    fixed limit, and `Max(3.8, Val - 0.1)` lost its 3.8 in silence. *Answer:* the written number is not
    used, and the second is said. The rows were not judged again.
  - *Review.* `/code-review high --fix` reported seven defects, all in this branch's own code. Six were
    fixed there with tests: an edge took the limits of a `prm` after it; a card on the line of an
    unquoted name was lost; the same on a time-of-flight bank after a quoted name; two forms of `max`
    were lost behind a `min`; and one warning named one phase of two. The seventh, the missing `;`,
    was fixed after it.
  - *Measured* (Windows 11, `[dev]` venv, another session's tests running at times). The fast
    selection on PR #2630's tree before main `c6972defa` was merged (#2614, a CIF change): 23914
    passed, 643 skipped, 44 xfailed. Main was not run for a baseline. The TOPAS, project-reader, pattern-reader, recipe and
    export files with slow rows, on the merged tree: 3222 passed, 1 skipped, 4 xfailed; on the draft's tree before that merge,
    3226 passed, 1 skipped, 4 xfailed. The help, skill, audit, silence, manual and docs files before the merge: 673
    passed, 1 skipped. `tests.reader_output` exits 0 on both. The 12 added tests took 28 s in the
    loaded fast run, 20 s of it in the seven cases that try every keyword name in every slot. They
    are not `slow`, since they are what stops this fault coming back.
  - *Next.* Yue's items in `### Inherited`; his answer on (a) and (b) either readies the draft or closes
    it. Then Mike's two from the entry below. The shift lead starts the nightly on this branch after it
    is synced.

- **2026-12-24 (third session)** — A TOPAS input file can hold an equation rietx cannot work out,
  followed by `: 0`. The 0 asks TOPAS to write the value there after a run, so it is no value. rietx
  read it as 0 and warned. An occupancy or a cell edge of 0 is another model, so the file is now
  refused, and the message quotes the line and the equation, names what stopped it, and says to write
  the value in or remove the equation. The cost is that a file which read before, and was never run
  in TOPAS, now has to be run first. No real TOPAS file was read for this, because the private corpus
  is not on this machine. PR #2624.
  - *The ruling.* Yue, 2026-12-24: "Topas: refuse. Let the user remove/refactor it themselves". It
    answers the question the entry below left, about this WP's own slot, so it stays here and not in
    `docs/rulings.md`.
  - *Done.* `_read_tail` takes an unanswered `: 0` as nothing written, so each slot gives the refusal
    it already had, with one new sentence about the 0. Refused at the read (`TopasInpError`):
    occupancy, B, coordinates, Uij and `ADPs`, moments, cell keys and cell macros, scale, and the
    wavelength lines `la` and `lo`. Refused at `to_instrument`: the TCHZ slots and `Rs`. Refused at
    `to_tof_refinement`: the time-of-flight calibration, shape macros, widths and `scale_pks`. A `: 0`
    on a parameter counts where a slot uses the parameter, at any depth, and nowhere else.
    `_why_unresolved` is the one place that says why: the function, the undeclared name, the cycle,
    or the declaration that stopped it. An equation the reader evaluates still wins over the 0.
  - *Left as main has it.* A nonzero number after an equation the reader cannot evaluate stands, and
    it stands without a warning, as #2618 settled. TOPAS's `0.00000` is a result and stands. A `local`
    with several values, one of them an unanswered `: 0`, reads the first value with the warning.
    `existing_prm w = If(…);` leaves `w` at its earlier value with the warning, `: 0` or not.
  - *Settled by Claude, checked blind by a decision-check agent (2026-12-24).* `la` and `lo` refuse,
    since the wavelength moves every d-spacing. `weight_percent` does not: no rietx model is built from
    it, so it reads as absent with `TOPAS_VALUE_UNSETTLED`. The author had refused it and took the
    checker's pick, on the ruling's own scope. A `str` block that is skipped keeps an edge
    with an unanswered `: 0` in its list of cell keys, so `to_structure` still refuses to drop it; the
    two picks agreed.
  - *Generality* (the generality-review agent's verdicts, on the tree before the last wording).
    `TOPAS_VALUE_UNSETTLED`: weak on wording, the warning itself sound, because `grounds` had dropped
    "no evaluator for the equation", which an `existing_prm` still meets. *Answer:* restored, and the
    row names the three causes. `TOPAS_VALUE_UNSETTLED.suggestion`: weak, since "the equation" had
    lost its referent. *Answer:* it now says the equation of each value named in `where`, and that the
    number replaces the equation or the name. Outside the table, refusing the bare `: 0`: holds. It
    notes that a hand-typed `0.0` counts as a request too. The rows were not judged again.
  - *Review.* `/code-review high --fix` found five defects, each reproduced and fixed with a test. A
    time-of-flight dataset answered its own `: 0` with another dataset's number. `la`, `lo` and a
    skipped block's edge were read as absent where the `: 0` sat on a parameter they name. A dataset's
    own `D_spacing` equation was warned about for another dataset's value. The reason for a refusal
    was found by walking every path through the declarations, so 20 parameters each naming the next
    twice took 18 s at the read. It is 0.03 s now. The pass also refused a dataset whose own
    equation has nothing after it; that is not in the ruling, so main's behaviour is back (below).
  - *Measured* (Windows 11, `[dev]` venv), on this branch with main `0368d95d2` merged in. The
    fast selection: 23791 passed, 634 skipped, 44 xfailed. Main was not run for a baseline, so the
    difference is not split between this branch and main. The TOPAS, project-reader, pattern-reader,
    recipe and export files with slow rows: 2972 passed, 1 skipped, 4 xfailed. The help, skill, audit,
    silence, manual and docs files: 673 passed, 1 skipped. The 13 added tests (65 cases) took 1.6 s in
    total. `tests.reader_output` exits 0. The nightly
    was not started on the branch: the shift lead starts it after the branch is synced.
  - *For the maintainer.* Each is main's behaviour, silent, and outside the ruling. (1) The ruling
    assumed every slot refuses without the `: 0`. `la`, `lo` and `weight_percent` do not: `lo = If(…);`
    reads as no wavelength, and an unread `la` on the stronger of two lines gives the other line's
    wavelength as the reference. (2) `occ Ni = q;` reads as an occupancy of 1.0 where `q` is a declared
    parameter equal to 0.5. `_site_occupancies` ends an occupancy at the next site keyword, `q`, `s`,
    `g` and `co` are keywords, and the equation is not exempt. (3) A skipped block whose edge is an
    unread equation with nothing after it is dropped without a word where the block has no sites, so
    weight fractions are over the phases left. Claude recommends refusing (1) and (3), and reading
    (2) as its equation.
  - *For Mike.* `start_X = q;` where `q` is an unanswered `: 0` reads as not known, with no message.
    Claude recommends keeping that. A dataset whose own `local q = If(…);` has nothing after it is
    read with another dataset's `q`; with a `: 0` it is now refused, and the two should agree.
  - *Next.* The three items above, then Mike's two and the one from the entry below. The absent cell
    line in `### Inherited` is Yue's and still holds the file open.

- **2026-12-24 (second session)** — A TOPAS input file now reads with the values TOPAS itself would
  use in two cases where rietx took another number in silence. An occupancy written
  `= 1-0.25;: 0` read as 0 and now reads as 0.75. A parameter changed by an `existing_prm` line read
  at its value before the change and now reads after it. Where the reader cannot work a value out,
  a warning names the value and quotes the line. No real TOPAS file was read for this, because the
  private corpus is not on this machine. Issues #2608 and #2609, both by mustachefeeling, PR #2618.
  - *What TOPAS does.* Technical Reference version 9. § 2.9: a `: 0` after an equation asks for its
    value, and TOPAS replaces the 0 after the run, so the number is output. § 2.10: equations are not
    evaluated in file order. § 2.11: `existing_prm` edits are, with `=`, `+=`, `-=`, `*=`, `/=` and
    `^=`. § 2.7: a `local` belongs to its dataset or phase. The reference's own worked examples are
    tests (`prm a2 = 2 a1;` gives 6, and the three edits of § 2.11 give 6).
  - *Done.* The equation wins for every keyword read through `_read_tail`: occupancy, B, coordinates,
    Uij, moments, cell keys and cell macros, scale, weight percent, wavelength lines, `Rs`, the TCHZ
    slots, `prm` and `local`, and the time-of-flight pairs and laws. The written number stands where
    the equation does not evaluate, or names a parameter whose value the reader cannot settle.
    `_arith` is gone: equations go through the time-of-flight reader's evaluator, so `^`, `2 a`,
    `Sqrt` and the like read too. An edge behind a written number keeps its equation, so its refine
    flag and its tie arrive, and both were lost before. `TOPAS_VALUE_UNSETTLED` is the new warning.
    `test_a_free_moment_is_read_back` was a strict xfail waiting for equations and now passes.
  - *An edit is left out, with the warning,* inside a loop, a condition or a macro body, where it
    names a parameter edited further down, where the parameter has several values or is not declared
    by `prm` or `local`, and where its equation does not evaluate. All of that parameter's edits are
    then left out, since a part of them gives a value the file never holds.
  - *Not generalised.* A scope per phase for `local`, which is the real fix behind the warning.
    `min` and `max` written as equations (`min = 0.5*6;` reads 0.5). The `mod_x 2 @ 0.001 = …;`
    form. Edits in a loop's body, though the reader expands `for xdds` elsewhere.
  - *Measured* (Windows 11, `[dev]` venv). The fast selection, on this branch with main
    `2b8bb31a3` merged in: 23401 passed, 633 skipped, 44 xfailed. Main `3d8f381bc` was merged after
    it (#2611 touches the TOPAS writer), and the fast selection was not run again. On that tree the
    TOPAS, project-reader, pattern-reader, recipe, export, silence and audit files with slow rows
    give 3581 passed, 1 skipped, 4 xfailed. The help, skill, manual and docs files give 529 passed, 1 skipped.
    The 23 added tests took 2.9 s in total. A synthetic file of 3000 equations and 1500 sites reads
    in 1.5 s, and in 2.9 s on main. `tests.reader_output` exits 0. The nightly was not started on the
    branch: the shift lead starts it after the branch is synced.
  - *Settled by Claude, checked blind by a decision-check agent (2026-12-24).* The equation wins with
    no warning when the two numbers differ, on § 2.9; this reverses the earlier Claude call that the
    written number wins. A written result under an equation the reader cannot evaluate is used without
    a word. A `local` with several values takes TOPAS's written number, else the first value with
    the warning. An edit that cannot be followed takes all of its parameter's edits out. A new code
    and not `TOPAS_FEATURES_NOT_IMPORTED`, whose help says the numbers are unaffected; its name went
    in on the same check. The two picks agreed on all five.
  - *Generality* (the generality-review agent's verdicts). `TOPAS_VALUE_UNSETTLED`: weak. Its row
    had no `responds`, its grounds contradicted its kind, and a stale number under an equation the
    reader cannot evaluate is silent. *Answer:* the first two are fixed; the third stays, since
    every such file would warn and staleness cannot be seen. `TOPAS_VALUE_UNSETTLED.suggestion`:
    weak, since a TOPAS run also settles it and a typed number drops the tie. *Answer:* it now says
    both. Outside the table: the edits in file order hold. An equation over names holds, and one
    that evaluates to a constant it could not tell (below). Reading an unanswerable `: 0` as 0
    fails, which is the maintainer's question. The first of several values is weak, for want of a
    scope per phase. *Answer:* warned, and listed above.
  - *Review.* `/code-review high --fix` found eleven defects, each reproduced on a synthetic file, and all are
    fixed with tests. The ones to remember: an edit through a macro was dropped without a word; a
    name before a parenthesis (`edge (1 + 0.3)`) was taken for a function and lost its flag; the cell
    scan blanked `Sqrt(2)` out of `a = Sqrt(2) ap;`; and a time-of-flight dataset evaluated its own
    equations without the file's parameters. An edge like that last cell one has its value and its
    flag, and `derive_ties` lists it as skipped, not affine.
  - *For the maintainer.* A slot whose equation the reader cannot evaluate, with a bare `: 0` after
    it, is read as 0 with the warning. The 0 is a placeholder and no value. The same equation with
    nothing after it is already refused. Refusing the first too would be consistent, and it refuses
    a file main reads today, so it is his. Both checkers would refuse it when the structure is built.
    *Answered 2026-12-24: refuse (the entry above).*
  - *For Mike.* `prm a = 3;` is a refined parameter (§ 2.10). What does TOPAS write after
    `prm a = 3;: 0` when it refines, the 3 or the refined value? If the refined value, does the next
    run start from it? The reader takes 3.
  - *Next.* The two questions above. Then a scope per phase for `local`, if real files show it
    matters. The absent cell line in `### Inherited` still holds the file open.

- **2026-12-24** — A TOPAS input file that states its instrument profile as a `TCHZ_Peak_Type` call
  now reads into rietx with no hand translation. Michael Gaultois's PR #1646 merged on 2026-12-24
  through #2598. Entry from that merge round, docs only (PR #2600). Every task here is done, and
  the file stays open for one item that is not about the profile.
  - *Answered since the entries below.* What TOPAS does with a negative Gaussian variance is
    measured: it takes the absolute value. Mike compared three zero-cycle TOPAS 6 runs. With the
    absolute value the pattern comes back to 0.05 to 0.3 % of the peak area, and with the variance
    held at zero it misses by 24 to 72 %. rietx's profile has no such term, so the reader goes on
    refusing the file, and the message now says why. A slot written as an equation
    (`=pku_ref;`) now reads.
  - *What keeps it open.* The `### Inherited` note of 2026-12-22: a cell line absent from an `.inp`
    is filled in without a word. It needs TOPAS's own behaviour checked, then the maintainer's
    word on whether such a file is refused.
  - *Left in issue #1650.* What to do about files whose variance goes negative, 46 of the 61
    different profiles Mike holds; the order of `Radius(a, b)`, with a run where `Rs` differs from
    `Rp`; and building the source from the file.
  - *Next.* Check what TOPAS does with an absent cell line. Then close this file.

- **2026-12-22 (review round 2 of PR #1646)** — answers the maintainer's second review at `106657f51`. A file read with neither `dataset=` nor `phase=` is refused where only some datasets or phases state the profile (a dataset or a phase beside one that states a `TCHZ_Peak_Type`) or the radius (a dataset stating `Rs` beside one that does not), naming what states it and which keyword chooses. A Gaussian variance U·tan²θ + V·tanθ + W that goes negative below 2θ = 180° is refused, with the angle where it turns negative, as the Lorentzian width is (a coefficient under a part in 1e9 of the largest counts as zero). `TOPAS_PROFILE_ADJUSTED` ends at "The value is held (vary=False).", and its skill row and audit evidence state the bounds moved (W's and X's min to the value, any other to the value ± (|value| + 1)). `TopasModel.goniometer_radius_mm`'s changed meaning has its own release fragment, the milestone entry moved from v1.13 to v1.15, and the task notes above follow `radius_unread` and the final signature. The `TOPAS_PROFILE_ADJUSTED` row was judged by `generality-review` at tier 1: holds, on the stated bounds and the grounds the maintainer gave. *Not done, the maintainer's follow-ups:* a TOPAS 6 run with `Rs` different from `Rp` and a stated displacement (settles the `Rs` hypothesis and `Radius(a, b)`'s order), and a `coverage.py` stance for `Radius` and `Rs`.

- **2026-12-07 (review round 1 of PR #1646)** — answers the maintainer's review at `c1ab30b3f`. The `Rs` reading (the secondary radius, from the Technical Reference's text) is tagged a hypothesis in the skill row, the manual and the field's comment: both TOPAS runs state `Rp` and `Rs` equal, and no run has them differ, so the oracle cannot tell the radii apart. `Rs` with no readable value is refused as an unresolved `Radius(…)` is (`radius_unread` holds `("Rs",)`). The peak-profile stance row names the split (`to_instrument` reads a TCHZ call, `to_structure` still reports it). `tchz_widths` and `to_instrument` cite Thompson, Cox & Hastings (1987), J. Appl. Cryst. 20, 79-83 (Crossref-checked). The manual's reader page no longer says `to_instrument` has nothing to report: it names the W clamp and the box widening. *Not done:* a `diagnostics=` channel on `to_instrument` (or a refusal in place of the two adjustments) and stance rows for `Radius` and `Rs`, which are design calls for the maintainer; a TOPAS run with `Rs` different from `Rp`.

- **2026-11-17** — closed at round 0 (reopened 2026-12-22, above). A TOPAS input that states its instrument profile
  as one `TCHZ_Peak_Type(…)` call now reads into an `Instrument` with no hand
  translation: the six values map by the position TOPAS 6 actually computes,
  the Z/cos²θ term folds exactly into U and W, and the secondary radius `Rs`
  becomes the goniometer radius. Two agent sessions spent their effort on
  that translation, and the printed macro signature, which a careful reader
  would have trusted, is wrong by position; the reader follows TOPAS's own
  output instead. What TOPAS does with a negative Gaussian variance, which both
  sessions hit, is still unmeasured, so that profile is refused rather than
  clamped.

  *Done* (ghostshift runner, PR #1646): fixtures 37bf551ee (two black-box TOPAS
  6 runs from #732, inputs and zero-cycle Y_calc with sha256 and README rows);
  reader, help and manual 68dcc6645; skill index 5820eaf5d; review fixes
  f6ad0af01. `read_topas_inp` records every call (`TopasModel.tchz`,
  `TopasTCHZ`) and every secondary radius (`secondary_radii`,
  `radius_unread`) and judges nothing; `topas.to_instrument(model, instrument,
  *, phase=None)` maps and refuses. The caller's instrument supplies the
  source and geometry kind. `goniometer_radius_mm` changed meaning: it was
  `Radius(…)`'s first argument, which is `Rp` by the printed order, and is now
  the one positive secondary radius the file states (`Rs`, `Radius(r)`,
  `Radius(r, r)`). A file with only `Rp 217.5 Rs 217.5` now reads 217.5 where
  it read `None`.
  lanes: keep fixtures ~6 · keep reader ~25 · keep help ~4 · keep tests ~10 ·
  keep skill ~4 (no lane dispatched; context under 150K at each start).
  *Review*: a read-only subagent in the worktree (in place of `/code-review`,
  which a runner may not run) found seven problems, all fixed in f6ad0af01
  with eleven new cases, each failing on the previous reader: an `Rs` inside
  an equation read as a radius (`/Rs -0.002;` gave −0.002); `Rs` before a line
  break missed; a non-positive radius accepted; a `Radius(…)` call with an
  equation or `200.` silently dropped; a caller's narrower box widened below
  the W and X floors; a call in an `hkl_Is`/`xo_Is` phase treated as dataset
  level, so `phase=` could not select it; a non-finite slot accepted. Nothing
  declined. No audit row moved at that point (`tests.audit_delta`), no heuristic added,
  so no generality judge; round 1 added the `TOPAS_PROFILE_ADJUSTED` row.
  *Measured* (`[dev]` venv, darwin/arm64 unless said): rietx `predict()`
  against TOPAS's own Y_calc 2.1e-3 (run 10) and 2.5e-3 (run 11), the case's
  floor; the printed signature's order 0.41 and 0.087 (largest |ΔY| over the
  largest Y of that reading); run 10's slots against run 11 missing; Γ_G and
  Γ_L by the TCHZ formula and by rietx's laws equal to 1e-12 over 5-150°, Z
  dropped > 1e-3. `tests/test_topas_tchz.py`: 29 passed, 3.9 s. The workstation (Linux
  x86_64, the workstation's rietx-py312 venv with the tree on PYTHONPATH),
  f6ad0af01, before the manual fix: canary gs1455c (the touched files + audit_table, help, skill,
  docs_consistency, manual_api, `-n 4`) 1042 passed in 36 s, 435 MB, 230 % on
  4 cores; fast gs1455f `1 failed, 14879 passed, 280 skipped, 32 xfailed in 663.33s` (5.6 GB, 744 % on 8 cores; a
  co-tenant on a loaded workstation). The one failure was mine: bold in the new manual
  section, which `test_manual.py::test_the_manual_keeps_its_register` forbids, fixed in 553007390
  (`tests/test_manual.py` then 65 passed on the Mac). No base run was made for a count
  delta; the new file adds 29 tests. Vale (the CI step, whole manual) 0
  errors; `tests.reader_output` exit 0, unchanged; ruff clean.
  *Gotchas*: TOPAS names the tanθ Lorentzian term X and the 1/cosθ one Y, the
  reverse of rietx's letters; the help entries now say which slot is which.
  The names in a TCHZ call are user labels (`pkx`/`pkz` for the fourth pair).
  Next: issue #1650 holds the three measurements left (a negative Gaussian
  variance, `Radius(a, b)`'s order, building the source from the file);
  reading back the writer's `pv_fwhm`/`pv_lor` equations went to WP-1911's
  Inherited.

- **2026-09-24** — created from the review of an agent session on a private
  series. The readers and the absent TCHZ handling were checked against the
  tree at `2d42303a`. The Z fold is algebra; the TOPAS letters and `Rs` are
  unverified. Next: measure the letters.
