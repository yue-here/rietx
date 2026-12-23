"""WP-1343 — the magnetic peaks are broader, and the moment pays for it.

A phase's magnetic contribution is drawn with its own extra Lorentzian width,
refined as a term of that phase rather than of a second one.  What this file
holds is the four claims that make the term worth having, and each of them is
a way the shape could be wrong while every number still looked plausible:

1. **The two contributions are separable at the per-line intensity**, and
   every factor after the structure factor multiplies both.  The structure
   factors add to the bit; the intensities to rounding, because fp
   multiplication does not distribute — which is itself why the off state has
   to be a structural skip and not a coincidence of widths.
2. **The off state is a structural skip, not two floats agreeing.**  With both
   terms at their zero default the second frozen family is not built, no
   magnetic-width memo slot is ever populated, and ``phase_peaks`` reads
   ``_total_f2`` on one pass — the WP-1327 code path.  Asserted on **both**
   the gated compile (``moving_paths`` given, the two paths absent from it)
   and the ungated one (``moving_paths=None``), because those are two
   different reasons for the same skip and only one of them is a claim.
3. **The moment pays for a missing width, measurably.**  The synthetic round
   trip recovers a planted width and moment; the same pattern
   refined without the term returns the moment low by more than its esd and
   ``MAGNETIC_WIDTH_UNMODELLED`` fires naming the magnetic-only reflections.
   The control is the same pattern generated with **no** extra broadening,
   where the diagnostic must stay silent — a diagnostic that cannot fail
   confirms whatever you hoped.
4. **An unmeasurable width is named, not quoted.**  A k = 0 structure comes
   back with an esd larger than the value and
   ``MAGNETIC_WIDTH_UNMEASURED`` says so.

References
----------
Scherrer's law as the package already carries it
(``model/profiles/caglioti.py``), with the magnetic coherence length in place
of the crystallite size; Rodríguez-Carvajal, J. (1993). *Physica B* **192**,
55 — FullProf, where a separate magnetic phase is what carries its own size
and strain, and the route WP-1327 closed.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import numpy as np
import pytest
from pydantic import ValidationError

import rietx as rx
from rietx.help import PARAMETER_HELP
from rietx.model import compiled
from rietx.model.forward import MAGNETIC_SIZING_FLOOR, compile_model
from rietx.params.multi import SIZE_LAMBDA_POWER
from rietx.params.vector import ParameterTable
from rietx.report.magnetic import _classified_reflections, magnetic_width_findings
from rietx.report.schemas import (
    MAGNETIC_WIDTH_MOMENT_SHIFT_SIGMA,
    MAGNETIC_WIDTH_SIGMA,
)
from rietx.schemas.common import Parameter
from rietx.schemas.structure import Moment, Phase
from rietx.strategy.staged import (
    MAGNETIC_WIDTH_STAGE_PATHS,
    PLAN_INFO,
    PLAN_PRESETS,
)
from tests.test_magnetic import LAMBDA_CW, MNF2_BNS, MNF2_CELL, atom, cell

#: the size term used wherever a test needs the split path live
SIZE = 0.30


@pytest.fixture
def numpy_path():
    """The numpy builder, declared rather than inherited.

    A bit-identity claim is the numpy path's (root ``CLAUDE.md``, compiled
    tier rule 3); under the kernels an ``exp`` bounds it at 1e-13 relative,
    and which ``exp`` a kernel calls, the machine's C library or SLEEF's
    (the FCJ kernels on x86-64), moves the last bit, so a test
    that inherits it passes on one CI row and fails on the next
    (``tests/CLAUDE.md`` § Quoting numbers).
    """
    was = compiled.set_enabled(False)
    yield
    compiled.set_enabled(was)


def _mnf2(*, size=0.0, strain=0.0, moment=(0.0, 0.0, 4.6), magnetic=True):
    """MnF₂ under BNS 136.499, optionally with the two magnetic widths set."""
    ph = Phase(
        name="MnF2", space_group="P 42/m n m", cell=cell(*MNF2_CELL),
        atoms=[atom("Mn", "Mn", (0.0, 0.0, 0.0),
                    moment=None if not magnetic
                    else Moment.from_values(moment, "Mn2+", vary=True)),
               atom("F", "F", (0.3050, 0.3050, 0.0))],
        magnetic_symmetry=MNF2_BNS if magnetic else None)
    ph.scale.value = 1.0
    if size or strain:
        ph.magnetic_lor_size = Parameter(value=size, min=0.0, unit="deg",
                                         transform="softplus")
        ph.magnetic_lor_strain = Parameter(value=strain, min=0.0, unit="deg",
                                           transform="softplus")
    return ph


def _state(ph, *, moving=None, step=0.02, lo=8.0, hi=140.0, window_area_tol=None):
    st = rx.Structure(phases=[ph])
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)
    ins.profile.u.value, ins.profile.w.value = 0.05, 0.02
    ins.profile.x.value = 0.05
    tt = np.arange(lo, hi, step)
    pat = rx.PatternData(two_theta=tt.tolist(),
                         intensity=np.ones_like(tt).tolist())
    model = compile_model(st, ins, pat, mode="rietveld",
                          moving_paths=None if moving is None else set(moving),
                          window_area_tol=window_area_tol)
    table = ParameterTable(st, ins)
    return model, table, table.decode(table.x0())


# ===================================================== the schema and the table

def test_both_terms_default_to_exactly_off():
    ph = _mnf2()
    assert ph.magnetic_lor_size.value == 0.0
    assert ph.magnetic_lor_strain.value == 0.0
    for p in (ph.magnetic_lor_size, ph.magnetic_lor_strain):
        assert p.min == 0.0
        assert p.unit == "deg" and not p.vary


def test_a_nonzero_magnetic_width_needs_a_moment_block():
    """A width on a component that does not exist is a name nothing writes.

    WP-1076's trap, refused at the schema rather than ignored in the forward
    model: only a *non-zero* value, because the zero default is carried by
    every phase in the package.
    """
    plain = _mnf2(magnetic=False)
    assert plain.magnetic_lor_size.value == 0.0        # the default is fine

    for name in ("magnetic_lor_size", "magnetic_lor_strain"):
        with pytest.raises(ValidationError, match="declares no magnetic_symmetry"):
            plain.model_copy(deep=True).model_validate({
                **plain.model_dump(),
                name: {"value": 0.2, "min": 0.0, "transform": "softplus"}})
    # vary alone is refused too, at the same place
    with pytest.raises(ValidationError, match="declares no magnetic_symmetry"):
        Phase.model_validate({
            **plain.model_dump(),
            "magnetic_lor_size": {"value": 0.0, "vary": True, "min": 0.0,
                                  "transform": "softplus"}})


def test_the_paths_exist_only_on_a_phase_with_a_moment():
    """So no stage can free a term whose component is absent."""
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)
    mag = ParameterTable(rx.Structure(phases=[_mnf2()]), ins)
    plain = ParameterTable(rx.Structure(phases=[_mnf2(magnetic=False)]), ins)
    for name in ("magnetic_lor_size", "magnetic_lor_strain"):
        assert f"phases.0.{name}" in mag._paths
        assert f"phases.0.{name}" not in plain._paths


def test_a_non_magnetic_phase_gains_no_table_row_at_all():
    """The bit-identity claim one rank below the pattern: an ordinary fit's
    parameter table is the table it was, entry for entry."""
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)
    plain = ParameterTable(rx.Structure(phases=[_mnf2(magnetic=False)]), ins)
    assert not [e.path for e in plain.entries if "magnetic_lor" in e.path]


def test_the_size_term_carries_one_power_of_lambda():
    """WP-1131's invariant: a size coefficient is (180/π)·K·λ/L, so one
    magnetic domain needs coefficients in the ratio λ₂/λ₁ across two
    patterns.  Its strain partner is λ-free and must **not** be listed."""
    assert SIZE_LAMBDA_POWER["magnetic_lor_size"] == 1.0
    assert "magnetic_lor_strain" not in SIZE_LAMBDA_POWER


def test_a_joint_fit_converts_the_shared_magnetic_size_between_wavelengths():
    """The two-pattern test WP-1343's joint task asks for: a
    shared magnetic size column lands on each pattern's own coefficient."""
    from rietx.params.multi import SharingMap, size_value_scales

    st = rx.Structure(phases=[_mnf2(size=0.2)])
    a = rx.Instrument.constant_wavelength_neutron(2.4)
    b = rx.Instrument.constant_wavelength_neutron(1.2)
    scales = size_value_scales(st, [a, b], SharingMap())
    assert scales[0] == {}                       # pattern 0 carries the column
    assert scales[1]["phases.0.magnetic_lor_size"] == pytest.approx(1.2 / 2.4)
    assert scales[1]["phases.0.lor_size"] == pytest.approx(1.2 / 2.4)
    # and a phase with no moment contributes no such path, because no table
    # would hold it
    plain = rx.Structure(phases=[_mnf2(magnetic=False)])
    assert "phases.0.magnetic_lor_size" not in size_value_scales(
        plain, [a, b], SharingMap())[1]


# ================================================ the off state is a code path

@pytest.mark.parametrize("moving", [None, ["phases.0.scale"]],
                         ids=["ungated", "gated"])
def test_at_the_default_no_second_family_is_built(moving):
    """**Bit-identity as the same code path, on both gate readings.**

    ``moving=None`` is the *ungated* compile — the public ``compile_model``, a
    plot, a replay — and ``moving=["phases.0.scale"]`` the *gated* one, a
    stage that made its claim and did not name either width.  Both must skip:
    the skip is read off the two **values** plus ``moving_paths`` when it is
    given, which is deliberately not ``skip_extinction``'s rule (that one
    needs the claim, because *its* off state is "evaluate anyway").

    What is asserted is the path, not the numbers: no second family, no
    ``f2mag``/``widths_mag`` memo slot ever populated — so the magnetic term
    arrived through ``_total_f2`` on the single pass WP-1327 built — and
    ``phase_peaks(component=1)`` refused by name.
    """
    model, table, values = _state(_mnf2(), moving=moving)
    cp = model.phases[0]
    assert cp.magnetic is not None                       # it *is* magnetic
    assert cp.batch_mag is None and cp.win_mag is None and cp.fcj_n_mag is None
    assert not model.mag_split(0)

    model.evaluate(values)
    assert set(cp.scalar_cache) == {"cell", "f2", "aniso", "pos", "widths",
                                    "lp", "abs"}, sorted(cp.scalar_cache)
    with pytest.raises(ValueError, match="second frozen family was not built"):
        model.phase_peaks(0, values, component=1)


def test_the_gated_and_ungated_off_states_are_bit_identical(numpy_path):
    """Two reasons for one skip, and the same doubles out of both — on the
    numpy path, where bit-identity is the claim."""
    a = _state(_mnf2(), moving=None)
    b = _state(_mnf2(), moving=["phases.0.scale", "instrument.profile.u"])
    ya = np.asarray(a[0].evaluate(a[2]), dtype=np.float64)
    yb = np.asarray(b[0].evaluate(b[2]), dtype=np.float64)
    assert hashlib.sha256(ya.tobytes()).hexdigest() == \
        hashlib.sha256(yb.tobytes()).hexdigest()


def test_naming_a_width_in_moving_paths_builds_the_family_from_zero():
    """The sizing rule: ``moving_paths``, never ``free_paths``, and floored so
    a term freed *from* zero is not drawn on windows that clip its own tails
    (:data:`~rietx.model.forward.MAGNETIC_SIZING_FLOOR`, the twin of
    ``AXIAL_SIZING_FLOOR``)."""
    model, _t, _v = _state(_mnf2(), moving=["phases.0.magnetic_lor_size"])
    cp = model.phases[0]
    assert model.mag_split(0) and cp.batch_mag is not None
    wide = cp.win_mag[0, :, 1] - cp.win_mag[0, :, 0]
    narrow = cp.win[0, :, 1] - cp.win[0, :, 0]
    # the rows the family covers: (2 0 0) and (0 0 2) are forbidden by the
    # magnetic group and carry no magnetic window at all
    live = (narrow > 0) & cp.mag_rows
    assert live.sum() == (narrow > 0).sum() - 2
    assert np.all(wide[live] > narrow[live]), "the family was sized at zero"
    assert MAGNETIC_SIZING_FLOOR > 0.0


@pytest.mark.parametrize("size", [0.05, SIZE])
def test_magnetic_width_pattern_does_not_depend_on_the_free_set(size):
    """#774, magnetic twin: a width below ``MAGNETIC_SIZING_FLOOR`` (0.1) is
    floored by value, so freeing it does not change the windows or the
    pattern; above the floor (SIZE) nothing moved either way."""
    y = []
    for moving in (["phases.0.scale"], ["phases.0.magnetic_lor_size"]):
        model, _t, v = _state(_mnf2(size=size), moving=moving)
        y.append(np.asarray(model.evaluate(v), dtype=np.float64))
    assert np.max(np.abs(y[0] - y[1])) <= 1e-12 * np.max(y[0])


def test_a_nonzero_value_builds_the_family_even_with_no_claim():
    """A converged fit replayed through the public ``compile_model`` draws the
    width it converged to; only the *off* state is skipped."""
    model, _t, _v = _state(_mnf2(size=SIZE), moving=None)
    assert model.mag_split(0)


# ============================================ separability, and what follows it

def test_the_two_components_sum_to_the_unsplit_intensity():
    """f2 and f2_mag separable through ``phase_peaks`` — and the identity that
    says every later factor multiplies both: the March multiplier, the line
    weight, Lp, extinction, absorption and roughness are functions of (line,
    reflection) and of nothing about *which* contribution they scale.

    The **structure factors** add to the bit, which is the separability claim
    proper.  The per-line intensities agree only to rounding, and that is
    arithmetic rather than a leak: the split evaluates s·M·f_N·w·Lp +
    s·M·f_m·w·Lp where the unsplit evaluates s·M·(f_N + f_m)·w·Lp, and fp
    multiplication does not distribute exactly.  It is also the whole reason
    the off state is a *structural* skip: at equal widths the split draw would
    still not be bit-identical, so the family must not be built.
    """
    split, _t, v = _state(_mnf2(size=SIZE), moving=None)
    plain, _t2, v2 = _state(_mnf2(), moving=None)
    cp = split.phases[0]
    d = np.asarray(cp.reflections.d)
    cellv = tuple(v[f"phases.0.cell.{k}"] for k in
                  ("a", "b", "c", "alpha", "beta", "gamma"))
    f_n = np.asarray(split._nuclear_f2(0, d, v, cellv))
    f_m = np.asarray(split._magnetic_f2(0, d, v, cellv))
    total = np.asarray(split._total_f2(0, d, v, cellv))
    assert np.array_equal(f_n + f_m, total)

    n = split.phase_peaks(0, v, component=0)
    m = split.phase_peaks(0, v, component=1)
    whole = plain.phase_peaks(0, v2)
    for il in range(len(whole)):
        got = np.asarray(n[il][3]) + np.asarray(m[il][3])
        want = np.asarray(whole[il][3])
        assert np.allclose(got, want, rtol=1e-14, atol=0.0), il


def test_only_the_magnetic_component_carries_the_extra_width(numpy_path):
    """The composition law is the package's own — Lorentzian FWHMs add — so
    the magnetic component's width is ``x + lor_size + magnetic_lor_size``
    fed to the same ``lorentzian_fwhm``, and the nuclear component keeps the
    width it had."""
    from rietx.model.profiles.caglioti import lorentzian_fwhm
    from rietx.model.profiles.pseudovoigt import tch_gamma_eta

    split, _t, v = _state(_mnf2(size=SIZE), moving=None)
    plain, _t2, v2 = _state(_mnf2(), moving=None)
    n = split.phase_peaks(0, v, component=0)
    m = split.phase_peaks(0, v, component=1)
    whole = plain.phase_peaks(0, v2)
    # the nuclear component is untouched
    assert np.array_equal(np.asarray(n[0][1]), np.asarray(whole[0][1]))
    # and the magnetic one is the same law with the coefficient added
    cp = split.phases[0]
    tt = cp.reflections.two_theta(
        tuple(v[f"phases.0.cell.{k}"] for k in
              ("a", "b", "c", "alpha", "beta", "gamma")), LAMBDA_CW)
    theta = 0.5 * tt
    from rietx.model.profiles.caglioti import gaussian_fwhm
    g = gaussian_fwhm(theta, v["instrument.profile.u"],
                      v["instrument.profile.v"], v["instrument.profile.w"],
                      v["phases.0.gauss_size"], v["phases.0.gauss_strain"])
    lo = lorentzian_fwhm(theta, v["instrument.profile.x"] + SIZE,
                         v["instrument.profile.y"], 0.0)
    want, _eta = tch_gamma_eta(g, lo)
    assert np.allclose(np.asarray(m[0][1]), np.asarray(want), rtol=0, atol=0)


def test_structure_intensity_partition_includes_the_magnetic_component():
    """A bare ``phase_peaks(ip, values)`` in
    ``structure_intensity_partition`` would draw only the nuclear component
    under ``mag_split``, while its own ``I_calc`` reads ``_total_f2`` -- the
    nuclear-plus-magnetic total.  A magnetically-allowed-only reflection
    (``_classified_reflections``' ``mag`` set) has an exactly-zero nuclear
    structure factor by construction, so its ``w_calc`` would be identically
    0 and its ratio NaN -- the reflection table's failure, one caller over.

    Positive arm: with the observations set to the model's own noiseless
    prediction (which already includes both components,
    ``_phase_component_scalar``/``_phase_component_batched``), every
    reflection with any calculated weight, nuclear or magnetic-only, must
    come back finite and close to a ratio of 1.
    """
    model, _t, v = _state(_mnf2(strain=0.15), moving=None)
    assert model.mag_split(0)
    model.y_obs[:] = np.asarray(model.evaluate(v), dtype=np.float64)

    i_obs, i_calc = model.structure_intensity_partition(v)[0]
    _ip, mag_rows, nuc_rows, _pos, _fwhm = next(iter(
        _classified_reflections(model, v)))
    assert len(mag_rows) and len(nuc_rows)

    live = np.isfinite(i_calc)
    assert np.all(live[nuc_rows]), "nuclear-only reflections should be live regardless"
    assert np.all(live[mag_rows]), \
        "magnetic-only reflections still NaN: the magnetic component is not being drawn"
    ratio = i_obs[live] / i_calc[live]
    assert np.allclose(ratio, 1.0, atol=0.05), ratio


def test_layer1_and_the_texture_partition_see_the_magnetic_component():
    """Review item 4.  Both read ``DerivativeBases`` beside its peaks, and
    ``entries`` walks the nuclear planes only — so on a split phase a
    magnetic-only reflection (nuclear |F|² exactly zero) had **zero**
    amplitude in Layer 1's region basis and zero weight in the texture
    partition, and its misfit went to whatever nuclear template was left.
    ``component_entries`` walks both, as the column builders do."""
    from rietx.report.layer1 import _region_columns
    from rietx.report.texture import _extracted_corrections

    model, _t, v = _state(_mnf2(strain=0.15), moving=None)
    assert model.mag_split(0)
    _ip, mag_rows, _nuc, pos, fwhm = next(iter(_classified_reflections(model, v)))
    assert len(mag_rows)
    bases = model.derivative_bases(v)
    for k in mag_rows:
        lo, hi = pos[k] - 0.25 * fwhm[k], pos[k] + 0.25 * fwhm[k]
        cols, _idx, _tt, _w, n_refl = _region_columns(model, bases, lo, hi)
        assert n_refl and np.abs(cols[0]).max() > 0.0, k
    # the rows cover exactly what the model draws: Σ I·Ω over every component
    # is the Bragg part of the evaluated pattern
    drawn = np.zeros_like(model.tt)
    for rows, peaks in bases.component_entries(0):
        for (il, k, i0, i1, omega, *_r) in rows:
            drawn[i0:i1] += peaks[il][3][k] * omega
    bragg = (np.asarray(model.evaluate(v), dtype=np.float64)
             - np.asarray(model.background(v), dtype=np.float64))
    assert np.allclose(drawn, bragg, rtol=1e-9, atol=1e-9 * bragg.max())

    model.y_obs[:] = np.asarray(model.evaluate(v), dtype=np.float64)
    f, w = _extracted_corrections(model, v)[0]
    assert np.all(w[mag_rows] > 0.0)
    assert np.allclose(f[mag_rows], 1.0, atol=1e-6)


@pytest.mark.parametrize("kernels", [False, True], ids=["numpy", "compiled"])
def test_the_scalar_and_batched_draws_agree_on_the_split_path(kernels):
    """The per-reflection loop is the oracle every batched claim is measured
    against, and it must walk the components in the same order.

    Each tier at its own bar, declared rather than inherited: the numpy
    builder to the bit, the compiled one to 1e-13 relative, the bar an ``exp``
    in the kernel sets (root ``CLAUDE.md``, compiled tier rule 3).  Inherited,
    this was bit-identity under the kernels and failed on the CI rows whose
    C library rounds one ``exp`` differently (1.24e-16 relative, Linux x86_64).
    From ``rietx-kernels`` 1.2.0 the FCJ kernels' SLEEF ``exp`` does so on x86-64.
    """
    if kernels and not compiled.available():
        pytest.skip("the rietx-kernels wheel did not load here: "
                    f"{compiled.unavailable()}")
    was = compiled.set_enabled(kernels)
    try:
        model, _t, v = _state(_mnf2(size=SIZE), moving=None)
        a = np.asarray(model._phase_component_scalar(0, v), dtype=np.float64)
        b = np.asarray(model._phase_component_batched(0, v), dtype=np.float64)
    finally:
        compiled.set_enabled(was)
    if kernels:
        # relative to the pattern's scale, as ``test_compiled_kernels`` does
        assert np.abs(b - a).max() / np.abs(a).max() < 1e-13
    else:
        assert np.array_equal(a, b)


def test_extinction_reads_the_total_structure_factor_on_both_components():
    """The attenuation is of the reflection, and the reflection is whatever
    the crystal diffracts — the reading ``_total_f2`` already states.  With
    ``extinction`` freed the chain is live on both passes and the split draw
    still sums to the unsplit one."""
    ph = _mnf2(size=SIZE)
    ph.extinction = Parameter(value=2e-4, min=0.0, transform="softplus")
    plain = _mnf2()
    plain.extinction = Parameter(value=2e-4, min=0.0, transform="softplus")
    split, _t, v = _state(ph, moving=["phases.0.extinction"])
    whole, _t2, v2 = _state(plain, moving=["phases.0.extinction"])
    assert not split.phases[0].skip_extinction
    n = split.phase_peaks(0, v, component=0)
    m = split.phase_peaks(0, v, component=1)
    w = whole.phase_peaks(0, v2)
    got = np.asarray(n[0][3]) + np.asarray(m[0][3])
    assert np.allclose(got, np.asarray(w[0][3]), rtol=1e-12, atol=0.0)


def test_the_magnetic_component_is_broader_where_it_is_magnetic():
    """The point of the whole rung: intensity moves out of the magnetic peaks'
    centres and into their tails, and the nuclear peaks do not move."""
    split, _t, v = _state(_mnf2(size=SIZE), moving=None)
    plain, _t2, v2 = _state(_mnf2(), moving=None)
    ys = np.asarray(split.evaluate(v))
    yp = np.asarray(plain.evaluate(v2))
    tt = np.asarray(split.tt)
    for ip, mag, nuc, pos, fwhm in _classified_reflections(split, v):
        assert len(mag) and len(nuc)
        # a magnetic-only reflection loses its centre
        k = mag[int(np.argmax([fwhm[j] * 0 + 1 for j in mag]))]
        centre = np.abs(tt - pos[k]) <= 0.2 * fwhm[k]
        assert ys[centre].sum() < yp[centre].sum()
        break


# ================================================ the solver-side refusal

def test_a_free_width_against_an_unclaimed_compile_is_refused_by_name():
    """The one hazard the value-based gate creates, closed loudly rather than
    left to be discovered: the parameter would reach no residual row and its
    column would be identically zero (WP-1070's class of bug)."""
    from rietx.optimize.least_squares import run_least_squares

    st = rx.Structure(phases=[_mnf2()])
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)
    tt = np.arange(8.0, 140.0, 0.05)
    pat = rx.PatternData(two_theta=tt.tolist(),
                         intensity=np.ones_like(tt).tolist())
    model = compile_model(st, ins, pat, mode="rietveld")   # no claim
    table = ParameterTable(st, ins)
    table.set_vary(["phases.0.magnetic_lor_size"], True)
    with pytest.raises(ValueError, match="compiled without the magnetic"):
        run_least_squares(model, table, max_iter=1)


def _neutron_data(ph, ins):
    tt = np.arange(8.0, 140.0, 0.1)
    blank = rx.PatternData(two_theta=tt.tolist(),
                           intensity=np.zeros_like(tt).tolist())
    y = np.asarray(rx.Refinement(rx.Structure(phases=[ph]),
                                 ins.model_copy(deep=True)).predict(blank))
    return rx.PatternData(two_theta=tt.tolist(), intensity=(y + 1.0).tolist())


def test_an_x_ray_histogram_force_fixes_the_width_it_cannot_draw():
    """Review item 5, first half: on an X-ray source the magnetic term is
    never drawn, so the width is a dead column and the table force-fixes it
    (WP-1073) rather than letting the preset reach the unclaimed-compile
    refusal, whose advice ``fit`` has already taken."""
    ph = _mnf2()
    ph.scale.value = 0.02
    ins = rx.Instrument.debye_scherrer(wavelength=1.5406)
    table = ParameterTable(rx.Structure(phases=[ph]), ins)
    rows = {e.path: e for e in table.entries}
    for name in ("magnetic_lor_size", "magnetic_lor_strain"):
        assert rows[f"phases.0.{name}"].locked, name
    # and the neutron table leaves them freeable
    neu = ParameterTable(rx.Structure(phases=[_mnf2()]),
                         rx.Instrument.constant_wavelength_neutron(LAMBDA_CW))
    assert not {e.path: e for e in neu.entries}[
        "phases.0.magnetic_lor_size"].locked

    data = _neutron_data(ph, ins)
    ref = rx.Refinement(rx.Structure(phases=[_mnf2()]), ins.model_copy(deep=True))
    ref.structure.phases[0].scale.value = 0.02
    res = ref.fit(data, plan=PLAN_PRESETS["magnetic_width"]())
    assert not any("magnetic_lor" in p.path for p in res.parameters)


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_an_intensity_model_force_fixes_the_width(mode):
    """Review item 5, second half: Le Bail and Pawley never split the draw, so
    ``mode_fixed_path`` drops the width beside the moment it broadens."""
    from rietx.refine import mode_fixed_path

    for name in ("magnetic_lor_size", "magnetic_lor_strain"):
        assert mode_fixed_path(f"phases.0.{name}", mode)
        assert not mode_fixed_path(f"phases.0.{name}", "rietveld")
    ph = _mnf2()
    ph.scale.value = 0.02
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)
    ins.profile.u.value, ins.profile.w.value = 0.05, 0.03
    data = _neutron_data(ph, ins)
    ref = rx.Refinement(rx.Structure(phases=[_mnf2()]), ins.model_copy(deep=True))
    res = ref.fit(data, mode=mode, plan=rx.RefinementPlan(stages=[rx.Stage(
        "widths", ["instrument.profile.w", "phases.*.magnetic_lor_size"])]))
    assert not any("magnetic_lor" in p.path for p in res.parameters)


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_an_intensity_model_never_seeds_a_width_it_force_fixes(mode):
    """Round 2, item 1: the stage runner used to seed ``freed`` *before*
    dropping the paths the mode force-fixes.  The preset's step 2 then seeded
    both widths to 0.05° under Le Bail or Pawley, unrefined, and the next
    Rietveld fit's "widths held at zero" step drew them split at 0.05°.  The
    preset seeds nothing since WP-1938, so a stage carrying the old seed is
    what still reaches the runner's order."""
    ph = _mnf2()
    ph.scale.value = 0.02
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)
    ins.profile.u.value, ins.profile.w.value = 0.05, 0.03
    data = _neutron_data(ph, ins)
    ref = rx.Refinement(rx.Structure(phases=[_mnf2()]), ins.model_copy(deep=True))
    res = ref.fit(data, mode=mode, plan=rx.RefinementPlan(stages=[rx.Stage(
        "magnetic_width", list(MAGNETIC_WIDTH_STAGE_PATHS[1]), seed=0.05)]))
    out = ref.structure.phases[0]
    assert (out.magnetic_lor_size.value, out.magnetic_lor_strain.value) == (
        0.0, 0.0)
    assert not any("magnetic_lor" in p.path for p in res.parameters)


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_the_ordering_check_is_silent_where_the_mode_frees_neither(mode):
    """Round 2, item 2: outside Rietveld the moment (an ``.atoms.`` path) and
    the widths are both force-fixed, so a stage naming both frees neither and
    the confound cannot happen — yet the check asked ``set_vary``'s matcher
    alone, one filter short of what the stage runner frees."""
    ph = _mnf2()
    ph.scale.value = 0.02
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)
    ins.profile.u.value, ins.profile.w.value = 0.05, 0.03
    data = _neutron_data(ph, ins)
    ref = rx.Refinement(rx.Structure(phases=[_mnf2()]), ins.model_copy(deep=True))
    res = ref.fit(data, mode=mode, plan=rx.RefinementPlan(stages=[rx.Stage(
        "everything", ["instrument.profile.w", "phases.*.atoms.*.moment.dof*",
                       "phases.*.magnetic_lor_size"])]))
    freed = {p.path for p in res.parameters}
    assert not any("magnetic_lor" in p or ".moment." in p for p in freed)
    assert not any(d.code == "STAGE_FREES_MAGNETIC_WIDTH_WITH_MOMENT"
                   for d in res.diagnostics)
    # the control: the same stage list, read for a Rietveld fit, is the confound
    from rietx.refine import _stage_order_diagnostics
    table = ParameterTable(rx.Structure(phases=[_mnf2()]), ins)
    table.set_vary(["*"], False)
    plan = rx.RefinementPlan(stages=[rx.Stage(
        "everything", ["phases.*.atoms.*.moment.dof*",
                       "phases.*.magnetic_lor_size"])])
    assert [d.code for d in _stage_order_diagnostics(plan, table, "rietveld")] == [
        "STAGE_FREES_MAGNETIC_WIDTH_WITH_MOMENT"]
    assert _stage_order_diagnostics(plan, table, mode) == []
    # and ``mode`` has no default: a caller that leaves it out would read a
    # Le Bail plan as Rietveld and bring the false report back silently
    import inspect
    param = inspect.signature(_stage_order_diagnostics).parameters["mode"]
    assert param.default is inspect.Parameter.empty


@pytest.mark.parametrize("pawley", [0, 1])
def test_a_width_tied_across_a_pawley_phase_refines_on_the_other(pawley):
    """Issue #2512: one magnetic width shared by a Rietveld phase and a phase
    refined by Pawley.  The Pawley phase draws no magnetic component, so its
    half of the tie reaches no row, and the tie is legal: the fit raised,
    advising a recompile that ``fit`` had already done.  The width and its esd
    are the ones the Rietveld phase gives alone."""
    def phases(size, moment):
        out = [_mnf2(size=size, moment=(0.0, 0.0, moment)) for _ in range(2)]
        for axis, value in (("a", 5.6), ("b", 5.6), ("c", 3.9)):
            getattr(out[1].cell, axis).value = value
        for ph, name in zip(out, "AB", strict=True):
            ph.name, ph.scale.value = name, 0.02
        return out

    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)
    ins.profile.u.value, ins.profile.w.value = 0.05, 0.03
    tt = np.arange(8.0, 140.0, 0.1)
    blank = rx.PatternData(two_theta=tt.tolist(),
                           intensity=np.zeros_like(tt).tolist())
    y = np.asarray(rx.Refinement(rx.Structure(phases=phases(0.22, 4.6)),
                                 ins.model_copy(deep=True)).predict(blank)) + 5.0
    y = y + np.random.default_rng(7).normal(size=y.size) * np.sqrt(y)
    data = rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist())
    live = f"phases.{1 - pawley}.magnetic_lor_size"

    def fit(tied):
        start = phases(0.0, 4.0)
        start[pawley].intensities = "pawley"
        ref = rx.Refinement(rx.Structure(phases=start), ins.model_copy(deep=True))
        if tied:
            ref.tie_equal(["phases.*.magnetic_lor_size"])
        res = ref.fit(data, telemetry=False, plan=rx.RefinementPlan(stages=[
            rx.Stage("scale", ["phases.*.scale", "instrument.background.c*"]),
            rx.Stage("moment", ["phases.*.atoms.*.moment.dof*"]),
            rx.Stage("widths", ["phases.*.magnetic_lor_size" if tied else live])]))
        return {p.path: p for p in res.parameters}[live]

    tied, alone = fit(True), fit(False)
    assert abs(alone.value - 0.22) < 4 * alone.stderr
    assert tied.value == pytest.approx(alone.value, abs=1e-3 * alone.stderr)
    assert tied.stderr == pytest.approx(alone.stderr, rel=1e-6)


def test_a_width_free_on_a_pawley_phase_alone_is_still_refused():
    """The refusal's other arm: with nothing else on the column, the width of a
    phase that draws no magnetic component is a zero column, and the message
    does not advise a recompile, which could not help."""
    from rietx.optimize.least_squares import _check_magnetic_width_compiled

    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)
    structure = rx.Structure(phases=[_mnf2()])
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    table.set_vary(["phases.0.magnetic_lor_size"], True)
    model = compile_model(structure, ins, _neutron_data(_mnf2(), ins), mode="pawley",
                          moving_paths=set(table.moving_paths))
    with pytest.raises(ValueError, match="intensities are extracted"):
        _check_magnetic_width_compiled(model, table)


# ================================================ the staging rule

def test_the_preset_is_the_three_step_order():
    plan = PLAN_PRESETS["magnetic_width"]()
    assert [s.name for s in plan.stages] == ["moment", "magnetic_width",
                                             "moment_and_width"]
    assert plan.stages[0].turn_on == list(MAGNETIC_WIDTH_STAGE_PATHS[0])
    # step 1: the moment, with the widths absent from the free list
    assert not any("magnetic_lor" in g for g in plan.stages[0].turn_on)
    # step 2: **both** widths, freed from their zero floor.  Both, because
    # which of the two carries the effect is a property of the dataset, so a
    # size-only step would be blind to an excess that grows with angle.
    assert plan.stages[1].turn_on == ["phases.*.magnetic_lor_size",
                                      "phases.*.magnetic_lor_strain"]
    # step 3: both
    assert any("moment.dof" in g for g in plan.stages[2].turn_on)
    assert any("magnetic_lor" in g for g in plan.stages[2].turn_on)
    # no step seeds (WP-1938): a width's column at 0 is its physical one
    assert [s.seed for s in plan.stages] == [0.0, 0.0, 0.0]


#: Issue #609: the preset's texts said step 2 holds the moment.  Staging is
#: cumulative, so it refines there; no authored sentence may say otherwise.
_HOLD_CLAIM = re.compile(r"moment held|hold(?:s|ing)? the moment|moment is held"
                         r"|with the moment\s+held", re.IGNORECASE)


def test_the_preset_refines_the_moment_in_its_width_stage_and_says_so():
    """Issue #609, both halves.  The runner: step 2's free set carries the
    moment beside the two widths (staging is cumulative), the same set the
    last stage frees.  The text: the preset's own description and docstring say
    so, rather than that the moment is held."""
    ph = _mnf2(size=SIZE)
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)
    ph.scale.value = 0.02
    tt = np.arange(8.0, 140.0, 0.1)
    blank = rx.PatternData(two_theta=tt.tolist(),
                           intensity=np.zeros_like(tt).tolist())
    y = np.asarray(rx.Refinement(rx.Structure(phases=[ph]),
                                 ins.model_copy(deep=True)).predict(blank)) + 20.0
    data = rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist())
    start = _mnf2(moment=(0.0, 0.0, 4.0))
    start.scale.value = 0.02
    starts: dict = {}
    moment = "phases.0.atoms.0.moment.dof0"

    def on_event(event):
        if event["kind"] == "stage_start":
            starts[event["data"]["stage"]] = event["data"]["free_paths"]

    res = rx.Refinement(rx.Structure(phases=[start]), ins).fit(
        data, plan="magnetic_width", events=on_event)
    assert moment in starts["magnetic_width"]
    assert "phases.0.magnetic_lor_size" in starts["magnetic_width"]
    assert sorted(starts["magnetic_width"]) == sorted(starts["moment_and_width"])
    rung = {s.name: s for s in res.stages}
    assert moment not in rung["magnetic_width"].freed   # first freed in step 1
    # the authored texts
    assert not _HOLD_CLAIM.search(PLAN_INFO["magnetic_width"].description)
    assert not _HOLD_CLAIM.search(rx.RefinementPlan.magnetic_width.__doc__)
    # the parameter's own help said "hold the moment" until #1841; the old
    # pattern missed that form, so both the widened pattern and the entry are pinned
    assert _HOLD_CLAIM.search("step 2 will hold the moment at its start")
    assert not _HOLD_CLAIM.search(PARAMETER_HELP["phases.*.magnetic_lor_size"].description)
    assert "cumulative" in PLAN_INFO["magnetic_width"].description


def test_a_plan_that_frees_the_width_beside_a_cold_moment_is_reported():
    """`STAGE_FREES_MAGNETIC_WIDTH_WITH_MOMENT`, and it arrives **before the
    first stage runs** — the confound is made by the stage list, so a report
    after the answer it spoiled would be too late."""
    from rietx.refine import _stage_order_diagnostics

    st = rx.Structure(phases=[_mnf2()])
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)
    table = ParameterTable(st, ins)
    table.set_vary(["*"], False)      # as ``fit`` prepares it: nothing free yet
    bad = rx.RefinementPlan(stages=[rx.Stage(
        "everything", ["phases.*.atoms.*.moment.dof*",
                       "phases.*.magnetic_lor_size", "phases.*.scale"])])
    got = _stage_order_diagnostics(bad, table, "rietveld")
    assert [d.code for d in got] == ["STAGE_FREES_MAGNETIC_WIDTH_WITH_MOMENT"]
    assert "phases.0.magnetic_lor_size" in got[0].where
    assert "magnetic_width" in got[0].suggestion
    assert not _HOLD_CLAIM.search(got[0].suggestion)       # issue #609
    # the preset itself is silent, and so is a width freed after the moment
    assert not _stage_order_diagnostics(PLAN_PRESETS["magnetic_width"](), table,
                                    "rietveld")


def test_a_held_moment_is_not_counted_as_freed_by_the_ordering_check():
    """The check asks the table which rows a stage frees, and a **held** row
    is one ``set_vary`` never frees (WP-1435).  A restated filter at the call
    site left the hold out and reported a stage that freed no moment at all
    (review item 2) — so the answer here is ``set_vary``'s own, compared
    against what the stage runner then actually frees."""
    from rietx.refine import _stage_order_diagnostics

    st = rx.Structure(phases=[_mnf2()])
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)
    table = ParameterTable(st, ins)
    table.set_vary(["*"], False)
    moments = [e.path for e in table.entries if ".moment.dof" in e.path]
    assert moments and table.set_held(moments, True)
    stage = rx.Stage("everything", ["phases.*.atoms.*.moment.dof*",
                                    "phases.*.magnetic_lor_size"])
    assert _stage_order_diagnostics(
        rx.RefinementPlan(stages=[stage]), table, "rietveld") == []
    # the dry run is the stage runner's answer, row for row
    assert table.would_free(stage.turn_on) == ["phases.0.magnetic_lor_size"]
    assert table.set_vary(stage.turn_on, True) == ["phases.0.magnetic_lor_size"]


def test_a_moment_already_free_is_not_a_first_freeing():
    """``run_stage`` restores the working state's free set, and a moment that
    set carries has had its own stage.  Seeded from nothing, the check read
    step 3 of its own prescribed order as a cold start (review item 3); seeded
    from ``table.free_paths`` it stays silent there and still fires where the
    moment really is cold."""
    from rietx.refine import _stage_order_diagnostics

    st = rx.Structure(phases=[_mnf2()])
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)
    table = ParameterTable(st, ins)
    step3 = rx.RefinementPlan(stages=[PLAN_PRESETS["magnetic_width"]().stages[2]])
    table.set_vary(["*"], False)
    cold = _stage_order_diagnostics(step3, table, "rietveld")
    assert [d.code for d in cold] == ["STAGE_FREES_MAGNETIC_WIDTH_WITH_MOMENT"]
    table.set_vary(["phases.*.atoms.*.moment.dof*"], True)
    assert _stage_order_diagnostics(step3, table, "rietveld") == []


def test_a_warm_refit_of_a_measured_width_is_not_a_cold_start():
    """A converged fit refit in one stage that frees the moment and the width
    together is the order's own third step, and the width it starts from is not
    zero.  The plan alone could not tell (``fit`` hands the check a table with
    everything held), and the warning described a cold start to a caller whose
    model had converged.  The same plan on a model whose width is still zero is
    the cold start, and is still reported."""
    from rietx.refine import _stage_order_diagnostics

    both = rx.RefinementPlan(stages=[rx.Stage(
        "both", ["phases.*.atoms.*.moment.dof*", "phases.*.magnetic_lor_size",
                 "phases.*.scale"])])
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)

    def table_for(width: float):
        phase = _mnf2()
        phase.magnetic_lor_size.value = width
        table = ParameterTable(rx.Structure(phases=[phase]), ins)
        table.set_vary(["*"], False)
        return table

    assert [d.code for d in _stage_order_diagnostics(
        both, table_for(0.0), "rietveld")] == [
            "STAGE_FREES_MAGNETIC_WIDTH_WITH_MOMENT"]
    assert _stage_order_diagnostics(both, table_for(0.3), "rietveld") == []


def test_the_ordering_check_is_silent_on_a_plan_with_no_magnetic_width():
    from rietx.refine import _stage_order_diagnostics

    st = rx.Structure(phases=[_mnf2()])
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)
    table = ParameterTable(st, ins)
    for name in PLAN_PRESETS:
        if name in ("pawley_default",):
            continue
        assert not _stage_order_diagnostics(PLAN_PRESETS[name](), table,
                                            "rietveld"), name


# ================================================ the diagnostic's classifier

def test_the_magnetic_only_set_is_read_off_the_intensity_not_the_mask():
    """The correction the k ≠ 0 case forced.

    ``CompiledPhase.nuclear_mask`` marks only the rows a k = 0 magnetic
    group's absences *added*.  On a supercell the strong magnetic reflections
    are in the child group's own list with the mask at 1.0 and ⟨|F_N|²⟩
    exactly zero, because the nuclear atoms still carry the parent's
    translation — so a classifier reading the mask would have measured the
    statistic on the wrong reflections in the very case the term exists for.
    Asserted here on MnF₂, where both kinds are present.
    """
    model, _t, v = _state(_mnf2(), moving=None)
    cp = model.phases[0]
    d = np.asarray(cp.reflections.d)
    cellv = tuple(v[f"phases.0.cell.{k}"] for k in
                  ("a", "b", "c", "alpha", "beta", "gamma"))
    f_nuc = np.asarray(model._nuclear_f2(0, d, v, cellv))
    for ip, mag, nuc, pos, fwhm in _classified_reflections(model, v):
        assert len(mag) >= 2 and len(nuc) >= 2
        # every row called magnetic-only really has no nuclear intensity …
        assert np.all(f_nuc[mag] == 0.0)
        # … and the set is a superset of the masked rows, never equal to it by
        # construction
        # every *masked* row that carries any magnetic intensity at all is in
        # the set — a magnetically allowed lattice point where |F_perp|^2
        # happens to vanish too (the moment parallel to Q) is in neither, and
        # that is why the mask alone is not the classifier in either direction
        f_m = np.asarray(model._magnetic_f2(0, d, v, cellv))
        masked = set(np.nonzero((np.asarray(cp.nuclear_mask) == 0.0)
                                & (f_m > 0.0))[0])
        assert masked <= set(mag.tolist())
        assert not (set(mag.tolist()) & set(nuc.tolist()))


def test_the_diagnostic_is_silent_while_the_term_is_free():
    """Once the width is freed the evidence is the trajectory, not a gate."""
    model, _t, v = _state(_mnf2(size=SIZE),
                          moving=["phases.0.magnetic_lor_size"])
    model.y_obs[:] = np.asarray(model.evaluate(v)) * 1.5   # a gross misfit
    assert not [d for d in magnetic_width_findings(model, v)
                if d.code == "MAGNETIC_WIDTH_UNMODELLED"]


def test_the_diagnostic_fires_on_a_planted_width_and_not_without_one():
    """The differential statistic, both arms, on one synthetic pattern each.

    The positive arm plants the broadening in the *observations* and holds the
    term at zero; the control plants nothing.  Only the difference between the
    magnetic-only and nuclear-only sign splits is judged, so the control is
    what says the arm is not simply reading a misfit.
    """
    broad, _t, vb = _state(_mnf2(size=SIZE), moving=None)
    narrow, _t2, vn = _state(_mnf2(), moving=None)
    y_broad = np.asarray(broad.evaluate(vb), dtype=np.float64)
    y_narrow = np.asarray(narrow.evaluate(vn), dtype=np.float64)

    # positive arm: observations broad, model narrow
    narrow.y_obs[:] = y_broad
    narrow.sigma[:] = np.sqrt(np.maximum(y_broad, 1.0))
    hits = [d for d in magnetic_width_findings(narrow, vn)
            if d.code == "MAGNETIC_WIDTH_UNMODELLED"]
    assert len(hits) == 1, [d.code for d in magnetic_width_findings(narrow, vn)]
    assert hits[0].value > MAGNETIC_WIDTH_SIGMA
    assert "too narrow" in hits[0].message
    assert "magnetic_lor_size" in hits[0].where[0]
    assert not _HOLD_CLAIM.search(hits[0].message + hits[0].suggestion)  # #609

    # control: observations narrow, model narrow — nothing to say
    narrow.y_obs[:] = y_narrow
    narrow.sigma[:] = np.sqrt(np.maximum(y_narrow, 1.0))
    assert not [d for d in magnetic_width_findings(narrow, vn)
                if d.code == "MAGNETIC_WIDTH_UNMODELLED"]


def test_the_width_noise_is_the_nuclear_only_scatter(monkeypatch):
    """The statistic's noise is the weighted residual's s.d. over the
    nuclear-only channels read, so a misfit on the magnetic channels cannot
    inflate it (#943: pooled over every channel read it was 2.57 against
    0.99, and z sat at 2.99 with the moment 25 % low).

    Pinned on a planted residual, with σ = 1 so r is what is planted: unit
    noise everywhere, plus A times a centre-negative, tails-positive shape on
    the magnetic-only channels alone.  z is then (split_m − split_n) over the
    nuclear-only s.d. times √(Σ 1/n), written out below from the package's
    own split, and it is **linear in A** with the noise unchanged.  Under the
    pooled scatter it was neither: the shape entered the denominator too.
    """
    import rietx.report.magnetic as rm
    from rietx.report.schemas import MAGNETIC_WIDTH_TAIL_FWHM, VALIDITY_RADIUS_FWHM

    monkeypatch.setattr(rm, "MAGNETIC_WIDTH_SIGMA", -np.inf)   # read every z
    model, _t, v = _state(_mnf2(), moving=None)
    tt = np.asarray(model.tt, dtype=np.float64)
    y0 = np.asarray(model.evaluate(v), dtype=np.float64)
    (_ip, mag, nuc, pos, fwhm), = _classified_reflections(model, v)
    *_, used_m = rm._sign_split(np.zeros_like(tt), tt, mag, pos, fwhm, pos[nuc])
    *_, used_n = rm._sign_split(np.zeros_like(tt), tt, nuc, pos, fwhm, pos[mag])
    assert len(used_m) >= 2 and used_n
    nuc_chan = np.zeros(len(tt), dtype=bool)
    for k in used_n:
        nuc_chan |= np.abs(tt - pos[k]) <= MAGNETIC_WIDTH_TAIL_FWHM * fwhm[k]
    shape = np.zeros(len(tt))
    for k in used_m:
        off = np.abs(tt - pos[k])
        shape[off <= MAGNETIC_WIDTH_TAIL_FWHM * fwhm[k]] = 1.0
        shape[off <= VALIDITY_RADIUS_FWHM * fwhm[k]] = -1.0
    shape[nuc_chan] = 0.0
    noise = np.random.default_rng(943).normal(0.0, 1.0, len(tt))
    model.sigma[:] = 1.0

    def z_at(a):
        model.y_obs[:] = y0 + noise + a * shape
        r = np.asarray(model.y_obs, dtype=np.float64) - y0   # as rounded there
        hit, = [d for d in magnetic_width_findings(model, v)
                if d.code == "MAGNETIC_WIDTH_UNMODELLED"]
        c_m, t_m, n_cm, n_tm, _ = rm._sign_split(r, tt, mag, pos, fwhm, pos[nuc])
        c_n, t_n, n_cn, n_tn, _ = rm._sign_split(r, tt, nuc, pos, fwhm, pos[mag])
        expected = ((t_m / n_tm - c_m / n_cm) - (t_n / n_tn - c_n / n_cn)) / (
            np.std(r[nuc_chan], ddof=1)
            * np.sqrt(1 / n_tm + 1 / n_cm + 1 / n_tn + 1 / n_cn))
        assert hit.value == pytest.approx(expected, rel=1e-12)
        return hit.value

    z0, z1, z2 = z_at(0.0), z_at(1.0), z_at(2.0)
    print(f"z at A = 0, 1, 2: {z0:.3f}, {z1:.3f}, {z2:.3f}")
    assert abs(z0) < MAGNETIC_WIDTH_SIGMA        # unit noise alone: silent
    assert z1 > MAGNETIC_WIDTH_SIGMA
    assert z2 - z0 == pytest.approx(2.0 * (z1 - z0), rel=1e-9)


def test_an_unmeasured_width_is_named_rather_than_quoted():
    """``MAGNETIC_WIDTH_UNMEASURED`` on the same ratio WP-1327 uses for a
    moment — no threshold of its own, so the report cannot call a width
    measured and a moment of the same size unsupported."""
    from rietx.report.schemas import MOMENT_SUPPORT_SIGMA

    model, _t, v = _state(_mnf2(size=0.05),
                          moving=["phases.0.magnetic_lor_size"])
    got = magnetic_width_findings(
        model, v, esds={"phases.0.magnetic_lor_size": 0.05},
        free=["phases.0.magnetic_lor_size"])
    codes = [d.code for d in got]
    assert "MAGNETIC_WIDTH_UNMEASURED" in codes
    row = next(d for d in got if d.code == "MAGNETIC_WIDTH_UNMEASURED")
    assert row.value == pytest.approx(1.0)
    assert row.value < MOMENT_SUPPORT_SIGMA
    # a well-measured one says nothing
    assert not [d for d in magnetic_width_findings(
        model, v, esds={"phases.0.magnetic_lor_size": 0.002},
        free=["phases.0.magnetic_lor_size"])
        if d.code == "MAGNETIC_WIDTH_UNMEASURED"]
    # and neither does a held one
    assert not [d for d in magnetic_width_findings(
        model, v, esds={"phases.0.magnetic_lor_size": 0.05}, free=[])
        if d.code == "MAGNETIC_WIDTH_UNMEASURED"]


# ================================================ the Jacobian

@pytest.mark.parametrize("path", ["phases.0.magnetic_lor_size",
                                  "phases.0.magnetic_lor_strain"])
def test_the_new_columns_match_central_differences(path):
    """FD first, and the branch the paths land in is the peak chain, which
    ``scalar_chain_supported`` already claims for every ``phases.*`` name.
    The magnetic component's planes are what make it exact rather than short
    — without them this column would be the nuclear pass alone, i.e. zero."""
    from rietx.optimize.least_squares import _make_jacobian, _make_residual

    st = rx.Structure(phases=[_mnf2(size=0.2, strain=0.1)])
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)
    ins.profile.u.value, ins.profile.w.value = 0.05, 0.02
    tt = np.arange(8.0, 140.0, 0.05)
    sim = rx.PatternData(two_theta=tt.tolist(),
                         intensity=np.ones_like(tt).tolist())
    table = ParameterTable(st, ins)
    table.set_vary([path, "phases.0.scale"], True)
    model = compile_model(st, ins, sim, mode="rietveld",
                          moving_paths=set(table.moving_paths))
    model.y_obs[:] = np.asarray(model.evaluate(table.decode(table.x0()))) * 1.02
    theta = table.x0()
    J = _make_jacobian(model, table)(theta)
    residual = _make_residual(model, table)
    c = list(table.free_paths).index(path)
    h = 1e-6 * max(1.0, abs(theta[c]))
    tp, tm = theta.copy(), theta.copy()
    tp[c] += h
    tm[c] -= h
    fd = (residual(tp) - residual(tm)) / (2.0 * h)
    a, b = J[:, c], fd
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    assert na > 0.0, f"{path}: the analytic column is dead"
    assert np.linalg.norm(a - b) / max(na, nb) < 5e-3
    assert float(a @ b) / (na * nb) > 0.99999


def test_the_traced_backends_decline_a_magnetic_phase_by_name():
    """Which is why the cross-backend row for these paths is analytic-vs-FD:
    WP-1327's twin declines any magnetic model rather than tracing one whose
    magnetic term it would silently drop."""
    from rietx.backend.traced import make_traced_residual

    st = rx.Structure(phases=[_mnf2(size=0.2)])
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)
    tt = np.arange(8.0, 140.0, 0.1)
    pat = rx.PatternData(two_theta=tt.tolist(),
                         intensity=np.ones_like(tt).tolist())
    table = ParameterTable(st, ins)
    model = compile_model(st, ins, pat, mode="rietveld",
                          moving_paths=set(table.moving_paths))
    class _Xp:
        name = "jax"

    with pytest.raises(NotImplementedError, match="magnetic"):
        make_traced_residual(model, table, _Xp())


# ================================================ the round trip

def test_a_planted_magnetic_width_and_moment_are_recovered():
    """WP-1343 acceptance 1, in miniature: MnF₂ (k = 0 but with five
    magnetic-only reflections of its own) with a planted width and moment.

    **The bar here is 2σ, and 2σ is the honest bar for one draw.**  A suite
    test that pinned the acceptance's "within 1σ" on a single noise
    realisation would fail about one time in three for no reason but the
    seed, and picking the seed that passes is what makes such a test
    meaningless.  So this one
    asserts 2σ **and** 5 % of the planted value — the second bar is the one
    that would catch a real bias, since it does not shrink with the count
    rate.
    """
    truth_size, truth_moment = 0.22, 4.60
    # counts chosen so the width's esd is a few 1e-3 rather than 1e-4: at
    # 10^6-count peaks the esd shrinks past the systematic floor this recovery
    # has (the window truncation of a Lorentzian tail),
    # and "within 1 sigma" would then be a statement about the count rate
    ph = _mnf2(size=truth_size)
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)
    ins.profile.u.value, ins.profile.w.value = 0.05, 0.03
    ins.background = rx.BackgroundChebyshev.with_terms(2)
    ins.background.coefficients[0].value = 20.0
    ph.scale.value = 0.02
    tt = np.arange(8.0, 140.0, 0.05)
    blank = rx.PatternData(two_theta=tt.tolist(),
                           intensity=np.zeros_like(tt).tolist())
    y = np.asarray(rx.Refinement(rx.Structure(phases=[ph]),
                                 ins.model_copy(deep=True)).predict(blank))
    rng = np.random.default_rng(1343)
    data = rx.PatternData(
        two_theta=tt.tolist(),
        intensity=(y + rng.normal(0.0, np.sqrt(np.maximum(y, 1.0)))).tolist())

    start = _mnf2()                     # the term back at its off state
    start.scale.value = 0.02
    plan = PLAN_PRESETS["magnetic_width"]()
    ref = rx.Refinement(rx.Structure(phases=[start]),
                        ins.model_copy(deep=True))
    res = ref.fit(data, plan=plan)
    rows = {p.path: p for p in res.parameters}
    w = rows["phases.0.magnetic_lor_size"]
    m = rows["phases.0.atoms.0.moment.dof0"]
    assert w.stderr is not None and m.stderr is not None
    assert abs(w.value - truth_size) < 2.0 * w.stderr
    assert abs(w.value - truth_size) < 0.05 * truth_size
    assert abs(abs(m.value) - truth_moment) < 2.0 * m.stderr
    assert abs(abs(m.value) - truth_moment) < 0.05 * truth_moment

    # …and without the term the moment is low by more than its esd
    ref0 = rx.Refinement(rx.Structure(phases=[_mnf2()]).model_copy(deep=True),
                         ins.model_copy(deep=True))
    ref0.structure.phases[0].scale.value = 0.02
    res0 = ref0.fit(data, plan=rx.RefinementPlan(stages=[plan.stages[0]]))
    m0 = {p.path: p for p in res0.parameters}["phases.0.atoms.0.moment.dof0"]
    assert abs(m0.value) < truth_moment - m0.stderr
    assert "MAGNETIC_WIDTH_UNMODELLED" in {d.code for d in res0.diagnostics}


def test_run_stage_reports_the_order_before_it_solves():
    """The manual single-stage entry point is where a caller drives the order
    by hand, so it is where the confound is easiest to walk into."""
    ph = _mnf2()
    ph.scale.value = 0.02
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)
    ins.profile.u.value, ins.profile.w.value = 0.05, 0.03
    tt = np.arange(8.0, 140.0, 0.1)
    blank = rx.PatternData(two_theta=tt.tolist(),
                           intensity=np.zeros_like(tt).tolist())
    y = np.asarray(rx.Refinement(rx.Structure(phases=[ph]),
                                 ins.model_copy(deep=True)).predict(blank))
    data = rx.PatternData(two_theta=tt.tolist(),
                          intensity=(y + 1.0).tolist())
    ref = rx.Refinement(rx.Structure(phases=[_mnf2()]),
                        ins.model_copy(deep=True))
    ref.structure.phases[0].scale.value = 0.02
    # the moment left to the plan, so this stage is the one that first frees it
    ref.set_vary("phases.*.atoms.*.moment.dof*", None)
    res = ref.run_stage(data, rx.Stage(
        "everything", ["phases.*.atoms.*.moment.dof*",
                       "phases.*.magnetic_lor_size", "phases.*.scale"]))
    assert "STAGE_FREES_MAGNETIC_WIDTH_WITH_MOMENT" in {
        d.code for d in res.diagnostics}


def test_a_moment_set_to_refine_joins_at_the_stage_and_is_a_cold_start():
    """A moment set ``True`` is free in every fit, so ``run_stage``'s table has
    it free before any stage has freed it.  Read as the working state's, that
    counted it as already freed, and a stage freeing the width beside it, the
    cold start itself, went unreported (WP-2341).  It joins at this stage; once
    a stage has refined it, a later one is a warm refit and stays silent."""
    from rietx.refine import _stage_order_diagnostics

    st = rx.Structure(phases=[_mnf2()])
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)
    table = ParameterTable(st, ins)
    table.set_vary(["*"], False)
    moments = [e.path for e in table.entries if ".moment.dof" in e.path]
    assert moments and table.set_vary(moments, True)  # the setting's own freeing
    width = rx.RefinementPlan(stages=[rx.Stage(
        "width", ["phases.*.magnetic_lor_size", "phases.*.scale"])])
    cold = _stage_order_diagnostics(width, table, "rietveld", plan_free=[])
    assert [d.code for d in cold] == ["STAGE_FREES_MAGNETIC_WIDTH_WITH_MOMENT"]
    assert _stage_order_diagnostics(width, table, "rietveld",
                                    plan_free=moments) == []

    # and through the verb, which passes the working state's free set
    ph = _mnf2()
    ph.scale.value = 0.02
    ins.profile.u.value, ins.profile.w.value = 0.05, 0.03
    tt = np.arange(8.0, 140.0, 0.1)
    blank = rx.PatternData(two_theta=tt.tolist(),
                           intensity=np.zeros_like(tt).tolist())
    y = np.asarray(rx.Refinement(rx.Structure(phases=[ph]),
                                 ins.model_copy(deep=True)).predict(blank))
    data = rx.PatternData(two_theta=tt.tolist(), intensity=(y + 1.0).tolist())
    ref = rx.Refinement(rx.Structure(phases=[_mnf2()]), ins.model_copy(deep=True))
    ref.structure.phases[0].scale.value = 0.02
    ref.set_vary("phases.*.atoms.*.moment.dof*", True)
    first = ref.run_stage(data, width.stages[0])
    assert "STAGE_FREES_MAGNETIC_WIDTH_WITH_MOMENT" in {
        d.code for d in first.diagnostics}
    # the width back at zero, so only the moment's own stage can silence it
    ref.set_values({"phases.0.magnetic_lor_size": 0.0})
    again = ref.run_stage(data, width.stages[0])
    assert "STAGE_FREES_MAGNETIC_WIDTH_WITH_MOMENT" not in {
        d.code for d in again.diagnostics}


# ================================ the moment the released width moved

def _shifted(off, released, widths):
    from rietx.refine import _moved_moment_diagnostics

    return _moved_moment_diagnostics("moment_and_width", off, released, widths)


def test_run_stage_over_the_preset_order_warns_on_none_of_its_steps():
    """Yue's reproduction of review item 3, end to end: the three preset
    stages driven by hand through ``run_stage`` are the prescribed order, so
    none of them may carry the ordering warning."""
    ph = _mnf2()
    ph.scale.value = 0.02
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)
    ins.profile.u.value, ins.profile.w.value = 0.05, 0.03
    tt = np.arange(8.0, 140.0, 0.1)
    blank = rx.PatternData(two_theta=tt.tolist(),
                           intensity=np.zeros_like(tt).tolist())
    y = np.asarray(rx.Refinement(rx.Structure(phases=[ph]),
                                 ins.model_copy(deep=True)).predict(blank))
    data = rx.PatternData(two_theta=tt.tolist(), intensity=(y + 1.0).tolist())
    ref = rx.Refinement(rx.Structure(phases=[_mnf2()]),
                        ins.model_copy(deep=True))
    ref.structure.phases[0].scale.value = 0.02
    for stage in PLAN_PRESETS["magnetic_width"]().stages:
        res = ref.run_stage(data, stage)
        assert "STAGE_FREES_MAGNETIC_WIDTH_WITH_MOMENT" not in {
            d.code for d in res.diagnostics}, stage.name


def test_the_moved_moment_bar_reads_the_tighter_of_the_two_esds():
    """The denominator is the tighter of the two esds, pinned.

    A constructed case where the two readings disagree: the moment goes
    2.000 ± 0.100 (widths held) → 2.140 ± 0.150 (widths free), a shift of
    0.14.  Against the *released* esd that is 0.93, under a 1.0 bar; against
    the off-state esd, the number that would have been quoted, it is 1.40.
    The rule is the tighter of the two, so this fires, and the arithmetic is
    pinned so the denominator cannot be changed without this failing.
    """
    p = "phases.0.atoms.0.moment.dof0"
    got = _shifted({p: (2.000, 0.100)}, {p: (2.140, 0.150)},
                   {"phases.0.magnetic_lor_strain": (0.30, 0.25)})
    assert [d.code for d in got] == ["MAGNETIC_WIDTH_MOVED_MOMENT"]
    assert got[0].value == pytest.approx(0.14 / 0.100, abs=1e-9)
    assert got[0].value > MAGNETIC_WIDTH_MOMENT_SHIFT_SIGMA
    assert 0.14 / 0.150 < MAGNETIC_WIDTH_MOMENT_SHIFT_SIGMA   # the other choice
    assert "1.40x the tighter" in got[0].message
    assert "2.14" in got[0].message
    assert "0.3" in got[0].message
    # a shift inside the tighter bar says nothing
    assert not _shifted({p: (2.000, 0.100)}, {p: (2.05, 0.150)},
                        {"phases.0.magnetic_lor_strain": (0.30, 0.25)})
    # and neither does a fit that measured no esd at all
    assert not _shifted({p: (2.000, None)}, {p: (2.5, None)},
                        {"phases.0.magnetic_lor_size": (0.3, None)})


def test_the_support_row_withholds_its_licence_when_the_moment_moved():
    """`MAGNETIC_WIDTH_UNMEASURED` can be right and misleading at the same
    time, so its wording changes when ``MAGNETIC_WIDTH_MOVED_MOMENT`` fired."""
    model, _t, v = _state(_mnf2(size=0.05),
                          moving=["phases.0.magnetic_lor_size"])
    path = "phases.0.magnetic_lor_size"
    plain = next(d for d in magnetic_width_findings(
        model, v, esds={path: 0.05}, free=[path])
        if d.code == "MAGNETIC_WIDTH_UNMEASURED")
    guarded = next(d for d in magnetic_width_findings(
        model, v, esds={path: 0.05}, free=[path], moved=[path])
        if d.code == "MAGNETIC_WIDTH_UNMEASURED")
    assert "Hold" in plain.suggestion and "at zero" in plain.suggestion
    assert "not licence to drop the term" in guarded.message
    assert "MAGNETIC_WIDTH_MOVED_MOMENT" in guarded.message
    assert "Keep" in guarded.suggestion and "free" in guarded.suggestion
    assert "at zero" not in guarded.suggestion
    # the ratio itself is the same measurement either way
    assert plain.value == guarded.value


def test_the_preset_run_fires_the_moved_moment_code_and_the_control_does_not():
    """End to end through ``fit``, on the two synthetic patterns of the
    round-trip test: the planted broadening moves the moment when the widths
    are released, and the pattern with none does not."""
    truth_size = 0.22
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)
    ins.profile.u.value, ins.profile.w.value = 0.05, 0.03
    ins.background = rx.BackgroundChebyshev.with_terms(2)
    ins.background.coefficients[0].value = 20.0
    tt = np.arange(8.0, 140.0, 0.05)
    blank = rx.PatternData(two_theta=tt.tolist(),
                           intensity=np.zeros_like(tt).tolist())
    rng = np.random.default_rng(1343)

    def pattern(size):
        ph = _mnf2(size=size)
        ph.scale.value = 0.02
        y = np.asarray(rx.Refinement(rx.Structure(phases=[ph]),
                                     ins.model_copy(deep=True)).predict(blank))
        return rx.PatternData(
            two_theta=tt.tolist(),
            intensity=(y + rng.normal(0.0,
                                      np.sqrt(np.maximum(y, 1.0)))).tolist())

    broad, flat = pattern(truth_size), pattern(0.0)
    for data, expected in ((broad, True), (flat, False)):
        start = _mnf2()
        start.scale.value = 0.02
        ref = rx.Refinement(rx.Structure(phases=[start]),
                            ins.model_copy(deep=True))
        res = ref.fit(data, plan=PLAN_PRESETS["magnetic_width"]())
        codes = {d.code for d in res.diagnostics}
        assert ("MAGNETIC_WIDTH_MOVED_MOMENT" in codes) is expected, sorted(codes)
        if expected:
            row = next(d for d in res.diagnostics
                       if d.code == "MAGNETIC_WIDTH_MOVED_MOMENT")
            assert row.value > MAGNETIC_WIDTH_MOMENT_SHIFT_SIGMA
            assert any("magnetic_lor" in q for q in row.where)


# ============================ the readers of phase_peaks beyond the draw

def test_reflection_support_counts_the_magnetic_component():
    """``reflection_support`` (WP-1458's low-angle boundary reads it) takes
    the strongest modelled point per reflection.  Read off the nuclear pass
    alone, a split phase's magnetic-only reflection would score zero, so the
    split path adds both components on the union of their windows — and at
    the off state it must agree with that sum to rounding."""
    split, _t, vs = _state(_mnf2(strain=0.15), moving=None)
    assert split.mag_split(0)
    sup = split.reflection_support(0, vs)[0]
    _ip, mag_rows, nuc_rows, _pos, _fwhm = next(iter(
        _classified_reflections(split, vs)))
    live = split.phases[0].win[0, :, 1] > split.phases[0].win[0, :, 0]
    assert np.all(sup[mag_rows[live[mag_rows]]] > 0.0)
    assert np.all(sup[nuc_rows[live[nuc_rows]]] > 0.0)

    # the same phase at a width small enough to leave the *profile* unchanged
    # reads as its unsplit twin within the width change.  The magnetic windows
    # are sized at the floor by value (#774), so they are wider than the
    # unsplit phase's and the agreement is to the clipped tails (7e-6 measured)
    tiny, _t2, vt = _state(_mnf2(strain=1e-9), moving=None)
    plain, _t3, vp = _state(_mnf2(), moving=None)
    assert tiny.mag_split(0) and not plain.mag_split(0)
    assert np.allclose(tiny.reflection_support(0, vt)[0],
                       plain.reflection_support(0, vp)[0], rtol=2e-5, atol=0)


def test_the_reflection_census_sees_the_magnetic_component():
    """``effective_observations`` gives each reflection its images; a split
    phase's magnetic image joins them, so a magnetic-only reflection is not
    dropped from M_ind for having no nuclear intensity."""
    from rietx.optimize.statistics import effective_observations

    tiny, _t, vt = _state(_mnf2(strain=1e-9), moving=None)
    plain, _t2, vp = _state(_mnf2(), moving=None)
    assert tiny.mag_split(0) and not plain.mag_split(0)
    a = effective_observations(tiny, vt)
    b = effective_observations(plain, vp)
    assert a is not None and b is not None
    assert a == pytest.approx(b, rel=1e-6)


def test_the_strain_arm_holds_the_magnetic_component_as_drawn():
    """``report.strain`` redraws a phase reflection by reflection from
    ``phase_peaks``; on a split phase that is the nuclear component, so the
    magnetic one is held as drawn.  On a noiseless pattern of the model
    itself every inferred width error is then zero to rounding, magnetic-only
    reflections included."""
    from rietx.report.strain import _strain_errors

    model, _t, v = _state(_mnf2(strain=0.15), moving=None)
    assert model.mag_split(0)
    model.y_obs[:] = np.asarray(model.evaluate(v), dtype=np.float64)
    d_lambda, _weight = _strain_errors(model, v, 0)
    assert np.max(np.abs(d_lambda)) < 1e-6


def test_a_freed_width_with_no_esd_is_named_not_measured():
    """A freed width back on its softplus floor has no esd (its column left
    the covariance as gradient-free).  The value alone reads as zero, so the
    code names it as *not measured*, with no ratio to quote."""
    model, _t, v = _state(_mnf2(size=0.05),
                          moving=["phases.0.magnetic_lor_size"])
    got = [d for d in magnetic_width_findings(
        model, v, esds={"phases.0.magnetic_lor_strain": 0.01},
        free=["phases.0.magnetic_lor_size"])
        if d.code == "MAGNETIC_WIDTH_UNMEASURED"]
    assert len(got) == 1 and got[0].value is None
    assert "not measured" in got[0].message


def _no_esd_row(ph, v_edit=None):
    model, _t, v = _state(ph, moving=["phases.0.magnetic_lor_size"])
    if v_edit:
        v = {**v, **v_edit}
    got = [d for d in magnetic_width_findings(
        model, v, esds={"phases.0.magnetic_lor_strain": 0.01},
        free=["phases.0.magnetic_lor_size"])
        if d.code == "MAGNETIC_WIDTH_UNMEASURED"]
    assert len(got) == 1 and got[0].value is None
    return got[0].message


def test_the_no_esd_row_names_only_a_cause_it_has_checked():
    """Two things drop a width's column as gradient-free and the message used
    to assert one of them unchecked (review item 6).  Each arm is now built on
    the evidence that separates it: a zero moment leaves the magnetic
    component no intensity at **any** width, the floor is a value test, and
    with neither true no cause is named."""
    moments = [p for p in _state(_mnf2())[2] if ".moment.dof" in p]
    at_zero = _no_esd_row(_mnf2(size=0.05), {p: 0.0 for p in moments})
    assert "carries no intensity" in at_zero and "floor" not in at_zero

    on_floor = _no_esd_row(_mnf2())                 # the width at exactly 0
    assert "zero floor" in on_floor and "no intensity" not in on_floor

    neither = _no_esd_row(_mnf2(size=0.05))
    assert "zero floor" not in neither and "no intensity" not in neither
    assert "not identified" in neither


def test_a_fit_with_no_magnetic_component_pays_no_forward_evaluation():
    """``_build_result`` calls the arm on every fit, so a non-magnetic model
    must return before the residual is built (review item 7)."""
    model, _t, v = _state(_mnf2(magnetic=False))

    def _refuse(*_a, **_k):
        raise AssertionError("evaluated a model with no magnetic component")

    model.evaluate = _refuse
    assert magnetic_width_findings(model, v, esds={"x": 1.0}) == []


# ================================== MAGNETIC_SIZING_FLOOR over its domain (B10)
#
# WP-2002, batch item B10: a numerical setting is tier 1 once a test bounds its
# error over the domain it claims.  A stage freeing a magnetic width from zero
# draws the magnetic component on windows sized as if the width were
# MAGNETIC_SIZING_FLOOR (0.1 deg) and solves on them however far the width
# walks.  The widths in the domain are the ones this file plants, 0.22 and
# 0.30 deg.  Two readings, measured on 2026-10-21 (macOS arm64, worktree venv
# [dev], compiled tier on):
#
# * the window: at the end of the preset's ``magnetic_width`` stage of the
#   planted round trip below, the frozen magnetic windows lose 3.0 % (0.22
#   deg), 4.0 % (0.30) and 7.6 % (0.60) of a magnetic peak's area against the
#   2 % every window claims, and the frozen model differs from one compiled at
#   the stage's end by 0.94, 1.20 and 2.04 sigma;
# * the answer: the preset's last stage recompiles at the reached width, so
#   the shipped floor and a floor at the planted width give one answer to
#   0.017, 0.031 and 0.081 esd.  A plan that ends on the stage freeing the
#   width keeps the clipping: 0.07, 0.17 and 0.57 esd on the moment.  Since
#   the closing stage, every plan ends recompiled at the reached width, and
#   the preset's two floors agree to 0.000 esd at 0.30 deg (the seventh
#   round's Q2).  The package's magnetic default solve runs no closing stage.
#
# The whole effect is the window's: with WINDOW_AREA_TOL at 5e-5 every window
# spans the pattern and the two floors give the same answer to the bit.

def _window_loss(model, values, cp_win):
    """The largest area a magnetic peak in range loses to its frozen window."""
    from scipy.special import erf
    k = 2.0 * np.sqrt(np.log(2.0))
    tt = np.asarray(model.tt)
    worst = (0.0, None)
    # a row the magnetic group forbids is not in the family: its intensity is
    # zero by symmetry and floating-point residue (~1e-28) is not a peak
    covered = model.phases[0].mag_rows
    for il, (pos, gam, eta, inten) in enumerate(model.phase_peaks(0, values, component=1)):
        for j in np.flatnonzero((np.asarray(inten) > 0.0) & covered):
            c = float(pos[j])
            if not (tt[0] <= c <= tt[-1]):
                continue
            i0, i1 = int(cp_win[il, j, 0]), int(cp_win[il, j, 1])
            if i1 <= i0:
                lost = 1.0
            else:
                a = -np.inf if i0 == 0 else tt[i0] - 0.5 * (tt[i0] - tt[i0 - 1])
                b = np.inf if i1 >= len(tt) else tt[i1 - 1] + 0.5 * (tt[i1] - tt[i1 - 1])
                ua, ub = (a - c) / gam[j], (b - c) / gam[j]
                lor = (np.arctan(2.0 * ub) - np.arctan(2.0 * ua)) / np.pi
                gau = 0.5 * (erf(k * ub) - erf(k * ua))
                lost = 1.0 - (eta[j] * lor + (1.0 - eta[j]) * gau)
            worst = max(worst, (float(lost), c), key=lambda t: t[0])
    return worst


@pytest.mark.parametrize("width", [
    pytest.param(0.1, id="at-floor"),
    pytest.param(0.22, id="planted", marks=pytest.mark.xfail(strict=True, reason=(
        "MAGNETIC_SIZING_FLOOR 0.1: a width reaching 0.22 deg loses 3.2 % of a magnetic "
        "peak's area to windows sized at the floor (bound 2 %)"))),
    pytest.param(SIZE, id="SIZE", marks=pytest.mark.xfail(strict=True, reason=(
        "MAGNETIC_SIZING_FLOOR 0.1: a width reaching 0.30 deg loses 4.1 % (bound 2 %)")))])
def test_the_magnetic_floor_holds_the_area_bound_at_the_widths_a_stage_reaches(width):
    """Windows frozen at the floor, for a width freed from zero, against the
    area bound every window claims, at the width the stage ends on.  Made to
    fail once (2026-10-21) by patching MAGNETIC_SIZING_FLOOR to 0.3 before the
    compile: both xfail cells turned XPASS(strict)."""
    from rietx.model.forward import WINDOW_AREA_TOL
    # a declared stage's windows, where the floor sizes a width freed from
    # zero: the closing stage recompiles at the width reached
    model, _t, v = _state(_mnf2(), moving=["phases.0.magnetic_lor_size"], step=0.05,
                          window_area_tol=WINDOW_AREA_TOL)
    assert model.mag_split(0)
    lost, at = _window_loss(model, {**v, "phases.0.magnetic_lor_size": width},
                            model.phases[0].win_mag)
    assert lost <= WINDOW_AREA_TOL, (
        f"a width at {width} deg loses {lost:.4f} of the magnetic peak at {at:.2f} deg to "
        f"windows sized at the {MAGNETIC_SIZING_FLOOR} deg floor")


@pytest.mark.slow
def test_the_preset_answer_does_not_depend_on_the_magnetic_floor(monkeypatch):
    """The planted round trip at SIZE under the shipped three-step preset,
    with the floor shipped and at the planted width: one answer to 0.1 plain
    esd (the larger of the two) on every row but the background.  Measured
    0.000 behind the closing stage the preset now ends in, and 0.031 (the width
    itself) before it, when its last declared stage recompiled at the reached
    width (WP-2002, 2026-10-21).  Made to fail once (2026-10-21) by running the
    preset without its last stage, which left 0.17 esd on the moment."""
    import rietx.model.forward as fwd
    ph = _mnf2(size=SIZE)
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA_CW)
    ins.profile.u.value, ins.profile.w.value = 0.05, 0.03
    ins.background = rx.BackgroundChebyshev.with_terms(2)
    ins.background.coefficients[0].value = 20.0
    ph.scale.value = 0.02
    tt = np.arange(8.0, 140.0, 0.05)
    blank = rx.PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    was = compiled.set_enabled(True)
    try:
        y = np.asarray(rx.Refinement(rx.Structure(phases=[ph]),
                                     ins.model_copy(deep=True)).predict(blank))
        rng = np.random.default_rng(1343)
        data = rx.PatternData(two_theta=tt.tolist(), intensity=(
            y + rng.normal(0.0, np.sqrt(np.maximum(y, 1.0)))).tolist())
        rows = []
        for floor in (MAGNETIC_SIZING_FLOOR, SIZE):
            monkeypatch.setattr(fwd, "MAGNETIC_SIZING_FLOOR", floor)
            start = _mnf2()
            start.scale.value = 0.02
            res = rx.Refinement(rx.Structure(phases=[start]), ins.model_copy(deep=True),
                                history=False).fit(data, plan=PLAN_PRESETS["magnetic_width"]())
            out = Path(__file__).parent / "output"
            out.mkdir(exist_ok=True)
            res.plot(path=str(out / f"magnetic_floor_{floor}.png"))
            rows.append({p.path: (p.value, p.stderr_uncorrected) for p in res.parameters})
        monkeypatch.undo()
    finally:
        compiled.set_enabled(was)
    import matplotlib.pyplot as plt
    plt.close("all")
    worst = (0.0, None)
    for path, (a, ea) in rows[0].items():
        if path.startswith("instrument.background."):
            continue
        b, eb = rows[1][path]
        esds = [e for e in (ea, eb) if e]
        if esds:
            worst = max(worst, (abs(a - b) / max(esds), path), key=lambda t: t[0])
    print(f"the floor moves {worst[1]} by {worst[0]:.3f} esd")
    assert worst[0] <= 0.1, f"the floor moves {worst[1]} by {worst[0]:.3f} esd"
