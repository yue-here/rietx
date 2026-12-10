"""The fits behind `docs/docs/guides/indexing.md`: a cell found from the peak
positions alone, tested with a Pawley fit, and its extinction symbol screened.

The page shows the lines between each pair of `guide:` markers and quotes what
they print; every quoted number is asserted at the end, so a change that moves
one fails `tests/test_examples.py`.

Data: the GSAS-II `LabData` tutorial fluorapatite, Ca5(PO4)3F, shipped in
`rietx.examples`.  The page treats it as an unknown.  Its published cell,
a = 9.37 Å and c = 6.88 Å in P 63/m, is the answer the steps are checked
against.
"""

# guide: start

import rietx as rx
from rietx.examples import examples_dir
from rietx.indexing import SearchSpec, structure_from_candidate

data = rx.read_pattern(examples_dir() / "FAP.XRA")
lab = rx.Instrument.bragg_brentano(radiation="CuKa")
peaks = rx.pick_peaks(data, lab)
print(f"{len(peaks.peaks)} peaks, {len(peaks.usable())} usable")
# guide: end

# guide: search start
spec = SearchSpec.from_formula("Ca5(PO4)3F", z=2, systems=("hexagonal", "trigonal"),
                               budget_seconds=600)
result = rx.index_pattern(peaks, data=data, instrument=lab, spec=spec,
                          formula="Ca5(PO4)3F", preset="full")

print(f"volume ceiling {spec.max_volume:.0f} Å³")
for rank, cand in enumerate(result.candidates[:2], start=1):
    a, _, c = cand.cell[:3]
    print(f"{rank}. {cand.system:<9} a {a:.3f}  c {c:.3f}  V {cand.volume:.0f} Å³  "
          f"Z {cand.formula_units:.2f}  indexed {cand.n_indexed}/{cand.n_lines}  "
          f"Pawley Rwp {cand.pawley.rwp:.3f}  {cand.confidence}")
first = result.candidates[0]
print(f"row 1 found by {', '.join(first.found_by)}")
print(f"   caveats: {', '.join(first.confidence_caveats)}")
print("best_or_none:", result.best_or_none())
# guide: search end

# guide: panel start
leaders = {}
for i, member in enumerate(first.fom):
    values = [cand.fom[i].value for cand in result.candidates]
    leaders[member.name] = result.candidates[values.index(max(values))]
    verdict = "leads" if values[0] == max(values) else "trails"
    print(f"{member.name:<27} row 1 {values[0]:7.3f}  {verdict}")
for name in ("m20", "indexed_fraction"):
    cand = leaders[name]
    print(f"{name} leads with a cell of {cand.volume / first.volume:.1f} times row 1's volume, "
          f"found by {', '.join(cand.found_by)}")
    print(f"   caveats: {', '.join(cand.confidence_caveats)}")
# guide: panel end

# guide: pawley start
instrument = rx.Instrument.bragg_brentano(radiation="CuKa")
instrument.background = rx.BackgroundChebyshev.with_terms(6)
fit = rx.Refinement(structure_from_candidate(first), instrument).fit(
    data, mode="pawley", plan="pawley_default")

print(f"Rwp {fit.statistics.rwp:.3f}")
for path in ("phases.0.cell.a", "phases.0.cell.c"):
    row = fit.parameter(path)
    print(f"{path:<16} {rx.format_su(row.value, row.stderr)}")
report = rx.build_report(fit)
unmatched = [u for u in report.unmatched if u.kind == "unmatched_obs"]
on_flank = [u for u in unmatched if u.flank.on_flank]
print(f"unmatched observed peaks {len(unmatched)}, on a drawn peak's flank {len(on_flank)}")
print("the others at", [round(u.two_theta, 1) for u in unmatched if not u.flank.on_flank])
# guide: pawley end

# guide: screen start
screen = rx.determine_extinction_symbol(data, first, lab)
for klass in screen.candidates:
    verdict = "refuted" if klass.refuted else "kept"
    print(f"{klass.symbol:<8} ΔBIC {klass.delta_bic:+8.1f}  {verdict:<8} {len(klass.space_groups):>2} space groups")
print("best_or_none:", screen.best_or_none())
print(f"{screen.candidates[0].symbol} holds", ", ".join(screen.candidates[0].space_groups))
# guide: screen end

# The page quotes every line printed above; these pin the numbers its prose
# quotes beside them.
assert result.fom_panel_disagrees
assert all("fom_panel_disagrees" in cand.confidence_caveats for cand in result.candidates)
assert result.best_or_none() is None
assert first.found_by == ["dichotomy", "svd", "trial_error"]
lead = screen.candidates[0]
assert [list(h) for h in lead.tested_hkl] == [[0, 0, 5], [0, 0, 7]]
assert [round(t) for t in lead.tested_two_theta] == [68, 103]
ambiguous = next(d for d in screen.diagnostics if d.code == "EXTINCTION_SYMBOL_AMBIGUOUS")
assert "decisive is 19.3" in ambiguous.message
assert f"{first.formula_units / 2:.2f}" == "0.57"
# Past row 2 the list is not the same on every machine: which near-copies of
# the first cell the engines return, and their order, move with the BLAS
# library's rounding (Accelerate on macOS, OpenBLAS on Linux).  So the page
# names candidates by what they are, and these pin only what holds on both.
same_lattice = [c for c in result.candidates
                if all(abs(c.cell[k] / first.cell[k] - 1) < 1e-6 for k in range(3))]
rivals = [c for c in result.candidates if c not in same_lattice]
doubled = leaders["indexed_fraction"]
assert abs(doubled.cell[2] / first.cell[2] - 2) < 0.01
assert abs(doubled.cell[0] / first.cell[0] - 1) < 0.002
assert "supercell_refuted" in doubled.confidence_caveats
for name in ("m20", "f_n", "m_rev", "m_sym"):
    leader = leaders[name]
    assert leader in rivals
    assert all(abs(leader.cell[k] / first.cell[k] - 1) < 0.002 for k in range(3)), name
    assert len(leader.found_by) < 3, name
assert all(c.pawley.rwp > first.pawley.rwp for c in rivals if c.pawley is not None)
assert leaders["m20"].pawley is None and doubled.pawley is None
assert rx.indexing.SEARCH_PRESETS["quick"] == 120.0
assert all(result.search_complete.values())
assert lead.conditions == ["00l: l = 2n"]
assert f"{lead.delta_bic:.1f}" == "-17.3"
refuted = [k for k in screen.candidates if k.refuted]
assert len(refuted) == 5
assert all("forbidden position" in k.refuted_reason for k in refuted)
assert "P 63/m" in lead.space_groups
assert round(max(data.two_theta)) == 130
assert screen.best_or_none() is None
