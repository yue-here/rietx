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
evidence = result.evidence().candidates
print("row 1 refuting caveats:",
      ", ".join(c.name for c in evidence[0].caveats if c.kind == "refuting") or "none")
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
    row = evidence[result.candidates.index(leaders[name])]
    print(f"{name} leads with a cell of {row.volume / first.volume:.1f} times row 1's volume")
    print("   refuting caveats:",
          ", ".join(c.name for c in row.caveats if c.kind == "refuting") or "none")
# guide: panel end

# guide: pawley start
instrument = rx.Instrument.bragg_brentano(radiation="CuKa")
instrument.background = rx.BackgroundChebyshev.with_terms(6)
ref = rx.Refinement(structure_from_candidate(first), instrument)
fit = ref.fit(data, mode="pawley", plan="pawley_default")

print(f"Rwp {fit.statistics.rwp:.3f}")
for path in ("phases.0.cell.a", "phases.0.cell.c"):
    row = fit.parameter(path)
    print(f"{path:<16} {rx.format_su(row.value, row.stderr)}")
above = [p for p in ref.report().residual_peaks if p.height_over_sigma > 0]
far = max(above, key=lambda p: abs(p.reflection_offset_fwhm))
print(f"{len(above)} residual peaks above the curve")
print(f"farthest from a reflection: {far.two_theta:.2f}°, {far.height_over_sigma:+.0f}σ, "
      f"{far.reflection_offset_fwhm:+.1f} FWHM from {far.hkl}")
# guide: pawley end

# guide: screen start
screen = rx.determine_extinction_symbol(data, first, lab)
for klass in screen.candidates:
    verdict = "refuted" if klass.refuted else "kept"
    print(f"{klass.symbol:<8} ΔBIC {klass.delta_bic:+8.1f}  {verdict:<8} {len(klass.space_groups):>2} space groups")
print("best_or_none:", screen.best_or_none())
print(f"{screen.candidates[0].symbol} holds", ", ".join(screen.candidates[0].space_groups))
# guide: screen end

# guide: intensities start
chosen = structure_from_candidate(first, space_group="P 63/m")
ref = rx.Refinement(chosen, instrument)
ref.fit(data, mode="pawley", plan="pawley_default")
table = ref.extracted_phase(0).extracted_intensities
print(len(table.hkl), "reflections")
strongest = sorted(zip(table.f_squared, table.hkl), reverse=True)[:4]
for f_squared, hkl in strongest:
    print(f"{str(hkl):<12} |F|² {f_squared / strongest[0][0]:.2f} of the strongest")
# guide: intensities end

# The page quotes every line printed above; these pin the numbers its prose
# quotes beside them.
assert result.fom_panel_disagrees
assert all("fom_panel_disagrees" in cand.confidence_caveats for cand in result.candidates)
assert result.best_or_none() is None
# Which engines find a cell changes between runs, with the machine's load and
# its BLAS library (CI run 48507445801 returned another list).  So
# nothing here reads `found_by`, `engines_disagree` or the grade, which is
# `medium` where two engines found the cell, beyond row 1 having been found by
# some engine, and row 1 is pinned by its cell.
assert first.found_by
assert not [c.name for c in evidence[0].caveats if c.kind == "refuting"]
assert first.system in ("hexagonal", "trigonal")
assert abs(first.cell[0] - 9.375) < 0.0005 and abs(first.cell[2] - 6.890) < 0.0005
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
assert "not_validated" in doubled.confidence_caveats
assert "not_validated" in leaders["m20"].confidence_caveats
for name in ("m20", "f_n", "m_rev", "m_sym"):
    leader = leaders[name]
    assert leader in rivals
    assert all(abs(leader.cell[k] / first.cell[k] - 1) < 0.002 for k in range(3)), name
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
