# Schema version history

One note per change to `SCHEMA_VERSION` (`rietx.schemas.common`), which `capabilities()` reports as
`schema_version`. The rule for when the number moves is the comment
above the constant. `tests/test_capabilities.py` fails when no note names the
constant's current value. These notes name removed things on purpose, so the
code-reference check does not read this directory.

0.1 → 0.2 (WP-1076): ``RefinedParameter.initial`` and
``RefinementResult.correlation_warnings`` removed, both fields nothing wrote.

0.2 → 0.3 (WP-1112): ``StageSpec.window_slack_deg`` added — a stage's
declared window capture slack in °2θ (``None`` → the compiled default).

0.3 → 0.4 (WP-1113): ``StageSpec.ftol`` added — a stage's own termination
tolerance (``None`` → the solver default 1e-9).

0.4 → 0.5 (WP-1123): ``PlanSpec.intermediate_ftol`` added and **defaulting
to 1e-6**, so a plan validated from a document that does not mention it now
stops its intermediate stages earlier than the same document did before;
``StageResult.ftol`` and ``NodeAction.ftol``/``window_slack_deg`` added,
recording what a stage ran at.  The one entry so far whose default changes
an answer rather than only the field list — bounded at 0.03 esd on a single
fit — and ``intermediate_ftol=None`` restores the old schedule bit for bit.

0.5 → 0.6 (PR #99): ``SeriesEntry.phase_agreement`` added — the per-phase
Bragg agreement each pattern's own result already carried, now surviving the
series boundary.  Additive and defaulted, and it bumps anyway: WP-1117 made
the only question whether a consumer could notice, and a new field on a
response arm is noticeable.

0.6 → 0.7 (PR #108): constant-wavelength neutron support, three observable
changes landing together because they are one feature and one PR.
(a) ``NeutronSource`` added as a second arm of the ``Instrument.source``
discriminated union (``kind="neutron_cw"``), so a consumer that switched
exhaustively on ``kind`` now has a case it has never seen, and
``Capabilities.radiations`` / ``RadiationCapability`` are a new field on a
response arm.
(b) ``Source.harmonics`` / ``NeutronSource.harmonics`` — a list of
``Harmonic`` blocks declaring the λ/n components a monochromator does not
filter out.  A consumer notices the new key in every serialized source, and
that a **neutron** source carrying a harmonic reports more than one entry in
``source.lines``, since the λ/n lines are *derived* there rather than stored.
Empty is the default; a non-empty list is refused outright on an X-ray source
(``Source.harmonics_supported``).
(c) ``EmissionLine.wavelength`` and ``NeutronSource.wavelength`` are a
:class:`Parameter` rather than a ``float``, so a serialized source carries a
nested object where it carried a number and the parameter table gains an
``instrument.source.lines.N.wavelength`` row.  Both still *accept* a bare
number and default to ``vary=False``.
Nothing existing changes meaning, every pre-0.7 document validates unchanged,
and a fit that declares no harmonic and frees no wavelength is bit-identical.
One bump rather than three: the ladder counts *observable releases*, and
these three reach a consumer in the same one.

0.7 → 0.8 (WP-1202): ``ParameterRow.help_key`` added, naming the help-corpus
family that describes the path (``rietx.help``).  Additive and defaulted, and
it bumps for the reason 0.6 → 0.7 did: a new key on a response arm is
something a consumer notices.  ``None`` is a real answer here (no family
claims the path) rather than an unfilled default, because
``Refinement.parameters`` fills it for every caller.

0.8 → 0.9 (WP-1207): ``Structure.phases`` may be **empty**.  Nothing gains a
field and every document written before validates unchanged, but the set of
legal documents grew and that is what a consumer notices: code that read a
serialized structure and indexed ``phases[0]``, or counted phases to size an
answer, now has a case it has never seen.  The agent envelope's ``NO_PHASES``
rides with it as a fourth ``ERROR_CODES`` member.  One bump for the pair —
the ladder counts observable releases, and they reach a consumer in the same
one.

0.9 → 0.10 (additive background peaks): ``Instrument.extra_components`` (a new
declared block) and ``RefinementResult.n_extra_components`` (a new field on a
result).  Additive and defaulted — the empty list and ``None`` reproduce a
pre-feature document byte for byte — but both are noticeable to a consumer,
which since WP-1117 is the whole test (the ``Identifiability`` docstring is
the sentence that first talked a reader out of this bump).

0.10 → 0.11 (WP-1301): ``StageResult.held`` and ``StageResult.released`` —
the structural parameters of a phase the data could not see, held for the
stage rather than refined down a flat direction, and the subset the same
stage let go again.  Additive and defaulted, and the empty lists are the
honest answer for every fit with no unsupported phase (they are written on
every stage, so an empty one means "nothing was held", not "nobody looked").
A consumer notices, which is the whole test: a parameter the plan freed can
now come back unrefined, and these two fields are where it says so.

0.11 → 0.12 (WP-1303): the **agent envelope is gone** — ``rietx.agent``, its
request union (``RefineRequest`` and the four peers), its response arms
(``AgentSuccess``/``AgentFailure``), the ``ERROR_CODES`` grammar and the
exported JSON Schemas.  Every other bump on this ladder was additive; this
one removes models a consumer could have been parsing, which is why it moves
the string rather than riding along with a release note.  Nothing that
*computes* moved: the answer types the envelope wrapped
(``RefinementResult``, ``FitReport``, ``SeriesResult``, ``IndexingResult``,
``SuggestionResult``) are untouched and still serialize byte for byte, so a
caller that dumps ``Refinement.fit``'s result gets what the ``result`` arm
carried.  ``Capabilities.features`` loses ``agent_json`` with it.

0.12 → 0.13 (WP-1304): ``Capabilities`` gains ``skill_path``, the directory
of the agent skill this build carries (``None`` where it carries none).
Additive, and a client that ignores the field is unaffected — but the field
list of that model *is* the contract a client reads to decide what it may
ask for, which is the argument for moving the string rather than letting a
new arm ride along silently.

0.13 → 0.14 (WP-1305): ``CandidateGroup.delta_bic`` — what ``suggest``'s
ranking never said, whether the predicted gain pays for the parameter.
**Required, not defaulted**: 0.0 on a model-selection field reads as "no
preference", which is the defaulted-``False`` lie WP-1076 named, so a
document written before this field does not load rather than loading with an
answer nobody computed.

0.14 → 0.15 (WP-1131): ``RefinementResult.microstructure`` — the four
profile coefficients read as a coherent domain size and a Δd/d, with esds.
Additive and defaulted to an empty list, which is the honest empty state
here (a result built without a compiled model measured no wavelength and can
read no size), but it is a new field a consumer enumerates, so it bumps.
``PhaseMicrostructure.scherrer_k`` inside it is **required**: a size scales
linearly in K, so a defaulted 0.0 would be an answer about a constant nobody
chose (WP-1076; WP-1305's ``delta_bic`` took the same decision).

0.15 → 0.16 (WP-1119): ``RefinementState.variables`` and
``NodeAction.variables``/``removed_variables`` — named variables, a caller's
own ``Parameter`` outside the model tree that other parameters follow by
affine tie.  Additive and defaulted to empty, which is the honest empty state
(a refinement that declared none), but a variable is the one piece of
refinement state with **no** model field behind it: ``apply_to_models`` has
nothing to write it to, so the document is its only source of truth and a
node that dropped it would restore ties pointing at a parameter that is gone.
The field it reuses is ``Parameter`` itself rather than a new type, which is
what makes a variable and the model parameter it replaces produce the
identical table ``Entry``.

0.16 → 0.17 (issue #204): ``Atom.occ``/``biso`` now inherit their field's
declared bounds and unit onto a caller-supplied ``Parameter`` that omitted
them, rather than silently falling back to ``Parameter``'s own bare
(-inf, inf, no unit). No field gained or changed shape — this is the
0.4 → 0.5 shape, a behaviour change rather than a field-list one — but
**the set of legal ``Atom`` constructions shrank**, the opposite direction
from every earlier entry here: a bare ``Parameter(value=-165.0)`` for
``biso``, storable before this change, now raises ``ValidationError``.
WP-1117 made the only question whether a consumer could notice, and a
construction that used to succeed and now doesn't is exactly that.
**Already-written documents are unaffected.** A persisted ``Atom`` always
serializes ``min``/``max``/``unit`` explicitly, so on load
``model_fields_set`` (or, for the raw dict, its keys) is already complete,
nothing is inherited, and every stored value — including one this
validator would now refuse at construction, e.g. that same -165 A^2 Biso
— deserializes and validates exactly as before. The break is to
*construction*, not to *documents* (issue #209 is the read-time follow-up
that leaves open whether such an already-persisted value should also be
repaired).

0.17 → 0.18 (WP-1102): ``Instrument.background_peaks`` became
``extra_components``, a list of the discriminated union
:data:`~rietx.schemas.instrument.ExtraComponent` whose one member today is
``HumpComponent`` (v1.2's ``BackgroundPeak``, plus a ``kind`` field);
``RefinementResult.n_background_peaks`` became ``n_extra_components``.  A
**rename**, which every earlier entry here avoided, so it is stated in the
direction it breaks: **old documents open and old code does not.** A v1.2
project, history tree or ``.rxt`` is read by
:mod:`rietx.schemas.migrate` — the field *and* the dot-paths, because those
fail differently and only one of them fails loudly — while assigning
``instrument.background_peaks`` in code raises under ``extra="forbid"``.
The path half is the reason the migration exists at all: a stored plan glob
under the old spelling loads clean and then matches nothing, which stops
refining a declared hump in silence.

0.19 → 0.20 (issue #283): ``StageResult.n_degenerate_cell_probes`` — the
count of degenerate-cell trial points a stage's search reached (zero or
negative direct-metric-tensor determinant, refused by name from
``crystallography.lattice.d_spacings`` as ``DegenerateCellError``) and the
solver-side guard (``optimize.least_squares._DegenerateCellGuard``) pushed
back out before the reported values were ever computed from one.
Additive and defaulted to 0, the honest empty state for a fit whose search
never left the physical cell, but it is a new field on every stage result
a consumer enumerates — bump per observable change (the precedent is
0.8 → 0.9, where ``Structure.phases`` being allowed empty grew the set of
legal documents with no field added at all; a new field is squarely that,
and more so).  Surfaced beside it, not instead of it, as the ``info``-level
``CELL_DEGENERATE_PROBE`` diagnostic: the guard already contained the
excursion before it reached the caller, so however often an underdetermined
cell stage reaches this, nothing about the reported values is in question.

0.20 → 0.21 (WP-1309): ``BackgroundFixedPlusChebyshev`` grew ``scale`` (the
multiplier TOPAS's ``bkg_file("f.xy", @, s)`` has), ``fixed_sigma`` (the
curve's own counting statistics) and ``fixed_source`` (where the curve came
from).  Three new fields on a union member a consumer enumerates, so the same
rule as 0.19 → 0.20.  **No document changes meaning**: all three default to
the state the member was in — a scale of 1.0 held, no esds, no provenance —
so a stored instrument opens and refines exactly as it did.  What does change
without a stored field is that every plan preset frees
``instrument.background.*``, which now reaches the scale; the v1.4 record's
break list has that half.

0.21 → 0.22 (WP-1438): ``RefinementResult.tick_hkl`` and
``HistogramResult.tick_hkl`` — which reflection each entry of ``ticks`` is,
as the orbit representative ``h k l``, paired with the positions by index.
Additive and defaulted to ``{}``, and the same rule as 0.19 → 0.20: a new
field on a result a consumer enumerates bumps the version whether or not any
stored document changes meaning.  **None does** — a result written before
this opens with the mapping empty, which is the honest empty state rather
than a claim, and the three pages that draw ticks fall back to hovering the
2θ they always did.
The field is a *companion*, not a change of shape: ``ticks`` keeps its
``dict[str, list[float]]``, because its four readers want positions and none
of them wants this.  A phase is **absent** from ``tick_hkl`` rather than
empty where there is nothing to say, which is the case for the reserved
declared-peaks key: a peak given by centre has no Miller index, and ``[]``
there would claim it had none of its own.

0.22 → 0.23 (issue #375): ``SeriesResult.failures``
(``list[SeriesFailure]``) and ``.n_failed`` — a pattern
``SequentialRefinement.fit``'s new ``on_error`` policy caught rather than
letting crash the whole chain.  Additive and defaulted to ``[]``/``0``, the
same rule as 0.19 → 0.20: a stored series from before this opens with no
failures recorded, which is the honest statement that this field did not
exist yet, never a claim that every pattern fit — the default policy is
still ``on_error="raise"``, unchanged behaviour, so no existing chain's
reported entries move.

0.23 → 0.24 (issue #211): ``StageResult.blocked_by_hold`` — the paths a
stage's ``turn_on`` matched and a caller's ``Refinement.hold`` kept fixed,
and ``RefinementState.holds``/``NodeAction.held``/``.unheld``, the register
a checkout restores it from.  Additive and defaulted to ``[]``, the same
rule as 0.19 → 0.20: a stored result from before this opens with nothing
blocked, which is true of it — no hold could be declared, so no plan's glob
was ever refused.

0.24 → 0.25 (WP-1333, issue #224): ``SeriesEntry.rungs_raised`` — the rungs
of a pattern's escalation ladder whose fit raised rather than returned, now
that a raised rung escalates like a diverged one instead of abandoning the
pattern.  Additive and defaulted to ``{}``, the same rule as 0.19 → 0.20: a
stored series from before this opens with no rung raised, which is true of
it — a raise then ended the pattern, so no entry could carry one.

0.25 → 0.26 (WP-1414, issue #265): ``StageResult.unknown_paths`` — the
literal ``turn_on`` paths naming no parameter of the model — and
``StageResult.unreached_histograms``, per histogram of a joint fit the globs
that reached another histogram and none of its rows.  Additive, the rule of
0.19 → 0.20, and defaulted to ``None`` rather than empty, unlike 0.24's
``blocked_by_hold`` or 0.25's ``rungs_raised``: no hold could exist before
its field, and no rung could raise and survive, so an empty default was
true of every older document there, while a typo'd literal freed nothing in
silence long before this one.  A stored result from before this opens with
``None``, "nobody looked", and every runner now writes a value (WP-1076's
rule).

0.26 → 0.27 (issue #270): ``CandidateGroup.delta_bic_raw_n`` and
``SuggestionResult.n_effective`` — ``CandidateGroup.delta_bic`` is now
charged at N/f² (the probe residual's rows over its squared Bérar-Lelann
factor) and the raw-N figure rides beside it.  Additive and defaulted to
``None``, the same rule as 0.19 → 0.20.

0.27 → 0.28 (WP-1327): two additive fields, both defaulted to ``None``,
which is the honest empty state and the bit-identical one — a phase that
declares neither serializes apart from the new nulls, and refines, exactly
as before.  ``Atom.moment`` (crystal-axis components in μ_B, the magCIF
``_atom_site_moment.crystalaxis_*`` convention, with the ion and the Landé
g the dipole form factor needs) and ``Phase.magnetic_symmetry`` (the magCIF
operator and centring loops with their time-reversal signs, the BNS/OG
symbol as metadata).

0.28 → 0.29 (WP-1454): ``BackgroundPSpline.air_scatter`` is
``Parameter | None`` and defaults to ``None``, which is no 1/(2θ) term at
all rather than one at zero.  Not additive: a stored ``null`` does not load
before this.  A document from before it carries the old default, a
``Parameter`` at 0, and opens with that term declared, so it refines as it
did; setting the field to ``None`` is what drops it.  In the same step
``BackgroundPSpline.lambda_units`` (``"dimensionless"`` default,
``"intensity"`` the old rows): a document from before it has no such key,
so its stored λ opens as the new pure number and its penalty changes.  That
is deliberate rather than defaulted, because the old λ's meaning moved with
the intensity unit and no stored value says which unit it was chosen in;
``lambda_units="intensity"`` refits it as before.

0.29 → 0.30 (WP-1327, the operation-list phase split out of PR #433):
``Phase.symmetry_operations``, the phase's own ``x,y,z`` operation list,
defaulted to ``None`` — the honest empty state and the bit-identical one:
a phase that declares none serializes apart from the new null, and refines,
exactly as before.  Written for the distortion-mode track's M-1 rung and for
a k ≠ 0 magnetic supercell, where a parent glide's ½ along a doubled axis
is a ¼ in the child and no symbol carries it.  What a consumer notices
beyond the null is that ``space_group`` may then be a bracketed *label*,
and that a bracketed label with no list, or a plain symbol that does not
generate the list, is refused.  0.30 → 0.31 (WP-1327, the k ≠ 0 route):
``MagneticSymmetry.propagation_vector_parent``, the parent's k recorded on
a magnetic supercell ``magnetic.supercell.magnetic_supercell`` builds,
defaulted to ``None``.

0.31 → 0.32 (WP-1326): ``Phase.propagation_vector`` — a commensurate k on
the nuclear cell, which adds satellites at Q = H ± k to the phase's frozen
reflection list — and ``ReflectionState.satellite_order``, the m that makes
(H, m) the key a Le Bail/Pawley intensity is restored on.  Both additive and
both defaulted to ``None``, which is the honest empty state *and* the
bit-identical one: a phase that declares no k serializes exactly as before
apart from the new null, and its reflection list, its intensities and every
number the fit produces are unchanged.  One shape widens without a new
field: a satellite's ``tick_hkl`` row is ``[h, k, l, m]`` (H and its order),
since H alone does not identify it; a nuclear row keeps its three.  0.31 is
the magnetic supercell's (#477), which landed first; this is the rung after
it.

0.32 → 0.33 (WP-1320): ``FractionProfile`` and ``FractionProfilePoint``
(``schemas/fraction.py``), the answer ``Refinement.profile_fraction``
returns — every weight fraction of one phase the pattern admits along its
width, beside the QPA rather than inside it.  Additive: no existing model
gains or loses a field and every stored document loads unchanged, but a
new answer type is a new shape a consumer parses, which since WP-1117 is
the whole test.

0.33 → 0.34 (WP-1468): ``Atom.disorder_assembly`` and
``Atom.disorder_group``, the CIF core dictionary's two disorder items as
strings.  Additive and defaulted to ``None``, an ordered site, which is the
honest empty state and the bit-identical one: a structure that declares
none serializes apart from the new nulls, and refines, exactly as before.
No forward model reads them; the structure viewer does.

0.34 → 0.35 (WP-1321, issues #204 and #209): every class whose
``Parameter`` fields declare a range in their ``default_factory`` now does
what ``Atom`` has done since 0.17 — ``Phase``, ``PreferredOrientation``,
``AnisoU``, ``Moment``, ``StephensStrain`` and eleven instrument classes
(:class:`_InheritsDeclaredDefaults`).  A caller's own ``Parameter``
inherits the ``min``/``max``/``unit`` it left out, and the ``transform``
together with the bounds that transform enforces.  No field changed shape;
the 0.16 → 0.17 shape again, stated in the direction it bites.  **Legal
constructions shrank**: ``ProfileTCHZ(u=Parameter(value=1.576))``, storable
before, raises naming ``ProfileTCHZ.coarse``.  **One grew**: a
``PeakComponent`` width leaving ``max`` unset takes the declared box rather
than being refused.  **What moves without a refusal is the
parameterisation**: ``Phase(scale=Parameter(value=5e-3, vary=True))`` is
softplus from zero, where it was an unbounded identity, so a fit built that
way walks a different path to its answer.  **Documents already written are
repaired at read** where they carry the defect
(``RefinementTree.load``, ``DECLARED_RANGE_RESTORED``), gated on the
version each node was written under, which is why this bump is
load-bearing.  That needs ``HistoryNode.schema_version``, additive and
defaulted to ``None`` (a node written before it, read at its header's
version): the header stamps a log's creation, and a node appended to an
old log by this release would otherwise be read as old.  A log whose
header says 0.35 or later is never walked.

0.35 → 0.36 (WP-1469, issue #481): ``SeriesEntry.rwp_fence`` — the Rwp
limit the chain's fence set at the pattern, so the verdict on a kept
attempt still above it (``SEQUENTIAL_RWP_OUTLIER``, gone in 0.60) is read off the entry —
and ``SeriesResult.discontinuities`` (``list[SeriesStep]``), the pair each
``SEQUENTIAL_DISCONTINUITY`` names in prose.  Both additive and defaulted to
``None``, the rule of 0.25 → 0.26: a series from before this may have had
an outlier or a flagged step, so an empty default would claim what nobody
checked.  Opened, it reports neither code's new half, which is true — no
fence recorded one.

0.36 → 0.37 (WP-1343): ``Phase.magnetic_lor_size`` and
``Phase.magnetic_lor_strain``, the magnetic component's own extra
Lorentzian size (1/cosθ) and strain (tanθ) broadening in deg 2θ
(``min = 0.0``, softplus, default 0.0, refused non-zero or free on a phase
with no ``magnetic_symmetry``).  Both are exactly off at that default, so
every document written before loads unchanged and no fit's number moves;
what a consumer notices is two new keys in every serialized phase, two new
parameter paths on a phase that declares a magnetic structure, and the
reflection table's new ``component`` column.  WP-1469 took 0.36 first, and
its sibling WP-1329 took 0.38 on top of this.

0.37 → 0.38 (WP-1329): ``SeriesEntry.magnetic``, the moment along a
series — WP-1327's ``MomentEvidence`` rows per pattern of a sequential
refinement.  Before it, a magnetic series handed back a signed
``phases.i.atoms.j.moment.dof0`` row in ``parameters`` and *none* of the
evidence that stops it being misread: ``supported``, the esd the ratio is
against, the direction the powder could not determine, the dipole
approximation in force.  Written by ``sequential._chain`` from the same
``report.magnetic.analyse_moments`` a single-pattern report uses, keyed on
``MomentEvidence.path`` (already stored since WP-1327).  Additive and
defaulted to an empty list, which is the honest empty state and the
bit-identical one: a series whose phases declare no moment serializes
exactly as before apart from that list, and no number any fit produces
moves.  ``MagneticTrajectory``/``MagneticOnset`` are *derived* views over it
and are stored nowhere.  WP-1343 took 0.37 first.

0.38 → 0.39 (issue #599): ``StageResult.moment_flat_axes`` and
``StageResult.moment_turned`` — the flat rotation axis of every three-DOF
moment site whose azimuth a stage held as a flat combination of its two
angles, and which of those sites the stage turned onto the axis's meridian
first.  The record the report's moment note is a projection of (review of
#624, item 2): the turn changes the direction a fit reports, so it ships
with a field stating it.  Additive and defaulted to empty, which is every
fit without such a site; a document written before loads unchanged.

0.39 → 0.40 (WP-1534): ``StageResult.scale_b_held`` — per phase whose
displacement parameters a stage held because the fitted range cannot
separate them from the phase's scale, the column separation measured.
Additive, and defaulted to ``None`` rather than empty, the 0.25 → 0.26 rule:
a stored result from before this may have walked that ridge (issue #204's
did), so an empty default would say "looked, nothing held" of a fit nobody
looked at.  Both single-histogram runners now write a mapping on every
stage; the joint runner does not ask, and leaves ``None``.

0.40 → 0.41 (WP-1323): ``PlanSpec.lebail_passes``, the cap on Le Bail passes.
Additive and defaulted to 1, the single run every earlier plan made; an older
build refuses a document carrying it (``extra="forbid"``), which is the point
of the bump.

0.41 → 0.42 (#788): ``RefinementState.free_declared``, whether a node's
``free_paths`` is a declaration or "nothing declared yet" (the models' own
``vary`` flags then are the free set).  Additive and defaulted to ``False``,
the reading every earlier document had, so an old tree loads unchanged; an
older build refuses a document carrying it (``extra="forbid"``).

0.42 → 0.43 (WP-1805): ``Phase.rigid_bodies``, a list of ``RigidBody``
(template, origin, orientation quaternion) over the phase's own atoms.
Additive and defaulted to empty, which builds exactly the table every
earlier document built; an older build refuses a document carrying a body.

0.43 → 0.44 (WP-1930): ``StageResult.seeded``, each row a stage lifted
before solving and the value it started at, and ``.floor_unseeded``, the
freed rows left on their softplus floor for want of a seed size.  Additive,
and defaulted to ``None``, the 0.25 → 0.26 rule: a stored result from
before this may have freed a row on its floor (issue #832's did), so an
empty default would say "looked, nothing seeded" of a fit nobody looked at.
All three runners write both on every stage.

0.44 → 0.45 (WP-1808): ``RigidBody.torsions``, named-bond torsions inside
a body (axis, declared moved set, the angle record).  Additive and defaulted to
empty, a body without one building exactly the 0.44 table.

0.45 → 0.46 (WP-1938): two fields leave.  ``Parameter.transform`` goes
because every parameter is now refined in its own units, with its bounds
passed to the driver as a box.  A stored or passed ``transform`` is folded
into the bounds it enforced by a ``mode="before"`` validator on
``Parameter`` (:func:`legacy_transform_bounds`): softplus and exp become
``min ≥ 0``, logit also ``max ≤ 1``.  ``StageResult.floor_unseeded`` (0.44)
goes with WP-1930's floor seed, and a before-validator on ``StageResult``
drops a stored one.  Every document written before opens unchanged in
meaning, since the table already built each declared transform as that box.
A document written here carries neither key, and an older build reads it as
all-identity with the same bounds.

0.46 → 0.47 (WP-1931): ``BackgroundSelection.diagnostics``, the findings a
selector carries beside its scan (``BACKGROUND_ORDER_AT_CAP``).  Additive and
defaulted to empty, the reading every earlier selection had.

0.47 → 0.48 (WP-1929): ``ParameterInterval`` and ``ParameterIntervalPoint``
(``schemas/interval.py``), the answer ``Refinement.profile_interval``
returns — the profile-likelihood interval for one refined parameter,
one-sided for a row on its bound.  Additive, the 0.32 → 0.33 shape: no
existing model gains or loses a field, but a new answer type is a new shape
a consumer parses.

0.48 → 0.49 (WP-1929): ``StageResult.moment_angle_tests``, a list of
``MomentAngleTest``, each round of the stationary-angle test the stage's
covariance ran.  Additive and defaulted to ``None``, the 0.25 → 0.26 rule:
a stored result from before ran no test, so an empty list would claim one.
``ParameterInterval.stderr`` becomes ``float | None``: an angle the test
left out of the covariance has a profile interval and no esd.  Every
earlier document opens unchanged; an older build refuses one carrying the
new field, or an interval whose ``stderr`` is ``None``.

0.49 → 0.50 (WP-1809): ``TetherRestraint`` and ``AntiBumpRestraint`` join
the ``Restraint`` union, and ``RestraintRow.kind`` gains ``"tether"`` and
``"anti_bump"``.  Additive: no existing document carries either.

0.50 → 0.51 (WP-1317): ``SeriesResult.relative_paths`` and
``.angle_paths``, the paths a run's models make steps and angles, so a
judgement across patterns made outside the run (``moved_paths``) skips and
wraps what the fences do.  Additive and defaulted to ``None``, "not
recorded", the 0.25 → 0.26 rule; ``SequentialRefinement.fit`` writes both
on every result, the backward chain's included.

0.51 → 0.52 (WP-1912): ``Phase.floating_origin``, ``"hold"`` making the
parameter table hold one coordinate DOF along each direction a polar
group's origin floats in, and ``ParameterRow.origin_axis``, the direction a
row so held fixes.  Additive and defaulted to ``None``: exactly off, the
table every earlier document built.  An older build refuses a document
carrying either key.

0.52 → 0.53 (yue-here/rietx issue #193, the time-of-flight readers and
axis): ``PatternData.two_theta`` becomes ``list[float] | None`` beside a new
``PatternData.tof`` (µs), exactly one of the two set; ``Instrument.source``
gains a third arm, ``TOFSource`` (``kind="neutron_tof"``: DIFC/DIFA/TZERO/
DIFB, the bank angle, ``ProfileTOF`` and ``IncidentSpectrum``).  Not purely additive: a
consumer that read ``two_theta`` as always present must now ask
``PatternData.axis``.  Every stored document loads unchanged — each has a
``two_theta`` — and a 2θ pattern serializes apart from the new nulls, and
refines, exactly as before.  A ``neutron_tof`` source is read and never
refined in this build.

0.53 → 0.54 (WP-1912): ``Phase.floating_origin`` gains ``"centroid"``, the
restraint of Flack & Schwarzenbach (1988) on a weighted centroid of the
phase's sites in place of a hold on one.  Additive: no existing document
carries the value, and an older build refuses one that does.

0.54 → 0.55 (WP-1325): ``RefinementResult.parametric``, a list of
``ParametricCoefficient`` — the coefficients of a joint fit's parametric
declarations, in user units at each declaration's reference — beside the
two declaration models ``CoordinateTable`` and ``ParametricTie``
(``schemas/parametric.py``) the joint path now takes.  Additive and
defaulted to ``None``, "nothing declared", which every earlier result is;
an older build refuses a result carrying the field.

0.55 → 0.56 (WP-1325): ``RefinementResult.parametric_form``, one
``ParametricFormTest`` per parametric declaration — whether the data
rejects the declared form, by a score test at the answer.  Additive and
defaulted to ``None``, as ``parametric`` is; an older build refuses a
result carrying the field.

0.56 → 0.57 (WP-1960): ``Phase.texture``, a ``SphericalHarmonicTexture``
(an even ``order`` and a name → ``Parameter`` map of coefficients), and
``RefinementResult.texture``, one ``PhaseTexture`` per textured phase.
Additive and defaulted to ``None`` and empty, so every stored document
loads and refines as before; an older build refuses either.

0.57 → 0.58 (WP-1810): ``RigidBody.riding``, the body atoms that are riding
hydrogens, and the CIF ``_atom_site_refinement_flags_posn`` /
``_atom_site_calc_flag`` columns a phase with a body now writes.  Additive.

0.58 → 0.59 (WP-1325): ``RefinedParameter.equations``, the parametric
equations whose coefficients set a row; ``ParametricFormTest.n_subset``,
the subset's size beside the patterns tested; ``ParametricFormTest``'s
``dof``/``statistic``/``cut`` moved into two ``ParametricFormReading``s,
``tied`` and ``others_freed``, each with a ``p_value``;
``RefinementResult.parametric_equations``, each equation as resolved with its
coefficients' covariance; ``RefinementResult.parametric_form_joint``, the
form test of every tested equation at once, ``None`` below two.
``ParametricFormTest.rejected`` is the ``others_freed`` reading's verdict
where there is one, and ``ParametricFormTest.provisional_on`` names the
other rejected equations; every reading divides by χ²_red alone.
``equations`` and ``parametric_equations`` default to
``None``, "not recorded", so an older result opens and claims nothing; the
form-test fields are required and the old ones gone, ``parametric_form``
being unreleased.  The declaration model is ``ParametricEquation``, which
1.9.0 called ``ParametricTie`` (no alias), and the field naming it is
``equation`` on ``ParametricCoefficient``, ``ParametricFormTest`` and
``RefinedParametricEquation``; ``ParametricCoefficient`` still reads the
0.55 key ``tie``, so a 1.9.0 result opens and is written back as ``equation``.
``ParametricValue``, built on demand and never stored, carries
``provisional_on`` and ``joint_rejected`` beside ``form_rejected``.

Also in 0.59, one number a release cycle (indexing C4): ``CellCandidate.n_search_unindexed`` and
``.unindexed_two_theta``, the search's acceptance as an output (the inlier
rule replaces the absolute ``n_unindexed`` cap, which a ``SearchSpecSpec``
still accepts as a declared int, its default now ``None``).  Additive and
defaulted to ``None``, "not computed", the 0.25 → 0.26 rule.

Also in 0.59 (WP-2002, B8): ``StageResult.cell_reset``, the free cell
parameters a stage put back at its starting values after their phase's cell
left the safety window.  Additive and defaulted to ``None``, the 0.25 → 0.26
rule; all three runners write a list on every stage.

Also in 0.59 (WP-2002, B14): ``StageResult.collapsed``, the free parameters
a stage restored to its starting values and held after its first solve found
them flat (WP-1301's collapse restore).  Additive and defaulted to ``None``,
the 0.25 → 0.26 rule; all three runners write a list on every stage.  And
``StageResult.seeded`` gains a second writer, ``Stage.strain_seed``'s
Stephens rows, with no change of type.

Also in 0.59 (WP-2002, B2): ``RefinedParameter.interval``, the profile
interval of a moment angle the stationary-angle test left out of the
covariance.  Additive and defaulted to ``None``, "not computed", the
0.25 → 0.26 rule; a single fit writes it on exactly those rows.

Also in 0.59 (WP-2002, B1): ``PlanSpec.phase_support_sigma``, the
absent-phase hold's threshold, defaulting to the 3σ every fit used, so a
stored plan loads and runs as before; ``None`` switches the hold off.  An
older build refuses a plan carrying it.

Also in 0.59 (WP-2002, B4): ``RefinedParameter.stderr_uncorrected``, the
esd without the Bérar-Lelann factor, as GSAS-II and FullProf print it.
Additive and defaulted to ``None``, the 0.25 → 0.26 rule; both fit
builders write it on every row that has an esd.

Also in 0.59 (WP-2002, B1): ``NodeAction.phase_support_sigma`` and
``.correlation_guard``, the two plan settings a stage ran at, so a
cherry-pick replays them.  Additive and defaulted to the 3σ and 0.98 the
package defaulted to before them (a plan's own guard went unrecorded), the
0.4 → 0.5 rule for ``NodeAction.ftol``; both stage runners write them on
every stage node.

Also in 0.59 (WP-2002, the sixth round's Q1 and Q2):
``PlanSpec.closing_window_tol``, the closing stage's window area fraction,
defaulting to 1e-3, so a stored plan gains a closing stage on its next run;
``None`` runs as before.  And ``NodeAction.window_area_tol``, the fraction a
stage ran at, defaulting to ``None`` (the compiler default every earlier
node ran at), the same rule.  And ``StageResult.n_lapack_fallbacks``, the
decompositions a stage repeated with LAPACK's second driver, defaulting to
0, which every earlier stage took.

Also in 0.59 (WP-1958, #954): ``QuantitativePhaseAnalysis.unmeasured_phases``,
the phases with no reflection in the fitted range, and
``PhaseQuantity.weight_fraction`` widened to ``None`` for them, the others
normalised over the phases seen.  Additive and defaulted to the empty list,
the 0.25 → 0.26 rule; an older build refuses a row whose fraction is ``None``.
And ``QuantitativePhaseAnalysis.unmeasured_held`` (which of those a stage held
rather than found lineless) and ``NodeMetrics.held_scale_phases`` (the held
scales a node's replay reads), both defaulting to the empty list.

0.59 → 0.60 (WP-2042): ``RefinementResult.radiation`` and
``HistogramResult.radiation``, the source's kind and line wavelengths a
fit used, which ``result.plot()`` names on its 2θ axis.  Additive and
defaulted to ``None``, "not recorded", the 0.25 → 0.26 rule; both fit
builders write it on every result and every histogram.
0.60, C3 (issue #916), same cycle as the 0.60 above: ``LeBailValidation.predicted_but_absent_uncancellable``,
``.predicted_but_absent_uncancellable_in_window``, ``.absent_source`` and
``.n_lines_screened``,
the line screen's counts beside the one it replaces; ``SupercellCheck.relation``,
whether the parent is a sublattice or only indexes a subset of the lines.
Additive, every new field defaulted to the reading an earlier document had
(``None`` = not counted, ``"fitted_background"``, ``"sublattice"``).

Also in 0.60 (#939): ``ExtinctionScreen.prefit_rwp`` and
``ExtinctionScreen.reference_rwp_net``, the cell-free Le Bail's Rwp and the
reference fit's background-subtracted Rwp, and ``"unreliable"`` as a
``status`` value.  Additive and defaulted to ``None``, the 0.25 → 0.26 rule.

Also in 0.60 (WP-2033): ``ExtinctionPrior.z``, ``.density``, ``.formula`` and
``.ordered``, ``ExtinctionCandidate.exclusion_reasons``, ``.special_positions``
and ``.count_notes``, and ``ExtinctionScreen.z``, ``.z_from_density`` and
``.z_candidates``: the content per cell a caller declares and what the screen
says of it.  Additive, every one defaulted to ``None`` or empty, the 0.25 → 0.26
rule.

Also in 0.60 (WP-2047): ``StageResult.window_loss`` and
``NodeMetrics.window_loss``, the share of the Bragg intensity a stage's
frozen windows dropped at its answer.  Additive and defaulted to ``None``,
"nobody looked", the 0.25 → 0.26 rule; all three runners write it on every
stage, and ``Refinement._record`` on every stage node.

Also in 0.60, one number a release cycle (WP-1809): ``PlanarityRestraint`` joins the ``Restraint``
union, and ``RestraintRow.kind`` gains ``"planarity"``.  Additive: no
existing document carries either, and an older build refuses one that does.

Also in 0.60 (WP-2003): ``SeriesEntry.seeded_from`` and ``SeriesEntry.floored``,
where each warm start came from and which moments reached it at their floor,
additive and defaulted to ``None`` and the empty list; and
``SeriesResult.discontinuities`` replaced by ``SeriesResult.steps``, with
``SeriesStep.size_esd`` and ``.cold_ratio``.  Not additive: the flagged pairs
cannot be rebuilt as every step, so a document's ``discontinuities`` key is
dropped at read (``SeriesResult``'s ``mode="before"`` validator) and its
``steps`` reads ``None``, "not recorded".

Also in 0.60 (WP-2003, C1): ``SeriesEntry.rwp_fence`` replaced by
``SeriesEntry.rwp_over_median``, the kept attempt's Rwp over the accepted
median with no threshold.  Not additive: the factor that scaled the old
limit is not on the entry, so an entry's ``rwp_fence`` key is dropped at
read (``SeriesEntry``'s ``mode="before"`` validator) and its
``rwp_over_median`` reads ``None``, "not recorded".

Also in 0.60 (WP-2003, C6): ``SeriesResult.code_counts``, a
``SeriesCodeCount`` per per-pattern code and path with its count, the
series length and the worst level.  Additive and defaulted to ``None``,
"not recorded", the 0.25 → 0.26 rule; ``SequentialRefinement.fit`` writes
it on every series.  ``SEQUENTIAL_PERSISTENT_FINDING``, the threshold it
replaces, is gone, so a document carrying one still reads.

Also in 0.60 (WP-2003, C5): ``SeriesResult.direction_gaps``, a
``DirectionGap`` per path and pattern under ``direction="both"``.  Additive
and defaulted to ``None``, "not compared"; ``SequentialRefinement.fit``
writes it whenever the two chains were compared.
``SEQUENTIAL_PATH_DEPENDENT`` is gone, and ``SEQUENTIAL_PATH_CHECK_NOT_RUN``
takes the ``warning`` half of ``SEQUENTIAL_PATH_CHECK_INCOMPLETE``; a stored
INCOMPLETE at ``warning`` still reads as not run.

Also in 0.60 (WP-2030): ``IndexingResult.formula`` and ``.temperature``, the
formula and temperature read, and ``PeakList.instrument_undeclared``,
the instrument blocks the picker found at default on a lab source.  Additive
and defaulted to ``None``, "not recorded", the 0.25 → 0.26 rule;
``index_pattern`` writes the first two on every result, ``pick_peaks`` and
``fit_peaks`` the third on every list.  Part 2 added
``CellCandidate.formula_units``, the units a cell holds by Hofmann's
volumes, written by ``index_pattern`` when a formula is given and ``None``
otherwise (additive, the same rule); ``INDEX_Z_NOT_INTEGER``, which judged
that number, is gone, so a document carrying one still reads.

Also in 0.60 (WP-1419 C3a): ``Phase.distortion_modes``, a child stated as
its parent plus absolute mode amplitudes (``DistortionModes``: the parent
group, the transform, the reference metric, one base position per atom and
a ``DistortionMode`` per mode with ``amplitude: Parameter``).  Additive and
defaulted to ``None``, exactly off, the 0.25 → 0.26 rule; written by
``displacive_statement``.  An older build refuses a phase carrying it.

Also in 0.60 (WP-2011): ``LeBailValidation.mode``, additive, its default
``"lebail"`` being what every record written before it ran.

Also in 0.60 (#939's follow-ups): ``ExtinctionScreen.perfect_fit_rwp_net``,
what that Rwp would read for a fit leaving only the noise, √(N/(N+S)).
Additive and defaulted to ``None``, the same rule.

Also in 0.60 (WP-1815): ``GeometryTable.torsions``, a ``GeometryTorsion``
per torsion over bonded chains (four labels, indices and symmetry codes, the
angle in (−180°, 180°] and its two esds), defaulted to ``None``, which an
older table reads as "not listed" (``[]`` is "listed, none found"); and ``TorsionRestraint`` joins the
``Restraint`` union, ``RestraintRow.kind`` gaining ``"torsion"``.  Additive:
no existing document carries either, and an older build refuses one that
does.  ``GeometryRequest`` is an argument and is never stored.

Also in 0.60 (WP-1419 C4a): ``RefinementResult.distortion_totals``, one
``DistortionTotal`` per irrep block of a phase on mode amplitudes (A_τ, its
esd and label, T², ``driving`` (``None`` where the record's parent
operations miss its reference structure), the sign convention, the largest
displacement), additive and defaulted to ``None`` where no phase carries
``distortion_modes``.

Also in 0.60 (#941's follow-ups): ``LeBailValidation.n_lines_screened_in_window``,
``.predicted_but_absent_density_in_window`` and
``.predicted_but_absent_excess_in_window``, the windowed count's density and
its excess over the run's cleanest candidate.  Additive and defaulted to
``None``, the 0.25 → 0.26 rule.

Also in 0.60 (#1263): ``SupercellCheck.p0_power``, the floored chance rate
the power check read, beside a ``p0`` that is now the seen test's own.
Additive and defaulted to ``None``.

Also in 0.60 (WP-1334): ``StageResult.rwp``, the stage's Rwp at its answer on
its own frozen compile, the number ``stage_end`` already emitted.  Additive
and defaulted to ``None``, "a result stored before the field", the 0.25 →
0.26 rule; all three runners write it on every stage.

Also in 0.60 (WP-1334): ``StageResult.termination``, which test ended the
solve, the token ``stage_end`` already emitted; ``slow_descent`` is the LM
driver's new one (``optimize.lm.SLOW_DESCENT_ESD``).  Additive and
defaulted to ``None``, the same rule.

Also in 0.60 (WP-1991, Yue's ruling of 2026-11-01): a ``SeriesResult``'s
paths read one series numbering, matched by phase name and atom label
(``SeriesResult.phase_names``/``.atom_labels``), and
``SeriesEntry.pattern_paths`` names each pattern's own path where it
differs.  Additive and defaulted to ``None``: a document written before the
fields stores each pattern's own paths, and nothing stored the names to
translate them, so it opens as written.

Also in 0.60 (WP-2013): ``HumpComponent.position`` is required of a caller,
where it defaulted to 0.0.  A stored document that omits it still opens, at
that 0.0, through the readers ``migrate.STORED_DOCUMENT_READ_POINTS`` names.

0.60 → 0.61 (WP-1944): ``Phase.extinction`` is ``Parameter | None`` and
defaults to ``None``, "not declared", where it defaulted to a ``Parameter``
at 0.  ``None`` has no table entry, so no plan can free it.  A file written
before 0.61 opens unchanged: its stored block reads as a declaration, and
the structural plan's extinction stage still frees it.  A phase that
declares none now stores ``null``, which 1.11.0 refuses:
``Phase`` raises a ``ValidationError``, and ``Project.open`` stops at
"malformed history record".  So a structure or a ``.rex`` project written
here does not open there.

Also in 0.61 (WP-2030 part 3): ``IndexingControls.formula`` and
``.temperature``, the specimen's formula a project stores for its indexing
run.  Additive and defaulted to ``None``; an older build refuses a document
carrying either key.

Also in 0.61 (WP-1542): ``StageSpec.lebail_tol``, ``NodeAction.lebail_tol``,
``StageResult.lebail_cycles_run`` and ``StageResult.lebail_settled``, all
additive.  ``NodeAction``'s two Le Bail defaults stay at three cycles and no
test, so a stored node reads as what it ran, while ``StageSpec`` moved to
25 000 and 1e-7.  A stored plan naming ``lebail_cycles: 3`` reads that as a
cap: it runs the same three cycles and reports ``LEBAIL_CYCLES_AT_CAP``.

Also in 0.61 (WP-1964, the maintainer's rulings of 2026-11-05):
``ParametricEquation.basis`` gains ``"expression"``, with
``ParametricEquation.expression``, the formula's text, and
``ParametricEquation.target`` may be ``None``, an intermediate a later
formula names.  Additive and defaulted, the 0.25 → 0.26 rule.  And
``Parameter.expr``, which only ever held ``None``, leaves the schema: a
stored ``"expr": null`` is dropped at read (``Parameter``'s ``mode="before"``
validator), so every file written before opens unchanged.  A parameter
written here carries no ``expr`` key, which 1.11 reads as ``None``; a
result or project declaring a formula does not open in 1.11 or earlier.
``PROJECT_FORMAT_VERSION`` does not move: the ``.rex`` layout is unchanged.

Also in 0.61 (WP-2076): ``ExtinctionCandidate.tested_hkl`` and
``.tested_two_theta``, the testable forbidden positions a class was scored
on.  Additive and defaulted to empty, the 0.25 → 0.26 rule; an older build
refuses a screen carrying either key.

Also in 0.61 (WP-2118): ``TieSpec.expression``, a user tie declared as a
formula over named variables (``Refinement.tie(path, expression=...)``).
Additive and defaulted to ``None``, a linear tie, the 0.25 → 0.26 rule; so
every stored tie opens as the linear tie it was.  An older build refuses a
document carrying the key.

Also in 0.61 (WP-1419, C2): ``Phase.parent_cell``, a ``ParentCell`` (the
parent's ``space_group``, the parent → child ``transform``, the parent's
``cell`` and one ``strain`` amplitude per Γ strain the child's group
allows), which makes the child's six cell parameters derived and locked.
Additive and defaulted to ``None``, the 0.25 → 0.26 rule, so every stored
document loads and refines as before; an older build refuses a phase
carrying it.

Also in 0.61 (WP-1952, WP-2002 B5 and B14): ``PatternData.nonpositive_sigma``
(``"exclude"`` or ``"poisson"``, default ``"exclude"``), what a σ ≤ 0
becomes, and ``RefinementResult.sigma_rule`` / ``HistogramResult.sigma_rule``,
a ``SigmaRule`` of three counts.  Additive and defaulted, the 0.25 → 0.26
rule; an older build refuses a document carrying either key.  The default
moves no stored value but moves a fit: a σ ≤ 0 used to weigh about 10⁶ times
its neighbours and now leaves the fit.

0.61 → 0.62 (WP-2107, the maintainer's ruling of 2026-11-19):
``Phase.peak_equations`` and ``Instrument.peak_equations``, lists of
``PeakEquation`` (``target``, ``expression``, ``coefficients``).  Additive and
defaulted to empty, the 0.25 → 0.26 rule, so every stored document loads and
refines as before.  A bump rather than "also in 0.61" because 1.12.0 shipped
0.61: a 1.12 build refuses a phase or instrument carrying the key, and the
version now says why.

Also in 0.62 (WP-2081): ``SeriesEntry.held_values``, every path the
caller held on a pattern with the value it was held at.  Additive and
defaulted to ``None``, the 0.25 → 0.26 rule; an older build refuses an entry
carrying the key.

Also in 0.62 (WP-2152): a phase's ``PeakEquation`` may read ``wavelength``,
the emission line's λ in Å, beside ``h`` … ``two_theta``.  A build without the
name refuses a stored equation that reads it, as "neither a coefficient nor a
reflection name".  A coefficient named ``wavelength`` was legal and is now
refused as the reflection's name; no test, example or fixture declared one.
No new number: 0.62 is unreleased, so the change takes a line under it (the
rule above the constant).  ``capabilities().expression_grammar_version`` does
not move either.  The grammar parses any name, and the names a peak equation
binds belong to the schema (``schemas.peak_equation.REFLECTION_NAMES``).
WP-2107 moved the grammar for its two functions and the schema for its names.

Also in 0.62 (WP-2317, ruling R7): ``StageResult.window_refit_loss`` added.
A stage that a later stage refits now sizes its windows' movement slack from
the position parameters it can move (``forward.WINDOW_MOVE_FWHM``, at most the
old 0.3°), and every stage of ``Refinement``'s runners re-solves once on fresh windows when its frozen ones dropped
more than its window fraction at its answer.  The field is the loss that
triggered that refit, and ``None`` where none ran.  The ``stage_end`` event
carries it too, an additive field on an existing kind.
``NodeAction.movement_slack`` records whether a stage ran on those sized
windows, so ``replay`` recompiles the model the stage solved; ``False`` is
the uniform slack every older node ran, so an old node replays as before.

Also in 0.62 (WP-2315): ``ReflectionState.merged_groups``, a list of
``MergedGroup`` (``hkl``, ``intensity``, ``stderr``): the reflections a Pawley
fit refined as one intensity because their d agree in every cell of the space
group, with the measured sum and its esd.  Additive and defaulted to ``None``,
the 0.25 → 0.26 rule; an older build refuses a node carrying the key.  In the
same change a member's ``ReflectionState.stderr`` row reads ``inf``, the
unmeasured convention, where it read a finite esd.

Also in 0.62 (WP-2317, ruling R6): ``PlanSpec.shift_over_esd_tol``,
``StageResult.shift_over_esd_tol`` and ``NodeAction.shift_over_esd_tol``, and
the ``termination`` word ``"shift_over_esd"``.  The plan field defaults to
0.1, so a stored plan without the key takes the new stop on its next fit; the
two record fields default to ``None``, the stop every older stage ran, so an
old node replays as before.  An older build refuses a document carrying any
of the three keys.

Also in 0.62 (WP-2304): ``PatternData.diagnostics``, what the reader repaired
or noticed in the file.  Additive and defaulted to empty, the 0.25 → 0.26
rule; an older build refuses a pattern carrying the key.  It is in no
fingerprint.

0.62 → 0.63 (issue #193, the time-of-flight profile, spectrum and
corrections), the first change after 1.13.0 shipped 0.62: a bank is **refined**, the forward half of the 0.52 → 0.53
entry, and five observable changes land together because they are one
feature.
(a) the **result's** abscissa: ``RefinementResult.tof`` added (µs), and
``RefinementResult.two_theta`` becomes optional, defaulting to ``None``
rather than to ``[]``.  ``HistogramResult`` is unchanged: a joint fit
refuses a bank, so nothing would write a histogram's flight time, and the
field arrives with the joint bank fit (T-5) that writes it.  A consumer reading
``result.two_theta`` unconditionally now has a ``None`` case — and not only
on a bank: a result built without curves used to report an empty list,
which reads as "measured nothing on an angular axis", and now reports
``None``, "carries no curve" (the WP-1076 honest-empty-state rule).  A
validator refuses a result carrying both abscissae.
``RefinementResult.axis``/``.axis_unit``/``.x()`` mirror ``PatternData``'s,
with a third ``axis`` answer, ``None``, for a curve-less result; ``ticks``
is stated to be on the result's own abscissa (µs on a bank).
(b) ``PatternData.intensity_basis``, ``Literal["counts", "density"] | None``
defaulting to ``None`` ("the file did not say"): on a bank a ``"counts"``
pattern has its calculated Bragg sum multiplied by the channel width it
measures from its own abscissa, a ``"density"`` one by nothing, and ``None``
is refused by name before any work (``schemas.pattern.require_intensity_basis``;
the reader's ``PATTERN_INTENSITY_BASIS_UNKNOWN`` says so at read).
The readers set it only where the file declares it.
(c) what varies with λ inside one bank is evaluated: the declared incident
spectrum per channel, and specimen absorption and Sabine extinction per
reflection, so a declared ``phases.*.extinction`` (WP-1944's opt-in) is
refinable on a bank.
(d) a phase's four sample widths are refinable on a bank, and the size
pair changes unit **there only**: ``lor_size`` holds K/L in Å⁻¹ and
``gauss_size`` its square, because a white beam states no λ.
(e) ``compile_tof_model`` refuses a Lorentzian width polynomial
γ(d) = gam0 + gam1·d + gam2·d² that goes negative over the fitted d range,
by name — the twin of the σ²(d) check.
**No constant-wavelength number moves**: every new field is read by the
flight-time forward model and by nothing else.

Also in 0.63 (WP-2155): ``Table1D`` added, and ``Instrument.tables`` and
``Phase.tables``, each a mapping from a name to a ``Table1D``, defaulting to
empty.  A peak equation calls a table by that name.  Additive: a document
written before has no tables and loads as it did, and an empty mapping builds
the model it always built.  A document that holds a table is refused by a
release before this one (``extra="forbid"``).

Also in 0.63 (issue #193, the staged Lorentzian window tolerance):
``PlanSpec.intermediate_lorentz_window_tol``, defaulting to 1e-2, and
``StageSpec.lorentz_window_tol``, defaulting to ``None`` ("take the plan's"):
the per-side area fraction a bank's pseudo-Voigt windows may leave outside
in the Lorentzian component, in every declared stage but the last, the last
and the closing stage staying at ``forward_tof.TOF_WINDOW_AREA_TOL``; and
``StageResult.lorentz_window_tol`` and ``NodeAction.lorentz_window_tol``,
what a stage ran at and was handed, defaulting to ``None`` ("no Lorentzian
window sized", and on the node the answer tolerance).  Additive: a record
written before reads ``None``, and a plan document without the key takes
the 1e-2 schedule, as one without ``intermediate_ftol`` took 1e-6 at
0.4 → 0.5.  That default moves a bank's pseudo-Voigt answer by at most
0.006 esd, ``None`` restores its windows bit for bit, and no
constant-wavelength or Gaussian-branch number moves.  ``Refinement.fit``
and ``run_stage`` write both records on every stage.

Also in 0.63 (WP-2329, the hkl of each absent line):
``LeBailValidation.predicted_but_absent_hkl``, the reflection each entry of
``predicted_but_absent_two_theta`` is, paired with it by index and checked
to the same length.  A line the screen merged carries its first member.
Additive and defaulted to ``None``, the 0.25 → 0.26 rule, so a record
written before reads "not recorded"; an older build refuses a record
carrying the key.  ``validate_by_lebail`` writes it on both of its paths.

Also in 0.63 (#562 S2b, WP-1997): ``Capabilities.solve_engines``, the
structure-solution engines the build registers.  Additive and defaulted to
an empty list, the same rule.  The solver stays unexported, so
``SolutionResult``'s own schema move waits until it is exported.

Also in 0.63 (WP-1814): ``RigidBody.zmatrix``, a list of ``ZLine`` (an atom
label or ``None`` for a dummy, its reference lines and its ``r``, ``angle``
and ``dihedral`` as refinable ``Parameter``s), and ``RigidBody.zmatrix_origin``
(c₀, the Z-frame point the template is measured from).  Additive and
defaulted to an empty list and the Z-frame origin, the 0.25 → 0.26 rule, so
every stored body loads as the constant template it was; an older build
refuses a body carrying either key.  And ``SeriesResult.dihedral_paths``, the
paths a run's models make dihedrals, which ``moved_paths`` wraps beside
``.angle_paths``.  Additive and defaulted to ``None``, "not recorded", the
0.25 → 0.26 rule;
``SequentialRefinement.fit`` writes it on every result (``[]`` with no Z
body), so an older build refuses every series result this one writes.

Also in 0.63 (WP-1419, the numbers a block test rests on): ``DistortionBlockTest``
gains ``status_restricted``, ``status_full`` and ``chi2_ordered`` (as
``FreedComparison`` spells them), ``max_shift_over_esd_restricted`` and
``max_shift_over_esd_full``, ``collinearity`` and ``collinearity_partners``;
``DistortionRestart`` gains ``tests_before``, ``a_tau`` (a list of
``DistortionAmplitudeChange``), ``jump``, ``status_after`` and
``max_shift_over_esd_after``; ``DistortionBlockTests`` gains ``untested`` (a
list of ``DistortionUntested``), ``reduced_retests`` (a list of
``DistortionReducedRetest``), ``reduced_to`` and ``reduced_child``.  The
statuses, ``chi2_ordered``, ``tests_before``, ``jump`` and ``status_after`` are
required, so a record written before 0.63 does not load into a 0.63 build; the
record is the answer to one call and is not stored in a project.

Also in 0.63 (#1395's review): ``SeriesResult`` refuses two patterns, across
``entries`` and ``failures``, under one name, the label or the index where the
label is empty, which is how every series diagnostic's ``where`` names its
pattern.  No field moves; a stored series that gives two patterns one name no
longer loads, and the error names both.  A run never wrote one except through
the ``unique_labels`` collision fixed in the same change.

Also in 0.63 (WP-1340): ``PhaseQuantity.mole_fraction``,
``.mole_fraction_stderr``, ``.mole_fraction_formula_unit``,
``.mole_fraction_formula_unit_stderr`` and ``.z_source``;
``QuantitativePhaseAnalysis.formula_unit_withheld``; and
``Phase.formula_units``, a caller-declared Z read only by QPA.  Additive and
defaulted to ``None``, the 0.25 → 0.26 rule: a result stored before reads
as "not computed"; an older build refuses a document carrying any of them.

Also in 0.63 (WP-2075): ``RefinementResult.fit_range``, the file's range,
the limits and excluded regions asked for and applied, and what lies past
each cut (:class:`~rietx.schemas.results.FitRange`).  Additive and defaulted
to ``None``, the 0.25 → 0.26 rule, and left ``None`` by a time-of-flight
bank's fit (its cuts are in microseconds, the record in 2θ degrees); an older
build refuses a result carrying the key.

Also in 0.63 (WP-2080):
``SeriesEntry.warm_gof_over_seed``, the first warm
attempt's GoF over its seed pattern's, a record that triggers nothing.
Additive and defaulted to ``None``, the 0.25 → 0.26 rule; an older build
refuses an entry carrying the key.

Also in 0.63 (WP-2073, the maintainer's acceptance of 2026-11-17):
``PhaseQuantity.support_sigma`` and ``PhaseQuantity.conditional_on``, what a
fraction rests on, ``QuantitativePhaseAnalysis.esd_basis`` (where an esd came
from when ``Refinement.qpa`` was handed a covariance), and
``QPATrajectory.support_sigma`` /
``.conditional_on`` / ``.unconstrained`` per point.  Additive and defaulted
(``None``, empty), the 0.25 → 0.26 rule: every stored result opens with
the fields unmeasured; an older build refuses a document carrying them.

Also in 0.63 (WP-2015): ``Geometry.kind`` gains ``"unstated"``, the new
default, where a hand-built geometry was ``"debye_scherrer"``.  A stored
document that omits the key (or the whole geometry) reads at the old
``"debye_scherrer"`` through the same readers.  Every writer here writes
the key, so only a hand-written file meets this.  The new field
``RefinementResult.instrument_at_defaults`` is additive and defaults to
``None``, "a result stored before the field".

Also in 0.63 (WP-1453, option 1, the maintainer's ruling of 2026-11-21 on
PR #1594): ``SeriesResult.direction_costs``, a ``DirectionCost`` per pattern
under ``direction="both"``: each chain's least-squares cost S_y, the signed
gap and the gap over the lower cost, which chain is lower, both
free-parameter counts and both kept rungs.  Additive and defaulted to
``None``, the 0.25 → 0.26 rule, so every stored series loads as before and
reads ``None`` ("not recorded"); an older build refuses a series carrying the
key.

Also in 0.63 (WP-1419 C3b, Yue's review of #1533): ``Phase`` refuses a phase whose ``distortion_modes``
and ``parent_cell`` name different parent groups, or whose two transforms
differ by more than a parent lattice vector (``_one_parent_in_both_records``).
A construction that used to succeed and now doesn't is a bump (the 0.17
rule): a stored document whose two records disagree no longer opens.
``displacive_statement`` never writes such a pair.  No field is added.

Also in 0.63 (WP-1419 C3b): ``ParameterRow.carried_by``,
the paths that move and so refine a ``Phase.parent_cell`` child's derived cell row.
Additive and defaulted to ``None``, the 0.25 → 0.26 rule.

Also in 0.63 (WP-2329, a failed check measures nothing):
``LeBailValidation.predicted_but_absent``, ``unmatched_observed``,
``predicted_but_absent_two_theta`` and ``unmatched_observed_two_theta``
become optional, defaulting to ``None`` rather than to 0 and ``[]``.  A
check whose fit raised (``status="failed"``) writes ``None`` for all four,
and so does ``CandidateEvidence`` for its two counts: 0 and ``[]`` read as
"checked, none absent", which nothing measured (the WP-1076
honest-empty-state rule, as 0.63's ``RefinementResult.two_theta``).  A
check that ran writes all four as before, so no count moves.  A record
written before still loads, and its failed checks still read 0.  A consumer
reading a count or a list unconditionally now has a ``None`` case.

Also in 0.63 (WP-2321, the maintainer's ruling A of 2026-12-02):
``Phase.intensities``, ``"structure"`` or ``"pawley"``, where a phase's
per-reflection intensities come from. A ``"pawley"`` phase is fitted by
Pawley beside the phases a ``fit(mode="rietveld")`` fits from their
structure. Additive, defaulted to ``"structure"``, so a phase written before
reads as it always fitted; an older build refuses a phase carrying the key.
Beside it ``QuantitativePhaseAnalysis.structure_free_phases``, the subset of
``unmeasured_phases`` left out because the phase is fitted by Pawley; empty
by default, the ``unmeasured_held`` precedent.

Also in 0.63 (WP-2321, PONKCS; Scarlett & Madsen 2006): ``Phase.intensities``
gains ``"extracted"``, a phase whose |F|² is held from an earlier Pawley fit
while its scale refines, and ``Phase.extracted_intensities``, the
``ExtractedIntensities`` table it holds (``hkl``, ``f_squared``, and the
calibrated ``cell_mass`` with its ``cell_mass_stderr`` and ``calibration``
record), present exactly when the value is ``"extracted"``.
``PhaseQuantity.cell_mass_calibration`` names the calibration a phase's Z·M·V
came from, ``None`` for a phase summed from its atoms. A new result type,
``CellMassCalibration``, is what ``Refinement.calibrate_cell_mass`` returns.
All additive and defaulted, so nothing written before reads differently. A
calibrated phase reports ``PhaseQuantity.z`` and ``.molar_mass`` as ``None``.
``PhaseQuantity.weight_fraction_calibration_stderr`` is the esd a fraction
takes from a calibrated cell mass, beside ``weight_fraction_stderr`` and never
added to it; on every measured phase of a fit holding a calibrated phase,
``None`` otherwise (ruled 2026-12-02).

Also in 0.63 (the parent reference, the maintainer's ruling of 2026-12-04):
``DistortionTotal.reference_strain`` and ``DistortionTotal.reference_strain_esd``,
the Γ1 strain per parent axis between the refined ``Phase.parent_cell`` and
the record's ``DistortionModes.reference_cell``, with its esds.  Additive and
defaulted to ``None`` (a phase with no ``parent_cell``); no stored record
changes, ``reference_cell`` being already the reference.

Also in 0.63 (WP-2249, Yue's ruling of 2026-12-03): ``IndexCaveat`` loses
``volume_unphysical`` and gains ``volume_too_small`` and ``volume_too_large``,
one per cause the old member named, in ``CellCandidate.confidence_caveats``
and ``CaveatEvidence.name``.  A record written before still loads: a
``mode="before"`` validator on ``CellCandidate`` and ``CandidateEvidence``
reads the old name as the side the record's own volume names.  An older build
refuses a record carrying either new name.

Also in 0.63 (WP-2317, the maintainer's ruling R10 of 2026-12-02):
``StageResult.pawley_regrouped``, the count of Pawley intensities whose
overlap group or on-data flag a stage's first solve changed, where the stage
was compiled again at that answer and solved once more.  Additive and
defaulted to ``None``, the 0.25 → 0.26 rule; an older build refuses a record
carrying the key.  The ``stage_end`` event carries it too, an additive field
on an existing kind.  ``Refinement.fit`` and ``run_stage`` write it.

Also in 0.63 (WP-2305): the joint fit says pattern where it said histogram.
``RefinementResult.histograms`` is ``RefinementResult.patterns``, its type
``HistogramResult`` is ``PatternResult``, ``RefinementResult.for_histogram`` is
``for_pattern``, and ``StageResult.unreached_histograms`` is
``unreached_patterns``.  A joint fit's per-pattern dot-path scope ``hist.N.`` is
``pattern.N.`` in every row, ``where`` and glob, and a caller's path or glob
that still starts with ``hist.`` raises naming its ``pattern.`` spelling.  A
result JSON written before reads the two old field names into the new ones
(``results._fold_renamed``), and its ``hist.N.`` paths as ``pattern.N.``
(``results._rescope_legacy_paths``); an older build refuses a result carrying
the new names.  ``capabilities().features["multi_histogram"]`` is
``features["joint_refinement"]``.  The joint fit's ``fit_start`` and
``stage_start`` events carry ``patterns`` and ``pattern_index`` in their open
``data`` dict, so ``EVENT_SCHEMA_VERSION`` does not move.

Also in 0.63 (WP-2062, Yue's ruling of 2026-12-04): the indexer's cell check is
named for the Pawley fit it runs.  ``LeBailValidation`` is ``PawleyValidation``,
``CellCandidate.lebail`` is ``pawley``, and ``CandidateEvidence.lebail_status``
and ``lebail_rwp`` are ``pawley_status`` and ``pawley_rwp``.  A record written
before still loads: a ``mode="before"`` validator on ``CellCandidate`` and
``CandidateEvidence`` reads each old key under its new name, and an explicit
new-name value wins, as in every renamed field's migration.  ``PawleyValidation.mode`` keeps its default ``"lebail"``,
so a record from before 0.60 still reads as the Le Bail fit it was.  An older
build refuses a record carrying a new key.

Also in 0.63 (#2020, Yue's decision of 2026-12-06): ``DistortionTotal.driving``
is ``DistortionTotal.primary``, the word ``IrrepModes.primary`` uses for the same
test.  A result written before reads its ``driving`` key as ``primary``
(``results._fold_renamed``), and an explicit ``primary`` wins; the attribute
``driving`` raises naming ``primary``.  An older build refuses a result carrying
the new key.  ``DistortionCandidate.driving``, the irrep a candidate was built
from, keeps its name.

Also in 0.63 (WP-2324, the monochromator box): ``ProfileTCHZ.box_a`` and
``ProfileTCHZ.box_b``, the constant and tan θ terms of the full width
|box_a + box_b·tan θ| (deg 2θ) of a centred box every constant-wavelength
line is convolved with.  Opt-in ``Parameter | None`` fields, absent by
default, so an instrument written before reads as it always fitted and its
parameter table, residual and Jacobian are unchanged bit for bit; a declared
coefficient takes 0.0, the unit ``deg`` and the bounds [−180, 180] where it
leaves them unset.  A stage that frees ``box_a`` stores the pair with ``box_a`` not negative (``(a, b)`` and
``(-a, -b)`` draw one width). ``save_instrument_profile``
writes them and ``load_instrument_profile`` holds them.  A profile that
declares neither stores ``null`` for both (``Phase.extinction``'s precedent,
0.61), which an older build refuses, as it refuses 0.63's other new keys.

Also in 0.63 (WP-1965): ``ParametricEquation.where``, a subset stated as a
condition on the coordinate columns, stored as written and re-evaluated at
every resolution.  Additive and defaulted to ``None``, the 0.25 → 0.26 rule;
an older build refuses a declaration carrying the key.  A glob ``target`` is
expanded at resolution into one declaration per matched path, so a result
stores bare targets and nothing new.

Also in 0.63 (WP-1918 I-b, decided 2026-11-01): ``MagneticSymmetry.parent``,
one ``MagneticParent`` record mirroring magCIF's ``_parent_space_group`` and
``_parent_propagation_vector`` categories: ``space_group``,
``child_transform_Pp_abc`` and ``propagation_vectors``, every k the file
states, each as stated and unreduced (a tuple by Mike's ruling of
2026-12-08, where the 2026-11-01 decision named one k).  It replaces
``MagneticSymmetry.propagation_vector_parent``, which keeps no alias.  A
document written before still opens: a ``mode="before"`` validator on
``MagneticSymmetry`` reads the old key as the one entry of
``parent.propagation_vectors``, and an explicit new-name value wins.  The
magCIF reader fills the record on every file naming a parent, so a magnetic
phase read from a magCIF serializes the new key, and an older build refuses
it.

Also in 0.63 (WP-2327): ``RefinedParametricEquation.patterns``, the indices of
the patterns each equation applies to as its ``patterns=`` or ``where=``
resolved, since a stored condition is re-evaluated at every resolution and the
coordinate table is not stored.  Additive and defaulted to ``None``, the
0.25 → 0.26 rule: ``None`` for an intermediate and in a result written before
the field.  An older build refuses a result carrying the key.

Also in 0.63 (WP-2232, the maintainer's ruling of 2026-12-08):
``MicrostructureTerm.lower`` and ``MicrostructureTerm.upper``, a one-sided 95 %
bound on a size (``lower``) or a strain (``upper``) whose coefficient lies under
``BOUND_QUANTILE`` esds of zero.  Additive and defaulted to ``None``, the
0.25 → 0.26 rule; ``value`` and ``esd`` keep their numbers, and an older build
refuses a result carrying either key.

Also in 0.63 (WP-2368, the maintainer's ruling of 2026-12-11, decision 5):
``RefinementResult.y_background_esd``, the esd of the background curve at each
fitted channel from the data rows alone, on a Pawley result. An element is
``None`` where a direction the data do not fix reaches the channel. Additive
and defaulted to ``None``, the 0.25 → 0.26 rule: ``None`` outside Pawley and in
a result written before the field. An older build refuses a result carrying the
key.

Also in 0.63 (WP-2351, the maintainer's ruling of 2026-12-15): ``tail_extent``,
a sixth ``PeakEquation.target``, the signed extent m (deg 2θ) of a one-sided
exponential, truncated at 0.001, that every constant-wavelength line is
convolved with, read at the line's drawn 2θ (m < 0 tails to low angle).  The
instrument's equation list takes it beside ``shift``; a phase's refuses it.  A
consumer that switched exhaustively on ``target`` now has a case it has never
seen.  Nothing existing changes meaning: an instrument declaring no
``tail_extent`` fits bit for bit as before, and an older build refuses a
document carrying the new target.

Also in 0.63 (WP-2336): ``SeriesEntry.held_shift_over_esd``, for each path
held on a pattern, how far a fit freeing that path alone would move it, in
its own esds.  Additive and defaulted to ``None``, the 0.25 → 0.26 rule; an
older build refuses an entry carrying the key.

0.63 → 0.64 (WP-2382, the maintainer's rulings of 2026-12-17 and 2026-12-18):
``BackgroundManual``, a fourth member of the ``Background`` union,
``kind: "manual"``: a curve through points the user places, with
``two_theta`` (°, strictly increasing, at least two), a ``Parameter`` height
per point (paths ``instrument.background.h0``, ``h1``, …) and
``curve: "cubic" | "linear"`` (the natural cubic spline by default). A
consumer that switched exhaustively on the background's ``kind`` now has a
case it has never seen. Nothing existing changes meaning, and an older build
refuses a document carrying the new kind.

Also in 0.64 (WP-1990): ``Identifiability.correlation``, the full parameter
correlation matrix at the answer as a ``CorrelationMatrix`` (paths in table
order, packed lower triangle).  Additive and defaulted to ``None``, "not
measured", the 0.25 → 0.26 rule; an older build refuses a result carrying
the key.

Also in 0.64 (WP-1418 K1b, the maintainer's ruling of 2026-12-10 on decision 3 of #795):
``rietx.indexing.ksearch.KSearchResult`` and its ``KCrowding`` row are schemas
(``Base`` subclasses, frozen), where K1b first built them as frozen dataclasses.
The result is the answer to one ``search_kvector`` call, so a client passes it
on through ``model_dump(mode="json")``, as it does an ``IndexingResult``; a
``KSearchResult`` loads back from that dump.  It is not stored in a project.
The K1a records it holds (``KParent``, ``KPeaks``, ``KGridRow``, ``KBound``,
``KEquivalents``) stay frozen dataclasses, which pydantic validates and dumps
as nested objects, a k's three Fractions as strings (``"1/3"``).  No field is
added or renamed, so a reader of the attributes sees nothing move; what
changes is ``dataclasses.replace(result, ...)``, which becomes
``result.model_copy(update={...})``.

Also in 0.64 (WP-2341, Yue's rulings of 2026-12-07, D3): ``Parameter.vary``
is the caller's refine setting and takes three values.  ``True`` refines the
parameter in every fit, ``False`` fixes it, and ``None``, the new default,
leaves it to the plan.  ``BodyTorsion.vary`` and ``RigidBody.rotation_vary``
take the same three values, and ``Moment.vary`` combines its components'
(``schemas.common.combined_setting``).  ``Structure`` and ``Instrument`` gain
``schema_version``, stamped with this constant.  A ``Structure`` or
``Instrument`` dump carrying no stamp, or one older than
``VARY_SETTING_SINCE`` (0.64), has every flag read as ``None``: before it
every model wrote ``vary`` on every parameter and no ``fit()`` read it.  A
fragment saved alone, such as one ``Phase``, is read as written.  The schema's
own defaults and the bare-float coercions write ``None`` where they wrote
``False``, and the helpers ``BackgroundChebyshev.with_terms``,
``BackgroundPSpline.for_range`` and ``StephensStrain.isotropic`` write ``None`` where they
wrote ``True``.  ``NodeAction.unset`` records the paths a ``set_vary`` node
returned to the plan.  An older build refuses a model carrying the stamp.

Also in 0.64 (WP-2012, the maintainer's ruling of 2026-11-30):
``StageSpec.tie_axial_ratios`` and ``NodeAction.tie_axial_ratios``, ``False`` or
``"auto"``, defaulting to ``False``: under ``"auto"`` the stage ties
``instrument.geometry.axial_hl`` to ``axial_sl`` where no slit height is
declared.  ``StageResult.tied`` maps each parameter a stage tied to the one it
follows, ``{}`` where it tied nothing and ``None`` in a result written before
the field.  Additive and defaulted, the 0.25 → 0.26 rule; an older build
refuses a document carrying any of the keys.  A stored plan keeps the hold,
since its stages carry no ``tie_axial_ratios``.

Also in 0.64 (WP-1942): ``Structure.restraints``, a list of
``LinearRestraint`` (a soft row on Σ c·p over (path, coefficient) pairs,
which may span phases), with ``RestraintRow.kind`` gaining ``"linear"``;
``PhaseQuantity.element_counts``;
and ``QuantitativePhaseAnalysis.weight_fraction_covariance``.  Additive and
defaulted (an empty list, ``None``), the 0.25 → 0.26 rule, so every stored
document opens unchanged;
an older build refuses a document carrying any of the keys.

Also in 0.64 (WP-1995): ``Structure.restraints`` takes a second kind,
``ExpressionRestraint`` (a soft row on a formula over named variables and
entry paths), with ``RestraintRow.kind`` gaining ``"expression"``.  Additive:
the two kinds share no required field, so a stored list reads as before, and
an older build refuses a document that holds one.

Also in 0.64 (WP-2073, the follow-up on #1477): ``QuantitativePhaseAnalysis.scale_cov``,
the covariance of the scales the fractions were formed from, and
``QuantitativePhaseAnalysis.scale_cov_paths``, the scale path of each of its
rows. Additive and defaulted to ``None``, the 0.25 → 0.26 rule: ``None`` where
no covariance reached the fractions and in a result written before the fields.
An older build refuses a result carrying either key.

Also in 0.64 (#1576, WP-2018 question 6, ruled by Mike 2026-11-18):
``MomentAngleTest.flat_rotation``, on a passing round the flat-rotation check
of each three-DOF site its angles move that has a flat axis
(``FlatRotationCheck``: ``site``, ``axis``, ``sin_psi``, ``overlap``,
``angles``, ``fired``). Additive and defaulted to ``None``, the 0.25 → 0.26
rule: ``None`` on a round that failed, on a joint fit and in a result written
before the field. An older build refuses a result carrying the key.

Also in 0.64 (issue #193, T-5, the joint fit over time-of-flight banks):
``PatternResult.tof`` added (µs), and ``PatternResult.two_theta``
becomes optional, defaulting to ``None`` rather than to ``[]``, as (a) above
did for ``RefinementResult``: a joint fit now takes banks, so a pattern's
abscissa is written on its own axis, and a validator refuses a pattern
carrying both.  ``PatternResult.axis``/``.axis_unit``/``.x()`` mirror
``RefinementResult``'s, and ``RefinementResult.for_pattern`` hands each
slice its own abscissa.  A consumer reading ``pattern.two_theta``
unconditionally now has a ``None`` case, on a bank.  No
constant-wavelength number moves.

Also in 0.64 (WP-2140, the maintainer's ruling of 2026-12-11): an
``Atom.label`` in a ``Phase`` holds only ASCII letters, digits and ``_``, and
at least one character that is not a digit. The set of legal ``Phase``
constructions shrank, as in 0.16 → 0.17: a label such as ``O(1)``, ``C1'``,
``O 1``, ``Fe3+`` or ``Ö1``, accepted before, now raises ``ValidationError``.
The rule replaces a shorter refuse-list (``.``, ``*``, ``?``, ``[``, ``]``,
digits only, empty; PR #2183), which with the repeated-label refusal (PR #1956)
landed without a note here. **An already-written document still opens**: a
stored history skips the check and says so as
``HISTORY_ATOM_REFERENCES_KEPT``. Its values, vary flags and fits work as
before, but ``Refinement.edit`` refuses a structure holding such a label until
the label is renamed, as the 2026-11-03 ruling has it (only a new write is
refused). Every structure reader renames such a label
(each other character becomes ``_``) and reports it as
``ATOM_LABELS_RENAMED``, so a file from another program still reads.

Also in 0.64 (WP-2140, Yue's rulings of 2026-11-09 and 2026-12-11): a geometric
restraint names its atoms by site label. ``BondRestraint``,
``TetherRestraint``, ``AntiBumpRestraint`` and ``AngleRestraint`` hold text in
``atom_i``, ``atom_j`` and ``atom_k``, and ``PlanarityRestraint`` and
``TorsionRestraint`` in ``atoms``; each held a place in ``Phase.atoms``.
Constructing one with an integer raises ``ValidationError`` naming the label
to look up. **An already-written document still opens**: ``Phase`` reads an
integer there against its own atom list, and no compiled row changes. Two
atoms sharing a label, one of them restrained, are renamed at that read
(``ATOM_LABELS_RENAMED``). An older release refuses a document written now.
``RestraintRow.atoms`` holds labels in a new result, and the integers of a
saved one as they were written. ``ValueRestraint.path`` is unchanged.

Also in 0.64 (#1850 and #1854, the closing stage on a fit that frees a magnetic
width): ``PlanSpec.closing_window_tol`` takes ``"auto"`` besides a number and
``null``, and ``"auto"`` is its default (it was ``null``), so the JSON schema's
``default`` reads ``"auto"``; a ``.rxt`` document says ``closing auto``, and one
with stages and no ``closing`` line reads ``auto``.  ``"auto"`` is
``RefinementPlan.closing_window_tol``'s default too, and it is settled when a fit
starts, from the fit's parameter table: ``CLOSING_WINDOW_TOL`` (1e-3) when the
stages' globs, matched as ``set_vary`` matches them, reach a free
``magnetic_lor_size`` or ``magnetic_lor_strain`` (a tied, locked, held or
force-fixed row is not reached; a catch-all glob on a nuclear fit reaches none),
else ``None``.  The plan the fit records carries that number, never ``"auto"``,
so a stored record says what its closing stage ran at; an explicit ``null``
declines the closing stage.  A consumer that reads the field as a number reads
the record's plan, or checks for ``"auto"`` first.

Also in 0.64 (#1075, the magnetic path's ruling of 2026-11-25), the same
unreleased number, since 1.14.0 shipped 0.63: ``RefinementResult.magnetic_width_rungs``,
a list of ``MagneticWidthRungs``, one per moment (tied moments share one) of
a plan that fitted the moment with every magnetic width held and later freed a width: both
stages' names, |m| and esds, Δ|m| in μ_B, the widths with their esds, and
the other paths free since the held stage and not in it.  It carries no verdict.  Additive and
defaulted to ``None``, the 0.25 → 0.26 rule: ``None`` when the plan never
fitted the moment with the widths held, on a joint fit's and a
``run_stage`` result, and in a result written before the field.  An older
build refuses a result carrying the key.

Also in 0.64 (WP-1998): ``ParameterCandidate.gain_unbounded`` and
``SuggestionResult.bound_limited``, both additive and defaulted (``None``
and an empty list).  0.26 → 0.27 recorded the same kind of change on the
same types (``delta_bic_raw_n``, ``n_effective``).  ``gain`` itself now
means the gain the candidate's bounds let it reach, so a saved number does
not compare with 1.14.0's.  An older build refuses a document carrying
either new key.

Also in 0.64 (WP-2344): ``DataSupport.shells``, the measured reflections cut
into equal-count shells of d, each a ``DataSupportShell`` carrying its d limits
(``d_res_low``, ``d_res_high``), its reflection count and its share of the
Altomare count.  Additive and defaulted to ``None``, the 0.25 → 0.26 rule; an
older build refuses a result carrying the key.

Also in 0.64 (WP-2350): ``CandidateGroup.rho2``, how alike a tie's members
are, and ``SuggestionResult.below_floor``, the separable candidates at or
below the noise floor.  Both are additive and default to ``None``.  A
candidate in ``non_separable`` that is a listed one's twin is now a member of
that group, so ``resolved`` is ``False`` there and ``best_or_none`` abstains.
An older build refuses a document carrying either new key.

Also in 0.64 (WP-2317, R6's record): ``StageResult.shift_over_esd``, the
largest shift over its esd in the last undamped step the shift test read,
the number it compared with ``shift_over_esd_tol``.  Additive and defaulted
to ``None``, the 0.25 → 0.26 rule; an older build refuses a record carrying
the key.  ``Refinement.fit``, ``run_stage`` and the joint fit write it.

Also in 0.64 (#1692): ``MomentEvidence.cosited_with``,
``MomentEvidence.cosited_magnitude`` and ``MomentEvidence.cosited_magnitude_esd``,
the moment per position of a mixed-occupancy magnetic site and its esd.
``MomentEvidence`` rides in ``FitReport`` and in ``SeriesEntry.magnetic``, so
both carry the fields.  Additive and defaulted (empty, or ``None``), the 0.25 → 0.26
rule; an older build refuses a record carrying the keys.
``MomentEvidence.cosited_delta_chi2_zero`` (the build on #1725, ruled
2026-12-10) joins them: the rise of the data χ² when the position's moment is
held at zero, which a co-sited ``supported`` is read on.  Same rule.
``MomentEvidence.cosited_esd_excludes`` joins them too: the dot-paths of the
group's moment angles that ``cosited_magnitude_esd`` leaves out at their fitted
values (``MOMENT_ANGLE_STATIONARY``'s).  Same rule.  On a
co-sited modulus row, ``RefinedParameter.interval`` now holds the position's
profile interval on |Σ occ·m| (its ``value``), a widening of that field's
meaning on such a row alone (ruled by Mike on PR #1725, 2026-12-10).

Also in 0.64 (WP-2005, Yue's review of 2026-12-12): ``RefinementResult.air_scatter_chi2_share``,
the fraction of χ² a 1/(2θ) column would remove from a P-spline fit that declares no air term,
in place of the removed ``AIR_SCATTER_UNDECLARED`` code's number; and, per pattern of a joint
fit, ``PatternResult.air_scatter_chi2_share`` and ``PatternResult.absorption``, the record that
carries the numbers of the two removed flat-plate codes.  All additive and defaulted to
``None``, the 0.25 → 0.26 rule: the share is ``None`` for any other background, and all three
are in a result written before the field.  An older build refuses a result carrying any of the keys.

Also in 0.64 (WP-2005, the generality audit's rulings of 2026-11-22):
``RefinementResult.low_angle_residual`` and, per pattern of a joint fit,
``PatternResult.low_angle_residual``, a ``LowAngleResidual`` (``first_reflection``,
``below``, ``n_channels``, ``chi2_ratio``) in place of the removed ``LOW_ANGLE_UNMODELLED``
code's number.  Additive and defaulted to ``None``, the 0.25 → 0.26 rule.  An older build
refuses a result carrying either key.

Also in 0.64 (#2315, the TOPAS and number route of ``MagneticSymmetry``): the
field set does not change, and the number stays 0.64.  What changes is which
input is accepted and what is stored.  ``MagneticSymmetry`` given a UNI, BNS
or OG number now refuses nine orthorhombic groups it accepted before (BNS
16.3, 27.80, 32.137, 34.158, 35.167, 37.182, 42.221, 43.226 and 44.231),
because spglib's database serves them with two axes exchanged against the
published setting and a number does not say which a moment was typed in.  It
stores ``setting = None`` where it stored the identity transform
``'a,b,c;0,0,0'`` for the 218 groups on a space group with two origin
choices, the groups the database serves in origin choice 1 where the
published tables have choice 2.  The other 1424 numbers store the identity,
as before.  A project or structure saved earlier keeps the value it stored,
and its operators load unchanged.

Also in 0.64 (WP-2018 C12, the maintainer's ruling of 2026-11-17):
``StageResult.strain_start_moved``, a mapping from each Stephens DOF path a
stage moved onto the isotropic ray before solving to the value it held when
the stage first moved it, because under the LM driver a block that starts a
stage outside its positivity cone is moved inside it (``StageResult.seeded``
holds the values written). Additive and defaulted to ``None``, "a result
stored before the field", the 0.25 → 0.26 rule; every runner writes a mapping,
empty on a stage that moved nothing. An older build refuses a record carrying
the key.

Also in 0.64 (WP-2416): ``Radiation.dispersion``, the f′ and f″ each phase was
computed with, per emission line and species. Additive and defaulted to
``None`` ("not recorded"); an older build refuses a result carrying the key.
A source whose line differs from line 0 by more than 1 % of Z in f′ or f″, a
Cu Kβ line above all, was refused and now fits with a structure factor of the
line's own.

Also in 0.64 (WP-2348): ``StrainAnalysis.anisotropy``, ``r2`` and
``gram_condition`` are ``None`` where nothing was measured.  ``anisotropy`` was
``1.0`` with no reading and ``1e6`` beside a zero width; ``r2`` and
``gram_condition`` were ``0.0`` with no reading.  Two fields are new, both
defaulted to ``None``: ``StrainAnalysis.instrument_y_included``, whether the
widths read include the instrument's Y, and
``StrainAnalysis.instrument_y_refined``, whether that Y was refined on this
pattern.

Also in 0.64 (WP-2018): ``CandidateGroup.delta_bic`` may be ``None``, where the
predicted χ² is not positive, and was 0 there.  ``ParameterCandidate.delta_bic``
and ``CandidateGroup.delta_bic_raw_n``, already optional, are ``None`` there too.

Also in 0.64 (WP-2005): ``RefinementResult.roughness_intensity_decrease`` and
``PatternResult.roughness_intensity_decrease`` are new, ``None`` where the geometry
declares no roughness.  ``SeriesEntry`` gains ``restraints``, ``absorption``,
``microstructure``, ``air_scatter_chi2_share``, ``roughness_intensity_decrease`` and
``low_angle_residual``, each a copy of the pattern's own result field and empty where that is.

Also in 0.64 (WP-2005): ``Identifiability.roughness_absorption`` is new, R² of
each free roughness parameter on the displacement block and of each
displacement parameter on the roughness block, ``pattern.<h>.``-scoped on a
joint fit.  Additive and defaulted to empty, which reads "no roughness free" or
"stored before the field".  An older build refuses a result carrying the key.
``ActionKind`` loses ``decrease_background_flexibility``.

Also in 0.64 (the review of #2350): ``PhaseQuantity.cell_mass`` and
``PhaseQuantity.zmv`` are ``None``, with ``z``, ``molar_mass`` and
``element_counts``, for a phase that states a cell and no atoms.  They were
the placeholder carbon's.  An older build refuses a row holding the ``None``.

Also in 0.64 (#1059): ``IndexCaveat`` gains ``position_precision_low``.  An
older build refuses an ``IndexingResult`` carrying it.
``CellCandidate.engines_unfinished`` is new, a list of the engines that never
finished searching the cell's crystal system, defaulted to ``None`` ("not
recorded").

Also in 0.64 (WP-1990): ``RefinementResult.stages`` is ``None`` on a history step
the GUI drew again.  It was ``[]``, which says no stage ran.  A fit writes the list
as before, and ``refine.replay`` still returns ``[]``.  An older build refuses a
result holding the ``None``.

Also in 0.64: ``PhaseMicrostructure.separable`` and ``size_strain_collinearity``
are removed.  A result held ``None`` in both, and a report the width trend's
verdict, which is still in ``FitReport.trends``.  A stored result opens without
them.

Also in 0.64 (WP-2004): ``RefinementResult.overlap_groups``,
``PatternResult.overlap_groups`` and ``SeriesEntry.overlap_groups`` are new, each a list
of ``OverlapGroup`` (``hkl``, ``phase_index``, ``intensity``, ``stderr``) after a Pawley
fit.  Additive and defaulted to ``None``, the 0.25 → 0.26 rule.  An older build refuses a
result carrying the key.

Also in 0.64 (WP-2004): ``RefinementResult.hump_width_ratios``,
``PatternResult.hump_width_ratios`` and ``SeriesEntry.hump_width_ratios`` are new, each a
map from a declared hump's ``fwhm`` path to its width in instrument peak widths.  Additive
and defaulted to ``None``, the 0.25 → 0.26 rule.  An older build refuses a result carrying
the key.

Also in 0.64 (WP-2005): ``Statistics.rwp_without_phases`` is new, the Rwp the background
reaches with no phase, and ``SeriesEntry.carried``, whether the chain carried the pattern on.
Both are ``None`` in a document stored before them, and an older build refuses either key.
The error ``MODEL_FAR_FROM_DATA`` is no longer raised, so ``usable`` no longer reads ``False``
on a converged fit that explains nothing.  A document that stored it opens, keeps it, and
reads unusable as it did.

Also in 0.64 (WP-1990): ``RefinementState.excluded_regions`` is new, the regions a
history step was made under.  ``[]`` is nothing excluded and ``None`` a step that does
not record them, which is every step written before the field.  An older build refuses
a history holding the key.

Also in 0.64 (WP-2140): ``RefinementState.settings`` is new, a ``RecordedModeAndPlan`` with the
mode and the stored plan of the project a step was made in.  It is ``None`` outside a
project and on every step written before the field.  An older build refuses a history
holding the key.

Also in 0.64 (WP-2003, #1556): ``SeriesStep.size_esd`` divides the step by the two
patterns' combined esd, √(σ₁² + σ₂²), where it divided by the later pattern's alone.  It is
``None`` where either esd is missing.  The field and its type do not change, and a stored
series keeps the sizes it was written with.

Also in 0.64 (WP-2075, #2174): ``RefinementState.tof_limits`` is new, the fit window of a
time-of-flight bank in µs.  A bank's state stored before it held those µs under
``two_theta_limits``, and is read with them moved to ``tof_limits``.  A scan's window stays in
``two_theta_limits``, in degrees.  An older build refuses a history holding the key.

Also in 0.64 (WP-2073, #1653): ``QPATrajectory`` gains ``mole_fraction``,
``mole_fraction_formula_unit``, their ``_stderr`` lists,
``weight_fraction_calibration_stderr``, ``cell_mass_calibration`` and
``element_counts``, one value per point.  The fractions and esds are percentages, the
unit of ``value``.  Additive and defaulted to empty.  An older build refuses a stored
trajectory carrying the keys.

Also in 0.64 (#1481): ``PatternResult.fit_range`` is new, the ``FitRange`` record of a joint
fit's pattern, where ``RefinementResult.fit_range`` stays ``None``.  Additive and defaulted to
``None``, the 0.25 → 0.26 rule.  An older build refuses a result carrying the key.  ``replay``
fills ``RefinementResult.fit_range``, which it left ``None``.

Also in 0.64 (WP-2424): ``Geometry.divergence_slit`` is new, ``"fixed"`` or ``"automatic"``.
Additive and defaulted to ``"fixed"``, which multiplies nothing, so a stored document reads as
it did.  An older build refuses an instrument carrying the key.

Also in 0.64 (WP-2140, Yue's rulings of 2026-12-02 and 2026-12-11): a path names an atom by
its label, ``phases.0.atoms.O1.biso``, where it gave the atom's place in ``Phase.atoms``,
``phases.0.atoms.3.biso``.  No field changes.  A history is read onto labels when it is
loaded, each step's state by its own atoms and its action by its parent's, and the log keeps
what it held.  A ``Structure`` dump's restraint paths are read the same way.  A saved
``RefinementResult``, ``SeriesResult`` and ``events.jsonl`` keep the spelling they were
written with.  A place written by a caller is refused, and the message gives the path with
the label.  An older build opens a newer history and finds no atom by its labels.

Also in 0.64 (WP-2243): ``SeriesFailure.x`` is new, the series coordinate of a pattern on
which every attempt raised.  It is ``None`` where the series was given none, and in a
document stored before the field.  ``SeriesResult.to_table`` gives such a pattern a row of
status ``failed``.  An older build refuses a series holding the key.

Also in 0.64 (WP-2243): ``SeriesResult.direction_gaps`` has rows for each phase's weight
fraction, ``DirectionGap.path`` being ``qpa.<phase>`` and the values percent, where it held
refined parameters alone.  No field changes.

Also in 0.64 (WP-2062): ``PlanSpec.lebail_passes`` defaults to 10, where it was 1, so a Le
Bail fit repeats its plan until Rwp stops falling.  No field changes.  A stored plan carries
the key and runs as it was saved.  A plan stored before the key existed (0.41) is read at 10, and
so is an ``rxt 2`` plan with no ``passes`` line.  An ``rxt 1`` one, which 1.14.0 or earlier
wrote, is read at the one pass it meant.

Also in 0.64 (#2649): ``ExtinctionCandidate.filled_residual_sigma`` is new, the largest
residual in σ over the forbidden windows a class's own fit fills with a neighbour's tail.  It
is ``None`` where no window is filled, on a class never fitted, and in a document stored before
the field.  An older build refuses a screen holding the key.

Also in 0.64 (WP-2003): ``SeriesCodeCount.labels`` is new, the labels of the patterns a code
fired on, in series order.  It is ``None`` in a document stored before the field.
``SeriesResult.to_table`` has a ``carried`` column after ``gof``, and a printed series says
``carried=yes`` or ``carried=no`` on each pattern's line.  An older build refuses a series holding the key.

0.64 → 0.65 (WP-2420, #2528), the first change after 1.15.0 shipped 0.64:
``Phase.modulation``, a ``Modulation`` holding ``vectors``, a list of
``ModulationVector`` (``line``, the declared line in the conventional reciprocal
basis, and ``qx``, ``qy`` and ``qz``, one ``Parameter`` each for the components of
q in units of a*, b* and c*), and ``satellite_orders``, the orders |m| whose
satellites are reflections (no default). All three components are stored. A
document may leave out one that ``line`` ties or holds exact, which is then filled
in, and one that disagrees with ``line`` is refused. A list of more than one vector
is refused by name for now, so a second one will need no format change. Additive
and defaulted to ``None``; an older build refuses a document carrying the key. The
type is provisional by declaration. Nothing about what is modulated is stored.
Apart from the restraint fields at the end of this entry, no other field or default of
the pydantic models differs from 1.15.0's.

Also in 0.65, three changes of value or of what is accepted, with no field added.  A
``Parameter`` in a nested dict that leaves out ``min``, ``max`` or ``unit``
takes its field's declared one again on pydantic 2.12 and later, so a value
outside that range is refused there (#2701).  ``SeriesEntry.floored`` also
names a pattern whose moment modulus was under its floor and raised to it
(#2736).  W, ``gauss_size`` and ``gauss_strain`` have no esd where all three are
refined, and ``PhaseMicrostructure.size_agreement`` and ``strain_agreement`` are ``None``
where a refined width has none (#2733).

Also in 0.65 (WP-1811): ``SeriesEntry.bodies`` is new, one ``BodyOrientation`` for each rigid
body on a pattern: its quaternion, its turn from the chain's reference pattern, and its
torsions.  It is empty in a document stored before the field.  ``DirectionGap.element`` and
``DirectionGap.backward_path`` are new, the body's symmetry element the two chains were compared
under and the backward chain's path where that element relabels an atom.  Both are ``None``
on every other row and in a document stored before them.  An older build refuses a series
holding the keys.

Also in 0.65 (#1059, Mike's ruling of 2026-12-23): two members of
``IndexCaveat``, ``ambiguity_unchecked`` and ``validation_raised``.
``IndexingResult.validated`` is ``False`` too where every validation fit that
ran stopped with an error, and ``CandidateEvidence.validated`` is ``False`` on
a candidate whose own fit did.  A stored record keeps the caveats and the grade
its writer gave it, and an older build refuses one carrying a new caveat name.
The event schema moves 5 → 6: the candidates a ``consensus:<system>`` unit streams
no longer carry ``confidence``.

Also in 0.65 (WP-2435, Yue's ruling on #2719), and not additive: a restraint names a symmetry
image by its CIF code, ``"2_655"``, counted in the space group's own list of operations.
``BondRestraint``, ``TetherRestraint`` and ``AntiBumpRestraint`` take ``symmetry_j`` where they
took ``op_index`` and ``translation``, ``AngleRestraint`` takes ``symmetry_i`` and
``symmetry_k``, and ``PlanarityRestraint`` and ``TorsionRestraint`` take ``symmetries``.  A
restraint written with an old field is refused, and the message names the code.  A stored
document is read onto codes, each number through the structure beside it.  That goes by the old
fields' names and not by the version, so a document an earlier 0.65 build wrote is read the same
way.  A history keeps a number that fits two images as both codes joined by ``|``, and
``HISTORY_RESTRAINT_IMAGE_UNSTATED`` names it; a ``Structure`` dump alone opens on the image
release 1.15 fitted, with a Python warning.  An older build refuses a restraint holding the new fields.

Also in 0.65 (WP-2317, #2721): ``StageResult.predicted_chi2_reduction``, how far the step
the shift test last read was predicted to lower χ², as a fraction of it, and
``NodeAction.predicted_chi2_reduction_tol``, the limit on that number the stage ran under.  Both
are additive and default to ``None``: no reading in an older result, and a node that
stopped on its shifts alone, which is what ``cherry_pick`` runs again.  An older build
refuses a document carrying either key.  ``termination`` keeps its words, and
``"shift_over_esd"`` now also says the predicted fall was within 1 %.

Also in 0.65 (WP-2439): ``SeriesEntry.ties_and_restraints_dropped``, each tie and restraint a
pattern was fitted without because ``prepare`` or ``constrain`` took away what it named, or because
symmetry sets the tied parameter there.  Empty where none was, ``None`` in a document stored before the field.  An older build refuses a series holding the key.

Also in 0.65 (WP-2427): ``ShiftTemplateFit.stderr`` and ``.r2`` can be ``None``, where they
were 0 and nothing had been computed.  ``stderr`` is ``None`` where fewer than two reflection
pairs agree, and ``r2`` from reflection pairs and where every shift is 0.  A stored 0 still
opens and keeps its value.  An older build refuses a record holding the ``None``.
