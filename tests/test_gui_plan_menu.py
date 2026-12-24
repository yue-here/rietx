"""WP-2378, plan menu: the built-in plans in the menu's order, and why the open
project cannot use one.

The maintainer, 2026-12-18: "we should order the plans by usefulness.
general-purpose first, then lab only, then series, then magnetic. can we
auto-hide plans that aren't applicable to the loaded data/instrument?"
``rietx.gui.plan_menu`` holds the groups and the tests.  These hold the table
to the presets, the order, and each group's test on the two example projects
and on the sources and models they do not cover.

The lab plans grey only when the package is certain the source is no X-ray
tube. The maintainer, 2026-12-18: "only when certain".
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from rietx.capabilities import capabilities
from rietx.gui import GuiSession
from rietx.gui.plan_menu import GROUP_ORDER, PLAN_GROUPS, menu_plans, unavailable
from rietx.schemas.instrument import EmissionLine, NeutronSource, Source, TOFSource
from rietx.strategy.staged import PLAN_PRESETS

ROWS = [item.model_dump(mode="json") for item in capabilities().plans]

#: The menu's order: each group in the maintainer's order, and within one the
#: order the menu had before, ``capabilities()``'s by name.
ORDER = ["mccusker_default", "mccusker_structural", "pawley_default", "profile_only",
         "instrument_calibrate", "lab_bragg_brentano", "sample_refine",
         "series_sample_refine",
         "magnetic_structural", "magnetic_width"]
LAB = {"lab_bragg_brentano", "instrument_calibrate", "sample_refine"}
MAGNETIC = {"magnetic_structural", "magnetic_width"}


def test_every_preset_has_one_group_and_no_other_name_does():
    assert set(PLAN_GROUPS) == set(PLAN_PRESETS)
    assert set(PLAN_GROUPS.values()) == set(GROUP_ORDER)


def test_the_menu_lists_general_then_lab_then_series_then_magnetic():
    listed = menu_plans(ROWS)
    assert [row["name"] for row in listed] == ORDER
    assert [row["group"] for row in listed] == [PLAN_GROUPS[n] for n in ORDER]
    # with no project open there is nothing to judge
    assert {row["unavailable"] for row in listed} == {None}
    # the capability fields pass through whole
    assert listed[0]["when_to_use"] and listed[0]["modes"]


@pytest.fixture(scope="module")
def examples(tmp_path_factory):
    """The fap (lab tube, Bragg-Brentano) and nac (11-BM, capillary) projects."""
    root = tmp_path_factory.mktemp("plan-menu")
    session = GuiSession(state_dir=root / "state")
    built = {}
    try:
        for name in ("fap", "nac"):
            session.example_open({"name": name})
            p = session.project
            built[name] = (p.refinement.instrument, p.refinement.structure,
                           {row["name"]: row["unavailable"] for row in session.plans()["plans"]})
    finally:
        session.close()
    return built


def test_a_lab_tube_greys_only_the_series_and_magnetic_plans(examples):
    *_, reasons = examples["fap"]
    assert {n for n, why in reasons.items() if why} == {"series_sample_refine"} | MAGNETIC


def test_a_synchrotron_capillary_keeps_its_lab_plans_but_one(examples):
    # one X-ray wavelength is no certainty that the source is no tube, so only
    # the plate-geometry plan greys, on the capillary nac states
    *_, reasons = examples["nac"]
    assert {n for n, why in reasons.items() if why} == (
        {"lab_bragg_brentano", "series_sample_refine"} | MAGNETIC)
    assert reasons["instrument_calibrate"] is None
    assert reasons["sample_refine"] is None


def _why(name, instrument, structure, n_series=0):
    return unavailable(name, instrument=instrument, structure=structure, n_series=n_series)


def test_only_a_neutron_source_is_certainly_no_tube(examples):
    instrument, structure, _ = examples["fap"]
    # a tabulated Kα1, a Ga metal-jet's Kα1, a W tube's Kα1, a synchrotron's λ
    for wavelength in (1.5405929, 1.34139, 0.20901, 0.4139):
        one = instrument.model_copy(update={
            "source": Source(lines=[EmissionLine(wavelength=wavelength)])})
        for name in LAB:
            assert _why(name, one, structure) is None, (name, wavelength)
    for source in (NeutronSource(wavelength=1.54), TOFSource(difc=5000.0, two_theta_bank_deg=90.0)):
        neutrons = instrument.model_copy(update={"source": source})
        for name in ("lab_bragg_brentano",):
            assert _why(name, neutrons, structure) == (
                "For an X-ray tube. This project's source is neutrons."), (name, source.kind)
        # a calibration and its sample fit serve any constant wavelength (WP-2358)
        for name in ("instrument_calibrate", "sample_refine"):
            why = _why(name, neutrons, structure)
            assert (why is None) == (source.kind == "neutron_cw"), (name, why)


def test_only_the_bragg_brentano_plan_reads_the_stated_geometry(examples):
    instrument, structure, _ = examples["fap"]
    capillary = instrument.model_copy(update={
        "geometry": instrument.geometry.model_copy(update={"kind": "debye_scherrer"})})
    assert _why("lab_bragg_brentano", capillary, structure) == (
        "For a Bragg-Brentano flat plate. This project's geometry is a Debye-Scherrer capillary.")
    assert _why("instrument_calibrate", capillary, structure) is None
    # an unstated geometry is no evidence
    unstated = instrument.model_copy(update={
        "geometry": instrument.geometry.model_copy(update={"kind": "unstated"})})
    assert _why("lab_bragg_brentano", unstated, structure) is None


def test_a_series_needs_two_staged_patterns(examples):
    instrument, structure, _ = examples["fap"]
    assert _why("series_sample_refine", instrument, structure, n_series=1)
    assert _why("series_sample_refine", instrument, structure, n_series=2) is None


def test_a_magnetic_plan_needs_an_atom_with_a_moment(examples):
    instrument, _, _ = examples["fap"]
    plain = SimpleNamespace(phases=[SimpleNamespace(atoms=[SimpleNamespace(moment=None)])])
    magnetic = SimpleNamespace(phases=[SimpleNamespace(atoms=[SimpleNamespace(moment=None),
                                                              SimpleNamespace(moment=object())])])
    for name in MAGNETIC:
        assert _why(name, instrument, plain)
        assert _why(name, instrument, magnetic) is None
