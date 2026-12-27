"""`solve_magnetic`: the determination workflow, its criterion and its abstentions.

M-9.  Everything here is **synthetic** — the pattern is simulated from a
structure this file states, so the answer is known and a wrong ranking is a
failure rather than a disagreement with a tutorial.  The one real-data arm the
tree carries data for, Cr₂WO₆ at 4 K and 150 K, is
``test_magnetic_solve_acceptance.py``.

The tests worth having are the ones a *plausible wrong* implementation fails,
so each block below turns on something specific:

* the k step takes the **forbidden-lattice-point** route when that bucket
  fires, and never scores that excess against a candidate vector — a k = 0
  signature fed to the candidate ranking is the first way this workflow goes
  quietly wrong;
* the ranking is **not** Rwp: a family with more amplitudes reaches a lower Rwp
  and must still lose when BIC charges it for them;
* one trial per **equivalence class**, not per candidate — the count of fits is
  the assertion, because a workflow that refines every member produces the same
  table with a different bill and no visible difference;
* a **tie is an abstention**, and the abstention names every member of it;
* the null test is a **gate**: a pattern with no magnetic intensity produces no
  winner, whatever ΔBIC says;
* a **non-neutron pattern is refused by name**;
* the magnetic-only R is computed over the channels the nuclear model puts
  nothing on and nowhere else, which is what makes it comparable between
  candidates;
* a class with **more than one magnetic site** is refined from every one-site
  start as well as the flat one, because the flat unit-magnitude seed can land
  in a minimum that is provably not the optimum, and a ranking taken at
  non-optimal points measures the seed;
* every glob the default stages free actually frees something — a ``Stage``
  entry matching nothing is accepted silently.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
import rietx.strategy.magnetic as _magnetic_module
from rietx.crystallography.magnetic.form_factor import assumed_lande_g
from rietx.crystallography.magnetic.isotropy import analyse, candidates
from rietx.crystallography.magnetic.moments import SEED_TILT, tilted_seed, warm_seed
from rietx.crystallography.symmetry import (
    resolve_group,
    unnamed_label,
)
from rietx.report.schemas import MOMENT_SUPPORT_SIGMA
from rietx.schemas.common import Parameter
from rietx.schemas.plan import CLOSING_WINDOW_TOL
from rietx.schemas.structure import (
    MOMENT_FLOOR_MU_B,
    Atom,
    Cell,
    MagneticSymmetry,
    Moment,
    Phase,
)
from rietx.strategy.magnetic import (
    SOLVE_TIE_DELTA_BIC,
    MagneticSolution,
    MagneticTrial,
    MomentRow,
    _descend,
    _maximal_subgroups,
    _rank,
    _tie_lattice_lines,
    magnetic_channels,
    r_magnetic,
)

LAMBDA_CW = 2.4
GRID = np.arange(8.0, 130.0, 0.05)
MN_SITE = (0.0, 0.0, 0.5)

#: The A-type arrangement's group for an orthorhombic perovskite at k = 0.
#: A *number*, checked against MAGNDATA #0.642 (Elemans, van Laar, van der Veen
#: & Loopstra, 1971, J. Solid State Chem. 3, 238) and never a vendored file.
A_TYPE_BNS = "62.448"


def _cell(a, b, c):
    return Cell(a=Parameter(value=a), b=Parameter(value=b), c=Parameter(value=c),
                alpha=Parameter(value=90.0), beta=Parameter(value=90.0),
                gamma=Parameter(value=90.0))


def _atom(label, species, xyz, biso=0.4, moment=None):
    x, y, z = xyz
    return Atom(label=label, species=species, x=Parameter(value=x),
                y=Parameter(value=y), z=Parameter(value=z),
                biso=Parameter(value=biso), moment=moment)


def perovskite(moment=None, magnetic=None) -> Phase:
    """An orthorhombic perovskite, Mn on 4b — the shape LaMnO₃ has.

    Every coordinate is a plausible round number typed here, not a published
    one: what the tests measure is the workflow, and a published structure
    would put a number in the repository that the run does not need.
    """
    return Phase(
        name="perovskite", space_group="P n m a", cell=_cell(5.74, 7.70, 5.54),
        atoms=[_atom("A1", "La", (0.05, 0.25, 0.99)),
               _atom("Mn1", "Mn", MN_SITE, moment=moment),
               _atom("O1", "O", (0.48, 0.25, 0.07)),
               _atom("O2", "O", (0.31, 0.04, 0.72))],
        magnetic_symmetry=magnetic)


def tetragonal(moment=None, magnetic=None) -> Phase:
    return Phase(
        name="tetragonal", space_group="P 4/m m m", cell=_cell(4.0, 4.0, 4.2),
        atoms=[_atom("Mn1", "Mn", (0.0, 0.0, 0.0), moment=moment),
               _atom("O1", "O", (0.5, 0.5, 0.5), biso=0.6)],
        magnetic_symmetry=magnetic)


def candidate_named(space_group, site, k, bns: str):
    for c in candidates(space_group, site, k):
        if c.bns_number == bns:
            return c
    raise AssertionError(f"{bns} is not in the candidate list at k = {k}")


def stated(phase_factory, candidate, moment, ion="Mn3+") -> Phase:
    ops, cent = candidate.group.xyz_strings()
    return phase_factory(
        moment=Moment.from_values(moment, ion),
        magnetic=MagneticSymmetry(operations=list(ops), centerings=list(cent)))


def simulate(phase, instrument, *, background=40.0, seed=20260906,
             window_area_tol=None):
    """A pattern from a stated structure, with Poisson-scale noise: drawn by
    ``predict``, at the closing stage's windows, or at ``window_area_tol``."""
    if window_area_tol is None:
        ref = rx.Refinement(rx.Structure(phases=[phase]), instrument)
        y = np.asarray(ref.predict(GRID)) + background
    else:
        from rietx.model.forward import compile_model
        from rietx.params.vector import ParameterTable

        structure = rx.Structure(phases=[phase])
        grid = rx.PatternData(two_theta=GRID.tolist(), intensity=[0.0] * len(GRID))
        model = compile_model(structure, instrument, grid, window_area_tol=window_area_tol)
        table = ParameterTable(structure, instrument)
        y = np.asarray(model.evaluate(table.decode(table.x0()))) + background
    rng = np.random.default_rng(seed)
    y = y + rng.normal(scale=np.sqrt(np.maximum(y, 1.0)))
    return rx.PatternData(two_theta=GRID.tolist(), intensity=y.tolist())


NUCLEAR_PLAN = rx.RefinementPlan(stages=[
    rx.Stage("scale", ["phases.*.scale", "instrument.background.c*"]),
    rx.Stage("cell", ["phases.*.scale", "instrument.background.c*",
                      "phases.*.cell.*"])],
    # declared, not inherited: off by default since WP-2222, and the nuclear
    # fits every solve here starts from were measured with it
    closing_window_tol=CLOSING_WINDOW_TOL)


def neutron():
    return rx.Instrument.constant_wavelength_neutron(LAMBDA_CW, fwhm_deg=0.35)


def nuclear_fit(phase, data, instrument):
    ref = rx.Refinement(rx.Structure(phases=[phase]), instrument)
    ref.fit(data, plan=NUCLEAR_PLAN)
    return ref


@pytest.fixture(scope="module")
def a_type():
    """A converged nuclear fit to a pattern that *is* magnetic, and its truth."""
    instrument = neutron()
    truth = candidate_named("P n m a", MN_SITE, (0, 0, 0), A_TYPE_BNS)
    data = simulate(stated(perovskite, truth, (3.5, 0.0, 0.0)), instrument)
    return nuclear_fit(perovskite(), data, instrument), data, truth


@pytest.fixture(scope="module")
def a_type_solution(a_type):
    """``solve_magnetic`` on ``a_type`` with the default options, solved once.

    Every test below that reads the default answer shares it; a test that
    changes an option runs its own.  **Consumers carry**
    ``@pytest.mark.xdist_group("magnetic-solve-a-type")``, or each xdist
    worker refits the fixture and re-solves.
    """
    ref, data, _truth = a_type
    return rx.solve_magnetic(ref, data, sites=["Mn1"], ion="Mn3+")


@pytest.fixture(scope="module")
def paramagnetic():
    """The same specimen with no moment — the null arm, same everything else."""
    instrument = neutron()
    data = simulate(perovskite(), instrument)
    return nuclear_fit(perovskite(), data, instrument), data


# ============================================================ the positive arm

@pytest.mark.slow
@pytest.mark.xdist_group("magnetic-solve-a-type")
def test_the_published_arrangement_ranks_first_and_the_rivals_are_listed(a_type, a_type_solution):
    """The whole workflow, on a pattern whose answer this file stated.

    Four Γ-point candidates at Mn, four classes (Pnma is low enough that the
    powder separates every one of them — M-7 measured exactly this), and the
    arrangement the pattern was simulated from is first.  The others are
    *reported*, with their ΔBIC, rather than dropped: a determination stage
    publishes the ranked list whole.
    """
    ref, data, truth = a_type
    solution = a_type_solution

    assert solution.verdict == "solved", solution.reason
    assert solution.best is not None
    assert solution.best.bns_number == truth.bns_number
    assert len(solution.trials) == 4, [t.bns_number for t in solution.trials]
    assert {t.bns_number for t in solution.trials} == {
        "62.448", "62.447", "62.446", "62.441"}
    # every rival carries its own ΔBIC, and the winner's lead is decisive
    assert all(t.delta_bic is not None for t in solution.trials)
    assert (solution.best.delta_bic - solution.trials[1].delta_bic
            > SOLVE_TIE_DELTA_BIC)
    assert solution.tied == (solution.best.class_index,)
    assert solution.best.moments[0].magnitude == pytest.approx(3.5, abs=0.2)
    assert solution.best.moments[0].supported


@pytest.mark.slow
@pytest.mark.xdist_group("magnetic-solve-a-type")
def test_the_winners_closing_stage_runs_on_the_closing_windows(a_type_solution):
    """The winner continues with a closing stage at ``CLOSING_WINDOW_TOL``.
    It names the window, because ``run_stage``'s own default has been the
    declared stages' 2 % since WP-2222, and there the stage ran on the
    windows it exists to widen while still being called closing."""
    last = a_type_solution.best._result.stages[-1]
    assert last.name == "closing"
    assert last.window_area_tol == CLOSING_WINDOW_TOL


@pytest.mark.slow
@pytest.mark.xdist_group("magnetic-solve-a-type")
def test_the_k_step_takes_the_forbidden_lattice_point_route(a_type, a_type_solution):
    """A k = 0 signature is never scored against a candidate propagation vector.

    A magnetic space group generally drops the parent's glides and screws, so a
    k = 0 structure puts intensity where the *nuclear* structure factor is
    identically zero, and no nuclear model — right or wrong — can put any
    there.  That excess is the hypothesis; feeding it to the candidate ranking
    would rank a k against evidence that is not about it, which is the first
    way this workflow can go quietly wrong.
    """
    ref, data, _truth = a_type
    solution = a_type_solution
    assert solution.k_route == "forbidden lattice points"
    assert solution.k == ("0", "0", "0")
    assert solution.n_on_forbidden_lattice_points > 0
    # the k step's own sentence survives a solved verdict — it is a separate
    # field, because a determination has to be able to say how it got its k
    assert "systematic absence" in solution.k_reason
    # and the candidate list was not consulted for the choice
    assert "the candidate-k ranking is not consulted" in solution.k_reason
    assert solution.reason != solution.k_reason


@pytest.mark.slow
@pytest.mark.xdist_group("magnetic-solve-a-type")
def test_the_worst_candidate_is_the_negative_control_inside_the_experiment(
        a_type, a_type_solution):
    """One of the four puts no intensity where the data has some.

    It leaves Rwp at the nuclear-only value, its modulus comes back below three
    of its own esds, and the null test therefore disqualifies it — which is the
    control the positive arm needs and it runs in the same call.
    """
    ref, data, _truth = a_type
    solution = a_type_solution
    worst = solution.trials[-1]
    assert not worst.supported, worst.moments
    assert worst.rwp == pytest.approx(solution.nuclear_rwp, rel=5e-3)
    assert worst.delta_bic < 0.0
    assert solution.best is not worst


@pytest.mark.slow
@pytest.mark.xdist_group("magnetic-solve-a-type")
def test_the_magnetic_only_r_separates_the_models_where_rwp_barely_does(a_type, a_type_solution):
    """R_mag reads ≈1 for a model that explains none of the magnetic intensity.

    The nuclear reference is the scale: it puts nothing in that region by
    construction, so its R_mag is the "explains none of it" end and the
    winner's is near zero.  A whole-pattern Rwp cannot make that statement —
    the nuclear lines dominate it.
    """
    ref, data, _truth = a_type
    solution = a_type_solution
    assert solution.n_magnetic_channels > 0
    assert solution.nuclear_r_magnetic == pytest.approx(1.0, abs=0.35)
    assert solution.best.r_magnetic < 0.2
    assert solution.trials[-1].r_magnetic > 3 * solution.best.r_magnetic


@pytest.mark.slow
@pytest.mark.xdist_group("magnetic-solve-a-type")
def test_one_magcif_per_class_and_nothing_written_unless_asked(a_type, a_type_solution, tmp_path):
    """WP-1328's writer, one file per class, and only on request."""
    ref, data, _truth = a_type
    solution = a_type_solution
    assert not list(tmp_path.iterdir())
    written = solution.write_magcifs(tmp_path / "out")
    assert len(written) == sum(1 for t in solution.trials
                               if t.status == "refined")
    text = (tmp_path / "out" / Path(written[0]).name).read_text(
        encoding="utf-8")
    assert "_space_group_symop_magn_operation.xyz" in text
    assert "_atom_site_moment.crystalaxis_x" in text


# ================================================== one trial per class, not member

@pytest.mark.slow
def test_a_class_the_powder_cannot_separate_is_refined_once_and_named():
    """Three candidates, one class, one fit — and the members are in the answer.

    At k = (0,0,½) in P4/mmm three of the four candidates come back
    powder-equivalent (M-7's Shirane machinery), so the workflow refines the
    smallest of them and *names* the other two.  A workflow that refined every
    member would produce the same table at three times the cost and would let a
    reader rank models the data cannot separate.
    """
    instrument = neutron()
    truth = candidates("P 4/m m m", (0.0, 0.0, 0.0), (0, 0, "1/2"))[0]
    from rietx.crystallography.magnetic.supercell import magnetic_supercell

    statement = magnetic_supercell(tetragonal(), truth,
                                   magnetic_species=["Mn1"],
                                   ion={"Mn1": "Mn3+"}, magnitude=3.0)
    data = simulate(statement.phase, instrument)
    ref = nuclear_fit(tetragonal(), data, instrument)
    solution = rx.solve_magnetic(ref, data, sites=["Mn1"], ion="Mn3+")

    assert solution.k == ("0", "0", "1/2")
    assert len(solution.trials) == 2, [t.members for t in solution.trials]
    sizes = sorted(len(t.members) for t in solution.trials)
    assert sizes == [1, 3], sizes
    # the class of three names all three, and its representative is the
    # smallest family in it
    big = next(t for t in solution.trials if len(t.members) == 3)
    assert big.free_amplitudes == 1, big.free_amplitudes
    assert solution.verdict == "solved"
    assert solution.best.bns_number == truth.bns_number
    # the anti-centring was a constraint, not only a seed
    assert solution.best.anti_translation_drift == pytest.approx(0.0, abs=1e-8)


# ============================================================== the abstentions

def _trial(index, *, delta_bic, r_mag, free, bns="1.1", supported=True):
    return MagneticTrial(
        class_index=index, representative=f"S{index}(a)",
        members=(f"{bns} S{index}(a)",), site="Mn1", irrep=f"S{index}",
        direction="(a)", bns_number=bns, uni_number=None, msg_type=1,
        free_amplitudes=free, determinable_amplitudes=1, status="refined",
        rwp=0.1, gof=1.0, delta_bic=delta_bic, r_magnetic=r_mag,
        n_moment_parameters=free, n_free_parameters=free + 5,
        moments=(MomentRow(label="Mn1", ion="Mn3+", magnitude=3.0,
                           esd=0.1 if supported else 30.0,
                           crystalaxis=(3.0, 0.0, 0.0), supported=supported),))


def test_a_constructed_tie_is_an_abstention_that_names_both_classes():
    """The rule the whole workflow exists to obey.

    Two classes with ΔBIC inside the stated width, the same magnetic-only R and
    the same amplitude count: nothing separates them, so the verdict is an
    abstention that names both.  Reporting the arithmetically-larger ΔBIC as a
    winner is the confident wrong singleton (WP-1043) — and at this separation
    the difference is not evidence.
    """
    a = _trial(0, delta_bic=120.0, r_mag=0.11, free=1)
    b = _trial(1, delta_bic=120.0 - 0.5 * SOLVE_TIE_DELTA_BIC, r_mag=0.11,
               free=1, bns="2.2")
    ordered, tied, verdict, reason = _rank([a, b], SOLVE_TIE_DELTA_BIC)

    assert verdict == "abstained"
    assert set(tied) == {0, 1}
    assert "class 0" in reason and "class 1" in reason
    assert "1.1" in reason and "2.2" in reason
    assert len(ordered) == 2


def test_the_magnetic_only_r_does_not_break_a_dbic_tie():
    """A ΔBIC tie stays a tie whatever R_mag says (WP-2002, B12).

    Until 1.10 an R_mag gap of more than 2 % chose class 1 here, a margin
    nobody had measured.  The classes now abstain together, and the reason
    gives each one's R_mag for the reader to weigh.
    """
    a = _trial(0, delta_bic=120.0, r_mag=0.40, free=1)
    b = _trial(1, delta_bic=118.0, r_mag=0.11, free=1, bns="2.2")
    _o, tied, verdict, reason = _rank([a, b], SOLVE_TIE_DELTA_BIC)
    assert verdict == "abstained" and set(tied) == {0, 1}
    assert "R_mag 0.400" in reason and "R_mag 0.110" in reason
    assert "nor R_mag ranks them" in reason


def test_a_dbic_tie_abstains_and_lists_the_simplest_class_first():
    """Fewer moment parameters orders a tie and never breaks it: the ΔBIC
    already charges each one (WP-2002, ruled 2026-10-20)."""
    a = _trial(0, delta_bic=120.0, r_mag=0.11, free=3)
    b = _trial(1, delta_bic=119.0, r_mag=0.11, free=1, bns="2.2")
    ordered, tied, verdict, reason = _rank([a, b], SOLVE_TIE_DELTA_BIC)
    assert verdict == "abstained" and tied == (1, 0)
    assert ordered[0] is b
    assert "fewest moment parameters first" in reason


def test_an_unsupported_moment_cannot_win_however_good_its_dbic():
    """The null test is a gate, not a column.

    A trial whose modulus is below three of its own esds is what an
    unmagnetised pattern looks like under a magnetic model, and a large ΔBIC
    there is the criterion being fooled by extra freedom rather than evidence.
    """
    a = _trial(0, delta_bic=5000.0, r_mag=0.01, free=3, supported=False)
    _o, tied, verdict, reason = _rank([a], SOLVE_TIE_DELTA_BIC)
    assert verdict == "nothing to solve"
    assert tied == ()
    assert "not one came back with a supported moment" in reason
    # and the reason is true of the state it reports: this trial *refined*, so
    # it must not be described as one that could not be stated
    assert "could not be stated" not in reason


def test_candidates_that_could_not_be_stated_are_not_called_a_null_result():
    """A refusal never had a modulus to test, so the null test cannot have failed.

    The two states reach the same "no winner" and mean opposite things: one is
    an answer about the specimen, the other is the workflow saying it could not
    ask the question. Reporting the first when the second happened is a
    diagnostic that is true of an intermediate state and false of the reported
    one, and it is what the Cr₂WO₆ 150 K arm produced before this branch
    existed.
    """
    refused = MagneticTrial(
        class_index=0, representative="S1(a)", members=("1.1 S1(a)",),
        site="Mn1", irrep="S1", direction="(a)", bns_number="1.1",
        uni_number=None, msg_type=1, free_amplitudes=1,
        determinable_amplitudes=0, status="refused",
        refusal="ValueError: the child cell carries no symbol")
    _o, tied, verdict, reason = _rank([refused], SOLVE_TIE_DELTA_BIC)
    assert verdict == "abstained"
    assert tied == ()
    assert "could be stated as a refinable model" in reason
    assert "not a result about the specimen" in reason
    assert "null test" not in reason and "modulus" not in reason


@pytest.mark.slow
def test_a_pattern_with_no_unexplained_intensity_says_there_is_nothing_to_solve(
        paramagnetic):
    """The 150 K arm of a two-temperature acceptance, synthetically.

    Not a refusal and not an error: the nuclear model accounts for the pattern,
    so the workflow says so and names the counts it read.
    """
    ref, data = paramagnetic
    solution = rx.solve_magnetic(ref, data, sites=["Mn1"], ion="Mn3+")
    assert solution.verdict == "nothing to solve", solution.reason
    assert solution.trials == ()
    assert solution.best is None
    assert solution.n_on_forbidden_lattice_points == 0
    assert solution.n_unexplained == 0
    assert "no magnetic intensity to model" in solution.reason


# ================================================================ the refusals

@pytest.mark.slow
def test_an_xray_histogram_is_refused_by_name():
    """A satellite on an X-ray pattern is a superstructure reflection.

    The positions are the same and the inference is not; a moment refined
    against X-rays has no gradient anywhere, so the workflow declines rather
    than producing a table of models fitted to nothing.
    """
    instrument = rx.Instrument.debye_scherrer(1.5406)
    data = simulate(perovskite(), instrument, background=200.0)
    ref = nuclear_fit(perovskite(), data, instrument)
    with pytest.raises(ValueError, match="neutron pattern and nothing else"):
        rx.solve_magnetic(ref, data, sites=["Mn1"], ion="Mn3+")


def test_a_phase_that_already_states_a_magnetic_group_is_refused():
    instrument = neutron()
    truth = candidate_named("P n m a", MN_SITE, (0, 0, 0), A_TYPE_BNS)
    phase = stated(perovskite, truth, (3.5, 0.0, 0.0))
    data = simulate(phase, instrument)
    ref = rx.Refinement(rx.Structure(phases=[phase]), instrument)
    ref.fit(data, plan=rx.RefinementPlan(stages=[
        rx.Stage("scale", ["phases.*.scale", "instrument.background.c*"])]))
    with pytest.raises(ValueError, match="already declares a magnetic space"):
        rx.solve_magnetic(ref, data, sites=["Mn1"], ion="Mn3+")


def test_a_site_with_no_tabulated_form_factor_is_refused_with_the_keys_there_are():
    instrument = neutron()
    data = simulate(perovskite(), instrument)
    ref = nuclear_fit(perovskite(), data, instrument)
    with pytest.raises(ValueError, match="not a magnetic form-factor key"):
        rx.solve_magnetic(ref, data, sites=["O1"])


def test_calling_before_a_fit_is_refused():
    instrument = neutron()
    data = simulate(perovskite(), instrument)
    ref = rx.Refinement(rx.Structure(phases=[perovskite()]), instrument)
    with pytest.raises(RuntimeError, match="call fit\\(\\) on the nuclear model"):
        rx.solve_magnetic(ref, data, sites=["Mn1"], ion="Mn3+")


# ================================================= the magnetic-only region itself

@pytest.mark.slow
@pytest.mark.xdist_group("magnetic-solve-a-type")
def test_the_magnetic_region_is_built_from_peaks_no_tick_explains(a_type):
    """Bucket 1 is out, and it is out on purpose.

    A residual peak sitting on a calculated reflection is a nuclear misfit or a
    k = 0 structure and this route cannot separate them, so scoring a magnetic
    model there would reward a candidate for absorbing somebody else's error.

    The property is about the **peaks the region is built from**, not about
    every channel of it: a window is a peak's own validity radius wide, so a
    channel at the edge of an included peak's window may sit closer to a tick
    than the peak does. Asserting on the channels instead is what a first
    version of this test did, and it failed for that reason rather than for a
    defect. So: every residual peak the region covers is more than its own
    radius from the nearest tick, and the region is a strict subset of what an
    unsorted "all residual peaks" region would have been.
    """
    from rietx.params.vector import ParameterTable
    from rietx.report import _resid_norm
    from rietx.report.layer0 import residual_peak_indices
    from rietx.report.schemas import VALIDITY_RADIUS_FWHM
    from rietx.strategy.magnetic import _peak_positions_and_widths

    ref, _data, _truth = a_type
    table = ParameterTable(ref.structure, ref.instrument)
    values = table.decode(table.x0())
    mask = magnetic_channels(ref._model, values, ref.result_)
    assert mask.any()

    tt = np.asarray(ref.result_.two_theta)
    ticks = np.asarray([t for p in ref.result_.ticks.values() for t in p])
    peaks = tt[residual_peak_indices(_resid_norm(ref.result_),
                                     min_peak_sigma=5.0)]
    pos, fwhm = _peak_positions_and_widths(ref._model, values)
    radius = VALIDITY_RADIUS_FWHM * fwhm[
        np.argmin(np.abs(peaks[:, None] - pos[None, :]), axis=1)]
    to_tick = np.min(np.abs(peaks[:, None] - ticks[None, :]), axis=1)

    covered = np.array([bool(mask[np.argmin(np.abs(tt - p))]) for p in peaks])
    # a peak inside the region is one no tick explains, and every peak a tick
    # does explain is outside it
    assert np.all(to_tick[covered] > radius[covered])
    # and the exclusion is exactly the tick test, not something looser
    assert np.all(to_tick[~covered] <= radius[~covered])
    assert covered.sum() < len(peaks), "no peak was excluded — bucket 1 empty?"


def test_an_empty_region_reports_none_rather_than_a_zero():
    """The honest empty state: no channels means no number, never R = 0."""

    class _Result:
        y_obs = [1.0, 2.0]
        y_calc = [1.0, 2.0]
        y_background = [1.0, 2.0]

    assert r_magnetic(_Result(), np.zeros(2, dtype=bool)) is None
    assert r_magnetic(_Result(), np.ones(2, dtype=bool)) is None


# ============================== the multi-site sweep, and dead free-list entries

def two_site(m1=None, m2=None, magnetic=None, b_mn2=0.4) -> Phase:
    """The same parent with a moment on **two** sites, which is where the sweep bites.

    Mn1 and Mn2 are related by c/2, so at equal Biso swapping their moduli
    leaves the magnetic intensity unchanged; ``b_mn2`` sets them apart (#1424)."""
    return Phase(
        name="two-site", space_group="P n m a", cell=_cell(5.74, 7.70, 5.54),
        atoms=[_atom("Mn1", "Mn", (0.0, 0.0, 0.5), moment=m1),
               _atom("Mn2", "Mn", (0.0, 0.0, 0.0), biso=b_mn2, moment=m2),
               _atom("O1", "O", (0.48, 0.25, 0.07)),
               _atom("O2", "O", (0.31, 0.04, 0.72))],
        magnetic_symmetry=magnetic)


@pytest.fixture(scope="module")
def two_site_solution():
    """The two-site A-type solve, with every class's start Rwps recorded.

    The spy wraps `_best_start` and changes nothing it returns, so the solve is
    the one `solve_magnetic` runs by default.  **Consumers carry**
    ``@pytest.mark.xdist_group("magnetic-solve-two-site")``, or each xdist
    worker runs the solve again (about 8 s on macOS arm64).
    """
    instrument = neutron()
    truth = candidate_named("P n m a", MN_SITE, (0, 0, 0), A_TYPE_BNS)
    ops, cent = truth.group.xyz_strings()
    data = simulate(two_site(
        m1=Moment.from_values((3.5, 0.0, 0.0), "Mn3+"),
        m2=Moment.from_values((0.7, 0.0, 0.0), "Mn3+"),
        magnetic=MagneticSymmetry(operations=list(ops),
                                  centerings=list(cent))), instrument)
    ref = nuclear_fit(two_site(), data, instrument)
    starts = []
    real = _magnetic_module._best_start

    def spy(found, *phase):
        found = list(found)
        starts.append(found)
        return real(found, *phase)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(_magnetic_module, "_best_start", spy)
        solution = rx.solve_magnetic(ref, data, sites=["Mn1", "Mn2"], ion="Mn3+")
    return solution, starts


@pytest.mark.slow
@pytest.mark.xdist_group("magnetic-solve-two-site")
def test_a_class_with_two_magnetic_sites_is_started_from_every_one_of_them(
        two_site_solution):
    """The flat seed is not enough, and the answer records how many were tried.

    A moment stage over several sites is not convex.  Measured on Ba₆Co₆ with a
    nuclear model as complete as the GSAS-II tutorial's: the three-amplitude fit
    from a flat unit-magnitude seed reaches Rwp 0.08952 while its own
    **one-amplitude submodel** reaches 0.08867 — a superset model cannot fit
    worse than its own submodel at the true minimum, so the flat start was not
    at one.  Released from the one-site solution the same model reaches 0.08752
    with the moment on the other site, which is the published answer.

    A ranking taken at such points measures the seed, not the model, so the
    workflow sweeps one start per site plus the flat one and keeps the best.
    `MagneticTrial.n_starts` and `MagneticTrial.n_minima` are that sweep made
    visible; more than one minimum is a fact about the candidate, and it is a
    caveat on the answer rather than something the run hides.
    """
    solution, _starts = two_site_solution

    winner = solution.trials[0]
    # flat + one per site
    assert winner.n_starts == 3, winner.n_starts
    assert winner.start in ("flat", "Mn1 only, then released",
                            "Mn2 only, then released")
    assert winner.n_minima == len(winner.minima) >= 1
    # a class whose starts stopped apart says so in the answer, not only in a log
    multimodal = [t for t in solution.trials if (t.n_minima or 0) > 1]
    if multimodal:
        assert any(f"class {t.class_index}" in c and "places whose moduli differ" in c
                   for t in multimodal for c in solution.caveats)
    # and the sweep did not cost correctness: the stated arrangement still wins
    assert solution.verdict == "solved", solution.reason
    assert winner.bns_number == A_TYPE_BNS


@pytest.mark.slow
@pytest.mark.xdist_group("magnetic-solve-a-type")
def test_a_single_site_class_is_started_once(a_type, a_type_solution):
    """Nothing to hold out, so no sweep and no extra fits."""
    ref, data, _truth = a_type
    solution = a_type_solution
    assert all(t.n_starts == 1 for t in solution.trials
               if t.status == "refined")
    assert all(t.start == "flat" for t in solution.trials
               if t.status == "refined")


@pytest.mark.slow
@pytest.mark.xdist_group("magnetic-solve-a-type")
def test_the_default_stages_free_nothing_dead(a_type, a_type_solution):
    """A `Stage` entry that matches no parameter is accepted **silently**.

    In a *ranking* a dead entry is worse than a wasted line — it makes the
    models that were compared differ from the ones the plan describes — so the
    workflow reports any glob that froze nothing.
    """
    ref, data, _truth = a_type
    solution = a_type_solution
    assert not [c for c in solution.caveats if "freed no parameter" in c], \
        [c for c in solution.caveats if "freed no parameter" in c]


def test_a_dead_glob_is_detected_and_a_live_one_is_not():
    """`_dead_globs` reads what the fit *froze*, not what the table holds.

    Reading the parameter table would miss exactly the case that matters: a
    path can exist in the table and still never be freed, so "the path exists"
    is not the question. What was actually freed is.
    """
    from rietx.strategy.magnetic import _dead_globs

    class _P:
        def __init__(self, path, vary):
            self.path, self.vary = path, vary

    class _R:
        parameters = [_P("phases.0.scale", True),
                      _P("phases.0.atoms.Mn1.moment.dof0", True),
                      _P("phases.0.lor_size", False)]

    plan = rx.RefinementPlan(stages=[
        rx.Stage("s", ["phases.*.scale", "phases.*.lor_size",
                       "instrument.nonesuch"])])
    dead = _dead_globs(plan, _R())
    assert set(dead) == {"phases.*.lor_size", "instrument.nonesuch"}


@pytest.mark.slow
@pytest.mark.xdist_group("magnetic-solve-a-type")
def test_widening_the_tie_hands_the_decision_to_the_next_key_and_says_so(a_type, a_type_solution):
    """When ΔBIC stops separating, the reason names whichever key did decide.

    The abstention rule itself is pinned by the constructed-tie unit tests
    above; this is the end-to-end half, and what it catches is subtler than a
    missing abstention — a workflow that keeps the ΔBIC leader while quietly
    reporting the tie. Widen the width past the real ΔBIC spread and the
    leader must stop being chosen *for that reason*, and since nothing below
    ΔBIC breaks a tie (WP-2002, 2026-10-20) the verdict is an abstention with
    the tied classes listed fewest moment parameters first.

    **Why a real tie is rare here, and that is by design.** Two models a powder
    cannot separate are merged into one class before anything is ranked, so the
    ties the class machinery would otherwise produce never reach the ranking.
    That is why the exact-tie case is constructed rather than found.
    """
    ref, data, _truth = a_type
    solved = a_type_solution
    assert solved.verdict == "solved"
    assert "leads on ΔBIC" in solved.reason
    spread = solved.trials[0].delta_bic - solved.trials[-1].delta_bic

    widened = rx.solve_magnetic(ref, data, sites=["Mn1"], ion="Mn3+",
                                tie_width=spread * 1.5)
    assert "leads on ΔBIC" not in widened.reason, widened.reason
    assert f"tie width of {spread * 1.5:.1f}" in widened.reason
    assert widened.verdict == "abstained"
    assert len(widened.tied) >= 2
    assert widened.best is None
    for index in widened.tied:
        assert f"class {index}" in widened.reason
    counts = [t.n_moment_parameters for t in widened.trials[:len(widened.tied)]]
    assert counts == sorted(counts), counts


@pytest.mark.slow
@pytest.mark.xdist_group("magnetic-solve-a-type")
def test_a_direction_a_stage_held_is_still_charged_by_the_dbic(a_type, monkeypatch):
    """ΔBIC charges the class's moment dimension, fixed before any fit, and a
    direction the flat-moment hold froze is charged (ruled on #1576, Q14).

    Positive arm: on this fixture class 62.441's polar angle reaches 0 and the
    hold freezes its azimuth, so the class has two free moment rows and three
    amplitudes.  Charging the free rows moved its ΔBIC by ln N_eff at
    unchanged χ².  Every class here has one site with nothing the powder
    cannot see, so each is charged its ``determinable_amplitudes``, held row
    or not, and ``n_moment_parameters`` is that charge.
    """
    import rietx.report.layer2 as layer2

    ref, data, _truth = a_type
    calls = []
    real = layer2.delta_bic

    def dbic(chi2_r, chi2_f, n_points, n_added, *, n_effective=None):
        out = real(chi2_r, chi2_f, n_points, n_added, n_effective=n_effective)
        calls.append((out, n_added))
        return out

    monkeypatch.setattr(layer2, "delta_bic", dbic)
    solved = rx.solve_magnetic(ref, data, sites=["Mn1"], ion="Mn3+")
    charged = dict(calls)
    refined = [t for t in solved.trials if t.status == "refined"]
    held = [t for t in refined if any(".moment." in p for p in t.held)]
    assert held, "the positive arm no longer holds a moment row: no class tests it"
    for t in refined:
        assert t.determinable_amplitudes == t.free_amplitudes
        assert t.n_moment_parameters == t.determinable_amplitudes
        assert charged[t.delta_bic] == t.n_moment_parameters
    for t in held:
        free = sum(1 for p in t._result.parameters
                   if ".moment.dof" in p.path and p.vary)
        assert free < t.n_moment_parameters, (t.bns_number, free)


@pytest.mark.slow
@pytest.mark.xdist_group("magnetic-solve-a-type")
def test_a_class_whose_every_modulus_is_at_its_floor_says_its_dbic_is_not_regular(
        a_type_solution):
    """Where a class's moduli sit at the floor the model is singular, BIC's
    regular asymptotics do not hold, and the ranking of such a class carries
    that caveat (ruled on #1576, Q14).  Positive arm: class 62.446 ends inside
    the floor on this fixture; the other three are far from it."""
    from rietx.schemas.structure import MOMENT_FLOOR_MU_B

    solved = a_type_solution
    floored = {t.class_index for t in solved.trials if t.status == "refined"
               and t.moments
               and all(abs(m.magnitude) <= MOMENT_FLOOR_MU_B for m in t.moments)}
    assert floored, "no class ends at the floor: the positive arm is gone"
    said = {i for i in {t.class_index for t in solved.trials} for c in solved.caveats
            if c.startswith(f"class {i}: every moment modulus sits at its floor")}
    assert said == floored, (said, floored, solved.caveats)
    assert not any(t.class_index in floored for t in solved.trials
                   if t in _magnetic_module._eligible_trials(solved.trials))


def _trirutile(moment=None, magnetic=None) -> Phase:
    """One cation on 4e of P4₂/mnm, the Cr₂WO₆ site; round numbers typed here."""
    return Phase(
        name="trirutile", space_group="P 42/m n m", cell=_cell(4.58, 4.58, 8.85),
        atoms=[_atom("Cr1", "Cr", (0.0, 0.0, 0.3315), moment=moment)],
        magnetic_symmetry=magnetic)


#: A flat pattern to d = 1.32 Å at ``LAMBDA_CW``: the free-row rank reads
#: reflections only, never counts, so no intensity is needed.
FLAT = rx.PatternData(two_theta=GRID.tolist(), intensity=[1.0] * len(GRID))


def _plan(*globs):
    stages = [rx.Stage("scale", ["phases.*.scale"])]
    if globs:
        stages.append(rx.Stage("moment", ["phases.*.scale", *globs]))
    return rx.RefinementPlan(stages=stages)


PACKAGE_MOMENTS = "phases.*.atoms.*.moment.dof*"


def _per_site_sum(sets, candidate) -> int:
    """Each site's ``determinable_amplitudes`` added up, the count the ΔBIC
    charged before it charged the joint rank: the family whose operator list
    is the class's, on every named site."""
    ops, cent = candidate.group.xyz_strings()
    key = (frozenset(ops), frozenset(cent))
    total = 0
    for _label, cs in sets:
        for i, other in enumerate(cs):
            o_ops, o_cent = other.group.xyz_strings()
            if (frozenset(o_ops), frozenset(o_cent)) == key:
                total += int(cs.determinable[i]) if cs.determinable else 0
                break
    return total


def _child(parent, candidate, labels, ions):
    """The trial's statement and Refinement as ``solve_magnetic`` states them
    (``_supercell``, then ``anti_translation_ties`` in the tie register)."""
    from rietx.crystallography.magnetic.supercell import anti_translation_ties

    statement, _route = _magnetic_module._supercell(
        parent, candidate, species=list(labels), ions=ions, magnitude=2.0,
        nuclear_group="parent")
    structure = rx.Structure(phases=[statement.phase])
    ref = rx.Refinement(structure, neutron())
    ties = anti_translation_ties(structure.phases[0], 0)
    for target, source, scale, offset in ties:
        ref.tie(target, source, scale=scale, offset=offset)
    return structure, ref, ties


@pytest.mark.parametrize("parent, site, k, bns, ion, k_charged", [
    (tetragonal, (0.0, 0.0, 0.0), (0, 0, "1/2"), "124.360", "Mn3+", 1),
    (_trirutile, (0.0, 0.0, 0.3315), (0, "1/2", "1/2"), "2.7", "Cr3+", 4),
], ids=["P4/mmm-124.360", "P4_2/mnm-2.7"])
def test_a_tied_moment_whose_source_a_stage_frees_is_not_caller_fixed(
        parent, site, k, bns, ion, k_charged):
    """At k ≠ 0 a trial ties each anti-translated moment to its source
    (``anti_translation_ties``) in the Refinement's own tie register.  A plan
    that frees exactly the model's free moment rows, the sources, states the
    model the package plan states, so it is charged the same and lists no row
    as caller-fixed.  The never-freed rows were read off a fresh
    ``ParameterTable``, which does not see that register, so every tied row
    read as never freed and the charge fell to 0 (d25 census, T1).

    The charge is the joint rank of the free rows, stated before the run: 1
    on 124.360, and 4 on the Cr₂WO₆ site's 2.7, whose six rows the shell
    intensities are exactly invariant along two of (ruled on #2273).
    Positive arm: a plan that frees no moment lists every source row, and no
    tied one, and is charged 0.
    """
    label = parent().atoms[0].label
    sets = [(label, analyse(candidates(parent().space_group, site, k).verified_only(),
                            d_min=_magnetic_module.SOLVE_D_MIN))]
    candidate = next(c for c in sets[0][1].candidates if c.bns_number == bns)
    structure, ref, ties = _child(parent(), candidate, [label], {label: ion})
    assert ties, "no anti-translation tie: the case no longer reaches the register"
    rows = [e for e in ref.parameters()
            if ".moment.dof" in e.path and not e.locked]
    sources = sorted(e.path for e in rows if e.tie is None)
    tied = {e.path for e in rows if e.tie is not None}
    assert sources and tied, (sources, tied)

    def count(plan):
        c = _magnetic_module._free_row_rank(structure, neutron(), FLAT, ref, plan)
        return c.k, c.caller_fixed

    assert count(_plan(PACKAGE_MOMENTS)) == (k_charged, ())
    assert count(_plan(*sources)) == (k_charged, ())
    k_none, fixed = count(_plan())
    assert sorted(fixed) == sources, (fixed, sources)
    assert not set(fixed) & tied
    assert k_none == 0


#: The smallest census family whose joint rank exceeds the per-site sum: P b a m
#: 12.64 at k = (½ ½ ½), two sites, 4h (..m) and 4f (..2).  Cell, coordinates
#: and ions typed here, generic, not a published structure.
PBAM_SITES = (("M0", "Mn", (0.137, 0.389, 0.5), "Mn3+"),
              ("M1", "Fe", (0.0, 0.5, 0.263), "Fe3+"))


def _pbam() -> Phase:
    return Phase(name="pbam", space_group="P b a m", cell=_cell(5.53, 7.31, 3.87),
                 atoms=[_atom(label, sp, xyz) for label, sp, xyz, _i in PBAM_SITES])


def test_the_dbic_charges_the_joint_rank_where_the_sites_overlap():
    """ΔBIC's k is the rank of the rows a trial leaves free, taken jointly over
    its sites (ruled on #2273): two sites' amplitudes that the pattern can tell
    apart only together are charged together.  Each site's own
    ``determinable_amplitudes`` added up misses that: on P b a m 12.64 at
    k = (½ ½ ½) the sum is one short on all four irreps, S2 (a,b) 3 against 2.
    The counts were stated before the build, from an independent instrument
    (each site's own form factor, d ≥ ``SOLVE_D_MIN``).
    """
    k = ("1/2", "1/2", "1/2")
    sets = [(label, analyse(candidates("P b a m", xyz, k).verified_only(),
                            d_min=_magnetic_module.SOLVE_D_MIN))
            for label, _sp, xyz, _i in PBAM_SITES]
    ions = {label: ion for label, _sp, _xyz, ion in PBAM_SITES}
    stated = {"S1": (5, 4), "S2": (3, 2), "S5": (5, 4), "S6": (7, 6)}
    found = {}
    for _members, rep, _site in _magnetic_module._merge_classes(sets):
        if rep.bns_number != "12.64":
            continue
        structure, ref, _ties = _child(_pbam(), rep, ions, ions)
        count = _magnetic_module._free_row_rank(
            structure, neutron(), FLAT, ref, _plan(PACKAGE_MOMENTS))
        found[rep.irrep_label] = (count.k, _per_site_sum(sets, rep))
        assert count.caller_fixed == ()
        assert not _magnetic_module._rank_is_marginal(count), count
    assert found == stated


def test_a_class_on_two_sites_is_charged_its_joint_rank_six():
    """The two-site P n m a fixture at k = 0: every class states three
    amplitudes on each site and the pattern determines all six, so the joint
    rank is 6, 62.446 included, stated before the run (ruled on #2273)."""
    magnetic = [(0, "Mn1", "Mn3+"), (1, "Mn2", "Mn3+")]
    sets = [(label, analyse(candidates("P n m a", xyz, (0, 0, 0)).verified_only(),
                            d_min=_magnetic_module.SOLVE_D_MIN))
            for label, xyz in (("Mn1", (0.0, 0.0, 0.5)), ("Mn2", (0.0, 0.0, 0.0)))]
    charged = {}
    for _members, rep, _site in _magnetic_module._merge_classes(sets):
        child = _magnetic_module._state_k0(two_site(), rep, magnetic, 2.0, {})
        structure = rx.Structure(phases=[child])
        ref = rx.Refinement(structure, neutron())
        charged[rep.bns_number] = _magnetic_module._free_row_rank(
            structure, neutron(), FLAT, ref, _plan(PACKAGE_MOMENTS)).k
    assert charged == {"62.448": 6, "62.447": 6, "62.446": 6, "62.441": 6}


def test_a_moment_tied_to_a_variable_is_charged_only_when_the_plan_frees_it():
    """One answer to "can this row move?" (``ParameterTable.moving_paths``,
    ruled on #2273): a moment row tied to a variable moves when the plan frees
    the variable, and only then.  A tied row used to be charged whatever the
    plan freed.  Positive arm: the same model with the variable freed is
    charged its one row.
    """
    sets = [("Mn1", analyse(candidates("P 4/m m m", (0.0, 0.0, 0.0),
                                       (0, 0, 0)).verified_only(),
                            d_min=_magnetic_module.SOLVE_D_MIN))]
    rep = next(c for c in sets[0][1].candidates if c.bns_number == "123.345")
    child = _magnetic_module._state_k0(tetragonal(), rep, [(0, "Mn1", "Mn3+")],
                                       2.0, {})
    structure = rx.Structure(phases=[child])
    ref = rx.Refinement(structure, neutron())
    (row,) = [e.path for e in ref.parameters() if ".moment.dof" in e.path]
    ref.add_variable("m", 2.0)
    ref.tie(row, "vars.m")

    def count(*globs):
        return _magnetic_module._free_row_rank(
            structure, neutron(), FLAT, ref, _plan(*globs))

    assert count("vars.m").k == 1
    assert count().k == 0
    assert count().caller_fixed == ()      # a tied row is not a row of the model
    # the same tie written as a formula is outside C, and is charged the same
    ref.untie(row)
    ref.tie(row, expression="2 * m")
    assert count("vars.m").k == 1
    assert count().k == 0
    # no finite slope at the stated value: counted as a zero moment is, no raise
    ref.untie(row)
    ref.set_values({"vars.m": 0.0})
    ref.tie(row, expression="sqrt(m)")
    assert count("vars.m").k == 0


def test_a_counted_singular_value_near_the_floor_is_said():
    """Where a counted singular value sits within ``SOLVE_RANK_MARGIN_DECADES``
    of ``AMPLITUDE_RANK_FLOOR`` the larger count is charged and the caveats
    say so (ruled on #2273); outside that band they do not."""
    from rietx.crystallography.magnetic.isotropy import AMPLITUDE_RANK_FLOOR

    def count(smallest):
        return _magnetic_module._MomentCount(3, (), smallest)

    top = AMPLITUDE_RANK_FLOOR * 10.0 ** _magnetic_module.SOLVE_RANK_MARGIN_DECADES
    assert _magnetic_module._rank_is_marginal(count(2.0 * AMPLITUDE_RANK_FLOOR))
    assert _magnetic_module._rank_is_marginal(count(top))
    assert not _magnetic_module._rank_is_marginal(count(2.0 * top))
    assert not _magnetic_module._rank_is_marginal(count(None))


def test_the_solve_table_prints_the_charged_k():
    """The ``k`` column is :attr:`MagneticTrial.n_moment_parameters`, the count
    the ΔBIC charges, beside the per-site ``free`` and ``det``; ``-`` on a
    refused class."""
    from dataclasses import replace

    refined = replace(_trial(0, delta_bic=900.0, r_mag=0.1, free=1),
                      n_moment_parameters=7)
    refused = MagneticTrial(
        class_index=1, representative="S1(a)", members=("2.2 S1(a)",),
        site="Mn1", irrep="S1", direction="(a)", bns_number="2.2",
        uni_number=None, msg_type=1, free_amplitudes=2,
        determinable_amplitudes=None, status="refused", refusal="no orbit")
    s = MagneticSolution(
        verdict="solved", reason="r", criterion="c", phase="p",
        space_group="P 1", k=("0", "0", "0"), k_route="given", k_reason="r",
        k_candidates=(), sites=("Mn1",), n_residual_peaks=0,
        n_on_nuclear_lines=0, n_on_forbidden_lattice_points=0,
        n_unexplained=0, trials=(refined, refused), tied=(0,),
        tie_width=SOLVE_TIE_DELTA_BIC, d_min=1.0, nuclear_rwp=0.2,
        nuclear_gof=1.0, nuclear_r_magnetic=0.5, n_magnetic_channels=10)
    lines = str(s).splitlines()
    head = next(i for i, line in enumerate(lines) if line.startswith("class"))
    cells = [line.split() for line in lines[head:head + 3]]
    at = cells[0].index("k")
    assert cells[0][at - 2:at + 2] == ["free", "det", "k", "Rwp"]
    assert cells[1][at] == "7" and cells[2][at] == "-", lines[head:head + 3]


@pytest.mark.slow
@pytest.mark.xdist_group("magnetic-solve-a-type")
def test_a_widened_tie_of_equally_free_classes_is_an_abstention(a_type, a_type_solution):
    """With ΔBIC widened out nothing ranks: the magnetic-only R since WP-2002,
    B12, and the moment-parameter count since 2026-10-20.  Classes with the
    same count are a genuine abstention naming every one of them."""
    ref, data, _truth = a_type
    solved = a_type_solution
    spread = solved.trials[0].delta_bic - solved.trials[-1].delta_bic
    equal = [t for t in solved.trials
             if t.n_moment_parameters == solved.trials[0].n_moment_parameters]
    assert len(equal) >= 2, "the fixture no longer has two equally free classes"

    widened = rx.solve_magnetic(
        ref, data, sites=["Mn1"], ion="Mn3+",
        tie_width=spread * 1.5,
        # only the classes with the same free moment count
        top_k=1)
    assert widened.verdict == "abstained"
    assert len(widened.tied) >= 2
    for index in widened.tied:
        assert f"class {index}" in widened.reason
    assert "does not choose between them" in widened.reason


# ============================================================ the g/ion plumbing
#
# solve_magnetic's own candidate builder used to construct every trial Phase
# with no g and no ion-inference at all, so a 4f/5f site abstained on every
# candidate class regardless of what structure_from_cif's own g/ion defaults
# would have done for it (WP-1327; found on a MAGNDATA sweep, where most
# 4f/5f entries abstained this way).  These tests are the positive arm (the
# direct ion-in-species shape the sweep measured; a bare element is refused
# until its ion is stated, the 2026-12-20 ruling, as the CIF reader refuses
# it) and the negative controls: a caller-stated ion
# still needs an explicit g (issue #257 A5, carried over unchanged), a
# caller-stated g always wins, and a 3d ion's behaviour never moves.

def perovskite_re(species="Dy3+", moment=None, magnetic=None) -> Phase:
    """A rare-earth analogue of :func:`perovskite`: same cell and site, the
    transition-metal species swapped for a lanthanide — a synthetic
    substitution, not a claim about a real Dy compound, exactly as the
    lande-g-default and magnetic-ion-default fixtures swap LaMnO3's Mn for a
    bare Dy."""
    return Phase(
        name="perovskite_re", space_group="P n m a", cell=_cell(5.74, 7.70, 5.54),
        atoms=[_atom("A1", "La", (0.05, 0.25, 0.99)),
               _atom("RE1", species, MN_SITE, moment=moment),
               _atom("O1", "O", (0.48, 0.25, 0.07)),
               _atom("O2", "O", (0.31, 0.04, 0.72))],
        magnetic_symmetry=magnetic)


def stated_re(nuclear_species, moment_ion, candidate, moment, g) -> Phase:
    """``perovskite_re`` stated with a magnetic moment, for simulation only.

    ``nuclear_species`` is the *nuclear* ``Atom.species`` solve_magnetic will
    see on the fitted structure (charged, ``"Dy3+"``, or bare, ``"Dy"``, per
    the two shapes the sweep found); ``moment_ion``/``g`` are the real magnetic
    form-factor key and Landé g the simulated pattern is generated from —
    always the resolved ion, since a bare nuclear species is a nuclear-only
    fact and the moment needs a real ⟨j0⟩/⟨j2⟩ row regardless of it.
    """
    ops, cent = candidate.group.xyz_strings()
    return perovskite_re(
        species=nuclear_species,
        moment=Moment.from_values(moment, moment_ion, g=g),
        magnetic=MagneticSymmetry(operations=list(ops), centerings=list(cent)))


DY_G = assumed_lande_g("Dy3+")  # Hund's rule, 4f9 6H15/2: g_J = 4/3


@pytest.fixture(scope="module")
def dy_charged_type():
    """A 4f site whose nuclear species already states its charge (``"Dy3+"``)
    — the shape most of the sweep's g-abstentions took: the
    ion is stated, and only a Landé g is missing."""
    instrument = neutron()
    truth = candidate_named("P n m a", MN_SITE, (0, 0, 0), A_TYPE_BNS)
    data = simulate(
        stated_re("Dy3+", "Dy3+", truth, (3.5, 0.0, 0.0), DY_G), instrument)
    return nuclear_fit(perovskite_re(species="Dy3+"), data, instrument), data, truth


@pytest.mark.slow
@pytest.mark.xdist_group("magnetic-solve-dy-charged")
def test_a_charged_rare_earth_species_defaults_g_and_recovers_the_moment(
        dy_charged_type):
    """The sweep's majority shape: the nuclear species already names the ion
    and only the Landé g is missing — and it was not the caller who named
    that ion, so the g default fires (issue #257 A5's exemption does not
    apply to an ion nobody but the structure itself stated)."""
    ref, data, truth = dy_charged_type
    solution = rx.solve_magnetic(ref, data)

    assert solution.verdict == "solved", solution.reason
    assert solution.best.bns_number == truth.bns_number
    assert solution.best.moments[0].ion == "Dy3+"
    assert solution.best.moments[0].magnitude == pytest.approx(3.5, abs=0.4)
    # review of #592, item 7: the species already carries its charge, so the
    # "neutral-atom form factor was used" caveat is false of this run
    assert not any("neutral-atom" in c for c in solution.caveats), solution.caveats
    codes = {d.code for d in solution.diagnostics}
    assert "LANDE_G_ASSUMED" in codes
    lande = next(d for d in solution.diagnostics if d.code == "LANDE_G_ASSUMED")
    assert lande.value == pytest.approx(DY_G)
    assert "Dy1" not in lande.message  # the label is RE1, not a stale copy


def test_a_bare_species_that_could_carry_a_moment_is_refused_until_its_ion_is_stated():
    """A bare ``Dy`` (or ``Mn``) species states no oxidation state, and the
    moment depends on it, so the site pick refuses before any candidate is
    built, naming every such site with the ions to choose from (the 2026-12-20
    ruling, reversing #1806's reading as the census's Dy3+).  Stating the ion
    selects it, and a bare species of an element with no form-factor row
    (La, O) is not a magnetic site and stays silent."""
    from rietx.strategy.magnetic import _magnetic_sites

    phase = perovskite_re(species="Dy")
    with pytest.raises(ValueError) as err:
        _magnetic_sites(phase, None, None, None)
    text = str(err.value)
    for part in ("'RE1' (Dy) have a bare element as species", "'Dy3+'",
                 "ion={label: ion}", "sites=[...]"):
        assert part in text, (part, text)
    assert "'A1'" not in text and "'O1'" not in text
    # Yue's follow-up 2 on #2434: the two halves of the message did not each say it
    assert text.count("no oxidation state") == 1, text
    with pytest.raises(ValueError, match="'RE1' \\(Dy\\) have a bare element as species"):
        _magnetic_sites(phase, ["RE1"], None, None)
    with pytest.raises(ValueError, match="ion='Dy' for 'RE1'.*'Dy' states no oxidation state"):
        _magnetic_sites(phase, ["RE1"], None, "Dy")
    chosen, g_map, g_assumed = _magnetic_sites(phase, None, None, {"RE1": "Dy3+"}, DY_G)
    assert chosen == [(1, "RE1", "Dy3+")] and g_map == {"RE1": DY_G} and g_assumed == {}
    # a species that states its ion is used, and only then is a g assumed
    chosen, g_map, g_assumed = _magnetic_sites(perovskite_re(species="Dy3+"), None, None, None)
    assert chosen == [(1, "RE1", "Dy3+")] and g_assumed == {"RE1": DY_G}


def test_a_bare_spectator_with_no_ion_that_carries_a_moment_is_not_refused():
    """YMnO3's bare Y: the table carries Y as the neutral atom alone (Y3+ is d0),
    so the site is no magnetic one and stating the Mn ion is enough, as before
    the 2026-12-20 ruling.  Naming the Y site still asks for its ion."""
    from rietx.strategy.magnetic import _magnetic_sites

    phase = Phase(name="p", space_group="P 1", cell=_cell(4.9, 5.1, 5.3), atoms=[
        _atom("Y1", "Y", (0.0, 0.0, 0.0)), _atom("Mn1", "Mn", (0.5, 0.5, 0.5)),
        _atom("O1", "O", (0.3, 0.3, 0.0))])
    chosen, _, _ = _magnetic_sites(phase, None, None, {"Mn1": "Mn3+"})
    assert chosen == [(1, "Mn1", "Mn3+")]
    with pytest.raises(ValueError) as err:
        _magnetic_sites(phase, None, None, None)
    assert "'Mn1' (Mn)" in str(err.value) and "'Y1'" not in str(err.value)
    with pytest.raises(ValueError, match="'Y1' \\(Y\\) have a bare element as species.*'Y0'"):
        _magnetic_sites(phase, ["Y1"], None, None)


def test_a_stated_5d_ion_is_a_magnetic_site_and_a_bare_one_is_refused():
    """With no ``sites=`` a species that states an ion of the table is a magnetic site, so the 5d rows (#1824) bring
    Ir4+ in beside Mn3+ as a 4d ion already came in; a bare Ir there is refused as every bare label is. Naming the
    3d site leaves the 5d one out."""
    from rietx.strategy.magnetic import _magnetic_sites

    def phase(b_site):
        return Phase(name="p", space_group="P 1", cell=_cell(7.0, 7.0, 7.0), atoms=[
            _atom("Mn1", "Mn3+", (0.0, 0.0, 0.0)), _atom("B1", b_site, (0.5, 0.5, 0.5))])
    for ion in ("Ir4+", "Ru4+"):
        assert [c[1:] for c in _magnetic_sites(phase(ion), None, None, None)[0]] == [("Mn1", "Mn3+"), ("B1", ion)]
        assert [c[1:] for c in _magnetic_sites(phase(ion), ["Mn1"], None, None)[0]] == [("Mn1", "Mn3+")]
    with pytest.raises(ValueError, match="'B1' \\(Ir\\) have a bare element as species.*'Ir4\\+'"):
        _magnetic_sites(phase("Ir"), None, None, None)


def test_a_named_site_with_no_row_is_offered_the_ions_of_its_own_element_only():
    """The refusal of a named site whose species is no form-factor key lists the table's ions of that element. It
    matched on the symbol's first letters, so once the 5d rows were in (#1824) an oxygen site was offered the Os ions
    and an iodine one the Ir ions. O and I have no row; W6+ has none either, but W has others."""
    from rietx.strategy.magnetic import _magnetic_sites

    def refusal(species):
        phase = Phase(name="p", space_group="P 1", cell=_cell(7.0, 7.0, 7.0), atoms=[_atom("X1", species, (0.0, 0.0, 0.0))])
        with pytest.raises(ValueError, match="'X1' was named as a magnetic site") as err:
            _magnetic_sites(phase, ["X1"], None, None)
        return str(err.value)
    for species in ("O2-", "O", "I1-", "F1-", "P5+"):
        assert "the table has nothing for this element" in refusal(species), species
    assert "the table has ['W0', 'W1+', 'W2+', 'W3+', 'W4+', 'W5+']" in refusal("W6+")


@pytest.mark.parametrize("ion, g, said", [
    ("Ir1+", None, ["MAGNETIC_CONFIGURATION_ASSUMED", "MAGNETIC_G_NOT_STATED"]),
    ("Ir4+", None, ["MAGNETIC_G_NOT_STATED"]),
    ("Ir4+", 2.0, [])])
def test_a_solve_says_once_per_site_what_a_5d_ion_leaves_open(ion, g, said):
    """The ruling on #1824 has the caller warned, so a solve on ``Ir1+`` carries ``MAGNETIC_CONFIGURATION_ASSUMED``
    beside ``LANDE_G_ASSUMED``: once per site, not once per trial, and in a fit's own words. ``Ir4+`` has one printed
    configuration and does not. A 5d site with no g carries ``MAGNETIC_G_NOT_STATED`` the same way, and ``g=`` ends
    it, 2 included."""
    from rietx.refine import _configuration_assumed_row, _g_not_stated_row

    instrument = neutron()
    phase = perovskite_re(species=ion)
    data = simulate(phase, instrument)
    solution = rx.solve_magnetic(nuclear_fit(phase, data, instrument), data, sites=["RE1"], k=(0, 0, 0), g=g)
    assert len(solution.trials) > 1
    rows = [d for d in solution.diagnostics if d.code in ("MAGNETIC_CONFIGURATION_ASSUMED", "MAGNETIC_G_NOT_STATED")]
    j = next(j for j, a in enumerate(phase.atoms) if a.label == "RE1")
    site = f"phases.0.atoms.{j}.moment"
    assert [d.code for d in rows] == said
    assert rows == [row for row in (_configuration_assumed_row("RE1", ion, f"{site}.ion"),
                                    _g_not_stated_row("RE1", ion, g, f"{site}.g")) if row is not None]


def test_the_g_a_5d_warning_asks_for_leaves_the_other_sites_theirs():
    """The call the warning suggests names its site. One float is every site's g, so ``g=2.0`` for an Ir⁴⁺ site would
    also put 2 on the Nd³⁺ beside it, whose free-ion g is 0.727, and end the row that says so."""
    from rietx.refine import _g_not_stated_row
    from rietx.strategy.magnetic import _magnetic_sites

    phase = Phase(name="p", space_group="P 1", cell=_cell(7.0, 7.0, 7.0), atoms=[
        _atom("Nd1", "Nd3+", (0.0, 0.0, 0.0)), _atom("Ir1", "Ir4+", (0.5, 0.5, 0.5))])
    assert "`g={'Ir1': …}` in `solve_magnetic`" in _g_not_stated_row("Ir1", "Ir4+", None, "w").suggestion
    _, g_map, assumed = _magnetic_sites(phase, None, None, None, {"Ir1": 2.0})
    assert g_map == {"Nd1": pytest.approx(8 / 11), "Ir1": 2.0} and set(assumed) == {"Nd1"}
    _, g_map, assumed = _magnetic_sites(phase, None, None, None, 2.0)
    assert g_map == {"Nd1": 2.0, "Ir1": 2.0} and not assumed


def test_one_ion_with_no_site_named_is_refused_as_that():
    """``ion="Dy3+"`` is read for the sites the caller names.  With none named the
    refusal says so; it said the site \"was not given one\", and before the
    2026-12-20 ruling the string was ignored and the census ion used.  With the
    site named, as the refusal asks, it is read."""
    from rietx.strategy.magnetic import _magnetic_sites

    phase = perovskite_re(species="Dy")
    with pytest.raises(ValueError) as err:
        _magnetic_sites(phase, None, None, "Dy3+", DY_G)
    text = str(err.value)
    for part in ("ion='Dy3+' was not read", "'RE1' (Dy)", "'Dy3+' (97%)", "sites=[...]",
                 "ion={label: ion}"):
        assert part in text, (part, text)
    assert "g={label: g}" not in text  # it was passed
    with pytest.raises(ValueError, match="needs its Landé g: g={label: g}"):
        _magnetic_sites(phase, None, None, None)
    chosen, _, _ = _magnetic_sites(phase, ["RE1"], None, "Dy3+", DY_G)
    assert chosen == [(1, "RE1", "Dy3+")]


def _two_ions(*species) -> Phase:
    """One general site per species, labelled by element and position in the list."""
    where = [(0.0, 0.0, 0.0), (0.5, 0.5, 0.5), (0.3, 0.3, 0.0)]
    return Phase(name="p", space_group="P 1", cell=_cell(4.9, 5.1, 5.3), atoms=[
        _atom(f"{sp.rstrip('0123456789+')}{i + 1}", sp, where[i])
        for i, sp in enumerate(species)])


def test_one_ion_that_a_species_contradicts_is_refused_and_not_dropped():
    """``ion="Mn3+"`` with no site named, on a site whose species states Mn2+:
    the string was dropped in silence and the moment came from the Mn2+ form
    factor.  The caller and the structure disagree, so the call refuses, naming
    the site and both ions, and each fix it names selects what it says."""
    from rietx.strategy.magnetic import _magnetic_sites

    phase = _two_ions("Mn2+", "O")
    with pytest.raises(ValueError) as err:
        _magnetic_sites(phase, None, None, "Mn3+")
    text = str(err.value)
    for part in ("ion='Mn3+' names no site", "'Mn1' ('Mn2+')", "ion={'Mn1': 'Mn3+'}",
                 "sites=['Mn1']"):
        assert part in text, (part, text)
    assert "g={label: g}" not in text  # a 3d ion needs none
    want = [(0, "Mn1", "Mn3+")]
    assert _magnetic_sites(phase, None, None, {"Mn1": "Mn3+"})[0] == want
    assert _magnetic_sites(phase, ["Mn1"], None, "Mn3+")[0] == want
    # where the caller and the species agree nothing changes, a defaulted g included
    assert _magnetic_sites(phase, None, None, "Mn2+") == _magnetic_sites(phase, None, None, None)
    dy = _two_ions("Dy3+", "O")
    assert _magnetic_sites(dy, None, None, "Dy3+") == _magnetic_sites(dy, None, None, None)


def test_the_contradicted_ion_is_offered_for_the_sites_of_its_own_element():
    """GdFeO3 with both ions stated: ``ion="Fe3+"`` contradicts the Gd site, and
    the fix is about the Fe one.  Two Fe sites are both offered.  An ion of an
    element the phase does not have is offered for no site."""
    from rietx.strategy.magnetic import _magnetic_sites

    phase = _two_ions("Gd3+", "Fe3+", "O")
    with pytest.raises(ValueError) as err:
        _magnetic_sites(phase, None, None, "Fe3+")
    text = str(err.value)
    for part in ("'Gd1' ('Gd3+')", "ion={'Fe2': 'Fe3+'}", "sites=['Fe2']"):
        assert part in text, (part, text)
    assert _magnetic_sites(phase, None, None, {"Fe2": "Fe3+"})[0] == [
        (0, "Gd1", "Gd3+"), (1, "Fe2", "Fe3+")]
    assert _magnetic_sites(phase, ["Fe2"], None, "Fe3+")[0] == [(1, "Fe2", "Fe3+")]

    with pytest.raises(ValueError) as err:
        _magnetic_sites(_two_ions("Fe2+", "Fe3+", "O"), None, None, "Fe3+")
    text = str(err.value)
    for part in ("'Fe1' ('Fe2+')", "ion={'Fe1': 'Fe3+', 'Fe2': 'Fe3+'}",
                 "sites=['Fe1', 'Fe2']"):
        assert part in text, (part, text)
    assert "'Fe2' ('Fe3+')" not in text  # it agrees

    with pytest.raises(ValueError, match="'Mn1' \\('Mn2\\+'\\).*No site of 'p' is Cr.*ion={label: 'Cr3\\+'}"):
        _magnetic_sites(_two_ions("Mn2+", "O"), None, None, "Cr3+")
    # V5+ carries no moment and has no row, so it is not a site to state V4+ for
    with pytest.raises(ValueError, match="ion={'V1': 'V4\\+'} to state it"):
        _magnetic_sites(_two_ions("V3+", "V5+", "O"), None, None, "V4+")
    # a 4f ion the caller states needs its g, so the fix says so
    with pytest.raises(ValueError, match="'Er3\\+'.*needs its Landé g: g={label: g}"):
        _magnetic_sites(_two_ions("Er2+", "O"), None, None, "Er3+")


def test_one_ion_the_table_cannot_serve_is_refused_before_it_is_compared():
    """A bare or mistyped ``ion=`` beside a species that states its ion: neither
    way of naming the site would accept it, so the refusal is about the ion."""
    from rietx.strategy.magnetic import _magnetic_sites

    phase = _two_ions("Mn2+", "O")
    with pytest.raises(ValueError, match="ion='Mn' for 'Mn1'.*'Mn' states no oxidation state"):
        _magnetic_sites(phase, None, None, "Mn")
    with pytest.raises(ValueError, match="ion='Mn3' for 'Mn1'.*is not a magnetic-ion spelling"):
        _magnetic_sites(phase, None, None, "Mn3")
    # with a bare site beside it, too: "Mn" states no other ion than Mn2+
    beside = _two_ions("Mn2+", "Fe", "O")
    for ion, why in (("Mn", "states no oxidation state"), ("Mn7+", "no magnetic form factor")):
        with pytest.raises(ValueError) as err:
            _magnetic_sites(beside, None, None, ion)
        assert f"ion={ion!r} for 'Mn1': " in str(err.value) and why in str(err.value)
        assert "states another ion" not in str(err.value)
    with pytest.raises(ValueError, match="no magnetic form factor for 'Mn7\\+'"):
        _magnetic_sites(phase, None, None, "Mn7+")


def test_the_contradicted_ion_is_offered_for_its_element_even_with_no_row():
    """``Ti4+`` has no form-factor row, so it is no magnetic site by itself; it is
    still the site ``ion="Ti3+"`` is about, not the Cr one.  ``160Gd`` is Gd."""
    from rietx.strategy.magnetic import _magnetic_sites

    for species, ion, label in ((("Cr3+", "Ti4+", "O"), "Ti3+", "Ti2"),
                                (("Fe3+", "160Gd"), "Gd3+", "Gd2")):
        phase = _two_ions(*species)
        if species[1] == "160Gd":
            phase.atoms[1].label = label
        with pytest.raises(ValueError) as err:
            _magnetic_sites(phase, None, None, ion)
        assert f"ion={ {label: ion} }" in str(err.value), str(err.value)
        assert _magnetic_sites(phase, None, None, {label: ion})[0][1] == (1, label, ion)


def test_the_g_a_restated_rare_earth_needs_is_named_unless_it_was_passed():
    """A stated 4f ion takes no default g, so the fix is incomplete without one:
    asked for with no ``g`` and with a mapping that leaves the site out."""
    from rietx.strategy.magnetic import _magnetic_sites

    phase = _two_ions("Er2+", "Fe3+", "O")
    for g, asked in ((None, True), ({"Fe2": 2.0}, True), ({"Er1": 1.2}, False),
                     ({"Er2+": 1.2}, False), (1.2, False)):
        with pytest.raises(ValueError) as err:
            _magnetic_sites(phase, None, None, "Er3+", g)
        assert ("g={label: g}" in str(err.value)) is asked, (g, str(err.value))


def test_whitespace_around_one_ion_is_no_disagreement():
    from rietx.strategy.magnetic import _magnetic_sites

    phase = _two_ions("Mn3+", "O")
    assert _magnetic_sites(phase, None, None, " Mn3+ ") == _magnetic_sites(
        phase, None, None, None)
    with pytest.raises(ValueError, match="ion={'Mn1': 'Mn2\\+'}"):
        _magnetic_sites(phase, None, None, " Mn2+")


def test_one_ion_no_site_could_read_is_said_to_be_unread():
    """``Tb4+`` has no row, so the phase has no magnetic site and the call is
    refused; the refusal says what became of the ion it was given."""
    from rietx.strategy.magnetic import _magnetic_sites

    with pytest.raises(ValueError, match="no site of this phase.*ion='Tb3\\+' was not read"):
        _magnetic_sites(_two_ions("Tb4+", "O"), None, None, "Tb3+")


def test_a_bare_site_beside_a_contradicted_one_names_both():
    """The refusal of the bare Fe would leave the Mn site's own Mn2+ to be used
    in silence once the caller moved to a mapping, so it names that site too."""
    from rietx.strategy.magnetic import _magnetic_sites

    with pytest.raises(ValueError) as err:
        _magnetic_sites(_two_ions("Mn2+", "Fe", "O"), None, None, "Mn3+")
    text = str(err.value)
    for part in ("'Fe2' (Fe)", "ion='Mn3+' was not read", "'Mn1' ('Mn2+')"):
        assert part in text, (part, text)


@pytest.mark.xdist_group("magnetic-solve-dy-charged")
def test_solve_magnetic_refuses_a_contradicted_ion_before_any_fit(
        dy_charged_type, monkeypatch):
    """The likeliest call, on the verb itself: no reference and no trial is fitted."""
    ref, data, _ = dy_charged_type
    monkeypatch.setattr(rx.Refinement, "fit",
                        lambda *a, **k: pytest.fail("a fit ran before the refusal"))
    with pytest.raises(ValueError, match="names no site.*'RE1' \\('Dy3\\+'\\)"):
        rx.solve_magnetic(ref, data, ion="Dy2+")


@pytest.mark.slow
@pytest.mark.xdist_group("magnetic-solve-dy-charged")
def test_a_caller_stated_ion_still_needs_an_explicit_g_issue_257_a5(dy_charged_type):
    """A caller who names the ion explicitly gets the pre-existing refusal,
    unchanged: the g default is only for an ion this call inferred itself
    (from the site's own species), never for one the
    caller stated — mirroring issue #257 A5's rule for
    ``structure_from_cif``'s ``moment_ions=``.  Every candidate class fails
    to build (the g requirement is a validation error, not a raise from this
    function), so the verdict is a workflow abstention naming why, exactly
    the sweep's own measured shape."""
    ref, data, _truth = dy_charged_type
    solution = rx.solve_magnetic(ref, data, sites=["RE1"], ion="Dy3+")

    assert solution.verdict == "abstained"
    assert "Landé g factor" in solution.reason, solution.reason
    assert all(t.status == "refused" and "4f/5f ion" in (t.refusal or "")
              for t in solution.trials)
    # review of #592, item 8: nothing was fitted, so nothing is reported as if
    # it had been (one start, one minimum, a flat start, zero free parameters,
    # "the powder determines none")
    for t in solution.trials:
        assert (t.determinable_amplitudes, t.n_starts, t.n_minima, t.minima,
                t.start, t.n_moment_parameters, t.n_free_parameters,
                t.fit_status, t.reference_status) == (None,) * 9
    codes = {d.code for d in solution.diagnostics}
    assert "LANDE_G_ASSUMED" not in codes


@pytest.mark.slow
@pytest.mark.xdist_group("magnetic-solve-dy-charged")
def test_a_caller_stated_g_wins_over_the_hunds_rule_default(dy_charged_type):
    """A caller-passed ``g=`` always wins, even when it differs from the
    Hund's-rule default — the same "caller wins" rule ``ion=`` already had."""
    ref, data, _truth = dy_charged_type
    off_g = DY_G + 0.2
    solution = rx.solve_magnetic(ref, data, g=off_g)

    assert solution.verdict == "solved", solution.reason
    codes = {d.code for d in solution.diagnostics}
    assert "LANDE_G_ASSUMED" not in codes  # the caller stated it; not defaulted
    assert solution.best is not None


@pytest.mark.slow
@pytest.mark.xdist_group("magnetic-solve-a-type")
def test_a_3d_ion_never_sees_the_g_default_bit_identical(a_type, a_type_solution):
    """Bit-identity for every non-4f/5f case: the g/ion plumbing above
    added must never fire a diagnostic, or change a result, for the existing
    Mn3+ fixture every other test in this file already exercises."""
    ref, data, _truth = a_type
    solution = a_type_solution
    codes = {d.code for d in solution.diagnostics}
    assert "LANDE_G_ASSUMED" not in codes


@pytest.mark.slow
def test_the_g_default_also_threads_through_the_k_nonzero_supercell_route():
    """The k = 0 route (``_state_k0``) and the k ≠ 0 route
    (``magnetic_supercell``) are two different code paths threading g into
    the candidate's ``Moment`` — this exercises the second one, mirroring
    ``test_a_class_the_powder_cannot_separate_is_refined_once_and_named``'s
    own P4/mmm, k = (0,0,½) fixture with the site's species swapped for a
    charged 4f ion and no g stated."""
    from rietx.crystallography.magnetic.supercell import magnetic_supercell

    instrument = neutron()
    truth = candidates("P 4/m m m", (0.0, 0.0, 0.0), (0, 0, "1/2"))[0]

    def dy_tetragonal(species="Dy", moment=None, magnetic=None) -> Phase:
        return Phase(
            name="tetragonal_re", space_group="P 4/m m m", cell=_cell(4.0, 4.0, 4.2),
            atoms=[_atom("RE1", species, (0.0, 0.0, 0.0), moment=moment),
                   _atom("O1", "O", (0.5, 0.5, 0.5), biso=0.6)],
            magnetic_symmetry=magnetic)

    statement = magnetic_supercell(dy_tetragonal(species="Dy3+"), truth,
                                   magnetic_species=["RE1"], ion={"RE1": "Dy3+"},
                                   g=DY_G, magnitude=3.0)
    data = simulate(statement.phase, instrument)
    ref = nuclear_fit(dy_tetragonal(species="Dy3+"), data, instrument)
    solution = rx.solve_magnetic(ref, data)

    assert solution.k == ("0", "0", "1/2")
    assert solution.verdict == "solved", solution.reason
    codes = {d.code for d in solution.diagnostics}
    assert "LANDE_G_ASSUMED" in codes


# ======================================================== the unnamed parent
#
# solve_magnetic used to refuse outright whenever the nuclear parent's group
# was a bracketed, unnamed label — "no Hermann-Mauguin symbol generates this
# group in its cell" — on the stated grounds that the small representations
# of a k-vector come from tables keyed on the space-group *number*, and an
# operator list has none.  That reasoning does not hold for this engine (M-6,
# WP-1418: every small irrep is built from the little group's own
# operators, projectively, with no tabulated-number lookup anywhere in
# ``crystallography.representation.irreps``/``crystallography.magnetic.isotropy``), so the parent's group is
# now resolved from its operators via the same ``OperatorGroup``
# ``Phase.symmetry_operations`` uses everywhere else, and threaded through
# instead of refusing before either candidate enumeration or the k ≠ 0
# supercell statement is tried.

#: Pnma's own tabulated operator list (gemmi), carried under a bracketed
#: label as if no symbol named it — a synthetic non-standard-setting stand-in
#: (the same shape as the magCIF reader's synthetic Ima2 fixture):
#: the mechanism under test is "an explicit operator list with no resolvable
#: symbol", and this operator list is real Pnma, independently checked back
#: to it by ``resolve_group(...).operations()`` matching gemmi's own table.
def _pnma_operations() -> tuple[str, ...]:
    import gemmi

    return tuple(op.triplet() for op in
                gemmi.find_spacegroup_by_name("P n m a").operations())


UNNAMED_PNMA = unnamed_label("P n m a", "unnamed for a synthetic test")


def perovskite_unnamed(moment=None, magnetic=None) -> Phase:
    """``perovskite()``, restated with its own operators under a bracketed,
    unnamed label — the WP-1328 escape-hatch shape ``structure_from_cif``
    already writes for a real setting mismatch, built synthetically here."""
    return Phase(
        name="perovskite_unnamed", space_group=UNNAMED_PNMA,
        symmetry_operations=list(_pnma_operations()),
        cell=_cell(5.74, 7.70, 5.54),
        atoms=[_atom("A1", "La", (0.05, 0.25, 0.99)),
               _atom("Mn1", "Mn", MN_SITE, moment=moment),
               _atom("O1", "O", (0.48, 0.25, 0.07)),
               _atom("O2", "O", (0.31, 0.04, 0.72))],
        magnetic_symmetry=magnetic)


@pytest.fixture(scope="module")
def a_type_unnamed_parent():
    """``a_type``'s own A-type Pnma structure, with the nuclear parent stated
    as an unnamed operator list instead of the symbol ``"P n m a"``."""
    instrument = neutron()
    parent_group = resolve_group(UNNAMED_PNMA, _pnma_operations())
    truth = candidate_named(parent_group, MN_SITE, (0, 0, 0), A_TYPE_BNS)
    ops, cent = truth.group.xyz_strings()
    truth_phase = perovskite_unnamed(
        moment=Moment.from_values((3.5, 0.0, 0.0), "Mn3+"),
        magnetic=MagneticSymmetry(operations=list(ops), centerings=list(cent)))
    data = simulate(truth_phase, instrument)
    return nuclear_fit(perovskite_unnamed(), data, instrument), data, truth


@pytest.mark.slow
@pytest.mark.xdist_group("magnetic-solve-unnamed")
def test_an_unnamed_bracketed_parent_still_enumerates_and_recovers(
        a_type_unnamed_parent):
    """The positive arm: candidate enumeration, the k = 0 statement and the
    ranking all still work when the parent's group is a bracketed, unnamed
    operator list rather than a symbol gemmi resolves."""
    ref, data, truth = a_type_unnamed_parent
    solution = rx.solve_magnetic(ref, data, sites=["Mn1"], ion="Mn3+")

    assert solution.verdict == "solved", solution.reason
    assert solution.best.bns_number == truth.bns_number
    assert solution.best.moments[0].magnitude == pytest.approx(3.5, abs=0.4)
    assert solution.space_group == UNNAMED_PNMA


@pytest.mark.slow
def test_an_unnamed_parent_also_threads_through_the_k_nonzero_supercell_route():
    """The k ≠ 0 route (``magnetic_supercell``) had its *own* copy of the same
    refusal — this exercises that second call site, mirroring
    ``test_a_class_the_powder_cannot_separate_is_refined_once_and_named``'s
    P4/mmm, k = (0,0,½) fixture with the parent's group stated as an unnamed
    operator list."""
    import gemmi

    from rietx.crystallography.magnetic.supercell import magnetic_supercell

    instrument = neutron()
    ops = tuple(op.triplet() for op in
               gemmi.find_spacegroup_by_name("P 4/m m m").operations())
    label = unnamed_label("P 4/m m m", "unnamed for a synthetic test")
    parent_group = resolve_group(label, ops)
    truth = candidates(parent_group, (0.0, 0.0, 0.0), (0, 0, "1/2"))[0]

    def tetragonal_unnamed(moment=None, magnetic=None) -> Phase:
        return Phase(
            name="tetragonal_unnamed", space_group=label,
            symmetry_operations=list(ops), cell=_cell(4.0, 4.0, 4.2),
            atoms=[_atom("Mn1", "Mn", (0.0, 0.0, 0.0), moment=moment),
                   _atom("O1", "O", (0.5, 0.5, 0.5), biso=0.6)],
            magnetic_symmetry=magnetic)

    statement = magnetic_supercell(tetragonal_unnamed(), truth,
                                   magnetic_species=["Mn1"], ion={"Mn1": "Mn3+"},
                                   magnitude=3.0)
    data = simulate(statement.phase, instrument)
    ref = nuclear_fit(tetragonal_unnamed(), data, instrument)
    solution = rx.solve_magnetic(ref, data, sites=["Mn1"], ion="Mn3+")

    assert solution.k == ("0", "0", "1/2")
    assert solution.verdict == "solved", solution.reason
    assert solution.best.bns_number == truth.bns_number


# =========================================================================
# Issue #390: the two negative-margin sweep entries (the margin); a kernel/
# general-direction candidate's seed (the tilt); the descent audit after
# selection; the group-subgroup lattice among near-ties.
# =========================================================================

def _solution(trials, tied, verdict, why, tie_width=SOLVE_TIE_DELTA_BIC):
    """The minimum ``MagneticSolution`` a ``_rank`` output needs to exercise
    ``.margin``/``__str__`` without running the whole ``solve_magnetic`` chain."""
    return MagneticSolution(
        verdict=verdict, reason=why, criterion="test", phase="p",
        space_group="P 1", k=("0", "0", "0"), k_route="given by the caller",
        k_reason="test", k_candidates=(), sites=("Mn1",),
        n_residual_peaks=0, n_on_nuclear_lines=0,
        n_on_forbidden_lattice_points=0, n_unexplained=0,
        trials=trials, tied=tied, tie_width=tie_width, d_min=1.5,
        nuclear_rwp=None, nuclear_gof=None, nuclear_r_magnetic=None,
        n_magnetic_channels=0)


# ---------------------------------------------------------------- margin --

def test_margin_is_the_true_gap_between_two_eligible_classes():
    winner = _trial(0, delta_bic=200.0, r_mag=0.1, free=2, bns="1.1")
    runner_up = _trial(1, delta_bic=140.0, r_mag=0.2, free=1, bns="1.2")
    ordered, tied, verdict, why = _rank((winner, runner_up), SOLVE_TIE_DELTA_BIC)
    assert _solution(ordered, tied, verdict, why).margin == pytest.approx(60.0)


def test_a_tie_reports_the_dbic_leaders_nuclear_reference():
    """The tie lists the simplest class first, and the reported nuclear numbers
    stay the ΔBIC leader's, as before that order (WP-2002 code review)."""
    from rietx.strategy.magnetic import _reported_reference

    a = _trial(0, delta_bic=120.0, r_mag=0.11, free=3)
    b = _trial(1, delta_bic=119.0, r_mag=0.11, free=1, bns="2.2")
    ordered, tied, verdict, _why = _rank([a, b], SOLVE_TIE_DELTA_BIC)
    assert verdict == "abstained" and ordered[0] is b
    kk = (0, 0, 0)
    refs = {(kk, 0): "leader's", (kk, 1): "simplest's"}
    assert _reported_reference(refs, {}, kk, ordered, tied) == "leader's"


def test_a_tie_has_no_winner_and_so_no_margin():
    """Review of #592, item 4 asked for the margin after a tie-break; since
    2026-10-20 nothing breaks a ΔBIC tie (WP-2002), so a tie has no winner and
    its margin is ``None``.  A winner's margin is against the best *other*
    eligible class, and positive."""
    a = _trial(0, delta_bic=120.0, r_mag=0.40, free=3)
    b = _trial(1, delta_bic=118.0, r_mag=0.11, free=1, bns="2.2")
    ordered, tied, verdict, why = _rank((a, b), SOLVE_TIE_DELTA_BIC)
    solution = _solution(ordered, tied, verdict, why)
    assert verdict == "abstained" and solution.best is None
    assert solution.margin is None
    c = _trial(2, delta_bic=90.0, r_mag=0.5, free=1, bns="3.3")
    ordered, tied, verdict, why = _rank((a, c), SOLVE_TIE_DELTA_BIC)
    assert _solution(ordered, tied, verdict, why).margin == pytest.approx(30.0)


def test_a_nuclear_reference_that_stopped_short_keeps_its_trials_out_of_the_ranking():
    """Review of #592, item 6: a reference short of its minimum has a χ² too
    high, which inflates every ΔBIC measured against it by the same amount and
    can turn "nothing to solve" into "solved".  Such a trial is treated like
    one whose own fit stopped short: not eligible, and an abstention when it
    would have mattered."""
    from dataclasses import replace

    from rietx.strategy.magnetic import _converged, _eligible_trials

    ok = _trial(0, delta_bic=150.0, r_mag=0.1, free=1)
    assert _converged(ok) and _eligible_trials([ok]) == [ok]
    # positive arm: the same trial against a converged reference is a winner
    converged_ref = replace(ok, reference_status="converged")
    assert _rank([converged_ref], SOLVE_TIE_DELTA_BIC)[2] == "solved"

    short = replace(ok, reference_status="max_iter")
    assert not _converged(short) and _eligible_trials([short]) == []
    assert "nuclear reference stopped at 'max_iter'" in short.stopped_short
    _o, tied, verdict, reason = _rank([short], SOLVE_TIE_DELTA_BIC)
    assert verdict == "abstained" and tied == ()
    assert "nuclear reference stopped at 'max_iter'" in reason
    # and it is the printed table's business too, not only the verdict's
    text = str(_solution((short,), (), verdict, reason))
    assert "its nuclear reference stopped at 'max_iter', not 'converged'" in text
    # a short reference cannot *create* evidence: ΔBIC ≤ 0 there stays an
    # answer about the specimen
    null = replace(_trial(0, delta_bic=-12.0, r_mag=0.1, free=1),
                   reference_status="max_iter")
    assert _rank([null], SOLVE_TIE_DELTA_BIC)[2] == "nothing to solve"


def test_the_effective_count_is_n_over_the_solves_own_f_squared():
    """``_solve_inflation`` reads the factor the solve applied off a row, and
    ``_effective_count`` divides the channel count by its square (WP-2002, B12).
    A row without both esds is skipped, and no factor at all charges N."""
    from types import SimpleNamespace

    from rietx.schemas.results import RefinedParameter
    from rietx.strategy.magnetic import _effective_count, _solve_inflation

    rows = [RefinedParameter(path="phases.0.scale", value=1.0),
            RefinedParameter(path="phases.0.cell.a", value=4.0, stderr=0.03,
                             stderr_uncorrected=0.01)]
    result = SimpleNamespace(parameters=rows,
                             statistics=SimpleNamespace(n_points=1800))
    assert _solve_inflation(result) == pytest.approx(3.0)
    assert _effective_count(result) == pytest.approx(200.0)
    bare = SimpleNamespace(parameters=rows[:1],
                           statistics=SimpleNamespace(n_points=1800))
    assert _solve_inflation(bare) is None
    assert _effective_count(bare) == 1800.0


@pytest.mark.xdist_group("magnetic-k-trials-true-k")
def test_every_dbic_of_a_solve_charges_its_restricted_fits_n_over_f_squared(monkeypatch):
    """Each trial's ΔBIC charges N/f², f the nuclear reference's own factor
    (WP-2002, B12).  On this fixture f is 3.73, so the count is 175 of the
    2440 channels, a fourteenth of the N it charged before."""
    import rietx.report.layer2 as layer2
    from rietx.strategy.magnetic import _effective_count
    from tests.test_magnetic_k_trials import true_k_and_data

    ref, data, _truth = true_k_and_data.__wrapped__()
    fits, calls = [], []
    real_fit, real_dbic = _magnetic_module._fit, layer2.delta_bic

    def fit(structure, *args, **kw):
        out = real_fit(structure, *args, **kw)
        fits.append((structure, out[1]))
        return out

    def dbic(chi2_r, chi2_f, n_points, n_added, *, n_effective=None):
        calls.append((n_points, n_effective))
        return real_dbic(chi2_r, chi2_f, n_points, n_added, n_effective=n_effective)

    monkeypatch.setattr(_magnetic_module, "_fit", fit)
    monkeypatch.setattr(layer2, "delta_bic", dbic)
    solution = rx.solve_magnetic(ref, data, sites=["Mn1"], ion="Mn3+",
                                 k=(0, 0, "1/2"))
    assert solution.verdict == "solved", solution.reason
    nuclear = [r for s, r in fits
               if all(a.moment is None for a in s.phases[0].atoms)]
    assert len(nuclear) == 1
    n_eff = _effective_count(nuclear[0])
    n = nuclear[0].statistics.n_points
    assert n_eff < 0.2 * n   # f > 2.2; measured 3.73
    refined = [t for t in solution.trials if t.status == "refined"]
    assert refined and len(calls) == len(refined)
    for n_points, charged in calls:
        assert n_points == n and charged == n_eff
    assert any(f"ΔBIC charges {n_eff:.0f} observations, not the {n} " in c
               for c in solution.caveats), solution.caveats


@pytest.mark.xdist_group("magnetic-k-trials-true-k")
def test_the_nuclear_reference_closes_at_the_number_the_trials_settle_to(monkeypatch):
    """#1854 round 5: a caller's plan whose stages free a magnetic width leaves
    ``closing_window_tol`` at ``"auto"``, which a trial's table settles to
    ``CLOSING_WINDOW_TOL``.  The bare nuclear reference has no width row, so
    left ``"auto"`` it settled to ``None`` and ΔBIC compared a χ² without the
    closing stage with one measured with it.  The reference is fitted at the
    trials' number; a plan that frees no width gives both ``None``."""
    from rietx.schemas.plan import CLOSING_WINDOW_TOL
    from rietx.strategy.magnetic import _reference_closing
    from tests.test_magnetic_k_trials import true_k_and_data

    ref, data, _truth = true_k_and_data.__wrapped__()
    base = [rx.Stage("moment", ["phases.*.scale", "phases.*.atoms.*.moment.*"])]
    with_width = rx.RefinementPlan(stages=[
        *base, rx.Stage("width", ["phases.*.magnetic_lor_size"])])
    assert with_width.closing_window_tol == "auto"
    seen = []
    real_fit = _magnetic_module._fit

    def fit(structure, instrument, data_, plan, *args, **kw):
        seen.append((all(a.moment is None for a in structure.phases[0].atoms),
                     plan.closing_window_tol))
        return real_fit(structure, instrument, data_, plan, *args, **kw)

    monkeypatch.setattr(_magnetic_module, "_fit", fit)
    solution = rx.solve_magnetic(ref, data, sites=["Mn1"], ion="Mn3+",
                                 k=(0, 0, "1/2"), plan=with_width)
    refs = [tol for nuclear, tol in seen if nuclear]
    assert len(refs) == 1 and refs[0] == CLOSING_WINDOW_TOL, (refs, solution.reason)
    # the negative arm: no width freed, so the trials and the reference both settle to None
    no_width = rx.RefinementPlan(stages=base)
    child = ref.structure
    assert _reference_closing(no_width, no_width, child, ref.instrument
                              ).closing_window_tol is None
    # a value the caller set is never overridden
    off = rx.RefinementPlan(stages=base, closing_window_tol=None)
    assert _reference_closing(off, with_width, child, ref.instrument
                              ).closing_window_tol is None


def test_the_reported_nuclear_numbers_are_the_leading_trials_reference():
    """Review of #592, item 5: ``next(iter(references.values()))`` was the
    first child cell built, which is the losing k's when the second k wins."""
    from rietx.strategy.magnetic import _reported_reference

    ref_k1 = (100.0, 5, 0.31, 2.0, 0.9, "converged")
    ref_k2 = (80.0, 6, 0.22, 1.4, 0.5, "converged")
    references = {"cell-k1": ref_k1, "cell-k2": ref_k2}
    reference_of = {((0, 0), 0): ref_k1, ((1, 1), 0): ref_k2,
                    ((1, 1), 1): ref_k2}
    winner = _trial(1, delta_bic=40.0, r_mag=0.1, free=1)
    assert _reported_reference(reference_of, references, (1, 1), [winner]) is ref_k2
    assert _reported_reference(reference_of, references, (0, 0),
                               [_trial(0, delta_bic=3.0, r_mag=0.1, free=1)]) is ref_k1
    # no trial (nothing ranked): any reference built at the winning k
    assert _reported_reference(reference_of, references, (1, 1), []) is ref_k2
    # a refused leader has no entry of its own; its k's reference stands in
    assert _reported_reference(reference_of, references, (1, 1),
                               [_trial(7, delta_bic=1.0, r_mag=0.1, free=1)]) is ref_k2
    assert _reported_reference({}, {}, (0, 0), []) is None


def test_no_internal_fit_records_itself_as_a_run(monkeypatch):
    """Review of #592, item 2 (root CLAUDE.md, "Every fit records itself", 4):
    every fit ``_fit`` makes — the first and each continuation — is a trial the
    package may discard, so none is a run.  ``_fit`` cannot tell the winner's
    fit from the rest, so all of them decline."""
    import importlib
    from types import SimpleNamespace

    refine_module = importlib.import_module("rietx.refine")   # `rietx.refine` the name is the function

    calls = []
    statuses = iter(["max_iter", "max_iter", "converged"])

    class _Stub:
        def __init__(self, structure, instrument):
            pass

        def tie(self, *a, **k):
            pass

        def fit(self, data, **kwargs):
            calls.append(kwargs)
            return SimpleNamespace(status=next(statuses))

    class _Instrument:
        def model_copy(self, deep=False):
            return self

    plan = rx.RefinementPlan(stages=[rx.Stage("m", ["phases.*.scale"])])
    monkeypatch.setattr(refine_module, "Refinement", _Stub)
    _ref, result = _magnetic_module._fit(rx.Structure(phases=[perovskite()]), _Instrument(), None, plan)
    assert result.status == "converged"
    assert len(calls) == 3                       # one fit and two continuations
    assert [c.get("telemetry", "unset") for c in calls] == [False] * 3


def test_margin_is_none_not_negative_when_the_second_row_is_disqualified():
    """The mechanism behind the two negative-margin entries of issue #390's
    MAGNDATA sweep.
    ``MagneticSolution.trials`` is eligible classes (best ΔBIC first) **then**
    the disqualified ``rest``, each sorted by its own raw ΔBIC — so an
    unsupported model that happens to fit the noise better than the true
    winner (a real possibility: BIC alone does not know the null test
    disqualified it) sorts second and carries a *higher* raw ΔBIC.  A naive
    ``trials[0].delta_bic - trials[1].delta_bic`` diff against it is negative;
    ``_rank`` never considered that class a competitor in the first place, and
    ``.margin`` says so by returning ``None``, never a negative number.
    """
    winner = _trial(0, delta_bic=225.0, r_mag=0.1, free=8, bns="5.13")
    disqualified = _trial(1, delta_bic=533.0, r_mag=0.1, free=8, bns="5.15",
                          supported=False)
    ordered, tied, verdict, why = _rank((winner, disqualified),
                                        SOLVE_TIE_DELTA_BIC)
    assert verdict == "solved"
    assert ordered[0].bns_number == "5.13"
    assert ordered[1].bns_number == "5.15"
    naive_margin = ordered[0].delta_bic - ordered[1].delta_bic
    assert naive_margin < 0.0, "this is the bug's own shape, reproduced"
    assert _solution(ordered, tied, verdict, why).margin is None


def test_margin_is_none_on_an_abstention():
    tied_trials = (_trial(0, delta_bic=10.0, r_mag=0.1, free=1, bns="1.1"),
                  _trial(1, delta_bic=9.0, r_mag=0.1, free=1, bns="1.2"))
    ordered, tied, verdict, why = _rank(tied_trials, SOLVE_TIE_DELTA_BIC)
    assert verdict == "abstained"
    assert _solution(ordered, tied, verdict, why).margin is None


# ---------------------------------------------------------- the seed tilt --

def test_a_rank_one_basis_seed_is_untouched_by_the_tilt():
    """Negative control: a single-copy, one-amplitude basis (the ordinary
    case, every site this workflow refined before WP-1418) is bit-identical
    to the pre-fix seed, whatever the tilt."""
    basis = [[1, 0, 0]]
    cell = (4.0, 4.0, 4.2, 90.0, 90.0, 90.0)
    old = tilted_seed(basis, cell, 3.0, tilt=0.0)
    new = tilted_seed(basis, cell, 3.0, tilt=SEED_TILT)
    assert np.allclose(old, new)
    assert np.allclose(new, [3.0, 0.0, 0.0])


def test_a_rank_two_basis_seed_moves_every_row_and_keeps_the_modulus():
    """The bug's own shape: tilt = 0 places nothing at all on the second row
    — the angle DOF then starts at exactly the value of pointing along the
    first, WP-1418's stationary-point mechanism.  ``SEED_TILT`` does not, and
    the modulus is exactly what was asked for either way (the frame is
    metric-orthonormal by construction, so a unit-Euclidean-norm coefficient
    vector gives a unit modulus automatically)."""
    basis = [[1, 0, 0], [0, 1, 0]]
    cell = (4.0, 4.0, 4.2, 90.0, 90.0, 90.0)
    old = tilted_seed(basis, cell, 3.0, tilt=0.0)
    new = tilted_seed(basis, cell, 3.0, tilt=SEED_TILT)
    assert old[1] == pytest.approx(0.0, abs=1e-12)
    assert abs(new[1]) > 1e-3
    assert np.linalg.norm(old) == pytest.approx(3.0)
    assert np.linalg.norm(new) == pytest.approx(3.0)


def test_warm_seed_keeps_the_preferred_direction_and_tilts_the_rest():
    """``warm_seed`` (the descent audit's own seed): anchored on a caller-given
    direction rather than the basis's own row 0, for warm-starting a subgroup
    refit from a supergroup's converged moment."""
    basis = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
    cell = (5.0, 5.0, 5.0, 90.0, 90.0, 90.0)
    preferred = (0.0, 4.0, 0.0)
    seed = warm_seed(basis, cell, preferred)
    assert np.linalg.norm(seed) == pytest.approx(4.0)
    cos_to_preferred = float(np.dot(seed, preferred) / (4.0 * 4.0))
    assert cos_to_preferred > 0.97        # mostly along the preferred direction
    assert seed[0] != 0.0 and seed[2] != 0.0    # the other two rows still tilted


def test_warm_seed_falls_back_to_the_ordinary_seed_at_zero_preferred():
    """An atom whose winner moment was itself ~zero has nothing to anchor
    on; it still gets a real (nonzero) seed rather than staying at zero."""
    basis = [[1, 0, 0], [0, 1, 0]]
    cell = (5.0, 5.0, 5.0, 90.0, 90.0, 90.0)
    seed = warm_seed(basis, cell, (0.0, 0.0, 0.0))
    assert np.linalg.norm(seed) > 0.0


@pytest.mark.slow
def test_the_pre_fix_seed_leaves_a_general_direction_stuck_at_its_special_case(
       monkeypatch):
    """Issue #390's seed tilt, the mechanism verified end to end, not only inside
    ``tilted_seed`` itself.  P4/mmm's own S10 irrep at (0,0,0) gives a genuine
    general direction ("(a,b)", BNS 10.46, rank 2 at this atom) whose
    stabiliser is a real operator-list subgroup of the special direction's
    ("(a)", BNS 47.252, rank 1) — verified directly, not asserted.  Refit from
    a pattern simulated at a genuinely general moment (both components
    nonzero, neither along a symmetry axis), the pre-fix seed (tilt = 0,
    monkeypatched) never moves the second component off exactly zero; the fix
    does.

    **What this test does not claim.**  It does not claim the fit reaches a
    lower χ² with the fix — measured directly, Rwp is bit-identical either
    way (to 1e-6): the equivalence machinery already merges 47.252/65.486/
    10.46 into one powder-equivalence class
    (``analyse(candidates("P 4/m m m", (0,0,0), (0,0,0)))``, smallest first)
    before ``solve_magnetic`` ever refines the general one on its own — the
    same residual symmetry that pins the second DOF at zero is what makes the
    direction powder-degenerate, so failing to explore it costs nothing here.
    Flagged in the report rather than overclaimed: this session did not find
    a case where the fix changes a ranking outcome, only where it changes
    what the *reported direction* honestly says.
    """
    instrument = neutron()
    general = candidate_named("P 4/m m m", (0.0, 0.0, 0.0), (0, 0, 0), "10.46")
    special = candidate_named("P 4/m m m", (0.0, 0.0, 0.0), (0, 0, 0), "47.252")
    ops_g, _ = general.group.xyz_strings()
    ops_s, _ = special.group.xyz_strings()
    assert set(ops_g) < set(ops_s), "10.46 must be a genuine subgroup of 47.252"
    truth_xyz = tuple(float(v) for v in general.moments([2.4, 0.9])[0])
    data = simulate(stated(tetragonal, general, truth_xyz), instrument, seed=20260918)
    magnetic = [(0, "Mn1", "Mn3+")]
    plan = rx.RefinementPlan(stages=[rx.Stage(
        "moment", ["phases.*.atoms.*.moment.dof*", "phases.*.scale",
                  "instrument.background.c*"])])

    def refit(tilt):
        monkeypatch.setattr(_magnetic_module, "SOLVE_SEED_TILT", tilt)
        child = _magnetic_module._state_k0(tetragonal(), general, magnetic,
                                          _magnetic_module.SOLVE_SEED_MU_B, {})
        structure = rx.Structure(phases=[child])
        return _magnetic_module._fit(structure, instrument, data, plan)

    ref_stuck, stuck = refit(0.0)
    ref_fixed, fixed = refit(SEED_TILT)
    assert ref_stuck.fitted_structure.phases[0].atoms[0].moment.crystalaxis_y.value \
        == pytest.approx(0.0, abs=1e-9)
    assert abs(ref_fixed.fitted_structure.phases[0].atoms[0].moment
              .crystalaxis_y.value) > 1e-3
    assert stuck.statistics.rwp == pytest.approx(fixed.statistics.rwp, abs=1e-6)


# ------------------------------------------------------- the descent audit --

def test_maximal_subgroups_finds_a_genuine_operator_list_subgroup():
    cs = candidates("P 4/m m m", (0.0, 0.0, 0.0), (0, 0, 0))
    by_bns = {c.bns_number: c for c in cs}
    winner = by_bns["47.252"]
    classes = [((c.label,), c, "Mn1") for c in
              (by_bns["65.486"], by_bns["10.46"], by_bns["123.345"])]
    found = _maximal_subgroups(winner, classes)
    assert [c.bns_number for _i, _m, c, _s in found] == ["10.46"]


def test_maximal_subgroups_drops_one_nested_inside_another_found_one():
    """A genuine three-level chain (F m -3 m at (0,0,0), S4's own directions):
    the fully general direction (BNS 2.4) is a subgroup of one of the two
    ``12.62`` domains (verified directly), which is itself a subgroup of the
    winner (71.536) — ``2.4`` must not be reported, since refitting it would
    only repeat what the larger ``12.62`` subgroup already tests.  The other
    ``12.62`` domain is *not* a subgroup of this particular winner (a
    different domain of the same label, verified directly) and must not be
    reported either — ``_maximal_subgroups`` only ever returns genuine
    subgroups, whatever else shares a class's bare label.
    """
    cs = candidates("F m -3 m", (0.0, 0.0, 0.0), (0, 0, 0))
    winner = next(c for c in cs if c.bns_number == "71.536")
    twelves = [c for c in cs if c.bns_number == "12.62"]
    general = next(c for c in cs if c.bns_number == "2.4")
    ops_g, _ = general.group.xyz_strings()
    ops_t0, _ = twelves[0].group.xyz_strings()
    ops_t1, _ = twelves[1].group.xyz_strings()
    ops_w, _ = winner.group.xyz_strings()
    assert set(ops_g) < set(ops_t0), "2.4 must nest inside twelves[0]"
    assert set(ops_t0) < set(ops_w), "twelves[0] must be a genuine subgroup of the winner"
    assert not set(ops_t1) < set(ops_w), "twelves[1] must not be"
    classes = [((c.label,), c, "site") for c in (*twelves, general)]
    found = _maximal_subgroups(winner, classes)
    assert len(found) == 1
    assert found[0][2] is twelves[0]


@pytest.mark.slow
def test_descend_reports_a_subgroup_and_does_not_let_it_win_on_noise():
    """The negative control the brief itself names: a pattern simulated from
    the *true* special direction (BNS 71.536, F m -3 m at (0,0,0)) must not
    have its subgroup (BNS 12.62, one extra free amplitude) beat it beyond
    the tie width once refit from the winner's own solution — the extra
    freedom has nothing real to buy on this data."""
    instrument = neutron()
    cs = candidates("F m -3 m", (0.0, 0.0, 0.0), (0, 0, 0))
    winner_candidate = next(c for c in cs if c.bns_number == "71.536")
    sub_candidate = next(c for c in cs if c.bns_number == "12.62")

    def cubic(moment=None, magnetic=None) -> Phase:
        return Phase(
            name="cubic", space_group="F m -3 m", cell=_cell(4.0, 4.0, 4.0),
            atoms=[_atom("Mn1", "Mn", (0.0, 0.0, 0.0), moment=moment),
                   _atom("O1", "O", (0.25, 0.25, 0.25), biso=0.6)],
            magnetic_symmetry=magnetic)

    magnetic = [(0, "Mn1", "Mn3+")]
    plan = rx.RefinementPlan(stages=[rx.Stage(
        "moment", ["phases.*.atoms.*.moment.dof*", "phases.*.scale",
                  "instrument.background.c*"])])
    truth_xyz = tuple(float(v) for v in winner_candidate.moments([3.0])[0])
    data = simulate(stated(cubic, winner_candidate, truth_xyz), instrument,
                    seed=20260918)

    child = _magnetic_module._state_k0(cubic(), winner_candidate, magnetic,
                                      _magnetic_module.SOLVE_SEED_MU_B, {})
    winner_ref, winner_result = _magnetic_module._fit(
        rx.Structure(phases=[child]), instrument, data, plan)
    winner_trial = MagneticTrial(
        class_index=0, representative=winner_candidate.label,
        members=(winner_candidate.label,), site="Mn1",
        irrep=winner_candidate.irrep_label,
        direction=winner_candidate.direction.label,
        bns_number=winner_candidate.bns_number, uni_number=None, msg_type=1,
        free_amplitudes=winner_candidate.free_amplitudes,
        determinable_amplitudes=1, status="refined",
        rwp=float(winner_result.statistics.rwp),
        gof=float(winner_result.statistics.gof), delta_bic=999.0,
        r_magnetic=None, n_moment_parameters=1,
        n_free_parameters=int(winner_result.statistics.n_free_parameters),
        _structure=winner_ref.fitted_structure, _result=winner_result)
    classes = [((sub_candidate.label,), sub_candidate, "Mn1")]

    audits, note, diagnostics = _descend(
        cubic(), winner_trial, winner_candidate, classes, magnetic, {},
        plan, instrument, data, None, SOLVE_TIE_DELTA_BIC, True,
        reference_counts={0: 1000.0})

    assert len(audits) == 1, audits
    assert audits[0].bns_number == "12.62"
    assert audits[0].status == "refined", audits[0].refusal
    assert audits[0].delta_bic_over_winner is not None
    assert audits[0].delta_bic_over_winner <= SOLVE_TIE_DELTA_BIC
    assert ("no subgroup beats the winner" in note
           or "no subgroup supported" in note), note
    assert diagnostics == ()


def test_descend_is_not_attempted_off_k_equals_zero():
    audits, note, diagnostics = _descend(
        None, None, None, [], [], {}, None, None, None, None,
        SOLVE_TIE_DELTA_BIC, False, reference_counts={})
    assert audits == ()
    assert "only a k = 0 statement is warm-started" in note
    assert diagnostics == ()


# ------------------------------------------------- the tie-width lattice ---

def _cubic_phase(moment=None, magnetic=None) -> Phase:
    return Phase(
        name="cubic", space_group="F m -3 m", cell=_cell(4.0, 4.0, 4.0),
        atoms=[_atom("Mn1", "Mn", (0.0, 0.0, 0.0), moment=moment),
               _atom("O1", "O", (0.25, 0.25, 0.25), biso=0.6)],
        magnetic_symmetry=magnetic)


def _trial_with_structure(index, candidate, free=1):
    ops, cent = candidate.group.xyz_strings()
    moment_xyz = tuple(float(v) for v in
                       candidate.moments([1.0] * candidate.free_amplitudes)[0])
    phase = _cubic_phase(moment=Moment.from_values(moment_xyz, "Mn3+"),
                         magnetic=MagneticSymmetry(operations=list(ops),
                                                   centerings=list(cent)))
    structure = rx.Structure(phases=[phase])
    return MagneticTrial(
        class_index=index, representative=f"S{index}(a)",
        members=(f"{candidate.bns_number} S{index}(a)",), site="Mn1",
        irrep=f"S{index}", direction="(a)", bns_number=candidate.bns_number,
        uni_number=None, msg_type=1, free_amplitudes=free,
        determinable_amplitudes=1, status="refined",
        rwp=0.1, gof=1.0, delta_bic=100.0, r_magnetic=0.1,
        n_moment_parameters=free, n_free_parameters=free + 5,
        moments=(MomentRow(label="Mn1", ion="Mn3+", magnitude=3.0, esd=0.1,
                           crystalaxis=moment_xyz, supported=True),),
        _structure=structure)


def test_tie_lattice_lines_names_a_subgroup_and_an_unrelated_pair():
    """Data only, per the brief: no new ranking rule, just which tied class
    is a subgroup of which, read off the operator lists the trials
    themselves already carry (``trial._structure``)."""
    cs = candidates("F m -3 m", (0.0, 0.0, 0.0), (0, 0, 0))
    top = next(c for c in cs if c.bns_number == "71.536")
    sub = next(c for c in cs if c.bns_number == "12.62")
    other = next(c for c in cs if c.bns_number == "166.101")
    t0 = _trial_with_structure(0, top, free=1)
    t1 = _trial_with_structure(1, sub, free=2)
    t2 = _trial_with_structure(2, other, free=1)

    lines = _tie_lattice_lines((t0, t1, t2), (0, 1, 2))

    subgroup_lines = [line for line in lines if "subgroup of class 0" in line and "class 1" in line]
    assert subgroup_lines, lines
    unrelated_lines = [line for line in lines if "class 2" in line and "unrelated" in line]
    assert unrelated_lines, lines


def test_the_tie_lattice_appears_in_str_only_for_a_genuine_tie():
    cs = candidates("F m -3 m", (0.0, 0.0, 0.0), (0, 0, 0))
    top = next(c for c in cs if c.bns_number == "71.536")
    sub = next(c for c in cs if c.bns_number == "12.62")
    t0 = _trial_with_structure(0, top, free=1)
    t1 = _trial_with_structure(1, sub, free=2)
    tied_solution = _solution((t0, t1), (0, 1), "abstained", "tied for test")
    assert "descent among the tied classes" in str(tied_solution)
    solved_solution = _solution((t0,), (0,), "solved", "solo for test")
    assert "descent among the tied classes" not in str(solved_solution)


# ================================== degenerate moment pairs and the null test

def _paired_trial(index, *, delta_bic, m, esd, pair_m, pair_esd, bns="1.1"):
    """A two-site trial whose moduli are a powder-degenerate pair: each row ``m ± esd``,
    their quadrature sum ``pair_m ± pair_esd``."""
    rows = tuple(
        MomentRow(label=lb, ion="Mn3+", magnitude=m, esd=esd,
                  crystalaxis=(m, 0.0, 0.0), supported=m > 3.0 * esd,
                  paired_with=(f"phases.0.atoms.{('Mn2', 'Mn1')[i]}.moment.dof0",),
                  paired_magnitude=pair_m, paired_magnitude_esd=pair_esd)
        for i, lb in enumerate(("Mn1", "Mn2")))
    return MagneticTrial(
        class_index=index, representative=f"S{index}(a)",
        members=(f"{bns} S{index}(a)",), site="Mn1", irrep=f"S{index}",
        direction="(a)", bns_number=bns, uni_number=None, msg_type=1,
        free_amplitudes=1, determinable_amplitudes=1, status="refined",
        rwp=0.1, gof=1.0, delta_bic=delta_bic, r_magnetic=0.07,
        n_moment_parameters=2, n_free_parameters=12, moments=rows)


def test_a_degenerate_pair_is_tested_as_the_pair_not_row_by_row():
    """Issue #458: each modulus of a powder-degenerate pair fails the ratio alone
    (esd 2.4× the value — the length of the flat valley), while the quadrature
    sum the powder measures sits 63 esds clear.  Reading the rows made the
    best class ineligible, and a class with a seventh of its ΔBIC won; the
    gate must read the measured number."""
    pair = _paired_trial(0, delta_bic=3500.0, m=2.0, esd=4.8,
                         pair_m=2.83, pair_esd=0.045, bns="1.1")
    assert not any(r.supported for r in pair.moments)
    assert all(r.pair_supported for r in pair.moments)
    assert pair.supported
    lesser = _trial(1, delta_bic=500.0, r_mag=0.48, free=2, bns="2.2")
    ordered, tied, verdict, _why = _rank([lesser, pair], SOLVE_TIE_DELTA_BIC)
    assert verdict == "solved" and tied == (0,)
    assert ordered[0].bns_number == "1.1"


def test_a_pair_whose_quadrature_sum_is_inside_its_esd_stays_unsupported():
    """The negative arm: the same gate, on the pair.  A null pattern's pair
    comes back small against its own esd and must not be let through."""
    null = _paired_trial(0, delta_bic=5000.0, m=0.3, esd=2.0,
                         pair_m=0.42, pair_esd=0.5)
    assert not null.supported
    _o, tied, verdict, reason = _rank([null], SOLVE_TIE_DELTA_BIC)
    assert verdict == "nothing to solve" and tied == ()
    assert "quadrature sum" in reason


@pytest.mark.parametrize(
    ("ratio", "fires"),
    [pytest.param(2.0, True, id="2x-the-gate-fires"),
     pytest.param(0.5, False, id="half-the-gate-is-silent")])
def test_the_pair_gate_on_pairs_well_clear_of_it_either_side(ratio, fires):
    """The gate's own logic, on constructed pairs (#820, WP-1418 option (a)).

    Cr₂WO₆ at 150 K put a real pair within 0.3 % of ``MOMENT_SUPPORT_SIGMA``
    before WP-1938 (2.9994σ on Linux, 2.9917σ on macOS), and its pair has
    moved with the solver since (2.07σ after #918 and #923), so the acceptance
    test no longer asserts which side it lands; this test owns the rule
    instead.  Each arm carries a quadrature sum of 0.6 μ_B, the size of that
    pair before WP-1938, with its esd
    set to put the sum at twice or half the gate.  Each row alone is 0.21× its
    esd in both arms, so only the pair can make the class supported, and the
    ranking follows the gate both ways.
    """
    pair_m = 0.6
    pair_esd = pair_m / (ratio * MOMENT_SUPPORT_SIGMA)
    trial = _paired_trial(0, delta_bic=500.0, m=0.42, esd=2.0,
                          pair_m=pair_m, pair_esd=pair_esd)
    assert not any(r.supported for r in trial.moments)
    assert all(r.pair_supported is fires for r in trial.moments)
    assert trial.supported is fires
    _o, tied, verdict, reason = _rank([trial], SOLVE_TIE_DELTA_BIC)
    if fires:
        assert verdict == "solved" and tied == (0,), reason
    else:
        assert verdict == "nothing to solve" and tied == (), reason
        assert "quadrature sum" in reason


def test_a_pair_at_the_moment_floor_is_silent_however_small_its_esd():
    """The gate's other condition: a quadrature sum at ``MOMENT_FLOOR_MU_B``
    fails even at many times ``MOMENT_SUPPORT_SIGMA`` of its esd, the shape of a
    class whose moduli all refined to zero."""
    pair_m = MOMENT_FLOOR_MU_B
    trial = _paired_trial(0, delta_bic=500.0, m=pair_m / 2, esd=1.0,
                          pair_m=pair_m, pair_esd=pair_m / 100.0)
    assert not any(r.pair_supported for r in trial.moments)
    assert not trial.supported


def test_nothing_to_solve_counts_the_supported_classes_not_the_refined_ones():
    """The sentence says how many trials carried a supported moment.

    Found on Cr₂WO₆ at 150 K (``test_magnetic_solve_acceptance.py``) when one
    class's degenerate pair read as clearing the null test, both classes at
    ΔBIC < 0: the verdict was right and the sentence said both had a
    supported moment.  That pair esd was a cross-stage ρ (review of #592) and
    the pair no longer clears, so the pattern no longer exercises this and the
    test is synthetic.
    """
    supported = _trial(0, delta_bic=-33.0, r_mag=0.14, free=2, bns="1.1")
    unsupported = _trial(1, delta_bic=-46.0, r_mag=0.14, free=2, bns="2.2",
                         supported=False)
    _o, tied, verdict, reason = _rank([supported, unsupported],
                                      SOLVE_TIE_DELTA_BIC)
    assert verdict == "nothing to solve" and tied == ()
    assert reason.startswith("1 of 2 refined candidate(s)"), reason


def test_an_ordinary_row_is_not_pair_supported():
    row = MomentRow(label="Mn1", ion="Mn3+", magnitude=3.0, esd=0.1,
                    crystalaxis=(3.0, 0.0, 0.0), supported=True)
    assert row.pair_supported is False


def test_a_pair_with_no_esd_was_not_tested_and_cannot_win():
    """A quadrature sum with no esd was never put to the null test, so its
    verdict is ``None``, the row's own convention (``moment_supported``), and
    it must not make the class supported: before this, ``esd is None`` read as
    "supported" and a pair nothing had measured could win the solve."""
    trial = _paired_trial(0, delta_bic=500.0, m=0.42, esd=2.0,
                          pair_m=2.83, pair_esd=None)
    assert all(r.pair_supported is None for r in trial.moments)
    assert trial.supported is False
    _o, tied, verdict, _reason = _rank([trial], SOLVE_TIE_DELTA_BIC)
    assert verdict == "abstained" and tied == ()


def test_a_modulus_with_no_esd_keeps_none_on_its_row(monkeypatch):
    """``_moment_rows`` copies the report's verdict as it is: a modulus with no
    esd (stated and held, or a discarded direction, WP-2219) carries
    ``supported=None``, "not tested", never ``False``, which reads as a
    measured absence.  The printed trial table and the reason sentence say "not tested" for it rather than "unsupported"."""
    from dataclasses import replace

    from rietx.report import magnetic as report_magnetic
    from rietx.report.schemas import MomentEvidence

    untested = MomentEvidence(
        phase="p", atom="Mn1", ion="Mn3+",
        path="phases.0.atoms.Mn1.moment.dof0", magnitude=2.5,
        magnitude_esd=None, crystalaxis=[2.5, 0.0, 0.0],
        approximation="test", supported=None)
    monkeypatch.setattr(report_magnetic, "analyse_moments",
                        lambda *a, **k: [untested])
    monkeypatch.setattr(_magnetic_module, "_values_of", lambda ref: {})
    monkeypatch.setattr(_magnetic_module, "_moment_correlations",
                        lambda *a: [])
    monkeypatch.setattr(_magnetic_module, "_live_covariance",
                        lambda ref, result: None)

    class _Result:
        parameters = ()
        stages = ()

    class _Ref:
        _model = None

    rows, _n, _pairs = _magnetic_module._moment_rows(_Ref(), _Result(), None)
    assert [r.supported for r in rows] == [None]

    trial = replace(_trial(0, delta_bic=-5.0, r_mag=0.1, free=1), moments=rows)
    assert trial.supported is False
    _o, tied, verdict, reason = _rank([trial], SOLVE_TIE_DELTA_BIC)
    assert verdict == "abstained" and tied == ()
    assert "unmagnetised" not in reason and "at its floor" not in reason, reason
    table = str(_solution((trial,), (), verdict, reason))
    assert "(not tested)" in table and "(unsupported)" not in table, table


@pytest.mark.parametrize("m, esd", [(2.83, math.nan), (math.nan, 0.045)])
def test_a_ratio_that_is_not_a_number_is_untested(m, esd):
    """Every comparison with NaN is false, so "not below the bar" let a NaN
    modulus or esd through as supported.  It is no measurement: ``None``."""
    from rietx.report.magnetic import moment_supported

    assert moment_supported(m, esd) is None
    trial = _paired_trial(0, delta_bic=500.0, m=0.42, esd=2.0,
                          pair_m=m, pair_esd=esd)
    assert all(r.pair_supported is None for r in trial.moments)
    assert _rank([trial], SOLVE_TIE_DELTA_BIC)[2] == "abstained"
    # an infinite esd is an answer: the data say nothing about the modulus
    assert moment_supported(2.83, math.inf) is False


def test_nothing_to_solve_is_said_only_of_moments_that_were_tested():
    """The sentence reads "what an unmagnetised pattern looks like" only where
    every moment was tested, and where none was the verdict is an abstention
    (ruled on #2487): a modulus with no esd is no answer about the specimen."""
    from dataclasses import replace

    def rank_of(*rows):
        trial = replace(_trial(0, delta_bic=-5.0, r_mag=0.1, free=1), moments=rows)
        _o, tied, verdict, reason = _rank([trial], SOLVE_TIE_DELTA_BIC)
        assert tied == ()
        return verdict, reason

    def row(m, esd, supported):
        return MomentRow(label="Mn1", ion="Mn3+", magnitude=m, esd=esd,
                         crystalaxis=(m, 0.0, 0.0), supported=supported)

    untested, failed = row(2.0, None, None), row(0.1, 1.0, False)
    verdict, reason = rank_of(failed)
    assert verdict == "nothing to solve"
    assert "every modulus (and" in reason and "unmagnetised" in reason

    verdict, reason = rank_of(untested, failed)
    assert verdict == "nothing to solve"
    assert "1 of the 2 moments had no esd" in reason, reason
    assert "unmagnetised" not in reason, reason

    # a lone modulus that failed beside a mixed position with no verdict: the
    # position may carry 3 μ_B, so the pattern is not said to look unmagnetised
    mixed = MomentRow(label="Fe1", ion="Fe3+", magnitude=3.0, esd=None,
                      crystalaxis=(3.0, 0.0, 0.0), supported=None,
                      cosited_with=("Cr1",), cosited_magnitude=3.0)
    verdict, reason = rank_of(failed, mixed)
    assert verdict == "nothing to solve"
    assert "position of Fe1 was not tested" in reason, reason
    assert "unmagnetised" not in reason, reason

    # each modulus of a pair has an esd, the sum the powder measures has none
    pair = _paired_trial(0, delta_bic=500.0, m=0.42, esd=2.0,
                         pair_m=2.83, pair_esd=None).moments
    for rows in ((untested,), pair):
        verdict, reason = rank_of(*rows)
        assert verdict == "abstained", reason
        assert "none was put to the support test" in reason, reason
        assert "not a result about the specimen" in reason, reason
        for claim in ("unmagnetised", "at its floor"):
            assert claim not in reason, reason


#: two sites of Pnma whose classes do not all put a moment on both: Mn on 4b
#: orders in four of the eight one-dimensional irreps, Fe on 4c in all eight
def _mn_fe() -> Phase:
    return Phase(name="mn fe", space_group="P n m a", cell=_cell(5.74, 7.70, 5.54),
                 atoms=[_atom("Mn1", "Mn", MN_SITE),
                        _atom("Fe1", "Fe", (0.05, 0.25, 0.99))])


#: two sites with one site symmetry, so every class puts a moment on both
def _two_mn() -> Phase:
    return Phase(name="two mn", space_group="P n m a", cell=_cell(5.74, 7.70, 5.54),
                 atoms=[_atom("Mn1", "Mn", MN_SITE),
                        _atom("Mn2", "Mn", (0.0, 0.0, 0.0))])


def _solve_with_plan(phase, plan, *, sites=("Mn1",), k=(0, 0, 0), **kw):
    """``solve_magnetic`` from a scale-only nuclear fit of ``phase``."""
    instrument = neutron()
    data = simulate(phase, instrument)
    ref = rx.Refinement(rx.Structure(phases=[phase]), instrument)
    ref.fit(data, plan=_plan())
    ions = {label: {"Mn": "Mn3+", "Fe": "Fe3+"}[label[:2]] for label in sites}
    return rx.solve_magnetic(ref, data, sites=list(sites), ion=ions, k=k,
                             plan=plan, **kw)


def _turned_off():
    plan = _plan(PACKAGE_MOMENTS)
    return rx.RefinementPlan(stages=[*plan.stages, rx.Stage(
        "last", ["phases.*.scale"], turn_off=[PACKAGE_MOMENTS])])


@pytest.mark.parametrize("plan, k, tie", [
    (_plan(), (0, 0, 0), False),                                  # no moment stage
    (_plan("phases.*.atoms.*.moments.dof*"), (0, 0, 0), False),   # matches nothing
    (_plan("phases.*.atoms.A1.moment.dof*"), (0, 0, 0), False),   # not a magnetic atom
    (_turned_off(), (0, 0, 0), False),                            # freed, then fixed
    (_plan(), (0, 0, "1/2"), True),                               # a child cell, tied
], ids=["no stage", "typo", "other atom", "turned off", "k and tie_to_parent"])
def test_a_plan_that_fits_no_moment_is_refused_before_any_fit(
        monkeypatch, plan, k, tie):
    """A magnetic solve with no moment to fit contradicts itself (ruled on
    #2487): it answered "nothing to solve" on a pattern with a real moment."""
    monkeypatch.setattr(_magnetic_module, "_fit",
                        lambda *a, **kw: pytest.fail("a fit ran"))
    phase = tetragonal() if tie else perovskite()
    with pytest.raises(ValueError, match="plan= leaves no moment free") as err:
        _solve_with_plan(phase, plan, k=k, tie_to_parent=tie)
    # true of a plan that fits the moments and then fixes them too
    assert "its last stage would fit no moment" in str(err.value)
    assert PACKAGE_MOMENTS in str(err.value)


def test_a_plan_that_numbers_an_atom_is_refused_before_any_fit(monkeypatch):
    """Each class's own fit refused it, so the answer read as four classes
    refused and no moment found (WP-2140)."""
    monkeypatch.setattr(_magnetic_module, "_fit",
                        lambda *a, **kw: pytest.fail("a fit ran"))
    with pytest.raises(ValueError, match=r"is now 'phases\.0\.atoms\.Mn1\.moment\.dof\*'"):
        _solve_with_plan(perovskite(), _plan("phases.*.atoms.1.moment.dof*"))


def test_a_plan_that_fits_a_moment_in_some_classes_only_is_refused(monkeypatch):
    """A class held at its starting moments cannot win and would be ranked, a
    guess, beside fits.  The refusal names those classes and no other."""
    monkeypatch.setattr(_magnetic_module, "_fit",
                        lambda *a, **kw: pytest.fail("a fit ran"))
    with pytest.raises(ValueError, match="candidate classes: class") as err:
        _solve_with_plan(_mn_fe(), _plan("phases.*.atoms.Mn1.moment.dof*"),
                         sites=("Mn1", "Fe1"))
    text = str(err.value)
    on_mn = {c.bns_number for c in candidates("P n m a", MN_SITE, (0, 0, 0))}
    on_fe = {c.bns_number for c in candidates("P n m a", (0.05, 0.25, 0.99), (0, 0, 0))}
    assert on_fe - on_mn and on_fe & on_mn
    for bns in on_fe | on_mn:
        assert (f"({bns} " in text) is (bns not in on_mn), (bns, text)
    assert PACKAGE_MOMENTS in text


@pytest.mark.parametrize("phase, sites, plan", [
    (perovskite, ("Mn1",), None),
    (_mn_fe, ("Mn1", "Fe1"), None),
    (perovskite, ("Mn1",), _plan(PACKAGE_MOMENTS)),
    (_mn_fe, ("Mn1", "Fe1"), _plan(PACKAGE_MOMENTS)),
    (perovskite, ("Mn1",), _plan("phases.*.atoms.*.moment.dof0")),
    (_two_mn, ("Mn1", "Mn2"), _plan("phases.*.atoms.Mn1.moment.dof*")),
], ids=["built-in", "built-in, two sites", "every moment", "every moment, two sites",
        "angles held", "one site held"])
def test_a_plan_that_fits_some_moment_of_every_class_reaches_the_fits(
        monkeypatch, phase, sites, plan):
    """The controls: the built-in plan, and a plan that holds some of a class's
    moments, which is a stated constraint and not a contradiction."""
    ran = []

    def fit(*_a, **_kw):
        ran.append(1)
        raise RuntimeError("stop at the first fit")

    monkeypatch.setattr(_magnetic_module, "_fit", fit)
    solution = _solve_with_plan(phase(), plan, sites=sites)
    assert len(ran) == len(solution.trials) > 0
    assert all("stop at the first fit" in t.refusal for t in solution.trials)


def test_a_class_the_plan_check_cannot_read_is_left_to_its_trial(monkeypatch):
    """A class whose table cannot be built is that class's refusal, listed with
    the others as it is without ``plan=``, and never the end of the call."""
    real, ran = _magnetic_module._trial_refinement, []

    def broken_once(*args, **kw):
        ran.append(1)
        if len(ran) == 1:
            raise RuntimeError("no table for this class")
        return real(*args, **kw)

    monkeypatch.setattr(_magnetic_module, "_trial_refinement", broken_once)
    monkeypatch.setattr(_magnetic_module, "_fit",
                        lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("stop")))
    solution = _solve_with_plan(perovskite(), _plan(PACKAGE_MOMENTS))
    assert len(solution.trials) == 4
    assert len(ran) == 8                  # the plan check and the reference, once a class


def test_a_site_that_allows_no_moment_keeps_its_own_answer(monkeypatch):
    """No class can be stated, so the plan was never the reason."""
    monkeypatch.setattr(_magnetic_module, "_state_k0", lambda *a, **kw: None)
    solution = _solve_with_plan(perovskite(), _plan())
    assert solution.verdict == "abstained"
    assert "forbids a moment on every named site" in solution.reason


#: Cr₂WO₆ at 150 K on the pre-#527 tree (review of #592, the tree's tutorial
#: data): the final stage's σ's of the two child moduli, their signed DOFs,
#: the final stage's own ρ and the moment stage's ρ, which the run's
#: cross-stage HIGH_CORRELATION dedup kept because its |ρ| was larger.
_CR2WO6_SIGMA = (1.562, 4.486)
_CR2WO6_DOF = (0.563, 0.195)
_CR2WO6_RHO_FINAL = -0.98591
_CR2WO6_RHO_MOMENT_STAGE = -0.99821


def _cr2wo6_pair_fit(rho_final):
    """A stand-in fit with the Cr₂WO₆ pair: two free moduli, a top-five list
    crowded out by ρ = 1 Biso twins, the run's deduplicated HIGH_CORRELATION
    finding carrying the **moment stage's** ρ, and a kept answer covariance
    whose ρ is ``rho_final``."""
    from types import SimpleNamespace

    from rietx.schemas.common import Diagnostic
    from rietx.schemas.results import CorrelationPair

    a, b = "phases.0.atoms.Cr1.moment.dof0", "phases.0.atoms.Cr2.moment.dof0"
    sa, sb = _CR2WO6_SIGMA
    top = [CorrelationPair(path_a=f"phases.0.atoms.X{i}.biso",
                           path_b=f"phases.0.atoms.X{i + 1}.biso", rho=1.0)
           for i in range(2, 7)]
    stale = Diagnostic(
        level="warning", code="HIGH_CORRELATION",
        message="m — flagged in stages: moment, all", where=[a, b],
        value=_CR2WO6_RHO_MOMENT_STAGE)
    result = SimpleNamespace(
        identifiability=SimpleNamespace(top_correlations=top),
        diagnostics=[stale],
        parameters=[SimpleNamespace(path=a, vary=True, stderr=sa),
                    SimpleNamespace(path=b, vary=True, stderr=sb),
                    # a tied partner correlates at ±1 by construction
                    SimpleNamespace(path="phases.0.atoms.Cr3.moment.dof0",
                                    vary=False, stderr=sa)])
    cov = np.array([[sa * sa, rho_final * sa * sb],
                    [rho_final * sa * sb, sb * sb]])

    class _Table:
        def physical_covariance(self, theta, stderr_internal, correlation,
                                paths):
            assert paths == [a, b]
            return cov

    ref = SimpleNamespace(_answer_covariance=(
        result, _Table(), None, np.ones(2), np.eye(2)))
    return ref, result, (a, b)


def _fold(pairs, paths):
    from rietx.report.magnetic import _pair_degenerate_moments
    from rietx.report.schemas import MomentEvidence

    rows = [MomentEvidence(atom=f"Cr{i}", phase="cr2wo6", ion="Cr3+",
                           magnitude=abs(d), magnitude_esd=s,
                           crystalaxis=[d, 0.0, 0.0], free_directions=["m"],
                           supported=False, approximation="dipole", path=p)
            for i, (p, d, s) in enumerate(zip(paths, _CR2WO6_DOF,
                                              _CR2WO6_SIGMA))]
    return _pair_degenerate_moments(rows, pairs, dict(zip(paths, _CR2WO6_DOF)))


def test_the_pair_rho_is_the_final_stages_never_the_cross_stage_worst():
    """Review of #592: the fold multiplied the final stage's σ's by a ρ read off
    the run's HIGH_CORRELATION findings, which keep the worst |ρ| across every
    stage.  On Cr₂WO₆ at 150 K that was the moment stage's −0.99821 against
    the final stage's −0.98591, and the pair esd came out 0.089 μ_B where the
    final stage's own covariance gives 0.247 — false support at 6.7σ.  The ρ
    must come from the covariance the σ's came from."""
    from rietx.strategy.magnetic import _moment_correlations

    ref, result, paths = _cr2wo6_pair_fit(_CR2WO6_RHO_FINAL)
    pairs = _moment_correlations(ref, result)
    assert len(pairs) == 1          # the tied partner is not paired
    assert {pairs[0].path_a, pairs[0].path_b} == set(paths)
    assert pairs[0].rho == pytest.approx(_CR2WO6_RHO_FINAL, abs=1e-12)
    folded = _fold(pairs, paths)
    assert folded[0].paired_magnitude == pytest.approx(0.596, abs=2e-3)
    assert folded[0].paired_magnitude_esd == pytest.approx(0.247, abs=2e-3)


def test_the_planted_cross_stage_rho_reproduces_the_false_support():
    """The positive arm of the test above: the same fold, handed the moment
    stage's ρ the old fallback read, reproduces the reported 0.0886 — so the
    arithmetic the fixed test relies on is the arithmetic that went wrong."""
    from rietx.schemas.results import CorrelationPair

    _ref, _result, paths = _cr2wo6_pair_fit(_CR2WO6_RHO_FINAL)
    planted = [CorrelationPair(path_a=paths[0], path_b=paths[1],
                               rho=_CR2WO6_RHO_MOMENT_STAGE)]
    folded = _fold(planted, paths)
    assert folded[0].paired_magnitude_esd == pytest.approx(0.0886, abs=5e-4)
    assert folded[0].paired_magnitude > 3.0 * folded[0].paired_magnitude_esd


def test_a_moment_pair_crowded_out_of_the_top_list_is_still_folded():
    """Issue #458: with coordinates free, the fit's worst-five |ρ| list was all
    coordinate pairs at ρ = 1 and the moment pair was not in it.  The pair is
    read off the kept covariance, so the top-k truncation cannot hide it."""
    from rietx.strategy.magnetic import _moment_correlations

    ref, result, paths = _cr2wo6_pair_fit(-1.0 + 1e-6)
    pairs = _moment_correlations(ref, result)
    assert [frozenset((c.path_a, c.path_b)) for c in pairs] == [
        frozenset(paths)]


def test_no_kept_covariance_and_a_stale_one_are_both_not_measured():
    """``None``, never a fallback to the cross-stage findings: a ref that kept
    no covariance, or kept another result's, says nothing about this pair."""
    from types import SimpleNamespace

    from rietx.strategy.magnetic import _moment_correlations

    ref, result, _paths = _cr2wo6_pair_fit(_CR2WO6_RHO_FINAL)
    assert _moment_correlations(SimpleNamespace(_answer_covariance=None),
                                result) is None
    other = SimpleNamespace(**vars(result))
    assert _moment_correlations(ref, other) is None


def test_the_kept_covariance_is_the_answer_stages():
    """``Refinement._answer_covariance`` is the covariance of the result it is
    stored beside: on a two-stage fit, the worst pair of the final stage's
    ``top_correlations`` is reproduced from it to the digit."""
    instrument = neutron()
    data = simulate(tetragonal(), instrument)
    ref = rx.Refinement(rx.Structure(phases=[tetragonal()]), instrument)
    plan = rx.RefinementPlan(stages=[
        rx.Stage("scale", ["phases.*.scale", "instrument.background.c*"]),
        rx.Stage("all", ["phases.*.scale", "instrument.background.c*",
                         "phases.*.cell.*", "phases.*.atoms.*.biso"])])
    result = ref.fit(data, plan=plan)
    kept, table, theta, stderr_internal, correlation = ref._answer_covariance[:5]
    assert kept is result
    top = result.identifiability.top_correlations[0]
    cov = table.physical_covariance(theta, stderr_internal, correlation,
                                    [top.path_a, top.path_b])
    rho = cov[0, 1] / np.sqrt(cov[0, 0] * cov[1, 1])
    assert rho == pytest.approx(top.rho, abs=1e-9)


# ============================================== a budget stop is not a minimum

def test_a_budget_stop_is_continued_from_where_it_stopped():
    """Review of #592: both 150 K Cr₂WO₆ trials stopped on TRF's evaluation
    budget 18.4 χ² above their minimum and were ranked as refined.  ``_fit``
    continues such a fit from where it stopped, freeing everything the plan
    freed by its end, at most ``SOLVE_MAX_CONTINUATIONS`` times."""
    from rietx.strategy.magnetic import _fit

    instrument = neutron()
    data = simulate(tetragonal(), instrument)
    starved = rx.RefinementPlan(stages=[
        rx.Stage("scale", ["phases.*.scale", "instrument.background.c*"],
                 max_iter=1),
        rx.Stage("all", ["phases.*.cell.*", "phases.*.atoms.*.biso"],
                 max_iter=1)])
    # The start is 0.004 Å off the simulated cell.  From the truth itself the
    # LM driver converges both one-iteration stages, so nothing is continued
    # and the test would not reach the code it is about (WP-1938).
    start = tetragonal()
    start.cell.a.value += 0.004
    start.cell.b.value = start.cell.a.value  # the cell's ties follow a
    start.cell.c.value += 0.004
    _ref, result = _fit(rx.Structure(phases=[start]), instrument,
                        data, starved)
    # the plan declares no closing stage, the default since WP-2222
    assert [s.name for s in result.stages] == ["all (continued)"]
    freed = {p.path for p in result.parameters if p.vary}
    assert "phases.0.scale" in freed and "phases.0.cell.a" in freed
    # each continuation keeps the last stage's one-iteration budget, so this
    # one may still stop short; whatever the last returns is the trial's
    assert result.status in ("converged", "max_iter")


def test_a_converged_fit_is_not_refitted():
    from rietx.strategy.magnetic import _fit

    instrument = neutron()
    data = simulate(tetragonal(), instrument)
    _ref, result = _fit(rx.Structure(phases=[tetragonal()]), instrument,
                        data, NUCLEAR_PLAN)
    assert result.status == "converged"
    assert [s.name for s in result.stages] == ["scale", "cell", "closing"]


def _short(trial, status="max_iter"):
    import dataclasses

    return dataclasses.replace(trial, fit_status=status)


def test_a_trial_that_stopped_on_its_budget_is_not_eligible():
    from rietx.strategy.magnetic import _eligible_trials

    good = _trial(0, delta_bic=900.0, r_mag=0.1, free=1, bns="1.1")
    assert _eligible_trials([good]) == [good]
    for status in ("max_iter", "diverged"):
        assert _eligible_trials([_short(good, status)]) == []


def test_a_budget_stopped_rival_makes_the_ranking_an_abstention():
    """The budget must not decide: a trial kept out only because it stopped
    short, whose ΔBIC would have reached the leader's tie width, is named and
    the answer is not stated."""
    leader = _trial(0, delta_bic=900.0, r_mag=0.1, free=1, bns="1.1")
    rival = _short(_trial(1, delta_bic=1200.0, r_mag=0.1, free=1, bns="2.2"))
    _o, tied, verdict, reason = _rank([leader, rival], SOLVE_TIE_DELTA_BIC)
    assert verdict == "abstained" and tied == ()
    assert "class 1" in reason and "'max_iter'" in reason
    # alone it would have been the only eligible class: still not a null result
    _o, _t, verdict, reason = _rank([rival], SOLVE_TIE_DELTA_BIC)
    assert verdict == "abstained" and "been eligible" in reason


def test_nothing_to_solve_says_which_trials_stopped_short():
    """An unsupported trial read at a budget stop still leaves nothing to
    solve, but the sentence says the reading is where the solver stopped."""
    short = _short(_trial(1, delta_bic=-40.0, r_mag=0.1, free=1, bns="2.2",
                          supported=False))
    done = _trial(0, delta_bic=-30.0, r_mag=0.1, free=1, bns="1.1",
                  supported=False)
    _o, _t, verdict, reason = _rank([done, short], SOLVE_TIE_DELTA_BIC)
    assert verdict == "nothing to solve"
    assert "1 of the 2 stopped short" in reason and "class 1" in reason
    _o, _t, _v, reason = _rank([done], SOLVE_TIE_DELTA_BIC)
    assert "stopped short" not in reason
    # the other "nothing to solve" sentence: supported, and ΔBIC ≤ 0
    held_back = _short(_trial(2, delta_bic=-10.0, r_mag=0.1, free=1,
                              bns="3.3"))
    _o, _t, verdict, reason = _rank([done, held_back], SOLVE_TIE_DELTA_BIC)
    assert verdict == "nothing to solve"
    assert reason.startswith("1 of 2 refined candidate(s)"), reason
    assert "1 of the 2 stopped short" in reason and "class 2" in reason


def test_a_budget_stopped_trial_far_behind_the_leader_does_not_block_it():
    leader = _trial(0, delta_bic=900.0, r_mag=0.1, free=1, bns="1.1")
    behind = _short(_trial(1, delta_bic=100.0, r_mag=0.1, free=1, bns="2.2"))
    ordered, tied, verdict, _why = _rank([leader, behind],
                                         SOLVE_TIE_DELTA_BIC)
    assert verdict == "solved" and tied == (0,)
    assert ordered[0].bns_number == "1.1"
    s = MagneticSolution(
        verdict=verdict, reason=_why, criterion="c", phase="p",
        space_group="P 1", k=("0", "0", "0"), k_route="given", k_reason="r",
        k_candidates=(), sites=("Mn1",), n_residual_peaks=0,
        n_on_nuclear_lines=0, n_on_forbidden_lattice_points=0,
        n_unexplained=0, trials=ordered, tied=tied,
        tie_width=SOLVE_TIE_DELTA_BIC, d_min=1.0, nuclear_rwp=0.2,
        nuclear_gof=1.0, nuclear_r_magnetic=0.5, n_magnetic_channels=10)
    assert "class 1: the fit stopped at 'max_iter'" in str(s)


# ================================ a k found only on the centred lattice's own set
#
# The X point of an F lattice, k = (1, 0, 0), is a zone-boundary point the
# conventional {0, ½}³ never listed (2·(½, 0, 0) = (1, 0, 0) is not an F
# reciprocal-lattice vector, while (1, 0, 0) itself is k ≡ −k).  With no k
# given, ``solve_magnetic`` takes its k from the satellite arm's ranking, so it
# can only reach X if the default generator lists it.  The structure is stated
# in the conventional cell, which holds it exactly: k·t is an integer for every
# primitive-conventional translation and ½ for the centrings (½, 0, ½) and
# (½, ½, 0), which therefore carry time reversal.  Moment along c on 4a, so the
# magnetic point group is m'm'm.

X_POINT_OPS = ["x,y,z,+1", "-x,-y,z,+1", "-x,y,-z,-1", "x,-y,-z,-1",
               "-x,-y,-z,+1", "x,y,-z,+1", "x,-y,z,-1", "-x,y,z,-1"]
X_POINT_CENTRINGS = ["x,y,z,+1", "x,y+1/2,z+1/2,+1", "x+1/2,y,z+1/2,-1",
                     "x+1/2,y+1/2,z,-1"]


def face_centred(moment=None, magnetic=None) -> Phase:
    return Phase(
        name="face_centred", space_group="F m m m", cell=_cell(5.0, 5.4, 5.8),
        atoms=[_atom("Mn1", "Mn", (0.0, 0.0, 0.0), moment=moment),
               _atom("O1", "O", (0.0, 0.0, 0.5), biso=0.6)],
        magnetic_symmetry=magnetic)


@pytest.fixture(scope="module")
def x_point_solution():
    """``solve_magnetic`` with no k on a pattern simulated at the X point.

    **Consumers carry** ``@pytest.mark.xdist_group("magnetic-solve-x-point")``.
    """
    instrument = neutron()
    truth = face_centred(
        moment=Moment.from_values((0.0, 0.0, 3.0), "Mn3+"),
        magnetic=MagneticSymmetry(operations=X_POINT_OPS,
                                  centerings=X_POINT_CENTRINGS))
    data = simulate(truth, instrument)
    ref = nuclear_fit(face_centred(), data, instrument)
    return rx.solve_magnetic(ref, data, sites=["Mn1"], ion="Mn3+")


@pytest.mark.xdist_group("magnetic-solve-x-point")
def test_with_no_k_given_the_x_point_of_an_f_lattice_is_the_k_chosen(
        x_point_solution):
    """The k step reaches X, and the isotropy route finds its candidate groups.

    Measured on this pattern: the arm's (1, 0, 0) indexes 13 of 13 unexplained
    peaks from 14 satellite positions, the runner-up (½, ½, ½) 1 from 35.  Under
    the conventional {0, ½}³ the vector was not a candidate, so whatever k the
    workflow chose was wrong.
    """
    solution = x_point_solution
    assert solution.k == ("1", "0", "0"), (solution.k, solution.k_reason)
    assert solution.k_route == "satellite ranking"
    assert solution.k_trials[0].k == ("1", "0", "0")
    assert solution.k_trials[0].matched == solution.n_unexplained
    # the k-subgroup step runs at X: three candidate classes at Mn on 4a
    assert len(solution.trials) == 3, [t.bns_number for t in solution.trials]
    assert {t.bns_number for t in solution.trials} == {"64.480", "66.500"}


@pytest.mark.xfail(strict=True, reason=(
    "magnetic_supercell refuses the X-point child cell of an F lattice "
    "(|det P| = 1/2, a primitive cell of the magnetic lattice) until the "
    "child-cell route of issue #612 lands; the k step above is unaffected"))
@pytest.mark.xdist_group("magnetic-solve-x-point")
def test_the_x_point_structure_is_solved(x_point_solution):
    solution = x_point_solution
    assert solution.verdict == "solved", solution.reason
    assert solution.best.moments[0].magnitude == pytest.approx(3.0, abs=0.3)


@pytest.mark.xdist_group("magnetic-solve-x-point")
def test_the_x_point_refusal_is_an_abstention_that_says_why(x_point_solution):
    """Until #612: every class is refused by name, and the verdict says so.

    The abstention must not read as a statement about the specimen.
    """
    solution = x_point_solution
    assert all(t.status == "refused" for t in solution.trials)
    assert solution.verdict == "abstained"
    assert "not a result about the specimen" in solution.reason
    # the refusal is magnetic_supercell's, named (its text cites issue #612)
    assert "|det P| = 1/2" in solution.reason
