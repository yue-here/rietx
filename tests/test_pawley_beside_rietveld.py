"""A Pawley phase beside Rietveld phases (WP-2321, the maintainer's ruling A).

``Phase.intensities = "pawley"`` fits one phase by per-reflection intensities
in a ``fit(mode="rietveld")``, beside phases fitted from their structure.
Synthetic Cu-Kα LaB6 (the structure-free phase) and Si (the structural one):
the pattern is drawn with both from their structures, then LaB6 is refitted by
Pawley.  Both cells and the Si scale must come back, the Pawley phase's
structural paths are force-fixed and nobody else's, and the Pawley phase has
no weight fraction while Si is 100 % of the phases fitted from a structure.
"""

from __future__ import annotations

import sys

import numpy as np
import pytest

from rietx import Instrument, PatternData, Refinement
from rietx.model.forward import compile_model
from rietx.params.vector import ParameterTable
from rietx.schemas.common import Parameter, phase_modes
from rietx.schemas.instrument import BackgroundChebyshev
from rietx.schemas.structure import Atom, Cell, Phase, Structure
from rietx.strategy.staged import Stage
from tests.test_pawley import _save

TRUE = {"LaB6": 4.1566, "Si": 5.4311}
SI_SCALE = 6e-4


def _models(a_lab6: float = TRUE["LaB6"], a_si: float = TRUE["Si"], *,
            pawley: bool = True) -> tuple[Structure, Instrument]:
    lab6 = Phase(name="LaB6", space_group="P m -3 m",
                 cell=Cell.cubic(a_lab6, vary=True),
                 atoms=[Atom(label="La", species="La", x=Parameter(value=0.0),
                             y=Parameter(value=0.0), z=Parameter(value=0.0)),
                        Atom(label="B", species="B", x=Parameter(value=0.1993),
                             y=Parameter(value=0.5), z=Parameter(value=0.5))],
                 scale=Parameter(value=4e-4, min=0.0),
                 intensities="pawley" if pawley else "structure")
    si = Phase(name="Si", space_group="F d -3 m", cell=Cell.cubic(a_si, vary=True),
               atoms=[Atom(label="Si", species="Si", x=Parameter(value=0.125),
                           y=Parameter(value=0.125), z=Parameter(value=0.125))],
               scale=Parameter(value=SI_SCALE, min=0.0))
    ins = Instrument.debye_scherrer(wavelength=1.5406)
    ins.source.dispersion = None
    ins.profile.w.value = 8e-3
    ins.background = BackgroundChebyshev(
        coefficients=[Parameter(value=v) for v in (30.0, -4.0, 1.0)])
    return Structure(phases=[lab6, si]), ins


def _pattern(seed: int = 1) -> PatternData:
    return _drawn(*_models(pawley=False), seed)


def _drawn(s: Structure, ins: Instrument, seed: int) -> PatternData:
    tt = np.arange(15.0, 100.0, 0.02)
    blank = PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    model = compile_model(s, ins, blank, mode="rietveld")
    table = ParameterTable(s, ins)
    y = model.evaluate(table.decode(table.x0()))
    y = np.random.default_rng(seed).poisson(np.maximum(y, 1.0)).astype(float)
    return PatternData(two_theta=tt.tolist(), intensity=y.tolist())


def _overlapped_pattern() -> PatternData:
    """Si beside the primitive phase on Si's own cell, from their structures."""
    s, ins = _models(a_lab6=TRUE["Si"], pawley=False)
    return _drawn(s, ins, 1)


@pytest.fixture(scope="module")
def mixed_fit():
    s, ins = _models(a_lab6=4.1580, a_si=5.4295)
    ref = Refinement(s, ins)
    result = ref.fit(_pattern(), mode="rietveld", plan="mccusker_default")
    _save(result, "pawley_beside_rietveld.png")
    return ref, result


def test_both_cells_and_the_structural_scale_come_back(mixed_fit):
    ref, result = mixed_fit
    assert result.status == "converged"
    assert result.mode == "rietveld"          # the fit's mode is unchanged
    for ip, name in enumerate(("LaB6", "Si")):
        row = result.parameter(f"phases.{ip}.cell.a")
        assert row.stderr is not None and row.stderr > 0
        assert abs(row.value - TRUE[name]) < 4 * row.stderr, (name, row)
    scale = result.parameter("phases.1.scale")
    assert abs(scale.value - SI_SCALE) < 4 * scale.stderr
    # the block holds the Pawley phase's columns alone
    pb = ref._model.pawley
    assert pb.n == len(ref._model.phases[0].reflections) - sum(
        len(g) - 1 for g in ref._model.phases[0].lattice_groups)
    assert pb.phase_slices[1][0] == pb.phase_slices[1][1]


def test_the_pawley_phase_alone_is_force_fixed(mixed_fit):
    ref, _ = mixed_fit
    rows = {r.path: r for r in ref.parameters()}
    assert rows["phases.0.scale"].mode_fixed
    assert rows["phases.0.atoms.La.biso"].mode_fixed
    assert not rows["phases.1.scale"].mode_fixed
    assert not rows["phases.1.atoms.Si.biso"].mode_fixed
    assert not rows["phases.0.cell.a"].mode_fixed


def test_a_missing_row_of_the_pawley_phase_names_its_setting(mixed_fit):
    """The fit's mode is Rietveld, so the phase's own method is the reason."""
    _, result = mixed_fit
    for path in ("phases.0.scale", "phases.0.atoms.La.biso"):
        with pytest.raises(KeyError, match="its phase's intensities setting keeps it fixed"):
            result.parameter(path)
    with pytest.raises(KeyError, match="no such parameter"):
        result.parameter("phases.1.atoms.Si.occ")


def test_a_pawley_phases_atoms_can_be_tied_before_and_after_a_fit():
    """#2484's per-phase case.  A phase fitted by Pawley refused a tie on its
    atoms before any fit had run, since its mode is the phase's own.  The tie
    now waits, and constrains the phase once it is fitted from its structure."""
    paths = ["phases.0.atoms.La.biso", "phases.0.atoms.B.biso"]
    ref = Refinement(*_models())
    assert ref.tie_equal(paths) == paths[1:]
    first = ref.fit(_pattern(), mode="rietveld", plan="mccusker_default")
    assert not set(paths) & {p.path for p in first.parameters}
    assert ref.untie(paths[1]) == paths[1:]
    assert ref.tie_equal(paths) == paths[1:]
    structure = ref.structure.model_copy(deep=True)
    structure.phases[0].intensities = "structure"
    ref.edit(structure=structure)
    ref.set_vary(["phases.0.atoms.*.biso"])
    second = ref.fit(_pattern(), mode="rietveld", plan="mccusker_structural")
    _save(second, "pawley_phase_tied_then_structural.png")
    a, b = (second.parameter(p) for p in paths)
    assert a.value == b.value and a.stderr == b.stderr > 0


def test_the_pawley_phase_has_no_weight_fraction(mixed_fit):
    _, result = mixed_fit
    qpa = result.qpa
    w = {q.name: q.weight_fraction for q in qpa.phases}
    assert w == {"LaB6": None, "Si": 1.0}
    assert qpa.structure_free_phases == ["LaB6"]
    assert qpa.unmeasured_phases == ["LaB6"]
    assert qpa.unmeasured_held == []
    # R_Bragg is a statement about a structure, so the Pawley phase has none
    assert [a.name for a in result.phase_agreement] == ["Si"]


def test_qpa_at_the_values_gives_the_pawley_phase_no_fraction_as_the_fit_does(mixed_fit):
    """``Refinement.qpa`` (WP-2073) builds its rows with the fit's own rule
    (review of PR #1477, round 3): the Pawley phase has no Z·M·V, so it has no
    fraction and Si has all of it.  Before, a scale Pawley mode force-fixes and
    the cell mass of placeholder atoms gave LaB6 11.9 wt % and Si 88.1.  A
    scale covariance is the one measured scale's, 1 x 1, not 2 x 2."""
    ref, result = mixed_fit
    qpa = ref.qpa(_pattern())
    assert {q.name: q.weight_fraction for q in qpa.phases} == {"LaB6": None, "Si": 1.0}
    assert qpa.structure_free_phases == result.qpa.structure_free_phases == ["LaB6"]
    assert qpa.unmeasured_phases == result.qpa.unmeasured_phases
    # WP-1340's mole fractions are built over the same measured list: the Pawley
    # phase has none there either (review of PR #1477, round 5)
    assert [q.mole_fraction for q in qpa.phases][0] is None
    assert [q.mole_fraction for q in qpa.phases] == [q.mole_fraction for q in result.qpa.phases]
    scaled = ref.qpa(_pattern(), scale_cov=np.array([[1e-12]]))
    assert [q.weight_fraction for q in scaled.phases] == [None, 1.0]
    with pytest.raises(ValueError, match=r"1 x 1"):
        ref.qpa(_pattern(), scale_cov=np.eye(2) * 1e-12)


def test_qpa_at_the_values_refuses_where_every_phase_in_range_is_pawley():
    from rietx.schemas.structure import Structure

    s, ins = _models()
    only = Structure(phases=[s.phases[0]])
    with pytest.raises(ValueError, match="takes its intensities from a fit|take their intensities"):
        Refinement(only, ins).qpa(_pattern())


def test_the_history_records_the_pawley_phase_alone(mixed_fit):
    ref, _ = mixed_fit
    from rietx.refine import replay

    head = ref.history.head
    states = ref.history.nodes[head].state.reflections
    assert [(r.phase_index, r.kind, r.varied) for r in states] == [
        (0, "pawley_refined", True)]
    assert states[0].stderr is not None
    # a replay recompiles at the values the stage ended on, so it may differ
    # marginally from the as-optimised figure (root CLAUDE.md, history nodes)
    redone = replay(ref.history, head, _pattern())
    assert redone.statistics.rwp == pytest.approx(ref.result_.statistics.rwp,
                                                  rel=1e-4)


def test_a_pawley_phase_in_a_lebail_fit_is_refused_before_any_work():
    s, ins = _models()
    with pytest.raises(ValueError, match=r"\['LaB6'\].*mode='lebail'"):
        phase_modes(s, "lebail")
    with pytest.raises(ValueError, match="Le Bail and Pawley do not mix"):
        Refinement(s, ins, history=False).fit(_pattern(), mode="lebail", plan="mccusker_default")


def test_the_fit_mode_still_governs_every_phase():
    s, _ = _models(pawley=False)
    assert phase_modes(s, "pawley") == ("pawley", "pawley")
    assert phase_modes(s, "rietveld") == ("rietveld", "rietveld")
    s.phases[0].intensities = "pawley"
    assert phase_modes(s, "rietveld") == ("pawley", "rietveld")
    assert phase_modes(s, "pawley") == ("pawley", "pawley")


def test_a_phase_written_before_the_field_reads_as_structure():
    s, _ = _models()
    old = s.phases[1].model_dump(mode="json")
    old.pop("intensities")
    assert Phase.model_validate(old).intensities == "structure"
    again = Phase.model_validate_json(s.phases[0].model_dump_json())
    assert again.intensities == "pawley"
    with pytest.raises(ValueError):
        Phase.model_validate({**old, "intensities": "lebail"})


def test_a_joint_fit_refuses_a_pawley_phase_beside_rietveld_ones():
    from rietx.joint import JointRefinement

    s, ins = _models()
    joint = JointRefinement(s, [ins, ins.model_copy(deep=True)])
    with pytest.raises(NotImplementedError, match="joint fit"):
        joint.fit([_pattern(), _pattern(2)], mode="rietveld", plan="mccusker_default")


def test_a_report_reads_a_mixed_fit(mixed_fit):
    """The report reads the solved model: its Pawley block holds the esds.

    The Le Bail gap partitions every phase, the Pawley one with the rest, and
    leaves each phase's mode as the fit compiled it.
    """
    ref, result = mixed_fit
    modes = [cp.mode for cp in ref._model.phases]
    report = ref.report()
    assert [cp.mode for cp in ref._model.phases] == modes == ["pawley",
                                                               "rietveld"]
    gap = report.lebail_gap
    assert gap is not None
    assert gap.rwp_rietveld == pytest.approx(result.statistics.rwp)
    # the data were drawn from both structures, so freeing Si's intensities
    # buys almost nothing
    assert 0.9 < gap.ratio < 1.2


def test_two_pawley_phases_after_a_structural_one_group_as_without_it():
    """WP-2062's cross-phase overlap groups skip a structural phase, which owns
    no reflection row: counted, it shifted every later phase's rows and the
    compile raised IndexError."""
    s, ins = _models()
    lab6, si = s.phases
    lab6b = lab6.model_copy(deep=True)
    lab6b.name = "LaB6b"
    lab6b.cell.a.value = 4.1600
    pat = _pattern()
    mixed = compile_model(Structure(phases=[si, lab6, lab6b]), ins, pat,
                          mode="rietveld").pawley
    pure = compile_model(Structure(phases=[lab6, lab6b]), ins, pat,
                         mode="pawley").pawley
    assert pure.cross_groups
    assert mixed.cross_groups == pure.cross_groups


#: the stage of WP-2392's trial: the Pawley phase's cell and width, and
#: nothing of the Rietveld phase
_PAWLEY_ONLY = ["phases.0.cell.a", "phases.0.lor_size"]


def _run(ref: Refinement, pattern: PatternData, paths: list[str]):
    """One stage refining ``paths`` and nothing else, each said by the flags
    and by the stage alike."""
    ref.set_vary(["*"], False)
    ref.set_vary(paths, True)
    ref.run_stage(pattern, Stage("w", paths))
    return ref.result_


def _held_or_unseen(result) -> list[str]:
    return [p for s in result.stages for p in s.held] + [
        d.code for d in result.diagnostics if d.code == "PHASE_UNCONSTRAINED"]


@pytest.mark.parametrize("stored", [1.0, 0.5])
def test_a_stage_that_leaves_the_rietveld_scale_alone_reads_it_at_the_data(stored):
    """A stage freeing the Pawley phase alone raised ``IndexError`` after its
    solve: the reading of Si's scale (WP-2320) rebuilt the Jacobian from the
    table and left the Pawley intensities off θ.  Si's significance is now the
    one a stage freeing its scale measures, whatever value was stored."""
    def run(turn_on, scale):
        s, ins = _models(a_lab6=4.1580)
        s.phases[1].scale.value = scale * SI_SCALE
        return _run(Refinement(s, ins), _pattern(), turn_on)

    fixed, freed = run(_PAWLEY_ONLY, stored), run([*_PAWLEY_ONLY, "phases.1.scale"], 1.0)
    if stored == 1.0:
        _save(fixed, "pawley_beside_rietveld_scale_fixed.png")
    assert fixed.status == "converged"
    assert _held_or_unseen(fixed) == []
    assert "phases.1.scale" not in {p.path for p in fixed.parameters}
    a, b = (r.parameter("phases.0.cell.a") for r in (fixed, freed))
    assert a.stderr > 0
    if stored == 1.0:
        assert abs(a.value - b.value) < 0.1 * b.stderr
    z, z_free = (r.qpa.phases[1].support_sigma for r in (fixed, freed))
    assert z == pytest.approx(z_free, rel=1e-3) and z > 100


def test_a_phase_wholly_under_pawley_lines_has_no_reading():
    """Both phases on one fixed cell: every Si line is a Pawley line exactly.

    The data then say nothing of Si's scale, and it reads 0σ.  It read 257σ
    while the Pawley intensities were held for the reading (WP-2062), and the
    pseudo-inverse of the full matrix reads hundreds of σ too, since it
    discards the direction and returns the small esd of what is left."""
    s, ins = _models(a_lab6=TRUE["Si"])
    result = _run(Refinement(s, ins), _overlapped_pattern(),
                  ["instrument.background.c0"])
    assert result.qpa.phases[1].support_sigma == 0.0


def _alloy(name: str, atoms: list[tuple[str, float]], group: str, scale: float,
           a: float = 4.2) -> Phase:
    return Phase(name=name, space_group=group, cell=Cell.cubic(a),
                 atoms=[Atom(label=f"{sp}{k}", species=sp, x=Parameter(value=u),
                             y=Parameter(value=u), z=Parameter(value=u))
                        for k, (sp, u) in enumerate(atoms)],
                 scale=Parameter(value=scale, min=0.0))


@pytest.mark.parametrize("stored", [0.0, 0.3, 1.0])
def test_a_phase_showing_only_weak_clear_lines_is_read_on_them(stored):
    """An ordered CsCl-type phase over a Pawley phase on its body-centred
    parent cell: every strong line is under a Pawley line, and only the weak
    h+k+l odd ones are clear.  They show the phase, at whatever scale it is
    stored.  The lower of this reading and the one with the intensities held
    called it unseen when stored at 0 (1.0σ), so that rule is not used.

    The reading is the marginal one of the whole matrix, taken here by least
    squares on every column at once."""
    def models(scale, mode):
        host = _alloy("host", [("La", 0.0)], "I m -3 m", 3e-4)
        host.intensities = mode
        ordered = _alloy("ordered", [("La", 0.0), ("Ag", 0.5)], "P m -3 m", scale)
        return Structure(phases=[host, ordered]), _models()[1]

    pattern = _drawn(*models(3e-4, "structure"), 1)
    ref = Refinement(*models(stored * 3e-4, "pawley"))
    result = _run(ref, pattern, ["instrument.background.*", *_PAWLEY_ONLY])
    _save(result, f"pawley_over_ordered_{stored:g}.png")
    assert _held_or_unseen(result) == []
    z = result.qpa.phases[1].support_sigma

    from rietx.optimize.least_squares import _make_jacobian, _make_residual

    model = ref._model
    structure = ref.structure.model_copy(deep=True)
    structure.phases[1].scale.vary = None    # the caller's fix, lifted
    table = ParameterTable(structure, ref.instrument)
    table.set_vary(["*"], False)
    table.set_vary(["instrument.background.*", *_PAWLEY_ONLY, "phases.1.scale"], True)
    x = np.concatenate([table.x0(), model.pawley_x0()])
    jac = np.asarray(_make_jacobian(model, table)(x))
    resid = np.asarray(_make_residual(model, table)(x))
    k = table.free_paths.index("phases.1.scale")
    step = np.linalg.lstsq(jac, -resid, rcond=None)[0][k]
    esd = np.linalg.norm(np.linalg.pinv(jac)[k])
    assert z == pytest.approx((x[k] + step) / esd, rel=1e-6)
    assert z > 6


@pytest.mark.parametrize("stored, refined", [(0.02, False), (1.0, False), (1.0, True)])
def test_an_absent_phase_under_pawley_lines_is_held_and_named(stored, refined):
    """Two phases in the data, and a third modelled whose lines all lie under
    the Pawley phase's.  Stored at 0.02 of a real amount with its scale fixed,
    it read 16σ: its cell refined, it took 15 % by weight beside the real
    phase, and nothing said so (WP-2062)."""
    def models(mode, si_scale):
        s, ins = _models(a_lab6=TRUE["Si"] * (1.0 if mode == "structure" else 1.0002),
                         a_si=TRUE["Si"] * 1.0003)
        s.phases[0].intensities = mode
        s.phases[1].scale.value = si_scale
        clear = s.phases[0].model_copy(deep=True)
        clear.name, clear.intensities, clear.cell = "clear", "structure", Cell.cubic(3.9)
        s.phases.append(clear)
        return s, ins

    ref = Refinement(*models("pawley", stored * SI_SCALE))
    result = _run(ref, _drawn(*models("structure", 0.0), 1),
                  ["instrument.background.*", *_PAWLEY_ONLY, "phases.1.cell.a",
                   "phases.2.scale", "phases.2.cell.a",
                   *(["phases.1.scale"] if refined else [])])
    _save(result, f"pawley_over_absent_{stored:g}{'_refined' * refined}.png")
    assert result.stages[-1].held == ["phases.1.cell.a"]
    (found,) = [d for d in result.diagnostics if d.code == "PHASE_UNCONSTRAINED"]
    # a refined scale that ended on its floor is named here too (WP-2018 Q3)
    floored = [p.path for p in result.parameters
               if p.path == "phases.1.scale" and p.at_bound]
    assert found.where == ["phases.1.cell.a", *floored]
    assert "FLOOR_HIT" not in {d.code for d in result.diagnostics}
    assert "(Si)" in found.message
    assert ("the data cannot show whether the phase is present" in found.message)
    assert "no Pawley line covers" in found.suggestion
    assert ("rather than the value handed in" in found.message) is not refined
    row = result.qpa.phases[1]
    assert row.support_sigma == found.value < 3
    assert result.qpa.phases[2].support_sigma > 100


def _ordered_over_parent(off: float, scale: float, *, absent: bool = False,
                         mode: str = "pawley") -> tuple[Structure, Instrument]:
    """The La/Ag phase over its Pawley parent, every cell free, the ordered
    phase's cell ``off`` (relative) from the one the data were drawn with."""
    host = _alloy("host", [("La", 0.0)], "I m -3 m", 3e-4)
    host.intensities = mode
    ordered = _alloy("ordered", [("La", 0.0), ("Ag", 0.5)], "P m -3 m", scale,
                     a=4.2 * (1.0 + off))
    for phase in (host, ordered):
        phase.cell.a.vary = True
    return Structure(phases=[host] if absent else [host, ordered]), _models()[1]


@pytest.mark.parametrize("off, stored, held_scale", [
    (4e-4, 1.0, False), (-5e-4, 1.0, False), (8e-4, 0.02, True)])
def test_a_plan_finds_a_mostly_covered_phase_whose_cell_starts_off(
        off, stored, held_scale):
    """Until the ``cell`` stage has run, the weak clear lines miss their peaks
    and the phase reads under 3σ.  Held at the next stage's start on that
    reading, its cell never refined and it was called unseen to the end of the
    plan: 22 of 24 fits with the scale refined (WP-2062)."""
    pattern = _drawn(*_ordered_over_parent(0.0, 3e-4, mode="structure"), 1)
    ref = Refinement(*_ordered_over_parent(off, stored * 3e-4))
    if held_scale:
        ref.hold("phases.1.scale")
    result = ref.fit(pattern, mode="rietveld", plan="mccusker_default")
    _save(result, f"pawley_over_ordered_plan_{off:g}.png")
    assert result.stages[-1].held == []
    assert _held_or_unseen(result)[-1:] != ["PHASE_UNCONSTRAINED"]
    assert result.qpa.phases[1].support_sigma > 6
    assert ref.structure.phases[1].cell.a.value == pytest.approx(4.2, rel=3e-4)


@pytest.mark.parametrize("stored, held_scale", [(0.3, False), (0.3, True), (1.0, True)])
def test_an_absent_covered_phase_is_held_at_the_end_of_a_plan(stored, held_scale):
    """The start hold asks less beside a Pawley phase, so each stage may free
    the absent phase.  Each answer then puts its cell back and holds it."""
    pattern = _drawn(*_ordered_over_parent(0.0, 0.0, absent=True, mode="structure"), 1)
    ref = Refinement(*_ordered_over_parent(4e-4, stored * 3e-4))
    if held_scale:
        ref.hold("phases.1.scale")
    result = ref.fit(pattern, mode="rietveld", plan="mccusker_default")
    assert "phases.1.cell.a" in result.stages[-1].held
    assert result.qpa.phases[1].support_sigma < 3
    assert "PHASE_UNCONSTRAINED" in {d.code for d in result.diagnostics}
    assert ref.structure.phases[1].cell.a.value == pytest.approx(4.2 * (1 + 4e-4), rel=1e-12)


def test_the_start_hold_asks_both_readings_beside_a_pawley_phase():
    start = sys.modules[Refinement.__module__]._start_support
    screen, prior = [10.0, 1.0, 1.0, 1.0], [1.0, 10.0, 1.0, 10.0]
    moving = {f"phases.{ip}.scale" for ip in range(4)}
    np.testing.assert_array_equal(start(screen, prior, moving, {3}), [1, 1, 1, 1])
    np.testing.assert_array_equal(
        start(screen, prior, moving, {3}, beside_pawley=True), [10, 10, 1, 1])


def test_an_eigensolve_that_fails_leaves_the_screen_and_keeps_the_fit(monkeypatch):
    """The reading is taken after the solve, so a LAPACK failure in it (issue
    #225's class) must not lose the answer."""
    def fails(*args):
        raise np.linalg.LinAlgError("Eigenvalues did not converge")

    ref = Refinement(*_models(a_lab6=4.1580))
    monkeypatch.setattr(sys.modules[Refinement.__module__], "marginal_rows", fails)
    result = _run(ref, _pattern(), _PAWLEY_ONLY)
    assert result.status == "converged"
    model = ref._model
    table = ParameterTable(ref.structure, ref.instrument)
    screen = model.phase_support(table.decode(table.x0()))
    assert result.qpa.phases[1].support_sigma == pytest.approx(screen[1], rel=1e-9)


def test_a_present_phase_under_pawley_lines_is_said_to_be_undetermined():
    """Si is in the specimen and wholly under the Pawley phase's lines.  It is
    held like an absent one, since the data cannot tell the two apart, and
    ``PHASE_UNCONSTRAINED`` must not read as saying that it is absent."""
    s, ins = _models(a_lab6=TRUE["Si"])
    result = _run(Refinement(s, ins), _overlapped_pattern(),
                  ["instrument.background.c0", "phases.1.cell.a"])
    _save(result, "pawley_over_unseen_rietveld.png")
    assert result.stages[-1].held == ["phases.1.cell.a"]
    (found,) = [d for d in result.diagnostics if d.code == "PHASE_UNCONSTRAINED"]
    assert "the data cannot show whether the phase is present" in found.message


def test_a_pawley_phase_is_not_called_unseen_after_a_rietveld_fit():
    """The trial's own path (WP-2392): both phases fitted from their
    structures, then one refitted by Pawley.  The Rietveld fit's free scale
    stays in θ as a dead column, whose significance read 0σ, so a phase plain
    in the data was held and ``PHASE_UNCONSTRAINED`` advised taking it out."""
    s, ins = _models(a_lab6=4.1580, a_si=5.4295, pawley=False)
    ref = Refinement(s, ins)
    _run(ref, _pattern(), ["phases.*.scale", "phases.*.cell.a", *_PAWLEY_ONLY[1:]])
    structure = ref.structure.model_copy(deep=True)
    structure.phases[0].intensities = "pawley"
    ref.edit(structure=structure)
    ref.run_stage(_pattern(), Stage("w", _PAWLEY_ONLY))
    result = ref.result_
    _save(result, "pawley_after_rietveld.png")
    assert _held_or_unseen(result) == []
    assert result.stages[-1].freed == _PAWLEY_ONLY
    row = result.parameter("phases.0.cell.a")
    assert row.stderr > 0 and abs(row.value - TRUE["LaB6"]) < 4 * row.stderr


def test_a_phase_that_appears_beside_a_pawley_phase_is_released():
    """The reading's other rebuild: Si starts too weak to see, so its cell is
    held at the stage start, and the answer measures it with the cell freed.
    That Jacobian needs the Pawley intensities too."""
    s, ins = _models(a_lab6=4.1580, a_si=5.4305)
    s.phases[1].scale.value = 1e-9
    result = _run(Refinement(s, ins), _pattern(),
                  [*_PAWLEY_ONLY, "phases.1.scale", "phases.1.cell.a"])
    _save(result, "pawley_beside_released_rietveld.png")
    assert result.stages[-1].released == ["phases.1.cell.a"]
    row = result.parameter("phases.1.cell.a")
    assert row.stderr > 0 and abs(row.value - TRUE["Si"]) < 4 * row.stderr
