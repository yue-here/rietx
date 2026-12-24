"""The observed and difference Fourier maps of a Rietveld fit (WP-1901).

Two tiers, each with a positive and a negative arm.

* **Synthetic, fast.**  A noiseless NAC pattern computed by the model itself
  partitions back to I_obs = I_calc, so the complete model's difference map is
  zero to roundoff and its observed map is the model's own density.  The same
  pattern read by the model **minus Na1**, nothing refitted, puts Na1 at the
  top of the difference map: no refinement has had a chance to absorb it.
* **Real data, slow.**  The 11-BM NAC protocol of
  ``test_acceptance_nac.py`` refitted with one atom removed.  Here the scale
  and the displacement parameters do absorb part of the missing density, so
  the arm asserts what survives that: the top difference peak is the removed
  site's, above the complete model's highest peak.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx import PatternData
from rietx.crystallography.lattice import d_spacings, direct_metric_tensor
from rietx.crystallography.structure_factor import structure_factors_ab
from rietx.crystallography.symmetry import expand_positions, get_spacegroup
from rietx.model.forward import compile_model
from rietx.params.vector import ParameterTable
from rietx.schemas.instrument import Dispersion
from rietx.solve.fourier import (
    _extrema,
    _fft_size,
    _min_distance,
    fourier_maps,
    fourier_maps_from_model,
)

DATA = Path(__file__).parent / "data"
NAC_CIF = DATA / "cod_1000236.cif"
WAVELENGTH = 0.4139090
NAC_SITES = {"Ca1", "Al1", "Na1", "F1", "F2", "F3"}


def _nac_model(structure, pattern=None, *, mode="rietveld", wavelength=WAVELENGTH,
               dispersion=False, tt_max=24.0):
    instrument = rx.Instrument.debye_scherrer(wavelength=wavelength)
    # declared either way, not inherited: the f'' arm pins phases that move
    # with f' and f'', so it names the table they come from
    instrument.source.dispersion = (Dispersion(table="cromer_liberman")
                                    if dispersion else None)
    if pattern is None:
        tt = np.linspace(2.0, tt_max, 6000)
        pattern = PatternData(two_theta=tt.tolist(), intensity=[0.0] * len(tt))
    model = compile_model(structure, instrument, pattern, mode=mode)
    values = ParameterTable(structure, instrument).decode(
        ParameterTable(structure, instrument).x0())
    return model, values


def _nac_structure():
    s = rx.Structure.from_cif(str(NAC_CIF))
    s.phases[0].scale.value = 1e-6
    return s


@pytest.fixture(scope="module")
def nac_noiseless():
    """The complete NAC model's own pattern, evaluated exactly.

    **Consumers must carry** ``@pytest.mark.xdist_group("nac-noiseless")``, so
    one worker builds it rather than each worker that draws a consumer.
    """
    structure = _nac_structure()
    model, values = _nac_model(structure)
    y = model.evaluate(values)
    return PatternData(two_theta=model.tt.tolist(), intensity=np.asarray(y).tolist())


def _distance_to_site(maps, xyz, label_xyz):
    metric = direct_metric_tensor(*maps.cell)
    images = np.array(expand_positions(get_spacegroup(maps.space_group),
                                       np.asarray(label_xyz, dtype=np.float64)))
    return _min_distance(np.asarray(xyz), images, metric)


def _site(structure, label):
    atom = next(a for a in structure.phases[0].atoms if a.label == label)
    return (atom.x.value, atom.y.value, atom.z.value)


def test_fft_size_has_no_prime_factor_above_five():
    assert [_fft_size(n) for n in (1, 7, 31, 32, 33, 49, 121)] == [
        1, 8, 32, 32, 36, 50, 125]


@pytest.mark.parametrize("sigma, expected", [(0.0, None), (2.0, 1.5)])
def test_a_peak_on_a_map_with_no_spread_has_no_significance(sigma, expected):
    """σ ≤ 0 leaves no unit for the height, so ``significance`` is ``None``,
    the package's unmeasured state, not NaN (PR #1613's round-2 review).

    A map built by ``fourier_maps`` reaches σ = 0 only when it is zero
    everywhere, and then it has no peak, so the case is driven through
    ``_extrema`` directly; σ = 2 is the positive arm, height / σ.
    """
    grid = np.zeros((8, 8, 8))
    grid[3, 4, 5] = 3.0
    peaks, n_merged = _extrema(grid, sigma, get_spacegroup("P 1"),
                               direct_metric_tensor(5.0, 5.0, 5.0, 90.0, 90.0, 90.0),
                               [], 5.0 / 8, sign=1.0)
    assert n_merged == 0 and len(peaks) == 1
    assert peaks[0].height == 3.0
    assert peaks[0].significance == expected


@pytest.mark.xdist_group("nac-noiseless")
def test_a_model_partitioning_its_own_pattern_leaves_no_difference_density(
        nac_noiseless):
    """Negative arm, exact: I_obs = I_calc, so every ΔF coefficient is zero.

    The observed map is then the model's own density, and its six highest
    peaks are NAC's six sites, one each.
    """
    structure = _nac_structure()
    model, values = _nac_model(structure, nac_noiseless)
    maps = fourier_maps_from_model(model, values, structure)
    assert maps.units == "e/Å³" and maps.phase_convention.endswith("exact")
    assert maps.n_reflections > 100
    assert np.abs(maps.difference.grid).max() < 1e-9 * maps.observed.sigma
    top = maps.observed.peaks[:6]
    assert {p.nearest_atom for p in top} == NAC_SITES
    assert max(p.nearest_distance for p in top) < 0.10


@pytest.mark.xdist_group("nac-noiseless")
def test_the_atom_a_model_lacks_is_the_top_difference_peak(nac_noiseless):
    """Positive arm, no refit: the complete pattern read by NAC minus Na1."""
    full = _nac_structure()
    na1 = _site(full, "Na1")
    partial = _nac_structure()
    partial.phases[0].atoms = [a for a in partial.phases[0].atoms if a.label != "Na1"]
    model, values = _nac_model(partial, nac_noiseless)
    maps = fourier_maps_from_model(model, values, partial)
    top = maps.difference.peaks[0]
    assert _distance_to_site(maps, top.xyz, na1) < 0.10
    assert top.significance > 3.0
    # nothing is placed there, so the nearest *model* atom is far away
    assert top.nearest_distance > 1.5


def _own_pattern(structure, instrument=None, tt=None):
    """``structure`` compiled on ``instrument`` against its own noiseless pattern."""
    if instrument is None:
        instrument = rx.Instrument.debye_scherrer(wavelength=WAVELENGTH)
        instrument.source.dispersion = None
    tt = np.linspace(2.0, 24.0, 6000) if tt is None else tt
    table = ParameterTable(structure, instrument)
    values = table.decode(table.x0())

    def _compile(y):
        return compile_model(structure, instrument, PatternData(
            two_theta=tt.tolist(), intensity=np.asarray(y).tolist()), mode="rietveld")

    return _compile(_compile(np.zeros(len(tt))).evaluate(values)), values


def _self_partition(cif, **kw):
    """A structure's maps from its own noiseless pattern."""
    structure = rx.Structure.from_cif(str(DATA / cif))
    structure.phases[0].scale.value = 1e-6
    model, values = _nac_model(structure, **kw)
    pattern = PatternData(two_theta=model.tt.tolist(),
                          intensity=np.asarray(model.evaluate(values)).tolist())
    model, values = _nac_model(structure, pattern, **kw)
    return structure, model, values


def test_a_peak_split_by_a_mirror_between_two_grid_points_is_kept():
    """LaMnO₃'s La1 sits on the mirror at y = ¼, midway between points 13 and
    14 of a 54-point b axis, so the two read the same to the bit; a strict
    26-neighbour test kept neither and lost the heaviest atom (the review)."""
    structure, model, values = _self_partition("gsas2_bt1_lamno3.cif")
    maps = fourier_maps_from_model(model, values, structure, grid_step=0.142373)
    assert maps.observed.grid.shape == (45, 54, 40)
    la = [p for p in maps.observed.peaks if p.nearest_atom == "La1"]
    assert la and la[0].nearest_distance < 0.10
    assert maps.observed.peaks[0] is la[0]


@pytest.mark.parametrize("cif", ["gsas2_bt1_lamno3.cif", "cod_1567181.cif"])
def test_peaks_and_holes_are_listed_in_order_of_their_height(cif):
    """``height`` is the value fitted between grid points, so the lists are
    ordered by it and not by the grid values the search started from (on
    ``cod_1567181`` 61 of 148 observed peaks were followed by a higher one)."""
    structure, model, values = _self_partition(cif)
    maps = fourier_maps_from_model(model, values, structure)
    for m in (maps.observed, maps.difference):
        heights = [p.height for p in m.peaks]
        depths = [p.height for p in m.holes]
        assert heights == sorted(heights, reverse=True)
        assert depths == sorted(depths)


def test_the_copy_of_a_peak_that_is_listed_is_the_one_that_fits_highest():
    """Two inversion images of one peak that fall differently on the grid: the
    one lower at its grid point fits higher between points, and that is the
    height listed and ranked by."""
    grid = np.zeros((16, 16, 16))
    grid[3, 4, 5] = 10.0                       # fits 10.0
    grid[13, 12, 11], grid[14, 12, 11] = 9.9, 8.0  # fits about 10.6
    peaks, n_merged = _extrema(grid, 1.0, get_spacegroup("P -1"),
                               direct_metric_tensor(8.0, 8.0, 8.0, 90.0, 90.0, 90.0),
                               [], 8.0 / 16, sign=1.0)
    assert len(peaks) == 1 and n_merged == 1
    assert peaks[0].height > 10.5


def test_printing_the_maps_shows_a_few_peaks_and_not_the_lists():
    """``print(maps)`` is the first thing done with the answer, and the field
    dump ran to tens of thousands of characters (WP-1544's rule for a result a
    reader prints)."""
    structure, model, values = _self_partition("cod_1567181.cif")
    maps = fourier_maps_from_model(model, values, structure)
    assert len(maps.observed.peaks) > 100  # the lists a print must not dump
    text = str(maps)
    assert len(text) < 3_000
    assert len(repr(maps)) < 3_000 and len(repr(maps.observed)) < 1_000
    assert f"d_min = {maps.d_min:.3f} Å" in text
    assert maps.observed.peaks[0].nearest_atom in text
    assert maps.difference.holes[0].nearest_atom in text
    assert maps.caveats[1] in text and maps.caveats[0] not in text
    # a coordinate just under 1 is the cell's origin, and prints as it
    assert "1.000 " not in text.split("x y z", 1)[1]


def test_a_dispersive_source_states_its_phase_convention():
    """NAC at Cu Kα with f′ and f″ declared: the convention says so, the
    observed map still finds the six sites (the f″ path, otherwise untested),
    and the map's coefficients carry arg A, the phase of ½(F(h) + F(−h)*).

    The phase is read back from the map itself, so the arm fails when the
    module phases by arg F = arg(A + iB) instead: those coefficients are not
    Hermitian, the synthesis drops their imaginary part, and the phases read
    back are off by up to 0.64 rad here, against 3e-15 under arg A (PR #1613's
    review; the six-site and ΔF assertions pass either way).
    """
    structure, model, values = _self_partition(
        "cod_1000236.cif", wavelength=1.5406, dispersion=True, tt_max=150.0)
    maps = fourier_maps_from_model(model, values, structure)
    assert "f'' is declared" in maps.phase_convention
    top = maps.observed.peaks[:6]
    assert {p.nearest_atom for p in top} == NAC_SITES
    assert max(p.nearest_distance for p in top) < 0.10
    assert np.abs(maps.difference.grid).max() < 1e-9 * maps.observed.sigma

    cp = model.phases[0]
    hkl = np.asarray(cp.reflections.hkl, dtype=np.intp)
    hkl = np.concatenate([hkl, -hkl])  # I2₁3 has no inversion: both hands
    d = np.asarray(d_spacings(hkl, *maps.cell))
    site_args = model._site_values(0, values, maps.cell)
    a_pos, b_pos = structure_factors_ab(hkl, d, cp.sites, *site_args)
    a_neg, b_neg = structure_factors_ab(-hkl, d, cp.sites, *site_args)
    assert b_pos is not None and np.abs(b_pos).max() > 0.01 * np.abs(a_pos).max()
    friedel_mean = 0.5 * ((a_pos + 1j * b_pos) + np.conj(a_neg + 1j * b_neg))
    assert np.abs(friedel_mean - a_pos).max() < 1e-9 * np.abs(a_pos).max()
    grid = maps.observed.grid
    coeff = np.fft.ifftn(grid)[tuple(np.mod(hkl[:, i], grid.shape[i]) for i in range(3))]
    strong = np.abs(coeff) > 1e-3 * np.abs(coeff).max()
    assert strong.sum() > 100
    assert np.abs(np.angle(coeff[strong] * np.conj(a_pos[strong]))).max() < 1e-9


@pytest.mark.xdist_group("nac-noiseless")
def test_a_le_bail_model_is_refused(nac_noiseless):
    structure = _nac_structure()
    model, values = _nac_model(structure, nac_noiseless, mode="lebail")
    with pytest.raises(ValueError, match="mode is 'lebail'"):
        fourier_maps_from_model(model, values, structure)


def test_an_unfitted_refinement_is_refused():
    structure = _nac_structure()
    ref = rx.Refinement(structure, rx.Instrument.debye_scherrer(wavelength=WAVELENGTH))
    with pytest.raises(RuntimeError, match="fit"):
        fourier_maps(ref)


def test_the_result_of_a_fit_in_place_of_its_refinement_is_refused_by_name():
    """``ref.fit()`` returns a result, the object at hand when a map is wanted.
    Told to "call fit() first", a caller who has would fit again for nothing."""
    result = rx.RefinementResult.model_construct()
    with pytest.raises(TypeError, match="got RefinementResult: pass the Refinement"):
        fourier_maps(result)


def test_the_entry_point_is_exported_from_rietx():
    """The public route is ``rx.fourier_maps``, declared provisional."""
    from rietx.solve import fourier

    assert rx.fourier_maps is fourier.fourier_maps
    assert (rx.FourierMaps, rx.FourierMap, rx.MapPeak) == (
        fourier.FourierMaps, fourier.FourierMap, fourier.MapPeak)


@pytest.mark.xdist_group("nac-noiseless")
def test_a_fit_with_several_phases_and_none_named_is_refused(nac_noiseless):
    """The likeliest misuse (DESIGN-RULES.md, Rule 4): a two-phase fit, as
    NAC with its CaF₂ impurity is, mapped with no ``phase``.  Mapping phase 0
    would answer a question nobody asked, so it raises naming both; naming
    one maps it, and a phase that is not an index raises by name."""
    nac = _nac_structure()
    second = _nac_structure()  # told apart by its cell and by lacking Na1
    second.phases[0].name = "NAC copy"
    for edge in ("a", "b", "c"):
        getattr(second.phases[0].cell, edge).value *= 1.01
    second.phases[0].atoms = [a for a in second.phases[0].atoms if a.label != "Na1"]
    structure = rx.Structure(phases=[*nac.phases, *second.phases])
    model, values = _nac_model(structure, nac_noiseless)
    with pytest.raises(ValueError, match=r"2 phases.*phase=<index>.*NAC copy"):
        fourier_maps_from_model(model, values, structure)
    with pytest.raises(TypeError, match="phase index"):
        fourier_maps_from_model(model, values, structure, phase="NAC copy")
    with pytest.raises(IndexError, match="out of range"):
        fourier_maps_from_model(model, values, structure, phase=2)
    first = fourier_maps_from_model(model, values, structure, phase=0)
    maps = fourier_maps_from_model(model, values, structure, phase=1)
    assert maps.phase == "NAC copy"
    assert maps.cell[0] == pytest.approx(1.01 * first.cell[0], rel=1e-12)
    assert "Na1" in {p.nearest_atom for p in first.observed.peaks[:6]}
    assert "Na1" not in {p.nearest_atom for p in maps.observed.peaks}


@pytest.mark.xdist_group("nac-noiseless")
def test_a_phase_not_fitted_from_its_structure_is_refused(nac_noiseless):
    """Beside a Rietveld phase, a Pawley phase and one holding extracted
    intensities (WP-2321) have no structure behind their |F|², so no phases.
    The extracted one was mapped on its placeholder atoms' phases, and its top
    peak was the placeholder; the Pawley one was refused for having no
    observed share."""
    from rietx.schemas.structure import ExtractedIntensities

    def _two_phases(**update):
        second = _nac_structure().phases[0].model_copy(
            update={"name": "unsolved", **update})
        return rx.Structure(phases=[*_nac_structure().phases, second])

    refl = _nac_model(_nac_structure(), nac_noiseless)[0].phases[0].reflections
    table = ExtractedIntensities(hkl=[tuple(int(i) for i in h) for h in refl.hkl],
                                 f_squared=[1.0] * len(refl.hkl))
    for update, how in (({"intensities": "pawley"}, "Pawley"),
                        ({"intensities": "extracted", "extracted_intensities": table},
                         "extracted intensities")):
        structure = _two_phases(**update)
        model, values = _nac_model(structure, nac_noiseless)
        with pytest.raises(ValueError, match=rf"'unsolved'\) .*{how}"):
            fourier_maps_from_model(model, values, structure, phase=1)
        assert fourier_maps_from_model(model, values, structure, phase=0).phase != "unsolved"


def test_a_reflection_centred_off_the_data_stays_out_of_the_maps():
    """Only the tail of a reflection centred past the last channel is on the
    data, and its observed share is that tail's counts over the tail's
    calculated ones: noise over almost nothing, up to 5 times |F_calc|² here.
    Eight to ten such reflections outweighed the other 110 in the difference
    map of a *right* model, raising its σ about 25-fold.

    NAC's own pattern to 23.7° with counting noise on a flat background, read
    by the model that made it, nothing refitted."""
    structure = _nac_structure()
    tt = np.linspace(2.0, 23.7, 6000)

    def _model(intensity):
        return _nac_model(structure, PatternData(two_theta=tt.tolist(),
                                                 intensity=intensity.tolist()))

    model, values = _model(np.zeros(len(tt)))
    y = np.asarray(model.evaluate(values))
    structure.phases[0].scale.value *= 1e4 / y.max()
    counts = np.random.default_rng(0).poisson(1e4 / y.max() * y + 50.0) - 50.0
    model, values = _model(counts.astype(np.float64))
    maps = fourier_maps_from_model(model, values, structure)

    d = np.asarray(d_spacings(model.phases[0].reflections.hkl, *maps.cell))
    centre = 2.0 * np.degrees(np.arcsin(WAVELENGTH / (2.0 * d)))
    on_data = centre <= tt[-1]
    assert (~on_data).sum() > 4  # the positive arm: the compile holds such rows
    assert maps.n_reflections == on_data.sum()
    assert (maps.n_off_data, maps.n_unobserved) == ((~on_data).sum(), 0)
    assert maps.d_min == d[on_data].min()
    assert maps.difference.sigma < 0.02 * maps.observed.sigma  # 0.22 with them in


@pytest.mark.parametrize("wavelength, tt", [
    (WAVELENGTH, np.linspace(2.0, 24.0, 6000)),
    # the primary itself reaches no d below λ/2, so it draws nothing there and
    # the harmonic is all of what is drawn
    (1.54, np.linspace(5.0, 155.0, 7500))])
def test_a_weak_harmonic_does_not_measure_a_reflection_for_the_maps(wavelength, tt):
    """λ/2 at 1 % puts reflections to half the primary's d_min on the data, each
    as counts under a line of 1 % of its intensity.  On the public BT-1 Cu(311)
    pattern of ``test_harmonics.py``, fitted with its harmonic, that gave 499
    reflections for the primary's 79; without O2 the top difference peak lay
    3.0 Å from it, and lies on it with them left out."""
    structure = _nac_structure()
    instrument = rx.Instrument.debye_scherrer(wavelength=wavelength)
    instrument.source.dispersion = None
    single = fourier_maps_from_model(*_own_pattern(structure, instrument, tt), structure)
    instrument.source.lines.append(instrument.source.lines[0].model_copy(deep=True))
    instrument.source.lines[1].wavelength.value = wavelength / 2.0
    instrument.source.lines[1].weight.value = 0.01
    both = fourier_maps_from_model(*_own_pattern(structure, instrument, tt), structure)
    assert both.n_off_data > 3 * single.n_reflections  # they are compiled
    assert (both.n_reflections, both.d_min) == (single.n_reflections, single.d_min)


def test_a_flat_topped_line_is_measured_by_its_box_and_not_its_width():
    """A monochromator box 0.4° wide on a line of 0.05° FWHM spans four 0.1°
    channels wherever its centre falls; read by the FWHM alone, three in four
    of the reflections inside the data looked unmeasured."""
    from rietx.schemas.common import Parameter

    structure = _nac_structure()
    instrument = rx.Instrument.debye_scherrer(wavelength=1.5406)
    instrument.source.dispersion = None
    instrument.profile.w.value, instrument.profile.x.value = 0.05 ** 2, 0.0
    instrument.profile.box_a = Parameter(value=0.4)
    model, values = _own_pattern(structure, instrument, np.arange(10.0, 100.0, 0.1))
    maps = fourier_maps_from_model(model, values, structure)
    centre = np.asarray(model.phase_peaks(0, values)[0][0])
    inside = (centre > 10.3) & (centre < 99.6)
    assert inside.sum() > 100
    assert maps.n_reflections >= inside.sum()


def test_merged_scans_keep_every_reflection_inside_them():
    """Two scans at one step merged 0.002° apart leave steps of 0.002° and
    0.018° in turn; a rule that reads channel widths can lose half of each peak
    there."""
    structure = _nac_structure()
    one = np.arange(2.0, 24.0, 0.02)
    even = fourier_maps_from_model(*_own_pattern(structure, tt=one), structure)
    merged = fourier_maps_from_model(
        *_own_pattern(structure, tt=np.sort(np.r_[one, one + 0.002])), structure)
    assert (merged.n_reflections, merged.d_min) == (even.n_reflections, even.d_min)


def test_a_range_that_holds_no_peak_says_so():
    """Tails reach the range, so the partition gives shares and "no reflection
    has an observed share" was not the reason."""
    structure = _nac_structure()
    full, values = _nac_model(structure)
    centre = np.sort(np.asarray(full.phase_peaks(0, values)[0][0]))
    k = int(np.argmax(np.diff(centre)))
    between = np.linspace(centre[k] + 0.2, centre[k + 1] - 0.2, 200)
    with pytest.raises(ValueError, match="only their tails"):
        fourier_maps_from_model(*_own_pattern(structure, tt=between), structure)


def test_a_bank_reflection_centred_off_the_data_stays_out_of_the_maps():
    """The same rule on a time-of-flight bank, whose peaks carry four widths
    and lie on a grid in µs: the bank's own pattern with counting noise, cut
    above its two shortest flight times' centres, read by the model that made
    it.  With the two tails in, the difference map's σ is 0.027 of the observed
    map's, and 0.011 without."""
    from tests.test_tof_pawley import GRID, bank, compiled, pattern, perovskite

    structure = perovskite()
    model, _t, values = compiled(structure, bank(), pattern(np.ones(len(GRID))))
    counts = np.random.default_rng(1).poisson(np.asarray(model.evaluate(values)))
    model, _t, values = compiled(structure, bank(), pattern(counts),
                                 limits=(11300.0, 51000.0))
    maps = fourier_maps_from_model(model, values, structure)
    centre = np.asarray(model.phase_peaks(0, values)[0][0])
    on_data = (centre >= model.grid[0]) & (centre <= model.grid[-1])
    assert (~on_data).sum() == 2  # the positive arm: the compile holds such rows
    assert (maps.n_reflections, maps.n_off_data) == (on_data.sum(), 2)
    assert maps.difference.sigma < 0.02 * maps.observed.sigma


# ---------------------------------------------------------------- real data
# The distance a difference peak may sit from the atom the model lacks, as a
# fraction of d_min.  Measured on NAC's three removals (0.010-0.153), not tuned
# to pass; on the noiseless pattern minus F3 the partial model's phases alone
# leave 0.125 Å, a floor of the map and not of the refit.  Tier 3.
D_MIN_FRACTION = 0.25


@pytest.fixture(scope="module")
def nac_fits():
    """The NAC protocol, refitted complete and without each of three atoms.

    One Le Bail pass seeds all four Rietveld fits, as in
    ``test_acceptance_nac.nac_rietveld``: the Le Bail cell and instrument,
    the CaF₂ impurity appended, ``mccusker_default`` plus a Biso stage.
    """
    from tests.test_acceptance_nac import LIMITS, _caf2_phase, build_nac_inputs

    data, structure, instrument = build_nac_inputs()
    ref_lb = rx.Refinement(structure, instrument)
    ref_lb.fit(data, mode="lebail", plan="profile_only",
               two_theta_limits=LIMITS)
    out = {}
    for removed in (None, "Na1", "F3", "Al1"):
        s2 = ref_lb.fitted_structure.model_copy(deep=True)
        i2 = ref_lb.fitted_instrument.model_copy(deep=True)
        s2.phases[0].scale.value = 1e-6
        if removed is not None:
            s2.phases[0].atoms = [a for a in s2.phases[0].atoms if a.label != removed]
        s2.phases.append(_caf2_phase())
        plan = rx.RefinementPlan.mccusker_default()
        plan.stages.append(rx.Stage("biso", ["phases.*.atoms.*.biso"]))
        plan.intermediate_ftol = 1e-6
        plan.closing_window_tol = 1e-3
        ref = rx.Refinement(s2, i2)
        result = ref.fit(data, plan=plan, two_theta_limits=LIMITS)
        assert result.status == "converged"
        out[removed] = fourier_maps(ref, 0)
    return structure, out


@pytest.mark.slow
@pytest.mark.xdist_group("nac")
def test_nac_observed_map_has_the_six_sites(nac_fits):
    _structure, maps = nac_fits
    top = maps[None].observed.peaks[:6]
    assert {p.nearest_atom for p in top} == NAC_SITES
    assert max(p.nearest_distance for p in top) < 0.10


@pytest.mark.slow
@pytest.mark.xdist_group("nac")
@pytest.mark.parametrize("removed", ["Na1", "F3", "Al1"])
def test_nac_minus_one_atom_shows_it_as_the_top_difference_peak(nac_fits, removed):
    """Positive arm on real data, each control the complete model's map.

    The top ΔF peak lies nearer the removed site than to any atom the full
    structure has, above 3σ of its map, and higher (e/Å³) than anything the
    complete model's map holds.  Measured distances to the site are in
    WP-1901's handover.  The distance bar is a fraction of ``d_min``, the
    resolution of a map: ``D_MIN_FRACTION`` (a quarter, tier 3: ours, read off
    three removals on one dataset, the measured fractions are 0.010, 0.153
    and 0.117 at d_min 0.996 Å).  A fixed 0.10 Å held for Al1 alone.
    """
    structure, maps = nac_fits
    m = maps[removed]
    top = m.difference.peaks[0]
    metric = direct_metric_tensor(*m.cell)
    group = get_spacegroup(m.space_group)
    nearest = min(
        (_min_distance(np.asarray(top.xyz),
                       np.array(expand_positions(group, np.array(_site(structure, a.label)))),
                       metric), a.label)
        for a in structure.phases[0].atoms)
    assert nearest[1] == removed
    assert top.significance > 3.0
    assert top.height > maps[None].difference.peaks[0].height
    assert nearest[0] < D_MIN_FRACTION * m.d_min, (
        f"{removed}: {nearest[0]:.3f} Å = {nearest[0] / m.d_min:.3f} d_min")


@pytest.mark.parametrize("a, b, c, beta", [(5.0, 6.0, 30.0, 150.0),
                                           (3.5, 12.0, 25.0, 140.0),
                                           (5.0, 6.0, 20.0, 125.0)])
def test_the_nearest_image_is_exact_in_an_oblique_cell(a, b, c, beta):
    """Round 2 of #1613: the ±1 box missed the minimum image when β is far from 90°.

    The reference is a brute-force search over ±6 cells.
    """
    rng = np.random.default_rng(7)
    be = np.radians(beta)
    metric = np.array([[a * a, 0.0, a * c * np.cos(be)],
                       [0.0, b * b, 0.0],
                       [a * c * np.cos(be), 0.0, c * c]])
    shifts = np.stack(np.meshgrid(*[np.arange(-6, 7)] * 3, indexing="ij"),
                      axis=-1).reshape(-1, 3).astype(float)
    for _ in range(300):
        p, q = rng.random(3), rng.random((1, 3))
        trial = (p - q)[:, None, :] + shifts[None]
        want = np.sqrt(np.einsum("...i,ij,...j->...", trial, metric, trial).min())
        assert _min_distance(p, q, metric) == pytest.approx(want, abs=1e-9)
