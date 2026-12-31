# WP-2420 — a real modulation vector refined with the cell, by profile alone

Milestone: unscheduled · Status: ✅ 2026-12-30 — `Phase.modulation`: a real modulation vector refines with the cell in a Pawley fit, with esds (PR #2528); not yet validated
Track: Data and metadata in, a structure out
Depends on: 1993 (the satellite rows); 2380 soft (the forward seam, merged as PR #2337)

## Goal

A phase declares one modulation vector on its line and the orders of satellite to fit.
A Pawley fit of a constant-wavelength pattern then refines the cell and the vector's free
components together, each with its esd. No structural model of the modulation is involved,
and none is stored.

## Context

**The ruling** ([#678, 2026-12-22](https://github.com/yue-here/rietx/issues/678#issuecomment-7969104042)), where
"N-W4a" is that thread's name for this WP:

> **Ask 5, the fence: yes for N-W4a only.** The profile-only rung may be built: the cell and
> the modulation vector refined with esds, Pawley rows at a real q, no structural model.
> N-W4b, N-W5, N-W6 and N-W10 stay fenced for now.
>
> **Ask 3, the stored form: yes for the part N-W4a needs.** It stores a list of modulation
> vectors, and more than one is refused by name for now. The waves' form is not decided.
> Your correction shows it still lacks crenels, Legendre terms and the superspace group, so
> please bring those fields before a PR stores any wave.
>
> **Ask 4, library PRs beside the superspace PR: yes,** as long as they touch different
> files. One superspace PR at a time still holds.
>
> N-W4a needs its own WP, cut with its build.

Asks 3 to 5 are in the
[comment of 2026-12-17](https://github.com/yue-here/rietx/issues/678#issuecomment-7804882629),
read with the [correction of 2026-12-22](https://github.com/yue-here/rietx/issues/678#issuecomment-7957635388).
No open WP owned this: WP-1993 owns the rows and no fit, WP-2380 and WP-2381 (PR #2333) own
the seam and the allowed waves. #1452 asked for this rung.

**The stored form** (`schemas/modulation.py`), provisional by declaration:

- `Phase.modulation` is a `Modulation` or `None`. `None` changes nothing.
- `Modulation.vectors` is a list of `ModulationVector`. A second is refused by name
  (`MODULATION_MORE_THAN_ONE_VECTOR`), because nothing computes its mixed satellites q₁ ± q₂.
- `ModulationVector.line` declares the line, as `(0,0,γ)` or `(1/2,0,γ)`, and
  `ModulationVector.qx`, `qy` and `qz` hold the components of q, each a `Parameter` with the
  value itself in units of a\*, b\* and c\*
  ([Yue's ruling on the names, 2026-12-24](https://github.com/yue-here/rietx/pull/2528#issuecomment-8033586406)).
  The line says which are free, tied (`qy` = `qx` on `(α,α,0)`) or exact (`qx` = ½ on
  `(1/2,0,γ)`), and the parameter table treats them as it treats the edges of a cell. An exact
  component is read from the line's fraction, never from the stored float. A tied or an exact
  one may be left out, and one that disagrees with the line by more than `LINE_COMPONENT_TOL`
  (2e-5 reciprocal lattice units) is refused.
- `Modulation.satellite_orders` declares the orders |m| that get Pawley rows. It is a choice
  of reflections and not a term of a wave. It comes from this step's row of the 2026-12-17
  table ("the vectors, the declared harmonics, λ refined"), and has no default because the
  cut in |m| is chosen per pattern (Dušek et al. 2001).

**Left out on purpose.** Waves, crenels, Legendre terms, a parity rule and the superspace group
are not decided. Neither is the section t₀ of a commensurate q: positions do not depend on it,
so a profile fit cannot read it, and the structure factor that can is N-W5's or N-W6's.

**How it works.** `compile_model` merges `satellite_rows`' rows for the declared orders into the
phase's reflection list, as WP-1326 merges those of a rational k, and the seam labels each by its
order. `CompiledModulation` then makes each row's index H + m·q follow q during a run. The set of
rows is frozen for a stage, as every reflection list is. Every reader of a row's position (the
peaks, the ticks, the tabulated d, the strain report) takes the index at the current q, and a
test fails on a new reader of the compiled one. A stage that frees q sizes its peak windows with the
uniform slack, because q moves a satellite by its own order and direction.

Every preset's cell stage frees q unless its `vary` is `False`, and a `fit()` that names no plan
frees it only where `vary` is `True` (WP-2341). That is the convention for a cell edge (Rule 5)
and rietx's own choice, tier 3, decided by Yue on 2026-12-27
([PR #2528](https://github.com/yue-here/rietx/pull/2528#issuecomment-8128577482)). A refiner can be named who would not: one with q known from a
single crystal and a laboratory pattern with few weak satellites. `vary=False` or
`Refinement.hold` serves that case, the manual says so, and `StageResult.freed` records what was
freed.

**Only Pawley.** A fit from the structure would draw every satellite at zero. Le Bail leaves q
near its start: on the planted pattern (three noise draws, starts from 0.304 to 0.313) it ended
2 to 11 esd from 0.31, on the side it came from, with nothing fired, and Pawley ended within
1 esd from every start. Both are refused by name. The first is tier 1, arithmetic, and
nobody would want it for q. The second is a limit of this rung, which the ruling gives as Pawley
rows, and not a claim that every refiner would refuse it: Le Bail fits of modulated phases are
published practice (Dušek et al. 2001). Holding q does not make it safe here. With q held at the
planted value and the cell started 0.05 % away, Le Bail left the cell up to 13 esd off, on the
side it started from, where Pawley ended within 2.4 esd from both sides (three noise draws).
Without satellites the same Le Bail fit ended within 2.6 esd, as Pawley did. That user can take
Pawley here. Lifting the refusal is additive.

**Tiers.** Both codes are tier 1 and kind 1. A refiner may want either phase, two vectors or
a commensurate one beside an incommensurate one, and nobody would want what this code would draw
for it: the first without its mixed satellites, the second with k's satellites at q's positions.
A q that puts every declared satellite on a main reflection is refused on the same ground.

**Reference.** None exists that verifies or validates a refined q on real data: a published q is
another program's answer under another protocol. The arithmetic is verified by a planted q
recovered from both sides, by the positions of a rational k found by a second path, and by every
fixture without a modulation staying bit-identical. The topic ships not yet validated, and
`docs/VALIDATION.md` lists it among the gaps.

**Two limits a user has to know**, stated in the manual and in `rietx.help` on the parameter:

1. The esd holds for the minimum the fit found. On the
   laboratory pattern of LaTaO₄ at 483 K (Mo Kα, orders 1 to 3), starts from 0.4540 to 0.4565
   ended at α = 0.45676(18), and starts at 0.4570 and 0.4580 at 0.45905(19), 13 esd away. Rwp was
   0.0787 for both.
2. Satellites take the phase's own peak width, the main reflections' law. On the D20
   pattern of Ca₂CoN₂ at 5 K the isolated satellites were 1.70 times as wide as the fit drew them
   and the main reflections 1.05 times, so the q esd there leaves the shape misfit out.

## Non-goals

- Waves and any structure factor of a modulation (N-W4b, N-W5, N-W6, N-W10): fenced on #678.
- More than one vector.
- A width of the satellites' own (N-W8 on #678). The seam has the slot, and nothing fills it here.
- A scan of χ² over each component of q that finds other minima and gives an interval. It is a helper with
  its own evidence to gather, and a later WP.
- A time-of-flight bank: `compile_tof_model` refuses a modulated phase by name.

## Tasks

- [x] `schemas/modulation.py`, `Phase.modulation`, the two refusals by name
- [x] The rows at a real q in `compile_model`, their index following q, `qx`, `qy` and `qz` in the
  table and in every preset's cell stage
- [x] Refused by name: a fit from the structure or by Le Bail, a moment model, a propagation
  vector, a q on the lattice, the time-of-flight arm, peak equations, held |F|², a setting
  change, a child cell, `solve_magnetic`, every CIF and project writer
- [x] Tests: the planted q from both sides (with obs/calc/diff PNGs), the moved rows and ticks,
  the second path at ½, each refusal
- [x] Manual (`reference/modulation.md`, theory § A refined modulation vector), help, schema note
- [x] Skill: one row for the two codes (`references/neutron.md`), and the `Phase` fields in
  the generated API index. The limits on the esd are in the manual and the help, not in the skill.

## Acceptance

A q planted in a synthetic pattern is recovered within 4 esd from more than 100 esd either side,
with the cell, and every fixture that declares no modulation is bit-identical.

```sh
.venv/bin/python -m pytest tests/test_modulation.py tests/test_satellite_rows.py tests/test_forward_seam.py
.venv/bin/python -m ruff check src tests examples
```

## References

- Dušek, M., Petříček, V., Wunschel, M., Dinnebier, R. E. & van Smaalen, S. (2001).
  *J. Appl. Cryst.* **34**, 398 (p. 399, the cut in |m|).
- de Wolff, P. M., Janssen, T. & Janner, A. (1981). *Acta Cryst.* A**37**, 625.
- Howieson et al. (2020), *Adv. Funct. Mater.* **30**, 2004667 (LaTaO₄, the q at 483 K).
- Werhahn et al. (2026), *Nat. Commun.* **17**, 11331 (Ca₂CoN₂, the q at 5 K).

## Handover log

- **2026-12-30, closed** — Mike's PR #2528 merged as `04299ec4ea`. Every task and both acceptance commands were done in it, so
  nothing is left to build. The schema version moved to 0.65 for `Phase.modulation` in the after-merge PR, because 1.15.0 had
  shipped 0.64 without the field.
  *Open elsewhere:* whether the limit of a refusal needs Yue's date, which `LINE_COMPONENT_TOL` raised, is a general question
  on the audit rule. #678 stays open for the structural models of a modulation.

- **2026-12-28** — Two components of q typed to five decimals are now read as the line's on every
  line up to a factor of 3, and the manual says when to hold q (PR #2528).

  *Decided.* Yue: the presets free q with the cell, and `vary=False` holds it (2026-12-27).
  `LINE_COMPONENT_TOL` goes from 1e-5 to 2e-5, as the third review of the PR asked: two numbers
  rounded to five decimals can miss a tie of factor n by (n + 1) × 0.5e-5, which is 2e-5 at 3. The
  constant is 2.001e-5, because a miss can be 2e-5 itself and floating point would then decide.

  *Judged.* The generality judge read the new row: it holds at tier 3, and the row is dated on that
  (`approved_by="checked"`). The constant decides a refusal, which the rule's exception for warnings
  and automatic actions does not name, so the PR says so and Yue can take the row back.

  *Measured.* 20 000 random q on each of seventeen lines, each free component between 0.05 and 0.45
  and all rounded to five decimals. At 1e-5, 29 % of the pairs on `(α,2α,0)` and 40 % on `(α,3α,0)`
  were refused. At 2.001e-5 none is, on fifteen lines: all twelve of factor 1 to 3, and three of
  factor 4 and 5. At exactly 2e-5, 15 % on `(α,4α,0)` were. A factor of 4 or more beside a third can
  still be refused: 4 % on `(α,1/3+4α,0)` and 20 % on `(α,1/3+5α,0)`.

  *Found by the merge.* `main` now requires every field on the API pages to be described, so
  `Modulation`, `ModulationVector` and `Phase.modulation` have their Attributes entries. The texts
  about a CIF of a modulated structure name `Phase.modulation` for its wave vector.

  `main`'s Series workflow now gives every freed parameter a row (WP-2430), so each free component of
  q can be held through a series there. Clearing the cell's row does not hold it, and the manual says
  so. A series started from a finished fit keeps a tie on q. A test covers each.

  *Also.* The refusal of Le Bail beside a Pawley phase no longer says to switch a modulated phase to
  Rietveld, which it cannot do. `main` is merged at `b6c0956eaf` (2026-12-29), and the GUI is rebuilt.
  With `main`'s longer help texts the manual's Refinement page of diagnostics passed the 50 000-character
  cap, so the two `MODULATION_` codes are filed under Structures and magnetism.

- **2026-12-27** — The GUI now refuses a fit of a modulated phase before the run starts, and
  draws no curve that lacks its satellites (PR #2528).

  *Found in review.* In mode `rietveld` or `lebail`, `GuiSession.run` answered "running" and the
  worker then failed. `method.conflict` now names a modulated phase that the mode does not fit by
  Pawley, so every run kind, the settings, the Text tab and a new project refuse it, and the phase's
  own switch offers Pawley alone. The preview, a step's history curve and the curve after a checkout
  drew a structure-mode step with every satellite at zero, at Rwp 0.91 on the planted pattern where
  the Pawley curve has 0.029. The first two now refuse, and a checkout draws the pattern alone.

  *Found by the merge.* `write_topas_inp` with an instrument and a pattern wrote a modulated phase
  without its satellites. `main`'s table of what each writer does with each phase field failed on it.
  It refuses now, as the writer's other forms did.

  *Found by a second reader.* A preset's cell stage frees q, so a project saved before this WP held a
  plan that equalled no preset, whatever its phases. Its plan then did not follow a change of fit
  mode: an ordinary phase switched from Pawley to Rietveld was fitted with no scale, at Rwp 0.97
  where `main` gets 0.005. `PlanSpec.preset_name` now reads such a plan as the preset unless a phase
  has a modulation (`modulated=`), and an edit that gives a phase its first modulation expands the
  stored preset again, before the step that records it. Giving one phase its atoms back leaves a
  modulated phase on Pawley, and is refused where the phase itself had the modulation. The 2θ end that a too large reflection list is told to take allows for the reach of
  m·q.

  *Also.* `refine_sequential` refuses at the call. `MODULATION_WITH_PROPAGATION_VECTOR` says that a
  phase which really has both vectors cannot be fitted whole yet on that cell, and names the way
  round: in the supercell of k its satellites are main reflections. On a planted pattern
  (k = (0,0,½), q = (0,0,0.31), one noise draw, two starts) the doubled cell gave q within 0.6 esd and
  c within 0.4. `docs/VALIDATION.md` has the "not yet validated" entry.

  *Open, for the maintainer.* The tolerance of a tied or an exact component is a constant of its
  own, `LINE_COMPONENT_TOL`, at the value it had, 1e-5. Its row is tier 3 and waits for an approval,
  so `test_an_audited_row_carries_its_evidence` fails until then. The value separates thirds typed
  to five decimals from thirds typed to four. On a line that ties by a factor of 2 it is one unit of
  the fifth decimal, so a rounded pair is refused in 30 % of cases. 2e-5 would refuse none of them.

- **2026-12-26** — The class name is settled, and Le Bail with q held has been measured.

  *Decided.* The schema class keeps `ModulationVector`. The superspace class of that name in
  `crystallography/superspace/operators.py` is now `ModulationLine`, because it describes the line
  a vector may move along (Yue, #2528). It has no alias, since the superspace package is internal.
  Earlier entries here and in WP-1993 and WP-1418 use its old name.

  *Measured.* § Only Pawley said that holding q would remove the bias of Le Bail. It moves to the
  cell instead: up to 13 esd on the planted pattern, with the numbers under § Only Pawley. The
  refusal stays as it was.

  *Merged.* `main` at `c5177e0a8c`. `refinement_cif_doc` can now write one phase's block, so it
  refuses a modulated phase only where that phase is written.

  *Found in review of the merge.* `main` now carries every phase of the nuclear fit into
  `solve_magnetic` (#2485), and that solve's last stage freed the cell and not q. With `qz` set to
  refine, every class was refused. With it left to the plan, q stood at the nuclear fit's value
  while its cell moved. The stage now frees q too, as every preset's cell stage does. `replay` also
  drew a step of a structure-mode history with every satellite at zero, and now refuses it as
  `evaluate` does.

- **2026-12-24** — A user now sets, frees and reads `qx`, `qy` and `qz` of a modulation vector.
  Before this the draft stored only the free numbers of the line, under the name `lambdas`.

  *Decided.* The names are Yue's ruling on #2528, because a diffraction user reads lambda as a
  wavelength. That the first independent component is the free one, and that a value which
  contradicts the line is refused, was answered on the PR before it was built. `lambdas` was never on
  `main`, so nothing is migrated.

  *Measured.* On `(1/2-α,α,0)` with `qx` = 0.23 planted and the start 0.003 away, `qx` comes back
  within 4 esd, `qy` is ½ − `qx` with the same esd, and `qz` stays 0. Ten lines give the vector
  that the superspace line gives at the same letters.

  *Found in review.* `set_values` accepted a q on the reciprocal lattice, such as `qz` = 1, and
  recorded it. The structure check then refused that node when the file was read, so the whole
  history and the GUI project could not be opened. The edit is now refused before it is recorded.
  A stored node that holds such a q by another route opens, and the next compile refuses the q
  by name.

  *Also since the review of 2026-12-24.* The data-support census takes its d through
  `_row_index`, and `test_cross_backend.py` has a modulated Pawley row.

  *Open.* `ModulationVector` is also the name of a class in
  `crystallography/superspace/operators.py`. Which of the two is renamed is asked on the PR.

- **2026-12-22** — A phase can now carry a real modulation vector, and a Pawley fit refines it
  with the cell. Before this, rietx placed satellites only at a rational k that could not move.

  *Done.* The stored form, the rows, the λ parameter, the refusals, the manual page and the tests.
  Built first on the seam's branch with the waves, then cut down to what the ruling allows: no
  wave, section, crenel, parity rule or superspace group is stored, and exact values of λ went
  into the line.

  *Measured.* The planted q (0.31, started +0.003 and −0.006 away) comes back as 0.30999(1) from
  both sides. The two limits above, on public patterns. With Le Bail the same planted q ended 2 to
  11 esd away.

  *Gotchas.* A reflection list keeps the index q had at its compile. Five kinds of reader took d
  from it (ticks, the reflection table, the strain report, the peak equations and some analytic
  columns) and stayed behind when λ moved. `CompiledModel._row_index` is the one to call.

  *Next.* The maintainer's review. Then a helper that scans χ² over λ, which limit 1 asks for,
  and a satellite width, which limit 2 does. Each is its own WP.
