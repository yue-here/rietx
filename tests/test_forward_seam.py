"""WP-2380 — the forward seam: one row block per phase, one contribution per kind.

``compile_model`` builds a :class:`~rietx.model.forward.RowBlock` per phase:
every reflection row (main reflections included) labelled by its harmonic
index, one contribution per scattering kind, and a width-family slot per
(row, contribution).  WP-1326's propagation vector and WP-1327's magnetic
space group both fill it.  No physics is added, so satellites still
contribute exactly zero.

Interpretation table (written before the test bodies)
-----------------------------------------------------
==============================  ===============================================
arm                             if it fails, it means
==============================  ===============================================
negative: neither track         the block multiplies a phase without k or moment
                                by ones, or regroups its |F|² (not bit-identical)
negative: satellites            the block's harmonic label or nuclear support
                                disagrees with WP-1326's mask, or a satellite
                                row carries intensity
negative: magnetic, one family  the kinds no longer add as WP-1327 added them,
                                nuclear then magnetic, bit for bit
negative: magnetic, split       the width slot and WP-1343's second family
                                disagree about which draw a phase does
refusal                         a k beside a moment model reaches the fill
                                without the schema's message
positive: satellite row         a contribution attached through the block does
                                not land on its own row, or moves another
positive: main row              ditto on a harmonic-0 row, where it must add to
                                the nuclear intensity
positive: magnetic family       a contribution declared on the magnetic family
                                is not drawn on that family's windows
==============================  ===============================================

The negative arms restate ``main``'s arithmetic from the primitives it called
(``structure_factors_squared`` times the mask, plus ``magnetic_f2``) and compare
bytes.  The mask is rebuilt from ``main``'s inputs (the satellite order, or the
rows a moment-free compile generates), never read off ``nuclear_mask``, which
the block now sets; ``test_the_negative_arm_catches_a_wrong_nuclear_support``
shows the comparison fails on a wrong support.  The run against ``main``'s own outputs, every fixture of the families
WP-2380 names hashed before and after, is the WP's handover record.  Each
positive arm attaches through ``CompiledModel._attach_contribution``, which
``main`` does not have: there each fails on the attribute.
"""

from __future__ import annotations

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.lattice import d_spacings
from rietx.crystallography.magnetic.scattering import magnetic_f2
from rietx.crystallography.structure_factor import structure_factors_squared
from rietx.model import compiled
from rietx.model.forward import RowContribution, compile_model
from rietx.params.vector import ParameterTable
from rietx.schemas.structure import MOMENT_MODEL_FIELDS, refuse_moment_model_with_k
from tests.test_magnetic_width import SIZE, _mnf2, _state

CELL = (4.0, 5.0, 6.0, 90.0, 90.0, 90.0)
LAMBDA = 2.4067
#: the stub's |F|², an arbitrary positive constant
STUB = 37.5


@pytest.fixture(autouse=True)
def numpy_path():
    """The numpy builder, declared rather than inherited: the positive arms
    compare a drawn curve against the scalar loop's profile (``tests/CLAUDE.md``,
    compiled tier rule 3)."""
    was = compiled.set_enabled(False)
    yield
    compiled.set_enabled(was)


def _phase(k=None):
    P = rx.Parameter
    a, b, c, al, be, ga = CELL
    return rx.Phase(
        name="Fe", space_group="P m m m",
        cell=rx.Cell(a=P(value=a), b=P(value=b), c=P(value=c),
                     alpha=P(value=al), beta=P(value=be), gamma=P(value=ga)),
        atoms=[rx.Atom(label="Fe", species="Fe", x=P(value=0.0), y=P(value=0.0),
                       z=P(value=0.0), biso=P(value=0.4))],
        scale=P(value=1.0), propagation_vector=k)


def _compiled(phase):
    structure = rx.Structure(phases=[phase])
    instrument = rx.Instrument.constant_wavelength_neutron(LAMBDA, fwhm_deg=0.4)
    tt = np.arange(10.0, 110.0, 0.02)
    pattern = rx.PatternData(two_theta=tt.tolist(),
                             intensity=np.ones_like(tt).tolist())
    model = compile_model(structure, instrument, pattern)
    table = ParameterTable(structure, instrument)
    return model, table.decode(table.x0())


def _cell(values, ip=0):
    return tuple(values[f"phases.{ip}.cell.{k}"]
                 for k in ("a", "b", "c", "alpha", "beta", "gamma"))


def _main_f2(model, values, ip=0, nuclear_rows=None):
    """``main``'s two-branch arithmetic, restated from its primitives:
    ⟨|F|²⟩ times the mask where one was set, plus p²⟨|F_⊥|²⟩ where a moment is.

    The mask is built here from ``main``'s own inputs, never read off
    ``cp.nuclear_mask`` (which the block now sets, so a wrong support would be
    copied into both sides): 0 on every satellite row, and on a magnetic phase
    ``nuclear_rows``, the rows the nuclear group generates
    (:func:`_mnf2_nuclear_rows`)."""
    cp = model.phases[ip]
    cell = _cell(values, ip)
    d = d_spacings(cp.reflections.index, *cell)
    f2 = structure_factors_squared(cp.reflections.hkl, d, cp.sites,
                                   *model._site_values(ip, values, cell))
    order = cp.reflections.satellite_order
    mask = (nuclear_rows if order is None
            else (np.asarray(order) == 0).astype(np.float64))
    assert (mask is None) == (cp.magnetic is None and order is None)
    if mask is not None:
        f2 = f2 * mask
    if cp.magnetic is None:
        return f2, None
    xyz, occ, biso, _u, _a = model._site_values(ip, values, cell)
    mag = magnetic_f2(cp.mag_members, cp.mag_seg, cp.mag_counts,
                      1.0 / (2.0 * np.asarray(d, dtype=np.float64)), cp.magnetic,
                      cell, xyz, occ, biso, model._moment_dofs(ip, values))
    return f2, mag


def _mnf2_nuclear_rows(model, ip=0):
    """(N,) 1.0 on each row of the magnetic MnF₂ phase whose hkl the same
    phase without a moment generates, 0.0 on a magnetic-only row: ``main``'s
    ``magnetic_mask``, from a compile that builds no magnetic support."""
    plain, _t, _v = _state(_mnf2(magnetic=False))
    assert plain.phases[0].nuclear_mask is None
    nuclear = {tuple(int(x) for x in h) for h in plain.phases[0].reflections.hkl}
    rows = [1.0 if tuple(int(x) for x in h) in nuclear else 0.0
            for h in model.phases[ip].reflections.hkl]
    return np.asarray(rows, dtype=np.float64)


def _f2(model, values, name, ip=0):
    cp = model.phases[ip]
    cell = _cell(values, ip)
    return getattr(model, name)(ip, d_spacings(cp.reflections.index, *cell),
                                values, cell)


def _bytes(a):
    return np.ascontiguousarray(np.asarray(a, dtype=np.float64)).tobytes()


def _stub(row, n, value=STUB, kind="nuclear", support=None):
    """A constant |F|² of ``value`` on ``row`` (or on each row of a list, one
    value each) and exactly zero elsewhere."""
    f2 = np.zeros(n, dtype=np.float64)
    f2[row] = value
    return RowContribution(kind, lambda model, ip, d, values, cell: f2.copy(),
                           support)


def _peaks(model, values, component=0, ip=0):
    return [tuple(np.array(a, dtype=np.float64) for a in line)
            for line in model.phase_peaks(ip, values, component=component)]


def _single_peak(model, values, row, component=0, ip=0, intensity=None):
    """The row's drawn curve on the grid at its drawn intensity (or at
    ``intensity``, one per line), from the scalar loop's own profile
    (``_reflection_profile``)."""
    cp = model.phases[ip]
    win = cp.win if component == 0 else cp.win_mag
    y = np.zeros(len(model.tt))
    sl = values["instrument.geometry.axial_sl"]
    hl = values["instrument.geometry.axial_hl"]
    for il, (pos, w1, w2, inten) in enumerate(
            model.phase_peaks(ip, values, component=component)):
        prof = model._reflection_profile(cp, il, row, pos[row], w1[row], w2[row],
                                         sl, hl, component=component)
        if prof is None:
            continue
        i0, i1 = int(win[il, row, 0]), int(win[il, row, 1])
        h = float(inten[row]) if intensity is None else float(intensity[il])
        y[i0:i1] += h * np.asarray(prof, dtype=np.float64)
    return y


def _outside(model, row, component=0, ip=0):
    """True on every grid point no line's frozen window of ``row`` reaches."""
    cp = model.phases[ip]
    win = cp.win if component == 0 else cp.win_mag
    keep = np.ones(len(model.tt), dtype=bool)
    for il in range(win.shape[0]):
        keep[int(win[il, row, 0]):int(win[il, row, 1])] = False
    return keep


# ======================================================== the negative arm


def test_a_phase_with_neither_track_holds_the_nuclear_contribution_alone():
    model, values = _compiled(_phase())
    rows = model.phases[0].rows
    n = len(model.phases[0].reflections)
    assert [c.kind for c in rows.contributions] == ["nuclear"]
    assert rows.contributions[0].support is None        # no multiply, not ones
    assert rows.harmonic.tolist() == [0] * n
    assert rows.width.shape == (n, 1) and not rows.width.any()
    assert model.phases[0].nuclear_mask is None
    main_f2, main_mag = _main_f2(model, values)
    assert main_mag is None and _f2(model, values, "_magnetic_f2") is None
    for name in ("_nuclear_f2", "_total_f2"):
        assert _bytes(_f2(model, values, name)) == _bytes(main_f2)


def test_the_satellite_track_labels_harmonics_and_keeps_satellites_at_zero():
    model, values = _compiled(_phase((0, 0, "1/2")))
    cp = model.phases[0]
    rows = cp.rows
    order = np.asarray(cp.reflections.satellite_order)
    assert np.array_equal(rows.harmonic, order)
    assert (rows.harmonic != 0).sum() == len(cp.satellites) > 0
    # the block's nuclear support *is* the mask the readers outside see
    assert cp.nuclear_mask is rows.contributions[0].support
    assert np.array_equal(cp.nuclear_mask, (rows.harmonic == 0).astype(np.float64))
    main_f2, _ = _main_f2(model, values)
    total = _f2(model, values, "_total_f2")
    assert _bytes(total) == _bytes(main_f2)
    assert np.all(np.asarray(total)[rows.harmonic != 0] == 0.0)


def test_the_magnetic_track_adds_the_kinds_in_mains_order():
    model, _t, values = _state(_mnf2())
    cp = model.phases[0]
    rows = cp.rows
    assert [c.kind for c in rows.contributions] == ["nuclear", "magnetic"]
    assert not rows.width.any() and not model.mag_split(0)
    assert rows.harmonic.tolist() == [0] * len(cp.reflections)
    assert cp.nuclear_mask is rows.contributions[0].support
    main_f2, main_mag = _main_f2(model, values,
                                 nuclear_rows=_mnf2_nuclear_rows(model))
    assert _bytes(_f2(model, values, "_nuclear_f2")) == _bytes(main_f2)
    assert _bytes(_f2(model, values, "_magnetic_f2")) == _bytes(main_mag)
    assert _bytes(_f2(model, values, "_total_f2")) == _bytes(main_f2 + main_mag)


def test_the_width_slot_names_the_magnetic_family_exactly_where_it_was_built():
    model, _t, values = _state(_mnf2(size=SIZE))
    cp = model.phases[0]
    assert cp.batch_mag is not None and model.mag_split(0)
    assert cp.rows.width[:, 0].tolist() == [0] * len(cp.reflections)
    assert cp.rows.width[:, 1].tolist() == [1] * len(cp.reflections)
    main_f2, main_mag = _main_f2(model, values,
                                 nuclear_rows=_mnf2_nuclear_rows(model))
    cell = _cell(values)
    d = d_spacings(cp.reflections.index, *cell)
    assert _bytes(model._family_f2(0, 0, d, values, cell)) == _bytes(main_f2)
    assert _bytes(model._family_f2(0, 1, d, values, cell)) == _bytes(main_mag)


def test_a_phase_with_no_rows_in_range_still_names_the_family_it_built():
    """On a 2θ range holding none of the phase's reflections the width slot is
    (0, 2) and names nothing, yet ``compile_model`` built the magnetic family.
    The block's declared ``families`` carry it, so every reader agrees with
    ``batch_mag``: the pattern is zeros and a moving magnetic width is
    accepted, as on ``main`` (MDD D206)."""
    from rietx.optimize.least_squares import _check_magnetic_width_compiled

    model, table, values = _state(_mnf2(size=SIZE), lo=2.0, hi=3.0)
    cp = model.phases[0]
    assert len(cp.reflections) == 0 and cp.rows.width.shape == (0, 2)
    assert cp.batch_mag is not None and model.mag_split(0)
    assert cp.rows.families == (frozenset({0}), frozenset({1}))
    assert not np.any(np.asarray(model.evaluate(values)))
    table.set_vary(["phases.0.magnetic_lor_size"], True)
    _check_magnetic_width_compiled(model, table)
    # and the declaration is what the attach refuses on, rows or none
    plain, _t, _v = _state(_mnf2(), lo=2.0, hi=3.0)
    with pytest.raises(ValueError, match="magnetic width family"):
        plain._attach_contribution(0, _stub([], 0), width=1)


def test_the_negative_arm_catches_a_wrong_nuclear_support():
    """The control can fail: the block's nuclear support moved off one
    magnetic-only row (and ``nuclear_mask`` with it, as ``compile_model``
    shares the array) no longer matches ``main``'s arithmetic, because the
    restatement builds its mask independently."""
    from dataclasses import replace

    model, _t, values = _state(_mnf2())
    cp = model.phases[0]
    main_f2, _ = _main_f2(model, values, nuclear_rows=_mnf2_nuclear_rows(model))
    assert _bytes(_f2(model, values, "_nuclear_f2")) == _bytes(main_f2)
    wrong = np.array(cp.rows.contributions[0].support, dtype=np.float64)
    off = np.flatnonzero(wrong == 0.0)
    assert len(off)                       # MnF₂ has magnetic-only rows
    wrong[off[0]] = 1.0
    nuc = replace(cp.rows.contributions[0], support=wrong)
    cp.rows = replace(cp.rows, contributions=(nuc,) + cp.rows.contributions[1:])
    cp.nuclear_mask = wrong
    cp.scalar_cache = {} if cp.scalar_cache is not None else None
    assert _bytes(_f2(model, values, "_nuclear_f2")) != _bytes(main_f2)


def test_a_k_beside_a_moment_model_is_refused_in_the_fill_by_the_schemas_message():
    """A phase that slipped past the validator meets the schema's refusal,
    byte for byte, before any row is generated."""
    ph = _mnf2().model_copy(update={"propagation_vector": (0.0, 0.0, 0.5)})
    with pytest.raises(ValueError) as expected:
        refuse_moment_model_with_k(ph.name, [f for f in MOMENT_MODEL_FIELDS
                                             if getattr(ph, f) is not None])
    structure = rx.Structure(phases=[_mnf2()])
    structure.phases[0] = ph          # a list write: no validator runs
    instrument = rx.Instrument.constant_wavelength_neutron(LAMBDA)
    tt = np.arange(10.0, 110.0, 0.05)
    pattern = rx.PatternData(two_theta=tt.tolist(),
                             intensity=np.ones_like(tt).tolist())
    with pytest.raises(ValueError) as got:
        compile_model(structure, instrument, pattern)
    assert str(got.value) == str(expected.value)


# ======================================================== the positive arm


def test_a_stub_on_a_satellite_row_draws_that_row_and_nothing_else():
    model, values = _compiled(_phase((0, 0, "1/2")))
    cp = model.phases[0]
    before_peaks = _peaks(model, values)
    before = np.asarray(model.phase_component(0, values), dtype=np.float64)
    live = np.flatnonzero((cp.rows.harmonic != 0)
                          & (cp.win[0, :, 1] > cp.win[0, :, 0]))
    row = int(live[len(live) // 2])
    assert before_peaks[0][3][row] == 0.0              # a satellite, at zero today
    model._attach_contribution(0, _stub(row, len(cp.reflections)))
    after_peaks = _peaks(model, values)
    for (_p0, _a0, _b0, i0), (_p1, _a1, _b1, i1) in zip(before_peaks, after_peaks,
                                                        strict=True):
        moved = np.flatnonzero(i0 != i1)
        assert moved.tolist() == [row] and i1[row] > 0.0
    after = np.asarray(model.phase_component(0, values), dtype=np.float64)
    out = _outside(model, row)
    assert _bytes(after[out]) == _bytes(before[out])
    curve = _single_peak(model, values, row)
    assert np.allclose(after - before, curve, rtol=1e-12,
                       atol=1e-12 * float(np.max(np.abs(curve))))
    assert np.max(curve) > 0.0


def test_a_stub_on_a_main_row_adds_to_that_rows_nuclear_intensity():
    model, values = _compiled(_phase((0, 0, "1/2")))
    cp = model.phases[0]
    nuclear = _f2(model, values, "_nuclear_f2")
    row = int(np.flatnonzero((cp.rows.harmonic == 0) & (np.asarray(nuclear) > 0))[0])
    before = np.asarray(_f2(model, values, "_total_f2"))
    model._attach_contribution(0, _stub(row, len(cp.reflections)))
    after = np.asarray(_f2(model, values, "_total_f2"))
    assert np.flatnonzero(after != before).tolist() == [row]
    assert after[row] == before[row] + STUB
    # the nuclear kind itself is untouched: the stub is a contribution of its own
    assert _bytes(_f2(model, values, "_nuclear_f2")) == _bytes(nuclear)


def test_a_stub_declared_on_the_magnetic_family_draws_on_its_windows():
    model, _t, values = _state(_mnf2(size=SIZE))
    cp = model.phases[0]
    covered = cp.mag_rows & (cp.win_mag[0, :, 1] > cp.win_mag[0, :, 0])
    wider = covered & ((cp.win_mag[0, :, 1] - cp.win_mag[0, :, 0])
                       > (cp.win[0, :, 1] - cp.win[0, :, 0]))
    row = int(np.flatnonzero(wider)[0])
    nuc0, mag0 = _peaks(model, values, 0), _peaks(model, values, 1)
    before = np.asarray(model.phase_component(0, values), dtype=np.float64)
    # its support is the family's rows: a contribution with a structure
    # factor where the family has no window is refused (the test below)
    model._attach_contribution(
        0, _stub(row, len(cp.reflections), kind="magnetic",
                 support=cp.mag_rows.astype(np.float64)), width=1)
    assert [c.kind for c in cp.rows.contributions] == ["nuclear", "magnetic",
                                                       "magnetic"]
    nuc1, mag1 = _peaks(model, values, 0), _peaks(model, values, 1)
    for a, b in zip(nuc0, nuc1, strict=True):           # component 0 untouched
        assert _bytes(a[3]) == _bytes(b[3])
    for a, b in zip(mag0, mag1, strict=True):
        assert np.flatnonzero(a[3] != b[3]).tolist() == [row]
    after = np.asarray(model.phase_component(0, values), dtype=np.float64)
    out = _outside(model, row, component=1)
    assert _bytes(after[out]) == _bytes(before[out])
    # the change reaches past the phase family's window: it is drawn on the
    # magnetic family's wider one
    reach = np.flatnonzero(after != before)
    assert reach.min() < int(cp.win[0, row, 0]) or reach.max() >= int(cp.win[0, row, 1])
    # the change is the row's magnetic-family peak at the stub's added
    # intensity, line by line
    added = [b[3][row] - a[3][row] for a, b in zip(mag0, mag1, strict=True)]
    assert min(added) > 0.0
    curve = _single_peak(model, values, row, component=1, intensity=added)
    assert np.allclose(after - before, curve, rtol=1e-9,
                       atol=1e-9 * float(np.max(np.abs(curve))))


def test_a_contribution_on_a_family_the_stage_did_not_build_is_refused():
    model, _t, _values = _state(_mnf2())
    with pytest.raises(ValueError, match="magnetic width family"):
        model._attach_contribution(
            0, _stub(0, len(model.phases[0].reflections)), width=1)


def test_the_magnetic_family_on_a_row_it_has_no_window_for_is_refused():
    """A row outside ``mag_rows`` has an empty magnetic window, so a
    structure factor drawn there on that family would be reported by
    ``phase_peaks`` and drawn by ``phase_component`` nowhere."""
    model, _t, values = _state(_mnf2(size=SIZE))
    cp = model.phases[0]
    n = len(cp.reflections)
    row = int(np.flatnonzero(~cp.mag_rows & (cp.win[0, :, 1] > cp.win[0, :, 0]))[0])
    assert not (cp.win_mag[:, row, 1] > cp.win_mag[:, row, 0]).any()
    with pytest.raises(ValueError, match="has no window for"):
        model._attach_contribution(0, _stub(row, n, kind="magnetic"), width=1)
    assert [c.kind for c in cp.rows.contributions] == ["nuclear", "magnetic"]
    # declared row by row, the magnetic family only where it was built, the
    # row is drawn on the phase's own family, and both readers agree
    nuc0, mag0 = _peaks(model, values, 0), _peaks(model, values, 1)
    model._attach_contribution(0, _stub(row, n, kind="magnetic"),
                               width=cp.mag_rows.astype(np.int64))
    nuc1, mag1 = _peaks(model, values, 0), _peaks(model, values, 1)
    for a, b in zip(mag0, mag1, strict=True):
        assert _bytes(a[3]) == _bytes(b[3])
    for a, b in zip(nuc0, nuc1, strict=True):
        assert np.flatnonzero(a[3] != b[3]).tolist() == [row]


def test_a_per_row_width_draws_each_row_on_the_family_its_slot_names():
    model, _t, values = _state(_mnf2(size=SIZE))
    cp = model.phases[0]
    n = len(cp.reflections)
    live = np.flatnonzero(cp.mag_rows & (cp.win[0, :, 1] > cp.win[0, :, 0])
                          & (cp.win_mag[0, :, 1] > cp.win_mag[0, :, 0]))
    r0, r1 = int(live[0]), int(live[1])
    width = np.zeros(n, dtype=np.int64)
    width[r1] = 1
    cell = _cell(values)
    d = d_spacings(cp.reflections.index, *cell)
    fam0 = np.asarray(model._family_f2(0, 0, d, values, cell))
    fam1 = np.asarray(model._family_f2(0, 1, d, values, cell))
    nuc0, mag0 = _peaks(model, values, 0), _peaks(model, values, 1)
    model._attach_contribution(0, _stub([r0, r1], n, value=[10.0, 20.0]),
                               width=width)
    assert cp.rows.family(2) is None                      # the row-by-row branch
    want0, want1 = fam0.copy(), fam1.copy()
    want0[r0] += 10.0
    want1[r1] += 20.0
    assert _bytes(model._family_f2(0, 0, d, values, cell)) == _bytes(want0)
    assert _bytes(model._family_f2(0, 1, d, values, cell)) == _bytes(want1)
    nuc1, mag1 = _peaks(model, values, 0), _peaks(model, values, 1)
    for a, b in zip(nuc0, nuc1, strict=True):
        assert np.flatnonzero(a[3] != b[3]).tolist() == [r0]
    for a, b in zip(mag0, mag1, strict=True):
        assert np.flatnonzero(a[3] != b[3]).tolist() == [r1]


def test_a_magnetic_phase_without_a_row_block_is_refused_not_read_as_nuclear():
    """The fallback block holds the nuclear contribution alone, so reading a
    phase with a moment through it would drop the magnetic term."""
    model, _t, values = _state(_mnf2())
    cp = model.phases[0]
    assert cp.magnetic is not None
    cp.rows = None                    # as a builder other than compile_model leaves it
    with pytest.raises(ValueError, match="without a row block"):
        model.phase_peaks(0, values)
