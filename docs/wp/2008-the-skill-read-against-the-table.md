# WP-2008 — The skill slimmed to the API, the feedback surface and sourced traps

Milestone: generality · Status: 🔄 2026-12-23 — the series calls have their own index page, `api-series.md`; kind (d) in judging waits on PR #2268, and in history on nothing since #1596 merged
Track: The prose
Depends on: 2001, 2002, 2003, 2004 (2005, 2006, 2007 soft: those three move few skill rows)
Priority: P3 2026-10-18 — down a rung from P2: nothing here can start until the audits have ruled; lifts when 2002–2004 close

## Goal

The skill does two things and nothing else: it makes an agent know the API and the
feedback surface accurately, so the first call is right and no token goes on
rediscovering a field; and it names the traps and exceptions, each with a source outside
rietx's own runs, that a strong agent would not bring to mind unprompted. Every row
measured on rietx's test data is cut, and what the package should act on enters the audit
table to be judged there; every row
that restates a verdict becomes the number; the total falls by a large fraction and the
caps are re-landed at the new sizes. Contested cuts are measured on `tests/eval_skill`
before they land.

## Context

The rule is `../milestones/generality.md` § The rule. The skill is the second source of
overfit the open ranked, after the runner's actions: 61 000 words across `SKILL.md` and 19
`references/` files, the largest `surprises.md` (5 570 words), `judging.md` (5 546),
`series.md` (5 308), `api.md` (4 592), `diagnostics-indexing.md` (4 277). It is read whole
per task shape on every call, so a row measured on one dataset and phrased as a rule costs
tokens on every fit as well as steering the agent wrong.

**The seams.** Root CLAUDE.md § skill and WP-1330/1338: a rule goes in the cheapest place
that holds it (the package's own output first, a reference row keyed on a name the agent
holds, a routing row for a task shape, the body last). Every row written from runs is
tagged `(Measured: …)` or `(Hypothesis: …)`; 130 lines carry one today (145 tags). `tests/skill_caps.py`
has a ceiling per file and a budget that fails growth. `rietx skill --install . --copy`
re-syncs the two committed copies. `tests/test_docs_consistency.py` fails a diagnostic
code without a row; `test_skill.py` a verb the index omits; `test_skill_cli.py` a copy out
of sync.

**The skill's role** (DESIGN.md § Rules, 3; the fourth review, the maintainer's
words). It exists to save tokens: an agent that knows the API and
the feedback surface accurately makes the right first call and reads the result without
guessing. It is not prescriptive. A row that says what to *conclude* from a number is
frozen reasoning, ages with every model generation, and costs tokens on every call; it is
the overfit this milestone is about, written as prose. What earns a place beyond the
vocabulary is a trap or an exception a strong agent would not bring to mind, with a source
outside rietx's runs: a convention two codes swap (GSAS and FullProf's X/Y labels), a
documented reader behaviour (GSAS-II concatenates multi-range scans), a published
collinearity (Williamson–Hall over a narrow 2θ range), a guideline (McCusker 1999 on
observations and reflections), and established workflow practice in rietx's terms (the
order of a refinement, McCusker 1999 § 2, which a strong agent knows in outline and not
as stage globs). The skill shrinks as the manual improves, and shrinks further as the
manual reaches the corpora models train on; no agent needs a skill for GitHub, and the
aim is that none needs one for rietx beyond its traps.

**Four kinds of row.** Each row is sorted as one of: (a) API or feedback vocabulary, what a
call takes and what a field means, kept; (b) a sourced trap, exception or piece of
established practice, kept with its source named; (c) a heuristic measured on rietx's
own data, cut; (d) a verdict restated, rewritten to the number the package states.
A `(Measured: …)` tag marks a row as kind (c) by default; it survives only by acquiring a
source. A kind (c) row the package should act on is a new heuristic in the package: it
enters the audit table as a `suggestion` and faces both grounds there, and never lands
as a rule in `help.py` prose (DESIGN.md § Rules, 3 cuts such a rule wherever it is
written). Where the harness shows agents need what a cut row said, the package carries
it by that route or by a pointer to the manual, and the row still goes (the record
§ Decisions: a slower task is repaired by a pointer from the package, never by a row). The generated `api-<shape>.md` files are
kind (a) by construction and are not read by hand.

**Three conditions, from the maintainer's acceptance of the fourth review's reading.**

- *Agents do not browse a manual.* An agent reads what the harness loads and then what is
  one step from where it is: a docstring, `help()`, an error, a diagnostic's explanation,
  the first search hit. It opens a manual page when something fails or when it is pointed
  at one. Nobody has measured this on rietx. So the first task is the measurement: one
  registered `eval_skill` round with the skill removed and the manual installed, counting
  manual reads and outcomes against the current skill, before any cut.
- *The manual must be reachable from inside the package.* Each class of rows cut has a
  pointer from the package's own output (a `help.py` entry, a `Diagnostic.explanation`,
  the API index) to the manual section that holds the explanation, and a page is
  readable without a browser. Where that needs code beyond a URL in an existing field (a
  `rietx docs <name>` verb, say), it is a follow-up WP filed from here, and the cut that
  needs it waits. A cut that makes a task class slower is repaired by a pointer from the
  package and never by a row back in the skill.
- *The vocabulary is generated, never written.* Training corpora teach a model the
  concepts and the shape of the API, years late and version-blind; rietx changes monthly.
  So kind (a) rests on the generated index and on the package's own `help`, and a
  hand-written vocabulary row is a candidate for generation or for cutting.

**The structure is on the table too.** The skill is one body plus one reference per task
shape (WP-1338), read whole per shape. That was sized for a skill that carried
heuristics. With kinds (c) and (d) gone, several references may empty, and the right
shape may be a body, the generated index and one file of traps. Decided by the
measurement above and by the token count per call, and the maintainer rules on the
shape in the batch.

**The tripwire does not reach prose.** 2001's guard walks `src/`; a heuristic written as a
skill row is invisible to it (2001's docstring says so). This WP's answer is the source
test in the tasks below (DESIGN.md § Rules, 4's test for a new skill row): a row outside
the generated API files that states a threshold, a verdict or a rule names a source
outside rietx's runs, or fails. A `(Measured: …)` tag is not a source. The test reads
tokens and cannot judge meaning, so it is weaker than the code guard, and is said to be.

**Measured before cut.** `tests/eval_skill` (WP-1905) asks whether a body change keeps
outcomes; a round is registered before it runs and its cells are a spend the maintainer
approves per session (memory `eval-spend-is-scoped-per-session`). A row the audit demotes
is cut; a row the agent is thought to need, whatever the table says, is a contested cut
and goes through the harness.

### Inherited

- **From WP-2003 (2026-12-28, its close): one agent run is owed after rule 7 is rewritten.** Yue deferred it on
  2026-11-22 (`docs/milestones/generality.md` § Decisions, "The agent run"): the contested demotions wait for one run on
  `tests/eval_report_agent`, so one spend measures them together. He waived `HIGH_CORRELATION`'s share on 2026-12-23. What
  is left is two series demotions: the removed `SEQUENTIAL_DISCONTINUITY`, whose number is `SeriesResult.steps`, and the
  "half of the patterns" cut, whose number is `SeriesResult.code_counts`. The run is a spend, so it needs his approval of a
  cost first, and he may waive this share too.

- **2026-12-28, from WP-2025: the title "API: results and series" names calls the page no longer has.** This WP
  moved the series calls to the techniques page. WP-2025 corrected the page's opening lines. The title and
  the links that quote it are left.
- **2026-12-23, from the merge round: `references/diagnostics-reading.md` is 49 bytes over its
  budget on `main`** (22 149 B against 22 100 B, `tests/skill_caps.py`). WP-2337's row and PR
  #2328's each fitted alone, and merged together they pass it. The lint step fails only a pull
  request that grows the file, so the next one to add a row there fails and has to cut first.
  PRs #2534, #2513, #2499 and #2103 edit the file today. A cut of 50 B or more here clears it.

- **From WP-2062 (2026-11-30): Yue ruled that the skill gives directions, without the
  supporting evidence, and asked whether it can be trimmed further in general.** Verbatim: "Can't
  we just put the directions in the skill without loads of unused supporting evidence (this is
  also a general point—can we trim the skill more)?" WP-2062 applied it to the sections it
  touched (SKILL.md §2, judging.md §2, series.md's Pawley chain row). The rest of the skill is
  this WP's. The ruling reads against root CLAUDE.md's rule that a reference written from runs
  tags every row `(Measured: …)`: a trimmed row may keep a short source tag in place of its
  numbers. Settling how the two fit is the first act here.

- **From WP-2003 (2026-11-02, fifth session, PR #1310): three more series verdicts gone from
  the default, their skill lines renamed and owed a read.** `SEQUENTIAL_RWP_OUTLIER` and the
  default Rwp fence are gone (batch C1): `reseed_factor` is the caller's (`None`), and the ratio
  is the record `SeriesEntry.rwp_over_median`. The first-rung budget is the caller's too (C3,
  `first_rung_factor=None`). A kept attempt under an `error`-level code now escalates and is
  quarantined (C2 q5). The lanes renamed the lines naming them in `references/series.md`,
  `references/abstention.md` and `references/batch-operating.md` 9c.5, net shorter; whether a
  row reading `rwp_over_median` with a threshold of its own belongs in the skill is this WP's
  sweep.
- **From WP-2003 (2026-10-26, fourth session): skill rows that named a demoted verdict, renamed and owed a read.** `SEQUENTIAL_DISCONTINUITY` is gone (no threshold, batch C4), its statistic is the record field `SeriesResult.steps`, and `verify_discontinuities=True` is `verify_steps=k` (the caller's count of the largest steps, refitted cold, `SeriesStep.cold_ratio`). 2003 renamed the seven skill lines naming either, because the keyword now raises `TypeError` (`SKILL.md:139`; `references/series.md:108`, `:185`, `:203-206`, the `SEQUENTIAL_DISCONTINUITY` row at `:424` rekeyed to `series.steps`; `references/judging.md:421-423`, `:439-441`). They were renamed, not re-read against the table: whether a stopping rule on a field with no threshold belongs in the skill at all is this WP's sweep.
- **From WP-2037 (2026-10-24, second session, PR #1145): three verbs and a routing change.** New: `RefinementResult.summary(deliverable=, levels=)`, `RefinementResult.usable_under(levels)` and `rx.diagnostics_summary`. The last renders to a new `references/api-batch.md`; the body's §9c routing row links it, paid for by shortening that row's `[batch-operating]` label to `[operating]` (body 16 999 of 17 000 B). `references/batch.md` 9c.18 names the verb in one sentence. Every `summary()` takes `levels={code: allow|warn|deny}`; `usable` itself reads the result alone (Decision 6 there).
- **From WP-2002 (2026-10-20, PR #1050): skill rows that changed with a ruled verdict.** `CELL_RUNAWAY` (diagnostics.md, the cell now reset and held), `MOMENT_ANGLE_STATIONARY` (magnetic.md, the angle's profile interval), `QPA_FRACTION_UNDETERMINED` renamed `QPA_FRACTION_RANGE` (an info record, no threshold), `K_VECTOR_UNSEPARATED` and `MAGNETIC_SUBGROUP_PREFERRED` (N/f² and no R tie-break), `SIZE_UNUSUALLY_SMALL`, `STRAIN_UNUSUALLY_LARGE` and `PHASE_UNCONSTRAINED` (abstention.md), the new `OCCUPANCY_ABOVE_ONE`, and `auto_background`'s `.background` in SKILL.md. Read each against the table's row.
- **2026-10-20, from [1986](1986-guides-and-theory-move-over-and-the-old-tree-retires.md), found while moving the manual's reference pages: `model_dump(mode="json")` is not JSON for an infinite bound.** `SKILL.md:44`, and `references/api.md:13` from `make_api_index.py:499`, say to dump an answer with `model_dump(mode="json")`. That returns a ±inf bound as a Python float, so `json.dumps` writes a bare `Infinity`, which a strict parser rejects; `model_dump_json()` writes the `"Infinity"` strings the schemas promise (measured, pydantic 2.14.1). It is harmless to an agent reading the dict in Python and wrong for one storing or sending JSON. `docs/docs/reference/programs.md` gives `model_dump_json()`. Root CLAUDE.md's integration-surface clause says the same and is the maintainer's to change.
- **2026-10-20, from [2014](2014-a-heuristic-meets-the-judge-on-every-path.md)'s filing: outside PRs bring skill rows too.** Nine of the twelve open outside PRs that touch `_audit.py` also edit `docs/skill/`, and some add verdicts: #941's `diagnostics-indexing.md` rows say "Keep this candidate; it caps, never refutes" (`INDEX_PREDICTED_BUT_ABSENT`) and "Quote the larger cell" (`INDEX_SUPERCELL_REFUTED`). A source check on thresholds and verdicts does not catch WP-2002's B12 class: a row telling agents to call a verb whose rows are tier `caller` makes that verb a default path (`profile_fraction` was one). Check each row that names a verb against the verb's tier. 2014 adds the class to `/pr-review`'s list of what outsiders miss; this WP owns the sweep.

- 2026-10-31, from the issue triage (issue #1201): proposes that, for data
  from a facility instrument, an agent reads the instrument's own
  documentation before the first fit (the beamline pages and parameter files,
  Mantid's instrument definition and parameter XML with SHA and date, the
  instrument paper), writes an instrument card (geometry and radius, detector
  cell and height, monochromator and any second line, the calibrant's
  certified cell and impurities), maps each fact to a declaration, and fits
  the calibrant first. The evidence is one private CW neutron refinement where
  four effects were found late: a flat-plate displacement inherited from a
  TOPAS input on a cylindrical can, an unrecognised second wavelength
  component (#1208 is its model side), FCJ axial terms freed from zero instead
  of fixed from the detector geometry, and a calibrant taken on trust. Checked
  against the tree at d87c8cc91: `SKILL.md` §1 has a "geometry is right" row
  but nothing on reading an instrument's documentation, and no `references/`
  file covers instruments. #618's ruling (2026-10-02) already allows Mantid
  values as facts with provenance. The body is 17 930 B against
  `SKILL_BUDGET_BYTES` = 17 000 B, so a §1 row must be paid for by a cut;
  WP-1338's rule points at a `references/` shape file behind a routing row
  ("beamline data"). Judge it here under this WP's rule: the calibrant-first
  step is established practice (the package's own `lab_calibrate` workflow on
  a standard with its certified cell held), so it is a sourced trap rather
  than a row measured on rietx's own data. The issue's open question 1 (make
  the card a recorded `Instrument` provenance field that `summary()` checks)
  is a stored-format change and the maintainer's call.

## Non-goals

- Rewriting the skill's voice (1330 and 1985 settled it). The structure is in scope.
- The manual (`docs/manual/`, `docs/docs/`): 1986 is moving it; a chapter that quotes a
  demoted verdict is that WP's or a follow-up's. The manual is where a cut row's
  *explanation* lands if it is worth keeping for a human, never back into the skill.
- A `rietx docs` verb or any other code that reads a manual page from the package: a
  follow-up WP filed from here if the measurement shows a cut needs it.
- Adding a row for a new feature.

## Tasks

- [ ] The baseline measurement: one registered `eval_skill` round, the current skill
      against no skill with the manual installed, counting manual reads, calls to a
      correct answer and outcomes per task shape; the spend approved per session. Its
      table is the evidence every cut below is judged on.
- [x] Inventory: every row of `SKILL.md` and the 19 references sorted into the four kinds,
      with, for (b), the source; for (c), the table row it rests on and the audit's
      ruling; for (d), the number the package states. Word count per file and per kind.
- [ ] Kind (c) cut, and where the package should act on it, entered in the audit table
      as a `suggestion` with its two grounds; kind (d) rewritten to the number; each file
      as its own commit so the handover can quote the cut per file.
- [ ] Kind (b) rows: each carries its source in the row; a trap with no source is kind
      (c). The source test (in `test_skill.py`): a row outside the generated API files that
      states a threshold, a verdict or a rule names a source token (a citation, a program
      name with the documented behaviour) or fails.
- [ ] The pointers: for each cut class, the package's own output names the manual section
      that holds the explanation; where a pointer needs code, the follow-up WP filed and
      the cut deferred.
- [ ] The contested list to the maintainer with a costed `eval_skill` round (rows the
      session believes agents still need, whatever their kind), and the structure
      question with the token count per call under each shape; run what is approved;
      land each cut with the pointer or package-side route its round showed it needs.
- [x] Root CLAUDE.md § Invariants names the source test in one clause, since DESIGN.md
      § Rules, 4 places the mechanisms that enforce its tests there.
- [x] The body re-measured against its 5 000-token budget and the caps in
      `tests/skill_caps.py` re-landed at the new sizes with their diary lines, so growth
      back toward today's size fails; `rietx skill --install . --copy` and the copies' test.
- [ ] Tests; the fast count moved by exactly the tests added.
- [ ] Skill: this WP *is* the skill; the handover quotes the word count before and after
      per file, the rows per kind, and the sources the kept traps cite.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_skill*.py tests/test_docs_consistency.py -q
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
```

The record's row "the skill is the API, the feedback surface and sourced traps" is checked
by the source test on the final tree, and the handover quotes the total before and after:
the second review dropped "the total falls" as a bar, and the fourth review, from the north
star, puts it back, because the skill's role is now narrower than interpreting verdicts.

## References

- `docs/milestones/generality.md`; WP-1330, 1338, 1905, 1985; `tests/skill_caps.py`.

## Handover log

### 2026-12-26 (hunt 10, L4) — rule 4 says the cell then holds the displacement (ghostshift runner, branch `feedback-ranking-1226`)

On a simulated corundum mounted 0.15 mm off, the § 10 recipe gave a 230 ppm low (161 esd) at GoF 1.01 with nothing said. Rule 4 now
says that the cell holds a flat-plate displacement, in the same number of words. The manual does not carry this recipe;
`guides/cell.md` already refines the displacement and says why. Which offset the presets refine is WP-2369 item 8's and is unchanged.

### 2026-12-26 (hunt 8) — the worked fit reads the Pawley fit before it holds its profile (ghostshift runner, branch `hunt89-fixes`)

From a cell 0.3 to 1 % off, the Pawley GoF was 6.8 to 31, against 1.0 to 2.5 from the right one, and the recipe held that
profile without a look. One sentence in § 10 says to read GoF and `residual_peaks` first. Rule 4's repeat of the same
calls paid for it, so `SKILL.md` is at 17 000 B, its budget. Settled by Claude, blind-checked. The check asked that cell and
phase not be given as the only causes, so the widths are named too.

*The sentence was cut on 2026-12-27.* Its only evidence is rietx's own fits, and Rule 4 wants an outside source. McCusker et al. (1999)
come nearest (pp. 7-8 of the PDF): the peak positions must match well before structural or profile parameters are refined. They take the structure-free
widths as starting values and hold none. Toby (2006) compares the Pawley and Rietveld fits at the end. Rule 4's shorter form stays.

- **2026-12-25 (hunt 4)** — every python block of the skill's references runs in `tests/test_skill_blocks.py`, about 12 s
  (ghostshift runner, branch `hunt4-fixes-1225`). The indexing loop's Pawley call had raised since WP-2341 and now passes
  `plan="pawley_default"`. The history file's swap block no longer takes `max()` of an empty list. The list of versioned contracts has its
  seventh.

- **2026-12-23 (2nd entry)** — The skill's magnetic page is now two. What an agent needs to move a
  magnetic structure between programs has a page of its own, `references/magnetic-interchange.md`,
  and `references/magnetic.md` keeps the refinement. The text moved as it stood. PR #2063 (Michael
  Gaultois), which Yue approved on 2026-12-07, merged on 2026-12-23 through #2561. Entry from that
  merge round, docs only (PR #2567). *Left:* `SKILL.md`'s §7j row still names `magnetic.md` alone. The first page
  points to the second, so the row waits until the body has 48 bytes to give. No task moves.

- **2026-12-23** — An agent about to fit one pattern now loads a shorter list of rietx's calls.
  The calls that take several patterns, a warm-started chain or one joint fit, moved to a page
  of their own, which the skill names in its row for ramps, sweeps and joint fits. The list had
  34 bytes left under its size cap, so every pull request adding a public name failed a test.
  It has 4 592 now, and the cap did not move. Written by a ghostshift runner, outside this WP's
  tasks and spending no eval round, which Yue holds (his 2026-12-20 ruling below).
  *Done*: a `series` entry in `make_api_index.py`'s `TECHNIQUES` renders
  `references/api-series.md`: `refine_sequential`, `SequentialRefinement`, `refine_joint`,
  `JointRefinement` (+ `report`), `SeriesResult` (+ four methods) and `SeriesEntry`. The body's
  §9b row and `series.md` name the page. `api.md`'s history section points at it, and so does
  `api-tof.md`, since several banks are one joint fit. The manual's API pages follow the same
  selection, so these calls moved to its techniques page. WP-2025 and WP-2026 are told.
  *Measured* (bytes): `api.md` 38 966 to 34 408, `api-series.md` new at 5 313, `api-tof.md`
  2 547 to 2 618, the body 16 837 to 16 877 against 17 000, `series.md` 18 651 to 18 707.
  *Settled by Claude* under WP-1920's ruling of 2026-10-11 (`api-series.md` is the next page)
  and `make_api_index.py`'s criterion, a routed shape: which names go. Room left under the cap
  by each seam, before a pointer: chain and joint fit 4 553 (chosen); the section "Series,
  history, projects" as it stood 3 590, which parts `refine_sequential` from its result; that
  section with the series results 6 315; history, projects and `CancelToken` 1 796; indexing
  1 847, or 2 409 with the peak verbs §10 calls; the fit report 2 785, which §4 reads on every
  fit. A blind `decision-check` picked the same seam as a clear call: a one-pattern session uses
  the history verbs, so they stay.
  *Gotchas*: a pointer in `tof.md` put seven stacked magnetic pull requests 28 B over that
  file's budget, so the generated `api-tof.md` carries it.
  A conflict in an `api*.md` is settled by regenerating: merge `make_api_index.py`, then
  `python docs/skill/make_api_index.py && rietx skill --install . --copy`.
  *Trial merges*, regenerated and re-synced, over the four skill test files: #1642 260 passed
  (`api.md` 34 505), the seven-PR stack 267 passed (34 408), #2464 260 passed (34 425). #2464
  is the only one of the three that conflicts, in `api.md`. With both in, the body is 16 989 B,
  11 B under its budget, so the next body row pays with a cut.
  *Gates* (Windows, py3.12, `[dev]`): the fast selection 20 327 passed, 619 skipped, 31 xfailed
  in 22 min 22 s, on the pushed tree less this entry's text; no test added. The skill, manual and
  record tests 581 passed, 6 skipped. CI's lint steps are clean, Vale included (local 3.32.0; CI
  pins 3.24.0). `tests.reader_output` exits 0. `/code-review high` found nothing. No full suite:
  no fitted number can move. No agent has run on the split pages.
  *Next*: unchanged. Kind (d) in `judging.md` and `history.md` waits on PR #2268;
  #2116 and #1596 have merged. The next cut of `api.md` has no seam yet: history alone frees 710 B.
  PR: #2559.

- **2026-12-20 (ruling)** — Ruled by Yue, 2026-12-20: "hold off on 2008". The baseline
  `eval_skill` round (task 1) stays unfunded, as he ruled on 2026-12-11. Issue #920 waits on
  the same spend. The model-watch workflow opened it to ask for a skill-eval run on the new
  Haiku ID, `claude-haiku-5-5`, and that run is an `eval_skill` round too. No task box
  changes. Yue gave the ruling in a ghostshift close-out session; a ghostshift runner
  recorded it. PR: #2430.

- **2026-12-20** — The skill's file on batches of fits no longer repeats what the package
  says about an unseen candidate phase, or about a code that fires across a batch. Its two
  rows of that kind now point at the diagnostic's own fields. They keep the traps the
  package does not state: sort an unseen candidate as "not testable", bound each
  candidate's cell, and change the model or the plan when a code fires on most fits. The
  file lost about 300 bytes. The other two files named for this step wait on open PRs. No
  agent has run on the shorter text, under Yue's 12-11 ruling of no eval round.
  Written by a ghostshift runner.
  *Done* (task 3, kind (d), one file): `references/batch.md` rows 9c.2 and 9c.18, 6 684 B to
  6 388 B, 1 093 to 1 038 words (`wc -w`; the commit body's 1 012 is wrong). 9c.2 points at
  `PHASE_UNCONSTRAINED`'s `message` and `where`, keeps the screen's sort and the cell-bound
  trap, and drops the wall-clock figures from before the hold existed. 9c.18 keeps
  `rx.diagnostics_summary`, the refit trap and the `BOUND_HIT` example. What a code on most
  fits means is in that verb's docstring and in `api-batch.md`. Both rows keep a short
  evidence tag, because `batch.md` declares tagged rows and `test_skill.py` requires one per
  row; the 2026-11-30 inherited ruling allows a short source tag in place of numbers.
  `UNSOURCED_CLAIMS["batch.md"]` 3 to 2. `REFERENCE_BUDGETS["batch.md"]` 7 300 to 7 000 B
  (the new size plus 600 B, rounded up, as its comment says). Mirrors re-synced with
  `rietx skill --install . --copy`.
  *Pruned*: the inherited held-SNIP item (issue #1569). PR #1630 carried it out, and no
  skill file names the recipe. The `model_dump` item still holds (`api.md:13`) and stays.
  *Review* (a fresh Opus reviewer, given both versions, the package's texts and the
  message's source, not the author's reading): two must-fix items, both applied. The
  cell-bound trap ("never let the batch walk it") had gone, while the file's lead line
  still says 9c.2 decides how the fits are set up. And the row named `d.explanation` for
  what was held, where the fit's own names are in `message` and `where`. Wording fixes
  applied: a pointer to `api-batch.md` that pointed back at 9c.18, "such a code" with its
  antecedent inside a parenthesis, the 9c.35 cross-reference, and "a missing fraction"
  beside a floored scale. Declined: cutting the `diagnostics_summary` sentence as a
  restatement of its docstring, since it is the row's entry point for an agent that has not
  opened `api-batch.md`.
  *Code review* (`/code-review high --fix`): no important findings, nothing fixed.
  *Generality*: not dispatched. The branch leaves `_audit.py` alone, and each kept trap is
  the old rows' (the cell bound is 9c.35's and the old 9c.2's).
  *Measured* (Windows 11, `[dev]`, Python 3.12): skill, CLI, claims, surface and
  docs-consistency tests, 314 passed and 1 skipped; `tests.skill_caps` and
  `tests.skill_surface` exit 0; ruff clean; Vale 0 errors; `tests.reader_output` exit 0.
  The fast suite did not run here, since no code path moved and the branch adds no tests;
  CI runs it.
  *Waiting*: `judging.md` (open PRs #2116 and #2268 edit it) and `history.md` (#1596). Every
  other file with kind (d) rows is edited by an open PR too: `diagnostics.md`,
  `diagnostics-indexing.md`, `diagnostics-projects.md`, `diagnostics-reading.md`,
  `neutron.md`, `numbers.md`, `surprises.md` and `SKILL.md`. `magnetic.md` is Mike's.
  *Next*: kind (d) in `judging.md` once #2116 and #2268 merge, and in `history.md` once
  #1596 does, each checked blind against the package's texts as here. Then `diagnostics.md`
  once #2136 merges.
  PR: #2419.

- **2026-12-19** — The skill's file on abstentions no longer repeats what the package already
  says. Each diagnostic now carries its own explanation, and each refusal its own message, so
  the file keeps only what those texts leave out: a field to read, a verb to call, or a trap.
  It fell from 4 337 to about 1 950 words. A fresh reviewer read the old and new rows against
  the package's own texts and found three things the cut lost or got wrong; all three are back.
  No agent has run on the shorter text, under Yue's 12-11 ruling of no eval round.
  Written by a ghostshift runner.
  *Done* (task 3, kind (d), one file): `references/abstention.md`, 26 765 B to 12 983 B. A
  lead line says `d.explanation` and an error's message carry the meaning. Thirteen codes whose
  explanation holds everything share one row, so each still has its backticked mention. The
  other rows keep what the package's text does not name: `CONSTRAINT_ACTIVE` after the `lm`
  refit, `discriminating_two_theta`, `lebail.rwp`, `search_complete`, `held_reach`, the QPA
  support fields, `check_rigid_bodies` and `released_arm`. The eight Z-matrix and turn
  refusals share one row, since each message names its `hold`, `untie` or `tie_equal` call.
  The four gate rows keep their meaning and their "do not". `(Measured: …)` evidence inside
  the rewritten rows went; the four kind (c) rows (`BACKGROUND_ORDER_AT_CAP`,
  `BACKGROUND_SMOOTHING_AT_FLEXIBLE_END`, `INDEX_BUDGET_EXHAUSTED`, and the PONKCS row's
  measurement) and the vocabulary rows (`NO_PHASES`, `cell_mass_calibration`) are untouched.
  `diagnostics.md`'s `STRAIN_UNUSUALLY_LARGE` row pointed at the threshold here; it now says
  the message states it (refine.py prints it). `UNSOURCED_CLAIMS["abstention.md"]` 31 to 14,
  and its `REFERENCE_BUDGETS` entry 26 900 to 13 600 B.
  *Review* (a fresh Opus reviewer, given both versions, the `help.explain` texts and the
  source, not the author's reading): three must-restore items, all applied. `PHASE_UNCONSTRAINED`
  had lost two traps no package text states: a converged status or good Rwp does not cover
  held values, and drawn calculated peaks do not contradict the hold. The image-overlap row
  said "twice" where the factor is the site-symmetry order. `check_rigid_bodies` "raises" was
  wrong; it returns a warning. Optional items applied: the condition under which
  `reindex_or_recheck_cell` survives abstention, "do not add a phase" on a flank row, and the
  `disorder_group` fix attributed to IMAGE_OVERLAP alone. Optional items declined: the
  two-phase variable sentence (the `held_reach` line covers it), the occupancy-sum exemption
  (a docstring, not a message), "fix the template, never the threshold", the peak-shift clause
  under 2 nm, the flank action "free asymmetry or width", and J in `TEXTURE_NOT_POSITIVE`.
  *Code review* (`/code-review high --fix`): one finding, fixed. The `INDEX_MULTIPLE_SOLUTIONS`
  row named `lebail.rwp`, a field WP-2062 renamed `pawley`. Its sibling, the
  `INDEX_VALIDATION_FAILED` row of `diagnostics-indexing.md`, had `lebail.rwp` and
  `lebail.diagnostics`, and is fixed too. No other skill row names the old field.
  *Generality*: not dispatched. The branch leaves `_audit.py` alone, and no row states a rule
  the old text did not; the two restored traps are the old row's words.
  *Measured* (macOS arm64, `[dev]`, main merged in at 3bd726b2a): the fast selection, 18 885
  passed, 582 skipped, 31 xfailed. The branch adds no tests; the skill, CLI, claims, surface
  and docs-consistency tests gave 314 passed, 1 skipped.
  *Not done*: kind (d) elsewhere. `diagnostics.md` (28 rows; the trim settled 12-12) and
  `diagnostics-indexing.md` (34 rows) are left because open PRs edit them (#2136 and #1596),
  and a cut now would conflict with both. `SKILL.md`'s 15 rows are the body's. Smaller sets
  sit in `judging.md`, `history.md`, `batch.md`, `neutron.md`.
  *Next*: kind (d) in `judging.md`, `history.md` and `batch.md` (about 700 words), one file a
  commit, each checked blind against `help.explain` and the messages as here. Then
  `diagnostics.md` once #2136 merges. `magnetic.md` is Mike's.
  PR: #2394.

- **2026-12-12** — The trim of references/diagnostics.md goes ahead without a separate yes from Yue: settled by Claude under Yue's rulings of 2026-11-30, 2026-12-09 and 2026-11-04, checked blind, 2026-12-12. Limits: uncontested rows only, each read by a fresh reviewer; the HIGH_CORRELATION row stays; four rows that #2136 made wrong get their level words fixed when #2136 lands. (PR #2193)
- **2026-12-11** — the eval round, docs only, recorded by a cloud session. **Ruled by Yue,
  2026-12-11: no round for now** ("drop it for now"), on the 12-11 entry's question. Option (d):
  the cuts of 12-09 and 12-10 stand on the two blind reviews, and no `eval_skill` spend is
  approved. Task 1 (the baseline measurement) stays open, unfunded. Claude's reading, for Yue to
  correct: task 3's cuts by kind no longer wait on a round. *Next:* task 3, starting with the
  kind (d) code-table rows of `abstention.md`. `diagnostics.md`'s trim still waits on Yue's yes,
  and `magnetic.md` is Mike's.
- **2026-12-11** — Every hand-written row of the skill now has a kind, and a test stops the
  unsourced rules from growing back. Of 42 651 words in 708 rows, 59 % are vocabulary, 16 %
  are rules that rest on rietx's own runs or name no source, and 18 % restate a verdict the
  package already prints. The new test counts, per file, the rows that state a rule or a
  threshold without naming a source outside rietx, and fails when a count changes. Each
  reference file also has its own size budget, so no file can grow back toward its size
  before the cuts. Nothing was cut, and no agent has yet run on the shorter skill.
  Written by a ghostshift runner.
  *Done*: task 2, `docs/wp/2008-inventory/` (the splitter `rows.py`, one line per row in
  `inventory.tsv`, the counts in `inventory.md`). Four Sonnet agents sorted the rows from
  their text, and a sample of 14 read by the session moved none. Kind (d) is mostly the code
  tables (3 087 of `abstention.md`'s 4 180 words). Kind (c) is mostly `watching.md` and
  `diagnostics-indexing.md`. The source test of task 4 is in `test_skill.py`:
  `UNSOURCED_CLAIMS` holds 188 rows over 18 files, and a cut lowers its file's number.
  Task 7: root CLAUDE.md names it beside the audit table, paid for by two cuts in the skill
  bullet. Task 8: `skill_caps.REFERENCE_BUDGETS` holds each reference to its size today plus
  600 B (one row). The body is 16 693 B against its 17 000 B budget.
  *Not done*: task 4's other half. The review counted 31 of the 55 kind (b) rows naming no
  source in their text, so they need a source written in or a cut. Task 3's cuts wait on the
  round below.
  *Review*: `/code-review high --fix` found eight things and six are fixed. The count is held
  equal, plain `(Measured: …)` tags are read past, a journal-style citation counts as a
  source, and the inventory counted each line break as a word (43 840 became 42 651).
  Declined: re-sorting the 31 kind (b) rows, which `inventory.md` now records, and the lint
  of `rows.py`, which sits outside CI's lint paths like the other WP scripts.
  *Generality*: not dispatched. The branch leaves `_audit.py` alone and adds no heuristic.
  *Gotcha*: `UNSOURCED_CLAIMS` is held equal, like `UNAUDITED_BASELINE`, so two open PRs
  that each cut rows from one file collide on its number.
  *Measured* (macOS arm64, `[dev]`, main merged in at 61b4ea0a1): the fast selection, 17 685 passed, 501 skipped, 31 xfailed in 10 min. The branch adds four tests, 0.04 s together. No baseline ran on main, so CI shows the +4.
  *Question for Yue*, the round of task 1:
  1. *The decision.* Which round of agents, if any, to buy to check the cuts of 12-09 and
     12-10. It comes to you because it spends money.
  2. *Why it matters.* The two cuts took about 17 600 words out of the skill. Two fresh
     reviewers read old and new text and found nothing to fix, but no agent has run on it.
     The harness (`tests/eval_skill`) runs agents on three fixed tasks: fit a fluorapatite
     pattern and quote the cell, reproduce a GSAS-II refinement of it, and judge a finished
     fit. Round G (2026-10-07) passed every task 3 of 3. A cut that removed something
     agents need would show as a lower score. None of the three tasks touches series,
     batch or neutron work, where much of the cut fell. Moderate.
  3. *Aim.* The cuts save every agent's tokens. This checks that they cost no correctness.
  4. *Options.* (a) The current skill, one arm, three runs a task, on Sonnet and Haiku:
     about $4.70 and 35 minutes, priced from Round G ($2.92 and $1.82). It shows whether
     the three tasks still pass. (b) (a) plus a no-skill arm on Sonnet: about $7.70 and 33
     minutes more, priced from Round C. That arm leaks, because the wheel ships the skill
     and Sonnet found it in 4 of 9 runs, so it does not measure "no skill". (c) Task 1 as
     written, no skill and the manual installed. The harness needs an arm that hides the
     wheel's copy first, so it is a WP of its own and not priced. (d) Nothing: the cuts
     stand on the two reviews. Dropped: more models, which cost more on the same three tasks.
  5. *Practice.* `tests/eval_skill/PROTOCOL.md` § Price: a costed menu, and what is picked
     runs.
  6. *Recommendation.* (a), a lean. The crux is whether a gross loss on the core tasks is
     plausible. Every direction stayed and two reviews found no loss, so the cheap check
     suffices, and (b)'s extra arm is one the decision rule never reads. If you want the
     manual question answered, (c) comes first.
  *Next*: your answer above. Then task 3 by kind, starting with the kind (d) code-table rows
  of `abstention.md`, which the round's answer decides. `diagnostics.md`'s trim waits on
  your yes, and `magnetic.md` is Mike's.
  PR: #2185.

- **2026-12-10** — the skill now tells an agent to stop when the fit answers the experiment's
  question, and a person without neutron data no longer reads neutron advice.
  Yue: "the key stopping rule here is once the fit is good enough to answer the question the
  experiment was designed to ask", and "Neutron data should primarily be directed to a subskill
  because a large number of people will not use any Neutron data."
  *Done*: the rule opens §4b, whose table gives each kind of answer its test, and §10 repeats it.
  The three stop conditions stay as a structure's checks, because `ref.summary` prints their
  numbers. `references/neutron.md` (§7l) is new. It takes 8.26, the neutron half of 8.30, the
  magnetic row of §4b and the rows of four codes. `tof.md` and `magnetic.md` keep their text.
  *Not moved*: a clause about neutrons inside a row for a general code, the `NeutronSource` entry
  in the generated `api.md`, and the project readers' rows, which load only for those files.
  *Then*, the rows left for a ruling below. Yue: "I'd like the cut plus series refinement stuff to
  be moved to the subskill. The idea is that the core refinement concepts are in the main skill, and
  then any advanced stuff, the agent can look at the additional files." Twelve rows leave
  `batch.md`, eight of them kept as one line each under *Comparing fits fairly*. Nine leave
  `batch-operating.md`: timings, file handling and error handling. Two sections of `series.md` keep
  their direction and lose the campaign's counts. The trajectory row of §4b and the
  `series.direction_gaps` row of `abstention.md` move to `series.md`, and rule 3 (anisotropic
  strain) to surprises 8.6.
  *Clean review*, asked for by Yue: a fresh Opus agent read both versions in full and called the cut
  safe to merge, with nothing it must fix. It ran no fit. Eight one-line fixes are applied. Four
  came from the cut: no route to the stage reports, "Anisotropic" lost from 8.7, a tray of
  specimens still sent to a chain, and a negative Biso blamed on the background alone. Four were
  older: the QPA row says an esd is not accuracy, 9c.14 and `SPECIES_FALLBACK_NEUTRAL` disagreed
  with the source, and a citation pointed at nothing.
  *Second cut*, on Yue's "cut the 3,200 words": the reviewer's list, about 3 200 words out of five
  files. The rows of the two batch files keep their rule and one number. The action table of
  `numbers.md` becomes three lists of names, since each action carries its `rationale`,
  `parameter_paths` and `execution`. The code table of `series.md` stops repeating the bullets above
  it. `judging.md` loses how `profile_fraction` builds its grid. The second 9c.34, in
  `batch-operating.md`, is now 9c.36. A second fresh reviewer read both versions and found nothing
  it must fix. Its seven wording fixes are applied. Left: `diagnostics.md` and `magnetic.md`, about 5 300 words
  each; the second is Mike's to rule on.
  *Next*: the registered round (task 1), which decides whether the cuts stand, then the inventory.

- **2026-12-09** — an agent using rietx is now told first to ask whether a parameter means
  something physically, where it was told to rely on a statistical test. The skill it reads is
  about 11 000 words shorter. What went is mostly evidence, and the advice stays. Nobody has yet
  checked that agents do as well on the shorter text.
  This is a second slice, asked for by Yue: "the agent should most importantly consider
  whether the parameters are physically meaningful", and "I'm more interested in removing stuff
  than adding it As the idea is that as agentic reasoning becomes stronger, we won't have to hold
  its hand as much."
  *Done*: an Opus review of the whole skill, then its sure cuts. §2 of the body opens with the
  physical question, in place of the `ref.suggest` sentence, the t-ratio and ΔBIC test and rules
  1-2. The eight evidence-heavy references lose about 11 000 words: campaign counts, timings, fixed
  defects and advice to package authors. Their directions stay. `history.md`'s example loop chose
  the branch with the lowest Rwp, against rule 15; it now says to choose on physical values. ΔBIC's
  sign was the reverse of the package's in `series.md` and `batch.md`.
  *Not done*: the eval round this WP puts before any cut. No agent has run on the trimmed text.
  *Left for a ruling* (given 2026-12-10, entry above): about 3 800 words of contributed rows in the two batch files, `series.md`
  and others, whose evidence is a private screening campaign. Rule 3 cuts a rule whose only
  evidence is rietx's own test data, and does not say whether it reaches these.
  *Settled by Claude* under the same message: rule 13 still adopts a swap's clear winner, now
  "unless its value is unphysical".
  *Review*: `/code-review` found five things, all fixed: 8.11 had lost its limit to a laboratory
  tube, and four citations or headings were stale. One is an audit row's evidence text, whose
  citation alone moved (judging.md to abstention.md).
  *Generality* (the `generality-review` judge, verdicts and reasons; it read the text and ran
  nothing):
  1. §2's opening holds, its last sentence weak: an implausible value may be unmeasured or
     degenerate. *Answer*: reworded to "usually", with "or that the data do not measure it".
  2. "Adding a parameter" holds. Stop condition 24 weak: it covered every held parameter, so §10's
     own example never stopped. *Answer*: back to "the next parameter group", guard included.
  3. Rule 13 holds. *Answer*: `history.md` carries the same exception.
  4. The sentence above `predict_then_verify` holds. The loop's last line weak: it gave no choice
     between two physical branches. *Answer*: drop the unphysical ones, then `compare_freed`.
  5. The condensed entries weak: seven claimed more than their originals (surprises 8.19, 8.23,
     8.26; judging step 12 and the short range; series chaining and widths), with three smaller
     losses (8.12, 8.25, the cold refits). *Answer*: each limit is restored.
  6. Deleting rules 1 and 2 holds: every preset that frees the instrument widths runs `profile_w`
     first, and the intensity corrections follow Biso. A hand-written plan loses the advice.
  *Measured* (macOS arm64, `[dev]`): 348 passed and 1 skipped over the skill, record, audit-table
  and manual-API tests. No fast or full suite ran locally, since no code path moved, so CI is the
  fast suite. Two cases go with the deleted ΔBIC claim, which two tests were parametrised over.
  *Next*: Yue's ruling on the contributed rows, then the registered round (task 1), which decides
  whether the cuts stand, then the inventory.

- **2026-12-07** — Two outside PRs carried the held-SNIP ruling of 2026-11-16 from the skill
  into the code's own prose, and this entry records both. The package now says in its
  docstrings, its manual and the `BACKGROUND_ABSORPTION` suggestion that a measured blank is
  what is held and that an estimate is co-refined. Holding an estimated curve stays possible,
  and it is not recommended. Written by a ghostshift runner in the close-only PR #2061.
  - *Done.* PR #1657 (Michael's) merged on 2026-11-28 as `4971a227d`: SNIP stays available,
    and the docstrings, the manual and the diagnostic's remedy name a measured blank. Its
    follow-up PR #1925 merged on 2026-12-06: two comments (`rietx/__init__.py`,
    `background/select.py`) say the same, and the test reads the suggestion off the
    `Diagnostic` a fit builds. Neither changes behaviour. This PR brings the root
    `CLAUDE.md` Weights bullet in line, at the same length: a background is never
    subtracted, a measured blank is held and an estimate is co-refined.
  - *Next.* Unchanged from the 2026-11-19 entry. The tasks wait on 2003 (🔄) and 2004 (⬜).

- **2026-11-19 (repair)** — A repair by a ghostshift runner, in the close-only PR #1719.
  The session-start scan flagged this WP because commit `3f5d58d23` (2026-11-17 02:07Z)
  postdates the newest entry, dated 2026-11-16. That commit only added the PR line to
  the 2026-11-16 entry, and #1630 merged on 2026-11-17 as `de95ea24e`, so no entry
  was missing and none is reconstructed. The repair changed three things. The Status
  reads 🔄, since the held-SNIP slice landed while the header still read ⬜. The
  2026-11-16 entry now sits above the 2026-10-18 one, newest first. And this entry
  is dated today, so the scan stops flagging. The WP is not closed: all ten tasks are
  open, the baseline `eval_skill` round included, and the Priority line stands.
  Next: unchanged. 2002 has closed and 2003 (🔄) and 2004 (⬜) have not, so the
  Priority line's lift has not fired and the baseline round still waits on them.

- **2026-11-16** — Ruled by Yue 2026-11-16: withdraw the held-SNIP hump recipe now (option
  (b) of the decisions walk); the Le Bail hump guidance falls back to a co-refined
  background. Done on branch `wp2008-withdraw-held-snip`: `judging.md` § rules 4-5, SKILL.md
  §2 item 5 and the `BACKGROUND_SMOOTHING_AT_FLEXIBLE_END` row now say to co-refine, with
  #1569's measurement; `optimize.statistics.background_absorption`'s docstring says the
  screen cannot see a held curve. This WP's tasks are otherwise unchanged.
  PR: #1630.

- **2026-10-18** — created, from the milestone's opening session. The acceptance row the
  first plan had here, "the skill's reference total falls", was dropped on the second
  review: a demoted verdict's meaning has to be interpreted somewhere, usually the skill,
  so the total may not fall and the right bar is the tag. The fourth review reversed
  that on the maintainer's statement of the skill's role (DESIGN.md § Rules, 3): the
  interpretation is the caller's, the skill carries vocabulary and sourced traps, and the
  total falls. The title changed from "read against the audit table" to match.
