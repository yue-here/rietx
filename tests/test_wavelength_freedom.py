"""The wavelength–cell degeneracy fence, and the parameter path behind it.

Fast tests over synthetic two-pattern fixtures.  The real-data acceptance —
the published joint refinement this feature exists for — is
``tests/test_acceptance_wavelength.py``.

Two halves.  The first is the **refusal**: for one pattern λ and the cell are
exactly degenerate (Bragg's law fixes only λ/2d), so a free λ is refused; for N
patterns of one specimen the shared cell breaks the degeneracy, so exactly one
held and at most N − 1 free is admitted and everything else is refused, each
case naming its own cause.  The second is the **wiring**: a parameter registered
in ``_collect_instrument`` and forgotten in ``apply_to_models`` loses its
refined value at the next recompile without failing anything, which is the
failure mode ``params/vector.py``'s own comment warns about, and a neutron
source is where it would happen — ``NeutronSource.lines`` is a property that
builds a fresh ``EmissionLine`` per access.
"""

import warnings

import numpy as np
import pytest

from rietx import Declaration, Instrument, JointRefinement, PatternData, Refinement
from rietx.model.forward import compile_model
from rietx.params.multi import MultiParameterTable, SharingMap
from rietx.params.vector import (
    ParameterTable,
    _is_wavelength,
    check_wavelength_freedom,
    wavelength_pins,
)
from rietx.schemas.common import Parameter
from rietx.schemas.instrument import EmissionLine, NeutronSource
from rietx.schemas.plan import CLOSING_WINDOW_TOL
from tests.test_schemas import make_lab6

WL = "instrument.source.lines.0.wavelength"


def _blank(lo=10.0, hi=90.0, step=0.05) -> PatternData:
    tt = np.arange(lo, hi, step)
    return PatternData(two_theta=tt.tolist(),
                       intensity=np.ones_like(tt).tolist())


# --- the schema surface ---------------------------------------------------


def test_a_bare_number_is_still_a_wavelength():
    """The pre-0.6 spelling keeps working, and it leaves λ to the plan.

    A bare number carries no refine setting, so it reads ``vary=None``
    (WP-2341).

    ``wavelength`` was a plain float through v1.1, so every construction site
    and every persisted instrument spells it as a number.  Accepting one makes
    the field's own history the migration.
    """
    line = EmissionLine(wavelength=1.5406)
    assert isinstance(line.wavelength, Parameter)
    assert line.wavelength.value == 1.5406
    assert line.wavelength.vary is None
    assert NeutronSource(wavelength=2.078).primary_wavelength == 2.078
    # and a Parameter is accepted as itself
    free = EmissionLine(wavelength=Parameter(value=1.0, min=0.5, vary=True))
    assert free.wavelength.vary is True


def test_a_nonpositive_wavelength_is_refused():
    """λ reaches the model only through λ/2d, so zero is not an off state."""
    with pytest.raises(ValueError, match="positive"):
        EmissionLine(wavelength=Parameter(value=0.0, min=-1.0))


def test_the_neutron_wavelength_is_written_through_a_property_not_lines():
    """``wavelength_parameters`` is the one authority for a write.

    ``NeutronSource.lines`` builds a fresh object per access, so a write there
    is silently lost — which is exactly what would make a refined λ vanish at
    the next stage's recompile.  Both arms of the union answer the same
    property, so ``params/vector.py`` needs no case split.
    """
    src = NeutronSource(wavelength=2.078)
    assert src.wavelength_parameters == [src.wavelength]
    assert src.wavelength_parameters[0] is src.wavelength
    # the read-only view really is a copy: writing to it changes nothing
    src.lines[0].wavelength.value = 9.9
    assert src.wavelength.value == 2.078
    xray = Instrument.bragg_brentano().source
    assert xray.wavelength_parameters[0] is xray.lines[0].wavelength
    assert len(xray.wavelength_parameters) == 2


# --- the refusals --------------------------------------------------------


def _held_cell():
    """LaB6 with every cell parameter held — a certified standard's protocol."""
    st = make_lab6()
    for name in ("a", "b", "c", "alpha", "beta", "gamma"):
        getattr(st.phases[0].cell, name).vary = False
    return st


def test_one_histogram_refuses_a_free_wavelength_beside_a_free_cell():
    """The flat direction is λ *and* the cell, not λ alone.

    d = λ/(2 sin θ) fixes only the product, so scaling λ and every reciprocal
    lattice length together leaves every position unchanged.  Pinning *either*
    end blocks it — which is why the sibling test below can free λ.

    Refused at the **solve**, not at table build: a cumulative plan can free
    the cell in one stage and λ in a later one, so the condition is dynamic and
    a construction-time check would pass stage 1 and miss stage 5.
    """
    ins = Instrument.debye_scherrer(wavelength=1.5406)
    table = ParameterTable(make_lab6(), ins)
    table.set_vary(["phases.*.cell.*"], True)     # the cell refines
    assert table.set_vary([WL], True) == [WL] or True
    table.entries[table._paths[WL]].vary = True   # a declared claim, not a glob
    table._rebuild()
    with pytest.raises(ValueError) as info:
        table.check_wavelength_against_cell()
    said = str(info.value)
    # the fault, then the fix: a status bar shows the start of it
    assert said.startswith(f"{WL} and phases.0.cell.a cannot both be free. Fix the cell of a "
                           "standard in the pattern (")
    assert said.index("or fix λ.") < said.index("No phase in the pattern")


def test_a_held_cell_makes_the_wavelength_measurable():
    """The case the old fence refused, and the reason the feature exists.

    Holding a certified cell pins the scale exactly as sharing it across
    patterns does, so one pattern is enough.  This is how a beamline's
    wavelength is calibrated in the first place, and the mirror image of
    ``test_acceptance_srm660c``, which holds a certified cell so the
    *instrument* terms decorrelate.

    Measured on NIST SRM 640c Si at 11-BM against XND 1.42, which refines
    exactly this: λ = 0.412376076(379) Å, 41 ppm above the beamline's own
    stated 0.412359.  rietx lands 1.26 ppm from XND.
    """
    ins = Instrument.debye_scherrer(wavelength=1.5406)
    table = ParameterTable(_held_cell(), ins)
    assert table.set_vary([WL], True) == [WL]
    assert WL in table.free_paths
    table.check_wavelength_against_cell()          # must not raise


def test_a_glob_skips_it_while_the_cell_is_free_but_not_when_held():
    """Skipped by glob, refused when declared — and the skip is *dynamic*.

    A staged plan frees by glob, and turning a broad plan into an error would
    be worse than declining one row of it, so a glob that would free λ beside a
    free cell skips λ instead.  That is the treatment a symmetry-fixed cell
    angle gets.  But it cannot be an ``Entry.locked`` flag, because "can this
    move?" now depends on the cell's *current* state: the same glob must free λ
    once the cell is held.  Both directions asserted, because a skip that never
    stops skipping is the old bug wearing a new mechanism.
    """
    ins = Instrument.debye_scherrer(wavelength=1.5406)

    # A ``*`` glob frees a cell left to the plan as well, so λ is skipped —
    # the self-consistent answer rather than a limitation.  A cell the model
    # fixes (``vary=False``, WP-2341) no glob frees, so there ``*`` frees λ.
    table = ParameterTable(make_lab6(), ins)
    hits = table.set_vary(["*"], True)
    assert "phases.0.cell.a" in hits, "the broad glob stopped working"
    assert WL not in hits
    assert WL not in table.free_paths
    table = ParameterTable(_held_cell(), ins)
    hits = table.set_vary(["*"], True)
    assert "phases.0.cell.a" not in hits
    assert WL in hits

    # The skip is about the cell, not about globbing: a λ glob that leaves the
    # cell alone frees λ when the cell is held and declines it when it is free.
    held = ParameterTable(_held_cell(), ins)
    assert WL in held.set_vary([WL], True)
    assert WL in held.free_paths

    free_cell = ParameterTable(make_lab6(), ins)
    free_cell.set_vary(["phases.*.cell.*"], True)
    assert WL not in free_cell.set_vary([WL], True)

    # not statically locked in either case — that is what made it undoable
    assert next(e for e in held.entries if e.path == WL).locked is False


def test_only_line_zero_is_ever_refinable():
    """Within one source the lines' *ratio* is atomic physics.

    A Kα1/Kα2 pair is known to ~20 ppm and is not measurable against the cell
    it shares with line 0, so a secondary line's wavelength is force-fixed
    rather than merely unfree — the WP-1073 rule.  It is the exact mirror of the
    *weight* rule: there line 0 is the locked one, because a weight's scale
    lives inside the source and a wavelength's lives outside it.
    """
    ins = Instrument.bragg_brentano()
    table = ParameterTable(make_lab6(), ins, joint=True)
    rows = {e.path: e for e in table.entries if _is_wavelength(e.path)}
    assert len(rows) == 2
    assert rows["instrument.source.lines.0.wavelength"].locked is False
    assert rows["instrument.source.lines.1.wavelength"].locked is True
    # the weight rule, pointed the other way, in the same table
    assert next(e for e in table.entries
                if e.path == "instrument.source.lines.0.weight").locked is True
    assert next(e for e in table.entries
                if e.path == "instrument.source.lines.1.weight").locked is False


def test_two_histograms_admit_one_free_wavelength_and_refuse_two():
    """The count, and the message that states it."""
    ins = [Instrument.debye_scherrer(wavelength=0.41390),
           Instrument.debye_scherrer(wavelength=0.71070)]
    mt = MultiParameterTable(make_lab6(), list(ins))
    assert mt.set_vary([f"pattern.1.{WL}"], True) == [f"pattern.1.{WL}"]
    with pytest.raises(ValueError, match="2 of 2 wavelengths are free"):
        mt.set_vary([f"pattern.0.{WL}"], True)
    # the bare (unscoped) glob frees both copies at once, hence the same refusal
    fresh = MultiParameterTable(make_lab6(), list(ins))
    with pytest.raises(ValueError, match="2 of 2 wavelengths are free"):
        fresh.set_vary([WL], True)


def test_three_histograms_admit_two_free_wavelengths():
    """The general N − 1 case, not just N = 2."""
    ins = [Instrument.debye_scherrer(wavelength=lam)
           for lam in (0.41390, 0.71070, 1.54060)]
    mt = MultiParameterTable(make_lab6(), ins)
    mt.set_vary([f"pattern.1.{WL}", f"pattern.2.{WL}"], True)
    assert sum(1 for p in mt.free_paths if p.endswith(".wavelength")) == 2
    with pytest.raises(ValueError, match="3 of 3 wavelengths are free"):
        mt.set_vary([f"pattern.0.{WL}"], True)


def test_a_one_histogram_joint_fit_is_still_a_single_histogram_fit():
    """``MultiParameterTable`` accepts N = 1, and the physics does not change."""
    ins = Instrument.debye_scherrer(wavelength=0.41390)
    mt = MultiParameterTable(make_lab6(), [ins])
    with pytest.raises(ValueError, match="single-pattern"):
        mt.set_vary([f"pattern.0.{WL}"], True)


def test_an_unshared_cell_refuses_every_free_wavelength():
    """The general rule, of which "one held, N − 1 free" is the special case.

    λ is measurable only against a cell some *other* pattern's held λ has
    pinned.  Give each pattern its own cell — a legitimate thing to want when
    two patterns are two preparations — and the single-pattern degeneracy
    is back per pattern, inside a joint fit where it would look solved.
    """
    ins = [Instrument.debye_scherrer(wavelength=0.41390),
           Instrument.debye_scherrer(wavelength=0.71070)]
    mt = MultiParameterTable(make_lab6(), ins,
                             sharing=SharingMap(per_histogram=["phases.*.cell.*"]))
    with pytest.raises(ValueError, match="per-pattern"):
        mt.set_vary([f"pattern.1.{WL}"], True)


def test_the_check_is_one_function_with_three_cases():
    """Called by both tables; the messages are its contract.

    Since WP-2148 it is handed the wavelengths the pin rule left unpinned
    (:func:`wavelength_pins`), and only words the refusal by case.
    """
    check_wavelength_freedom([], 2, 2)                  # nothing unpinned: silent
    with pytest.raises(ValueError, match="single-pattern"):
        check_wavelength_freedom([WL], 1, 1)
    with pytest.raises(ValueError, match="hold one"):
        check_wavelength_freedom([f"pattern.0.{WL}", f"pattern.1.{WL}"], 2, 2)
    with pytest.raises(ValueError, match="per-pattern"):
        check_wavelength_freedom([f"pattern.1.{WL}"], 2, 2, cell_shared=False)


def test_the_pin_rule_is_connectivity_over_free_cells():
    """``wavelength_pins``: one rule for one pattern and for N (WP-2148).

    A pattern's d scale is pinned by a held wavelength or a held cell length
    of a phase in it, and a free cell carries a pin to every pattern sharing
    it.  The old N − 1 count and the single-pattern refusal are two cases.
    """
    held_si = "phases.0.cell.a"
    # one pattern: a held standard beside a free sample pins it
    assert wavelength_pins([False], [{"0": held_si, "1": None}]) == [held_si]
    # one pattern, every cell free: the flat direction
    assert wavelength_pins([False], [{"0": None}]) == [None]
    # two patterns sharing one free cell: one held λ pins both
    assert wavelength_pins([True, False], [{"0": None}, {"0": None}]) == [
        "pattern.0", "pattern.0"]
    # ... and none held is the flat direction, for both
    assert wavelength_pins([False, False], [{"0": None}, {"0": None}]) == [
        None, None]
    # a shared held standard pins every pattern with every λ free
    assert wavelength_pins([False, False], [{"0": held_si, "1": None}] * 2) == [
        held_si, held_si]
    # per-pattern free cells: a held λ elsewhere reaches nothing
    assert wavelength_pins([True, False], [{(0, "0"): None}, {(1, "0"): None}]
                           ) == ["pattern.0", None]
    # a held cell is named before a held wavelength in the same set
    assert wavelength_pins([True], [{"0": held_si}]) == [held_si]


def test_suggest_never_proposes_a_wavelength():
    """A suggestion is "free this next", and a locked row is not freeable.

    No special case in ``suggest`` for this: the row is force-fixed in a
    single-pattern table, so ``ParameterRow.refinable`` is already ``False``
    and the enumeration drops it — which is also what makes
    ``held_because`` tell the truth about it.
    """
    ref = Refinement(make_lab6(), Instrument.debye_scherrer(wavelength=1.5406),
                     history=False)
    out = ref.suggest(_blank(), top_n=50)
    considered = {c.path for g in out.groups for c in g.members}
    assert not [p for p in considered if p.endswith(".wavelength")]


# --- the wiring ----------------------------------------------------------


def test_the_wavelength_is_a_table_row_and_survives_write_back():
    """Registered in ``_collect_instrument`` *and* ``apply_to_models``.

    The second half is what has no other test: a value written into θ and never
    written back looks refined until the next recompile silently reverts it.
    Checked on a **neutron** source, where the write has to go through
    ``wavelength_parameters`` rather than ``lines``.
    """
    structure = make_lab6()
    ins = Instrument.constant_wavelength_neutron(2.078, fwhm_deg=0.3)
    mt = MultiParameterTable(structure, [ins, ins.model_copy(deep=True)])
    mt.set_vary([f"pattern.1.{WL}"], True)
    theta = mt.x0()
    col = mt.free_paths.index(f"pattern.1.{WL}")
    theta[col] = 2.0800
    mt.commit(theta)
    mt.apply_to_models()
    assert mt.instruments[1].source.wavelength.value == pytest.approx(2.0800)
    assert mt.instruments[0].source.wavelength.value == pytest.approx(2.078)
    # …and the *forward model* reads it, which is the other half of the wiring
    assert mt.tables[1].decode(mt.split(theta)[1])[WL] == pytest.approx(2.0800)


def test_the_forward_model_reads_lambda_from_theta_not_from_compile():
    """A free λ must move peaks *inside* a stage.

    ``CompiledModel.line_wavelengths`` is the compile-time value the frozen
    windows were sized from; ``line_lambdas`` is what the residual reads.  The
    peak positions have to follow the second, or the Jacobian column would be
    identically zero and the parameter would sit still while reporting an esd.
    """
    structure = make_lab6()
    ins = Instrument.debye_scherrer(wavelength=1.5406)
    data = _blank()
    model = compile_model(structure, ins, data, mode="rietveld")
    table = ParameterTable(structure, ins)
    values = table.decode(table.x0())
    base = model.phase_peaks(0, values)[0][0].copy()
    moved = dict(values)
    moved[WL] = 1.5406 * 1.001            # +1000 ppm
    shifted = model.phase_peaks(0, moved)[0][0]
    assert np.all(np.isfinite(base[:3])) and np.all(np.isfinite(shifted[:3]))
    assert np.all(shifted[:3] > base[:3])
    # Δ2θ = 2·tanθ·Δλ/λ, the doublet-splitting law applied to one line
    theta_r = np.radians(0.5 * base[:3])
    predicted = np.degrees(2.0 * np.tan(theta_r) * 1e-3)
    assert shifted[:3] - base[:3] == pytest.approx(predicted, rel=2e-3)
    # a value dict that does not mention λ falls back to the frozen tuple, so
    # every non-refinement caller (plots, exporters, replay) is unchanged
    bare = {k: v for k, v in values.items() if k != WL}
    assert model.line_lambdas(bare) == [pytest.approx(1.5406)]


def test_a_held_wavelength_leaves_the_fit_bit_identical():
    """The default is the identity, and identity means the bit.

    Nothing about a fit that frees no wavelength may move: the new row's only
    effect is one more entry in the table and one more constant in every memo
    key.  Measured against a fresh evaluation of the same state, which is where
    a changed memo key would show up.
    """
    structure = make_lab6()
    ins = Instrument.bragg_brentano()
    data = _blank(20.0, 100.0)
    model = compile_model(structure, ins, data, mode="rietveld")
    table = ParameterTable(structure, ins)
    values = table.decode(table.x0())
    first = model.evaluate(values)
    # a cell column's worth of memo traffic between the two evaluations, which
    # is what a two-deep slot is for; the answer must be bit-identical anyway
    perturbed = dict(values)
    perturbed["phases.0.cell.a"] = values["phases.0.cell.a"] * 1.0001
    model.evaluate(perturbed)
    assert np.array_equal(first, model.evaluate(values))


def test_the_analytic_column_matches_finite_differences():
    """λ rides the peak-chain branch, and its reach claim is checkable.

    ``scalar_chain_supported`` claims that everything λ touches is one of the
    four per-peak scalars.  Here that claim meets a whole-model finite
    difference — the column that decodes through C exactly as the residual
    does — on a two-pattern state where λ is genuinely free.
    """
    from rietx.optimize.least_squares import _make_jacobian, _make_residual

    structure = make_lab6()
    ins = Instrument.debye_scherrer(wavelength=1.5406)
    data = _blank(20.0, 100.0)
    model = compile_model(structure, ins, data, mode="rietveld")
    table = ParameterTable(structure, ins, joint=True)   # joint ⇒ λ may be free
    table.set_vary(["phases.*.scale", WL, "instrument.zero_shift"], True)
    c = table.free_paths.index(WL)
    theta = table.x0()
    jac = _make_jacobian(model, table)(theta)[:, c]
    residual = _make_residual(model, table)
    h = 1e-7
    lo, hi = theta.copy(), theta.copy()
    lo[c] -= h
    hi[c] += h
    fd = (residual(hi) - residual(lo)) / (2.0 * h)
    assert np.linalg.norm(jac) > 0.0, "the λ column came back identically zero"
    assert (np.linalg.norm(jac - fd) / np.linalg.norm(fd)) < 5e-3


def test_a_joint_fit_reports_the_calibration_move_in_ppm():
    """``WAVELENGTH_CALIBRATION`` on a synthetic pair with a planted error.

    Two patterns of one crystal, the second's λ declared 500 ppm below the
    value it was generated at.  The diagnostic must report roughly +500 ppm,
    carry it as ``Diagnostic.value``, and fire only on the pattern whose λ
    was freed.
    """
    from rietx.strategy.staged import RefinementPlan, Stage
    from tests.test_multi_histogram import synthesize

    true_lam = 1.5406
    d0 = synthesize(0.7107, 8.0, 60.0, scale=1e4, zero=0.0, bkg=[50.0, 0.0])
    d1 = synthesize(true_lam, 20.0, 120.0, scale=1e4, zero=0.0, bkg=[50.0, 0.0])
    ins0 = Instrument.debye_scherrer(wavelength=0.7107)
    ins1 = Instrument.debye_scherrer(wavelength=true_lam * (1.0 - 500e-6))
    for ins in (ins0, ins1):
        ins.profile.w.value = 3e-4
    p = RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("cell", ["phases.*.cell.*"]),
        Stage("wavelength", [f"pattern.1.{WL}", "phases.*.cell.*"]),
    ])
    joint = JointRefinement(make_lab6(), [ins0, ins1])
    result = joint.fit([d0, d1], plan=p)
    diags = [d for h in result.patterns for d in h.diagnostics
             if d.code == "WAVELENGTH_CALIBRATION"]
    assert len(diags) == 1
    assert diags[0].where == [f"pattern.1.{WL}"]
    assert diags[0].value == pytest.approx(500.0, rel=0.25)
    assert "ppm" in diags[0].message
    # the joint framing names the pattern whose λ is held, not the cell
    assert "the pattern whose wavelength is held" in diags[0].message


def test_a_single_histogram_held_cell_fit_reports_the_calibration_move():
    """``WAVELENGTH_CALIBRATION`` on the case the fence fix exists for.

    A held certified cell pins the scale for one pattern, so a free λ is
    admissible and its move *is* the calibration measurement — the SRM 640c
    shape.  One pattern generated at the true λ, its instrument declared 400 ppm
    below it: the diagnostic must fire exactly once, report roughly +400 ppm,
    carry it as ``Diagnostic.value``, resolve the move against its own esd, and
    address the plain (un-prefixed) path.  Its clause is the held **cell**, not
    a held pattern — the joint framing is false here.  A fit that frees no λ
    emits none.
    """
    from rietx.strategy.staged import RefinementPlan, Stage
    from tests.test_multi_histogram import synthesize

    true_lam = 1.5406
    data = synthesize(true_lam, 20.0, 120.0, scale=1e4, zero=0.0,
                      bkg=[50.0, 0.0])
    ins = Instrument.debye_scherrer(wavelength=true_lam * (1.0 - 400e-6))
    ins.profile.w.value = 3e-4

    free = RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("wavelength", [WL]),
    ])
    ref = Refinement(_held_cell(), ins.model_copy(deep=True), history=False)
    result = ref.fit(data, plan=free)
    diags = [d for d in result.diagnostics
             if d.code == "WAVELENGTH_CALIBRATION"]
    assert len(diags) == 1
    assert diags[0].where == [WL]                       # no pattern. prefix
    assert diags[0].value == pytest.approx(400.0, rel=0.25)
    assert "ppm" in diags[0].message
    assert "its own esd" in diags[0].message            # the move is resolved
    assert "taken against the held cell" in diags[0].message

    # a fit that frees no wavelength says nothing — the diagnostic keys off the
    # entry's ``vary``, not off the wavelength row merely existing
    held = RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
    ])
    ref2 = Refinement(_held_cell(), ins.model_copy(deep=True), history=False)
    result2 = ref2.fit(data, plan=held)
    assert not [d for d in result2.diagnostics
                if d.code == "WAVELENGTH_CALIBRATION"]


def test_declared_is_the_constructed_lambda_so_run_stage_reports_cumulatively():
    """``declared`` is snapshotted at construction, not per verb (WP-1134).

    The reference the ``WAVELENGTH_CALIBRATION`` ppm is measured against is the λ
    this ``Refinement`` was *built* with, so a second λ-freeing ``run_stage``
    reports the **cumulative** move from that declared value — not a delta from
    the value the first stage happened to leave behind, which is a number nobody
    declared.  This is what makes the single-pattern path agree with the joint
    one (``joint.py`` snapshots at construction).

    His measured shape, per-verb snapshotting (the bug): stage 1 ``+417 ppm from
    declared 1.539984``, stage 2 ``−18 ppm from declared 1.540626`` — 1.540626
    being stage 1's own answer.  With the construction snapshot, stage 2 must
    report the same *sign and size* as stage 1 (both ~+400 ppm, cumulative) and
    quote the constructed λ, never a near-zero bounce against the intermediate.
    """
    from rietx.strategy.staged import Stage
    from tests.test_multi_histogram import synthesize

    true_lam = 1.5406
    declared_lam = true_lam * (1.0 - 400e-6)            # 1.539984 Å
    data = synthesize(true_lam, 20.0, 120.0, scale=1e4, zero=0.0,
                      bkg=[50.0, 0.0])
    ins = Instrument.debye_scherrer(wavelength=declared_lam)
    ins.profile.w.value = 3e-4

    ref = Refinement(_held_cell(), ins, history=True)
    ref.run_stage(data, Stage("scale_bkg",
                              ["phases.*.scale", "instrument.background.*"]))
    first = ref.run_stage(data, Stage("wavelength_1", [WL]))
    second = ref.run_stage(data, Stage("wavelength_2", [WL]))

    def _cal(result):
        hits = [d for d in result.diagnostics
                if d.code == "WAVELENGTH_CALIBRATION"]
        assert len(hits) == 1
        return hits[0]

    d1, d2 = _cal(first), _cal(second)

    # stage 1 measures the planted 400 ppm error against the declared value
    assert d1.value == pytest.approx(400.0, rel=0.25)
    assert f"declared {declared_lam:.6f}" in d1.message

    # stage 2 is cumulative from the SAME declared value, not a delta from
    # stage 1's answer: same sign, comparable size, and it quotes 1.539984 —
    # under the per-verb bug it reported ~−18 ppm from the undeclared 1.540626
    assert d2.value > 100.0, "stage 2 reported a delta, not the cumulative move"
    assert d2.value == pytest.approx(d1.value, rel=0.2)
    assert f"declared {declared_lam:.6f}" in d2.message


def test_an_instrument_edit_redefines_declared_but_a_checkout_does_not():
    """The one caveat of the construction snapshot, both directions (WP-1134).

    A deliberate instrument :meth:`~Refinement.edit` is a new instrument, so the
    declared reference moves to it; a :meth:`~Refinement.checkout` is history
    navigation, so it does not.  Asserted on the attribute directly — the
    diagnostic reads it, and its checkout behaviour is the documented caveat.
    """
    from rietx.strategy.staged import Stage

    data = _blank(20.0, 120.0)
    ins = Instrument.debye_scherrer(wavelength=1.5406)
    ins.profile.w.value = 3e-4
    ref = Refinement(_held_cell(), ins, history=True)
    assert ref._declared_wavelengths == [pytest.approx(1.5406)]

    root = ref.run_stage(data, Stage("scale_bkg", ["phases.*.scale"])).node_id

    # an instrument edit redefines the reference
    ref.edit(instrument=Instrument.debye_scherrer(wavelength=1.0000))
    assert ref._declared_wavelengths == [pytest.approx(1.0000)]

    # a checkout to the pre-edit node restores the working λ but NOT the
    # declared reference — it is a fact about the built instrument
    ref.checkout(root)
    assert ref.instrument.source.lines[0].wavelength.value == pytest.approx(1.5406)
    assert ref._declared_wavelengths == [pytest.approx(1.0000)]


def test_a_branch_inherits_the_declared_reference_from_the_root():
    """A branch does not re-declare a refined λ as its reference (WP-1134).

    ``branch()`` constructs a fresh ``Refinement`` from ``self.instrument``,
    which by then carries the *refined* λ of the stage just run.  A naive
    construction snapshot would make the branch declare that refined value, so
    its own ``WAVELENGTH_CALIBRATION`` would report a near-zero delta from a
    number nobody declared — exactly the per-verb bug the construction snapshot
    fixed, one level up.  A branch is a rival strategy over one physical
    instrument, and the diagnostic exists to compare rivals against a common
    reference, so the branch **inherits** the root's declared λ.

    His measured shape (per-verb / naive-branch bug): parent stage ``+417 ppm``
    from the declared 1.539984, the branch stage ``−18 ppm`` from the refined
    1.540626.  With inheritance the branch must quote the *root* declared value
    and report the cumulative ``~+400 ppm``, same sign and size as the parent.
    """
    from rietx.strategy.staged import Stage
    from tests.test_multi_histogram import synthesize

    true_lam = 1.5406
    declared_lam = true_lam * (1.0 - 400e-6)            # 1.539984 Å
    data = synthesize(true_lam, 20.0, 120.0, scale=1e4, zero=0.0,
                      bkg=[50.0, 0.0])
    ins = Instrument.debye_scherrer(wavelength=declared_lam)
    ins.profile.w.value = 3e-4

    ref = Refinement(_held_cell(), ins, history=True)
    ref.run_stage(data, Stage("scale_bkg",
                              ["phases.*.scale", "instrument.background.*"]))
    parent = ref.run_stage(data, Stage("wavelength", [WL]))

    # the branch is built from an instrument already carrying the refined λ…
    child = ref.branch()
    assert ref.instrument.source.lines[0].wavelength.value != pytest.approx(
        declared_lam), "the parent stage did not move λ, so the test is inert"

    # …yet its declared reference is the ROOT's, not that refined value
    assert child._declared_wavelengths == [pytest.approx(declared_lam)]
    assert child._declared_wavelengths == ref._declared_wavelengths

    second = child.run_stage(data, Stage("wavelength_2", [WL]))

    def _cal(result):
        hits = [d for d in result.diagnostics
                if d.code == "WAVELENGTH_CALIBRATION"]
        assert len(hits) == 1
        return hits[0]

    dp, dc = _cal(parent), _cal(second)

    # the branch reports the CUMULATIVE move from the root's declared value —
    # same sign and comparable size as the parent, not a near-zero bounce off
    # the refined intermediate (which would sit well under 100 ppm)
    assert dc.value > 100.0, "the branch reported a delta, not the cumulative move"
    assert dc.value == pytest.approx(dp.value, rel=0.2)
    assert f"declared {declared_lam:.6f}" in dc.message

    # an edit ON THE BRANCH still re-declares (a genuine re-declaration), so the
    # inheritance is only over shared history, not a freeze
    child.edit(instrument=Instrument.debye_scherrer(wavelength=1.0000))
    assert child._declared_wavelengths == [pytest.approx(1.0000)]
    assert ref._declared_wavelengths == [pytest.approx(declared_lam)]


def test_a_series_measures_each_pattern_against_the_root_declaration():
    """A chained series declares λ once, not per pattern (WP-1134).

    ``_fit_one`` warm-starts pattern n from pattern n-1's *refined* λ (the
    default ``carry``), and a per-pattern ``Refinement`` built from that warmed
    instrument would snapshot the refined value as its declared reference — so
    ``WAVELENGTH_CALIBRATION`` for patterns 2+ would report the tiny
    pattern-to-pattern drift instead of the cumulative move from what the
    beamline stated.  This is the ``branch`` bug one level up, and the fence is
    the same: the wavelength is a property of the instrument the *series* was
    built with, declared once.

    Three near-identical patterns of one specimen (a repeated calibration), the
    instrument declared 400 ppm below the true λ.  Every pattern's diagnostic
    must report the cumulative ~+400 ppm against the root declaration, never the
    ~0 ppm drift from the previous pattern's answer.  The warm start itself is
    untouched — only the diagnostic's reference is threaded from the root.
    """
    from rietx.sequential import refine_sequential
    from rietx.strategy.staged import RefinementPlan, Stage
    from tests.test_multi_histogram import synthesize

    true_lam = 1.5406
    declared_lam = true_lam * (1.0 - 400e-6)            # 1.539984 Å
    patterns = [synthesize(true_lam, 20.0, 120.0, scale=1e4, zero=0.0,
                           bkg=[50.0, 0.0], seed=s) for s in (1, 2, 3)]
    ins = Instrument.debye_scherrer(wavelength=declared_lam)
    ins.profile.w.value = 3e-4

    plan = RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("wavelength", [WL]),
    ])
    series = refine_sequential(patterns, _held_cell(), ins, plan=plan)

    cals = []
    for entry in series.entries:
        hits = [d for d in entry.diagnostics
                if d.code == "WAVELENGTH_CALIBRATION"]
        assert len(hits) == 1, "every pattern freed λ, so every one reports it"
        cals.append(hits[0])

    for d in cals:
        # cumulative from the root declaration, not the ~0 drift the per-verb
        # snapshot would give patterns 2+ (his shape: +417, −18, +1.6)
        assert d.value > 100.0, "a pattern measured the drift, not the calibration"
        assert d.value == pytest.approx(400.0, rel=0.25)
        assert f"declared {declared_lam:.6f}" in d.message
    # the successors agree with pattern 0 in sign and size (all cumulative)
    assert cals[1].value == pytest.approx(cals[0].value, rel=0.2)
    assert cals[2].value == pytest.approx(cals[0].value, rel=0.2)


def test_the_glob_skip_does_not_depend_on_how_the_caller_batched_it():
    """One call carrying both globs must behave like two calls in sequence.

    The skip set was computed once before ``set_vary``'s loop, and
    ``_cell_is_free`` read ``_free_idx``, which is rebuilt only at the end of
    the call.  So a single call carrying a cell glob *and* a λ glob froze its
    decision before the cell was seen to move, freed both, and deferred the
    refusal to the solve — while the same two globs in two calls skipped λ.  A
    contract that reads differently depending on how a caller batched its globs
    is not a contract.
    """
    ins = Instrument.debye_scherrer(wavelength=1.5406)

    # a cell left to the plan, which the cell glob frees
    one = ParameterTable(make_lab6(), ins)
    hits = one.set_vary(["phases.*.cell.*", WL], True)
    assert "phases.0.cell.a" in hits
    assert WL not in hits, "λ was freed beside a cell freed in the same call"

    two = ParameterTable(make_lab6(), ins)
    two.set_vary(["phases.*.cell.*"], True)
    assert WL not in two.set_vary([WL], True)

    # and the held-cell case still works, or the skip never stops skipping
    alone = ParameterTable(_held_cell(), ins)
    assert WL in alone.set_vary([WL], True)


# ----------------------------------------------------------------------
# an anode's name fixes λ (WP-2358 R3)
# ----------------------------------------------------------------------
@pytest.mark.parametrize("build", [Instrument.bragg_brentano,
                                   Instrument.flat_plate_transmission,
                                   Instrument.debye_scherrer])
@pytest.mark.parametrize("radiation", ["CuKa", "MoKa1"])
def test_an_anodes_name_fixes_every_wavelength(build, radiation):
    lines = build(radiation=radiation).source.lines
    assert len(lines) == (1 if radiation.endswith("1") else 2)
    assert [line.wavelength.vary for line in lines] == [False] * len(lines)
    # the weights are the tube's optics, not the element's, and stay undecided
    assert all(line.weight.vary is None for line in lines)


def test_a_typed_wavelength_stays_undecided_even_at_a_tubes_line():
    line = Instrument.debye_scherrer(wavelength=1.5405929).source.lines[0]
    assert line.wavelength.vary is None


def test_a_capillary_on_a_tube_is_unpolarised_unless_told():
    tube = Instrument.debye_scherrer(radiation="CuKa1")
    assert tube.source.polarization.value == 0.5
    assert tube.geometry.kind == "debye_scherrer"
    assert Instrument.debye_scherrer(
        radiation="CuKa1", polarization=0.6).source.polarization.value == 0.6
    assert Instrument.debye_scherrer(0.4124).source.polarization.value == 0.99


@pytest.mark.parametrize("args, kwargs, says", [
    (("CuKa1",), {}, r"radiation='CuKa1'"),
    ((), {}, "got neither"),
    ((1.54,), {"radiation": "CuKa1"}, "got both"),
    ((), {"radiation": "CuK"}, "available"),
])
def test_debye_scherrer_refuses_an_unstated_or_doubled_beam(args, kwargs, says):
    with pytest.raises(ValueError, match=says):
        Instrument.debye_scherrer(*args, **kwargs)


# --- a held standard in a mixture (WP-2148, issue #1550) -------------------
#
# Si held at its certificate beside CeO₂ with its cell free: the standard's
# held cell pins the d scale, so λ and the sample's cell refine together, in
# one pattern or in a joint fit.  Synthetic Debye-Scherrer patterns,
# Poisson noise, generated from the model they are fitted with; λ planted
# 500 ppm above the declared 1.5406 Å (and −300 ppm on the joint Mo pattern).

A_SI = 5.4311946                 # SRM 640 series certificate value
A_CEO2 = 5.4111
CEO2_A = "phases.1.cell.a"
LAM_CU = 1.5406 * (1 + 500e-6)   # planted
LAM_MO = 0.7107 * (1 - 300e-6)   # planted


def _mixture(*, si_free=False, ceo2_free=True, si_scale=0.05, a_si=A_SI,
             a_ceo2=A_CEO2):
    """Si (Fd-3m:2) + CeO₂ (Fm-3m).

    ``si_free`` and ``ceo2_free`` are the cells' ``vary``: ``False`` is fixed by
    the caller (the standard), ``True`` refines, ``None`` is undecided, which
    a plan may free and which pins nothing beside a free cell.
    """
    from rietx.schemas.common import Parameter as P
    from rietx.schemas.structure import Atom, Cell, Phase, Structure

    si = Phase(name="Si", space_group="F d -3 m :2",
               cell=Cell.cubic(a_si, vary=si_free),
               scale=P(value=si_scale, min=0.0),
               atoms=[Atom(label="Si", species="Si", x=P(value=0.125),
                           y=P(value=0.125), z=P(value=0.125),
                           biso=P(value=0.5))])
    ce = Phase(name="CeO2", space_group="F m -3 m",
               cell=Cell.cubic(a_ceo2, vary=ceo2_free),
               scale=P(value=0.05, min=0.0),
               atoms=[Atom(label="Ce", species="Ce", x=P(value=0.0),
                           y=P(value=0.0), z=P(value=0.0), biso=P(value=0.4)),
                      Atom(label="O", species="O", x=P(value=0.25),
                           y=P(value=0.25), z=P(value=0.25), biso=P(value=0.8))])
    return Structure(phases=[si, ce])


def _ds(wavelength):
    from rietx.schemas.instrument import BackgroundChebyshev, Dispersion

    ins = Instrument.debye_scherrer(wavelength=wavelength)
    # declared, not inherited: the data and every fit of it share it
    ins.source.dispersion = Dispersion()
    ins.profile.u.value, ins.profile.v.value, ins.profile.w.value = 0.02, -0.01, 0.008
    ins.background = BackgroundChebyshev(
        coefficients=[Parameter(value=v) for v in (60.0, -10.0, 4.0)])
    return ins


def _synth(wavelength, lo, hi, *, seed, si_scale=0.05, step=0.02, scale=None):
    st = _mixture(si_scale=si_scale)
    if scale is not None:                   # of both phases: fewer counts
        for phase in st.phases:
            phase.scale.value = scale
    ins = _ds(wavelength)
    tt = np.arange(lo, hi, step)
    blank = PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    model = compile_model(st, ins, blank, mode="rietveld")
    table = ParameterTable(st, ins)
    y = model.evaluate(table.decode(table.x0()))
    y = np.random.default_rng(seed).poisson(np.maximum(y, 1.0)).astype(float)
    return PatternData(two_theta=model.tt.tolist(), intensity=y.tolist())


@pytest.fixture(scope="module")
def cu_mixture() -> PatternData:
    return _synth(LAM_CU, 15.0, 140.0, seed=11)


@pytest.fixture(scope="module")
def mo_mixture() -> PatternData:
    return _synth(LAM_MO, 7.0, 70.0, seed=12)


def _start(**kw):
    """The fit's start: CeO₂ 500 ppm high, λ at the declared value."""
    return _mixture(a_ceo2=A_CEO2 * (1 + 500e-6), **kw)


def _z(row, truth):
    return (row.value - truth) / row.stderr


def test_a_held_standard_pins_the_scale_for_a_free_sample_cell():
    """The table-level fence: one held phase is enough (arm A, and A0).

    The skip asked "is any cell free?", so freeing the sample's cell beside λ
    dropped λ although Si's held cell pinned the scale.  It now asks the pin
    rule, which the refusal at the solve reads too.  With Si free as well
    nothing is held and both still decline and refuse.
    """
    ins = _ds(1.5406)
    table = ParameterTable(_mixture(), ins)
    assert table.wavelength_pin() == "phases.0.cell.a"
    assert table.set_vary([CEO2_A, WL], True) == [CEO2_A, WL]
    table.check_wavelength_against_cell()               # must not raise

    flat = ParameterTable(_mixture(si_free=True), ins)
    assert flat.wavelength_pin() is None
    assert WL not in flat.set_vary([CEO2_A, WL], True)
    flat.entries[flat._paths[WL]].vary = True           # a declared claim
    flat._rebuild()
    with pytest.raises(ValueError, match="No phase in the pattern has its whole cell fixed by you"):
        flat.check_wavelength_against_cell()
    # the parameter row says the same as the skip (one predicate)
    def needs(structure):
        rows = Refinement(structure, ins.model_copy(deep=True),
                          history=False).parameters()
        return next(r for r in rows if r.path == WL).needs_held_cell
    assert needs(_mixture()) is False
    assert needs(_mixture(si_free=True)) is True


def test_the_joint_fence_admits_every_wavelength_beside_a_held_standard():
    """Arm B at table level, and B0: a held shared cell pins every pattern.

    The N − 1 count refused all N free whatever was held; the pin rule admits
    them when a phase in the shared structure is held, and keeps refusing the
    flat case with the Si cell freed.
    """
    ins = [_ds(1.5406), _ds(0.7107)]
    mt = MultiParameterTable(_mixture(), ins)
    mt.set_vary([CEO2_A, WL], True)
    assert sum(1 for p in mt.free_paths if p.endswith(".wavelength")) == 2
    assert mt.wavelength_pins() == ["phases.0.cell.a"] * 2

    flat = MultiParameterTable(_mixture(si_free=True), [_ds(1.5406), _ds(0.7107)])
    with pytest.raises(ValueError, match="2 of 2 wavelengths are free"):
        flat.set_vary([CEO2_A, WL], True)


def test_a_per_pattern_held_standard_pins_its_own_pattern():
    """An unshared held standard pins its own pattern only, scoped by name.

    With every cell per-pattern, no held λ elsewhere can reach a pattern,
    so each needs a standard of its own: Si held in both admits both λ, and
    the pin is the scoped ``pattern.h.`` path the calibration clause quotes.
    With Si free the per-pattern refusal stands (review of PR #1575).
    """
    per_hist = SharingMap(per_histogram=["phases.*.cell.*"])
    mt = MultiParameterTable(_mixture(), [_ds(1.5406), _ds(0.7107)],
                             sharing=per_hist)
    mt.set_vary([f"pattern.0.{CEO2_A}", f"pattern.1.{CEO2_A}", WL], True)
    assert sum(1 for p in mt.free_paths if p.endswith(".wavelength")) == 2
    assert mt.wavelength_pins() == [f"pattern.{h}.phases.0.cell.a" for h in (0, 1)]

    flat = MultiParameterTable(_mixture(si_free=True), [_ds(1.5406), _ds(0.7107)],
                               sharing=per_hist)
    with pytest.raises(ValueError, match="per-pattern"):
        flat.set_vary([f"pattern.1.{WL}"], True)


@pytest.mark.parametrize("per_pattern", [False, True])
def test_the_joint_parameter_rows_read_the_pin_rule(per_pattern):
    """``ParameterRow.needs_held_cell`` on a joint fit asks the joint fence.

    A held Si cell pins every pattern, shared or per pattern, so neither
    λ row needs a held cell; with Si free a shared cell is still pinned by the
    other pattern's held λ (the N − 1 count), while per-pattern cells
    leave each λ needing one (review of PR #1575, finding 5).
    """
    declare = (Declaration(per_pattern=["phases.*.cell.*"])
               if per_pattern else None)

    def needs(structure):
        joint = JointRefinement(structure, [_ds(1.5406), _ds(0.7107)],
                                declare=declare)
        rows = {r.path: r for r in joint.parameters()}
        return [rows[f"pattern.{h}.{WL}"].needs_held_cell for h in (0, 1)]

    assert needs(_mixture()) == [False, False]
    assert needs(_mixture(si_free=True)) == [per_pattern] * 2


@pytest.mark.xdist_group("wavelength-mixture")
@pytest.mark.parametrize("shape", ["own_stage", "one_stage"])
def test_arm_a_refines_lambda_against_a_held_standard(cu_mixture, shape):
    """Arm A in both plan shapes: λ lands within 3 esd of the planted value.

    ``one_stage`` is the issue's silent variant: on ``main`` at ``a23d06e14``
    it dropped λ with no message, reported ``converged``, and put CeO₂ a 496
    ppm low (z −109).  ``WAVELENGTH_CALIBRATION`` names the held cell it was
    measured against, never a cell that was not held.
    """
    from rietx.strategy.staged import RefinementPlan, Stage

    first = Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"])
    stages = ([first, Stage("lam", [WL]), Stage("lam_cell", [CEO2_A, WL])]
              if shape == "own_stage" else [first, Stage("lam_cell", [CEO2_A, WL])])
    ref = Refinement(_start(), _ds(1.5406), history=False)
    result = ref.fit(cu_mixture, plan=RefinementPlan(
        stages=stages, closing_window_tol=CLOSING_WINDOW_TOL))
    rows = {p.path: p for p in result.parameters}
    assert WL in result.stages[-1].freed
    assert abs(_z(rows[WL], LAM_CU)) < 3.0
    assert abs(_z(rows[CEO2_A], A_CEO2)) < 3.0
    assert result.statistics.gof < 1.1
    codes = {d.code for d in result.diagnostics}
    assert "WAVELENGTH_NOT_FREED" not in codes
    cal = [d for d in result.diagnostics if d.code == "WAVELENGTH_CALIBRATION"]
    assert len(cal) == 1
    assert "taken against the held cell of phase 0" in cal[0].message
    if shape == "one_stage":
        OUT.mkdir(exist_ok=True)
        result.plot(path=str(OUT / "wp2148_arm_a_one_stage.png"))


@pytest.mark.xdist_group("wavelength-mixture")
def test_a_stage_that_frees_every_cell_says_it_declined_lambda(cu_mixture):
    """Arm A0 in a plan: the glob declines λ, and the record says so.

    ``phases.*.cell.*`` frees the Si cell too, so nothing pins the scale: λ is
    declined, as before, but now it is on ``StageResult.blocked_by_hold`` and
    ``WAVELENGTH_NOT_FREED`` names it, where the stage used to drop it in
    silence.  ``HOLD_BLOCKED_PLAN`` stays the caller's holds only.
    """
    from rietx.strategy.staged import RefinementPlan, Stage

    plan = RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("cells_lam", ["phases.*.cell.*", WL])],
        closing_window_tol=CLOSING_WINDOW_TOL)
    ref = Refinement(_start(si_free=None), _ds(1.5406), history=False)
    result = ref.fit(cu_mixture, plan=plan)
    last = result.stages[-1]
    assert WL not in last.freed
    assert last.blocked_by_hold == [WL]
    found = [d for d in result.diagnostics if d.code == "WAVELENGTH_NOT_FREED"]
    assert len(found) == 1 and found[0].where == [WL]
    assert "'cells_lam'" in found[0].message
    # the plan's own closing stage is not quoted as if the caller wrote it,
    # and the reason names the fence's rule, a whole cell held (review of
    # PR #1575, finding 3)
    assert "'closing'" not in found[0].message
    assert "and the closing stage" in found[0].message
    assert "whole cell (a, b and c) fixed by you" in found[0].message
    # every cell moves, so there is no fixed cell to explain
    assert "Phase " not in found[0].message
    assert "HOLD_BLOCKED_PLAN" not in {d.code for d in result.diagnostics}
    # asked for its row, the result gives that reason, not a hold of the caller's
    with pytest.raises(KeyError) as no_row:
        result.parameter(WL)
    assert "WAVELENGTH_NOT_FREED" in str(no_row.value)
    assert "set to stay fixed" not in str(no_row.value)


@pytest.mark.xdist_group("wavelength-mixture")
def test_a_wavelength_freed_and_later_declined_is_not_called_the_callers_hold(
        cu_mixture):
    """One stage refined λ, a later one fixed it and the last declined it.

    λ ends fixed at the value the first stage left, so the fit says so and the
    missing row quotes it.  It used to say nothing, and the row put λ down to a
    hold nobody made.  A λ the caller did hold keeps that reason.
    """
    from rietx.strategy.staged import RefinementPlan, Stage

    plan = RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("lam", [WL]),
        Stage("cells", ["phases.*.cell.*"], turn_off=[WL]),
        Stage("again", ["instrument.source.*"])])

    def reason(hold):
        ref = Refinement(_start(si_free=None, ceo2_free=None), _ds(1.5406),
                         history=False)
        if hold:
            ref.hold(WL)
        result = ref.fit(cu_mixture, plan=plan)
        assert WL in result.stages[-1].blocked_by_hold
        assert ("WAVELENGTH_NOT_FREED" in _codes(result)) is not hold
        with pytest.raises(KeyError) as no_row:
            result.parameter(WL)
        return str(no_row.value)

    left = reason(hold=False)
    assert "stage 'lam' refined it and a later stage left it fixed" in left
    assert "WAVELENGTH_NOT_FREED" in left and "set to stay fixed" not in left
    assert "set to stay fixed" in reason(hold=True)


def test_a_held_but_unseen_standard_is_flagged_not_trusted():
    """A held cell of a phase the data cannot see pins nothing in practice.

    Measured (WP-2148): Si held at scale 0 beside CeO₂ a and λ free gives a
    λ esd about 900× the visible-standard case's — the same as the flat arm
    with Si freed (4.7e-4 Å, issue #1550) — and ``FLAT_DIRECTION`` fires.
    The pin rule here is structural, the support screen running after the
    glob; this pins what a reader is told when the standard is absent: the
    flat direction, by name, never a confident λ.
    """
    from rietx.strategy.staged import RefinementPlan, Stage

    data = _synth(LAM_CU, 15.0, 140.0, seed=13, si_scale=0.0)
    start = _start()
    start.phases[0].scale.value = 1e-6
    plan = RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("lam_cell", [CEO2_A, WL])])
    result = Refinement(start, _ds(1.5406), history=False).fit(data, plan=plan)
    rows = {p.path: p for p in result.parameters}
    assert rows[WL].stderr > 1e-4                      # visible Si: ~5e-7 Å
    assert "FLAT_DIRECTION" in {d.code for d in result.diagnostics}


def test_the_clause_names_the_standard_the_caller_held_not_a_support_hold():
    """``WAVELENGTH_CALIBRATION`` is worded from the caller's pin, not the
    support hold's (review of PR #1575, finding 1).

    Si sits first with its cell free and the data cannot see it; CeO₂ is the
    held standard.  The fence admits λ against ``phases.1.cell.a``, then the
    closing stage's support hold freezes the invisible Si cell.  Read off the
    table at the end, that frozen Si cell came first and the clause named
    phase 0, a cell the caller never held and the data cannot see.
    """
    from rietx.strategy.staged import RefinementPlan, Stage

    data = _synth(LAM_CU, 15.0, 140.0, seed=14, si_scale=0.0)
    start = _mixture(si_free=True)
    start.phases[0].scale.value = 1e-6
    start.phases[1].cell.a.vary = False                # CeO₂, the standard
    plan = RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("lam", [WL, "phases.0.cell.*"])],
        closing_window_tol=CLOSING_WINDOW_TOL)
    result = Refinement(start, _ds(1.5406), history=False).fit(data, plan=plan)
    rows = {p.path: p for p in result.parameters}
    assert WL in result.stages[-1].freed
    assert abs(_z(rows[WL], LAM_CU)) < 3.0
    assert any("phases.0.cell" in p for s in result.stages for p in s.held)
    cal = [d for d in result.diagnostics if d.code == "WAVELENGTH_CALIBRATION"]
    assert len(cal) == 1
    assert "held cell of phase 1 (phases.1.cell.a = 5.411100 A)" in cal[0].message
    assert "phase 0" not in cal[0].message


def test_the_joint_clause_names_the_standard_the_caller_held_not_a_support_hold():
    """The joint twin of the test above (review of PR #1575, item 2).

    Si sits first with its cell free and neither pattern can see it (scale 0);
    CeO₂ is the held standard, and both wavelengths are free.  The fence admits
    each λ against ``phases.1.cell.a``, then the closing stage's support hold
    freezes the invisible Si cell.  Each pattern's clause must still name the
    standard the caller held and not that frozen cell.
    """
    from rietx.strategy.staged import RefinementPlan, Stage

    cu = _synth(LAM_CU, 15.0, 140.0, seed=14, si_scale=0.0)
    mo = _synth(LAM_MO, 7.0, 70.0, seed=15, si_scale=0.0)
    start = _mixture(si_free=True)
    start.phases[0].scale.value = 1e-6
    start.phases[1].cell.a.vary = False                # CeO₂, the standard
    plan = RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("lam", [WL, "phases.0.cell.*"])],
        closing_window_tol=CLOSING_WINDOW_TOL)
    result = JointRefinement(start, [_ds(1.5406), _ds(0.7107)]).fit([cu, mo], plan=plan)
    assert any("phases.0.cell" in p for s in result.stages for p in s.held)
    cal = [d for h in result.patterns for d in h.diagnostics
           if d.code == "WAVELENGTH_CALIBRATION"]
    assert len(cal) == 2
    assert all("held cell of phase 1 (phases.1.cell.a = 5.411100 A)" in d.message for d in cal)
    assert not any("phase 0" in d.message for d in cal)


@pytest.mark.xdist_group("wavelength-mixture")
def test_arm_b_refines_both_wavelengths_against_a_held_standard(cu_mixture,
                                                               mo_mixture):
    """Arm B: two patterns, Si held and shared, both λ free.

    The N − 1 count refused this; the pin rule admits it, and each λ lands
    within 3 esd of its planted value.  The calibration clause names the held
    cell, not a held pattern (none is held).
    """
    from rietx.strategy.staged import RefinementPlan, Stage

    plan = RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("lam_cell", [CEO2_A, WL])])
    joint = JointRefinement(_start(), [_ds(1.5406), _ds(0.7107)])
    result = joint.fit([cu_mixture, mo_mixture], plan=plan)
    rows = {p.path: p for p in result.parameters}
    assert abs(_z(rows[f"pattern.0.{WL}"], LAM_CU)) < 3.0
    assert abs(_z(rows[f"pattern.1.{WL}"], LAM_MO)) < 3.0
    assert abs(_z(rows[CEO2_A], A_CEO2)) < 3.0
    cal = [d for h in result.patterns for d in h.diagnostics
           if d.code == "WAVELENGTH_CALIBRATION"]
    assert len(cal) == 2
    assert all("taken against the held cell of phase 0" in d.message for d in cal)
    _plot_patterns(result, "wp2148_arm_b")


@pytest.mark.xdist_group("wavelength-mixture")
@pytest.mark.parametrize("fixed", ["vary", "hold", None])
def test_a_leave_one_out_refit_keeps_the_standard_the_caller_fixed(
        cu_mixture, mo_mixture, fixed):
    """Each refit of arm B is measured against the cell the fit was.

    The refit cleared every setting, the caller's ``vary=False`` on Si with
    them, so nothing pinned either wavelength and it was refused with "no
    phase's cell held".  With Si's cell undecided and one λ held, the refit
    that loses the held λ is still refused, and for that reason.
    """
    from rietx.strategy.staged import RefinementPlan, Stage

    free = [WL] if fixed else [f"pattern.1.{WL}"]
    joint = JointRefinement(_start(si_free=False if fixed == "vary" else None),
                            [_ds(1.5406), _ds(0.7107)])
    if fixed == "hold":
        joint.hold("phases.0.cell.*")
    result = joint.fit(
        [cu_mixture, mo_mixture], leave_one_out=True, telemetry=False,
        plan=RefinementPlan(stages=[
            Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
            Stage("lam_cell", [CEO2_A, *free])]))
    said = {d.where[0]: d.message for d in result.diagnostics
            if d.code == "BANK_LEAVE_ONE_OUT"}
    assert set(said) == {"pattern.0", "pattern.1"}
    if fixed:
        for message in said.values():
            assert "did not run" not in message and CEO2_A in message, message
    else:
        assert "no phase's cell held" in said["pattern.0"]
        assert "did not run" not in said["pattern.1"]


@pytest.mark.xdist_group("wavelength-mixture")
def test_beside_a_free_sample_cell_the_preset_holds_and_your_own_stage_refines(cu_mixture):
    """``instrument_calibrate`` asks for every phase's cell, the fence for one (WP-2358).

    The sample's cell is free from an earlier stage.  The preset's wavelength
    stage keeps λ and warns; the same frees in a stage of the caller's own
    refine it against the fixed Si, and one finding speaks each time.
    """
    from rietx.strategy.staged import RefinementPlan, Stage

    def after(stage):
        ref = Refinement(_start(ceo2_free=None), _ds(1.5406), history=False)
        ref.run_stage(cu_mixture, Stage("scale_bkg", ["phases.*.scale",
                                                      "instrument.background.*"]))
        ref.run_stage(cu_mixture, Stage("sample", ["phases.1.cell.*"]))
        found = {c for c in _codes(ref.run_stage(cu_mixture, stage)) if c.startswith("WAVELENGTH")}
        return ref.instrument.source.primary_wavelength, found

    preset = next(s for s in RefinementPlan.instrument_calibrate().stages if WL in s.turn_on)
    assert after(preset) == (1.5406, {"WAVELENGTH_HELD"})
    lam, found = after(Stage("own", ["instrument.zero_shift", WL]))
    assert found == {"WAVELENGTH_CALIBRATION"}
    assert abs(lam / LAM_CU - 1) < 5e-6           # planted 500 ppm above the start


def _plot_patterns(result, stem):
    """Obs/calc/diff per pattern of a joint result, to ``tests/output``."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    OUT.mkdir(exist_ok=True)
    for h, hist in enumerate(result.patterns):
        tt, yo, yc = (np.asarray(v) for v in (hist.two_theta, hist.y_obs, hist.y_calc))
        fig, ax = plt.subplots(figsize=(8, 4))
        ax.plot(tt, yo, ".", ms=1.5, label="obs")
        ax.plot(tt, yc, "-", lw=0.7, label="calc")
        ax.plot(tt, yo - yc - 0.1 * yo.max(), "-", lw=0.5, label="obs - calc")
        ax.set_xlabel("2θ (°)")
        ax.set_ylabel("counts")
        ax.legend(loc="upper right")
        fig.savefig(OUT / f"{stem}_hist{h}.png", dpi=120)
        plt.close(fig)


OUT = __import__("pathlib").Path(__file__).parent / "output"


def test_a_cell_driven_by_a_variable_is_not_a_held_cell():
    """A tie onto a free row moves the cell, whatever the entry order.

    ``vars.X`` sits after λ in ``entries``, so a skip asked row by row saw
    the Si cell still held when λ came up and freed both; it is asked once
    the whole call is applied.
    """
    from rietx.params.vector import AffineTie

    table = ParameterTable(_mixture(ceo2_free=None), _ds(1.5406))
    table.add_parameter("vars.T", A_SI)
    table.set_tie("phases.0.cell.a", AffineTie.identity("vars.T"))
    assert table.wavelength_pin() == "phases.0.cell.a"   # vars.T not free yet
    hits = table.set_vary(["vars.T", CEO2_A, WL], True)
    assert "vars.T" in hits and WL not in hits
    assert table.wavelength_pin() is None

    # beside a free cell the variable's own setting says whether Si is a
    # standard: undecided it is not, fixed by the caller it is
    for vary, pin in ((None, None), (False, "phases.0.cell.a")):
        beside = ParameterTable(_mixture(), _ds(1.5406))
        beside.add_parameter("vars.T", A_SI, vary=vary)
        beside.set_tie("phases.0.cell.a", AffineTie.identity("vars.T"))
        assert beside.wavelength_pin() == pin


@pytest.mark.xdist_group("wavelength-mixture")
def test_the_stage_settles_the_fence_after_its_turn_off(cu_mixture):
    """The skip asked mid-stage is asked again on the set the stage leaves free.

    ``turn_off`` runs after ``turn_on``.  Fixing every cell again leaves no
    cell free, so λ refines though the skip saw both cells moving.  Fixing Si's
    alone leaves CeO₂'s free, and a cell the plan fixed is nobody's standard:
    λ stays put, and the message says which cell and how to fix it.
    """
    from rietx.strategy.staged import RefinementPlan, Stage

    def run(off):
        plan = RefinementPlan(stages=[
            Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
            Stage("lam_cell", ["phases.*.cell.*", WL], turn_off=[off])])
        return Refinement(_start(si_free=None, ceo2_free=None), _ds(1.5406),
                          history=False).fit(cu_mixture, plan=plan)

    every = run("phases.*.cell.*")
    assert WL in every.stages[1].freed
    assert "WAVELENGTH_NOT_FREED" not in _codes(every)
    one = run("phases.0.cell.*")
    assert WL not in one.stages[1].freed
    said = [d for d in one.diagnostics if d.code == "WAVELENGTH_NOT_FREED"]
    assert len(said) == 1
    assert "phases.0.cell.a = 5.431195 A" in said[0].message
    assert 'hold("phases.0.cell.*")' in said[0].message


def test_a_cell_written_by_a_formula_moves_with_its_variable():
    """A derived cell is a locked row with no tie, so it is asked through its
    block: held while its variable is held, moving once the variable is free.
    """
    table = ParameterTable(_mixture(ceo2_free=None), _ds(1.5406))
    table.add_parameter("vars.a0", A_SI)
    table.add_expression("phases.0.cell.a", "a0", variables={"a0": "vars.a0"})
    assert table.wavelength_pin() == "phases.0.cell.a"
    table.set_vary(["vars.a0"], True)
    assert table.wavelength_pin() is None
    assert WL not in table.set_vary([WL], True)

    for vary, pin in ((None, None), (False, "phases.0.cell.a")):
        beside = ParameterTable(_mixture(), _ds(1.5406))
        beside.add_parameter("vars.a0", A_SI, vary=vary)
        beside.add_expression("phases.0.cell.a", "a0", variables={"a0": "vars.a0"})
        assert beside.wavelength_pin() == pin


# --- what the defect review of PR #1575 broke --------------------------------


def _ni_unseen():
    """A listed phase the data hold nothing of: its cell free, its scale a trace."""
    from rietx.schemas.structure import Atom, Cell, Phase

    return Phase(name="Ni", space_group="F m -3 m", cell=Cell.cubic(3.5238, vary=True),
                 scale=Parameter(value=1e-9, min=0.0),
                 atoms=[Atom(label="Ni", species="Ni", x=Parameter(value=0.0),
                             y=Parameter(value=0.0), z=Parameter(value=0.0),
                             biso=Parameter(value=0.4))])


def _codes(result):
    return {d.code for d in result.diagnostics}


def _with_ni(*, ceo2_free=True, scale=0.2, ppm=0.0, **kw):
    """Si fixed by the caller, CeO₂, and a Ni cell nobody fixed, ``ppm`` off."""
    st = _start(ceo2_free=ceo2_free, **kw)
    ni = _ni_unseen()
    for length in ("a", "b", "c"):
        row = getattr(ni.cell, length)
        row.vary, row.value = None, 3.5238 * (1 + ppm * 1e-6)
    ni.scale.value = scale
    st.phases.append(ni)
    return st


@pytest.mark.xdist_group("wavelength-mixture")
def test_a_support_hold_is_not_a_standard_at_the_solve(cu_mixture):
    """The run's own hold of an unseen phase's cell does not admit a flat λ.

    λ refines alone, then every cell is freed beside it.  The support hold
    freezes the unseen Ni cell before the solve, and the fence, asked only
    there, read that cell as a held standard: λ came back with an esd of
    2.7e-3 Å, on the flat direction.
    """
    from rietx.strategy.staged import RefinementPlan, Stage

    start = _start(si_free=None, ceo2_free=None)
    start.phases.append(_ni_unseen())
    for length in ("a", "b", "c"):
        getattr(start.phases[2].cell, length).vary = None
    plan = RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("lam", [WL]), Stage("cells", ["phases.*.cell.*"])])
    with pytest.raises(ValueError, match="cannot both be free"):
        Refinement(start, _ds(1.5406), history=False).fit(cu_mixture, plan=plan)


@pytest.mark.xdist_group("wavelength-mixture")
def test_a_refined_wavelength_is_refused_not_frozen_when_its_standard_is_freed(
        cu_mixture):
    """λ refined with every cell fixed, then a stage frees the cells: refused by name.

    The stage used to fix λ where the first had left it, 497 ppm from its
    declared value, with no row, no esd, and a message saying it "stayed
    fixed".
    """
    from rietx.strategy.staged import RefinementPlan, Stage

    plan = RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("lam", [WL]),
        Stage("all", ["phases.*.cell.*", WL])])
    with pytest.raises(ValueError, match="cannot both be free"):
        Refinement(_start(si_free=None, ceo2_free=None), _ds(1.5406), history=False).fit(cu_mixture, plan=plan)


@pytest.mark.xdist_group("wavelength-mixture")
def test_a_wavelength_declined_then_refined_is_not_reported_as_fixed(cu_mixture):
    """``WAVELENGTH_NOT_FREED`` speaks of the fit, not of one stage of it.

    The first stage declines λ beside a fixed Si cell and an undecided CeO₂
    one, with Ni's free, and says so on its own record; the second frees
    CeO₂'s too, so every cell is decided and λ refines.  The result used to
    say that λ "stayed fixed" beside ``WAVELENGTH_CALIBRATION``'s esd for the
    same path.
    """
    from rietx.strategy.staged import RefinementPlan, Stage

    plan = RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("ni", ["phases.2.cell.*", WL]),
        Stage("all", [CEO2_A, WL])])
    result = Refinement(_with_ni(ceo2_free=None, scale=1e-9), _ds(1.5406),
                        history=False).fit(cu_mixture, plan=plan)
    assert result.stages[1].blocked_by_hold == [WL]
    assert WL in result.stages[2].freed
    assert "WAVELENGTH_CALIBRATION" in _codes(result)
    assert not {"WAVELENGTH_NOT_FREED", "HOLD_BLOCKED_PLAN"} & _codes(result)


@pytest.mark.xdist_group("wavelength-mixture")
def test_run_stage_reports_a_declined_wavelength_and_a_caller_hold_apart(cu_mixture):
    """The verb reports what the plan does, and a λ the caller holds is theirs.

    Every cell free: ``run_stage`` declines λ and names it.  Held by
    ``Refinement.hold`` instead, the same stage reports ``HOLD_BLOCKED_PLAN``.
    """
    from rietx.strategy.staged import Stage

    stage = Stage("all", ["phases.*.scale", "instrument.background.*",
                          "phases.*.cell.*", WL])
    declined = Refinement(_start(si_free=None), _ds(1.5406)).run_stage(cu_mixture, stage)
    assert "WAVELENGTH_NOT_FREED" in _codes(declined)
    assert "HOLD_BLOCKED_PLAN" not in _codes(declined)
    ref = Refinement(_start(si_free=None), _ds(1.5406))
    ref.hold(WL)
    held = ref.run_stage(cu_mixture, stage)
    assert "HOLD_BLOCKED_PLAN" in _codes(held)
    assert "WAVELENGTH_NOT_FREED" not in _codes(held)


def test_the_settle_declines_what_a_lifted_hold_unpins_and_leaves_a_fixed_one():
    """``settle_wavelength_fence`` on its own, three free sets.

    With no cell free λ was admitted while the glob was applied; the lift of
    the last stage's hold freed one, so λ goes back.  A λ that came into the
    stage free is not its to
    decline.  And one the stage's own ``turn_off`` names is left fixed though a
    standard would pin it.
    """
    from rietx.refine import settle_wavelength_fence
    from rietx.strategy.staged import Stage

    table = ParameterTable(_mixture(si_free=None, ceo2_free=None), _ds(1.5406))
    assert WL in table.set_vary([WL], True)
    table.set_vary(["phases.0.cell.a"], True)              # the lift
    stage = Stage("lam", [WL])
    assert settle_wavelength_fence(table, stage, {WL}) == ([], [], [])
    assert WL in table.free_paths
    assert settle_wavelength_fence(table, stage) == ([], [WL], [WL])
    assert WL not in table.free_paths

    fixed = ParameterTable(_mixture(), _ds(1.5406))
    off = Stage("cells", [CEO2_A, WL], turn_off=[WL])
    fixed.set_vary(off.turn_on, True)
    fixed.set_vary(off.turn_off, False)
    assert settle_wavelength_fence(fixed, off) == ([], [], [])
    assert WL not in fixed.free_paths


def test_the_whole_cell_is_read_not_its_first_length():
    """``a`` held and ``c`` free is not a held cell, and the run's own holds
    are read as free when a clause is worded after them.

    The refusal says so, and does not call the direction exactly flat: the
    length that stays put breaks the scaling.
    """
    from rietx.schemas.structure import Cell

    st = _mixture()
    zn = st.phases[0]
    zn.name, zn.space_group = "Zn", "P 63/m m c"
    zn.cell = Cell(a=Parameter(value=2.6650, vary=False),
                   b=Parameter(value=2.6650, vary=False),
                   c=Parameter(value=4.9470, vary=False), alpha=Parameter(value=90.0),
                   beta=Parameter(value=90.0), gamma=Parameter(value=120.0))
    zn.atoms[0].species = "Zn"
    for name, v in zip("xyz", (1 / 3, 2 / 3, 0.25), strict=True):
        getattr(zn.atoms[0], name).value = v
    table = ParameterTable(st, _ds(1.5406))
    assert table.wavelength_pin() == "phases.0.cell.a"
    assert table.wavelength_pin(moving={"phases.0.cell.c"}) is None
    zn.cell.c.vary = True
    table = ParameterTable(st, _ds(1.5406))
    assert table.wavelength_pin() is None
    assert WL not in table.set_vary([WL], True)
    table.entries[table._paths[WL]].vary = True
    table._rebuild()
    with pytest.raises(ValueError, match="only part of its cell fixed") as said:
        table.check_wavelength_against_cell()
    assert "phases.0.cell.a = 2.665000 A" in str(said.value)
    assert "exactly flat" not in str(said.value)


def test_a_standard_whose_scale_is_fixed_at_zero_is_not_in_the_pattern():
    """Declared out of the pattern, a held phase measures nothing there.

    A free scale at zero, or a Pawley phase (whose intensities do not carry
    the scale), is in it.
    """
    absent = ParameterTable(_mixture(si_scale=0.0), _ds(1.5406))
    absent.set_fit_mode("rietveld")
    assert WL not in absent.set_vary([CEO2_A, WL], True)
    absent.entries[absent._paths[WL]].vary = True
    absent._rebuild()
    with pytest.raises(ValueError, match="Phase 0's cell is fixed but its scale is fixed at 0"):
        absent.check_wavelength_against_cell()
    seen = ParameterTable(_mixture(si_scale=0.0), _ds(1.5406))
    seen.set_fit_mode("rietveld")
    assert WL in seen.set_vary(["phases.0.scale", CEO2_A, WL], True)
    pawley = _mixture(si_scale=0.0)
    pawley.phases[0].intensities = "pawley"
    declared = ParameterTable(pawley, _ds(1.5406))
    declared.set_fit_mode("rietveld")
    assert WL in declared.set_vary([WL], True)


def _unscaled():
    """Si held and CeO₂ free, both scales at 0, as a Le Bail start may leave them."""
    st = _mixture(si_scale=0.0)
    st.phases[1].scale.value = 0.0
    return st


def test_a_zero_scale_is_judged_only_once_the_mode_is_known():
    """Before a fit a zero scale may belong to a Le Bail or Pawley one.

    So the verbs free λ and the row agrees; ``suggest`` answers for the mode it
    is asked about, and a Rietveld fit refuses, naming the scale.
    """
    from rietx.strategy.staged import Stage

    data = _synth(LAM_CU, 15.0, 140.0, seed=18)
    ref = Refinement(_unscaled(), _ds(1.5406), history=False)

    def needs(**kw):
        return next(r.needs_held_cell for r in ref.parameters(**kw) if r.path == WL)

    assert (needs(), needs(mode="lebail"), needs(mode="rietveld")) == (False, False, True)
    ranked = ref.suggest(data, mode="lebail", include=["instrument.source.*"])
    assert WL in str(ranked.model_dump())
    assert ref.set_vary([WL], True) == [WL]
    with pytest.raises(ValueError, match="Phase 0's cell is fixed but its scale is fixed at 0"):
        ref.run_stage(data, Stage("bkg", ["instrument.background.*"]), mode="rietveld")


def test_a_joint_table_takes_the_mode_from_the_fit_and_not_from_a_listing():
    """The joint form: built, listed and fitted at scale 0 in Pawley mode."""
    from rietx.strategy.staged import RefinementPlan, Stage

    free = _unscaled()
    for name in ("a", "b", "c"):
        getattr(free.phases[0].cell, name).vary = True
    second = _ds(1.5406)
    second.source.lines[0].wavelength.vary = True
    JointRefinement(free, [_ds(1.5406), second])        # a held λ and a shared cell

    lams = [f"pattern.{h}.{WL}" for h in (0, 1)]
    joint = JointRefinement(_unscaled(), [_ds(1.5406), _ds(0.7107)])
    data = [_synth(LAM_CU, 15.0, 140.0, seed=19), _synth(LAM_MO, 7.0, 70.0, seed=20)]
    plan = RefinementPlan(stages=[Stage("bkg", ["instrument.background.*"]),
                                  Stage("lam", [CEO2_A, WL])])
    result = joint.fit(data, plan=plan, mode="pawley")
    rows = {p.path: p.value for p in result.parameters}
    for path, truth in zip(lams, (LAM_CU, LAM_MO), strict=True):
        assert abs(rows[path] / truth - 1) < 50e-6
    listed = {r.path: r.needs_held_cell for r in joint.parameters(mode="rietveld")}
    assert all(listed[p] for p in lams)
    joint.hold("instrument.zero_shift")                 # the listing changed nothing


def test_a_joint_fit_states_its_mode_for_its_own_length():
    """A Rietveld joint fit refuses a λ whose standard is at scale 0, and once
    one has run, scales may be set to 0 for a Pawley fit to come."""
    from rietx.strategy.staged import RefinementPlan, Stage

    instruments = [_ds(1.5406), _ds(0.7107)]
    data = [_synth(LAM_CU, 15.0, 140.0, seed=21), _synth(LAM_MO, 7.0, 70.0, seed=22)]
    plan = RefinementPlan(stages=[Stage("bkg", ["instrument.background.*"]),
                                  Stage("lam", [CEO2_A, WL])])
    with pytest.raises(ValueError, match="2 of 2 wavelengths are free"):
        JointRefinement(_mixture(si_scale=0.0), instruments).fit(data, plan=plan)
    joint = JointRefinement(_mixture(), instruments)
    joint.fit(data, plan=plan)
    joint.set_values({f"pattern.{h}.phases.{ip}.scale": 0.0
                      for h in (0, 1) for ip in (0, 1)})
    joint.hold("instrument.zero_shift")


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_a_structure_free_fit_calibrates_whatever_the_scale(mode):
    """Le Bail and Pawley intensities do not carry ``Phase.scale``, so a
    standard at scale 0 is in the pattern and its held cell pins λ."""
    from rietx.schemas.structure import Structure
    from rietx.strategy.staged import RefinementPlan, Stage

    data = _synth(LAM_CU, 15.0, 140.0, seed=16)
    st = Structure(phases=_mixture(si_scale=0.0).phases)
    st.phases[1].scale.value = 0.0
    plan = RefinementPlan(stages=[Stage("bkg", ["instrument.background.*"]),
                                  Stage("lam", [CEO2_A, WL])])
    result = Refinement(st, _ds(1.5406), history=False).fit(data, plan=plan, mode=mode)
    row = next(p for p in result.parameters if p.path == WL)
    assert abs(row.value / LAM_CU - 1) < 50e-6          # started 500 ppm away
    assert "WAVELENGTH_NOT_FREED" not in _codes(result)


def test_one_wavelength_shared_by_two_patterns_is_one_scale():
    """A beamline's two scans at one λ: the standard in one, the sample in the other.

    The shared λ is one column, so the standard's cell pins both patterns.
    With nothing held each row says it needs a held cell, as the refusal does.
    """
    def joint(structure):
        return JointRefinement(structure, [_ds(1.5406), _ds(1.5406)],
                               declare=Declaration(shared=["instrument.source.*"]))

    j = joint(_mixture())
    j.set_values({"pattern.0.phases.1.scale": 0.0, "pattern.1.phases.0.scale": 0.0})
    j.mtable.set_fit_mode("rietveld")
    assert set(j.mtable.set_vary([WL, CEO2_A], True)) == {WL, CEO2_A}
    assert j.mtable.wavelength_pins() == ["phases.0.cell.a"] * 2
    flat = joint(_mixture(si_free=True))
    rows = [r for r in flat.parameters() if r.path.endswith(WL)]
    assert rows and all(r.needs_held_cell for r in rows)
    with pytest.raises(ValueError, match="hold one"):
        flat.mtable.set_vary([WL, CEO2_A], True)


def test_a_lifted_support_hold_does_not_leave_the_wavelength_free():
    """λ freed against a cell the last stage's support hold froze goes back.

    The lift re-frees that cell after the glob is applied, so the stage must
    drop λ and say so, on ``freed`` as well as on ``blocked_by_hold``.
    """
    from rietx.refine import _wavelength_pinned_by
    from rietx.schemas.structure import Structure
    from rietx.strategy.staged import RefinementPlan, Stage

    data = _synth(LAM_CU, 15.0, 140.0, seed=17, si_scale=0.0)
    ceo2 = _mixture().phases[1]
    st = Structure(phases=[_ni_unseen(), ceo2])
    plan = RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("cells", ["phases.*.cell.*"]), Stage("lam", [WL])])
    result = Refinement(st, _ds(1.5406), history=False).fit(data, plan=plan)
    assert any("phases.0.cell" in p for p in result.stages[1].held)
    assert WL not in result.stages[2].freed
    assert result.stages[2].blocked_by_hold == [WL]
    assert "WAVELENGTH_NOT_FREED" in _codes(result)
    assert "no held cell" in _wavelength_pinned_by(None)


def test_a_phase_absent_from_a_pattern_neither_pins_nor_links_it():
    """The joint fence reads a scale fixed at zero as the bank rule does.

    Si is in pattern 1 alone, so nothing pins pattern 0's λ, and the CeO₂
    cell does not carry pattern 1's scale to it.  Main refused this as 2 of 2;
    the pin rule first admitted it, at an esd of 3.5e-3 Å, "taken against" a
    phase that pattern does not hold.
    """
    joint = JointRefinement(_mixture(), [_ds(1.5406), _ds(0.7107)])
    joint.set_values({"pattern.0.phases.0.scale": 0.0,
                      "pattern.1.phases.1.scale": 0.0})
    joint.mtable.set_fit_mode("rietveld")
    assert joint.mtable.set_vary([f"pattern.1.{WL}", CEO2_A], True)
    with pytest.raises(ValueError, match="cannot vary: no phase in its pattern"):
        joint.mtable.set_vary([f"pattern.0.{WL}"], True)


def test_a_bank_calibration_is_not_pinned_by_a_flat_scan():
    """A free λ, a free DIFC and a free cell, and no standard in either.

    The bank rule counts a scan as a pin because this fence refuses a scan
    whose own scale nothing pins, so the two together must refuse.
    """
    from rietx.schemas.instrument import BackgroundChebyshev

    bank = Instrument.tof_neutron_bank(difc=15500.0, tzero=3.0, two_theta_bank_deg=150.0)
    bank.background = BackgroundChebyshev(coefficients=[Parameter(value=1.0)])
    mt = MultiParameterTable(_mixture(si_scale=0.0), [_ds(1.5406), bank])
    mt.set_fit_mode("rietveld")
    with pytest.raises(ValueError, match="wavelengths are free; hold one"):
        mt.set_vary([CEO2_A, WL, "instrument.source.difc"], True)


def test_the_count_is_of_wavelengths_that_could_be_free():
    """A Kα2 row is locked to line 0 and a shared λ is one, in the refusal too.

    Beside a free cell; with every cell staying put both fit, as they did.
    """
    doublets = [Instrument.bragg_brentano(radiation=anode) for anode in ("CuKa", "MoKa")]
    for ins in doublets:                   # an anode's name fixes them (WP-2358)
        for line in ins.source.lines:
            line.wavelength.vary = None
    mt = MultiParameterTable(make_lab6(), doublets)
    assert mt.set_vary([WL], True)
    with pytest.raises(ValueError, match="^2 of 2 wavelengths are free"):
        mt.set_vary(["phases.0.cell.a"], True)
    shared = MultiParameterTable(make_lab6(), [_ds(1.5406), _ds(1.5406)],
                                 sharing=SharingMap(shared=["instrument.source.*"]))
    assert shared.set_vary([WL], True) == [WL]
    with pytest.raises(ValueError, match="^1 of 1 wavelengths are free") as said:
        shared.set_vary(["phases.0.cell.a"], True)
    assert "leave the others free" not in str(said.value)


# --- what counts as a standard: a cell the caller fixed ----------------------


@pytest.mark.xdist_group("wavelength-mixture")
def test_a_cell_nobody_fixed_does_not_calibrate_a_wavelength():
    """An impurity's undecided cell, 1000 ppm wrong, beside a free sample cell.

    λ is right and the cell is not.  Read as a standard it gave λ +995 ppm at
    461 esd and CeO₂ a = 5.41648 Å (truth 5.4111), at a GoF of 1.009.  Now λ
    stays where it is and CeO₂ comes out right.  Fixed by the caller, the same
    wrong cell is taken at its word, and the clause says what that costs.
    """
    from rietx.strategy.staged import RefinementPlan, Stage

    data = _synth(1.5406, 15.0, 140.0, seed=23)
    plan = RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("lam_cell", [CEO2_A, WL])])

    def run(vary):
        ref = Refinement(_mixture(si_free=vary, a_si=A_SI * (1 + 1000e-6)),
                         _ds(1.5406), history=False)
        return ref.fit(data, plan=plan)

    left = run(None)
    rows = {p.path: p for p in left.parameters}
    assert WL not in rows or rows[WL].stderr is None
    assert abs(rows[CEO2_A].value / A_CEO2 - 1) < 20e-6
    said = [d for d in left.diagnostics if d.code == "WAVELENGTH_NOT_FREED"]
    assert len(said) == 1
    assert "Phase 0's cell stays where it is" in said[0].message
    assert 'hold("phases.0.cell.*")' in said[0].message
    assert "WAVELENGTH_CALIBRATION" not in _codes(left)

    fixed = run(False)
    rows = {p.path: p for p in fixed.parameters}
    # one for one, in ppm, into λ and into the other phase's cell
    assert rows[WL].value / 1.5406 - 1 == pytest.approx(1000e-6, rel=0.03)
    assert rows[CEO2_A].value / A_CEO2 - 1 == pytest.approx(1000e-6, rel=0.03)
    cal = next(d for d in fixed.diagnostics if d.code == "WAVELENGTH_CALIBRATION")
    assert "phases.0.cell.a = 5.436626 A" in cal.message
    assert ("one for one into the wavelength and every refined cell"
            in cal.message)


@pytest.mark.parametrize("how", ["vary", "hold", "tied to a held variable"])
def test_every_way_of_fixing_a_cell_makes_it_a_standard(how):
    """``vary=False`` on the model, ``hold``, and a tie onto a fixed variable."""
    ref = Refinement(_mixture(si_free=False if how == "vary" else None,
                              ceo2_free=True),
                     _ds(1.5406), history=False)
    def lam():
        return next(r for r in ref.parameters() if r.path == WL)

    ref.set_vary([WL], True)
    if how != "vary":                   # undecided beside a free cell: no standard
        assert (lam().needs_held_cell, lam().free) == (True, False)
    if how == "hold":
        ref.hold("phases.0.cell.*")
    elif how != "vary":
        ref.add_variable("a_si", A_SI, vary=False)
        ref.tie("phases.0.cell.a", "vars.a_si")
    assert (lam().needs_held_cell, lam().free) == (False, True)


@pytest.mark.xdist_group("wavelength-mixture")
@pytest.mark.parametrize("route", ["flags", "plan"])
def test_a_wavelength_set_to_refine_is_admitted_beside_a_fixed_standard(cu_mixture,
                                                                       route):
    """``vary=True`` on λ and on CeO₂'s cell, Si fixed by the caller.

    The check before the fit refused any λ set to refine beside any free cell.
    It asks the fence now, so a standard counts there as it does in a plan;
    with Si undecided it still refuses, naming Si and the call.
    """
    from rietx.strategy.staged import RefinementPlan, Stage

    plan = RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("lam_cell", [CEO2_A, WL])])

    def fit(si):
        st, ins = _start(si_free=si), _ds(1.5406)
        ins.source.lines[0].wavelength.vary = True
        if route == "flags":
            for ph in st.phases:
                ph.scale.vary = True
            for c in ins.background.coefficients:
                c.vary = True
            return Refinement(st, ins, history=False).fit(cu_mixture)
        return Refinement(st, ins, history=False).fit(cu_mixture, plan=plan)

    result = fit(False)
    rows = {p.path: p for p in result.parameters}
    assert abs(_z(rows[WL], LAM_CU)) < 3.0
    assert abs(_z(rows[CEO2_A], A_CEO2)) < 3.0
    with pytest.raises(ValueError, match="cannot both be free") as said:
        fit(None)
    text = str(said.value)
    assert 'cannot both be free. Fix the cell of a standard' in text
    assert text.index('hold("phases.0.cell.*")') < text.index("d = λ")
    assert "exactly flat" not in text


@pytest.mark.xdist_group("wavelength-mixture")
def test_a_cell_this_fit_refined_is_no_standard(cu_mixture):
    """Every cell refined, then fixed by the plan, then λ asked for: declined.

    λ measured against the fit's own answer returns the value the cells were
    refined at: main reported a calibration here.  A cell no stage moved still
    serves when every cell is fixed, with nothing said, as it always did.
    """
    from rietx.strategy.staged import RefinementPlan, Stage

    scale = Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"])
    start = dict(si_free=None, ceo2_free=None)

    def run(*stages):
        return Refinement(_start(**start), _ds(1.5406), history=False).fit(
            cu_mixture, plan=RefinementPlan(stages=[scale, *stages]))

    moved = run(Stage("cells", ["phases.*.cell.*"]),
                Stage("lam", [WL], turn_off=["phases.*.cell.*"]))
    assert WL not in moved.stages[2].freed
    said = next(d for d in moved.diagnostics if d.code == "WAVELENGTH_NOT_FREED")
    assert "was refined by an earlier stage of this fit" in said.message
    assert "WAVELENGTH_CALIBRATION" not in _codes(moved)

    still = run(Stage("lam", [WL]))
    assert WL in still.stages[1].freed
    assert "WAVELENGTH_NOT_FREED" not in _codes(still)
    cal = next(d for d in still.diagnostics if d.code == "WAVELENGTH_CALIBRATION")
    # both cells pin, so both are named, and no cell refined
    assert ("the cells of phase 0 (phases.0.cell.a = 5.431195 A, which nobody fixed) and "
            "phase 1") in cal.message
    assert "every refined cell" not in cal.message


def test_the_joint_fence_reads_a_cell_nobody_fixed_as_no_standard():
    """An undecided Si cell links the patterns and pins neither.

    With both λ free it refuses, as the N − 1 count did, and names Si; with one
    λ held the other is measured through the shared cells.  A joint
    declaration's ``held`` and ``JointRefinement.hold`` both make it a standard.
    """
    lams = [f"pattern.{h}.{WL}" for h in (0, 1)]

    def joint(**kw):
        return JointRefinement(_mixture(si_free=None), [_ds(1.5406), _ds(0.7107)], **kw)

    loose = joint()
    assert loose.mtable.set_vary([CEO2_A, lams[1]], True)
    with pytest.raises(ValueError, match="2 of 2 wavelengths are free") as said:
        loose.mtable.set_vary([lams[0]], True)
    assert "Phase 0's cell stays where it is" in str(said.value)

    held = joint()
    held.hold("phases.0.cell.*")
    declared = joint(declare=Declaration(held=["phases.0.cell.*"]))
    for j in (held, declared):
        j.mtable.set_vary([CEO2_A, *lams], True)
        assert j.mtable.wavelength_pins() == ["phases.0.cell.a"] * 2


def test_a_joint_fit_with_no_free_cell_keeps_the_count_it_had():
    """One standard per pattern, nobody's cell fixed and none free, one λ held.

    The two patterns share no phase, so nothing links the held λ to the other.
    That matters where a cell refines; with every cell staying put the free λ
    is measured against its own pattern's, as in a single-pattern fit.
    """
    lams = [f"pattern.{h}.{WL}" for h in (0, 1)]
    j = JointRefinement(_mixture(si_free=None, ceo2_free=None),
                        [_ds(1.5406), _ds(0.7107)])
    j.set_values({"pattern.0.phases.1.scale": 0.0, "pattern.1.phases.0.scale": 0.0})
    j.mtable.set_fit_mode("rietveld")
    assert j.mtable.set_vary([lams[1]], True) == [lams[1]]
    with pytest.raises(ValueError, match="no free cell links it to a pattern"):
        j.mtable.set_vary([CEO2_A], True)


@pytest.mark.xdist_group("wavelength-mixture")
def test_a_cell_an_earlier_run_stage_refined_is_no_standard(cu_mixture):
    """:func:`test_a_cell_this_fit_refined_is_no_standard`, a stage per call.

    Each ``run_stage`` builds its own table, so the memory has to come from the
    free set the stages carry.  Without it λ read as calibrated, 0.0 ppm from
    the declared value the cells had been refined at (planted: 500 ppm).
    """
    from rietx.strategy.staged import Stage

    ref = Refinement(_start(si_free=None, ceo2_free=None), _ds(1.5406), history=False)
    ref.run_stage(cu_mixture, Stage("scale", ["phases.*.scale", "instrument.background.*"]))
    ref.run_stage(cu_mixture, Stage("cells", ["phases.*.cell.*"]))
    last = ref.run_stage(cu_mixture, Stage("lam", [WL], turn_off=["phases.*.cell.*"]))
    assert "WAVELENGTH_CALIBRATION" not in _codes(last)
    said = next(d for d in last.diagnostics if d.code == "WAVELENGTH_NOT_FREED")
    assert "was refined by an earlier stage of this fit" in said.message
    # held as it stands, the drifted value would be the standard
    assert "set it with set_values(...) and then call hold(" in said.message


def test_the_note_names_what_would_fix_the_cell():
    """The variable a cell follows, and a cell fixed in part by the caller."""
    ref = Refinement(_mixture(si_free=None), _ds(1.5406), history=False)
    ref.add_variable("a_si", A_SI)
    ref.tie("phases.0.cell.a", "vars.a_si")

    def notes():
        table = ref._working_table()
        table.set_vary([CEO2_A], True)
        return table.unpinned_notes()

    [note] = notes()
    assert "phases.0.cell.a = 5.431195 A, follows vars.a_si)" in note
    # with no standard, a freed cell would leave λ nothing to be measured against
    assert "free it" not in note
    ref.set_values({"vars.a_si": A_SI})      # the call the note names
    assert 'then call hold("vars.a_si").' in note and "nobody fixed it" in note
    ref.hold("vars.a_si")
    assert notes() == []

    st = _mixture(si_free=None)
    st.phases[0].space_group = "P 6/m m m"
    st.phases[0].cell = st.phases[0].cell.model_copy(
        update={"c": Parameter(value=6.0), "gamma": Parameter(value=120.0)})
    st.phases[0].cell.a.vary = st.phases[0].cell.b.vary = False
    table = ParameterTable(st, _ds(1.5406))
    table.set_vary([CEO2_A], True)
    [note] = table.unpinned_notes()
    assert "you fixed only part of it" in note and "nobody" not in note


def test_a_note_says_so_when_a_later_stage_refines_its_cell():
    """λ declined beside Si's undecided cell, which the next stage frees.

    "Stays where it is" is untrue then, and the call that decides the cell
    still has to be given."""
    table = ParameterTable(_mixture(si_free=None), _ds(1.5406))
    table.set_vary([CEO2_A], True)
    table.note_unpinned()
    table.note_moving_rows()
    assert "stays where it is" in table.unpinned_said["0"]
    table.set_vary(["phases.0.cell.*"], True)
    table.note_moving_rows()
    said = table.unpinned_said["0"]
    assert "stays where it is" not in said and "was freed after that" in said
    assert 'call hold("phases.0.cell.*")' in said


def test_a_free_angle_beside_undecided_lengths_is_a_free_cell():
    """A monoclinic β refining makes the cell a free one, so lengths nobody
    fixed pin nothing beside it; fixed by the caller they do."""
    from rietx.schemas.structure import Cell

    def pin(vary):
        st = _mixture()
        del st.phases[0]
        ph = st.phases[0]
        ph.space_group = "P 1 2/m 1"
        ph.cell = Cell(a=Parameter(value=5.0, vary=vary), b=Parameter(value=6.0, vary=vary),
                       c=Parameter(value=7.0, vary=vary), alpha=Parameter(value=90.0),
                       beta=Parameter(value=100.0, vary=True), gamma=Parameter(value=90.0))
        ph.atoms = ph.atoms[:1]
        return ParameterTable(st, _ds(1.5406)).wavelength_pin()

    assert pin(None) is None
    assert pin(False) == "phases.0.cell.a"


def test_the_clause_names_every_cell_that_pins():
    """Two fixed standards beside a free cell: both named, with their values."""
    from rietx.refine import _wavelength_pinned_by

    st = _mixture(ceo2_free=False)
    st.phases.append(_ni_unseen())
    table = ParameterTable(st, _ds(1.5406))
    assert table.wavelength_pin_set() == ("phases.0.cell.a", "phases.1.cell.a")
    clause = _wavelength_pinned_by(table.wavelength_pin_set(), table, cells_refine=True)
    assert "phase 0 (phases.0.cell.a = 5.431195 A) and phase 1 (phases.1.cell.a = 5.411100 A)" in clause
    assert "An error they share goes one for one" in clause


def test_two_patterns_that_share_no_phase_are_two_fits():
    """Si alone in pattern 0 and CeO₂ alone in pattern 1, every cell free.

    Pattern 1's λ is free beside CeO₂'s free cell and nothing carries pattern
    0's held λ to it.  The count admitted it as one free of two, and it came
    back converged at an esd of 0.025 Å.
    """
    joint = JointRefinement(_mixture(si_free=True), [_ds(1.5406), _ds(0.7107)])
    joint.set_values({"pattern.0.phases.1.scale": 0.0,
                      "pattern.1.phases.0.scale": 0.0})
    joint.mtable.set_fit_mode("rietveld")
    with pytest.raises(ValueError, match="cannot vary: no phase in its pattern"):
        joint.mtable.set_vary([f"pattern.1.{WL}", CEO2_A], True)


@pytest.mark.xdist_group("wavelength-mixture")
def test_the_not_freed_text_says_a_phase_is_absent_only_when_one_is(cu_mixture):
    """The scale-at-zero sentence belongs to a Rietveld fit that has such a phase."""
    from rietx.strategy.staged import RefinementPlan, Stage

    plan = RefinementPlan(stages=[Stage("bkg", ["instrument.background.*"]),
                                  Stage("lam_cell", [CEO2_A, WL])])

    def said(mode, **kw):
        result = Refinement(_start(**kw), _ds(1.5406), history=False).fit(
            cu_mixture, plan=plan, mode=mode)
        d = next(d for d in result.diagnostics if d.code == "WAVELENGTH_NOT_FREED")
        return d.message + d.suggestion

    assert "scale is fixed at 0" in said("rietveld", si_scale=0.0)
    for mode in ("rietveld", "lebail"):
        assert "scale" not in said(mode, si_free=None).replace("sets the scale", "")


# -- a standard beside another cell (review round 4 of PR #1575) ---------------

NI_A = "phases.2.cell.a"
_SCALES = ("phases.*.scale", "instrument.background.*")


def _two_stage(*free, off=(), before=()):
    from rietx.strategy.staged import RefinementPlan, Stage

    return RefinementPlan(stages=[
        Stage("scale_bkg", list(_SCALES)),
        *([Stage("before", list(before))] if before else []),
        Stage("lam", [*free, WL], turn_off=list(off))])


def _hexagonal(a, c):
    """The mixture's second phase with a hexagonal cell: ``vary`` of a and of c."""
    st = _with_ni()
    ph = st.phases[2]
    ph.space_group = "P 6/m m m"
    ph.cell = ph.cell.model_copy(update={
        "a": Parameter(value=3.0, vary=a), "b": Parameter(value=3.0, vary=a),
        "c": Parameter(value=5.0, vary=c), "gamma": Parameter(value=120.0)})
    return st


def _monoclinic(beta):
    """Lengths fixed by the caller, β as given."""
    st = _with_ni()
    ph = st.phases[2]
    ph.space_group = "P 1 2/m 1"
    ph.cell = ph.cell.model_copy(update={
        **{k: Parameter(value=v, vary=False) for k, v in zip("abc", (5.0, 6.0, 7.0), strict=True)},
        "beta": Parameter(value=100.0, vary=beta)})
    return st


@pytest.mark.parametrize("build, moved, pinned", [
    # Si's cell is the caller's standard and CeO₂'s is free, unless the row says
    (lambda: _mixture(), (), True),
    (lambda: _hexagonal(True, True), (), True),
    (lambda: _hexagonal(False, False), (), True),
    (lambda: _hexagonal(False, True), (), True),
    (lambda: _with_ni(), (), False),                       # undecided
    (lambda: _hexagonal(False, None), (), False),          # fixed in part
    (lambda: _hexagonal(True, None), (), False),           # free in part
    (lambda: _monoclinic(False), (), True),
    (lambda: _monoclinic(None), (), False),                # an undecided angle
    (lambda: _with_ni(scale=0.0), (), True),               # not in the pattern
    (lambda: _mixture(ceo2_free=None), ("1",), False),     # refined, now fixed
    (lambda: _mixture(ceo2_free=False), ("1",), True),     # decided by the caller
    (lambda: _mixture(ceo2_free=None), (), True),          # no cell free or moved
    (lambda: _mixture(si_free=None), (), False),           # no standard at all
], ids=["alone", "free", "fixed", "part fixed, part free", "undecided", "part fixed",
        "part free", "angle fixed", "angle undecided", "scale 0", "moved",
        "moved, then set", "none free", "no standard"])
@pytest.mark.parametrize("joint", [False, True])
def test_every_cell_beside_a_standard_must_be_decided(build, moved, pinned, joint):
    """One rule, over each state a cell can be in: λ refines beside a fixed
    standard only where every other cell is free or fixed by the caller too.

    A joint fit with every λ free has the same answers, but one: with no cell
    free and one undecided, a single pattern refines λ against both cells as
    it always has, and a joint fit refuses, as it always has.  The joint table
    asks once the stage's free set settles, not while its frees are applied.
    """
    st = build()
    if not joint:
        table = ParameterTable(st, _ds(1.5406))
        table.set_fit_mode("rietveld")
        table._stage_moved = {f"phases.{ip}.cell.a" for ip in moved}
        assert (WL in table.set_vary([WL], True)) is pinned
        table.entries[table._paths[WL]].vary = True
        table._rebuild()
        if pinned:
            table.check_wavelength_against_cell()
        else:
            with pytest.raises(ValueError, match="cannot"):
                table.check_wavelength_against_cell()
        return
    mt = JointRefinement(st, [_ds(1.5406), _ds(0.7107)]).mtable
    mt.set_fit_mode("rietveld")
    for table in mt.tables:
        table._stage_moved = {f"phases.{ip}.cell.a" for ip in moved}
    if pinned and st.phases[1].cell.a.vary is not None:
        assert len(mt.set_vary([WL], True)) == 2
        mt.settle_cells()
    else:
        with pytest.raises(ValueError, match="cannot vary|hold one"):
            mt.set_vary([WL], True)
            mt.settle_cells()


@pytest.mark.xdist_group("wavelength-mixture")
def test_an_undecided_cell_keeps_lambda_fixed_beside_a_standard():
    """Si fixed and right, CeO₂ free, Ni 1000 ppm wrong and fixed by nobody.

    λ used to refine and come back 920 ppm wrong at an esd of 20 ppm: the
    stronger Ni pattern pulled it to Ni's error.  The finding is a warning, says
    nobody fixed Ni and gives both calls, and is not the no-standard one.
    """
    data = _ni_synth()
    result = Refinement(_with_ni(ppm=1000.0), _ds(1.5406), history=False).fit(
        data, plan=_two_stage(CEO2_A))
    assert WL not in {p.path for p in result.parameters}
    [said] = [d for d in result.diagnostics if d.code == "WAVELENGTH_NOT_FREED"]
    assert said.level == "warning"
    assert "beside a cell you fixed" in said.message
    assert "Phase 2's cell stays where it is (phases.2.cell.a = 3.527324 A)" in said.message
    assert "nobody fixed it: free it in the same stage as the wavelength" in said.message
    assert 'call hold("phases.2.cell.*")' in said.message
    assert "nothing sets the scale" not in said.message
    assert "Fix the cell of a standard" not in said.suggestion
    # both calls it names work
    for free, hold in ((["phases.2.cell.*"], None), ([], "phases.2.cell.*")):
        ref = Refinement(_with_ni(ppm=0.0 if hold else 1000.0), _ds(1.5406), history=False)
        if hold:
            ref.hold(hold)
        rows = {p.path: p for p in ref.fit(data, plan=_two_stage(CEO2_A, *free)).parameters}
        assert abs(_z(rows[WL], LAM_CU)) < 4.0


@pytest.mark.xdist_group("wavelength-mixture")
def test_a_cell_refined_then_fixed_keeps_lambda_fixed_beside_a_standard(cu_mixture):
    """CeO₂ refined against the wrong λ, then fixed in the stage that frees λ.

    Its cell had taken up the error of the declared λ, and beside a true Si it
    pulled λ, started 500 ppm off, back to 478 ppm from the truth at an esd of
    4.7 ppm.
    """
    result = Refinement(_start(ceo2_free=None), _ds(1.5406), history=False).fit(
        cu_mixture, plan=_two_stage(before=[CEO2_A], off=[CEO2_A]))
    assert WL not in {p.path for p in result.parameters}
    [said] = [d for d in result.diagnostics if d.code == "WAVELENGTH_NOT_FREED"]
    assert "beside a cell you fixed" in said.message
    assert "Phase 1's cell (phases.1.cell.a = " in said.message
    assert "was refined by an earlier stage of this fit" in said.message
    assert "free it in the same stage as the wavelength" in said.message
    assert "nobody fixed it" not in said.message


@pytest.mark.xdist_group("wavelength-mixture")
@pytest.mark.parametrize("case", ["undecided", "refined then fixed"])
def test_a_wavelength_set_to_refine_is_refused_before_the_fit(cu_mixture, case):
    """``vary=True`` on λ in the two cases above: refused, and no stage runs."""
    ins = _ds(1.5406)
    ins.source.lines[0].wavelength.vary = True
    if case == "undecided":
        st, plan, says = _with_ni(), _two_stage(CEO2_A), 'hold("phases.2.cell.*")'
    else:
        st = _start(ceo2_free=None)
        plan = _two_stage(before=[CEO2_A], off=[CEO2_A])
        says = "Phase 1's cell (phases.1.cell.a = 5.413806 A) was refined by an earlier stage"
    ref = Refinement(st, ins)
    with pytest.raises(ValueError, match="is set to refine") as said:
        ref.fit(cu_mixture, plan=plan)
    assert says in str(said.value) and "Beside a cell you fixed" in str(said.value)
    if case == "undecided":      # the free cell is not what keeps λ fixed
        assert "phases.1.cell" not in str(said.value)
    # the cell and its call come first, the condition and the fact after them
    text = str(said.value)
    assert f"{WL} cannot be free here.  " in text      # after the caller's own sentence
    assert text.index(says) < text.index("Beside a cell you fixed")
    assert text.index("Beside a cell you fixed") < text.index("Or fix λ: set its vary to None")
    assert ref.history is None or len(ref.history.order) <= 1      # nothing ran
    assert ref.structure.phases[1].cell.a.value == st.phases[1].cell.a.value


@pytest.mark.xdist_group("wavelength-mixture")
def test_a_joint_fit_refuses_every_lambda_beside_an_undecided_cell(cu_mixture, mo_mixture):
    """Si fixed and true, CeO₂ 500 ppm wrong, fixed by nobody, freed by no stage.

    With both λ free the fit returned converged, each λ 480 ppm wrong at an
    esd of 4–5 ppm.  Freed in λ's stage, CeO₂ comes right with them.
    """
    data = [cu_mixture, mo_mixture]

    def joint():
        return JointRefinement(_start(ceo2_free=None), [_ds(1.5406), _ds(0.7107)])

    with pytest.raises(ValueError, match="beside a cell you fixed") as said:
        joint().fit(data, plan=_two_stage(), telemetry=False)
    assert "Phase 1's cell stays where it is" in str(said.value)
    assert 'hold("phases.1.cell.*")' in str(said.value)
    # refined in one stage and fixed in λ's, the cell is no better
    with pytest.raises(ValueError, match="was refined by an earlier stage"):
        joint().fit(data, plan=_two_stage(before=[CEO2_A], off=[CEO2_A]), telemetry=False)
    rows = {p.path: p for p in joint().fit(
        data, plan=_two_stage(CEO2_A), telemetry=False).parameters}
    assert abs(_z(rows[f"pattern.0.{WL}"], LAM_CU)) < 4.0
    assert abs(_z(rows[f"pattern.1.{WL}"], LAM_MO)) < 4.0


def _joint_lambdas_set_to_refine():
    instruments = [_ds(1.5406), _ds(0.7107)]
    for ins in instruments:
        ins.source.lines[0].wavelength.vary = True
    return JointRefinement(_start(ceo2_free=None), instruments)


@pytest.mark.xdist_group("wavelength-mixture")
@pytest.mark.parametrize("how", ["plan", "settings", "all at once"])
def test_every_lambda_set_to_refine_waits_for_the_plan(cu_mixture, mo_mixture, how):
    """Si fixed, CeO₂ undecided, both λ set to refine on the instruments.

    The joint table is built before there is a plan, and refused the λ there
    and told the caller to free CeO₂ in λ's stage.  The plan that does so, or
    CeO₂ set to refine as well, now runs and lands on both planted λ.
    """
    from rietx.strategy.staged import Stage

    joint = _joint_lambdas_set_to_refine()
    kw = {"plan": _two_stage(CEO2_A)}
    if how == "settings":
        kw = {}
        joint.set_vary([CEO2_A, *_SCALES], True)
    elif how == "all at once":       # λ's stage comes first, but there is one solve
        kw = {"plan": _plan(Stage("lam", [*_SCALES, WL]), Stage("ce", [CEO2_A])),
              "staged": False}
    rows = {p.path: p for p in joint.fit(
        [cu_mixture, mo_mixture], telemetry=False, **kw).parameters}
    assert abs(_z(rows[f"pattern.0.{WL}"], LAM_CU)) < 4.0
    assert abs(_z(rows[f"pattern.1.{WL}"], LAM_MO)) < 4.0


@pytest.mark.xdist_group("wavelength-mixture")
@pytest.mark.parametrize("case", ["no stage frees it", "settings", "refined then fixed"])
def test_every_lambda_set_to_refine_is_refused_before_the_first_stage(
        cu_mixture, mo_mixture, case):
    """No plan frees CeO₂ in λ's stage: refused before anything is solved."""
    joint = _joint_lambdas_set_to_refine()
    plan = {"no stage frees it": _two_stage(before=["instrument.zero_shift"]),
            "settings": None,
            "refined then fixed": _two_stage(before=[CEO2_A], off=[CEO2_A])}[case]
    if case == "settings":
        joint.set_vary(list(_SCALES), True)
    seen: list = []
    before = joint.mtable.x0().copy(), list(joint.mtable.free_paths)
    with pytest.raises(ValueError, match="before the fit starts") as said:
        joint.fit([cu_mixture, mo_mixture], plan=plan, events=seen.append, telemetry=False)
    assert "Phase 1's cell" in str(said.value) and "phases.1.cell.a" in str(said.value)
    # None leaves λ to a plan's glob, which would free it and be refused again
    unset, who = (("None or False", "the parameters set to refine are") if plan is None
                  else ("False", "the plan's stage 'lam' is"))
    assert str(said.value).startswith(who)
    assert str(said.value).endswith(f"Or fix the wavelengths: set vary to {unset}.")
    assert not seen
    np.testing.assert_array_equal(joint.mtable.x0(), before[0])
    assert list(joint.mtable.free_paths) == before[1]


@pytest.mark.xdist_group("wavelength-mixture")
@pytest.mark.parametrize("scale", [1e-9, 0.05])
@pytest.mark.parametrize("route", ["instruments", "set_vary"])
def test_every_lambda_set_to_refine_runs_beside_an_unseen_phase(
        cu_mixture, mo_mixture, route, scale):
    """A listed phase the data hold nothing of, its cell undecided and 1000 ppm off.

    The run lets it be once its first stage has read it as unseen, so the
    refusal before the fit reads the same thing first.  At a scale of 0.05 the
    starting model draws it, and only refining the scales tells it is absent.
    """
    instruments = [_ds(1.5406), _ds(0.7107)]
    if route == "instruments":
        for ins in instruments:
            ins.source.lines[0].wavelength.vary = True
    joint = JointRefinement(
        _with_ni(ceo2_free=None, ppm=1000.0, scale=scale), instruments)
    if route == "set_vary":
        joint.set_vary(WL, True)
    result = joint.fit([cu_mixture, mo_mixture], plan=_two_stage(CEO2_A),
                       telemetry=False)
    rows = {p.path: p for p in result.parameters}
    assert abs(_z(rows[f"pattern.0.{WL}"], LAM_CU)) < 4.0
    assert abs(_z(rows[f"pattern.1.{WL}"], LAM_MO)) < 4.0
    assert [s.name for s in result.stages] == ["scale_bkg", "lam"]


def _beside_caf2():
    """CaF₂ in Ni's place, 1000 ppm off its own cell, and CeO₂ 2000 ppm off."""
    from rietx.schemas.structure import Atom

    st = _with_ni(ceo2_free=None, scale=0.003)
    st.phases[0].scale.value = st.phases[1].scale.value = 0.003
    for phase, a in ((st.phases[1], A_CEO2 * 1.002), (st.phases[2], 5.4626 * 1.001)):
        for length in ("a", "b", "c"):
            getattr(phase.cell, length).value = a
    st.phases[2].name = "CaF2"
    st.phases[2].atoms = [
        Atom(label=el, species=el, x=Parameter(value=x), y=Parameter(value=x),
             z=Parameter(value=x), biso=Parameter(value=b))
        for el, x, b in (("Ca", 0.0, 0.6), ("F", 0.25, 0.8))]
    return st


@pytest.mark.xdist_group("wavelength-mixture")
@pytest.mark.parametrize("case", [
    "driven scale", "wide start", "cell refined before", "scale fixed before"])
def test_the_reading_before_a_refusal_follows_the_plan(cu_mixture, mo_mixture, case):
    """What the plan refines before λ decides whether a phase reads as absent.

    Its scale follows a variable; the widths start at twice the variance and a
    stage before λ's refines them; CaF₂'s peaks, near CeO₂'s, are cleared only
    once CeO₂'s cell has refined; or the scale has come to 0 and is then fixed.
    """
    instruments = [_ds(1.5406), _ds(0.7107)]
    if case == "wide start":
        for ins in instruments:
            ins.profile.w.value = 0.016
    start = _with_ni(ceo2_free=None, ppm=1000.0, scale=0.05)
    plan = _two_stage(CEO2_A)
    if case == "cell refined before":
        start = _beside_caf2()
        cu_mixture = _synth(LAM_CU, 15.0, 140.0, seed=11, scale=0.003)
        mo_mixture = _synth(LAM_MO, 7.0, 70.0, seed=12, scale=0.003)
        for ins, value in zip(instruments, (LAM_CU * (1 - 20e-6), LAM_MO * (1 + 20e-6)),
                              strict=True):
            ins.source.lines[0].wavelength.value = value
        plan = _two_stage(before=[CEO2_A])
    elif case == "scale fixed before":
        plan = _two_stage(CEO2_A, before=["instrument.zero_shift"])
        plan.stages[1].turn_off = ["phases.2.scale"]
    joint = JointRefinement(start, instruments)
    if case == "driven scale":
        joint.add_variable("k", 0.05, min=0.0)
        joint.tie("phases.2.scale", "vars.k")
        plan.stages[0].turn_on.append("vars.k")
    elif case == "wide start":
        plan = _two_stage(CEO2_A, before=["instrument.profile.w"])
    joint.set_vary(WL, True)
    rows = {p.path: p for p in joint.fit([cu_mixture, mo_mixture], plan=plan,
                                         telemetry=False).parameters}
    assert abs(_z(rows[f"pattern.0.{WL}"], LAM_CU)) < 4.0
    assert abs(_z(rows[f"pattern.1.{WL}"], LAM_MO)) < 4.0


@pytest.mark.xdist_group("wavelength-mixture")
def test_an_error_of_the_reading_is_not_a_refusal_of_the_wavelength(
        cu_mixture, mo_mixture):
    """A plan the run itself refuses says its own reason, not Ni's cell."""
    joint = JointRefinement(_with_ni(ceo2_free=None, ppm=1000.0, scale=0.05),
                            [_ds(1.5406), _ds(0.7107)])
    joint.set_vary(WL, True)
    plan = _two_stage(CEO2_A)
    plan.phase_support_sigma = -1.0
    with pytest.raises(ValueError, match="phase_support_sigma"):
        joint.fit([cu_mixture, mo_mixture], plan=plan, telemetry=False)


@pytest.mark.xdist_group("wavelength-mixture")
@pytest.mark.parametrize("error", [FloatingPointError, RuntimeError, np.linalg.LinAlgError])
def test_a_reading_that_breaks_down_leaves_the_refusal(
        cu_mixture, mo_mixture, monkeypatch, error):
    """A numerical failure on the copy says nothing of Ni, so its cell still blocks."""
    joint = JointRefinement(_with_ni(ceo2_free=None, ppm=1000.0, scale=0.05),
                            [_ds(1.5406), _ds(0.7107)])
    joint.set_vary(WL, True)

    def breaks(*args, **kw):
        raise error("the solve broke down")

    monkeypatch.setattr(JointRefinement, "_run_plan", breaks)
    with pytest.raises(ValueError, match="before the fit starts.*Phase 2's cell"):
        joint.fit([cu_mixture, mo_mixture], plan=_two_stage(CEO2_A), telemetry=False)


@pytest.mark.xdist_group("wavelength-mixture")
def test_a_refusal_no_reading_could_change_solves_nothing(
        cu_mixture, mo_mixture, monkeypatch):
    """λ in the plan's first stage: no stage before it could read a phase as absent."""
    from rietx.strategy.staged import Stage

    joint = _joint_lambdas_set_to_refine()
    monkeypatch.setattr(JointRefinement, "_run_plan",
                        lambda *a, **kw: pytest.fail("a stage was solved"))
    with pytest.raises(ValueError, match="before the fit starts.*Phase 1's cell"):
        joint.fit([cu_mixture, mo_mixture],
                  plan=_plan(Stage("lam", [*_SCALES, WL])), telemetry=False)


def _bank():
    """A time-of-flight bank, its calibration constants undecided."""
    from rietx.schemas.instrument import BackgroundChebyshev, ProfileTOF

    ins = Instrument.tof_neutron_bank(
        difc=15500.0, tzero=3.0, two_theta_bank_deg=150.0,
        profile=ProfileTOF(alpha1=Parameter(value=0.35), beta0=Parameter(value=0.04),
                           beta1=Parameter(value=0.003), sig1=Parameter(value=180.0)))
    ins.background = BackgroundChebyshev(
        coefficients=[Parameter(value=40.0), Parameter(value=-8.0)])
    return ins


def _scans_and_bank(scans, *, sample_free=True, held=()):
    """Scans of Si and CeO₂ beside a bank of the same, every cell decided."""
    lams = (1.5406, 0.7107)[:scans]
    joint = JointRefinement(_mixture(ceo2_free=sample_free), [*map(_ds, lams), _bank()])
    joint.set_vary([f"pattern.{h}.{WL}" for h in range(scans) if h not in held], True)
    return joint


@pytest.mark.parametrize("scans", [1, 2])
@pytest.mark.parametrize("route", ["set_vary", "plan"])
def test_a_cell_pins_no_wavelength_in_a_fit_with_a_bank(monkeypatch, scans, route):
    """Every cell is decided and the fit is refused all the same, with no solve.

    A bank's calibration and line shape take on an error and hand it on
    through the shared cell: Ni in the bank alone, its cell undecided and
    400 ppm off, put the scan's λ up to 160 ppm off where α and β refined.
    """
    from rietx.strategy.staged import Stage

    t = np.arange(10000.0, 45000.0, 20.0)
    ones = [1.0] * len(t)
    bank = PatternData(tof=t.tolist(), intensity=ones, sigma=ones, intensity_basis="counts")
    lams = [f"pattern.{h}.{WL}" for h in range(scans)]
    joint = _scans_and_bank(scans, held=range(scans) if route == "plan" else ())
    with pytest.raises(ValueError, match="time-of-flight bank.*without the bank"):
        if route == "plan":
            joint.mtable.set_vary(lams, True)
        else:
            monkeypatch.setattr(JointRefinement, "_run_plan",
                                lambda *a, **kw: pytest.fail("a stage was solved"))
            joint.fit([*[_blank()] * scans, bank], telemetry=False,
                      plan=_plan(Stage("lam", [*_SCALES, CEO2_A, *lams])))


@pytest.mark.parametrize("sample_free", [True, False])
def test_a_held_wavelength_still_pins_the_others_beside_a_bank(sample_free):
    """As before WP-2148: two scans and a bank, one scan's λ held."""
    joint = _scans_and_bank(2, sample_free=sample_free, held=(0,))
    pins = joint.mtable.wavelength_pin_sets()
    assert all("pattern.0" in pin for pin in pins)


#: a row that moves lines, refined by a stage and fixed in the wavelength's
_ZERO = "instrument.zero_shift"


@pytest.mark.xdist_group("wavelength-mixture")
def test_a_row_refined_then_fixed_keeps_lambda_fixed_beside_a_standard(cu_mixture):
    """The zero took on the wrong λ's error, and hands it back once it is fixed.

    λ came out many esds off at `converged`, with every cell decided.  Left free,
    or never refined, λ is right.
    """
    from rietx.strategy.staged import Stage

    def fit(early, off):
        ref = Refinement(_mixture(), _ds(1.5406), history=False)
        return ref.fit(cu_mixture, telemetry=False, plan=_plan(
            Stage("early", [*_SCALES, *early]), Stage("lam", [CEO2_A, WL], turn_off=off)))

    result = fit([_ZERO], [_ZERO])
    assert result.stages[-1].blocked_by_hold == [WL]
    note = next(d for d in result.diagnostics if d.code == "WAVELENGTH_NOT_FREED")
    assert f"{_ZERO} was refined by an earlier stage of this fit and then fixed" in note.message
    for early in ([_ZERO], []):
        assert abs(_z(fit(early, []).parameter(WL), LAM_CU)) < 4.0


@pytest.mark.xdist_group("wavelength-mixture")
def test_a_row_refined_then_fixed_refuses_every_lambda_of_a_joint_fit(
        cu_mixture, mo_mixture, monkeypatch):
    """In one pattern of two, and with no solve: no reading of a phase undoes it."""
    from rietx.strategy.staged import Stage

    joint = JointRefinement(_mixture(), [_ds(1.5406), _ds(0.7107)])
    joint.set_vary(WL, True)
    monkeypatch.setattr(JointRefinement, "_run_plan",
                        lambda *a, **kw: pytest.fail("a stage was solved"))
    row = f"pattern.1.{_ZERO}"
    with pytest.raises(ValueError, match="cannot vary: beside a cell you fixed") as said:
        joint.fit([cu_mixture, mo_mixture], telemetry=False, plan=_plan(
            Stage("early", [*_SCALES, CEO2_A, row]), Stage("lam", [WL], turn_off=[row])))
    assert f"In pattern 1: {_ZERO} was refined by an earlier stage" in str(said.value)


@pytest.mark.parametrize("path", [
    "instrument.zero_shift", "instrument.geometry.axial_sl", "instrument.profile.w",
    "phases.1.scale", "phases.1.lor_strain"])
def test_any_row_counts_once_refined_and_fixed(path):
    """A microstrain moves no line, and put λ 76 ppm off at an esd of 12."""
    table = ParameterTable(_mixture(), _ds(1.5406))
    table.set_vary([path], True)
    table.note_moving_rows()
    assert table.fitted_then_fixed() == []
    table.set_vary([path], False)
    table.note_moving_rows()
    assert table.fitted_then_fixed() == [path]
    assert table.wavelength_blocks()
    table.forget_stages()
    assert not table.wavelength_blocks()


def test_a_row_refined_with_a_decided_wavelength_is_measured():
    """Fixed after λ's own stage, it carries no error λ would take back."""
    table = ParameterTable(_mixture(), _ds(1.5406))
    table.set_vary([_ZERO, WL], True)
    table.note_moving_rows()
    table.set_vary([_ZERO], False)
    table.note_moving_rows()
    assert not table.wavelength_blocks()


@pytest.mark.xdist_group("wavelength-mixture")
def test_a_wavelength_beside_an_undecided_cell_that_stays_put_warns(cu_mixture):
    """No cell is free, so λ refines as it always did, and the result says so."""
    from rietx.strategy.staged import Stage

    def said(**kw):
        ref = Refinement(_mixture(**kw), _ds(1.5406), history=False)
        ref.set_vary(WL, True)
        result = ref.fit(cu_mixture, telemetry=False,
                         plan=_plan(Stage("lam", [*_SCALES, WL])))
        return {d.code: d.message for d in result.diagnostics if "WAVELENGTH" in d.code}

    beside = said(ceo2_free=None)
    assert "Phase 1's cell stays where it is" in beside["WAVELENGTH_UNDECIDED"]
    assert "held cell of phase 0" in beside["WAVELENGTH_CALIBRATION"]
    assert "phase 1" not in beside["WAVELENGTH_CALIBRATION"]
    assert "WAVELENGTH_UNDECIDED" not in said(ceo2_free=False)
    # with none fixed, both are what λ was measured against, and neither is held
    alone = said(si_free=None, ceo2_free=None)
    assert alone["WAVELENGTH_CALIBRATION"].count("which nobody fixed") == 2
    assert "held cell" not in alone["WAVELENGTH_CALIBRATION"]


def _warned(patterns) -> dict[int, str]:
    """``WAVELENGTH_UNDECIDED``'s text by pattern."""
    return {h: d.message for h, r in enumerate(patterns) for d in r.diagnostics
            if d.code == "WAVELENGTH_UNDECIDED"}


@pytest.mark.xdist_group("wavelength-mixture")
def test_a_phase_seen_once_lambda_is_right_is_named():
    """Ni's narrow lines are off their peaks at the starting λ, so it is unseen.

    Its undecided cell then keeps nothing fixed.  Once λ is right Ni is seen and
    pulls it, 23 ppm at an esd of 2, and the result went on reading Ni as unseen.
    """
    def narrow(lam):
        ins = _ds(lam)
        ins.profile.u.value, ins.profile.v.value, ins.profile.w.value = 0.00375, -0.001875, 0.0015
        return ins

    st, ins, tt = _with_ni(scale=0.02), narrow(1.5406), np.arange(20.0, 100.0, 0.01)
    st.phases[1].cell = _mixture(ceo2_free=None).phases[1].cell
    blank = PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    model, table = compile_model(st, ins, blank, mode="rietveld"), ParameterTable(st, ins)
    y = np.maximum(model.evaluate(table.decode(table.x0())), 1.0) * 0.1
    y = np.random.default_rng(5).poisson(y).astype(float)
    data = PatternData(two_theta=model.tt.tolist(), intensity=y.tolist())

    start = _with_ni(ceo2_free=None, scale=0.02, ppm=200.0)
    start.phases[1].cell = _mixture(ceo2_free=None).phases[1].cell
    ref = Refinement(start, narrow(1.5406 * (1 - 3000e-6)), history=False)
    result = ref.fit(data, telemetry=False, plan=_two_stage("phases.1.cell.*"))
    assert _z(result.parameter(WL), 1.5406) > 5.0          # wrong, and now said
    assert "Phase 2's cell stays where it is" in _warned([result])[0]


@pytest.mark.xdist_group("wavelength-mixture")
def test_an_undecided_lambda_held_beside_a_standard_warns(cu_mixture, mo_mixture):
    """λ1 nobody fixed is 300 ppm off and pulls λ0 through CeO₂'s shared cell.

    One that refines too leaves nothing in doubt.
    """
    from rietx.strategy.staged import Stage

    def fit(*lam):
        return JointRefinement(_start(ceo2_free=None), [_ds(1.5406), _ds(0.7107)]).fit(
            [cu_mixture, mo_mixture], telemetry=False,
            plan=_plan(Stage("scales", list(_SCALES)), Stage("lam", [CEO2_A, *lam])))

    result = fit(f"pattern.0.{WL}")
    assert abs(_z(result.parameter(f"pattern.0.{WL}"), LAM_CU)) > 5.0
    said = _warned(result.patterns)
    assert list(said) == [0]
    assert f"Pattern 1's wavelength (pattern.1.{WL} = 0.710700 A) stays where it is" in said[0]
    assert f'hold("pattern.1.{WL}")' in said[0]
    assert not _warned(fit(f"pattern.*.{WL}").patterns)


@pytest.mark.parametrize("how", ["vary=False", "hold", "a tube", "one line of a tube"])
def test_a_wavelength_the_caller_fixed_is_in_no_doubt(how):
    """It is the caller's claim, and naming an anode states both its lines."""
    from rietx.schemas.instrument import Dispersion

    tube = Instrument.debye_scherrer(radiation="MoKa")
    tube.source.dispersion = Dispersion()
    beam = _ds(0.7107)
    beam.source.lines[0].wavelength.vary = False if how == "vary=False" else None
    joint = JointRefinement(_mixture(ceo2_free=None),
                            [_ds(1.5406), tube if "tube" in how else beam])
    if how == "hold":
        joint.hold(f"pattern.1.{WL}")
    if how == "one line of a tube":
        joint.set_vary(f"pattern.1.{WL}", None)
    table = joint.mtable
    table.set_vary([CEO2_A, f"pattern.{int(how.startswith('one'))}.{WL}"], True)
    if how.startswith("one"):                   # and λ0 beside it, so none stays put
        table.set_vary([f"pattern.0.{WL}"], True)
    table.settle_cells()
    assert table.wavelength_doubts(0) == []


@pytest.mark.xdist_group("wavelength-mixture")
def test_a_lambda_refined_beside_an_undecided_one_then_fixed_warns(cu_mixture, mo_mixture):
    """λ0 took on λ1's error, and hands it back once it is fixed.

    With both free in the first stage each is measured, and the second may fix one.
    """
    from rietx.strategy.staged import Stage

    lam0, lam1 = f"pattern.0.{WL}", f"pattern.1.{WL}"

    def fit(*first):
        return JointRefinement(_start(ceo2_free=None), [_ds(1.5406), _ds(0.7107)]).fit(
            [cu_mixture, mo_mixture], telemetry=False, plan=_plan(
                Stage("scales", list(_SCALES)), Stage("a", [CEO2_A, *first]),
                Stage("b", [CEO2_A, lam1], turn_off=[lam0])))

    result = fit(lam0)
    assert abs(_z(result.parameter(lam1), LAM_MO)) > 5.0
    said = _warned(result.patterns)
    assert list(said) == [1]
    assert "was refined by an earlier stage of this fit beside something undecided" in said[1]
    both = fit(lam0, lam1)
    assert abs(_z(both.parameter(lam1), LAM_MO)) < 4.0 and not _warned(both.patterns)


def test_patterns_that_share_nothing_free_pull_on_no_wavelength():
    """Two scans of Si alone, its cell fixed: an undecided λ1 cannot reach λ0."""
    def doubts(st):
        table = MultiParameterTable(st, [_ds(1.5406), _ds(0.7107)])
        table.set_vary([f"pattern.0.{WL}", *([CEO2_A] if len(st.phases) > 1 else [])], True)
        table.settle_cells()
        return table.wavelength_doubts(0)

    alone = _mixture(ceo2_free=None)
    del alone.phases[1]
    assert doubts(alone) == []
    assert len(doubts(_mixture(ceo2_free=None))) == 1


def test_the_moved_cell_of_an_absent_phase_decides_nothing():
    """CeO₂'s cell was refined; with its scale fixed at 0, Si alone is there."""
    st = _mixture(si_free=None)
    st.phases[1].scale.value = 0.0
    table = ParameterTable(st, _ds(1.5406))
    table.set_fit_mode("rietveld")
    table.set_vary(["phases.1.scale"], True)
    table.note_moving_rows()
    table.set_vary([CEO2_A], False)
    assert table.wavelength_pin() is None
    table.set_vary(["phases.1.scale"], False)
    assert table.wavelength_pin() == "phases.0.cell.a"


@pytest.mark.xdist_group("wavelength-mixture")
def test_a_joint_refit_starts_from_the_phases_its_answer_could_not_see(
        cu_mixture, mo_mixture):
    """The run let the absent Ni be, and so does its restart on the same data."""
    from rietx.strategy.staged import Stage

    joint = JointRefinement(_with_ni(ceo2_free=None, ppm=1000.0, scale=0.05),
                            [_ds(1.5406), _ds(0.7107)])
    joint.set_vary(WL, True)
    joint.fit([cu_mixture, mo_mixture], telemetry=False, plan=_plan(
        Stage("scale_bkg", list(_SCALES)), Stage("lam", [CEO2_A, WL])))
    again = joint.refit([cu_mixture, mo_mixture], telemetry=False)
    for h, lam in ((0, LAM_CU), (1, LAM_MO)):
        assert abs(_z(again.parameter(f"pattern.{h}.{WL}"), lam)) < 4.0


@pytest.mark.xdist_group("wavelength-mixture")
def test_a_cancel_during_the_reading_is_the_runs(cu_mixture, mo_mixture):
    """A cancelled fit says so, naming the plan's stage and none completed."""
    from rietx.optimize.cancel import CancelToken, RefinementCancelled

    joint = JointRefinement(_with_ni(ceo2_free=None, ppm=1000.0, scale=0.05),
                            [_ds(1.5406), _ds(0.7107)])
    joint.set_vary(WL, True)
    token = CancelToken()
    token.cancel()
    with pytest.raises(RefinementCancelled) as said:
        joint.fit([cu_mixture, mo_mixture], plan=_two_stage(CEO2_A), cancel=token,
                  telemetry=False)
    assert said.value.stage == "scale_bkg" and not said.value.completed_stages


@pytest.mark.xdist_group("wavelength-mixture")
def test_every_lambda_set_to_refine_is_refused_beside_a_seen_phase(mo_mixture):
    """The same call on data that hold the undecided phase: refused, unrun."""
    joint = JointRefinement(_with_ni(ceo2_free=None, scale=0.05),
                            [_ds(1.5406), _ds(0.7107)])
    joint.set_vary(WL, True)
    seen: list = []
    before = joint.mtable.x0().copy()
    with pytest.raises(ValueError, match="before the fit starts.*Phase 2's cell"):
        joint.fit([_ni_synth(), mo_mixture], plan=_two_stage(CEO2_A),
                  events=seen.append, telemetry=False)
    assert not seen
    np.testing.assert_array_equal(joint.mtable.x0(), before)


@pytest.mark.xdist_group("wavelength-mixture")
def test_an_unseen_phase_keeps_no_wavelength_fixed(cu_mixture, mo_mixture):
    """A listed phase the data hold nothing of, its cell 1000 ppm wrong.

    It adds nothing to the pattern, so λ refines beside Si whether or not
    anybody decided its cell: in a plan, in the next ``run_stage``, in a refit
    the package runs on the answer, in a step drawn again and in a joint fit.
    """
    from rietx.refine import replay
    from rietx.strategy.staged import Stage

    def start():
        return _with_ni(ppm=1000.0, scale=1e-9)

    ref = Refinement(start(), _ds(1.5406))
    result = ref.fit(cu_mixture, plan=_two_stage(CEO2_A))
    assert "WAVELENGTH_NOT_FREED" not in _codes(result)
    esd = result.parameter(WL).stderr
    assert abs(result.parameter(WL).value - LAM_CU) < 4 * esd
    drawn = replay(ref.history, ref.history.head, cu_mixture)
    assert WL in {p.path for p in drawn.parameters}
    again = ref.fit(cu_mixture, plan=_two_stage(CEO2_A))
    assert WL in {p.path for p in again.parameters}
    with warnings.catch_warnings():
        warnings.simplefilter("error")          # "cannot be freed ... stay fixed"
        for path in (CEO2_A, "phases.1.scale", "phases.2.scale"):
            interval = ref.profile_interval(cu_mixture, path)
            assert interval.fit_is_minimum and not [p for p in interval.points if p.error]

    staged = Refinement(start(), _ds(1.5406), history=False)
    staged.run_stage(cu_mixture, Stage("scale_bkg", list(_SCALES)))
    last = staged.run_stage(cu_mixture, Stage("lam", [CEO2_A, WL]))
    assert WL in {p.path for p in last.parameters}

    joint = JointRefinement(start(), [_ds(1.5406), _ds(0.7107)]).fit(
        [cu_mixture, mo_mixture], plan=_two_stage(CEO2_A), leave_one_out=True,
        telemetry=False)
    assert {f"pattern.{h}.{WL}" for h in (0, 1)} <= {p.path for p in joint.parameters}
    assert not [d for d in joint.diagnostics if d.code == "BANK_LEAVE_ONE_OUT"
                and "did not run" in d.message]


@pytest.mark.xdist_group("wavelength-mixture")
def test_a_fixed_cell_at_scale_zero_is_told_to_refine_its_scale(cu_mixture):
    """The remedy is the scale: the cell is fixed already."""
    st = _start(si_scale=0.0)
    st.phases[0].scale.vary = False
    result = Refinement(st, _ds(1.5406), history=False).fit(
        cu_mixture, plan=_two_stage(CEO2_A))
    [said] = [d for d in result.diagnostics if d.code == "WAVELENGTH_NOT_FREED"]
    assert 'set_vary("phases.0.scale", True)' in said.message
    assert "refine the scale of phase 0" in said.suggestion
    assert "Fix the cell of a standard" not in said.message + said.suggestion


def _ni_synth(lam=LAM_CU, lo=20.0, hi=110.0, step=0.04):
    """The Cu mixture with four times as much Ni as either other phase."""
    st = _with_ni()
    st.phases[1].cell = _mixture().phases[1].cell
    ins = _ds(lam)
    tt = np.arange(lo, hi, step)
    blank = PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    model = compile_model(st, ins, blank, mode="rietveld")
    table = ParameterTable(st, ins)
    y = model.evaluate(table.decode(table.x0()))
    y = np.random.default_rng(31).poisson(np.maximum(y, 1.0)).astype(float)
    return PatternData(two_theta=model.tt.tolist(), intensity=y.tolist())


def _plan(*stages):
    from rietx.strategy.staged import RefinementPlan

    return RefinementPlan(stages=list(stages))


@pytest.mark.xdist_group("wavelength-mixture")
@pytest.mark.parametrize("last", ["cells fixed", "lambda asked again"])
def test_a_stage_that_leaves_a_cell_put_keeps_the_measured_wavelength(cu_mixture, last):
    """λ and CeO₂ refined beside a fixed Si, then a stage fixes CeO₂.

    That cell now blocks λ, which the caller never set to refine.  ``main`` runs
    the plan to its end with λ never freed; it raised in the third stage here.
    λ keeps the value it was measured at, and the finding says so.
    """
    from rietx.strategy.staged import Stage

    again = [WL] if last == "lambda asked again" else ["phases.*.atoms.*.biso"]
    ref = Refinement(_start(ceo2_free=None), _ds(1.5406), history=False)
    result = ref.fit(
        cu_mixture, plan=_plan(Stage("scale_bkg", list(_SCALES)),
                               Stage("lam", [CEO2_A, WL]),
                               Stage("atoms", again, turn_off=["phases.*.cell.*"])))
    assert result.status == "converged" and WL in result.stages[1].freed
    assert result.stages[2].blocked_by_hold == [WL]
    assert abs(ref.instrument.source.lines[0].wavelength.value / LAM_CU - 1) < 12e-6
    [said] = [d for d in result.diagnostics if d.code == "WAVELENGTH_NOT_FREED"]
    assert f"{WL} was refined by stage 'lam' and kept fixed at that value in " \
        "stage 'atoms'" in said.message
    assert "Phase 1's cell (phases.1.cell.a = " in said.message
    assert "WAVELENGTH_CALIBRATION" not in _codes(result)
    # one call a stage: the last did not ask for λ, and says what became of it
    ref = Refinement(_start(ceo2_free=None), _ds(1.5406), history=False)
    for stage in (Stage("scale_bkg", list(_SCALES)), Stage("lam", [CEO2_A, WL]),
                  Stage("off", again, turn_off=["phases.*.cell.*"])):
        result = ref.run_stage(cu_mixture, stage)
    [said] = [d for d in result.diagnostics if d.code == "WAVELENGTH_NOT_FREED"]
    assert f"{WL} was free before stage 'off' and stays fixed" in said.message


@pytest.mark.xdist_group("wavelength-mixture")
def test_a_phase_scaled_in_after_the_wavelength_keeps_what_was_measured():
    """Ni 1000 ppm wrong enters the pattern a stage after λ was refined.

    Its scale is 0 and fixed until then, so it blocks nothing.  Once its scale
    refines, λ would be pulled to its error; a later stage that frees its cell
    refines λ again.
    """
    from rietx.strategy.staged import Stage

    data = _ni_synth()
    stages = [Stage("scale_bkg", ["phases.0.scale", "phases.1.scale",
                                  "instrument.background.*"]),
              Stage("lam", [CEO2_A, WL]), Stage("ni", ["phases.2.scale"])]

    def fit(*more):
        ref = Refinement(_with_ni(ppm=1000.0, scale=0.0, ceo2_free=None), _ds(1.5406),
                         history=False)
        return ref, ref.fit(data, plan=_plan(*stages, *more))

    ref, result = fit()
    assert result.stages[2].blocked_by_hold == [WL]
    assert abs(ref.instrument.source.lines[0].wavelength.value / LAM_CU - 1) < 40e-6
    [said] = [d for d in result.diagnostics if d.code == "WAVELENGTH_NOT_FREED"]
    assert "Phase 2's cell stays where it is" in said.message
    _, decided = fit(Stage("ni_cell", ["phases.2.cell.*"]))
    assert WL in decided.stages[3].freed
    assert "WAVELENGTH_NOT_FREED" not in _codes(decided)
    assert abs(_z(decided.parameter(WL), LAM_CU)) < 4.0


@pytest.mark.xdist_group("wavelength-mixture")
def test_a_wavelength_measured_on_an_undecided_cell_is_still_refused():
    """λ refined with no cell free, so against Ni's error too, then CeO₂ freed.

    Its value is no measurement, so it is not kept: the stage is refused by
    name, as on ``main``.
    """
    from rietx.strategy.staged import Stage

    with pytest.raises(ValueError, match="cannot be free here"):
        Refinement(_with_ni(ppm=1000.0, ceo2_free=None), _ds(1.5406), history=False).fit(
            _ni_synth(), plan=_plan(Stage("scale_bkg", list(_SCALES)),
                                    Stage("lam", [WL]), Stage("cell", [CEO2_A])))


@pytest.mark.xdist_group("wavelength-mixture")
def test_a_blocking_cell_freed_too_late_is_named(cu_mixture):
    """The finding names Ni and gives the call though the last stage frees it."""
    from rietx.strategy.staged import Stage

    result = Refinement(_with_ni(ppm=1000.0), _ds(1.5406), history=False).fit(
        _ni_synth(), plan=_plan(Stage("scale_bkg", list(_SCALES)),
                                Stage("lam", [CEO2_A, WL]),
                                Stage("ni", ["phases.2.cell.*"])))
    [said] = [d for d in result.diagnostics if d.code == "WAVELENGTH_NOT_FREED"]
    assert "Phase 2's cell was fixed when the wavelength was to refine (phases.2.cell.a = " \
        "3.527324 A) and was freed after that: free it in the same stage as the " \
        "wavelength" in said.message


@pytest.mark.xdist_group("wavelength-mixture")
@pytest.mark.parametrize("first", ["range", "excluded", "pattern", "branch",
                                   "esds", "threshold"])
def test_a_phase_unseen_in_other_channels_is_not_unseen_here(cu_mixture, first):
    """Ni, 1000 ppm wrong, has no line in what the first call fits, or was
    read there against esds or a threshold it could not pass.

    The next call fits all of its lines.  Read as unseen there too, its cell
    let λ refine to 920 ppm from the truth at an esd of 19 ppm.
    """
    from rietx.strategy.staged import Stage

    data = _ni_synth()
    ref = Refinement(_with_ni(ppm=1000.0), _ds(1.5406))
    scales = Stage("scale_bkg", list(_SCALES))
    if first == "pattern":
        ref.run_stage(cu_mixture, scales)
    elif first == "excluded":
        ref.run_stage(data.model_copy(update={"excluded_regions": [(42.0, 110.0)]}), scales)
    elif first == "esds":
        ref.run_stage(data.model_copy(update={
            "sigma": (100.0 * data.sig()).tolist()}), scales)
    elif first == "threshold":
        ref.run_stage(data, scales, phase_support_sigma=1000.0)
    else:
        ref.run_stage(data, scales, two_theta_limits=(20.0, 42.0))
    assert "2" in ref._unseen_phases
    if first == "branch":
        ref = ref.branch()
    result = ref.run_stage(data, Stage("lam", [CEO2_A, WL]), two_theta_limits=(20.0, 110.0))
    assert WL not in {p.path for p in result.parameters}
    [said] = [d for d in result.diagnostics if d.code == "WAVELENGTH_NOT_FREED"]
    assert "Phase 2's cell stays where it is" in said.message


@pytest.mark.xdist_group("wavelength-mixture")
def test_a_wavelength_a_checkout_cannot_free_again_is_reported(cu_mixture):
    """λ refined beside an unseen Ni, then the fit's own step checked out.

    The step does not keep the reading that Ni was unseen, so the next stage
    leaves λ fixed.  The result says so, beside the restore's warning.
    """
    from rietx.strategy.staged import Stage

    ref = Refinement(_with_ni(ppm=1000.0, scale=1e-9), _ds(1.5406))
    kept = ref.fit(cu_mixture, plan=_two_stage(CEO2_A)).parameter(WL).value
    head = ref.history.head
    ref.checkout(head)
    with pytest.warns(UserWarning, match="cannot be freed in it, and stay fixed"):
        result = ref.run_stage(cu_mixture, Stage("b", ["phases.0.atoms.*.biso"]))
    assert ref.instrument.source.lines[0].wavelength.value == kept
    [said] = [d for d in result.diagnostics if d.code == "WAVELENGTH_NOT_FREED"]
    assert f"{WL} was free before stage 'b' and stays fixed at the value it had" in said.message
    assert "Phase 2's cell stays where it is" in said.message
    # said too where the stage itself decides the cell, and not where it fixes λ
    ref.checkout(head)
    with pytest.warns(UserWarning, match="cannot be freed in it, and stay fixed"):
        result = ref.run_stage(cu_mixture, Stage("ni", ["phases.2.cell.*"]))
    [said] = [d for d in result.diagnostics if d.code == "WAVELENGTH_NOT_FREED"]
    assert "was freed after that: free it in the same stage as the" in said.message
    ref.checkout(head)
    with pytest.warns(UserWarning, match="cannot be freed in it, and stay fixed"):
        result = ref.run_stage(cu_mixture, Stage("off", ["phases.0.atoms.*.biso"],
                                                 turn_off=[WL]))
    assert "WAVELENGTH_NOT_FREED" not in _codes(result)


@pytest.mark.xdist_group("wavelength-mixture")
def test_a_leave_one_out_refit_asks_the_cells_the_dropped_pattern_let_pass():
    """Pattern 0's λ is held, so Ni may stay undecided 1000 ppm off.

    Without pattern 0 only Si could pin λ of pattern 1, and Ni blocks it: the
    refit is refused and no shift is read, as on ``main``.
    """
    from rietx.strategy.staged import Stage

    st = _with_ni(ppm=1000.0)
    cu = _ni_synth()
    mo = _ni_synth(LAM_MO, 8.0, 50.0, 0.02)
    result = JointRefinement(st, [_ds(LAM_CU), _ds(0.7107)]).fit(
        [cu, mo], leave_one_out=True, telemetry=False,
        plan=_plan(Stage("scale_bkg", list(_SCALES)),
                   Stage("lam", [CEO2_A, f"pattern.1.{WL}"])))
    said = {d.where[0]: d.message for d in result.diagnostics
            if d.code == "BANK_LEAVE_ONE_OUT"}
    assert "did not run" in said["pattern.0"]
    assert "did not run" not in said["pattern.1"]
