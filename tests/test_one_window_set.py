"""Two fits rietx compares are read on one set of peak windows (#2648).

A stage cuts each peak where 2 % of its area is left and freezes the cut at
the widths it starts from.  A refit moves a width by a tenth of its esd, an
edge crosses a channel, and χ² moves by a unit or more with no parameter
added.  A profile's pinned refits therefore take the windows of their fit, and
``compare_freed`` reads the restricted answer on the fuller fit's.

The patterns are simulated, two cubic phases with half-Lorentzian peaks, so the
instrument's Lorentzian strain term Y is truly zero.  The reference is the same
pair refitted with a closing stage on 0.1 % windows, where a cut drops too
little to matter.
"""

import dataclasses

import numpy as np
import pytest

import rietx as rx
from rietx.model.forward import compile_model, share_windows
from rietx.report import compare_freed
from rietx.schemas.plan import CLOSING_WINDOW_TOL
from rietx.schemas.structure import Structure

Y = "instrument.profile.y"
FREE = ["phases.*.scale", "phases.*.cell.a", "instrument.background.*",
        "instrument.zero_shift", "phases.*.atoms.*.biso",
        "instrument.profile.w", "instrument.profile.x"]


def _phase(name, a, atoms, scale):
    phase = rx.Phase(name=name, space_group="F m -3 m", cell=rx.Cell.cubic(a), atoms=[
        rx.Atom(label=el, species=el, x=rx.Parameter(value=v), y=rx.Parameter(value=v),
                z=rx.Parameter(value=v), biso=rx.Parameter(value=0.5))
        for el, v in atoms])
    phase.scale.value = scale
    return phase


def _refinement(structure, instrument):
    return rx.Refinement(structure.model_copy(deep=True),
                         instrument.model_copy(deep=True), history=False)


def _pair(seed):
    """(refinement at a start a little off, its noisy pattern)."""
    instrument = rx.Instrument.debye_scherrer(wavelength=1.5406)
    profile = instrument.profile
    profile.u.value = profile.v.value = profile.y.value = 0.0
    profile.w.value, profile.x.value = 0.0045, 0.055
    structure = Structure(phases=[
        _phase("CeO2", 5.411, [("Ce", 0.0), ("O", 0.25)], 1.0),
        _phase("NaCl", 5.64, [("Na", 0.0), ("Cl", 0.5)], 1.0)])
    tt = np.arange(20.0, 120.0, 0.02)
    instrument.background.coefficients[0].value = 0.0
    for phase, top in zip(structure.phases, (1e4, 3e3), strict=True):
        y = _refinement(Structure(phases=[phase]), instrument).predict(tt)
        phase.scale.value = top / float(np.max(y))
    instrument.background.coefficients[0].value = 200.0
    y = np.asarray(_refinement(structure, instrument).predict(tt))
    sigma = np.sqrt(y)
    noise = np.random.default_rng(seed).normal(size=len(tt))
    data = rx.PatternData(two_theta=tt.tolist(), intensity=(y + sigma * noise).tolist(),
                          sigma=sigma.tolist())
    profile.w.value *= 1.1
    profile.x.value *= 0.95
    return _refinement(structure, instrument), data


def _fit(ref, data, free, closing=None):
    return ref.fit(data, telemetry=False, plan=rx.RefinementPlan(
        stages=[rx.Stage("all", free)], closing_window_tol=closing))


def _sum(result):
    s = result.statistics
    return s.chi2 * (s.n_points - s.n_free_parameters)


def _windows(ref):
    return [cp.win for cp in ref._model.phases]


def _compiled(ref, data, slack=None):
    """A compile at the declared stages' cut, ``slack`` degrees wider each side."""
    return compile_model(ref.structure, ref.instrument, data, window_area_tol=2e-2,
                         window_slack_deg=slack)


def test_share_windows_copies_the_cut_and_nothing_else():
    ref, data = _pair(1)
    narrow, wide = _compiled(ref, data), _compiled(ref, data, 0.5)
    shared = share_windows(narrow, wide)
    for got, want, was in zip(shared.phases, wide.phases, narrow.phases, strict=True):
        assert np.array_equal(got.win, want.win) and not np.array_equal(was.win, want.win)
    values = ref._working_table().decode(ref._working_table().x0())
    assert np.array_equal(shared.evaluate(values), wide.evaluate(values))
    # nothing to copy: the model itself, so an agreeing pair costs no evaluation
    assert share_windows(wide, wide) is wide
    # another grid has no window to give
    cut = compile_model(ref.structure, ref.instrument, data, two_theta_limits=(30.0, 90.0))
    assert share_windows(cut, wide) is cut


def test_share_windows_pairs_reflections_by_index():
    """A reflection the other model does not list keeps its own window."""
    ref, data = _pair(1)
    model, other = _compiled(ref, data), _compiled(ref, data, 0.5)
    first = other.phases[0]
    keep = np.arange(1, len(first.reflections.hkl))[::-1]
    refl = dataclasses.replace(first.reflections, **{
        f.name: getattr(first.reflections, f.name)[keep]
        for f in dataclasses.fields(first.reflections)
        if isinstance(getattr(first.reflections, f.name), np.ndarray)})
    part = dataclasses.replace(first, reflections=refl, win=first.win[:, keep],
                               fcj_n=first.fcj_n[:, keep])
    other = dataclasses.replace(other, phases=[part, *other.phases[1:]])
    got = share_windows(model, other).phases[0].win
    assert np.array_equal(got[:, 0], model.phases[0].win[:, 0])
    assert np.array_equal(got[:, 1:], first.win[:, 1:])


def test_a_line_the_compile_draws_nowhere_stays_undrawn():
    """A pinned width can leave a line no finite width.  On the fit's window it
    read as nan, and a profile spent its whole budget on that one value."""
    ref, data = _pair(1)
    model, other = _compiled(ref, data), _compiled(ref, data, 0.5)
    first = model.phases[0]
    win = first.win.copy()
    win[:, 2] = 0
    model = dataclasses.replace(
        model, phases=[dataclasses.replace(first, win=win), *model.phases[1:]])
    got = share_windows(model, other).phases[0].win
    assert np.array_equal(got[:, 2], win[:, 2])
    assert np.array_equal(np.delete(got, 2, 1), np.delete(other.phases[0].win, 2, 1))


def test_a_trial_is_solved_and_read_on_the_windows_of_its_fit():
    ref, data = _pair(1)
    _fit(ref, data, FREE)
    own = _windows(ref)
    trial = ref._trial(record=False, on_fit_windows=True)
    trial.set_values({"instrument.profile.x": ref.instrument.profile.x.value * 1.05})
    trial._run_refit(data, "refit")
    assert all(np.array_equal(a, b) for a, b in zip(_windows(trial), own, strict=True))
    # a second fit the caller runs sizes its own
    again = _refinement(ref.structure, ref.instrument)
    again.set_values({"instrument.profile.x": ref.instrument.profile.x.value * 1.05})
    _fit(again, data, [p for p in FREE if not p.endswith(".x")])
    assert not all(np.array_equal(a, b) for a, b in zip(_windows(again), own, strict=True))


def test_a_trial_that_frees_more_sizes_its_own_windows():
    """Its peaks may gain a tail the fit's windows cut off, so ``_trial``
    shares nothing unless asked."""
    ref, data = _pair(1)
    _fit(ref, data, FREE)
    assert ref._trial(record=False)._answer_windows is None


def test_share_windows_keeps_the_quadrature_of_its_own_compile():
    """A fit at S/L = 0 has no FCJ nodes.  On its counts a trial that freed
    S/L drew no asymmetry, and ``predict_then_verify`` read no gain."""
    ref, data = _pair(1)
    plain = _compiled(ref, data, 0.5)
    ref.instrument.geometry.axial_sl.value = 0.02
    ref.instrument.geometry.axial_hl.value = 0.02
    skewed = _compiled(ref, data)
    shared = share_windows(skewed, plain)
    assert shared is not skewed
    for got, own in zip(shared.phases, skewed.phases, strict=True):
        assert own.fcj_n.any() and np.array_equal(got.fcj_n, own.fcj_n)


def _repaired(message, **names):
    """Run the call a refusal ends in, exactly as printed."""
    exec(message.rsplit("then compare: ", 1)[1], {"rx": rx, **names})


@pytest.mark.parametrize("looser, closing", [
    ("restricted", (None, CLOSING_WINDOW_TOL)), ("fuller", (CLOSING_WINDOW_TOL, None))])
def test_two_fits_on_two_cuts_are_refused_and_the_printed_call_repairs_them(looser, closing):
    """Each answer is the optimum on its own cut.  Reading one on the other's cut
    raised the error of the χ² drop from 22 to 30 (rms, twelve seeds), so neither
    window set reads both.  Y is truly zero here."""
    from rietx.report.layer2 import _unequal_cuts

    less, data = _pair(1)
    more, _ = _pair(1)
    _fit(less, data, FREE, closing[0])
    _fit(more, data, [*FREE, Y], closing[1])
    assert _unequal_cuts(less.result_, more.result_) == (
        "window_area_tol", *(2e-2 if c is None else c for c in closing))
    assert share_windows(less._model, more._model) is less._model
    with pytest.raises(ValueError, match=f"^the {looser} fit's last stage left 2 % of "
                                         "each peak outside .* 0.1 %") as err:
        compare_freed(less, more)
    _repaired(str(err.value), restricted=less, full=more, data=data)
    assert _unequal_cuts(less.result_, more.result_) is None
    c = compare_freed(less, more)
    assert c.delta_bic < 0.0 and not c.diagnostics
    assert [p.path for p in c.freed] == [Y]


def test_a_branch_of_a_closed_fit_is_repaired_or_run_on_its_cut():
    """``run_stage`` cuts at 2 % unless told, whatever its parent ended on."""
    start, data = _pair(1)
    ref = rx.Refinement(start.structure, start.instrument)
    _fit(ref, data, FREE, CLOSING_WINDOW_TOL)
    trial = ref.branch()
    trial.run_stage(data, rx.Stage("strain", [Y], restraint_weight_scale=0.5), telemetry=False)
    with pytest.raises(ValueError, match="^the fuller fit's last stage left 2 %") as err:
        compare_freed(ref, trial)
    # the stage's own settings are in the call, or it would solve another problem
    assert "restraint_weight_scale=0.5" in str(err.value)
    _repaired(str(err.value), full=trial, data=data)
    repaired = compare_freed(ref, trial).delta_bic
    # the call the manual and the skill show, with a closing stage and without
    for closing in (CLOSING_WINDOW_TOL, None):
        _fit(ref, data, FREE, closing)
        trial = ref.branch()
        trial.run_stage(data, rx.Stage("strain", [Y]), telemetry=False,
                        window_area_tol=ref.result_.stages[-1].window_area_tol)
        assert compare_freed(ref, trial).delta_bic == pytest.approx(repaired, abs=0.5)


def test_a_magnetic_width_freed_by_default_is_refused_against_its_nuclear_width_fit():
    """Freeing a magnetic width turns the closing stage on by default, so this
    pair is unequal without the caller asking."""
    from tests.test_magnetic_width import _mnf2
    from tests.test_magnetic_width_closing import _data_and_instrument

    data, instrument = _data_and_instrument()
    size = "phases.0.magnetic_lor_size"
    nuclear = ["phases.0.scale", "instrument.background.*", "phases.0.atoms.*.moment.*"]
    pair = []
    for free in (nuclear, [*nuclear, size]):
        phase = _mnf2()
        phase.scale.value = 0.02
        ref = rx.Refinement(Structure(phases=[phase]), instrument.model_copy(deep=True),
                            history=False)
        ref.fit(data, plan=rx.RefinementPlan(stages=[rx.Stage("all", free)]), telemetry=False)
        pair.append(ref)
    less, more = pair
    with pytest.raises(ValueError, match="^the restricted fit's last stage left 2 %") as err:
        compare_freed(less, more)
    _repaired(str(err.value), restricted=less, data=data)
    assert [p.path for p in compare_freed(less, more).freed] == [size]


def test_a_bank_solved_on_a_coarse_lorentzian_cut_is_refused():
    """χ² is read on the full windows there, so the coarse fit ends above its
    minimum and the drop to the other fit includes that."""
    from tests.test_tof_refine import _start_models, _synthetic_pattern

    data = _synthetic_pattern()

    def fit(coarse, *extra):
        structure, instrument = _start_models()
        instrument.source.profile_tof.gam1.value = 8.0
        ref = rx.Refinement(structure, instrument, history=False)
        ref.fit(data, tof_limits=(20000.0, 45000.0), telemetry=False,
                plan=rx.RefinementPlan(stages=[rx.Stage(
                    "all", ["phases.0.scale", "instrument.background.c0", *extra],
                    lorentz_window_tol=1e-2 if coarse else None)]))
        return ref

    less, more = fit(True), fit(False, "instrument.background.c1")
    before = _sum(less.result_)
    with pytest.raises(ValueError, match="^the restricted fit's last stage left 1 % of each "
                                         "peak's Lorentzian part .* 0.01 %") as err:
        compare_freed(less, more)
    _repaired(str(err.value), restricted=less, data=data)
    assert _sum(less.result_) < before
    assert compare_freed(less, more).n_added == 1


def test_a_result_with_no_stages_makes_no_claim_about_its_cut():
    from rietx.report.layer2 import _unequal_cuts

    less, data = _pair(1)
    closed = _fit(less, data, FREE, CLOSING_WINDOW_TOL)
    for stages in (None, []):
        bare = closed.model_copy(update={"stages": stages})
        assert _unequal_cuts(bare, closed) is None and _unequal_cuts(closed, bare) is None


def test_a_verify_trial_whose_comparison_is_refused_says_so():
    """The trial runs at its fit's cut, so only a record that disagrees with the
    fit reaches the refusal.  It read as nothing added before."""
    from rietx.report.layer2 import predict_then_verify
    from rietx.report.schemas import SuggestedAction

    ref, data = _pair(1)
    _fit(ref, data, FREE)
    action = SuggestedAction(kind="refine_sample_strain_broadening", parameter_paths=[Y],
                             rationale="test", confidence=1.0, expected_delta_chi2=0.0)
    ref.result_.stages[-1].window_area_tol = CLOSING_WINDOW_TOL
    out = predict_then_verify(ref, data, action)
    assert out.comparison is None
    assert "no ΔBIC, because the fuller fit's last stage left 2 %" in out.reason
    # nothing added is no refusal, and stays unsaid
    ref.result_.stages[-1].window_area_tol = None
    again = predict_then_verify(ref, data, action.model_copy(
        update={"parameter_paths": ["instrument.profile.x"]}))
    assert again.comparison is None and "no ΔBIC" not in again.reason


def test_moments_without_a_magnetic_width_share_like_any_fit():
    """Only a magnetic width gives a phase windows of its own to keep."""
    from tests.test_magnetic_width import SIZE, _mnf2, _state

    def pair(**widths):
        model, _, _ = _state(_mnf2(**widths), window_area_tol=2e-2)
        other, _, _ = _state(_mnf2(**widths), window_area_tol=2e-2)
        cp = other.phases[0]
        other = dataclasses.replace(other, phases=[dataclasses.replace(
            cp, win=np.clip(cp.win + [-1, 1], 0, len(other.tt)))])
        return model, other

    model, other = pair()
    assert model.phases[0].magnetic is not None
    assert np.array_equal(share_windows(model, other).phases[0].win, other.phases[0].win)
    model, other = pair(size=SIZE)
    assert share_windows(model, other) is model


def test_a_trial_the_package_makes_ends_on_its_fits_cut():
    """The verify trial and the interval's refits run at the tolerance the
    fit ended on, so rietx never makes an unequal pair itself."""
    from rietx.report.layer2 import predict_then_verify
    from rietx.report.schemas import SuggestedAction

    ref, data = _pair(1)
    _fit(ref, data, FREE, CLOSING_WINDOW_TOL)
    trial = ref._trial(record=False, on_fit_windows=True)
    trial._pin(["instrument.profile.x"])
    r = trial._run_refit(data, "refit")
    assert r.stages[-1].window_area_tol == CLOSING_WINDOW_TOL
    assert all(np.array_equal(a, b) for a, b in zip(_windows(trial), _windows(ref), strict=True))
    out = predict_then_verify(ref, data, SuggestedAction(
        kind="refine_sample_strain_broadening", parameter_paths=[Y], rationale="test",
        confidence=1.0, expected_delta_chi2=0.0))
    # Y is truly zero.  At 2 % this trial read about 20 worse than its fit
    assert abs(out.comparison.chi2_restricted - out.comparison.chi2_full) < 5.0


def test_a_pair_in_two_space_groups_is_read_each_on_its_own_windows():
    """(200) of an F lattice and (200) of its tetragonal child are two lines."""
    from rietx.report.layer2 import _chi2_read_beside

    less, data = _pair(1)
    more, _ = _pair(1)
    _fit(less, data, FREE)
    _fit(more, data, [*FREE, Y])
    assert _chi2_read_beside(less, more) != pytest.approx(_sum(less.result_), abs=1e-6)
    more.structure.phases[0].space_group = "F m 3 m"
    assert _chi2_read_beside(less, more) == pytest.approx(_sum(less.result_), rel=1e-12)


def test_a_fit_too_broad_for_the_others_windows_keeps_its_own():
    from rietx.report.layer2 import _chi2_read_beside

    broad, data = _pair(1)
    _fit(broad, data, FREE)
    narrow, _ = _pair(1)
    narrow.instrument.profile.x.value = 0.005
    _fit(narrow, data, ["phases.*.scale"])
    assert _chi2_read_beside(broad, narrow) == pytest.approx(_sum(broad.result_), rel=1e-12)


def test_a_trial_that_outgrows_the_windows_sizes_its_own():
    ref, data = _pair(1)
    _fit(ref, data, FREE)
    own = _windows(ref)
    trial = ref._trial(record=False, on_fit_windows=True)
    trial._pin(["instrument.profile.x"])
    trial.set_values({"instrument.profile.x": ref.instrument.profile.x.value * 12.0})
    r = trial._run_refit(data, "refit")
    assert r.stages[-1].window_refit_loss is not None
    assert trial._answer_windows is None
    assert not all(np.array_equal(a, b) for a, b in zip(_windows(trial), own, strict=True))


def test_evaluate_after_a_hand_edit_sizes_its_own_windows():
    """Only a trial is bound to a fit's windows, never the caller's evaluate()."""
    ref, data = _pair(1)
    _fit(ref, data, FREE)
    ref.instrument.profile.x.value *= 2.0
    edited = _sum(ref.evaluate(data))
    assert edited == _sum(_refinement(ref.structure, ref.instrument).evaluate(data))


@pytest.mark.slow
def test_compare_freed_does_not_read_a_window_edge_as_a_parameter():
    raw, read = [], []
    for seed in range(1, 7):
        fits = {}
        for closing in (None, CLOSING_WINDOW_TOL):
            less, data = _pair(seed)
            more, _ = _pair(seed)
            _fit(less, data, FREE, closing)
            _fit(more, data, [*FREE, Y], closing)
            fits[closing] = less, more
        less, more = fits[CLOSING_WINDOW_TOL]
        true = _sum(less.result_) - _sum(more.result_)
        less, more = fits[None]
        c = compare_freed(less, more)
        assert c.chi2_full == pytest.approx(_sum(more.result_), rel=1e-12)
        raw.append(_sum(less.result_) - _sum(more.result_) - true)
        read.append(c.chi2_restricted - c.chi2_full - true)
    print("raw", np.round(raw, 3), "read", np.round(read, 3))
    assert np.max(np.abs(read)) < 0.25
    assert np.max(np.abs(raw)) > 1.0          # what the shared windows remove


def test_the_order_of_two_costs_is_read_on_one_window_set():
    """``chi2_ordered`` allows 2 in χ², and a window edge can use them up.

    What the stage minimised comes back as the data χ² it is handed plus the
    rows the solver added: none here, and a restraint's below."""
    from rietx.report.layer2 import _chi2_ordered, _minimised_sum

    ref, data = _pair(1)
    result = _fit(ref, data, FREE)
    last = result.stages[-1]
    assert _minimised_sum(result, None) == 2.0 * last.cost_final
    assert _minimised_sum(result, 5000.0) == pytest.approx(5000.0, abs=1e-6)
    held = result.model_copy(deep=True)
    held.stages[-1].cost_final += 7.0         # 14 of restraint rows' squares
    assert _minimised_sum(held, 5000.0) == pytest.approx(5014.0, abs=1e-6)
    # own costs out of order by 3 in χ², the pair on one window set in order
    fuller = result.model_copy(deep=True)
    fuller.stages[-1].cost_final += 1.5
    y = np.asarray(result.y_obs) / np.asarray(result.sig())
    fuller.stages[-1].rwp = float(np.sqrt(2.0 * fuller.stages[-1].cost_final / (y @ y)))
    assert not _chi2_ordered(result, fuller)
    assert _chi2_ordered(result, fuller, (5000.0, 4999.0))
    assert not _chi2_ordered(result, fuller, (5000.0, 5005.0))


@pytest.mark.slow
def test_a_width_interval_ends_where_its_esd_says():
    """The profile of a well-determined width is quadratic, so its 95 % ends
    are 1.96 esd out.  On windows of their own the refits put them up to 0.6
    esd off and found χ² below a converged fit's."""
    for seed in (1, 2, 3):
        ref, data = _pair(seed)
        result = _fit(ref, data, FREE)
        row = next(p for p in result.parameters if p.path == "instrument.profile.x")
        interval = ref.profile_interval(data, row.path)
        ends = [(interval.lower - row.value) / row.stderr,
                (interval.upper - row.value) / row.stderr]
        print(seed, np.round(ends, 3), interval.n_refits, interval.fit_is_minimum)
        assert interval.fit_is_minimum
        assert ends == pytest.approx([-1.96, 1.96], abs=0.2)
