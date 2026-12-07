# WP-2300 — A series declares each parameter, and refuses what it cannot honour

Milestone: series · Status: ✅ 2026-12-05 — rx.Declaration on both calls, PR #2032
Depends on: 2305 (the joint call's names, written once before the declaration reaches it)

## Goal

A caller declares, with globs, which parameters a series refines on each pattern and which it
holds at a value the caller supplies. A declaration of a common parameter or an equation in
the series call raises, and the message names the joint call. This is series rule 1 on the
series call, and rule 2's refusal.

## Context

**The rulings.** [`../milestones/series.md`](../milestones/series.md) § The rules is the
authority. Rule 1 (accepted 2026-11-16): each parameter is declared as one of four kinds, by
glob. The kinds are refined separately on each pattern, refined as one value common to all
patterns, fixed at a value the caller supplies, and computed from an equation in the pattern's
temperature or time. A parameter with no declaration is refined on each pattern. "The globs
work as `SharingMap` and `hold` already do." Rule 2 (accepted 2026-11-16, "Yes, two calls"):
the series call accepts the per-pattern and fixed kinds only. The joint call accepts all four.
A series never stands in for a common value by freezing one pattern's value.

Two acceptance rows of the milestone land here:

- **A fixed value stays fixed** (rules 1 and 6). On WP-2081's cold-restart fixture
  (`docs/wp/2081-batch/measure_cold_rung.py`, frame 2 forced to the cold rung) a zero shift
  fixed at 0.00797° reads 0.00797° on every pattern and every attempt, and the cell stays
  within 2 ppm of the truth. WP-2081 built this for a hold declared in `constrain`
  (2026-11-22, `sequential._keep_held_values`, test
  `test_a_hold_keeps_its_value_across_the_cold_rung`). This WP proves it again through the
  declaration.
- **The series call refuses what it cannot honour** (rule 2). A parameter declared common or
  by equation in the series call raises, and the message names the joint call. No series
  result holds a common value by freezing one pattern's.

**The surface today** (read 2026-11-22 on `f590981ab`).

- Per pattern is what the series does now: the plan frees a path on every pattern, and
  `carry` (globs) passes values from the last accepted pattern.
- Fixed is spelled with a hook: `constrain=lambda i, ref: ref.hold("instrument.zero_shift")`,
  with the value in the models passed in. `vary=False` on the models does not fix anything,
  because a plan replaces the vary flags (WP-1208); only a hold does (WP-1435). Since
  WP-2081 the hold keeps its value on the cold rung, and `SeriesEntry.held_values` records it.
- The joint call (`refine_multi`, `MultiHistogramRefinement`, `multi.py`) takes
  `SharingMap(per_histogram=[...], shared=[...])` from `params/multi.py`, fnmatch globs checked
  in that order before the default. Its default is per histogram for `instrument.*` and
  `.scale` and shared for everything else. An equation is a `ParametricEquation` (WP-1325,
  WP-1964).
- So the two calls name the same idea differently today, and the series call has no
  argument for it at all.

**Ruled: one declaration object for both calls** (the maintainer, 2026-11-23, "(d) one
object", choosing among a `hold=[globs]` argument (b), a grown `SharingMap`, and this). One
object names the four kinds by glob: per pattern, common, fixed and equation. The series call
and the joint call both take it. The series call raises on a common or equation declaration
and names the joint call, which the milestone's approved acceptance row needs (2026-11-18):
under (b) the series call would carry arguments that exist only to raise. The joint call's
`SharingMap` is replaced by the object rather than kept beside it, since rietx's users are few
and in direct contact. Settled by Claude with the brief, and open to the maintainer's
reversal:

- A parameter left undeclared keeps each call's default today: per pattern in a series, and
  in the joint call shared except `instrument.*` and `.scale`. One default for both would
  change the joint call's default for every user.
- "Fixed" takes its value from the models passed in, as `hold` does. The object carries globs
  only.
- The stand-in mistake (a fixed declaration meant as a common value) runs in silence under
  any shape. Series rule 2 names it as the observation that reopens the two-call ruling, and
  DESIGN Rule 4 does not reach it, since the call can honour what was written.

**The names** (chosen 2026-11-23 against DESIGN Rules 4 and 5, at the maintainer's request:
"check against our rules and choose the best option"):

```python
rx.refine_multi(patterns, s, insts,
                declare=rx.Declaration(per_pattern=["phases.*.scale"],
                                       shared=["phases.0.cell.*"],
                                       held=["instrument.*"],
                                       parametric=[rx.ParametricEquation(...)]))
```

- `shared` and `parametric` keep the joint call's words for the same jobs (Rule 5, convention):
  `SharingMap.shared`, and `refine_multi(parametric=...)`. "Parametric" is also the
  literature's word (Stinton & Evans 2007). The literature's term for a shared parameter is
  "global", which Python reserves, and TOPAS's `local` is one program's keyword (Rule 5,
  conflicts).
- `per_pattern` replaces `per_histogram`. "Histogram" is GSAS's word, and both calls take
  `PatternData`. The joint call's `hist.N.` dot-path scope becomes `pattern.N.` (the
  maintainer, 2026-11-23, "Rename, with refusal"), built in WP-2305. No stored file holds these paths, since
  a joint fit keeps no history or project. A path or glob that still starts with `hist.`
  raises and names `pattern.`, because an old plan glob would otherwise match nothing in
  silence (DESIGN Rule 4). WP-2305 also renames the joint call `refine_joint` and
  `JointRefinement`, so the calls below are written in its names once it lands.
- `held`, not `fixed`: the kind is built on the hold (WP-1435), and its record already says
  held (`Entry.held`, `SeriesEntry.held_values`, `held_because`). A field named `fixed` would
  read as `vary=False`, which a plan overrides. That is the likeliest misuse (Rule 4), and
  this WP inherits it.
- `Declaration` and `declare=`: no existing name covers four kinds, and `SharingMap` would
  call a held parameter and an equation shared. Series rule 1's accepted text says each
  parameter "is declared", and no public name uses the word.

**Practice** (`docs/practice.md` § Sequential refinement). GSAS-II, FullProf, TOPAS and
EasyDiffraction keep the fixed flag on the parameter and honour it on every pattern of a
series. GSAS-II spreads flags across histograms with "Copy flags". One refined number across
patterns is a joint fit in every program: TOPAS's top-level parameters across `xdd`s,
FullProf's multi-pattern PCR, GSAS-II's multi-histogram refinement (recall). No program
surveyed refuses a shared parameter in its sequential mode, since none has one there to
refuse (inferred).

**Tier.** The declaration is a caller's statement and its default (no declaration) is
today's behaviour, which the maintainer kept on 2026-11-16. So its default row is `caller`
while that holds (`_audit.py` docstring). The refusal is no heuristic.

**Related.** WP-2081 (the discussion; question 4 built); WP-2301 (the typical temperature
preset bundles this WP's declarations, rule 4); WP-2103 (a joint fit starting from a series
result, rule 2's other half); WP-1325 and WP-1964 (equations on the joint call); WP-1435 (the
hold); WP-1441 (`constrain`).

## Non-goals

- New behaviour for the common and equation kinds on the joint call: they exist there
  (`SharingMap`, `ParametricEquation`). This WP changes only how the joint call is told
  (ruled 2026-11-23).
- A start from a series result (WP-2103).
- The preset and the documentation route (WP-2301).

## Tasks

- [x] The maintainer's ruling on the vocabulary's shape (§ Context, "Ruled"), recorded with
      his words.
- [x] The names for the object, its argument and its four fields (§ Context, "The names").
- [x] The joint call takes the object in place of `SharingMap`.
- [x] The declaration on `SequentialRefinement.fit` and `refine_sequential`: per pattern
      (the default) and fixed, the fixed kind held on every pattern and every rung.
- [x] The refusal: a common or equation declaration raises before the first fit, naming the
      joint call; the acceptance row's test.
- [x] The acceptance row "a fixed value stays fixed" through the declaration, on WP-2081's
      cold-restart fixture.
- [x] Audit rows for the new defaults (`DEFAULT_SEATS`), `help.py` entries, the manual's
      `reference/series.md`.
- [x] Tests + obs/calc/diff PNGs to `tests/output/`.
- [x] Skill: the `constrain` bullet of `references/series.md` gives way to the declaration;
      the hold stays documented for what the declaration does not cover.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_sequential.py
.venv/bin/python docs/wp/2081-batch/measure_cold_rung.py
.venv/bin/python -m pytest tests/test_audit_table.py tests/test_help.py tests/test_manual_api.py
```

## References

- [`../milestones/series.md`](../milestones/series.md) § The rules, § Acceptance.
- `src/rietx/sequential.py` (`fit`, `_fit_one`, `_keep_held_values`),
  `src/rietx/params/multi.py` (`SharingMap`), `src/rietx/refine.py` (`Refinement.hold`).
- `docs/practice.md` § Sequential refinement.

## Handover log

- **2026-12-05** — The release note this close owed is staged (close-only bundle, PR #2039).
  PR #2032 merged at `d576dc90e` with no fragment, so the 1.14.0 notes said nothing of the
  break. `docs/releases/unreleased/2032.code-to-check.md` gives a joint-fit caller the
  migration: `sharing=SharingMap(per_histogram=, shared=)` becomes
  `declare=rx.Declaration(per_pattern=, shared=)`, `parametric=` moves into the same object,
  and each old name raises naming its replacement. It also says a glob is now checked before
  the fit, where `SharingMap` let an unknown path pass. `2032.new.md` announces the series
  call's `held` kind. `python -m tests.release_notes --check` places both. The status stays
  ✅, and nothing is next.

- **2026-12-05** — built and closed (a ghostshift runner, PR #2032). A caller now writes
  one `rx.Declaration` to say, by glob, which parameters each pattern refines, which the
  patterns share, which are held at the caller's values, and which an equation computes. The
  joint call honours all four. The series call honours the per-pattern and held kinds, and
  refuses the other two before any fit, naming the joint call. A zero shift held this way
  reads its calibrated value on every pattern of WP-2081's cold-restart ramp, and the cell
  stays within 2 ppm of the truth. Nothing changes for a caller who declares nothing.

  *Done.* `rx.Declaration` (`schemas/declaration.py`): four fields, a single string taken as
  one glob, `fixed`/`per_histogram`/`common`/`global` refused naming the right field, a
  `pattern.N.`- or `hist.N.`-scoped glob refused naming the bare path. `refine_joint` and
  `JointRefinement` take `declare=`; `sharing=` and `parametric=` raise `TypeError` naming
  it, and `rx.SharingMap` raises `AttributeError` naming it (the class stays internal in
  `params/multi.py`). The joint call's `held` marks `Entry.held` in every pattern's table
  (`joint._hold_declared`). `SequentialRefinement.fit(declare=)` (and `refine_sequential`)
  composes a hold after the caller's `constrain` hook, so WP-2081's cold-rung keeping and
  `SeriesEntry.held_values` come with it. `refine._check_declaration` is the one check both
  calls make before any fit: an unknown literal raises, a glob matching nothing warns, a path
  both held and per_pattern/shared, or held and an equation target, is refused. Audit row
  `SequentialRefinement.fit:declare` (`caller`). Every joint caller in tests, examples, the
  manual, `help.py` and messages converted (one lane). `reference/series.md` gains "Each
  parameter's kind"; the skill's `constrain` bullet gives way to a `declare` bullet.
  `docs/wp/2081-batch/measure_cold_rung.py` gains the `declared_forced` arm. No `help.py`
  entry was added: its vocabularies are parameters, flags, stage fields, reader options and
  preset fields, and a declaration's fields are none of these.

  *Measured* (macOS arm64, worktree `.venv`, `[dev]`). `measure_cold_rung.py`,
  `declared_forced` arm, zero shift held at the free arm's frame-0 value 0.0079744°: frames
  0-3 read it exactly; cell a −1.8, −2.0, −1.9, −2.0 ppm (the hook arm reads the same).
  Tests, the fourteen touched files under `-m "not slow"`: 859 passed, 1 skipped, 1 failed
  (`test_docs_consistency`: ROADMAP § Unscheduled needed its index link once WP-2335 was filed;
  fixed, rerun green). The whole fast selection did not run locally: six other runners' suites
  were queued ahead on the machine's suite lock, so CI's matrix is its gate. Eleven tests
  added (`tests/test_declaration.py` 10, `tests/test_sequential.py` 1), 15.0 s in all on this
  machine, the dearest the series acceptance row at 6.6 s. Lanes: one (`lane: joint-callers
  ~30`, 101 tool uses); `session_usage.py lanes` found no transcript for this runner's
  session, so it is unmeasured.

  *Inherited, pruned.* The joint names (WP-2305) were consumed. #1556's score statistic for a
  held value moved to WP-2301, whose preset is the first route that holds the instrument. The
  `set_vary(False)`-then-fit trap on a single fit moved to a new WP-2335: no open WP owned it,
  and WP-2302, which found it, is closed. The page cap: `reference/series.md` rendered at
  49 970 of 50 000 characters after three dated measurement sentences were cut (the
  round-robin "single"/"stages" Rwp ratios, the fluorapatite carried/fresh Rwp, the
  round-robin iteration counts, compressed to one sentence). The next addition splits it.

  *Settled by Claude, checked blind (all seven picks agreed).* (1) A path both held and
  per_pattern/shared is refused rather than read as two axes or a carve-out (Rule 1, an open
  reading is surfaced). (2) per_pattern is read before shared, as `SharingMap` did (convention;
  the checker's lean). (3) `sharing=`/`parametric=` raise naming `declare=` ("Rename, with
  refusal"). (4) A scoped glob is refused at construction (Rule 4). (5) The page cap met by
  trimming measurements, not a split (checker's lean). (6) The two inherited items folded
  into WP-2301 and a new WP-2335, not built or brought. (7) Four misnamed fields refused
  (close call against `fixed` and `per_histogram` only).

  *Generality.* The `generality-review` judge's verdicts and its "what would change" lines,
  unedited; its per-question tables are left out for length.
  `SequentialRefinement.fit:declare` (caller): **holds**. "What would change the verdict: a
  default path, such as the GUI series route or WP-2301's preset, passing a `Declaration`."
  `PEAK_EQUATION_SHARED_ACROSS_WAVELENGTHS` wording: **holds**; it named a stale sibling,
  `PARAMETRIC_OUT_OF_RANGE`'s evidence, now reworded. 3a, the held overlap refusal: **weak**.
  "What would change the verdict: a written reason in the WP for refusing the joint call's
  held∩per_pattern, or a reading that honours it." *Author:* the refusal stays, because in the
  joint call too `held=["instrument.*"], per_pattern=["instrument.zero_shift"]` most likely
  means a carve-out, and honouring "hold each pattern's own value" would hold zero shift in
  silence; the dead end is recorded under *Gotchas*. Its missing test (a held equation target)
  was added. 3b, per_pattern before shared: **weak**. "What would change the verdict: a
  warning naming each path that both lists match, or a WP line saying why this overlap settles
  by order when the held overlap raises." *Author:* the two lists answer one question (one
  value or one per pattern) and an order is what lets a caller write an exception to a broad
  glob, which `SharingMap` documented; a held overlap answers two questions at once and has
  two readings. 3c, a held path spans by the default split: **holds**. 3d, the hold after the
  hook: **holds**; its missing test (a hook beside a declaration) was added.

  *Review* (`/code-review high --fix`): seven findings, six fixed. The skill's series
  reference still wrote `refine_joint(parametric=...)`; the joint call skipped checking a
  misspelt `vars.` glob, which it can check since its tables hold every variable; the series
  checked its globs against the unmerged structure while each pattern's hook runs merged;
  three wording nits. Declined: the empty-match warning's stack level points one frame off
  through the functional wrappers, and threading a level through two constructors to move
  it was judged out of proportion.

  *Gotchas.* A joint call cannot hold a sample path at different per-pattern values: held
  spans by the default split, and per_pattern beside held is refused, so the two refusals
  point at each other (the judge's 3a). No case needs it yet; the fix is to read
  held+per_pattern as "hold each pattern's own value" in the joint call only, which needs the
  carve-out misreading weighed again.

  *Next:* none in this WP. WP-2301 (the preset) is unblocked but for the preset's name.

- **2026-11-22** — created (a ghostshift runner, in WP-2081's session). The series rules
  ruled on 2026-11-16 say how a caller declares each parameter, and nothing on the series call
  spells it yet. No open WP owned rule 1's declaration on the series call or rule 2's refusal:
  WP-2103 owns the joint call's verbs and its start from a series result, and WP-2081 was the
  discussion. The two are one seam (the series call's signature) and one decision (the
  vocabulary), so they are one WP. Facts above checked on `f590981ab`.

  *Next:* put the vocabulary question to the maintainer.

- **2026-11-23** — the maintainer ruled the declaration's shape: one object for both calls
  ("(d) one object"). Recorded in § Context with the three calls settled alongside it. Read
  first: DESIGN Rule 4's misuse test (amended 2026-11-23) does not decide the shape, since it
  reaches only literals and patterns a call cannot honour; series.md § Acceptance's refusal row
  does. Facts checked on `bacb7d58b`.

  *Next:* the maintainer's names, then the build.

- **2026-11-23** — names chosen at the maintainer's request, against DESIGN Rules 4 and 5:
  `rx.Declaration(per_pattern=, shared=, held=, parametric=)`, taken as `declare=` by both
  calls. Grounds in § Context. The alternative weighed was `rx.Sharing(..., shared=,
  parametric=)` under `sharing=`, the smaller rename for joint-fit users; it names two of the
  four kinds wrongly.

  *Next:* the build (the tasks below the names).

- **2026-11-23** — the maintainer ruled the joint fit's `hist.N.` scope renamed `pattern.N.`,
  with the old prefix refused ("Rename, with refusal"). An earlier note here said the rename
  would change a stored format; it was wrong, since a joint fit stores none. Whether
  `MultiHistogramRefinement` is renamed too is still open for the maintainer.

  *Next:* the build.

- **2026-11-23** — the `hist.` rename task moved to WP-2305, filed the same day with the
  joint call's other renames (`refine_joint`, `JointRefinement`, "pattern" in prose), which the
  maintainer handed to Claude ("you make the calls"). This WP now depends on it.

  *Next:* WP-2305's build, then this one.
