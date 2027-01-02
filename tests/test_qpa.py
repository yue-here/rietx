"""Quantitative phase analysis (Hill & Howard ZMV weight fractions).

Reference masses (IUPAC standard atomic weights, via gemmi):
La 138.905, B 10.811, Ca 40.078, F 18.998 g/mol.
"""

import math
from pathlib import Path

import numpy as np
import pytest

from rietx import (
    Atom,
    Cell,
    Instrument,
    Parameter,
    PatternData,
    Phase,
    Refinement,
    Structure,
)
from rietx.crystallography.attenuation import (
    linear_attenuation,
    mass_attenuation,
    total_cross_section,
)
from rietx.model.forward import compile_model
from rietx.optimize.qpa import (
    atomic_weight,
    brindley_correction,
    brindley_tau,
    phase_zmv,
    weight_fractions,
)
from rietx.params.vector import ParameterTable
from rietx.schemas.common import Provenance
from rietx.schemas.instrument import BackgroundChebyshev
from rietx.schemas.results import (
    PhaseQuantity,
    QuantitativePhaseAnalysis,
    RefinementResult,
    Statistics,
)

from .test_schemas import make_lab6


def _caf2_phase() -> Phase:
    return Phase(
        name="CaF2", space_group="F m -3 m", cell=Cell.cubic(5.4631),
        atoms=[
            Atom(label="Ca", species="Ca2+", x=Parameter(value=0.0),
                 y=Parameter(value=0.0), z=Parameter(value=0.0)),
            Atom(label="F", species="F1-", x=Parameter(value=0.25),
                 y=Parameter(value=0.25), z=Parameter(value=0.25)),
        ],
    )


def _atoms(phase: Phase):
    return [(a.species, a.x.value, a.y.value, a.z.value, a.occ.value)
            for a in phase.atoms]


def test_atomic_weight_strips_charge():
    assert math.isclose(atomic_weight("La"), 138.905, abs_tol=0.1)
    assert math.isclose(atomic_weight("Ca2+"), 40.078, abs_tol=0.1)
    assert math.isclose(atomic_weight("F1-"), 18.998, abs_tol=0.1)
    with pytest.raises(ValueError):
        atomic_weight("Zz")


def test_atomic_weight_valence_species():
    # Waasmaier-Kirfel valence keys: a greedy 2-letter parse would read "Cval"
    # as the non-element "Cv"; the fallback must resolve C and Si.
    assert math.isclose(atomic_weight("Cval"), 12.011, abs_tol=0.1)
    assert math.isclose(atomic_weight("Siva"), 28.085, abs_tol=0.1)


def test_the_species_parser_is_crystallographys_and_qpa_re_exports_it():
    """One parser, in a module that needs nothing of rietx (#590 review).

    The structure viewer and the geometry read a species with it; living in
    ``optimize.qpa`` it pulled qpa's schemas and attenuation tables across
    WP-1505's split.  ``optimize.qpa.element_symbol`` still answers, as the
    same function.
    """
    import ast
    import inspect

    from rietx.crystallography import species
    from rietx.optimize import qpa

    assert qpa.element_symbol is species.element_symbol
    assert qpa._parse_species is species._parse_species
    tree = ast.parse(inspect.getsource(species))
    imported = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import)
                for a in n.names}
    imported |= {n.module.split(".")[0] for n in ast.walk(tree)
                 if isinstance(n, ast.ImportFrom) and n.module and not n.level}
    relative = [n for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.level]
    assert imported <= {"__future__", "re", "gemmi"} and not relative


def test_zmv_lab6():
    phase = make_lab6().phases[0]
    zmv = phase_zmv(phase.space_group, phase.cell.lengths_angles(), _atoms(phase))
    # LaB6: La on 1a (mult 1) + B on 6f (mult 6); one formula unit per cell.
    assert zmv.z == 1
    assert math.isclose(zmv.cell_mass, 138.905 + 6 * 10.811, abs_tol=0.5)
    assert math.isclose(zmv.molar_mass, zmv.cell_mass, rel_tol=1e-12)
    assert math.isclose(zmv.cell_volume, 4.1566 ** 3, rel_tol=1e-6)
    assert math.isclose(zmv.zmv, zmv.cell_mass * zmv.cell_volume, rel_tol=1e-12)


def test_zmv_caf2():
    phase = _caf2_phase()
    zmv = phase_zmv(phase.space_group, phase.cell.lengths_angles(), _atoms(phase))
    # CaF2: Ca on 4a (mult 4) + F on 8c (mult 8); four formula units per cell.
    assert zmv.z == 4
    assert math.isclose(zmv.cell_mass, 4 * 40.078 + 8 * 18.998, abs_tol=0.5)
    assert math.isclose(zmv.molar_mass, 40.078 + 2 * 18.998, abs_tol=0.5)
    assert math.isclose(zmv.cell_volume, 5.4631 ** 3, rel_tol=1e-6)


def test_zmv_partial_occupancy_falls_back_to_one_formula_unit():
    phase = _caf2_phase()
    phase.atoms[1].occ.value = 0.3  # F count 0.3·8 = 2.4 → composition does not reduce
    zmv = phase_zmv(phase.space_group, phase.cell.lengths_angles(), _atoms(phase))
    assert zmv.z == 1
    assert math.isclose(zmv.molar_mass, zmv.cell_mass, rel_tol=1e-12)
    assert math.isclose(zmv.cell_mass, 4 * 40.078 + 0.3 * 8 * 18.998, abs_tol=0.5)


def test_an_occupancy_within_two_percent_of_one_is_a_full_site():
    """The full-site window is 1 ± 0.02: LaB6 with La at 0.985 reads as whole
    formula units, and at 0.975 or 1.025 as a partly occupied site."""
    phase = make_lab6().phases[0]
    partial = {}
    for occ in (0.975, 0.985, 1.015, 1.025):
        phase.atoms[0].occ.value = occ
        zmv = phase_zmv(phase.space_group, phase.cell.lengths_angles(), _atoms(phase))
        partial[occ] = zmv.partial_sites
        assert zmv.z_resolved is (not zmv.partial_sites)
    assert partial == {0.975: (("La", 0.975),), 0.985: (), 1.015: (),
                       1.025: (("La", 1.025),)}


def test_weight_fractions_no_covariance():
    # Two phases, equal Z·M·V, scales 3:1 → fractions 0.75/0.25.
    w, sc, si = weight_fractions([100.0, 100.0], [3.0, 1.0])
    assert np.allclose(w, [0.75, 0.25])
    assert sc is None and si is None


def test_weight_fractions_zero_covariance_reports_none():
    # An all-zero scale block (no scale was freed) is absence of information,
    # not σ(W) = 0.
    w, sc, si = weight_fractions([100.0, 100.0], [1.0, 1.0], np.zeros((2, 2)))
    assert np.allclose(w, [0.5, 0.5])
    assert sc is None and si is None


def test_weight_fractions_zero_scales_raises():
    with pytest.raises(ValueError):
        weight_fractions([100.0, 100.0], [0.0, 0.0], np.eye(2))


def test_weight_fractions_correlated_differs_from_independent():
    # Strongly (positively) correlated scales: the correlated ratio propagation
    # partly cancels, so σ_corr must differ from the naive independent σ.
    scale_cov = np.array([[4.0, 3.5], [3.5, 4.0]])
    w, sigma_corr, sigma_indep = weight_fractions([100.0, 100.0], [1.0, 1.0], scale_cov)
    assert np.allclose(w, [0.5, 0.5])
    assert not np.allclose(sigma_corr, sigma_indep)
    assert np.all(sigma_corr < sigma_indep)  # positive correlation shrinks σ(W)


def test_physical_covariance_block_diagonal_matches_stderr():
    from rietx import Instrument
    from rietx.params.vector import ParameterTable

    structure = make_lab6()
    structure.phases.append(_caf2_phase())
    table = ParameterTable(structure, Instrument.debye_scherrer(wavelength=1.5406))
    table.set_vary(["phases.*.scale"], True)
    theta = table.x0()
    free = table.free_paths
    i0, i1 = free.index("phases.0.scale"), free.index("phases.1.scale")
    corr = np.eye(len(theta))
    corr[i0, i1] = corr[i1, i0] = 0.7
    stderr_internal = np.full(len(theta), 0.3)

    esds = table.stderr_physical(theta, stderr_internal, corr)
    cov = table.physical_covariance(theta, stderr_internal, corr,
                                    ["phases.0.scale", "phases.1.scale"])
    # The block's diagonal is exactly the reported per-parameter esds squared,
    # so QPA σ(W) inherits the same conditioning by construction.
    assert math.isclose(math.sqrt(cov[0, 0]), esds["phases.0.scale"], rel_tol=1e-9)
    assert math.isclose(math.sqrt(cov[1, 1]), esds["phases.1.scale"], rel_tol=1e-9)
    assert cov[0, 1] != 0.0  # scales are correlated off the diagonal


def _qpa_fixture() -> QuantitativePhaseAnalysis:
    from rietx.schemas.results import MicroabsorptionCorrection

    return QuantitativePhaseAnalysis(phases=[
        PhaseQuantity(name="LaB6", weight_fraction=0.6, weight_fraction_stderr=0.01,
                      scale=2.0, z=1, molar_mass=203.77, cell_mass=203.77,
                      cell_volume=71.82, zmv=14634.9,
                      weight_fraction_corrected=0.62, brindley_tau=0.97,
                      mu_cm=1136.0, mu_r=0.045, particle_radius_um=0.4),
        PhaseQuantity(name="CaF2", weight_fraction=0.4, weight_fraction_stderr=None,
                      scale=1.0, z=4, molar_mass=78.07, cell_mass=312.30,
                      cell_volume=163.05, zmv=50920.0,
                      weight_fraction_corrected=0.38, brindley_tau=1.02,
                      mu_cm=304.0, mu_r=0.012, particle_radius_um=0.4),
    ], microabsorption=MicroabsorptionCorrection(wavelength=1.5406,
                                                 mu_mean_cm=700.0))


def test_qpa_json_round_trip():
    qpa = _qpa_fixture()
    assert QuantitativePhaseAnalysis.model_validate_json(qpa.model_dump_json()) == qpa


# -- compute_qpa microabsorption wiring -----------------------------------

def _two_phase_decoded(radii):
    from rietx.optimize.qpa import compute_qpa

    structure = make_lab6()
    structure.phases.append(_caf2_phase())
    for phase, r in zip(structure.phases, radii, strict=True):
        phase.particle_radius_um = r
    table = ParameterTable(structure, Instrument.debye_scherrer(wavelength=1.5406))
    return structure, table.decode(table.x0()), compute_qpa


def test_compute_qpa_brindley_applied():
    structure, values, compute_qpa = _two_phase_decoded([0.4, 0.4])
    qpa = compute_qpa(structure, values, wavelength=1.5406)
    base = compute_qpa(structure, values, wavelength=None)
    assert qpa.microabsorption is not None and qpa.microabsorption_skipped is None
    rows = {r.name: r for r in qpa.phases}
    la, ca = rows["LaB6"], rows["CaF2"]
    # uncorrected numbers are untouched by the correction...
    assert [r.weight_fraction for r in qpa.phases] == \
           [r.weight_fraction for r in base.phases]
    # ...and the corrected ones move the absorbing phase (LaB6, µ≈1136/cm) up
    assert la.brindley_tau < 1.0 < ca.brindley_tau
    assert la.weight_fraction_corrected > la.weight_fraction
    assert ca.weight_fraction_corrected < ca.weight_fraction
    assert math.isclose(sum(r.weight_fraction_corrected for r in qpa.phases), 1.0,
                        abs_tol=1e-12)
    assert 1080.0 < la.mu_cm < 1180.0 and 290.0 < ca.mu_cm < 315.0
    assert math.isclose(la.mu_r, la.mu_cm * 0.4e-4, rel_tol=1e-12)
    assert ca.mu_cm < qpa.microabsorption.mu_mean_cm < la.mu_cm


def test_compute_qpa_brindley_skipped_partial_radii():
    structure, values, compute_qpa = _two_phase_decoded([0.4, None])
    qpa = compute_qpa(structure, values, wavelength=1.5406)
    assert qpa.microabsorption is None
    assert "CaF2" in qpa.microabsorption_skipped
    assert all(r.weight_fraction_corrected is None for r in qpa.phases)


def test_compute_qpa_brindley_skipped_no_wavelength():
    structure, values, compute_qpa = _two_phase_decoded([0.4, 0.4])
    qpa = compute_qpa(structure, values, wavelength=None)
    assert qpa.microabsorption is None
    assert "wavelength" in qpa.microabsorption_skipped


def test_compute_qpa_brindley_skipped_mu_unavailable():
    structure, values, compute_qpa = _two_phase_decoded([0.4, 0.4])
    qpa = compute_qpa(structure, values, wavelength=13.0)  # outside 2-120 keV
    assert qpa.microabsorption is None
    assert "attenuation unavailable" in qpa.microabsorption_skipped


def test_compute_qpa_no_radii_stays_silent():
    structure, values, compute_qpa = _two_phase_decoded([None, None])
    qpa = compute_qpa(structure, values, wavelength=1.5406)
    assert qpa.microabsorption is None and qpa.microabsorption_skipped is None


# -- a phase with no reflection in the fitted range (WP-1958, #954) ---------

def _three_phase_decoded(radii):
    from rietx.optimize.qpa import compute_qpa

    structure = make_lab6()
    structure.phases.append(_caf2_phase())
    extra = _caf2_phase()
    extra.name = "CaF2_out"
    structure.phases.append(extra)
    for phase, r in zip(structure.phases, radii, strict=True):
        phase.particle_radius_um = r
    table = ParameterTable(structure, Instrument.debye_scherrer(wavelength=1.5406))
    return structure, table.decode(table.x0()), compute_qpa


def test_an_unmeasured_phase_has_no_fraction_and_leaves_the_sum():
    """Absent rather than zero, and the others are fractions of the phases
    seen: exactly the fractions the model without it gives."""
    structure, values, compute_qpa = _three_phase_decoded([None] * 3)
    qpa = compute_qpa(structure, values, unmeasured=[2])
    seen, _, compute = _two_phase_decoded([None, None])
    two = compute(seen, values)
    assert qpa.phases[2].weight_fraction is None
    assert qpa.phases[2].weight_fraction_stderr is None
    assert qpa.phases[2].scale == values["phases.2.scale"]   # the row stays
    assert [r.weight_fraction for r in qpa.phases[:2]] == \
           [r.weight_fraction for r in two.phases]
    assert qpa.unmeasured_phases == ["CaF2_out"]
    # the positive arm: every phase counted, the same call gives three numbers
    full = compute_qpa(structure, values)
    assert all(r.weight_fraction is not None for r in full.phases)
    assert full.unmeasured_phases == []
    assert full.phases[0].weight_fraction < qpa.phases[0].weight_fraction


def test_brindley_is_skipped_with_an_unmeasured_phase():
    """τ compares each phase's µ with the mixture's volume-mean µ̄, which
    needs every phase's fraction: with one absent the correction cannot run,
    and says so rather than averaging over the phases seen."""
    structure, values, compute_qpa = _three_phase_decoded([0.4, 0.4, 0.4])
    qpa = compute_qpa(structure, values, wavelength=1.5406, unmeasured=[2])
    assert qpa.microabsorption is None
    assert "CaF2_out" in qpa.microabsorption_skipped
    assert all(r.weight_fraction_corrected is None for r in qpa.phases)
    # the positive arm: every phase measured, the same radii run it
    full = compute_qpa(structure, values, wavelength=1.5406)
    assert full.microabsorption is not None and full.microabsorption_skipped is None


def test_the_skipped_brindley_advice_follows_its_reason():
    """With radii supplied and a phase unmeasured, "supply particle_radius_um"
    points the wrong way: the advice is the range or the phase (#1103).  The
    positive arm, a phase missing its radius, keeps the old advice."""
    from rietx.optimize.qpa import microabsorption_diagnostics

    structure, values, compute_qpa = _three_phase_decoded([0.4, 0.4, 0.4])
    qpa = compute_qpa(structure, values, wavelength=1.5406, unmeasured=[2])
    (diag,) = microabsorption_diagnostics(qpa)
    assert diag.code == "MICROABSORPTION_SKIPPED"
    assert "Widen the fitted range" in diag.suggestion
    assert "CaF2_out" in diag.suggestion
    assert "particle_radius_um" not in diag.suggestion.replace(
        "the radii were supplied", "")
    structure, values, compute_qpa = _three_phase_decoded([0.4, None, 0.4])
    qpa = compute_qpa(structure, values, wavelength=1.5406)
    (diag,) = microabsorption_diagnostics(qpa)
    assert diag.suggestion.startswith("Supply particle_radius_um")


def test_the_skipped_brindley_advice_names_a_phase_still_missing_its_radius():
    """One radius is enough to record the skip, so "the radii were supplied"
    was said of a model with a phase still missing its radius (#1103, round
    2).  The message and the advice name that phase; the positive arm, every
    radius given, still says the radii were supplied."""
    from rietx.optimize.qpa import microabsorption_diagnostics

    structure, values, compute_qpa = _three_phase_decoded([0.4, None, 0.4])
    qpa = compute_qpa(structure, values, wavelength=1.5406, unmeasured=[2])
    (diag,) = microabsorption_diagnostics(qpa, structure)
    assert "radii were supplied" not in diag.suggestion
    assert diag.suggestion.endswith("Supply particle_radius_um on CaF2 too.")
    assert diag.message.endswith("No particle_radius_um on phase(s) CaF2 either.")
    structure, values, compute_qpa = _three_phase_decoded([0.4, 0.4, 0.4])
    qpa = compute_qpa(structure, values, wavelength=1.5406, unmeasured=[2])
    (diag,) = microabsorption_diagnostics(qpa, structure)
    assert diag.suggestion.endswith("The radii were supplied.")
    assert "either" not in diag.message


@pytest.mark.parametrize("kw", [
    dict(wavelength=None),                                  # a time-of-flight bank
    dict(wavelength=1.5406, source_kind="neutron_tof"),     # no table for the source
    dict(wavelength=500.0),                                 # outside the table
])
def test_a_skip_no_radius_can_fix_says_to_quote_the_fractions_uncorrected(kw):
    """Every radius given, and the correction still cannot run (WP-2350).

    The advice used to say "supply particle_radius_um on every phase, and use
    a wavelength inside the attenuation tables" whatever the reason, which
    names an act a time-of-flight bank cannot take.  With every radius given
    the skip is one no act of the caller's mends, so the advice is to quote
    the fractions uncorrected.  The positive arm, a phase without a radius,
    names that phase, whatever else would have skipped it next.
    """
    from rietx.optimize.qpa import microabsorption_diagnostics

    structure, values, compute_qpa = _two_phase_decoded([0.4, 0.4])
    qpa = compute_qpa(structure, values, **kw)
    (diag,) = microabsorption_diagnostics(qpa, structure)
    assert diag.code == "MICROABSORPTION_SKIPPED"
    assert diag.suggestion == "Quote the fractions uncorrected, with that caveat."
    structure, values, compute_qpa = _two_phase_decoded([0.4, None])
    qpa = compute_qpa(structure, values, **kw)
    (diag,) = microabsorption_diagnostics(qpa, structure)
    assert diag.suggestion == "Supply particle_radius_um on CaF2 too."
    # with no model to read, the advice cannot tell the two apart
    (diag,) = microabsorption_diagnostics(qpa)
    assert "particle_radius_um" in diag.suggestion
    assert "uncorrected" in diag.suggestion


def test_a_lone_phase_seen_is_whole_by_definition_with_no_esd():
    structure, values, compute_qpa = _three_phase_decoded([None] * 3)
    cov = np.diag([1e-10, 1e-10])
    qpa = compute_qpa(structure, values, cov[:1, :1], unmeasured=[1, 2])
    assert qpa.phases[0].weight_fraction == 1.0
    assert qpa.phases[0].weight_fraction_stderr is None
    assert qpa.unmeasured_phases == ["CaF2", "CaF2_out"]


_FRACTION_ESDS = ("weight_fraction_stderr", "mole_fraction_stderr",
                  "mole_fraction_formula_unit_stderr")


def _esds(qpa):
    return [[getattr(r, name) for r in qpa.phases] for name in _FRACTION_ESDS]


def test_the_only_phase_of_a_model_has_no_esd():
    """1.0 whatever its scale does, so σ = 0 was a definition read as a
    measurement (#1600, item 5)."""
    from rietx.optimize.qpa import compute_qpa, weight_fractions

    structure = make_lab6()
    table = ParameterTable(structure, Instrument.debye_scherrer(wavelength=1.5406))
    qpa = compute_qpa(structure, table.decode(table.x0()), np.array([[1e-10]]))
    assert qpa.phases[0].weight_fraction == qpa.phases[0].mole_fraction == 1.0
    assert _esds(qpa) == [[None]] * 3
    assert qpa.weight_fraction_covariance is None
    # the scale's own variance was measured and stays on the record
    assert qpa.scale_cov == [[1e-10]]
    assert weight_fractions([2.0], [3.0], [[1e-2]])[1:] == (None, None)


@pytest.mark.parametrize("ratio", [0.01, 0.3, 1.0, 1.4, 7.0, 400.0])
def test_phases_tied_to_each_other_have_no_esd(ratio):
    """S₁ = r·S₀ moves both scales and no fraction: J·Cov·Jᵀ cancels to zero or
    to roundoff, which ``write_qpa_table`` printed as 6.2e-19."""
    from rietx.io.exporters import qpa_table_csv

    structure, values, compute_qpa = _two_phase_decoded([None, None])
    s0 = values["phases.0.scale"]
    values = {**values, "phases.1.scale": ratio * s0}
    column = np.array([1.0, ratio])
    qpa = compute_qpa(structure, values, np.outer(column, column) * (0.013 * s0) ** 2)
    assert 0.0 < qpa.phases[0].weight_fraction < 1.0
    assert _esds(qpa) == [[None, None]] * 3
    assert qpa.weight_fraction_covariance is None
    for row, line in zip(qpa.phases, qpa_table_csv(qpa).splitlines()[-2:], strict=True):
        assert line.split(",")[:3] == [row.name, line.split(",")[1], ""]


def test_a_mixture_with_one_free_ratio_keeps_every_esd():
    """Phases 0 and 1 tied, phase 2 free: no fraction is the tie's alone.  Nor is
    one whose scales are merely correlated, however closely a fit gets."""
    structure, values, compute_qpa = _three_phase_decoded([None] * 3)
    s = [values[f"phases.{k}.scale"] for k in range(3)]
    values = {**values, "phases.1.scale": 2.0 * s[0]}
    c = np.array([[1.0, 0.0], [2.0, 0.0], [0.0, 1.0]])
    free = np.diag([(0.01 * s[0]) ** 2, (0.02 * s[2]) ** 2])
    qpa = compute_qpa(structure, values, c @ free @ c.T)
    assert all(v is not None and v > 1e-5 for esds in _esds(qpa) for v in esds)
    # a tie with an offset moves the two scales out of proportion
    structure, values, compute_qpa = _two_phase_decoded([None, None])
    s = np.array([values["phases.0.scale"], values["phases.1.scale"]])
    offset = compute_qpa(structure, {**values, "phases.1.scale": 1.5 * s[0]},
                         np.ones((2, 2)) * (0.01 * s[0]) ** 2)
    assert all(v is not None and v > 1e-5 for esds in _esds(offset) for v in esds)
    cov = np.array([[1.0, 1 - 1e-9], [1 - 1e-9, 1.0]]) * np.outer(0.01 * s, 0.01 * s)
    assert all(v is not None for esds in _esds(compute_qpa(structure, values, cov))
               for v in esds)


def test_a_fraction_that_is_zero_by_definition_has_no_esd_beside_measured_ones():
    """A phase whose scale is fixed at zero: 0 % whatever the others do.  Its
    row and column of the covariance hold no number, and the others keep theirs."""
    structure, values, compute_qpa = _three_phase_decoded([None] * 3)
    values = {**values, "phases.2.scale": 0.0}
    cov = np.diag([(0.01 * values["phases.0.scale"]) ** 2,
                   (0.01 * values["phases.1.scale"]) ** 2, 0.0])
    qpa = compute_qpa(structure, values, cov)
    assert qpa.phases[2].weight_fraction == 0.0
    for first, second, third in _esds(qpa):
        assert first == pytest.approx(second) and first > 0.0 and third is None
    matrix = qpa.weight_fraction_covariance
    assert matrix[2] == [None] * 3 and [row[2] for row in matrix] == [None] * 3
    assert matrix[0][0] == pytest.approx(qpa.phases[0].weight_fraction_stderr ** 2)


def test_a_fitted_tied_pair_has_no_esd_on_the_result_the_curve_or_the_summary():
    """The contributor's case on #1600 through a fit: 8 wt% off where the tie's
    ratio is wrong, with an esd of 6e-19."""
    from rietx.sequential import SequentialRefinement

    data, s, ins = _i1213_case("real weak")
    ratio = s.phases[1].scale.value / s.phases[0].scale.value
    ref = Refinement(s, ins)
    ref.tie("phases.1.scale", "phases.0.scale", scale=ratio)
    result = ref.fit(data, plan=_i1213_plan(), telemetry=False)
    assert next(p for p in result.parameters if p.path == "phases.1.scale").stderr > 0
    assert _esds(result.qpa) == [[None, None]] * 3
    lines = [ln for ln in str(ref.summary(deliverable="qpa")).splitlines()
             if ln.strip().startswith(("LaB6:", "CaF2:"))]
    assert len(lines) == 2 and not any("±" in ln for ln in lines)

    # handed back to qpa(), the same covariance gives no esd and claims none
    again = ref.qpa(data, scale_cov=result.qpa.scale_cov)
    assert _esds(again) == [[None, None]] * 3
    assert again.esd_basis is None

    series = SequentialRefinement(s, ins).fit(
        [data], plan=_i1213_plan(),
        constrain=lambda index, r: r.tie("phases.1.scale", "phases.0.scale", scale=ratio))
    traj = series.qpa_trajectory("CaF2")
    assert traj.stderr == traj.mole_fraction_stderr == [None]
    assert traj.value[0] > 0.0


def test_an_unmeasured_row_round_trips_and_says_so_in_the_table():
    from rietx.io.exporters import qpa_table_csv

    structure, values, compute_qpa = _three_phase_decoded([None] * 3)
    qpa = compute_qpa(structure, values, unmeasured=[2])
    assert QuantitativePhaseAnalysis.model_validate_json(qpa.model_dump_json()) == qpa
    text = qpa_table_csv(qpa)
    assert "relative to the phases measured; CaF2_out not measured" in text
    (row,) = [line for line in text.splitlines() if line.startswith("CaF2_out,")]
    assert row.split(",")[1] == ""


# -- µR fence diagnostics --------------------------------------------------

def test_mu_r_fence_fires_exactly_when_it_should():
    from rietx.optimize.qpa import BRINDLEY_MU_R_FENCE, microabsorption_diagnostics

    # In regime: LaB6 µ≈1136/cm, R=0.4 µm → µR≈0.045 < 0.05 — no diagnostic.
    structure, values, compute_qpa = _two_phase_decoded([0.4, 0.4])
    qpa = compute_qpa(structure, values, wavelength=1.5406)
    assert max(r.mu_r for r in qpa.phases) < BRINDLEY_MU_R_FENCE
    assert microabsorption_diagnostics(qpa) == []

    # Push LaB6 past the fence (R=1 µm → µR≈0.11); CaF2 stays inside.
    structure, values, compute_qpa = _two_phase_decoded([1.0, 0.4])
    qpa = compute_qpa(structure, values, wavelength=1.5406)
    diags = microabsorption_diagnostics(qpa)
    assert len(diags) == 1
    d = diags[0]
    assert d.code == "BRINDLEY_OUTSIDE_REGIME" and d.level == "warning"
    assert d.where == ["LaB6"] and "µR" in d.message
    # the correction is still reported (never silently dropped)…
    assert all(r.weight_fraction_corrected is not None for r in qpa.phases)
    # …with the offending µR travelling on the result object
    assert {r.name: r.mu_r for r in qpa.phases}["LaB6"] > BRINDLEY_MU_R_FENCE


def test_skipped_correction_surfaces_as_diagnostic():
    from rietx.optimize.qpa import microabsorption_diagnostics

    structure, values, compute_qpa = _two_phase_decoded([0.4, None])
    qpa = compute_qpa(structure, values, wavelength=1.5406)
    diags = microabsorption_diagnostics(qpa)
    assert len(diags) == 1 and diags[0].code == "MICROABSORPTION_SKIPPED"
    assert "CaF2" in diags[0].message


def test_result_with_qpa_round_trip():
    stats = Statistics(rwp=0.05, rp=0.04, rexp=0.03, chi2=2.0, gof=1.4,
                       n_points=1000, n_free_parameters=8)
    result = RefinementResult(
        status="converged", mode="rietveld", parameters=[], statistics=stats,
        provenance=Provenance(package_version="test"), qpa=_qpa_fixture())
    assert RefinementResult.model_validate_json(result.model_dump_json()) == result


# -- attenuation coefficients (microabsorption input) --------------------

# Published anchors: NIST mass attenuation coefficients of Hubbell & Seltzer
# (1995), NISTIR 5632, at exactly 8.000 keV (tables at
# physics.nist.gov/PhysRefData/XrayMassCoef/ElemTab/zNN.html).  The bundled
# McMaster (1969) tabulation tracks them to ~2.5 % for Z >= 9; light elements
# are worse (B -7 %, O -3.6 % — a known weakness of the McMaster photoelectric
# fits at low Z) but contribute little to any phase's mu.
_NIST_8KEV = {"F": 16.02, "Al": 50.33, "Si": 64.68, "Ca": 172.6,
              "Ni": 49.52, "La": 352.9}
_LAM_8KEV = 12398.4198 / 8000.0


def test_mass_attenuation_matches_nist():
    for el, ref in _NIST_8KEV.items():
        assert math.isclose(mass_attenuation(el, _LAM_8KEV), ref, rel_tol=0.04)
    assert math.isclose(mass_attenuation("B", _LAM_8KEV), 2.346, rel_tol=0.08)
    assert math.isclose(mass_attenuation("O", _LAM_8KEV), 11.63, rel_tol=0.05)


def test_linear_attenuation_common_phases():
    # Cross-check the composition -> mu plumbing against values hand-computed
    # from the NIST elemental mu/rho above: mass-fraction mixing gives
    # mu(LaB6) ≈ 1116-1137 1/cm and mu(CaF2) ≈ 300-307 1/cm at Cu Ka1.
    lam = 1.5405929
    mu_lab6 = linear_attenuation({"La": 1.0, "B": 6.0}, 4.1566 ** 3, lam)
    mu_caf2 = linear_attenuation({"Ca": 4.0, "F": 8.0}, 5.4631 ** 3, lam)
    assert 1080.0 < mu_lab6 < 1180.0
    assert 290.0 < mu_caf2 < 315.0


def test_attenuation_edge_interval_raises():
    # Ni K edge at 8.3328 keV sits inside a ~2 % tabulation interval; asking
    # for mu there must refuse rather than smear the edge, while Cu Ka (well
    # below the edge) stays fine.
    with pytest.raises(ValueError, match="absorption edge of Ni"):
        total_cross_section("Ni", 12398.4198 / 8300.0)
    assert mass_attenuation("Ni", 1.5405929) > 0


def test_attenuation_missing_element_and_band():
    with pytest.raises(KeyError, match="McMaster"):
        total_cross_section("Po", 1.5406)
    with pytest.raises(ValueError, match="outside the tabulated"):
        total_cross_section("Si", 13.0)


def test_zmv_element_counts_and_density():
    phase = _caf2_phase()
    zmv = phase_zmv(phase.space_group, phase.cell.lengths_angles(), _atoms(phase))
    assert zmv.element_counts == {"Ca": 4.0, "F": 8.0}
    # CaF2 X-ray density ~3.18 g/cm3
    assert math.isclose(zmv.density, 3.18, rel_tol=0.01)


# -- Brindley particle-absorption factors ---------------------------------

def test_brindley_tau_reproduces_published_values():
    """tau must match both published representations of Brindley's table.

    Anchors: the quadratic 1 - 1.450x + 1.426x^2 (FullProf QPA formulation,
    Rodriguez-Carvajal's ILL notes; valid |x| <= 0.1) and the exponential fit
    -0.00229 + 2.054*exp(-(x + 0.50356)/0.69525) (MAUD, Lutterotti's QPA
    course notes).  The two published fits themselves differ by ~1 %, which
    sets the reproduction tolerance.
    """
    for x in np.linspace(-0.1, 0.1, 21):
        quad = 1.0 - 1.450 * x + 1.426 * x * x
        assert math.isclose(brindley_tau(x), quad, rel_tol=0.015)
    for x in np.linspace(-0.1, 0.5, 25):
        expfit = -0.00229 + 2.054 * math.exp(-(x + 0.50356) / 0.69525)
        assert math.isclose(brindley_tau(x), expfit, rel_tol=0.02)


def test_brindley_tau_limits():
    assert brindley_tau(0.0) == 1.0
    # continuous across the series/closed-form switch at |2x| = 0.05: the
    # difference over 2e-9 in x is slope-dominated (~3e-9), no visible jump
    assert abs(brindley_tau(0.025 + 1e-9) - brindley_tau(0.025 - 1e-9)) < 1e-8
    xs = np.linspace(-0.3, 1.5, 200)
    taus = np.array([brindley_tau(x) for x in xs])
    assert np.all(np.diff(taus) < 0)          # monotone decreasing
    assert np.all(taus > 0)                   # never a sign flip
    assert brindley_tau(-0.05) > 1.0          # less absorbing than matrix


def test_brindley_correction_direction_and_conservation():
    # Two phases, equal measured fractions; phase 0 strongly more absorbing.
    # The correction must *raise* the absorbing phase (its intensity was
    # suppressed) and lower the other, sum staying 1.
    w, taus, mu_bar = brindley_correction(
        [0.5, 0.5], densities=[4.7, 3.2], mus=[1100.0, 300.0],
        radii_um=[0.4, 0.4])
    assert math.isclose(w.sum(), 1.0, abs_tol=1e-12)
    assert w[0] > 0.5 > w[1]
    assert taus[0] < 1.0 < taus[1]
    assert 300.0 < mu_bar < 1100.0
    # zero contrast -> no correction, whatever the radius
    w2, taus2, _ = brindley_correction([0.3, 0.7], [3.0, 3.0],
                                       [500.0, 500.0], [5.0, 5.0])
    assert np.allclose(w2, [0.3, 0.7])
    assert np.allclose(taus2, 1.0)


def test_phase_particle_radius_field():
    phase = _caf2_phase()
    assert phase.particle_radius_um is None    # default: no correction
    phase.particle_radius_um = 0.75
    from rietx import Structure
    s = Structure(phases=[phase])
    assert Structure.model_validate_json(s.model_dump_json()) == s
    with pytest.raises(Exception):
        phase.particle_radius_um = -1.0


# -- two-phase synthetic acceptance --------------------------------------

_WAVELENGTH = 1.5406


def _two_phase_truth(la_scale: float, caf2_scale: float):
    structure = make_lab6()
    structure.phases[0].scale.value = la_scale
    caf2 = _caf2_phase()
    caf2.scale.value = caf2_scale
    structure.phases.append(caf2)
    ins = Instrument.debye_scherrer(wavelength=_WAVELENGTH)
    ins.profile.w.value = 3e-3
    ins.background = BackgroundChebyshev(
        coefficients=[Parameter(value=v) for v in (30.0, -4.0, 1.0)])
    return structure, ins


def _true_weight_fractions(structure) -> np.ndarray:
    k = np.array([phase_zmv(p.space_group, p.cell.lengths_angles(), _atoms(p)).zmv
                  for p in structure.phases])
    s = np.array([p.scale.value for p in structure.phases])
    a = s * k
    return a / a.sum()


def test_two_phase_synthetic_qpa():
    truth, ins = _two_phase_truth(la_scale=6e-4, caf2_scale=4e-4)
    w_true = _true_weight_fractions(truth)

    tt = np.arange(15.0, 90.0, 0.02)
    blank = PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    model = compile_model(truth, ins, blank, mode="rietveld")
    table = ParameterTable(truth, ins)
    y = model.evaluate(table.decode(table.x0()))
    y = np.random.default_rng(3).poisson(np.maximum(y, 1.0)).astype(float)
    data = PatternData(two_theta=tt.tolist(), intensity=y.tolist())

    # refine from perturbed scales (both start equal) and a slightly-off cell
    start, start_ins = _two_phase_truth(la_scale=1e-3, caf2_scale=1e-3)
    start.phases[0].cell.a.value += 0.01
    start.phases[0].cell.b.value = start.phases[0].cell.c.value = start.phases[0].cell.a.value  # the cell's ties follow a
    ref = Refinement(start, start_ins)
    result = ref.fit(data, plan="mccusker_default")

    assert result.status == "converged"
    assert result.qpa is not None and len(result.qpa.phases) == 2
    fractions = {row.name: row for row in result.qpa.phases}
    assert math.isclose(sum(r.weight_fraction for r in result.qpa.phases), 1.0, abs_tol=1e-9)

    for ip, name in enumerate(("LaB6", "CaF2")):
        row = fractions[name]
        assert row.weight_fraction_stderr is not None and row.weight_fraction_stderr > 0
        # recovered fraction within the propagated σ (with a modest multiplier
        # for the single noisy realisation) — and never wildly off
        assert abs(row.weight_fraction - w_true[ip]) < 4 * row.weight_fraction_stderr
        assert abs(row.weight_fraction - w_true[ip]) < 0.03

    # The wired σ(W) must come from the *correlated* scale block, not the naive
    # independent propagation from σ(S) alone — the two scales correlate through
    # the shared intensity/background, so the two must differ here.
    fitted = ref.fitted_structure
    zmv = np.array([phase_zmv(p.space_group, p.cell.lengths_angles(), _atoms(p)).zmv
                    for p in fitted.phases])
    scales = np.array([result.parameter(f"phases.{i}.scale").value for i in range(2)])
    sig_s = np.array([result.parameter(f"phases.{i}.scale").stderr for i in range(2)])
    _, sigma_indep, _ = weight_fractions(zmv, scales, np.diag(sig_s ** 2))
    sigma_wired = np.array([r.weight_fraction_stderr for r in result.qpa.phases])
    assert not np.allclose(sigma_wired, sigma_indep, rtol=1e-3)

    out = Path(__file__).parent / "output"
    out.mkdir(exist_ok=True)
    result.plot(path=str(out / "qpa_two_phase.png"))


def test_two_phase_synthetic_brindley_correction():
    """Microabsorption injected at generation must be undone by the correction.

    The pattern is synthesized with each phase's intensity multiplied by its
    true Brindley factor (that *is* the microabsorption effect at the
    intensity level), so the refined scales absorb tau and the uncorrected
    Hill-Howard fractions are biased away from truth in a known direction:
    LaB6 (µ≈1136/cm at Cu Kα) suppressed, CaF2 (µ≈304/cm) inflated.  The
    corrected fractions must land back on the truth.  Radii differ per phase
    (0.4 / 1.5 µm) and keep both µR inside the 0.05 fence.
    """
    from rietx import Stage
    from rietx.crystallography.attenuation import linear_attenuation
    from rietx.optimize.qpa import BRINDLEY_MU_R_FENCE

    radii = {"LaB6": 0.4, "CaF2": 1.5}
    truth, ins = _two_phase_truth(la_scale=6e-4, caf2_scale=4e-4)
    w_true = _true_weight_fractions(truth)

    # true tau at the true composition (volume-weighted solid mu_bar)
    zmvs = [phase_zmv(p.space_group, p.cell.lengths_angles(), _atoms(p))
            for p in truth.phases]
    mus = np.array([linear_attenuation(z.element_counts, z.cell_volume, _WAVELENGTH)
                    for z in zmvs])
    rho = np.array([z.density for z in zmvs])
    r_cm = np.array([radii[p.name] for p in truth.phases]) * 1e-4
    v = (w_true / rho) / np.sum(w_true / rho)
    mu_bar_true = float(np.dot(v, mus))
    tau_true = np.array([brindley_tau(x) for x in (mus - mu_bar_true) * r_cm])
    assert tau_true[0] < 1.0 < tau_true[1]
    assert np.all(mus * r_cm < BRINDLEY_MU_R_FENCE)

    # synthesize with tau folded into the scales — the refinement sees a
    # pattern whose LaB6 intensity is genuinely suppressed by absorption
    for phase, tau in zip(truth.phases, tau_true, strict=True):
        phase.scale.value *= tau
    tt = np.arange(15.0, 90.0, 0.02)
    blank = PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    model = compile_model(truth, ins, blank, mode="rietveld")
    table = ParameterTable(truth, ins)
    y = model.evaluate(table.decode(table.x0()))
    y = np.random.default_rng(7).poisson(np.maximum(y, 1.0)).astype(float)
    data = PatternData(two_theta=tt.tolist(), intensity=y.tolist())

    start, start_ins = _two_phase_truth(la_scale=1e-3, caf2_scale=1e-3)
    for phase in start.phases:
        phase.particle_radius_um = radii[phase.name]
    ref = Refinement(start, start_ins)
    result = ref.fit(data, plan="mccusker_default")
    assert result.status == "converged"

    qpa = result.qpa
    assert qpa.microabsorption is not None and qpa.microabsorption_skipped is None
    assert not any(d.code == "BRINDLEY_OUTSIDE_REGIME" for d in result.diagnostics)
    rows = {r.name: r for r in qpa.phases}
    for ip, name in enumerate(("LaB6", "CaF2")):
        row = rows[name]
        err_uncorr = abs(row.weight_fraction - w_true[ip])
        err_corr = abs(row.weight_fraction_corrected - w_true[ip])
        # the injected bias is ~1.7 % absolute, well above the Poisson noise
        # (~0.3 %); the correction must remove most of it, in the right
        # direction, for both phases
        assert err_uncorr > 0.010
        assert err_corr < 0.5 * err_uncorr
        assert err_corr < 0.010
        assert math.isclose(row.brindley_tau, tau_true[ip], rel_tol=5e-3)
    assert math.isclose(qpa.microabsorption.mu_mean_cm, mu_bar_true, rel_tol=0.02)

    out = Path(__file__).parent / "output"
    out.mkdir(exist_ok=True)
    result.plot(path=str(out / "qpa_brindley.png"))

    # push LaB6 past the fence and refit one stage: the engine itself must
    # surface the regime warning on the rebuilt result
    for phase in ref.structure.phases:
        phase.particle_radius_um = 5.0
    result2 = ref.run_stage(data, Stage("scale", ["phases.*.scale"], max_iter=5))
    fence = [d for d in result2.diagnostics if d.code == "BRINDLEY_OUTSIDE_REGIME"]
    assert fence and "LaB6" in fence[0].where
    assert {r.name: r for r in result2.qpa.phases}["LaB6"].mu_r > BRINDLEY_MU_R_FENCE


# -- the radiation seam of the specimen-absorption estimate (WP-1132) -------
def _vanadium_phase() -> Phase:
    """A synthetic bcc V cell, a = 3.03 Å, one site at 2a (two atoms/cell)."""
    P = Parameter
    return Phase(
        name="V", space_group="I m -3 m",
        cell=Cell(a=P(value=3.03), b=P(value=3.03), c=P(value=3.03),
                  alpha=P(value=90.0), beta=P(value=90.0), gamma=P(value=90.0)),
        atoms=[Atom(label="V1", species="V", x=P(value=0.0), y=P(value=0.0),
                    z=P(value=0.0), biso=P(value=0.4))])


def test_the_estimator_reads_the_neutron_table_on_a_neutron_source():
    """One seam: only µ per phase changes with ``source_kind``.

    By hand, from Sears (V σ_abs 5.08, σ_coh 0.0184, σ_inc 5.08 barn) at
    λ = 2.4067 Å: σ_tot = 5.08 × 2.4067/1.798 + 0.0184 + 5.08 = 11.898198
    barn, µ = 2 × 11.898198 / 3.03³ = 0.855428 cm⁻¹, and with the default
    packing 0.6 and R = 3 mm, µR = 0.6 × 0.855428 × 0.3 = 0.153977.

    The X-ray answer for the same arguments is asserted to be a different
    number by more than an order of magnitude, so a seam that ignored
    ``source_kind`` cannot pass.
    """
    from rietx.optimize.qpa import (
        estimate_capillary_mu_r,
        estimate_flat_plate_mu_t,
    )

    structure = Structure(phases=[_vanadium_phase()])
    inst = Instrument.constant_wavelength_neutron(2.4067)
    table = ParameterTable(structure, inst)
    values = table.decode(table.x0())

    mu_r, note = estimate_capillary_mu_r(structure, values, 2.4067, 3.0, 0.6,
                                         source_kind="neutron_cw")
    assert note is None
    assert mu_r == pytest.approx(0.153977, abs=2e-6)
    # the flat-plate twin shares everything but the length: t = 2R here
    mu_t, note = estimate_flat_plate_mu_t(structure, values, 2.4067, 6.0, 0.6,
                                          source_kind="neutron_cw")
    assert note is None and mu_t == pytest.approx(2.0 * mu_r, rel=1e-12)

    xray, _ = estimate_capillary_mu_r(structure, values, 2.4067, 3.0, 0.6)
    assert xray is not None and xray > 10.0 * mu_r


def test_a_source_with_no_table_declines_by_name():
    """A kind the seam does not know has no table, and says so."""
    from rietx.optimize.qpa import estimate_capillary_mu_r

    structure = Structure(phases=[_vanadium_phase()])
    table = ParameterTable(structure, Instrument.constant_wavelength_neutron(2.4067))
    mu_r, reason = estimate_capillary_mu_r(
        structure, table.decode(table.x0()), 2.4067, 3.0, 0.6,
        source_kind="neutron_tof")
    assert mu_r is None
    assert "attenuation unavailable" in reason and "neutron_tof" in reason


# -- the #349 exports (WP-1942): element counts and Cov(W) on the result -----


def test_element_counts_are_the_refined_cells_atoms_per_cell():
    """CaF2 holds 4 Ca and 8 F per cell (4a and 8c), LaB6 1 La and 6 B; the
    row carries the counts the Z·M·V pass weighed, at the refined occupancy."""
    structure, values, compute_qpa = _two_phase_decoded([None, None])
    qpa = compute_qpa(structure, values)
    lab6, caf2 = qpa.phases
    assert lab6.element_counts == pytest.approx({"La": 1.0, "B": 6.0})
    assert caf2.element_counts == pytest.approx({"Ca": 4.0, "F": 8.0})
    occ = next(k for k in values if k.startswith("phases.1.atoms.F.occ"))
    values = {**values, occ: 0.5}
    assert compute_qpa(structure, values).phases[1].element_counts == \
        pytest.approx({"Ca": 4.0, "F": 4.0})
    round_trip = QuantitativePhaseAnalysis.model_validate_json(qpa.model_dump_json())
    assert round_trip.phases[1].element_counts == caf2.element_counts


def test_weight_fractions_covariance_is_extra_and_leaves_the_three_unchanged():
    scale_cov = np.array([[4.0, 3.5], [3.5, 4.0]])
    three = weight_fractions([100.0, 300.0], [1.0, 2.0], scale_cov)
    w, sc, si, cov_w = weight_fractions([100.0, 300.0], [1.0, 2.0], scale_cov,
                                        with_covariance=True)
    for a, b in zip(three, (w, sc, si), strict=True):
        assert np.array_equal(a, b)
    assert np.allclose(np.sqrt(np.diag(cov_w)), sc, rtol=0, atol=0)
    assert weight_fractions([1.0, 1.0], [1.0, 1.0], None,
                            with_covariance=True)[3] is None


def test_the_weight_fraction_covariance_diagonal_is_stderr_squared():
    """Two phases: the diagonal is σ(W)², each row sums to zero (W sums to
    one), and the off-diagonal is the anticorrelation that forces."""
    structure, values, compute_qpa = _two_phase_decoded([None, None])
    scale_cov = np.array([[4e-4, 1e-4], [1e-4, 9e-4]])
    qpa = compute_qpa(structure, values, scale_cov)
    cov = np.array(qpa.weight_fraction_covariance, dtype=float)
    stderr = np.array([p.weight_fraction_stderr for p in qpa.phases])
    assert cov.shape == (2, 2)
    assert np.allclose(np.diag(cov), stderr ** 2, rtol=1e-12, atol=0)
    assert np.allclose(cov.sum(axis=1), 0.0, atol=1e-15)
    assert cov[0, 1] < 0
    assert compute_qpa(structure, values).weight_fraction_covariance is None


def test_an_unmeasured_phase_leaves_the_covariance_without_a_number():
    structure, values, compute_qpa = _three_phase_decoded([None] * 3)
    scale_cov = np.array([[4e-4, 1e-4], [1e-4, 9e-4]])
    qpa = compute_qpa(structure, values, scale_cov, unmeasured=[1])
    cov = qpa.weight_fraction_covariance
    assert [row[1] for row in cov] == [None, None, None]
    assert cov[1] == [None, None, None]
    measured = np.array([[cov[i][j] for j in (0, 2)] for i in (0, 2)])
    assert np.all(np.isfinite(measured))
    assert np.allclose(np.diag(measured),
                       [qpa.phases[0].weight_fraction_stderr ** 2,
                        qpa.phases[2].weight_fraction_stderr ** 2], rtol=1e-12)
    # the lone phase seen is whole by definition: no esd, so no matrix
    lone = compute_qpa(structure, values, scale_cov[:1, :1], unmeasured=[1, 2])
    assert lone.weight_fraction_covariance is None


# -- mole fractions (WP-1340) ----------------------------------------------

def _perovskite(name: str, a_site) -> Phase:
    """An orthorhombic (Pnma) ABO3 perovskite, Z = 4: the A site on 4c, Fe on
    4b, O on 4c and 8d.  ``a_site`` is ``[(species, occ), ...]`` sharing the
    A position, so a mixed site is a solid solution."""
    def p(v):
        return Parameter(value=v)
    atoms = [Atom(label=sp, species=sp, x=p(0.0302), y=p(0.25), z=p(0.9926),
                  occ=p(occ)) for sp, occ in a_site]
    atoms += [
        Atom(label="Fe", species="Fe", x=p(0.0), y=p(0.0), z=p(0.5)),
        Atom(label="O1", species="O", x=p(0.4859), y=p(0.25), z=p(0.0717)),
        Atom(label="O2", species="O", x=p(0.2813), y=p(0.0393), z=p(0.7206)),
    ]
    return Phase(name=name, space_group="P n m a",
                 cell=Cell(a=p(5.567), b=p(7.855), c=p(5.553), alpha=p(90.0),
                           beta=p(90.0), gamma=p(90.0)),
                 atoms=atoms)


def _ferrite_pair(*, declared_z=None, weights=(0.5, 0.5)):
    """The WP's mixture: LaFeO3 (counts reduce, Z = 4) and La0.6Sr0.4FeO3
    (La 2.4, Sr 1.6 per cell: no reduction, so z falls back to 1), with the
    scales set to give ``weights`` by weight."""
    from rietx.optimize.qpa import compute_qpa

    pure = _perovskite("LaFeO3", [("La", 1.0)])
    doped = _perovskite("La0.6Sr0.4FeO3", [("La", 0.6), ("Sr", 0.4)])
    doped.formula_units = declared_z
    structure = Structure(phases=[pure, doped])
    table = ParameterTable(structure, Instrument.debye_scherrer(wavelength=1.5406))
    values = table.decode(table.x0())
    zmv = [phase_zmv(ph.space_group, ph.cell.lengths_angles(), _atoms(ph)).zmv
           for ph in structure.phases]
    for ip, w in enumerate(weights):
        values[f"phases.{ip}.scale"] = w / zmv[ip]
    return structure, values, compute_qpa


def test_the_ferrite_pair_is_the_wps_measured_case():
    structure, _, _ = _ferrite_pair()
    pure, doped = (phase_zmv(ph.space_group, ph.cell.lengths_angles(), _atoms(ph))
                   for ph in structure.phases)
    assert math.isclose(pure.cell_mass, 970.993, abs_tol=1e-3)
    assert math.isclose(doped.cell_mass, 888.937, abs_tol=1e-3)
    assert (pure.z, pure.z_resolved) == (4, True)
    assert (doped.z, doped.z_resolved) == (1, False)


def test_a_5050_ferrite_mixture_is_478_522_mol_percent_and_the_naive_route_is_not_shipped():
    structure, values, compute_qpa = _ferrite_pair()
    qpa = compute_qpa(structure, values)
    pure, doped = qpa.phases
    assert [round(100 * r.weight_fraction, 1) for r in qpa.phases] == [50.0, 50.0]
    # per unit cell: both are Z = 4 perovskites, so this is the true mol %
    assert [round(100 * r.mole_fraction, 1) for r in qpa.phases] == [47.8, 52.2]
    # the naive route, W / reported molar_mass, gives 78.5 / 21.5 here
    naive = np.array([r.weight_fraction / r.molar_mass for r in qpa.phases])
    naive = 100 * naive / naive.sum()
    assert [round(float(v), 1) for v in naive] == [78.5, 21.5]
    assert not any(math.isclose(r.mole_fraction, n / 100, abs_tol=0.05)
                   for r, n in zip(qpa.phases, naive, strict=True))
    # one unresolved phase withholds the per-formula-unit column for both
    assert pure.mole_fraction_formula_unit is None
    assert doped.mole_fraction_formula_unit is None
    assert (pure.z_source, doped.z_source) == ("composition", "unresolved")
    assert "La0.6Sr0.4FeO3" in qpa.formula_unit_withheld
    assert "LaFeO3," not in qpa.formula_unit_withheld
    assert "La 2.4 and Sr 1.6" in qpa.formula_unit_withheld


def test_a_declared_z_gives_the_per_formula_unit_column():
    structure, values, compute_qpa = _ferrite_pair(declared_z=4)
    qpa = compute_qpa(structure, values)
    pure, doped = qpa.phases
    assert qpa.formula_unit_withheld is None
    assert [round(100 * r.mole_fraction_formula_unit, 1)
            for r in qpa.phases] == [47.8, 52.2]
    assert (doped.z, doped.z_source) == (4, "declared")
    assert math.isclose(doped.molar_mass, 222.234, abs_tol=1e-3)
    assert pure.z_source == "composition"


def test_the_two_bases_differ_by_z_where_both_are_established():
    from rietx.optimize.qpa import compute_qpa

    structure = make_lab6()                      # Z = 1
    structure.phases.append(_caf2_phase())       # Z = 4
    table = ParameterTable(structure, Instrument.debye_scherrer(wavelength=1.5406))
    values = table.decode(table.x0())
    qpa = compute_qpa(structure, values)
    lab6, caf2 = qpa.phases
    assert qpa.formula_unit_withheld is None
    assert (lab6.z_source, caf2.z_source) == ("composition", "composition")
    cell = caf2.mole_fraction / lab6.mole_fraction
    fu = caf2.mole_fraction_formula_unit / lab6.mole_fraction_formula_unit
    assert math.isclose(fu, 4 * cell, rel_tol=1e-12)
    # the per-formula-unit column is W / M renormalised, where M is established
    n = np.array([r.weight_fraction / r.molar_mass for r in qpa.phases])
    np.testing.assert_allclose([r.mole_fraction_formula_unit for r in qpa.phases],
                               n / n.sum(), rtol=1e-12)


def test_the_withheld_column_names_its_phase_in_the_field_and_no_diagnostic():
    structure, values, compute_qpa = _ferrite_pair()
    qpa = compute_qpa(structure, values)
    assert "La0.6Sr0.4FeO3" in qpa.formula_unit_withheld
    assert "Phase.formula_units" not in qpa.formula_unit_withheld
    structure, values, compute_qpa = _ferrite_pair(declared_z=4)
    assert compute_qpa(structure, values).formula_unit_withheld is None


def test_one_phase_seen_is_one_on_either_basis_and_withholds_nothing():
    structure, values, compute_qpa = _ferrite_pair()
    lone = compute_qpa(structure, values, unmeasured=[0])
    assert lone.phases[0].mole_fraction is None
    assert lone.phases[1].mole_fraction == 1.0
    assert lone.phases[1].mole_fraction_formula_unit == 1.0
    assert lone.formula_unit_withheld is None
    # an unmeasured unresolved phase is out of the sum, so it withholds nothing
    other = compute_qpa(structure, values, unmeasured=[1])
    assert other.phases[0].mole_fraction_formula_unit == 1.0
    assert other.phases[1].mole_fraction_formula_unit is None


def test_mole_fraction_esds_go_through_the_correlated_scale_block():
    structure, values, compute_qpa = _ferrite_pair(declared_z=4)
    s = np.array([values["phases.0.scale"], values["phases.1.scale"]])
    cov = np.array([[1.0, -0.6], [-0.6, 1.0]]) * np.outer(0.01 * s, 0.01 * s)
    qpa = compute_qpa(structure, values, scale_cov=cov)
    v = np.array([r.cell_volume for r in qpa.phases])

    def x0(scales):
        n = scales * v
        return n[0] / n.sum()

    # central difference of x_0 in S: the oracle, independent of the code's J
    h = 1e-6 * s
    grad = np.array([(x0(s + h[k] * np.eye(2)[k]) - x0(s - h[k] * np.eye(2)[k]))
                     / (2 * h[k]) for k in range(2)])
    sigma = math.sqrt(grad @ cov @ grad)
    assert math.isclose(qpa.phases[0].mole_fraction_stderr, sigma, rel_tol=1e-6)
    assert math.isclose(qpa.phases[1].mole_fraction_stderr, sigma, rel_tol=1e-6)
    # Z is 4 on both, so the per-formula-unit esd is the per-cell one
    assert math.isclose(qpa.phases[0].mole_fraction_formula_unit_stderr, sigma,
                        rel_tol=1e-6)
    # no covariance, no esd: absent rather than zero
    bare = compute_qpa(structure, values)
    assert all(r.mole_fraction_stderr is None
               and r.mole_fraction_formula_unit_stderr is None
               for r in bare.phases)


def test_the_per_formula_unit_esd_carries_z_where_the_zs_differ():
    from rietx.optimize.qpa import compute_qpa

    structure = make_lab6()                      # Z = 1
    structure.phases.append(_caf2_phase())       # Z = 4
    table = ParameterTable(structure, Instrument.debye_scherrer(wavelength=1.5406))
    values = table.decode(table.x0())
    s = np.array([values["phases.0.scale"], values["phases.1.scale"]])
    cov = np.array([[1.0, 0.3], [0.3, 1.0]]) * np.outer(0.02 * s, 0.02 * s)
    qpa = compute_qpa(structure, values, scale_cov=cov)
    zv = np.array([r.z * r.cell_volume for r in qpa.phases])
    assert list(zv / [r.cell_volume for r in qpa.phases]) == [1, 4]

    def x0(scales):
        n = scales * zv
        return n[0] / n.sum()

    h = 1e-6 * s
    grad = np.array([(x0(s + h[k] * np.eye(2)[k]) - x0(s - h[k] * np.eye(2)[k]))
                     / (2 * h[k]) for k in range(2)])
    sigma = math.sqrt(grad @ cov @ grad)
    assert math.isclose(qpa.phases[0].mole_fraction_formula_unit_stderr, sigma,
                        rel_tol=1e-6)
    assert not math.isclose(qpa.phases[0].mole_fraction_stderr, sigma, rel_tol=1e-3)


def test_an_empty_phase_has_no_mole_fraction_and_withholds_nothing():
    """Every site empty: W = 0 for any scale, but the cell count S·V rides a
    scale the data cannot move, so it is absent, not zero."""
    from rietx.optimize.qpa import compute_qpa

    structure = Structure(phases=[
        _perovskite("LaFeO3", [("La", 1.0)]),
        _perovskite("La0.6Sr0.4FeO3", [("La", 0.6), ("Sr", 0.4)]),
        _perovskite("empty", [("La", 1.0)])])
    table = ParameterTable(structure, Instrument.debye_scherrer(wavelength=1.5406))
    values = table.decode(table.x0())
    for atom in structure.phases[2].atoms:
        values[f"phases.2.atoms.{atom.label}.occ"] = 0.0
    qpa = compute_qpa(structure, values, unmeasured=[1])
    pure, _, empty = qpa.phases
    assert empty.weight_fraction == 0.0
    assert empty.z_source == "unresolved"
    assert (empty.mole_fraction, empty.mole_fraction_formula_unit) == (None, None)
    assert (pure.mole_fraction, pure.mole_fraction_formula_unit) == (1.0, 1.0)
    assert qpa.formula_unit_withheld is None
    # beside a massive unresolved phase it still withholds nothing of its own
    both = compute_qpa(structure, values)
    assert both.formula_unit_withheld is not None
    assert "empty" not in both.formula_unit_withheld


def test_a_negative_scale_leaves_a_basis_absent_rather_than_raising():
    from rietx.optimize.qpa import compute_qpa

    structure = make_lab6()
    structure.phases.append(_caf2_phase())
    table = ParameterTable(structure, Instrument.debye_scherrer(wavelength=1.5406))
    values = table.decode(table.x0())
    zmv = [phase_zmv(ph.space_group, ph.cell.lengths_angles(), _atoms(ph))
           for ph in structure.phases]
    # Σ S·ZMV > 0 while Σ S·V < 0: weight fractions form, the per-cell sum does not
    values["phases.1.scale"] = 1.0
    values["phases.0.scale"] = -0.5 * (zmv[1].cell_volume / zmv[0].cell_volume
                                      + zmv[1].zmv / zmv[0].zmv)
    assert sum(values[f"phases.{i}.scale"] * zmv[i].zmv for i in range(2)) > 0
    assert sum(values[f"phases.{i}.scale"] * zmv[i].cell_volume for i in range(2)) < 0
    qpa = compute_qpa(structure, values)
    assert all(r.weight_fraction is not None for r in qpa.phases)
    assert all(r.mole_fraction is None for r in qpa.phases)


@pytest.mark.parametrize("x_sr, cell_z, x_fu", [
    (0.25, 1, (48.6, 51.4)),     # La 3, Sr 1 per cell: the GCD is 1
    (0.5, 2, (47.2, 52.8)),      # La 2, Sr 2 per cell: the GCD is 2
])
def test_a_solid_solution_whose_counts_happen_to_reduce_withholds_too(x_sr, cell_z, x_fu):
    """A mixed A site with whole per-cell counts (x a multiple of 1/Z) still
    has no formula unit its sites establish: the GCD of La3SrFe4O12 is the
    whole cell, of La2Sr2Fe4O12 half of it, and neither is ABO3.  Shipping
    either gives 79.1/20.9 or 64.1/35.9 for a true 48.6/51.4 or 47.2/52.8
    (review of PR #1598, F1).  Declaring Z = 4 gives the true figures."""
    from rietx.optimize.qpa import compute_qpa

    name = f"La{1 - x_sr:g}Sr{x_sr:g}FeO3"
    pure = _perovskite("LaFeO3", [("La", 1.0)])
    doped = _perovskite(name, [("La", 1.0 - x_sr), ("Sr", x_sr)])
    structure = Structure(phases=[pure, doped])
    table = ParameterTable(structure, Instrument.debye_scherrer(wavelength=1.5406))
    values = table.decode(table.x0())
    zmvs = [phase_zmv(ph.space_group, ph.cell.lengths_angles(), _atoms(ph))
            for ph in structure.phases]
    for ip in range(2):
        values[f"phases.{ip}.scale"] = 0.5 / zmvs[ip].zmv
    # the counts reduce: the composition alone cannot see the mixed site
    assert zmvs[1].z == cell_z
    assert not zmvs[1].z_resolved
    qpa = compute_qpa(structure, values)
    assert [r.z_source for r in qpa.phases] == ["composition", "unresolved"]
    assert all(r.mole_fraction_formula_unit is None for r in qpa.phases)
    assert name in qpa.formula_unit_withheld
    assert "LaFeO3," not in qpa.formula_unit_withheld
    # per unit cell the two Z = 4 cells already give the true ABO3 mol %
    assert tuple(round(100 * r.mole_fraction, 1) for r in qpa.phases) == x_fu
    doped.formula_units = 4
    declared = compute_qpa(structure, values)
    assert declared.formula_unit_withheld is None
    assert tuple(round(100 * r.mole_fraction_formula_unit, 1)
                 for r in declared.phases) == x_fu


# --- Issue #1213's four cases (WP-2073) ------------------------------------
#
# LaB6 plus one cubic minor phase, lab Cu Ka Bragg-Brentano, 15-100 deg 2theta:
# rietx simulating its own data, seeds fixed, so every number below is about
# the run and none is about a specimen.  The issue's reproducer, cut to what
# the tests read.  ``unseen``: CaF2 absent, a hump the background cannot
# follow, CaF2 seeded broad.  ``absorbed``: an absent perovskite whose lines
# sit within 0.3 % of LaB6's takes a broad LaB6 foot the model lacks.
# ``real nano``: CaF2 present at 3 nm.  ``real weak``: CaF2 present, sharp.

_I1213_TT = np.arange(15.0, 100.0, 0.02)
_I1213_LAM = 1.5406


def _i1213_lab6(k, scale=1e-3):
    ph = Phase(name="LaB6", space_group="P m -3 m", cell=Cell.cubic(4.1566),
               atoms=[Atom(label="La", species="La", x=Parameter(value=0.0),
                           y=Parameter(value=0.0), z=Parameter(value=0.0)),
                      Atom(label="B", species="B", x=Parameter(value=0.1993),
                           y=Parameter(value=0.5), z=Parameter(value=0.5))])
    ph.scale.value = scale * k
    ph.lor_strain.value = 0.02
    return ph


def _i1213_minor(kind, k, scale, lor_strain=0.05, lor_size=0.0):
    if kind == "caf2":
        ph = Phase(name="CaF2", space_group="F m -3 m", cell=Cell.cubic(5.4631),
                   atoms=[Atom(label="Ca", species="Ca2+", x=Parameter(value=0.0),
                               y=Parameter(value=0.0), z=Parameter(value=0.0)),
                          Atom(label="F", species="F1-", x=Parameter(value=0.25),
                               y=Parameter(value=0.25), z=Parameter(value=0.25))])
    else:
        ph = Phase(name="Perov", space_group="P m -3 m", cell=Cell.cubic(4.170),
                   atoms=[Atom(label="Ba", species="Ba2+", x=Parameter(value=0.0),
                               y=Parameter(value=0.0), z=Parameter(value=0.0)),
                          Atom(label="Ti", species="Ti4+", x=Parameter(value=0.5),
                               y=Parameter(value=0.5), z=Parameter(value=0.5)),
                          Atom(label="O", species="O2-", x=Parameter(value=0.5),
                               y=Parameter(value=0.5), z=Parameter(value=0.0))])
    ph.scale.value = scale * k
    ph.lor_strain.value = lor_strain
    ph.lor_size.value = lor_size
    return ph


def _i1213_instrument(k, n):
    ins = Instrument.bragg_brentano(radiation="CuKa")
    ins.background = BackgroundChebyshev(coefficients=[
        Parameter(value=v) for v in [200.0 * k, -60.0 * k, 20.0 * k] + [0.0] * (n - 3)])
    return ins


def _i1213_simulate(phases, k, hump, seed):
    s, ins = Structure(phases=phases), _i1213_instrument(k, 3)
    m = compile_model(s, ins, PatternData(two_theta=_I1213_TT.tolist(),
                                          intensity=[0.0] * len(_I1213_TT)),
                      mode="rietveld")
    t = ParameterTable(s, ins)
    y = np.asarray(m.evaluate(t.decode(t.x0())))
    y = y + k * hump * np.exp(-4 * np.log(2) * ((np.asarray(m.tt) - 30.0) / 15.0) ** 2)
    y = np.random.default_rng(seed).poisson(np.maximum(y, 1.0)).astype(float)
    return PatternData(two_theta=np.asarray(m.tt).tolist(), intensity=y.tolist())


def _i1213_plan():
    from rietx import RefinementPlan, Stage

    free = ["phases.*.scale", "phases.*.cell.*", "instrument.background.*",
            "instrument.zero_shift", "instrument.profile.w", "phases.*.lor_strain",
            "phases.1.lor_size"]
    return RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("cell", ["phases.*.cell.*", "instrument.zero_shift"]),
        Stage("width", free)])


def _i1213_case(name):
    """``(data, structure, instrument)`` for one of the issue's four cases."""
    from rietx.model.profiles.caglioti import size_coefficient_for_size as size_coef

    if name == "unseen":
        k = 1
        data = _i1213_simulate([_i1213_lab6(k), _i1213_minor("caf2", k, 0.0)], k, 30.0, 3)
        model = [_i1213_lab6(k),
                 _i1213_minor("caf2", k, 1e-5, lor_strain=10.0, lor_size=0.02)]
    elif name == "absorbed":
        k = 100
        foot = _i1213_lab6(k, 0.3e-3)
        foot.name = "foot"
        foot.lor_size.value = size_coef(60.0, _I1213_LAM)
        data = _i1213_simulate([_i1213_lab6(k), _i1213_minor("perov", k, 0.0), foot],
                               k, 0.0, 1)
        model = [_i1213_lab6(k), _i1213_minor("perov", k, 1e-5, lor_size=0.02)]
        for ph in model:
            ph.lor_strain.max = 1.5
            ph.lor_size.max = size_coef(50.0, _I1213_LAM)
    elif name == "real nano":
        k = 100
        data = _i1213_simulate(
            [_i1213_lab6(k), _i1213_minor("caf2", k, 3e-5,
                                          lor_size=size_coef(30.0, _I1213_LAM))],
            k, 0.0, 1)
        model = [_i1213_lab6(k), _i1213_minor("caf2", k, 3e-5, lor_size=0.02)]
    else:
        assert name == "real weak"
        k = 1
        data = _i1213_simulate([_i1213_lab6(k), _i1213_minor("caf2", k, 6e-6)], k, 0.0, 1)
        model = [_i1213_lab6(k), _i1213_minor("caf2", k, 6e-6, lor_size=0.02)]
    return data, Structure(phases=model), _i1213_instrument(k, 6)


_I1213_FITS: dict = {}


def _i1213_fit(name):
    """The case fitted under the issue's staged plan, once per worker."""
    if name not in _I1213_FITS:
        data, s, ins = _i1213_case(name)
        ref = Refinement(s, ins)
        result = ref.fit(data, plan=_i1213_plan(), telemetry=False)
        _I1213_FITS[name] = (data, ref, result)
    return _I1213_FITS[name]


def _on_minor(result, code):
    return [d for d in result.diagnostics
            if d.code == code and any(w.startswith("phases.1.") for w in d.where)]


@pytest.mark.xdist_group("qpa-issue-1213")
def test_a_width_the_answer_held_reads_on_the_microstructure_block():
    """The unseen case: the hold kept ``lor_strain`` at the caller's seed.  The
    value is on the block, and the stage's record says it was held (WP-2005,
    in place of the width flags' "held at")."""
    _, _, result = _i1213_fit("unseen")
    path = "phases.1.lor_strain"
    assert path in result.stages[-1].held
    assert _on_minor(result, "PHASE_UNCONSTRAINED")
    assert path not in {p.path for p in result.parameters}
    term = result.microstructure[1].term("lor_strain")
    assert term.path == path and term.coefficient == 10.0
    assert term.value is not None and term.esd is None


@pytest.mark.xdist_group("qpa-issue-1213")
def test_the_absorbed_case_is_seen_and_its_widths_refined_to_a_bound():
    """The case the single fit has no rule for (WP-2073 § Context): the absent
    phase takes the foot, nothing calls it unseen or holds it, and its strain
    refined onto the bound the case set."""
    _, _, result = _i1213_fit("absorbed")
    assert not _on_minor(result, "PHASE_UNCONSTRAINED")
    assert not [p for p in result.stages[-1].held if p.startswith("phases.1.")]
    assert any("phases.1.lor_strain" in d.where
               for d in _on_minor(result, "BOUND_HIT"))


@pytest.mark.xdist_group("qpa-issue-1213")
def test_fractions_at_given_values_through_the_empty_stage_route():
    """The documented route (``reference/qpa.md`` § Fractions at given values):
    an empty stage at the fit's values returns its fraction bit for bit, with
    no esd, 0 free; the caller's own ``Structure`` still holds the seed."""
    from rietx import RefinementPlan, Stage

    _, _, fitted = _i1213_fit("real weak")
    values = {p.path: p.value for p in fitted.parameters
              if not any(x in p.path for x in (".cell.b", ".cell.c", "atoms.B.x"))}
    data, s, ins = _i1213_case("real weak")
    seed = s.phases[1].scale.value
    ref = Refinement(s, ins)
    ref.set_values(values)
    assert ref.result_ is None
    r = ref.fit(data, plan=RefinementPlan(stages=[Stage("evaluate", [])]),
                telemetry=False)
    assert r.statistics.n_free_parameters == 0
    q, q_fit = r.qpa.phases[1], fitted.qpa.phases[1]
    assert q.weight_fraction == q_fit.weight_fraction
    assert q.weight_fraction_stderr is None
    # no scale was refined, and each row says so of its own
    assert [x.conditional_on for x in r.qpa.phases] == [["phases.0.scale"],
                                                        ["phases.1.scale"]]
    assert s.phases[1].scale.value == seed
    assert ref.structure.phases[1].scale.value == values["phases.1.scale"]


@pytest.mark.xdist_group("qpa-issue-1213")
def test_an_empty_run_stage_on_a_fitted_object_refits_its_free_set():
    """The trap the same section names: ``run_stage`` with an empty stage on
    a fitted object continues the previous free set, so the value asked for
    is refitted away (WP-2073 leaves the semantics; this pins the docs)."""
    from rietx import Stage

    data, s, ins = _i1213_case("real weak")
    ref = Refinement(s, ins)
    ref.fit(data, plan=_i1213_plan(), telemetry=False)
    fitted = ref.structure.phases[1].scale.value
    ref.set_values({"phases.1.scale": 2 * fitted})
    r = ref.run_stage(data, Stage("evaluate", []), telemetry=False)
    assert r.statistics.n_free_parameters > 0
    # refitted away from the 2x asked for (100 % off); the weak phase's scale is a
    # flat direction, so the refit lands within 1e-2 of the first fit's value, not 1e-3
    # (1.7e-3 after the merge of main 52c336b5)
    assert ref.structure.phases[1].scale.value == pytest.approx(fitted, rel=1e-2)


# ----------------------------------------------------------------------
# What a fraction rests on (WP-2073, accepted by the maintainer 2026-11-17)
# ----------------------------------------------------------------------
@pytest.mark.xdist_group("qpa-issue-1213")
def test_the_unseen_phases_row_carries_its_support_and_what_it_is_conditional_on():
    """The unseen case: ``support_sigma`` is the number ``PHASE_UNCONSTRAINED``
    decided on (pinned equal, as ``at_bound`` is pinned to the bound test) and
    ``conditional_on`` is the phase's paths the answer stage held."""
    _, _, result = _i1213_fit("unseen")
    row = result.qpa.phases[1]
    (finding,) = _on_minor(result, "PHASE_UNCONSTRAINED")
    assert row.support_sigma == finding.value < 3
    held = [p for p in result.stages[-1].held if p.startswith("phases.1.")]
    assert "phases.1.lor_strain" in row.conditional_on
    assert row.conditional_on == sorted(held)
    assert result.qpa.phases[0].conditional_on == []        # LaB6: measured
    assert result.qpa.phases[0].support_sigma > 3


@pytest.mark.xdist_group("qpa-issue-1213")
def test_a_bound_is_a_condition_and_a_floor_is_not():
    """The absorbed case's strain refined onto the bound it was given
    (``BOUND_HIT``), so the fraction is conditional on it, and the row's list is
    the finding's path.  The real cases' widths sit on a zero floor, the
    correction off (``FLOOR_HIT``), which no fraction rests on."""
    _, _, absorbed = _i1213_fit("absorbed")
    bound = [p for d in absorbed.diagnostics if d.code == "BOUND_HIT"
             for p in d.where if p.startswith("phases.1.")]
    assert bound and absorbed.qpa.phases[1].conditional_on == sorted(bound)
    for name in ("real nano", "real weak"):
        _, _, real = _i1213_fit(name)
        assert any(d.code == "FLOOR_HIT" for d in real.diagnostics)
        assert real.qpa.phases[1].conditional_on == []
        assert real.qpa.phases[1].support_sigma > 3


@pytest.mark.xdist_group("qpa-issue-1213")
def test_a_joint_rows_conditions_are_the_bounds_and_never_a_floor():
    """The joint twin of the test above: LaB6's strain capped at half its true
    value refines onto the cap (``BOUND_HIT``) and CaF2's size onto its zero
    floor (``FLOOR_HIT``), so in each pattern LaB6's fraction is conditional
    on the cap and CaF2's on nothing."""
    from rietx import JointRefinement

    data, s, ins = _i1213_case("real weak")
    s.phases[0].lor_strain.value = 0.01             # drawn at 0.02
    s.phases[0].lor_strain.max = 0.01
    result = JointRefinement(s, [ins, ins.model_copy(deep=True)]).fit(
        [data, data.model_copy(deep=True)], plan=_i1213_plan())
    found = {d.code: d.where for d in result.diagnostics
             if d.code in ("BOUND_HIT", "FLOOR_HIT")}
    assert found == {"BOUND_HIT": ["phases.0.lor_strain"],
                     "FLOOR_HIT": ["phases.1.lor_size"]}
    for h in range(2):
        assert [q.conditional_on for q in result.for_pattern(h).qpa.phases] == [
            ["phases.0.lor_strain"], []]


@pytest.mark.xdist_group("qpa-issue-1213")
def test_the_qpa_table_carries_a_caveat_for_the_unseen_phase_and_none_for_real_weak():
    from rietx.io.exporters import qpa_table_csv

    _, _, unseen = _i1213_fit("unseen")
    caveats = [ln for ln in qpa_table_csv(unseen.qpa).splitlines()
               if ln.startswith("# Fractions conditional on")]
    assert len(caveats) == 1
    assert "CaF2 (" in caveats[0] and "phases.1.lor_strain" in caveats[0]
    assert "LaB6" not in caveats[0]
    _, _, weak = _i1213_fit("real weak")
    assert "conditional on" not in qpa_table_csv(weak.qpa)


@pytest.mark.xdist_group("qpa-issue-1213")
def test_a_qpa_trajectory_keeps_a_phase_unconstrained_point_and_marks_it():
    """Ruled 2026-11-17: the point's scale was measured and only its structure
    held, so it stays on the curve and says so (a number in a field, no
    threshold)."""
    from rietx.sequential import SequentialRefinement

    for name, marked in (("unseen", True), ("real weak", False)):
        data, s, ins = _i1213_case(name)
        series = SequentialRefinement(s, ins).fit([data], plan=_i1213_plan())
        traj = series.qpa_trajectory("CaF2")
        assert traj.positions == [0]                         # kept
        assert traj.unconstrained == [marked]
        row = series.entries[0].qpa.phases[1]
        assert traj.support_sigma == [row.support_sigma]
        assert traj.conditional_on == [row.conditional_on]
        assert ("PHASE_UNCONSTRAINED on this phase" in str(traj)) is marked


def _profile(fit_admissible):
    from rietx.schemas.fraction import FractionProfile, FractionProfilePoint

    pts = [FractionProfilePoint(axis="phases.1.lor_size", value=v, fwhm=v,
                                admissible=True, weight_fraction=w)
           for v, w in ((0.0, 0.02), (0.1, 0.20))]
    return FractionProfile(
        phase="CaF2", phase_index=1, axes=["phases.1.lor_size"],
        weight_fraction=0.02, weight_fraction_stderr=0.004, chi2_fit=110.0,
        chi2_best=100.0 if not fit_admissible else 110.0, delta_chi2_cut=4.0,
        fit_admissible=fit_admissible, points=pts, range_low=0.02,
        range_high=0.20, excess=22.0)


def test_the_range_suggestion_names_the_unmodelled_background_first_when_the_fit_is_not_admissible():
    """Ruled 2026-11-17: a range computed on an inadmissible fit is not a range
    of the fraction, so the suggestion says what to read it as before it says to
    quote the range."""
    from rietx.strategy.fraction_profile import fraction_diagnostics

    (ok,) = fraction_diagnostics(_profile(True))
    assert ok.suggestion.startswith("Quote the range")
    (bad,) = fraction_diagnostics(_profile(False))
    assert "did not reach the lowest basin" in bad.message
    assert bad.suggestion.index("unmodelled") < bad.suggestion.index("quote the range")
    assert not bad.suggestion.startswith("Quote the range")


def test_phase_conditions_reads_the_answer_stage_the_bound_test_and_the_histogram():
    """The one writer of ``conditional_on``: the last stage's holds (through
    ``held_reach``), the bound paths, a scoped path for its histogram only, a
    bare one for every histogram, and a phase's own scale only where its
    fraction is formed from it (``composed``) and no column moved it."""
    from rietx.refine import _phase_conditions
    from rietx.schemas.results import StageResult

    early = StageResult(name="a", status="converged", n_iterations=1,
                        cost_initial=1.0, cost_final=1.0,
                        held=["phases.1.cell.a"])
    last = StageResult(name="b", status="converged", n_iterations=1,
                       cost_initial=1.0, cost_final=1.0,
                       held=["phases.1.lor_strain", "phases.1.scale", "vars.A",
                             "pattern.1.phases.0.lor_size"],
                       held_reach={"vars.A": ["phases.0.cell.a"]})
    got = _phase_conditions([early, last], ["phases.0.atoms.La.biso"], 2)
    assert got == [["phases.0.atoms.La.biso", "vars.A"], ["phases.1.lor_strain"]]
    h0 = _phase_conditions([last], [], 2, hist=0)
    h1 = _phase_conditions([last], [], 2, hist=1, where_of=lambda p: f"H.{p}")
    assert "H.phases.0.lor_size" in h1[0] and "phases.0.lor_size" not in h0[0]
    assert _phase_conditions(None, [], 2) == [[], []]
    # a scale: unmoved and forming a fraction, or on a bound, never a held one
    # whose phase has no fraction
    scales = [f"phases.{ip}.scale" for ip in range(3)]
    assert _phase_conditions([last], [], 3, composed={0, 2}, moving={scales[0]}) == [
        ["vars.A"], ["phases.1.lor_strain"], [scales[2]]]
    assert _phase_conditions(None, [scales[0], scales[1]], 3, composed={0, 2},
                             moving=set(scales)) == [[scales[0]], [], []]


def _scale_fixed(how):
    """The real weak case with CaF2's scale fixed one of the three ways a caller
    has, at half the value the data give it."""
    data, s, ins = _i1213_case("real weak")
    s.phases[1].scale.value *= 0.5
    if how == "vary=False":
        s.phases[1].scale.vary = False
    ref = Refinement(s, ins)
    plan = _i1213_plan()
    if how == "hold":
        ref.hold("phases.1.scale")
    elif how == "plan":
        for stage in plan.stages:
            stage.turn_on = [g.replace("phases.*.scale", "phases.0.scale")
                             for g in stage.turn_on]
    return data, ref, ref.fit(data, plan=plan, telemetry=False)


@pytest.mark.parametrize("how", ["hold", "vary=False", "plan"])
def test_a_scale_the_fit_did_not_refine_is_on_its_phases_row(how):
    """The fraction is formed from the caller's number, whichever way the caller
    fixed it.  The support reading is high, since it reads the scale the data
    would give, so the row's list is the one place that says so."""
    from rietx.io.exporters import qpa_table_csv

    data, ref, result = _scale_fixed(how)
    lab6, caf2 = result.qpa.phases
    assert "phases.1.scale" not in {p.path for p in result.parameters}
    assert caf2.support_sigma > 3 and not _on_minor(result, "PHASE_UNCONSTRAINED")
    assert caf2.conditional_on == ["phases.1.scale"]
    assert lab6.conditional_on == []                     # refined, so measured
    (line,) = [ln for ln in qpa_table_csv(result.qpa).splitlines()
               if ln.startswith("# Fractions conditional on")]
    assert f"CaF2 (phases.1.scale; support_sigma={caf2.support_sigma:.2g})" in line
    assert "enters every phase's fraction" in line
    # the step the fit left says the same when it is drawn again
    ref.checkout(ref.history.head)
    ref._recompute_answer(data, covariance=False)
    assert [q.conditional_on for q in ref.result_.qpa.phases] == [[], ["phases.1.scale"]]


@pytest.mark.parametrize("driver", ["phases.0.scale", "vars.S"])
def test_a_scale_that_follows_another_is_measured_where_that_one_is(driver):
    """``moving_paths`` answers it, never the row's own flag: a scale tied to a
    refined one, directly or through a variable, is not listed, and the same tie
    with its source held is."""
    listed = []
    for held in (False, True):
        data, s, ins = _i1213_case("real weak")
        ratio = s.phases[1].scale.value / s.phases[0].scale.value
        ref = Refinement(s, ins)
        plan = _i1213_plan()
        if driver == "vars.S":
            ref.add_variable("S", s.phases[0].scale.value, min=0.0)
            plan.stages[0].turn_on.append("vars.S")
            ref.tie("phases.0.scale", "vars.S")
        ref.tie("phases.1.scale", driver, scale=ratio)
        if held:
            ref.hold(driver)
        result = ref.fit(data, plan=plan, telemetry=False)
        listed.append([q.conditional_on for q in result.qpa.phases])
    assert listed == [[[], []], [["phases.0.scale"], ["phases.1.scale"]]]


def test_a_scale_on_its_bound_is_listed_and_a_lone_phases_scale_is_not():
    """A bound is a condition on the scale as on any path.  A lone phase is 100 %
    whatever its scale, so a held one conditions nothing."""
    data, s, ins = _i1213_case("real weak")
    s.phases[1].scale.value *= 0.4
    s.phases[1].scale.max = 1.2 * s.phases[1].scale.value
    capped = Refinement(s, ins).fit(data, plan=_i1213_plan(), telemetry=False)
    assert "phases.1.scale" in {p for d in _on_minor(capped, "BOUND_HIT") for p in d.where}
    assert capped.qpa.phases[1].conditional_on == ["phases.1.scale"]

    data, s, ins = _i1213_case("real weak")
    s.phases[1:] = []
    lone = Refinement(s, ins)
    lone.hold("phases.0.scale")
    (row,) = lone.fit(data, plan=_i1213_plan(), telemetry=False).qpa.phases
    assert row.weight_fraction == 1.0 and row.conditional_on == []


def test_a_variable_on_its_bound_is_followed_to_the_scale_it_drives():
    """``BOUND_HIT`` names the variable alone; the row names the scale."""
    data, s, ins = _i1213_case("real weak")
    top = 1.2 * 0.4 * s.phases[1].scale.value
    ref = Refinement(s, ins)
    ref.add_variable("S", 0.4 * s.phases[1].scale.value, min=0.0, max=top)
    ref.tie("phases.1.scale", "vars.S")
    plan = _i1213_plan()
    plan.stages[0].turn_on.append("vars.S")
    result = ref.fit(data, plan=plan, telemetry=False)
    assert "vars.S" in {p for d in result.diagnostics if d.code == "BOUND_HIT"
                        for p in d.where}
    assert [q.conditional_on for q in result.qpa.phases] == [[], ["phases.1.scale"]]


def test_the_table_calls_no_absent_fraction_conditional():
    """A phase with no line in range has no fraction, and its own line says why;
    the paths the stage held of it stay on the row."""
    from rietx.io.exporters import qpa_table_csv

    data, s, ins = _i1213_case("real weak")
    # LaB6's (100) at 21.4° is in this range and no line of CaF2 is
    result = Refinement(s, ins).fit(data, plan=_i1213_plan(), telemetry=False,
                                    two_theta_limits=(20.2, 27.0))
    row = result.qpa.phases[1]
    assert row.weight_fraction is None and row.conditional_on
    assert "phases.1.scale" not in row.conditional_on
    text = qpa_table_csv(result.qpa)
    assert "CaF2 not measured" in text and "Fractions conditional on" not in text


def test_a_joint_row_lists_a_scale_its_own_pattern_did_not_refine():
    """Held in one pattern, on that pattern's row alone."""
    from rietx import JointRefinement

    data, s, ins = _i1213_case("real weak")
    ref = JointRefinement(s, [ins, ins.model_copy(deep=True)])
    ref.hold("pattern.1.phases.1.scale")
    result = ref.fit([data, data.model_copy(deep=True)], plan=_i1213_plan())
    assert [[q.conditional_on for q in result.for_pattern(h).qpa.phases]
            for h in range(2)] == [[[], []], [[], ["pattern.1.phases.1.scale"]]]


def test_a_series_point_names_a_scale_its_pattern_did_not_refine():
    """No finding fires on it, so ``unconstrained`` is ``False`` and
    ``conditional_on`` is what tells the curve's reader."""
    from rietx.sequential import SequentialRefinement

    data, s, ins = _i1213_case("real weak")
    s.phases[1].scale.vary = False
    series = SequentialRefinement(s, ins).fit([data], plan=_i1213_plan())
    traj = series.qpa_trajectory("CaF2")
    assert traj.conditional_on == [["phases.1.scale"]]
    assert traj.unconstrained == [False]
    assert series.qpa_trajectory("LaB6").conditional_on == [[]]


def _two_phase_qpa_case():
    data, s, ins = _i1213_case("real weak")
    ref = Refinement(s, ins)
    return data, ref


def test_refinement_qpa_forms_fractions_at_the_held_values_with_no_fit():
    from rietx.optimize.qpa import weight_fractions

    data, ref = _two_phase_qpa_case()
    q = ref.qpa(data)
    assert ref.result_ is None                       # nothing was fitted
    assert [r.weight_fraction_stderr for r in q.phases] == [None, None]
    assert [r.support_sigma for r in q.phases] == [None, None]
    assert [r.conditional_on for r in q.phases] == [None, None]
    assert q.esd_basis is None
    assert abs(sum(r.weight_fraction for r in q.phases) - 1.0) < 1e-12
    # a caller's covariance is propagated through whole, and the record says
    # where the esds came from
    cov = np.array([[4e-10, 1e-10], [1e-10, 9e-12]])
    qc = ref.qpa(data, scale_cov=cov)
    _, sigma, indep = weight_fractions([r.zmv for r in q.phases],
                                       [r.scale for r in q.phases], cov)
    assert [r.weight_fraction_stderr for r in qc.phases] == list(sigma)
    assert not np.allclose(sigma, indep)             # the correlation counts
    assert [r.weight_fraction for r in qc.phases] == [r.weight_fraction for r in q.phases]
    assert "drops the scales' correlations" in qc.esd_basis
    from rietx.io.exporters import qpa_table_csv
    assert "# weight_fraction_esd: propagated through the scale covariance" in qpa_table_csv(qc)
    with pytest.raises(ValueError, match="2 x 2") as wrong:
        ref.qpa(data, scale_cov=np.eye(3))
    assert "have none" not in str(wrong.value)
    # LaB6's (100) at 21.4° is in this range and no line of CaF2 is
    tt = np.arange(20.5, 22.5, 0.02)
    narrow = PatternData(two_theta=tt.tolist(), intensity=[10.0] * tt.size)
    with pytest.raises(ValueError, match=r"1 x 1 .*\(phases \[1\] have none\)"):
        ref.qpa(narrow, scale_cov=np.eye(3))


@pytest.mark.parametrize("kernels", [False, True], ids=["numpy", "compiled"])
def test_refinement_qpa_reproduces_the_fits_fraction_bit_for_bit(kernels):
    """The acceptance: QPA at the fit's own values is the fit's W, bit for
    bit.  A bit-identity assertion declares its path (tests/CLAUDE.md), so the
    fit and the call run under each tier in turn, never the inherited one."""
    from rietx.model import compiled

    was = compiled.set_enabled(kernels)
    try:
        data, s, ins = _i1213_case("real weak")
        ref = Refinement(s, ins)
        fitted = ref.fit(data, plan=_i1213_plan(), telemetry=False)
        q = ref.qpa(data)
    finally:
        compiled.set_enabled(was)
    assert q.phases[1].weight_fraction == fitted.qpa.phases[1].weight_fraction
    assert q.phases[0].weight_fraction == fitted.qpa.phases[0].weight_fraction


@pytest.mark.parametrize("kernels", [False, True], ids=["numpy", "compiled"])
def test_a_fits_own_scale_covariance_gives_its_esds_through_refinement_qpa(kernels):
    """WP-2073's last acceptance clause, the follow-up on #1477: a supplied
    scale covariance reproduces the fit's own esd.  The fit's record carries
    the block its esds were propagated through (``QuantitativePhaseAnalysis.
    scale_cov``, rows named by ``scale_cov_paths``); handed back to
    ``Refinement.qpa`` at the fit's values it gives the fit's esds bit for bit.
    The negative arm: the diagonal alone, which is what the esds give a
    caller, moves them, so the test can tell the block from its diagonal.
    Both runs under one declared kernel tier (tests/CLAUDE.md)."""
    from rietx.model import compiled
    from rietx.optimize.qpa import weight_fractions
    from rietx.schemas.results import RefinementResult

    was = compiled.set_enabled(kernels)
    try:
        data, s, ins = _i1213_case("real weak")
        ref = Refinement(s, ins)
        fitted = ref.fit(data, plan=_i1213_plan(), telemetry=False)
        cov = fitted.qpa.scale_cov
        q = ref.qpa(data, scale_cov=cov)
    finally:
        compiled.set_enabled(was)
    assert fitted.qpa.scale_cov_paths == ["phases.0.scale", "phases.1.scale"]
    c = np.asarray(cov)
    assert c.shape == (2, 2) and c[0, 1] != 0.0
    assert np.isclose(c[0, 1], c[1, 0], rtol=1e-12)  # symmetric to rounding
    stderr = {p.path: p.stderr for p in fitted.parameters}
    assert np.allclose(np.sqrt(np.diag(c)),
                       [stderr[p] for p in fitted.qpa.scale_cov_paths], rtol=1e-9)
    esd = [r.weight_fraction_stderr for r in fitted.qpa.phases]
    assert None not in esd
    assert [r.weight_fraction_stderr for r in q.phases] == esd
    assert q.scale_cov == cov and q.scale_cov_paths == fitted.qpa.scale_cov_paths
    _, diagonal_only, _ = weight_fractions([r.zmv for r in q.phases],
                                           [r.scale for r in q.phases],
                                           np.diag(np.diag(c)))
    assert not np.allclose(diagonal_only, esd, rtol=1e-6)
    # the block survives the result's JSON round trip, as numbers
    back = RefinementResult.model_validate_json(fitted.model_dump_json())
    assert back.qpa.scale_cov == cov
    # no covariance given, none recorded
    assert ref.qpa(data).scale_cov is None


def test_refinement_qpa_reads_the_last_fits_range():
    """A phase with no line in the fitted range had no fraction in the fit, and
    ``qpa(data)`` gave it one from its untouched scale (WP-2328)."""
    from rietx import RefinementPlan, Stage

    data, s, ins = _i1213_case("real weak")
    ref = Refinement(s, ins)
    # LaB6's (100) at 21.4° is in this range and no line of CaF2 is
    fitted = ref.fit(data, two_theta_limits=(20.5, 22.5), telemetry=False,
                     plan=RefinementPlan(stages=[Stage("s", ["phases.*.scale"])]))
    assert fitted.qpa.unmeasured_phases == ["CaF2"]
    q = ref.qpa(data)
    assert q.unmeasured_phases == ["CaF2"]
    assert [p.weight_fraction for p in q.phases] == [
        p.weight_fraction for p in fitted.qpa.phases]
    # the same quantity by the other route
    shown = ref.evaluate(data).qpa
    assert shown.unmeasured_phases == ["CaF2"]
    assert [p.weight_fraction for p in shown.phases] == [
        p.weight_fraction for p in q.phases]
    whole = (data.two_theta[0], data.two_theta[-1])
    assert ref.qpa(data, two_theta_limits=whole).unmeasured_phases == []


def test_a_fits_scale_covariance_fits_refinement_qpa_with_a_phase_out_of_range():
    """The fit's block holds the measured phases' scales alone, so ``qpa(data)``
    has to leave out the phase the fit left out (WP-2328)."""
    from rietx import RefinementPlan, Stage

    data, s, ins = _i1213_case("real weak")
    small = s.phases[0].model_copy(deep=True)
    small.name = "small cell"
    for edge in ("a", "b", "c"):  # first line at 45 degrees
        getattr(small.cell, edge).value = 2.0
    s = Structure(phases=[*s.phases, small])
    ref = Refinement(s, ins)
    fitted = ref.fit(data, two_theta_limits=(20.5, 40.0), telemetry=False,
                     plan=RefinementPlan(stages=[Stage("s", ["phases.*.scale"])]))
    assert fitted.qpa.unmeasured_phases == ["small cell"]
    assert np.shape(fitted.qpa.scale_cov) == (2, 2)
    q = ref.qpa(data, scale_cov=fitted.qpa.scale_cov)
    assert [p.weight_fraction_stderr for p in q.phases] == [
        p.weight_fraction_stderr for p in fitted.qpa.phases]


def test_refinement_qpa_raises_naming_the_case_when_there_is_no_fraction():
    """Design Rule 4: a verb raises on failure, and the message names which
    case holds, where the fit path reports the same cases as fields."""
    data, ref = _two_phase_qpa_case()
    below = PatternData(two_theta=np.arange(5.0, 6.0, 0.02).tolist(),
                        intensity=[10.0] * 50)
    with pytest.raises(ValueError, match=r"no reflection of phase 0 \(LaB6\), "
                                         r"phase 1 \(CaF2\) lies in the data's range"):
        ref.qpa(below)
    ref.set_values({"phases.0.scale": 0.0, "phases.1.scale": 0.0})
    with pytest.raises(ValueError, match=r"non-positive Σ S·ZMV \(phases\.0\.scale, "
                                         r"phases\.1\.scale at or below zero\)"):
        ref.qpa(data)
    # the positive arm: one scale back above zero forms fractions again
    ref.set_values({"phases.0.scale": 1e-3})
    assert ref.qpa(data).phases[0].weight_fraction == 1.0


def test_a_joint_rows_support_is_its_histograms_and_the_finding_reads_the_largest(
        monkeypatch):
    """On a joint fit each histogram's QPA row carries the phase's reading in
    that histogram (the scale its fraction is formed from), and the number
    ``PHASE_UNCONSTRAINED``'s joint statement decides on is the largest of
    them: CaF2 plain in the real-weak pattern, absent from the unseen one."""
    from rietx import JointRefinement, joint

    handed: list[np.ndarray] = []
    inner = joint._phase_support_diagnostics

    def spy(support, *args, **kw):
        handed.append(np.array(support, dtype=float))
        return inner(support, *args, **kw)

    monkeypatch.setattr(joint, "_phase_support_diagnostics", spy)
    d0, s, i0 = _i1213_case("real weak")
    d1, _, i1 = _i1213_case("unseen")
    result = JointRefinement(s, [i0, i1]).fit([d0, d1], plan=_i1213_plan())
    rows = np.array([[q.support_sigma for q in result.for_pattern(h).qpa.phases]
                     for h in range(2)])
    (decided,) = handed
    assert np.array_equal(decided, rows.max(axis=0))       # pinned, bit for bit
    assert rows[0, 1] > 3 > rows[1, 1]                     # the rows differ
    assert not [d for d in result.diagnostics if d.code == "PHASE_UNCONSTRAINED"]


def test_a_qpa_trajectory_keeps_a_rows_none_and_marks_a_held_variable():
    """``conditional_on`` is appended as the row carries it (``None`` is no
    measurement, ``[]`` one), and a finding naming only a held ``vars.X`` marks
    the phase whose row lists it (``held_reach`` put it there)."""
    from rietx.schemas.common import Diagnostic
    from rietx.schemas.results import QuantitativePhaseAnalysis
    from rietx.schemas.sequential import SeriesEntry, SeriesResult

    def entry(i, conditional_on, where):
        rows = [PhaseQuantity(name=n, weight_fraction=w, scale=1.0, z=1,
                              molar_mass=1.0, cell_mass=1.0, cell_volume=1.0,
                              zmv=1.0, support_sigma=sg,
                              conditional_on=c)
                for n, w, sg, c in (("LaB6", 0.9, 50.0, []),
                                    ("CaF2", 0.1, 1.2, conditional_on))]
        diags = ([] if where is None else
                 [Diagnostic(level="warning", code="PHASE_UNCONSTRAINED",
                             message="m", where=where, value=1.2)])
        return SeriesEntry(index=i, x=float(i), label=f"{300 + i} K",
                           qpa=QuantitativePhaseAnalysis(
                               phases=rows, unmeasured_phases=["Si"] if i == 1 else []),
                           diagnostics=diags)

    series = SeriesResult(entries=[entry(0, None, None), entry(1, [], None),
                                   entry(2, ["vars.A"], ["vars.A"])])
    caf2 = series.qpa_trajectory("CaF2")
    assert caf2.conditional_on == [None, [], ["vars.A"]]
    assert caf2.unconstrained == [False, False, True]
    # each caveat names the pattern by its label
    assert "301 K: relative to the phases seen; Si not measured" in str(caf2)
    assert ("302 K: PHASE_UNCONSTRAINED on this phase; the fraction is "
            "conditional on vars.A") in str(caf2)
    assert series.qpa_trajectory("LaB6").unconstrained == [False, False, False]


def test_a_qpa_trajectory_carries_the_molar_and_calibration_fields():
    """Per point, from that pattern's row: the fractions in percent, the unit of
    ``value`` and ``stderr``, and ``None`` where the row has none (#1653)."""
    from rietx.schemas.results import QuantitativePhaseAnalysis
    from rietx.schemas.sequential import SeriesEntry, SeriesResult

    full = dict(weight_fraction_stderr=0.01, mole_fraction=0.2,
                mole_fraction_stderr=0.02, mole_fraction_formula_unit=0.3,
                mole_fraction_formula_unit_stderr=0.03,
                weight_fraction_calibration_stderr=0.004,
                cell_mass_calibration="PONKCS", element_counts={"Ca": 4.0, "F": 8.0})
    series = SeriesResult(entries=[
        SeriesEntry(index=i, x=float(i), qpa=QuantitativePhaseAnalysis(phases=[
            PhaseQuantity(name="CaF2", weight_fraction=0.1, scale=1.0,
                          cell_mass=1.0, cell_volume=1.0, zmv=1.0, **extra)]))
        for i, extra in enumerate((full, {}))])
    t = series.qpa_trajectory("CaF2")
    assert t.stderr == [1.0, None]
    assert t.mole_fraction == [20.0, None]
    assert t.mole_fraction_stderr == [2.0, None]
    assert t.mole_fraction_formula_unit == [30.0, None]
    assert t.mole_fraction_formula_unit_stderr == [3.0, None]
    assert t.weight_fraction_calibration_stderr == [0.4, None]
    assert t.cell_mass_calibration == ["PONKCS", None]
    assert t.element_counts == [{"Ca": 4.0, "F": 8.0}, None]


@pytest.mark.slow
@pytest.mark.xdist_group("qpa-issue-1213")
def test_the_issue_1213_fits_are_drawn_for_inspection():
    """obs/calc/diff for each case, to ``tests/output/`` (gitignored)."""
    import matplotlib.pyplot as plt

    out = Path(__file__).parent / "output"
    out.mkdir(exist_ok=True)
    for name in ("unseen", "absorbed", "real nano", "real weak"):
        _, _, result = _i1213_fit(name)
        path = out / f"qpa_issue1213_{name.replace(' ', '_')}.png"
        result.plot(path)
        plt.close("all")
        assert path.exists()
