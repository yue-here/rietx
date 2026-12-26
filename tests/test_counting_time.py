"""A counting time the file states: σ of a rate whose values are whole numbers,
and points counted for different times on one scale."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.io.formats.base import is_count_per_s, sigma_by_arithmetic
from tests.test_readers import _write_pdcif, write_brml, write_ras, write_rasx, write_xrdml

DATA = Path(__file__).parent / "data"
N = 400
TT = np.round(20.0 + 0.01 * np.arange(N), 4)
COUNTS = np.random.default_rng(1226).poisson(90.0, N).astype(float)


def _arithmetic(y, t, unit=""):
    found: list = []
    return sigma_by_arithmetic(y, t, unit, path="x", diagnostics=found), found


# ------------------------------------------------- a rate of whole numbers
@pytest.mark.parametrize("unit", ["cps", "counts", ""])
@pytest.mark.parametrize("t", [0.2, 0.1, 0.5])
def test_a_rate_over_one_nth_of_a_second_is_no_count(t, unit):
    """n/0.2 s = 5n is a whole number, and its σ is √n/t, not √(5n)."""
    sigma, found = _arithmetic(COUNTS / t, t, unit)
    assert found == []
    assert sigma == pytest.approx(np.sqrt(COUNTS) / t)


@pytest.mark.parametrize("unit", ["counts", ""])
@pytest.mark.parametrize("t", [0.075, 0.2, 0.31, 1.0, 2.0, 50.0, 1e-4])
def test_counts_stay_counts_whatever_the_time(t, unit):
    """Whole numbers that are no multiple of 1/t are the counts themselves.  At
    1e-4 s every y·t is near zero, and so near a whole number."""
    assert _arithmetic(COUNTS, t, unit) == (None, [])
    small = np.array([1.0, 2.0, 0.0, 3.0, 7.0])
    assert _arithmetic(small, 1e-4, unit) == (None, [])


def test_a_stated_rate_of_whole_numbers_with_no_time_to_fit_it_is_reported():
    """Counts per second, whole, and no counting time that makes them counts:
    the file contradicts itself or rounded, so σ is withheld aloud, as it is for
    a rate whose y·t is not whole.  Over 2 s, y·t is whole whatever y is, and
    counts of any parity give halves."""
    for t in (None, 0.3, 2.0, np.where(TT < 21.0, 2.0, 5.0)):
        sigma, found = _arithmetic(COUNTS + 1.0, t, "cps")
        assert sigma is None
        assert [d.code for d in found] == ["PATTERN_INTENSITY_SCALED"]
        assert "stored values are whole numbers" in found[0].message
    # the same rate as stored is no whole number at every point, and is read
    sigma, found = _arithmetic(COUNTS / 2.0, 2.0, "counts/s")
    assert found == []
    assert sigma == pytest.approx(np.sqrt(COUNTS) / 2.0)


@pytest.mark.parametrize("unit,rate", [
    ("cps", True), ("CPS", True), ("counts/s", True), ("counts per second", True),
    ("Counts s^-1", True), ("cts/sec", True), ("counts / (s)", True),
    ("counts", False), ("", False), ("counts/us", False), ("counts s", False),
    ("counts/s/uAh", False), ("counts per channel", False), ("counts/ms", False)])
def test_the_unit_that_states_a_rate(unit, rate):
    assert is_count_per_s(unit) is rate


def test_a_fast_rigaku_scan_in_cps_gets_the_rates_sigma(tmp_path):
    """0.01° at 3°/min is 0.2 s a point, in both Rigaku containers."""
    rows = [(x, c / 0.2, 1.0) for x, c in zip(TT, COUNTS, strict=True)]
    ras = write_ras(tmp_path / "fast.ras", rows, unit_y="cps", step=0.01,
                    speed=3.0, speed_unit="deg/min")
    rasx = write_rasx(tmp_path / "fast.rasx", [dict(rows=rows, step=0.01, speed=3.0,
                                                   unit="cps")])
    for p in (ras, rasx):
        found: list = []
        pat = rx.read_pattern(p, diagnostics=found)
        assert found == []
        assert pat.sigma == pytest.approx(list(np.sqrt(COUNTS) / 0.2))


@pytest.mark.parametrize("version", [3, 4])
def test_a_bruker_raw_rate_reads_its_float32_time_as_the_decimal_written(version,
                                                                         tmp_path):
    """v3 stores 0.2 s in four bytes as 0.20000000298, which 1e6 counts per
    second turns into 0.003 counts, past the whole-number test's 0.001."""
    from tests.writers_xrd import write_raw3, write_raw4

    n = 200_000.0 + np.arange(N)
    spec = dict(start=20.0, step=0.01, intensity=list(n / 0.2))
    p = (write_raw3(tmp_path / "r.raw", [dict(spec, step_time=0.2)]) if version == 3
         else write_raw4(tmp_path / "r.raw", [dict(spec, step_time_ms=200.0)]))
    found: list = []
    pat = rx.read_pattern(p, diagnostics=found)
    assert found == []
    assert pat.metadata["count_time_s"] == "0.2"
    assert pat.sigma == pytest.approx(list(np.sqrt(n) / 0.2))


def test_an_hdf5_rate_is_read_with_one_time_or_one_per_point(tmp_path):
    pytest.importorskip("h5py")
    from tests.writers_hdf5 import add_count_time, write_nexus

    times = np.where(TT < 22.0, 0.5, 0.2)
    for name, t in (("one", 0.5), ("each", times)):
        p = write_nexus(tmp_path / f"{name}.nxs", TT, COUNTS / t,
                        signal_units="counts/s")
        add_count_time(p, t)
        found: list = []
        pat = rx.read_pattern(p, diagnostics=found)
        assert found == []
        assert pat.sigma == pytest.approx(list(np.sqrt(COUNTS) / t))


def test_a_pdcif_intensity_stated_as_a_rate_gets_its_sigma(tmp_path):
    """The dictionary discourages 'counts per second' in this item, and files
    may state it."""
    body = {"_pd_meas_2theta_scan": list(TT),
            "_pd_meas_intensity_total": list(COUNTS / 0.2)}

    def read(*singles):
        p = _write_pdcif(tmp_path / "r.cif", body)
        head, rest = p.read_text(encoding="utf-8").split("\n", 1)
        p.write_text("\n".join([head, *singles, rest]), encoding="utf-8")
        found: list = []
        return rx.read_pattern(p, diagnostics=found), [d.code for d in found]

    pat, codes = read("_pd_meas_units_of_intensity 'counts per second'",
                      "_pd_meas_step_count_time 0.2")
    assert codes == []
    assert pat.sigma == pytest.approx(list(np.sqrt(COUNTS) / 0.2))
    pat, codes = read("_pd_meas_units_of_intensity 'counts per second'")
    assert pat.sigma is None and codes == ["PATTERN_INTENSITY_SCALED"]
    pat, codes = read()
    assert pat.sigma is None and codes == []


# ------------------------------------------- a time that changes along the scan
TIMES = np.where(TT < 21.0, 1.0, np.where(TT < 23.0, 3.0, 6.0))


@pytest.mark.parametrize("element,namespace", [
    ("intensities", "http://www.xrdml.com/XRDMeasurement/1.5"),
    ("counts", "http://www.xrdml.com/XRDMeasurement/2.1")])
def test_an_xrdml_counting_time_per_point_is_divided_out(element, namespace, tmp_path):
    p = write_xrdml(tmp_path / "v.xrdml", start=TT[0], end=TT[-1], counts=COUNTS,
                    element=element, namespace=namespace, count_times=TIMES)
    found: list = []
    pat = rx.read_pattern(p, diagnostics=found)
    assert pat.intensity == pytest.approx(list(COUNTS / TIMES))
    assert pat.sigma == pytest.approx(list(np.sqrt(COUNTS) / TIMES))
    assert [(d.code, d.level) for d in found] == [("PATTERN_COUNTS_DIVIDED_BY_TIME", "info")]
    assert "1 to 6 s a point" in found[0].message
    assert pat.metadata["intensity_unit"] == "cps"


def test_an_attenuation_and_a_counting_time_per_point_compose(tmp_path):
    factor = np.where(np.arange(N) == 7, 188.0, 1.0)
    p = write_xrdml(tmp_path / "va.xrdml", start=TT[0], end=TT[-1], counts=COUNTS,
                    attenuation=factor, count_times=TIMES)
    found: list = []
    pat = rx.read_pattern(p, diagnostics=found)
    assert pat.intensity == pytest.approx(list(COUNTS * factor / TIMES))
    assert pat.sigma == pytest.approx(list(np.sqrt(COUNTS) * factor / TIMES))
    assert {d.code for d in found} == {"XRDML_ATTENUATOR_APPLIED",
                                       "PATTERN_COUNTS_DIVIDED_BY_TIME"}


def test_equal_times_listed_per_point_change_nothing(tmp_path):
    p = write_xrdml(tmp_path / "e.xrdml", start=TT[0], end=TT[-1], counts=COUNTS,
                    count_times=np.full(N, 3.0))
    found: list = []
    pat = rx.read_pattern(p, diagnostics=found)
    assert found == [] and pat.sigma is None
    assert pat.intensity == list(COUNTS)


def test_pdcif_counts_are_divided_by_the_time_beside_them(tmp_path):
    """``_pd_meas_counts_total`` is raw counts by definition, "if the counting
    time varies for different points, it may be included in the loop"."""
    found: list = []
    pat = rx.read_pattern(_write_pdcif(tmp_path / "v.cif", {
        "_pd_meas_2theta_scan": list(TT), "_pd_meas_counts_total": list(COUNTS),
        "_pd_meas_step_count_time": list(TIMES)}), diagnostics=found)
    assert pat.intensity == pytest.approx(list(COUNTS / TIMES))
    assert pat.sigma == pytest.approx(list(np.sqrt(COUNTS) / TIMES))
    assert [d.code for d in found] == ["PATTERN_COUNTS_DIVIDED_BY_TIME"]


def test_a_brml_time_that_changes_is_reported_and_the_values_kept(tmp_path):
    """No public description of the format says whether the time has been
    divided out, so the reader says so and changes nothing."""
    rows = [(t, 1, x, x / 2, int(c)) for t, x, c in zip(TIMES, TT, COUNTS, strict=True)]
    found: list = []
    pat = rx.read_pattern(write_brml(tmp_path / "v.brml", [dict(rows=rows)]),
                          diagnostics=found)
    assert pat.intensity == list(COUNTS)
    assert [(d.code, d.level) for d in found] == [("PATTERN_INTENSITY_SCALED", "warning")]
    assert "1 to 6 s a point (MeasuredTime)" in found[0].message


def test_hdf5_counts_beside_a_time_per_point_are_reported(tmp_path):
    pytest.importorskip("h5py")
    from tests.writers_hdf5 import add_count_time, write_nexus

    p = write_nexus(tmp_path / "v.nxs", TT, COUNTS, signal_units="counts")
    add_count_time(p, TIMES)
    found: list = []
    pat = rx.read_pattern(p, diagnostics=found)
    assert pat.sigma is None and pat.intensity == list(COUNTS)
    assert [d.code for d in found] == ["PATTERN_INTENSITY_SCALED"]


def test_a_clock_s_jitter_is_no_change_of_scale(tmp_path):
    """NeXus's count_time is the *elapsed* time: 1.000 s and 1.003 s beside 90
    counts move no point by its own σ, so nothing is said."""
    pytest.importorskip("h5py")
    from tests.writers_hdf5 import add_count_time, write_nexus

    p = write_nexus(tmp_path / "j.nxs", TT, COUNTS, signal_units="counts")
    add_count_time(p, 1.0 + 0.003 * (np.arange(N) % 2))
    found: list = []
    assert rx.read_pattern(p, diagnostics=found).intensity == list(COUNTS)
    assert found == []


@pytest.mark.parametrize("body", [
    {"_pd_meas_intensity_total": list(COUNTS)},
    {"_pd_meas_counts_total": list(COUNTS),
     "_pd_proc_ls_weight": list(1.0 / COUNTS)}])
def test_a_pdcif_time_no_definition_settles_is_reported(body, tmp_path):
    found: list = []
    pat = rx.read_pattern(_write_pdcif(tmp_path / "w.cif", {
        "_pd_meas_2theta_scan": list(TT), **body,
        "_pd_meas_step_count_time": list(TIMES)}), diagnostics=found)
    assert pat.intensity == list(COUNTS)
    assert "PATTERN_INTENSITY_SCALED" in [d.code for d in found]


def test_a_uxd_value_carried_on_to_a_second_line_reads(tmp_path):
    """Bruker's XCH converter splits a long ``_SAMPLE`` over ``_+SAMPLE``."""
    p = tmp_path / "long.uxd"
    p.write_text("_FILEVERSION=2\n_SAMPLE='NAC 0.5 '\n_+SAMPLE='second half'\n"
                 "_DRIVE='COUPLED'\n_STEPTIME=1.0\n_STEPSIZE=0.02\n_START=10.0\n"
                 "_COUNTS\n 47 37 49 43\n 45 33 47 44\n", encoding="utf-8")
    assert len(rx.read_pattern(p).intensity) == 8


# ------------------------------------------------- a monitor beside each point
#
# A scan with a position-sensitive detector sums its frames onto one 2θ grid.
# The angles near both ends are reached by fewer detector positions, so both the
# counts and the monitor fall off there.
FRAMES = np.minimum(np.minimum(np.arange(N) + 1, N - np.arange(N)), 80).astype(float)
MONITOR = 25_000.0 * FRAMES
SUMMED = np.random.default_rng(2418).poisson(4.0 * FRAMES).astype(float)


def _psd(tmp_path, **columns):
    """One data block as the pdCIF dictionary defines its items, DDL1 names."""
    found: list = []
    path = _write_pdcif(tmp_path / "psd.cif", {
        "_pd_meas_2theta_scan": list(TT),
        **{f"_pd_meas_{k}": list(v) for k, v in columns.items()}})
    return rx.read_pattern(path, diagnostics=found), found


def test_every_monitor_item_read_is_the_dictionary_s():
    from rietx.io.formats.pdcif import _PDCIF_MONITOR

    text = (DATA / "cif_dictionaries" / "cif_pd.dic").read_text(encoding="utf-8")
    for tag in _PDCIF_MONITOR:
        assert f"'{tag}'" in text


@pytest.mark.parametrize("column", ["counts_monitor", "intensity_monitor"])
def test_pdcif_counts_beside_a_monitor_that_changes_are_divided_by_it(column, tmp_path):
    """Both columns fall at the scan's ends, and the true level is one number."""
    pat, found = _psd(tmp_path, counts_total=SUMMED, **{column: MONITOR})
    k = np.median(MONITOR) / MONITOR
    assert pat.intensity == pytest.approx(list(SUMMED * k))
    assert pat.sigma == pytest.approx(list(np.sqrt(np.maximum(SUMMED, 1.0)) * k))
    (said,) = found
    assert (said.code, said.level) == ("PATTERN_COUNTS_DIVIDED_BY_MONITOR", "info")
    assert f"25000 to 2e+06 at a point (_pd_meas_{column})" in said.message
    pull = (np.asarray(pat.intensity) - 320.0) / np.asarray(pat.sigma)
    assert abs(np.mean(pull[FRAMES > 5])) < 0.3
    # undivided, the ends read low
    assert SUMMED[:20].mean() < 0.2 * 320.0


def test_an_intensity_not_defined_as_counts_keeps_its_values_beside_a_monitor(tmp_path):
    pat, found = _psd(tmp_path, intensity_total=SUMMED, counts_monitor=MONITOR)
    assert pat.intensity == list(SUMMED) and pat.sigma is None
    (said,) = found
    assert (said.code, said.level) == ("PATTERN_INTENSITY_SCALED", "warning")
    assert "_pd_meas_counts_monitor), from 25000 to 2e+06." in said.message


@pytest.mark.parametrize("column", ["counts_monitor", "intensity_monitor"])
def test_a_monitor_that_only_counts_its_own_noise_is_not_said(column, tmp_path):
    steady = np.random.default_rng(7).poisson(1e6, N).astype(float)
    pat, found = _psd(tmp_path, counts_total=COUNTS, **{column: steady})
    assert found == [] and pat.intensity == list(COUNTS)
    assert _psd(tmp_path, counts_total=COUNTS, **{column: np.zeros(N)})[1] == []


def test_a_monitor_that_follows_the_counting_time_is_taken_out_with_it(tmp_path):
    pat, found = _psd(tmp_path, counts_total=COUNTS, step_count_time=TIMES,
                      counts_monitor=1e6 * TIMES)
    assert [d.code for d in found] == ["PATTERN_COUNTS_DIVIDED_BY_TIME"]
    assert pat.intensity == pytest.approx(list(COUNTS / TIMES))
    # a beam that decayed besides is divided out too, per second
    decay = np.linspace(1.0, 0.5, N)
    pat, found = _psd(tmp_path, counts_total=COUNTS, step_count_time=TIMES,
                      counts_monitor=1e6 * TIMES * decay)
    assert [d.code for d in found] == ["PATTERN_COUNTS_DIVIDED_BY_TIME",
                                       "PATTERN_COUNTS_DIVIDED_BY_MONITOR"]
    assert "counted 500000 to 1e+06 a second" in found[1].message
    k = np.median(decay) / decay / TIMES
    assert pat.intensity == pytest.approx(list(COUNTS * k))
    assert pat.sigma == pytest.approx(list(np.sqrt(COUNTS) * k))


def test_a_monitor_that_may_be_a_rate_is_not_divided_by_beside_a_varying_time(tmp_path):
    """The dictionary gives ``_pd_meas_intensity_monitor`` to values that are not
    counts.  Beside a varying time, a rate taken per second would correct twice."""
    decay = np.linspace(1.0, 0.5, N)
    # a beam steady under either reading asks nothing
    for beam in (np.full(N, 1e6), 1e6 * TIMES):
        pat, found = _psd(tmp_path, counts_total=COUNTS, step_count_time=TIMES,
                          intensity_monitor=beam)
        assert [d.code for d in found] == ["PATTERN_COUNTS_DIVIDED_BY_TIME"]
        assert pat.intensity == pytest.approx(list(COUNTS / TIMES))
    for beam in (1e6 * decay, 1e6 * TIMES * decay):
        pat, found = _psd(tmp_path, counts_total=COUNTS, step_count_time=TIMES,
                          intensity_monitor=beam)
        assert [d.code for d in found] == ["PATTERN_COUNTS_DIVIDED_BY_TIME",
                                           "PATTERN_INTENSITY_SCALED"]
        assert "counts or a rate: take counts per second first" in found[1].suggestion
        assert pat.intensity == pytest.approx(list(COUNTS / TIMES))
    # beside a σ of their own the counts keep the time as well
    _, found = _psd(tmp_path, counts_total=COUNTS, step_count_time=TIMES,
                    counts_total_su=np.sqrt(COUNTS), intensity_monitor=1e6 * decay)
    assert [d.code for d in found] == ["PATTERN_INTENSITY_SCALED"]
    assert "if a rate, divide by the point's counting time as well" in found[0].suggestion


def test_one_correction_is_asked_for_where_the_time_changes_too(tmp_path):
    """The monitor counted for as long as the detector did, so dividing by it
    and by the time as well would correct twice."""
    beam = 1e6 * TIMES * np.linspace(1.0, 0.5, N)
    _, found = _psd(tmp_path, counts_total=COUNTS, step_count_time=TIMES,
                    counts_total_su=np.sqrt(COUNTS), counts_monitor=beam)
    assert [d.code for d in found] == ["PATTERN_INTENSITY_SCALED"]
    assert "beam monitor" in found[0].message
    # a rate is compared with the monitor per second: a steady beam is silent
    for beam, codes in ((1e6 * TIMES, []), (beam, ["PATTERN_INTENSITY_SCALED"])):
        _, found = _psd(tmp_path, intensity_total=COUNTS / TIMES,
                        step_count_time=TIMES, counts_monitor=beam)
        assert [d.code for d in found] == codes
    assert "divide each intensity and its σ by its monitor count per second" in (
        found[0].suggestion)


def test_a_point_with_no_monitor_count_is_said(tmp_path):
    steady = np.full(N, 1e6)
    steady[-3:] = 0.0
    pat, found = _psd(tmp_path, counts_total=COUNTS, counts_monitor=steady)
    assert [d.code for d in found] == ["PATTERN_INTENSITY_SCALED"]
    assert "none at 3 of 400 points" in found[0].message
    assert pat.intensity == list(COUNTS)


def test_a_processed_intensity_answers_to_no_monitor(tmp_path):
    found: list = []
    rx.read_pattern(_write_pdcif(tmp_path / "p.cif", {
        "_pd_meas_2theta_scan": list(TT), "_pd_meas_counts_total": list(SUMMED),
        "_pd_meas_counts_monitor": list(MONITOR),
        "_pd_proc_intensity_total": list(SUMMED / FRAMES)}), diagnostics=found)
    assert found == []


@pytest.mark.parametrize("tag,name", [
    ("_pd_meas_position", "distances along the detector"),
    ("_pd_meas_channel", "channel numbers")])
def test_a_detector_s_own_coordinate_is_refused_by_name(tag, name, tmp_path):
    """Turning either into 2θ takes a calibration, which rietx does not apply."""
    path = _write_pdcif(tmp_path / "c.cif", {
        tag: list(range(N)), "_pd_meas_counts_total": list(COUNTS)})
    with pytest.raises(ValueError, match=f"positions as {name}"):
        rx.read_pattern(path)


def test_two_detectors_in_one_loop_are_refused(tmp_path):
    """Their 2θ ranges overlap, and which to read is the caller's to say."""
    path = _write_pdcif(tmp_path / "d.cif", {
        "_pd_meas_detector_id": ["A"] * 200 + ["B"] * 200,
        "_pd_meas_2theta_scan": list(TT[:200]) + list(TT[100:300]),
        "_pd_meas_counts_total": list(COUNTS)})
    with pytest.raises(ValueError, match="d.cif"):
        rx.read_pattern(path)
