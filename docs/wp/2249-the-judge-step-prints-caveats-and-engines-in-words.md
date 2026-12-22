# WP-2249 — the Judge step prints caveats and engines in words, from `rietx.help`

Milestone: gui-overhaul · Status: ✅ 2026-12-17 — closed: the small-volume caveat reads "cell under 15 Å³" (PR #2314)
Depends on: —

## Goal

The Judge step of the peaks-and-indexing workflow at `/next` prints a candidate's caveats and the
engines that found it in written words ("figures of merit disagree", "trial and error"), where it
prints the code's names today ("fom panel disagrees", "trial_error"). The words live in
`rietx.help`, in two new arms the GUI reads from `GET /api/help`.

## Context

WP-2240 built the workflow and left this as item 2 of its look (its § Handover log, sixth
session): "The build shows the code's words … The prototype has written words … Written words
need a `rietx.help` arm, since names are described there and nowhere else." The milestone record
keeps the line in `docs/milestones/gui-overhaul.md` § Owed to the port. No open WP owns it, so
this one is filed. WP-2329 (absent lines as tick indices) is the nearest open WP, and it owns a
different seam.

Measured on `origin/main` c7fc24447 at 1440 × 900, by real clicks at `/next` on the synthetic
LaB₆ pattern the GUI browser tests use, cubic only. The Judge step printed "fom panel reduced"
under Grade, "dichotomy, svd, trial_error" under Found by, and "Grade medium: fom panel reduced"
beside Adopt. The Index step's engine toggles read `dichotomy`, `svd` and `trial_error`, the same
class one step earlier.

**The words.** The design prototype words all fourteen caveats (`IndexCaveat` in
`schemas/indexing.py`) and all three registered engines. Each is taken as written, with three
exceptions, each ruled by Yue on 2026-12-03. The prototype gives `indexed_fraction_low` and
`indexed_lines_low` the same words, "explains too few lines". The first refutes a cell and the
second only caps its grade, so one wording would hide which of the two fired. The prototype's two
"Le Bail" words name a mode, and the check is a Pawley fit by default since WP-2011. The Judge
step heads the section with the mode the check ran in ("Pawley check"), so a caveat saying "Le
Bail" under it contradicts the heading. The candidates say "whole-pattern" instead.

| Name | Words | Source |
|---|---|---|
| `engines_disagree` | engines disagree | prototype |
| `geometric_ambiguity` | another cell fits as well | prototype |
| `fom_panel_disagrees` | figures of merit disagree | prototype |
| `fom_panel_reduced` | too few lines for the usual figures | prototype |
| `not_validated` | not checked by a whole-pattern fit | ruled by Yue 2026-12-03 (A): the prototype's "Le Bail" made mode-neutral, since the check is a Pawley fit by default (WP-2011) |
| `validation_failed` | whole-pattern check failed | ruled by Yue 2026-12-03 (A): the prototype's "Le Bail" made mode-neutral, since the check is a Pawley fit by default (WP-2011) |
| `predicted_but_absent` | predicts lines the data lack | prototype |
| `indexed_fraction_low` | explains too little intensity | ruled by Yue 2026-12-03 (A) |
| `indexed_lines_low` | explains too few lines | prototype |
| `search_incomplete` | search stopped early | prototype |
| `shift_allowance_assumed` | zero shift not measured | ruled by Yue 2026-12-03 (B) |
| `bravais_ambiguous` | lattice symmetry unclear | prototype |
| `volume_too_small` | cell under 15 Å³ | ruled by Yue 2026-12-17, replacing his 2026-12-03 "cell too small for one atom", which is false for a real one-atom cell under 15 Å³ |
| `volume_too_large` | predicts many more peaks than observed | ruled by Yue 2026-12-03, splitting `volume_unphysical` ("implausible volume", his ruling B of the same day) |
| `supercell_refuted` | a smaller cell explains it | prototype |
| `dichotomy` | dichotomy | prototype |
| `svd` | SVD | prototype |
| `trial_error` | trial and error | prototype |

**The volume caveat splits in two** (task 4). Yue asked what "implausible volume" means, and the
fourth session's answer was that one name covers two tests. A cell under 15 Å³
(`engines.DEFAULT_MIN_VOLUME`) is below the search's default volume floor. A cell over 1.5 times Smith's (1977)
estimate (`quality.VOLUME_ENVELOPE_SLACK` × `quality.volume_envelope`) predicts many more lines than
the pattern shows down to its 20th line's d-spacing. *Ruled by Yue, 2026-12-03:* split the caveat
into one member per cause, labelled "cell too small for one atom" and "predicts many more peaks than
observed". The small side's label is "cell under 15 Å³" since Yue's ruling of 2026-12-17. The split reaches past the Judge step: `IndexCaveat`, `INDEX_REFUTING_CAVEATS`,
`consensus.caveats_for`, the `INDEX_VOLUME_UNPHYSICAL` diagnostic, `rietx.help`, `_audit.py`, the
manual's gate table and the agent skill's diagnostic rows.

**Both volume caveats cap** (task 5). The fifth session kept both sides refuting and asked Yue
whether each should refute or cap. His answer is recorded in WP-2007 § Inherited, the entry of
2026-12-03 "from WP-2249 task 4", verbatim:

> **Ruled by Yue, 2026-12-03 (on #1999): B, both cap.** A volume caveat lowers the candidate's
> grade and no longer refutes it, so both leave `INDEX_REFUTING_CAVEATS`. The small side's label
> "cell too small for one atom" is wrong for real one-atom cells under 15 Å³ (bcc Fe, fcc Cu),
> so the follow-up brings Yue a corrected label with the change.

So a candidate whose only shortfall is its volume reads `medium` at best, never `low` for that
reason alone. Yue picked the corrected small-side label on 2026-12-17: "cell under 15 Å³", the only
option true on every cell the caveat can fire on (§ Handover log, 2026-12-17).

**Where the words live.** `rietx.help` is the one home for what a name is (root CLAUDE.md
§ Conventions). Each arm is crossed against its live vocabulary both ways by `tests/test_help.py`,
and `GET /api/help` serves the whole registry, so no new route is needed. The precedent is
WP-2240's `cell_relations` arm. The words go in `HelpEntry.label`, the field for "the short words
a chip carries where the name itself would not read". `gui/src/lib/help.ts`'s `labelFor` draws
it and falls back to the name. The label test holds chip labels to three words. The caveat words
run to seven, so the caveat arm takes its own word cap. The engine arm projects the engine
registry's own descriptions (`indexing.engines.engine_descriptions`), as `plan_help` projects
`PLAN_INFO`, so no description is written twice.

**Files.** `src/rietx/help.py`, `tests/test_help.py`, `docs/reference_pages.py` (the generated
reference page), `docs/docs/reference/settings.md` (prints the registry's arm list),
`gui/src/lib/help.ts`, `tests/test_gui_help.py` and its corpus `tests/data/gui/help_keys.json`,
`gui/src/next/Candidates.svelte`, the committed dist, and the Judge browser test in
`tests/test_gui_layout_browser.py`.

**Tier.** No flag, threshold or automatic action is added. The words are presentation.

## Non-goals

- Layout or styling. The words replace text in place. A caveat that opens its explanation on a
  click, as the prototype's hover title did, is an affordance change for Yue's look.
- Today's Peaks panel (`gui/src/panels/Peaks.svelte`) prints the same names as chips. It retires
  when the rebuild swaps in, and its chips are capped at three words, which the caveat words
  exceed.
- The printed `str(IndexingResult)` and the diagnostics keep the names: a reader there holds the
  API, where the name is the handle.

## Tasks

- [x] 1. `rietx.help` gains `indexing_caveats` (one entry per `IndexCaveat`, with the words as
  `label`, the manual's confidence-gate table as `description`) and `indexing_engines` (projected
  from the engine registry). Both reach `help_registry()`, the generated reference page and the
  GUI's corpus keys, and `tests/test_help.py` crosses each against its vocabulary both ways.
- [x] 2. `next/Candidates.svelte` prints the labels: the caveat list under Grade, the grade line
  beside Adopt, Found by, and the Index step's engine toggles. The dist is rebuilt.
- [x] 3. The Judge browser test asserts the words, and the indexing GUI browser tests pass locally.
- [x] 4. Split `volume_unphysical` into one caveat per cause, with Yue's two labels, everywhere
  the old name lives (§ Context, "The volume caveat splits in two"). A record written before the
  split still loads.
- [x] 5. Both volume caveats leave `INDEX_REFUTING_CAVEATS` and cap the grade (Yue's ruling B,
  § Context, "Both volume caveats cap"): the gate, its tests, `rietx.help`, `_audit.py`, the
  indexing-thresholds note, the manual's gate table and the skill rows. A corrected small-side
  label goes to Yue as a brief.
- [x] 6. The small side's label becomes "cell under 15 Å³" (Yue, 2026-12-17): the caveat's label
  and title and the `INDEX_VOLUME_TOO_SMALL` title in `rietx.help`, and the table above.
- [x] Skill: none. An agent reads `confidence_caveats` and `found_by` as names through the API,
  and the reference row it needs is already the manual's table.

## Acceptance

The Judge step prints no underscore and no caveat name on the synthetic LaB₆ run, by real clicks.

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_help.py tests/test_gui_help.py
.venv/bin/python -m pytest -n 2 --dist loadgroup tests/test_gui_layout_browser.py -k judge
npm --prefix gui test && npm --prefix gui run check
```

## References

The design prototype's caveat and engine words (the GUI workshop, round 11). The confidence gate's
table, `docs/docs/reference/indexing.md` § The confidence gate.

## Handover log

### 2026-12-17 — closed: the small-volume caveat reads "cell under 15 Å³" (PR #2314)

The last open question is answered and the WP is closed. An indexing candidate whose cell is
under 15 Å³ now carries the chip "cell under 15 Å³" on the Judge step, where it read "cell too
small for one atom". The old words were false for a real one-atom cell under 15 Å³, such as the
primitive cell of copper or iron. The new words state the test that fired and claim nothing about
atoms. Nothing else changes: the caveat's name in the API, its grade cap and its diagnostic
message are as they were.

- *Ruled by Yue, 2026-12-17, relayed by the shift lead:* "3. Go with your lean." Item 3 of the
  lead's message was this WP's label question (For Yue (2) in the sixth session's entry), and the
  lean stated there was "cell under 15 Å³", called a clear call: the only option true on every
  cell the caveat can fire on, and it names the actual test.
- *Done.* In `src/rietx/help.py`, the `volume_too_small` entry's label and title ("cell under
  15 Å³", "Cell under 15 Å³") and the `INDEX_VOLUME_TOO_SMALL` diagnostic's title ("The cell is
  under 15 Å³"), mirroring the large side's label-and-title pair. The 15 is a literal, as every
  help entry writes it, and the descriptions already quoted 15 Å³ and needed no change. § Context's
  word table gains the two split rows in place of the stale `volume_unphysical` row, and its two
  paragraphs name the new label. No test pins the label, the GUI reads it from `/api/help`, and
  the manual's reference pages are generated at build, so no dist rebuild and no page edit.
  `git grep -i "too small for one atom"` now finds only the dated records in this WP and WP-2007.
- *Not changed.* The diagnostic's message still prints the floor from
  `engines.DEFAULT_MIN_VOLUME`. WP-2007's § Inherited quotes the 2026-12-03 ruling verbatim,
  including the old label, and stays a record.
- *Measured* (`[dev]` venv, macOS arm64, Python 3.12, on this branch with `origin/main`
  8ac8c38bf merged, under the shift's serial lock, load average 40-60): the fast suite 18629
  passed, 571 skipped, 31 xfailed, 1 failed, 23 errors. No test was added. The 23 errors are the
  manual build's 300 s timeout (`@manual-build`), and the one failure is a wall-clock assertion
  in `test_events_aggregator.py` (2.36 s against a bar of 2.39 s); both are rerun alone below.
  Rerun at `-n 2`: `test_manual.py` and `test_events_aggregator.py` 77 passed, so the manual
  builds warning-free with the new text. `test_help.py`'s anchor test hit the same 300 s build
  timeout twice more, once alone, so it is unconfirmed here and CI is its gate. This branch
  changes no anchor. `test_docs_consistency.py` 60 passed, 1 skipped.
- *Review.* `/code-review high --fix` found nothing important and changed nothing.
- *Reader output.* `python -m tests.reader_output` exits 0, unchanged against the merge-base
  595beb1ef. Its one fit is a Rietveld fit, which indexes nothing. Yue ruled this exact label.
- *Gates.* Ruff clean. CI's Vale steps: 0 errors, 314 warnings, none on a line this branch
  wrote (the two generated lines carrying the new text draw only the existing description's
  "caller" warning).

Next: none. The WP is closed; the floor itself and the small side testing the fixed 15 Å³ rather
than the caller's `min_volume` stay WP-2007's.

### 2026-12-12 — the iron case settled: ruling B stands (PR #2203)

The first of the two questions the sixth session left for Yue is settled without him. A wrong
8.33 Å³ cell on a synthetic iron pattern now grades `medium`, as the true cell does, but that
case lies inside Yue's ruling B, which names bcc Fe as its reason. So both volume caveats keep
capping the grade, and nothing in the code changes. The other fix on offer, refuting a cell
whose declared formula fits less than once, is ruled out as unsound. Only the label question
is left.

- *Q1 settled by Claude under ruling B (2026-12-03), whose text names bcc Fe as its reason;
  checked blind, agreed:* ruling B stands as built. The iron cell is wrong by composition, not
  by the 15 Å³ floor. The checker found the formula test unsound: `formula_units` reads
  0.38-0.87 of Z on inorganic cells, so it bounds Z only from below (its docstring in
  `schemas/indexing.py`). Alternatives: the small side refutes again; the formula test. Q2,
  the label, is with Yue.
- *Done.* This entry and the Status line, recorded by a ghostshift runner from the shift's
  decision funnel of 2026-12-12. No code changed. WP-2007's § Inherited still calls the
  formula test "tier 1"; that line is Mike's WP and goes to him through the shift lead.
- *Verified on main before writing.* `formula_units`'s comment still reads "0.38-0.87 of
  their Z" (`schemas/indexing.py` ~1404).

Next: Yue's answer to the label question below (For Yue (2)); then the one-line change in
`src/rietx/help.py` it names, and close this WP.

### 2026-12-05 (sixth session) — both volume caveats cap, per Yue's ruling B

An indexing candidate whose volume fails one of the two volume checks now reads `medium` at
best instead of `low`. The caveat still names which check failed, and its diagnostic still says
what to look at. A volume bound alone no longer calls a cell wrong, which was Yue's ruling B of
2026-12-03. No candidate's rank moves, since the ranking reads no caveat. One measurement cuts
the other way. On a synthetic bcc Fe list searched below the default floor, the top candidate is
a wrong cubic P cell of 8.33 Å³, and the small-side caveat is the only thing that flagged it.
Under the ruling it now grades `medium`, the same as the true cell ranked below it.

- *Ruling applied.* Quoted verbatim in § Context ("Both volume caveats cap") from WP-2007
  § Inherited, where it was recorded on 2026-12-03 (made on #1999).
- *Done.* `volume_too_small` and `volume_too_large` left `INDEX_REFUTING_CAVEATS`
  (`schemas/indexing.py`), with the vocabulary's docstring saying why. Two test cases moved
  from `low` to `medium` in `test_indexing_consensus.py`: the gate table's volume row and
  `test_each_volume_caveat_names_its_own_cause`. `rietx.help`'s four volume descriptions say
  the caveat caps, and the small side's no longer claims a 15 Å³ cell is smaller than almost
  any crystal's. The two `_audit.py` code rows moved to tier 3 with the ruling as `grounds` and
  `approved="2026-12-03"`. The indexing-thresholds contract gains an "Also 1.13" note. The
  manual's gate table moves both rows to "caps" (five refute, ten cap); a paragraph saying why
  put the page 328 characters over its 50 000 cap, so the reason lives in the help entries. The
  skill's two rows now name two mistakes: quoting the cell before the check its diagnostic
  names, and dropping it as refuted. Both copies were re-synced. Tutorial 03b's printed refuting list was rebuilt. The GUI reads the refuting set from
  the server (`refuting_caveats`), so no GUI text changed and the dist was not rebuilt. The
  Judge step will now draw a volume caveat in the ordinary colour, not the danger colour.
- *Measured* (`[dev]` venv, macOS arm64, Python 3.12), synthetic exact-position lists from
  `generate_reflections` to 145° 2θ, Cu Kα1, `validate=False`, scripts in the runner's scratch:
  - fcc Cu (a = 3.615 Å, 8 lines): the top candidates are cubic F and P at 47.24 Å³, at the
    default floor and at `min_volume=5`. No candidate sits under 15 Å³, so the caveat never
    fires. The primitive cell (11.81 Å³) is never reported.
  - bcc Fe (a = 2.8665 Å, 6 lines): at the default floor the top candidate is cubic I at
    23.55 Å³ and no caveat fires. At `min_volume=5`, all systems, the top candidate is cubic P
    with a = 2.0269 Å (a_Fe/√2), 8.33 Å³, which indexes all six lines and holds 0.71 of an
    Fe atom. It carries `volume_too_small` and now grades `medium`; before this change it
    graded `low`. The true I cell ranks second at `medium`. The primitive cell (11.78 Å³) is
    never reported.
  - Gates, on the tree with `origin/main` merged (f54327470), same venv and platform: the fast
    suite 16861 passed, 480 skipped, 31 xfailed, 0 failed (no test added; two cases changed
    their expected grade). `test_acceptance_indexing.py` 45 passed (13.5 min, run alone via
    the shift's serial lock). Ruff, `ruff format --check examples/tutorials`, `skill_caps`
    (`diagnostics-indexing.md` +360 bytes, 4689 left under its budget), `audit_delta` (3
    changed, 0 new at `unaudited`), `code_references --delta`, `rulebook_limits` and CI's
    Vale steps clean (0 errors).
- *Not generalised.* The small side still tests the fixed 15 Å³, not the caller's
  `min_volume`. That question, and the rows of the floor and the slack themselves, stay
  WP-2007's (noted in its § Inherited).

- *Review.* `/code-review high --fix` returned six findings and fixed four: the skill rows
  forbade both quoting and dropping the cell, so each now names the check to make first; the
  small side's suggestion named only a high-pressure phase; a help sentence did not parse; the
  contract note left out the two-engine floor. Two were declined. The label waits on Yue below.
  A migrated old evidence record keeps its stored kind `refuting`, which agrees with the grade
  it stored.
- *Reader output.* `python -m tests.reader_output` exits 0: its one fit is a Rietveld fit,
  which indexes nothing. The changed diagnostic and help text went to a fresh subagent blind. It
  caught one wrong claim: "a bcc or fcc metal is 11-12 Å³" holds for Cu, Fe, Cr and Ni only
  (Al is 16.6 Å³, Mo 15.6 Å³). The text now names copper and iron, about 11.8 Å³. It also asked
  for "caps the grade at medium" in the caveat entries and for one copy of the metal example;
  both taken. Its call to rename the label and the title goes to Yue below.
- *Settled by Claude, under the sibling capping caveat's form (`INDEX_PREDICTED_BUT_ABSENT`,
  tier 3 with the ruling as grounds):* both volume code rows are tier 3, `approved="2026-12-03"`,
  the date of Yue's ruling B. The alternative was keeping the small side at tier 1 and the large
  at tier 2 with "caps" in the evidence; the action is the maintainer's ruling, not arithmetic
  or Smith's citation.
- *Settled by Claude, under the version rule above `INDEXING_THRESHOLDS_VERSION`:* no bump.
  1.13 is this cycle's number (v1.13.0 shipped 1.12), so the change is an "Also 1.13" line.
- *Settled by Claude, under the manual's 50 000-character page cap:* the gate table says "caps"
  without a paragraph of reasons; the reasons live in the help entries the table links.

- *Generality.* The judge (`generality-review`, on the branch diff at ff665d447) returned, per
  item, unedited:

  **INDEX_VOLUME_TOO_LARGE (code). Holds.** The case against refuting is stronger. The old
  action's only support was Smith's estimate, and that paper tests the estimate, not a
  rejection. No measurement on any data shows that refuting helped, and a better-evidenced check
  already refutes oversized cells.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides; what the caller must now decide | Caps the grade at `medium` and leaves the cell in the ranked list (`_audit.py` row, evidence: "it caps the candidate at medium and leaves it in the ranked list"). The caller should "check the peak list for missed weak lines" (`responds`). | Matches the code. `consensus.grade` (`src/rietx/indexing/consensus.py:769-774`) now sends a volume caveat to `medium`. It fires only when the caller declared a `max_volume` above 1.5 × the estimate, so no default path reaches it. The caller now decides whether an oversized cell is wrong. Two checks help: `supercell_refuted` and `predicted_but_absent`. One effect is not stated anywhere. On real data with no measured zero shift, every candidate is already capped at `medium` by `shift_allowance_assumed` (`consensus.py:31-40`). So there the volume caveat no longer changes the grade at all. Only the caveat and the warning show it. `best_or_none` returns only a cell with no caveats, so it picks no differently before or after. | holds |
  | 2. Kind of ambiguity | `ambiguity=2` (`_audit.py:1745`) | Kind 2 fits. The candidates are enumerable and scored. Whether a large cell is real turns on how complete the line list is, and the data partly show that (weak lines). | holds |
  | 3. Case against acting (against refuting) | Grounds: "a fixed bound on Smith's mean line cannot call a true cell wrong, since missed weak lines put a true cell past it" (`_audit.py:1761-1764`). Evidence: "a true cell fires it whenever fewer than about half its possible lines were picked." | Checked against `quality.volume_envelope`'s docstring (`src/rietx/indexing/quality.py:271-274`): the estimate is 1.40·p × the true volume, where p is the share of possible lines picked. A true cell therefore exceeds 1.5 × the estimate when p < 1/(1.4 × 1.5) ≈ 0.48. The arithmetic holds. A caller who sets `max_volume` from a known Z (`SearchSpec.from_formula`) would keep such a cell. Practice: GSAS-II 5.8.4 and DICVOL06 leave the volume range to the user (`docs/practice.md:1064-1070`, checked from source and manual). That survey covers the search window, not a grade after the search. A refuter with stronger evidence already exists: `supercell_refuted`, based on line counts. | strong |
  | 4. Case for acting (for refuting) | None given for the large side. The handover measured the small side only. | When p ≥ 0.48, a cell this large is wrong, and refuting it kept the grade separating it from the true cell. Leaving it to the caller costs one read of the caveat, no rerun. But only a caller who raised `max_volume` sees it. No measured case shows a wrong oversized cell that `supercell_refuted` missed and this caveat caught. None found. | weak |
  | 5. Tier and source | Tier 3, grounds = the maintainer's ruling B, `approved="2026-12-03"` (`_audit.py:1745, 1761-1765`) | The ruling is recorded verbatim in `docs/wp/2007-indexing-codes-constants-and-gates.md:58-61`, and the date matches. The old tier 2 rested on Smith (1977), which tests the estimate, not a refutation. So tier 3 on the maintainer's ruling is the right seat for the action. The form matches its capping sibling `INDEX_PREDICTED_BUT_ABSENT` (`_audit.py:1710-1722`). The 1.5 factor (`VOLUME_ENVELOPE_SLACK`) is its own row, still unaudited, owed to WP-2007 (the indexing-audit work package). | holds |
  | 6. Dataset families behind the threshold | None given. The threshold sits on the slack's own row. | No family is counted for the 1.5 factor. The 1.40·p reading comes from Smith's ~40 triclinic patterns, which is one citation, not a family count. This change adds no measurement on the large side. The question stays open on the slack row, which is in `UNAUDITED_BASELINE`. | none given (deferred to the slack row) |
  | 7. What says it fired | `volume_too_large` on `confidence_caveats`; the `INDEX_VOLUME_TOO_LARGE` warning | Both are present (`src/rietx/indexing/diagnostics.py:881-893`). `IndexingResult.volume_envelope` carries the estimate for each crystal system, and the candidate carries its volume. The message prints the volume and the 1.5 factor but not the estimate itself. Tests `test_each_volume_caveat_names_its_own_cause` and the gate table in `tests/test_indexing_consensus.py` assert `medium`. | holds |

  Evidence that would change the verdict: a measured case where a wrong cell clears 1.5 × the
  estimate, `supercell_refuted` misses it, and the cap hides it.

  **INDEX_VOLUME_TOO_SMALL (code). Holds, but the maintainer should see one fact.** The case
  against refuting is stronger: a fixed 15 Å³ floor is not a physical bound, and a refiner who
  would act otherwise can be named. However, the one measurement in the change cuts the other
  way, and it was made two days after the ruling it is filed under.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides; what the caller must now decide | Caps the grade at `medium` when the volume is under 15 Å³; "quote the cell only after checking the wavelength and the min_volume" (`_audit.py:1766-1769`) | Matches `consensus.py:728-729`. The test is the fixed `DEFAULT_MIN_VOLUME` (15 Å³), never the caller's own `min_volume`. So it fires only for a caller who lowered the floor to see smaller cells, and it fires on every cell they asked to see. The caller must now decide from composition whether a sub-15 Å³ cell can hold an atom. The package reports `CellCandidate.formula_units` when `index_pattern` is given `formula=` (`src/rietx/schemas/indexing.py:1400-1408`). | holds |
  | 2. Kind of ambiguity | `ambiguity=2` | Kind 3 fits more closely. In the author's Fe probe, the line positions do not separate the 8.33 Å³ P cell from the true 23.55 Å³ I cell: both index all six lines, and the wrong one ranks first. What separates them is the specimen's atomic volume, a fact outside the pattern unless a formula is passed. Under either kind, Rule 1 asks for the number to be reported without a refutation, so the cap is consistent with both. | partly (2 is defensible; 3 is closer) |
  | 3. Case against acting (against refuting) | Grounds: "a fixed 15 Å³ floor cannot call a true cell wrong, since Cu's or Fe's one-atom primitive cell sits under it" (`_audit.py:1778-1781`) | The arithmetic is correct: 3.615³/4 = 11.81 Å³ and 2.8665³/2 = 11.78 Å³. The constant's own comment (`src/rietx/indexing/engines.py:104-106`) still calls a sub-15 Å³ cell "smaller than a single atom's exclusion volume… a numerical artefact". The new grounds contradict that comment. Practice leaves the volume range to the user (`docs/practice.md:1064-1070`). The author's own probe weakens the strongest example: "Neither metal's primitive cell was ever reported, because the search reports the conventional cubic cell" (WP-2249 handover, lines 210-213). The only real cell named that a search would report directly is a simple-hexagonal Si phase near 16 GPa at about 13 Å³. That value is recalled and was never checked, by this change or by WP-2007 line 50. | strong on principle; no observed true cell was refuted |
  | 4. Case for acting (for refuting) | Handover, lines 150-152: "On a synthetic bcc Fe list searched below the default floor, the top candidate is a wrong cubic P cell of 8.33 Å³, and the small-side caveat is the only thing that flagged it. Under the ruling it now grades `medium`, the same as the true cell ranked below it." | This is a measured cost of the change. It is one synthetic list with exact positions, run with `min_volume=5`. It is development data with a known truth. The grade no longer separates the wrong top cell from the true one; only the caveat and the warning do. Leaving the call to the caller costs one read, no rerun. But a refiner who knows the specimen is iron rejects 8.33 Å³ by composition (0.71 of an Fe atom), not by the 15 Å³ floor. So the case supports a composition test, not a fixed floor. The ruling is dated 2026-12-03 and the measurement 2026-12-05. The handover states the measurement but asks the maintainer nothing about it; its "For Yue" question covers only the label. | real but narrow |
  | 5. Tier and source | Tier 3, ruling B, `approved="2026-12-03"` | The ruling is recorded verbatim (`docs/wp/2007-…md:58-61`). The old tier 1 ("arithmetic") rested on a physical claim that arithmetic contradicts, so leaving tier 1 is correct. No program default was cited or checked for a grade after the search. | holds; the approval predates the Fe measurement |
  | 6. Dataset families behind the threshold | None for the threshold; `DEFAULT_MIN_VOLUME` is "its own row" | The 15 Å³ row is unaudited and owed to WP-2007, and its comment now disagrees with this row. The probe is one family: synthetic, two elements, Cu Kα1, exact positions. It measures that the caveat fires, and validates nothing. | none given (deferred) |
  | 7. What says it fired | `volume_too_small` on `confidence_caveats`; the `INDEX_VOLUME_TOO_SMALL` warning | Both are present (`diagnostics.py:869-880`). The message prints the volume and the floor. `formula_units` gives the discriminating number when the caller passed a formula. The same two tests assert `medium`. | holds |

  Evidence that would change the verdict: the maintainer, shown the Fe measurement, ruling that a
  top-ranked sub-cell should still read `low`. A test against composition would also change it:
  refuting where `formula_units` < 1, which would be a tier-1 fact where the fixed 15 Å³ floor is
  not one.

  **INDEX_VOLUME_TOO_SMALL.suggestion (suggestion, tier 1). Weak.** Every sentence is
  arithmetically true. But the example it adds names a cell the author's probe shows never
  reaches this diagnostic. It also leaves out the one reading the probe did reach, and on that
  measured firing the new text reads as reassurance about a wrong cell. (Its table: what it
  decides, holds as described but incomplete; ambiguity 3, holds; case against the text,
  strong, since on the iron list it offers the iron primitive cell as a reason a small cell can
  be real; case for, real, since it corrects the old false claim; tier 1, holds; families, n/a;
  what says it fired, holds.) Evidence that would change the verdict: text that also names the
  sub-cell reading, telling the reader to compare with a larger candidate that indexes the same
  lines, or to pass `formula=` and read `formula_units`.

  *Author's answers.* On the suggestion: taken. It now names the sub-cell reading second, after
  the wavelength, with both ways to see it, and the help entry says the same. On the small
  side's measurement: it now goes to Yue below as a question of its own. On the
  `DEFAULT_MIN_VOLUME` comment contradicting the new grounds: the floor's row is WP-2007's, and
  the comment is noted in its § Inherited.

**For Yue (1): does the iron measurement change ruling B on the small side?** It would amend
your ruling, so it is yours. The small-side caveat fires only when a caller lowers the search's
volume floor below its default 15 Å³. On a synthetic iron pattern searched with the floor at
5 Å³, the top candidate was a wrong cubic cell of 8.33 Å³, which holds 0.71 of an iron atom.
The true cell (23.55 Å³) ranked second. Before ruling B the wrong cell graded `low` and the true
one `medium`; now both grade `medium`, and only the caveat and its warning mark the wrong one.
The ranking is the same either way. Importance: minor, since only a caller who lowered the
floor sees it, and the warning still names the cell.

Aim: a grade a reader can trust for a cell found below the default floor.

- *Keep B (as built).* No change. A real cell under 15 Å³ is never called wrong. The cost is the
  iron case above.
- *Small side refutes again.* One line, undoable. The iron cell goes back to `low`. Any real
  cell under 15 Å³ is called wrong too; none was seen reported in the probe.
- *Refute only when the declared formula does not fit* (`formula_units` under 1, read only when
  the caller passes `formula=`). The physical test a refiner applies to the iron case. New
  work, and it belongs to WP-2007, which owns the floor.

Practice: GSAS-II 5.8.4 and DICVOL06 leave the volume range to the user (`docs/practice.md`
§ A volume window from the formula, in indexing; GSAS-II checked from source, DICVOL06 from its
manual). Whether any program grades a cell by its volume after the search was not checked.

Recommendation: keep B, a lean. The crux is whether a fixed floor may call a cell wrong. The
iron cell is wrong because of what iron is, not because it is under 15 Å³, so the right
refuter is the composition test, filed with WP-2007. Refuting again loses there: it would also
refute a real cell. A real pattern where a top-ranked cell under 15 Å³ misleads with no larger
candidate beside it would flip this.

**For Yue (2): the small side's label.** You asked for a corrected label for `volume_too_small`,
because "cell too small for one atom" is false for a real one-atom cell under 15 Å³, such as
the primitive cell of bcc Fe or fcc Cu (about 11.8 Å³ each). This is a name on the GUI's Judge
step with no standard term in the field, so it is yours. The label is the chip text under
Grade; the caveat's name in the API does not change. The probe above changes the premise
slightly. Neither metal's primitive cell was ever reported, because the search reports the
conventional cubic cell. The caveat fired once, on Fe's wrong 8.33 Å³ cell, where "too small
for one atom" is true.

What each candidate says on the two metals:

| Label | Cu (never fires) | Fe's wrong P cell, 8.33 Å³ | A real one-atom cell, 11.8 Å³ |
|---|---|---|---|
| keep "cell too small for one atom" | nothing shown | true | false |
| "cell under 15 Å³" | nothing shown | true | true |
| "below the default volume floor" | nothing shown | true | true |

- *Keep:* no change. It is false only for a cell the probe never saw reported.
- *"cell under 15 Å³":* states the test and claims nothing about atoms. It carries a number,
  which goes stale if the floor ever moves.
- *"below the default volume floor":* names the search setting the caller lowered. It needs the
  reader to know the search has a floor.

Lean: "cell under 15 Å³", a lean. The crux is whether a chip may state a cause its test cannot
check. Keeping the label loses there: it is true on every case measured, but the test cannot
tell a one-atom cell from a fraction of one. A reported primitive metal cell would make it a
clear call. Each option is a one-line change to `src/rietx/help.py` and the table in § Context.
A new label also changes the diagnostic's title, "The cell is too small for one atom", to match.

Next: Yue's two answers. (1) Keeping B needs nothing; refuting again is one line in
`INDEX_REFUTING_CAVEATS` plus the tests, help, audit row and manual row this entry lists; the
composition test goes to WP-2007. (2) A label is `src/rietx/help.py`'s `volume_too_small`
label and title, the diagnostic's title and the table in § Context, with no
dist rebuild. Then close this WP.

### 2026-12-03 (fifth session) — the volume caveat split in two

An indexing candidate whose volume fails a check now says which check it failed. A cell under
15 Å³ reads "cell too small for one atom", and a cell over 1.5 times Smith's estimate reads
"predicts many more peaks than observed", Yue's two labels. Each raises its own diagnostic, with
a message and a suggestion for its own cause. Grades and ranks do not move, since both sides
still refute as the one caveat did. The independent review found that neither refutation has
grounds a competent refiner would accept unanimously, so whether each side should refute or
only cap is a question for Yue below.

- *Ruled by Yue, 2026-12-03:* split `volume_unphysical` into one caveat per cause, labelled
  "cell too small for one atom" and "predicts many more peaks than observed".
- *Settled by Claude, under the caveat naming convention (a quantity and its state, as
  `indexed_fraction_low`):* the members are `volume_too_small` and `volume_too_large`, and the
  codes `INDEX_VOLUME_TOO_SMALL` and `INDEX_VOLUME_TOO_LARGE`. The alternative was naming the
  test (`volume_below_floor`, `volume_above_envelope`), which reads as mechanism rather than
  cause.
- *Settled by Claude, under the version rule above each constant:* indexing thresholds
  1.12 → 1.13, the first change since 1.13.0 shipped 1.12. Schema stays 0.63, already this
  cycle's bump, with an "Also in 0.63" note. A record written before still loads: a
  `mode="before"` validator on `CellCandidate` and `CandidateEvidence` reads the old name as the
  side the record's own volume names. No reader in the package re-reads a stored
  `IndexingResult` (no `READ_POINTS` entry; the GUI holds one per session), so the validator
  serves a caller's saved JSON.
- *Readers of the old name found by `git grep`:* `IndexCaveat` and `INDEX_REFUTING_CAVEATS`
  (`schemas/indexing.py`), `consensus.caveats_for`, a comment each in `consensus.py` and
  `quality.py`, `diagnostics.candidate_diagnostics` and `_PER_CANDIDATE_CODES`, `rietx.help`
  (caveat arm and diagnostic arm), `_audit.py` (two rows and two baselines), the GUI's key
  corpus `tests/data/gui/help_keys.json` (regenerated; `gui/src` holds no caveat literal, so
  no dist rebuild), the manual's gate table (`reference/indexing.md`), the skill's three
  copies of `diagnostics-indexing.md`, tutorial 03b's printed output (rebuilt), and the
  indexing gallery's glossary (`tests/indexing_gallery.py`). Left as history: WP-1019, 1024,
  1026, this WP's earlier entries and its review page.
- *Not generalised:* `bravais_ambiguous`, `geometric_ambiguity` and `not_validated` each name
  two causes too. Yue's ruling covers the volume caveat only.
- *Sibling fixed:* the gallery's caveat glossary was a hand-copied list that had drifted
  (`predicted_but_absent` listed as refuting since C3). It is now read off the vocabulary.
- *Review.* `/code-review high --fix` returned seven findings and fixed four in one commit: the
  envelope's line ("the 20th line, or the last on a shorter list"), the large side's `responds`
  text, a docstring and a misplaced gallery comment. Three were declined. The small side
  refutes a cell under a caller's lowered floor: that waits on the question below. The help
  text spells 15 Å³ and 1.5 where the messages read the constants: building help text from
  `indexing` constants is a layering change to `help.py`. A migrated old record keeps its
  stored `INDEX_VOLUME_UNPHYSICAL` diagnostic: remapping the code beside its stored message
  would make the record less consistent.
- *Reader output.* `python -m tests.reader_output` reports no change: its one fit is a Rietveld
  fit, which indexes nothing. The two new diagnostics' text went to a fresh subagent blind. It
  caught one wrong claim: a weak line the picker missed *raises* Smith's estimate, and the
  draft said lowers. It also cut a clause repeating "below 15 Å³" and a suggestion to check a
  `min_volume` the caller had just lowered. All three changes were taken.
- *Generality.*
  The judge (`generality-review`, dispatched on the branch diff at 542e3e971) returned, per item:

  - `INDEX_VOLUME_TOO_LARGE` (code, tier 2, ambiguity 2): **weak.** "The tier-2 citation tests
    Smith's volume estimate on triclinic cells. It does not test rejecting a cell, and the code
    fires only where the caller declared a larger `max_volume`." By the package's own reading of
    Smith (`quality.py`), the estimate is 1.40·p times the true volume, so the caveat refutes the
    true cell whenever p < 1/(1.4 × 1.5) ≈ 0.48, fewer than half the possible lines picked down
    to d_N. A caller who set `max_volume` from a known Z (`SearchSpec.from_formula`) disagrees.
    The sibling refuting codes are tier 3 with the maintainer's approval; at tier 2 this one
    needs neither. "Evidence that would change the verdict: a benchmark showing that a true cell
    is never more than 1.5 × the estimate when lines are missing, or a program that refutes such
    a cell by default. Otherwise the row belongs at tier 3 with the maintainer's approval, or the
    caveat should cap the grade instead of refuting."
  - `INDEX_VOLUME_TOO_LARGE.suggestion` (tier 1, ambiguity 3): **weak.** The evidence said a
    narrower `max_volume` brings the cell inside the envelope; it drops the cell from the search.
    The suggestion left out the reading where the cell is real (missed weak lines).
  - `INDEX_VOLUME_TOO_SMALL` (code, tier 1, ambiguity 2): **fails.** "The tier rests on
    'arithmetic', but the action rests on a physical claim, 'too small to hold one atom', and
    arithmetic from known lattice constants contradicts that claim. The code also fires only for
    a caller who asked for smaller cells." One atom per primitive cell in 11.8 Å³ for Cu, 11.8 Å³
    for Fe, 10.9 Å³ for Ni, 12.0 Å³ for Cr (recalled constants); simple-hexagonal Si near 16 GPa
    at about 13 Å³ (recalled). The caveat tests the fixed 15 Å³, never the caller's lowered
    floor, so it refutes every cell the caller lowered the floor to see. "Evidence that would
    change the verdict: a measured count showing that candidates between a lowered floor and
    15 Å³ are artefacts in every family tried, including a high-pressure dataset. Alternatively,
    a change that tests the caveat against the caller's own `min_volume`, or reports the volume
    without refuting."
  - `INDEX_VOLUME_TOO_SMALL.suggestion` (tier 1, ambiguity 3): **holds.** The λ³ scaling is
    physics. It omitted the reading where the cell is real.
  - `INDEX_VOLUME_UNPHYSICAL` and its suggestion (deleted, unaudited): **holds** both. "Both
    tests still fire under the new names, and old records still load."

  *Author's answers.* On both codes: the split keeps the one caveat's refuting behaviour, which
  was never audited; CI's audit check made the new names enter tiered, so the tiers are the
  author's and the refutation goes to Yue below. On the suggestions: taken; both now name the
  reading where the cell is real, and the large side's evidence says what narrowing does. On the
  "one atom" wording: the help text and the message no longer claim it; Yue's label still does,
  and the question below says so.
- *Measured* (`[dev]` venv plus playwright, macOS arm64, Python 3.12). On the tree with
  `origin/main` merged at the handover: the fast suite 16876 passed, 468 skipped, 31 xfailed,
  0 failed; the branch adds four test cases in `test_indexing_consensus.py` and two silence
  pairs (`tests/silence.py`), 0.00 s each in the junit file. Before the merge, on 542e3e971,
  it had failed three: the manual page over its 50000-character cap, the two codes with no
  silence pair, and a stale skill API index; all three were fixed. `test_acceptance_indexing.py`
  45 passed (18 min, on the branch before the merge). Vitest 1133 passed in 74 files;
  svelte-check 0 errors in 514 files; `test_gui_layout_browser` and `test_gui_peaks_browser` 68
  passed; ruff, `rulebook_limits`, `audit_delta` and CI's Vale steps clean (0 errors).

**For Yue: should each volume caveat refute the candidate, or only cap its grade?** The split
kept both refuting, as the one caveat was. Refuting forces the grade to `low`. Capping holds it
at `medium` at best. The generality judge found the grounds for refuting weak on both sides.
Small side: the test is a fixed 15 Å³, and it fires only when the caller lowered `min_volume`
to look below it. The caveat then refutes every cell the caller asked to see. One-atom cells
under 15 Å³ exist: the primitive cells of fcc and bcc metals are 11-12 Å³, and a high-pressure
Si phase about 13 Å³. Your label, "cell too small for one atom", rests on that 15 Å³ claim, so
it is generous at the margin. Large side: by the package's own reading of Smith, a true cell
lands above 1.5 times the estimate whenever fewer than about half the possible lines were
picked. The two sibling refuting caveats carry your dated approval; these two never did.
Options: (A) keep both refuting, and approve the two rows as tier 3 with your date; (B) both
cap, so the cell stays at `medium` at best and its label still says why. Both are one-line
changes and undo cleanly. Lean: B, a lean. The crux is whether a fixed bound may call a true
cell wrong. B loses nothing a reader sees except the forced `low`. A measured case of a true
cell under either bound would make B a clear call. The finding is folded into WP-2007's
`### Inherited` either way.

Next: Yue's answer above. A is two `_audit.py` rows; B is `INDEX_REFUTING_CAVEATS`, the manual's gate table and the two rows. Then close this WP.

### 2026-12-03 (fourth session) — Yue's rulings on the five words applied

- *Ruled by Yue, 2026-12-03,* on the review page's five questions: "1. A, 2. A, 3. A, 4. B, 5. B".
  The build carried A everywhere, so two labels changed in `src/rietx/help.py`:
  `shift_allowance_assumed` now reads "zero shift not measured" and `volume_unphysical` reads
  "implausible volume". The table in § Context records each ruling.
- *Yue's question on 5:* "what does implausible mean here, though?" The caveat claims the cell
  volume is under 15 Å³ (`engines.DEFAULT_MIN_VOLUME`, less room than one atom needs) or over
  1.5 times Smith's (1977) estimate of the largest cell that could produce only the observed
  lines down to the N-th line's d-spacing (`VOLUME_ENVELOPE_SLACK` × `quality.volume_envelope`,
  N at most 20). The upper bound reads the observed line list, so the review page's "the test uses
  neither the data nor the fit" was too strong: it reads no intensity and no fit, but it does read
  the line positions. "volume out of range" names the same test with no judgement in it, and is
  offered to Yue as a proposal; the build keeps Yue's pick.
- *Done.* Merged `origin/main` and rebuilt the dist. The review page records the rulings. Its
  pictures are unchanged, since the synthetic LaB₆ run raises neither caveat.
- *Measured* (`[dev]` venv plus playwright, macOS arm64, Python 3.12), on the merged tree:
  vitest 1133 passed in 74 files; svelte-check 0 errors in 514 files; `test_vale`, `test_help`,
  `test_gui_help`, `test_gui_dist`, `test_docs_consistency`, `test_manual_api` and
  `test_gui_manual` 171 passed and 1 skipped, after regenerating the WP index; every
  `tests/*_browser.py` file 208 passed and 1 failed under `-n 4`, the failure
  `test_structure3d_browser`'s drawing check, which passed alone (8 of 8); ruff,
  `rulebook_limits` and CI's Vale steps clean (0 errors).

Next: Yue's word on "volume out of range" against "implausible volume"; then close the WP.

### 2026-12-03 (third session) — main merged, the accept list regenerated, the review page

- *Done.* Merged `origin/main`; the committed dist conflicted, so it took `main`'s side and was
  rebuilt. Regenerated the Vale accept list (`docs/vale/terms.py` adds `SVD`), the one failure in
  the second session's fast suite. Wrote the review page `docs/wp/2249-screenshots/README.md`:
  before and after crops of the Judge step and the engine toggles at device scale 2, and the five
  words as questions with a lean each.
- *Measured* (`[dev]` venv plus playwright, macOS arm64, Python 3.12), on the merged tree:
  `test_vale.py` 21 passed; vitest 1106 passed in 73 files; svelte-check 0 errors in 512 files;
  `test_gui_layout_browser` and `test_gui_peaks_browser` 63 passed; `test_docs_consistency` 56
  passed and 1 skipped; ruff, `rulebook_limits` and CI's Vale steps clean (0 errors).

Next: Yue's look at the five words on the review page. A ruling is a change to the labels in
`src/rietx/help.py` § `INDEXING_CAVEAT_HELP`, a dist rebuild and the table in § Context, then
close the WP.

### 2026-12-02 (second session) — the words land; five of them wait on Yue's look

The Judge step at `/next` now says why a candidate's grade falls short in words a person reads
("too few lines for the usual figures"), and names the engines that found it as "dichotomy, SVD,
trial and error". The Index step's engine toggles read the same. The words live in `rietx.help`,
so the manual's settings page lists them too, and a new caveat or engine without words fails a
test the day it lands. Five wordings are not settled. Three are new candidates, and two are the
prototype's, read against the rule each caveat names. All five wait on Yue's look, in PR #1970.

- *Done.* `rietx.help` gains `indexing_caveats` (14 entries, the words as `label`) and
  `indexing_engines` (the registry's descriptions projected, every registered engine an entry).
  Both reach `help_registry()`, `GET /api/help`, the generated `reference/settings.md`, the GUI's
  `ARMS` and its key corpus. `Candidates.svelte` reads each through `labelFor`: the caveat list
  under Grade, the grade line beside Adopt, Found by, and the engine toggles. The dist is rebuilt.
  `test_help.py` crosses both arms against `IndexCaveat` and the engine registry both ways, and
  holds the caveat words to seven words and unique (`PHRASE_ARMS`), the engines to the chip rule.
- *Review.* `/code-review high --fix` made six changes, committed as one: the two "Le Bail" words
  made mode-neutral, the caveat fallback without the corpus prints without underscores (as
  before), every registered engine gets an entry, two descriptions name every case that fires
  them, and the reference page's lead and arm count corrected. Two findings were declined. "zero
  shift assumed" stays for Yue's look below. The popover beside Adopt still quotes the code's
  names, from `session._unpicked_note`. That sentence is also the label of the history node an
  adoption commits, so changing it reaches outside this WP.
- *For Yue to look at.* Screenshots at 1440 × 900 in `docs/wp/2249-screenshots/`: `judge-*` and
  `index-form-*` light and dark, `before-judge-light.png` from `main`. They show only the one
  caveat the synthetic LaB₆ run raises, so the table in § Context is the full list. Five words:
  1. `indexed_fraction_low`: "explains too little intensity" (new). The prototype gave it the
     words of `indexed_lines_low`, which caps where this one refutes.
  2. `validation_failed`: "whole-pattern check failed" (new; the prototype said "Le Bail").
  3. `not_validated`: "not checked by a whole-pattern fit" (new; the prototype said "Le Bail").
  4. `shift_allowance_assumed`: the prototype's "zero shift assumed". The caveat fires when the
     shift was not measured and the window was widened for it. A reader may take the words to
     mean the shift was assumed zero. An alternative is "zero shift not measured".
  5. `volume_unphysical`: the prototype's "volume the data cannot support". The test is against
     a physical floor and Smith's envelope, not the data. An alternative is "implausible volume".
- *Not generalised.* Today's Peaks panel (`panels/Peaks.svelte`) still prints the names as chips.
  It retires with the swap-in, and its chips hold three words.
- *Measured* (`[dev]` venv plus playwright, macOS arm64, Python 3.12): on the final tree, `test_help`, `test_gui_help`, `test_gui_dist`, `test_manual_api` and `test_docs_consistency` 136 passed and 1 skipped; `test_gui_layout_browser` and `test_gui_peaks_browser` 61 passed (CI installs no playwright, so these run only here); vitest 1103 passed in 73 files; svelte-check 0 errors; ruff, the tutorials format check and CI's Vale steps clean (0 errors). The branch adds two python tests (`test_help.py`) and one vitest case. The fast suite on f60473a57: 16779 passed, 468 skipped, 31 xfailed and 1 failed. The failure was `test_vale.py::test_the_accept_list_is_its_generators_output`, a stale Vale accept list; regenerated, `test_vale.py` 21 passed.
- *Generality.* Not dispatched: no row of `_audit.py` moved and no heuristic was added. The
  seven-word cap is a test's bound on display words.
- *Reader output.* `python -m tests.reader_output` reports no change against c7fc24447.

Next: Yue's look at the five words. A ruling is a change to the labels in
`src/rietx/help.py` § `INDEXING_CAVEAT_HELP`, a dist rebuild and the table in § Context, then
close the WP.

- **2026-12-02** — created. No open WP owns the words: WP-2240 is closed with the item in its
  look, and the milestone record's § Owed to the port names no WP for it. The premise was checked
  by real clicks at `/next` on c7fc24447 (§ Context).
