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
for rank, cand in enumerate(result.candidates[:3], start=1):
    a, _, c = cand.cell[:3]
    print(f"{rank}. {cand.system:<9} a {a:.3f}  c {c:.3f}  V {cand.volume:.0f} Å³  "
          f"Z {cand.formula_units:.2f}  indexed {cand.n_indexed}/{cand.n_lines}  "
          f"Pawley Rwp {cand.pawley.rwp:.3f}  {cand.confidence}")
    print(f"   caveats: {', '.join(cand.confidence_caveats)}")
print("best_or_none:", result.best_or_none())
# guide: search end

# guide: panel start
for i, member in enumerate(result.candidates[0].fom):
    values = [cand.fom[i].value for cand in result.candidates]
    leaders = [rank for rank, value in enumerate(values, start=1) if value == max(values)]
    print(f"{member.name:<27} row 1 {values[0]:7.3f}  best {max(values):7.3f}  at rows {leaders}")
for rank in (9, 11):
    cand = result.candidates[rank - 1]
    a, _, c = cand.cell[:3]
    print(f"{rank}. {cand.system} a {a:.3f}  c {c:.3f}  V {cand.volume:.0f} Å³  "
          f"found by {', '.join(cand.found_by)}")
    print(f"   caveats: {', '.join(cand.confidence_caveats)}")
# guide: panel end

# guide: pawley start
first = result.candidates[0]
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
third, ninth, eleventh = (result.candidates[r - 1] for r in (3, 9, 11))
assert f"{(third.cell[2] / first.cell[2] - 1) * 100:.1f}" == "0.2"
assert third.cell[2] / first.cell[2] - 1 < 0.002
assert len(result.candidates) == 12
assert all(abs(ninth.cell[k] / first.cell[k] - 1) < 1e-3 for k in range(3))
assert round(eleventh.volume / first.volume, 1) == 2.0
assert first.pawley is not None and third.pawley is not None
assert ninth.pawley is None and eleventh.pawley is None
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
