# Project format version history

One note per change to `PROJECT_FORMAT_VERSION` (`rietx.schemas.project`), which `capabilities()` reports as
`project_format_version`. The rule for when the number moves is the comment
above the constant. `tests/test_capabilities.py` fails when no note names the
constant's current value. These notes name removed things on purpose, so the
code-reference check does not read this directory.

``1.1`` (WP-1047): ``DataRef.options`` gained ``scan``, so the vocabulary a
reader call is replayed from grew.  A **minor** bump because nothing already
written means anything different — the major gate still opens every 1.x — and
an honest one because an older build handed such a project cannot use the key
at all.  It would in fact die earlier than the check, on ``read_pattern``'s
old signature; that is not fixable retroactively, and recording that the
vocabulary grew is the part that is.

``1.2`` (WP-1123): the persisted plan gained ``intermediate_ftol``, so a
project written here carries a key an older build's ``extra="forbid"``
refuses.  Minor for the same reason 1.1 was: the major gate still opens
every 1.x, nothing already written means anything different, and what the
bump records is that the vocabulary grew.

``1.3`` (WP-1207): a project may hold **no phase** — ``project.json`` itself
is unchanged, and what moved is one rank down, in the ``history.jsonl`` state
an older build's ``Structure`` validator refuses to construct.  Minor, and
for the same reason 1.1 and 1.2 were: the major gate still opens every 1.x
and nothing already written means anything different.  The version is the
only field that can say so *before* the log is read, which is the whole
reason it moves for a change that added no key here.

``1.4`` (WP-1323): the persisted plan gained ``lebail_passes``, a key an older
build's ``extra="forbid"`` refuses.  Minor, as 1.2 was for ``intermediate_ftol``.

``1.5`` (WP-2002, B1): the persisted plan gained ``phase_support_sigma``, the
absent-phase hold's threshold.  Minor, as 1.4 was for ``lebail_passes``.

Also in 1.5 (WP-2002, the sixth round's Q1 and Q2): ``closing_window_tol``,
the closing stage's window area fraction, unreleased beside it.

``1.6`` (WP-2030): the stored indexing controls gained ``formula`` and
``temperature``, keys an older build's ``extra="forbid"`` refuses, written
as null when unset.  Minor, as 1.4 was for ``lebail_passes``.

Also in 1.6 (issue #193): the persisted plan gained
``intermediate_lorentz_window_tol``, a bank's Lorentzian window tolerance in
every declared stage but the last, and its stages ``lorentz_window_tol``,
unreleased beside it.

``1.7`` (WP-2321): a phase may declare ``intensities``, fitted by Pawley
beside Rietveld phases. ``project.json`` itself is unchanged; what moved is
one rank down, in the ``history.jsonl`` state an older build's ``Phase``
refuses, 1.3's precedent. Minor, as 1.3 was: the major gate still opens
every 1.x and nothing already written means anything different. The 1.6
line for issue #193 above landed after 1.6 shipped in 1.13.0, so that key is
new in 1.7 too. Also in 1.7, unreleased beside it: ``intensities`` may be
``"extracted"``, with the held table in ``extracted_intensities`` (PONKCS),
in the same ``history.jsonl`` state.

``1.8`` (#1854), the first change after 1.14.0 shipped 1.7: the persisted
plan's ``closing_window_tol`` may be ``"auto"``, its new default, which the
fit's parameter table settles when a fit runs (1e-3 where it frees a magnetic
width, else no closing stage); an older build's ``PlanSpec`` refuses the
string.  Minor, as 1.2 was for ``intermediate_ftol``.  The same holds of the
plan in ``history.jsonl``'s ``TreeHeader``, which 1.14 and earlier cannot open
once it carries ``"auto"``, and of the ``.rxt`` document's ``closing`` line.
Yue's ruling of 2026-12-08, "Accept both": a project 1.13 or 1.14 wrote keeps
the ``null`` it stored, ``Project.open`` rewrites nothing and reads no
``null`` as ``"auto"``, so such a ``magnetic_width`` project opens with the
``None`` it was saved with.

Also in 1.8 (WP-2012), unreleased beside it: a persisted plan's stage gained
``tie_axial_ratios``, ``false`` or ``"auto"``, and an older build's ``StageSpec``
refuses the key.  A stored plan without the key keeps ``false``, so its
``lines_axial`` stage holds an undeclared H/L at 0 as it did.  The ``.rxt``
stage line takes ``tie_axial_ratios auto``.

Also in 1.8 (WP-2140), unreleased beside it: the persisted plan's globs name an
atom by its label (``phases.0.atoms.O1.biso``) where they gave its place in the
list (``phases.0.atoms.3.biso``).  ``Project.open`` reads an older plan against
the atoms of the step the project stands at, in memory; the file changes at the
next save.  A pattern whose wildcard stands in a number (``atoms.1*``) becomes
one glob per atom it reached.  An older build reads a newer plan's labels as
paths its model lacks.
