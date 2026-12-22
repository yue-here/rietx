# WP-2345 — a solve scored against several patterns at once, X-ray and neutron

Milestone: unscheduled · Status: ✅ 2026-12-22 — several patterns in one search, PR #2460
Track: Data and metadata in, a structure out
Depends on: — (1997 soft: the solver on main, whose entry point this widens)

## Goal

`solve_structure` scores one search space against several (cost, instrument)
terms, each at its own radiation, on its own reflection list and with its own
closed-form scale. One term gives today's single-pattern answer bit for bit.

## Context

From issue #2085 (mustachefeeling, 2026-12-08), a proposal with a measurement
and no code in the repo (the reporter ran a script outside it).

**Why.** X-rays and neutrons see different atoms: O beside Pb, H, Li, and
cations of near-null scattering length or neighbouring Z are seen well by one
probe and poorly by the other. Refinement already fits several patterns at
once; the solve does not.

**Checked against the tree at `9b9880b64`** (the issue measured
`be05e4760`): `solve_structure` (`solve/workflow.py`) takes one `cost` and one
`instrument=`; `JointRefinement` (`joint.py`) is the refinement's joint fit,
and its `fit()` takes `weights=`, one positive number per pattern, default 1.
No open WP owns a multi-pattern solve: WP-1997 builds the single-pattern
solver, WP-2342 the fragment slots, WP-2343 a pore term in the cost.

**The reporter's options for weighting the terms**, status quo first:
status quo (one pattern per search); (a) a plain σ-weighted sum,
J_data = Σ χ²_k with floor Σ floor_k, as `JointRefinement` weighs its
patterns; (b) a floor-normalised sum, Σ χ²_k / floor_k times the mean floor;
(c) declared per-pattern `weights=`, default 1. **His measurement**: PbSO₄,
X-ray (Cu Kα₁,₂) and CW neutron (1.909 Å) from `tests/data/gsas2_pbso4.gpx`,
each cost from a rietx Pawley fit, Pb and S held, O3-O5 searched (7
coordinates), 8 seeds per arm. Both (a) and (b) placed every O within 0.1 Å
of the file's refined O in 8 of 8 seeds (largest distance 0.006 Å and
0.005 Å), so this case does not separate them. One pattern through the joint
path gave today's J bit for bit, at 64 random structures and through a whole
tempering seed.

**Settled 2026-12-08 by Claude under Rule 5 *Convention*: (a), with (c)'s
`weights=` hook at default 1.** The weighting job already has a shape in
rietx, `JointRefinement`'s σ-weighted sum with per-pattern weights of 1, and
the measurement does not separate (a) from (b), so no number argues for
departing from it. A weight other than 1 needs its own evidence, never an Rwp
comparison (Rule 4, *a new default*). Each term's χ²/floor is reported beside
the total, which is what shows a high-count pattern with profile misfit
dominating the search. Reopen if a case is found where (a) fails and (b)
succeeds; the reporter names its shape (a high-count pattern that misfits, or
a light atom one probe barely sees).

**Prior art.** FOX solved PbSO₄ by a multi-pattern global optimisation,
X-ray plus neutron, its cost combining each pattern's own cost
(Favre-Nicolin & Černý 2002, *J. Appl. Cryst.* 35, 734, § 5.1 and Table 1).
FOX is GPL: concepts only. Surveyed 2026-12-22, `docs/practice.md` § Several
patterns in one structure-solution search: FOX and TOPAS both add one cost per
pattern and ship no balancing rule, and TOPAS's own tutorial leans on one
pattern by a factor the user types after reading each pattern's Rwp. That is
the shape settled above. The 2002 paper itself is not held and was not read.

## Non-goals

- A time-of-flight bank as a term. No `SolveCost` can be built from a bank,
  since it needs the derivative bases the bank model refuses, and the solve
  reads a bank's source as X-ray (#2075, folded into WP-1997).
- Terms over different cells or phases. Another space group and another setting
  are refused by name. Two cells of one group and setting are reported, one per
  pattern, and not judged (settled 2026-12-22, § Handover log).

## Tasks

- [x] Practice survey: how FOX, TOPAS and the literature weigh several
      patterns in a global search; into `docs/practice.md`
- [x] The joint search problem: several (cost, instrument) terms on one
      search space, J_data the σ-weighted sum, `weights=` default 1, each
      term's χ²/floor reported beside the total; costs of different space
      groups or settings refused by name, each pattern's cell reported
- [x] Tests: one term gives today's J and candidates bit for bit; the sum
      equals the single costs evaluated apart, at random structures; PbSO₄
      X-ray plus CW neutron from `tests/data` places every O within 0.1 Å in
      8 of 8 seeds; a seeded simulated case where one probe's Δχ² for a
      light-atom move is below a stated bound and the joint search places the
      atom, with the other probe alone as the positive arm; the refusal
- [x] Skill: none while `solve_structure` is unexported. The row it needs at
      export, naming the joint terms, is in WP-1997's `### Inherited`

## Acceptance

The issue's acceptance arms pass as tests.

```sh
.venv/bin/python -m pytest tests/test_solve_engine.py tests/test_solve_patterns.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #2085; #562 (the solver's scope); #2075 (a bank's source).
- Favre-Nicolin, V. & Černý, R. (2002). *J. Appl. Cryst.* 35, 734-743.
- WP-1997 (the solver on main).

## Handover log

### 2026-12-22 — several patterns in one structure search (PR #2460)

A structure search can now be scored against an X-ray and a neutron pattern of one specimen at
once, so each atom is placed by the probe that sees it. On a simulated cell with one lead and one
hydrogen, the X-ray pattern alone put the hydrogen more than 1 Å wrong in every run, and the two
together placed it within 0.1 Å in every run. With one pattern the search gives the same answer it
gave before, to the last bit. The search is still not part of the public package.

**Done.** `solve_structure` takes lists for `cost=` and `instrument=`, one instrument per cost, and
`weights=`, 1 each by default. `solve/patterns.py` lays the reflection lists end to end, so the
temper loop, the polish and the kernels are unchanged. The answer gains
`StructureCandidate.pattern_chi2_ratio` and `SolutionResult.patterns`, one record per pattern with its
radiation, weight, χ² floor, reflection count and cell. Refused by name before any unit runs: another
space group, another order of the axes, a cost given another pattern's instrument (also with one
pattern), unequal lists, a weight that is not positive.

**Measured** (arm64 macOS, `[dev]` venv).

- On current main merged in: the solver's tests and the tree-wide checks, 2082 passed and 2 skipped
  (`-m "not slow"`); the solver's slow rows, 6 passed. The whole fast selection did not run here,
  since other suites held this machine for over an hour. CI runs it on the PR. 13 tests are new, 12
  of them fast.
- PbSO₄, X-ray Cu Kα and neutron 1.909 Å, Pb and S held, 1000 sweeps: every O within 0.016 Å of the
  single-crystal position in 8 of 8 seeds. χ² over floor is 1.81 for X-ray and 4.85 for neutron.
  Either pattern alone also finds it in 8 of 8, so this row does not show the gain.
- The same with Pb and S free, 2000 sweeps, one run, no test: 7 of 8 seeds together, 4 of 8 with
  X-ray alone, 4 of 8 with neutron alone.
- The simulated Pb-H cell: over 200 random hydrogen positions the X-ray χ² moves by 8.1 at most.
- Separate Pawley fits of the PbSO₄ pair give cells 0.21 % apart.
- Each check was broken once on a copy of `src/`, and its test failed each time (14 of 14).

**Settled by Claude, checked blind** (`decision-check`, 2026-12-22).

- How the caller passes several patterns: two lists and `weights=`, as `JointRefinement` does. The
  checker agreed (lean). Alternatives: a list of (cost, instrument, weight); the cost carrying its own
  source, which WP-1997 weighs before export.
- Two cells of one group and setting are reported and not judged. The checker picked a 1.5 % bar,
  ConQuest's default for a database search. The generality judge then found no tier for it, and named
  a refiner it would refuse wrongly, with a molecular crystal measured warm and cold. The register's
  trigger on tuned thresholds expects a field, and demoting to one is not brought. This narrows this
  WP's own text, "costs of different cells are refused".
- A cost given the wrong instrument is refused by probe, and by wavelength where another listed
  instrument is nearer. The checker would ask the wavelength only where it changes a number. The code
  review showed it always does, since the answer names each pattern by its wavelength.
- The answer's shape: one record per pattern. The checker's pick over Claude's three parallel lists,
  because `RefinementResult.patterns` is already a list of records.

**Ruled by Yue, 2026-12-22**: the solve checkpoint's stored format moves from
`rietx-solve-checkpoint/1` to `/2`. The records now hold each pattern's χ². The file only resumes an
interrupted run. A `/1` file is refused with both format strings and the advice to delete it, and
`test_a_checkpoint_of_the_old_format_is_refused` makes that call.

**Reviews.** `/code-review high` found three defects, each fixed: a P n m a cell whose a and c cross
between two temperatures was refused; two swapped neutron instruments passed and were mislabelled in
the answer; the docstring promised to catch every change of setting. A basis change that keeps the
reflection list, such as β for 180° − β, passes, and the docstrings say so.

**Gotchas.** PR #2108 (conflicting today) edits the same seam. After whichever lands second, its check
that a cost's list fits the group must run over `JointCost.costs`, and any `PolishedState` it builds
must fill `chi2_patterns`. Both are in WP-1997's `### Inherited`.

**Next.** Nothing here. WP-1997 exports the search and writes the skill row.

**Generality** (the judge's report, unedited but for its headings; it read the tree at `56e217967`). Answers to what fails:
`SAME_CELL_RTOL` is removed. `weights` is tier 2, ambiguity 3, as asked. `disagreement` compares every
pair, with a three-cost test. `mispaired`'s docstring asks for the fitted instrument and names what
it does not catch.

*`rietx.solve.patterns.SAME_CELL_RTOL` (two patterns' cells count as one up to 1.5 % per axis)*

**Verdict: `fails` as tier 2. As tier 3 the number is sensible but `weak`.** The case for some check is stronger. The case for this tier and this exact number is not made.

**It goes to the maintainer whatever my verdict.** The constant sets when the package refuses, and CONTRIBUTING.md § A heuristic needs its tier reserves "a constant that sets the threshold of a warning or an automatic action" for him. No text I found names a refusal as an automatic action; that is my reading. The nearest precedent, `rietx.solve.chemistry.OCCUPANCY_MAX_DENOMINATOR`, also gates a refusal, and is tier 3 with a dated approval.

**The search-heuristic exception does not apply.** The number does not decide where the search looks or when it stops. If it is too loose it admits a wrong cell, and the search then reads complete on bad input.

| Question | Author's answer | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "two patterns' costs are refused as different cells past 1.5 % on an axis (or on the metric's off-diagonal terms in the same units)" (row) | Correct. It also sets an angle bar: about 1.7° near 90°, from Δcos γ / 2 ≤ 0.015. The row does not say so and gives no source for it. | weak |
| 2. Ambiguity | none given (not required on a constant row) | Kind 1 for a clearly different cell. Near the bar, whether two temperatures count as one structure depends on facts outside the pattern (kind 3). | weak |
| 3. Case against | It names what passes unseen: permuted axes within 1.5 %, or another phase of the same group. | It names no wrong *refusal*. Example: a molecular crystal, X-ray at room temperature and neutron cold, with one axis expanding more than 1.5 %. That user has no override, and the message's advice ("the same phase, in the same setting") does not help. Inside the bar, the cell difference is not reported anywhere in the answer. "Costs no accuracy" is true of the \|F\|² arithmetic only: the search still assumes the same fractional coordinates at both cells. | the stronger side on the exact value |
| 4. Case for | "separate Pawley fits: 0.21 % apart" on Hill's PbSO₄ (row, docstring) | A swapped setting would be searched to the end and give a wrong answer, so refusing before any work is cheap protection. A test covers it (`test_costs_of_another_cell_or_group_are_refused_by_name`). The 0.21 % appears only in the row and the docstring; no test prints it and the handover log has no entry for it. | the stronger side on having a check |
| 5. Tier | tier 2, on ConQuest's default | **Tier 3.** ConQuest is not one of the seven named programs. Its guide says why 1.5 % was "selected" and shows no test. § The rule says "a printed value is the row's source and does not move it to tier 2". The use also differs: ConQuest retrieves database hits, this refuses a run. `docs/practice.md` says none of the programs it surveyed states such a rule. I did not open the ConQuest guide. | fails |
| 6. Families | one: Hill's PbSO₄ | One family, already run, so development data. Two more are needed, or the row must say they do not exist. A second pair is on disk: the Nd₂Ru₂O₇ specimen, synchrotron and neutron (`tests/data/README.md`, about lines 347-378). The simulated case tests 0.9× and 1.1× of the bar, which checks the code and not the value. | weak |
| 7. What says it fired | a `SolveRefused` message with both cells and the percentage | Good when it refuses. Just over the bar it can print "1.5 % apart where 1.5 % is the most", because the gap is rounded to two digits. When it admits, nothing is recorded. | weak |

Also correct in the row: "another space group is still caught, exactly" holds only where the two d-ranges overlap. The module docstring says this and the row does not.

**Tier-3 text, ready to paste** (the date is his; do not use `approved_by="checked"`):

- `tier=3`
- `evidence`: "disagreement(): solve_structure refuses several costs before any unit runs where a later cost's cell differs from the first's by more than 1.5 % on an axis, or by 0.03 in the cosine of an angle (about 1.7 deg near 90 deg; the angle bar follows from the metric form and has no source of its own). The length is borrowed from ConQuest's default for a Cambridge Structural Database cell search (User Guide 2020.1, section 12.2.1: 1.5 % of the longest axis, 'to allow for typical experimental errors, and for the average difference in cell dimensions observed between determinations at room and reduced temperatures'). That guide states a reason and no test, and ConQuest is not one of the seven programs. docs/practice.md found no such rule in the programs it surveyed. Measured on one family, development data: Hill's PbSO4 X-ray and neutron pair, separate Pawley fits, 0.21 % apart. Injected cases: tests/test_solve_patterns.py, a cell with a and c exchanged is refused, and one scaled by 0.9 and 1.1 times the bar is admitted and refused. Another space group is caught by the reflection lists only where the d-ranges overlap."
- `grounds`: "Judgement ground: no competent refiner searches one set of coordinates against two different cells, and the refusal costs no work. Dissenter: patterns of one phase at two temperatures whose axis moves more than 1.5 %; no override exists. Mechanical ground: pending, one family of three. It fails by admitting one group's cell with permuted axes within 1.5 % of each other, or another phase of the group that close. Read only when a caller passes several costs; nothing in src/ calls solve_structure and rietx does not export it (grep, 2026-12-22)."

Tier 3 needs a dated approval to pass `test_an_audited_row_carries_its_evidence`, so this row holds the PR until he rules, or until the number is removed. One way to remove it is to refuse only where a permutation of the axes fits better than the order given, and to report the cell difference otherwise. That needs no tolerance, as in the wavelength test.

Evidence that would change the verdict: two more unrelated two-pattern pairs measured, and each pattern's cell or cell difference recorded in `SolvePattern`.

*`rietx.solve.workflow.solve_structure:weights` (default `None`)*

**Verdict: `weak`.** The default is right and the case for it is stronger. The tier should be 2, not `caller`.

| Question | Author's answer | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "None leaves every pattern's chi2 as its own sigma gives it" (row) | With one pattern, nothing. With several, `None` becomes 1.0 for each, and that sets which pattern steers the search. | weak |
| 2. Ambiguity | 1 | Kind 1 fits the statistics: independent data sets add their χ². Competent people still weight otherwise, for systematic errors that σ does not state. Kind 3 is the closer fit. | weak |
| 3. Case against | none given in the row | Dissenters are named in the author's own survey. FOX's FAQ prefers a normalised cost, and TOPAS's Durham tutorial offers a factor of 10 on the neutron weights "for roughly equal contributions". Situation: a high-count X-ray pattern that misfits beside a weak neutron one. | dissent real |
| 4. Case for | TOPAS sums the same way, and so does `JointRefinement` | Confirmed at `joint.py:2424`. The issue's PbSO₄ runs gave 8 of 8 seeds under both the plain and the normalised sum, so no measurement argues for departing from convention. | stronger side |
| 5. Tier | caller | `caller` requires that "the package chose nothing inside it that moves the answer". § The rule adds that "a number with a default used once the switch is on does not" qualify. The switch here is the list of costs, and weight 1 is that number. TOPAS's default supports **tier 2** (checked in its manual, per `docs/practice.md`). A dissenter does not move a default off tier 2, and a tier-2 default needs no dated approval. | fails on tier only |
| 6. Families | not applicable | One case (PbSO₄), which does not separate the two options. | n/a |
| 7. What records it | `SolutionResult.patterns`, `pattern_chi2_ratio` | Both confirmed. Tests cover the weights, the ratios, the sum and the checkpoint. | holds |

**Suggested change**: `tier=2, ambiguity=3`. Open the evidence with "read only with several costs: None weights each pattern 1, the sigma-weighted sum TOPAS minimises by default (Technical Reference 5, section 9.11.1.1; checked, manual). GSAS-II's search takes one pattern. FOX adds its patterns' costs too, but its FAQ prefers a normalised cost (dissenter)." Then keep the author's sentences on recording and `JointRefinement`.

Evidence that would change the verdict: a ruling that a weight of 1 counts as an off state. A case where the plain sum fails and the normalised sum succeeds would reopen the default itself.

*`OTHER_RECORD_FIELDS`: `rietx.solve.solution.SolutionResult.patterns`*

**Verdict: `holds`.** The field reports inputs and measured quantities, and no action.

| Question | Author's answer | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | nothing (the listing is the claim) | One row per pattern: radiation, weight, χ² floor, reflection count. No threshold or verdict. | holds |
| 2. Ambiguity | not applicable | not applicable | n/a |
| 3. Case against | none given | none found | n/a |
| 4. Case for | "which ratio is which pattern's is in the answer, not in the caller's memory" (test comment) | Agreed. It matches `chi2_floor` and `n_reflections`, already on the list. | holds |
| 5. Tier | not applicable | not applicable | n/a |
| 6. Families | not applicable | not applicable | n/a |
| 7. Empty state | "`None` in an answer written before WP-2345" | An honest empty state. | holds |

It omits each pattern's cell; see the first item.

Evidence that would change the verdict: a member of `SolvePattern` that reports something the package did, such as a rescaled weight.

*`disagreement`: every later cost is compared with the first only*

**Verdict: `weak`.** The case against is stronger, and the fix is small.

| Question | Author's answer | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "Every later cost is compared with the first" (docstring) | The first pattern in the caller's list becomes the reference. Nothing tells the caller that order matters. | weak |
| 2. Ambiguity | none given | Kind 1: whether the costs agree should not depend on list order. | none given |
| 3. Case against | none given | With three patterns at 0, +1.4 % and −1.4 %, the order given passes with two cells 2.8 % apart. Put the +1.4 % one first and the same set is refused. Patterns 1 and 2 can also differ in space group outside pattern 0's d-range, unseen. The module docstring says "every cost has to describe one cell". | stronger side |
| 4. Case for | none given | With two patterns, first-only is complete. No cost argument is given, and pairwise checks are trivial beside a search. | none found |
| 5. Tier | none given | Comparing all pairs would be plain arithmetic (tier 1). | none given |
| 6. Families | not applicable | No test passes three costs. | none given |
| 7. What says it fired | the refusal names the pattern | Good, though always relative to pattern 0. | holds |

**Suggested change**: compare every pair (`itertools.combinations`), and test one set of three costs in two orders. It needs no audit row.

Evidence that would change the verdict: that change, or a stated reason why pattern 0 is the reference.

*`mispaired`: refuses a cost given another pattern's instrument*

**Verdict: the probe test `holds`. The wavelength test `holds`, with one false refusal to document.** The case for acting is stronger.

| Question | Author's answer | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | Refuses where "the probe differs, or another of the instruments has a first wavelength nearer the cost's than its own does" (docstring) | Matches the code. The probe test also applies to a single cost, so an old single-pattern call with the wrong probe is now refused. | holds |
| 2. Ambiguity | none given | Kind 1. | agrees |
| 3. Case against | "neither with a tolerance"; the wavelength test is asked only where one source has f′ and f″ | Probe: none found. Wavelength: two X-ray patterns at nearly equal wavelengths, passed in the right order with *nominal* instruments, where one cost carries a *refined* wavelength nearer the other's. That is refused with a message blaming the order. Passing the fitted instruments avoids it. | small |
| 4. Case for | "nothing in the answer would say so" (docstring) | An X-ray cost scored with neutron scattering lengths gives a wrong structure in silence. The test makes this mistake with two costs and with one (`test_a_cost_given_another_patterns_instrument_is_refused`). | stronger side |
| 5. Tier | none given | The probe test is a recorded fact (tier 1). The wavelength test is a nearest match with no tuned number. | holds |
| 6. Families | not applicable | Simulated Cu Kα and Mo Kα, swapped and unswapped, and the same swap allowed without dispersion. | holds |
| 7. What says it fired | the refusal names the pattern, both wavelengths and the fix | Good. | holds |

It does not catch a single cost given the wrong X-ray wavelength, or a wrong instrument when no listed one is nearer. The docstring should say so, and should ask for each fit's *fitted* instrument.

Evidence that would change the verdict: a correctly ordered pair, at wavelengths a real experiment uses, that is refused when given its fitted instruments.

- **2026-12-08** — created, from the 2026-12-08 second issue triage (issue
  #2085). Checked against the tree at `9b9880b64`: `solve_structure` takes one
  cost and one instrument; `JointRefinement.fit` weighs patterns at 1 by
  default. No open WP owns it: WP-1997 builds the single-pattern solver and
  fences nothing joint in or out, WP-2342 is fragments and WP-2343 a pore
  term. The weighting was settled by Claude under Rule 5 *Convention*
  (Context). Next: the survey.
