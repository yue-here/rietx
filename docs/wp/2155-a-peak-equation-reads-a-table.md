# WP-2155 — a peak equation reads a table the user supplied

Milestone: parametric · Status: ✅ 2026-12-22 — a peak equation calls a table by name (PR #2147); Yue kept the three names
Depends on: —

## Goal

A peak equation calls a table of one variable by name, for example `G(two_theta)`, with
linear interpolation and exact derivatives through its argument. The table is data stored
with the object that holds the equation. It survives `save_instrument_profile` and
`load_instrument_profile`, and it enters the provenance hash.

## Context

**Where it comes from.** An outside request, received 2026-12-08, from a lab that fits flat
samples on a laboratory diffractometer with an area detector (Cu Kα). It came with an
acceptance harness and measured patterns of three NIST standards. The data are not for
redistribution, so nothing from them enters this repository. Write every test here on
synthetic tables. The harness location is in the maintainer's memory
(`lab-request-2026-12-tables-kernels`).

**The use case.** On a pattern integrated from an area detector, the line shift caused by a
sample displacement h is not analytic. It depends on the detector tilt and on which pixels
were integrated, so another program computes the factor on an angle grid:

```
first order:  shift(2θ) = k · h · sin(2θ) · G(2θ)
one pass:     shift(2θ) = k · h · sin(2θ) · G(2θ + k · h · sin(2θ) · G(2θ))
```

k is a constant (degrees 2θ per mm, about 5.4 here) and h refines. G has 96 nodes at 1°. A
variant weighted by where each reflection's counts fall on the detector has 190 nodes at
0.5°. The one-pass form reads G at the displaced angle. The reporter states it moves the
cell by 0.5-0.7 × 10⁻⁴ relative at h = 0.2 mm, from the geometry alone. Other uses they
name: absorption, transparency or footprint tables from a separate calculation, and a
measured resolution function.

**Today's workaround.** The table is spelled out in the expression as
`Σ gᵢ · max(0, 1 − |x − xᵢ| / Δ)`. `params/expression.py` caps an expression at
`MAX_LENGTH = 4096` characters, so only about 50 nodes fit (Δ = 2°). The reporter measures
lines misplaced by up to 1.2 mdeg at that spacing. The 190-node table does not fit at all,
and the one-pass form needs the table twice, nested. The values sit inside a string, so
they cannot be saved, compared or hashed as data.

**What the reporter asks for.**
1. Strictly increasing nodes and values of equal length, at least 2. Linear interpolation,
   end values held outside the range.
2. Callable by name in any peak equation. The argument is any expression, including one
   that calls the same table or another.
3. Exact derivatives with respect to every coefficient in the argument, using the slope of
   the current segment.
4. Owned by the object that holds the equation (instrument or phase), serialised with it
   and included in the provenance hash.
5. Named errors for an unknown table, nodes that do not increase, values that are not
   finite, and lengths that differ.
6. At least 1000 nodes without evaluation dominating the fit time.

**The seams.**
- The grammar is `params/expression.py` (WP-1964). Its functions are a closed map,
  `FUNCTIONS`, each with a forward-mode derivative rule in `Expression.gradient`; a traced
  backend differentiates `Expression.evaluate` itself. A table call binds *data*, so it is
  a new node kind rather than a `FUNCTIONS` entry. `REFLECTION_FUNCTIONS` is the precedent
  for a call bound only inside a peak equation and refused by name elsewhere. Changing what
  the grammar accepts moves `GRAMMAR_VERSION` (`"2"` today), which `capabilities()` quotes.
- The schema is `schemas/peak_equation.py` and the `peak_equations` fields on `Instrument`
  (`schemas/instrument.py`) and `Phase`. An instrument-level equation takes the `shift`
  target only (`INSTRUMENT_TARGETS`) and reads `theta` (radians) and `two_theta` (degrees).
- The provenance hash in `refine.py` (near line 2816) digests
  `instrument.model_dump(mode="json")` and the structure's. A table stored on the schema
  enters it with no new code. A test pins that a changed value changes the hash.
- `io/instrument_profile.py` holds save and load.
- Interpolation on each backend: numpy `np.interp` or `searchsorted`; jax `jnp.interp`;
  torch has no `interp`, so `torch.searchsorted` and a gather. A new op joins `_OP_NAMES`
  and every backend (root `CLAUDE.md` § Conventions), and
  `tests/test_backend_conformance.py` checks it.

**Frozen-per-stage discreteness is not touched.** The segment an argument falls in moves
during a solve as h moves. The interpolant is continuous and its slope jumps at each node.
That is the same class as `abs`, `min` and `max`, which the grammar already carries. No
frozen quantity (hkl list, windows, node counts) depends on the segment, so the segment
index must stay live.

**Tiers and validation.** Linear interpolation of a table the user declares adds no
judgement of rietx's. The feature is verified against `np.interp` and a finite-difference
derivative. The reporter's harness checks line centroids at h = 0.2 mm against a numpy
reference to 1 × 10⁻⁴° (their tests B1-B3). That is a verification on development data,
not a validation.

**Practice: not checked.** Whether TOPAS, GSAS-II or FullProf let an equation call a user
table is not surveyed. From recall, FullProf reads a tabulated instrument resolution file,
which is a fixed input and not a function inside an equation.

## Non-goals

- Spline or higher-order interpolation; tables of two or more variables.
- Tables in ties, parametric equations or `extra_components` expressions. They stay refused
  by name until a use case asks.
- An instrument-level width equation (`gauss_fwhm`, `lor_fwhm` at instrument level). The
  reporter noted it as an observation and did not ask for it.
- One-sided convolution kernels: WP-2351, which may read a table in its extent.

## Tasks

- [x] Survey practice: does any of the seven programs in `docs/practice.md` let an
      equation read a user table, and how is it spelled and stored. Save the survey there.
- [x] Decided 2026-12-22 by Yue, all three as built (handover log). Decide with the maintainer before the stored format: the type's public name (the
      sketch says `rx.Table1D`), its owner (a `tables` mapping on the holder, which lets two
      equations share one table, or a field on each equation), and the call spelling
      (`G(two_theta)` or `table(G, two_theta)`). These name the main user surface and
      change the stored format. Record each as `Decided YYYY-MM-DD`.
- [x] Grammar: the table-call node, its value and its derivative rule (segment slope ×
      the argument's derivative), the refusal outside peak equations, conformance rows in
      `docs/docs/reference/expressions.md`, and the `GRAMMAR_VERSION` bump.
- [x] Backends: the interpolation op on numpy, jax and torch, with conformance rows.
- [x] Schema: the table type and its five named refusals; `.rxt` rendering through
      `textdoc`; `help.py` entries; the `capabilities()` surface flag.
- [x] Forward model and Jacobian: an analytic column for a coefficient inside the table's
      argument, the one-pass nested form included, and a `tests/test_cross_backend.py`
      config.
- [x] Save, load and hash: a table survives `save_instrument_profile` →
      `load_instrument_profile` unchanged, and the provenance hash moves when one value
      moves.
- [x] Cost: a 1000-node and a 5000-node table on a real-size fit, the evaluation's share
      of the fit time recorded here.
- [x] Tests on synthetic tables, with obs/calc/diff PNGs to `tests/output/`.
- [x] Run the reporter's harness locally (B1-B3), its data left where it is, and record
      the per-line errors in the handover.
- [x] Skill: a reference row keyed by the table type, or "none" and why.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_expression.py tests/test_peak_equations.py tests/test_backend_conformance.py -q
.venv/bin/python -m pytest tests/test_cross_backend.py -k table -q
.venv/bin/python -m ruff check src tests examples
```

Plus the reporter's harness, run locally: `pytest -m request -k test_B` shows B1, B2 and
B3 as XPASS, and `pytest -m today` still passes.

## References

- WP-1964 (the grammar), WP-2107 (equations over a reflection), WP-2152 (an equation reads
  the wavelength).
- The outside request of 2026-12-08, held locally (see Context).

## Handover log

- **2026-12-22 (2nd entry)** — The names are settled and the WP closes. A user writes
  `rx.Table1D` for the table, puts it in `tables` on the instrument or phase, and calls it by
  their own name, as in `G(two_theta)`. Nothing changes for a saved project (docs only, PR #2521).
  - **Ruled by Yue, 2026-12-22:** "Go with your leans", his answer to a brief whose lean was to
    keep all three. Decided 2026-12-22: the type `rx.Table1D`, the owner `tables`, the call
    `G(two_theta)`. Passed over: renaming the type (`rx.LookupTable`) and the call
    `table(G, two_theta)`. Grounds in the brief: TOPAS calls a table like a function, astropy's
    type is `Tabular1D`, four fresh agents read both spellings correctly, and saved projects
    hold the names.
  - *Next.* Nothing here. WP-2351 is closed.

- **2026-12-22** — The three names were probed on fresh agents, and nothing separates the
  spellings. The names still wait on the maintainer (decision funnel, PR #2468, a ghostshift
  runner, docs only).
  - *Measured.* Four fresh Sonnet agents read a short script without the manual. Two saw
    `rx.Table1D` with `G(two_theta)`, and two saw `rx.LookupTable` with `table(G, two_theta)`.
    All four took G for the user's own table, gave the linearly interpolated value at a point
    between nodes, expected the end value to hold outside the range, wrote a nested call
    correctly and said that nothing in the table refines. Four readings of one script are a
    check for a gross misreading and cannot rank the spellings.
  - *What all four could not see in the script:* the interpolation rule, the out-of-range rule
    and the units.
  - *Practice outside diffraction* (documentation read): Modelica `CombiTable1D`, astropy
    `Tabular1D`. No diffraction program uses either name.
  *Next.* Unchanged: the maintainer rules on the names (task 2).

- **2026-12-13** — recorded by a bookkeeping PR (#2217). The table call is on `main`: Yue
  merged PR #2147 on 2026-12-11 (`2dcebc7d7`). The merge carried one commit made after the
  2026-12-09 entry, `97cb4e623`, a steward's regeneration of the skill's generated API index
  (`docs/skill/rietx/references/api.md` and its two copies) for the new `tables` field;
  it changes no code. One gotcha in that entry is struck: WP-2365 made
  `load_instrument_profile` hold every parameter the instrument carries, peak-equation
  coefficients included (`io/instrument_profile._iter_parameters` walks the schema's fields,
  pinned by `test_v02_core.test_a_loaded_profile_holds_every_calibrated_term`, read at
  `a38968482`). The WP stays open on task 2 alone: the public name `rx.Table1D`, the
  `tables` mapping as the owner, the call spelling `G(two_theta)`, and the stored format
  (grammar 3, schema 0.63) shipped as proposed and wait on the maintainer's
  `Decided YYYY-MM-DD`. Next: that ruling; a rename after it is a stored-format change.

- **2026-12-09** — A peak equation can now call a table of one variable by name, as in
  `G(two_theta)`, and the request's whole use case runs: the first-order and the one-pass
  displacement shifts, with the 190-node table that did not fit in an expression before. The
  table is data on the instrument or the phase, so it is saved with the instrument, it
  enters the re-fit key, and two equations can read one table. Interpolation is linear with
  the end values held, the derivative of a coefficient inside the argument is the segment's
  slope, and four backends agree on it. A 5000-node table costs nothing a fit's wall clock
  can see. Three names and the stored format still wait on the maintainer (PR #2147).

  *Done.* Grammar version 3: a `TableCall` node, `interp` on every backend, conformance rows
  (`docs/docs/reference/expressions.md` § Tables). Schema 0.63, additive: `rx.Table1D` and a
  `tables` mapping on `Instrument` and `Phase`, refused by name for fewer than two nodes,
  unequal lengths, a non-finite node or value, nodes that do not increase, an unknown table,
  a reserved or reflection name, and a name that is both a table and a coefficient.
  `capabilities().features["peak_equation_tables"]`; help entries; the `.rxt` comment names
  each table's node count and range; the methods text names the table. A new analytic
  Jacobian branch for an instrument shift coefficient (it took the scalar FD chain before),
  declining to the chain when a phase equation reads `two_theta` or a phase has magnetic
  satellites; `test_cross_backend.py`'s `peak_equation_tables` config holds it, with the
  one-pass nested form. The guide gains "Read a factor from a table". Practice survey in
  `docs/practice.md` § A table a peak equation reads.

  *Measured* (`.venv` in this worktree, Python 3.12.10, macOS arm64). Fast tests touched:
  `test_expression.py` 314 passed; `test_peak_equations.py` + `test_expression.py` +
  `test_cross_backend.py -k "table or peak_equations"` 111 passed, 3 skipped; the
  `-k table` cross-backend selection 7 passed, 1 skipped (no axial columns); the meta-tests
  (`test_capabilities`, `test_manual`, `test_manual_api`, the `peak_equation` guide script)
  132 passed. Cost on a synthetic brucite fit of 11 000 points, z free with scale,
  background, cell and profile, three runs each: closed-form factor 0.24-0.36 s, tables of
  96, 1000 and 5000 nodes 0.26-0.27, 0.23-0.27 and 0.26-0.32 s, all landing on the same z.
  One value-and-gradient call over 120 angles takes 90 µs at 96 or 1000 nodes and 117 µs at
  5000, so the table's share of a fit is under the run-to-run spread. The guide's fit over
  ten noise seeds: z-scores −0.8 to +2.4, mean +0.46, so the guide quotes seed 1 (−0.7).
  The reporter's harness, run locally on this tree: B1, B2 and B3 XPASS and `-m today`
  7 passed. The per-line numbers went to the shift lead only, since the lab's data are
  private. `tests.reader_output` exit 0.

  *Skill.* None. The skill has no peak-equation row to sit beside, the type's refusals name
  the fix, and the help entries for both coefficient families now say a table can be called.

  *Review.* `/code-review high --fix` found two: a child phase built by the magnetic
  carrier now refuses the parent's `tables` by name, as it refuses `peak_equations`;
  and a misspelt function of two arguments is reported as an unknown function, not as a
  table. Both fixes ran green over `test_peak_equations`, `test_expression` and
  `test_magnetic_supercell_carrier` (476 passed). The full fast selection did not
  complete in this session, so CI's run is its count.

  *Gotchas.* With attribute assignment, set `tables` before the equation that calls it: the
  holder validates on each assignment, and the refusal says so. `h` and `k` are Miller
  indices, so the request's own sketch (`k*h*...`) is refused; the guide uses `c` and `z`.
  Not fixed, for a successor: ~~`load_instrument_profile` does not hold peak-equation
  coefficients although its docstring says it holds everything~~ (fixed by WP-2365, PR
  #2152, merged 2026-12-10: `_iter_parameters` walks every field; struck 2026-12-13); a
  5000-node table adds about 100 kB to every history node.

  *For the maintainer* (WP task 2, unticked): the public name `rx.Table1D`, the owner (a
  `tables` mapping on the holder, not a field per equation) and the call spelling
  `G(two_theta)` (not `table(G, two_theta)`) were built as the WP proposed, with grammar 3
  and schema 0.63 as the stored-format change.

  Next: the maintainer rules on the three names and the format, and the PR merges or is
  renamed; then WP-2351's one-sided kernels can read a table in their extent.

- **2026-12-08** — Filed from an outside request, at the maintainer's word ("File both").
  No open WP owns it: the parametric milestone's open WPs are 1995 (soft restraints in a
  joint fit), 2103 (a joint fit's verbs) and 2106 (an equation fitted to a series
  trajectory), and none adds data to the grammar. Checked against the tree at
  `2ad1d9234`: `FUNCTIONS` has no table call and `MAX_LENGTH` is 4096. Next: the practice
  survey, then the maintainer's decisions on name, owner and spelling.
