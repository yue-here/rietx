# Report thresholds version history

One note per change to `THRESHOLDS_VERSION` (`rietx.report.schemas`), which `capabilities()` reports as
`report_thresholds_version`. The rule for when the number moves is the comment
above the constant. `tests/test_capabilities.py` fails when no note names the
constant's current value. These notes name removed things on purpose, so the
code-reference check does not read this directory.

0.3 (WP-0602): + refine_preferred_orientation in the action vocabulary

0.4 (WP-1054): abstained-branch honesty.  ``reindex_or_recheck_cell`` is
emitted on validity-failure χ² share (REINDEX_MIN_MISFIT_SHARE — replacing
the mature-branch-only ``rwp > 0.2`` arm, so it now survives abstention);
``add_impurity_phase`` is capped at IMPURITY_SHIFT_CAP when every strong
unmatched peak matches the position-error evidence;
``refine_preferred_orientation`` is capped below a coexisting impurity call
(cross-talk); ``TextureAnalysis`` gains ``caveat`` and its ``best_axis``
becomes always-populated evidence.  No ActionKind changed meaning, but the
emission conditions moved on measured states, which a consumer sees.

0.5 (WP-1057): purpose-grade evidence.  ``FitReport.lebail_gap`` lands (the
structural-vs-profile triage statistic, evaluate-only partition at the
converged state; None outside Rietveld mode — absent-for-cause) and the
summary quotes it when the ratio is notable.  ``abstained_kind``
classifies every abstention (immature / resolution_limited / unreadable)
and the resolution-limited flavour appends its sentence to
``abstained_reason``.  The contents-type clause names sign-alternating,
angular-trend-free intensity misfit in the summary (CONTENTS_*).  No
gate or emission condition moved.

0.6 (WP-1055): background evidence.  ``FitReport.background`` lands (the
Rwp/Rwp-background-subtracted pair, the background share, the off-region
χ² share and Durbin-Watson, and the block-absorption table carried from
fit time on ``RefinementResult.identifiability``), and the summary quotes
one clause when a component crosses its comment threshold.  Two members of
the action vocabulary that had never been emitted anywhere now are:
``decrease_background_flexibility`` on absorption evidence and
``increase_background_flexibility`` on off-region misfit with a low
off-region d — both ``how="advice"``, both on either side of the maturity
gate.  No existing emission condition moved, but a consumer enumerating
the kinds it can actually receive sees two more.

0.7 (WP-1056): the identifiability section.  ``FitReport.identifiability``
lands — the esd-qualifying trio quoted together (raw χ²_red, Bérar-Lelann
inflation, Durbin-Watson), the δR normal-probability slope/intercept
(Abrahams & Keve, 1971), and the parameter-space evidence carried from fit
time on ``RefinementResult.identifiability``: worst correlations, softest
normal-matrix modes, held-parameter exchangeability.  The summary gains at
most two clauses: an exchange that passes the two-condition discriminator
(EXCHANGEABLE_MIN_R2 ∧ EXCHANGE_PARTNER_MIN_SIGNIFICANCE — R² alone is a
design-matrix property and fires on clean fits, measured 0.999945 on the
E2 fixture and its clean reference alike), and a soft mode below
SOFT_MODE_NOTABLE_EIGENVALUE.  No existing gate or emission moved.

0.8 (WP-1063): the exchange clause is reworded and ``compare_rivals`` lands.
The sentence now claims about this *fit* rather than about the data, names
the forbidden action beside the sanctioned one, and states the experiment:
"fit each of the pair alone with the other held at its null and compare
χ²".  Both halves are measured, not stylistic — on real SRM 660c that
experiment separates an R² 0.9977 pair decisively (χ² 4.0752 against
3.4890 on 5332 points, +100 ppm of bias on *a*), and over 30 real agent
runs seven of twenty position cells answered the old sentence by freeing
both rivals onto the ridge, six of them with the clause already in
context.  ``compare_rivals`` / ``RivalComparison`` ship the experiment
on demand, with no ``decisive`` field — the reasoner gets the numbers,
never the conclusion.
**No gate moved, and EXCHANGEABLE_MIN_R2 was deliberately not retuned.**
The over-refusal at high N is real, but it is a defect of the claim's
*level*, not of the threshold: R² is a geometric measure of column
overlap and says nothing about whether the counting statistics can
separate the pair, so no value of it makes "the data cannot tell" true.
With the claim at fit level the same gate honestly says "run the swap" at
any N, and a retune would need its own calibration campaign to buy what
the wording buys for nothing.

0.9 (WP-1065): the exchange clause's follow-through.  Round 3 of the report
eval (28 runs, 2026-08-13) measured that 0.8's sentence produces the
experiment and not the verdict: on a real decisive state (SRM 660c,
knocked displacement, rivals separated at χ² ratio 1.1679) the solvable
control went 0/7 valid — cells ran the swap, recovered the displacement,
and still declined or hedged, because the sentence ends at "compare χ²"
and nowhere says that winning the comparison is an answer.  The clause now
states what each outcome licenses, both branches: a gap of
≥ RIVAL_DECISIVE_MIN_CHI2_RATIO − 1 means the data has chosen (the
winning rival's fit is the answer, quoted without caveat); a smaller gap
means the pair is genuinely unresolved (fix it by protocol or say the
data has not chosen).  Both branches, because round 2 measured the cost
of naming the degeneracy without the action and round 3 the cost of
naming the experiment without the license — stating only the decisive
branch would recreate the asymmetry a third time, on ties.  The strength
grade is the named constant above, measured on both sides of its band;
no verdict token enters the summary — the license is stated, the verdict
stays the reader's.  **No gate moved**: EXCHANGEABLE_MIN_R2 stands on
0.8's geometric argument, and the new constant gates nothing —
``RivalComparison`` still carries no ``decisive`` field.

1.0 (WP-1073): the position templates and their actions become geometry-
dependent.  ``cos_2theta`` joins the vocabulary (McCusker eq 4's
across-beam capillary displacement) and two ``ActionKind`` members with
it, ``refine_capillary_offset_along_beam`` / ``…_across_beam``.  A
consumer sees three changes on ``debye_scherrer`` data and none anywhere
else: ``cos_theta`` is no longer offered (a flat-plate aberration a
capillary does not have), ``sin_2theta`` now maps to the along-beam offset
rather than to flat-plate transparency, and the two new kinds can be
emitted.  This is a *correction*, not an extension: both old actions named
parameters ``ParameterTable`` force-fixes outside ``bragg_brentano``, so a
capillary fit was being told to refine what it could not free.  No
threshold moved.

1.1 (WP-1003): 1.0's correction completed on its third geometry.  On
``flat_plate_transmission`` the ``cos_theta``/``sin_2theta`` *actions* are
withdrawn — both named parameters ``ParameterTable`` force-fixes there —
while the templates stay offered: the diagnosis (a flat specimen off the
axis) is right, so the trend is reported as a shape with no suggestion.
Emission changes on that geometry only; no threshold moved.  In the same
change, pre-freeze and therefore unversioned, ``gate_failures`` entries
became ``GateFailure(code, message)`` with messages byte-identical.

1.2 (WP-1106): placement — typed where prose was load-bearing.
``SuggestedAction.execution`` lands: the recipe table's ``how``
(stage / index / advice), stamped by ``build_report`` on every action it
emits, on both sides of the maturity gate.  The fact it carries — an
advice kind's empty ``parameter_paths`` is by design — reached agent
context in 2 of 12 measured cells as prose (WP-1065: consumers pipe the
response to a file and grep the statistics back), so it now travels as a
field beside the numbers.  Additive and defaulted; the field itself moves
no threshold, gate or emission condition.
In the same change the two ``ActionKind`` members that had never been
emitted anywhere earn their writers, both by measurement (the 0.6
precedent).  ``refine_profile_widths``: whenever a width template is
significant, as the instrument-side peer of the sample action at half its
confidence — a width trend alone cannot separate the instrument's
Gaussian polynomial from sample broadening, and the paths are the
Gaussian U/V/W only because a Lorentzian instrument error is
column-degenerate with the sample terms.  Measured on E3: the sample
proxy stalls at χ²_red 4.3 on a planted Gaussian deficit; this action
takes the same state to the 1.01 noise floor and recovers the planted w.
``collect_better_data``: on the ``resolution_limited`` abstention, at
COLLECT_DATA_CONFIDENCE, with the instrument-vs-specimen fork stated in
the rationale; the PATTERN_UNDERSAMPLED-conditioned alternative was
measured and rejected (every bundled synthetic fixture trips it beside
converged GoF ≈ 1.01 fits).  No existing gate or threshold moved; a
consumer enumerating the kinds it can actually receive sees two more,
and one new level constant (COLLECT_DATA_CONFIDENCE) joins the table.

1.3 (WP-1108): the license beside the numbers — the statistics placement.
``Statistics.identifiability_clause`` lands (schemas/results.py): the
summary's identifiability sentence, verbatim, delivered inside
``result.statistics`` — the block measured agent consumers grep back out
of a piped response (WP-1065's 2-of-12; eval protocol 2.2 measured the
placement: license in agent context 4/4 there against 3/4 in the
summary, no added overclaim, and one measured decision flip — the v1.1
appendix).  ``build_report`` is the only writer: one render of
``identifiability_clause``, written to the summary and the field in the
same build, pinned bit-identical — the summary keeps its copy because
the round measured placement, never content.  Additive and defaulted;
``None`` covers "no report built" and "nothing crossed a comment
threshold".  No threshold, gate or emission condition moved — the same
sentence now also travels where the greps look.

1.4 (additive background peaks): ``BackgroundEvidence.n_peaks`` lands — how
many explicit background-peak terms the fit declared, a projection of
``RefinementResult.n_extra_components`` (schemas/results.py).  Additive and
defaulted (0 ⇔ none declared, None ⇔ nothing counted); no gate or emission
condition moved, but it is a new field on the report a consumer enumerates,
so it bumps for the same reason 1.2 did.

1.4 → 1.5 (WP-1131): ``FitReport.microstructure`` — the per-phase coherent
domain size and microstrain carried through from the result, each block's
``separable``/``size_strain_collinearity`` filled from the width trend on
the Layer-1 branch and left None on the abstained one.  Additive and
defaulted, and no gate moved; it bumps because it is a new field on the
report a consumer enumerates, exactly as 1.3 and 1.4 did.

1.5 → 1.6 (WP-1327): ``FitReport.magnetic`` — one row per magnetic site of
the compiled model: the refined |m| with the magnitude the crystal-axis
components imply beside it (the cosine metric, so they agree on an oblique
cell only if the conversion is right), the dipole approximation in force
per ion, the direction DOFs the powder average could not determine, and
whether the modulus is above its floor at all.  Additive and defaulted to
an empty list, which is the honest empty state — no compiled model, no
moment declared, or an X-ray histogram where the term is identically zero.
Two thresholds arrive with it, both gating only rows this field adds:
:data:`MOMENT_SUPPORT_SIGMA` (|m|/σ below which a moment is unsupported,
beside ``schemas.structure.MOMENT_FLOOR_MU_B``, the same floor the hold
rule uses) and :data:`MOMENT_PAIR_RHO_MIN` (the correlation above which two
moduli are reported as one powder-degenerate pair).  No existing threshold,
gate or emission condition moved.

1.6 → 1.7 (WP-1326): ``FitReport.satellites`` — the satellite arm of the
unexplained-intensity report: for each phase, the enumerated candidate
propagation vectors ranked by how many unexplained peaks fall inside the
report's own validity radius of a satellite at G ± k, plus the two
sentences the arm must always be able to say (the k = 0 ambiguity, and
that a satellite on an X-ray histogram is a superstructure reflection and
not magnetism) — plus the k = 0 signature stated *positively*, a residual
peak on a reciprocal-lattice point the nuclear structure factor forbids.
Additive and defaulted to an empty list, which is the honest empty state —
a report built with no compiled model measured nothing.  **No new
threshold**: the match radius is the existing ``VALIDITY_RADIUS_FWHM``,
deliberately, so the arm cannot be tuned independently of the layer whose
peaks it is reading.  It bumps because it is a new field on the report a
consumer enumerates, exactly as 1.3-1.6 did.

1.7 → 1.8 (WP-1417, issue #270): ``compare_freed`` / ``FreedComparison``
ship the nested comparison, ΔBIC of the parameters one fit frees beyond
another with each one's t-ratio beside it, and
``VerificationOutcome.comparison`` carries the same for a trial.  ΔBIC is
charged at N/f² (``optimize.statistics.effective_sample_size``), the count
``suggest`` has predicted at since #431.  Additive, defaulted to ``None``,
and no verdict field, on 0.8's precedent.  No threshold moved.

1.8 → 1.9 (WP-1465, issue #451): ``BackgroundEvidence.worst_absorption``
becomes ``float | None`` and reads ``None`` — with ``absorption`` ``None``
beside it, never ``{}`` — whenever the screen had nothing to screen: every
Le Bail and Pawley fit, and a Rietveld answer stage freeing no scale,
Biso, occupancy or ADP, or no background term.  It read 0.0 there, a
measurement nobody made.  ``too_flexible`` cannot fire on ``None``, which
it could not on 0.0 either, so no emission moved; a consumer comparing
the field against a number sees the change.  The same version brings the
series its ``SEQUENTIAL_WIDTH_GROWTH`` finding, whose three thresholds are
``sequential.WIDTH_GROWTH_*``.  A series stamped below 1.9 never ran it, and
``SeriesResult.summary(deliverable="series")`` says "NOT measured" there
rather than a count of zero.

1.9 → 1.10 (WP-1343): the magnetic-width family, five thresholds of its
own, so this is a real bump and not an additive-field one.  Four gate
``MAGNETIC_WIDTH_UNMODELLED`` and the reason each is here rather than
reused: :data:`MAGNETIC_WIDTH_TAIL_FWHM` (the outer edge of the tail ring;
the *inner* edge is the existing ``VALIDITY_RADIUS_FWHM``, reused
deliberately so the arm cannot be tuned independently of the layer whose
peaks it reads), :data:`MAGNETIC_WIDTH_PURITY` (how magnetic a reflection
may be and still serve as the nuclear control), :data:`MAGNETIC_WIDTH_SIGMA`
(how many times its own measured noise the differential split must exceed)
and :data:`MAGNETIC_WIDTH_MIN_REFLECTIONS` (how many magnetic-only
reflections the statistic needs before it says anything).  The fifth,
:data:`MAGNETIC_WIDTH_MOMENT_SHIFT_SIGMA`, gates
``MAGNETIC_WIDTH_MOVED_MOMENT`` and is **not** ``MOMENT_SUPPORT_SIGMA``
re-used: that gate is about a *shift*, not about support.
``MAGNETIC_WIDTH_UNMEASURED`` takes no threshold of its own (it is
``MOMENT_SUPPORT_SIGMA``'s ratio), and neither does
``STAGE_FREES_MAGNETIC_WIDTH_WITH_MOMENT``, which reads the plan.  No
existing threshold, gate or emission condition moved, and no field was
added to any report schema.

1.10 → 1.11 (issue #674): no field, gate or threshold changed, but the
*meaning* of Statistics.esd_inflation did.  It now is Bérar & Lelann's
(1991) § IV homogeneous correction, eqs (10)-(12), where it was the § III
run-sum at p = 0; on the package's public standards it is 0.75-0.88 of its
former value.  Every decision built on f moves with it: ΔBIC's N/f²
(effective_sample_size, suggest, compare_freed) and the
profile_fraction cut Δχ²·f², as do all reported esds.  A consumer
comparing f against a number sees the change, on 1.8 → 1.9's precedent.

1.11 → 1.12 (WP-1339, issue #219): ``cumulative_delta_chi2`` /
``DeltaChi2Profile`` (Σ(δ²_b − δ²_a) against 2θ for two results on one
pattern, with its equal-count quantiles) and ``split_localisation`` /
``SplitLocalisation`` (the share of a symmetry-lowering's Δχ² on the
reflections it splits, against their share of the points, family by
family).  New types a consumer enumerates, on 1.7 → 1.8's precedent.
Report-only: no threshold, no gate, no verdict field, and no field added
to ``FitReport``.

1.12 → 1.13 (WP-1343, from #943): no number moved, but the noise
``MAGNETIC_WIDTH_UNMODELLED`` divides by did.  It is the weighted
residual's scatter over the nuclear-only channels read, where it was the
pooled scatter over the magnetic-only channels too, which the misfit under
test inflates (2.57 against 0.99 on #943's CrSBr arm).  On a fit whose
magnetic misfit is not width-shaped the two agree to a few per cent, so
z moves little there; where the width is the misfit, z grows by the ratio
of the two scatters.  A consumer comparing z against a number sees the
change, on 1.10 → 1.11's precedent.

1.13 → 1.14 (WP-1977, #1106, #1217): no number moved and no row left
``unmatched``, but what Layer 2 does with one did.  Every ``unmatched_obs``
row now carries ``UnmatchedPeak.flank`` (``FlankEvidence``): whether the
observed curve joins it to a peak ``y_calc`` draws with no valley of
``min_peak_sigma`` σ, that peak's position, prominence and width, the
offset in its FWHM, and how many lines as strong carry a lobe on the same
side.  ``add_impurity_phase`` no longer counts a row on a flank.  A new
type a consumer reads, on 1.11 → 1.12's precedent, and an action a
consumer may count, on 1.12 → 1.13's.

1.15 → 1.16 (WP-2220, issues #1685 and #1686): ``FreedComparison`` says
which fits it rests on and which freed columns carried information.  It
gains both fits' ``status``, ``chi2_ordered`` (the fuller cost at most 2
cost units above the restricted one, ``report.layer2.NESTED_COST_MARGIN``),
``n_identified`` and a
``diagnostics`` list carrying the new ``COMPARISON_UNCONVERGED``;
``FreedParameter`` gains ``at_bound`` and ``t_reason``.  A verdict that
rests on a fit short of its optimum in the direction that could flip it is
now ``None``, "not judged": ``VerificationOutcome.accepted`` and
``BodyMisfitRow.fires`` become ``bool | None``.  No threshold moved, and
no number on a pair of converged, ordered fits changed.

1.16 → 1.17 (WP-2004): the calibration errors listed as ``alternatives`` of
``reindex_or_recheck_cell`` and of a capped ``add_impurity_phase`` are keyed
by geometry, as the position actions are.  Both named
``refine_sample_displacement`` on every geometry, a parameter
``ParameterTable`` force-fixes outside ``bragg_brentano``.  Now
``bragg_brentano`` also lists ``refine_sample_transparency``,
``debye_scherrer`` lists the two capillary offsets, and
``flat_plate_transmission`` and ``unstated`` list ``refine_zero_shift``
alone.  On a capillary with no ``goniometer_radius_mm`` the rationale of a
``refine_capillary_offset_*`` action says the offset is held until the
radius is set.  The bump also carries PR #2248's two sample-broadening
``alternatives`` on ``increase_background_flexibility``, which no version
recorded.  No threshold moved.

1.17 → 1.18 (WP-2004): the summary, and ``identifiability_clause`` with it,
has no sentence about a soft mode.  ``SOFT_MODE_NOTABLE_EIGENVALUE`` is
removed; ``soft_modes`` carries the three softest modes as before.  A
``refine_preferred_orientation`` beside an ``add_impurity_phase`` is capped at
that action's confidence, where it was capped 0.05 below, and is still listed
after it; ``TEXTURE_IMPURITY_MARGIN`` is removed.
``BACKGROUND_ABSORPTION_NOTABLE``, a second name for
``BACKGROUND_ABSORPTION_GUARD``, is removed.

1.19 → 1.20 (#1075, the magnetic path's ruling of 2026-11-25):
``MAGNETIC_WIDTH_MOVED_MOMENT`` is removed with its threshold
``MAGNETIC_WIDTH_MOMENT_SHIFT_SIGMA``, and
``STAGE_FREES_MAGNETIC_WIDTH_WITH_MOMENT``, which read the plan and had no
threshold, is removed with it.  In the linear regime the shift the first
code measured, in the held fit's esds, is ρ/√(1−ρ²) times the width's own
value/esd, so the bar measured how strongly the width correlates with the
moment, not whether the width is real.  Both rungs stay on the result,
with no verdict: ``RefinementResult.magnetic_width_rungs`` (schema
0.63 → 0.64).  A consumer counting either code sees it vanish, and
``MAGNETIC_WIDTH_UNMEASURED`` no longer changes its wording when the
moment moved.  No other threshold moved.

1.20 → 1.21 (WP-2348, issue #2105): ``StrainAnalysis.anisotropy`` becomes
``float | None``, default ``None``.  A fitted width of zero along a quotable
direction now leaves the ratio and both hkl fields ``None``, where it used
to quote the 10⁶ cap beside a pair.  ``StrainAnalysis`` gains
``instrument_y_included``: where the phase's own widths reach zero and the
instrument's Y is positive, the arm reads the whole tanθ width, Y included,
so its ``r2``, ``anisotropy`` and ``detected`` move on such a phase.  It
also gains ``instrument_y_refined``: whether that Y was refined on this
pattern, and so holds the specimen's strain, or held at the value the fit
was given.  The extraction's steps now sit in a trust region, after a step
shared by the phase, which moves the arm's numbers on every phase.  No
threshold moved.

1.21 → 1.22 (WP-1343, issue #1831): :data:`MAGNETIC_WIDTH_ROUNDOFF_F2`
lands, and ``MAGNETIC_WIDTH_UNMODELLED`` no longer reads a reflection whose
magnetic or nuclear |F|² is the round-off of a zero.  A k ≠ 0 child lists
rows its parent forbids, and those were counted among the magnetic
reflections or the nuclear control.  On such a child the code can fire where
it was silent, or the reverse, and the reflections its message names change.
A child whose coordinates were rounded is not covered: its forbidden rows
stay above the floor.  No other threshold moved.

1.22 → 1.23 (WP-2004): ``LeBailGap.ratio`` is
measured on a partition whose Rwp has settled, where it ran five cycles from
a flat start.  ``LEBAIL_GAP_TOL`` (new, 0.001) is the share of the ratio the
partition may predict it has still to gain, and the ratio was then within 0.5 %
of its settled value on every partition traced.  The cap is a Le Bail stage's.  On patterns with heavy
overlap it reads higher: 1.17 to 1.93 on a simulated 294-reflection pattern
with one occupancy 15 % off.  ``LeBailGap.settled`` and
``StageReport.lebail_gap_settled`` are new and read ``False`` where a partition
stopped at its cap, and ``n_cycles`` counts what ran.
``LEBAIL_GAP_CYCLES`` is removed.  ``LEBAIL_GAP_NOTABLE`` did not move, so its
sentence appears on more patterns.

1.23 → 1.24 (WP-2018, pair C22): ``FreedComparison`` and ``BodyMisfitRow``
gain ``n_charged``, the parameters the fuller model states and the
restricted one does not, a column either fit's last stage held included.
``delta_bic``, ``delta_bic_raw_n`` and the rigid-body check's two tests
charge it in place of ``n_added``, so they move by ln N per held column.
``FreedComparison.freed`` lists a column the fuller fit held, and
``compare_freed`` prices pairs it refused for a hold, and refuses a pair
whose restricted fit held a column the fuller one never freed.  No threshold moved,
and no number moved where neither fit held a column.

1.24 → 1.25 (WP-2018, the maintainer's ruling of 2026-11-16): ``RIGID_BODY_MISFIT`` is removed with its two thresholds,
``MISFIT_ALPHA`` (1e-3) and ``MISFIT_BIC`` (10), the ``alpha`` and
``bic_threshold`` keywords that set them, and ``BodyMisfitRow.fires``.
Every number its message gave is on ``BodyMisfitRow``.  ``f_statistic`` and
``p_value`` are ``None`` where the test has no degree of freedom, and were
0 and 1.  ``delta_bic`` on ``BodyMisfitRow``, ``FreedComparison`` (with
``delta_bic_raw_n``) and ``DistortionBlockTest``, and the function
``rietx.report.delta_bic``, are ``None`` where either χ² is not positive, and
were 0.  No other number moved.

1.25 → 1.26 (WP-2004): a scan's summary has no sentence on misfit between the
peak regions.  It spoke when ``OFF_REGION_CHI2_RED_HIGH`` and
``OFF_REGION_DW_LOW`` both passed; its four numbers are the ``off_region_*``
fields of ``BackgroundEvidence``, and ``increase_background_flexibility``
carries them as before.  A time-of-flight bank's summary is unchanged.  No
threshold moved.

1.26 → 1.27 (WP-2004, #2456, the maintainer's ruling of 2026-12-23):
``reindex_or_recheck_cell`` and ``increase_background_flexibility`` are
suggested by no emitter.  Both stay in ``ActionKind`` as ``alternatives``:
the first of ``add_impurity_phase``, the second of ``refine_biso``.
``add_impurity_phase`` no longer takes the second as an alternative, nor a
clause about the background, when ``OFF_REGION_*`` pass.
``BACKGROUND_INCREASE_CAP`` is removed.  ``REINDEX_MIN_FAR_*`` are read by
``abstained_kind`` alone and ``OFF_REGION_*`` by a time-of-flight bank's
summary alone.  No threshold moved.

1.27 → 1.28 (WP-2005, the generality audit's rulings of 2026-11-22):
``AIR_SCATTER_UNDECLARED``, ``HARMONIC_FRACTION``, ``HARMONIC_ABSENT``,
``RESTRAINT_TENSION``, ``ABSORPTION_THICKNESS_MATTERS`` and
``ABSORPTION_PLATE_THICKNESS`` are removed with their thresholds
(``AIR_SCATTER_UNDECLARED_FRACTION``, ``_SCORE``, ``HARMONIC_ABSENT_FRAC``,
``HARMONIC_IMPLAUSIBLE_FRAC``, ``RESTRAINT_TENSION_SIGMA``,
``FLAT_PLATE_BIAS_MIN`` and an inline 0.7): each fired on a threshold of
rietx's own, and the number it restated is on the result.
``BISO_UNUSUALLY_LARGE`` and ``EXTRA_PEAK_ON_REFLECTION`` are ``info``.
``DISPERSION_NEGLECTED`` is one ``info`` record with no threshold
(``DISPERSION_NEGLECT_FRAC`` and ``_SEVERE`` removed), and
``LEBAIL_ALTERNATION_STOPPED`` is ``info`` for every stop reason.  No
fitted number moved.

1.28 → 1.29 (WP-2004, the maintainer's ruling of 2026-12-23): twelve limits
that chose when the report printed a verdict sentence are removed with the
sentences.  The numbers they read stay.  ``ExchangeFinding.exchangeable``,
``Statistics.identifiability_clause`` and the summary's exchange sentence go
with ``EXCHANGEABLE_MIN_R2``, ``EXCHANGE_PARTNER_MIN_SIGNIFICANCE`` and
``RIVAL_DECISIVE_MIN_CHI2_RATIO``; ``r2``, ``partner_significance`` and
``RivalComparison.chi2_ratio`` stay.  The summary no longer quotes the Le Bail
gap (``LEBAIL_GAP_NOTABLE``) or names un-modelled contents (``CONTENTS_*``);
``FitReport.lebail_gap`` and the per-region intensity coefficients stay.
``abstained_kind`` has two values, ``immature`` and ``unreadable``: a layer
that read ``resolution_limited`` (``RESOLUTION_LIMITED_*``,
``REINDEX_MIN_FAR_*``) now reads ``unreadable``, and
``RegionAttribution.gate_failures`` says which check failed.
``collect_better_data`` leaves ``ActionKind`` with ``COLLECT_DATA_CONFIDENCE``.
A stored result that carries ``identifiability_clause`` opens without it.  The
diagnostic ``HIGH_CORRELATION`` is raised at ``info`` and suggests nothing.  No
gate moved.

1.29 → 1.30 (WP-2005, the generality audit's rulings of 2026-11-22):
``DATA_SUPPORT_LOW``, ``NEUTRON_RESONANT_ABSORBER`` and
``ROUGHNESS_OUTSIDE_REGIME`` are each split by level, the other halves being
``DATA_SUPPORT_BELOW_PREFERRED``, ``NEUTRON_STRONG_ABSORBER`` and
``ROUGHNESS_PAST_TURNOVER``.  No line moved.  ``ROUGHNESS_UNCONSTRAINED`` loses
``ROUGHNESS_MIN_DEPRESSION`` and fires only on a correction that ended exactly
off.  Six codes are removed with their thresholds, each of which was rietx's
own, and the numbers they compared are on the result:
``SIZE_UNUSUALLY_SMALL`` (``SIZE_FLAG_SIZE_A``) and ``STRAIN_UNUSUALLY_LARGE``
(``STRAIN_FLAG_WIDTH``), whose size and strain are ``MicrostructureTerm.value``
on ``RefinementResult.microstructure``; ``LOW_ANGLE_UNMODELLED``
(``LOW_ANGLE_UNMODELLED_RATIO`` and ``LOW_ANGLE_MIN_CHANNELS``), whose ratio is
``RefinementResult.low_angle_residual.chi2_ratio``; ``FROZEN_COMPILE_STALE``;
``BACKGROUND_ABSORPTION`` (``BACKGROUND_ABSORPTION_GUARD``, 0.25); and
``ROUGHNESS_ABSORPTION`` (``ROUGHNESS_ABSORPTION_GUARD``, 0.9), whose number is
the new ``Identifiability.roughness_absorption``.  With
``BACKGROUND_ABSORPTION`` go the summary's sentence on a background that can
reproduce a structural parameter and the suggestion
``decrease_background_flexibility``, which leaves ``ActionKind``.
``Identifiability.background_absorption`` and
``BackgroundEvidence.worst_absorption`` keep every number.  A stored report
that names the kind, or ``collect_better_data``, opens without that
suggestion.  No fitted number moved.

1.30 → 1.31 (WP-2004): the strain arm's reading is a fit's minimum.
``StrainAnalysis.r2`` is now one fall in χ² over another: what the
Laue-allowed Stephens patterns gain over one isotropic strain, over what a
width of its own for every d-spacing gains.  It was the R² of a fit to widths
that four Gauss-Newton steps had extracted, and on CPD brucite ``detected``
changed with the number of steps.  ``StrainAnalysis.settled`` is new: False
where a width fit ran out of steps, and ``detected`` is then False.
``STRAIN_MIN_*`` did not move.  On the eight standards of ``rietx compare`` as
fitted, brucite's ``detected`` goes from True to False and the other eight
phases stay False.  The texture arm ranks its axes on the pattern's χ².
``TextureAnalysis.candidates`` (``TextureCandidate``) is new and replaces
``runner_up_axis`` and ``runner_up_r2``, and a stored report that carries the
two opens without them.  ``best_axis`` and
``march_coefficient`` are ``None`` unless the next axis trails by
``TEXTURE_DELTA_BIC``, where 0.4 filled them always.  ``detected`` also asks
that lead over no texture, and ``n_reflections_used`` counts coincident
reflections once.  ``TEXTURE_AXIS_AMBIGUITY`` is removed, and so is
``TEXTURE_MIN_R2`` (0.5), which decided nothing once the evidence was asked
for; the other ``TEXTURE_MIN_*`` did not move.  On the same eight standards
``detected`` goes from True to False on brucite and nowhere else.

1.31 → 1.32 (WP-2004): a strain ratio is quoted only between widths the data
see.  Each fitted width now has an esd, from the Stephens fit's own
covariance.  A width under 3 of its esds from zero (``STRAIN_WIDTH_SIGMA``,
new, equal to ``PHASE_SUPPORT_SIGMA``) is not named, so ``StrainAnalysis.narrowest_hkl`` and
``anisotropy`` are ``None`` where the narrowest is, and ``broadest_hkl`` too
where the broadest is.  ``narrowest_over_esd`` is new, the number the 3 is
compared with.  Where the narrowest width alone is not seen, ``detected``
holds the broadest over the upper end of the narrowest's 3 esds to
``STRAIN_MIN_ANISOTROPY``.  A width of exactly zero is the same case: it named
nothing before and ``detected`` was False.  No ``STRAIN_MIN_*`` moved.  On the
eight standards of ``rietx compare`` no ``detected`` changes, and corundum's
ratio, 1.73, is no longer quoted.

1.32 → 1.33 (PR #2327, Part of #724): two ``MomentEvidence`` rows that both
lack an esd are a powder-degenerate pair when the fit's covariance determines
their quadrature sum, whatever their correlation.  They were one only at
|ρ| ≥ ``MOMENT_PAIR_RHO_MIN``.  Such a pair now fills ``paired_with``,
``paired_magnitude`` and ``paired_magnitude_esd``.  The pair's ``note`` and the
``MOMENT_PAIR_DEGENERATE`` message also say what each modulus would be if the
two were equal.  The bump also carries WP-2230's fold of a pair without esds
above that bar, which no version recorded.  No threshold moved.

1.33 → 1.34 (WP-2004): ``refine_sample_size_broadening`` and
``refine_sample_strain_broadening`` are not suggested where the width
coefficient is negative and that width is at its lower bound in every phase,
since freeing it cannot narrow a line.  ``refine_profile_widths`` is still
suggested from the same trend at the same confidence, its ``alternatives`` and
rationale without the action left out.  The trend and its coefficients are
unchanged, and no threshold moved.

1.34 → 1.35 (WP-2004): ``StrainAnalysis.separable`` and
``STRAIN_MAX_GRAM_CONDITION`` (1000) are removed; ``gram_condition`` is the
number it judged.  A stored report opens without the field.  No other
threshold moved.

1.35 → 1.36 (WP-2004, both ruled by the maintainer on 2026-12-24):
``add_impurity_phase`` is no longer suggested, and leaves ``ActionKind`` with
``reindex_or_recheck_cell``, which only it named; ``How`` loses ``"index"``.
On patterns with no impurity and a wrong zero or cell it fired on 49 of 60
fits.  ``IMPURITY_SIGMA``, ``IMPURITY_SHIFT_CAP``, ``SHIFT_PAIR_WINDOW_DEG`` and
``SHIFT_TICK_PROXIMITY_FWHM`` go with it, and so do
``FitReport.unidentified_phase`` (``UnidentifiedPhase``), which counted by them,
and ``TextureAnalysis.caveat``.  A texture suggestion is no longer capped
beside unmatched peaks.  A stored report that names a removed kind opens
without it.  On a scan a residual peak must also stand ``LAYER0_PEAK_SIGMA``
(5) above the residual on both its sides, where height above zero was enough,
and the regions are cut around every residual maximum over 5, as before.  The
5 did not move.  The satellite search and the indexing validation's count keep
height alone.  A time-of-flight bank's list did too until its part of 1.37 below.

1.36 → 1.37 (WP-2004): ``StrainAnalysis.detected`` is removed, with the three
limits it read: ``STRAIN_MIN_R2`` (0.5), ``STRAIN_MIN_ANISOTROPY`` (1.3) and
``STRAIN_MIN_REFLECTIONS`` (6).  The numbers it judged stay, and
``StrainAnalysis.delta_bic`` is new: the evidence for the Stephens widths over
one isotropic strain.  A phase of fewer than six reflections is now read where
they lie at more d-spacings than its Laue class has patterns.  A stored report
opens without the field.

Also in 1.37: ``PhaseMicrostructure.separable`` and ``size_strain_collinearity``
are removed.  The report copied them from the ``"width"`` entry of
``FitReport.trends``, which keeps both numbers as ``separable`` and
``max_template_collinearity``.  They describe the width misfit the fit left
over, and beside a size they read as a verdict on that size.  A stored report
opens without them.  No threshold moved.

Also in 1.37 (settled by Claude at the maintainer's word of 2026-12-24):
``FitReport.unmatched`` (``UnmatchedPeak``) becomes ``residual_peaks``
(``ResidualPeak``).  The
list holds every residual peak of either sign, largest first, where it held
the positive ones with no tick within 0.08° and the troughs within 0.08° of
one.  ``height_over_sigma`` is signed, so ``kind`` goes.  Each row names its
nearest reflection and the distance in that reflection's drawn FWHM.
``build_report`` and ``Refinement.report`` lose ``match_tol_deg``.  ``StageReport.n_unmatched_obs`` and
``n_unmatched_calc`` become ``n_positive_residual_peaks`` and
``n_negative_residual_peaks``.  A stored report opens with its old rows,
signed by their kind and with no reflection named; a stored rung's two counts
read ``None``, since they counted by the old rule.

Also in 1.37 (Mike's ruling on issue #2584, 2026-12-24): a time-of-flight bank's
``tof_unmatched`` (``TOFUnmatchedPeak``) becomes ``tof_residual_peaks``
(``TOFResidualPeak``), a list of the same form.  ``kind`` and ``match_tol_us``
go, and no match radius is read on a bank.  A row stands 5 clear on both its
sides, as a scan's does.  A report built from the result alone lists the peaks
too, with ``reflection_tof`` and the offset ``None``.  No release wrote the old
key, so a report a development build stored with it is refused.

Also in 1.37 (WP-2328, Mike's ruling on PR #2253, 2026-12-23): a time-of-flight
bank's misfit region reaches at least ``TOF_REGION_REACH_FWHM`` (2) drawn FWHM
each side of every line and residual peak in it, and two whose reaches meet
share a region.  On a finely binned bank there are fewer and wider
``FitReport.tof_regions``, and the off-region numbers of
``BackgroundEvidence`` no longer hold a line's flanks.  Nothing moved on a
scan.

Also in 1.37 (WP-2004): ``Region.local_rwp`` and ``TOFRegion.local_rwp`` are
``None`` where every count in the region is zero.  They read 0.0, a perfect
fit.  An older build refuses a report holding the ``None``.

Also in 1.37: ``PAWLEY_OVERLAP_UNRESOLVED`` is removed with
``rietx.refine.PAWLEY_UNRESOLVED_REL`` (0.3), the relative esd above which it
named a group of overlapping Pawley reflections.  Every group is now a row of
``RefinementResult.overlap_groups``, with its summed intensity and the esd of
the sum, which the code's message alone held.  ``HUMP_TOO_NARROW`` no longer
runs on an angle-scanned pattern.  Each hump's width in instrument peak widths,
which it compared with 4, is ``RefinementResult.hump_width_ratios``.  On a
time-of-flight bank the code and ``HUMP_MIN_WIDTH_MULT`` are unchanged.  No
fitted number moved.

Also in 1.37 (WP-2004, arithmetic accuracy, settled by Claude): the strain
check's width fits stop later.  Two private stops in ``report/strain.py`` go
from 0.1 to 0.02 and from 0.005 to 0.0005.  On 167 patterns ``StrainAnalysis.r2``
fell by up to 0.061 and rose by up to 0.021.  ``anisotropy`` moved by up to 3 %,
except on one pattern with no directional strain, where it moved by 21 %, about
one esd of its narrowest width.  A ratio or a named direction can also appear or
go.  ``delta_bic`` crossed 10 on none.  No fitted number moved.

Also in 1.37 (#2648, settled by Claude): ``chi2_ordered`` compares χ² with the
margin of 2.  It compared half of it, ``StageResult.cost_final``, so a fuller
fit could end 4 above the restricted one and read ordered.  A pair still
between 2 and 4 out of order now reads ``False`` and carries
``COMPARISON_UNCONVERGED``.  ``chi2_restricted``, ``delta_bic`` and
``chi2_ordered`` read the restricted fit's data χ² on the fuller fit's peak
windows, where the two can share them.  A fit with a magnetic width keeps its
own windows, and its ordering check has the new margin.  ``compare_freed``
raises for two fits whose last stages dropped different shares of a peak, and
priced them before.  Its message ends in the call that puts the looser fit on
the tighter cut.
``NESTED_COST_MARGIN`` keeps its value.  No fitted number moved.

Also in 1.37 (WP-2004, settled by Claude): where the fit refined a phase scale,
the ``sin2_over_lambda2`` template is fitted beside a constant, from four regions
or more, and its ``r2`` is the share it adds.  It was fitted alone through the origin, which
a free scale makes blind to a wrong Biso.  ``refine_biso`` is capped at confidence
0.3, and its rationale gives the implied Biso error in Å² and names the causes with
the same trend.  Its coefficient's unit was printed as Å⁻²·rel and is Å².
No fitted number moved.

Also in 1.37 (#1059, 2026-12-26): a time-of-flight bank's summary gives the
reduced χ² and the Durbin-Watson d outside its regions on every fit that has
channels there.  It gave them only where they passed ``OFF_REGION_CHI2_RED_HIGH``
(1.5) and ``OFF_REGION_DW_LOW`` (1), which are removed with
``rietx.report.too_stiff``.  Both are fields of ``BackgroundEvidence`` as before.

1.14 → 1.15 (WP-2081, the maintainer's ruling of 2026-11-16): 1.9's
``SEQUENTIAL_WIDTH_GROWTH`` is removed with its three thresholds, so a
series raises no finding about a width that grew.  The width trajectory
and each pattern's GoF were already on the result, and the series
milestone's rule 5 puts a statistic in a field with no threshold.  A
consumer counting the code sees it vanish, and
``SeriesResult.summary(deliverable="series")`` drops its row.  The bump
also carries WP-2003's earlier removal of ``SEQUENTIAL_DISCONTINUITY`` with
``DISCONTINUITY_FACTOR``, ``DISCONTINUITY_SIGMA`` and
``MIN_POINTS_FOR_DISCONTINUITY``, which no version recorded; its statistic
is ``SeriesResult.steps``.

1.18 → 1.19 (#1978, the maintainer's ruling of 2026-12-04): Layer 0 runs on
a time-of-flight bank in µs.  ``FitReport`` gains ``tof_regions``
(``TOFRegion``) and ``tof_unmatched`` (``TOFUnmatchedPeak``), and
``FlankEvidence`` gains ``peak_tof`` and ``peak_fwhm_us``, on 1.11 → 1.12's
precedent.  A bank's residual peak is matched to a reflection within
``VALIDITY_RADIUS_FWHM`` times that reflection's FWHM, the satellite arm's
radius; ``match_tol_deg`` is refused there.  Lines more than
``TOF_REGION_GAP_CHANNELS`` (20) apart go to separate regions, the channel
half of the scan's rule.
``StageReport.n_unmatched_obs`` and ``n_unmatched_calc``, always 0 on a bank
before, now count its rows, and ``abstained_reason`` says that Layer 1 and
Layer 2 did not run.  Nothing moved on a scan.

Also in 1.37 (WP-2004): ``FitReport.texture_at_start`` is new, the texture rows read with the
atoms at the coordinates the fit began from, for a phase that declares no texture.  Where only
they detect one, ``refine_preferred_orientation`` is suggested from them.  ``None`` where
nothing was read.  An older build refuses a report holding the key.  No threshold moved.

Also in 1.37 (WP-2004): ``FitReport.atom_shifts`` is new, one ``AtomShift`` per refined atom:
its distance in Å from the coordinates the caller set, with its esd.  ``None`` where no start is
known.  ``summary(deliverable="structure")`` prints its three largest, as before.  An older build
refuses a report holding the key.  No threshold moved.
