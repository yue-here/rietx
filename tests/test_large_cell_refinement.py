"""Real large cells through a refinement (WP-2317).

No other refinement test carries a cell over ~1 000 Å³ with tens of sites in
the asymmetric unit, and a large cell is slow in rietx for reasons a small one
never reaches (WP-2314 to WP-2316). These tests put two published structures
from the Crystallography Open Database through the fit paths a user takes:

- COD 2107344, Nb₁₈W₁₆O₉₃ (Stephenson 1968), Pbam, 12.195 × 36.740 × 3.951 Å,
  V = 1 770 Å³, 43 sites, eight of them Nb/W pairs sharing a position. The
  large orthorhombic case.
- COD 2107337, H-Nb₂O₅ (Kato 1976), P2/m, 21.153 × 3.823 × 19.356 Å,
  β = 119.8°, V = 1 358 Å³, 51 sites, the monoclinic case.

Both files carry Uiso = 0 for every site, so the Biso values here are
declared (`BISO_METAL`, `BISO_O`), and dispersion is declined on the
instrument. Each pattern is **simulated** from the published model and
Poisson-sampled at a fixed seed. These tests therefore **verify**: they ask
whether a fit recovers the model that made its data. They validate nothing
about either compound (DESIGN-RULES Rule 2).

Every start has the cell 500 ppm high. A Rietveld start also has every free
coordinate displaced by a seeded draw and the scale halved, on the truth's
instrument, so a converged fit can reach the truth exactly. A Pawley start
has generic widths instead, which ``mccusker_default`` frees. Each recovered
value is judged against its own esd. A Rietveld test ties each co-sited Nb/W
pair (its site-symmetry steps and its Biso), as a refiner would
(`tie_co_sited`).

The ranges are cut to keep each fit to a few seconds; the bench's
`bigcell-*` cases carry the full ranges and the timing.
"""

from __future__ import annotations

import importlib
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.cif import structure_from_cif
from rietx.model.forward import compile_model
from rietx.params.vector import ParameterTable
from rietx.schemas.plan import INTERMEDIATE_FTOL
from rietx.strategy.staged import RefinementPlan, Stage

DATA = Path(__file__).parent / "data"
OUT = Path(__file__).parent / "output"
NB18W16O93 = DATA / "cod_2107344.cif"
H_NB2O5 = DATA / "cod_2107337.cif"

#: Å², declared because both COD files carry Uiso = 0 for every site
BISO_METAL, BISO_O = 0.5, 1.0
#: the number of sites in each file's asymmetric unit, pinned so a reader
#: change that drops or merges a site is seen here first
N_SITES = {NB18W16O93: 43, H_NB2O5: 51}


def large_cell_phase(cif: Path, *, scale: float, drift: float = 0.0) -> rx.Phase:
    """The published model with declared Biso, the cell scaled by ``1 + drift``.

    Each site's Biso is ``BISO_O`` for oxygen and ``BISO_METAL`` otherwise,
    bounded to [0, 25] Å². Widths are a Lorentzian size term alone.
    """
    phase = structure_from_cif(cif).phases[0]
    for name in ("a", "b", "c"):
        par = getattr(phase.cell, name)
        par.value *= 1.0 + drift
        par.min = 1.0
    for atom in phase.atoms:
        biso = BISO_O if atom.species.startswith("O") else BISO_METAL
        atom.biso = rx.Parameter(value=biso, min=0.0, max=25.0)
    phase.scale = rx.Parameter(value=scale, min=0.0)
    phase.lor_size = rx.Parameter(value=0.03, min=0.0)
    phase.lor_strain = rx.Parameter(value=0.0, min=0.0)
    return phase


#: Å: two atoms closer than this share a site. The nearest distinct pair in the
#: cells here is 1.6 Å apart (`test_a_cod_large_cell_reads_whole`), and a mixed
#: site's two species differ by under 1e-3 Å.
CO_SITED_TOL = 0.01


def co_sited(phase: rx.Phase, tol: float = CO_SITED_TOL) -> list[tuple[int, int]]:
    """(later, first) atom-index pairs closer than ``tol`` Å, periodic images included.

    Decided by distance and not by rounding the coordinates: a rounded key
    puts two atoms 1e-12 apart in different bins when a coordinate sits on a
    bin edge (Nb8 and W8 at x = 0.42515 do, at 1e-4), so one ulp of drift in
    a start value changed the tie count. The fractional difference is wrapped
    into [-0.5, 0.5) before it is converted to Å, which finds any pair closer
    than the shortest cell translation.
    """
    import gemmi

    c = phase.cell
    orth = np.array(gemmi.UnitCell(c.a.value, c.b.value, c.c.value, c.alpha.value,
                                   c.beta.value, c.gamma.value).orth.mat.tolist())
    xyz = np.array([[a.x.value, a.y.value, a.z.value] for a in phase.atoms])
    first: list[int] = []
    pairs = []
    for j in range(len(xyz)):
        for i in first:
            d = xyz[j] - xyz[i]
            if np.linalg.norm((d - np.round(d)) @ orth.T) < tol:
                pairs.append((j, i))
                break
        else:
            first.append(j)
    return pairs


def tie_co_sited(ref: rx.Refinement, phase_index: int = 0) -> int:
    """Tie every atom sharing a position with an earlier one to that one.

    Each site-symmetry step (``…dof.k``) and the Biso follow the first atom
    at the position. Two species on one site otherwise carry two sets of
    coordinate columns whose derivatives differ only by the ratio of their
    form factors, a near-flat direction no refiner leaves free. Returns the
    number of ties made.
    """
    phase = ref.structure.phases[phase_index]
    paths = {row.path for row in ref.parameters()}
    made = 0
    for j, i in co_sited(phase):
        src = f"phases.{phase_index}.atoms.{i}."
        for path in sorted(p for p in paths if p.startswith(src + "dof.")):
            suffix = path[len(src):]
            ref.tie(f"phases.{phase_index}.atoms.{j}.{suffix}", path)
            made += 1
        ref.tie(f"phases.{phase_index}.atoms.{j}.biso", src + "biso")
        made += 1
    return made


def large_cell_instrument() -> rx.Instrument:
    """Cu Kα doublet, graphite monochromator, FCJ on, four Chebyshev terms."""
    from rietx.schemas.instrument import BackgroundChebyshev

    ins = rx.Instrument.bragg_brentano(radiation="CuKa", goniometer_radius_mm=250.0,
                                       monochromator_two_theta=26.6)
    ins.background = BackgroundChebyshev.with_terms(4)
    ins.background.coefficients[0].value = 900.0
    ins.source.dispersion = None    # declared: a test pinning numbers says which
    ins.geometry.axial_sl.value = 0.03
    ins.geometry.axial_hl.value = 0.03
    ins.profile.w.value = 0.006
    ins.profile.x.value = 0.02
    return ins


def simulate(phase: rx.Phase, two_theta: np.ndarray, seed: int = 1) -> rx.PatternData:
    """The model's pattern, Poisson-sampled at ``seed``."""
    structure = rx.Structure(phases=[phase])
    ins = large_cell_instrument()
    blank = rx.PatternData(two_theta=two_theta.tolist(),
                           intensity=np.ones_like(two_theta).tolist())
    model = compile_model(structure, ins, blank)
    table = ParameterTable(structure, ins)
    y = np.asarray(model.evaluate(table.decode(table.x0())))
    counts = np.random.default_rng(seed).poisson(np.clip(y, 1.0, None))
    return rx.PatternData(two_theta=two_theta.tolist(),
                          intensity=counts.astype(float).tolist())


def _displace(ref: rx.Refinement, step: float, seed: int) -> list[str]:
    """Move every free site-symmetry step of an untied atom by N(0, ``step``)."""
    rows = [r for r in ref.parameters() if ".dof." in r.path and r.refinable
            and r.tie is None]
    shifts = np.random.default_rng(seed).normal(0.0, step, len(rows))
    ref.set_values({r.path: r.value + s for r, s in zip(rows, shifts)})
    return [r.path for r in rows]


def _coordinates(structure: rx.Structure) -> np.ndarray:
    return np.array([[a.x.value, a.y.value, a.z.value]
                     for a in structure.phases[0].atoms])


def _draw(result, stem: str) -> None:
    from rietx.viz.plots import plot_result

    OUT.mkdir(exist_ok=True)
    plot_result(result, path=str(OUT / f"{stem}.png"))


def _z(result, path: str, truth: float) -> float:
    row = next(r for r in result.parameters if r.path == path)
    assert row.stderr, f"{path} carries no esd"
    return (row.value - truth) / row.stderr


#: the cell content each file's formula and Z give
CONTENT = {NB18W16O93: {"Nb": 18.0, "W": 16.0, "O": 93.0},
           H_NB2O5: {"Nb": 28.0, "O": 70.0}}


def _images(phase: rx.Phase) -> list[tuple[np.ndarray, str, float]]:
    """Every distinct image in the cell: (fractional xyz, element, occupancy)."""
    import gemmi

    ops = list(gemmi.SpaceGroup(phase.space_group).operations())
    out = []
    for atom in phase.atoms:
        element = atom.species.rstrip("+-0123456789")
        seen: list[np.ndarray] = []
        for op in ops:
            f = np.mod(np.array(op.apply_to_xyz([atom.x.value, atom.y.value,
                                                 atom.z.value])), 1.0)
            if not any(np.all(np.abs((f - g + 0.5) % 1.0 - 0.5) < 1e-4) for g in seen):
                seen.append(f)
        out += [(f, element, atom.occ.value) for f in seen]
    return out


@pytest.mark.parametrize("cif", [NB18W16O93, H_NB2O5], ids=["Nb18W16O93", "H-Nb2O5"])
def test_a_cod_large_cell_reads_whole(cif):
    """Each file reads to its published site count and cell content, and no
    two images sit closer than 1.6 Å except a mixed site's two species at
    one position.

    A COD entry can be wrong (an atom swap was once found in another one), so
    the composition and the shortest approach are checked on the file as
    vendored. The table must also build, which is where a site disagreeing
    with its symmetry would raise.
    """
    import gemmi

    phase = large_cell_phase(cif, scale=1.0)
    assert len(phase.atoms) == N_SITES[cif]
    images = _images(phase)
    content: dict[str, float] = {}
    for _, element, occ in images:
        content[element] = content.get(element, 0.0) + occ
    assert content == pytest.approx(CONTENT[cif], abs=1e-6)

    cell = phase.cell
    uc = gemmi.UnitCell(cell.a.value, cell.b.value, cell.c.value,
                        cell.alpha.value, cell.beta.value, cell.gamma.value)
    assert uc.volume > 1000.0
    orth = np.array(uc.orth.mat.tolist())
    frac = np.array([f for f, _, _ in images])
    d = frac[:, None, :] - frac[None, :, :]
    d -= np.round(d)
    shortest = np.inf
    # every neighbouring cell: in an oblique cell the nearest image need not
    # be the one rounding the fractional difference gives
    for shift in np.ndindex(3, 3, 3):
        r = np.linalg.norm((d + np.array(shift) - 1) @ orth.T, axis=-1)
        shortest = min(shortest, r[r > 1e-3].min())
    assert shortest > 1.6, shortest
    ParameterTable(rx.Structure(phases=[phase]), large_cell_instrument())


@pytest.mark.parametrize("cif, n_pairs", [(NB18W16O93, 8), (H_NB2O5, 0)],
                         ids=["Nb18W16O93", "H-Nb2O5"])
@pytest.mark.parametrize("seed", [0, 1, 2, 3])
def test_co_siting_is_blind_to_a_one_part_in_1e12_drift(cif, n_pairs, seed):
    """The co-sited pairs do not change when every coordinate is multiplied by
    1 + 1e-12·u, u uniform in [-1, 1].

    The grouping once rounded coordinates to 1e-4, and Nb8 and W8 of
    COD 2107344 sit at x = 0.42515, on a rounding edge: a drift of 1e-12 put
    them in different bins and the structural fit had 120 free parameters
    instead of 117. A distance test has no edge, and the count is the same
    for every tolerance from 1e-3 to 1.5 Å (measured), so it is a property of
    the structure.
    """
    reference = co_sited(large_cell_phase(cif, scale=1.0))
    assert len(reference) == n_pairs
    phase = large_cell_phase(cif, scale=1.0)
    u = np.random.default_rng(seed).uniform(-1.0, 1.0, (len(phase.atoms), 3))
    for atom, row in zip(phase.atoms, u):
        for name, r in zip("xyz", row):
            par = getattr(atom, name)
            par.value *= 1.0 + 1e-12 * r
    assert co_sited(phase) == reference


def test_co_siting_finds_a_pair_across_the_cell_edge():
    """x = 0.99999 and x = 0.00001 are 2.4e-4 Å apart through the cell face."""
    phase = large_cell_phase(NB18W16O93, scale=1.0)
    a, b = phase.atoms[0], phase.atoms[1]
    a.x.value, a.y.value, a.z.value = 0.99999, 0.25, 0.5
    b.x.value, b.y.value, b.z.value = 0.00001, 0.25, 0.5
    assert (1, 0) in co_sited(phase)


def _structural_plan() -> RefinementPlan:
    b = ["phases.*.scale", "instrument.background.*"]
    cell = ["phases.*.cell.*"]
    coords = ["phases.*.atoms.*.dof.*"]
    return RefinementPlan(stages=[
        Stage("scale_bkg", b),
        Stage("cell", b + cell),
        Stage("coordinates", b + cell + coords),
        Stage("biso", b + cell + coords + ["phases.*.atoms.*.biso"]),
    ])


def _rms_angstrom(phase: rx.Phase, delta: np.ndarray) -> float:
    """Root-mean-square length of per-atom fractional displacements, in Å."""
    import gemmi

    c = phase.cell
    uc = gemmi.UnitCell(c.a.value, c.b.value, c.c.value,
                        c.alpha.value, c.beta.value, c.gamma.value)
    cart = delta @ np.array(uc.orth.mat.tolist()).T
    return float(np.sqrt(np.mean(np.sum(cart ** 2, axis=1))))


# Counts are kept to a lab pattern's (strongest peak ~10⁵): at ten times more,
# the fit from the truth itself lands at a GoF of 1.3, because the simulator
# and the fit cut each peak's window at different places and that tail is then
# above the noise. Measured 2026-11-27 on both cells.
@pytest.mark.parametrize("cif, scale, two_theta_max", [
    pytest.param(NB18W16O93, 1e-4, 80.0, id="Nb18W16O93"),
    pytest.param(H_NB2O5, 3e-4, 70.0, id="H-Nb2O5", marks=pytest.mark.slow)])
def test_a_large_cell_rietveld_fit_recovers_its_coordinates(cif, scale, two_theta_max):
    """From coordinates displaced by a seeded draw, the structural fit lands
    at the noise floor with every refined coordinate within 6 esds of the
    published one, and its RMS position error is under half the start's.

    Measured 2026-11-27 (darwin/arm64, ``[dev]``), the start's RMS error
    against the fit's: Nb₁₈W₁₆O₉₃ 0.149 → 0.035 Å, largest |Δ|/esd 4.3, GoF
    1.04, 3.6-4.3 s; H-Nb₂O₅ 0.119 → 0.037 Å, 4.0, 1.03, 5.7-6.0 s. From the truth
    itself each fit lands at the same answer, so the residual error is the
    noise's, not a local minimum's. H-Nb₂O₅ is ``slow`` for its wall.
    """
    tt = np.arange(5.0, two_theta_max, 0.02)
    truth = large_cell_phase(cif, scale=scale)
    data = simulate(truth, tt)
    ref = rx.Refinement(rx.Structure(phases=[large_cell_phase(cif, scale=scale / 2,
                                                              drift=5e-4)]),
                        large_cell_instrument(), history=False)
    tie_co_sited(ref)
    displaced = _displace(ref, step=0.005, seed=7)
    start_xyz = _coordinates(ref.structure)
    result = ref.fit(data, plan=_structural_plan(), telemetry=False)
    _draw(result, f"large_cell_rietveld_{cif.stem}")

    assert result.statistics.gof < 1.1, result.statistics.gof
    true_xyz = _coordinates(rx.Structure(phases=[truth]))
    fit_xyz = _coordinates(ref.structure)
    z_fit = []
    for row in result.parameters:
        parts = row.path.split(".")
        if len(parts) == 5 and parts[2] == "atoms" and parts[4] in "xyz" and row.stderr:
            j, k = int(parts[3]), "xyz".index(parts[4])
            assert fit_xyz[j, k] == pytest.approx(row.value)
            z_fit.append((row.value - true_xyz[j, k]) / row.stderr)
    assert len(z_fit) >= len(displaced), (len(z_fit), len(displaced))
    assert np.max(np.abs(z_fit)) < 6.0, np.max(np.abs(z_fit))
    rms_start = _rms_angstrom(truth, start_xyz - true_xyz)
    rms_fit = _rms_angstrom(truth, fit_xyz - true_xyz)
    assert rms_fit < rms_start / 2, (rms_start, rms_fit)


@pytest.mark.parametrize("cif, scale, two_theta_max", [
    (NB18W16O93, 1e-4, 70.0), (H_NB2O5, 3e-4, 60.0)], ids=["Nb18W16O93", "H-Nb2O5"])
def test_a_large_cell_pawley_fit_recovers_its_cell(cif, scale, two_theta_max):
    """Pawley under ``mccusker_default`` from a cell 500 ppm high and generic
    widths: every free cell parameter lands within 4 esds of the published
    one (β included on the monoclinic cell), at a goodness of fit near 1.

    Measured 2026-11-27 (darwin/arm64, ``[dev]``): Nb₁₈W₁₆O₉₃ GoF 1.07,
    largest |Δ|/esd 0.6 (b, c), 1.6 s; H-Nb₂O₅ GoF 1.07, 1.7 (c), 2.6 s.
    """
    tt = np.arange(5.0, two_theta_max, 0.02)
    truth = large_cell_phase(cif, scale=scale)
    data = simulate(truth, tt)
    ins = large_cell_instrument()
    ins.profile.w.value = 0.010
    ins.profile.x.value = 0.01
    ref = rx.Refinement(rx.Structure(phases=[large_cell_phase(cif, scale=scale,
                                                              drift=5e-4)]),
                        ins, history=False)
    result = ref.fit(data, mode="pawley", plan=RefinementPlan.mccusker_default(),
                     telemetry=False)
    _draw(result, f"large_cell_pawley_{cif.stem}")

    assert result.statistics.gof < 1.2, result.statistics.gof
    checked = 0
    for name in ("a", "b", "c", "beta"):
        path = f"phases.0.cell.{name}"
        if any(r.path == path for r in result.parameters):
            z = _z(result, path, getattr(truth.cell, name).value)
            assert abs(z) < 4.0, (path, z)
            checked += 1
    assert checked == (4 if cif == H_NB2O5 else 3)


def _stephens_phase(*, drift: float, boost: float) -> rx.Phase:
    """Nb₁₈W₁₆O₉₃ with a Stephens block on the 1500 ppm isotropic ray, its
    k⁴ term (the long b axis) scaled by ``boost``."""
    from rietx.crystallography.stephens import S_NAMES, isotropic_coefficients
    from rietx.schemas.structure import StephensStrain

    phase = large_cell_phase(NB18W16O93, scale=1e-4, drift=drift)
    coef = isotropic_coefficients(phase.cell.lengths_angles(), 1500.0)
    coef[S_NAMES.index("s040")] *= boost
    phase.microstrain = StephensStrain.from_values(coef)
    return phase


def test_a_pawley_stage_that_reshapes_its_peaks_is_solved_on_their_grouping(monkeypatch):
    """The Pawley overlap groups are built where a stage compiles, so a
    Stephens stage that widens one direction 5× ends under groups for peaks
    it no longer draws.  The stage is then solved once more on groups built
    at its answer (WP-2317, ``StageResult.pawley_regrouped``).

    The public stand-in for the user's 41° fit, whose Stephens stage stopped
    there at 1.09× the Rwp a regrouped solve reached.  Here the stage starts
    on the isotropic ray against a truth with k⁴ scaled 25×, and the same
    fit with the regroup switched off is the control.  Measured 2026-11-30
    (darwin/arm64, ``[dev]``): 23 columns regroup, GoF 1.036 against the
    control's 1.052, about 1.5 s a fit.  The regroup takes two solves, the
    first at the plan's intermediate tolerance (``pawley_regroup_ftol``).
    """
    data = simulate(_stephens_phase(drift=0.0, boost=25.0), np.arange(5.0, 41.0, 0.02))

    def fit():
        ins = large_cell_instrument()
        ins.profile.w.value = 0.010
        ins.profile.x.value = 0.01
        ref = rx.Refinement(rx.Structure(phases=[_stephens_phase(drift=5e-4, boost=1.0)]),
                            ins, history=False)
        return ref.fit(data, mode="pawley", telemetry=False, plan=RefinementPlan(stages=[
            Stage("bkg", ["instrument.background.*"]),
            Stage("zero", ["instrument.zero_shift"]),
            Stage("cell", ["phases.*.cell.*"]),
            Stage("sample_profile", ["instrument.profile.w", "instrument.profile.x",
                                     "phases.*.lor_size", "phases.*.microstrain.dof.*"])]))

    regrouped = fit()
    _draw(regrouped, "large_cell_pawley_stephens_regrouped")
    monkeypatch.setattr(importlib.import_module("rietx.refine"), "_pawley_relayout",
                        lambda *a: 0)
    frozen = fit()

    # only the stage whose answer is final asks: the next compile regroups the rest
    assert [s.pawley_regrouped for s in regrouped.stages[:-1]] == [None] * 3
    assert regrouped.stages[-1].pawley_regrouped > 0
    assert regrouped.stages[-1].pawley_regroup_ftol == INTERMEDIATE_FTOL
    assert frozen.stages[-1].pawley_regrouped is None
    assert frozen.stages[-1].pawley_regroup_ftol is None
    assert regrouped.statistics.gof < frozen.statistics.gof, (
        regrouped.statistics.gof, frozen.statistics.gof)


def test_only_a_final_stage_without_its_own_ftol_regroups_in_two_solves():
    """The regroup's first solve runs at the plan's intermediate tolerance
    where the stage's answer is final, and nowhere else (WP-2317)."""
    bkg, cell = Stage("bkg", ["instrument.background.*"]), Stage("cell", ["phases.*.cell.*"])
    assert RefinementPlan(stages=[bkg, cell]).stage_regroup_ftols() == [None, INTERMEDIATE_FTOL]
    # the closing stage is an endpoint too
    closed = RefinementPlan(stages=[bkg, cell], closing_window_tol=1e-3)
    assert closed.stage_regroup_ftols() == [None, INTERMEDIATE_FTOL, INTERMEDIATE_FTOL]
    # a stage's own ftol is its only stop, and a plan without a schedule has none
    own = RefinementPlan(stages=[bkg, Stage("cell", cell.turn_on, ftol=1e-12)])
    assert own.stage_regroup_ftols() == [None, None]
    assert RefinementPlan(stages=[bkg, cell],
                          intermediate_ftol=None).stage_regroup_ftols() == [None, None]
    assert len(closed.stage_regroup_ftols()) == len(closed.stage_ftols())


@pytest.mark.parametrize("shape", ["tchz_pv", "voigt"])
def test_the_drawn_grouping_is_the_compiles_where_it_compiled(shape):
    """``pawley_layout_at`` reads the groups off the peaks the model draws,
    and the compile off its own width estimate.  At the compile's values the
    two agree, so a regroup count measures what the stage moved and never
    the gap between the two readings.  Measured 2026-11-30: 25 groups and 3
    off-data columns, identical, under both shapes."""
    from rietx.model.forward import pawley_layout_at

    structure = rx.Structure(phases=[_stephens_phase(drift=0.0, boost=25.0)])
    ins = large_cell_instrument()
    ins.profile.shape = shape
    data = simulate(_stephens_phase(drift=0.0, boost=25.0), np.arange(5.0, 41.0, 0.02))
    model = compile_model(structure, ins, data, mode="pawley")
    table = ParameterTable(structure, ins)
    groups, off_data = pawley_layout_at(model, table.decode(table.x0()))
    assert len(model.pawley.groups) > 10
    assert groups == model.pawley.groups
    assert off_data == model.pawley.off_data
