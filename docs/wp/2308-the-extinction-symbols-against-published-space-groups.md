# WP-2308 — The extinction symbols, checked against the published space groups

Milestone: unscheduled · Status: ✅ 2026-12-22 — every task done (PR #2164, tutorial 03 rebuilt), and the landing page no longer calls the round-robin corundum SRM 676a
Track: The fit has no reference
Depends on: 2010 (the feature registry and the `reference_kind` join, PR #1266); 2076 soft (PR #1738 moves the PbSO₄ row's answer)

## Goal

The `extinction_symbols` feature carries a validation-matrix claim for each real pattern in
the tree whose screen runs in a test. Each claim states the compound's published space group,
the class the screen names, and whether that class lists the group. It is tiered by
DESIGN-RULES.md § Rules, 2. Today the feature is verified by two unit tests and validated by
nothing (`docs/VALIDATION.md` § `extinction_symbols`). *Ruled 2026-12-08, option (c): a space
group from another specimen does not validate, so the claims became a `GAPS` note and no row.*

## Context

WP-2010's last open task asked for this as one of three follow-ups "for data already in the
tree". The other two are owned: the Le Bail and Pawley cell against SRM 660c is WP-2072
(issue #1259), and LaMnO₃'s Pn′ma′ sits in WP-1327's `### Inherited` (issue #1260).

The real patterns whose screen a test runs, re-measured on 2026-12-08 at `be05e4760`
(macOS arm64, `[dev]`, Python 3.12; ΔBIC is each class's score against the absence-free
reference fit, negative favouring the class):

| Pattern | Test | Answer today | Published group (source) | Does the answer list it? |
|---|---|---|---|---|
| Corundum, lab Cu (`qarr/corundum.prn`) | `test_extinction_symbol.py::test_corundum_returns_the_class_listing_its_published_group` (renamed on this branch) | `R - c -` = {R 3 c, R -3 c}, ΔBIC −45.8 | R -3 c: Lewis, Schwarzenbach & Flack (1982), *Acta Cryst.* A38, 733 (COD 9007496) | yes, listed and not chosen |
| NAC, 11-BM | `test_extinction_symbol.py::test_nac_returns_the_centred_class_and_claims_nothing_more` | `I - - -`, six groups; every other class refuted | I 2₁3: Courbion & Férey (1988), *J. Solid State Chem.* 76, 426 (COD 1000236) | yes, one of six; the 2₁ adds no absence under I |
| Fluorapatite, lab Cu (`FAP.XRA`) | `test_extinction_symbol.py::test_fap_leads_with_the_p63_class_and_abstains_on_one_position` | abstains; `P 63 - -` = {P 6₃, P 6₃/m, P 6₃22} leads at ΔBIC −8.2 on one testable position | P 6₃/m: Hughes, Cameron & Crowley (1989), *Am. Mineral.* 74, 870 (COD 9001232); Comodi et al. (2001), *Phys. Chem. Minerals* 28, 219 (COD 9006952) | abstains; the leading class lists it |
| PbSO₄, lab X-ray (`gsas2_pbso4.gpx`, Hill 1992) | `test_extinction_gate.py::test_pbso4_xray_abstains_on_two_silent_positions` (renamed since filing) | abstains; `P c - a` leads at −66.6, `P c - n` second at −49.6 | Pbnm = Pnma, here `P c m n` in the `P c - n` class: Miyake et al. (1978), *Am. Mineral.* 63, 506 (COD 9000652); also Jacobsen et al. (1998) and Antao (2012) | abstains; the leader does not list it, the runner-up does |

The groups were read from the COD depositions of each paper (public domain). The papers
are not held on this machine (`paper-reader find` returned no match for any of the four),
so the single-crystal method is read from the deposition's title for Comodi et al. and
recalled for the other three. Each pattern is a different specimen from its study.

**The corundum file is not SRM 676a.** `corundum_screen` loads `qarr/corundum.prn`, the
IUCr CPD round robin's pure corundum pattern, which `tests/data/README.md` documents as a
corundum specimen and not as 676a. A row on it cites the published group, not a
certificate, and names the `qarr` dataset. The matrix's `srm676a` dataset description
called the file "NIST SRM 676a corundum"; corrected on this branch.

**The tier is the open question, and it went to the maintainer on 2026-12-08** (§ Handover
log). A published space group comes from another specimen. Rule 2's examples of an
independent measurement (a certified cell, a weighed composition, a composition from
another probe) do not say whether that counts. WP-1327 carries a related question for
Moussa et al.'s LaMnO₃ moment, which differs in two ways (handover log).

## Non-goals

- Changing the screen. WP-2076 and WP-1910 own its behaviour.
- New data. A pattern not in the tree is a separate follow-up.

## Tasks

- [x] Settle the tier of a published space group from another specimen, with WP-1327's
      Moussa question. Bring it to the maintainer only if Rule 2's text does not settle it.
      *2026-12-08:* brought (handover log); Moussa differs and is noted in WP-1327. Ruled
      the same day: option (c), no new tier (second 2026-12-08 entry).
- [x] Per pattern above, the published space group with its source (author, year, journal),
      read through the paper-reader skill. Confirm the corundum file's provenance.
      *2026-12-08:* in § Context, read from the COD depositions because no paper is held.
      The corundum file is a round-robin specimen, not 676a.
- [x] The validation-matrix claims, `features=("extinction_symbols",)`, after PR #1738 lands,
      each stating whether the named class lists the published group. A screen that abstains
      is recorded as abstaining, never as agreement. *2026-12-08, under (c):* a `GAPS` entry
      in `tests/validation_matrix.py` instead of rows, with the four answers.
- [x] `docs/VALIDATION.md` regenerated (`python -m tests.validation_matrix`).
- [x] The four `srm676a` `certificate` rows retiered (2026-12-08, under (c)).
- [x] The corundum pattern's remaining "SRM 676a" labels, listed under *Done* in the first
      2026-12-08 entry, corrected. The landing page's wording is the maintainer's.
      *2026-12-10:* 68 labels in 37 source files, swept by class (handover log).
- [x] Skill: none expected. The validation record is for the developers (ruled 2026-10-27,
      WP-2010). *2026-12-10:* one skill row called the pattern "certified corundum";
      relabelled, no guidance changed.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_validation_matrix.py tests/test_extinction_symbol.py tests/test_extinction_gate.py -q
```

## References

- DESIGN-RULES.md § Rules, 2; WP-2010 (the registry); WP-2072 and WP-2306 (the same shape for
  a cell and a size).

## Handover log

- **2026-12-22** — The landing page no longer says that rietx was checked on a certified
  corundum it never measured, so the WP closes (docs and page copy only, PR #2521).
  - *Done,* as the 2026-12-20 entry settled: the c/a row is dropped from
    `docs/landing/src/index.html`. The indexing row is now "Round-robin corundum", and its
    reference says the ppm are against SRM 676a's cell, certified for another specimen.
  - Yue was shown this as settled on 2026-12-22 and did not object.
  - *Next.* Nothing here.

- **2026-12-20** — settled: the landing page drops its corundum c/a row and relabels the
  indexing row (ghostshift runner, decision-funnel batch). No code or page changed in this
  entry. The 2026-12-11 entry asked the maintainer, on the reading that the page's words are
  his. The tree says otherwise: `docs/landing/README.md` has the page written with Claude
  Code, only `why.html` is his verbatim, and work packages edit the page's copy routinely.
  Wording is not among the visual-design trigger's items either.
  - **Settled by Claude under the manual's precedent of 2026-12-10 and the landing section's
    own scope sentence, checked blind.** The section lists checks "referenced to something
    outside the package" (`docs/landing/src/index.html`, near line 171), and its rows quote
    `docs/VALIDATION.md`, which now calls this dataset a characterisation that claims no
    accuracy. So the c/a row (+29 ppm against another specimen's certificate) is dropped, as
    the manual dropped its row. The indexing row's check (the correct cell ranked first) is
    real: it is relabelled "round-robin corundum", and its "referenced to" cell says the ppm
    are against SRM 676a's cell, certified for another specimen, or drops the ppm. The blind
    checker picked the same, as a clear call. Alternatives weighed: relabel both rows and
    keep the c/a row as drift; keep the page; drop both rows.
  - **Next:** the page edit above (two rows in `docs/landing/src/index.html`), then close the
    WP, moving its narrative to the v1.14 record.

- **2026-12-11** — a repair, and one question for the maintainer (ghostshift runner,
  close-only batch, PR #2179). Two commits landed on PR #2164's branch after the last entry,
  and no entry recorded them, so the status still said tutorial 03 waited on a rebuild. It
  does not: the second entry below reconstructs both commits. Every task is now done. The WP
  stays open on the landing page alone, whose words are the maintainer's. This repair changed
  only this file and the index.

  *Question for the maintainer.* The landing page's validation table
  (`docs/landing/src/index.html`, lines 177 and 181) still names the lab corundum pattern
  "NIST SRM 676a corundum". This WP found it is a round-robin specimen, not SRM 676a. The
  c/a row (+29 ppm) compares it with SRM 676a's certified cell, which belongs to another
  specimen, so that row reads as a check against a certificate when it measures drift only.
  The indexing row (correct cell first, a +89, c +60 ppm) has the same label. Everything else
  in the tree was relabelled on 2026-12-10, and the manual's table of checks against a
  certificate dropped its corundum row for the same reason. The choices: relabel both rows in
  your words, drop the c/a row as the manual did, or keep the page as it is. Whichever you
  pick closes this WP. Nothing else waits on it.

  Next: the maintainer's answer above; then close the WP, moving its narrative to the v1.14
  record.

- **2026-12-10 (second)** — (reconstructed post hoc, from the two commits' stat and messages;
  dated by them.) Two commits landed on PR #2164's branch after the entry below, and the PR
  merged at 06:29 UTC.

  *Done.* `a024a7e76` (03:30 UTC) rebuilt tutorial 03 with `examples/tutorials/build.py`.
  The notebook's diff is one printed help paragraph, now "the round-robin corundum" where it
  said "SRM 676a corundum", and no other output moved. So the rebuild kept the confident
  cell that the load-starved attempt of the entry below had lost. The commit does not record
  the machine's load. `9885f75bf` (06:02 UTC) trimmed the relabel to the rulebook size
  budgets. Its message says the relabel had grown `docs/ROADMAP.md` by 34 B and
  `tests/CLAUDE.md` by 26 B past the base's budgets. The v0.3 row now reads "Round-robin
  corundum: c/a +30 ppm vs SRM 676a", the v0.4 row says "corundum", and the `tests/CLAUDE.md`
  dataset bullet says the comparison with the 676a certificate measures drift only.

  *Gotchas.* No handover entry followed these commits, so the status line still named the
  rebuild as waiting and the session-start scan flagged the WP for repair.

- **2026-12-10** — the remaining labels are corrected (PR #2164, ghostshift runner).

  Nothing in the package, its manual, its tests or its skill now calls the round-robin
  corundum pattern SRM 676a or a certified specimen, except the landing page and the dated
  records listed below. The manual's table of comparisons against a certificate no longer
  lists corundum: its certificate belongs to another specimen, so the row claimed an accuracy
  it does not have, and its drift figure stays in `docs/VALIDATION.md`. No number moved, and
  no test changed behaviour.

  *Done.* The sweep ran by class, not by wording: one case-insensitive pattern over every
  tracked file for `676a`, `certified corundum`, `corundum … certif` and `certificate-grade`,
  each hit adjudicated, then re-run after the fix. 68 labels in 37 source files: docstrings
  and comments in `indexing/` (consensus, dichotomy, engines, extinction, fom) and
  `schemas/indexing.py`; three `_audit.py` evidence strings, relabelled "CPD corundum" after
  the table's own usage; `viz/compare.py`'s standard title and description; the manual's
  `reference/cli.md` and `reference/indexing.md` (two); the corundum row and its three
  sentences in `switching/validation.md` § Against a certificate, removed; the skill's
  `diagnostics-indexing.md` row (copies re-synced); `tests/CLAUDE.md`'s dataset bullet;
  `tests/data/README.md` (five, including "the absolute anchor" now said of SRM 660c alone);
  the indexing gallery's title; two bench examples; ROADMAP's v0.3 one-liner; DESIGN.md; the
  contracts changelog; the unreleased WP-2062 release fragment; two GUI comments (dist
  rebuilt, bundle unchanged, only `build-info.json`'s digest moved); and docstrings and
  comments in twelve test modules. `test_a_certified_lab_pattern_indexes_and_is_graded_honestly` is renamed
  `test_a_lab_corundum_pattern_indexes_and_is_graded_honestly`, its matrix row follows, and
  `docs/VALIDATION.md` is regenerated.

  *Review.* `/code-review high --fix` found seven, all labels or claims the single-line
  sweep missed, and fixed five: the indexing gallery's corundum `tier` (`certificate` →
  `consistency`, a structured field no prose pattern reads), a second "absolute cell anchors"
  sentence in `tests/data/README.md` (split over two lines), ROADMAP's v0.4 row, a matrix
  reference that still said the Rietveld row "owns this specimen's certificate claim", and
  this branch's own rewording "corundum's SRM 676a c/a", which reintroduced the label. Of
  its two skipped findings, the manual section's scope is settled by removing the row, and
  the placeholder is this entry's *Measured*. A last sweep for the claim in any form
  ("anchor", "absolute", "certif" beside "corundum") found two more: the switching
  at-a-glance table linked "the NIST certificates of LaB6 and corundum", and the skill's
  surprises row 8.16 called the bundled pattern's cell certified. Both fixed, copies
  re-synced.

  *Kept, on purpose.* "SRM 676a's certified cell" and "the certified lattice" stay wherever
  they mean the cell NIST certifies, used as a reference value: that is the ruling's own
  wording. The identifiers stay, as the first 2026-12-08 entry settled: the `srm676a` dataset
  key, `test_acceptance_srm676a.py`, `test_srm676a_corundum_cell_anchor`, the `srm676a-x1.02`
  parametrize id, the PNG names and `A_SRM676A`. Shipped release notes (1.0.2, 1.6.0, 1.7.0,
  1.11.0, 1.13.0), the milestone records and older WP logs stay as dated history. The landing
  page's results table stays the maintainer's. `docs/practice.md`'s calibrant lists name
  real SRM 676a files in other programs and are right.

  *Not landed.* Tutorial 03's committed output still prints the old help text ("SRM 676a
  corundum"), whose source `help.py` was fixed on 2026-12-08. A rebuild here ran at load
  ~77 and the indexing search's wall-clock budget ran out, turning the tutorial's confident
  cell into an abstention, so the rebuild was discarded. `build.py --check` compares cells,
  never outputs, so nothing fails. Rebuild it on a quiet machine:
  `.venv/bin/python examples/tutorials/build.py 03_peaks_indexing_pawley`.

  *Settled by Claude*, checked blind by the `decision-check` agent. (1) The manual's
  corundum row is removed rather than relabelled with a disclaimer: the checker's pick,
  adopted, because the section's scope sentence ("compare rietx with a known answer") is a
  fact the author had not weighed. (2) The certified test name is renamed and the `srm676a`
  identifiers kept: both agreed, since only the former states something false. (3) The
  unreleased fragment and ROADMAP's live table are fixed and the shipped records left: both
  agreed, since a shipped note is the published release body. (4) Tutorial 03 left stale,
  not hand-edited or committed under load: both agreed (root CLAUDE.md: never edit the
  `.ipynb`). *Generality*: the judge returned `holds` on all three `_audit.py` rows, whose
  evidence alone changed; `REFERENCE_NET_RWP_MAX` sets a warning's threshold and keeps the
  maintainer's approval of 2026-10-21, untouched by a label.

  *Measured* (`[dev]`, macOS arm64, Python 3.12, machine load 60-80 from other runners).
  The touched tests on the final tree, 18 files including the matrix, docs-consistency,
  skill, manual, audit, GUI-dist and compare guards, at `-n 4 --dist loadgroup -m "not
  slow"`: 1986 passed, 1 skipped. Vitest `peaks.test.ts`: 25 passed. Ruff clean; Vale as CI
  runs it, 0 errors (no warning on a line this branch wrote); `tests.reader_output` exit 0.
  The branch adds no test (one rename). The fast suite did not run locally: another runner
  held the machine's suite lock, so CI's fast matrix carries the count.

  Next: the rebuild above, then close the WP. Its other tasks are done.

- **2026-12-08 (second)** — the maintainer ruled the tier question, and option (c) is built
  (PR #2112, ghostshift runner). His words: "things of minor importance should definitely
  not change our core design rules." So Rule 2 gains no tier, and a space group from another
  specimen does not validate. The principle is a standing ruling in `docs/rulings.md`
  § Process.

  *Done.* `tests/validation_matrix.py` `GAPS` gains two entries, and `docs/VALIDATION.md` is
  regenerated. "The extinction screen is not yet validated" gives the four published groups
  and what the screen answered for each (§ Context's table). "No corundum pattern here is a
  certified specimen" says why the `srm676a` rows changed. The four rows that compared this
  pattern with SRM 676a's certified cell no longer carry `certificate`, and so no `domain`:

  | Row | Tiers before | Tiers now |
  |---|---|---|
  | `test_srm676a_corundum_cell_anchor` | certificate, characterisation, identity, ceiling | characterisation, identity, ceiling |
  | `test_a_certified_lab_pattern_indexes_and_is_graded_honestly` | certificate, characterisation | characterisation, ceiling |
  | `test_declaring_the_shift_template_is_what_recovers_the_certificate` | certificate, characterisation | characterisation, ceiling |
  | `test_the_svd_zero_error_is_a_third_road_to_corundums_shift` | certificate, characterisation | own_result, characterisation |

  The cell bars on another specimen's certified cell are regression bars (`ceiling`): they
  measure drift and claim no accuracy. The SVD row's two references, harmonic pairs and a fit
  holding 676a's cell, are both this package's own results, so it is `own_result`. The
  `srm676a` dataset's role moves from `absolute` to `characterisation`, and its suite intro
  says what it now is. Siblings fixed: the `certificate` tier's own example was this ratio
  and is now SRM 660c's +24 ppm; the tier says the certificate must be the measured
  specimen's; the dispersion record's "certificate-grade c/a"; the guard docstring that named
  676a an absolute anchor; `test_acceptance_srm676a.py`'s module docstring and one comment.
  The features keep their validations: `lattice_metric`, `indexing` and `peak_shift_screen`
  are each validated by an SRM 660c row.

  *Not generalised.* The corundum pattern's other "SRM 676a" labels in the first 2026-12-08
  entry's list, now the last task. The landing page's results table is public copy and the
  maintainer's to word, so it is listed for him.

  *Measured.* `.venv/bin/python -m pytest tests/test_validation_matrix.py -n 4 --dist
  loadgroup` (`[dev]`, macOS arm64, Python 3.12): 1280 passed.

  Next: the label task, then close.

- **2026-12-08** — sources found, a mislabel fixed, the tier question brought (PR #2088;
  ghostshift runner).

  Each of the four compounds now has a published space group from a single-crystal study
  of another specimen, and the record says what the screen answers against it. Two name it
  in their class (corundum, NAC). Two abstain, and in PbSO₄ the leading class would have
  been the wrong one. No validation row has landed. Whether a study of another specimen
  counts as an independent measurement is a reading of Rule 2 that its text does not make,
  so it waits on the maintainer (below). The corundum pattern was called SRM 676a across
  the tree; it is a round-robin corundum specimen. The extinction screen's own texts now say
  so, and the rest are listed under *Done* as not generalised.

  *Done.* § Context carries the four groups with their sources and the screen's answers,
  re-measured on this tree; the `### Inherited` note (PR #1738's merge) is folded into it.
  The `srm676a` dataset description in `tests/validation_matrix.py` no longer calls
  `qarr/corundum.prn` SRM 676a. Its siblings are corrected too: the corundum fixture's
  and test's docstrings, four docstrings in `src/rietx/indexing/extinction.py` and two in
  `tests/test_extinction_gate.py`; and, from the branch's review, three `src/rietx/help.py`
  entries (two in `EXTINCTION_SCREEN_UNRELIABLE`, one in `INDEX_PREDICTED_BUT_ABSENT`) and
  two sentences of `docs/docs/reference/extinction.md`. The corundum test is renamed
  `test_corundum_returns_the_class_listing_its_published_group` (`FEATURE_TESTS` follows),
  since its old name claimed a certificate. `docs/VALIDATION.md` regenerated. Not
  generalised: the `srm676a` dataset key and the test id `srm676a-x1.02` keep the name,
  since renaming them churns every row and node id for no change in meaning. The
  `certificate` rows on that dataset are the maintainer's question below. Also not
  generalised, and still calling the pattern SRM 676a: `docs/docs/reference/indexing.md`
  and `cli.md`, the landing page's results table (public copy, the maintainer's to word),
  `tests/indexing_gallery.py`'s corundum title, `viz/compare.py`'s standard title, docstrings
  in `indexing/dichotomy.py`, `indexing/consensus.py` and `schemas/indexing.py`, the
  `_audit.py` evidence strings, and test docstrings in `test_extinction_refine_cell.py`,
  `test_acceptance_stephens.py`, `test_acceptance_indexing.py` and `test_backend_torch.py`.
  Their fix waits on the maintainer's answer, since under (c) the landing page's and the
  gallery's certificate claims change too.

  *Settled by Claude* (checked blind by the `decision-check` agent, picks agreed or
  adopted):
  - Where the rows' tests live, once rows land: they stay where they are, and the guard
    `test_every_matrix_row_names_a_live_test` learns to find a test by AST in whichever
    module a row names, as `FEATURE_TESTS` already does; the three declaration guards
    (`dispersion`, `intermediate_ftol`, `closing_window_tol`) extend to those modules.
    Grounds: the `FEATURE_TESTS` convention, and run time (moving the four into a new
    acceptance module recomputes the corundum and FAP screens, and a new PbSO₄ test
    recomputes a ~90-120 s screen). The checker's pick; the author had leaned to a new
    `test_acceptance_extinction.py`, and the checker's reason decided.
  - The corundum row names the `qarr` dataset, and the `srm676a` description is
    corrected. Grounds: `tests/data/README.md` § SRM 676a and `test_acceptance_srm676a.py`'s
    docstring already say the file is not 676a. Both agreed.

  *Brought to the maintainer.* Two calls, one brief, since the second exists only if the
  first goes one way.

  1. **The decision.** Whether a space group published from a single-crystal study of
     another specimen counts as an independent measurement under Rule 2, so that a row
     comparing the screen's answer with it validates; and if so, which tier carries it.
     Trigger: it reads into Rule 2 a meaning its text does not state, and the second half
     amends Rule 2's list of validating tiers.
  2. **Why it matters.** The validation matrix is the developers' record of what each
     feature has been checked against. The extinction screen today is verified by two unit
     tests and validated by nothing. Rule 2's validation examples are a certified cell, a
     weighed composition and a composition from another probe, all on the same specimen.
     WP-2306 records the #1051 answer as covering other laboratories on the *same*
     specimen. A space group of a stable phase is the same in every specimen, so the
     single-crystal group is a strong reference here. Nothing a user or agent sees
     changes either way: Rule 2 keeps validation verdicts off every agent-facing surface.
     The same reading also decides the four existing `certificate` rows on `srm676a`,
     which compare SRM 676a's certified cell with a corundum specimen that is not 676a.
     Importance: minor.
  3. **Aim.** An honest developers' record: a feature is called validated only on
     evidence the field would call independent.
  4. **Options.**
     - (a) Yes, and add a validating tier for a value measured by another experiment
       (another probe, or another specimen of the phase where the quantity belongs to the
       phase), with Rule 2's sentence "So `certificate` and `spread` validate…" gaining
       its name. Then four rows land under `extinction_symbols`. The FAP and PbSO₄ rows
       record an abstention, and PbSO₄'s says the leading class excludes the group. Cost:
       a DESIGN-RULES edit (fresh-agent review), one tier, four rows and the guard change
       above, about one session. Undoable.
     - (b) Yes, under an existing tier. Checked and refused: `certificate` says "a certified
       value with its stated uncertainty"; `prediction` says "written down before the
       measurement", and the PbSO₄ and FAP answers were reworked by WP-2076 after the
       groups were known.
     - (c) No: another specimen does not validate. The groups and the screen's answers go
       into a `GAPS` note, and the feature stays "not yet validated". Cost: a paragraph.
       The `srm676a` certificate rows would then need retiering too.
     - Do nothing: the evidence stays in this WP file only.
     - Dropped: tiering the rows `cross_code` against the same-pattern refinements (FAP's
       GSAS-II tutorial, Hill's PbSO₄). Their space groups were the operators' inputs, not
       the codes' results.
  5. **Practice.** Not checked against the literature this session. From recall:
     extinction-symbol programs (ExtSym, Markvardsen et al. 2001) are tested on compounds
     of known structure, which favours (a). Oberkampf & Roy's validation needs data not used
     for calibration; these four are development data under Rule 2 either way, and the
     record would say so.
  6. **Recommendation.** (a), a lean. The crux is whether Rule 2's "matches the specimen"
     means this specimen or this phase. For a quantity that belongs to the phase, such as a
     stable compound's space group, another specimen measures the same thing, so (a) holds;
     for a specimen-dependent quantity, such as LaMnO₃'s moment, it would not (WP-1327's
     `### Inherited`). (c) loses on that crux: it would refuse the strongest reference the
     field has for a space group. An observation that flips it: a polymorph or ordering
     variant of one of the four compounds whose group differs between specimens.

  *Measured.* `.venv/bin/python -m pytest tests/test_validation_matrix.py
  tests/test_extinction_symbol.py tests/test_extinction_gate.py` (`[dev]`, macOS arm64,
  Python 3.12), at `-n 4 --dist loadgroup` with load average ~18 from a concurrent shift:
  1319 passed, 0 skipped, in 175 s; the branch's review re-ran it at `-n auto` after its
  fixes with the same count. The fast selection did not run here: another runner held
  the machine's suite lock at load ~100. The branch adds no test (one rename), so CI's
  fast matrix carries the count. Serial screen
  times under that load: corundum 2.0-2.9 s, NAC 5.3-5.6 s, FAP 4.2-6.2 s, PbSO₄ 107-177 s
  (the test runs two screens).

  *Gotchas.* No paper is held on this machine; COD's main host timed out, and its mirror
  `qiserver.ugr.es/cod/` answered. The papers to ask for, if a row is to cite pages:
  Lewis, Schwarzenbach & Flack (1982); Courbion & Férey (1988); Hughes, Cameron & Crowley
  (1989) or Comodi et al. (2001); Miyake et al. (1978).

  Next: the maintainer answers the brief. On (a): the DESIGN-RULES sentence with a fresh
  review, the tier, the guard change, four rows, `docs/VALIDATION.md` regenerated. On (c):
  the `GAPS` note and the `srm676a` retier.

- **2026-11-25** — filed by WP-2010's closing handover (PR #1839), as the third of its "references for
  data already in the tree". No open WP owns it. WP-2076 owns the screen's real-data rows, but
  its PR #1738 closes it on merge, so a fold there would be lost. WP-1910 owns the screen at a
  small cell error, not the validation record. Checked against the tree at `0e79e455f`. Next:
  the tier question, then the source per pattern.
