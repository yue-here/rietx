# The repo's own process — the record

The milestone records hold what the package computes; this one holds how the
repository works on itself: the always-loaded rulebook caps and their diary,
moved here from `tests/test_docs_consistency.py` on 2026-09-01 (every
paragraph verbatim), and the process WPs those caps came from —
[1031](../wp/1031-docs-consolidation.md), [1060](../wp/1060-docs-ci-consolidation.md),
[1061](../wp/1061-workflow-robustness.md), [1116](../wp/1116-session-protocol-hygiene.md),
and the one-tree-per-session tooling of 2026-08-27. The test keeps the rule and
a one-line table per bump; the reasoning is here. Since 2026-09-30 it also
holds [what a session's reading costs](#what-a-sessions-reading-costs), the
measurement behind the delegation rules in `/pr-review`, `/wp-start` and
`/wp-handover`. Since 2026-10-01 it holds [lanes within a
WP](#lanes-within-a-wp), the replay and trial behind `/wp-start` step 6c.

## The rule

Always-loaded documents: measured size + headroom, pinned by the pass that
achieved it.  Raising a cap is a decision about every future session's fixed
cost — make it in a commit that says so, not as a side effect.  Do not
delete facts to fit a cap: move narrative to the WP file or the milestone
record (the assertion message says where).
History: WP-1031 (2026-07-31) landed CLAUDE.md at 601 and ROADMAP at 494;
2026-08-05 raised 700 -> 720 with the written warning that it bought twelve
lines, not a habit, and that the next WP needing room should consolidate.
WP-1060 (2026-08-06) was that consolidation: the indexing dossier moved to
src/rietx/indexing/CLAUDE.md (auto-loads with its subtree), ROADMAP's
closed-WP narratives moved to the milestone record, Current numbers became
a measurement recipe — CLAUDE.md landed at 553, ROADMAP at 337 — and every
always-loaded rulebook is now capped at landed + headroom.  The admission
rule the caps enforce: a line enters one of these files only as a standing
rule a stranger needs in six months, evidence compressed to one clause plus
a pointer (protocol rule 4); a new indexing rule lands in the indexing
rulebook and earns a root clause only if it changes behavior outside
indexing/.  WP-1047 (2026-08-09) is the same move for the readers: root
CLAUDE.md was at exactly 600 with four vendor formats still to land, so the
reader detail went to src/rietx/io/CLAUDE.md (loads under io/) and root
kept only the four consequences a caller outside io/ sees.  Landed at 165,
capped at 200 — the headroom is the remaining formats' per-format rows.
WP-1067 (2026-08-17) is the same move for ROADMAP, and the cap does NOT move:
the file was at exactly 400 with 1076's index row still to add, and the
session before it recorded that a raise was the only fix left because the
narrative had no second copy.  Measured, two paragraphs had one already — the
guillemot-study prior art is in v1.0.md § "Indexing joined v1.0" with the
`git show` recipe, and the vmap sizing note is in v0.4.md twice — so those
were deleted and the five post-2026-08-05 close narratives moved to v1.0.md
§ "The WP-table narratives, second pass", which is what protocol rule 5 asks
for on close and this assertion's own message prescribes.  400 -> 355.
The deletions also exposed what the narrative was hiding: three of the four
tables under "### v1.0 — indexing" are not indexing WPs, and only the prose
between them made the splits look deliberate.  They now carry their own
headings, which is why the saving is 45 lines rather than the 64 removed.

## The caps diary

### `CLAUDE.md`

600 -> 620 for WP-1067 (2026-08-14): the manual became two parts with
two different guards, and the operating detail did go down a rank as
this comment requires — the derivation's three rules live in
tests/api_surface.py's docstring, the chapters' own rules in the WP.
What could not go down a rank is the one clause a session that never
opens docs/manual/ still needs: adding a public method or field fails
the manual's coverage partition until it is documented or deferred.
Net +11 lines after the theory-manual bullet was rewritten to cover both.

620 -> 625 for WP-1068 (2026-08-14): the manual bullet gains the clause a
session that never opens docs/manual/ still needs — a green sphinx build
is not a rendered page, and Part 1's figures are committed artefacts with
a generator, so touching either means regenerating and *looking*.  The
operating detail went down a rank as this comment requires: the figure
recipes are in make_figures.py's docstring, the chapters' own rules in
the WP.

625 -> 644 for WP-1070 (2026-08-15): the constraint verbs, and the rule
underneath them.  The operating detail went down a rank as this comment
requires — the refusal wording, the FAP numbers and the two open freeze
asymmetries are in the WP, the narrative in the v1.0 record.  What cannot
go down a rank is what a session touching the Jacobian never reads:
`_make_jacobian` dispatches on a parameter's *name*, so a branch is a
claim about that name's reach, and a constraint that reaches further
leaves the column short instead of raising.

648 -> 656 for WP-1071 (2026-08-15): the observation count.  The
operating detail went down a rank as this comment requires — the
estimator, its three caveats and the one measured deviation from the
paper are in `optimize.statistics.effective_observations`' docstring, the
sampling floor's evidence in `background.diagnostics`, the acceptance
numbers in the WP.  What cannot go down a rank is the shortcut a session
adding any support statistic will otherwise take: `n_points` is the
algorithm's N and not the number of observations, and the two bands set a
diagnostic's level rather than gating a fit.

656 -> 670 for WP-1072 (2026-08-15): the geometry table, and the two
rules under it.  The operating detail went down a rank as this comment
requires — the listing convention, the cutoffs, the CIF tag check and
the NAC numbers are in `model/geometry.py`'s docstring and the WP, the
narrative in the v1.0 record.  What cannot go down a rank is what a
session adding *any* derived quantity will otherwise get wrong twice:
its esd needs the whole covariance (and the diagonal number beside it is
not the conservative choice, it is wrong in either direction), and an
esd that cannot be measured is absent rather than zero.  The orbit-count
clause rides with it because it is the only check that saw the bug.

670 -> 683 for WP-1073 (2026-08-15): a position correction belongs to a
geometry.  The operating detail went down a rank as this comment
requires — the derivation that fixes eq (4)'s signs is in
`capillary_displacement_shift_deg`'s docstring, the two 11-BM
measurements and the premises they overturned are in the WP, the
narrative in the v1.0 record.  What cannot go down a rank is what a
session adding *any* aberration will otherwise get wrong: the template
and the action are geometry-scoped (a blind map suggests a force-fixed
parameter), a parameter the forward branch skips must be force-fixed
rather than merely unfree, and the evidence for a position correction is
a stage rung rather than the converged report.

683 -> 700 for WP-1074 (2026-08-16): the restraint weight schedule.  The
operating detail went down a rank as this comment requires — the c_w
measurements are in the WP and the manual, the seam's own reasoning in
`CompiledModel.restraint_weight_scale`'s field comment.  What cannot go
down a rank is the constraint on a file a session edits for other
reasons: `model/restraints.py` has a second consumer that is not a
restraint, so anything weighting a restraint row belongs at the row build
and not in the shared partials function — the geometry esds are built
from that function's output at unit weight, and no distance-value test
in the package would notice them all moving by a constant factor.

700 -> 720 for WP-1076 (2026-08-18): a declared name is a claim, and an
absent writer fails no test.  It earns a clause because it governs core
work — adding a schema field or a Literal member — rather than manual
work: 1067's near-miss rule was about mis-attributing a type in prose and
went into a docstring instead, and the cap was what sent it there.

720 -> 736 for WP-1109 (2026-08-20): the structural-freeze question.
The operating detail went down a rank as this comment requires — the
memo's contract is in `CompiledModel._memo`'s docstring, the profile
numbers and the cumulative before/after in the WP, the narrative in the
v1.1 record.  What cannot go down a rank is the clause a session adding
any compile-time freeze never reads: `free_paths` is the narrower
question and a tie defeats it, so a freeze asks `moving_paths` and then
verifies its own claim where the claim is used.

736 -> 752 for WP-1110 (2026-08-20): the default cell window and the two
diagnostics beside it.  The operating detail went down a rank as this
comment requires — TOPAS's Table 2-1, the per-stage-vs-per-iteration
translation and the 51-stage-transition measurement are all in
`params.vector.cell_window`'s docstring, the episode and the equivalence
numbers in the WP.  What cannot go down a rank is the clause a session
that never opens params/ still needs: a construction site passes no cell
floor rather than a nonsense one, or it silently suppresses the default.

752 -> 759 for WP-1110 (2026-08-21): the plan mirror is crossed at the two
authorities that own it.  The operating detail went down a rank as this
comment requires — which validator, which converter and why the crossing
is by isinstance are in `PlanSpec._accept_the_dataclass` and
`resolve_plan`, the friction it closes in the WP.  What cannot go down a
rank is the clause a session adding *any* mirror needs before it writes
one: two types sharing every field name make a structural test certify an
accident, so the crossing tests the class.

759 -> 771 for WP-1110 item 14 (2026-08-21): the covariance is
equilibrated, and a direction the data cannot see reports no esd.  The
operating detail went down a rank as this comment requires — the cutoff
arithmetic, the van der Sluis result and the 0 × inf propagation are in
`normal_covariance` and `ParameterTable._cov_free`, the measurements in
the WP.  What cannot go down a rank is the pair a session touching *any*
statistic will otherwise get wrong: a badly-scaled column silently zeroes
a variance rather than raising, and the honest empty state for an
unmeasured direction is absence, which every consumer must mark rather
than clamp.

771 -> 784 for WP-1120 (2026-08-22): the numpy forward moved onto the
batched planes, and three facts about it cannot go down a rank because a
session touching *any* profile or accumulation code will otherwise get
them wrong — Ω has two spellings that differ by design, the scalar loop
is an oracle rather than dead code, and the phase scatter's grouping is
observable.  The operating detail did go down: the ratios and the
equivalence measurements are in the WP's § Findings, the method notes in
the v1.1 record, and the bars are executable in tests/test_batched_forward.py.

784 -> 804 for WP-1115 (2026-08-22): the numpy path now has a compiled
tier and it is what a default install runs, which no other line in this
file implies and which a session touching any residual, Jacobian or
packaging code will get wrong without it — that the tier is not a
backend, that its numpy fallback is mandatory *and* must stay exercised
(numba is required because an extra cannot subtract a dependency, so the
way out is a runtime switch), what shape a new kernel takes, and what bar
it is held to.  The measurements, the `prange` comparison and the three
traps stayed down a rank: § The decision in the WP, the v1.1 record's
narrative, and the bars executable in tests/test_compiled_kernels.py.

804 -> 817 for WP-1121 (2026-08-22): how to *verify* an analytic Jacobian
branch, which the clause above it only says how to *scope*.  It earns a
clause because the trap is silent and points the wrong way: the
whole-model FD is the branch's own fallback, so a session reaches for it
as the oracle, and on a transformed parameter it certifies the column
being replaced while condemning the exact one that replaces it (measured
at 2e-11 agreement with a column 4.6e-6 from the truth).  The operating
detail went down a rank as this comment requires — the step sweep, the
per-state golden diff and the seam decomposition are in the WP, the
column's own reasoning in `_scale_column`'s docstring.

817 -> 833 for WP-1123 (2026-08-22): a staged plan stops its intermediate
stages early by default, which changes what every fit in the package
returns and is not implied by any other line here.  A session that never
opens strategy/ still needs three of its clauses: the schedule is the
plan's and is applied by one authority (a runner reading Stage.ftol
reintroduces the second opinion), cumulative staging is what bounds the
cost so the bound is a property of the runner rather than of the presets,
and a record must say what a stage RAN at or a cherry-pick replays what
never happened.  The measurements went down a rank as this comment
requires: the harness table and the esd shifts are in the WP's handover
and the v1.1 record, the trade in docs/manual/using/refining.md, the
decision beside the numbers it produced in tests/validation_matrix.py.

833 -> 834 for WP-1122 (2026-08-22): one line, extending a fence that is
already here.  The peaks buffer is now behind FPA rather than merely
unbuilt, and the clause carries the measured reason a session cannot
re-derive cheaply — shape reuse needs more FCJ images a window point than
any symmetric family has, so a re-attempt without FPA repeats 1114's and
1122's no-go.  The measurements went down a rank as rule 4 requires: the
break-even table, the Amdahl share and the two ways to mis-measure it are
in the WP's § Findings and the v1.1 record's narrative.

834 -> 845 for WP-1125 (2026-08-22): a fence, like 1122's, and for the
same reason — the idea behind it is attractive enough to be re-proposed
by anyone who notices that the background is linear.  What cannot go
down a rank is the one sentence that settles it without re-deriving
anything: the profiled Gauss-Newton step IS the joint one, so variable
projection asks this solver for the step it already takes.  The
measurements went down a rank as rule 4 requires: the 70-stage table,
the trust-radius mechanism and the two gates that failed for reasons
unrelated to their names are in the WP's § Findings, the survey's §2.A1
and E5 notes, and the v1.1 record's narrative.

845 -> 855 for WP-1127 (2026-08-22): the ladder's first-rung bound, and
like the two fences above it is here because the *wrong* version of it is
the attractive one.  Two clauses cannot go down a rank without being
re-derived by whoever proposes the next bound: what a bound may be
derived from (only a rung that did the same job and converged — the cold
fit reads as free evidence and is false), and the two places a bound
would otherwise reach the answer, neither of which is where it is
applied.  The measurements went down a rank as rule 4 requires: the
cold-9-warm-14 refutation, the per-case tables and the pre-registered
clause that fired are in the WP's § Findings and the v1.1 record.  The
last two lines are the third such trap and the one that cost a CI round:
a threshold set for effect rather than for margin, which two of four
python versions on the other platform caught and a green local full suite
did not.

855 -> 869 for WP-1204 (2026-08-25): developer mode and the shipped
example projects.  Two clauses cannot go down a rank.  The first is a
property of the *project format*, not of the GUI: there is no read-only
way to open one, because every verb writes into the directory as it runs
and `Project.open` appends a head annotation before any verb is called —
a session that never opens gui/ still has to know that opening a checked-
in project dirties it, and what to reach for instead.  The second is
where an example's protocol comes from: an example IS a `compare.py`
standard, so a WP tempted to write a project builder has to know the
registry is the authority.  The third is the data licence fence, which
belongs in the Licensing invariant beside the code one because the two
are asked at the same moment and only one of them existed.  The operating
detail went down a rank as rule 4 requires: the routes, the state-dir
placement and the traversal refusal are in gui/CLAUDE.md, the per-file
licence table is `tests/test_example_projects.py`'s, and the measured
wheel sizes are in the WP's handover.

869 -> 882 for WP-1202 (2026-08-25): the help corpus.  The operating
detail went down a rank as this comment requires — the registry's own
rules are in `help.py`'s docstring, the entries are the corpus, the
measurements are in the WP.  What cannot go down a rank is the one clause
a session adding a parameter, a flag or a stage field will otherwise miss:
the description goes in `rietx.help`, not in a `title=` beside a control
or a second `Field(description=)`, and the row carries the family key
rather than the entry.

882 -> 890 for the one-session-per-tree tooling (2026-08-27): the rule a
session must read before its first edit, and nothing else — the gate's
own rationale is its docstring, the ritual is /wp-start.

890 -> 898 for WP-1017 (2026-08-28): the GUI is documented and no longer
beta, and the manual gained a third guard for a subject that is routes
and panels rather than importable names.  What cannot go down a rank is
the clause a session that never opens `docs/manual/` still needs — adding
or renaming a GUI route or a tab now fails a test until a chapter covers
it, which is the manual bullet's existing shape one vocabulary over.

898 -> 906 for WP-1306 (2026-08-29): the PowderLine recipe reader, folded
into the existing cross-code bullet rather than given one of its own.  The
operating detail went down a rank as this comment requires — the whole
convention table with how each row was measured is `tests/data/README.md`
§ v1.3, the format's own rules are `src/rietx/io/CLAUDE.md`, and the
consumer-facing chapter is `docs/manual/using/recipe.md`.  What cannot go
down a rank is what a session comparing against *any* other code needs
before it sets a tolerance: two references that disagree by more than the
bar make agreement with both impossible, and a unit a format states two
ways is refused rather than picked.

906 -> 760 for the compression pass (2026-09-01), which is the direction
this comment block has never gone before and so states its method: no
rule, identifier, dot-path, diagnostic code or measured number left the
file (checked mechanically against the pre-pass copy — 50 WP numbers, 57
SHOUTING constants, 96 file paths and 477 inline code spans, all still
present).  What left is connective prose and the mechanism a pointer
already covers: a derivation the linked survey section carries, a
private helper named only to explain why a rule holds, the sentence
after the one that states the rule.  Landed at 736 lines and 8612 words
(from 906 and 9529, i.e. -9.6 % of the words a session pays for on every
request).  The cap is landed + 24 because the admission rule is
unchanged: a line enters as a standing rule, evidence compressed to one
clause plus a pointer.  A future session finding a clause too thin
should restore it from the WP file it names rather than reasoning from
what is left here.

760 -> 722 for the placement pass (2026-09-01), the compression pass's
other half: that one shortened prose, this one moves whole clauses to the
rulebook that already owns them.  Three sections went down a rank — the
GUI section to gui/CLAUDE.md, the indexing bullets to
src/rietx/indexing/CLAUDE.md, the key-test-data table to tests/CLAUDE.md
— and each destination's cap moved by what it received, so the fact count
across the four files is unchanged (checked mechanically against the
pre-pass copies: every WP number, SHOUTING constant, measured number and
file path still present in the union).  What stayed here is what a
session that never opens the subtree still needs: the run state is not an
event, a project has no read-only open, and indexing's three clauses that
reach outside indexing/ (no confident singleton, `quick` is the default,
run the indexing acceptance suite before closing an engine change).
Landed at 698, cap landed + 24 as above.

723 -> 732 for WP-1330 (2026-09-02): the skill bullet grew from three
lines to twelve, because a session that measures a rule an agent
*driving* rietx needs had nowhere told where it goes — protocol rule 4
routed findings to the handover log and named no third destination.
What enters here is the routing (skill / CLAUDE.md / handover), the
shape rule (one `references/` file per task shape, numbered under the
body section it specialises), the evidence tag and the cap-is-paid-for
rule; the row form and the sync commands are CONTRIBUTING.md § The
agent skill's.  Landed at the cap.

732 -> 739 for WP-1331 (2026-09-03): a landing page joined the repository
at docs/landing/ and took the site root.  The subsystem detail went down a
rank as this rule requires — docs/landing/README.md is the file map, the
build's two shapes and the fence on the contributor's data, and the
gitignore reasoning is in .gitignore's own block and tests/test_landing.py's
docstring.  What could not go down a rank is what a session that never opens
docs/landing/ still meets: the manual is now /manual.html so a link meaning
"the manual" is never the site root, and conf.py's conditional
html_extra_path puts pages Sphinx never rendered into the build output, which
a guard walking that output must exclude rather than widen itself around
(one already had to).  Landed at the cap.

923 -> 929 for the magnetic index split (2026-09-18): one clause saying a task
shape's **entry points** render to a generated `api-<shape>.md` rather than
into the everyday `api.md`.  The sentence beside it already sent a shape's
authored rules to `references/<shape>.md` and said nothing about the generated
names, which is the half a contributor adding a verb actually touches — so a
reader following CLAUDE.md alone would put a magnetic verb into the file every
session about to call rietx loads whole, and every session that will never
refine a magnetic structure would pay for it.  The reason is the reader's
context and the byte cap follows from it, which is why this is stated where
the admission rule is and not only in the test.  It governs every technique
after magnetic — TOF, texture, PDF — which is protocol rule 4's test.  The
mechanism went down a rank as this rule requires: the gate is a glob over
`api*.md` in `tests/test_skill.py`, and why an authored reference and a
generated index are different objects is `make_api_index.py`'s docstring.
Landed 925, +4 headroom.

929 -> 938 for WP-1434 (2026-09-18): the bound test asks whether the limit
carried load, never whether the value stopped near one.  The clause runs to
eight lines because the shape is the content: it is a conjunction, and each half
covers exactly what the other cannot, so a reader given one half alone would
weaken it back to the test that went silent on nine of 32 binding cases.  It
governs every consumer of `BOUND_HIT` and `at_bound`, and every bound anyone
adds after it, which is protocol rule 4's test — and a session reading a
`False` it disagrees with has no way to re-derive the change from the code in
front of it.  The operating detail went down a rank as this rule requires: the
two thresholds carry the windows they were measured into in their own
docstrings, the sweep and the two fixes the issue proposed and measurement
ruled out are in the WP, and the user-facing sentence is the 1.5.1 release
note.  Landed 937, +1 headroom.

938 -> 954 for WP-1435 (2026-09-18, recorded 2026-09-19): a hold the caller
declares, and why it had to be a mechanism rather than a message.  `vary=False`
does not survive a plan, so the rule is owed to every session that writes a
plan, a calibration or a `set_vary` call site, not only to the one that built
the verb.  The clause also states the two facts that bite a caller who does not
know the verb exists: `set_vary` can refuse now, so read its return rather than
the list you offered it, and `_user_holds` is not WP-1301's stage-scoped
`_held`.  The precedence order, the blocked-glob report and the measured LaB6
counts stayed in the WP.  The session landed the clause and its cap and left
this paragraph and the ledger row unwritten; both are reconstructed here from
the cap note it did write.

954 -> 963 for WP-1432 (2026-09-19): a coordinate DOF is relative, and the
invariant that keeps it honest is that a rebuild reproduces the coordinate.  It
sits beside the DOF bullet it qualifies because the two facts a stranger needs
are about *other* code.  Which entries are anchored is data built where the
anchor is, so a new DOF family inherits nothing by spelling its paths the same
way — ADP and Stephens DOFs already spell them identically and are absolute.
And each consumer of the tie register calls the rebase, so a third one written
without the rule carries the defect `replay` carried alone.  The measurement,
the two controls that bound the class and the two rejected fixes stayed in the
WP.  Landed 962, +1 headroom.

978 -> 983 for WP-1966 (2026-10-14): the package runs in a browser tab, on
wasm32 Pyodide, and three rules keep it running there.  A count handed to numpy
is `intp`.  A POSIX primitive is imported by name.  Nothing assumes a thread can
start.  Each rule names a bug the browser site found in shipped code.  No CI job
runs the browser, so a session changing `src/` meets the rules only where it
already reads.  The README in `docs/lite/` keeps the rules with their causes,
and the WP keeps the measurements.  Landed 982, +1 headroom.

983 -> 993 for WP-2001 (2026-10-19): two rules from the generality milestone.
The old rule "a new correction ships with a record field or a diagnostic" rewarded
adding a firing code, so it now states DESIGN.md Rule 1's three outcomes: act
and record, rank with evidence, or report the number.  Its Rwp and R_Bragg
clauses stay.  The second rule names the audit table, its meta-test and the
judge the handover dispatches, because DESIGN.md Rule 4 places the mechanisms
that enforce its tests in § Invariants.  The rows, the counts and the probes
that showed the guard failing stayed in the WP.  Landed 992, +1 headroom.

### `docs/ROADMAP.md`

400 -> 416 for the agentic-report planning session (2026-08-18): four
v1.1 WP rows (1104-1107) plus their focus bullet.  Index rows cannot go
down a rank — the WP-file/row bijection test in this file requires one
per WP — so the cap grows with the WP count and with nothing else; the
sets' narratives live in the WP files.

416 -> 438 for the refinement-speed planning session (2026-08-20): the
v1.1 speed set (1109 moved + five new rows and its intro) and the v1.1
Milestones row.  Same rule as the bump above: rows cannot go down a
rank, so the cap grows with the WP count and with nothing else.

438 -> 439 for WP-1116 (2026-08-20): its own index row, and only that.
The same WP also rewrote § Session protocol's rule 3, which is two lines
longer — prose, so by the rule above it earns no bump and was paid for
by compressing Current focus instead.  That is the rule working: the
cap is a budget on narrative, and a row is not narrative.

439 -> 455 for WP-1110 (2026-08-21): one section and two rows for the work
the agent round found and no milestone owns yet — 1118 (foreign model
files) and 1119 (the named variable a foreign equation refers to).  The
rows are not narrative and the prose is eight lines for both, because the
fences, the measured behaviour and the acceptance live in the WP files.
Current focus was rewritten in the same pass and paid part of it back.

455 -> 457 (2026-08-22): the two probe rows the solver-survey
re-assessment opened — 1124 (warm-series continuation, survey B8) and
1125 (variable-projection probe, survey A1/E5).  Rows only: the
motivation and disposition live in solver-survey.md §5 and the WP
files, and the Current focus mention replaced text inside an existing
line.  Same rule as the bumps above: a row is not narrative.

457 -> 458 for WP-1126 (2026-08-22): its own index row, and only that.
The manual style pass touches no always-loaded file: the review's rules
went into the yue-docs-style skill and the chapters, and the WP file
carries the measurements.

458 -> 459 for WP-1127 (2026-08-22): its own index row, and only that.
The row is required rather than chosen — test_wp_files_and_roadmap_rows_
are_a_bijection makes an index row the one line a new WP cannot demote —
and Current focus was not touched at the opening, because the front it
takes over is already named there in WP-1124's closing sentence.

459 -> 473 for WP-1131 (2026-08-23): its index row, and the section that
had to come with it — the bumps above buy a row inside an existing table,
and there was no table for this one.  The five prose lines are the part a
row cannot carry: that the defect is *size* and not strain, that the two
are distinguished by the wavelength and nothing else, and the measured
size of it.  Without them the row reads as a reporting feature, which is
the half of the WP that is not a correctness bug.

473 -> 480 for the v1.2 opening (2026-08-25): a milestone section with
eighteen index rows (1201-1217 and 1017 moved in), which the bijection
test requires one line each, net +7 after Current focus was rewritten
from 30 lines to 12 and the peaks section was retitled v1.3 in place.
The per-note assessment went down a rank into milestones/v1.2.md.

473 -> 474 for WP-1132 (2026-08-24): its own index row, and only that.
The row is required rather than chosen (the bijection test again), and
every line of the WP's reasoning stays in its own file — unlike 1131 it
needs no section here, because nothing about it has to be read before
someone opens it.

474 -> 475 for WP-1134 (2026-08-25): its own index row, and only that.
The row is required rather than chosen (the bijection test).  This WP
exists because the number did not: the neutron/harmonics/wavelength work
was committed under WP-1128, which is the shipped v1.1 indexing WP cited
from indexing/svd.py -- two meanings of one number costs more than a
renumber, so the in-code citations moved to 1134 and this file names it.

480 -> 482 merging PR #108 into the v1.2 opening (2026-08-25):
the two caps above were measured against different parents, so
neither survives the merge; 482 is the merged file, both index
rows on top of the v1.2 section.

482 -> 503 queuing v1.3, agents and programs (2026-08-28): one milestone
row, and a section of seven index rows under eight intro lines.  Rows
are required by the bijection test, not chosen; the intro carries what a
row cannot and no WP file repeats: that the only agents observed are
shell-equipped sessions using the notebook API, and the three numbers
(90 API calls, 14.6 M cache-read tokens, 34.7 min for 34 s of fitting)
every 13xx acceptance is measured against.  Nothing else in the file
moved; the free-standing peaks section changed only its title.

503 -> 510 for issues #192-198 (2026-09-01): Z-matrices named beside
rigid bodies in the v2+ list, and a new "Added" paragraph for the six
other maintainer-requested features (PDF/total-scattering, charge
flipping, Rietica/XND readers, RMCProfile export, VESTA I/O) fenced the
same way the McCusker and low-symmetry-corpus additions were.

510 -> 578 for the 2026-09-01 issue triage: the 28 open issues arranged
into eleven unscheduled WPs (1309-1319) — eleven index rows across three
existing Unscheduled sections and four new ones, each new section opened
by the measured evidence its issues carry, per the section pattern this
file already uses.  The remainder of the triage cost no lines here: four
issues folded into WP-1118's own file, and the fenced items were already
named by the #192-198 bump above.

578 -> 589 for the triage's second batch (2026-09-01): the five issues
newer than PR #205 (#202-204, #207, #209) arranged into three
unscheduled WPs — three index rows and their evidence sentences across
the two existing sections whose subjects they extend; #202 and #204's
construction half cost no lines, being in-flight PRs (#208, #206).

589 -> 597 for the roadmap reorder (2026-09-01): the file was rewritten in
milestone order — one section per milestone, status cells reduced to glyph
and date, seven Unscheduled sections merged into one, Current focus cut from
nine ~1000-character paragraphs to 210 words — and landed at 573 lines and
6791 words (from 589 and 8613).  The line count barely moved because the
old file's prose ran to 1000-character lines and the new one wraps; the word
count is the honest measure, and the new word cap on Current focus exists
because a line cap was met by exactly that.  Three WP rows were added (1323,
1324, 1325) and every close narrative a cell carried went to the WP file's
own Status line, checked number by number.  Cap landed + 24, as CLAUDE.md's
compression pass set the convention; the admission rule is unchanged, and
two new tests keep the shape — a row's section mirrors its WP's Milestone
line, and a status cell is a glyph and a date.

597 -> 621 for the magnetic scattering track (2026-09-02): a section and four
rows (1326-1329), landed 597, cap landed + 24.  Recorded here after the fact,
in the 2026-09-03 bump below; the diary had missed it.

621 -> 645 for the 2026-09-03 issue triage: the 22 issues newer than the
2026-09-01 rounds arranged into ten unscheduled WPs (1332-1341) — ten index
rows across the three existing Unscheduled sections whose subjects they extend,
plus one new section for the costs a multi-hundred-pattern campaign paid and a
single fit never sees.  Landed 639, then 641 after the same-day re-check.
Same rule as every bump above: rows cannot go down a rank, so the cap grows
with the WP count and with nothing else, and the evidence lives in the WP
files.  The three remaining issues cost no lines
here, being folded into WP-1118, WP-1310 and WP-1322's own files; Current focus
paid for its new sentence by cutting four closed WPs' narratives back to their
numbers, which their own files already carry (protocol rule 5).

645 -> 762 in six bumps between 2026-09-13 and 2026-09-18, each one a row or
a section and each recorded in `tests/test_docs_consistency.py`'s own ledger
above `SIZE_CAPS`, which is the complete one; they were not copied here, and
this paragraph is the note saying so rather than a reconstruction.

762 -> 784 for the v1.6 open (2026-09-18): § v1.6 over the seven magnetic rows
§ Unscheduled already carried.  The structure — one `###` and one table header
— is the standing rule and costs two lines.  The rest is two paragraphs of
ruling taken at the open, and they are the first entry in this diary that is
not narrative *about* rows: the PR order inside the milestone, and that neutron
TOF stays at the v2+ fence although a contributor's integration branch carries
it merged into the magnetic chain.  Neither demotes to a WP file, because the
reader they are written for is building against this index from outside the
repository and reads no WP file until a PR is cut.  Paid for twice, in Current
focus (a closed WP's narrative and the triage fold list) and in § Unscheduled
(the blurb describing the rows that left).  Landed 778, +6 headroom.

784 -> 818 in two bumps on 2026-09-21 and -22, both recorded in the test's
ledger: the issue triage's two rows and its placements, then WP-1442's four
siblings.

818 -> 828 for the priority column (2026-09-23).  One paragraph under § Work
packages says what the `Priority` cell is, that the WP file's line is its
authority and that `—` means unrated.  The column itself costs no lines:
eleven table headers on the open sections widened and sixty rows given a `—`
cell.  The rubric lives in `docs/wp/TEMPLATE.md`, which is not capped, and
the re-rating duty is one clause in protocol step 3.  Rows filed before the
rubric stay unrated on purpose; the index says which tier a new WP is and
never claims one for a row nobody rated.  Landed 827, +1 headroom.

828 -> 831 for the 2026-09-23 issue triage: three rows under § The repo's own
process, 1450-1452.  No prose.  Landed 830, +1 headroom.  (Recorded
2026-09-24; that session wrote only the test's ledger line.)

831 -> 835 for the 2026-09-24 review of an agent session on a private in-situ
series: four rows, 1453-1456, in three existing sections.  A fifth finding
went into WP-1420's `### Inherited` rather than a row of its own.  No prose,
because each WP file carries its own evidence.  Landed 834, +1 headroom.

835 -> 840 for the 2026-09-24 issue triage: three rows, 1457-1459, under two
existing sections, and one sentence on #374's second instance.  Landed 839,
+1 headroom.  (Recorded 2026-09-25; that session wrote only the test's ledger
line.)

840 -> 846 for the 2026-09-25 review of a second agent session on the same
private series: two rows, 1463 and 1464, in two existing sections, and one
sentence on #374's third instance.  Four more findings went into the
`### Inherited` of 1322, 1420, 1455 and 1456.  Landed 845, +1 headroom.

846 -> 851 for the 2026-09-25 issue triage: one row, 1465, under § What
fires, and what stays silent, and four lines in § v1.6 recording the order
#286 asked for.  Landed 850, +1 headroom.

851 -> 852 for the 2026-09-25 review of the same private series' Stephens
runs: one row, 1467, under § What fires, and what stays silent.  No prose.
Landed 851, +1 headroom.

880 -> 571 for WP-1507 (2026-09-27): the cap goes down, and its rule
changes.  The 34 WP tables left for `docs/wp/README.md`, which
`.claude/hooks/wp_index.py` generates from the WP files' headers, and Current
focus kept milestone prose, its WP-level paragraphs moved to the v1.6 record.
The rule above, that a row is not narrative and the cap grows with the WP
count, has no rows left to apply to.  Filing, starting or closing a WP no
longer touches ROADMAP, so the cap now moves only when prose does.  Landed
570, +1 headroom.

571 -> 579 for the structure track (2026-09-28, WPs 1510-1517): prose, so
the new rule applies.  One new § Unscheduled group with the three-line blurb
the other groups carry, and the fence paragraph rewritten to say what left
it and when.  The blurb was cut from five lines to three before the cap was
touched; the evidence behind it is DESIGN.md's *Structure fence revised* and
the WP files.  Landed 578, +1 headroom.

579 -> 588 for v1.8 and v1.9 (2026-09-30, WPs 1801-1803 and 1901-1902): two
milestone table rows and two headings the WP index needs, each with a
one-line blurb, prose as the rule counts it.  The first draft's sections
(31 lines) were cut to these before the cap was touched; the sequencing
constraint lives in WP-1803 and WP-1514's `### Inherited`.  Landed 588, no
headroom.

588 -> 589 for v1.10 (2026-10-14, WP-1961): one table row.  Landed 589.

589 -> 614 for the generality milestone (2026-10-18, WP-2001): one table
row, a `###` section with three track headings the WP index links to, and
one line in Current focus.  Prose, so the WP-1507 rule applies; the rule,
the measurements and the decisions are in `generality.md`, and the section
here carries one paragraph.  Landed 614, no headroom.

614 -> 618 for the parametric milestone (2026-11-04, WP-1964): one table row,
a `###` section of one paragraph and one line in Current focus.  The scope,
order and acceptance are in `parametric.md`.  Landed 618, no headroom.

### `gui/CLAUDE.md`

580 -> 612 for WP-1201 (2026-08-25): the house style — one token layer
and the nine control registers, as a table of one rule each.  This file
grows for a rule nothing else in it carried, same as the bumps above: a
panel's `<style>` block was the authority on its own controls, so six
button geometries and three chip geometries were all locally correct.
The vocabulary has to be here because every later v1.2 panel WP writes
markup against it, and a table is the compressed form — the inventory,
the measurements and the three misuses it exposed are in the WP.

612 -> 628 for WP-1204 (2026-08-25): the examples surface.  Here rather
than in root because it is the *empty state's* second list and its rules
are the GUI's own — where a built example lives and why, that the open
verb ends in `project_open` so nothing downstream can tell an example
from a project, and that `name` is checked against the list rather than
sanitised.  The last of the five is a house-style consequence the WP-1201
table above could not have carried: `.pick` gives up its box because the
row is the target, so a list that gives the row no hover reads as prose.
The operating detail went down a rank as rule 4 requires — the licence
table is `tests/test_example_projects.py`'s, the protocol-quoting rule is
root's, and the browser session that found the missing hover is the WP's.

645 -> 663 for WP-1205 (2026-08-26): the filesystem browser. A stranger
touching `App.svelte`'s layout needs the invariant this WP's own bug
was found under — `Model` is mounted exactly once, never one instance
per branch of `{#if project}` — because the failure mode (a stale
`wizardOpen` painting the wizard over a freshly-opened project) is
invisible until the *next* session recreates the split and re-derives
the same bug from nothing. `GET /api/fs`'s containment shape and the
settle-on-open convention (`openPath()`) are the other two facts no
test alone would tell a reader to preserve.

628 -> 645 for WP-1203 (2026-08-26): the help popover, replacing the
`title=` paragraph WP-1201 wrote as a placeholder.  It belongs here for
the reason the register table does: every later v1.2 panel WP writes
markup against it, and there are five rules a stranger cannot read off
the code — why a key carries its arm, when a field inventory derives its
key and when it carries one, what `<Help text=>` is for, what may still
be a `title=`, and why a term is a span with a role.  Compressed to one
clause each: the 151-attribute inventory, the two decisions taken against
this WP's own written design, and the flex-minimum defect the browser
pass measured are in `docs/wp/1203-help-popover.md`.  One rule *left*
this file in the same pass — WP-1032's "`title=` is these forms' only
help mechanism" is no longer true, and its no-mute-fields half stayed.

663 -> 687 for WP-1206 (2026-08-26): a project without a CIF.  Four rules
a later panel WP cannot read off the code — that `structure` now has four
forms told apart by disjoint keys, that a constrained cell is *offered*
rather than validated (which is where the free/determined split has to be
decided, and it is a crystallography call, not a form's), that a mode is
refused rather than overridden here while Adopt does override, and the two
form-drawing facts a browser found: a register's width belongs to the call
site, and a numeric placeholder reads as a filled value.  The measured
detail — the fit, the four browser defects, TOPAS's macro shape — is in
`docs/wp/1206-typed-cell-project.md`.  687 -> 691 in the same WP's review
round: the mode clause had to name **both** routes `_as_structure` serves,
because a new form added at that one boundary reaches every verb crossing
it — the typed cell was accepted by `PATCH /api/structure` too, where it
would leave a rietveld project refining a dummy carbon.  That is the
generalisable half, and it is what a later WP adding a third form needs.

691 -> 710 for WP-1207 (2026-08-26): the third answer to step 2, whose
four rules a later panel WP cannot read off the code.  Two of them are
the earlier clause's own shape one turn further — the `structure` forms
are told apart at one boundary, so the fifth (`null`) had to be decided
*ahead* of the inline branch it used to fall through; and null is an
answer where an absent key is not, which `dict.get` cannot express.  The
other two are where the refusal lives (the verb, never the model — so
peak picking and indexing keep working) and why `n_phases` rides on the
project document, which is what lets a client disable Run rather than
offer a click whose only outcome is a 400.

710 -> 733 for WP-1208 (2026-08-27): the plan resolved against the live
table.  The operating detail went down a rank as this comment requires —
the three-bucket partition, how the dynamic held-reason is reached
without spelling its sentence twice, and the node-to-rung alignment are
in `GuiSession.plan_resolve`'s docstring, the panel's own rules in
`Plan.svelte`'s header comment, the measurements in the WP.  What cannot
go down a rank is the one a later panel WP will otherwise get wrong: a
plan does not continue the vary flags a person set, it replaces them, so
`Run all` and `Run this stage` start from different tables — and the
per-stage Rwp already exists on the history node, which is why the run
verb did not have to grow a trajectory to show it.

733 -> 753 for WP-1209 (2026-08-27): the peak table's numbers and chips.
Two of its four rules reach past the panel — an esd that has swallowed
its value is not a precision (every caller of formatValue), and a chip's
words are the corpus's label — and the fourth is a browser-only trap: a
`td` that is not `display: table-cell` merges with its flex neighbour
into one anonymous cell, which jsdom cannot see and a shared class name
triggered.

753 -> 774 for WP-1210 (2026-08-27): the peak layer.  Its four rules all
reach past the panel — where a layer may be drawn at all (and that the
tab is therefore a drawing input, not a fact about the payload), that an
undrawable curve is listed with its reason rather than dropped, that
chrome tokens are not a palette (`--accent` *is* `--plot-diff` on the
light theme, which is the reported defect), and that a mark's state is
carried by its shape rather than by spending a colour.  The hex values,
the hue search and the two grandfathered pairs are a rank down, in
`app.css`'s own comment and `tests/test_gui_palette.py`.  774 -> 778 in
the same WP's review: the state-on-the-mark rule needed its corollary,
because that is where it was broken — a mark that is not the data may not
borrow the recessive ink of the data it sits on.

778 -> 808 for WP-1211 (2026-08-27): the candidate overlay, whose five
rules are each about a *different* thing a later panel will meet — which
of two shifts belongs on a drawn position, how a cap admits it capped, why
a layer selected from a row gets no toggle, why a preview and a selection
have to be two props, and what "full height" costs in plotly.  None of
them generalises from another, and the two the drawing depends on are
browser findings.  The operating detail went a rank down as this comment
requires: the shift algebra and the enumeration counts are in
`GuiSession.index_ticks`'s docstring, the drawing order and the axis in
`Plot.svelte`'s, and the measured numbers in the WP's handover.

808 -> 838 for WP-1212 (2026-08-27): a redraw never moves the axes.  Six
rules, four of them browser findings that no reading of the code reaches
and none derivable from another — what `autorange === false` stopped
meaning, which field carries the range plotly is *drawing* with, that a
layout key is a relayout rather than a repaint, that a `$derived` off the
project arrives new-but-equal on every settings PATCH, that two `$state`
assignments either side of an `await` are two flushes, and that an empty
`scattergl` trace has no index in the scene its peers share.  The first
two rewrite what the WP-1044 section above claims, so they cannot live
only in a WP file.  Operating detail went a rank down as this comment
requires: the pin's mechanics are `pinPatch`'s and `drawnRange`'s
docstrings, the gesture's ink is the `.select-outline` rule's comment,
and every measured number is in the WP's handover table.  840 after the
review pass added the seventh: an axis with nothing on it is not pinned.

840 -> 874 for WP-1213 (2026-08-27): the hover readout.  Seven rules, and
the first of them rewrites what a stranger would otherwise try — the
unified box has no positioning, so it is deleted and `hoverinfo: "none"`
is what keeps the spike; a WP file cannot hold that, because the next
session's instinct is to move the box.  Three are browser findings no
reading of the code reaches (the strip must not reflow, the spike's ink
collided with the mask edge, two spellings of minus in one row), one is a
svelte trap the whole app can hit (`$state.raw` for a payload that is
replaced whole), and none derives from another.  Operating detail went a
rank down as this comment requires: the field list and the resting state
are `readout`'s docstring, the strip's widths are the `.readout` rule's
comment, and every measured number is in the WP's handover.  879 after
the peaks-tab pass added the eighth: a curve is read at the nearest drawn
channel and a nearby thing is hit-tested against the pointer, because the
drawn pattern is decimated and the two are not the same position.

879 -> 902 for WP-1214: the refine flag in the model editor, and with it
the fourth held reason (`needs_held_cell`) that WP-1011's three-mark
sentence had been wrong about since it arrived.  Four rules and one width
trap; the measurements are in the WP's handover.

902 -> 938 for WP-1215: the atom table becomes one row per atom, and the
coordinate becomes a cell in it.  Four rules, and the third and fourth are
the ones no reading of this subtree reaches — a memoised answer changes
*who may ask* without changing which route it is on (with the three client
rules that come with fetching it beside another fetch rather than after
it), and a width written in three places had a test on one of them.  The
operating detail went a rank down as this comment requires: the refusal
wording is `position_values`' docstring, the per-state pixel measurements
are `MODEL_MIN`'s and the WP's handover.

938 -> 962 for WP-1216: the instrument form becomes one grid of three
columns.  Four rules, and two of them are about *who decides a width* —
a form's column count is a promise no wrap point or container may take,
and a declared column count is a declared minimum, which is what moved
`MODEL_MIN.form` and put WP-1215's stale-width lesson under a test rather
than a comment.  The nine measured configurations are in the WP.

962 -> 995 for WP-1217: the history graph becomes a git graph and the
compare table's numbers hold their columns.  Five rules, and the two that
earn the lines are browser findings no jsdom test could make — an edge has
to *hold* a lane for its whole span before a one-row crossing is drawable
at all, and a `ch` width is a shared column only while every cell in it is
one font at one size.  The measured offsets are in the WP.

995 -> 1019 for WP-1017: the GUI has a manual, and two of the
vocabularies it is *about* are held to the app by test rather than by
care.  The lines go on the four rules a session working here has to know
before it renames anything — routes and panels partitioned both ways, the
authorities swapped where no python object knows the fact, a screenshot
generated by one script and judged by looking, and a first-run aid whose
steps are derived.  The operating detail went down a rank as this comment
requires: how each picture is taken is `make_screenshots.py`'s docstring,
the partition's shape is `test_gui_manual.py`'s, and the counts are in
the WP.

1019 -> 1028 for the placement pass (2026-09-01): the two clauses root was
carrying about this app that nothing here restated — a project has no
read-only way to open it (`--scratch`, `--state-dir`, `*.rex/` in
.gitignore) and an example project *is* a `compare.py` standard, so the
examples route restates no protocol.  Root kept the half that governs
`Project.open` itself; the flags are here because they are flags on this
command.  The other two root GUI rules needed no lines: the 409 and the
theme's scope were already stated here in full.

1061 -> 1068 for WP-2133 (2026-11-09, approved by the maintainer the same
day): the File menu acts on the project folder, and three of its facts are
seams a later verb must keep.  A rename or a move keeps the session's
`Project` and repoints the two paths a live one holds, so a third such field
has to join `GuiSession._relocate`.  A destination passes the folder
browser's containment gate and the name check, and an existing folder is
refused rather than replaced.  Close is a mark on the recent list's head,
which `reopen_last` reads.  The refusal list, the review's nine findings and
the browser measurements are in the WP.  Landed 1068, no headroom.

1068 -> 663 for WP-2134 (2026-11-10): the consolidation pass, by the
method of WP-1031 and WP-1060 above.  The file had grown to 1059 lines and
78 154 bytes, about 19 500 tokens at 4 bytes a token, paid by every session
working under `gui/`.  Each paragraph had become a WP's whole story: the rule,
the measurement that found it, the browser session and the numbers.  The pass
moved all 41 such paragraphs, verbatim, into a "Moved from gui/CLAUDE.md"
section of the 37 WP files they named, and rewrote the rulebook as standing
rules grouped by the file a session edits, each naming its WP.  Nothing was
deleted that had no second copy.  Six rules had drifted from the tree and were
restated against it, and `test_gui_rulebook_paths_resolve` now fails on a path
the rulebook names that has gone.  The visual-style rules keep their wording:
WP-2134 lists them for the GUI style guide, which takes them next.  The
merge of `main` folded in what WP-2130, 2131, 2133 and 2142 had added (#1490,
#1498, #1502, #1514): the start screen's and the File menu's six rules as
bullets of § Model, their two paragraphs to WP-2131's and WP-2133's files,
and the pointer to `gui/STYLE.md` in the header.  Landed
662, 44 703 bytes, about 11 200 tokens, +1 headroom.

663 -> 667 for WP-2215 (2026-11-11): the GUI rebuild's second page.  WP-2214's
plan names the line R1 owes the rulebook, and it is a standing rule a session
editing `gui/` needs before its first build: the rebuild lives in
`gui/src/next/`, builds in a second `vite build --mode next` pass because one
multi-entry pass makes today's page load a shared chunk, moves a shared panel
before changing it, and keeps its tab names out of the manual's corpus until
the swap.  Four lines, landed at the cap.

### `tests/CLAUDE.md`

180 -> 198 for WP-1070 (2026-08-15): the running ladder.  It is a rule
about *cadence*, which nothing else in this file carried — the sections
below all say how to run or read one suite, none said how often the
expensive one should fire.  Measured occasion: one session's ~80 min of
test time against ~43 min earned, the whole difference being a full run
launched mid-edit and therefore repeated.

198 -> 205 for WP-1003 (2026-08-16): the budget section's numeric twin —
a cross-fit agreement tolerance needs the measured cross-platform
spread.  The section covered wall-clock budgets only, and the weekly CI
failure that taught the rule was numeric.

205 -> 223 for WP-1110 (2026-08-20): a second eval protocol exists
(tests/eval_agent_surface/), and a session under tests/ that does not
know it will either miss it or pool its cells with the first one's.  The
clause is a rule about comparability and about what a shim owes its
subject, not a record of the round — that lives in the WP and the
protocol.  Same rule as the bumps above: this file grows for a rule that
nothing else in it carried.

223 -> 232 for WP-1115 (2026-08-22): a test that pins a number must
declare its *path*, not only its settings.  Nothing else in this file
carried it — the dispersion clause one rank up is about a schema default,
and this is about which implementation computed the double — and the
failure has a signature worth naming, because it is otherwise read as
flakiness: green alone, red under `-n auto`.  The tier itself, its bars
and its measurements are all a rank down (root CLAUDE.md, the WP).

232 -> 246 (2026-08-26): rung 3 is exclusive across the sessions sharing
this machine.  Nothing here carried it — the budget rules below say load
breaks an assertion, not that a second session is what supplies the load —
and it could not go down a rank, being about *running* the suite, which no
other always-loaded file governs.  It is a look (`pgrep`) and not a lock
on purpose, which is what kept the raise to fourteen lines: reserving
would have needed a script, a release to forget and a staleness rule,
while observing needs one command and can state its own evidence.

246 -> 253 for WP-1017 (2026-08-28): the worktree-venv rule gains the
direction it did not cover.  `uv pip install` prefers an inherited
VIRTUAL_ENV over the cwd's `.venv`, so the documented build command, run
inside a fresh worktree, installed that worktree's source into the *main*
checkout's venv — pointing a concurrent session's tests at this session's
tree.  A rule about which venv a count came from is worth nothing if the
command that builds it can silently retarget the other one.

253 -> 275 for the placement pass (2026-09-01): the key-test-data table
came down from root, where it was a third copy of a subset.  It is not
provenance — that is tests/data/README.md, which this file already
pointed at — but the rule a session needs before it picks a fixture:
which dataset is an absolute anchor, which is a cross-code consistency
check and not truth, and which carries a weighed composition.  A claim
referenced to the wrong one is green and worth nothing, and nothing in
this file said so.

302 -> 307 for WP-2077 (2026-11-02): the look-first check before a full
suite counts `ps` lines naming `python -m pytest`, and a ghostshift runner's
suite waiting on `serial.py`'s lock is one of them.  Without the clause a
queued waiter reads as a running suite, and every session that runs the
check meets it.

### `src/rietx/indexing/CLAUDE.md`

250 at the WP-1060 split; raised once, for WP-1046's two standing rules
(which layer may apply a cap, and that agreement outranks the panel) —
both measured, and every number behind them is in the v1.0 appendix

280 -> 296 for WP-1110 item 14 (2026-08-21): a component at its zero
intensity bound is not a line.  The operating detail went down a rank as
this comment requires — the flag's semantics are on `PeakFlag` and
`PEAK_UNUSABLE_FLAGS`, the mechanism in `peaks_of_group`, the numbers in
the WP.  What cannot go down a rank is that this class of phantom was
*invisible* until the covariance was equilibrated, so a session reading
the peak list's history will otherwise assume the not_separable fix
cleared it.

296 -> 300 for the placement pass (2026-09-01): the search-tolerance
paragraph stops deferring to root for its rule and states it whole,
absorbing the two facts that lived only there — the diagnostic code the
allowance is reported under (an assumed precision must never look like a
measured one) and the +1400 ppm bias a cell that was never shift-refined
carries.  Root's clause is gone, so the cross-reference had to go too.

### `src/rietx/io/CLAUDE.md`

200 at the .ras/.uxd consolidation; raised once with three container
formats still to land, each of which is a row in its per-format table

250 -> 271 for WP-1306 (2026-08-29): `recipe.py`, whose first job is to
say it is **not** a pattern format, so none of the dispatch, options and
sigma rules above govern it.  The operating detail went down a rank as
this comment requires — the measured convention table is
`tests/data/README.md` § v1.3, the consumer chapter is
`docs/manual/using/recipe.md`, and every refusal's wording is the module
docstring.  What cannot go down a rank is the five rules the *next*
foreign format read in this subtree will need before it is written.

271 -> 294 for WP-1118 (2026-08-27): `io/projects/` is a second kind of
reader in this subtree and needs its two rules stated where a session
working here loads them — derive obligations from the specification and
corroborate with files (three of the round's six corrections are
invisible to any archive sweep), and refuse where a pattern reader would
repair.  The operating detail went down a rank as this comment requires:
the derived format model is `projects/topas.py`'s own docstring, the
per-construct decisions and every incidence are the audit table in the
WP, the measured counts are `tests/data/README.md`.

294 -> 300 for WP-1118: the coverage registry is the "classify every name"
rule of the section above acquiring an implementation, so the clause names
where the table lives rather than restating what it decides.

300 -> 350 for WP-1407 (2026-09-13): two readers and two refusals, so four
rows in the per-format table, plus three rules the Philips √ encoding
taught and a fourth axis case.  The rules are what a cap is for: a format
may **encode** its counts rather than store them, and only a real file says
so; the *permissive* description can be the defective one, so a description
is checked against a file before it is believed; and a format's own
redundancy is the gate to reach for, refused on disagreement rather than
repaired.  Each governs the next format anyone adds here, which is protocol
rule 4's test, so none could go down a rank.  What did go down: every
measurement — the 28-file offset table, the four confirmations of the √
rule, the 19-key `.udf` vocabulary — is `tests/data/README.md` § Philips,
and which source each fact came from is `ATTRIBUTION.md`.  The blocks were
cut by roughly a third before the cap was touched, per this comment's own
instruction; 344 landed against the 350.

501 -> 561 for the neutron time-of-flight readers and axis (yue-here/rietx
issue #193): a bank turns one of this subtree's standing rules from one case
into two, which is what a cap is for.  The **axis** is a second declared
quantity — a flight time in µs beside 2θ in degrees — so the declare-never-infer
rule gains the bintypes that state one and the reason a `RALF`/`SLOG` axis is
read only from a written x column.  Beside it, `instrument_tof.py` is a reader
whose product is an *instrument*, reached for `.instprm` through the one
reader's `Type` dispatch, and `legacy/` a reader that accepts a named deviation
only when called by name.  The operating detail went down a rank: the PRCF
layout, the bintype table and every refusal's wording are the module
docstrings'.  560 landed against the 561.

572 -> 575 for issue #1593 (PR #1602, 2026-11-16): the container rule's
member read can fail five ways, only one of them a `ValueError`, and a reader
that catches one of five is the next format's template.  The three lines name
`rasx.MEMBER_READ_ERRORS` and the exceptions it converts; the measurement is
in the issue and the tests.  575 landed, no headroom.

### The line caps, retired (WP-2233)

On 2026-11-21 the line caps above gave way to byte limits in
`tests/rulebook_limits.py`: a budget compared against the base's table, and a
ceiling checked on every tree.  Each budget was pinned at that day's bytes.
Over the line caps' life the root `CLAUDE.md` was raised 35 times and cut
twice, each raise made by the session that needed the room.  The failure
message told a session to raise rather than shave.  The `SIZE_CAPS` table and
its one-line diary, as `tests/test_docs_consistency.py` held them on that
day, follow verbatim.

```text
# Always-loaded documents: measured size + headroom, pinned by the pass that
# achieved it.  Raising a cap is a decision about every future session's fixed
# cost -- make it in a commit that says so, not as a side effect.  Do not
# delete facts to fit a cap: move narrative to the WP file or the milestone
# record (the assertion message says where).  The admission rule the caps
# enforce: a line enters one of these files only as a standing rule a
# stranger needs in six months, evidence compressed to one clause plus a
# pointer (protocol rule 4).  ROADMAP's cap counts prose only since WP-1507
# moved its WP tables into the generated docs/wp/README.md, so filing a WP no
# longer moves it.
#
# Every bump, one line: date, file, old -> new, what paid for it.  The
# reasoning behind each is docs/milestones/process.md § The caps diary,
# verbatim; a new bump adds a row here and a paragraph there.
#
#     gui/CLAUDE.md                 879 -> 902  for WP-1214
#     gui/CLAUDE.md                 902 -> 938  for WP-1215
#     gui/CLAUDE.md                 938 -> 962  for WP-1216
#     gui/CLAUDE.md                 962 -> 995  for WP-1217
#     gui/CLAUDE.md                 995 -> 1019 for WP-1017
#     src/rietx/io/CLAUDE.md        294 -> 300  for WP-1118
#   2026-08-14  CLAUDE.md                     600 -> 620  for WP-1067
#   2026-08-14  CLAUDE.md                     620 -> 625  for WP-1068
#   2026-08-15  CLAUDE.md                     625 -> 644  for WP-1070
#   2026-08-15  CLAUDE.md                     648 -> 656  for WP-1071
#   2026-08-15  CLAUDE.md                     656 -> 670  for WP-1072
#   2026-08-15  CLAUDE.md                     670 -> 683  for WP-1073
#   2026-08-15  tests/CLAUDE.md               180 -> 198  for WP-1070
#   2026-08-16  CLAUDE.md                     683 -> 700  for WP-1074
#   2026-08-16  tests/CLAUDE.md               198 -> 205  for WP-1003
#   2026-08-18  CLAUDE.md                     700 -> 720  for WP-1076
#   2026-08-18  docs/ROADMAP.md               400 -> 416  for the agentic-report planning session
#   2026-08-20  CLAUDE.md                     720 -> 736  for WP-1109
#   2026-08-20  CLAUDE.md                     736 -> 752  for WP-1110
#   2026-08-20  docs/ROADMAP.md               416 -> 438  for the refinement-speed planning session
#   2026-08-20  docs/ROADMAP.md               438 -> 439  for WP-1116
#   2026-08-20  tests/CLAUDE.md               205 -> 223  for WP-1110
#   2026-08-21  CLAUDE.md                     752 -> 759  for WP-1110
#   2026-08-21  CLAUDE.md                     759 -> 771  for WP-1110 item 14
#   2026-08-21  docs/ROADMAP.md               439 -> 455  for WP-1110
#   2026-08-21  src/rietx/indexing/CLAUDE.md  280 -> 296  for WP-1110 item 14
#   2026-08-22  CLAUDE.md                     771 -> 784  for WP-1120
#   2026-08-22  CLAUDE.md                     784 -> 804  for WP-1115
#   2026-08-22  CLAUDE.md                     804 -> 817  for WP-1121
#   2026-08-22  CLAUDE.md                     817 -> 833  for WP-1123
#   2026-08-22  CLAUDE.md                     833 -> 834  for WP-1122
#   2026-08-22  CLAUDE.md                     834 -> 845  for WP-1125
#   2026-08-22  CLAUDE.md                     845 -> 855  for WP-1127
#   2026-08-22  docs/ROADMAP.md               455 -> 457  the two probe rows the solver-survey
#   2026-08-22  docs/ROADMAP.md               457 -> 458  for WP-1126
#   2026-08-22  docs/ROADMAP.md               458 -> 459  for WP-1127
#   2026-08-22  tests/CLAUDE.md               223 -> 232  for WP-1115
#   2026-08-23  docs/ROADMAP.md               459 -> 473  for WP-1131
#   2026-08-24  docs/ROADMAP.md               473 -> 474  for WP-1132
#   2026-08-25  CLAUDE.md                     855 -> 869  for WP-1204
#   2026-08-25  CLAUDE.md                     869 -> 882  for WP-1202
#   2026-08-25  docs/ROADMAP.md               473 -> 480  for the v1.2 opening
#   2026-08-25  docs/ROADMAP.md               474 -> 475  for WP-1134
#   2026-08-25  docs/ROADMAP.md               480 -> 482  merging PR #108 into the v1.2 opening
#   2026-08-25  gui/CLAUDE.md                 580 -> 612  for WP-1201
#   2026-08-25  gui/CLAUDE.md                 612 -> 628  for WP-1204
#   2026-08-26  gui/CLAUDE.md                 645 -> 663  for WP-1205
#   2026-08-26  gui/CLAUDE.md                 628 -> 645  for WP-1203
#   2026-08-26  gui/CLAUDE.md                 663 -> 687  for WP-1206
#   2026-08-26  gui/CLAUDE.md                 691 -> 710  for WP-1207
#   2026-08-26  tests/CLAUDE.md               232 -> 246  rung 3 is exclusive across the sessions sharing
#   2026-08-27  CLAUDE.md                     882 -> 890  for the one-session-per-tree tooling
#   2026-08-27  gui/CLAUDE.md                 710 -> 733  for WP-1208
#   2026-08-27  gui/CLAUDE.md                 733 -> 753  for WP-1209
#   2026-08-27  gui/CLAUDE.md                 753 -> 774  for WP-1210
#   2026-08-27  gui/CLAUDE.md                 778 -> 808  for WP-1211
#   2026-08-27  gui/CLAUDE.md                 808 -> 838  for WP-1212
#   2026-08-27  gui/CLAUDE.md                 840 -> 874  for WP-1213
#   2026-08-27  src/rietx/io/CLAUDE.md        271 -> 294  for WP-1118
#   2026-08-28  CLAUDE.md                     890 -> 898  for WP-1017
#   2026-08-28  docs/ROADMAP.md               482 -> 503  queuing v1.3, agents and programs
#   2026-08-28  tests/CLAUDE.md               246 -> 253  for WP-1017
#   2026-08-29  CLAUDE.md                     898 -> 906  for WP-1306
#   2026-08-29  src/rietx/io/CLAUDE.md        250 -> 271  for WP-1306
#   2026-09-01  CLAUDE.md                     906 -> 760  for the compression pass, which is the direction
#   2026-09-01  CLAUDE.md                     760 -> 722  for the placement pass, the compression pass's
#   2026-09-01  docs/ROADMAP.md               503 -> 510  for issues #192-198
#   2026-09-01  docs/ROADMAP.md               510 -> 578  for the issue triage
#   2026-09-01  docs/ROADMAP.md               578 -> 589  for the triage's second batch
#   2026-09-01  gui/CLAUDE.md                1019 -> 1028 for the placement pass
#   2026-09-01  src/rietx/indexing/CLAUDE.md  296 -> 300  for the placement pass
#   2026-09-22  src/rietx/indexing/CLAUDE.md  300 -> 306  for WP-1446
#   2026-09-28  src/rietx/indexing/CLAUDE.md  306 -> 312  for WP-1508
#   2026-09-28  src/rietx/indexing/CLAUDE.md  312 -> 318  for WP-1509
#   2026-09-28  src/rietx/indexing/CLAUDE.md  318 -> 321  for WP-1518
#   2026-09-29  src/rietx/indexing/CLAUDE.md  321 -> 323  for WP-1519
#   2026-10-11  src/rietx/indexing/CLAUDE.md  323 -> 328  for WP-1923
#   2026-10-13  src/rietx/indexing/CLAUDE.md  328 -> 332  for WP-1932
#   2026-10-13  src/rietx/indexing/CLAUDE.md  332 -> 338  for indexing C4 (#933)
#   2026-10-13  src/rietx/indexing/CLAUDE.md  338 -> 340  for indexing C6
#   2026-10-13  src/rietx/indexing/CLAUDE.md  340 -> 361  for C3 (issue #916)
#   2026-11-13  src/rietx/indexing/CLAUDE.md  361 -> 366  for WP-2078's weak-line retry
#   2026-09-01  tests/CLAUDE.md               253 -> 275  for the placement pass
#   2026-09-01  docs/ROADMAP.md               589 -> 597  for the roadmap reorder: landed 573, cap landed + 24
#   2026-09-02  docs/ROADMAP.md               597 -> 621  for the magnetic scattering track (1326-1329, out of
#                                                          the v2 fence): a section and four rows, landed 597, cap landed + 24
#   2026-09-02  CLAUDE.md                     722 -> 723  for WP-1131's two rules and the handover-trigger note
#                                                          (PRs #227, #228), which landed at 723 with no bump; repaired in #229
#   2026-09-02  CLAUDE.md                     723 -> 732  for WP-1330's skill bullet: the three destinations
#                                                          and the shape rule, landed at the cap
#   2026-09-16  gui/CLAUDE.md                1028 -> 1036 for WP-1425's one rule: the watch page's
#                                                          port of lib/resize.ts, pinned by a text-compared
#                                                          case table, and the dist digest that hashes tests
#   2026-11-09  gui/CLAUDE.md                1061 -> 1068 for WP-2133: the File menu's three rules, each a seam
#                                                          a later verb must keep. Approved by the maintainer
#                                                          2026-11-09; landed 1068, no headroom
#   2026-11-10  gui/CLAUDE.md                1068 -> 663  for WP-2134, the consolidation pass: standing rules
#                                                          only, grouped by the file they govern; each old
#                                                          paragraph moved verbatim to its WP file. Landed
#                                                          662 with #1490 #1498 #1502 #1514 folded, +1 headroom
#   2026-11-11  gui/CLAUDE.md                 663 -> 667  for WP-2215: the rebuild's second page, its
#                                                          second build pass and its two seams; landed at the cap
#   2026-09-03  docs/ROADMAP.md               621 -> 645  for the 2026-09-03 issue triage (1332-1341): ten rows
#                                                          across three existing sections and one new one, landed 641
#   2026-09-08  docs/ROADMAP.md               645 -> 648  for WP-1343 (issue #277, the magnetic
#                                                          scattering track's fifth rung): one row, and its
#                                                          section's paragraph one line longer; landed 647
#   2026-09-13  docs/ROADMAP.md               648 -> 672  for the live-watcher track (1401-1406): six
#                                                          rows in one new section, its paragraph cut to the
#                                                          rungs' order and the one surface decision, the rest
#                                                          left in the WP files; landed 670
#   2026-09-13  docs/ROADMAP.md               676 -> 682  for WP-1407: one row in one new Unscheduled
#                                                          group ("The formats a lab still has") plus the
#                                                          two-line blurb every group in that section
#                                                          carries; landed 678, +4 headroom so the next
#                                                          few index rows do not each need a cap commit
#   2026-09-14  docs/ROADMAP.md               682 -> 688  for WP-1409: one index row, the +4 headroom of
#                                                          2026-09-13 having been spent by 1408's row and
#                                                          the v1.4 ship; landed 683
#   2026-09-14  docs/ROADMAP.md               688 -> 694  for WP-1411 and the survey it filed, 1412:
#                                                          two index rows, and the Current focus sentence
#                                                          naming them paid for by two cuts in the same
#                                                          section; landed 690, +4 headroom again
#   2026-09-15  docs/ROADMAP.md               694 -> 707  for the 2026-09-15 issue triage (1413-1420):
#                                                          eight index rows across five existing sections,
#                                                          one sentence per section naming them, the
#                                                          magnetic track's landed layer, and #258 on the
#                                                          fence; the Current focus paragraph was cut to
#                                                          pay for its own sentence; landed 706, +1 headroom
#   2026-09-16  docs/ROADMAP.md               712 -> 717  for WP-1432, filed by the review of issues #286
#                                                          and #293: one index row and one sentence naming
#                                                          it in § What fires, and what stays silent; landed
#                                                          713, +4 headroom so the next few index rows do
#                                                          not each need a cap commit
#   2026-09-16  docs/ROADMAP.md               717 -> 719  for WP-1434 and WP-1435, the two halves of WP-1310
#                                                          it measured into their own shape: two index rows,
#                                                          nothing else. The sentence naming them in § What
#                                                          fires replaced one 1310 already had, so the
#                                                          narrative paid for itself; landed 719, no headroom
#   2026-09-17  docs/ROADMAP.md               719 -> 722  for WP-1436 and WP-1437, opened by the notation
#                                                          audit a LinkedIn comment started: two index rows
#                                                          under § The repo's own process, no narrative at
#                                                          all, since both WP files carry their own. Landed
#                                                          720, +2 headroom
#   2026-09-18  docs/ROADMAP.md               722 -> 748  for WP-1440, opening § v1.5 over 26 rows that
#                                                          were already in the file. The whole move is
#                                                          structure: one ###, five ####, five table
#                                                          headers, one new row for 1440 itself. Every
#                                                          line of new narrative was paid for by a cut in
#                                                          § Unscheduled, whose prose described the rows
#                                                          that left. Landed 745, +3 headroom
#   2026-09-18  docs/ROADMAP.md               762 -> 784  for the v1.6 open over seven rows already in
#                                                          the file. Structure again — one ###, one table
#                                                          header — plus the two paragraphs that are the
#                                                          open's own rulings: the PR order, and that
#                                                          neutron TOF stays fenced. Both govern work
#                                                          arriving from outside, so neither can live in
#                                                          a WP file the contributor does not read.
#                                                          Paid for in Current focus and § Unscheduled.
#                                                          Landed 778, +6 headroom
#   2026-09-18  CLAUDE.md                     929 -> 938  for WP-1434: the bound test's new question,
#                                                          which no consumer of BOUND_HIT or at_bound
#                                                          can re-derive from the code it reads.
#                                                          Landed 937, +1 headroom
#   2026-09-18  CLAUDE.md                     938 -> 954  for WP-1435: a hold the caller declares,
#                                                          owed to every session that writes a plan
#                                                          or a set_vary call site. Row written
#                                                          2026-09-19, the session having left it
#   2026-09-19  CLAUDE.md                     954 -> 963  for WP-1432: a coordinate DOF is relative,
#                                                          so a rebuild must reproduce the
#                                                          coordinate. Landed 962, +1 headroom
#   2026-09-19  CLAUDE.md                     963 -> 973  for WP-1342: a freeze resting on flatness
#                                                          asks which column moves an entry, never
#                                                          what it is called. Folded into the
#                                                          moving_paths bullet rather than added
#                                                          beside it, being that rule one rank down,
#                                                          and owed to every future freeze: four
#                                                          consumers now read it and a fifth would
#                                                          repeat the defect. Landed 972, +1 headroom
#   2026-09-21  CLAUDE.md                     973 -> 978  for /issue-review: how an issue reaches the
#                                                          roadmap, beside the contributor paragraph.
#                                                          Landed 977, +1 headroom (row added
#                                                          2026-10-14 from the SIZE_CAPS comment)
#   2026-10-14  CLAUDE.md                     978 -> 983  for WP-1966: the package runs in a browser
#                                                          tab, and three rules keep it running
#                                                          there, where no CI job looks. Landed 982,
#                                                          +1 headroom
#   2026-10-19  CLAUDE.md                     983 -> 993  for WP-2001: a new decision answers by
#                                                          its kind (DESIGN.md Rule 1), and every
#                                                          heuristic has a row in rietx._audit.
#                                                          Landed 992, +1 headroom
#   2026-10-24  CLAUDE.md                     993 -> 994  for #1103: the absent-phase clause rewrapped at
#                                                          100 columns, one line longer (Yue's round 2)
#   2026-10-31  CLAUDE.md                     994 -> 995  for WP-2010: the answer-by-kind bullet says a ranking
#                                                          picks only in Rule 1's two cases, one line longer
#   2026-09-27  docs/ROADMAP.md               880 -> 571  for WP-1507: the WP tables left for the
#                                                          generated docs/wp/README.md; prose only now
#   2026-09-28  docs/ROADMAP.md               571 -> 579  for the structure track (1510-1517): one new
#                                                          Unscheduled group and its blurb, the fence
#                                                          paragraph saying what left it; landed 578
#   2026-09-30  docs/ROADMAP.md               579 -> 588  for v1.8 and v1.9: two table rows, two headings
#                                                          and blurbs; landed 588
#   2026-10-14  docs/ROADMAP.md               588 -> 589  for v1.10 (WP-1961): one table row, the cut's
#                                                          Current focus already two lines; landed 589
#   2026-10-18  docs/ROADMAP.md               589 -> 614  for the generality milestone (WP-2001): one table
#                                                          row, a section with three tracks, one Current focus
#                                                          line; landed 614, no headroom
#   2026-11-04  docs/ROADMAP.md               614 -> 618  for the parametric milestone (WP-1964): one table
#                                                          row, one section of one paragraph, one Current focus
#                                                          line; landed 618, no headroom
#   2026-11-08  docs/ROADMAP.md               618 -> 623  for the gui-overhaul milestone (WP-2123): one table
#                                                          row, one section of one paragraph; landed 623, no
#                                                          headroom
#   2026-11-16  docs/ROADMAP.md               623 -> 628  for the series milestone (WP-2081): one table
#                                                          row, one section of one paragraph, one Current focus
#                                                          clause; landed 628, no headroom
#   2026-10-06  src/rietx/io/CLAUDE.md        501 -> 561  for the time-of-flight readers and axis (issue
#                                                          #193): the flight-time axis row, and the two
#                                                          new reader kinds (a calibration reader and the
#                                                          opt-in legacy layer); landed 560
#   2026-10-30  src/rietx/io/CLAUDE.md        561 -> 563  for the total-scattering refusal (issue #1240):
#                                                          its per-format row; landed 562
#   2026-10-31  src/rietx/io/CLAUDE.md        563 -> 565  for Yue's review of #1241: § Refusals' fourth
#                                                          case (a name-only refusal) and the table
#                                                          row's no-fixture sentence; landed 565
#   2026-11-03  src/rietx/io/CLAUDE.md        565 -> 571  for the finite-row drop (WP-2079, #1187): its
#                                                          reader-repair row and one rule for every
#                                                          reader's pre-drop decisions; landed 571
#   2026-11-12  src/rietx/io/CLAUDE.md        571 -> 572  for the σ ≤ 0 rule (WP-1952, WP-2002 B5): one
#                                                          reader-repair row; landed 572
#   2026-11-16  src/rietx/io/CLAUDE.md        572 -> 575  for the container member-read rule (issue #1593):
#                                                          the exceptions `zipfile` raises that are not a
#                                                          ValueError; landed 575, no headroom
SIZE_CAPS: dict[str, int | None] = {
    # 739 -> 755 (WP-1102): two standing rules for the component seam — that an
    # additive non-Bragg term is a union *member* and not a new field, and that
    # a renamed dot-path is migrated on the document text. Neither is narrative
    # that could be demoted to a WP file: both govern work outside the WP that
    # measured them, which is protocol rule 4's test. Raised rather than shaved,
    # per the failure message's own instruction not to delete facts to fit.
    # 755 -> 766 (WP-1402): two standing rules for the live view — that it is
    # numbers a viewer draws rather than a page the fit builds, and that a page
    # quoted inside python is syntax-checked with `node --check`. Both govern
    # work outside the WP that measured them: the first any future writer of a
    # live view, the second `compare_app.py` as much as `watch.py`, where a
    # stray escape cost a whole page load with every python test green. Raised
    # rather than shaved, per the failure message's own instruction. Landed at
    # 765; the +1 is headroom, per this file's docstring.
    # 766 -> 793 (WP-1403): two standing rules for automatic run recording —
    # that every fit records itself and telemetry never breaks a fit, and that
    # retention deletes by age and size rather than by count.  The first is the
    # larger clause in the file and it earns the room: it governs anyone
    # touching `fit`'s control flow, and its who-asked failure boundary reads as
    # a flat contradiction of `history/events.py`'s stated rule until both
    # halves are written down, which is exactly the reconciliation a later
    # session would otherwise make in the wrong direction.  The second governs
    # the only code in the package that can destroy a user's data.  Neither is
    # demotable narrative: both are protocol rule 4's test, governing work
    # outside the WP that measured them.  Raised rather than shaved, per the
    # failure message's own instruction.  Landed at 795 after the review pass
    # added the fourth clause of the first rule — that an internal trial the
    # package discards passes ``telemetry=False`` — which is the rule one
    # report build writing four run directories cost; the headroom is +2.
    # 797 -> 811 (WP-1405): one standing rule for the cross-process stop, and
    # two lines on the `node --check` clause.  It governs work outside its own
    # WP three ways, which is protocol rule 4's test.  WP-1404 is *queued* and
    # its stage-boundary configuration would silently make the cancel probe fire
    # once a stage unless the evaluation-boundary rule is written where that
    # session will read it.  `_abandon_on_cancel`'s docstring promised an
    # ordinary fit paid nothing and no longer can, so the withdrawal belongs
    # where someone reading `fit`'s control flow meets it.  And "who asked is a
    # fact about the record, never about the exception" is the refusal a later
    # session would otherwise undo by adding a field to `RefinementCancelled`,
    # which looks obviously useful until you see that the fit cannot tell.  The
    # layout half is the second thing `node --check` cannot see, beside the
    # first: it belongs on that clause, not in a clause of its own.  Raised
    # rather than shaved, per the failure message's own instruction.  Landed at
    # 809; the headroom is +2.
    # 811 -> 823 (WP-1422): one standing rule for the WP claim, the peer of the
    # one-session-per-tree clause it sits beside and bumped for the same reason
    # (2026-08-27, 882 -> 890).  It governs every session rather than the WP
    # that measured it, which is protocol rule 4's test, and three of its
    # clauses are ones a later session would otherwise undo: that the answer is
    # *derived* and the store only sharpens it, so nobody adds a ritual claim
    # step; that a claim dies with its worktree, so nobody writes an expiry
    # policy; and that this is the workflow's one refusal, so nobody softens it
    # to a report on the general principle that the rest of the scan reports.
    # Landed at 821; the headroom is +2.
    # 823 -> 833 (WP-1422, same session): the contributor half, which is a
    # different mechanism rather than more of the same one and cannot fold into
    # the clause above.  A local claim and an `origin` branch are both blind to
    # a fork, so the rule that a contributor is reached through the issues a WP
    # cites belongs where a session meets it — and with it the two clauses that
    # stop it being misused: an issue link is evidence and never proof, so
    # nothing refuses on it, and it needs the network, so it stays out of the
    # SessionStart hook that has to survive being offline.  Landed at 831; the
    # headroom is +2.
    # 833 -> 836 (WP-1118): the WP-1076 clause gains its sibling — a message
    # that names its discriminator makes the same claim a declared field
    # does, so the evidence is checked to separate before it is quoted.  It
    # governs every diagnostic that argues from a computed quantity, not
    # only the one that was measured wrong.  Raised rather than shaved.
    # 836 -> 837 (WP-1430, at the merge): the `node --check` clause became the
    # rule that a javascript page is a file, +2 on a branch cut when the cap
    # was 833 and landing at exactly 833.  Two parents' additions do not sum
    # (tests/CLAUDE.md § Quoting numbers), so the merged tree is one over and
    # the +1 is arithmetic rather than new content.
    # 837 -> 841 (WP-1424): "no file check sees layout" gains its second class.
    # A cut is not a variant of the invisible sheet: that one was a rule
    # outranking another, and this is a measurement being right about the
    # wrong box.  It carries the instrument with it, because `scrollWidth` is
    # the obvious probe and is blind here, and a reader who reaches for it
    # measures zero and believes the page.  Raised rather than shaved.
    # 841 -> 853 (WP-1429): one standing rule for the colour values the three
    # browser surfaces share, which governs `watch/`, `compare_app.py` and
    # `gui/` at once and so belongs to none of their rulebooks. Landed at 852.
    # 853 -> 866 (WP-1427): one standing rule for a polled view — that a pane
    # names its own cap on the route it reads, and that a row carrying a clock
    # can never be told it has not changed. Both govern work outside the WP
    # that measured them: the first any future viewer pane, the second any
    # route that wants an `ETag` or a comparison, the GUI's included. The
    # numbers that *dismissed* a candidate stayed in the WP file, per rule 4.
    # 866 -> 871 (WP-1428): the watcher's "one verb" clause was false once it
    # had two, and the second one's rule is that it opens a *copy* — there
    # being no read-only way to open a project at all. Beside it, the one
    # authority for which project a run sits in: two live layouts, three
    # readers that had open-coded one each, and a GUI command that was `None`
    # for every run a project records. The torn-copy measurement that sized
    # the risk stayed in the WP file, per rule 4.
    # 871 -> 882 (WP-1309, merged beside 1428 rather than after it): two more
    # standing rules, neither of them about measured backgrounds. An absorption
    # screen anchors its targets at `phases.`, because a parameter of the block
    # it screens against is *in* the span and scores R² = 1.00 about itself,
    # which governs any future member of either block. And a parameter family
    # has a second consumer that no pytest sees, the GUI's per-family print
    # format, which governs every parameter anyone adds. Both branches raised
    # this cap from 866 at once, so the number here is the *merged* file's size
    # plus headroom rather than either branch's arithmetic — which is the same
    # rule `tests/CLAUDE.md` states for test counts across a merge.
    # 882 -> 883 (WP-1438): the per-stage charge clause gains its *answer*.
    # WP-1413 measured the number and left the cadence to the maintainer, so
    # the clause named a cost with no decision beside it; the lines added say
    # the decision, why a ratio is the wrong test on a sub-second fit, and what
    # a throttle would be if the number ever moved. The other five answers this
    # WP landed reach no rule outside their own subtree. Measured on the merged
    # file, per the paragraph above: this branch and 1309's both raised the cap
    # from 871 and the two sets of lines do not sum.
    # 883 -> 906 (WP-1438, the maintainer's second round on the same track):
    # three clauses that govern anything added after them rather than
    # recording what this WP did. A pane stacking when it cannot meet its
    # floor beside its neighbour, with the breakpoint living once because
    # spelled twice it is two layouts disagreeing; the theme's writer widened
    # from the GUI alone to every page that shows it, since a page the GUI's
    # user never opens could read the choice and not make it; and a tick's
    # Miller index built where the positions are, which governs any second
    # fact anyone pairs with a tick. The other three answers — the empty cell
    # saying why it is empty, the boot's request waterfall, the header's
    # unbreakable line — are findings and stayed in the WP file.
    # 906 -> 907 on the merge (WP-1438 + 1309): both branches raised this
    # cap and the two sets of lines do not sum — 1309's σ-is-a-function-of-the-
    # declared-scale clause landed while 1438's three were open. Per this
    # file's own rule, the number is the *merged* file's size.
    # 907 -> 914 (WP-1436): one standing rule for the symbol sinθ/λ carries,
    # which is `s` in maths and `stol` in python.  It governs work well outside
    # its own WP, which is protocol rule 4's test: five queued magnetic WPs
    # (1326-1329, 1418) will write `k` for the propagation vector inside the
    # very subpackage where it used to mean this, and a later session reading
    # `scattering.py` beside the DABAX file it parses would otherwise restore
    # the file's spelling as the more authoritative one.  The split itself is
    # the part a reader cannot re-derive: `s` is unavailable as an identifier
    # because `structure_factor.d_f2_d_uaniso` already binds it, so the two
    # halves look arbitrary until the reason is written down.  Raised rather
    # than shaved, per the failure message's own instruction.  Landed at 913;
    # the headroom is +1.
    # 914 -> 923 (WP-1441): one standing rule about the pattern boundary, for
    # the shape issue #376 turned out to be.  `RefinementState` names eight
    # facts and the chain had a channel for six; the two it had none for are
    # the two that live on the `Refinement` rather than in the models, and
    # neither failed a test, because an absent channel raises nothing.  The
    # clause governs the ninth fact rather than recording the two: it says
    # where to look (not in the models → no channel), and it says why the two
    # halves are spelled differently, which is the part a reader cannot
    # re-derive — a tie is a verb call against a live table, so it is
    # re-declared per pattern, while a variable's value is a number and is
    # carried.  The measurements (the iteration counts, the Rwp the plan
    # reaches) stayed in the WP file.
    # 923 -> 929 (the magnetic index split, 2026-09-18): one clause saying a
    # task shape's entry points render to a generated `api-<shape>.md` rather
    # than into the everyday `api.md`.  The existing sentence beside it covered
    # the *authored* half of a shape's documentation and was silent on the
    # generated half, which is the half a contributor adding a verb touches, so
    # a reader following CLAUDE.md alone would put a magnetic verb where every
    # session that will never call it pays for it.  It governs every technique
    # after magnetic (TOF, texture, PDF), which is protocol rule 4's test, and
    # the measurement behind it is the reader's context rather than a byte
    # count.  Landed 925, +4 headroom.
    # 929 -> 938 (WP-1434, 2026-09-18): the bound test asks whether the limit
    # carried load, never whether the value is near one, and it is a
    # conjunction because each half covers what the other cannot.  It governs
    # every consumer of `BOUND_HIT` and `at_bound` and every future bound, so
    # it cannot go down a rank into the WP: a session reading the flag has no
    # way to re-derive the change from a `False` it disagrees with.  The
    # thresholds, their measured windows and the two rejected fixes stayed in
    # the WP and in the two constants' own docstrings.  Landed 937, +1
    # headroom.
    # 938 -> 954 (WP-1435): a caller's hold, and the reason it had to be a
    # mechanism rather than a message — `vary=False` does not survive a plan,
    # so every session that writes a plan, a calibration or a `set_vary` call
    # site needs the rule, not just the one that built it. It also states the
    # two things that bite a caller who does not know it exists: `set_vary`
    # can refuse now, and `_user_holds` is not WP-1301's `_held`.
    # 954 -> 963 (WP-1432): a coordinate DOF is relative, and the invariant
    # that keeps it honest is that a rebuild reproduces the coordinate. It
    # belongs beside the DOF bullet it qualifies rather than a rank down,
    # because the two facts a stranger needs are about *other* code: which
    # entries are anchored is data built where the anchor is, so a new DOF
    # family inherits nothing by spelling its paths the same way; and the tie
    # register's consumers each call the rebase, so a third one written
    # without the rule carries the defect `replay` carried alone. The
    # measurement, the two controls and the rejected fixes stayed in the WP.
    # 973 -> 978 (/issue-review, 2026-09-21): one paragraph saying how an
    # issue reaches the roadmap, beside the contributor paragraph whose
    # PR -> issue -> WP chain it completes from the issue's end. A standing
    # rule for anyone who files or folds a WP: the `#N` citation is the whole
    # triage record, read by the command's table and by wp_claim.py alike.
    # Landed 977, +1 headroom.
    # 978 -> 983 (WP-1966, 2026-10-14): the browser bullet, the three rules
    # that keep rietx running under wasm32 Pyodide, where no CI job looks.
    # Landed 982, +1 headroom.
    "CLAUDE.md": 995,
    # 672 -> 676 (WP-1102): the Current focus rewrite at 1102's close names the
    # milestone's one break and what makes 1103 the seam's proving case.
    # 676 -> 682 (WP-1407): a new Unscheduled group, "The formats a lab still
    # has".  Its two-line blurb is the one part that cannot be demoted to the WP
    # file: every group in this section carries one, so a group without it does
    # not match the document.  Raised for the blurb only; the WP's own findings
    # stayed in the WP file.  Landed at 678: the +4 is headroom, per this file's
    # docstring ("measured size plus headroom"), because an index row is the one
    # line a new WP cannot demote and a zero-headroom cap makes the next row a
    # cap commit of its own.
    # 682 -> 688 (WP-1409): that headroom is spent, on 1408's row and the v1.4
    # ship pass.  One index row again, and the Current focus paragraph it
    # replaces is shorter than the one it names.  Landed at 683.
    # 688 -> 694 (WP-1411): two index rows, because the WP filed a second one
    # (1412, the theme survey) on finding furo was never compared.  A row is the
    # one line a WP cannot demote.  The two lines of Current focus that name
    # them were paid for inside that section, under a word cap the additions had
    # already broken: the v1.4 row's own "seventeen acceptance rows" and a
    # clause restating that no milestone is open.  Landed at 690.
    # 694 -> 707 (the 2026-09-15 triage): eight rows for 1413-1420, landed 706.
    # 707 -> 710: a merge race, not new content.  The triage branch and
    # WP-1404's branch were both measured against 694 and merged within
    # seventeen seconds of each other, so each cap was right and their sum was
    # not: 706 plus 1404's rewritten Current focus paragraph is 708.  Nothing
    # here is demotable — eight index rows, and the focus paragraph that names
    # the one open item of the watcher track.  The same race gave both branches
    # the number 1413; the triage's is renumbered 1421.  The headroom is +2.
    # 710 -> 712 (WP-1118): the same race again, and the headroom above was
    # spent by the branch that won it.  The watch-unroll merge filled 710
    # exactly with the 1424-1431 rows and a rewritten focus paragraph, while
    # this branch was measured against the older number; the one line here is
    # Current focus naming #101 as closed, which is what a successor reads to
    # know the writers are all that is left of 1118.  Nothing is demotable, so
    # the cap moves rather than the fact.  Landed at 711, headroom +1.
    # 719 -> 722 (WP-1438 over 1309's rows): one index row for the WP
    # that answered the six questions the watcher track left.  Current focus
    # paid for itself — the list of open questions became the list of answers
    # in the same eight lines — so this branch's whole move is the row, and
    # the number is the merged file's.
    # 722 -> 748 (WP-1440): § v1.5 opened over 26 rows the file already
    # carried, so the move is structure and not content — one `###`, five
    # `####`, five table headers and 1440's own row come to exactly the 23
    # lines the file grew by.  The diary's standing rule is that a cap grows
    # with the row count and with nothing else, a row being no narrative; the
    # narrative this branch added is paid for in § Unscheduled, where the
    # prose describing the departed rows was cut to match.  Landed 745, +3
    # headroom for what the notes audit may still have to cut.
    # 748 -> 762 (WP-1441): § v1.5.x, the road for work landing while no
    # milestone is open.  One `###`, a five-line blurb, a table header and one
    # row, against the diary's standing rule that a cap grows with the row
    # count: the row moved out of § Unscheduled, so the growth is the section
    # itself.  It is structure that outlives this WP — every WP landing before
    # v1.6 opens files here — and the blurb is the part that cannot be demoted,
    # since it says where the notes are staged and what the 1.0.x road's ending
    # was.  Paid for in Current focus, where v1.5's summary was cut to the
    # record that already carries it (496 commits, the cost of opening late).
    # Landed 760, +2 headroom.
    # 762 -> 784 (the v1.6 open, 2026-09-18): § v1.6 over the seven magnetic
    # rows § Unscheduled already carried, so the structure — one `###`, one
    # table header — is the diary's standing rule and costs two lines.  The
    # rest is two paragraphs of ruling made at the open: the PR order inside
    # the milestone, and that neutron TOF stays at the v2+ fence although a
    # contributor's chain carries it merged into the magnetic one.  Neither
    # demotes to a WP file, because the reader they are for is building
    # against this index from outside the repository and reads no WP file
    # until a PR is cut.  Paid for twice — Current focus lost a closed WP's
    # narrative and the triage fold list, § Unscheduled lost the blurb
    # describing the rows that left.  Landed 778, +6 headroom.
    # 784 -> 816 (/issue-review, 2026-09-21): two rows (1443, 1444), the two
    # blurb sentences the rows need, one paragraph placing #374 in its PR
    # under § v1.5.x (no open WP owns it), #362 on the TOF fence, and two
    # v2+ bullets — Estimation (#355) and Navigation (#349) — each naming the
    # gate that would reopen it.  Every finding stays in the WP files and on
    # the threads.  Landed 813, +3 headroom.
    # 818 -> 828 (the priority column, 2026-09-23): one paragraph under
    # § Work packages saying what the `Priority` column is and where its
    # authority lives (the WP file's line, TEMPLATE.md's rubric).  The
    # column itself costs no lines: eleven headers widened and sixty rows
    # given a `—` cell, on the open sections only.  Landed 827, +1 headroom;
    # the 2026-09-23 backfill rated every ⬜ row and landed at 827 again.
    # 828 -> 831 (/issue-review, 2026-09-23): three rows under § The repo's
    # own process, 1450-1452, for issues #417, #419 and #426.  No prose:
    # every finding and fold stays in the WP files.  Landed 830, +1 headroom.
    # 831 -> 835 (2026-09-24): four rows, 1453-1456, filed by the review of an
    # agent session on a private in-situ series, across three existing
    # sections; a fifth finding was folded into 1420's Inherited instead.  No
    # prose: the evidence stays in the WP files.  Landed 834, +1 headroom.
    # 835 -> 840 (/issue-review, 2026-09-24): three rows, 1457-1459, under
    # two existing sections, for issues #441, #436 and #440.  No prose beyond
    # one sentence on #374's second instance and the #193 decision with #442
    # beside it in § v2+: the evidence stays in the WP files.  Landed 839,
    # +1 headroom.
    # 840 -> 846 (2026-09-25): two rows, 1463 and 1464, filed by the review of
    # a second agent session on the same private series, under two existing
    # sections, and one sentence on #374's third instance.  Four more findings
    # went into existing WPs' Inherited.  Landed 845, +1 headroom.
    # 846 -> 851 (/issue-review, 2026-09-25): one row, 1465, under § What
    # fires, and what stays silent, for issue #451, and four lines in § v1.6
    # recording the order #286 asked for (1326, 1328, 1343, 1329).  The
    # evidence stays in the WP files.  Landed 850, +1 headroom.
    # 851 -> 852 (2026-09-25): one row, 1467, under § What fires, and what
    # stays silent, from a review of the same private series' Stephens runs.
    # No prose: the evidence stays in the WP file.  Landed 851, +1 headroom.
    # 852 -> 854 (WP-1466, 2026-09-26): one row, 1468, under § Render what the
    # fit already knows, the further work 1466's automatic polyhedra leave, at
    # the maintainer's request.  No prose: the evidence stays in the WP file.
    # Landed 853, +1 headroom.
    # 854 -> 856 (2026-09-27): two rows from two sessions, each within the
    # one line of headroom alone and merged together unchecked: 1469, filed
    # by /issue-review for #475 and #481, and 1470, the structure figure the
    # maintainer asked for, which had also taken 1469 and moved.  No prose:
    # the evidence stays in the WP files.  Landed 855, +1 headroom.
    # 856 -> 878 (2026-09-27): the queued v1.7 block, 1501-1505, filed the
    # day 1470 closed: one milestone row, a section paragraph and five rows.
    # A section carries the paragraph every other queued block has had (v1.3,
    # 1301-1307), so this is the shape and not an exception; the design and
    # the survey stay in the WP files.  Landed 877, +1 headroom.
    # 878 -> 880 (2026-09-27): two rows, 1506 and 1507, under § The repo's
    # own process, for the CI and merge drag the maintainer named.  1507 is
    # the WP that retires this per-row bump.  No prose: the evidence stays in
    # the WP files.  Landed 879, +1 headroom.
    # 880 -> 571 (WP-1507, 2026-09-27): the 34 WP tables left for the
    # generated docs/wp/README.md, and Current focus kept milestone prose,
    # its WP-level paragraphs moved to the v1.6 record.  From here the cap is
    # a budget on prose alone, and the per-row bump above ends.  Landed 570,
    # +1 headroom.
    "docs/ROADMAP.md": 628,
    # 1036 -> 1053 (WP-1429): where the GUI's colour values live, now that
    # they are Python and this workspace's `tokens.css` is generated from
    # them. It governs work outside the WP that measured it — an edit to a
    # token here is a rebuild, and an edit in the wrong file is a test
    # failure nobody can act on without the rule. Landed at 1045.
    # +3 (WP-1442): the node floor the dist build needs.
    # +4 (WP-1470): the scene rules' Python twin, which a session editing
    # structure3d.ts meets only as a red vitest otherwise.
    # +1 (WP-2142): the pointer to gui/STYLE.md, the style guide the maintainer
    # ruled on 2026-11-09, which a session changing how the GUI looks reads.
    # 1061 -> 1068 (WP-2133, approved by the maintainer 2026-11-09): the File
    # menu's three rules, each a seam a later verb must keep (the paths a move
    # repoints, the destination gate, the close mark).  Landed 1068, no headroom.
    # 1068 -> 663 (WP-2134, 2026-11-10): the consolidation pass.  The file
    # keeps standing rules, each naming its WP; every paragraph it carried
    # moved verbatim to that WP's "Moved from gui/CLAUDE.md" section.  A rule
    # added later enters the rulebook with its anchor and leaves its evidence
    # in its WP, per the admission rule above.  Landed 662, +1 headroom.
    # 663 -> 667 (WP-2215, 2026-11-11): the rebuild's second page and its
    # second build pass, the line WP-2214's plan names.  Landed at the cap.
    "gui/CLAUDE.md": 667,   # process.md § The caps diary
    # 275 -> 283 (WP-1426): a third way a guard goes quiet, and the only one of
    # the three that is about the instrument rather than the assertion — a
    # browser's layout-shift entry cannot see inside a plotly div, so a
    # stillness guard over a picture reads 0 while the picture moves. It
    # governs work well outside the WP that measured it: three queued WPs edit
    # that page, and `compare_app.py` and the GUI both draw with plotly too.
    # Landed at 282, headroom +1, per this file's docstring.
    # 283 -> 288 (WP-1438): the mid-suite check was `pgrep -f "[p]ytest"`,
    # and `pgrep -f` was measured exiting 1 against a live `pytest -n 4` that
    # `pgrep python` and `ps` both saw — and behaving differently in two
    # sessions the same day. A check that silently finds nothing returns a
    # false all-clear every time, so the rule names `ps aux | grep` and says
    # why, which is the clause that stops the next reader putting `pgrep`
    # back.
    # 288 -> 296 (WP-1439): one standing rule for reading the CI matrix --
    # that a pass count cannot show a module that never ran, and the total is
    # what does.  It governs work outside the WP that measured it: anyone
    # quoting a count off any platform in this matrix, which is protocol rule
    # 4's test.  Raised rather than shaved, per the failure message's own
    # instruction not to delete facts to fit.  Landed at 295; the +1 is
    # headroom, per this file's docstring.
    # 296 -> 302 (WP-1506): one standing rule, that a handover quotes what its
    # added tests cost because the fast tier grows by its tail.  It governs
    # every WP that adds a test.  § CI's rewrite for the docs job came out even
    # by dropping the free-tier history, which ci.yml's header and WP-1003
    # already hold.  Landed at 301; the +1 is headroom.
    # 302 -> 307 (WP-2077): one standing rule, that a ghostshift runner's
    # suite queues through `serial.py`, so a `ps` line naming it is a waiter.
    # It governs every session that runs the look-first check, and without it
    # a queued waiter reads as a running suite.  Landed at 306; +1 headroom.
    "tests/CLAUDE.md": 307,
    # 300 -> 306 (WP-1446): one standing rule, on the bullet that already owns
    # the question.  A space-group absence and an oversized cell are not
    # separable by the reversed members either, measured rather than reasoned,
    # so the next person to reach for that ranking finds the refutation instead
    # of re-running it.  Raised rather than shaved, per the failure message's
    # own instruction not to delete facts to fit; the numbers stayed in the WP.
    # 306 -> 312 (WP-1508): one standing rule — the dichotomy traversal now has
    # a compiled twin, so a prune, the split or the push order changes in both,
    # and the leaf-by-leaf test is what says one was missed — plus one clause on
    # the profile rule saying where "a unit is box-bound" stops holding.  The
    # profile table stayed in the WP.  Landed at 312, no headroom.
    # 312 -> 318 (WP-1509): one standing rule for whoever next shortens a scan
    # in an engine — keep a superset in the set's order (ties are broken by
    # position) and round it as the whole scan did (a BLAS subset need not), and
    # call it unchanged only after replaying finished units to their digests.
    # The numbers stayed in the WP.  Landed at 318, no headroom.
    # 318 -> 321 (WP-1518): one standing rule on the bullet that already owns
    # reduction's failure modes — a χ² takes its difference and its covariance
    # in one frame, the covariance carried by ``reduce.reduction``'s map.  The
    # corpus counts stayed in the WP.  Landed at 321, no headroom.
    # 321 -> 323 (WP-1519): one clause on the WP-1509 bullet — a stack need
    # not round as each matrix alone, so ``reduce.stacked_pinv_exact`` measures
    # it and the nightly prints both probes — and the replay harness named.
    # The timings stayed in the WP.  Landed at 323, no headroom.
    # 328 -> 332 (WP-1932): one standing rule on comparing two reduced cells —
    # across the reduction's boundaries, through the three functions, never a
    # χ² of one's own on two reduced vectors.  The counts stayed in the WP.
    # Landed at 332, no headroom.
    # 332 -> 340 (indexing C4, C6): the inlier retry and the width-set window.
    # 340 -> 361 (C3, issue #916): the reversed questions moved to a
    # candidate-independent line screen at the resolution, so three clauses
    # changed where they stood — the pipeline's whole-profile rule, the
    # search-window section (a shift is estimated, never a window) and the
    # ``predicted_but_absent`` bullet (caps; the superset check refutes).
    # The measurements stayed in #941's Acceptance table.  Landed at 361, no headroom.
    "src/rietx/indexing/CLAUDE.md": 366,
    # 300 -> 350 (WP-1407): four per-format rows, and three standing rules the
    # Philips √ encoding taught — that a format may encode its counts rather
    # than store them, that the *permissive* description can be the defective
    # one so a description is checked against a file before it is believed, and
    # that a refusal claims only what its evidence allows (three tiers, with a
    # claims-nothing entry sitting below every reader). None is narrative that
    # could be demoted: each governs the next format anyone adds, which is
    # protocol rule 4's test. The WP's own measurements stayed in
    # tests/data/README.md, and the blocks were cut by a third before the cap
    # was touched — per this test's own instruction not to delete facts to fit.
    #
    # 2026-09-13, 350 -> 368 for WP-1118's model-format registry. Three rules,
    # and each governs the next project reader rather than describing this one:
    # what the registry's unit is (so a reader carrying no model is placed
    # before it is written, which is the question read_gsas_prm raised and
    # nothing answered); that the answer is the format's own model rather than a
    # union with blanks; and that where a format reports its repairs is declared
    # and pinned against the signature, a wrong value being silent rather than
    # loud. The section's existing two rules were not cut to fit.
    #
    # 2026-09-15, 368 -> 383 for WP-1118's column rewrite of `read_gsas_prm`.
    # Two rules, each governing the next project reader rather than this one.
    # That staying outside the registry is about *dispatch* and never about
    # parsing is the clause a session adding a second file kind of a format
    # already read — a GSAS-II `.gpx` beside an `.instprm`, Jana's `.m50`/`.m40`
    # trio (WP-1314) — would otherwise have to rediscover, and the way it is
    # rediscovered is a second parser for one record, which is what this WP
    # spent a session undoing. That a refusal's reason can expire is the check
    # nobody runs: a parser's *reads* are tested and its refusals are prose, so
    # "no file establishes this" sat in the doublet refusal after the file
    # establishing it had been committed. Both are protocol rule 4's test.
    # Raised rather than shaved, per the failure message's own instruction.
    # Landed at 381; the headroom is +2.
    #
    # 2026-09-16, 383 -> 410 for WP-1118's GSAS-II `.gpx` reader, the first
    # member of either registry that is **binary and executable**. Three rules,
    # each governing the next reader rather than describing this one: that a
    # reader which runs what it reads resolves an allow-list and refuses a name
    # rather than a record (with the two measurements that shape such a list —
    # a stand-in for the vendor's own classes, and that one archive cannot
    # produce it); that a binary format's sniff cannot be its magic bytes, since
    # a third of a real corpus does not write them; and that a conversion builds
    # every schema object inside one guard, which is the class `read_gsas_prm`'s
    # repair opened and this closes. The section's existing rules were not cut.
    # 410 -> 428 (WP-1118): one standing rule for the next project reader —
    # that a format stating its operators has already chosen its setting, so
    # the choice is an equality checked rather than a convention adopted, and
    # a format stating only a symbol reports the assumption at read.  It
    # governs work outside the WP that measured it: `.m50` states operators
    # too (WP-1314).  Raised rather than shaved, per the failure message.
    # 428 -> 465 (WP-1118): a § Project writers, four rules the readers do not
    # need.  It governs work outside the WP that measured them — every later
    # writer this family grows, GSAS-II being next — and one of the four is a
    # class no test in this package can catch, since a Fortran edit descriptor
    # supplies the decimal point a field omits while `float()` here does not,
    # so a round trip stays green about a file that says something else to the
    # program it is for.  Raised rather than shaved, per the failure message.
    # Landed at 464, then 472 after the review pass found the budget rule
    # stated too simply: how much of a field is spendable is the *reader's*
    # question, and a writer that spent all fifteen columns of a `.prm` PRCF
    # field wrote a file this package's own reader refused.  That is the rule
    # the section exists for, so it is corrected in place rather than shaved.
    # The +1 is headroom, per this file's docstring.
    # 473 -> 485 (WP-1118, 2026-09-16): the GSAS-II pair added the one rule a
    # writer cannot derive from the four before it — two programs reading one
    # string opposite ways, so the fact goes in the channel the target reads.
    # 485 -> 498 (WP-1332): two rules for the next pattern reader, each a check
    # it inherits and must not re-implement.  The 2θ range is checked once on
    # read_pattern's hook (past 180° raises, at or below 0° reports), because
    # no per-format axis classifier can see a unit; a constant σ is reported on
    # the same hook.  The two row additions (gsas, xy) cost no line.  Landed at
    # 497; the +1 is headroom.  Raised rather than shaved, per the message.
    # 498 -> 501 (WP-1527): the maintainer's rule of 2026-10-03 carves species
    # out of § Project writers' first rule, since a writer now writes the atom
    # rietx computed rather than refusing a label the reader would take.  It
    # governs every later writer, and the file had no line of headroom.
    # Landed at 501, no headroom.
    # 501 -> 561 (yue-here/rietx issue #193, the time-of-flight readers and
    # axis): a bank makes the axis a second *declared* quantity, so the
    # declare-never-infer rule gains a flight-time row; `instrument_tof.py` is
    # a reader whose product is a calibration and not a pattern; and `legacy/`
    # is a reader accepting a named deviation only when asked.  The long form
    # is in the module docstrings (`io/instrument_tof.py`, `io/formats/gsas.py`,
    # `io/legacy/__init__.py`).  Landed at 560; the +1 is headroom.
    # 561 -> 563 (issue #1240): the `total_scattering` row of § Per format, the
    # table every reader is listed in, so a refusal missing from it would read
    # as a format nobody claims.  The row carries two rules the next refusal
    # needs: that header evidence can sit past the 4 kB window and be matched
    # on a banner rather than by escalating, and that a Windows-written header
    # ends in `\r`, which `$` under `re.M` does not match.  Landed at 562; the
    # +1 is headroom.
    "src/rietx/io/CLAUDE.md": 575,
}
```

### The byte limits, re-pinned by WP-2009 (2026-11-22)

The findings pass moved each rulebook's evidence (incidents, shas, one
dataset's numbers) to the WP or record its pointer names, and the five
budgets it cut were re-pinned at the landed bytes, each ceiling lowered by the
same amount so the gap stays the one WP-2233 measured.  Root `CLAUDE.md`
86 787 -> 77 188 B, `src/rietx/io/` 55 732 -> 49 292 B, `gui/` 45 159 ->
44 892 B (WP-2134 had already done its pass), `src/rietx/indexing/` 27 747 ->
24 935 B, `tests/` 19 733 -> 17 707 B.  Each pass stopped where the next cut
would have been a rule.

### `docs/DESIGN-RULES.md` enters  13 680 B (WP-2307  2026-11-23)

The root `CLAUDE.md` imports this file with an `@` line, so every session and
subagent loads it, and `documents()` now follows such an import, as Claude Code
does: past code, up to five hops, and only to a committed `.md` file. The file holds
DESIGN.md's Why paragraph and its five rules, moved out of a file that loaded
only when a session opened it. The budget is its bytes as WP-2307 landed it;
the ceiling takes `REFERENCE_GAP_BYTES`, since no merge has grown it. The row
needs the file on the tree, so it lands after the file, alone.

### `docs/DESIGN-RULES.md` re-pinned  13 328 B (WP-2370  2026-12-15)

Three passages left the rules, each said a second time in the same file or computed
by `tests/validation_matrix.py`: 13 666 -> 13 328 B. The budget is the landed bytes and
the ceiling falls by the same 352 B, as WP-2009's pass did it.

## What a session's reading costs

Measured 2026-09-30 for `/pr-review`
([#548](https://github.com/yue-here/rietx/pull/548)) and carried to the WP
commands the same day. The rules are `/pr-review` step 6, `/wp-start` steps 2,
5 and 6b, and `/wp-handover`'s opening note and steps 5, 7 and 8. The numbers behind
them are here.

**The mechanism.** A token that enters the main session is paid for twice.
It is written to the cache once, at the 1-hour TTL (2× base input: $8/MTok on
Opus 5.5). It is then read again by every later request at $0.20/MTok, the
same price on Opus 5.5 and Sonnet 5.5. At a 400K context, a request costs
$0.08 of reads before it does anything. The write outweighs the reads until a
token has been re-read 40 times, so the write dominates a short session's
bill and the reads dominate a long one's. Both scale with what enters the
context.

A subagent's reading is written at the 5-minute TTL (1.25×) and ends with the
agent. The agent starts from its own base context, 38K-104K in #548's runs.

**#548's measurement**: three `/pr-review` runs, with per-request `usage` from
the transcripts, de-duplicated by message id. The script is in #548's body.
Output is excluded, because agent transcripts record it only partially.

| run | requests | cache reads | cache writes | cost (reads + writes) | per PR |
|---|---|---|---|---|---|
| 2026-09-29, 1 Opus agent, 6 PRs, read-only | 165 | 52.3M | 0.51M | $13.01 | $2.17 |
| 2026-09-30, 4 Opus agents in parallel, 6 PRs | 364 | 63.6M | 1.04M | $17.90 | $2.98 |
| 2026-09-29, 10 Sonnet `pr-conformance` agents, 4 PRs | 88 | 6.2M | 0.96M | $3.63 | $0.91 |

The Opus readers cost about half what the same reading costs mid-run in the
main session. Six PRs read in-session would have taken a 306K context to
~710K, past the 500K checkpoint. A reviewed line costs about 130 tokens of
reading (404K over ~3000 lines).

**The cost model**, #548's. Re-run here, it reproduces #548's breakeven table
to the thousand tokens:

```python
OPUS = dict(r=0.20, w5=5.00, w1h=8.00)   # $/MTok: cache read, 5-min write, 1-h write
SONNET = dict(r=0.20, w5=2.50)
M, GROWTH, REPORT = 1e6, 2_400, 3_000    # tokens of reading per request; hand-back report

def n_requests(d):
    return max(3, round(d / GROWTH))

def main_cost(d, c_main, k_after):       # read d tokens in the main session
    n = n_requests(d)
    return (n * (c_main + d / 2) * OPUS["r"] + d * OPUS["w1h"] + d * k_after * OPUS["r"]) / M

def sub_cost(d, c_main, k_after, c0, p, verify_frac=0.085):   # in an agent of base c0
    n = n_requests(d)
    v = max(2, round(verify_frac * n))
    agent = n * (c0 + d / 2) * p["r"] + (c0 + d) * p["w5"]
    main = v * c_main * OPUS["r"] + REPORT * (OPUS["w1h"] + k_after * OPUS["r"])
    return (agent + main) / M

def breakeven(c_main, k_after, c0, p):
    return next((d for d in range(1_000, 600_001, 1_000)
                 if sub_cost(d, c_main, k_after, c0, p) < main_cost(d, c_main, k_after)), None)
```

**Over WP-session shapes.** The table gives the breakeven reading size in
thousands of tokens, by main context and by requests still to come. The first
figure in each cell is an Opus general-purpose agent (70K base), the second a
Sonnet `pr-conformance` agent (38K base).

| main context | 20 later | 50 | 100 | 200 | 400 |
|---|---|---|---|---|---|
| 90K | 49 / 13 | 31 / 10 | 20 / 8 | 12 / 6 | 8 / 5 |
| 150K | 33 / 11 | 24 / 9 | 17 / 7 | 12 / 6 | 8 / 5 |
| 300K | 20 / 9 | 16 / 8 | 14 / 6 | 11 / 5 | 8 / 4 |
| 450K | 16 / 7 | 14 / 6 | 11 / 5 | 9 / 4 | 7 / 4 |

Priced per read, in dollars: main session / Opus agent / Sonnet agent.

- A 60 KB file at session start (90K context, 200 later requests): 1.41 /
  0.82 / 0.44. Carry alone is 1.00 of the main session's 1.41.
- A 150 KB file there: 3.48 / 1.33 / 0.77.
- A 60 KB diff at handover (400K context, 30 later requests): 1.18 / 0.84 /
  0.46.
- A median WP file at session start (16 KB): 0.34 / 0.60 / 0.31.

A WP session differs from a review in two ways.

- **It edits what it reads**, and delegating only pays for text the session
  needs a conclusion from. What it will edit it has to read anyway, so the
  saving there is reading by range.
- **Its bar moves with the requests still to come.** It starts small: the
  measuring session's first request carried 89K, root CLAUDE.md and tool
  schemas included. Most of its requests are then still ahead, so the carry
  term dominates. For an Opus agent the bar is ~20K tokens with 100 requests
  ahead and ~12K with 200. At handover (300-450K context, 20-50 requests
  left) it is 14-20K for an Opus agent and 6-9K for a Sonnet one. So #548's
  ~20K (~50 KB) is the commands' single bar. How many requests a WP session
  makes was not measured then, so the lower figures are left to the table
  rather than stated as a rule. The median is 212 ([measured
  since](#lanes-within-a-wp)).

**Two corollaries used by `/wp-handover`.**

- **A ranged read costs one dependent request**, since a `grep -n` comes
  first. At a 400K context that request is $0.08. The same $0.08 buys ~5.7K
  tokens (~14 KB) of whole-file read at the 1-hour write plus 30 later reads.
  So a file under ~15 KB is read whole.
- **An idle gap past the hour re-writes the whole context.** The measuring
  session sat 3 hours between two user turns, and its next request wrote
  188,925 tokens at 2×, $1.51. That is more than the 45 requests before it
  had spent on reads, $1.28.

**Bytes to tokens.** About 2.5 bytes per token through `Read`, line-number
prefixes included. Measured on the measuring session's own transcript: two command
files of 25.5 KB added ~10.5K tokens, a 10.2 KB python range ~4.1K, and a
4.0 KB file through `cat` ~1.4K. So **1 KB ≈ 400 tokens**, and the ~20K /
~10K bars are ~50 KB / ~25 KB on `wc -c`.

**What there is to read, on 2026-09-30.**

- **WP files**: 295 of them, median 15.7 KB, p90 33 KB. Nine are over 50 KB.
  In five of those the handover log is half the file or more: 1118 is 156 KB
  whole and 42 KB through its newest entry, and 1067 is 113 KB and 32 KB. In
  1130 the log is a fifth, and its head alone is 60 KB, which is why
  `/wp-start` step 2 falls back to reading by section.
- **Modules**: `refine.py` is 377 KB, `model/forward.py` 195 KB,
  `params/vector.py` 144 KB and `sequential.py` 139 KB. Read whole, any one of
  them is 55-150K tokens.
- **Records**: the v1.0 record is 340 KB.

**Measured since.** The WP-shape table above is the model's, with request
counts as parameters, because no WP session's transcript was on the measuring
box. A day later 174 were measured on the maintainer's. A session makes a
median of 212 requests and peaks at a median 374K
([Lanes within a WP](#lanes-within-a-wp)).

## Lanes within a WP

Measured 2026-10-01 over this machine's WP-session transcripts.
`python3 .claude/hooks/session_usage.py baseline` reproduces every number
below. It reads every main transcript of this repository that made a
`WP-NNNN:` commit and at least 20 requests. Re-run later, it reads whatever
transcripts the machine holds then, so its numbers move. Every model is priced at its
family's current generation, so the August sessions on Opus 5 are a
counterfactual bill at Opus 5.5 rates.

A *lane* is a subagent that does one checklist item while the main session
waits. The main session then checks the diff and commits it.

**The sessions.** There are 174, from 20 August to 30 September, with 42,315
requests. Each splits at its WP commits into items, 1,487 in all, roughly one
checklist entry each.

- A session makes a median of 212 requests (p10 75, p90 404). Its context
  peaks at a median 374K.
- The first request grew from 60K (the first ten sessions) to 78K (the last
  ten). Every later request and every agent pays that base again.
- The median item takes 15 requests (p90 65) and adds 18K tokens (p90 92K).
  It starts at 272K. Most of a session's requests run late, at a large
  context.

**The bill** is $3,604. Cache reads are 66%, cache writes and input 19%, and
output 16%. If each request had carried only its session's first context,
reads would have been 25% of what they were. The other 75% is accumulation.

**What fills the context.** `Read` results are 60%. Tool inputs the model
wrote, mostly edits, are 17%. `cat`/`sed`/`awk`/`head` are 11%, grep 5%, diffs
and logs 2%, and test output about 1%. Reading is three-quarters of what a
session carries.

**An agent's start.** An Opus 5.5 agent's first request is 65K (median of 26).
None of it is read from the cache, so consecutive agents share no cached
prefix.

**The replay.** Each item is kept in the main session or sent to a lane.

- A kept item pays its measured growth on top of the main context, as the
  replay has left it.
- A lane starts from 64K, plus the WP file (6.3K), plus the files it edits
  that an earlier item read and it did not, plus *u*. Those carried files come
  to a median of 0 and a p90 of 1K, because an item mostly reads what it
  edits. *u* is the code an earlier item read only to understand the problem,
  which a lane must read again. No transcript shows it, so the table spans
  0-40K.
- A lane makes 3 orientation requests. The main session pays 5 requests at
  its own context to dispatch and check it, then carries 8K of report and
  diff.

With nothing laned, the replay reproduces every request's context.

| policy | items laned | *u* = 0 | *u* = 20K | *u* = 40K |
|---|---|---|---|---|
| lane every item | 1,487 | −20% | −8% | +4% |
| lane when main > 200K | 1,034 | −16% | −9% | −2% |
| lane when main > 150K and item ≥ 20 requests | 403 | −28% | −23% | −19% |
| same, 10 main requests and 20K left per lane | 403 | −21% | −17% | −12% |
| same, one lane in five redone | 403 | −22% | −17% | −11% |

The percentages are of the modelled reads and writes, $2,819. At *u* = 20K
the selective policy saves $650, 18% of the whole bill. Laning every item
turns on *u*, and at 40K it costs more than it saves. The selective policy
holds under every variation tried.

The saving sits in the long sessions. Under the selective policy at *u* =
20K, sessions peaking under 300K save 1%. Those peaking at 300-450K save 17%,
and those above 450K save 31%.

**The crossover.** A lane saves the main context minus its own base, on each
of its requests. Its fixed cost is its base written at the 5-minute rate,
three orientation requests, the main session's five requests, the 8K carried
afterwards and one dispatch prompt. So the item length at which a lane breaks
even falls as the main context grows:

| lane base | main 150K | 200K | 250K | 300K | 400K | 500K |
|---|---|---|---|---|---|---|
| 80K | 50 requests | 31 | 24 | 19 | 15 | 13 |
| 110K | 109 | 51 | 35 | 27 | 19 | 16 |

A laned item also stops adding its growth to the main session, which lowers
these lengths a little for the requests still to come. Sonnet lanes would add
little. Sonnet's cache reads cost the same $0.20, so only writes and output
get cheaper.

**The trial.** The replay assumed three numbers: *u*, the main session's
requests per lane, and what a lane leaves in the main context. It also assumed
that a session can tell a long item before starting it, and that a lane's
work holds up. `/wp-lanes` ran the selective policy in a real WP session, and
`session_usage.py lanes` measures all five. One row per session that ran
lanes, the ten trial sessions first:

| date | session | lanes | kept | re-read (*u*) | main requests per lane | left in main | actual / estimated requests | lanes fixed / redone | saved | of the session |
|---|---|---|---|---|---|---|---|---|---|---|
| 2026-10-01 | ec2ca17f | 2 | 4 | 5K | 6 | 11K | 1.22 | 0 / 0 | +2.77 | +21% |
| 2026-10-02 | 46f97a56 | 5 | 2 | 15K | 8 | 14K | 2.27 | 2 / 0 | +16.73 | +39% |
| 2026-10-02 | c77ba4ec | 1 | 5 | 0K | 11 | 39K | 0.62 | 0 / 0 | +5.17 | +24% |
| 2026-10-03 | 6dc4faa1 | 1 | 2 | 4K | 10 | 18K | 1.67 | 1 / 0 | +1.32 | +12% |
| 2026-10-03 | e6ef1126 | 6 | 3 | 0K | 7 | 15K | 0.83 | 3 / 2 | +17.77 | +31% |
| 2026-10-03 | 0433c291 | 5 | 1 | 0K | 10 | 16K | 1.91 | 2 / 0 | +38.56 | +41% |
| 2026-10-03 | 38257a74 | 1 | 1 | 74K | 27 | 72K | 2.18 | 1 / 0 | +5.17 | +18% |
| 2026-10-04 | d1d1ba33 | 2 | 1 | 3K | 11 | 27K | 1.60 | 2 / 0 | +3.23 | +19% |
| 2026-10-06 | 23ba0bb7 | 1 | 0 | 0K | 5 | 9K | 0.64 | 0 / 0 | +0.10 | +1% |
| 2026-10-07 | f69c397c | 2 | 2 | 0K | 6 | 17K | 1.10 | 1 / 0 | +0.78 | +8% |
| 2026-10-09 | b4bfff73 | 2 | 0 | 0K | 6 | 9K | 1.45 | 0 / 0 | +2.28 | +9% |
| 2026-10-09 | 1df3e4b8 | 3 | 1 | 7K | 17 | 55K | 2.18 | 3 / 0 | +4.83 | +14% |
| 2026-10-10 | 1d554b12 | 1 | 1 | 0K | 2 | 5K | 2.69 | 1 / 0 | +8.61 | +25% |
| 2026-10-10 | c9c0a10d | 3 | 0 | 16K | 5 | 11K | 2.49 | 2 / 0 | +8.38 | +30% |
| 2026-10-10 | 896835e5 | 1 | 1 | 0K | 10 | 24K | 2.03 | 0 / 0 | +3.15 | +22% |
| 2026-10-10 | ed430d40 | 1 | 0 | 5K | 22 | 37K | 0.96 | 1 / 0 | -1.12 | -17% |
| 2026-10-11 | c1c1f2cf | 6 | 0 | 7K | 6 | 12K | 4.42 | 1 / 0 | +52.91 | +41% |
| 2026-10-11 | 16e7289b | 1 | 1 | 12K | 56 | 112K | 4.98 | 1 / 0 | +2.76 | +7% |
| 2026-10-11 | e1c53c36 | 3 | 0 | 11K | 14 | 21K | 3.50 | 2 / 0 | +23.93 | +37% |
| 2026-10-11 | bdba13b6 | 2 | 0 | 4K | 24 | 35K | 1.73 | 2 / 0 | +15.00 | +25% |
| 2026-10-11 | 1b6f1d28 | 3 | 1 | 13K | 8 | 10K | 4.17 | 3 / 0 | +21.28 | +35% |
| 2026-10-12 | 34ea5c63 | 2 | 0 | 22K | 18 | 56K | 3.66 | 1 / 0 | +11.65 | +27% |
| 2026-10-13 | fe19ab09 | 2 | 1 | 0K | 20 | 56K | 2.17 | 1 / 0 | +2.52 | +10% |
| 2026-10-13 | a2f27ce6 | 1 | 1 | 0K | 5 | 7K | 1.88 | 1 / 0 | +2.76 | +21% |
| 2026-10-13 | 1e6e1192 | 1 | 0 | 0K | 26 | 40K | 2.07 | 0 / 0 | +0.43 | +3% |
| 2026-10-14 | 2aa6e19e | 4 | 0 | 4K | 8 | 18K | 2.13 | 0 / 0 | +35.62 | +35% |
| 2026-10-14 | 8f4b0657 | 1 | 1 | 5K | 11 | 16K | 5.80 | 0 / 0 | +8.77 | +20% |
| 2026-10-17 | cb4e52b3 | 6 | 0 | 0K | 5 | 15K | 1.65 | 1 / 0 | +16.33 | +38% |
| 2026-10-19 | e31b95c0 | 1 | 0 | 7K | 16 | 28K | 2.15 | 1 / 0 | +3.71 | +16% |
| 2026-10-19 | dee45bf6 | 2 | 0 | 8K | 12 | 29K | 2.88 | 2 / 0 | +5.95 | +27% |
| 2026-10-19 | 49b424f3 | 7 | 0 | 0K | 8 | 10K | 5.17 | 2 / 0 | +75.77 | +37% |
| 2026-10-19 | 34f7249c | 10 | 0 | 0K | 10 | 15K | 3.54 | 4 / 0 | +78.42 | +39% |
| 2026-10-20 | 9245229d | 1 | 0 | 39K | 5 | 16K | 1.84 | 1 / 0 | +1.78 | +16% |
| 2026-10-20 | 559fe6da | 7 | 0 | 0K | 12 | 20K | 2.77 | 6 / 0 | +29.49 | +37% |
| 2026-10-21 | 34134d52 | 2 | 1 | 0K | 28 | 52K | 3.67 | 2 / 0 | +3.13 | +9% |
| 2026-10-22 | ef260d4e | 4 | 0 | 0K | 11 | 13K | 2.38 | 1 / 0 | +14.92 | +32% |
| 2026-10-22 | c6e9e0e6 | 2 | 0 | 0K | 10 | 19K | 2.67 | 1 / 0 | +3.17 | +15% |
| 2026-10-22 | caaa4f5e | 3 | 0 | 0K | 12 | 30K | 3.58 | 2 / 0 | +15.96 | +25% |
| 2026-10-23 | 0f7afe56 | 6 | 2 | 0K | 0 | 0K | 3.12 | 1 / 0 | +9.73 | +29% |
| 2026-10-23 | 5fdf54e6 | 3 | 5 | 17K | 8 | 17K | 2.60 | 2 / 0 | +20.21 | +35% |
| 2026-10-23 | e7b20750 | 4 | 2 | 0K | 22 | 44K | 2.77 | 4 / 0 | +6.74 | +11% |
| 2026-10-24 | abdc9d50 | 1 | 0 | 0K | 34 | 73K | 4.30 | 1 / 0 | +6.43 | +17% |
| 2026-10-24 | 930575e1 | 1 | 0 | 5K | 8 | 20K | 1.70 | 1 / 0 | +1.69 | +9% |
| 2026-10-24 | ed354112 | 2 | 2 | 8K | 25 | 45K | 2.27 | 2 / 0 | +4.03 | +12% |
| 2026-10-24 | 0014e706 | 2 | 1 | 0K | 17 | 36K | 3.05 | 1 / 0 | -0.48 | -1% |
| 2026-10-24 | de49de8e | 1 | 2 | 0K | 2 | 6K | 0.80 | 1 / 0 | +3.29 | +10% |
| 2026-10-24 | 2e162871 | 4 | 0 | 0K | 5 | 17K | 2.19 | 0 / 0 | +16.05 | +29% |
| 2026-10-25 | 000445b0 | 2 | 0 | 45K | 4 | 8K | 3.48 | 1 / 0 | +12.00 | +28% |
| 2026-10-25 | 21c429f1 | 1 | 0 | 9K | 9 | 27K | 2.68 | 1 / 0 | +3.57 | +10% |
| 2026-10-26 | 5442497d | 1 | 0 | 1K | 17 | 25K | 4.12 | 1 / 0 | +8.03 | +17% |
| 2026-10-28 | 91a42bee | 2 | 2 | 0K | 10 | 19K | 4.31 | 1 / 0 | +15.17 | +26% |
| 2026-10-30 | 43767e25 | 1 | 0 | 0K | 3 | 12K | 1.92 | 0 / 0 | +1.52 | +13% |
| 2026-11-02 | 7d134759 | 3 | 1 | 0K | 12 | 25K | 3.56 | 2 / 0 | +17.19 | +29% |
| 2026-11-05 | 534f4819 | 2 | 0 | 0K | 6 | 22K | 1.05 | 2 / 0 | -0.26 | -2% |
| 2026-11-12 | d64d4e39 | 2 | 0 | 0K | 9 | 19K | 1.44 | 0 / 0 | -0.72 | -3% |
| 2026-11-13 | 3f3ab8ac | 1 | 4 | 0K | 5 | 6K | 1.00 | 1 / 0 | +0.28 | +5% |
| 2026-11-21 | 58fcb0cd | 4 | 0 | 0K | 4 | 7K | 0.75 | 0 / 0 | +2.33 | +14% |
| 2026-12-15 | e62fee0f | 1 | 0 | 0K | 6 | 19K | 2.31 | 0 / 0 | +3.41 | +19% |
| 2026-12-15 | ec4c08dc | 2 | 2 | 0K | 9 | 15K | 2.34 | 1 / 0 | +3.80 | +13% |
| 2026-12-17 | d4c4b3a8 | 1 | 0 | 0K | 27 | 0K | 3.42 | 1 / 0 | +1.30 | +5% |
| 2026-12-20 | 94e7d797 | 2 | 1 | 1K | 12 | 24K | 3.26 | 0 / 0 | +4.17 | +13% |

Session 38257a74 (WP-1523) resumed its one lane by `SendMessage` with a
revised design after the first report. The tool counts that as no redo, and the
lane's 182 requests span both rounds.

Session f69c397c (WP-1907) is entered as kept 2 and fixed 1 where the tool
printed 0 and 0. It kept two items under written `lanes: keep` lines, and it
fixed the second lane's workflow (a model input) by a Python rewrite. The tool
did not count that edit.

Session 16e7289b (WP-1938) is entered as kept 1 where the tool printed 0. It
kept one item, the failing tests, under a written `lanes: keep` line at 111K.
The tool found no lane-shaped item to count it against.

Session 1b6f1d28 (WP-1929) is entered as kept 1 where the tool printed 0. It
kept the BT-1 fixture under a written `lanes: keep` line at 113K. Its third
lane, the moment angle, landed nothing on the branch: it found a real defect
whose fix waits on WP-1953, parked on a branch of its own, and a detection
rule that did not separate its cases. Its 99 requests still count.

Session fe19ab09 (WP-1912) is entered as fixed 1 where the tool printed 0. After
the centroid lane it wired the origin rows into `suggest`'s probe, which the
lane had reported as unresolved. It kept one item, the real-data measurement,
under a written `lanes: keep` line at 288K.

Session 1e6e1192 (WP-1325) is entered as fixed 0 where the tool printed 1. Its
two edits after the measurement lane were to the WP file, recording the lane's
numbers; the lane's script and output were committed as the lane left them.

Session 8f4b0657 (WP-1961) is entered as kept 1 and fixed 0 where the tool
printed 0 and 1. It kept the version bump, estimated at 8 requests. That
decision line survives only in the session's compaction summary, and the tool
does not read one. The ratio column therefore covers the lane alone. The
session's five edits after the lane went to the release notes and the WP file.
The lane's files were committed as the lane left them. The lane ran 232
requests against an estimate of 40. It re-measured 133 figures on two trees.
It then bisected 16 moves over seven snapshots. The estimate foresaw neither.

**The decision: adopted** (2026-10-08,
[WP-1903](../wp/1903-the-lane-trial-decides.md)). The rule is now `/wp-start`
step 6c, with its thresholds unchanged: lane an item once the main context is
over 150K and the item's estimate is 20 requests or more. `/wp-lanes` is
deleted. `/wp-handover` step 3b and `session_usage.py` stay, so every session
that lanes still adds a row above.

The trial cleared the bar WP-1903 proposed. That bar asked for a saving of at
least 10% from the re-run's selective row, at most one lane in five redone,
and review findings on lane code no worse than usual. Nobody confirmed the bar
before the decision, and the quality leg has no measured baseline for
"usual".

- *Rows.* Ten sessions sent 26 items to lanes. Every session came out ahead,
  by a median 20% and $91.60 in total. Two lanes were redone, both in
  e6ef1126.
- *Re-measured.* Seven of the first nine sessions were measured again with the
  script at `2d6e632a`. The two cloud sessions, c77ba4ec and d1d1ba33, kept
  no transcript. Each of the seven came out larger than its row. 46f97a56 and
  23ba0bb7 were measured on 2026-10-07 and the other five on 2026-10-08.
  Those five matched their rows in every column but the saving and its
  share. The script changed after the rows were written, so the rows stay as
  committed. The tenth, f69c397c, landed after the re-measure was planned and
  was not re-measured. The re-measured figures, as saved $ and share of the
  session: ec2ca17f +3.58 (+23%), 46f97a56 +23.08,
  6dc4faa1 +1.88 (+13%), e6ef1126 +21.77 (+34%), 0433c291 +46.34 (+44%),
  38257a74 +7.42 (+22%), 23ba0bb7 +0.41.
- *Re-run.* The trial's medians were *u* 3K, 10 main requests a lane and 16K
  left in main. On 2026-10-08 the replay over one machine's 195 WP sessions
  (2026-08-20 to 2026-10-04) put the selective rule at −20%, −17% and −12% for
  *u* = 3K, 20K and 40K. At *u* = 20K it gave −8% with *mo* doubled and 20K
  left in main, and −11% with one lane in five redone. The other machine's 46
  sessions gave −18%, −15% and −12% on 2026-10-07. The measured inputs move
  the crossover up: at an 80K lane base, an item at 150K now breaks even at
  65 requests, against the table's 50.
- *Threshold.* The saving is flat across nearby thresholds. On the 195
  sessions, at *u* = 20K:

  | policy, on the item's actual requests | items laned | saving | *mo* doubled, 20K left |
  |---|---|---|---|
  | main > 150K, item ≥ 20 | 424 | −16.6% | −8.3% |
  | main > 150K, item ≥ 30 | 276 | −17.5% | −12.0% |
  | main > 150K, item ≥ 40 | 175 | −15.9% | −12.4% |
  | main > 200K, item ≥ 20 | 359 | −15.2% | −7.3% |
  | main > 100K, item ≥ 20 | — | −18.2% | −9.6% |
  | item ≥ its crossover length | 246 | −17.7% | −12.4% |

  The replay reads an item's actual length. A session reads its estimate,
  and the trial's estimates ran short by a median 1.6×. An estimate of 20 is
  therefore an item of about 30, which is the row that holds up best. The
  rule keeps its 20.
- *Quality.* The handover reviews found two correctness bugs in lane code. In
  WP-1534 a phase released mid-stage skipped the new probe, on a second entry
  path the prompt had not named. In WP-1527 the TOPAS writer dropped a
  magnetic site's ion. A WP-1510 lane died on the 600 s stream watchdog during
  a long test run, under a memory rule a lane cannot see. Step 6c's prompt
  now names every code path the change reaches, restates the memory rules
  that bear on the item with the command-length one always among them, and
  asks for a decision line on every item.

Two things stay unmeasured. The *fixed / redone* column closes at the lane's
commit, so a fix the handover review lands later is not in it. It also sees
only the Edit-family tools, so a fix written through Bash reads 0 (f69c397c's
note above). And the review
findings are the only evidence on whether lane code is as good as the main
session's.

## A subagent with a short tool list

Measured 2026-12-21 on the maintainer's Mac. `.claude/agents/worker.md` lists ten tools: Bash,
Read, Edit, Write, Skill, Agent, Monitor, TaskStop, WebSearch and WebFetch. Two ghostshift
runners have since used it (Result, below). `/wp-start` step 6c keeps `general-purpose` for lanes
(maintainer, 2026-12-21). The type's description tells a session not to pick it unasked.

**First-request context**, in tokens. The command-line rows are one run each, from a fresh
`claude -p` session. The desktop row is the median over the 30 days before.

| agent | where | Haiku 5.5 | Opus 5.5 |
|---|---|---|---|
| Bash, Read, Edit, Write | command line | 52.9K | |
| the same and Skill | command line | 62.7K | |
| `worker` without its web tools | command line | 67.9K | 67.8K |
| `worker` | command line | 68.8K | 68.8K |
| `worker` and SendMessage | command line | 70.7K | 70.7K |
| general-purpose without connectors (`disallowedTools: mcp__*`) | command line | 79.4K | |
| general-purpose | command line | 83.7K | 82.9K |
| general-purpose, 795 agents, all models | desktop app | | 95.1K |

An allowlist leaves connector tools out, so the size should carry over to the desktop app:
`decision-check` started at 53.4K on the command line against a desktop median of 55.5K,
dispatch prompt included. The trial confirmed it for `worker` (Result, below).

**Who it covers.** Of 795 general-purpose agents in those 30 days, 777 used no tool outside the
list, leaving out ToolSearch and the app's progress tools. Of 345 runners and lanes, 334 did.
Ten of the other eleven used SendMessage. The web tools are in because 15 runners and lanes
searched mid-task, and they add about 1K.

**What it would save, estimated.** 26K tokens a request against the desktop median, over those
777 agents' 47 380 requests, is about $350 of a $6 290 month at list prices (5.6 %).

**What was tried.** On Opus, one worker wrote and edited files, loaded a skill and used a
subagent. A second ran a test file in the background and was woken by its notification. On
Haiku, WebSearch and WebFetch both returned results. On Opus again, one ran in its own
worktree (`isolation: "worktree"`) and answered a later message with its context intact, as a
shift's pause and resume need. The cost of a runner spans $1.40 to $16.70 (p10 to p90, 335
runners), so a trial of one or two can show a missing tool and cannot show a saving.

**Result, 2026-12-22.** The trial passes. Two ordinary WP runners of one shift ran as `worker`
from the desktop app, each in its own worktree. Their launch and brief were otherwise unchanged.
Both finished, neither lacked a tool, and nothing in CI or review traces back to the shorter list.

| | WP-2345, PR #2460 | WP-2383, PR #2465 |
|---|---|---|
| first request | 70.1K | 70.3K |
| peak context | 365K | 278K |
| requests | 81 | 60 |
| cost | $13.75 | $9.87 |
| tools used | Bash, Skill, Agent, Monitor, TaskStop, WebSearch, WebFetch | Bash, Skill |
| CI | green in all 6 runs that were not cancelled | green |
| review | replaced one threshold with a reported field | found one defect, fixed |

The costs are at `session_usage.py`'s Opus prices and leave out each runner's own subagents. A
blind check the shift lead ran after WP-2383 overruled one of that runner's calls, which goes to
Mike.

Two ordinary runners in the same shift started at 94.9K and 94.8K, so the smaller start carries
over to the desktop app. Two runs cannot show a saving, and none is claimed. The figure above
stays an estimate.

The first launch failed because the type was "not found". The desktop app loads agent types from
the main checkout, which was 59 commits behind `main`. Once that checkout was updated, the type
appeared in the same session.

The maintainer ruled on 2026-12-21 when a shift uses it. `worker` takes an ordinary WP whose
checklist needs no browser, no connector and no back-and-forth with a subagent. Every other
runner is launched without a type.
