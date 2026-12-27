"""A soft restraint on a linear sum of parameters across phases (WP-1942, #212).

`LinearRestraint` lives on `Structure.restraints` and compiles to one row
√w·(Σ cₖ·pₖ − target)/σ inside the soft-restraint block, beside the phases'
own rows.  `elemental_ratio_restraint` builds one for a conserved elemental
ratio from the phases' element counts and cell volumes.

Two synthetic two-phase cases carry the acceptance.  Cu and Ni, both fcc, on
one cell edge: their form factors differ by about one electron at every s, so
the pattern fixes the total and leaves the partition flat (an unrestrained
fit's weight fraction carries an esd near 1), and only the declared ratio
decides it.  The same pair on their own cells (3.615 and 3.524 Å): the lines
separate at high angle, the data measure the partition themselves, and a
declared ratio the data contradict shows in the row's `deviation_over_sigma`.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx import PatternData, Refinement, Stage
from rietx.model.forward import compile_model
from rietx.model.restraints import (
    elemental_ratio_restraint,
    restraint_partials,
    restraint_residual,
    summarise_restraints,
)
from rietx.optimize.qpa import phase_zmv
from rietx.params.vector import ParameterTable
from rietx.schemas.common import Parameter as P
from rietx.schemas.structure import (
    Atom,
    Cell,
    ExtractedIntensities,
    LinearRestraint,
    Phase,
    Structure,
)

OUT = Path(__file__).parent / "output"
S_CU, S_NI = 1.0e-3, 0.6e-3
FLAT = (3.60, 3.60)          # one edge: the partition is flat
SEPARATE = (3.615, 3.524)    # the metals' own edges: the data measure it
TT = np.arange(30.0, 130.0, 0.02)
STAGE = ["phases.*.scale", "instrument.background.*"]


def _fcc(name: str, species: str, a: float, scale: float) -> Phase:
    return Phase(name=name, space_group="F m -3 m", cell=Cell.cubic(a),
                 atoms=[Atom(label=species, species=species, x=P(value=0.0),
                             y=P(value=0.0), z=P(value=0.0), biso=P(value=0.5))],
                 scale=P(value=scale, min=0.0))


def _pair(cells, scales=(S_CU, S_NI), restraints=()) -> Structure:
    return Structure(phases=[_fcc("Cu", "Cu", cells[0], scales[0]),
                             _fcc("Ni", "Ni", cells[1], scales[1])],
                     restraints=list(restraints))


def _instrument() -> rx.Instrument:
    ins = rx.Instrument.debye_scherrer(wavelength=1.5406)
    ins.source.dispersion = None      # declared: the test pins numbers
    ins.profile.w.value = 8e-3
    return ins


def _pattern(cells, seed: int = 3, scales=(S_CU, S_NI)) -> PatternData:
    truth = _pair(cells, scales)
    blank = PatternData(two_theta=TT.tolist(), intensity=np.zeros_like(TT).tolist())
    model = compile_model(truth, _instrument(), blank, mode="rietveld")
    table = ParameterTable(truth, _instrument())
    y = model.evaluate(table.decode(table.x0())) + 50.0
    y = np.random.default_rng(seed).poisson(y).astype(float)
    return PatternData(two_theta=TT.tolist(), intensity=y.tolist())


def _truth(cells, scales=(S_CU, S_NI)) -> tuple[float, float]:
    """(true W_Cu, true moles Cu / moles Ni) of the synthetic specimen."""
    z = [phase_zmv("F m -3 m", (a, a, a, 90.0, 90.0, 90.0), [(sp, 0, 0, 0, 1.0)])
         for sp, a in zip(("Cu", "Ni"), cells, strict=True)]
    w = scales[0] * z[0].zmv / (scales[0] * z[0].zmv + scales[1] * z[1].zmv)
    ratio = (scales[0] * z[0].cell_volume * z[0].element_counts["Cu"]
             / (scales[1] * z[1].cell_volume * z[1].element_counts["Ni"]))
    return w, ratio


def _fit(cells, pattern, restraints=()):
    """One scale-and-background stage from equal starting scales."""
    ref = Refinement(_pair(cells, (8e-4, 8e-4), restraints), _instrument(),
                     history=False)
    return ref.run_stage(pattern, Stage("scales", STAGE))


def _ratio_row(cells, ratio, sigma):
    """The ratio row as a caller would declare it: at refined-scale values,
    here the truth's, so D₀ is the specimen's own denominator."""
    return elemental_ratio_restraint(_pair(cells), "Cu", "Ni", ratio, sigma)


# ----------------------------------------------------------------------
# the schema
# ----------------------------------------------------------------------
def test_the_row_round_trips_through_json():
    row = LinearRestraint(terms=[("phases.0.scale", 1.0), ("phases.1.scale", -2.5)],
                          target=0.1, sigma=0.02, weight=3.0, label="Cu/Ni",
                          occupancies={"phases.0.atoms.Cu.occ": 1.0,
                                       "phases.1.atoms.Ni.occ": 0.5})
    s = _pair(FLAT, restraints=[row])
    back = Structure.model_validate_json(s.model_dump_json())
    assert back == s and back.restraints == [row]


def test_a_structure_without_rows_reads_as_before():
    """Additive and defaulted: a stored structure with no key opens unchanged."""
    s = _pair(FLAT)
    stored = s.model_dump(mode="json")
    del stored["restraints"]
    assert Structure.model_validate(stored) == s


@pytest.mark.parametrize("terms, match", [
    ([("phases.0.scale", 1.0), ("phases.0.scale", 2.0)], "twice"),
    ([("phases.*.scale", 1.0)], "globs"),
    ([("phases.0.scale", 0.0)], "nonzero"),
    ([("phases.0.scale", float("nan"))], "finite"),
    ([], "at least 1"),
])
def test_a_malformed_row_is_refused(terms, match):
    with pytest.raises(ValueError, match=match):
        LinearRestraint(terms=terms, sigma=1.0)


def test_a_row_naming_a_phase_the_structure_lacks_is_refused():
    row = LinearRestraint(terms=[("phases.2.scale", 1.0)], sigma=1.0)
    with pytest.raises(ValueError, match="has 2 phase"):
        _pair(FLAT, restraints=[row])


def test_a_row_naming_an_entry_the_table_lacks_names_itself():
    row = LinearRestraint(terms=[("phases.0.nonesuch", 1.0)], sigma=1.0)
    with pytest.raises(ValueError, match="linear restraint 0 names phases.0.nonesuch"):
        _fit(FLAT, _pattern(FLAT), [row])


def test_a_phase_removed_by_an_edit_takes_its_carried_row_with_it():
    """The row is renumbered with the phases, through ``carry_restraints``:
    one naming a phase the edit removed is dropped and named."""
    row = LinearRestraint(terms=[("phases.0.scale", 1.0), ("phases.1.scale", -1.0)],
                          sigma=1.0)
    keep = LinearRestraint(terms=[("phases.1.scale", 1.0)], sigma=1.0)
    ref = Refinement(_pair(SEPARATE, restraints=[row, keep]), _instrument(),
                     history=False)
    edited = ref.structure.model_copy(update={"phases": [ref.structure.phases[1]]})
    with pytest.warns(UserWarning, match="linear restraint 0"):
        ref.edit(structure=edited)
    assert [r.terms for r in ref.structure.restraints] == [[("phases.0.scale", 1.0)]]


def test_a_trailing_phase_removed_by_an_edit_drops_the_row_that_named_it():
    """``atom_moves`` gives no key to a phase number past the new list, so the
    carry reads such a path as gone rather than refusing the edit."""
    row = LinearRestraint(terms=[("phases.1.scale", 1.0)], sigma=1.0)
    ref = Refinement(_pair(SEPARATE, restraints=[row]), _instrument(), history=False)
    edited = ref.structure.model_copy(update={"phases": [ref.structure.phases[0]]})
    with pytest.warns(UserWarning, match="linear restraint 0"):
        ref.edit(structure=edited)
    assert ref.structure.restraints == []


def test_deleting_a_row_in_an_edit_that_renumbers_phases_is_refused():
    """The place rule of a phase's own list (WP-2121): the row behind a deleted
    one moves up a place, and in the same edit that renumbers its phases its
    paths could mean either numbering."""
    third = _fcc("Al", "Al", 4.05, 5e-4)
    rows = [LinearRestraint(terms=[("phases.0.scale", 1.0)], sigma=1.0),
            LinearRestraint(terms=[("phases.1.scale", 1.0)], sigma=1.0, label="ni")]
    s = Structure(phases=[*_pair(SEPARATE).phases, third], restraints=rows)
    ref = Refinement(s, _instrument(), history=False)
    edited = ref.structure.model_copy(update={
        "phases": ref.structure.phases[1:], "restraints": rows[1:]})
    with pytest.raises(ValueError, match="linear restraint 0 differs"):
        ref.edit(structure=edited)


# ----------------------------------------------------------------------
# compile, residual, partials, report
# ----------------------------------------------------------------------
def test_the_row_is_the_coefficient_sum_and_its_partials_are_the_coefficients():
    row = LinearRestraint(terms=[("phases.0.scale", 2.0), ("phases.1.scale", -3.0),
                                 ("phases.1.cell.a", 0.25)],
                          target=0.5, sigma=0.01, weight=4.0)
    s = _pair(SEPARATE, restraints=[row])
    model = compile_model(s, _instrument(), _pattern(SEPARATE), mode="rietveld")
    table = ParameterTable(s, _instrument())
    values = table.decode(table.x0())
    total = 2.0 * S_CU - 3.0 * S_NI + 0.25 * SEPARATE[1]
    pref = np.sqrt(4.0) / 0.01
    assert float(restraint_residual(model.restraints, values)[0]) == pytest.approx(
        (total - 0.5) * pref, rel=1e-14)
    r_phys = restraint_partials(model.restraints, values, table)
    idx = table._paths
    assert r_phys[0, idx["phases.0.scale"]] == pytest.approx(2.0 * pref, rel=1e-15)
    assert r_phys[0, idx["phases.1.scale"]] == pytest.approx(-3.0 * pref, rel=1e-15)
    assert r_phys[0, idx["phases.1.cell.a"]] == pytest.approx(0.25 * pref, rel=1e-15)
    assert np.count_nonzero(r_phys) == 3
    rep = summarise_restraints(model.restraints, values)
    (r,) = rep.rows
    assert (r.kind, r.path, r.phase_index) == ("linear", "restraints.0", None)
    assert r.computed == pytest.approx(total, rel=1e-14)


def test_the_row_is_rietveld_only():
    row = LinearRestraint(terms=[("phases.0.scale", 1.0)], sigma=1.0)
    s = _pair(SEPARATE, restraints=[row])
    model = compile_model(s, _instrument(), _pattern(SEPARATE), mode="lebail")
    assert model.restraints is None


# ----------------------------------------------------------------------
# the helper
# ----------------------------------------------------------------------
def test_the_ratio_row_reads_the_ratio_minus_its_target_at_the_declared_scales():
    """At the scales it was declared at, the row is r − ratio exactly, so
    ``sigma`` is a σ on the ratio itself."""
    w, ratio = _truth(SEPARATE)
    s = _pair(SEPARATE)
    row = elemental_ratio_restraint(s, "Cu", "Ni", 1.5, 0.02)
    assert row.occupancies == {"phases.0.atoms.Cu.occ": 1.0,
                               "phases.1.atoms.Ni.occ": 1.0}
    value = sum(c * s.phases[int(p.split(".")[1])].scale.value for p, c in row.terms)
    assert value == pytest.approx(ratio - 1.5, rel=1e-12)
    assert row.label == "Cu/(Ni) = 1.5"


def test_the_ratio_row_refuses_what_it_cannot_build():
    s = _pair(SEPARATE)
    with pytest.raises(ValueError, match="both sides"):
        elemental_ratio_restraint(s, "Cu", ["Cu", "Ni"], 1.0, 0.1)
    with pytest.raises(ValueError, match=r"no phase spanned holds \['Al'\]"):
        elemental_ratio_restraint(s, "Cu", "Al", 1.0, 0.1)
    # a misspelt or absent numerator would drive the other side's scales to 0
    with pytest.raises(ValueError, match=r"no phase spanned holds \['Zn'\]"):
        elemental_ratio_restraint(s, "Zn", "Ni", 1.0, 0.1)
    # an ion names its element
    assert elemental_ratio_restraint(s, "Cu2+", "Ni", 1.5, 0.1).terms


@pytest.mark.parametrize("phases, error, match", [
    ([0, 2], ValueError, r"phases\[1\] is 2, but the structure has 2 phase\(s\)"),
    ([0, -1], ValueError, r"phases\[1\] is -1, but the structure has 2 phase\(s\)"),
    ([0, 0, 1], ValueError, r"phases names phase 0 twice"),
    ([0, 1.0], TypeError, r"phases\[1\] is 1\.0, not an integer"),
    ([0, True], TypeError, r"phases\[1\] is True, not an integer"),
    (1, TypeError, r"phases must be a list of phase indices, got 1"),
])
def test_the_ratio_row_refuses_a_phase_index_it_cannot_honour(phases, error, match):
    """Each index is a distinct non-negative integer below the phase count,
    checked before any volume or count is read (Design Rule 4): past the end
    raised a bare IndexError, a negative one built ``phases.-1.scale``, which
    no table holds, and a repeat was caught only after the work."""
    s = _pair(SEPARATE)
    with pytest.raises(error, match=match) as info:
        elemental_ratio_restraint(s, "Cu", "Ni", 1.5, 0.1, phases=phases)
    assert "by its index, 0 to 1, or leave phases=None" in str(info.value)
    # numpy integers are indices too
    assert elemental_ratio_restraint(s, "Cu", "Ni", 1.5, 0.1,
                                     phases=np.arange(2)).terms


# ----------------------------------------------------------------------
# the acceptance: a flat partition decided by the ratio; a wrong ratio reported
# ----------------------------------------------------------------------
@pytest.fixture(scope="module")
def flat_pattern():
    return _pattern(FLAT)


@pytest.fixture(scope="module")
def separate_pattern():
    return _pattern(SEPARATE)


def test_diffraction_alone_leaves_the_flat_partition_unmeasured(flat_pattern):
    """The premise: unrestrained, W_Cu's esd is of order one (0.97 measured)."""
    res = _fit(FLAT, flat_pattern)
    assert res.qpa.phases[0].weight_fraction_stderr > 0.3


def test_the_declared_ratio_decides_a_flat_partition(flat_pattern):
    """Restrained at the true ratio (σ 0.02), the fit recovers the true weight
    fractions within their esds; measured 0.643426 ± 0.0032 against 0.643425."""
    w_true, ratio = _truth(FLAT)
    res = _fit(FLAT, flat_pattern, [_ratio_row(FLAT, ratio, 0.02)])
    q = res.qpa.phases[0]
    assert abs(q.weight_fraction - w_true) < q.weight_fraction_stderr
    assert q.weight_fraction_stderr < 0.01
    assert abs(res.restraints.rows[0].deviation_over_sigma) < 0.1
    _save(res, "linear_restraint_flat.png")


def test_a_ratio_the_data_cannot_see_is_never_in_tension(flat_pattern):
    """The other side of a flat partition: wrong by 5σ, the row is still met,
    since nothing in the pattern disagrees.  A ratio is checked only where the
    data measure the partition themselves (the next test)."""
    _, ratio = _truth(FLAT)
    res = _fit(FLAT, flat_pattern, [_ratio_row(FLAT, ratio + 0.1, 0.02)])
    assert abs(res.restraints.rows[0].deviation_over_sigma) < 0.1


def test_a_ratio_wrong_by_five_sigma_is_reported_under_one_key(separate_pattern):
    """Where the data measure the partition (W_Cu ± 0.002 unrestrained), a
    ratio declared 5σ off ends −3.6σ from its target on one report row, keyed
    on the restraint and not its paths; the true ratio ends within 1σ.  No code
    says so (WP-2005 removed ``RESTRAINT_TENSION``): the row is the report.

    The value is the fixed noise draw's (seed 3), not the solver's: refitting
    from a start scale moved by (1 + k·1e-14), k = ±1, ±3, ±7, 20, moved
    −3.616085σ by under 1e-12σ (darwin arm64, 2026-11-25)."""
    _, ratio = _truth(SEPARATE)
    good = _fit(SEPARATE, separate_pattern, [_ratio_row(SEPARATE, ratio, 0.02)])
    assert abs(good.restraints.rows[0].deviation_over_sigma) < 1.0
    bad = _fit(SEPARATE, separate_pattern, [_ratio_row(SEPARATE, ratio + 0.1, 0.02)])
    (row,) = bad.restraints.rows
    assert (row.kind, row.path) == ("linear", "restraints.0")
    assert row.deviation_over_sigma == pytest.approx(-3.6, abs=0.1)
    assert "RESTRAINT_TENSION" not in {d.code for d in bad.diagnostics}
    _save(bad, "linear_restraint_tension.png")


def test_freeing_an_occupancy_the_coefficients_read_is_reported(separate_pattern):
    _, ratio = _truth(SEPARATE)
    ref = Refinement(_pair(SEPARATE, (8e-4, 8e-4), [_ratio_row(SEPARATE, ratio, 0.02)]),
                     _instrument(), history=False)
    res = ref.run_stage(separate_pattern,
                        Stage("occ", [*STAGE, "phases.1.atoms.Ni.occ"]))
    (d,) = [d for d in res.diagnostics if d.code == "LINEAR_RESTRAINT_STALE"]
    assert d.where == ["restraints.0", "phases.1.atoms.Ni.occ"]
    assert "phases.1.atoms.Ni.occ 1 -> " in d.message
    quiet = _fit(SEPARATE, separate_pattern, [_ratio_row(SEPARATE, ratio, 0.02)])
    assert not [d for d in quiet.diagnostics if d.code == "LINEAR_RESTRAINT_STALE"]


def test_a_small_move_prints_two_numbers_that_differ():
    """At four figures this read "1 -> 1" (WP-2005)."""
    from tests.silence import _linear_stale

    (d,) = _linear_stale(1.0 - 3e-6)
    assert "phases.0.atoms.Cu.occ 1 -> 0.999997)" in d.message
    (d,) = _linear_stale(0.9)
    assert "phases.0.atoms.Cu.occ 1 -> 0.9)" in d.message


def test_an_occupancy_an_earlier_stage_moved_is_still_reported(separate_pattern):
    """The row is compared with the values, not with the last stage's free set:
    an occupancy refined in stage 1 and held in stage 2 is still stale."""
    _, ratio = _truth(SEPARATE)
    ref = Refinement(_pair(SEPARATE, (8e-4, 8e-4), [_ratio_row(SEPARATE, ratio, 0.02)]),
                     _instrument(), history=False)
    ref.run_stage(separate_pattern, Stage("occ", [*STAGE, "phases.1.atoms.Ni.occ"]))
    res = ref.run_stage(separate_pattern, Stage("scales", STAGE))
    assert [d.code for d in res.diagnostics].count("LINEAR_RESTRAINT_STALE") == 1


def test_a_series_where_the_ratio_decides_each_partition():
    """Three flat patterns of one conserved ratio and a moving partition's
    noise: every pattern's W_Cu lands within two esds of the truth, and a
    second chain declared 5σ wrong on the separated pair keeps each pattern's
    deviation on that pattern's own result, keyed ``restraints.0``."""
    w_true, ratio = _truth(FLAT)
    plan = rx.RefinementPlan(stages=[Stage("scales", STAGE)])
    patterns = [_pattern(FLAT, seed) for seed in (11, 12, 13)]
    series = rx.refine_sequential(
        patterns, _pair(FLAT, (8e-4, 8e-4), [_ratio_row(FLAT, ratio, 0.02)]),
        _instrument(), plan=plan)
    for entry in series.entries:
        q = entry.qpa.phases[0]
        assert abs(q.weight_fraction - w_true) < 2.0 * q.weight_fraction_stderr

    _, ratio = _truth(SEPARATE)
    patterns = [_pattern(SEPARATE, seed) for seed in (21, 22, 23)]
    chain = rx.SequentialRefinement(
        _pair(SEPARATE, (8e-4, 8e-4), [_ratio_row(SEPARATE, ratio + 0.1, 0.02)]),
        _instrument())
    chain.fit(patterns, plan=plan)
    rows = [row for result in chain.results_ for row in result.restraints.rows]
    # one row a pattern, never one per path the row reads; the noise draws put
    # a 5σ error between 2σ and 5σ (-3.4σ and -4.1σ on seeds 21 and 23, darwin
    # arm64, 2026-11-25)
    assert [r.path for r in rows] == ["restraints.0"] * 3
    assert all(-5.0 < r.deviation_over_sigma < -2.0 for r in rows)


def _save(result, name: str) -> None:
    pytest.importorskip("matplotlib")
    OUT.mkdir(exist_ok=True)
    from rietx.viz.plots import plot_result

    plot_result(result, path=str(OUT / name))


def test_the_issue_probe_needs_no_variable_and_no_plan_edit():
    """Issue #212's probe, restated (WP-1942's Context, at ``f11e22d3``):
    rock salt and Si, Cu Kα1, 20-110°, true scale ratio 1/0.6.  Spelled as a
    variable, a multi-source tie and a ``ValueRestraint``, the unchanged
    ``mccusker_default`` plan never freed ``vars.*``, phase 1's scale went to
    its floor, the row ended in tension and the fit was no better than its background.
    As one row on the two scales the default plan carries it: the ratio comes
    back, the row is met and the fit beats its background."""
    def phase(name, group, a, atoms, scale):
        return Phase(name=name, space_group=group, cell=Cell.cubic(a),
                     atoms=[Atom(label=lab, species=sp, x=P(value=x), y=P(value=x),
                                 z=P(value=x), biso=P(value=0.6))
                            for lab, sp, x in atoms],
                     scale=P(value=scale, min=0.0))

    def pair(s0, s1, restraints=()):
        return Structure(phases=[
            phase("NaCl", "F m -3 m", 5.6402, [("Na", "Na", 0.0), ("Cl", "Cl", 0.5)], s0),
            phase("Si", "F d -3 m", 5.4309, [("Si", "Si", 0.0)], s1)],
            restraints=list(restraints))

    ins = rx.Instrument.debye_scherrer(wavelength=1.5406)
    ins.source.dispersion = None
    ins.profile.w.value = 8e-3
    tt = np.arange(20.0, 110.0, 0.02)
    blank = PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    truth = pair(1.0e-3, 0.6e-3)
    model = compile_model(truth, ins, blank, mode="rietveld")
    table = ParameterTable(truth, ins)
    y = np.random.default_rng(5).poisson(model.evaluate(table.decode(table.x0())) + 40.0)
    pattern = PatternData(two_theta=tt.tolist(), intensity=y.astype(float).tolist())

    row = LinearRestraint(terms=[("phases.0.scale", 0.6), ("phases.1.scale", -1.0)],
                          sigma=1e-5)
    res = Refinement(pair(8e-4, 8e-4, [row]), ins, history=False).fit(
        pattern, plan="mccusker_default")
    s0, s1 = (res.parameter(f"phases.{i}.scale").value for i in (0, 1))
    assert s0 / s1 == pytest.approx(1 / 0.6, rel=0.01)
    assert res.statistics.rwp < 0.5 * res.statistics.rwp_without_phases
    assert abs(res.restraints.rows[0].deviation_over_sigma) < 3.0


def _stale(result) -> list:
    return [d for d in result.diagnostics if d.code == "LINEAR_RESTRAINT_STALE"]


@pytest.mark.parametrize("cu", [0.9, 0.7, 0.3])
def test_a_tied_occupancy_that_did_not_move_is_not_stale(separate_pattern, cu):
    """A mixed site's second occupancy, tied to one minus the first, comes back
    from the table as 0.09999999999999998 where the file says 0.1.  Held, it
    has not moved, and the finding read "0.1 -> 0.1"."""
    s = _pair(SEPARATE, (8e-4, 8e-4))
    s.phases[0].atoms[0].occ.value = cu
    s.phases[0].atoms.append(Atom(
        label="Ni2", species="Ni", x=P(value=0.0), y=P(value=0.0), z=P(value=0.0),
        biso=P(value=0.5), occ=P(value=round(1.0 - cu, 6))))
    s.restraints = [elemental_ratio_restraint(s, "Cu", "Ni", 1.5, sigma=0.05)]
    ref = Refinement(s, _instrument(), history=False)
    ref.tie("phases.0.atoms.Ni2.occ", {"phases.0.atoms.Cu.occ": -1.0}, offset=1.0)
    assert _stale(ref.run_stage(separate_pattern, Stage("scales", STAGE))) == []
    # the same tie, its source refined: both occupancies moved and are named
    (d,) = _stale(ref.run_stage(separate_pattern, Stage(
        "occ", [*STAGE, "phases.0.atoms.Cu.occ"])))
    assert d.where == ["restraints.0", "phases.0.atoms.Cu.occ", "phases.0.atoms.Ni2.occ"]


def test_a_row_of_weight_zero_held_nothing_and_is_not_stale(separate_pattern):
    """The finding says the fit was held to the row; at weight 0 it was not."""
    stage = Stage("occ", [*STAGE, "phases.0.atoms.Cu.occ"])
    for weight, n in ((0.0, 0), (1.0, 1)):
        row = elemental_ratio_restraint(_pair(SEPARATE), "Cu", "Ni", 1.5, 0.05,
                                        weight=weight)
        ref = Refinement(_pair(SEPARATE, (8e-4, 8e-4), [row]), _instrument(),
                         history=False)
        assert len(_stale(ref.run_stage(separate_pattern, stage))) == n, weight


def test_the_gsas2_phase_cif_names_a_structure_level_row_it_leaves_out(tmp_path):
    """The writer names a phase's own soft restraints among what the CIF does
    not state, and a row on ``Structure.restraints`` is one."""
    row = LinearRestraint(terms=[("phases.0.scale", 1.0), ("phases.1.scale", -0.6)],
                          sigma=1e-5)
    for rows, named in (([], False), ([row], True)):
        diagnostics: list = []
        rx.write_gsas2_phase_cif(_pair(SEPARATE, restraints=rows),
                                 tmp_path / "p.cif", diagnostics=diagnostics)
        said = [d.message for d in diagnostics
                if d.code == "GSAS2_CIF_FIELD_NOT_WRITTEN"]
        assert any("the soft restraints" in m for m in said) is named, said


def test_a_joint_fit_tells_a_stale_row_on_each_patterns_own_list(separate_pattern):
    """A joint fit reads each pattern's copy of the structure against the row's
    record, so an occupancy it moved is told on that pattern's list (WP-1942,
    WP-1995); a fit that holds the occupancies tells nothing."""
    from rietx.joint import JointRefinement
    from rietx.schemas.plan import PlanSpec, StageSpec
    _, ratio = _truth(SEPARATE)

    def joint(paths):
        s = _pair(SEPARATE, (8e-4, 8e-4), [_ratio_row(SEPARATE, ratio, 0.02)])
        plan = PlanSpec(stages=[StageSpec(name="s", turn_on=paths)])
        return JointRefinement(s, [_instrument(), _instrument()]).fit(
            [separate_pattern, separate_pattern], plan=plan, telemetry=False)

    moved = joint([*STAGE, "phases.1.atoms.Ni.occ"])
    for h in moved.patterns:
        (d,) = [d for d in h.diagnostics if d.code == "LINEAR_RESTRAINT_STALE"]
        assert d.where[0] == "restraints.0" and "phases.1.atoms.Ni.occ" in d.where[1:]
    quiet = joint(STAGE)
    assert not [d for h in quiet.patterns for d in h.diagnostics
                if d.code == "LINEAR_RESTRAINT_STALE"]


def test_a_time_of_flight_bank_refuses_a_structure_level_row():
    """The bank model assembles no restraint rows and refuses a phase's own by
    name (issue #193), so a row on ``Structure.restraints`` is refused too: it
    was read by nothing, and the fit came back as if it had been held."""
    from tests.test_tof_refine import _synthetic_pattern, bank, silicon

    structure = silicon()
    structure.restraints = [LinearRestraint(terms=[("phases.0.scale", 1.0)],
                                            target=6.0, sigma=1e-4)]
    ref = Refinement(structure, bank(), history=False)
    with pytest.raises(ValueError, match="structure's restraints list holds 1 soft "
                                         "restraint"):
        ref.run_stage(_synthetic_pattern(), Stage("scale", ["phases.*.scale"]))


def _held_pair() -> Structure:
    return _pair(SEPARATE, restraints=[LinearRestraint(
        terms=[("phases.0.scale", 1.0), ("phases.1.scale", -1.0)], sigma=1e-4,
        occupancies={"phases.1.atoms.Ni.occ": 1.0})])


def _beside_a_pawley_phase(terms, **row) -> Refinement:
    s = _pair(SEPARATE, (8e-4, 8e-4), [LinearRestraint(terms=terms, sigma=1e-7, **row)])
    s.phases[0].intensities = "pawley"
    return Refinement(s, _instrument(), history=False)


def test_a_row_on_the_scale_of_a_pawley_phase_is_refused(separate_pattern):
    """In a Rietveld run a phase with ``intensities="pawley"`` keeps the scale it
    was given, so a ratio row pulled the other phase toward that number, also
    through a variable that drives nothing else."""
    rows = [("phases.0.scale", 1.0), ("phases.1.scale", -1.6)]
    match = r"linear restraint 0 names {}, which this fit holds .* phase 0 \('Cu'\)"
    with pytest.raises(ValueError, match=match.format("phases.0.scale")):
        _beside_a_pawley_phase(rows).run_stage(separate_pattern, Stage("s", STAGE))
    ref = _beside_a_pawley_phase([("vars.s", 1.0), rows[1]])
    ref.structure.phases[0].intensities = "structure"      # tied, then marked
    ref.add_variable("s", 8e-4, vary=True, min=0.0)
    ref.tie("phases.0.scale", "vars.s")
    marked = ref.structure.model_copy(deep=True)
    marked.phases[0].intensities = "pawley"
    ref.edit(structure=marked)
    with pytest.raises(ValueError, match=match.format("vars.s")):
        ref.run_stage(separate_pattern, Stage("s", [*STAGE, "vars.*"]))


def test_a_row_only_a_later_stage_applies_is_refused_before_the_first(separate_pattern):
    """A plan states every stage's restraint weight, so a row its second stage
    could not hold stops the fit before the first one moves a value."""
    ref = _beside_a_pawley_phase([("phases.0.scale", 1.0), ("phases.1.scale", -1.6)])
    before = ref.structure.model_dump(), ref.instrument.model_dump()
    plan = rx.RefinementPlan(stages=[Stage("off", STAGE, restraint_weight_scale=0.0),
                                     Stage("on", STAGE)])
    with pytest.raises(ValueError, match="linear restraint 0 names phases.0.scale"):
        ref.fit(separate_pattern, plan=plan, telemetry=False)
    assert (ref.structure.model_dump(), ref.instrument.model_dump()) == before


def test_a_pawley_phases_scale_that_follows_a_refined_one_carries_a_row(separate_pattern):
    """The mode holds a scale at the value it was given only where nothing the
    run refines drives it: a tied scale moves with its source, and so does the
    row on it.  It was refused for being held, which it is not."""
    ref = _tied_then_pawley(
        [("phases.0.scale", 1.0)],
        lambda ref: ref.tie("phases.0.scale", "phases.1.scale", scale=1.0), target=3e-4)
    ref.run_stage(separate_pattern, Stage("s", STAGE))
    assert ref.structure.phases[1].scale.value == pytest.approx(3e-4, rel=0.05)


@pytest.mark.parametrize("held", ["pawley", "extracted"])
def test_the_way_out_of_a_held_row_runs_as_printed(separate_pattern, held):
    """The two fields change together or not at all: ``intensities`` alone raised
    on a phase that still carried its table, in either order."""
    s = _pair(SEPARATE, (8e-4, 8e-4), [LinearRestraint(
        terms=[("phases.0.atoms.Cu.occ", 1.0)], target=1.0, sigma=1e-3)])
    s.phases[0] = s.phases[0].model_copy(update={
        "intensities": held, "extracted_intensities": ExtractedIntensities(
            hkl=[(1, 1, 1)], f_squared=[10.0]) if held == "extracted" else None})
    ref = Refinement(s, _instrument(), history=False)
    with pytest.raises(ValueError, match="this fit holds") as refusal:
        ref.run_stage(separate_pattern, Stage("s", STAGE))
    way_out = {"intensities": "structure", "extracted_intensities": None}
    assert f"phase.model_copy(update={way_out})" in str(refusal.value)
    fixed = s.model_copy(deep=True)
    fixed.phases[0] = fixed.phases[0].model_copy(update=way_out)
    ref.edit(structure=fixed)
    assert ref.run_stage(separate_pattern, Stage("s", STAGE)).restraints.rows


def _tied_then_pawley(terms, tie, **row) -> Refinement:
    """Both scales tied as ``tie(ref)`` says, then the first phase marked Pawley."""
    ref = _beside_a_pawley_phase(terms, **row)
    ref.structure.phases[0].intensities = "structure"
    tie(ref)
    marked = ref.structure.model_copy(deep=True)
    marked.phases[0].intensities = "pawley"
    ref.edit(structure=marked)
    return ref


def test_a_scale_a_formula_moves_carries_a_row(separate_pattern):
    """A formula tie is no linear tie, and moves the scale all the same."""
    def tie(ref):
        ref.add_variable("s", 8e-4, vary=True, min=0.0)
        for ip in (0, 1):
            ref.tie(f"phases.{ip}.scale", expression="1.0*s")

    ref = _tied_then_pawley([("phases.0.scale", 1.0)], tie, target=3e-4)
    ref.run_stage(separate_pattern, Stage("s", STAGE))
    assert ref.structure.phases[1].scale.value == pytest.approx(3e-4, rel=0.05)


def test_a_scale_that_follows_a_value_nothing_refines_is_as_held(separate_pattern):
    """The variable is not refined, so the scale stays where it was given and the
    row pulled the other phase to it, 5.99e-4 to 8.00e-4; also with the row on a
    variable that follows that one, which raised a bare IndexError."""
    def fixed(ref):
        ref.add_variable("s", 8e-4, vary=False, min=0.0)
        ref.tie("phases.0.scale", "vars.s")
        ref.tie("phases.1.cell.a", {"vars.s": 1e-9}, offset=SEPARATE[1])

    ref = _tied_then_pawley([("phases.0.scale", 1.0), ("phases.1.scale", -1.0)], fixed)
    with pytest.raises(ValueError, match="names phases.0.scale, which this fit holds"):
        ref.run_stage(separate_pattern, Stage("s", STAGE))

    # the source a stage frees by glob and fixes again by name is not refined
    ref = _tied_then_pawley(
        [("phases.0.scale", 1.0), ("phases.1.atoms.Ni.occ", -1.0)],
        lambda ref: ref.tie("phases.0.scale", "phases.1.scale", scale=1.0))
    stage = Stage("s", [*STAGE, "phases.1.atoms.Ni.occ"], turn_off=["phases.1.scale"])
    with pytest.raises(ValueError, match="names phases.0.scale, which this fit holds"):
        ref.run_stage(separate_pattern, stage)

    def chain(ref):
        ref.add_variable("s", 8e-4, vary=True, min=0.0)
        ref.add_variable("v", 8e-4)
        ref.tie("vars.v", "vars.s")
        ref.tie("phases.0.scale", "vars.s")

    ref = _tied_then_pawley([("vars.v", 1.0), ("phases.1.scale", -1.0)], chain)
    with pytest.raises(ValueError, match=r"names vars.v, .* phase 0 \('Cu'\)"):
        ref.run_stage(separate_pattern, Stage("s", [*STAGE, "vars.*"]))


def test_a_row_beside_a_pawley_phase_that_reads_no_held_value_is_kept(separate_pattern):
    """A row on its cell restrains what the run refines; a row of weight 0, or a
    stage with the restraints off, holds nothing; and a scale the other phase
    follows is refined through it."""
    rows = [("phases.0.scale", 1.0), ("phases.1.scale", -1.6)]
    stage = Stage("s", STAGE)
    cell = _beside_a_pawley_phase([("phases.0.cell.a", 1.0), ("phases.1.cell.a", -1.0)],
                                  target=0.09)
    assert len(cell.run_stage(separate_pattern, stage).restraints.rows) == 1
    _beside_a_pawley_phase(rows, weight=0.0).run_stage(separate_pattern, stage)
    _beside_a_pawley_phase(rows).run_stage(
        separate_pattern, Stage("s", STAGE, restraint_weight_scale=0.0))
    tied = _beside_a_pawley_phase([("phases.0.scale", 1.0)], target=3e-4)
    tied.tie("phases.1.scale", "phases.0.scale", scale=1.0)
    tied.run_stage(separate_pattern, stage)
    assert tied.structure.phases[1].scale.value == pytest.approx(3e-4, rel=0.05)


def test_a_p1_restatement_refuses_a_structure_level_row():
    """The row names atoms by index, and a P 1 list numbers them anew; a phase's
    own restraints are refused there for the same reason."""
    from rietx.crystallography.magnetic.p1 import restate_in_p1
    with pytest.raises(ValueError, match=r"restraint\(s\) 0 of the structure name"):
        restate_in_p1(_held_pair())
    s = _held_pair()
    s.restraints = [s.restraints[0].model_copy(update={"occupancies": {}})]
    p1 = restate_in_p1(s)                      # scales alone mean the same there
    assert len(p1.phases[0].atoms) == 4 and p1.restraints == s.restraints


def test_a_space_group_preview_reads_past_a_row_across_phases():
    """The preview probes one phase on its own, where a row naming the other
    phase failed as "the structure has 1 phase(s)" for every symbol."""
    from rietx.gui import symmetry
    got = symmetry.preview(_held_pair(), _instrument(), 0, "P m -3 m")
    bare = symmetry.preview(_pair(SEPARATE), _instrument(), 0, "P m -3 m")
    assert not got["blocked"] and got["refusals"] == bare["refusals"]


def test_a_magnetic_solve_refuses_a_structure_level_row():
    """Each trial is a new structure of one phase, and the rows were left behind
    without a word.  A phase's own restraints are carried at k = 0."""
    from tests import test_magnetic_solve as solve
    instrument = solve.neutron()
    truth = solve.candidate_named("P n m a", solve.MN_SITE, (0, 0, 0), solve.A_TYPE_BNS)
    data = solve.simulate(solve.stated(solve.perovskite, truth, (3.5, 0.0, 0.0)), instrument)
    structure = Structure(phases=[solve.perovskite()], restraints=[
        LinearRestraint(terms=[("phases.0.cell.a", 1.0)], target=5.75, sigma=0.01)])
    ref = Refinement(structure, instrument, history=False)
    ref.fit(data, plan=rx.RefinementPlan(stages=[
        Stage("scale", ["phases.*.scale", "instrument.background.c*"])]))
    with pytest.raises(ValueError, match="holds 1 soft restraint"):
        rx.solve_magnetic(ref, data, sites=["Mn1"], ion="Mn3+")


@pytest.mark.parametrize("held", ["extracted", "pawley"])
def test_the_ratio_row_refuses_a_phase_whose_scale_counts_no_cells(held):
    """A phase held as extracted intensities (PONKCS) has placeholder atoms and
    an arbitrary intensity scale, and a Pawley phase's scale is held, so
    neither S·V·n is a number of atoms.  Left out of ``phases``, it is no bar."""
    s = _pair(SEPARATE)
    s.phases.append(_fcc("unknown", "C", 5.0, 1e-3))
    s = s.model_copy(deep=True)
    s.phases[2] = s.phases[2].model_copy(update={
        "intensities": held, "extracted_intensities": ExtractedIntensities(
            hkl=[(1, 1, 1)], f_squared=[10.0]) if held == "extracted" else None})
    with pytest.raises(ValueError, match=r"phase 2 \('unknown'\)"):
        elemental_ratio_restraint(s, "Cu", "Ni", 1.5, 0.1)
    assert len(elemental_ratio_restraint(s, "Cu", "Ni", 1.5, 0.1, phases=[0, 1]).terms) == 2
