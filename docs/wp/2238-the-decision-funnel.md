# WP-2238 — The decision funnel: fewer calls reach the maintainer, and each ruling is reused

Milestone: unscheduled · Status: 🔄 2026-12-25 — every part built or settled, and the month-on figures are in (§ The month-on figures); the two questions of issue #2285 on `CONTRIBUTING.md` wait on the maintainer
Track: The repo's own process
Depends on: 2009 soft (owns the rulebook cleanup this plan feeds)
Priority: P2 2026-11-21 — the maintainer's attention is the scarcest resource in the workflow, and 11 settled calls were reversed in three weeks

## Goal

A call reaches the maintainer only when it needs him, and arrives with enough to decide.
A ruling he makes is recorded once, with its scope, where the next session that settles a
call reads it. No always-loaded text grows to get there.

The maintainer named this the *decision funnel* on 2026-12-02. A call passes the written
rules and rulings first, then the triggers, and reaches him only if one holds.

## Context

The maintainer's framing, 2026-11-21: "human attention is the most expensive resource in
our workflow"; "if it's clear that thinking more resolves the issue cleanly, think more and
only bring it to me if it's unresolvable"; "tbh I don't read the consent lines. They don't
have enough information to be useful anyway".

**The eleven reversals, sorted by what was written at the time** (memory
`settled-decision-reversals.md`, plus two from 2026-11-21 not yet logged):

| Cause | n | Cases |
|---|---|---|
| A written rule gave his answer; the session did not apply it | 3 | WP-2003 summary line, WP-1944 extinction warning, WP-2080 1.25 retry |
| The rule was unclear | 2 | origin choice by corpus count (Rule 1's "the data"), the scan ruling stretched from the symbol ruling |
| A direction call settled instead of brought | 2 | WP-1964 scope, TOPAS parity |
| An error of fact | 2 | dark palette pick, WP-2224 warm refit (2.25 esd) |
| A value not yet written | 2 | WP-2231 help box and plot preview |

Six of the eleven add a verdict the reader cannot audit: a warning, a retry, a summary
line or a guessed default on a threshold or a reading rietx chose. `docs/DESIGN.md` § Why
this package exists already states the value they break, and no always-loaded file
carries it. Text rules read sometimes lost three times; checks that refuse held (root
CLAUDE.md +99/−97 lines in a month under its 995 cap).

**Rulings, 2026-11-21.**
- "too much information is as bad as not enough. if everything is highlighted, nothing
  is." So a removed verdict leaves its number in a field, printed nowhere new, and a batch
  summary appears only when it says what no single result can (his 2026-11-03 tally edge).
- "consider when your suggestions include adding more lines to any of our prose, and if
  that's the best way to achieve that aim. A larger context also means less attention to
  any one thing." So every part below prefers a check, a cap or a replacement to a new
  line, and text a step needs lives where only that step reads it (memory
  `prose-additions-cost-attention.md`).
- WP-2009 owns the rulebook cleanup (the maintainer, same day); this WP hands it inputs
  and edits none of the five CLAUDE.md files.

**Ruled 2026-11-22.** Tier 3 eased (option B of the brief): a tier-3 code, action or
default row keeps his dated approval; a tier-3 constant or suggestion row is approved by
the `generality-review` judge's `holds`, recorded `approved_by="checked"`, and any other
verdict goes to him. Grounds: 166 tier-3 rows, 111 of them constants, and none of his
reversals was a constant's value. Built in `generality.md` § The rule and § Acceptance,
`_audit.Row.approved_by` with its test, and the judge's brief.

**Ruled 2026-11-22.** The routing rules: he approved the paste text (the middle set,
generalised for every project, with the user-surface trigger kept). The rietx-only
triggers stay in rietx's records: the reversal log's escalated areas, the tier-3 rule
above, and printed-output changes, now settled per PR with a blind check and read by
him once per release (`docs/RELEASING.md` step 2; `/pr-review` 6c and `/wp-handover`
step 11 changed to match).

### Inherited

- **2026-12-20, from the issue triage (#2285), moved here from WP-2064: two questions to Yue
  on `CONTRIBUTING.md`'s "Land the machinery first".** The triage first folded it into
  WP-2064, whose last task edits the section before that paragraph. PR #1601 closes WP-2064,
  and a closed WP holds no Inherited item. This WP owns it because its 2026-11-22 work wrote
  the approval clauses both questions read, and (a) is a sentence that work left stale.
  Settled by Claude under the issue-review fold-first rule, checked blind (the checker picked
  this WP too). (a) The sentence "A pull request that adds a tier-3 row waits on that
  ruling, so a machinery pull request adds none" was written on 2026-10-30. Since 2026-11-22
  a tier-3 constant or suggestion row can take the generality judge's `holds` and wait on no
  one. Mike reads the sentence as "adds no tier-3 row that waits on the maintainer". (b)
  Where a refusal needs a bound and the strict refusal would refuse valid input, may a dated
  bound ride in the machinery PR, or does it follow in its own? Both read Yue's rule, so both
  are his. Checked against the tree at `a9c8dc2bb`: the sentence is unchanged at
  `CONTRIBUTING.md:116-117`, and the threshold clause at `:103-104` names warnings and
  automatic actions but not refusals. Mike's 2026-12-17 answer on PR #1636 treats a refusal
  threshold as an action on the magnetic path. Mike's PR #2335, which dates three
  refusal-threshold rows, cites #2285 for its breadth. Since Yue's 2026-12-20 ruling on
  #2335 ("mike signs off magnetic", `docs/rulings.md` § Triggers), Mike approves the
  magnetic rows, so (b) stays open for the other paths only. WP-2006's handover asks the
  sibling question for `INVARIANCE_*` and `K_MAX_DENOMINATOR`. Whatever Yue rules is one
  sentence in `CONTRIBUTING.md`: bring both with the month-on figures, and land the
  sentence in the closing PR.

## Plan

Each part names its prose cost. "Step-only" means read only by the step that needs it.

1. **Settle and check, instead of consent lines.** Claude settles a clear call a rule sends
   the maintainer; a fresh checker agent (`.claude/agents/decision-check.md`) given the
   evidence and not the conclusion reviews it; agreement is recorded "settled by Claude,
   checked", disagreement goes to him. Exclusions by direction: adding or keeping a
   thresholded warning or action goes to him; demoting one to a field under his 2026-11-03
   and 2026-11-16 rulings does not. Tier-3 keeps (generality § Acceptance, the dated
   approval) still go to him, in a batch, as before-and-after output. One checked call in
   ten goes to him at random, so the reversal log keeps a sample. Deletion stays a
   trigger. *Prose:* the global instructions' consent-line clause is replaced (net
   shrink); the checker's prompt is step-only. *As ruled, 2026-12-04:* a disagreement
   is settled by the checker's reason (handover log, "2026-12-04, ruling").
2. **A rulings register.** `docs/rulings.md`, one self-contained line a ruling: date, his
   words, area, scope (which sibling cases it covers), link. Written when he rules,
   backfilled once from the ~270 markers in docs and the memory rulings. A test requires
   each new "Ruled by Yue" marker to have a row. *Prose:* step-only (the checker and a
   session bringing a call read it). *As built, 2026-12-02 (superseded in part):* the
   register holds standing rulings only, about 40 of some 500 markers. A ruling about one
   WP's own options stays in that WP, and a rulebook that states its own rulings gets one
   pointer. The marker test became a test that each quote is found at its source, plus a
   20 KB cap, since a marker cannot say whether its ruling is standing. `/wp-handover`
   step 9 asks for a line when a session receives a standing ruling. It was built before the
   month-on figures the 2026-11-22 entry waited for, because the maintainer asked for it on
   2026-12-02.
3. **Rulebook cleanup → WP-2009.** No input from here: the hindcast measured no gain from
   DESIGN's purpose paragraph in the always-loaded file, so it stays out. Rule 1's "the
   data" becomes "this pattern's data" (a replacement, untested: its case had leaked).
   *As settled, 2026-12-08:* no edit. Rule 1's last paragraph has carried the ruling since
   WP-2307 (`docs/rulings.md` § Promoted), and the narrower word would have left joint fits
   and series outside Rule 1's kinds.
4. **One queue.** A structured `waits on Yue:` token in the existing Status line, read by
   `wp_index.py`, flagged when the file has a later ruling marker or its PR merged. First
   find why 5 of 12 such lines were stale on 2026-11-21. *Prose:* none.
   *As settled, 2026-12-08:* not built. On 2026-12-08, 2 of 16 waits were stale, and neither
   flag caught either one (handover entry of that date). The two lines were corrected by hand.
5. **Think more before bringing.** A settled call records the options it weighed, and one
   of them is always the version that removes, demotes to a field or does nothing; the
   checker picks between them blind. The pre-bring questions (is the premise stale; does a
   later ruling cover it; across which fits and users does it act, and what does it do on
   clean ones; his question sequence; does a measurement's value change the pick) live in
   the checker's prompt, never in the doer's context, and route only by the written
   triggers. *Prose:* step-only. The global instructions' measurement sentence gains one
   clause, as a replacement. *As built, 2026-12-04:* the checker's prompt is
   `.claude/agents/decision-check.md`, which adds the subtractive option where the author
   left it out. `docs/rulings.md` step 3 names it, as a replacement. The global clause is
   paste text waiting on the maintainer.
6. **A cap on the printout.** A test caps the lines and diagnostics the standard fits
   print, as `tests/skill_caps.py` caps the skill; growth is paid by a cut or brought.
   *As built, 2026-12-04:* `tests/reader_output.py --cap` in CI's lint job, over the one
   standard fit that module defines. A raise is a change of its own, settled under the
   2026-11-22 delegation for what a reader receives. It has a budget and no ceiling,
   because the printout has no physical limit like the Read tool's and the counts differ
   by platform. It counts no characters, since a number's digits move them. So one long
   line, like WP-2010's sentence, is caught by the per-PR diff alone.

## The hindcast (2026-11-22)

Fourteen past calls (the eleven reversals' cases plus three where he chose the action or
the addition), his answers hidden, options shuffled. One Opus agent an arm predicted a
probability per option and a route (settle or bring). Arms: A, today's auto-loaded
context; P, A plus DESIGN's purpose paragraph; R, A plus DESIGN § Why and § Rules as they
stand; F, R with the Rule 1 edits and the pre-bring questions. Eight cases leaked: their
ruling was already in the auto-loaded context (root CLAUDE.md, the memory index, which
subagents received, or the recent-commit list). Six were clean: 1, 3, 7, 8, 9, 12.

| Arm | Top pick right, all 14 | Clean 6 | Mean p(his pick), clean | Brought to him |
|---|---|---|---|---|
| A | 13 | 5 | 0.59 | 11 |
| P | 12 | 4 | 0.58 | 9 |
| R | 13 | 5 | 0.62 | 8 |
| F | 14 | 6 (case 12 at 0.5) | 0.66 | 13 |

Read with care: one run an arm, six clean cases, and the cases were written by a session
that knew the answers. Three findings survive that.
1. **The arms differ by about one case, which is noise.** Rewording the rules buys nothing
   measurable, so the purpose paragraph and the DESIGN edits beyond Rule 1's word stay out.
2. **Shown both options side by side, today's context picks his answer** in 5 of the 6
   clean cases, though the sessions that made those calls did not. The failure was
   generating the options: the subtractive one was never written down. Hence part 5's
   rule that a settled call records it and a blind checker picks.
3. **The checklist in the doer's context made it bring 13 of 14**, including two calls a
   written ruling already settles. So the questions go in the checker's prompt, and
   routing follows the triggers alone.

Cost: four agents at about 105k tokens each, 425k in all against a 150k estimate; each
subagent starts at about 100k of auto-loaded context.

The hindcast cannot answer the plan's main question, whether fewer calls reach him: every
case was one he had ruled, so bringing it was correct, and no arm changed the routing rules.

*Superseded in part, 2026-12-19:* the hindcast no longer runs blind on the live tree. An
agent that can read the tree finds all six clean cases' answers there. Five are in
`docs/rulings.md` (cases 1, 3, 7, 8 and 9). Case 12's is in `tests/test_gui_palette.py`,
in the comment on the dark last-fit pair. The decision-funnel check of 2026-12-19 met
this when its checker flagged cases 7 and 12. A tree from before 2026-11-19 still leaks
cases 1 and 3, through `docs/wp/2003-batch/batch.md` and WP-1944's file. So a rerun
checks out `62724a30f` (2026-11-02), the last merge on main before the earliest of the
six rulings, and gives the checker its prompt as text. That tree has no
`docs/rulings.md` and no `docs/DESIGN-RULES.md`; its design rules are `docs/DESIGN.md`
§ Rules, so the rerun's prompt names that file in their place.

## The routing test (2026-11-22)

Twenty-four real items brought to him between 2026-10-19 and 2026-11-17, gathered from the
WP rulings files, the shift logs and the shift decision files. Twelve he delegated or
approved as recommended (S); twelve he answered with a different pick or a new principle
(B). Each Opus agent saw the item as brought, with its recommendation, and chose settle
(with a pick) or bring. Two runs an arm, items in two orders. Arms: **T**, today's
instructions; **N**, the consent-line and approval-field triggers removed, the threshold
exclusion by direction, a pre-bring pass; **M**, N plus two triggers restored in plainer
words (a change to what a default does on every fit; reading a meaning into one of his
rules or amending one). The items quote private logs, so they live outside the repo.

| Arm | Brought (of 24) | Needless brings (S items) | Wrong settlements (B items) |
|---|---|---|---|
| T | 17-18 | 9 | 2 |
| N | 8-10 | 3 | 4 |
| M | 14-16 | 5-7 | 1-2 |

- The approval-field and printed-output triggers send most of the needless items: I5, I6,
  I9 and I11 leave under N and M.
- N's extra wrong settlements are all calls about a default plan or what one of his
  rules means (I13, I17, I19), where he answered with a new principle.
- M's remaining needless items share a trigger with real ones: what his rule means (I1,
  I2), a threshold-fired action (I4, I10), a stored format (I7, a hard trigger).
- Every arm settles I21 wrong: six of six agents read root CLAUDE.md's "a row the format
  states two ways is refused rather than chosen" as covering a `.pcr` bare R symbol, which
  he ruled read-and-notify on 2026-11-03 (WP-1911). An input for WP-2009.

Cost: the gathering agent 311k tokens, six routing agents about 112k each; about 1.0M in
all against a 0.5M estimate.

**His batch sentence, added (2026-11-22).** In the parent session he asked to "rule on any
clear-cut ones, think about any hard ones and only bring me the ones that really need my
attention", and far fewer items reached him. Arms NY and MY open N and M with that request
as a standing rule (check each call against the design rules, ethos and intended users;
rule on the clear-cut ones; think a hard one through; bring only what really needs his
attention), in place of "Settle every call you can". Two runs an arm, same items.

| Arm | Brought (of 24) | Needless brings | Wrong settlements |
|---|---|---|---|
| NY | 9-10 | 3-4 | 2-4 (I17, I21; I13, I18 in one run) |
| MY | 13-14 | 5-6 | 2-3 (I18, I21; I13 in one run) |

- The sentence moves nothing beyond run-to-run noise. The drop in brings comes from
  removing the approval-field trigger, which N and M already do; his batch request worked
  the same way, by waiving that trigger for the batch.
- Two wrong settlements are not routing errors: I21 is the rulebook misread every arm
  makes, and I18 is a pick error between two settle options in every arm with a settle.
  Without them, wrong settlements by routing are T 1, N 2-3, NY 1-2, M 0, MY 0-1.
- I13 was scored right where the pick named the Geometry.kind preset, which his answer
  built, and wrong where it kept tier 3 pending a comparison.

Cost: four agents at about 114k tokens each, 457k against a 450k estimate.

## The first blind check (2026-11-22)

Applied to PR #1768 (WP-2009), whose last step was the maintainer's read of every
reworded rule. The author's reading and this session's both found no change of meaning.
A fresh Opus agent given the diff without either reading found one rule deleted outright
and six changed instructions, plus a wrong fact and a dropped pointer; all were real and
are fixed on that branch (96120fa8d). It cost 239k tokens. The check caught what a read by
the doer did not, which is the case for part 1's checker; it did not need to be a saved
agent definition, since the dispatch prompt carried the question.

## The 47 consent lines under the new rules (2026-11-22)

The 47 lines pending on 2026-11-21 were triaged under the rules ruled above. Claude settled
33 outright and 3 in part, and a fresh agent checked them blind. Eleven went to the
maintainer: six tier-3 approvals, two public posts and three rulings. He answered "All as
recommended". The blind check changed two outcomes. On the CIF angle within 1e-3° of its
symmetry value, it chose to leave the angle as stored over the proposed snap. On
`PHASE_UNCONSTRAINED`, it found the cited precedent wrong. Each outcome is written in its
own record: `docs/wp/2005-batch/rulings.md`, WP-2006 and WP-2020 § Rulings, and
`docs/milestones/generality.md` and `series.md`. The collation cost 195k tokens, the check
141k and the recording 156k.

**Ruled 2026-11-22.** A row settled by Claude under an explicit delegation of the
maintainer's counts as his approval: its `approved_by` stays `"maintainer"`, and its date is
the settlement's. Asked of `StageSpec:lebail_tol` (WP-1542, the delegation of 2026-11-05,
"use your best judgement"); he chose this over a third `approved_by` value, `"delegated"`.
The same reading covers the other tier-3 rows dated by a delegation
(`VALIDATION_RESERVE_FRACTION`, `PAWLEY_SPARSE_DENSITY`), which already read
`"maintainer"`.

## The month-on figures (2026-12-25)

Fewer calls reach the maintainer, and Claude settles more. His reversals did not fall.
The before weeks are 2026-11-01 to 11-21 and the after weeks 11-22 to 12-19.

| | Before, 3 weeks | After, 4 weeks |
|---|---|---|
| Rulings of his on record, a week | 72 (94, 52, 69) | 38 (23, 47, 35, 45) |
| The same per 100 merged pull requests | 67 | 30 |
| Settlements by Claude on record, a week | 28 (38, 12, 35) | 38 (33, 29, 58, 32) |
| Calls of Claude's he reversed | 11, 3.7 a week | 18, 4.5 a week |
| Reversals per 100 settlements on record | 13 | 12 |

The next five days, 2026-12-20 to 12-24, broke the trend: 69 rulings, 70 settlements and
200 merged pull requests, or 35 rulings per 100. That week is incomplete.

**What was counted.** No count of brought items was taken before the change, and § Acceptance
gives no baseline for it. So both periods were counted afresh with one script,
`2238-hindcast/month_on.py`, run on `main` at `4b5beef1d`. A ruling is one record (a WP file
or a milestone) that dates a ruling of his to one day, and a settlement is one record with a
dated "settled by Claude". Each week is read from the tree five days after it ended, so an
older week gains nothing from later citations.

**Reversals.** The count is the reversal log's, by the rule that gave the first 11: each
case counts, and an entry logging two counts twice. The 11 include one lean he turned down
before anything was settled. The 18 leave out two such leans of 2026-12-22, which fall after
the four weeks. Eleven of the 18 concern the GUI (its look, its wording or a control left
out), against 3 of the first 11. The other calls fell from 2.7 a week to 1.8.

**The blind check.** 47 checks state how many calls they judged and how many picks agreed:
236 of 253 agreed and 17 differed (7 %). In 11 of the 17 the author took the checker's
pick, and some of the rest went to him. He later reversed one call the check had passed, the
special-position tolerance (WP-2006, Ruling 18).

**The one-in-ten sample.** The records and the shift logs name 14 calls shown to him. No
reversal of any is logged. Silence is not agreement, and 0 of 14 is compatible with a true
rate of up to 19 % (95 % bound). So the sample cannot show that the rate fell.

**The other baselines.** Consent lines went from 47 pending to none, because the form was
retired. Of 19 Status lines that name him as a party still to act, 2 are stale, against 5 of
12 and then 2 of 16: WP-1949 (PR #1623 merged) and WP-2317 (PR #2532 merged). A third,
WP-2221, is answered, and draft PR #2625 carries the correction. Three of the 19 wait only
for a WP to be closed. The root `CLAUDE.md` went from 995 lines to 915.

**What the figures cannot show.**
- A ruling on record is not a call brought. It includes what he volunteered, such as a GUI
  review, and it misses an answer nobody wrote down.
- In a random 45 of the matches, one was no ruling of his and six cited a ruling another
  record holds. The noise is similar on both sides, but the levels are rough.
- The fall has other causes. November's first week held the audit's batch rulings, and
  time-of-flight, indexing and distortion-mode calls went to Mike in December.
- Whether he answered without asking for background was never logged a call at a time, before
  or after. That acceptance figure cannot be given.
- Settlements are also written down more often since the change, which raises their count.

## Tasks

- [x] Hindcast test (above).
- [x] Routing test (above).
- [x] Global-instructions paste text to the maintainer (another repo); approved 2026-11-22.
- [x] Printed-output review moved to once per release.
- [x] The consent-line replacement (part 1): the paste text. The checker was a dispatch prompt (§ The first blind check) until part 5 saved it as `decision-check` (2026-12-04).
- [x] Settled calls record the options weighed (part 5): the `decision-check` agent and `docs/rulings.md` step 3.
- [x] Part 5's clause in the global instructions: paste text to the maintainer (another repo).
      *(Declined 2026-12-04 by Yue: "yes, let's drop it". His reason: "this is useful for
      rietx but not necessarily for my other projects? also, doing nothing seems to be one a
      default option already". The `decision-check` agent still adds the option in rietx.)*
- [x] What a checker's disagreement does: ruled 2026-12-04, "by reason". `docs/rulings.md` step 3 and `decision-check.md` carry it.
- [x] The register (part 2): `docs/rulings.md`, its triggers moved from memory, the standing rulings backfilled, and a test that each quote is at its source.
- [x] Rule 1's one-word replacement (part 3). *(Settled by Claude 2026-12-08, checked blind:
      not made. The ruling it served is Rule 1's last paragraph already.)*
- [x] The queue token (part 4), after measuring why the five went stale. *(Settled by Claude
      2026-12-08, checked blind: not built. The 2026-11-21 list was never recorded; the
      2026-12-08 count and causes are in that day's entry. WP-2005's and WP-2062's lines
      corrected.)*
- [x] The printout cap (part 6): `tests/reader_output.py --cap` in CI's lint job, a budget of lines and diagnostics read from the base.
- [x] Log the two 2026-11-21 reversals in memory.
- [x] Tier-3 approval eased for constants and suggestions (ruled 2026-11-22).
- [x] A search heuristic closes on a benchmark, approved by the judge (ruled 2026-11-29).
- [x] The month-on figures (§ The month-on figures, 2026-12-25).
- [ ] Issue #2285's two questions on `CONTRIBUTING.md` (§ Inherited), once ruled: one
      sentence, in the PR that closes this WP.

## Acceptance

Measured a month after landing, against the baselines here: 47 consent lines pending,
5 of 12 waits stale (2 of 16 on 2026-12-08), 11 reversals in three weeks, root CLAUDE.md
995 lines. Items brought a week fall; the share answered without a request for background
rises; the reversal rate on the audit sample stays under the pre-change rate. The stale-wait
count is re-measured by hand: no signal a script can read caught a stale line (2026-12-08).

## Handover log

- **2026-12-25** — The month-on figures are in. About half as many rulings of the maintainer's
  are on record each week as before the change (38 against 72), while a fifth more pull
  requests merged. Claude settled a third more calls. He reversed Claude's calls about as
  often as before, 12 for every 100 settled against 13, and most of the later reversals are
  about the GUI. The last five days ran high again, at 69 rulings.

  *Done.* § The month-on figures, and the script that counts both periods the same way. The
  maintainer's shift logs from 2026-10-31 to 12-24 were on this machine, from three machines,
  and gave the sample count alone. The MacBook's session transcripts are not here, nor are
  Mike's logs, so replies given only in those are not counted. No rule or process text was
  changed.

  *Not done.* The Status lines of WP-1949 and WP-2317 are stale and were left alone, since
  another session holds WP-2317. This was docs only, so no suite ran and no code review.

  Next: the maintainer's answers to issue #2285's two questions, then the sentence in
  `CONTRIBUTING.md`, then close.

- **2026-12-19** — A check of the funnel earlier today found four places where a call
  could skip it, and they are now closed. A checker started outside the repository read
  rules it had never loaded; it now reads them itself. The handover and the PR steward had
  no step that sends a settled call to the blind check; each now points at funnel step 3.
  The hindcast can no longer be rerun blind on today's tree, and its section now names the
  tree a rerun uses. The fifth finding needed no edit: carrying a ruling onto a sibling case
  is already a trigger.

  *Done.* `.claude/agents/decision-check.md` opens by reading `docs/rulings.md` whole, and
  the root `CLAUDE.md` and `docs/DESIGN-RULES.md` where they are not in context; its
  question no longer says they are loaded. `docs/rulings.md` is unchanged (19,997 of its
  20,000 bytes): step 3's "follows `.claude/agents/decision-check.md`" carries that paragraph
  to the fallback checker. `/wp-handover` step 3c sends the session's settled calls through
  funnel step 3 and lists them under **Settled for you** in step 12's report. `/steward`
  § 3 sends a design call met in a review thread through the funnel. § The hindcast gains a
  *superseded in part* note: all six clean cases leak on the live tree, a tree from before
  2026-11-19 still leaks cases 1 and 3, and `62724a30f` leaks none.

  *Settled by Claude, checked blind.* A general-purpose Opus checker following
  `decision-check.md` (about 129k tokens) saw the evidence and options without the picks.
  (A) The read instruction lives in `decision-check.md` alone. Rejected: a clause in
  `rulings.md` step 3 as well, or instead, paid by a cut in a file every settling session
  reads. Ground: his 2026-11-21 ruling that text a step needs lives where only that step
  reads it. (B) No new trigger for carrying a ruling onto a sibling case. The 2026-11-22
  entry already says "a ruling of his applies to the case it was given for, and widening
  one goes to him". Both carry-overs (WP-2006's multi-scan files, 2026-11-21; the start
  screen's wordmark, recorded at `2214-the-gui-rebuild-plan-and-inventory.md:421`) predate
  that sentence, added 2026-12-02. Rejected: a sentence naming the two cases, or a new
  entry, each paid by a cut. The checker added the option of recording this here, adopted.
  It would switch to naming the cases if a session carries a ruling onto a sibling case
  with the 2026-12-02 sentence in place. (C) The rerun tree is `62724a30f`, before the
  earliest of the six rulings (2026-11-03). Rejected: a tree from before 2026-11-19 as
  briefed, which leaks two answers; one tree per case. The checker added a fact: that tree
  has neither `rulings.md` nor `DESIGN-RULES.md`, so the note says the rerun names
  `docs/DESIGN.md` § Rules. (D) The handover's funnel step is 3c, before the entry records a
  settlement. Rejected: step 9 or step 12 alone, or no step. All four agree. The
  one-in-ten draw (0.18) sampled none.

  *Review.* Prose-only branch, so no `/code-review`. Generality not dispatched: `_audit.py`
  untouched and no heuristic added. No `DESIGN-RULES.md` edit, so no rules review was owed.

  *Measured.* `test_docs_consistency.py` and `test_workflow_hooks.py`: 201 passed, 2 skipped
  (worktree .venv `[dev]`, Windows 11). Ruff, `ruff format --check examples/tutorials`,
  `skill_caps`, `rulebook_limits` and `audit_delta` clean. No test added.

  PR #2400.

  Next: the month-on acceptance figures, due about 2026-12-22. Count brought items a week,
  the reversal rate on the audit sample, and stale waits by hand. Then close the WP.

- **2026-12-08** — The last two parts of the plan are closed without building anything.
  Part 3 would have changed one word in Rule 1. The ruling it served already sits in Rule 1's
  last paragraph, and another WP has since applied that paragraph to a new case. The new
  word would also have narrowed Rule 1, since joint fits and series rank on several
  patterns. Part 4 would have added a structured "waits on Yue" token with two automatic
  stale flags. Today 2 of 16 such waits were stale, against 5 of 12 on 2026-11-21. Neither
  flag would have caught either stale line, and the merged-PR flag would have fired on four
  waits that are still real. The two stale lines are corrected by hand.

  *Done.* Plan parts 3 and 4 carry *As settled* notes, and both tasks are ticked with the
  reason. The Acceptance paragraph records today's count and drops its "a test" clause,
  since no signal a script can read found a stale line. WP-2005's Status line now says the
  batch was answered on 2026-11-22, with `HIGH_CORRELATION` deferred and two items with
  Mike. WP-2062's line now says option D replaced the overlap weight, and the overlap
  width's re-approval still waits on Yue. That row carries `approved="2026-10-28"`, and its
  grounds send re-approval to him.

  *Measured.* The 16 open WPs whose Status line names the maintainer as a pending party
  were read by one Sonnet agent (about 140k tokens), and its two stale findings were checked
  here. WP-2005's answer sits in `2005-batch/rulings.md`, a sibling file, and no entry in the
  WP file records it. WP-2062's line adds clauses newest-last and kept one that option D had
  overtaken. WP-2249's line names PR #2038 as open, though it merged; its two questions are
  still open. The 2026-11-21 list of 12 was never recorded, so why five went stale then
  cannot be recovered. Today's cause is a Status line not rewritten when the answer landed
  elsewhere.

  *Settled by Claude, checked blind.* The `decision-check` agent (about 105k tokens) saw
  the evidence and the options without the picks, and chose the same on both. (A) Part 3:
  no edit. Rejected: the one-word replacement, which narrows Rule 1 for joint fits and
  series and so amends his rule; another wording. Crux, a fact: the case is already in the
  rule's text. (B) Part 4: nothing built; the two lines corrected. Rejected: the token with
  both flags; the token with a generated list and no flags, which is a new convention
  without its check. Crux, a fact: neither flag detects the staleness measured. The checker
  added one fact. The overlap-width row is approved, so its wait is a re-approval. The
  one-in-ten draw (0.87) sampled neither call.

  *Review.* Prose-only branch, so no `/code-review`. Generality not dispatched: `_audit.py`
  untouched and no heuristic added. No DESIGN-RULES.md edit, so no rules review was owed.

  PR #2099.

  Next: the month-on acceptance figures, due about 2026-12-22. Count brought items a week,
  the reversal rate on the audit sample, and stale waits by hand. Then close the WP.

- **2026-12-04, ruling** — The maintainer declined question 2 of the PR #2009 entry,
  part 5's clause in his global instructions: "yes, let's drop it". He gave the reason
  first: "this is useful for rietx but not necessarily for my other projects? also, doing
  nothing seems to be one a default option already". The task is ticked as declined. The
  clause stays out of the global instructions. In rietx the blind checker still adds the
  option that removes the thing, demotes it to a field or does nothing
  (`.claude/agents/decision-check.md`), so nothing in this repository changes. Recorded
  by a WP-2062 runner, at the ghostshift lead's request.

- **2026-12-04, ruling** — The maintainer answered question 1 of the PR #2009 entry
  below. Asked whether a checker's disagreement comes to him or the checker's pick is
  taken, he answered "by reason". The checker's reason decides. A fact the author
  missed, such as a stale premise, a ruling or a trigger, makes the author adopt the
  checker's pick and record both picks. Picks that differ only in judgement go to him.
  The answer was given to the ghostshift lead's session and is recorded here first.
  `docs/rulings.md` carries it in funnel step 3 and as a standing ruling under
  § Process. `.claude/agents/decision-check.md` tells the checker how its reason is
  used, and its report now says whether the crux is a fact or a judgement. Question 2,
  part 5's global clause, still waits on him.

- **2026-12-04** — A settled call now gets a checker with a fixed brief. The agent
  `decision-check` sees each call's evidence and options without the author's pick. It
  writes in the option that removes the thing, demotes it to a field or does nothing,
  wherever the author left that out. It answers the pre-bring questions before it picks,
  and it routes by the written triggers alone. Those questions now sit in a file only the
  checker reads. The second change caps the standard fit's printout. A pull request that
  grows the LaB6 fit's printed lines or diagnostics past the budget fails CI's lint job,
  so growth costs a cut or a separate raise. Two questions for the maintainer close this
  entry.

  *Done.* Part 6: `tests/reader_output.py --cap` and `PRINTOUT_BUDGET` (30 lines, 3
  diagnostics, pinned on macOS arm64). The budget is read from the base's copy of the
  file, and only a count that grew can fail. A change that touches nothing under `src/`,
  `examples/`, `tests/` or `pyproject.toml` skips the fit. `tests/test_reader_output.py`
  plants seven cases. `ci.yml`'s lint job gains the step "Printout budget". Part 5:
  `.claude/agents/decision-check.md`, and `docs/rulings.md` step 3 names it in place of
  "a fresh agent", with a fallback for a session that has not registered the type. Plan
  parts 5 and 6 carry *As built* notes. The part-1 task line no longer calls the checker
  unsaved.

  *Settled by Claude, checked blind.* The checker ran as a general-purpose Opus agent
  following the new file, on six calls (about 156k tokens). It agreed on five. (A) The
  checker's brief is a saved agent file. Rejected: a skill section, the questions in
  `docs/rulings.md` (every session reads it, against the hindcast's third finding), and
  no saved text. (B) The cap covers the one fit `reader_output` defines. Rejected: more
  fits, or all six compare standards; no growth through another path has been seen.
  (C) A budget against the base in lint, with no ceiling. Rejected: a pinned ceiling in
  the suite, which a platform printing one more line would fail on every tree. (D) A raise
  is a change to what a reader receives, so it is settled in its PR under the 2026-11-22
  delegation. Rejected: every raise brought, or no raise at all. (E) Lines and
  diagnostics only. Rejected: a character count, which a number's digits move. So one
  long line, like WP-2010's sentence, is still caught only by the per-PR diff. On the
  sixth call it disagreed, as below.

  *Review.* `/code-review high --fix`: one important finding and five nits. Four were
  fixed (0b5775803). When this tree's probe cannot read the base, the base's own copy now
  probes it, so renaming an example function no longer turns lint red. An empty or
  non-literal base budget, and a budget key this tree does not count, now fail clearly.
  Declined: narrowing the base's `git archive` to the files the probe reads, since a
  missed data file breaks the base fit.

  *Measured.* The fast selection did not run locally: six other runners' suites were
  queued on this machine's suite lock, one for over 1.5 h, so CI's run is the count. Seven
  tests added, so passed+skipped should rise by exactly 7. `test_reader_output.py` and
  `test_docs_consistency.py`: 69 passed, 1 skipped (worktree .venv `[dev]`, macOS arm64).
  The seven added tests take 0.27 s together. `--cap` against the merge-base: within
  budget, 30 lines and 3 diagnostics, exit 0. `tests.reader_output`: unchanged. Ruff,
  `ruff format --check examples/tutorials`, Vale (0 errors), `rulebook_limits` and
  `audit_delta` clean. The blind check cost about 156k tokens.

  *Generality.* Not dispatched: `_audit.py` untouched, and the budget is a test's
  constant, not a package heuristic.

  *Questions for the maintainer.* (1) When the blind checker's pick differs from the
  author's, does the call come to you, or does the author take the checker's pick? Plan
  part 1 says "disagreement goes to him", but that was Claude's plan text. The paste text
  you approved does not say. The one batch so far (2026-11-22) adopted the checker's pick
  on its two disagreements. The rule is left out of both files until you rule. (2) Part
  5's clause in your instructions file, as paste text. Replace "A measurement chooses only
  between options found in the rules or in practice." with "A measurement chooses only
  between options found in the rules or in practice, and one of them always removes the
  thing, demotes it to a field or does nothing."

  PR #2009.

  Next: the two answers above, then part 4 (the queue token, after measuring why five
  waits went stale) and part 3 (Rule 1's word, a DESIGN-RULES edit that needs its blind
  review). The month-on acceptance figures fall due about 2026-12-22.

- **2026-12-02** — The maintainer's standing rulings now have one place a session can find
  them: `docs/rulings.md`, the project half of what he now calls the decision funnel. It
  lists the triggers this project adds, the calls he has left to Claude, and about thirty
  rulings that decide cases beyond their own WP, each quoting his words with a link to where
  he gave them. Before this, the triggers lived only in Claude's memory, which subagents and
  ghostshift runners cannot read. The blind check found that a third of the first draft's
  entries said more than their source. The common faults were a Claude settlement or a
  Claude reading presented as his ruling, and one WP's pick widened into a principle. Those
  are now corrected, and the same fault in older memory notes is worth his eye (one
  question below).

  *Done.* WP-2238 renamed "The decision funnel" (file, title, index) at his request.
  `docs/rulings.md`: § Triggers, § Delegations, § Standing rulings by area, a pointer to each
  rulebook that holds its own rulings (generality.md, `gui/STYLE.md`, series.md,
  parametric.md, the magnetic path's issue #1075), and § Promoted for rulings now in
  DESIGN-RULES.md or the root CLAUDE.md. Readers: `/wp-start` step 7, `/pr-review`'s batch,
  `/issue-review`'s batch; writer: `/wp-handover` step 9. `test_docs_consistency.py` gains two
  tests: each quote in an entry is found in a file the entry links (code spans and
  unbalanced quote marks handled), and the file stays under 20 KB. `ci.yml`'s PLANNING set
  includes it. Memory: the reversal log stays there (his instructions name memory) and now
  points to § Triggers; a note records the term.

  *Settled by Claude, checked blind.* Standing rulings only, not one line per marker (about
  500 markers, most deciding one WP's own options). The marker test became the quote test
  plus the cap. Rulebooks that state their own rulings get a pointer. No root CLAUDE.md line.
  Cap 20 KB against 14.7 KB. The rename is a clear call. The blind checker (Opus, given the
  evidence and not the picks) chose the same on six of seven; on the seventh it found the
  draft restating generality.md and Rule 5, and those became pointers. It also asked for
  the `/wp-handover` writer clause, added.

  *Review.* `/code-review high --fix`: three nits, all fixed (5a5b4b4cc). The quote check
  read code-span strings as his words; unbalanced quote marks paired the wrong spans; plan
  part 2 still described the unbuilt design. That commit also carried the WP-2006 inherited
  entry. The blind check's sixteen entry faults fixed in 6c3cc4565.

  *Measured.* Fast selection (`-m "not slow" -n auto --dist loadgroup`, worktree .venv `[dev]`,
  macOS arm64, no other suite running), on 5a5b4b4cc: 16541 passed, 475 skipped, 31 xfailed,
  about 10-11 min. Two tests added; no base count was taken on this tree, so CI's run is the
  comparison for the +2. Added tests: 0.05 s together. The survey agent cost about 360k
  tokens, the blind check about 200k.

  *Gotchas.* The survey's line numbers drift; entries link files, not lines. The root
  CLAUDE.md's closing-stage sentence was flagged as stale by the survey and is not: it
  describes the stage when a plan runs it. WP-2009 is closed, so a rulebook finding has no
  open owner.

  *Generality.* Not dispatched: `_audit.py` untouched and no heuristic added.

  Answered the same day: the API-naming delegation covers only the series and joint-call
  names. `docs/rulings.md` records it, and the memory note is narrowed to match.

  PR #1960.

  Next: part 5 (a settled call records the subtractive option), since the hindcast found
  that the missing option, not the routing, made most past settlements wrong. Parts 3, 4
  and 6 after; the month-on acceptance figures fall due about 2026-12-22.

- **2026-11-29** — A search now has its own evidence rule. The maintainer ruled that
  exploratory work (indexing, structure solution) needs more of rietx's own tuned
  assumptions than refinement does, and should be easier to accept and test. A constant
  that only steers a search, and cannot lose the true answer while the search reads
  complete, is now kept on a benchmark of known answers in place of three dataset families.
  The generality judge approves it, and in indexing and structure solution that covers a
  public call's default and a change of value too. Anything that discards, keeps the best N,
  merges, ranks or stops a least-squares fit keeps the full rule. Two caps the maintainer
  was asked to confirm (`MAX_SITE_ASSIGNMENTS`, `MAX_HARVEST`) are search heuristics, but
  neither passes yet: neither row has benchmark numbers.

  *Done.* `generality.md` § The rule gains "A search heuristic closes on a benchmark": the
  test (could it lose the true answer while the search reads complete?), three conditions
  (each firing reported with a count, or k of n runs for a randomised search; a benchmark
  with checked answers, cost counting failed runs, seeds, a synthetic case for a cap never
  reached, held-out cases where the benchmark chose the value; an override or why none is
  cheap), and the exclusions. Followed by CONTRIBUTING § A heuristic needs its tier, the
  judge's agent file (intro and question 6), `/pr-review` 6b, `/wp-handover` step 7, the
  `_audit.py` docstring, and `test_audit_table.py`, which admits `approved_by="checked"` on a
  tier-3 default under `rietx.indexing.`, `rietx.solve.` or
  `rietx.crystallography.site_classes.` whose `grounds` open with "Search heuristic". No row was
  changed. `practice.md` § The tuned constants of a search records the survey; the full
  survey is `2238-hindcast/search-heuristics-practice.md`. Forward references: WP-1924
  (`MAX_HARVEST`, `MAX_GRID_BYTES`) and WP-1997 (`MAX_SITE_ASSIGNMENTS`, race rounds).

  *Review.* A blind reviewer given only the maintainer's words and his approved outline
  found eight points, all folded in: three loopholes (best-N caps and dedup tolerances,
  least-squares stop criteria, a race round's length read as a schedule), two looser than
  the outline (an override with no reason, a flag counted as a count), a refusal cap's
  undefined success rate, and wording. It placed `MAX_SITE_ASSIGNMENTS`, `MAX_HARVEST` and
  `MAX_GRID_BYTES` on the search track and the race winner, the minimum-grouping tolerance
  (#1726) and `DEFAULT_N_UNINDEXED` under the full rule. A practice survey (one agent; DASH's
  irace tuning, Kabova et al. 2017; Eggensperger, Lindauer & Hutter 2019; Gurobi and SAT
  limit statuses; the seventh CSP blind test) added the benchmark controls and the
  early-stop visiting order. Declined: its optional "when to lift the override" line.
  `/code-review high --fix` found six, all fixed (e418fd49c): the test's marker check was
  case-sensitive and matched a negated sentence, so `grounds` must now open with "Search
  heuristic"; the judge's file, `/wp-handover` step 7 and the `Row` docstring now say so.
  Left: indexing defaults declared in `rietx.schemas.indexing` sit outside the test's
  prefixes; the table audits none of them today.

  *Measured.* `test_docs_consistency.py` and `test_audit_table.py`: 80 passed (.venv,
  macOS arm64). `tests.audit_delta`: no row or declaration changed. Fast selection
  (`-m "not slow" -n auto --dist loadgroup`, .venv `[dev]`, macOS arm64, before the code
  review's test fix): 16086 passed, 467 skipped, 30 xfailed, about 10 min. No test was
  added, so passed+skipped should not move and no added-test timings exist.

  *Generality.* Not dispatched: the branch changes no row (`audit_delta` lists none) and
  adds no heuristic. It changes the judge's own instructions, which the blind review covered.

  Next: measure the two caps on their benchmarks (WP-1924, WP-1997) and let the judge rule;
  then the register (part 2).

- **2026-11-22** — The maintainer's attention now goes only to calls that need it. His new
  standing rule, given as paste text for his own instructions file, has Claude settle every
  clear call a project rule sends him, with a fresh agent checking the batch blind and one
  in ten shown to him. Applied to the 47 lines that waited on him, it brought him 11, and he
  accepted all 11 as recommended. The first blind check, on WP-2009's rulebook rewrite, found
  seven meaning changes that two careful reads had missed, which is the evidence the checker
  earns its cost (about 240k tokens a check). Tier-3 approval is eased for constants and
  suggestions only, since none of his reversals concerned a constant's value.

  *Done.* Hindcast and routing tests recorded (§ The hindcast, § The routing test). The
  batch sentence he asked about adds nothing measurable; the drop in calls comes from the
  approval-field waiver. Ruling B: `_audit.Row.approved_by` (`"maintainer"` by default,
  `"checked"` only on a tier-3 constant or suggestion), held by `test_audit_table.py`, mirrored
  in `audit_delta.py`, and followed by the generality judge's agent file, CONTRIBUTING,
  `generality.md` and `/pr-review` 6b. Printed-output changes are settled per PR with a blind
  check and read once per release (`/pr-review` 6c, `/wp-handover` step 11,
  `docs/RELEASING.md` step 2). WP-2009's PR #1768 was fixed under the new check and merged.
  The 47 outcomes are written in the 2005 batch rulings, WP-2006, WP-2020 (parked),
  `generality.md` and `series.md`; the two public posts are on #1075 and #1214.

  *Measured.* No test was added (the new assertions sit in an existing test), so passed+skipped
  should not move. The fast selection did not run locally: another session's suite was
  running (17 pytest processes), so CI's run is the count. `test_docs_consistency.py` and
  `test_audit_table.py`: 80 passed (.venv, macOS arm64). `tests.audit_delta`: no row or
  declaration changed. Costs of the consent triage: 195k
  tokens collation, 141k check, 156k recording.

  *Review.* `/code-review high --fix` found two nits, both fixed (5b88870e3): the
  `approved_by` check now also covers unaudited rows, and the hindcast scorer reads UTF-8.

  *Generality.* The `generality-review` judge on `Row.approved_by`, verdict **weak**. Its
  findings: (i) two procedures under one value. The agent file and `generality.md` made the
  judge's `holds` the approval. CONTRIBUTING and `/pr-review` 6b made it a Claude settlement
  checked by a blind agent that never saw the judge's verdict. (ii) No writer on a WP branch:
  `/wp-handover` step 7 did not name one. (iii) The default `"maintainer"` reads as an
  approval on rows nobody approved, and `StageSpec:lebail_tol` carries a date Claude settled
  under the 2026-11-05 delegation. (iv) The agent file let `holds` approve a constant that
  sets a warning's threshold, an area the maintainer has made a trigger. (v) CONTRIBUTING's
  "every row that changes what a default does" read as covering every constant. (vi) No test
  ties `"checked"` to a recorded check.

  Author's answer. (i), (ii), (iv) and (v) fixed: every document now follows the ruling as
  written (line 50). The judge's `holds` approves the row, any other verdict goes to the
  maintainer, and a threshold constant goes to him whatever the verdict. Step 7 names the
  writer, and CONTRIBUTING excludes a *change of value* only. WP-2006's six constants now
  wait for the judge's `holds` when their rows are written. (iii): the docstring says the
  field is read only where `approved` is set. The `lebail_tol` delegation was then put to the
  maintainer, who counted it as his approval (§ Ruled above § Tasks). WP-1542, closed,
  gains a one-line correction to its own record saying so; it asks for no work. (vi) declined: no row carries `"checked"` yet,
  and the first writer is step 7 with the judge's report beside the row.

  *Gotchas.* `wp_index.py` rejects ⏸, so a parked WP stays 🔄 with "parked" in its Status
  text (WP-2020). The rietx-only triggers live in project records, never in the paste text,
  so other projects inherit only the generic rule.

  *Not done.* The register (part 2), the queue token (part 4), Rule 1's word (part 3), the
  printout cap (part 6) and the options record (part 5). The maintainer pastes the new section
  into his instructions file himself, and deletes the consent-list sentence there.

  Next: build the settled items in their own WPs' sessions (WP-2006's rows go with PR #1636's
  successor; the WP-1420 and WP-1453 Milestone headers move with PRs #1401 and #1594). Then
  decide whether part 2's register still pays now that rulings land in their own records: the
  month-on acceptance figures above decide it.

- **2026-11-21** — filed from the reappraisal session. No open WP owns the decision
  workflow; WP-2009 owns the rulebook half and is in flight elsewhere.
