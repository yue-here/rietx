"""A time-of-flight bank through the engine: table, result, solver, ``fit``.

The rung above :mod:`tests.test_forward_tof`, which proved the forward model
against a scratch least-squares harness.  What is checked here is that the
*engine* owns the fit — ``ParameterTable`` registers and writes back the bank's
calibration, ``run_least_squares`` takes the finite-difference path,
``Refinement.fit`` routes to :func:`~rietx.model.forward_tof.compile_tof_model`
and the :class:`~rietx.schemas.results.RefinementResult` that comes back says
which abscissa it holds.

**Every fixture is synthetic and written here.**  No line of any real
instrument file enters this repository; the bank below is a plausible 90°
detector with round constants, and the pattern is generated from the model it
is then refined against.

The constant-wavelength arm must not move by one bit while any of this lands,
which is what :func:`test_a_constant_wavelength_table_is_unchanged` pins at the
table and the shipped acceptance suites pin at the fit.
"""

from __future__ import annotations

import hashlib
import math

import numpy as np
import pytest

import rietx as rx
from rietx.params.vector import ParameterTable
from rietx.schemas.common import Parameter as P
from rietx.schemas.instrument import (
    BackgroundChebyshev,
    BackgroundPSpline,
    EmissionLine,
    Geometry,
    HumpComponent,
    Instrument,
    ProfileTOF,
    RoughnessSuortti,
    Source,
)
from rietx.schemas.pattern import TOF_NOT_EVALUATED, PatternData
from rietx.schemas.structure import (
    Atom,
    Cell,
    Phase,
    PreferredOrientation,
    StephensStrain,
    Structure,
)

#: ``tof_fit`` is a staged fit about seven tests read, and a module fixture
#: several tests share pins its module (tests/CLAUDE.md § Shared fixtures and xdist groups), or each worker that
#: draws one of them rebuilds the fit under ``--dist loadgroup``.
pytestmark = pytest.mark.xdist_group("tof-refine")

# ----------------------------------------------------------------------
# the synthetic bank
# ----------------------------------------------------------------------
#: The generating cell.  Silicon's, near enough to be recognisable and not
#: taken from any certificate: nothing here is compared against one.
A_GEN = 5.4311946
#: The bank: DIFC 12000 µs/Å at 2θ = 90°, TZERO −5 µs, no DIFA and no DIFB.
DIFC_GEN, TZERO_GEN = 12000.0, -5.0
#: The generating profile — GSAS type 1 (all γ zero): α = 0.45/d, β = 0.055 +
#: 0.003/d⁴, σ² = 300·d².  The same shape ``test_forward_tof`` generates.
PROFILE_GEN = dict(alpha1=0.45, beta0=0.055, beta1=0.003, sig1=300.0)
#: 8000-45000 µs in 5 µs channels — d = 0.67-3.75 Å on this bank.  The step is
#: what makes the pattern well sampled: at 10 µs the median is 3.5 channels
#: across the FWHM and ``PATTERN_UNDERSAMPLED`` fires, which is a true
#: statement about the fixture and a distraction from what it is for.
TOF_LO, TOF_HI, TOF_STEP = 8000.0, 45000.0, 5.0


def silicon(a: float = A_GEN) -> Structure:
    """Si, Fd-3m:2, one atom on 8a — no free coordinate, one Biso."""
    return Structure(phases=[Phase(
        name="Si", space_group="F d -3 m :2",
        cell=Cell(a=P(value=a), b=P(value=a), c=P(value=a),
                  alpha=P(value=90.0), beta=P(value=90.0),
                  gamma=P(value=90.0)),
        scale=P(value=1.0, min=0.0),
        atoms=[Atom(label="Si", species="Si", x=P(value=0.125),
                    y=P(value=0.125), z=P(value=0.125),
                    biso=P(value=0.5, min=0.0, max=5.0))])])


def bank(*, difc: float = DIFC_GEN, tzero: float = TZERO_GEN,
         n_background: int = 4, **profile) -> Instrument:
    """The synthetic 90° bank, with a Chebyshev background."""
    coeffs = dict(PROFILE_GEN)
    coeffs.update(profile)
    ins = rx.Instrument.tof_neutron_bank(
        difc=difc, tzero=tzero, two_theta_bank_deg=90.0,
        profile=ProfileTOF(**{k: P(value=v, unit=None)
                              for k, v in coeffs.items()}))
    ins.background = BackgroundChebyshev(
        coefficients=[P(value=0.0) for _ in range(n_background)])
    return ins


# ----------------------------------------------------------------------
# 1. the parameter table
# ----------------------------------------------------------------------
#: Every path a ``neutron_tof`` table must carry for the forward model to be
#: able to read its own values — spelled here rather than derived, because the
#: point of the assertion is that these are the strings
#: ``CompiledTOFModel.calibration`` and ``.shape_parameters`` index ``values``
#: with.  A rename that kept both sides in step would pass a derived check and
#: fail this one, which is the direction that matters: the paths are a contract
#: with the plans a user writes.
TOF_PATHS = (
    "instrument.source.difc", "instrument.source.difa",
    "instrument.source.tzero", "instrument.source.difb",
    "instrument.source.profile_tof.alpha0",
    "instrument.source.profile_tof.alpha1",
    "instrument.source.profile_tof.beta0",
    "instrument.source.profile_tof.beta1",
    "instrument.source.profile_tof.sig0",
    "instrument.source.profile_tof.sig1",
    "instrument.source.profile_tof.sig2",
    "instrument.source.profile_tof.gam0",
    "instrument.source.profile_tof.gam1",
    "instrument.source.profile_tof.gam2",
)

#: What a time-of-flight forward branch cannot read, and must therefore find
#: **force-fixed** rather than merely unfree (WP-1073).  Caglioti is a
#: polynomial in tan θ, ``zero_shift`` is an offset in degrees and the four
#: aberrations are all shifts in deg 2θ — the flight-time counterparts of all
#: of them live in ``ProfileTOF`` and in the bank calibration.
#:
#: The four **phase** widths were on this list until T-3c and are not any more:
#: a crystallite size and a microstrain broaden a bank's peaks too, so the
#: branch reads all four and they are refinable on both arms
#: (``test_the_sample_widths_are_no_longer_locked_on_a_bank`` below).
TOF_LOCKED = (
    "instrument.geometry.axial_sl", "instrument.geometry.axial_hl",
    "instrument.geometry.capillary_offset_along_beam",
    "instrument.geometry.capillary_offset_across_beam",
)

#: The four the same table must now find **free-able** — T-3c's half of the
#: rule above.  Kept beside ``TOF_LOCKED`` so the two lists cannot drift.
TOF_SAMPLE_WIDTHS = (
    "phases.0.lor_size", "phases.0.lor_strain",
    "phases.0.gauss_size", "phases.0.gauss_strain",
)


def test_a_tof_table_registers_the_bank_calibration_and_profile():
    table = ParameterTable(silicon(), bank())
    paths = {e.path for e in table.entries}
    assert set(TOF_PATHS) <= paths
    # …and none of the constant-wavelength source's rows, which the source does
    # not carry at all: a white beam has no line list.
    assert not [p for p in paths if p.startswith("instrument.source.lines.")]


def test_the_calibration_is_fixed_by_default_but_not_locked():
    """A DIFC is a calibration, so it starts held — and freeing it against a
    *held* certified cell is exactly how a bank is calibrated, so it must not
    be ``locked``.  The same distinction line 0's wavelength draws."""
    table = ParameterTable(silicon(), bank())
    for e in table.entries:
        if e.path in TOF_PATHS:
            assert not e.vary, e.path
            assert not e.locked, e.path
    freed = ParameterTable(silicon(), bank())
    freed.set_vary(["instrument.source.difc"], True)
    assert "instrument.source.difc" in freed.free_paths


def test_what_the_tof_branch_cannot_read_is_force_fixed():
    """The WP-1073 rule.  Merely unfree would let any glob hand the solver a
    dead column — a parameter it moves and the forward model never reads."""
    table = ParameterTable(silicon(), bank())
    by_path = {e.path: e for e in table.entries}
    for path in TOF_LOCKED:
        assert by_path[path].locked, path
        assert not by_path[path].vary, path
    # a glob cannot free them, which is the property `locked` exists for
    table.set_vary(["instrument.geometry.*", "phases.*.lor_*",
                    "phases.*.gauss_*"], True)
    assert not (set(TOF_LOCKED) & set(table.free_paths))
    # and the constant-wavelength rows whose part a bank plays under its own
    # names are not rows at all (#442), so a glob naming them matches nothing
    from rietx.params.vector import BANK_ABSENT_PATHS

    assert not (set(BANK_ABSENT_PATHS) & set(by_path))


def test_a_presets_constant_wavelength_names_are_one_finding_on_a_bank():
    """``mccusker_structural`` names a zero and five widths a bank has under other
    names.  Six findings said so, and five suggested ``sig2``."""
    from rietx.params.vector import BANK_ABSENT_PATHS
    from rietx.refine import _unknown_path_diagnostics
    from rietx.schemas.results import StageResult
    from rietx.strategy.staged import resolve_plan

    ins = bank()
    ref = rx.Refinement(silicon(), ins)
    known = [r.path for r in ref.parameters()]
    plan = resolve_plan("mccusker_structural", "rietveld", ins.geometry.kind)
    records = [StageResult(name=s.name, status="converged", n_iterations=1,
                           cost_initial=1.0, cost_final=1.0,
                           unknown_paths=[g for g in s.turn_on
                                          if "*" not in g and g not in known])
               for s in plan.stages]
    asked = {p for r in records for p in r.unknown_paths}
    assert len(asked) == 6 and asked <= set(BANK_ABSENT_PATHS)
    (found,) = _unknown_path_diagnostics(records, known, ins)
    assert (found.code, found.level) == ("STAGE_PATH_UNKNOWN", "warning")
    assert set(found.where) == asked
    assert "Did you mean" not in found.message
    assert "'zero', 'profile_w', 'profile'" in found.message
    assert "instrument.source.profile_tof.*" in found.message
    # a typing slip beside them keeps its own row and its nearest name
    records[0].unknown_paths.append("instrument.source.tzer0")
    _, slip = _unknown_path_diagnostics(records, known, ins)
    assert slip.where == ["instrument.source.tzer0"] and "tzero'" in slip.message
    with pytest.raises(ValueError, match="constant-wavelength parameter.*profile_tof"):
        ref.set_values({"instrument.profile.w": 0.01})


def test_a_pattern_that_is_no_bank_keeps_the_nearest_name():
    """A joint fit spells pattern 1's zero ``pattern.1.``, so the same miss off a
    bank is a wrong pattern number, and the answer names no bank."""
    from rietx.refine import _path_hint

    xray = ["instrument.zero_shift", "instrument.profile.w"]
    known = [*xray, *(f"pattern.{h}.{p}" for h in (0, 1) for p in xray)]
    asked = "pattern.7.instrument.zero_shift"
    assert "did you mean" in _path_hint(asked, known)
    assert "bank" not in _path_hint(asked, known)
    # pattern 1 a bank: its own missing zero is the bank's, pattern 7's is not
    mixed = [*xray, "pattern.1.instrument.source.tzero"]
    assert "time-of-flight bank" in _path_hint("pattern.1.instrument.zero_shift", mixed)
    assert "bank" not in _path_hint(asked, mixed)
    ref = rx.Refinement(silicon(), rx.Instrument.debye_scherrer(wavelength=1.5406))
    with pytest.raises(ValueError) as said:
        ref.set_values({"pattern.0.instrument.profile.w": 0.01})
    assert "bank" not in str(said.value)


def test_the_sample_widths_are_no_longer_locked_on_a_bank():
    """T-3c: the specimen's size and strain broaden a bank's peaks, so the
    four phase widths are refinable there — the same glob that must not reach
    ``TOF_LOCKED`` must reach these."""
    table = ParameterTable(silicon(), bank())
    by_path = {e.path: e for e in table.entries}
    for path in TOF_SAMPLE_WIDTHS:
        assert not by_path[path].locked, path
    table.set_vary(["phases.*.lor_*", "phases.*.gauss_*"], True)
    assert set(TOF_SAMPLE_WIDTHS) <= set(table.free_paths)


def test_a_declared_free_capillary_offset_is_refused_by_name():
    """The one force-fix that raises instead of holding quietly: a *declared*
    ``vary=True`` is a claim the caller made, and eq (4) is in degrees."""
    ins = bank()
    ins.geometry.capillary_offset_along_beam.vary = True
    with pytest.raises(ValueError, match="neutron_tof bank"):
        ParameterTable(silicon(), ins)


def test_a_tof_table_round_trips_values_and_esds_through_apply_to_models():
    """The half-wired-parameter failure this module's docstring names: a
    constant registered in the collector and forgotten in ``apply_to_models``
    is refined, reported with an esd, and then silently lost at the next
    stage's recompile."""
    structure, instrument = silicon(), bank()
    table = ParameterTable(structure, instrument)
    by_path = {e.path: e for e in table.entries}
    # move every one of the fourteen off its stored value, and give each an esd
    moved = {p: by_path[p].value + 0.25 + 0.5 * i
             for i, p in enumerate(TOF_PATHS)}
    for p, v in moved.items():
        by_path[p].value = v
    esds = {p: 1e-3 * (i + 1) for i, p in enumerate(TOF_PATHS)}

    table.apply_to_models(structure, instrument, esds)

    src = instrument.source
    for p, want in moved.items():
        sub = p[len("instrument.source."):]
        holder = src.profile_tof if sub.startswith("profile_tof.") else src
        param = getattr(holder, sub.rsplit(".", 1)[-1])
        assert param.value == want, p
        assert param.stderr == esds[p], p
    # and the write reaches the *stored* container, not a throwaway: a second
    # table built from the written models sees the new values
    again = {e.path: e.value for e in ParameterTable(structure, instrument).entries}
    for p, want in moved.items():
        assert again[p] == want, p


#: sha256 of every row of four representative constant-wavelength tables —
#: path, value, ``vary``, ``locked``, both bounds and the tie repr —
#: measured on the parent of the time-of-flight forward model (the readers-and-
#: axis cut, which itself changes no constant-wavelength row) and unchanged by
#: it.  289 rows.  Re-measured on ``main`` f529fd78a (2026-11-06), identical:
#: the phase declares ``extinction=0.0`` (an opt-in block since WP-1944) and the
#: hump states ``position`` (required since WP-2013), each at the value the
#: field defaulted to before, so the four tables are the same rows as before.
#: Re-pinned 2026-12-25 (WP-2140), when a path took its atom's label for its
#: place.  With each label put back to its place the hash is the old one,
#: ``14eb70c8…``, so nothing but the spelling moved.
#:
#: A hash rather than a list because the claim is *nothing moved*: a list would
#: have to be regenerated to be read, and regenerating it is exactly the act
#: that would hide the regression.  When it fires, print the two row lists and
#: diff them — the recipe is in this function.  A change on ``main`` that moves
#: a constant-wavelength row (WP-1454 made the P-spline's air term optional,
#: one row fewer here) re-measures it there, on the parent, never on this tree.
CW_TABLE_ROWS = 289
CW_TABLE_HASH = "b30fdfc3e5e8a580f8458e0c45eb92964476820eb73624046617eb93cb2c9395"


def _cw_models():
    """Four constant-wavelength pairs covering every optional block."""
    def p(v):
        return P(value=v)

    cell = Cell(a=p(3.15), b=p(3.15), c=p(4.77),
                alpha=p(90.0), beta=p(90.0), gamma=p(120.0))
    phase = Phase(name="brucite", space_group="P -3 m 1", cell=cell,
                  atoms=[Atom(label="Mg", species="Mg", x=p(0.0), y=p(0.0),
                              z=p(0.0), aniso=rx.AnisoU.isotropic(0.01, cell)),
                         Atom(label="O", species="O", x=p(1 / 3), y=p(2 / 3),
                              z=p(0.22))],
                  preferred_orientation=PreferredOrientation(axis=(0, 0, 1)),
                  microstrain=StephensStrain(), extinction=0.0)
    st = Structure(phases=[phase])
    spline = BackgroundPSpline(breakpoints=[10.0, 20.0, 30.0, 40.0],
                               coefficients=[p(0.0) for _ in range(6)])
    neutron = rx.Instrument.constant_wavelength_neutron(wavelength=1.5401)
    neutron.profile.w.value = 1e-3      # the constructor's start when the hash was taken
    return [
        (st, Instrument(source=Source(lines=[
            EmissionLine(wavelength=1.540598),
            EmissionLine(wavelength=1.544426)]))),
        (st, Instrument(
            source=Source(lines=[EmissionLine(wavelength=1.540598)]),
            geometry=Geometry(kind="bragg_brentano",
                              goniometer_radius_mm=217.5,
                              surface_roughness=RoughnessSuortti()),
            background=spline,
            extra_components=[HumpComponent(position=p(0.0))])),
        (st, Instrument(
            source=Source(lines=[EmissionLine(wavelength=1.540598)]),
            geometry=Geometry(kind="debye_scherrer",
                              goniometer_radius_mm=217.5))),
        (st, neutron),
    ]


def test_a_constant_wavelength_table_is_unchanged():
    h = hashlib.sha256()
    n = 0
    for structure, instrument in _cw_models():
        for e in ParameterTable(structure, instrument).entries:
            n += 1
            h.update(e.path.encode())
            # + 0.0 folds a signed zero: a zero microstrain DOF comes back
            # −0.0 from lstsq on macOS arm64 and +0.0 on Linux x86-64
            h.update(np.float64(e.value + 0.0).tobytes())
            h.update(f"{e.vary}|{e.locked}|{e.lo!r}|{e.hi!r}".encode())
            h.update(repr(e.tie).encode())
    assert (n, h.hexdigest()) == (CW_TABLE_ROWS, CW_TABLE_HASH)


def test_a_constant_wavelength_source_registers_no_tof_row():
    """The other direction: the fourteen paths exist on a bank and nowhere
    else, so a constant-wavelength plan cannot reach one by a glob."""
    for structure, instrument in _cw_models():
        paths = {e.path for e in ParameterTable(structure, instrument).entries}
        assert not (paths & set(TOF_PATHS))


# ----------------------------------------------------------------------
# 2. the result's abscissa
# ----------------------------------------------------------------------
def _bare_result(**kw):
    """A result with no curves — the state that makes ``axis`` three-valued."""
    from rietx.schemas.common import Provenance
    from rietx.schemas.results import RefinementResult, Statistics

    return RefinementResult(
        status="converged", mode="rietveld", parameters=[],
        statistics=Statistics(rwp=0.1, rp=0.08, rexp=0.09, gof=1.1, chi2=1.2,
                              n_points=100, n_free_parameters=3),
        provenance=Provenance(package_version="test", created_utc="now"), **kw)


def test_a_result_says_which_abscissa_it_holds():
    assert _bare_result(two_theta=[1.0, 2.0]).axis == "two_theta"
    assert _bare_result(tof=[1000.0, 1010.0]).axis == "tof"
    assert _bare_result(two_theta=[1.0, 2.0]).axis_unit == "degrees"
    assert _bare_result(tof=[1000.0]).axis_unit == "microseconds (µs)"
    assert np.array_equal(_bare_result(tof=[1000.0, 1010.0]).x(),
                          [1000.0, 1010.0])


def test_a_result_with_no_curve_names_no_axis():
    """The one place this does not mirror ``PatternData``: a pattern must have
    an abscissa and a result need not, so ``None`` is a real answer rather than
    an impossible state.  The alternative — defaulting to ``"two_theta"`` —
    would have every curve-less result assert an axis nobody measured."""
    bare = _bare_result()
    assert bare.axis is None and bare.axis_unit is None
    assert bare.two_theta is None and bare.tof is None
    assert len(bare.x()) == 0


def test_a_result_carrying_both_abscissae_is_refused():
    with pytest.raises(ValueError, match="at most one abscissa"):
        _bare_result(two_theta=[1.0, 2.0], tof=[1000.0, 1010.0])


def test_a_histogram_slice_carries_its_own_axis():
    """``for_pattern`` must swap *both* fields, or a joint fit over banks of
    different kinds hands pattern h the previous one's axis."""
    from rietx.schemas.results import PatternResult, Statistics

    st = Statistics(rwp=0.1, rp=0.08, rexp=0.09, gof=1.1, chi2=1.2,
                    n_points=100, n_free_parameters=3)
    joint = _bare_result(two_theta=[1.0, 2.0])
    joint.patterns = [
        PatternResult(label="cw", statistics=st, two_theta=[1.0, 2.0]),
        PatternResult(label="bank", statistics=st, tof=[1000.0, 1010.0]),
    ]
    cw, tof = joint.for_pattern(0), joint.for_pattern(1)
    assert (cw.axis, cw.two_theta, cw.tof) == ("two_theta", [1.0, 2.0], None)
    assert (tof.axis, tof.two_theta, tof.tof) == ("tof", None,
                                                  [1000.0, 1010.0])
    assert joint.patterns[1].axis == "tof"
    assert joint.patterns[1].axis_unit == "microseconds (µs)"


def test_the_schema_version_moved_with_the_field():
    """A new observable field on the result is a ``SCHEMA_VERSION`` bump, and
    the bump comment in ``schemas/common.py`` lists what a consumer sees.

    The readers-and-axis rung was 0.53, and this cut is the 0.62 → 0.63 bump,
    the release cycle's number (``schemas/common.py``'s rule; 1.13.0 shipped
    0.62, and this is the first change after it): the
    result's abscissa, the intensity basis, the corrections that follow λ
    across a bank, the four sample widths becoming refinable there, and the
    γ-polynomial refusal; and an "Also in 0.63" line for the staged
    Lorentzian window tolerance recorded on ``StageResult``/``NodeAction``,
    and another for WP-2329's ``PawleyValidation.predicted_but_absent_hkl``.
    1.14.0 shipped 0.63, WP-2382's ``BackgroundManual`` is the 0.63 → 0.64
    bump after it, and ``RefinementResult.magnetic_width_rungs`` (#1075)
    rides in the same 0.64.  1.15.0 shipped 0.64, and WP-2420's
    ``Phase.modulation`` is the 0.64 → 0.65 bump after it; WP-2435's
    restraint symmetry codes and #1059's two members of ``IndexCaveat``
    ride in the same 0.65.
    The number is pinned rather than relaxed on purpose: what this asserts is
    that somebody *noticed*, and a test that accepted any version would assert
    nothing."""
    from rietx.schemas.common import SCHEMA_VERSION

    assert SCHEMA_VERSION == "0.65"


def test_a_result_round_trips_through_json_on_either_axis():
    for kw in ({"two_theta": [1.0, 2.0]}, {"tof": [1000.0, 1010.0]}, {}):
        r = _bare_result(**kw)
        back = type(r).model_validate(r.model_dump(mode="json"))
        assert back == r
        assert back.axis == r.axis


def _synthetic_pattern(seed: int = 20260906) -> PatternData:
    """A pattern generated from the model it will be refined against.

    Poisson noise on the compiled curve, so the fit has a known answer and
    χ² ≈ 1 is a real bar rather than a coincidence.
    """
    from rietx.model.forward_tof import compile_tof_model

    grid = np.arange(TOF_LO, TOF_HI + 0.5 * TOF_STEP, TOF_STEP)
    blank = PatternData(intensity_basis="density", tof=grid.tolist(), intensity=[1.0] * len(grid))
    ins = bank()
    ins.background.coefficients[0].value = 40.0
    ins.background.coefficients[1].value = -8.0
    structure = silicon()
    structure.phases[0].scale.value = 12.0
    model = compile_tof_model(structure, ins, blank)
    table = ParameterTable(structure, ins)
    y = np.asarray(model.evaluate(table.decode(table.x0())), dtype=np.float64)
    rng = np.random.default_rng(seed)
    noisy = rng.poisson(np.maximum(y, 0.0)).astype(np.float64)
    return PatternData(intensity_basis="density", tof=grid.tolist(), intensity=noisy.tolist())


# ----------------------------------------------------------------------
# 3. the least-squares driver
# ----------------------------------------------------------------------
def test_both_compiled_models_answer_the_axis_blind_questions():
    """``n_points``, ``grid``, ``x_min``, ``x_max`` and ``axis`` are what the
    seven point counts in ``optimize.least_squares`` and the row layout in
    ``model.rows`` read, so both arms must answer all five — and the 2θ model's
    answers must be exactly the members they replace."""
    from rietx.model.forward import compile_model
    from rietx.model.forward_tof import compile_tof_model
    from tests.test_schemas import make_lab6

    tt = np.linspace(10.0, 90.0, 400)
    cw_data = PatternData(two_theta=tt.tolist(), intensity=[1.0] * len(tt))
    cw = compile_model(make_lab6(),
                       rx.Instrument.debye_scherrer(wavelength=1.5406),
                       cw_data)
    assert cw.axis == "two_theta"
    assert cw.n_points == len(cw.tt)
    assert cw.grid is cw.tt
    assert (cw.x_min, cw.x_max) == (cw.tt_min, cw.tt_max)

    tof = compile_tof_model(silicon(), bank(), _synthetic_pattern())
    assert tof.axis == "tof"
    assert tof.n_points == len(tof.tof)
    assert (tof.x_min, tof.x_max) == (tof.tof_min, tof.tof_max)
    # …and the 2θ accessors still refuse by name rather than being absent
    for name in ("tt", "tt_min", "tt_max"):
        with pytest.raises(ValueError, match="time-of-flight bank"):
            getattr(tof, name)


def test_a_tof_model_takes_the_finite_difference_jacobian():
    """The analytic ladder chains through emission-line planes, a pseudo-Voigt
    basis and FCJ nodes, none of which a bank has, so it is gated off — and the
    proof that it *was* gated off is that ``derivative_bases`` (which raises)
    is never reached while the columns still come out right."""
    from rietx.model.forward_tof import compile_tof_model
    from rietx.optimize.least_squares import _make_jacobian

    structure, instrument = silicon(), bank()
    data = _synthetic_pattern()
    table = ParameterTable(structure, instrument)
    table.set_vary(["phases.0.scale", "phases.0.cell.a",
                    "instrument.source.tzero", "instrument.background.c*"],
                   True)
    model = compile_tof_model(structure, instrument, data,
                              moving_paths=set(table.moving_paths))
    assert model.analytic_jacobian is False
    theta = table.x0()
    jac = _make_jacobian(model, table)(theta)
    assert jac.shape[0] == model.n_points
    assert np.all(np.isfinite(jac))
    # every column moves something: a short column is the WP-1070 failure the
    # gate exists to avoid, and it would show up as an all-zero column here
    assert np.all(np.abs(jac).max(axis=0) > 0.0)


def test_the_width_caps_are_declared_on_a_bank_in_its_own_arithmetic():
    """T-3c's owed item (T-1d): a bank states both tier-1 width caps.

    ``strain_cap``/``size_cap`` bound a width in deg 2θ against a 2θ extent
    and a wavelength, and a bank has neither, so the freeze used to be skipped
    entirely — which was right while these four columns were force-fixed and
    wrong the moment T-3c freed them: a free column with no fence.

    The flight-time arithmetic, both clauses checkable by hand from this
    fixture (DIFC = 12 000 µs/Å over 8000-45 000 µs):

    * **strain** — ΔT = DIFC·ε·d is largest at the longest fitted d, so
      ε ≤ f·(T_max − T_min)/(DIFC·d_max) and the stored coefficient is that
      over π/360;
    * **size** — ``lor_size`` on this arm is K/L in Å⁻¹ and ΔT = DIFC·(K/L)·d²,
      so the cap is the d² backstop f·(T_max − T_min)/(DIFC·d_max²), with
      **no wavelength in it** and, as on a scan since the WP-2002 B8 ruling,
      no size floor.
    """
    from rietx.model.forward_tof import compile_tof_model
    from rietx.optimize.least_squares import _freeze_size_cap, _freeze_strain_cap
    from rietx.params.vector import (
        SIZE_CAP_RANGE_FRACTION,
        STRAIN_CAP_RANGE_FRACTION,
    )

    table = ParameterTable(silicon(), bank())
    model = compile_tof_model(silicon(), bank(), _synthetic_pattern())
    _freeze_strain_cap(model, table)
    _freeze_size_cap(model, table)

    d_max = model.d_range[1]
    expected_strain = (STRAIN_CAP_RANGE_FRACTION
                       * (model.tof_max - model.tof_min)
                       / (DIFC_GEN * d_max) / (math.pi / 360.0))
    assert table._strain_cap == pytest.approx(expected_strain)
    assert table._size_cap == pytest.approx(
        SIZE_CAP_RANGE_FRACTION * (model.tof_max - model.tof_min)
        / (DIFC_GEN * d_max * d_max))
    # the frozen d range and DIFC are what both are read from, and they are a
    # per-stage fact exactly as the windows are
    assert model.difc_stage == DIFC_GEN
    assert model.d_range[0] < 1.0 < model.d_range[1]

    # …and a model that never froze them declares nothing, which is *no claim
    # made* and not a bound that happens to be infinite
    import dataclasses

    blind = dataclasses.replace(model, d_range=None, difc_stage=None)
    blank = ParameterTable(silicon(), bank())
    _freeze_strain_cap(blind, blank)
    _freeze_size_cap(blind, blank)
    assert blank._strain_cap is None and blank._size_cap is None


def test_the_bank_caps_are_generous_and_arm_only_where_reached():
    """The two properties that make a tier-1 cap landable, on this arm.

    A cap is spent only where the value has already gone somewhere the data
    cannot express — a bound is never free, since TRF takes its per-coordinate
    trust-region scale from the distance to it — so a fit inside the range is
    bit-identical to an uncapped build. And the number is generous: this
    bank's strain cap is a Δd/d of 84 %, against the ~10⁻³ a real specimen
    shows.
    """
    from rietx.model.forward_tof import compile_tof_model
    from rietx.optimize.least_squares import _freeze_size_cap, _freeze_strain_cap
    from rietx.params.vector import size_cap_hi, strain_cap_hi

    table = ParameterTable(silicon(), bank())
    model = compile_tof_model(silicon(), bank(), _synthetic_pattern())
    _freeze_strain_cap(model, table)
    _freeze_size_cap(model, table)
    strain_cap_value, size_cap_value = table._strain_cap, table._size_cap
    # generous: as a Δd/d the strain cap is tens of percent, not a per-mille
    assert 0.1 < strain_cap_value * math.pi / 360.0 < 2.0
    # a term well inside it gets no bound at all
    assert strain_cap_hi("lor_strain", 0.01, math.inf,
                         strain_cap_value) == math.inf
    assert size_cap_hi("lor_size", 1e-3, math.inf, size_cap_value) == math.inf
    # one that has reached it is bounded there, and the Gaussian pair take the
    # square of the same width
    assert strain_cap_hi("lor_strain", strain_cap_value, math.inf,
                         strain_cap_value) == strain_cap_value
    assert size_cap_hi("gauss_size", size_cap_value ** 2, math.inf,
                       size_cap_value) == size_cap_value ** 2
    # a finite stored bound is the caller's claim and outranks the cap, which
    # is also the one-line way to switch it off
    assert strain_cap_hi("lor_strain", 1e6, 1e9, strain_cap_value) == 1e9


def test_a_bank_refines_through_run_least_squares():
    """The positive arm at solver level: the cell tied by the table, started
    0.5 % out with TZERO 20 µs off and the scale halved, three rounds with a
    recompile between them — which is what ``Refinement`` does at a stage
    boundary and what re-cuts the frozen windows around the moved peaks."""
    from rietx.model.forward_tof import compile_tof_model
    from rietx.optimize.least_squares import run_least_squares
    from rietx.optimize.statistics import compute_statistics

    data = _synthetic_pattern()
    structure = silicon(a=A_GEN * 1.005)
    structure.phases[0].scale.value = 6.0
    instrument = bank(tzero=TZERO_GEN - 20.0)
    instrument.background.coefficients[0].value = 40.0
    table = ParameterTable(structure, instrument)
    table.set_vary(["phases.0.cell.a", "phases.0.scale",
                    "phases.0.atoms.Si.biso", "instrument.source.tzero",
                    "instrument.source.profile_tof.alpha1",
                    "instrument.source.profile_tof.beta0",
                    "instrument.source.profile_tof.sig1",
                    "instrument.background.c*"], True)
    for _ in range(3):
        table.apply_to_models(structure, instrument)
        model = compile_tof_model(structure, instrument, data,
                                  moving_paths=set(table.moving_paths))
        outcome = run_least_squares(model, table, max_iter=60)
        table.commit(outcome.theta)

    values = table.decode(outcome.theta)
    stats = compute_statistics(model.y_obs, model.evaluate(values),
                               model.sigma, n_free=len(table.free_paths),
                               y_background=model.background(values))
    esds = table.stderr_physical(outcome.theta, outcome.stderr_internal,
                                 outcome.correlation)
    assert outcome.status == "converged"
    # the cell is TIED, which a hand-built values dictionary is not: b and c
    # follow a exactly, and it is the tie that keeps a cubic cell cubic
    assert values["phases.0.cell.b"] == values["phases.0.cell.a"]
    assert values["phases.0.cell.c"] == values["phases.0.cell.a"]
    assert abs(values["phases.0.cell.a"] - A_GEN) < 3.0 * esds["phases.0.cell.a"]
    assert abs(values["instrument.source.tzero"] - TZERO_GEN) < 1.0
    assert stats.chi2 < 1.2


# ----------------------------------------------------------------------
# 4. the whole engine: Refinement.fit
# ----------------------------------------------------------------------
def _tof_plan() -> rx.RefinementPlan:
    """A McCusker-ordered plan in the flight-time arm's own parameters.

    Scale and background first, then the one calibration constant this bank's
    standard would free, then the cell, then the profile, then the one
    structural parameter Si on 8a has.  The cell is freed **through the
    table**, which is what ties b and c to a — the tie a hand-built values
    dictionary does not have, and the bug T-1b's harness carried until its
    synthetic round trip caught it (its ``CUBIC_TIE``).
    """
    return rx.RefinementPlan(stages=[
        rx.Stage("scale_bkg", ["phases.*.scale", "instrument.background.c*"]),
        rx.Stage("calibration", ["instrument.source.tzero"]),
        rx.Stage("cell", ["phases.*.cell.a"]),
        rx.Stage("profile", ["instrument.source.profile_tof.alpha1",
                             "instrument.source.profile_tof.beta0",
                             "instrument.source.profile_tof.sig1"]),
        rx.Stage("displacement", ["phases.*.atoms.*.biso"]),
    ])


@pytest.fixture(scope="module")
def tof_fit():
    """The committed acceptance: a synthetic Si bank refined by the engine.

    Started 0.5 % out on the cell, 20 µs out on TZERO and 2× out on the scale —
    the same displacement T-1b's harness started from, so the two arms are
    comparable.
    """
    data = _synthetic_pattern()
    structure = silicon(a=A_GEN * 1.005)
    structure.phases[0].scale.value = 6.0
    instrument = bank(tzero=TZERO_GEN - 20.0)
    instrument.background.coefficients[0].value = 40.0
    ref = rx.Refinement(structure, instrument, history=False)
    result = ref.fit(data, plan=_tof_plan())
    return ref, result


@pytest.mark.parametrize("solver", ["lm", "trf"])
def test_a_bank_hands_its_callback_a_preview_on_the_flight_time_grid(solver):
    """WP-1949 on a bank: ``EventStream(preview=True)`` runs, and the preview
    names its grid ``tof``, as the bank's result does.  The builder read the
    2θ-only ``model.tt``, so the option stopped every bank fit at its first
    stage with that accessor's refusal."""
    from rietx.history.events import EventStream

    structure = silicon(a=A_GEN * 1.005)
    structure.phases[0].scale.value = 6.0
    instrument = bank(tzero=TZERO_GEN - 20.0)
    instrument.background.coefficients[0].value = 40.0
    seen: list[dict] = []
    ref = rx.Refinement(structure, instrument, history=False, solver=solver)
    result = ref.fit(_synthetic_pattern(), plan=_tof_plan(),
                     events=EventStream(callback=seen.append, preview=True))
    evals = [e for e in seen if e["kind"] == "eval"]
    assert evals and all(("preview" in e) == e["data"]["accepted"]
                         for e in evals)
    last = [e["preview"] for e in evals if "preview" in e][-1]
    assert set(last) == {"tof", "y_calc", "values"}
    np.testing.assert_array_equal(last["tof"], result.tof)
    gap = np.max(np.abs(last["y_calc"] - np.asarray(result.y_calc)))
    assert gap <= 8e-6 * np.max(result.y_calc), gap


def test_a_banks_reader_notes_reach_its_fit():
    """WP-2304 on a bank: what the reader noticed in the file reaches
    ``result.diagnostics``, and a note whose advice the pattern already took
    does not.  Before the bank model carried the notes, every bank fit raised
    ``AttributeError`` building its result.

    Positive arm: an intensity-scale note, which no σ settles, comes through
    once.  Negative arms: a constant-σ note on a pattern fitted with no σ of
    its own is settled, so it stays with the file; so is the reader's
    undeclared-basis note on a bank whose basis was declared afterwards (the
    refusal's own remedy, ``model_copy``, keeps the note), since a fit that
    ran was not refused, and so is the note that σ was derived from a stated
    count per µs, once that σ was set to ``None``.
    """
    from rietx.schemas.common import Diagnostic

    scaled = Diagnostic(level="warning", code="PATTERN_INTENSITY_SCALED",
                        message="intensities read as a rate (test note)",
                        where=["intensity"])
    constant = Diagnostic(level="warning", code="PATTERN_SIGMA_CONSTANT",
                          message="every sigma is one value (test note)",
                          where=["sigma"])
    basis = Diagnostic(level="warning", code="PATTERN_INTENSITY_BASIS_UNKNOWN",
                       message="a fit of it is refused until one is declared "
                               "(test note)",
                       where=["intensity_basis"])
    derived = Diagnostic(level="info", code="PATTERN_SIGMA_FROM_DENSITY",
                         message="σ was set to √max(y·W, 1)/W (test note)",
                         where=["sigma"])
    data = _synthetic_pattern().model_copy(
        update={"diagnostics": [scaled, constant, basis, derived]})
    assert data.sigma is None
    assert data.intensity_basis == "density"
    structure = silicon()
    structure.phases[0].scale.value = 12.0
    instrument = bank()
    instrument.background.coefficients[0].value = 40.0
    instrument.background.coefficients[1].value = -8.0
    plan = rx.RefinementPlan(stages=[
        rx.Stage("scale_bkg", ["phases.*.scale", "instrument.background.c*"])])
    result = rx.Refinement(structure, instrument, history=False).fit(
        data, plan=plan)
    codes = [d.code for d in result.diagnostics]
    assert codes.count("PATTERN_INTENSITY_SCALED") == 1
    assert "PATTERN_SIGMA_CONSTANT" not in codes
    assert "PATTERN_INTENSITY_BASIS_UNKNOWN" not in codes
    assert "PATTERN_SIGMA_FROM_DENSITY" not in codes


def test_the_engine_recovers_the_generating_bank(tof_fit):
    """Positive arm.  The cell is tied by the table, so a cubic phase stays
    cubic; the calibration and the profile come back where they were put."""
    _ref, result = tof_fit
    assert result.status == "converged"
    a = result.parameter("phases.0.cell.a")
    assert abs(a.value - A_GEN) < 3.0 * a.stderr
    assert abs(result.parameter("instrument.source.tzero").value
               - TZERO_GEN) < 1.0
    for name, want in PROFILE_GEN.items():
        path = f"instrument.source.profile_tof.{name}"
        row = next((p for p in result.parameters if p.path == path), None)
        if row is None or row.stderr is None:
            continue
        assert abs(row.value - want) < 5.0 * row.stderr, path
    assert result.statistics.chi2 < 1.2
    # Bérar-Lelann is already in the quoted esd (Statistics.esd_inflation says
    # by how much) — this asserts the fit reported one at all, since the "3
    # esd" bar above is meaningless without it
    assert result.statistics.esd_inflation > 1.0


def test_the_result_knows_its_axis(tof_fit):
    _ref, result = tof_fit
    assert result.axis == "tof"
    assert result.two_theta is None
    assert result.tof is not None
    assert result.axis_unit == "microseconds (µs)"
    assert np.array_equal(result.x(), np.asarray(result.tof))


def test_no_microsecond_reaches_a_member_called_two_theta(tof_fit):
    """Negative control D(iii), and the one this whole rung exists for.

    ``_build_result`` is the only writer of the field on a single-pattern
    fit, and it writes the pair.  The magnitudes make the assertion sharp: a
    flight time here is in the tens of thousands, which is not a 2θ any
    diffractometer measures, so a leak would be visible rather than plausible.
    """
    _ref, result = tof_fit
    assert max(result.tof) > 1000.0
    assert result.two_theta is None
    for hist in result.patterns:
        assert hist.two_theta is None
    # the ticks travel on the same axis as the curve beside them
    for positions in result.ticks.values():
        assert positions and min(positions) > 1000.0


def test_summary_renders_and_says_what_did_not_run(tof_fit):
    """Survivability, and the shape of it: a 2θ-only check whose subject a
    bank has reports that it did not run rather than returning an empty list
    that reads as a pass; one whose subject a bank's model lacks (the eq (4)
    capillary offsets) is silent, as on a flat plate (#1548 round 5, item 1).
    """
    ref, result = tof_fit
    text = ref.summary()
    assert "converged" in text
    assert TOF_NOT_EVALUATED in text
    codes = {d.code for d in result.diagnostics}
    # #1548 round 5, item 1: eq (4) is an aberration a bank's model does not
    # have, so the bank is silent about it, as a flat plate is; a line that
    # read the same on every bank fit would tell a reader nothing.
    assert "CAPILLARY_OFFSET_UNAVAILABLE" not in codes


def test_a_banks_summary_names_its_regions_and_the_montage_draws_them(
        bank_missing_a_phase, tmp_path, monkeypatch):
    """#1978: a bank's regions and residual peaks reach the two places a
    scan's do, in µs: ``summary()``'s region lines and ``plot_for_vlm``.

    While Layer 0 abstained on a bank, the summary listed no region and its
    visual-check line named the overview alone (#1548 round 5, follow-up 2).
    With the census in ``tof_regions``, both read an empty ``regions`` and
    would say nothing of a misfit the report holds.  The montage is read off
    its artists: one shaded span per region drawn, one mark per
    residual peak above the calculated curve, and each zoom panel titled in µs.
    """
    from matplotlib.figure import Figure

    from rietx.viz.plots import plot_for_vlm

    ref, result, t_strongest, _fwhm = bank_missing_a_phase
    report = ref.report()
    worst = report.tof_regions[0]
    text = ref.summary()
    assert (f"region {worst.tof_lo:.0f}-{worst.tof_hi:.0f} µs: "
            f"{worst.chi2_share:.0%} of χ²") in text
    assert text.count("    region ") == min(3, len(report.tof_regions))
    assert "to draw these regions" in text

    drawn = []
    save = Figure.savefig
    monkeypatch.setattr(Figure, "savefig",
                        lambda self, *a, **kw: (drawn.append(self),
                                                save(self, *a, **kw))[1])
    plot_for_vlm(result, report, path=str(tmp_path / "bank.png"))
    overview, _residual, *zooms = drawn[0].axes
    n = min(4, len(report.tof_regions))
    assert len(zooms) == n
    assert len(overview.patches) == n
    assert f"{worst.tof_lo:.0f}-{worst.tof_hi:.0f} \u03bcs" in zooms[0].get_title()
    marks = [ln.get_xdata()[0] for ln in overview.lines
             if len(ln.get_xdata()) == 2 and len(set(ln.get_xdata())) == 1]
    obs = [p.tof for p in report.tof_residual_peaks if p.height_over_sigma > 0]
    assert obs and sorted(marks) == sorted(obs)


def test_a_bank_refuses_a_scalar_mu_r_when_it_is_built():
    """#1548 round 5, follow-up 1: ``tof_neutron_bank(mu_r=...)`` built a bank
    that every fit then refused (``compile_tof_model``).  It now raises at the
    call, naming the argument and the fix.  Positive arms: no ``mu_r``, an
    explicit ``None`` or ``0.0`` (the value the fit's own check lets through)
    and a declared capillary radius all still build."""
    with pytest.raises(ValueError, match=r"mu_r=0\.5.*capillary_radius_mm"):
        rx.Instrument.tof_neutron_bank(difc=12000.0, two_theta_bank_deg=90.0,
                                       mu_r=0.5)
    for kwargs in ({}, {"mu_r": None}, {"mu_r": 0.0},
                   {"capillary_radius_mm": 3.0}):
        built = rx.Instrument.tof_neutron_bank(
            difc=12000.0, two_theta_bank_deg=90.0, **kwargs)
        assert built.source.kind == "neutron_tof"


def test_the_layer_clause_joins_a_summary_that_ends_a_sentence(tof_fit,
                                                              monkeypatch):
    """#1548 round 5, item 3: a summary already ending in a full stop (a
    density bank with a correlated pair, whose summary then closed on a
    sentence) printed "independent.; Layer 1".  It now gets a sentence."""
    ref, _ = tof_fit
    # a bank has a census, and it ends a sentence (#1978)
    text = ref.report().summary
    assert ".;" not in text
    assert text.endswith(". Layer 1 and Layer 2 are " + TOF_NOT_EVALUATED + ".")
    # positive arm: with a Layer 0 summary that ends mid-sentence, the clause
    # still joins with "; ", so the test cannot pass by always opening a
    # sentence.  Layer 0's own summary ends on the background line, which a
    # bank prints on every fit (#1059), so the arm strips its stop.
    import rietx.report.layer0 as layer0_module

    clause = layer0_module.background_clause
    monkeypatch.setattr(layer0_module, "background_clause",
                        lambda bg: clause(bg).rstrip("."))
    assert ref.report().summary.endswith(
        "; Layer 1 and Layer 2 are " + TOF_NOT_EVALUATED)


def test_the_report_abstains_rather_than_attributing_degrees(tof_fit):
    """Negative control D(iv): Layer 1's position templates are not applied.

    Asserted on the *diagnostic text*, not on a ``KeyError``.  The bank's
    ``geometry_kind`` is a key ``POSITION_TEMPLATES`` does not have, precisely so
    that a wrong route is loud — but a report that reached that raise would be
    a crash, and what a caller must get is a rendered report that says the
    layer did not run.
    """
    from rietx.report.layer0 import TOF_LAYER1_ABSTENTION
    from rietx.report.layer1 import POSITION_TEMPLATES

    ref, result = tof_fit
    report = ref.report()
    # the fields named in degrees stay empty on a bank; Layer 0's rows are
    # in µs (#1978), and on this one-phase fit every residual peak lies
    # within a width or two of the one phase's reflections
    assert report.regions == []
    assert report.residual_peaks == []
    assert report.tof_regions
    assert all(abs(p.reflection_offset_fwhm) < 2.0 for p in report.tof_residual_peaks)
    assert report.abstained_reason == TOF_LAYER1_ABSTENTION
    assert report.attribution == []
    assert report.suggested_actions == []
    assert not report.layer1_available
    assert report.abstained_reason is not None
    assert TOF_NOT_EVALUATED in report.summary
    # the axis-free half still speaks
    assert report.rwp == result.statistics.rwp
    assert report.background is not None
    # …and the key really is absent, so the control cannot go inert by a rename
    assert ref._model.geometry_kind not in POSITION_TEMPLATES
    assert set(POSITION_TEMPLATES) == {"bragg_brentano", "debye_scherrer",
                                       "flat_plate_transmission", "unstated"}


#: The minor phase of #1978's acceptance: rock salt, whose strongest line on
#: this bank (200, d ≈ 2.82 Å) lies where silicon has none, since Si 200 is
#: forbidden.  A textbook cell, not compared against any certificate.
A_HALITE = 5.6402


def _halite() -> Phase:
    """NaCl, Fm-3m, Na on 4a and Cl on 4b: no free coordinate."""
    return Phase(
        name="NaCl", space_group="F m -3 m",
        cell=Cell(a=P(value=A_HALITE), b=P(value=A_HALITE),
                  c=P(value=A_HALITE), alpha=P(value=90.0),
                  beta=P(value=90.0), gamma=P(value=90.0)),
        scale=P(value=1.0, min=0.0),
        atoms=[Atom(label="Na", species="Na", x=P(value=0.0), y=P(value=0.0),
                    z=P(value=0.0), biso=P(value=1.0, min=0.0)),
               Atom(label="Cl", species="Cl", x=P(value=0.5), y=P(value=0.5),
                    z=P(value=0.5), biso=P(value=1.0, min=0.0))])


@pytest.fixture(scope="module")
def bank_missing_a_phase():
    """A two-phase synthetic bank (Si, with NaCl at about a tenth of its
    strongest line's height) fitted with Si alone, so every NaCl line is left
    out of the model.  Generated and fitted as ``tof_fit`` is.  One phase is
    fitted because a two-phase bank fit raises while its result is built
    (#2073, open); the minor phase is left out of the model either way.

    Returns the refinement, its result, and the flight time and drawn FWHM of
    the NaCl line the generating curve draws tallest.
    """
    from rietx.model.forward_tof import compile_tof_model

    grid = np.arange(TOF_LO, TOF_HI + 0.5 * TOF_STEP, TOF_STEP)
    blank = PatternData(intensity_basis="density", tof=grid.tolist(),
                        intensity=[1.0] * len(grid))
    ins = bank()
    ins.background.coefficients[0].value = 40.0
    ins.background.coefficients[1].value = -8.0
    structure = silicon()
    structure.phases[0].scale.value = 12.0
    structure.phases.append(_halite())
    model = compile_tof_model(structure, ins, blank)
    table = ParameterTable(structure, ins)
    values = table.decode(table.x0())
    y = np.asarray(model.evaluate(values), dtype=np.float64)
    minor = np.asarray(model.phase_component(1, values), dtype=np.float64)
    t_strongest = float(grid[np.argmax(minor)])
    d = ins.source.d_from_tof(np.asarray([t_strongest]))
    fwhm = float(np.ravel(model.peak_fwhm(*model.shape_parameters(
        d, values, 1)))[0])
    rng = np.random.default_rng(20260906)
    data = PatternData(intensity_basis="density", tof=grid.tolist(),
                       intensity=rng.poisson(np.maximum(y, 0.0))
                       .astype(np.float64).tolist())

    fitted = silicon(a=A_GEN * 1.005)
    fitted.phases[0].scale.value = 6.0
    instrument = bank(tzero=TZERO_GEN - 20.0)
    instrument.background.coefficients[0].value = 40.0
    ref = rx.Refinement(fitted, instrument, history=False)
    result = ref.fit(data, plan=_tof_plan())
    return ref, result, t_strongest, fwhm


def test_a_bank_lists_the_line_of_a_phase_left_out_at_its_flight_time(
        bank_missing_a_phase):
    """#1978's acceptance (ruled 2026-12-04): a two-phase synthetic bank whose
    minor phase's strongest line is left out of the model lists a residual peak
    at its flight time.

    Layer 0 used to abstain on every bank, so this report had no census at
    all.  The row is in ``tof_residual_peaks``, in µs, with its distance from
    the nearest drawn reflection in that reflection's widths; the degree-named
    fields stay empty.
    """
    from rietx.report.layer0 import TOF_LAYER1_ABSTENTION
    from rietx.report.schemas import FitReport

    ref, result, t_strongest, fwhm = bank_missing_a_phase
    report = ref.report()
    peaks = report.tof_residual_peaks
    obs = [p for p in peaks if p.height_over_sigma > 0]
    tallest = max(obs, key=lambda p: p.height_over_sigma)
    # the tallest peak is the minor phase's strongest line, at
    # its flight time to within the line's own width
    assert abs(tallest.tof - t_strongest) < fwhm
    assert tallest.height_over_sigma > 20.0
    # it stands well off the reflection the row names
    assert tallest.phase in result.ticks and tallest.hkl
    assert abs(tallest.reflection_offset_fwhm) > 1.0
    assert (tallest.reflection_offset_fwhm > 0) == (tallest.tof > tallest.reflection_tof)
    assert tallest.flank is not None and tallest.flank.peak_two_theta is None

    # the region that carries the most χ² holds it, in µs
    worst = report.tof_regions[0]
    assert worst.tof_lo <= tallest.tof <= worst.tof_hi
    assert report.n_regions_total >= len(report.tof_regions)
    # nothing in µs reaches a field named for degrees
    assert report.regions == [] and report.residual_peaks == []
    assert f"{len(peaks)} residual peak(s): {len(obs)} above" in report.summary
    assert report.abstained_reason == TOF_LAYER1_ABSTENTION
    # the stage projection counts the bank's rows
    assert report.for_stage("final").n_positive_residual_peaks == len(obs)
    # additive fields: the report round-trips, and one written before them
    # still validates
    assert FitReport.model_validate_json(report.model_dump_json()) == report
    old = report.model_dump(mode="json")
    for key in ("tof_regions", "tof_residual_peaks"):
        old.pop(key)
    assert FitReport.model_validate(old).tof_residual_peaks == []


def test_a_banks_regions_stop_at_an_excluded_range(bank_missing_a_phase):
    """A region is cut 20 channels apart, and the channels an excluded range
    leaves out count.  The fitted grid closes over the range, so counted by
    index its two sides were neighbours and one region ran from NaCl 220 to
    NaCl 200 across 9.8 ms that nobody fitted.

    The positive arm is the pair of regions, one on each side; the arithmetic
    is checked on a whole grid too, linear and at constant Δt/t, where the
    numbering is the index.
    """
    from rietx.report.layer0 import _channel_numbers

    _ref, full, _t, _w = bank_missing_a_phase
    lo, hi = 23970.0, 33800.0
    tof = np.asarray(full.x())
    ref = rx.Refinement(silicon(), bank(), history=False)
    ref.fit(PatternData(intensity_basis="density", tof=tof.tolist(),
                        intensity=list(full.y_obs),
                        excluded_regions=[(lo, hi)]), plan=_tof_plan())
    x = ref.result_.x()
    assert np.diff(x).max() > hi - lo                 # the range is left out
    regions = ref.report().tof_regions
    assert not [r for r in regions if r.tof_lo < lo and r.tof_hi > hi]
    assert [r for r in regions if r.tof_lo < 23935.0 < r.tof_hi]
    assert [r for r in regions if r.tof_lo < 33840.0 < r.tof_hi]
    # ends stay on the side they started from
    assert all(r.tof_hi < hi for r in regions if r.tof_lo < lo)

    for grid in (tof, 8000.0 * 1.0004 ** np.arange(4000)):
        np.testing.assert_array_equal(_channel_numbers(grid),
                                      np.arange(len(grid)))
    holed = np.concatenate([tof[:100], tof[150:]])
    assert _channel_numbers(holed)[100] == 150
    # lines inside the range do not chain its two sides: a large cell has one
    # every few channels.  Generated without the range, so only this can fail
    model = _DrawnComb(np.arange(23000.0, 34800.0, 50.0), 30.0)
    from rietx.report.layer0 import _layer0_tof
    dense = _layer0_tof(ref.result_, model, {}, top_n=15, min_peak_sigma=5.0)
    assert not [r for r in dense.tof_regions if r.tof_lo < lo and r.tof_hi > hi]
    # flight times written to a whole µs: steps of 1 and 2 with nothing left out
    whole = np.rint(8000.0 + 1.6 * np.arange(500))
    assert set(np.diff(whole)) == {1.0, 2.0}
    np.testing.assert_array_equal(_channel_numbers(whole), np.arange(500))


class _DrawnComb:
    """A bank model reduced to what the census reads: lines at given flight
    times, each symmetric with one FWHM (µs)."""

    phases = (None,)

    def __init__(self, pos, fwhm):
        self.pos, self.fwhm = np.asarray(pos), fwhm

    def phase_peaks(self, _ip, _values):
        one = np.ones_like(self.pos)
        return [(self.pos, one, one, one * self.fwhm, 0.0 * one, one)]

    def peak_fwhm(self, _alpha, _beta, sigma, _gamma):
        return sigma

    def profile_at(self, dt, _alpha, _beta, sigma, _gamma):
        return np.exp(-4.0 * np.log(2.0) * (dt / sigma) ** 2)


def _bank_curve(structure, instrument, grid) -> np.ndarray:
    """The curve a bank model draws on ``grid``, noise-free."""
    from rietx.model.forward_tof import compile_tof_model

    blank = PatternData(intensity_basis="density", tof=grid.tolist(),
                        intensity=[1.0] * len(grid))
    table = ParameterTable(structure, instrument)
    return np.asarray(compile_tof_model(structure, instrument, blank).evaluate(
        table.decode(table.x0())), dtype=np.float64)


@pytest.mark.parametrize("step", [2.0, 60.0])
def test_a_residual_on_top_of_a_drawn_line_lies_on_it(step):
    """A bank's peak is highest after its reflection's flight time, by a good
    part of its width where one exponential is slow, and a residual peak is
    placed only to its channel.  Counted from the flight time, the top of a line
    drawn in place and too weak would read as a peak beside it.

    The scale is held 20 % low, so every residual peak sits on a drawn line,
    on a fine grid and on a coarse one, and its distance is within the channel
    it was placed to.
    """
    from rietx.report.layer0 import _drawn_lines

    def models(scale=12.0):
        ins = bank()
        ins.background.coefficients[0].value = 40.0
        s = silicon()
        s.phases[0].scale.value = scale
        # one slow rise and a fast fall: the maximum leaves the flight time
        ins.source.profile_tof.alpha1.value *= 4.0
        ins.source.profile_tof.beta0.value *= 0.25
        return s, ins

    grid = np.arange(12000.0, 40000.0, step)
    y = _bank_curve(*models(), grid)
    low, ins = models(scale=9.6)
    ref = rx.Refinement(low, ins, history=False)
    ref.fit(PatternData(intensity_basis="density", tof=grid.tolist(),
                        intensity=y.tolist()),
            plan=rx.RefinementPlan(stages=[
                rx.Stage("background", ["instrument.background.c0"])]))
    model, values = ref._model, ref._answer["values"]
    pos, apex, fwhm = _drawn_lines(model, values)
    # the control: the apex is off the flight time by a fifth of a width
    assert np.max(np.abs(apex - pos) / fwhm) > 0.2

    x = ref.result_.x()
    rows = [p for p in ref.report().tof_residual_peaks if p.height_over_sigma > 0]
    assert rows
    for p in rows:
        k = int(np.argmin(np.abs(apex - p.reflection_tof)))
        assert p.reflection_tof == apex[k]
        off = p.tof - p.reflection_tof
        assert p.reflection_offset_fwhm == pytest.approx(off / fwhm[k])
    # each line's top leaves a row on it, to the channel it was placed to
    on = [p for p in rows if abs(p.tof - p.reflection_tof) <= 0.5 * step + 1.0]
    assert len(on) >= 0.8 * len(rows), [(p.tof, p.reflection_tof) for p in rows]
    # and the regions are built on the same tops: on the flight times, one
    # ended before the top of its own line on the fine grid
    regions = ref.report(top_n=999).tof_regions
    assert all(any(r.tof_lo <= t <= r.tof_hi for r in regions)
               for t in apex if x[0] < t < x[-1])


def test_a_banks_regions_are_cut_by_the_named_channel_gap(tof_fit):
    """Two lines ``TOF_REGION_GAP_CHANNELS`` apart share a region, one channel
    more makes two, and a region reaches half the gap past its outer lines.
    No residual peak enters (``min_peak_sigma``), so the lines alone cut."""
    from rietx.report.layer0 import TOF_REGION_GAP_CHANNELS, _layer0_tof

    _ref, result = tof_fit
    x = np.asarray(result.x())
    i, gap = 500, int(TOF_REGION_GAP_CHANNELS)
    for apart, want in ((gap, [(i - gap // 2, i + gap + gap // 2)]),
                        (gap + 1, [(i - gap // 2, i + gap // 2),
                                   (i + gap + 1 - gap // 2,
                                    i + gap + 1 + gap // 2)])):
        report = _layer0_tof(result, _DrawnComb(x[[i, i + apart]], 5.0), {},
                             top_n=15, min_peak_sigma=1e9)
        got = sorted((r.tof_lo, r.tof_hi) for r in report.tof_regions)
        np.testing.assert_allclose(got, [(x[a], x[b]) for a, b in want])


def test_a_banks_region_reaches_two_widths_each_side_of_a_line(tof_fit):
    """Ruled by Mike on PR #2253 (2026-12-23): a region covers at least
    ``TOF_REGION_REACH_FWHM`` drawn widths each side of its lines, and the
    channel count where that is further.  Two whose reaches meet are one."""
    from rietx.report.layer0 import (
        TOF_REGION_GAP_CHANNELS,
        TOF_REGION_REACH_FWHM,
        _layer0_tof,
    )

    _ref, result = tof_fit
    x = np.asarray(result.x())
    step, t = x[1] - x[0], x[500]
    half = TOF_REGION_GAP_CHANNELS / 2 * step

    def regions(at, fwhm):
        report = _layer0_tof(result, _DrawnComb(at, fwhm), {}, top_n=15,
                             min_peak_sigma=1e9)
        return sorted((r.tof_lo, r.tof_hi) for r in report.tof_regions)

    narrow, wide = 0.4 * half, 3.0 * half
    np.testing.assert_allclose(regions([t], narrow), [(t - half, t + half)])
    reach = TOF_REGION_REACH_FWHM * wide
    np.testing.assert_allclose(regions([t], wide), [(t - reach, t + reach)])
    # further apart than the channel count joins, and one region or two by width
    apart = 1.9 * reach
    assert apart > 2 * half
    np.testing.assert_allclose(regions([t, t + apart], wide),
                               [(t - reach, t + apart + reach)])
    assert len(regions([t, t + apart], narrow)) == 2
    assert len(regions([t, t + 2.1 * reach], wide)) == 2
    # and a region stops at the pattern's ends
    first = regions([x[3]], wide)
    np.testing.assert_allclose(first, [(x[0], x[3] + reach)])


def test_a_foreign_lines_flanks_lie_in_its_region(bank_missing_a_phase):
    """On this grid 20 channels are narrower than a line, so the flanks of the
    left-out NaCl lines lay outside every region (χ²_red 12 there) and the
    summary's line gave that number.  A residual peak now takes the width of the line nearest
    it."""
    ref, _result, t_strongest, fwhm = bank_missing_a_phase
    report = ref.report(top_n=999)
    assert report.background.off_region_chi2_reduced < 1.5
    assert ("Outside the regions χ²_red="
            f"{report.background.off_region_chi2_reduced:.1f} over") in report.summary
    held = [r for r in report.tof_regions if r.tof_lo <= t_strongest <= r.tof_hi]
    assert len(held) == 1 and held[0].chi2_share > 0.1
    # the nearest line is another d-spacing's, so its width is near, not equal
    assert held[0].tof_lo < t_strongest - 1.5 * fwhm
    assert held[0].tof_hi > t_strongest + 1.5 * fwhm


def test_a_banks_misfit_outside_its_regions_names_the_tails_too(tof_fit):
    """What lies outside a bank's regions can be a strong line's tail, so the
    summary names that beside the background and keeps the numbers."""
    from rietx.report.layer0 import build_layer0

    ref, result = tof_fit
    x = result.x()
    waved = result.model_copy(update={
        "y_obs": (np.asarray(result.y_obs)
                  + 2.0 * result.sig() * np.sin((x - x[0]) / 2000.0)).tolist()})
    report = build_layer0(waved, model=ref._model, values=ref._answer["values"])
    assert report.background.off_region_chi2_reduced > 1.5
    assert "Between the peak regions" not in report.summary
    bg = report.background
    assert (f"Outside the regions χ²_red={bg.off_region_chi2_reduced:.1f} over "
            f"{bg.off_region_points} channels, Durbin-Watson "
            f"d={bg.off_region_durbin_watson:.2f} where 2 is") in report.summary
    assert ("a region reaches 2 line widths past a line, or 10 channels where "
            "that is further, so a misfit there can be the tails of strong lines, "
            "the background, or both") in report.summary


def test_a_bank_report_built_from_the_result_alone_lists_its_peaks(
        bank_missing_a_phase, tmp_path, monkeypatch):
    """#2584: the difference curve is on the result, so ``build_report(result)``
    lists the peaks ``Refinement.report()`` does.  It used to leave the list
    empty, and ``summary()`` and ``plot_for_vlm(result)`` printed that as no
    peak at all.  A line's drawn top is not on the result: the regions cut
    around the tops stay empty, the distances ``None``, and the reason names the
    call that fills them."""
    from matplotlib.figure import Figure

    from rietx.report import build_report
    from rietx.report.layer0 import TOF_LAYER0_ABSTENTION
    from rietx.viz.plots import plot_for_vlm

    ref, result, _t, _w = bank_missing_a_phase
    report, full = build_report(result), ref.report()
    peaks = report.tof_residual_peaks
    assert peaks and ([(p.tof, p.height_over_sigma, p.flank) for p in peaks]
                      == [(p.tof, p.height_over_sigma, p.flank)
                          for p in full.tof_residual_peaks])
    # the reflection nearest in flight time is the one nearest by its top on
    # all but a few rows midway between two
    named = [(p.phase, p.hkl) == (q.phase, q.hkl)
             for p, q in zip(peaks, full.tof_residual_peaks, strict=True)]
    assert sum(named) >= 0.9 * len(named)
    assert all(p.reflection_tof is None and p.reflection_offset_fwhm is None
               for p in peaks)
    assert report.tof_regions == []
    assert report.abstained_reason == TOF_LAYER0_ABSTENTION
    assert "Refinement.report()" in report.abstained_reason
    # the name goes by flight time, and the report says so (Mike, #2584)
    assert "nearest in flight time" in report.abstained_reason
    assert "Refinement.report() cuts them" in report.summary
    assert TOF_NOT_EVALUATED not in report.summary

    above = [p.tof for p in peaks if p.height_over_sigma > 0]
    line = f"residual peaks above the calculated curve: {len(above)}"
    for rep in (report, full):
        assert line in ref.summary(deliverable="phase_id", report=rep)

    drawn = []
    save = Figure.savefig
    monkeypatch.setattr(Figure, "savefig",
                        lambda self, *a, **kw: (drawn.append(self),
                                                save(self, *a, **kw))[1])
    plot_for_vlm(result, path=str(tmp_path / "bank.png"))
    overview = drawn[0].axes[0]
    marks = [ln.get_xdata()[0] for ln in overview.lines
             if len(ln.get_xdata()) == 2 and len(set(ln.get_xdata())) == 1]
    assert sorted(marks) == sorted(above)
    assert "marks below" in overview.get_title().replace("\n", " ")
    # no region is cut, so none is drawn or promised
    assert not overview.patches and "shaded" not in overview.get_title()


def test_noise_on_a_banks_hump_is_no_peak(tof_fit):
    """A bank's list asks a peak to stand clear on both its sides, as a scan's
    does (#2584): height alone lists every noise maximum of a broad misfit."""
    from rietx.report import _resid_norm
    from rietx.report.layer0 import residual_peak_indices

    ref, result = tof_fit
    x, sigma = result.x(), result.sig()
    noise = np.random.default_rng(2584).normal(size=x.size)
    hump = 9.0 * np.exp(-((x - x.mean()) / 8000.0) ** 2)
    humped = result.model_copy(update={
        "y_obs": (np.asarray(result.y_calc) + sigma * (hump + noise)).tolist()})
    height = residual_peak_indices(_resid_norm(humped), min_peak_sigma=5.0)
    peaks = rx.build_report(humped).tof_residual_peaks
    assert len(height) > 100 and len(peaks) < len(height) / 10, (len(height), len(peaks))


def test_a_banks_region_with_no_counts_has_no_local_rwp(bank_missing_a_phase):
    """WP-2004: the scan's rule on a bank (``tests/test_flank_lobes.py``)."""
    from rietx.report.layer0 import build_layer0

    ref, result, _t, _w = bank_missing_a_phase
    x = result.x()
    dead = x > 30000.0
    gap = result.model_copy(update={
        "y_obs": np.where(dead, 0.0, np.asarray(result.y_obs)).tolist()})
    regions = build_layer0(gap, model=ref._model, values=ref._answer["values"],
                           top_n=999).tof_regions
    empty = [r for r in regions if r.tof_lo > 30000.0]
    assert empty and all(r.local_rwp is None for r in empty)
    rest = [r for r in regions if r.tof_hi <= 30000.0]
    assert rest and all(r.local_rwp > 0.0 for r in rest)


def test_the_result_plots_on_its_own_axis(tof_fit):
    _ref, result = tof_fit
    fig = result.plot(x_axis="tof")
    ax = fig.get_axes()[0]
    assert "flight" in ax.get_xlabel()
    # and the three constant-wavelength coordinates are refused by name
    for x_axis in ("two_theta", "q", "d"):
        with pytest.raises(ValueError, match="flight time in microseconds"):
            result.plot(x_axis=x_axis, wavelength=1.5)


#: What a bank says to a window in degrees (ruled 2026-12-12, #2174): the
#: keyword is refused, and the message names the two that fit, with the bank's
#: own first and last channel, so the next call can be written without a rerun.
_DEGREES_ON_A_BANK = (
    "two_theta_limits is a window in degrees 2θ, and this pattern is a "
    "time-of-flight bank, whose channels are flight times. Pass "
    "tof_limits=(low, high) in µs, which run from 8000 to 45000 here")


@pytest.mark.parametrize("verb", ["fit", "run_stage", "suggest"])
@pytest.mark.parametrize("limits", [(20.0, 120.0), (20000.0, 30000.0)])
def test_a_2theta_window_on_a_bank_is_refused_and_the_fix_named(verb, limits):
    """The numbers do not matter, only the keyword: a window that used to pass,
    in µs, is refused too, and before any work."""
    data = _synthetic_pattern()
    ref = rx.Refinement(silicon(), bank(), history=True)
    stage = rx.Stage("s", ["phases.*.scale", "instrument.background.c*"])
    call = {"fit": lambda **kw: ref.fit(data, plan=rx.RefinementPlan(stages=[stage]), **kw),
            "run_stage": lambda **kw: ref.run_stage(data, stage, **kw),
            "suggest": lambda **kw: ref.suggest(data, **kw)}[verb]
    with pytest.raises(ValueError) as caught:
        call(two_theta_limits=limits)
    assert str(caught.value) == (f"Refinement.{verb}(): {_DEGREES_ON_A_BANK}, "
                                 "or d_limits=(low, high) in Å.")
    assert ref.history is None and ref.result_ is None


@pytest.mark.parametrize("limits, excluded", [
    ((20000.0, 20020.0), []),              # five channels
    ((20001.0, 20004.0), []),              # between two channels: none
    ((20000.0, 20200.0), [(20010.0, 20190.0)]),  # an exclusion cuts it
])
def test_a_window_inside_the_bank_with_too_few_channels_needs_only_more(
        limits, excluded):
    """A window in µs inside the bank is in the right unit, so its refusal does
    not say to write one: what it needs is more channels (#2175's review)."""
    data = _synthetic_pattern()
    data.excluded_regions = excluded
    ref = rx.Refinement(silicon(), bank(), history=False)
    stage = rx.Stage("s", ["phases.*.scale", "instrument.background.c*"])
    with pytest.raises(ValueError) as caught:
        ref.run_stage(data, stage, tof_limits=limits)
    assert str(caught.value) == "fewer than 10 points remain in the fit range"


def test_a_banks_plot_takes_its_window_in_microseconds(tof_fit):
    _ref, result = tof_fit
    with pytest.raises(ValueError) as caught:
        result.plot(two_theta_limits=(20.0, 120.0))
    # a figure takes no window in Å, so none is offered
    assert str(caught.value) == f"plot_result(): {_DEGREES_ON_A_BANK}."
    with pytest.raises(ValueError, match="contains no points"):
        result.plot(tof_limits=(20001.0, 20004.0))
    with pytest.raises(ValueError, match="is inverted"):
        result.plot(tof_limits=(46000.0, 7000.0))
    ax = result.plot(tof_limits=(20000.0, 30000.0)).get_axes()[0]
    assert ax.get_xlim() == pytest.approx((20000.0, 30000.0), abs=1.0)


def test_a_scans_window_outside_it_names_the_scans_range():
    cw_data = PatternData(two_theta=np.linspace(10.0, 90.0, 400).tolist(),
                          intensity=[10.0] * 400)
    cw = rx.Instrument.constant_wavelength_neutron(wavelength=1.5401)
    outside = ("two_theta_limits=(100, 110) lies outside the pattern, whose "
               "channels run from 10 to {} degrees.")
    with pytest.raises(ValueError) as caught:
        rx.Refinement(silicon(), cw, history=False).fit(
            cw_data, plan="mccusker_default", two_theta_limits=(100.0, 110.0))
    assert str(caught.value) == "Refinement.fit(): " + outside.format(90)
    scan = _bare_result(two_theta=[10.0, 20.0, 30.0], y_obs=[1.0, 2.0, 3.0],
                        y_calc=[1.0, 2.0, 3.0], y_background=[0.0, 0.0, 0.0])
    with pytest.raises(ValueError) as caught:
        scan.plot(two_theta_limits=(100.0, 110.0))
    assert str(caught.value) == "plot_result(): " + outside.format(30)


def test_a_banks_plot_defaults_to_its_own_axis(tof_fit):
    """#1985: ``plot()`` with no ``x_axis`` follows the result's abscissa.
    It defaulted to ``"two_theta"``, which a bank refuses, so the bare call
    raised on every bank fit."""
    _ref, result = tof_fit
    assert "flight" in result.plot().get_axes()[0].get_xlabel()


#: Si's bound coherent scattering length in fm (Sears 1992, Neutron News 3,
#: 26), the number the closed-form |F|² below is built from.
B_SI_FM = 4.1491


def test_every_post_fit_verb_runs_on_a_fitted_bank(tof_fit, tmp_path):
    """#1985: the reflection table, its file and the refinement CIF on a bank.

    They read the constant-wavelength model's per-line four-tuples, a
    wavelength and ``_nuclear_f2``, and raised ``AttributeError`` after every
    converged bank fit.  A bank's row is one reflection in its own terms: the
    flight time, no wavelength and no 2θ.

    Each number is checked against something the table does not compute
    itself.  The flight time is the tick list's, paired by index.  |F|² is
    diamond's closed form, 32b²T² on h, k, l all odd and 64b²T² on h+k+l = 4n,
    with T = exp(−B s²) and s = 1/2d.  The intensity is the factor the
    docstring names, scale·m·|F|²·d⁴·sin θ_bank (no absorption or extinction
    is declared here).
    """
    import gemmi

    from rietx.io.exporters import BANK_REFLECTION_COLUMNS

    ref, result = tof_fit
    rows = ref.reflection_table()
    assert rows and all(r.tof is not None and r.two_theta is None
                        and r.wavelength is None for r in rows)

    biso = result.parameter("phases.0.atoms.Si.biso").value
    scale = result.parameter("phases.0.scale").value
    for r in rows:
        t2 = math.exp(-2.0 * biso / (2.0 * r.d) ** 2)
        if all(i % 2 for i in (r.h, r.k, r.l)):
            assert r.f_squared == pytest.approx(32 * B_SI_FM ** 2 * t2, rel=1e-9)
        elif (r.h + r.k + r.l) % 4 == 0:
            assert r.f_squared == pytest.approx(64 * B_SI_FM ** 2 * t2, rel=1e-9)
        else:
            assert r.f_squared == pytest.approx(0.0, abs=1e-9)
        assert r.intensity == pytest.approx(
            scale * r.multiplicity * r.f_squared * r.d ** 4 * math.sqrt(0.5),
            rel=1e-12, abs=1e-12)

    by_hkl = {(r.h, r.k, r.l): r.tof for r in rows}
    ticks, hkls = result.ticks["Si"], result.tick_hkl["Si"]
    assert ticks
    for pos, hkl in zip(ticks, hkls):
        assert by_hkl[tuple(hkl)] == pytest.approx(pos, abs=1e-6)

    ref.write_reflection_table(tmp_path / "refl.csv")
    lines = (tmp_path / "refl.csv").read_text(encoding="utf-8").splitlines()
    assert tuple(lines[0].split(",")) == BANK_REFLECTION_COLUMNS
    assert len(lines) == len(rows) + 1
    # one file has one set of columns, so a scan's row beside a bank's is
    # refused before the file is opened
    import dataclasses

    from rietx.io.exporters import write_reflection_table

    scan_row = dataclasses.replace(rows[0], tof=None, two_theta=30.0,
                                   wavelength=1.54)
    with pytest.raises(ValueError, match="mix a time-of-flight bank"):
        write_reflection_table([*rows, scan_row], tmp_path / "mixed.csv")
    assert not (tmp_path / "mixed.csv").exists()

    ref.write_cif(tmp_path / "bank.cif")
    block = gemmi.cif.read(str(tmp_path / "bank.cif"))[0]
    d = [float(x) for x in block.find_loop("_refln_d_spacing")]
    f2 = [float(x) for x in block.find_loop("_refln_F_squared_calc")]
    assert d == pytest.approx([r.d for r in rows], rel=1e-12)
    assert f2 == pytest.approx([r.f_squared for r in rows], rel=1e-12, abs=1e-12)
    # a bank is a neutron experiment: the probe and every scattering-length
    # source say so, not the X-ray default
    assert block.find_value("_diffrn_radiation_probe") == "neutron"
    assert all(gemmi.cif.as_string(s).startswith("Sears")
               for s in block.find_loop("_atom_type_scat_source"))


# ------------------------------------- the model read at its values (WP-2328)
def _start_models():
    """The fit's starting models: cell 0.5 % out, half the scale."""
    structure = silicon(a=A_GEN * 1.005)
    structure.phases[0].scale.value = 6.0
    instrument = bank(tzero=TZERO_GEN - 20.0)
    instrument.background.coefficients[0].value = 40.0
    return structure, instrument


#: ``Statistics`` fields that count the free parameters, so a fit's differ from
#: an evaluation's on a scan too.  Every other field must be equal.
_COUNT_THE_FREE = {"rexp", "chi2", "gof", "rwp_without_phases",
                   "n_free_parameters", "max_shift_over_esd"}


def test_a_bank_is_evaluated_before_any_fit(tmp_path):
    """``evaluate(data)`` and ``reflection_table(data)`` on a bank are an empty
    stage's answer, as on a scan, and leave the refinement as it was."""
    from pathlib import Path

    data = _synthetic_pattern()
    ref = rx.Refinement(*_start_models(), history=tmp_path / "h.jsonl")
    before = [(p.path, p.value, p.vary) for p in ref.parameters()]
    result, rows = ref.evaluate(data), ref.reflection_table(data)
    assert [(p.path, p.value, p.vary) for p in ref.parameters()] == before
    assert ref.result_ is None and ref.history is None
    assert not (tmp_path / "h.jsonl").exists()

    fitted_ref = rx.Refinement(*_start_models(), history=False)
    fitted = fitted_ref.fit(
        data, plan=rx.RefinementPlan(stages=[rx.Stage("evaluate", [])]),
        telemetry=False)
    assert result.axis == "tof" and result.tof == data.tof
    assert result.two_theta is None
    for name in ("statistics", "y_calc", "y_background", "sigma", "ticks",
                 "tick_hkl", "parameters"):
        assert getattr(result, name) == getattr(fitted, name), name
    assert result.statistics.n_free_parameters == 0
    assert all(p.esd is None for p in result.parameters)
    # the starting model is far off, so an evaluation that had fitted would show
    assert result.statistics.rwp > 0.5
    assert rows and rows == fitted_ref.reflection_table()

    out = Path(__file__).parent / "output"
    out.mkdir(exist_ok=True)
    result.plot(out / "evaluate_a_bank_before_any_fit.png")


@pytest.mark.parametrize("case", ["density", "counts", "limits", "excluded",
                                  "lorentzian", "slack", "absorbing"])
@pytest.mark.parametrize("history", [False, True])
def test_a_bank_evaluated_at_a_fits_answer_is_the_fit(case, history):
    """Equal, never close: the curve, σ, the ticks, every statistic that does
    not count the free parameters, and the reflection rows."""
    data, kw = _synthetic_pattern(), {}
    structure, instrument = _start_models()
    plan = _tof_plan()
    if case in ("counts", "excluded", "absorbing"):
        data = data.model_copy(update={"intensity_basis": "counts"})
    if case == "limits":
        kw["tof_limits"] = (12000.0, 40000.0)
    elif case == "excluded":
        data.excluded_regions = [(21000.0, 22000.0)]
    elif case == "lorentzian":
        instrument.source.profile_tof.gam1.value = 8.0
        # a coarse answer stage: a result is still measured on 1e-4 windows
        plan.stages[-1].lorentz_window_tol = 1e-2
    elif case == "slack":
        # without a history this slack was dropped, by predict on a grid too
        plan.stages[-1].window_slack_deg = 300.0
    elif case == "absorbing":
        instrument.geometry.capillary_radius_mm = 3.0
        structure.phases[0].extinction = P(value=50.0, min=0.0)
        plan.stages[-1].turn_on.append("phases.*.extinction")
    ref = rx.Refinement(structure, instrument, history=history)
    fitted = ref.fit(data, plan=plan, telemetry=False, **kw)
    result = ref.evaluate(data)
    assert ref.result_ is fitted
    for name in ("tof", "y_calc", "y_background", "sigma", "ticks", "tick_hkl"):
        assert getattr(result, name) == getattr(fitted, name), name
    ours, theirs = result.statistics.model_dump(), fitted.statistics.model_dump()
    assert {k for k in ours if ours[k] != theirs[k]} <= _COUNT_THE_FREE
    assert ref.reflection_table(data) == ref.reflection_table()
    if case != "excluded":    # a bare grid with a gap reads a wide channel (#2594)
        assert ref.predict(np.array(fitted.tof)).tolist() == fitted.y_calc


def test_a_banks_evaluation_takes_its_window_in_microseconds(tof_fit):
    ref, _result = tof_fit
    data = _synthetic_pattern()
    limits = (12000.0, 30000.0)
    inside = ref.evaluate(data, tof_limits=limits)
    assert (inside.tof[0], inside.tof[-1]) == limits
    source = ref.instrument.source
    d = tuple((t - source.tzero.value) / source.difc.value for t in limits)
    assert ref.evaluate(data, d_limits=d).statistics.n_points == pytest.approx(
        inside.statistics.n_points, abs=1)
    rows = ref.reflection_table(data, tof_limits=limits)
    assert 0 < len(rows) < len(ref.reflection_table(data))
    degrees = {"two_theta_limits": (20.0, 120.0)}
    with pytest.raises(ValueError) as caught:
        ref.evaluate(data, **degrees)
    assert str(caught.value) == (f"Refinement.evaluate(): {_DEGREES_ON_A_BANK}, "
                                 "or d_limits=(low, high) in Å.")
    # this call takes no window in Å, so its refusal offers none
    with pytest.raises(ValueError) as caught:
        ref.reflection_table(data, **degrees)
    assert str(caught.value) == (
        f"Refinement.reflection_table(): {_DEGREES_ON_A_BANK}.")
    # and a window with no pattern is a scan's: a bank's needs its channels
    for window in (degrees, {"tof_limits": limits}):
        with pytest.raises(ValueError, match=r"ref\.reflection_table\(data"):
            ref.reflection_table(**window)


def test_predict_evaluates_on_a_flight_time_grid(tof_fit):
    ref, result = tof_fit
    grid = np.linspace(TOF_LO, TOF_HI, 500)
    y = ref.predict(grid)
    assert y.shape == grid.shape and np.all(np.isfinite(y))
    assert float(np.max(y)) > float(np.min(y))


# ----------------------------------------------------------------------
# the negative controls
# ----------------------------------------------------------------------
def test_a_mismatched_pair_is_refused_at_fit_both_ways():
    """Negative control D(i).  Each message names what the *other* half would
    have to be, because that is the edit the caller has to make."""
    tof_data = _synthetic_pattern()
    cw_data = PatternData(two_theta=np.linspace(10.0, 90.0, 400).tolist(),
                          intensity=[10.0] * 400)
    cw = rx.Instrument.constant_wavelength_neutron(wavelength=1.5401)

    with pytest.raises(ValueError, match="tof_neutron_bank"):
        rx.Refinement(silicon(), cw, history=False).fit(tof_data, plan="mccusker_default")
    with pytest.raises(ValueError, match="2θ in degrees"):
        rx.Refinement(silicon(), bank(), history=False).fit(cw_data, plan="mccusker_default")
    # both matched pairs construct and compile — the arm that makes the control
    # able to fail rather than a bar chosen to pass
    assert rx.Refinement(silicon(), bank(), history=False)
    assert rx.Refinement(silicon(), cw, history=False)


# ----------------------------------------------------------------------
# 5. the other backends
# ----------------------------------------------------------------------
#: Rows self-skip without their backend, the ``test_cross_backend`` idiom.  jax
#: is installed in this repository's dev extra; torch is optional.
_BACKENDS = ["jax", "torch"]


def _backend_or_skip(name: str):
    from rietx.backend.api import resolve_backend

    try:
        return resolve_backend(name)
    except Exception as exc:  # pragma: no cover - depends on the install
        pytest.skip(f"{name} backend unavailable: {exc}")


@pytest.mark.parametrize("backend", _BACKENDS)
@pytest.mark.parametrize("gam1", [0.0, 8.0], ids=["gaussian", "pseudovoigt"])
def test_the_tof_forward_model_agrees_across_backends(backend, gam1):
    """Both shapes, evaluated on the traced backends and against numpy.

    This is what ``test_cross_backend.py`` cannot cover: every row there
    compares an *analytic* Jacobian column against a backend's, and this arm
    declares it has none.  What has to be checked instead is the forward
    evaluation, and the reason it is not a formality is
    :func:`~rietx.model.profiles.tof.scaled_exp1`: e^z·E₁(z) is a power series
    on one side of a cancellation boundary and a modified-Lentz continued
    fraction on the other, selected by ``xp.where`` over **complex** arguments
    with both branches evaluated on safe values.  Nothing else in the package
    asks a traced backend for that.

    The bar is agreement, not the bit: the two paths associate their
    arithmetic differently and fp addition is not associative.
    """
    from rietx.backend.traced import active
    from rietx.model.forward_tof import compile_tof_model

    xp = _backend_or_skip(backend)
    structure = silicon()
    instrument = bank(**({"gam1": gam1} if gam1 else {}))
    instrument.background.coefficients[0].value = 40.0
    # an empty set claims nothing moves, so γ = 0 compiles the Gaussian branch;
    # None would claim nothing and keep the pseudo-Voigt one (#1548 item 2)
    model = compile_tof_model(structure, instrument, _synthetic_pattern(),
                              moving_paths=set())
    assert model.profile_kind == ("pseudovoigt" if gam1 else "gaussian")
    table = ParameterTable(structure, instrument)
    values = table.decode(table.x0())

    y_numpy = np.asarray(model.evaluate(values), dtype=np.float64)
    with active(xp):
        y_traced = np.asarray(model.evaluate(dict(values)), dtype=np.float64)
    rel = np.abs(y_numpy - y_traced) / np.maximum(np.abs(y_numpy), 1e-300)
    assert float(rel.max()) < 1e-12


@pytest.mark.parametrize("backend", _BACKENDS)
def test_a_bank_refines_on_a_traced_backend(backend):
    """And the whole fit runs there, on an **autodiff** Jacobian.

    ``analytic_jacobian = False`` gates the hand-written analytic ladder in
    ``optimize.least_squares``, which is a numpy-only object; it says nothing
    about a backend that differentiates the traced residual itself.  So the
    numpy path here takes finite differences and jax takes ``jax.jvp``, and
    the two must still land in the same place — which is the strongest
    statement available about the finite-difference columns, since the two
    estimators share no code at all.
    """
    _backend_or_skip(backend)
    data = _synthetic_pattern()
    structure = silicon(a=A_GEN * 1.005)
    structure.phases[0].scale.value = 6.0
    instrument = bank(tzero=TZERO_GEN - 20.0)
    instrument.background.coefficients[0].value = 40.0
    traced = rx.Refinement(structure.model_copy(deep=True),
                           instrument.model_copy(deep=True),
                           history=False, backend=backend).fit(
        data, plan=_tof_plan())
    numpy_ = rx.Refinement(structure, instrument, history=False).fit(
        data, plan=_tof_plan())
    assert traced.status == numpy_.status == "converged"
    assert traced.statistics.rwp == pytest.approx(numpy_.statistics.rwp,
                                                  rel=1e-9)
    a_t = traced.parameter("phases.0.cell.a").value
    a_n = numpy_.parameter("phases.0.cell.a").value
    assert a_t == pytest.approx(a_n, abs=1e-7)


@pytest.mark.parametrize("backend", _BACKENDS)
def test_a_bank_at_zero_gaussian_width_has_finite_traced_columns(backend):
    """σ² = 0, the schema's default, on a traced backend (WP-1955 task 11).

    σ = √σ² has an infinite slope at 0, and the profile floors σ downstream,
    so the derivative through a clamp-then-√ was 0·∞.  jax returned NaN in
    every column on each row a peak reaches (899 of 7401 rows, on the cell
    and σ columns too); torch was finite.  One column shows it: the scale's,
    linear in its parameter, so numpy's difference is exact there and the
    bar is agreement (7e-10 measured).  The Gaussian branch (an empty
    ``moving_paths``) is the cheaper trace and reaches the same σ.
    """
    from rietx.backend.traced import active, make_traced_residual
    from rietx.model.forward_tof import compile_tof_model
    from rietx.optimize.least_squares import _jacobian_for

    xp = _backend_or_skip(backend)
    structure = silicon()
    instrument = bank(sig1=0.0)
    instrument.background.coefficients[0].value = 40.0
    model = compile_tof_model(structure, instrument, _synthetic_pattern(),
                              moving_paths=set())
    table = ParameterTable(structure, instrument)
    table.set_vary(["*"], False)
    assert table.set_vary(["phases.0.scale"], True)
    residual = make_traced_residual(model, table, xp)
    theta0 = table.x0()
    numpy_cols = np.asarray(_jacobian_for(model, table, "numpy")(theta0))
    for i, path in enumerate(table.free_paths):
        tangent = np.zeros_like(theta0)
        tangent[i] = 1.0
        if backend == "jax":
            import jax

            with active(xp):        # fp64 is scoped on jax: lift θ inside it
                _, col = jax.jvp(residual, (jax.numpy.asarray(theta0),),
                                 (jax.numpy.asarray(tangent),))
        else:
            import torch

            _, col = torch.func.jvp(
                residual, (torch.tensor(theta0, dtype=torch.float64),),
                (torch.tensor(tangent, dtype=torch.float64),))
        col = np.asarray(col)
        assert np.all(np.isfinite(col)), f"{backend}: the {path} column"
        ref = numpy_cols[:, i]
        rel = np.linalg.norm(col - ref) / np.linalg.norm(ref)
        assert rel < 1e-8, f"{backend}: the {path} column, rel-L2 {rel:.2e}"


# ----------------------------------------------------------------------
# 6. the surfaces around the fit
# ----------------------------------------------------------------------
def test_the_session_surfaces_survive_a_bank(tmp_path):
    """History, a second stage, replay, a checkout, the CIF and suggest.

    Not a feature test: each of these reaches for the abscissa or the
    wavelength somewhere, and what is asserted is that none of them crashes and
    none of them invents an angle.  ``RefinementTree.for_data`` used to
    fingerprint ``data.two_theta`` directly and died on ``len(None)``; the
    exporter used to read ``source.primary_wavelength``.
    """
    from rietx.io.exporters import write_refinement_cif
    from rietx.refine import replay

    data = _synthetic_pattern()
    ref = rx.Refinement(silicon(a=A_GEN * 1.005), bank(tzero=TZERO_GEN - 20.0))
    result = ref.fit(data, plan=_tof_plan(), stage_reports=True)
    assert result.node_id and result.tree_id
    assert len(ref.stage_reports_) == len(_tof_plan().run_stages())

    again = ref.run_stage(data, rx.Stage("more_bkg",
                                         ["instrument.background.c*"]))
    assert again.axis == "tof" and again.two_theta is None

    back = replay(ref.history, result.node_id, data)
    assert back.axis == "tof" and back.two_theta is None

    resumed = rx.Refinement.from_node(ref.history, result.node_id)
    assert resumed.instrument.source.kind == "neutron_tof"

    path = tmp_path / "fit.cif"
    write_refinement_cif(result, ref.fitted_structure, ref.fitted_instrument,
                         str(path))
    text = path.read_text(encoding="utf-8")
    # no invented wavelength, the calibration said in words, and no pattern
    # loop under an angular tag
    assert "_diffrn_radiation_wavelength" not in text
    assert "_pd_calibration_special_details" in text
    assert "time-of-flight bank" in text
    assert "_pd_meas_2theta_scan" not in text
    assert "back-to-back exponentials" in text
    # a bank is a neutron beam: the probe and the scattering-factor source say
    # so (#2075's sibling; both read only neutron_cw as neutron before)
    assert "_diffrn_radiation_probe neutron" in " ".join(text.split())
    assert "Sears (1992)" in text and "Waasmaier" not in text

    assert ref.suggest(data).n_evaluated > 0


# ----------------------------------------------------------------------
# 6. the variance floor and the γ check (T-1d)
# ----------------------------------------------------------------------
def test_the_sigma_triple_is_floored_at_zero_and_gamma_is_not():
    """Which three carry a floor, and why the other three do not.

    σ²(d) = sig0 + sig1·d² + sig2·d⁴ and γ(d) = gam0 + gam1·d + gam2·d² are
    both polynomials that must stay non-negative over the fitted range, which
    is a *cone* and not a box in either case.  The difference is what the
    coefficients mean: a variance coefficient has no regime in which it is
    negative, while a negative γ₁ beside positive γ₀ and γ₂ is how a
    resolution function narrows and then broadens again.  So σ gets the floor
    and γ gets the compile-time check below.  The floor is the field's
    declared range, which a ``Parameter`` leaving ``min`` unset inherits
    (issue #204); an explicit bound still wins.
    """
    prof = ProfileTOF()
    for name in ("sig0", "sig1", "sig2"):
        entry = getattr(prof, name)
        assert entry.min == 0.0
        # zero stays the default: it is a physical statement (no Gaussian
        # broadening)
        assert entry.value == 0.0
    for name in ("gam0", "gam1", "gam2", "alpha0", "alpha1", "beta0", "beta1"):
        entry = getattr(prof, name)
        assert entry.min == -math.inf
    # the floor survives the bare-float coercion, which is how every harness
    # on this track builds one
    assert ProfileTOF(sig1=300.0).sig1.min == 0.0
    with pytest.raises(ValueError, match=r"outside bounds \[0.0"):
        ProfileTOF(sig2=-6.09544)


def test_a_negative_gamma_polynomial_is_refused_by_name():
    """The Lorentzian twin of the σ² refusal, which had no equivalent.

    Measured: a real bank converged at ``gam1 = −5.749`` — a negative
    Lorentzian FWHM coefficient — and nothing refused or warned, because
    ``compile_tof_model`` checked the variance polynomial and not this one.
    """
    from rietx.model.forward_tof import compile_tof_model

    data = _synthetic_pattern()
    # γ(d) = 1 − 5.749·d is negative over most of this bank's 0.67-3.75 Å
    negative = bank(gam0=1.0, gam1=-5.749)
    with pytest.raises(ValueError) as exc:
        compile_tof_model(silicon(), negative, data)
    message = str(exc.value)
    assert "γ(d) = gam0 + gam1·d + gam2·d²" in message
    assert "gam1=-5.749" in message
    assert "negative total width is not a" in message

    # …and a negative coefficient whose polynomial stays positive is fine,
    # which is the half that makes this a check and not a bound: γ(d) =
    # 20 − 5·d + 2·d² has its minimum at d = 1.25, where it is 16.9
    fine = bank(gam0=20.0, gam1=-5.0, gam2=2.0)
    assert compile_tof_model(silicon(), fine, data).profile_kind == "pseudovoigt"


def test_sig2_freed_from_zero_moves_and_never_refuses_mid_plan():
    """The brief's arm: free ``sig2`` from a seed of exactly 0 and the stage
    must move it, keep it non-negative, and never refuse mid-plan.

    It does — and see the control below, which is what says *why*: on this
    fixture every spelling of the parameter moves, so this arm alone would be
    a control that cannot fail. What the floor buys is measured there.
    """
    data = _synthetic_pattern()
    structure = silicon()
    structure.phases[0].scale.value = 12.0
    instrument = bank()
    instrument.source.profile_tof.sig2 = rx.Parameter(
        value=0.0, min=0.0, unit="us^2/A^4")
    instrument.background.coefficients[0].value = 40.0
    plan = rx.RefinementPlan(stages=[
        rx.Stage("scale_bkg", ["phases.*.scale", "instrument.background.c*"]),
        rx.Stage("profile", ["instrument.source.profile_tof.sig1",
                             "instrument.source.profile_tof.sig2"],
                 seed=1e-3),
        # a stage *after* the profile stage, because the measured failure was a
        # death at the next stage's recompile and not inside the solve
        rx.Stage("displacement", ["phases.*.atoms.*.biso"]),
    ])
    result = rx.Refinement(structure, instrument, history=False).fit(
        data, plan=plan)
    assert [s.status for s in result.stages] == ["converged"] * len(
        plan.run_stages())
    sig2 = result.parameter("instrument.source.profile_tof.sig2")
    assert sig2.value >= 0.0
    assert sig2.value == pytest.approx(0.0852541, rel=1e-3)
    assert sig2.stderr is not None and sig2.stderr > 0.0


def _gamma_pulled_negative():
    """A bank whose data pull γ(d) below zero: generated with σ² = 300·d² and
    no Lorentzian, refined with σ² held at twice that, so the only way to
    narrow the model's peaks is a negative Lorentzian FWHM."""
    data = _synthetic_pattern()
    structure = silicon()
    structure.phases[0].scale.value = 12.0
    instrument = bank(sig1=600.0, gam0=2.0)
    instrument.background.coefficients[0].value = 40.0
    instrument.background.coefficients[1].value = -8.0
    plan = rx.RefinementPlan(stages=[
        rx.Stage("scale_bkg", ["phases.*.scale", "instrument.background.c*"]),
        rx.Stage("lorentzian", ["phases.*.scale",
                                "instrument.source.profile_tof.gam0",
                                "instrument.source.profile_tof.gam1"]),
    ])
    return structure, instrument, data, plan


def test_a_stage_cannot_step_gamma_below_zero_and_lose_the_fit():
    """γ(d) ≥ 0 is held inside the step (``tof_gamma_inequalities``), so a
    fit whose data pull the Lorentzian width negative ends on γ = 0 and
    returns, where it used to step there and raise from the closing compile
    with no result after every stage's work (#1548, the hostile review's
    must-fix 4)."""
    structure, instrument, data, plan = _gamma_pulled_negative()
    ref = rx.Refinement(structure, instrument, history=False)
    result = ref.fit(data, plan=plan)
    prof = ref.instrument.source.profile_tof
    g0, g1, g2 = prof.gam0.value, prof.gam1.value, prof.gam2.value
    d = np.linspace(TOF_LO / DIFC_GEN, TOF_HI / DIFC_GEN, 400)
    gamma = g0 + g1 * d + g2 * d * d
    assert result.stages[-1].status is not None
    assert gamma.min() >= 0.0
    # the data did push: from 2 µs everywhere the width came down to its face
    assert gamma.min() < 1e-3


def test_the_gamma_rows_exist_only_on_a_bank_with_a_free_gamma():
    """The builder's skip rules: no rows without a free γ coefficient, and no
    rows on a constant-wavelength model; with γ free, one row per distinct d,
    each satisfied at the start."""
    from rietx.model.forward_tof import compile_tof_model
    from rietx.optimize.least_squares import tof_gamma_inequalities

    structure, instrument = silicon(), bank(gam0=2.0)
    table = ParameterTable(structure, instrument)
    model = compile_tof_model(structure, instrument, _blank_bank())
    assert tof_gamma_inequalities(model, table, table.x0()) == []
    table.set_vary(["instrument.source.profile_tof.gam*"], True)
    model = compile_tof_model(structure, instrument, _blank_bank(),
                              moving_paths=set(table.moving_paths))
    (block,) = tof_gamma_inequalities(model, table, table.x0())
    n_refl = len(model.phases[0].reflections.hkl)
    assert 2 < block.T.shape[0] <= n_refl + 2
    assert not block.violated(table.x0()).any()
    # a model that is not a bank gets none, whatever the table frees
    assert tof_gamma_inequalities(object(), table, table.x0()) == []


def _sigma_sq_pulled_negative():
    """A bank started from a POLARIS-bank-5-shaped variance: a negative sig-2
    with no lower bound, as ``read_gsas_tof_iparm`` hands it over when σ²(d)
    is positive over the bank's range (WP-2146).  Generated with σ² = 300·d²,
    started at σ² = 1500·d² − 10·d⁴, so the stage that frees every sig term
    is pulled through σ² < 0 at the bank's long-d end on its way down."""
    data = _synthetic_pattern()
    structure = silicon()
    structure.phases[0].scale.value = 12.0
    instrument = bank(sig1=1500.0)
    instrument.source.profile_tof.sig2 = P(value=-10.0, min=-math.inf, unit=None)
    instrument.background.coefficients[0].value = 40.0
    instrument.background.coefficients[1].value = -8.0
    plan = rx.RefinementPlan(stages=[
        rx.Stage("scale_bkg", ["phases.*.scale", "instrument.background.c*"]),
        rx.Stage("gaussian", ["phases.*.scale", "instrument.source.profile_tof.sig*"]),
    ])
    return structure, instrument, data, plan


def test_a_stage_cannot_step_sigma_sq_below_zero_and_lose_the_fit():
    """σ²(d) ≥ 0 is held inside the step (``tof_sigma_sq_inequalities``), so a
    fit started from a negative sig-2 with every sig term free finishes its
    plan, where without the rows it stepped σ² below zero and raised from the
    closing compile with no result (measured 2026-12-04 by disabling the
    builder: sig2 = −103, "σ²(d) … is negative").  The landing is the
    generating variance, near enough to say the rows did not trap it."""
    structure, instrument, data, plan = _sigma_sq_pulled_negative()
    ref = rx.Refinement(structure, instrument, history=False)
    result = ref.fit(data, plan=plan)
    prof = ref.instrument.source.profile_tof
    s0, s1, s2 = prof.sig0.value, prof.sig1.value, prof.sig2.value
    d = np.linspace(TOF_LO / DIFC_GEN, TOF_HI / DIFC_GEN, 400)
    assert result.stages[-1].status is not None
    assert (s0 + s1 * d ** 2 + s2 * d ** 4).min() >= 0.0
    assert abs(s1 - 300.0) < 30.0


def test_the_sigma_sq_rows_exist_only_on_a_bank_with_a_free_sig_term():
    """The σ² builder's skip rules, its γ twin's: no rows without a free sig
    coefficient or on a model that is not a bank; with them free, one row per
    distinct d, each satisfied at the start."""
    from rietx.model.forward_tof import compile_tof_model
    from rietx.optimize.least_squares import tof_sigma_sq_inequalities

    structure, instrument = silicon(), bank()
    table = ParameterTable(structure, instrument)
    model = compile_tof_model(structure, instrument, _blank_bank())
    assert tof_sigma_sq_inequalities(model, table, table.x0()) == []
    table.set_vary(["instrument.source.profile_tof.sig*"], True)
    model = compile_tof_model(structure, instrument, _blank_bank(),
                              moving_paths=set(table.moving_paths))
    (block,) = tof_sigma_sq_inequalities(model, table, table.x0())
    n_refl = len(model.phases[0].reflections.hkl)
    assert 2 < block.T.shape[0] <= n_refl + 2
    assert not block.violated(table.x0()).any()
    assert tof_sigma_sq_inequalities(object(), table, table.x0()) == []


def test_what_the_floor_actually_buys_is_the_sign_and_not_a_live_gradient():
    """The discriminating control: what the floor buys is the sign, not a
    revived gradient.

    ``FLAG-8`` diagnosed the measured freeze as a **dead gradient**: ``sig2``
    bounded at zero sits on its bound with no gradient, so TRF cannot move it.
    That does not reproduce: a parameter at its lower bound is moved by the
    projected gradient (``test_sig2_freed_from_zero_moves_and_never_refuses_
    mid_plan``).

    So the floor's value is the **sign**: with ``sig1`` held at 400 against
    the 300 the data was generated with, a free ``sig2`` whose caller states
    ``min=-inf`` walks to a negative Gaussian *variance* coefficient,
    borrowing a d⁴ term to repair a d² one, and that is the value
    ``compile_tof_model`` refuses the moment the reflection list reaches far
    enough in d, which is how a real joint fit died at compile time mid-plan.
    Under the declared floor the same fit stops at the floor instead.
    """
    from rietx.model.forward_tof import compile_tof_model

    data = _synthetic_pattern()

    sig1_hold = 400.0

    def fit(sig2: rx.Parameter) -> float:
        structure = silicon()
        structure.phases[0].scale.value = 12.0
        instrument = bank(sig1=sig1_hold)
        instrument.source.profile_tof.sig2 = sig2
        instrument.background.coefficients[0].value = 40.0
        result = rx.Refinement(structure, instrument, history=False).fit(
            data, plan=rx.RefinementPlan(stages=[
                rx.Stage("scale_bkg", ["phases.*.scale",
                                       "instrument.background.c*"]),
                rx.Stage("profile", ["instrument.source.profile_tof.sig2"]),
                rx.Stage("displacement", ["phases.*.atoms.*.biso"])]))
        return result.parameter("instrument.source.profile_tof.sig2").value

    # unfloored takes a stated bound: an unset one inherits the field's floor
    unfloored = fit(rx.Parameter(value=0.0, min=-math.inf, unit="us^2/A^4"))
    floored = fit(rx.Parameter(value=0.0, min=0.0, unit="us^2/A^4"))
    assert unfloored < -5.0
    assert 0.0 <= floored < 1e-9

    # …and this is what such a value does once the reflection list reaches
    # past sqrt(sig1/|sig2|) = 5.98 Å: the compiler refuses it by name, which
    # in a plan is a death at the *next* stage's recompile. Reproduced on a
    # long-d bank (DIFC 2822 µs/Å over 3500-22000 µs is d = 1.24-7.79 Å, the
    # range the real refusal quoted) over a 12 Å cell, whose (111) is at
    # 6.93 Å. The check is over the **reflections**, not over the window, so
    # the same coefficients on this file's 0.67-3.75 Å bank are silent.
    long_bank = rx.Instrument.tof_neutron_bank(
        difc=2822.36, tzero=0.0, two_theta_bank_deg=35.0,
        profile=ProfileTOF(alpha1=0.45, beta0=0.055, beta1=0.003))
    long_bank.source.profile_tof.sig1 = rx.Parameter(value=sig1_hold)
    long_bank.source.profile_tof.sig2 = rx.Parameter(value=unfloored,
                                                     min=-math.inf)
    long_grid = np.arange(3500.0, 22000.0, 20.0)
    long_pattern = PatternData(intensity_basis="density", tof=long_grid.tolist(),
                               intensity=[1.0] * len(long_grid))
    with pytest.raises(ValueError, match="is negative somewhere in"):
        compile_tof_model(silicon(a=12.0), long_bank, long_pattern)
    # the same coefficients over the small cell compile, which is what makes
    # the sentence above a measurement rather than a restatement
    compile_tof_model(silicon(), long_bank, long_pattern)


def test_a_stored_negative_variance_coefficient_is_now_refused_at_the_schema():
    """Where the refusal moved to, and it moved *earlier*.

    Before the floor a negative ``sig2`` loaded into a ``ProfileTOF``, was
    serialized, round-tripped through a project, and was refused only by
    ``compile_tof_model`` — and only if the reflection list happened to reach
    far enough in d. Now it cannot be stored, and a GSAS-II ``.instprm``
    carrying one is refused **by name** by the reader rather than by pydantic,
    because a reader owes a message naming the file.
    """
    with pytest.raises(ValueError, match=r"outside bounds \[0.0"):
        ProfileTOF(sig2=-6.09544)
    with pytest.raises(ValueError, match=r"outside bounds \[0.0"):
        ProfileTOF(sig1=rx.Parameter(value=-1.0, min=0.0))


# ----------------------------------------------------------------------
# #1548 review, round 1
# ----------------------------------------------------------------------
def _blank_bank() -> PatternData:
    grid = np.arange(TOF_LO, TOF_HI + 0.5 * TOF_STEP, TOF_STEP)
    return PatternData(intensity_basis="density", tof=grid.tolist(), intensity=[1.0] * len(grid))


def test_no_claim_about_what_moves_freezes_nothing():
    """Item 2.  ``moving_paths=None`` is "no claim made" and gates nothing,
    as in ``compile_model``; an empty set claims nothing moves.  So on a bank
    with γ = 0 and extinction = 0, ``None`` keeps the pseudo-Voigt branch
    and the Sabine series live (a caller that later frees either gets a live
    column), and only an explicit set freezes them."""
    from rietx.model.forward_tof import compile_tof_model

    structure = silicon()
    structure.phases[0].extinction = P(value=0.0, min=0.0)
    no_claim = compile_tof_model(structure, bank(), _blank_bank())
    assert no_claim.profile_kind == "pseudovoigt"
    assert no_claim.phases[0].skip_extinction is False

    nothing = compile_tof_model(structure, bank(), _blank_bank(),
                                moving_paths=set())
    assert nothing.profile_kind == "gaussian"
    assert nothing.phases[0].skip_extinction is True

    freed = compile_tof_model(
        structure, bank(), _blank_bank(),
        moving_paths={"instrument.source.profile_tof.gam1",
                      "phases.0.extinction"})
    assert freed.profile_kind == "pseudovoigt"
    assert freed.phases[0].skip_extinction is False


def test_a_declared_peak_equation_or_sharp_extra_peak_is_refused_on_a_bank():
    """Item 3.  The bank builds no compiled equation and only the hump-kind
    extra components, so each of these would be dropped while its
    parameters stayed free columns; each is refused by name instead."""
    from rietx.model.forward_tof import compile_tof_model
    from rietx.schemas.instrument import PeakComponent

    eq = rx.PeakEquation(target="lor_fwhm", expression="y*tan(theta)",
                         coefficients={"y": P(value=0.01)})
    structure = silicon()
    structure.phases[0].peak_equations = [eq]
    with pytest.raises(ValueError, match=r"phases\.0 declares 1 peak equation"):
        compile_tof_model(structure, bank(), _blank_bank())

    ins = bank()
    ins.peak_equations = [rx.PeakEquation(
        target="shift", expression="z", coefficients={"z": P(value=0.0)})]
    with pytest.raises(ValueError, match="instrument declares 1 peak equation"):
        compile_tof_model(silicon(), ins, _blank_bank())

    ins = bank()
    ins.extra_components = [PeakComponent(
        center=P(value=20000.0, min=19000.0, max=21000.0))]
    with pytest.raises(ValueError, match=r"extra_components 0 is a sharp "
                                         r"PeakComponent"):
        compile_tof_model(silicon(), ins, _blank_bank())
    # the control: a hump on the same bank still compiles
    ins.extra_components = [HumpComponent(position=P(value=20000.0))]
    compile_tof_model(silicon(), ins, _blank_bank())


def test_a_propagation_vector_is_refused_on_a_bank():
    """The bank builds no satellite list, so a k with no moment would be read
    by nothing and its ticks would be missing without a word; it is refused by
    name before any work (Rule 4), and the same phase without k compiles."""
    from rietx.model.forward_tof import compile_tof_model

    structure = silicon()
    structure.phases[0].propagation_vector = ("0", "0", "1/2")
    with pytest.raises(ValueError, match=r"phases\.0 declares propagation_vector"):
        compile_tof_model(structure, bank(), _blank_bank())
    with pytest.raises(ValueError, match=r"propagation_vector = None"):
        rx.Refinement(structure, bank(), history=False).fit(_synthetic_pattern(),
                                                            plan="mccusker_default")
    structure.phases[0].propagation_vector = None
    compile_tof_model(structure, bank(), _blank_bank())


def test_a_gaussian_branch_bank_with_no_gaussian_width_is_finite():
    """Item 14.  sig0 = sig1 = sig2 = 0 is legal ("no Gaussian
    broadening"); on the Gaussian branch (γ = 0) the kernel divided by
    σ² = 0 and ``predict`` returned NaN on every channel inside a window.
    The pseudo-Voigt branch at the same σ is the control that was always
    finite."""
    x = np.arange(TOF_LO, TOF_HI + 0.5 * TOF_STEP, TOF_STEP)
    grid = PatternData(tof=x.tolist(), intensity=[0.0] * len(x),
                       intensity_basis="density")
    gaussian = rx.Refinement(silicon(), bank(sig1=0.0), history=False)
    y = np.asarray(gaussian.predict(grid))
    assert np.all(np.isfinite(y)) and float(np.max(y)) > 0.0
    pv = rx.Refinement(silicon(), bank(sig1=0.0, gam0=5.0), history=False)
    assert np.all(np.isfinite(np.asarray(pv.predict(grid))))


def test_a_humps_units_are_stated_for_a_bank():
    """#1548 round 5, item 4: a hump on a bank is in µs, not °2θ, and its
    width needs giving, so the text a reader gets says both, at the help
    entries and at the missing-position refusal.

    Round 6: the 5.0 default, read as 5 µs, is one channel on this file's
    5 µs grid only.  The log-binned bank of ``test_tof_intensity_basis`` has
    channels of 16 to 90 µs, as a real bank's are, so the text says "often
    narrower than one channel" and never "about one channel"."""
    from rietx.help import PARAMETER_HELP
    from tests.test_tof_intensity_basis import log_grid

    assert "µs" in PARAMETER_HELP["instrument.extra_components.*.position"].description
    width = PARAMETER_HELP["instrument.extra_components.*.fwhm"].description
    assert "µs" in width and "give it" in width
    with pytest.raises(ValueError, match="µs on a time-of-flight bank"):
        HumpComponent()

    # the claim the text makes, checked on the suite's two grids: the default
    # is one channel here and narrower than every channel of the log bank
    default = HumpComponent(position=P(value=20000.0)).fwhm.value
    assert default == TOF_STEP
    assert default < float(np.min(log_grid()[1]))
    for text in (width, HumpComponent.__doc__):
        assert "narrower than one channel" in text
        assert "about one channel" not in text


def _bank_with_hump(**fwhm):
    """The synthetic bank with one hump at 20 000 µs, compiled, and the
    values its table decodes; ``fwhm=`` gives the width, absent keeps the
    schema's default."""
    from rietx.model.forward_tof import compile_tof_model

    ins = bank()
    kw = {"fwhm": P(value=fwhm["fwhm"])} if "fwhm" in fwhm else {}
    ins.extra_components = [HumpComponent(position=P(value=20000.0), **kw)]
    structure = silicon()
    table = ParameterTable(structure, ins)
    model = compile_tof_model(structure, ins, _blank_bank())
    return table, model, {e.path: e.value for e in table.entries}


def test_a_banks_instrument_width_is_its_own_peak_with_no_sample_term():
    """#1548 round 5, follow-up 4.  The width a bank's hump is judged against
    is the bank's instrument peak at the hump's flight time:
    ``peak_fwhm`` of α, β, σ, γ at the d that flight time maps to, with no
    phase's size or strain, as the constant-wavelength guard's
    ``instrument_fwhm_deg`` carries none.  Where a rate is at the compile's
    floor the width is ``nan``, never the ~1e12 µs a clamped rate gives."""
    from rietx.model.forward_tof import _MIN_RATE

    table, model, values = _bank_with_hump()
    t = 20000.0
    d = (t - TZERO_GEN) / DIFC_GEN
    want = float(model.peak_fwhm(*model.shape_parameters(np.asarray(d), values)))
    got = float(model.instrument_fwhm_us(t, values))
    assert got == pytest.approx(want, rel=1e-12)
    assert 60.0 < got < 80.0        # σ = √300·d ≈ 29 µs dominates here
    # a sample width moves the phase's peak, never the instrument's
    sized = dict(values, **{"phases.0.lor_size": 0.05})
    assert float(model.instrument_fwhm_us(t, sized)) == got
    assert float(model.peak_fwhm(*model.shape_parameters(
        np.asarray(d), sized, 0))) > got
    flat = dict(values, **{"instrument.source.profile_tof.alpha0": 0.0,
                           "instrument.source.profile_tof.alpha1": 0.0})
    assert _MIN_RATE > 0.0 and np.isnan(model.instrument_fwhm_us(t, flat))


def test_the_hump_width_guard_runs_on_a_bank_in_microseconds():
    """#1548 round 5, follow-up 4: ``HUMP_TOO_NARROW`` fires on a bank whose
    hump is under ``HUMP_MIN_WIDTH_MULT`` instrument widths, the finding in
    µs; a hump twice over the bar stays silent (the positive arm); and a hump
    at a flight time the calibration does not reach is skipped, not
    raised."""
    from rietx.strategy.staged import HUMP_MIN_WIDTH_MULT, check_hump_width

    _t, model, values = _bank_with_hump()
    gamma = float(model.instrument_fwhm_us(20000.0, values))

    table, model, _v = _bank_with_hump(fwhm=0.5 * HUMP_MIN_WIDTH_MULT * gamma)
    found = check_hump_width(table, model)
    assert [f.code for f in found] == ["HUMP_TOO_NARROW"]
    assert found[0].paths == ("instrument.extra_components.0.fwhm",)
    assert found[0].value == pytest.approx(0.5 * HUMP_MIN_WIDTH_MULT)
    assert "µs" in str(found[0]) and "°" not in str(found[0])
    assert found[0].detail == ""            # a width given, not the default
    assert found[0].bank is True

    table, model, _v = _bank_with_hump(fwhm=2.0 * HUMP_MIN_WIDTH_MULT * gamma)
    assert check_hump_width(table, model) == []

    table, model, values = _bank_with_hump(fwhm=1.0)
    for entry in table.entries:
        if entry.path == "instrument.extra_components.0.position":
            entry.value = TZERO_GEN - 100.0          # before T0: d < 0
    assert check_hump_width(table, model) == []


def test_a_narrowed_bank_hump_is_not_sent_to_the_scans_list():
    """#2016 round 1, item 1: a bank hump with a width under the bar used to get
    a scan's suggestion, whose list, ``FitReport.residual_peaks``,
    is empty on a bank (its rows are in ``tof_residual_peaks``, #1978), so
    a reader who followed it found nothing.  The bank has its own text, and
    since WP-2004 a scan has no hump finding at all."""
    from rietx.refine import _guard_diagnostics
    from rietx.strategy.staged import (
        HUMP_MIN_WIDTH_MULT,
        GuardReport,
        check_hump_width,
    )

    _t, model, values = _bank_with_hump()
    gamma = float(model.instrument_fwhm_us(20000.0, values))
    table, model, _v = _bank_with_hump(fwhm=0.5 * HUMP_MIN_WIDTH_MULT * gamma)
    found = check_hump_width(table, model)
    diag, = _guard_diagnostics(GuardReport(narrow_humps=found))
    assert "narrowed" in diag.message                # a width the fit could move
    assert "residual_peaks" not in diag.suggestion
    assert "µs" in diag.suggestion and "second phase" in diag.suggestion


def test_a_bank_hump_left_at_the_default_width_is_reported():
    """#1548 round 6, follow-up 2: a bank's hump given no width keeps the
    schema's 5.0, read as 5 µs, which nothing warned about.  The same guard
    reports it, and the diagnostic says the width is the default and asks for
    it, rather than saying the hump narrowed."""
    from rietx.refine import _guard_diagnostics
    from rietx.strategy.staged import GuardReport, check_hump_width

    table, model, values = _bank_with_hump()
    assert values["instrument.extra_components.0.fwhm"] == 5.0
    found = check_hump_width(table, model)
    assert [f.code for f in found] == ["HUMP_TOO_NARROW"]
    assert "default width" in found[0].detail
    diag, = _guard_diagnostics(GuardReport(narrow_humps=found))
    assert (diag.code, diag.level) == ("HUMP_TOO_NARROW", "warning")
    assert "default width, 5.0, which a time-of-flight bank reads as 5 µs" \
        in diag.message
    assert "narrowed" not in diag.message
    assert diag.suggestion.startswith("Give the hump's fwhm in µs")


def test_a_bank_hump_whose_width_the_caller_typed_as_the_default_is_not_called_default():
    """#2016 round 2, item 2: "nobody gave a width" is read off the component's
    ``model_fields_set``, not the value, so a caller who wrote 5 µs is told the
    hump narrowed and is not asked for the width they gave.  The omitted-width
    arm, in the same call, is the positive control (it still says default), and
    a width nobody gave that has since moved no longer "sits at" the default."""
    from rietx.refine import _guard_diagnostics
    from rietx.strategy.staged import GuardReport, check_hump_width

    table, model, _v = _bank_with_hump()                 # width left out
    left, = check_hump_width(table, model)
    assert "default width" in left.detail
    table, model, values = _bank_with_hump(fwhm=5.0)     # the same number, typed
    assert values["instrument.extra_components.0.fwhm"] == 5.0
    typed, = check_hump_width(table, model)
    assert typed.detail == ""
    diag, = _guard_diagnostics(GuardReport(narrow_humps=[typed]))
    assert "narrowed" in diag.message and "default" not in diag.message
    assert not diag.suggestion.startswith("Give the hump's fwhm")
    table, model, _v = _bank_with_hump()                 # omitted, then moved
    for entry in table.entries:
        if entry.path == "instrument.extra_components.0.fwhm":
            entry.value = 6.0
    moved, = check_hump_width(table, model)
    assert moved.detail == ""


def test_only_the_hump_guard_writes_the_bank_flag():
    """#2016 round 2, item 1: ``GuardFinding.bank`` is ``None`` where no writer
    computed it (a correlation, a bound) and ``True`` on a hump finding, which
    since WP-2004 only a bank gives, so a finding that never asked is not read
    as "not a bank"."""
    from rietx.strategy.staged import GuardFinding

    assert GuardFinding.correlation("a", "b", 0.99).bank is None
    assert GuardFinding.at_bound("phases.0.scale").bank is None
    us = GuardFinding.narrow_hump("instrument.extra_components.0.fwhm",
                                  5.0, 70.0, 20000.0)
    assert us.bank is True


def test_a_banks_size_pair_is_registered_in_the_unit_it_holds():
    """Item 12.  On a bank ``lor_size`` holds K/L in Å⁻¹ and ``gauss_size``
    its square, so the table registers those units and not the schema's
    degrees; the strain pair is λ-free and keeps the schema's unit, and a
    constant-wavelength table is unchanged."""
    units = ParameterTable(silicon(), bank())._units
    assert units["phases.0.lor_size"] == "1/A"
    assert units["phases.0.gauss_size"] == "1/A^2"
    assert units["phases.0.lor_strain"] == "deg"
    assert units["phases.0.gauss_strain"] == "deg^2"
    cw = ParameterTable(silicon(), rx.Instrument.bragg_brentano())._units
    assert cw["phases.0.lor_size"] == "deg"
    assert cw["phases.0.gauss_size"] == "deg^2"


# ----------------------------------------------------------------------
# the size unit each arm reads (#1548's follow-up, ruled 2026-11-26)
# ----------------------------------------------------------------------
#: A Lorentzian size coefficient a Cu Kα fit can return: 0.005° at 1.5406 Å
#: is K/L = (π/180)·0.005/1.5406 = 5.66e-5 Å⁻¹, so a bank reading the stored
#: number as K/L broadens 88 times too much, and gives a plausible width.
LAB_LOR_SIZE_DEG = 0.005
CU_KA1 = 1.5406


def _one_stage(*paths: str) -> rx.RefinementPlan:
    return rx.RefinementPlan(stages=[rx.Stage("one", list(paths))])


def _cw_blank() -> PatternData:
    tt = np.arange(10.0, 100.0, 0.05)
    return PatternData(two_theta=tt.tolist(), intensity=[1.0] * len(tt))


def test_a_lab_refined_size_held_on_a_bank_is_refused_naming_the_conversion():
    """Rule 4's likeliest misuse: a ``Structure`` refined on lab X-rays, its
    size coefficient in degrees, put on a bank.  The bank reads the number as
    K/L in Å⁻¹, so the fit used to run on a wrong width without a word; now the
    call refuses before any work, naming the path and the conversion."""
    structure = silicon()
    structure.phases[0].scale.value = 12.0
    structure.phases[0].lor_size.value = LAB_LOR_SIZE_DEG
    assert structure.phases[0].lor_size.unit == "deg"
    with pytest.raises(ValueError, match=r"phases\.0\.lor_size = 0\.005") as err:
        rx.Refinement(structure, bank(), history=False).fit(
            _synthetic_pattern(), plan=_one_stage("phases.*.scale"))
    msg = str(err.value)
    assert "K/L = (π/180)·value/λ" in msg
    assert "unit to '1/A'" in msg


def test_a_gaussian_size_in_degrees_squared_is_refused_on_a_bank():
    """The Gaussian half of the same refusal: (K/L)², and its unit."""
    from rietx.model.forward_tof import compile_tof_model

    structure = silicon()
    structure.phases[0].gauss_size.value = 1.0e-4
    assert structure.phases[0].gauss_size.unit == "deg^2"
    with pytest.raises(ValueError, match=r"phases\.0\.gauss_size") as err:
        compile_tof_model(structure, bank(), _blank_bank())
    msg = str(err.value)
    assert "(K/L)² = (π/180)²·value/λ²" in msg
    assert "unit to '1/A^2'" in msg


def test_a_bank_refined_size_held_on_a_scan_is_refused_naming_the_conversion():
    """The mirror on a scan: a size stored as K/L, read as degrees, would be a
    width (180/π)·λ times too small.  The refusal does the arithmetic at this
    instrument's wavelength, which a constant-wavelength scan has."""
    from rietx.model.forward import compile_model

    k_over_l = (math.pi / 180.0) * LAB_LOR_SIZE_DEG / CU_KA1
    structure = silicon()
    structure.phases[0].lor_size = P(value=k_over_l, min=0.0, unit="1/A")
    cw = rx.Instrument.debye_scherrer(wavelength=CU_KA1)
    with pytest.raises(ValueError, match=r"phases\.0\.lor_size") as err:
        rx.Refinement(structure, cw, history=False).fit(
            _cw_blank(), plan=_one_stage("phases.*.scale"))
    msg = str(err.value)
    assert "(180/π)·value·λ" in msg
    assert f"{CU_KA1:g} Å" in msg and f"{LAB_LOR_SIZE_DEG:.4g} deg" in msg
    # the Gaussian half, at the compile
    gauss = silicon()
    gauss.phases[0].gauss_size = P(value=k_over_l ** 2, min=0.0, unit="1/A^2")
    with pytest.raises(ValueError, match=r"phases\.0\.gauss_size") as err:
        compile_model(gauss, cw, _cw_blank())
    assert "(180/π)²·value·λ²" in str(err.value)
    assert f"{LAB_LOR_SIZE_DEG ** 2:.4g} deg²" in str(err.value)


def test_a_zero_size_compiles_on_either_arm_whatever_its_unit():
    """Zero is no width in any unit, so neither arm refuses it; and a non-zero
    size in the arm's own unit compiles.  The control the refusals need: both
    tests above would pass against a guard that refused every size."""
    from rietx.model.forward import compile_model
    from rietx.model.forward_tof import compile_tof_model

    cw = rx.Instrument.debye_scherrer(wavelength=CU_KA1)
    for lor, gauss in (("deg", "deg^2"), ("1/A", "1/A^2")):
        s = silicon()
        s.phases[0].lor_size = P(value=0.0, min=0.0, unit=lor)
        s.phases[0].gauss_size = P(value=0.0, min=0.0, unit=gauss)
        compile_tof_model(s, bank(), _blank_bank())
        compile_model(s, cw, _cw_blank())
    on_bank = silicon()
    on_bank.phases[0].lor_size = P(value=1.5e-3, min=0.0, unit="1/A")
    on_bank.phases[0].gauss_size = P(value=1.0e-6, min=0.0, unit="1/A^2")
    compile_tof_model(on_bank, bank(), _blank_bank())
    on_scan = silicon()
    on_scan.phases[0].lor_size.value = LAB_LOR_SIZE_DEG
    on_scan.phases[0].gauss_size.value = 1.0e-4
    compile_model(on_scan, cw, _cw_blank())


def test_a_bank_fits_write_back_stores_the_size_in_the_unit_the_bank_reads():
    """The write-back half of the ruling.  A bank fit's refined size is K/L,
    and the ``Structure`` it hands back says so, so refitting it on the bank
    runs and holding it on a scan is refused.  Before this, the size came back
    labelled ``deg`` with a K/L in it."""
    from rietx.model.forward import compile_model
    from rietx.model.forward_tof import compile_tof_model

    grid = np.arange(TOF_LO, TOF_HI + 0.5 * TOF_STEP, TOF_STEP)
    blank = PatternData(intensity_basis="density", tof=grid.tolist(),
                        intensity=[1.0] * len(grid))
    gen = silicon()
    gen.phases[0].scale.value = 12.0
    gen.phases[0].lor_size = P(value=1.5e-3, min=0.0, unit="1/A")
    ins = bank()
    ins.background.coefficients[0].value = 40.0
    model = compile_tof_model(gen, ins, blank)
    table = ParameterTable(gen, ins)
    y = np.asarray(model.evaluate(table.decode(table.x0())), dtype=np.float64)
    data = PatternData(
        intensity_basis="density", tof=grid.tolist(),
        intensity=np.random.default_rng(1548).poisson(
            np.maximum(y, 0.0)).astype(np.float64).tolist())

    start = silicon()
    start.phases[0].scale.value = 12.0
    assert start.phases[0].lor_size.unit == "deg"
    ref = rx.Refinement(start, ins, history=False)
    plan = rx.RefinementPlan(stages=[
        rx.Stage("scale_bkg", ["phases.*.scale", "instrument.background.c*"]),
        rx.Stage("size", ["phases.*.lor_size"])])
    result = ref.fit(data, plan=plan)
    assert result.usable
    refined = ref.structure.phases[0]
    assert refined.lor_size.value > 0.0
    assert refined.lor_size.unit == "1/A"
    assert refined.gauss_size.unit == "1/A^2"
    # the strain pair is λ-free and keeps the schema's unit
    assert refined.lor_strain.unit == "deg"
    # refitting the bank's own answer on the bank is not refused
    assert rx.Refinement(ref.structure, ins, history=False).fit(
        data, plan=_one_stage("phases.*.scale")).usable
    # and the same answer on a scan is
    with pytest.raises(ValueError, match=r"phases\.0\.lor_size"):
        compile_model(ref.structure,
                      rx.Instrument.debye_scherrer(wavelength=CU_KA1),
                      _cw_blank())


def test_a_scan_fit_that_follows_the_refusals_zero_remedy_comes_back_in_degrees():
    """The scan mirror of the write-back test (Yue's round 1 on #1942, item 1).

    The scan's refusal offers "set its value to 0 to refine the size from zero
    on this pattern".  A size stored as 0 in ``1/A`` that a scan then refines
    came back labelled ``1/A`` with degrees in it, so the closing compile
    refused the fit's own answer.  Each arm now registers its own unit, so the
    zero relabel runs both ways: the answer comes back in ``deg`` and refits.
    """
    from rietx.model.forward import compile_model
    from rietx.params.vector import ParameterTable

    ins = rx.Instrument.debye_scherrer(wavelength=CU_KA1)
    blank = _cw_blank()
    gen = silicon()
    gen.phases[0].scale.value = 12.0
    gen.phases[0].lor_size = P(value=0.08, min=0.0)
    ins.background.coefficients[0].value = 40.0
    table = ParameterTable(gen, ins)
    y = np.asarray(compile_model(gen, ins, blank).evaluate(table.decode(table.x0())),
                   dtype=np.float64)
    data = PatternData(two_theta=blank.two_theta,
                       intensity=np.random.default_rng(1942).poisson(
                           np.maximum(y, 0.0)).astype(np.float64).tolist())

    start = silicon()
    start.phases[0].scale.value = 12.0
    start.phases[0].lor_size = P(value=0.0, min=0.0, unit="1/A")
    ref = rx.Refinement(start, ins, history=False)
    plan = rx.RefinementPlan(stages=[
        rx.Stage("scale_bkg", ["phases.*.scale", "instrument.background.c*"]),
        rx.Stage("size", ["phases.*.lor_size"])])
    assert ref.fit(data, plan=plan).usable
    refined = ref.structure.phases[0]
    assert refined.lor_size.value > 0.0 and refined.lor_size.unit == "deg"
    assert refined.gauss_size.unit == "deg^2"
    assert rx.Refinement(ref.structure, ins, history=False).fit(
        data, plan=_one_stage("phases.*.scale")).usable


def test_a_two_theta_reader_refuses_a_bank_and_reads_no_curve_as_empty():
    """Item 13.  ``two_theta`` defaults to ``None`` now, and
    ``np.asarray(None, dtype=float)`` is a one-element NaN array, so a
    reader's size guard passed and it ran on a NaN grid.  Every 2θ reader
    now goes through ``require_two_theta_grid``: empty for a result with no
    curve, a refusal naming the entry point for a bank."""
    from rietx.report.layer0 import build_layer0
    from rietx.report.localisation import cumulative_delta_chi2
    from rietx.schemas.results import require_two_theta_grid

    bare = _bare_result()
    assert np.asarray(None, dtype=float).size == 1       # the trap itself
    grid = require_two_theta_grid(bare, "here")
    assert grid.size == 0 and grid.dtype == np.float64
    with pytest.raises(ValueError, match="no pattern arrays"):
        build_layer0(bare)              # was a TypeError on len() of a NaN
    with pytest.raises(ValueError, match="carry no curves"):
        cumulative_delta_chi2(bare, bare)

    bank_result = _bare_result(tof=[1000.0, 1005.0], y_obs=[1.0, 2.0],
                               y_calc=[1.0, 2.0], sigma=[1.0, 1.0])
    with pytest.raises(ValueError, match=r"cumulative_delta_chi2\(\)|"
                                         r"Δχ² localisation"):
        cumulative_delta_chi2(bank_result, bank_result)
    with pytest.raises(ValueError, match=r"here reads a fit's abscissa as 2θ"):
        require_two_theta_grid(bank_result, "here")


def test_the_recipe_fit_profile_refuses_a_bank_by_name(tof_fit, tmp_path):
    """Item 13, a reader with 2θ arithmetic (d from 2θ and the primary
    wavelength): on a bank it reached ``source.lines[0]``, which a bank's
    source does not have, and wrote a NaN column for a curve-less result."""
    from rietx.io.recipe import _write_fit_profile

    ref, result = tof_fit
    with pytest.raises(ValueError, match=r"write_recipe_tables\(\) reads a "
                                         r"fit's abscissa as 2θ"):
        _write_fit_profile(ref, result, tmp_path)
    # the public verb refuses before writing anything: its peak list reads
    # each row's 2θ, which a bank's row does not have (#1985)
    from rietx.io.recipe import write_recipe_tables

    with pytest.raises(ValueError, match=r"write_recipe_tables\(\) reads a "
                                         r"fit's abscissa as 2θ"):
        write_recipe_tables(ref, tmp_path / "tables")
    assert not (tmp_path / "tables").exists()


def _two_si_phases(s0: float, s1: float) -> Structure:
    """Two silicons of different cells, so Z·M is equal and Z·M·V is not."""
    st = silicon()
    second = silicon(a=5.6).phases[0].model_copy(update={"name": "Si-b"})
    st.phases.append(second)
    st.phases[0].scale.value, st.phases[1].scale.value = s0, s1
    return st


def _two_phase_pattern(basis: str = "density") -> PatternData:
    """A bank of :func:`_two_si_phases` at scales 12 and 6, with noise."""
    from rietx.model.forward_tof import compile_tof_model

    grid = np.arange(TOF_LO, TOF_HI + 0.5 * TOF_STEP, TOF_STEP)
    blank = PatternData(intensity_basis=basis, tof=grid.tolist(),
                        intensity=[1.0] * len(grid))
    gen, ins = _two_si_phases(12.0, 6.0), bank()
    ins.background.coefficients[0].value = 40.0
    table = ParameterTable(gen, ins)
    y = np.asarray(compile_tof_model(gen, ins, blank).evaluate(table.decode(table.x0())))
    noisy = np.random.default_rng(3).poisson(np.maximum(y, 0.0)).astype(np.float64)
    return PatternData(intensity_basis=basis, tof=grid.tolist(),
                       intensity=noisy.tolist(),
                       sigma=np.sqrt(np.maximum(noisy, 1.0)).tolist())


def _scale_and_background() -> rx.RefinementPlan:
    return rx.RefinementPlan(stages=[
        rx.Stage("scale_bkg", ["phases.*.scale", "instrument.background.c*"])])


def test_a_two_phase_bank_builds_its_result():
    """A bank holding two measured phases reaches the QPA screens, and
    ``QPA_INTENSITY_FACTOR`` (WP-2107) read the 2θ range (``model.tt``,
    which raises on a bank) before asking whether any phase carries an
    ``intensity_factor``, so every two-phase bank fit raised building its
    result (#2073).  A bank builds no peak equation, so the screen is silent
    there, and the fit returns both fractions.

    They are checked against the generating scales.  Both phases are Si with
    Z·M equal, so W₀ = S₀V₀/(S₀V₀ + S₁V₁)."""
    result = rx.Refinement(_two_si_phases(8.0, 8.0), bank()).fit(
        _two_phase_pattern(), plan=_scale_and_background(), telemetry=False)
    assert result.qpa is not None and len(result.qpa.phases) == 2
    s0v0, s1v1 = 12.0 * A_GEN ** 3, 6.0 * 5.6 ** 3
    assert [p.weight_fraction for p in result.qpa.phases] == pytest.approx(
        [s0v0 / (s0v0 + s1v1), s1v1 / (s0v0 + s1v1)], abs=5e-3)
    assert "QPA_INTENSITY_FACTOR" not in {d.code for d in result.diagnostics}


@pytest.mark.parametrize("history", [False, True])
@pytest.mark.parametrize("basis", ["density", "counts"])
def test_a_banks_fractions_at_the_fits_values_are_the_fits(basis, history):
    """WP-2328: ``qpa(data)`` serves a bank.  Equal to the fit's own, never
    close, and the fit's covariance gives the fit's esds."""
    data = _two_phase_pattern(basis)
    ref = rx.Refinement(_two_si_phases(8.0, 8.0), bank(), history=history)
    before = ref.qpa(data)
    assert ref.result_ is None and before.phases[0].weight_fraction_stderr is None
    fitted = ref.fit(data, plan=_scale_and_background(), telemetry=False)
    ours = ref.qpa(data, scale_cov=fitted.qpa.scale_cov)
    assert ref.result_ is fitted
    for name in ("weight_fraction", "weight_fraction_stderr", "mole_fraction",
                 "zmv", "scale"):
        got = [getattr(p, name) for p in ours.phases]
        assert None not in got
        assert got == [getattr(p, name) for p in fitted.qpa.phases], name
    # a bank states no wavelength, so no absorption between grains to correct:
    # the fields are None and the record says why, as the fit's does
    for phase in ref.structure.phases:
        phase.particle_radius_um = 5.0
    skipped = ref.qpa(data)
    assert skipped.microabsorption is None
    assert "no wavelength" in skipped.microabsorption_skipped


def test_a_banks_fractions_count_the_phases_with_a_line_in_the_range():
    """Unasked, the range is the last fit's, as ``evaluate`` reads it: a phase
    that fit could not see has no fraction here either."""
    data = _two_phase_pattern()
    # 111 of silicon (d = 3.14 Å) is in this range, and no line of a cell of 4.9 Å
    limits = tuple(DIFC_GEN * d + TZERO_GEN for d in (3.05, 3.4))
    structure = silicon()
    structure.phases.append(
        silicon(a=4.9).phases[0].model_copy(update={"name": "Si-b"}))
    ref = rx.Refinement(structure, bank())
    fitted = ref.fit(data, tof_limits=limits, plan=_scale_and_background(),
                     telemetry=False)
    assert fitted.qpa.unmeasured_phases == ["Si-b"]
    ours = ref.qpa(data)
    assert ours.unmeasured_phases == ["Si-b"]
    assert [p.weight_fraction for p in ours.phases] == [
        p.weight_fraction for p in fitted.qpa.phases]
    whole = (TOF_LO, TOF_HI)
    assert ref.qpa(data, tof_limits=whole).unmeasured_phases == []
    d = tuple(ref.instrument.source.d_from_tof(np.asarray(limits)))
    assert ref.qpa(data, d_limits=d).unmeasured_phases == ["Si-b"]
    for call in (ref.qpa, ref.background):
        with pytest.raises(ValueError, match="is a window in degrees 2θ"):
            call(data, two_theta_limits=(20.0, 120.0))
    empty = tuple(DIFC_GEN * d + TZERO_GEN for d in (3.7, 4.0))
    with pytest.raises(ValueError, match=r"lies in the data's range .* µs\. Pass"):
        ref.qpa(data, tof_limits=empty)


@pytest.mark.parametrize("limits", [None, (12000.0, 40000.0)])
@pytest.mark.parametrize("basis", ["density", "counts"])
def test_a_banks_background_is_the_fits(basis, limits):
    """WP-2328: ``background(data)`` serves a bank, before a fit and after."""
    data = _synthetic_pattern().model_copy(update={"intensity_basis": basis})
    ref = rx.Refinement(*_start_models())
    assert ref.background(data).tolist() == ref.evaluate(data).y_background
    assert ref.result_ is None
    window = {} if limits is None else {"tof_limits": limits}
    fitted = ref.fit(data, plan=_tof_plan(), telemetry=False, **window)
    assert ref.background(data, **window).tolist() == fitted.y_background
    # a bare array of flight times: the background asks no intensity basis
    twin = rx.Refinement(ref.structure, ref.instrument)
    assert twin.background(np.array(fitted.tof)).tolist() == fitted.y_background
    # the whole pattern is evaluated unless a range is given
    assert len(ref.background(data)) == len(data.tof)
    for grid in (None, np.array(data.tof)):
        with pytest.raises(ValueError, match=r"Pass the pattern: ref\.background"):
            ref.background(grid, tof_limits=(12000.0, 40000.0))
