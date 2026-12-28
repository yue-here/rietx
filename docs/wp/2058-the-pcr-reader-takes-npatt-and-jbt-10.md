# WP-2058 — the FullProf `.pcr` reader takes three control flags, `Jbt ±10` and `NPATT`

Milestone: unscheduled · Status: 🔄 2026-12-25 — F1, F2, F3a merged; `More`, `Str = 1`, `to_instrument` and the joint build on branch `pcr-build-1225`; the FullProf comparison open
Track: Coming from another code
Depends on: — (#193 for TOF patterns, fenced)
Priority: P3 2026-10-26 — a reader with a workaround (rebuild the model by hand); none of FullProf's 94 example `.pcr` files reads today, and a contributor's dataset needs F2 and F3

## Goal

A FullProf `.pcr` with `Nor = 1`, `Dum ≠ 0` or `Nre > 0` reads, a `Jbt = ±10`
nuclear + magnetic phase reads onto the phase's moments, and a constant-wavelength
`NPATT` file reads to `(structure, instruments, sharing, weights)` ready for
`refine_multi`. Every other value still refuses by name.

## Context

**The proposal (issue #1066, mustachefeeling, 2026-10-20).** Three chunks,
each one PR, each mapping the FullProf manual's definition (Rodríguez-Carvajal,
*An Introduction to the Program FullProf 2000*, July 2001; page numbers below
are the PDF's, as the issue quotes them) onto machinery rietx already has.

- **F1, three single-pattern control flags.** `Nor = 1` (p. 70) is the
  modified March function P = G₂ + (1 − G₂)[(G₁ cos α)² + sin²α/G₁]^(−3/2)
  (eq. 3.32, p. 55), where G₂ is the untextured fraction. With G₂ = 0 it is
  March-Dollase with r = G₁; a non-zero G₂ is refused by name (rietx has no
  untextured-fraction term). The reader states G₁'s geometry note (p. 55: the
  reading of G₁ < 1 and > 1 is opposite in Debye-Scherrer and
  Bragg-Brentano) and does not flip it. `Dum` (p. 68) is a convergence
  control that adds no lines: read and recorded. `Nre` (p. 68) is a count of
  parameter-limit lines at the end of the file: read, and mapped as decided.
- **F2, `Jbt = ±10`** (p. 90): one phase with nuclear and magnetic parts,
  negative meaning spherical moment components. LINE 22's `Mag` comment and
  LINE 23a's magnetic matrices (pp. 95-96), LINE 25b atom lines (p. 105),
  built through WP-1328's `magnetic_reading` path that `Jbt ±1` uses. k ≠ 0
  refused by name, pointing at WP-1918 (#757).
- **F3, `NPATT`** (pp. 65-67, 87-92): the multi-pattern grammar, which splits
  lines 2, 3, 4, 5, 7, 9, 19, 19-1, 19-3 and 19-4 per pattern between
  `NPATT_Lines` and `End_NPATT_Lines`; `W_PAT` per pattern; `JCONTR(1:NPATT)`
  on LINE 19-2 saying which patterns a phase contributes to; the phase's
  profile block repeated once per contributing pattern. A sample size or
  strain that differs between patterns becomes `SharingMap.per_histogram` for
  that path, with an info diagnostic, since rietx's default shares it.
  `Job = −1` (TOF) stays refused (#193, v2+ fence); `Cry ≠ 0` stays refused
  (#1068).

**Where the reader stands, at c0e32ab29.** `src/rietx/io/projects/fullprof.py`:
`NPATT` refused at `:1368-1376`; `_MUST_BE_ZERO` (`:268-280`) refuses `Nor`,
`Dum` ("its meaning is not established by any file here") and `Nre`
("restraint blocks follow it and their position is unevidenced"); `Jbt` other
than 0, ±1 refused at `:1556-1570`. The module docstring's decision 2 refuses
every multi-bank file because choosing one bank's resolution is a question
the file does not answer; F3 removes that question by returning all of them.
`multi.py`: `MultiHistogramRefinement` (`:1081`), `refine_multi` (`:2967`),
`weights` one positive number per histogram (`:1264-1266`).

**The census, measured 2026-10-26 at c0e32ab29** (triage script over the 94
`.pcr` files of FullProf's example distribution, held locally under
`rietx-bench/tools/fullprof/files/Examples` and never committed). None reads.
First refusals: `Dum` 23, `Nor` 14, `Nre` 13, TOF `Job` 9, `Nba` 9, `Cry` 8,
`NPATT` 6, `Opt` 4, other 8. Flags across control lines: `Dum = 1` ×40,
`Nor = 1` ×17, `Nre > 0` ×13. `Jbt` across phase lines: 0 ×67, 1 ×13, 2 ×12,
4 ×11, 10 ×8, 6 ×4, 7 ×3, −1 ×3, 5 ×2, −7 ×1. `NPATT` in 7 files. **With
`Dum` and `Nor` lifted, still none reads: the background type `Nba` (anything
but a point list) then blocks 41.** So F1 alone opens no example file. Decide
at the start whether `Nba`'s polynomial forms join F1; they are the format's
definitions too, and the census says they matter more than `Nre`. The example
set is tutorials, skewed to single-crystal, TOF and exotic `Jbt`, so these
counts bound a user's experience from below only.

**Oracle.** A runnable FullProf (`fp2k`) is held locally
(`rietx-bench/tools/fullprof`). It can be a black-box oracle: its calculated
pattern on a synthetic file against `predict()` on the read model. FullProf is
closed: its manual and its outputs only, never its code.

**Practice.** GSAS-II and TOPAS do not read `.pcr`. GSAS-II links phases to
histograms explicitly and weights a histogram by `wtFactor`
(`GSASIIstrMath.py:4782-4803`, read 2026-10-26); TOPAS repeats `xdd` blocks,
each listing its own `str` (TOPAS v6 Technical Reference; recalled). Both keep
per-pattern sample terms beside per-pattern instrument terms, as FullProf
does. rietx's shared-specimen default is the departure, so F3's diagnostic
says when a file breaks it. Add this survey to `docs/practice.md`.

**Tier.** Every mapping is the format's own definition (tier 1). No action or
default is added. Each new info code takes an `_audit` row at tier 1 and a
`help.py` entry; each refused value keeps its by-name message.

**Decisions open (from the issue, for the maintainer).** (1) `JCONTR = 0`: a
per-histogram scale held at 0, or a phase absent from a histogram in
`MultiParameterTable` (GSAS-II's and TOPAS's model). (2) `W_PAT` passed
through or rescaled so a uniform `W_PAT` is `weights=None`; check first what
FullProf's normalised weight multiplies. (3) `Nre` limits as `min`/`max`
bounds, or a report only.
*Decided, 2026-11-28 entry:* (3) by Yue on 2026-11-05, bounds where FullProf's mapping holds
(PR #1285); (1) and (2) settled by Claude on 2026-11-16.

### Inherited

- Decided 2026-10-26 (maintainer, #1068): stand-alone single-crystal refinement stays "not at any version"; an intensity list joined to a powder pattern is fenced to v2+ (ROADMAP § v2+). So `Cry ≠ 0` stays a refusal here.
- **2026-12-22, PR #2401's call B is settled: the fields a later FullProf writes are read at
  their off value and refused by name at any other.** Settled by Claude under Yue's ruling
  of that day ("settle the ones you can and narrow the ruling"; WP-2006 § Inherited,
  `docs/rulings.md` § Triggers). Main reads no `NPATT` file, so the refusal is a PR's to
  settle where its error names the fix. The alternatives were to ignore the fields at any
  value, or to refuse every file that writes them. A blind check picked the same, and
  corrected the premise. FullProf's own release notes (`fp2k.inf`, shipped with the
  program) define the fields, so their off values are documented and not a guess. An
  `NPATT` flag is 1 for refined and 0 for excluded. `Anm` 0 is an ordinary pattern. `Int` 1
  means integrated intensities. `Nsp_Ref` counts the special-reflection lines that follow.
  `Ph_Shift` 1 adds phase-shift lines. The last three change which lines come next, so
  ignoring them would misread the file.
  **PR #2401 owes, before it merges:** cite `fp2k.inf` and drop "not defined" and "not
  evidenced" from the messages, the docstring and the WP; and make each refusal name the fix
  beside the field, which the narrowed ruling requires.

## Non-goals

- TOF patterns (`Job = −1`, `Job = 3`): #193, fenced v2+.
- Single-crystal or integrated-intensity jobs (`Cry ≠ 0`): #1068.
- `Jbt` values other than 0, ±1, ±10 (Le Bail, form-factor, Fourier-component phases).
- A `.pcr` *writer* for any of these (WP-1911's territory).

## Tasks

- [x] Decisions (maintainer): `JCONTR = 0`, `W_PAT`, `Nre` (Context).
  2026-11-28: `Nre` by Yue (2026-11-05), `JCONTR = 0` and `W_PAT` settled by Claude (2026-11-16); handover log.
- [x] F1: `Nor = 1` (G₂ = 0 → March-Dollase r = G₁; G₂ ≠ 0 refused), `Dum` read and recorded, `Nre` lines read; decide whether `Nba`'s polynomial forms join it.
  2026-12-07: checked on the tree, PR #1199 (`8326bc3d`): `Nor` 0 and 1 read, with a non-zero `Pref2` (G₂) under `Nor = 1` refused by name; `Dum`, `Opt` and the `Nre` lines read; the analytic backgrounds `Nba = 0, -1, -3, -4, -5` joined (`io/projects/fullprof.py`).
- [x] F2: `Jbt = ±10` through `magnetic_reading`; k ≠ 0 refused naming WP-1918.
  2026-12-07: checked on the tree, PR #1199: a `Jbt = ±10` phase reads its nuclear and magnetic parts in one phase; a moment stated per propagation vector is refused by name, pointing at the magCIF route (WP-1327's single commensurate moment) rather than at WP-1918.
- [x] F3a: the `NPATT` CW layout read, `JCONTR` and the per-pattern profile blocks included, one single-pattern model per pattern (`FullProfModel.patterns`); `to_structure(model, dataset=N)` builds one, and a several-pattern file refuses a build without it.
  2026-12-20: split from F3 by the session that did it. Checked against the July 2001 manual and a public joint neutron and X-ray PbSO4 file a later FullProf wrote (`enhantica/edi`, BSD-3), which reads in both patterns. Nuclear phases only in this layout (`Jbt ≠ 0`, `Nvk`, `More` refused by name in it).
- [x] F3a, second part: `More` (LINE 19-1, LINES 20 to 21-2) and `Str = 1` (LINES 36 to 38) on a nuclear phase, in both layouts.
  2026-12-25: from the July 2001 manual, checked against public files; handover log.
- [x] F3b: the joint build — `W_PAT` to `weights`, `JCONTR = 0` per the 2026-11-16 settlement, per-pattern sample and orientation terms declared per pattern (`Declaration`, WP-2300; the WP's `SharingMap.per_histogram` is that now) with an info diagnostic. `refine_multi`/`MultiHistogramRefinement` are `refine_joint`/`JointRefinement` since v1.14, and `refine_joint` takes one `Structure` per pattern (WP-1325), which `dataset=N` gives, except that a `JCONTR = 0` phase is absent from its pattern's `Structure` while `refine_joint` needs the same phases in every pattern (`params/multi.py`), so F3b adds it back at a held zero scale. Open before it: whether this reader returns instruments at all (handover 2026-12-20).
  2026-12-25: `fullprof.to_joint`, with `fullprof.to_instrument` for the instruments; handover log. Named `to_joint_refinement` since 2026-12-26.
- [ ] Tests: per flag, a synthetic file reading to the same `Structure` as its zero-flag twin apart from the stated field, and a wrong `Nre` line count refused; F2's `Jbt 0` + `Jbt 1` pair against one `Jbt 10` and one `Jbt −10` phase, moments equal to 1e-12 in crystal axes, and a flipped moment changing `predict()`; F3's two-pattern file (X-ray CW + neutron CW) whose per-histogram `predict()` equals the two single-pattern files read alone; FullProf black-box comparisons where the oracle runs. Re-run the example census and record the new first-refusal table.
  2026-12-25: all but two parts done. Open: the FullProf black-box comparison and the example census, where the program and its files are.
- [x] `_audit` rows and `help.py` entries for each new code; `io/CLAUDE.md`'s `.pcr` notes; `docs/practice.md` survey.
- [x] Skill: a reference row for each new diagnostic code in the foreign-files reference, and the `refine_multi` route for a read `NPATT` file; the body needs nothing.

## Acceptance

The synthetic files above read and round-trip as stated, and every value
outside the new scope still refuses by name.

```sh
.venv/bin/python -m pytest tests/test_fullprof_pcr.py tests/test_multi.py -q
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- Rodríguez-Carvajal, J. *An Introduction to the Program FullProf 2000*, LLB (CEA-CNRS), July 2001.
- Geers, M. et al. (2023). *Chem. Sci.* 14, 3531-3540 (a joint refinement published from FullProf; data doi:10.17639/nott.7259).
- Toby, B. H. & Von Dreele, R. B. (2013). *J. Appl. Cryst.* 46, 544-549.
- Coelho, A. A. (2018). *J. Appl. Cryst.* 51, 210-218.
- Issue #1066; companions #1063 (mCIF), #1068 (single crystal), #193 (TOF).

## Handover log

- **2026-12-26, names** — Yue, on the new names: "looks reasonable but double check for agent ambiguity first". Three fresh agents read the names alone, and Claude
  chose these replacements from what they misread. No release had the old ones, so nothing migrates. Entries below keep them.
  - `fullprof.to_joint` is now `fullprof.to_joint_refinement`, the pick Yue was shown. `FullProfJoint` stands.
  - `FULLPROF_INSTRUMENT_DIFFERS` is now `FULLPROF_INSTRUMENT_TERM_NOT_REPRODUCED`.
  - `FULLPROF_PHASE_NOT_IN_PATTERN` is now `FULLPROF_PHASE_HELD_AT_ZERO_IN_PATTERN`.
  - `FULLPROF_OVERALL_B_ADDED` is now `FULLPROF_OVERALL_B_ADDED_TO_ATOMS`.
  - `FULLPROF_PROFILE_ADJUSTED` stands.

- **2026-12-26, what a magnetic phase refines apart is said** (ghostshift runner, branch `compare-cuts-1226`). A `Jbt = ±1` phase that refines `Bov` under a codeword its nuclear phase does not use was merged
  without a word. `FULLPROF_MAGNETIC_PHASE_READ` now names it, and the same for Scale, the cell, and each magnetic site's x, y, z and
  `Biso`, which the merged phase also holds once (`_refined_apart`). *Settled by Claude under Rule 1:* the existing message at
  `info`. No number is lost, since `magnetic_reading` refuses unequal values. The phase's occupancy and profile codewords are not
  compared.

- **2026-12-26** (ghostshift runner, branch `mike-repairs-1226`, no PR of its own) — A phase read with moments now takes its overall B too. This was answered by Mike's session on 2026-12-25, on [#1075](https://github.com/yue-here/rietx/issues/1075), from the reader's own rule and the manual.

  *Built.* The nuclear phase's `Bov` joins every atom's B, with `FULLPROF_OVERALL_B_ADDED`, for a `Jbt 0` + `Jbt ±1` pair and for one `Jbt ±10` phase. A magnetic site is compared with its nuclear site on `Biso` + `Bov`, and the refusal gives both numbers of each phase. So 0.52 against 0.50 is refused, and equal sums read. `nuclear_only=True` still reads such a file. `FULLPROF_OVERALL_B_NOT_ADDED` had no case left and is gone; no release had it. The dropped-tie warning for a refined `Bov` and the shift of a `Biso` limit now cover a phase with moments. The older refusal of two `Biso` that differ had no test, and has one.

  *Not covered.* Where only the magnetic phase refines its `Bov`, nothing says so: the warning reads the nuclear phase's codeword. The two public files with a `Bov` are not on this machine, so they were not read again.

  Next: one FullProf run of a file with a non-zero `Bov`. If a file turns up whose two `Bov` differ on purpose, Mike's session asked to be told.

- **2026-12-25** (ghostshift runner, branch `silent-reads-1225`, no PR of its own) — A FullProf phase's overall B (`Bov`) is now added to every atom's B. `to_structure` dropped it without a word, so each B came back too low by it. The two public files that state one (0.52 Å²) carry moments, so they keep their values and now warn. No public file yet exercises the sum.

  *Evidence.* The July 2001 manual, p. 58, puts `exp{-Bov|h|/2}` on F². The page prints |h| without a square. `Bov` is in Å² (p. 110), so |h| stands for |h|² = 4s², and the factor is each atom's B raised by `Bov`. **Not run against FullProf**, which is not on this machine. The test holds each peak of a built phase to that factor, and shows the same identity for an anisotropic tensor. No build path meets a tensor, because the reader refuses a β block.

  *Settled by Claude* (the shift lead's pick for (A); a fresh `decision-check` had the evidence and no pick, and agreed).
  (A) The sum, with `FULLPROF_OVERALL_B_ADDED` (info) naming the phase and the value. Alternative: warn and leave B low.
  (B) `to_joint` adds a `Bov` the patterns share and refuses one that differs, naming both values. This replaces (J) of the entry below. Alternative: refuse every one.
  (C) A limit on a `Biso` moves by a held `Bov`. Beside a refined `Bov` it is reported and not applied. Alternative: apply the file's numbers to the sum, which bounds the wrong quantity.
  (D) A phase read with `nuclear_only=True` counts as one without moments.
  (E) A refined `Bov` moves every B together, so it reports `FULLPROF_TIE_DROPPED` with the call that restores it. Alternative: say it in the info row, where a constraint lost on a shared `Biso` codeword is a warning.
  (F) The restoring call for a signed tie now gives an offset that keeps both values, because FullProf's multiplier scales the shift. It said `scale=` alone, which moved a value not already in that ratio.

  *Generality review* (the `generality-review` agent, before the last commit): the sum, the limit's shift, the joint refusal, the `probe` rule and the stage line hold. It found (E) and (F), a wording that failed where the two phases' `Bov` differ, and advice to box a B that holds a refined `Bov`. All are changed. It notes that a hand-typed `free` whose globs were forgotten now makes a stage that frees nothing, where it was refused.

  *The other project readers.* Jana refuses a non-zero overall temperature by name. TOPAS's `adps_scale` and `scale_pks` are reported. GSAS-II 5.8.4's source has no overall B or U on a phase. The GSAS `.EXP` files in the tests hold no such record; its manual was not re-read.

  **For Mike** (answered, entry above): a phase built with moments keeps the file's `Biso` alone, as before, and now warns `FULLPROF_OVERALL_B_NOT_ADDED`. Whether `Bov` joins it there is open.

  Next: Mike's answer, and one FullProf run of a file with a non-zero `Bov`.

- **2026-12-25** (ghostshift runner, branch `pcr-build-1225` on `pcr-joint-1225`, no PR of its own) — A user can now take a FullProf file's instrument and its joint refinement into rietx. `fullprof.to_instrument(model, instrument, dataset=, phase=)` reads the wavelengths, zero, polarisation, axial terms and `Npr = 7` widths into an instrument they pass, and holds each. `fullprof.to_joint(model, instruments)` builds what `refine_joint` takes from a constant-wavelength `NPATT` file. Of the public `.pcr` patterns, 10 read through `to_instrument`. Most refusals are for `Asy1` to `Asy4` or a peak shape other than `Npr = 7`.

  *Evidence.* The widths are the July 2001 manual's eqs 3.24 and 3.25, checked over a grid of 2θ against the manual's formula written out in the test, and against a calculated peak's position and width. Exchanging X and Y back, or the sign of `Zero`, fails those tests. A two-pattern file (neutron and X-ray) predicts, per pattern, what its two single-pattern files do. A written instrument reads back, polarisation, displacement and transparency included. In a joint fit no plan frees the absent phase's scale, and neither `PHASE_UNCONSTRAINED` nor `PHASE_HELD_IN_PATTERNS` fires, which the 2026-11-16 settlement asked. No FullProf run was made here.

  *Settled by Claude under Rule 5, Convention, after a blind check:* the `.pcr` reader gets the call the TOPAS reader has, `to_instrument`. The settlement is the shift lead's.

  *Settled by Claude, each after a blind `decision-check`* (evidence and options, no pick; it had seen one of the picks for (D)). It agreed except where said.
  (A) The file's polarisation is written, held (manual eq. 3.26). Grounds: Rule 5, *Convention*, since the `.prm` and `.instprm` readers write theirs and the `.pcr` writer writes it out. The first build kept the caller's and warned; the checker dissented and was right. It also asked for an info note where the value replaces the caller's; none is given, as none is for a wavelength.
  (B) An isotope one neutron pattern names carries to the X-ray patterns. A second neutron pattern that uses the token without its own LINE 12 is refused in the joint build, because FullProf runs a bare token at natural abundance. The first build carried it everywhere; the checker corrected it. Not known: whether FullProf shares LINE 12 between patterns.
  (C) `Asy1` to `Asy4` other than 0 are refused with the edit. Alternative: read with a warning, which no one sees without `diagnostics=`.
  (D) `S_L` and `D_L` are set and warned about: the same model computed differently, 3.6 % of the largest peak on one example (WP-2378). `muR` is reported and the caller's `mu_r` kept, since no mapping is measured.
  (E) `SyCos` and `SySin` read on Bragg-Brentano, the inverse of the writer, and are refused elsewhere. Alternative: drop them with a warning.
  (F) A size or strain model whose parameters are all 0 reads. Alternative: refuse the model by its number.
  (G) `to_joint` returns a named result with a field per `refine_joint` argument. Grounds: Rule 4, *A new API*. Alternative: the Goal's four-part tuple.
  (H) A cell parameter is shared where every pattern states one value and one codeword for it, and is refined per pattern otherwise, with those the space group ties to it. The first build split the whole cell, which the decision check accepted; the generality review showed that this dropped ties `Declaration` can hold.
  (I) `W_PAT` is divided by its mean, so equal weights and `None` are one case. Alternative: pass it as written, which changes the pull of restraints with the author's scale.
  (J) `Bov` other than 0 is refused in the joint build. Alternative: add it to each atom's B. (Changed 2026-12-25: it is added where the patterns agree.)
  (K) An absent phase's own per-pattern terms (March r, a cell refined per pattern) are held with its scale. Alternative: hold the scale alone.
  (L) A codeword that ties a per-pattern scale, March r or cell parameter across patterns is reported (`FULLPROF_TIE_DROPPED`), naming `Declaration.shared`. Grounds: the joint call's own default is per pattern. Alternative: declare it shared, which needs one starting value.

  *Generality review* (the `generality-review` agent): the two info rows hold. `FULLPROF_INSTRUMENT_DIFFERS` now compares `muR` both ways and says `mu_r` is a capillary's, and the tie site was rebuilt as (H) and (L) say.

  **For Yue:** (1) The names `to_joint` and `FullProfJoint`; the nearest name in the package is `topas_tof.to_tof_refinement`. Built under the pick and marked as open in the manual. (2, settled 2026-12-25 for a phase without moments, below) `to_structure` drops a non-zero `Bov` in silence, on files that open today. The two public files that state one are magnetic, so the change touches Mike's area too.

  *Gates* (Windows 11, Python 3.12, `[dev]`). The project-reader, registry, joint, audit, silence, help, skill, docs and manual test files with their slow rows: 5008 passed, 6 skipped, 4 xfailed. Ruff, Vale, the release-note check, the skill sizes and the manual with `-W` are clean. The audit table gains 3 rows and changes 2, none at `unaudited`. The printed output is that of `c58f7e0b5`. Not run: the fast and full suites.

  Next: (1) Yue's two answers. (2) Compare a calculated pattern with FullProf's for one `Npr = 7` file and one joint file, and settle (B)'s unknown, where the program is. (3) Re-run the example census there. (4) `Asy1` to `Asy4` are the commonest refusal of a file that is otherwise readable.

- **2026-12-25** (ghostshift runner, branch `pcr-joint-1225`, no PR of its own) — A FullProf file whose nuclear phase states `More = 1` or `Str = 1` now opens, in a single-pattern file and in an `NPATT` one. FullProf writes `More = 1` whenever a phase asks for its distance listing, so most files its editor writes stopped there. Of 126 distinct public `.pcr` files, 37 read where 4 did. `Str = 1` is FullProf's anisotropic strain. Its coefficients stay on the phase's `profile`, as every width does, so the `Structure` is the one the file built without them.

  *Not measured: the seven shipped example files.* They and `fp2k.inf` are not on this machine, and the coordinator ruled out downloading them. A script for the Mac prints where each stops now (handed to the shift lead). The four `More = 1` files are expected to pass it.

  *Evidence.* The July 2001 manual, line by line: LINE 19-1 between LINE 19 and `JCONTR` (p. 88), its single-pattern form (p. 89), field meanings (pp. 91-92), LINES 20 to 21-2 before the space group (p. 94), LINE 36 (p. 117), LINES 37-38 (pp. 119-121). FullProf's documentation site carries the same text. The public files agree on each: five multi-pattern phases write LINE 19-1 there with a seventh field, `N_Domains` (0), and 99 single-pattern ones with one to three later fields; 47 write LINE 20 and 40 of those the bond-valence lines; Strain-Models 2, 3, 4 and 7 write LINES 37-38 under comment lines naming the manual's columns. Where a file with these lines states how many parameters it refines, the reader finds that many (34 of 34 with strain codewords), except one that declares 29 and carries 27.

  *Settled by Claude* (a fresh `decision-check` had the evidence and options, not the pick, and agreed except where said).
  (A) `Jvi` reads at the manual's 0, 1, 2, 11 and at 3, 5, -5, which public files state with no line added; another value is refused with the edit. Grounds: the field is defined as output control. Alternative: refuse 3, 5 and -5. Not checked against `fp2k.inf`.
  (B) The strain coefficients and `XI` stay on the read model with no diagnostic. Grounds: Rule 5, *Convention*, since U to Y and the size terms do. Alternative: map them onto `Phase.microstrain`, which puts all the width in the Lorentzian where `XI` runs 0 to 0.89.
  (C) Strain-Model 1 is refused under `Str = 1`: the manual names S_301 twice and S_310 never. Alternative: take the first as S_310.
  (D) `Hel`, `Sol`, `Mom`, `Ter` and `N_Domains` read at 0 and are refused otherwise, as the 2026-12-22 fields are. Alternative: record any value of the two the manual calls unused.
  (E) Both layouts, nuclear phases only. The parser is shared and the old single-pattern reason (no file establishes the position) had expired. The checker added the limit to `Jbt = 0`, since the magnetic reader is Mike's (#1075); a magnetic phase with either flag is refused as before, now naming the edit.
  (F) LINE 36, and the LINES 37-38 a Strain-Model adds under `Str = 0`, are read only where `More` or `Str` is not 0, which no file could be before. **For Yue:** reading them everywhere would refuse a file that states such a model and leaves its line out, and today that file opens. Without the plot-range line, today's reader takes the crystallite axis `0 0 1` as the fitted range and says nothing.

  *Gates* (Windows 11, Python 3.12, `[dev]`). The 39 project-reader, registry, audit, help, skill, docs and manual test files with their slow rows: 4570 passed, 6 skipped, 4 xfailed, and one failure, four new layout tables the audit walk did not know. They are declared in `_audit.py` beside `_DEFINED_VALUES`, as the format's own values, and those files pass again. Ruff, the audit, code-reference, rulebook and skill checks, Vale and the manual with `-W` are clean. The printed output is the same as stack 16's (`7581252f30`). Not run: the fast and full suites. No generality review: no heuristic, threshold or diagnostic code was added.

  *The instrument question* (Next 2 of 2026-12-20). A written pick with a blind check went to the shift lead: a separate `to_instrument(model, instrument, dataset=, phase=)` in TOPAS's shape, the caller's instrument supplying the geometry a `.pcr` does not state. Refuse where phases differ and none is named, where a strain or size model adds width, and where `Npr` is not 7. Of 91 public constant-wavelength files, 42 meet the last two. F3b does not wait for it: `refine_joint` takes the caller's instruments.

  Next: (1) run the script on the Mac and take the further stops it shows. (2) Yue's answer on call F. (3) F3b, as below. (4) `to_instrument`, if the pick stands. Public files also stop at `Res` (a resolution file), a `COMMANDS` block after the phase name, an excluded pattern in the `NPATT` flags, `Dis` restraints and the spherical-harmonic size models.

- **2026-12-20** (ghostshift runner, PR #2401) — A FullProf joint refinement over several constant-wavelength patterns now opens in rietx. Before, any `.pcr` with an `NPATT` line was refused whole. Now each pattern reads as the single-pattern file it would be, and `to_structure(model, dataset=N)` builds one pattern's `Structure`, so a user can refine any one pattern of a FullProf joint file, or hand one `Structure` per pattern to `refine_joint` with instruments they supply. The joint build itself (weights, sharing, the zero-scale phases) is not done, because it needs an answer first on whether this reader should return instruments at all. Time of flight stays refused (#193).

  *Done.* F3a, split out of F3 (ticked above). `8a1e1fcfa`: the read. The single-pattern walk's steps became functions the multi-pattern walk reuses, and the three existing `.pcr` test files pass unchanged. Each split line (LINES 4, 7, 9, 19, 19-3, 19-4) is merged back into the single-pattern field table, so every single-pattern check applies per pattern and names it. `FullProfModel.patterns`, `.pattern_weights`, `.pattern_flags` are new, and `dataset=` is the conversion keyword, counted from 0. Issue #1066's 2026-12-11 comment (Mike) is covered: every FullProf-written `.pcr` he holds opens `NPATT 1 1` / `W_PAT 1.000`, the multi-pattern layout with one pattern, which now reads and builds with no `dataset=` (`test_projects_fullprof_npatt`); the old refusal and its wrong reason (a joint refinement, a bank's resolution function) are gone. Whether his files read in full is untested here, since none is on this machine. `1df994695`: `/code-review high --fix`, four findings, all taken: the manual rows for the three fields (`test_manual_api` failed without them); a joint file's own model refuses `job`, `lambda1/2`, the lambda slot and `limit_readings` naming `model.patterns` (it raised a bare `KeyError` or answered `None`); a later pattern's R_Bragg on a comment line of its own is read; a pattern no phase contributes to is refused at build. `644ff7244`: Brind moved from a read refusal to a build refusal (below, call C).

  *Evidence for the layout.* The July 2001 manual (pp. 65-110), and one public joint neutron + X-ray PbSO4 file a later FullProf wrote (`enhantica/edi`, `knowledge/fitting/fullprof/pd-neut-xray-cwl_pbso4-d1a-lab/fit.pcr`, BSD-3), which reads in both patterns and builds both (one diagnostic, `FULLPROF_SPECIES_NORMALISED`). Corpus file 5 (time of flight, still refused at its first pattern's `Job = -1`) adds two later spellings: a 13-field LINE 4n and FullProf's unmarked comment after the `NPATT` flags. The test fixture is synthetic, in the PbSO4 layout: each pattern's `Structure` and diagnostics equal its single-pattern twin's, and a planted scale change on pattern 2 was confirmed to fail that comparison.

  *Measured* (Windows 11, Python 3.12, `[dev]`). Reader tests (the four `.pcr` files and the registry): 433 passed. Fast suite through `serial.py`: not completed locally. The first run through `serial.py` waited 2.3 h for the suite lock, then crashed before pytest started: its check for other suites could not decode one process's command line as UTF-8, a defect in `serial.py`, reported to the shift lead. The second took the lock after 27 min and was stopped mid-run by the harness for low system memory, with two other sessions' suites running. It was not restarted, so CI's fast matrix on the PR is this branch's first full fast run, and `tests.added_test_times` has no junit file to read. Not run: the full suite (a reader change moves no measured number of the acceptance suites), and the census over FullProf's 94 example files (the corpus is not on this machine).

  *Settled by Claude* (checked blind by a fresh Opus agent given the evidence and options, not the pick). (A) The selection keyword is `dataset=`, counted from 0, under io/CLAUDE.md § Project readers ("a selection ... `to_structure(model, dataset=N)`") and TOPAS's and `scan=`'s base; alternative `pattern=` counted from 1, as FullProf's comments number them. The checker agreed. (C) `Brind` is the Brindley microabsorption factor, which enters the weight fractions only (manual pp. 41, 89), so it reads at any value and a value other than 1 is refused at build, under the reader's design decision 1; alternative: keep it with a warning that the phase fractions will not carry it. The checker corrected the premise: the first version refused at read and called Brind a scale multiplier. (D) A phase with `JCONTR(n) = 0` is absent from pattern n's model, by the manual's definition (pp. 88-89); alternative: keep it at a zero scale, which is the 2026-11-16 settlement's form for the joint build and stays F3b's. (E) Scope: the parse and per-pattern selection land now, the joint build is F3b; alternative: hold the PR for the joint build. The checker agreed. **For Yue** (call B, checker routed it under the 2026-11-28 trigger for a new ambiguous input case on a non-magnetic reader): the fields a later FullProf writes that the 2001 manual does not define (the `NPATT` per-pattern flags, `Anm`, `Int`, `Nsp_Ref`, `Ph_Shift`) are read only at the value every evidenced file writes (flags 1, the rest 0) and refused by name otherwise. The open part is whether those values are truly inert; a later manual or an fp2k run would settle it. Alternatives: ignore them at any value, or refuse every file that writes them (every current FullProf joint file).

  *Generality.* Not dispatched: `_audit.py` is untouched, and no threshold, ordering or default was added (the refusals are of unevidenced values, not heuristics). No new diagnostic code, so no skill, `help.py` or `_audit` row is owed.

  *reader_output*: exit 0, unchanged against the merge-base `6ebd019f7`, so the PR adds nothing a reader receives on the files it renders.

  *Gotchas.* An `NPATT` line can carry an unmarked trailing comment, so its numbers are the leading numeric run. A joint file's own model has an empty `phases`; everything per pattern is on `model.patterns[N]`. The R_Bragg comment layout for a joint file is not evidenced by any file here (PbSO4 writes none), so both spellings the code reads are guesses at comments only.

  *CI, run 50574903659.* The lint job's rulebook-size check failed: the three lines this PR added to `src/rietx/io/CLAUDE.md` § Project readers took that file 180 B past its budget. They are cut, and the file is back to `main`'s bytes. They restated the reader's own design decision 2 (`io/projects/fullprof.py`, and the comment above `_COMMON_CONTROL_FIELDS`), which holds the per-pattern merge in full. The rulebook's existing rule already covers an `NPATT` file as a selection by `to_structure(model, dataset=N)`. Settled by Claude under `docs/ROADMAP.md` § Session protocol, rule 4 (a rulebook takes standing rules; reader detail stays in the reader); alternative: keep a one-clause pointer and cut as many bytes from other rules.

  *2026-12-22: call B settled, and the refusals reworded* (a ghostshift runner). Yue's ruling of that day ("settle the ones you can and narrow the ruling") lets a PR settle a refusal of a file main could not read, where the error names the fix. The premise above was wrong. FullProf's release notes (`fp2k.inf`, shipped with the program) define every field: an `NPATT` flag is 1 for refined and 0 for excluded (12 October 2003); `Nsp_Ref` counts the special-reflection lines (5 March 2003); `Ph_Shift` 1 adds the phase's own shift lines (7 April 2004); `Anm` asks for anomalous difference plots (14 April and 3 May 2004); `Int` marks a pattern of integrated intensities (8 January 2007, 31 August 2022). So 0, and 1 for a flag, are the documented off values. `_LATER_FIELDS` holds the definitions, and each message now says what the field does and which edit lets the file read. The `Nvk`/`More` refusal names its fix too. A second `decision-check` read the wording and its corrections were taken: an extra broadening where the draft said a width, the transparency shift, and every place a removed pattern appears. It would also have the `Jbt ≠ 0` refusal name a fix, and sends that wording to Mike, since the magnetic path is his (#1075); that message is as first built.

  *Measured 2026-12-22* on FullProf 8.20's own example files (a copy on the maintainer's machine). Seven open with `NPATT` and none reads yet: four stop at `More = 1`, two at `Int = 1`, one is time of flight. With `More` set to 0 and its line removed, two of the four stop next at `Str = 1` (a strain-model block). So `More` and `Str` in this layout come next for a file FullProf wrote.

  **Lands through PR #2439** (2026-12-22, a ghostshift runner): #2401's head is merged into #2439's branch with five others, and merging #2439 merges it.

  Next: (1) `More = 1` and `Str = 1` in the `NPATT` layout, whose lines `fp2k.inf` and the example files show. (2) Decide whether the `.pcr` reader returns instruments (FullProf's widths are per phase, rietx's per instrument; today it builds none even for one pattern); that answer decides F3b's shape and the Goal's `(structure, instruments, sharing, weights)`. (3) F3b: `W_PAT` to `weights` by FullProf's definition, the `JCONTR = 0` phase added back at a held zero scale with the `PHASE_UNCONSTRAINED` noise check the 2026-11-16 settlement asks for, per-pattern terms as `Declaration`s. (4) Re-run the example census where the corpus is.

- **2026-12-07** — PR #1923 merged (a ghostshift runner, close-only PR #2065). The three
  follow-ups Yue left on #1285 are on `main`. A caller of the `.pcr` reader can now pass
  `cell_limits=False` to keep a file's cell limits off the `Structure`, as the TOPAS
  reader already allows. A limit on W now gives its own reason. The `.pcr` writer writes
  each free cell entry's and Biso's bounds back as hard limits, so a read and a write
  round-trip them. A bound the writer cannot carry is named once, under the new info code
  `FULLPROF_LIMITS_NOT_WRITTEN` (tier 1). F3, `NPATT`, remains.
  *Done.* Merged on 2026-12-07 as `602c113d7`; the PR's one commit is `b0faae5ac`
  (2026-11-30). F1 and F2 checked against the tree and ticked, as the 2026-11-28 entry
  asked; the notes under each say what was checked. F2's refusal names the magCIF route,
  not WP-1918, so the box's wording is met in substance only. Status line rewritten.
  *Measured* (the PR's own run, macOS arm64, Python 3.12, `[dev]`): fast suite 16 340
  passed, 275 skipped, 30 xfailed, 0 failed; `tests.audit_delta` 1 added, 0 at
  `unaudited`; `tests.reader_output` unchanged. Not re-run here. The PR notes the writer's
  limits were not checked in FullProf itself, since no binary was at hand.
  *Next.* F3 (`NPATT`) on decisions (1) and (2) of the 2026-11-28 entry, then its tests.

- **2026-11-28** (`/pr-review`, post-merge bookkeeping; PR #1889) — PR #1285 merged from outside as `7d923c05e` after four review rounds. The `.pcr` reader now applies a file's `Nre` hard limits as `min` and `max` where FullProf's own mapping holds: a cell length or angle, `biso`, and March `r`, each only where the first value carrying the limit's number has multiplier +1. Every other limit is reported once with its reason. A limit the file's own value sits on or past is a warning, `FULLPROF_BINDING_LIMIT_NOT_APPLIED` (new, tier 1). The rest stay at info under `FULLPROF_LIMITS_NOT_APPLIED`, now one diagnostic per limit. So the same file now builds a `Structure` with bounds it did not have in 1.12.0, and a refit can land elsewhere; the release note says so.
  *Ruled by Yue, 2026-11-05.* In the shift bundle's "post all, clear calls" answer, Yue accepted the recommendation that #1285 keeps `FULLPROF_BINDING_LIMIT_NOT_APPLIED` and the `.pcr` bounds. That decides the Context's decision (3): bounds where the mapping holds. It supersedes the 2026-11-01 entry's reading of #1199 as settling (3) as a report only.
  *Settled by Claude, 2026-11-16* (decisions walk, posted on #1285 on 2026-11-17; Yue may reverse either). (1) `JCONTR = 0` reads as that pattern's scale for the phase, fixed at 0 in a form no plan glob can free, reported with an info code naming the pattern and the phase. Grounds: rietx convention (`params/multi.py` requires every pattern to carry the same phases) and the smallest-thing rule; the residual is identical. Alternative: per-pattern phase membership, as GSAS-II and TOPAS model it. F3 must check that `PHASE_UNCONSTRAINED` and `PHASE_HELD_IN_PATTERNS` report no noise on such a phase. (2) `W_PAT` is mapped by FullProf's own definition (manual pp. 65-67), read before any code; a uniform `W_PAT` normalises to `weights=None` if FullProf's weights are relative. Grounds: this WP's rule that every mapping is the format's own definition. With all three recorded, the decisions task is ticked.
  *What ran* (review round 4, macOS arm64, Python 3.12, `[dev]` without jax). On the merged tree, the three `.pcr` test files with the silence, help, GUI-help, audit, docs, skill and cell-tie files gave 728 passed. Stacked with #1378 and #1272 on `main` `0f4894d58`: fast 15 975 passed, 467 skipped, 30 xfailed, 0 failed; `-m slow` 964 passed, 25 skipped, 20 xfailed, 1 xpassed, 0 failed. `ruff` and `tests.reader_output` (exit 0; its standard fit reads no `.pcr`) were clean. `tests.audit_delta`: 1 added, 1 changed, 0 at `unaudited`, the two tier-1 rows the generality judge passed in round 1.
  *Follow-ups, not blocking* (Mike said he will brief each as its own PR): a `cell_limits=` keyword like the TOPAS reader's; the `write_fullprof_pcr` round trip, which drops the bounds the reader now sets; W's reason text.
  Next: the F1 and F2 boxes still read unticked though #1199 merged both; the next session on this WP checks them against the tree and ticks them. Then F3 (`NPATT`) on decisions (1) and (2) above, and its tests.

- **2026-11-01** (`/pr-review`) — F1 and F2 merged from outside as PR #1199 (`8326bc3d`). The `.pcr` reader now takes `Nor`, `Dum`, `Opt`, `Nre`, the analytic background types and `Jbt` ±10. With the analytic backgrounds in, the census's block on `Nba` that the Context describes no longer applies to F1. A new info code, `FULLPROF_LIMITS_NOT_APPLIED` (tier 1, with its `_audit` row, `help.py` entry and skill row), records that a file's `Nre` hard limits are not carried. A limit names a FullProf parameter number that can drive several values, so the caller sets bounds by hand. That settles the third open decision in the Context (`Nre` as a report only). The other two decisions and F3 are untouched. The PR ticked nothing. Its diff covers the F1 and F2 items, their tests and the audit and `help.py` entries, and the boxes stay for the maintainer. What ran: the PR was replayed in a stack of nine with the other round's merges onto `main` `276fe91d` and run at `635d25e3` (Mac arm64, Python 3.12, `[dev,jax]`). Full suite 14 161 passed, 235 skipped, 50 xfailed, 0 failed. The manual `-W` build was green.

- **2026-10-26** — created, from the 2026-10-26 issue triage (issue #1066). Checked against the tree at c0e32ab29: `NPATT` refused at `io/projects/fullprof.py:1368`, `Nor`/`Dum`/`Nre` in `_MUST_BE_ZERO` (`:268-280`), `Jbt` beyond 0 and ±1 refused at `:1556`; none of FullProf's 94 example `.pcr` files reads, and with `Dum` and `Nor` lifted the background type `Nba` blocks 41. No open WP owns it: WP-1118 and WP-1328 (which read `.pcr` and its `Jbt ±1`) are ✅, WP-1911 (🔄) is the writers, WP-1918 (⬜) is magCIF. Next: the three decisions, then F1.
