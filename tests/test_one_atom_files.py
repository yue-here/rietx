"""A split pair that ended on its special position, in the files a fit writes (#2716).

The toy is ``test_site_multiplicity_kept``'s: LaMnO3 in Pnma whose O1 is refined
as a half-occupied atom off the mirror (8 positions), and ends on it (4).  A
file states a site by its coordinates, so the refinement CIF said La2Mn2O5,
Z = 2 and a density of 6.35 beside an Rwp of 1e-9, and read back at 0.24.
"""
from types import SimpleNamespace

import gemmi
import pytest

import rietx as rx
from rietx.crystallography.one_atom import (
    as_one_atom,
    images_of_findings,
    rows_as_one_atom,
)
from rietx.gui.session import _write_foreign
from rietx.io.exporters import refinement_cif_doc
from rietx.io.projects.export_loss import collecting
from rietx.refine import replay
from tests.test_landed_bodies import PLAN as BODY_PLAN
from tests.test_landed_bodies import _on_atom, _pattern
from tests.test_site_multiplicity_kept import (
    ALL,
    LAND,
    O1,
    P,
    _instrument,
    _tensor_pair,
    _toy,
    on_the_mirror,  # noqa: F401
    truth,  # noqa: F401
)

PATH = "phases.0.atoms.O1"
KEPT, SNAPPED = "SITE_MULTIPLICITY_KEPT", "SITE_SNAPPED_TO_SPECIAL_POSITION"
WITH_OCC = rx.RefinementPlan(stages=[
    rx.Stage("all", [*ALL.turn_on, f"{PATH}.occ"])])
SCALE = rx.RefinementPlan(stages=[rx.Stage("scale", ["phases.*.scale"])])

pytestmark = pytest.mark.xdist_group("one-atom-files")


def _pair(occ: float = 0.5) -> rx.Structure:
    return rx.Structure(phases=[_toy(0.27, occ=occ, free=True)])


@pytest.fixture(scope="module")
def landed(truth):  # noqa: F811
    """The pair on its mirror, its occupancy refined."""
    ref = rx.Refinement(_pair(), _instrument())
    res = ref.fit(truth, plan=WITH_OCC, telemetry=False)
    assert abs(ref.structure.phases[0].atoms[O1].y.value - 0.25) < 5e-5
    assert KEPT in {d.code for d in res.diagnostics}
    return ref, res


def _site(block, label: str = "O1") -> dict[str, str]:
    table = block.find("_atom_site_", ["label", "fract_x", "fract_y", "fract_z",
                                       "occupancy", "site_symmetry_multiplicity"])
    return next(dict(zip(("label", "x", "y", "z", "occ", "m"), row, strict=True))
                for row in table if row[0] == label)


def _notes(block) -> str:
    return " ".join(block.find_value("_pd_proc_ls_special_details").split())


def _read_back(path, data) -> float:
    return rx.Refinement(rx.Structure.from_cif(path), _instrument(), history=False).fit(
        data, plan=SCALE, telemetry=False).statistics.rwp


def test_the_cif_states_the_content_the_fit_had(landed, truth, tmp_path):  # noqa: F811
    ref, res = landed
    ref.write_cif(tmp_path / "fit.cif")
    block = gemmi.cif.read(str(tmp_path / "fit.cif")).sole_block()
    assert block.find_value("_chemical_formula_sum").strip("'") == "La Mn O3"
    assert block.find_value("_cell_formula_units_Z") == "4"
    # LaMnO3 on the declared cell; 6.35 before
    assert float(block.find_value("_exptl_crystal_density_diffrn")) == pytest.approx(
        6.569, abs=0.001)
    assert dict(block.find("_atom_type_", ["symbol", "number_in_cell"]))["O"].startswith("12")
    # the occupancy and its su are both doubled
    row, occ = _site(block), res.parameter(f"{PATH}.occ")
    assert row["m"] == "4"
    assert gemmi.cif.as_number(row["occ"]) == pytest.approx(2 * occ.value, abs=1e-6)
    assert row["occ"] == rx.format_su(2 * occ.value, 2 * occ.stderr)
    # the mirror fixes y, so it has no su, and x is the refined one with its own
    assert row["y"] == "0.25"
    x = res.parameter(f"{PATH}.x")
    assert row["x"] == rx.format_su(x.value, x.stderr)
    assert "Site O1 of toy was refined as 8 positions" in _notes(block)
    # it is the model the fit had: 0.24 before
    assert _read_back(tmp_path / "fit.cif", truth) < 2e-3
    # the structure in hand is not changed
    assert ref.structure.phases[0].atoms[O1].occ.value == occ.value


def test_every_route_to_the_file_states_it(landed, truth, tmp_path):  # noqa: F811
    ref, res = landed
    whole = refinement_cif_doc(res, ref.fitted_structure, ref.fitted_instrument)
    alone = refinement_cif_doc(res, ref.fitted_structure, ref.fitted_instrument,
                               phase_index=0)
    drawn = replay(ref.history, res.node_id, truth)
    again = refinement_cif_doc(drawn, ref.fitted_structure, ref.fitted_instrument)
    for doc in (whole, alone, again):
        assert _site(doc.sole_block())["m"] == "4"
        assert "Site O1" in _notes(doc.sole_block())
        assert doc.sole_block().find_value("_cell_formula_units_Z") == "4"


def test_a_joint_fits_file_states_it(truth, tmp_path):  # noqa: F811
    joint = rx.JointRefinement(_pair(), [_instrument(), _instrument()])
    res = joint.fit([truth, truth], plan=rx.RefinementPlan(stages=[ALL]), telemetry=False)
    rx.write_refinement_cif(res.for_pattern(1), joint.fitted_structures[1],
                            joint.fitted_instruments[1], tmp_path / "joint.cif")
    assert _site(gemmi.cif.read(str(tmp_path / "joint.cif")).sole_block())["m"] == "4"
    assert _read_back(tmp_path / "joint.cif", truth) < 2e-3
    # and the next fit does not say the site was expanded on its mirror
    again = joint.fit([truth, truth], plan=rx.RefinementPlan(stages=[ALL]), telemetry=False)
    codes = {d.code for d in again.diagnostics}
    assert KEPT in codes and SNAPPED not in codes


def _bonds(block) -> list[tuple[str, float]]:
    return sorted((f"{a} {b}", gemmi.cif.as_number(d)) for prefix in ("bond", "contact")
                  for a, b, d in block.find(f"_geom_{prefix}_", [
                      "atom_site_label_1", "atom_site_label_2", "distance"]))


def _angles(block) -> list[tuple[str, float]]:
    table = block.find(["_geom_angle_atom_site_label_1", "_geom_angle_atom_site_label_2",
                        "_geom_angle_atom_site_label_3", "_geom_angle"])
    return sorted((" ".join((b, *sorted((a, c)))), gemmi.cif.as_number(v))
                  for a, b, c, v in table)


def _same(got, want, tol: float) -> bool:
    return ([k for k, _ in got] == [k for k, _ in want]
            and [v for _, v in got] == pytest.approx([v for _, v in want], abs=tol))


def test_each_bond_to_the_atom_is_listed_once(landed, truth):  # noqa: F811
    """The table holds the pair's two images on the mirror as two atoms."""
    ref, res = landed
    one = rx.Refinement(rx.Structure(phases=[_toy(0.25)]), _instrument(), history=False)
    want = one.fit(truth, plan=SCALE, telemetry=False)
    got = refinement_cif_doc(res, ref.fitted_structure, ref.fitted_instrument).sole_block()
    ref_block = refinement_cif_doc(
        want, one.fitted_structure, one.fitted_instrument).sole_block()
    assert len(_bonds(got)) > 20 and len(_angles(got)) > 20
    assert _same(_bonds(got), _bonds(ref_block), 1e-3)
    assert _same(_angles(got), _angles(ref_block), 0.03)
    # an su of the pair's distance to the mirror is no su of the atom
    bonds = got.find("_geom_bond_", ["atom_site_label_1", "atom_site_label_2", "distance"])
    assert not any("(" in d for a, b, d in bonds if "O1" in (a, b))
    assert "to O1 has no su here" in " ".join(got.find_value("_geom_special_details").split())


def test_more_than_one_atom_there_is_written_and_said(truth):  # noqa: F811
    """A pair at one half refines to 0.5003 as often as to 0.4997, so an
    occupancy above 1 refuses no file."""
    crowded = rx.Refinement(rx.Structure(phases=[_toy(0.25, occ=1.2)]), _instrument(),
                            history=False).predict(truth.two_theta)
    ref = rx.Refinement(_pair(0.6), _instrument(), history=False)
    res = ref.fit(rx.PatternData(two_theta=truth.two_theta, intensity=crowded.tolist()), plan=rx.RefinementPlan(stages=[ALL]), telemetry=False)
    block = refinement_cif_doc(res, ref.fitted_structure, ref.fitted_instrument).sole_block()
    assert float(_site(block)["occ"]) == pytest.approx(1.2)
    assert "more than one atom there holds" in _notes(block)


def test_a_tensor_the_position_forbids_is_its_average(on_the_mirror, tmp_path):  # noqa: F811
    ref = rx.Refinement(_tensor_pair(), _instrument())
    res = ref.fit(on_the_mirror, plan=rx.RefinementPlan([LAND]), telemetry=False)
    ref.write_cif(tmp_path / "fit.cif")
    block = gemmi.cif.read(str(tmp_path / "fit.cif")).sole_block()
    u = {row[0]: list(row)[1:] for row in block.find(
        "_atom_site_aniso_", ["label", "U_11", "U_22", "U_33", "U_12", "U_13", "U_23"])}
    fitted = ref.structure.phases[0].atoms[O1].aniso.values()
    assert fitted[3] != 0.0
    written = [gemmi.cif.as_number(v) for v in u["O1"]]
    assert written[3] == written[5] == 0.0
    assert [written[i] for i in (0, 1, 2, 4)] == pytest.approx([fitted[i] for i in (0, 1, 2, 4)])
    assert "is one the position forbids to one atom" in _notes(block)
    # a new object takes it, which it refused as fitted
    assert _read_back(tmp_path / "fit.cif", on_the_mirror) < 2 * res.statistics.rwp + 0.01


def test_an_atom_of_a_rigid_body_is_stated_so_too(tmp_path):
    """The body's origin stays off the mirror and its O1 ends on it."""
    ref = rx.Refinement(_on_atom(), _instrument())
    data = _pattern(_on_atom(0.0, occ=1.0, body=False))
    res = ref.fit(data, plan=BODY_PLAN, telemetry=False)
    assert KEPT in {d.code for d in res.diagnostics}
    ref.write_cif(tmp_path / "fit.cif")
    block = gemmi.cif.read(str(tmp_path / "fit.cif")).sole_block()
    # the body places it, 5e-5 or less off the mirror
    assert (_site(block)["occ"], _site(block)["m"]) == ("1.0", "4")
    assert float(_site(block)["y"]) == pytest.approx(0.25, abs=5e-5)
    distances = [d for a, b, d in block.find("_geom_contact_", [
        "atom_site_label_1", "atom_site_label_2", "distance"]) if a == b == "O1"]
    assert all(gemmi.cif.as_number(d) > 0.1 for d in distances)
    assert _site(block, "X")["m"] == "8"
    assert _read_back(tmp_path / "fit.cif", data) < 2 * res.statistics.rwp + 1e-3
    for kind, suffix in (("topas", ".inp"), ("fullprof", ".pcr"), ("gsas2", ".cif")):
        path, notes, _ = _exported(ref, data, kind, tmp_path, suffix)
        assert KEPT in {d.code for d in notes}, kind


def test_a_site_stated_since_is_written_as_stated(landed):
    ref, res = landed
    stated = ref.fitted_structure.model_copy(deep=True)
    stated.phases[0].atoms[O1].occ.value = 1.0
    assert images_of_findings(stated, res.diagnostics) == {}
    block = refinement_cif_doc(res, stated, ref.fitted_instrument).sole_block()
    assert "Site O1" not in _notes(block) and float(_site(block)["occ"].split("(")[0]) == 1.0


def test_the_values_a_position_couples():
    """(x, x, z) on 4mm-type diagonal mirrors: x and y become their mean, whose
    esd needs their covariance, and z keeps its own."""
    atom = rx.Atom(
        label="O", species="O", x=P(value=0.20001, stderr=1e-4),
        y=P(value=0.2, stderr=1e-4), z=P(value=0.3, stderr=2e-4), occ=P(value=0.5, stderr=0.01),
        aniso=rx.AnisoU(**{n: P(value=v, stderr=1e-4) for n, v in (
            ("u11", 0.010), ("u22", 0.012), ("u33", 0.02),
            ("u12", 0.001), ("u13", 0.002), ("u23", 0.004))}))
    structure = rx.Structure(phases=[rx.Phase(
        name="t", space_group="P 4 m m", cell=rx.Cell(
            a=P(value=4.0), b=P(value=4.0), c=P(value=5.0), alpha=P(value=90.0),
            beta=P(value=90.0), gamma=P(value=90.0)), atoms=[atom])])
    stated, (site,) = as_one_atom(structure, {"phases.0.atoms.O": 8})
    one = stated.phases[0].atoms[0]
    assert one.x.value == one.y.value == pytest.approx(0.200005)
    assert (one.x.stderr, one.y.stderr, one.z.stderr) == (None, None, 2e-4)
    assert (one.occ.value, one.occ.stderr) == (1.0, 0.02)
    assert one.aniso.values() == pytest.approx([0.011, 0.011, 0.02, 0.001, 0.003, 0.003])
    assert set(site.unknown) == {f"phases.0.atoms.O.{n}"
                                 for n in ("x", "y", "u11", "u22", "u13", "u23")}
    assert site.fixed == ()
    assert structure.phases[0].atoms[0] is atom and atom.occ.value == 0.5


# ------------------------------------------------ what the next fit says of it

@pytest.mark.parametrize("verb", ["fit", "run_stage"])
def test_a_later_call_does_not_say_the_site_was_expanded(truth, verb):  # noqa: F811
    """It used 8 positions, and said "expanded there: multiplicity 4" beside
    ``SITE_MULTIPLICITY_KEPT``."""
    ref = rx.Refinement(_pair(), _instrument())
    ref.fit(truth, plan=rx.RefinementPlan(stages=[ALL]), telemetry=False)
    again = (ref.fit(truth, plan=rx.RefinementPlan(stages=[ALL]), telemetry=False)
             if verb == "fit" else ref.run_stage(truth, ALL, telemetry=False))
    for res in (again, replay(ref.history, again.node_id, truth)):
        codes = [d.code for d in res.diagnostics]
        assert KEPT in codes and SNAPPED not in codes
    # a new object does expand it there, and says so
    fresh = rx.Refinement(ref.fitted_structure, _instrument(), history=False)
    assert SNAPPED in {d.code for d in fresh.fit(
        truth, plan=rx.RefinementPlan(stages=[ALL]), telemetry=False).diagnostics}


def test_a_setting_is_told_by_the_composition_the_fit_has():
    """A bare two-origin symbol quotes each setting's composition."""
    from rietx.crystallography.structure_factor import phase_orbit_split
    from rietx.refine import _symmetry_silence_diagnostics

    def atom(label, species, xyz, occ=1.0):
        return rx.Atom(label=label, species=species, occ=P(value=occ),
                       **{n: P(value=v) for n, v in zip("xyz", xyz, strict=True)})

    def spinel(x, occ):
        return rx.Structure(phases=[rx.Phase(
            name="spinel", space_group="F d -3 m", cell=rx.Cell.cubic(8.1), atoms=[
                atom("A", "Mg", (0.0, 0.0, 0.0)), atom("B", "Al", (0.625,) * 3),
                atom("O", "O", (x, 0.375, 0.375), occ)])])

    said = {}
    for x, occ in ((0.375, 1.0), (0.37501, 1.0)):
        one = spinel(x, occ)
        said[x], = (d.message for d in _symmetry_silence_diagnostics(one)
                    if d.code == "SPACE_GROUP_SETTING_ASSUMED")
    pair = spinel(0.37501, 0.5)
    began = phase_orbit_split(spinel(0.38, 0.5).phases[0])
    ratio = len(began[2][0]) / len(phase_orbit_split(pair.phases[0])[2][0])
    assert ratio > 1
    pair.phases[0].atoms[2].occ.value = 1.0 / ratio
    found = _symmetry_silence_diagnostics(pair, split=[began])
    assert [d.code for d in found] == ["SPACE_GROUP_SETTING_ASSUMED"]
    assert found[0].message == said[0.37501]


# ------------------------------------------ the files for the other programs

def _exported(ref, data, kind, tmp_path, suffix):
    notes = []
    project = SimpleNamespace(refinement=ref, data=data,
                              doc=SimpleNamespace(two_theta_limits=None))
    companion = {"topas": ".xye", "gsas2": ".instprm", "gsas": ".prm"}.get(kind)
    with collecting() as losses:
        _write_foreign(kind, project, tmp_path / f"x{suffix}",
                       None if companion is None else tmp_path / f"x{companion}", notes)
    return tmp_path / f"x{suffix}", notes, losses


@pytest.mark.parametrize("kind, suffix", [
    ("topas", ".inp"), ("fullprof", ".pcr"), ("gsas2", ".cif"), ("gsas", ".EXP")])
def test_the_gui_export_states_one_atom(landed, truth, tmp_path, kind, suffix):  # noqa: F811
    ref, _ = landed
    if kind == "gsas":      # its instrument file is for X-rays alone
        ref = ref.branch(ref.result_.node_id)
        ref._fit_pattern = truth
        ref.instrument = rx.Instrument.debye_scherrer(wavelength=1.5)
    path, notes, losses = _exported(ref, truth, kind, tmp_path, suffix)
    back = (rx.Structure.from_cif(path) if kind == "gsas2"
            else rx.read_project_model(path).to_structure())
    o1 = next(a for a in back.phases[0].atoms if a.label == "O1")
    assert o1.occ.value == pytest.approx(1.0, abs=1e-4)
    assert o1.y.value == 0.25
    kept = [d for d in notes if d.code == KEPT]
    assert [d.where for d in kept] == [[PATH]] and "states one atom there" in kept[0].message
    assert [loss.instead for loss in losses if loss.where == (PATH,)] == [
        f"as one atom at occupancy {2 * ref.structure.phases[0].atoms[O1].occ.value:.6g}"]


@pytest.mark.parametrize("source", ["vars.f", f"{PATH}.occ"])
def test_a_tied_occupancy_keeps_its_equation(landed, truth, tmp_path, source):  # noqa: F811
    """O2 fills what O1 leaves, through a variable or straight from O1."""
    ref, _ = landed
    ref = ref.branch(ref.result_.node_id)
    if source == "vars.f":
        # at the fitted value: another one would state the site afresh
        ref.add_variable("f", ref.structure.phases[0].atoms[O1].occ.value, vary=True)
        ref.tie(f"{PATH}.occ", source)
    ref.tie("phases.0.atoms.O2.occ", source, scale=-1.0, offset=1.5)
    before = {r.path: r for r in ref.parameters()}
    structure, sites = as_one_atom(ref.structure, {PATH: 8})
    rows = {r.path: r for r in rows_as_one_atom(before.values(), structure, sites)}
    assert set(rows) == set(before)
    for path in (f"{PATH}.occ", "phases.0.atoms.O2.occ", *(f"{PATH}.{n}" for n in "xyz")):
        row = rows[path]
        if row.tie is not None:
            value = row.tie.const + sum(c * rows[p].value for p, c in row.tie.terms)
            assert value == pytest.approx(row.value, abs=1e-12), path
    occ = before[f"{PATH}.occ"].value
    assert rows[f"{PATH}.occ"].value == 2 * occ
    assert rows["phases.0.atoms.O2.occ"].value == before["phases.0.atoms.O2.occ"].value
    path, _, _ = _exported(ref, truth, "topas", tmp_path, ".inp")
    back = rx.read_project_model(path).to_structure().phases[0].atoms
    if source == "vars.f":
        assert "occ O = 2.0*vars_f;" in " ".join(path.read_text(encoding="utf-8").split())
    assert [a.occ.value for a in back[2:]] == pytest.approx([2 * occ, 1.5 - occ])
