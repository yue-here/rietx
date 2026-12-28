"""An emission line with an f′ + i·f″ of its own has an |F|² of its own (WP-2416).

Cu Kβ lies above the Ni, Co and Fe K edges that Cu Kα lies below or beside, so
f′ and f″ there are not Kα's.  Sharing one |F|² across such a pair biased a
phase scale by up to 14 esd, and rietx refused the source.  Lines close in f′
still share, which is what keeps a Kα doublet's fit at one structure factor.
"""

from __future__ import annotations

import gemmi
import numpy as np
import pytest

import rietx as rx
from rietx.background.diagnostics import _KBETA
from rietx.crystallography.dispersion import (
    LINE_SHARE_TOL,
    dispersion,
    resolve,
    resolve_lines,
)
from rietx.crystallography.scattering import f0
from rietx.model.forward import compile_model
from rietx.optimize.least_squares import _make_jacobian, _make_residual
from rietx.params.vector import ParameterTable
from rietx.schemas.instrument import _KA_DOUBLETS, EmissionLine

KA1, KA2 = _KA_DOUBLETS["CuKa"]
KB = _KBETA["CuKa"]
P = rx.Parameter


def _atom(label, species, x, y, z, biso, **kw):
    return rx.Atom(label=label, species=species, x=P(value=x), y=P(value=y),
                   z=P(value=z), occ=P(value=1.0, min=0.0), biso=P(value=biso), **kw)


def nio(**kw):
    return rx.Phase(name="NiO", space_group="F m -3 m", cell=rx.Cell.cubic(4.1771),
                    scale=P(value=1e-3, min=0.0),
                    atoms=[_atom("Ni", "Ni2+", 0, 0, 0, 0.35),
                           _atom("O", "O2-", 0.5, 0.5, 0.5, 0.5)], **kw)


def hematite(**kw):
    return rx.Phase(
        name="Fe2O3", space_group="R -3 c", scale=P(value=2e-4, min=0.0),
        cell=rx.Cell(a=P(value=5.0356), b=P(value=5.0356), c=P(value=13.7489),
                     alpha=P(value=90.0), beta=P(value=90.0), gamma=P(value=120.0)),
        atoms=[_atom("Fe", "Fe", 0, 0, 0.3553, 0.4),
               _atom("O", "O", 0.3059, 0, 0.25, 0.5)], **kw)


def zincite(**kw):
    """Polar, so B is not A's multiple and the f″ half is tested too."""
    return rx.Phase(
        name="ZnO", space_group="P 63 m c", scale=P(value=5e-4, min=0.0),
        cell=rx.Cell(a=P(value=3.2499), b=P(value=3.2499), c=P(value=5.2066),
                     alpha=P(value=90.0), beta=P(value=90.0), gamma=P(value=120.0)),
        atoms=[_atom("Zn", "Zn", 1 / 3, 2 / 3, 0.0, 0.6),
               _atom("O", "O", 1 / 3, 2 / 3, 0.382, 0.6)], **kw)


def instrument(*, kbeta: float | None = 0.2) -> rx.Instrument:
    ins = rx.Instrument.bragg_brentano(radiation="CuKa")
    ins.profile.w.value = 0.008
    ins.profile.x.value = 0.01
    if kbeta is not None:
        ins.source.lines.append(EmissionLine(wavelength=KB, weight=P(value=kbeta, min=0.0)))
    return ins


def pattern(y=None, lo=15.0, hi=110.0, step=0.04) -> rx.PatternData:
    tt = np.arange(lo, hi, step)
    y = np.full(len(tt), 100.0) if y is None else y
    return rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist(),
                          sigma=np.sqrt(np.maximum(y, 1.0)).tolist())


def compiled(phases, ins, free=(), **kw):
    st = rx.Structure(phases=phases)
    table = ParameterTable(st, ins)
    table.set_vary(["*"], False)
    if free:
        table.set_vary(list(free), True)
    return compile_model(st, ins, pattern(), **kw), table


# ----------------------------------------------------------------- the rule ---
def test_a_near_line_shares_and_a_far_one_is_its_own():
    ka1, ka2, kb = resolve_lines(["Ni2+", "O2-"], (KA1, KA2, KB))
    assert ka2 is ka1                                 # the same object: shared
    assert ka1 == resolve(["Ni2+", "O2-"], KA1)
    # the line's own pair for every species, not only for the one that moved
    assert kb == resolve(["Ni2+", "O2-"], KB)
    assert kb["O2-"] != ka1["O2-"]


def test_an_override_is_one_pair_on_every_line():
    """It never splits a line by itself, and enters the |F|² of one that
    another element split."""
    pair = (-2.5, 0.6)
    lines = resolve_lines(["Ni"], (KA1, KB), {"Ni": pair})
    assert lines[1] is lines[0]
    lines = resolve_lines(["Ni", "Co"], (KA1, KB), {"Ni": pair})
    assert lines[1] is not lines[0]
    assert lines[1]["Ni"] == lines[0]["Ni"] == complex(*pair)
    assert lines[1]["Co"] == complex(*dispersion("Co", KB))


def test_which_doublets_have_two_structure_factors():
    """Z = 3-98 on the six anodes.  Every Cu Kα doublet but Ho's shares."""
    split, refused = {}, {}
    for anode, lines in _KA_DOUBLETS.items():
        split[anode], refused[anode] = [], []
        for z in range(3, 99):
            el = gemmi.Element(z).name
            try:
                first, second = resolve_lines([el], lines)
            except ValueError as exc:
                assert "contains an absorption edge" in str(exc)
                refused[anode].append(el)
                continue
            if second is not first:
                split[anode].append(el)
    assert split == {"CrKa": ["V", "Cs", "La"], "FeKa": ["Pr", "Pm"],
                     "CoKa": ["Eu"], "CuKa": ["Ho"],
                     "MoKa": ["Y", "Rn", "U", "Np"], "AgKa": ["U"]}
    assert refused == {"CrKa": [], "FeKa": [], "CoKa": [], "CuKa": ["Eu"],
                       "MoKa": ["At"], "AgKa": ["Ru", "Pu"]}


def _shared_bias(element, lines, weights):
    """(scale error, Biso error in Å²) of drawing every line with line 0's |f|².

    One element, so |F|² ∝ f².  The lines' weighted mean f² is fitted by
    k·f₁²·exp(−2ΔB·s²), weighted by intensity times the reflection density.
    """
    s = np.linspace(0.08, 0.95 / lines[0], 80)
    f2 = []
    for lam in lines:
        fp, fpp = dispersion(element, lam)
        f2.append((f0(element, s) + fp) ** 2 + fpp ** 2)
    true = np.average(f2, axis=0, weights=weights)
    w = np.sqrt(f2[0] * s ** 2 * np.exp(-s ** 2) / (s * lines[0]) ** 2)
    a = np.column_stack([np.ones_like(s), -2.0 * s ** 2])
    k, db = np.linalg.lstsq(a * w[:, None], w * np.log(true / f2[0]), rcond=None)[0]
    return float(np.expm1(k)), float(db)


def test_what_sharing_costs_stays_under_its_bar():
    """``LINE_SHARE_TOL``'s bar: over Z = 3-98, the six Kα doublets, and a Kβ
    line at 14 % of its doublet's area, a line that shares line 0's |F|² moves
    a scale by at most 0.4 % and a Biso by at most 0.012 Å².  A scale within
    0.4 % holds a weight fraction within 0.1 wt %, since dW = W(1-W)·ds/s."""
    worst = {"Ka2": [0.0, 0.0], "Kb": [0.0, 0.0]}
    beyond = 0.0
    for anode, (a, b) in _KA_DOUBLETS.items():
        for tag, lines, weights in (("Ka2", (a, b), (1.0, 0.5)),
                                    ("Kb", (a, _KBETA[anode]), (1.5, 0.21))):
            for z in range(3, 99):
                el = gemmi.Element(z).name
                try:
                    first, second = resolve_lines([el], lines)
                except ValueError:
                    continue
                scale, biso = (abs(v) for v in _shared_bias(el, lines, weights))
                if second is first:
                    worst[tag] = [max(worst[tag][0], scale), max(worst[tag][1], biso)]
                else:
                    beyond = max(beyond, scale)
    assert worst["Ka2"][0] < 0.004 and worst["Ka2"][1] < 0.012
    assert worst["Kb"][0] < 0.002 and worst["Kb"][1] < 0.003
    # the bar is met because of the cut-off, not because nothing ever costs more
    assert worst["Ka2"][0] > 0.003 and beyond > 0.02
    assert LINE_SHARE_TOL == 0.005


#: host → (space group, cell edge, sites), ``M`` the element whose f′ moves
HOSTS = {
    "MO": ("F m -3 m", 4.6, [("M", 0, 0, 0, 0.4), ("O", 0.5, 0.5, 0.5, 0.6)]),
    "MO2": ("F m -3 m", 5.3, [("M", 0, 0, 0, 0.4), ("O", 0.25, 0.25, 0.25, 0.6)]),
    **{f"{a}MO3": ("P m -3 m", edge, [(a, 0, 0, 0, 0.5), ("M", 0.5, 0.5, 0.5, 0.4),
                                      ("O", 0.5, 0.5, 0, 0.6)])
       for a, edge in (("Sr", 4.0), ("Ba", 4.1), ("Pb", 4.1))},
    "MTiO3": ("P m -3 m", 3.95, [("M", 0, 0, 0, 0.5), ("Ti", 0.5, 0.5, 0.5, 0.4),
                                 ("O", 0.5, 0.5, 0, 0.6)]),
}
FREE = ("phases.*.scale", "phases.*.cell.*", "phases.*.atoms.*.biso",
        "instrument.background.*", "instrument.profile.w")


def _shift_from_sharing(element, anode, host, monkeypatch, free=FREE):
    """{path: (value, shift, esd)}: δθ = (JᵀJ)⁻¹Jᵀ(own − shared), the shift a fit
    takes when a line that could have its own |F|² shares line 0's, at 10⁴
    counts in the strongest peak."""
    from rietx.crystallography import dispersion as module

    sg, edge, rows = HOSTS[host]
    ins = rx.Instrument.bragg_brentano(radiation=anode)
    ins.profile.w.value, ins.profile.x.value = 0.008, 0.02
    phase = rx.Phase(name=host, space_group=sg, cell=rx.Cell.cubic(edge),
                     scale=P(value=1.0, min=0.0),
                     atoms=[_atom(f"A{i}", element if sp == "M" else sp, *rest)
                            for i, (sp, *rest) in enumerate(rows)])

    def pattern_of(tol):
        monkeypatch.setattr(module, "LINE_SHARE_TOL", tol)
        model, table = compiled([phase.model_copy(deep=True)], ins, free)
        return model, table, np.asarray(model.evaluate(table.decode(table.x0())))

    phase.scale.value = 1e4 / pattern_of(-1.0)[2].max()
    own, _, truth = pattern_of(-1.0)
    shared, table, drawn = pattern_of(LINE_SHARE_TOL)
    assert own.phases[0].line_sites is not None and shared.phases[0].line_sites is None
    x = table.x0()
    # the compiled pattern's σ is 10, its Poisson σ here is √(y + 100)
    weight = 1.0 / np.sqrt(truth + 100.0)
    jac = -np.asarray(_make_jacobian(shared, table)(x)) * 10.0 * weight[:, None]
    norm = np.linalg.norm(jac, axis=0)
    u, s, vt = np.linalg.svd(jac / norm, full_matrices=False)
    shift = vt.T @ ((u.T @ ((truth - drawn) * weight)) / s) / norm
    esd = np.sqrt(((vt.T / s) ** 2).sum(axis=1)) / norm
    return {path: (x[c], abs(shift[c]), esd[c]) for c, path in enumerate(table.free_paths)}


def _assert_under_the_bar(shifts, what):
    for path, (value, shift, esd) in shifts.items():
        name = path.rsplit(".", 1)[1]
        if name == "scale":
            assert shift / value < 0.0041, (what, path)
        elif name in ("biso", "occ"):
            assert shift < {"biso": 0.04, "occ": 0.003}[name], (what, path)
        assert shift < 2.0 * esd, (what, path)


@pytest.mark.parametrize("element, anode, host", [
    ("Gd", "CuKa", "MO"), ("Co", "CuKa", "MO"), ("Mn", "FeKa", "BaMO3"),
    ("Zr", "MoKa", "MO2"), ("Zr", "MoKa", "SrMO3"), ("Pu", "MoKa", "MO2")])
def test_what_sharing_costs_beside_other_atoms(element, anode, host, monkeypatch):
    """The worst compounds of the sweep below, and the two worst at Cu Kα."""
    shifts = _shift_from_sharing(element, anode, host, monkeypatch)
    _assert_under_the_bar(shifts, (element, anode, host))
    value, shift, _ = shifts["phases.0.scale"]
    assert shift / value > 0.0005


@pytest.mark.slow
def test_what_sharing_costs_over_every_anode_and_host(monkeypatch):
    """Every pair of an element and an anode that shares with f′ or f″ apart by
    over 0.1 % of Z, in six hosts.  The four perovskites are taken again
    with the B site's occupancy free; MO and MO2 have too few lines on Cr Kα to
    free an occupancy beside the scale."""
    pairs = []
    for anode, lines in _KA_DOUBLETS.items():
        for z in range(3, 99):
            el = gemmi.Element(z).name
            try:
                first, second = (dispersion(el, lam) for lam in lines)
            except ValueError:
                continue
            apart = max(abs(a - b) for a, b in zip(first, second, strict=True)) / z
            if 0.001 < apart <= LINE_SHARE_TOL:
                pairs.append((el, anode))
    assert len(pairs) == 69
    perovskites = [host for host in HOSTS if host.endswith("O3")]
    for free, hosts in ((FREE, list(HOSTS)),
                        ((*FREE, "phases.*.atoms.A1.occ"), perovskites)):
        for el, anode in pairs:
            for host in hosts:
                _assert_under_the_bar(
                    _shift_from_sharing(el, anode, host, monkeypatch, free),
                    (el, anode, host))


# ---------------------------------------------------------------- the model ---
def test_each_line_draws_what_a_source_of_that_line_alone_draws():
    """The oracle is the one-line path: a source whose only line is Kβ draws
    Kβ's f′ + i·f″ through the code this change leaves alone."""
    ins = instrument()
    model, table = compiled([zincite()], ins)
    values = table.decode(table.x0())
    cp = model.phases[0]
    assert cp.line_sites[1] is cp.sites and cp.line_sites[2] is not cp.sites
    alone = instrument(kbeta=None)
    alone.source.lines = [EmissionLine(wavelength=KB, weight=P(value=1.0))]
    single, tab1 = compiled([zincite()], alone)
    v1 = tab1.decode(tab1.x0())
    assert single.phases[0].line_sites is None
    kb = dict(zip(map(tuple, cp.reflections.hkl), model.phase_peaks(0, values)[2][3], strict=True))
    ref = dict(zip(map(tuple, single.phases[0].reflections.hkl),
                   single.phase_peaks(0, v1)[0][3], strict=True))
    common = [h for h in ref if h in kb and ref[h] > 0]
    assert len(common) > 15
    np.testing.assert_allclose([kb[h] for h in common],
                               [0.2 * ref[h] for h in common], rtol=1e-13)


@pytest.mark.parametrize("change", ["plain", "extinction", "march", "texture", "aniso"])
def test_the_columns_match_central_differences(change):
    """Every intensity column of a phase whose Kβ has its own |F|²."""
    kw = {}
    free = ["phases.*.scale", "phases.*.cell.*", "phases.*.atoms.*.biso",
            "phases.*.atoms.*.occ", "phases.*.atoms.*.dof.*", "phases.*.lor_size",
            "instrument.source.lines.*.weight", "instrument.profile.w"]
    if change == "march":
        kw["preferred_orientation"] = rx.PreferredOrientation(axis=(0, 0, 1), r=P(value=0.8, min=0.1))
        free.append("phases.*.preferred_orientation.r")
    if change == "texture":
        kw["texture"] = rx.SphericalHarmonicTexture(order=4)
        free.append("phases.*.texture.*")
    phase = zincite(**kw)
    if change == "extinction":
        phase.extinction = P(value=2.0, min=0.0)
        free.append("phases.*.extinction")
    if change == "aniso":
        phase.atoms[0].aniso = rx.AnisoU.isotropic(0.008, phase.cell)
        free[2:3] = ["phases.*.atoms.*.adp.*"]
    model, table = compiled([phase], instrument(), free)
    assert model.phases[0].line_sites is not None
    x = table.x0()
    jac, residual = np.asarray(_make_jacobian(model, table)(x)), _make_residual(model, table)
    for c, path in enumerate(table.free_paths):
        h = 1e-5 * max(abs(x[c]), 1e-2)
        if ".cell." in path:
            h = 1e-6 * x[c]
        if path.endswith(".scale"):
            h = 0.01 * x[c]
        hi, lo = x.copy(), x.copy()
        hi[c] += h
        lo[c] -= h
        fd = (np.asarray(residual(hi)) - np.asarray(residual(lo))) / (2 * h)
        assert np.linalg.norm(fd) > 0, path
        assert np.linalg.norm(jac[:, c] - fd) < 2e-5 * np.linalg.norm(fd), path


def test_a_batch_of_cell_columns_is_the_columns_one_at_a_time():
    """``_line_f2`` on (K, N) d-spacings, an isotropic and an anisotropic site."""
    phase = zincite()
    phase.atoms[0].aniso = rx.AnisoU.isotropic(0.008, phase.cell)
    for phases in ([hematite()], [phase]):
        model, table = compiled(phases, instrument())
        values = table.decode(table.x0())
        cells = [(5.0, 5.0, 13.0 + dk, 90.0, 90.0, 120.0) for dk in (0.0, 0.1)]
        from rietx.crystallography.lattice import d_spacings
        ds = np.stack([d_spacings(model.phases[0].reflections.index, *c) for c in cells])
        batched = (5.0, 5.0, np.array([[13.0], [13.1]]), 90.0, 90.0, 120.0)
        together = model._line_f2(0, ds, values, batched)
        for k, one in enumerate(cells):
            alone = model._line_f2(0, ds[k], values, one)
            for il in range(3):
                np.testing.assert_array_equal(together[il][k], alone[il])


# ------------------------------------------------------------------ the fit ---
PLAN = rx.RefinementPlan(stages=[
    rx.Stage("scale", ["phases.*.scale", "instrument.background.*"]),
    rx.Stage("all", ["phases.*.scale", "instrument.background.*", "phases.*.cell.*",
                     "phases.*.atoms.*.biso", "instrument.source.lines.2.weight",
                     "instrument.profile.w"])])


def test_a_fit_recovers_the_truth_and_records_the_pairs():
    """Simulated NiO with Kβ at 0.2 of Kα1: the source rietx refused.  The
    truth is drawn by two one-|F|² models, a Kα doublet and a Kβ-only source,
    so the split path is not its own reference.  The bars are a third of a good
    laboratory pattern's esds; noise-free data has no esd of its own to use.
    With one shared |F|² the nickel Biso misses its bar twentyfold."""
    tt = np.arange(15.0, 110.0, 0.04)
    alone = instrument(kbeta=None)
    alone.source.lines = [EmissionLine(wavelength=KB, weight=P(value=1.0))]
    y = np.full(len(tt), 100.0)
    for ins, weight in ((instrument(kbeta=None), 1.0), (alone, 0.2)):
        model, table = compiled([nio()], ins)
        y = y + weight * np.asarray(model.evaluate(table.decode(table.x0())))
    st = rx.Structure(phases=[nio()])
    st.phases[0].scale.value = 7e-4
    st.phases[0].atoms[0].biso.value = 0.6
    ins = instrument(kbeta=0.1)
    result = rx.Refinement(st, ins).fit(pattern(y), plan=PLAN)
    assert result.status == "converged"
    row = {p.path: p for p in result.parameters}
    for path, truth, bar in (("phases.0.scale", 1e-3, 1e-6),
                             ("phases.0.atoms.Ni.biso", 0.35, 0.003),
                             ("phases.0.atoms.O.biso", 0.5, 0.01),
                             ("phases.0.cell.a", 4.1771, 2e-5),
                             ("instrument.source.lines.2.weight", 0.2, 1e-3)):
        assert abs(row[path].value - truth) < bar, path
    [[ka1, ka2, kb]] = result.radiation.dispersion
    assert ka2 == ka1 != kb
    assert kb["Ni2+"] == pytest.approx(dispersion("Ni", KB))
    again = rx.RefinementResult.model_validate_json(result.model_dump_json())
    assert again.radiation == result.radiation


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_structure_free_modes_never_ask_the_table(mode):
    """No |F|² enters, so neither a far line nor an edge refuses anything:
    Eu's L edge sits inside a table step at Cu Kα itself."""
    phase = nio()
    phase.atoms[0].species = "Eu"
    st = rx.Structure(phases=[phase])
    model = compile_model(st, instrument(), pattern(), mode=mode)
    assert model.phases[0].line_sites is None
    assert model.phases[0].sites.f_anom is None
    with pytest.raises(ValueError, match="atom 0 .*absorption edge of Eu"):
        compile_model(st, instrument(), pattern())


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_a_structure_free_fit_beside_an_edge_writes_its_cif(mode, tmp_path):
    """The export asks the table for a pair only where the fit used one."""
    phase = nio()
    phase.atoms[0].species = "Eu"
    ref = rx.Refinement(rx.Structure(phases=[phase]), instrument(kbeta=None))
    result = ref.fit(pattern(lo=30.0, hi=50.0), mode=mode, plan=rx.RefinementPlan(
        stages=[rx.Stage("background", ["instrument.background.*"])]))
    assert result.radiation.dispersion == [[]]
    ref.write_cif(tmp_path / "eu.cif")
    assert "_atom_type_scat_dispersion_real" not in (
        tmp_path / "eu.cif").read_text(encoding="utf-8")


def test_the_reflection_table_gives_each_line_its_own_f_squared():
    from rietx.io.exporters import reflection_table

    ins = instrument()
    st = rx.Structure(phases=[nio()])
    model = compile_model(st, ins, pattern())
    table = ParameterTable(st, ins)
    rows = reflection_table(model, table.decode(table.x0()), st)
    f2 = {(r.h, r.k, r.l, r.line): r.f_squared for r in rows}
    hkls = {k[:3] for k in f2 if (*k[:3], 0) in f2 and (*k[:3], 2) in f2}
    assert all(f2[(*h, 0)] == f2[(*h, 1)] for h in hkls if (*h, 1) in f2)
    assert max(abs(f2[(*h, 2)] / f2[(*h, 0)] - 1) for h in hkls) > 0.1


def test_the_solve_cost_s_design_stays_free_of_the_dummy_atom():
    """Ω carries no scattering, so an f′ that moves between lines leaves it."""
    from rietx.solve.cost import omega_lines

    for with_factor in (True, False):
        designs = []
        for dispersion_block in (None, rx.Dispersion()):
            ins = instrument()
            ins.source.dispersion = dispersion_block
            model, table = compiled([nio()], ins)
            values = table.decode(table.x0())
            lines = omega_lines(model, 0, values, with_factor=with_factor)
            designs.append(lines)
        for off, on in zip(*designs, strict=True):
            np.testing.assert_allclose(on.toarray(), off.toarray(), rtol=1e-12)


def test_a_pcr_that_cannot_state_the_second_line_s_pair_says_so(tmp_path):
    """FullProf's ``nam`` line holds one f′, f″ per species for both lines."""
    from rietx.io.projects.fullprof import write_fullprof_pcr

    ins = instrument(kbeta=None)
    write_fullprof_pcr(rx.Structure(phases=[nio()]), tmp_path / "ka.pcr", instrument=ins)
    ins.source.lines[1] = EmissionLine(wavelength=KB, weight=P(value=0.2, min=0.0))
    st = rx.Structure(phases=[nio()])
    with pytest.raises(ValueError, match="one pair for both"):
        write_fullprof_pcr(st, tmp_path / "kb.pcr", instrument=ins)
    diagnostics: list = []
    write_fullprof_pcr(st, tmp_path / "kb.pcr", instrument=ins, strict=False,
                       diagnostics=diagnostics)
    # nickel alone: oxygen's own f′ is too close between the lines to lose
    said = [d for d in diagnostics if d.where == ["instrument.source.dispersion"]]
    assert [d.code for d in said] == ["EXPORT_SETTING_CHANGED"]
    assert "Ni2+" in said[0].message


@pytest.mark.parametrize("element, anode", [
    ("V", "CrKa"), ("Cs", "CrKa"), ("La", "CrKa"), ("Pr", "FeKa"),
    ("Pm", "FeKa"), ("Y", "MoKa"), ("U", "MoKa"), ("U", "AgKa")])
def test_a_split_doublet_s_pcr_refusal_names_two_fixes_that_work(
        element, anode, tmp_path):
    """The doublets a .pcr took before the lines split."""
    from rietx.io.projects.fullprof import write_fullprof_pcr

    phase = nio()
    phase.atoms[0].species = element
    st = rx.Structure(phases=[phase])
    ins = rx.Instrument.bragg_brentano(radiation=anode)
    with pytest.raises(ValueError, match=r"single-line instrument, or pass strict=False and diagnostics=\[\]"):
        write_fullprof_pcr(st, tmp_path / "a.pcr", instrument=ins)
    write_fullprof_pcr(st, tmp_path / "a.pcr", instrument=ins, strict=False,
                       diagnostics=[])
    del ins.source.lines[1]
    write_fullprof_pcr(st, tmp_path / "b.pcr", instrument=ins)
