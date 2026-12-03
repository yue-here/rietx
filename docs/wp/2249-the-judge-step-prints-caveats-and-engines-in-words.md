# WP-2249 — the Judge step prints caveats and engines in words, from `rietx.help`

Milestone: gui-overhaul · Status: 🔄 2026-12-03 — claimed by ghostshift MacBook-Air-c4aacd: task 4, the volume caveat split in two (Yue's ruling of 2026-12-03)
Depends on: —
Priority: P3 2026-12-02 — a view over what the fit already knows: the code words are readable to an expert, and the manual's table translates them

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
| `volume_unphysical` | implausible volume | ruled by Yue 2026-12-03 (B) |
| `supercell_refuted` | a smaller cell explains it | prototype |
| `dichotomy` | dichotomy | prototype |
| `svd` | SVD | prototype |
| `trial_error` | trial and error | prototype |

**The volume caveat splits in two** (task 4). Yue asked what "implausible volume" means, and the
fourth session's answer was that one name covers two tests. A cell under 15 Å³
(`engines.DEFAULT_MIN_VOLUME`) is too small to hold an atom. A cell over 1.5 times Smith's (1977)
estimate (`quality.VOLUME_ENVELOPE_SLACK` × `quality.volume_envelope`) predicts many more lines than
the pattern shows down to its 20th line's d-spacing. *Ruled by Yue, 2026-12-03:* split the caveat
into one member per cause, labelled "cell too small for one atom" and "predicts many more peaks than
observed". The split reaches past the Judge step: `IndexCaveat`, `INDEX_REFUTING_CAVEATS`,
`consensus.caveats_for`, the `INDEX_VOLUME_UNPHYSICAL` diagnostic, `rietx.help`, `_audit.py`, the
manual's gate table and the agent skill's diagnostic rows.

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
