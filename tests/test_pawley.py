"""Pawley mode: per-hkl intensities refined as parameters (Pawley, 1981).

Two structures on purpose:
* synchrotron LaB6 (λ = 0.4139, 3–24°) — clean, well-separated peaks; Pawley
  and Le Bail must agree on the cell within esds and reach comparable Rwp.
* Cu-Kα LaB6 out to 110° — the cubic cell has *accidental* exact degeneracies
  (h²+k²+l² equal for distinct orbits, e.g. (221)/(300)); the split of such a
  pair is unconstrained by the data, so Pawley must recover their *summed*
  intensity while reporting the individual values as unresolved.
"""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
import pytest

from rietx import Dispersion, Instrument, PatternData, Refinement
from rietx.model.forward import compile_model
from rietx.optimize.least_squares import _make_jacobian, _make_residual
from rietx.params.vector import ParameterTable
from rietx.refine import replay
from rietx.schemas.common import Parameter
from rietx.schemas.instrument import BackgroundChebyshev
from tests.test_refine_synthetic import perturbed_models, synthesize
from tests.test_schemas import make_lab6

OUT = Path(__file__).parent / "output"

TRUE_A = 4.15660  # matches tests.test_refine_synthetic


def _save(result, name: str) -> None:
    """Write an obs/calc/diff PNG (skipped if matplotlib is unavailable)."""
    pytest.importorskip("matplotlib")
    OUT.mkdir(exist_ok=True)
    from rietx.viz.plots import plot_result

    plot_result(result, path=str(OUT / name))


# --------------------------------------------------------------- clean pattern
def test_pawley_matches_lebail_cell_on_clean_pattern():
    """On well-separated peaks the two whole-pattern methods must agree: same
    cell within esds, comparable Rwp.  Pawley additionally reports esds."""
    pattern = synthesize()

    s_lb, ins_lb = perturbed_models()
    lebail = Refinement(s_lb, ins_lb, history=False).fit(pattern, mode="lebail",
                                                         plan="mccusker_default")

    s_pw, ins_pw = perturbed_models()
    ref = Refinement(s_pw, ins_pw)
    pawley = ref.fit(pattern, mode="pawley", plan="mccusker_default")

    assert pawley.status == "converged"
    assert pawley.mode == "pawley"
    # free intensities ⇒ Pawley fits at least as well as Le Bail
    assert pawley.statistics.rwp < 0.06
    assert pawley.statistics.rwp <= lebail.statistics.rwp * 1.2

    a_pw = ref.fitted_structure.phases[0].cell.a.value
    a_lb = lebail.parameter("phases.0.cell.a").value
    a_err = pawley.parameter("phases.0.cell.a").stderr
    assert a_err is not None and a_err > 0, "Pawley must report a cell esd"
    assert a_pw == pytest.approx(TRUE_A, abs=2e-4)
    assert a_pw == pytest.approx(a_lb, abs=max(5 * a_err, 2e-4))

    _save(pawley, "pawley_lab6_clean.png")


# ------------------------------------------------------------- overlapped pair
def _overlapped_lab6(a: float = TRUE_A, *, scale: float = 5e-4, w: float = 5e-3
                     ) -> tuple:
    s = make_lab6()
    for c in ("a", "b", "c"):
        getattr(s.phases[0].cell, c).value = a
    s.phases[0].scale.value = scale
    ins = Instrument.debye_scherrer(wavelength=1.5406)  # Cu: reach high-angle overlaps
    ins.profile.w.value = w
    ins.background = BackgroundChebyshev(
        coefficients=[Parameter(value=v) for v in (30.0, -4.0, 1.0)])
    return s, ins


def _synth_overlapped(seed: int = 3):
    """A noisy Cu-LaB6 pattern plus the *true* per-reflection intensities."""
    s, ins = _overlapped_lab6()
    tt = np.arange(15.0, 110.0, 0.03)
    blank = PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    model = compile_model(s, ins, blank, mode="rietveld")
    table = ParameterTable(s, ins)
    values = table.decode(table.x0())
    y = model.evaluate(values)
    inten_true = model.phase_peaks(0, values)[0][3]
    d = model.phases[0].reflections.d
    rng = np.random.default_rng(seed)
    y = rng.poisson(np.maximum(y, 1.0)).astype(float)
    pattern = PatternData(two_theta=model.tt.tolist(), intensity=y.tolist())
    return pattern, np.asarray(inten_true), np.asarray(d)


def test_pawley_recovers_overlapped_sum_and_flags_split():
    """(2 2 1) and (3 0 0) share d in every cubic cell (h²+k²+l² = 9), so
    since WP-2315 (ruling R5 (b)) they are one Pawley column: the sum is
    refined and measured, and neither member's value is."""
    pattern, inten_true, d_true = _synth_overlapped()
    d_pair = 1.3855
    true_pair = [k for k in range(len(d_true)) if abs(d_true[k] - d_pair) < 1e-3]
    true_sum = float(inten_true[true_pair].sum())
    assert len(true_pair) == 2, "expected an exact two-fold degeneracy"

    s, ins = _overlapped_lab6(a=4.160, w=1e-2)  # perturbed start
    ref = Refinement(s, ins, history=False)
    result = ref.fit(pattern, mode="pawley", plan="mccusker_default")
    model = ref._model
    pb = model.pawley

    assert result.status == "converged"
    assert result.statistics.gof < 1.3  # fitting to the noise floor

    # the pair is one column, merged rather than restrained
    d = model.phases[0].reflections.d
    idx = [k for k in range(len(d)) if abs(d[k] - d_pair) < 1e-3]
    assert sorted(idx) in [sorted(g) for g in pb.merged]
    col = int(pb.refl_col[idx[0]])
    assert int(pb.refl_col[idx[1]]) == col
    assert pb.n == len(d) - sum(len(g) - 1 for g in pb.merged)

    # the column is the sum, and the data measure it
    refined_sum = float(model.pawley_x0()[col])
    assert refined_sum == pytest.approx(true_sum, rel=0.06), (
        f"summed overlapped intensity off: {refined_sum:.2f} vs {true_sum:.2f}")
    sd = float(pb.stderr[col])
    assert np.isfinite(sd) and sd < 0.05 * refined_sum

    # each member carries its share by multiplicity (equal F²) and no esd
    mult = model.phases[0].reflections.multiplicity
    members = model.phases[0].hkl_intensity[idx]
    np.testing.assert_allclose(members, refined_sum * mult[idx] / mult[idx].sum(),
                               rtol=1e-12)
    state = ref.snapshot().reflections[0]
    assert all(np.isinf(state.stderr[k]) for k in idx)
    # the record carries the measured sum and its esd, keyed by the members
    group = [g for g in state.merged_groups
             if sorted(map(tuple, g.hkl)) == [(2, 2, 1), (3, 0, 0)]]
    assert len(group) == 1
    assert group[0].intensity == pytest.approx(refined_sum, rel=1e-12)
    assert group[0].stderr == pytest.approx(sd, rel=1e-12)
    assert len(state.merged_groups) == len(pb.merged)
    # the exported table names the group, so a reader sums its rows
    rows = [r for r in ref.reflection_table() if r.line == 0
            and (r.h, r.k, r.l) in {(2, 2, 1), (3, 0, 0)}]
    assert len(rows) == 2 and rows[0].merged_group is not None
    assert rows[0].merged_group == rows[1].merged_group

    # a merge is one measured intensity, not an overlap: no group holds the pair
    assert not any(h in ([2, 2, 1], [3, 0, 0])
                   for g in result.overlap_groups for h in g.hkl)

    _save(result, "pawley_lab6_overlapped.png")


# ------------------------------------------------------- units and start state
@pytest.fixture
def restrained_pairs(monkeypatch):
    """Hold the cubic fixture's lattice-forced pairs as separate columns.

    Every overlap in this cubic fixture is lattice-forced and has merged since
    WP-2315.  The two WP-2311 tests below pin the overlap restraint's scale,
    which a real fit still reaches on an accidental overlap, so they keep the
    pairs apart, as an accidental pair would be."""
    import rietx.model.forward as fwd

    monkeypatch.setattr(fwd, "_lattice_merge_groups", lambda group, cp: [])


@pytest.fixture
def weighted_pairs(restrained_pairs, monkeypatch):
    """The pairs apart, and the equal-split rows built at weight 1.

    The rows' default weight is 0 since WP-2062's 10th session, so a default
    fit builds none and the group scale's floor (WP-2311) is never read.  The
    two WP-2311 tests pin that floor, so they weight the rows, which a caller
    can still do."""
    import rietx.model.forward as fwd

    monkeypatch.setattr(fwd, "PAWLEY_OVERLAP_LAMBDA", 1.0)


def _group_of(result, *hkls):
    """The one ``result.overlap_groups`` row holding every reflection named."""
    (row,) = [g for g in result.overlap_groups if all(list(h) in g.hkl for h in hkls)]
    return row


def test_an_unmerged_overlap_is_listed_with_its_split_unmeasured(restrained_pairs):
    """An overlap left as two columns rather than merged, as an accidental
    one is: the split is not resolved, and the result lists the pair with its
    sum.  Since WP-2062's 10th session no restraint row weighs the split, so
    its direction is one the covariance discards and each member's esd is
    absent, while the sum's is there."""
    pattern, _, _ = _synth_overlapped()
    s, ins = _overlapped_lab6(a=4.160, w=1e-2)
    ref = Refinement(s, ins, history=False)
    result = ref.fit(pattern, mode="pawley", plan="mccusker_default")
    pb = ref._model.pawley
    assert not pb.merged and pb.groups
    assert pb.restraint is None              # no row weighs the split
    d = ref._model.phases[0].reflections.d
    idx = [k for k in range(len(d)) if abs(d[k] - 1.3855) < 1e-3]
    rel = np.asarray(pb.stderr)[idx] / np.maximum(ref._model.pawley_x0()[idx], 1e-9)
    assert float(rel.min()) > 0.3, f"split reported too confidently (rel esd {rel})"
    assert np.all(np.isinf(np.asarray(pb.stderr)[idx]))
    row = _group_of(result, (2, 2, 1), (3, 0, 0))
    assert row.phase_index == [0, 0] and 0.0 < row.stderr < 0.05 * row.intensity
    assert len(result.overlap_groups) == len(pb.overlap_groups())


def test_a_structure_solver_reads_each_overlapping_sum_off_the_result(restrained_pairs):
    """What the removed ``PAWLEY_OVERLAP_UNRESOLVED`` told a program that
    solves a structure from Pawley intensities: which reflections it must use
    as a sum, and that sum's esd.  It now joins ``overlap_groups`` to the
    recorded intensities by phase and hkl, and the two agree.  Nothing is
    printed for it."""
    pattern, _, _ = _synth_overlapped()
    s, ins = _overlapped_lab6(a=4.160, w=1e-2)
    ref = Refinement(s, ins)
    result = ref.fit(pattern, mode="pawley", plan="mccusker_default")
    (state,) = ref.snapshot().reflections
    own = {tuple(h): (i, e) for h, i, e in zip(
        state.hkl, state.intensity, state.stderr, strict=True)}
    assert result.overlap_groups
    grouped = set()
    for g in result.overlap_groups:
        assert g.phase_index == [state.phase_index] * len(g.hkl) and len(g.hkl) >= 2
        members = [tuple(h) for h in g.hkl]
        assert sum(own[h][0] for h in members) == pytest.approx(g.intensity, rel=1e-12)
        assert not grouped & set(members)        # a reflection is in one sum only
        grouped |= set(members)
    # every member the data gave no intensity of its own is in a group
    assert {h for h, (_i, e) in own.items() if not np.isfinite(e)} <= grouped
    # a saved result keeps the table, and one saved before it still opens
    doc = result.model_dump(mode="json")
    assert type(result).model_validate(doc).overlap_groups == result.overlap_groups
    doc.pop("overlap_groups")
    doc["diagnostics"].append(dict(level="info", code="PAWLEY_OVERLAP_UNRESOLVED",
                                   where=["LaB6 (2, 2, 1)"], message="m", suggestion="s"))
    old = type(result).model_validate(doc)
    assert old.overlap_groups is None and "PAWLEY_OVERLAP_UNRESOLVED" in str(old)
    # and the history record, whose format did not change, holds no such list
    assert "overlap_groups" not in ref.history[ref.history.head].model_dump_json()


def test_a_group_the_data_split_well_is_listed_too():
    """Every group is listed whatever its members' esds: the 30 % limit that
    chose which ones to name is gone (WP-2004)."""
    from rietx.model.forward import PawleyBlock
    from rietx.refine import _overlap_group_rows

    pb = PawleyBlock(n=2, phase_slices=[(0, 2)], groups=[[0, 1]])
    pb.stderr, pb.group_sum_stderr = np.array([0.1, 0.2]), [0.15]
    (row,) = _overlap_group_rows(_hand_model(pb))
    assert (row.intensity, row.stderr) == (30.0, 0.15)
    pb.groups, pb.group_sum_stderr = [], []
    assert _overlap_group_rows(_hand_model(pb)) == []


def test_only_a_pawley_fit_has_overlap_groups():
    s, ins = _overlapped_lab6(a=4.157, w=1e-2)
    result = Refinement(s, ins, history=False).fit(
        _synth_overlapped()[0], mode="lebail", plan="profile_only")
    assert result.overlap_groups is None


def test_an_exact_overlap_quotes_the_sum_with_the_merged_columns_esd(monkeypatch):
    """#1852 on an exact overlap: the split is a direction the covariance
    discards, so each member has no esd, yet the sum is an estimable function
    of the two columns (Searle 1971, p. 169) and its esd is gᵀCg through the
    pseudo-inverse.  The same pattern fitted with the pair merged into one
    column refines that sum directly, so the merged column's esd is the
    reference: the two models differ by one free column, which moves χ²_red's
    N−P and nothing the sum depends on."""
    import rietx.model.forward as fwd

    pattern, _, _ = _synth_overlapped()
    monkeypatch.setattr(fwd, "_lattice_merge_groups", lambda group, cp: [])
    s, ins = _overlapped_lab6(a=4.160, w=1e-2)
    ref = Refinement(s, ins, history=False)
    result = ref.fit(pattern, mode="pawley", plan="mccusker_default")
    row = _group_of(result, (2, 2, 1), (3, 0, 0))
    model, pb = ref._model, ref._model.pawley
    d = model.phases[0].reflections.d
    pair = sorted(k for k in range(len(d)) if abs(d[k] - 1.3855) < 1e-3)
    (k,) = [k for k, (g, _own) in enumerate(pb.overlap_groups()) if sorted(g) == pair]
    assert np.all(np.isinf(np.asarray(pb.stderr)[pair]))   # no member has an esd
    esd, total = pb.group_sum_stderr[k], float(model.pawley_x0()[pair].sum())
    assert (row.intensity, row.stderr) == pytest.approx((total, esd), rel=1e-12)

    monkeypatch.undo()                     # back to the merging builder
    s, ins = _overlapped_lab6(a=4.160, w=1e-2)
    ref = Refinement(s, ins, history=False)
    ref.fit(pattern, mode="pawley", plan="mccusker_default")
    group = [g for g in ref.snapshot().reflections[0].merged_groups
             if sorted(map(tuple, g.hkl)) == [(2, 2, 1), (3, 0, 0)]]
    assert len(group) == 1
    # measured 1.9334 against 1.9325, 5e-4 apart (darwin/arm64, [dev])
    assert total == pytest.approx(group[0].intensity, rel=2e-3)
    assert esd == pytest.approx(group[0].stderr, rel=5e-3)


def _ortho_pair_pattern():
    """#1852's case: ``P m m m`` with a = 5.000, b = 5.003 Å puts every
    (0 k l)/(k 0 l) pair within 0.01° in CW neutrons at 1.54 Å, peak 2·10⁴
    counts with Poisson noise."""
    from rietx.schemas.structure import Atom, Cell, Phase, Structure

    def models():
        cell = Cell(a=Parameter(value=5.000, vary=True), b=Parameter(value=5.003, vary=True),
                    c=Parameter(value=3.9, vary=True), alpha=Parameter(value=90.0),
                    beta=Parameter(value=90.0), gamma=Parameter(value=90.0))
        s = Structure(phases=[Phase(
            name="ortho", space_group="P m m m", cell=cell,
            atoms=[Atom(label="Fe", species="Fe", x=Parameter(value=0.0),
                        y=Parameter(value=0.0), z=Parameter(value=0.0)),
                   Atom(label="O", species="O", x=Parameter(value=0.5),
                        y=Parameter(value=0.0), z=Parameter(value=0.5))])])
        ins = Instrument.constant_wavelength_neutron(1.54, fwhm_deg=0.15)
        ins.background = BackgroundChebyshev(
            coefficients=[Parameter(value=v) for v in (50.0, 0.0, 0.0)])
        return s, ins

    s, ins = models()
    tt = np.arange(10.0, 90.0, 0.02)
    blank = PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    table = ParameterTable(s, ins)
    y = np.asarray(compile_model(s, ins, blank).evaluate(table.decode(table.x0())))
    y = 50.0 + (y - 50.0) * (2e4 / (y - 50.0).max())
    obs = np.random.default_rng(1852).poisson(np.maximum(y, 1.0)).astype(float)
    return PatternData(two_theta=tt.tolist(), intensity=obs.tolist()), models


def test_a_near_overlap_quotes_the_sum_with_its_esd_through_the_correlation(monkeypatch):
    """#1852: the result gives the group's sum as the datum, so the sum's
    esd travels with it (Rule 4).  On a near overlap the members are strongly
    anticorrelated, and adding their esds in quadrature, the only sum a
    caller could form before, overstates the datum's esd many times.  The
    quoted esd is checked against gᵀCg off the full covariance the solve
    formed, read here by wrapping it."""
    import rietx.optimize.least_squares as lsq

    pattern, models = _ortho_pair_pattern()
    seen = []
    solve = lsq._guarded_covariance

    def keep(*args, **kwargs):
        out = solve(*args, **kwargs)
        seen.append(out)
        return out

    monkeypatch.setattr(lsq, "_guarded_covariance", keep)
    ref = Refinement(*models(), history=False)
    result = ref.fit(pattern, mode="pawley", plan="mccusker_default")
    model, pb = ref._model, ref._model.pawley
    # the solve whose esds the answer carries, whatever ran after it
    (stderr, corr, subspace), = [(o[0], o[1], o[5]) for o in seen if o[0] is not None
                                 and np.array_equal(o[0][-pb.n:], pb.stderr)]
    row = _group_of(result, (0, 1, 2), (1, 0, 2))
    hkl = [tuple(int(v) for v in row) for row in model.phases[0].reflections.hkl]
    cols = [int(pb.refl_col[hkl.index(h)]) for h in [(0, 1, 2), (1, 0, 2)]]
    (k,) = [k for k, (g, _own) in enumerate(pb.overlap_groups()) if sorted(g) == cols]
    # one phase's own group, whose sum is a datum of that phase
    assert all(own for _g, own in pb.overlap_groups())
    esd = pb.group_sum_stderr[k]
    total = float(model.pawley_x0()[cols].sum())
    assert (row.intensity, row.stderr) == pytest.approx((total, esd), rel=1e-12)
    full = [len(stderr) - pb.n + c for c in cols]
    sd = (np.asarray(subspace.stderr) if subspace is not None
          else np.asarray(stderr))[full]
    rho = float(corr[full[0], full[1]])
    want = float(np.sqrt(sd[0] ** 2 + sd[1] ** 2 + 2.0 * rho * sd[0] * sd[1]))
    quadrature = float(np.hypot(*np.asarray(pb.stderr)[cols]))
    assert esd == pytest.approx(want, rel=1e-12)
    assert rho < -0.9
    assert quadrature > 3.0 * esd


def _hand_model(pb):
    """A stand-in compiled model: two reflections of one phase, at 10 and 20."""
    from types import SimpleNamespace

    refl = SimpleNamespace(hklm=np.array([[1, 0, 0, 0], [0, 1, 0, 0]]))
    return SimpleNamespace(pawley=pb, phases=[SimpleNamespace(reflections=refl)],
                           pawley_x0=lambda: np.array([10.0, 20.0]))


def test_a_sum_the_data_do_not_determine_has_no_esd():
    """Where the covariance does not determine the group's sum either, its
    ``stderr`` is ``None``, never the infinity of its members (Rule 4)."""
    from rietx.model.forward import PawleyBlock
    from rietx.refine import _overlap_group_rows

    pb = PawleyBlock(n=2, phase_slices=[(0, 2)], groups=[[0, 1]])
    pb.stderr = np.array([np.inf, np.inf])
    for sums in ([None], None):          # not estimable, and no covariance formed
        pb.group_sum_stderr = sums
        (row,) = _overlap_group_rows(_hand_model(pb))
        assert (row.intensity, row.stderr) == (30.0, None)
        assert row.hkl == [[1, 0, 0], [0, 1, 0]]


def _unit_fit(pattern: PatternData, *, intensity_factor: float = 1.0,
              background_factor: float = 1.0, plan=None):
    """The overlapped Cu-LaB6 Pawley fit, from the perturbed start, with the
    intensity, σ and the declared background multiplied as asked."""
    s, ins = _overlapped_lab6(a=4.160, w=1e-2)
    ins.source.dispersion = Dispersion()        # declared: the default, on
    for c in ins.background.coefficients:
        c.value *= background_factor
    if intensity_factor != 1.0:
        pattern = pattern.model_copy(update={
            "intensity": (np.asarray(pattern.intensity) * intensity_factor).tolist(),
            "sigma": (np.asarray(pattern.sig()) * intensity_factor).tolist()})
    ref = Refinement(s, ins, history=False)
    result = ref.fit(pattern, mode="pawley", plan="pawley_default" if plan is None else plan)
    return result, ref._model


def test_a_pawley_fit_depends_neither_on_the_units_nor_on_a_high_background_start(
        weighted_pairs):
    """WP-2311.  χ² is one function of every parameter but the intensities
    whether the counts are counts or counts × 1e-3, so the cell, the widths,
    the shift and Rwp come back unchanged and the intensities in ratio 1e-3.
    And a declared background 100× above the data must reach the same answer:
    its seed partition empties whole overlap groups, and the equal-split
    restraint, once floored at an absolute 1e-10, weighed their rows at 5e9 and
    left the group sums where the seed put them (Rwp 0.214 against 0.162 here).
    The tolerances are 1e-3 esd and 1e-6 in Rwp; the measured agreement, on
    Linux x86-64, is under 1e-6 esd and 1e-14, and the lock moved the widths
    by 0.3-0.6 esd.  The fixture has no reflection off the data, so the
    off-data ridge, whose floor is still in counts (WP-2311 Finding 4), is not
    what this pins."""
    pattern, _, _ = _synth_overlapped()
    base, model = _unit_fit(pattern)
    assert base.status == "converged"
    assert model.pawley.groups, "the fixture must carry an overlap group"
    assert not model.pawley.off_data, "the ridge's floor is outside this test"
    i_base = model.pawley_x0()
    f = 1e-3
    scaled, m_scaled = _unit_fit(pattern, intensity_factor=f, background_factor=f)
    high, m_high = _unit_fit(pattern, background_factor=100.0)

    rows = {p.path: p for p in base.parameters}
    for label, other, intens, factor in (("units", scaled, m_scaled.pawley_x0(), f),
                                         ("start", high, m_high.pawley_x0(), 1.0)):
        assert other.status == "converged", label
        assert other.statistics.rwp == pytest.approx(base.statistics.rwp, rel=1e-6), label
        assert {p.path for p in other.parameters} == set(rows), label
        for p in other.parameters:
            ref_row = rows[p.path]
            assert ref_row.stderr is not None, (label, p.path)
            if p.path.startswith("instrument.background."):
                # declared in the pattern's units, so it scales with them
                assert p.value == pytest.approx(ref_row.value * factor,
                                                abs=1e-3 * ref_row.stderr * factor), (label, p.path)
                continue
            assert abs(p.value - ref_row.value) <= 1e-3 * ref_row.stderr, (
                label, p.path, p.value, ref_row.value, ref_row.stderr)
        np.testing.assert_allclose(intens / factor, i_base, rtol=1e-5,
                                   atol=1e-6 * float(i_base.max()), err_msg=label)


def test_a_one_stage_pawley_fit_from_a_background_far_above_the_data_is_not_locked(
        weighted_pairs):
    """WP-2311, then WP-2062.  Under WP-2311 a Le Bail seed under a background
    100× above the data partitioned nothing, the equal-split rows reached 5e9,
    and a one-stage plan ended at Rwp 0.2365 against 0.1620 from the true
    start.  WP-2062 removed the seed: the start is flat whatever the
    background, so both starts reach one answer without the unmeasured-phase
    branch of ``build_pawley_restraint``."""
    from rietx.strategy.staged import RefinementPlan, Stage

    plan = RefinementPlan(stages=[Stage("all", [
        "instrument.background.*", "phases.*.cell.*", "instrument.profile.w",
        "instrument.geometry.zero_shift"])], closing_window_tol=None,
        shift_over_esd_tol=None)  # a precision check: the 1e-9 stop (WP-2317 R6)
    pattern, _, _ = _synth_overlapped()
    base, _ = _unit_fit(pattern, plan=plan)
    high, model = _unit_fit(pattern, background_factor=100.0, plan=plan)
    assert base.status == high.status == "converged"
    assert high.statistics.rwp == pytest.approx(base.statistics.rwp, rel=1e-6)
    a_base = next(p for p in base.parameters if p.path.endswith("cell.a"))
    a_high = next(p for p in high.parameters if p.path.endswith("cell.a"))
    assert abs(a_high.value - a_base.value) <= 1e-3 * a_base.stderr
    assert int((model.pawley_x0() < 1e-6).sum()) == 0


def test_reflections_of_two_phases_at_one_position_are_one_group():
    """WP-2062.  Overlap groups were built per phase, so two phases' lines at
    one 2θ were neither restrained nor named.  A second cubic phase at
    a·√(3/2) puts its (111) on LaB6's (110), its (222) on (220), and more.
    Measured on this fixture: each pair's sum is fitted, one member often
    sits on zero, and every member's esd exceeds the pair's sum, so the split
    is honest but unnamed.  The pairs must come back in
    ``overlap_groups``, each naming both phases, and no restraint
    row may join them, since two phases' F² share no equal-split target."""
    from rietx.schemas.structure import Atom, Cell, Phase
    from tests.test_refine_synthetic import TRUE_SCALE

    a2 = TRUE_A * np.sqrt(1.5)

    def second():
        return Phase(name="X", space_group="P m -3 m", cell=Cell.cubic(a2, vary=True),
                     scale=Parameter(value=TRUE_SCALE),
                     atoms=[Atom(label="Ba", species="Ba", x=Parameter(value=0.0),
                                 y=Parameter(value=0.0), z=Parameter(value=0.0))])

    data = synthesize(noise_seed=8, extra_phases=[second()])
    s, ins = perturbed_models()
    for ax in ("a", "b", "c"):
        getattr(s.phases[0].cell, ax).value = TRUE_A
    s.phases.append(second())
    ref = Refinement(s, ins, history=False)
    result = ref.fit(data, mode="pawley", plan="pawley_default")
    assert result.status == "converged"
    pb = ref._model.pawley
    assert pb.cross_groups
    (_a0, b0), _ = pb.phase_slices
    for g in pb.cross_groups:
        assert min(g) < b0 <= max(g)               # both phases in every group
    # no column is in two reported groups, so no line is quoted in two sums
    reported = [c for g, _own in pb.overlap_groups() for c in g]
    assert len(reported) == len(set(reported))
    mixed = [g for g in result.overlap_groups if len(set(g.phase_index)) > 1]
    assert len(mixed) == len(pb.cross_groups)
    named = [set(zip(g.phase_index, map(tuple, g.hkl), strict=True)) for g in mixed]
    assert any({(0, (1, 1, 0)), (1, (1, 1, 1))} <= g for g in named)
    rows = pb.restraint if pb.restraint is not None else np.zeros((0, pb.n))
    for g in pb.cross_groups:
        lab6, x = [c for c in g if c < b0], [c for c in g if c >= b0]
        assert not np.any((rows[:, lab6] != 0).any(axis=1)
                          & (rows[:, x] != 0).any(axis=1))


def test_an_own_group_touching_a_cross_group_is_reported_inside_it():
    """:meth:`PawleyBlock.overlap_groups` on a hand-built block (WP-2374's
    planted error).  Phase A owns columns 0-6 and phase B 7-9.  A's group
    [0, 1] touches no line of B and stays A's own.  A's [2, 3] touches one
    cross group and A's [4, 5] bridges two, and each joins what it touches."""
    from rietx.model.forward import PawleyBlock

    pb = PawleyBlock(n=10, phase_slices=[(0, 7), (7, 10)],
                     groups=[[0, 1], [2, 3], [4, 5]],
                     cross_groups=[[3, 7], [4, 8], [5, 9]])
    assert pb.overlap_groups() == [
        ([0, 1], True), ([2, 3, 7], False), ([4, 5, 8, 9], False)]


# --------------------------------------------------------------- history
def test_pawley_history_round_trip_restores_intensities_and_esds():
    """A Pawley node stores refined intensities *and* their esds under
    kind='pawley_refined'; replaying it reproduces the fit exactly, and the
    stored intensities are load-bearing (stripping them wrecks the fit)."""
    import copy

    pattern = synthesize()
    s, ins = perturbed_models()
    ref = Refinement(s, ins)
    result = ref.fit(pattern, mode="pawley", plan="mccusker_default")
    tree = ref.history

    node = tree[tree.head]
    assert node.state.mode == "pawley"
    rs = node.state.reflections
    assert rs and rs[0].kind == "pawley_refined" and rs[0].varied
    assert rs[0].stderr is not None
    assert len(rs[0].stderr) == len(rs[0].intensity) == len(rs[0].hkl)

    # replay recompiles at the node's end-of-stage values, so it can differ
    # from the as-optimised metric by the documented staleness gap (see
    # NodeMetrics) — a loose tolerance, not exact equality
    good = replay(tree, node.id, pattern)
    assert good.statistics.rwp == pytest.approx(result.statistics.rwp, rel=1e-3)

    stripped = copy.deepcopy(tree)
    stripped.nodes[node.id].state.reflections = []
    bad = replay(stripped, node.id, pattern)
    assert bad.statistics.rwp > good.statistics.rwp * 1.05, (
        "clearing the hkl→I map barely changed Rwp; the Pawley restore path "
        "is not doing anything")


# --------------------------------------------------------------- Jacobian
@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_the_emission_line_columns_match_fd_under_an_intensity_model(mode):
    """The Kα2 weight and the wavelength have refined under Le Bail and Pawley
    since WP-2002 (2026-10-20), so their analytic columns beside the per-hkl
    intensities are checked the way the intensity block's are: against central
    differences of the residual, on a Cu Kα doublet with the cell held.  The
    pattern is the Rietveld model's own, since against a blank one the
    extracted intensities are zero and every line column is noise (measured
    2026-10-20: 5e-10 and 3e-7 relative here, in all three modes)."""
    s, _ = _overlapped_lab6(w=8e-3)
    ins = Instrument.bragg_brentano(radiation="CuKa")
    ins.source.lines[0].wavelength.vary = None     # the anode's name fixed it
    ins.profile.w.value = 8e-3
    ins.background = BackgroundChebyshev(
        coefficients=[Parameter(value=v) for v in (30.0, -4.0, 1.0)])
    tt = np.arange(20.0, 90.0, 0.02)
    empty = PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    truth = ParameterTable(s, ins)
    y = compile_model(s, ins, empty, mode="rietveld").evaluate(truth.decode(truth.x0()))
    data = PatternData(two_theta=tt.tolist(), intensity=np.asarray(y).tolist())

    table = ParameterTable(s, ins)
    table.set_vary(["*"], False)
    paths = ("instrument.source.lines.1.weight", "instrument.source.lines.0.wavelength",
             "instrument.background.c0")
    for path in paths:
        assert table.set_vary([path], True), path
    model = compile_model(s, ins, data, mode=mode,
                          moving_paths=set(table.moving_paths))
    model.lebail_update(table.decode(table.x0()), n_cycles=3)
    if mode == "pawley":
        model.build_pawley_restraint()
        theta = np.concatenate([table.x0(), model.pawley_x0()])
    else:
        theta = table.x0()
    J = _make_jacobian(model, table)(theta)
    residual = _make_residual(model, table)
    r0 = residual(theta)
    for c, path in enumerate(table.free_paths):
        h = 1e-7 * max(1.0, abs(theta[c]))
        tp, tm = theta.copy(), theta.copy()
        tp[c] += h
        tm[c] -= h
        col_fd = (residual(tp) - residual(tm)) / (2 * h)
        scale = np.linalg.norm(col_fd)
        assert scale > 0, f"{path}: a dead column under {mode}"
        err = np.linalg.norm(J[:, c] - col_fd) / scale
        assert err < 1e-4, f"{path} under {mode}: analytic vs FD ({err:.2e})"
    assert r0.shape[0] == J.shape[0]


def test_pawley_intensity_jacobian_matches_fd():
    """The intensity block is exactly linear, so its analytic columns must
    match finite differences of the augmented residual to machine precision —
    same check style as test_jacobian, extended over the intensity tail and
    the overlap-restraint rows."""
    s, ins = _overlapped_lab6(w=8e-3)
    tt = np.arange(20.0, 90.0, 0.05)
    blank = PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())

    table = ParameterTable(s, ins)
    table.set_vary(["*"], False)
    for path in ("phases.0.cell.a", "instrument.background.c0",
                 "instrument.background.c1"):
        assert table.set_vary([path], True), path
    model = compile_model(s, ins, blank, mode="pawley",
                          moving_paths=set(table.moving_paths))
    # realistic intensities + the restraint rows must be live for the check;
    # the overlap rows' default weight is 0 since WP-2062, so weight them
    model.lebail_update(table.decode(table.x0()), n_cycles=3)
    model.build_pawley_restraint(overlap=1.0)

    n_table = len(table.free_paths)
    theta = np.concatenate([table.x0(), model.pawley_x0()])
    J = _make_jacobian(model, table)(theta)
    residual = _make_residual(model, table)
    r0 = residual(theta)

    assert J.shape == (len(r0), len(theta))
    # spot-check every table column and a sample of intensity columns
    cols = list(range(n_table)) + list(range(n_table, len(theta), 3))
    for c in cols:
        h = 1e-6 * max(1.0, abs(theta[c]))
        tp = theta.copy()
        tp[c] += h
        col_fd = (residual(tp) - r0) / h
        col_an = J[:, c]
        scale = np.linalg.norm(col_fd)
        if scale == 0:
            continue  # out-of-range reflection: dead column, nothing to check
        err = np.linalg.norm(col_an - col_fd) / scale
        assert err < 5e-3, f"column {c}: analytic vs FD mismatch ({err:.2e})"


def test_the_sparse_pawley_normal_equations_are_the_dense_ones(monkeypatch):
    """WP-2011: above the BVLS cut a Pawley stage builds JᵀJ from a pattern
    read once off the compiled windows and the restraint.  Every nonzero of
    the intensity tail must sit inside it, or A drops a term with nothing to
    say so, and A and b must be the dense ones.  Fluorapatite out to 130° in
    Cu Kα carries several hundred intensities, past the 128-column cut."""
    from scipy import sparse

    from rietx import Structure
    from rietx.optimize import least_squares as ls_mod
    from rietx.optimize import lm
    from rietx.optimize.least_squares import (
        _pawley_normal_equations,
        _pawley_tail_pattern,
    )

    s, ins = Structure.from_cif(str(FAP_CIF)), _fap_instrument(True)
    s.phases[0].scale.value = 2e-3
    tt = np.arange(15.0, 130.0, 0.01)
    blank = PatternData(two_theta=tt.tolist(), intensity=[0.0] * len(tt))
    t0 = ParameterTable(s, ins)
    y = np.random.default_rng(11).poisson(np.maximum(
        compile_model(s, ins, blank).evaluate(t0.decode(t0.x0())), 1.0))
    pattern = PatternData(two_theta=tt.tolist(), intensity=y.astype(float).tolist())
    table = ParameterTable(s, ins)
    table.set_vary(["*"], False)
    for path in ("phases.0.cell.a", "phases.0.cell.c", "instrument.profile.w",
                 "instrument.background.c0", "instrument.background.c1"):
        assert table.set_vary([path], True), path
    model = compile_model(s, ins, pattern, mode="pawley",
                          moving_paths=set(table.moving_paths))
    model.lebail_update(table.decode(table.x0()), n_cycles=3)
    # the overlap rows (0 by default since WP-2062) couple a group's columns,
    # so the pattern is checked with them weighted as well as the ridge
    model.build_pawley_restraint(overlap=1.0)
    assert model.pawley.restraint is not None
    assert model.pawley.groups

    n_table = len(table.free_paths)
    theta = np.concatenate([table.x0(), model.pawley_x0()])
    assert len(theta) > lm.BVLS_MAX_COLUMNS
    Jh = _make_jacobian(model, table)(theta)
    r = _make_residual(model, table)(theta)
    A, b = _pawley_normal_equations(model, n_table)(Jh, r)
    assert sparse.issparse(A)
    assert A[n_table:, n_table:].shape == (model.pawley.n, model.pawley.n)

    # the pattern is complete: every nonzero of the tail sits inside it
    row, indptr = _pawley_tail_pattern(model)
    inside = np.zeros((Jh.shape[0], model.pawley.n), dtype=bool)
    inside[row, np.repeat(np.arange(model.pawley.n), np.diff(indptr))] = True
    tail = Jh[:, n_table:]
    assert np.count_nonzero(tail) and not np.any(tail[~inside])

    A_dense, b_dense = Jh.T @ Jh, -(Jh.T @ r)
    np.testing.assert_allclose(A.toarray(), A_dense, rtol=0.0,
                               atol=1e-12 * float(np.max(np.abs(A_dense))))
    np.testing.assert_allclose(b, b_dense, rtol=0.0,
                               atol=1e-12 * float(np.max(np.abs(b_dense))))

    # past the density cut the stage keeps the dense build
    density = len(row) / (Jh.shape[0] * model.pawley.n)
    assert density <= ls_mod.PAWLEY_SPARSE_DENSITY
    monkeypatch.setattr(ls_mod, "PAWLEY_SPARSE_DENSITY", 0.5 * density)
    assert _pawley_normal_equations(model, n_table) is None


# ------------------------------------------- the profile, held for Rietveld
def test_a_pawley_profile_held_for_rietveld_keeps_a_wrong_structure_out_of_the_widths():
    """The skill's §2 recipe (WP-2062, ruled 2026-11-30): fit Pawley, hold its
    profile, then fit Rietveld.  With boron moved off its site and La's Biso
    six times too large, a direct Rietveld fit puts W 8 % below the truth;
    Pawley's W is 0.3 % from it whatever the structure (darwin/arm64,
    ``[dev]``), and the held widths come through the Rietveld fit unchanged.
    The bars leave a margin near 10x: Pawley's error under 2 %, and under a
    tenth of the direct fit's."""
    from tests.test_refine_synthetic import TRUE_W

    pattern = synthesize()

    def wrong_structure():
        s, ins = perturbed_models()
        for atom in s.phases[0].atoms:
            if atom.label.startswith("B"):
                atom.x.value = 0.15
            else:
                atom.biso.value = 3.0
        return s, ins

    direct = Refinement(*wrong_structure(), history=False)
    direct.fit(pattern, telemetry=False, plan="mccusker_default")

    ref = Refinement(*wrong_structure(), history=False)
    ref.fit(pattern, mode="pawley", telemetry=False, plan="mccusker_default")
    pawley_w = ref.instrument.profile.w.value
    ref.hold(["instrument.profile.*", "instrument.zero_shift"])
    result = ref.fit(pattern, telemetry=False, plan="mccusker_default")

    assert result.status == "converged"
    assert ref.instrument.profile.w.value == pawley_w
    pawley_error = abs(pawley_w / TRUE_W - 1)
    direct_error = abs(direct.instrument.profile.w.value / TRUE_W - 1)
    assert pawley_error < 0.02
    assert pawley_error < 0.1 * direct_error
    assert any(d.code == "HOLD_BLOCKED_PLAN" for d in result.diagnostics)


# --------------------------------------------------------------- guards
def test_pawley_never_frees_structure_or_scale():
    pattern = synthesize()
    s, ins = perturbed_models()
    ref = Refinement(s, ins, history=False)
    result = ref.fit(pattern, mode="pawley", plan="mccusker_default")
    freed = {p for stage in result.stages for p in stage.freed}
    assert not any(p.endswith(".scale") for p in freed)
    assert not any(".atoms." in p for p in freed)


def test_the_emission_lines_refine_under_both_intensity_models():
    """One intensity per reflection is drawn through every line at its weight,
    so the doublet ratio is a shape the per-hkl intensities cannot absorb, and
    a wavelength refines against a held cell (WP-2002, 2026-10-20).  Until then
    ``mode_fixed_path`` force-fixed every ``.source.lines.`` path."""
    from rietx.refine import mode_fixed_path

    for mode in ("lebail", "pawley"):
        for path in ("instrument.source.lines.1.weight",
                     "instrument.source.lines.0.wavelength"):
            assert not mode_fixed_path(path, mode), (path, mode)
        assert mode_fixed_path("phases.0.scale", mode)


# ------------------------------------------- a reflection centred off the data
FAP_CIF = Path(__file__).parent / "data" / "fluorapatite.cif"
FAP_TT = np.arange(15.0, 75.0, 0.01)


def _fap_instrument(true_background: bool) -> Instrument:
    ins = Instrument.bragg_brentano(radiation="CuKa")
    ins.profile.w.value = 4e-3
    ins.background = (BackgroundChebyshev(
        coefficients=[Parameter(value=v) for v in (200.0, -30.0, 10.0)])
        if true_background else BackgroundChebyshev.with_terms(3))
    return ins


def fap_series(n: int, span: int = 10) -> list[PatternData]:
    """Issue #440's synthetic fluorapatite series: patterns 0..n-1 of a
    ``span``-pattern ramp (cell +0.3 %, two coordinates and one Biso moving),
    Poisson counts, data ending at 74.99° with (6 0 2) centred at 75.44°."""
    from rietx import Structure

    out = []
    for k in range(n):
        s = Structure.from_cif(str(FAP_CIF))
        p, f = s.phases[0], k / (span - 1)
        at = {a.label: a for a in p.atoms}
        p.cell.a.value *= 1 + 3e-3 * f
        p.cell.b.value = p.cell.a.value  # the cell's ties follow a
        p.cell.c.value *= 1 + 3e-3 * f
        p.scale.value = 2e-3
        at["Ca2"].x.value += 0.02 * f
        at["O7"].z.value += 0.03 * f
        at["Ca1"].biso.value += 1.5 * f
        ins = _fap_instrument(True)
        m = compile_model(s, ins, PatternData(two_theta=FAP_TT.tolist(),
                                              intensity=[0.0] * len(FAP_TT)))
        t = ParameterTable(s, ins)
        y = np.random.default_rng(100 + k).poisson(
            np.maximum(m.evaluate(t.decode(t.x0())), 1.0))
        out.append(PatternData(two_theta=FAP_TT.tolist(),
                               intensity=y.astype(float).tolist()))
    return out


def test_a_partition_divides_by_the_share_of_a_line_on_the_data():
    """An excluded region leaves a third, a tenth or 1e-3 of the fluorapatite
    (0 0 2) at 25.9°, whose neighbours are far.  On a pattern with no noise a
    Le Bail partition returns the whole pattern's intensity each time, so what
    makes such a number poor in a measured pattern is the noise, divided by
    the same share (docs/wp/2005-batch/rulings.md)."""
    from rietx import Structure

    s, ins = Structure.from_cif(str(FAP_CIF)), _fap_instrument(True)
    s.phases[0].scale.value = 2e-3
    blank = PatternData(two_theta=FAP_TT.tolist(), intensity=[0.0] * len(FAP_TT))
    m, t = compile_model(s, ins, blank), ParameterTable(s, ins)
    values = t.decode(t.x0())
    drawn = m.evaluate(values).tolist()
    hkls = [tuple(h) for h in m.phases[0].reflections.hkl.tolist()]
    peaks = m.phase_peaks(0, values)[0]
    centre, fwhm = (float(peaks[j][hkls.index((0, 0, 2))]) for j in (0, 1))
    intensity, share = {}, {}
    for edge in (None, 0.0, 0.5, 2.0):          # FWHM the centre is inside
        data = PatternData(two_theta=FAP_TT.tolist(), intensity=drawn)
        if edge is not None:
            data.excluded_regions = [(centre - edge * fwhm, centre + 1.5)]
        lb = compile_model(s, ins, data, mode="lebail")
        cp = lb.phases[0]
        k = [tuple(h) for h in cp.reflections.hkl.tolist()].index((0, 0, 2))
        lb.lebail_update(values, 25000, tol=1e-7)
        lines = lb._partition_terms(values, [0])[0]
        share[edge] = sum(float(ln.w_line * ln.mass[ln.first == k].sum()) for ln in lines)
        intensity[edge] = float(cp.hkl_intensity[k])
    assert share[0.0] < 0.6 * share[None] and share[2.0] < 2e-3 * share[None], share
    for edge in (0.0, 0.5, 2.0):
        assert intensity[edge] == pytest.approx(intensity[None], rel=0.01), intensity


def test_pawley_intensity_centred_off_the_data_stays_bounded(tmp_path):
    """WP-1459 (issue #440): a reflection whose every line is centred past the
    last channel meets the data only through a tail, and as a free linear
    column it refined to 1.45e8 against a median of 81.  The list keeps it
    (the margin lets a stage move a reflection *onto* the data), flagged
    ``off_data`` and ridged toward zero; after a full plan no such intensity
    may exceed the phase median (measured: 26, 26 and 2e-4 against 81)."""
    from rietx import Structure

    ref = Refinement(Structure.from_cif(str(FAP_CIF)), _fap_instrument(False))
    result = ref.fit(fap_series(1)[0], mode="pawley", plan="pawley_default")
    assert result.status == "converged"
    model = ref._model
    cp = model.phases[0]
    hkl = [tuple(h) for h in cp.reflections.hkl.tolist()]
    off = cp.off_data
    assert off is not None and off[hkl.index((6, 0, 2))]
    # the flag is "no line centred on the data", read off the compile
    assert not off[(cp.tt_primary >= model.tt_min) & (cp.tt_primary <= model.tt_max)].any()
    pb = model.pawley
    off_cols = sorted({int(pb.refl_col[k]) for k in np.flatnonzero(off)})
    assert sorted(pb.off_data) == off_cols
    median = float(np.median(cp.hkl_intensity))
    assert cp.hkl_intensity[off].max() <= median
    # one ridge row per off-data column, below the overlap rows
    R = pb.restraint
    ridge = R[-len(off_cols):]
    assert (np.count_nonzero(ridge, axis=1) == 1).all()
    assert sorted(np.flatnonzero(ridge.any(axis=0))) == off_cols
    # ...and the result names them, once for the phase (the review of #453)
    ridged = [dg for dg in result.diagnostics if dg.code == "PAWLEY_OFF_DATA_RIDGED"]
    assert len(ridged) == 1 and ridged[0].level == "info"
    name = ref.structure.phases[0].name
    # a column per entry: a lattice-merged pair is one, its members joined
    expected = [f"{name} " + "+".join(str(hkl[k]) for _ip, k in pb.column_members(c))
                for c in off_cols]
    assert ridged[0].where == expected
    assert any("(6, 0, 2)" in w for w in ridged[0].where)
    assert "leaves them blank" in ridged[0].message

    # the table leaves exactly those blank, on every line, and so does its CSV
    blank = {hkl[k] for k in np.flatnonzero(off)}
    rows = ref.reflection_table()
    assert {(r.h, r.k, r.l) for r in rows if r.intensity is None} == blank
    for r in rows:
        assert (r.intensity is None) == ((r.h, r.k, r.l) in blank)
        assert (r.relative_intensity is None) == (r.intensity is None)
    ref.write_reflection_table(tmp_path / "r.csv")
    with (tmp_path / "r.csv").open(newline="", encoding="utf-8") as fh:
        written = list(csv.DictReader(fh))
    assert {(int(w["h"]), int(w["k"]), int(w["l"])) for w in written
            if w["intensity"] == w["relative_intensity"] == ""} == blank

    # the history keeps the number a restore starts from, under an infinite
    # esd, and a stored step reads it back
    node = ref.history[ref._head_id]
    state, = type(node).model_validate_json(node.model_dump_json()).state.reflections
    assert np.isfinite(state.intensity).all()
    np.testing.assert_array_equal(state.intensity, cp.hkl_intensity)
    merged = {tuple(h) for g in state.merged_groups for h in g.hkl}
    assert {tuple(h) for h, sd in zip(state.hkl, state.stderr, strict=True)
            if np.isinf(sd)} == blank | merged
    for g in state.merged_groups:
        assert np.isinf(g.stderr) == (tuple(g.hkl[0]) in blank)
    assert any(tuple(g.hkl[0]) in blank for g in state.merged_groups)


def test_a_le_bail_intensity_centred_off_the_data_is_blank():
    """Le Bail holds a reflection no line of which is centred on the data at
    its flat start or at its share of a tail: the fluorapatite (6 0 2) at
    75.44° read 214 against a phase median of 67, on data ending at 74.99°.
    The table leaves it blank, as a Pawley fit's does."""
    from rietx import Structure

    data = fap_series(1)[0]
    ref = Refinement(Structure.from_cif(str(FAP_CIF)), _fap_instrument(False))
    ref.fit(data, mode="lebail", plan="profile_only")
    first = {}
    for r in ref.reflection_table():        # line 0 is the lower 2θ of the two
        first.setdefault((r.h, r.k, r.l), r)
    lo, hi = data.two_theta[0], data.two_theta[-1]
    off = {h for h, r in first.items() if not lo <= r.two_theta <= hi}
    assert (6, 0, 2) in off
    assert {(r.h, r.k, r.l) for r in ref.reflection_table()
            if r.intensity is None} == off
    state, = ref.history[ref._head_id].state.reflections
    assert state.stderr is None and np.isfinite(state.intensity).all()


@pytest.mark.parametrize("mode", ["pawley", "lebail"])
def test_an_intensity_inside_an_excluded_region_is_blank(mode, tmp_path):
    """No fitted point lies under either line of the fluorapatite (4 0 1) and
    (4 -2 2), at 46.6° and 46.9°, once 46 to 48° is excluded.  Both modes held
    them at the flat start, 215, where the whole pattern gives 14 and 1262.
    Excluding 39 to 41° takes the points of (4 -1 0) at 40.0° and leaves the
    flank of (4 -2 1) at 40.6°, which keeps its number under Pawley, with an
    esd, and is blank under Le Bail, which has none."""
    from rietx import Structure

    data = fap_series(1)[0].model_copy(deep=True)
    data.excluded_regions = [(39.0, 41.0), (46.0, 48.0)]
    ref = Refinement(Structure.from_cif(str(FAP_CIF)), _fap_instrument(False))
    ref.fit(data, mode=mode, plan="profile_only")
    first = {}
    for r in ref.reflection_table():        # line 0 is the lower 2θ of the two
        first.setdefault((r.h, r.k, r.l), r)
    lo, hi = data.two_theta[0], data.two_theta[-1]
    past = {h for h, r in first.items() if not lo <= r.two_theta <= hi}
    hidden = {(4, -1, 0), (4, -3, 0), (4, 0, 1), (4, -2, 2)}
    assert past and all(39.0 < first[h].two_theta < 41.0
                        or 46.0 < first[h].two_theta < 48.0 for h in hidden)
    assert 40.5 < first[4, -2, 1].two_theta < 41.0
    if mode == "lebail":        # the four a flank alone reaches
        hidden |= {(4, -2, 1), (1, 0, 3), (3, -1, 2), (3, -2, 2)}
        assert all(39.0 < first[h].two_theta < 41.0 for h in hidden
                   if first[h].two_theta < 45.0)
    else:
        assert first[4, -2, 1].intensity is not None
    rows = ref.reflection_table()
    assert {(r.h, r.k, r.l) for r in rows if r.intensity is None} == past | hidden
    assert all((r.relative_intensity is None) == (r.intensity is None) for r in rows)
    ref.write_reflection_table(tmp_path / "r.csv")
    with (tmp_path / "r.csv").open(newline="", encoding="utf-8") as fh:
        assert {(int(w["h"]), int(w["k"]), int(w["l"])) for w in csv.DictReader(fh)
                if w["intensity"] == w["relative_intensity"] == ""} == past | hidden

    # the step keeps the number a restore starts from
    state, = ref.history[ref._head_id].state.reflections
    assert np.isfinite(state.intensity).all()
    if mode == "lebail":
        assert state.stderr is None
        return
    merged = {tuple(h) for g in state.merged_groups for h in g.hkl}
    unmeasured = {tuple(h) for h, sd in zip(state.hkl, state.stderr, strict=True)
                  if np.isinf(sd)}
    assert past | hidden <= unmeasured <= past | hidden | merged | {(3, -1, 2), (3, -2, 2)}
    for g in state.merged_groups:
        if tuple(g.hkl[0]) in past | hidden:
            assert np.isinf(g.stderr)
    # an esd a caller's penalty would give them is not the data's either
    pb = ref._model.pawley
    pb.stderr = np.ones(pb.n)
    own = dict(zip(map(tuple, state.hkl), pb.member_stderr(0), strict=True))
    assert {h for h, sd in own.items() if np.isinf(sd)} == past | hidden | merged


def _fap_rows(mode: str, regions, name: str | None = None):
    """The primary-line rows by hkl, and the stored numbers, of one fit."""
    from rietx import Structure

    data = fap_series(1)[0].model_copy(deep=True)
    data.excluded_regions = regions
    ref = Refinement(Structure.from_cif(str(FAP_CIF)), _fap_instrument(False))
    result = ref.fit(data, mode=mode, plan="profile_only")
    if name:
        _save(result, name)
    rows = {(r.h, r.k, r.l): r for r in ref.reflection_table() if r.line == 0}
    state, = ref.history[ref._head_id].state.reflections
    return rows, dict(zip(map(tuple, state.hkl), state.intensity, strict=True))


def test_a_le_bail_intensity_read_off_a_flank_is_blank():
    """Excluding 31.5 to 34.5° leaves seven points of the fluorapatite (2 0 2),
    1e-4 of its peak.  The partition divides their noise by that share and
    read 5943 where the whole pattern gives 1065, the largest number of the
    phase, so every relative intensity was read against it.  The table leaves
    it blank and the strongest measured line is the 100 again; the history
    keeps the number.  Pawley keeps it in the table, having an esd for it."""
    whole, _ = _fap_rows("lebail", [])
    cut, stored = _fap_rows("lebail", [(31.5, 34.5)], "wp2005_lebail_flank")
    flank = (2, 0, 2)
    assert stored[flank] > 3 * whole[flank].intensity
    assert stored[flank] > max(r.intensity for r in cut.values()
                               if r.intensity is not None)
    assert cut[flank].intensity is None and cut[flank].relative_intensity is None
    top = max((r for r in cut.values() if r.intensity is not None),
              key=lambda r: r.intensity)
    key = (top.h, top.k, top.l)
    assert top.relative_intensity == 100.0
    assert top.intensity == pytest.approx(whole[key].intensity, rel=0.02)

    pawley, _ = _fap_rows("pawley", [(31.5, 34.5)])
    assert pawley[flank].intensity is not None


@pytest.mark.parametrize("side", ["below", "above"])
@pytest.mark.parametrize("inside, blank", [(-0.25, False), (0.25, False),
                                           (0.75, True), (2.0, True)])
def test_a_le_bail_intensity_needs_a_point_within_half_a_fwhm_of_a_line(
        inside, blank, side):
    """The edge of the region moved across the isolated (0 0 2) at 25.9°, with
    the data on either side of it.  ``inside`` counts from the last line of
    the doublet to go in, in FWHM: one line's top on the data is enough."""
    from rietx import Structure

    s, ins = Structure.from_cif(str(FAP_CIF)), _fap_instrument(True)
    data = fap_series(1)[0].model_copy(deep=True)
    m, t = compile_model(s, ins, data), ParameterTable(s, ins)
    k = [tuple(h) for h in m.phases[0].reflections.hkl.tolist()].index((0, 0, 2))
    peaks = m.phase_peaks(0, t.decode(t.x0()))
    first, last = float(peaks[0][0][k]), float(peaks[1][0][k])
    fwhm = float(peaks[0][1][k])
    assert last - first > 0.5 * fwhm        # the two lines are told apart
    data.excluded_regions = [(first - inside * fwhm, last + 1.0) if side == "below"
                             else (first - 1.0, last + inside * fwhm)]
    cp = {mode: compile_model(s, ins, data, mode=mode).phases[0]
          for mode in ("lebail", "pawley")}
    k = [tuple(h) for h in cp["lebail"].reflections.hkl.tolist()].index((0, 0, 2))
    assert bool(cp["lebail"].unmeasured[k]) is blank
    assert not cp["pawley"].unmeasured[k]


@pytest.mark.parametrize("floor", ["binds", "off"])
def test_a_one_stage_pawley_fit_reads_the_flat_start_floor_nowhere(floor, monkeypatch):
    """WP-2062.  A Pawley block starts flat at ``flat_intensity_start``, the
    median count floored at ``HKL_INTENSITY_START_FLOOR``, and a one-stage
    plan also reads that start as its overlap groups' scale (none here).  On
    issue #440's fluorapatite, whose (6 0 2) sits past the data, the pattern
    and σ divided by the maximum count put the median under 1, so the floor
    binds and the start sits above every count.  With the floor at 1e-30
    instead the start is the median, as in counts.  Both must give the counts
    fit: the cell and widths to 1e-3 esd, Rwp to 1e-6, the ridged intensity
    under the phase median.  The off-data ridge is 1.0 wide in both scaled
    arms, ``PAWLEY_OFF_DATA_SCALE_FLOOR``'s doing, so this pins the start
    alone."""
    from rietx import Structure
    from rietx.model import forward
    from rietx.strategy.staged import RefinementPlan, Stage

    plan = RefinementPlan(stages=[Stage("all", [
        "instrument.background.*", "phases.*.cell.*", "instrument.profile.w",
        "instrument.geometry.zero_shift"])])
    pattern = fap_series(1)[0]

    def one_stage(f):
        ins = _fap_instrument(False)
        data = pattern
        if f != 1.0:
            data = pattern.model_copy(update={
                "intensity": (np.asarray(pattern.intensity) * f).tolist(),
                "sigma": (np.asarray(pattern.sig()) * f).tolist()})
        ref = Refinement(Structure.from_cif(str(FAP_CIF)), ins, history=False)
        return ref.fit(data, mode="pawley", plan=plan), ref._model, data

    base, m_base, _ = one_stage(1.0)
    f = 1.0 / float(np.max(pattern.intensity))
    if floor == "off":
        monkeypatch.setattr(forward, "HKL_INTENSITY_START_FLOOR", 1e-30)
    scaled, m_scaled, data = one_stage(f)
    start = forward.flat_intensity_start(data.intensity)
    assert (start == 1.0) == (floor == "binds") and float(np.median(data.intensity)) < 1.0
    assert m_base.pawley.off_data
    assert base.status == scaled.status == "converged"
    assert scaled.statistics.rwp == pytest.approx(base.statistics.rwp, rel=1e-6)
    rows = {p.path: p for p in base.parameters}
    for p in scaled.parameters:
        if p.path.startswith("instrument.background."):
            continue                    # in the pattern's units
        assert abs(p.value - rows[p.path].value) <= 1e-3 * rows[p.path].stderr, p.path
    for m in (m_base, m_scaled):
        cp = m.phases[0]
        assert cp.hkl_intensity[cp.off_data].max() <= float(np.median(cp.hkl_intensity))


def test_pawley_off_data_code_is_silent_when_every_reflection_is_on_the_data():
    """The same pattern cut at 73.5°, where no reflection falls in the list's
    margin past the last channel (the next line is at 74.19°): nothing is
    ridged, so ``PAWLEY_OFF_DATA_RIDGED`` must not fire."""
    from rietx import Structure

    p = fap_series(1)[0]
    tt = np.asarray(p.two_theta)
    keep = tt <= 73.5
    cut = PatternData(two_theta=tt[keep].tolist(),
                      intensity=np.asarray(p.intensity)[keep].tolist())
    ref = Refinement(Structure.from_cif(str(FAP_CIF)), _fap_instrument(False))
    result = ref.fit(cut, mode="pawley", plan="pawley_default")
    assert result.status == "converged"
    assert not ref._model.pawley.off_data
    assert not [dg for dg in result.diagnostics if dg.code == "PAWLEY_OFF_DATA_RIDGED"]
