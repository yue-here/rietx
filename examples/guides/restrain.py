"""The fit behind `docs/docs/guides/restrain.md`: the phosphate group's bonds restrained.

The page shows the lines between the two `guide:` markers and quotes what they
print; every quoted number is asserted below the second marker, so a change
that moves one fails `tests/test_examples.py`.

Data: the GSAS-II `LabData` tutorial fluorapatite, shipped in `rietx.examples`.
"""

# guide: start

import rietx as rx
from rietx.examples import examples_dir
from rietx.schemas.structure import AngleRestraint, BondRestraint

data = rx.read_pattern(examples_dir() / "FAP.XRA")
structure = rx.Structure.from_cif(examples_dir() / "fluorapatite.cif")
instrument = rx.Instrument.bragg_brentano(radiation="CuKa")
instrument.geometry.axial_sl.value = 0.02
instrument.geometry.axial_hl.value = 0.02
instrument.background = rx.BackgroundChebyshev.with_terms(6)

# P3 is the phosphorus, and O5, O6 and O7 are its oxygens
structure.phases[0].restraints = [
    BondRestraint(atom_i="P3", atom_j="O5", target=1.54, sigma=0.01),
    BondRestraint(atom_i="P3", atom_j="O6", target=1.54, sigma=0.01),
    BondRestraint(atom_i="P3", atom_j="O7", target=1.54, sigma=0.01),
    AngleRestraint(atom_i="O5", atom_j="P3", atom_k="O6", target_deg=109.47, sigma=1.0),
]
ref = rx.Refinement(structure, instrument)
result = ref.fit(data, plan="mccusker_structural", two_theta_limits=(15, 130))

for row in result.restraints.rows:
    print(row.kind, row.atoms, f"{row.computed:.3f}", f"{row.deviation_over_sigma:+.1f}")
# guide: end

assert result.status == "converged"
assert [(r.kind, r.atoms, f"{r.computed:.3f}", f"{r.deviation_over_sigma:+.1f}")
        for r in result.restraints.rows] == [
    ("bond", ["P3", "O5"], "1.552", "+1.2"),
    ("bond", ["P3", "O6"], "1.573", "+3.3"),
    ("bond", ["P3", "O7"], "1.526", "-1.4"),
    ("angle", ["O5", "P3", "O6"], "110.833", "+1.4"),
]
assert result.restraints.weight_scale == 1.0

# The page's claim that the data outweighs the restraints: the same fit with
# each σ a thousand times larger, where the rows pull on nothing, puts every
# bond within 0.002 Å of where the restrained fit put it.
loose = rx.Structure.from_cif(examples_dir() / "fluorapatite.cif")
loose.phases[0].restraints = [r.model_copy(update={"sigma": r.sigma * 1000})
                              for r in structure.phases[0].restraints]
unrestrained = rx.Refinement(loose, instrument).fit(
    data, plan="mccusker_structural", two_theta_limits=(15, 130))
shift = [abs(a.computed - b.computed)
         for a, b in zip(result.restraints.rows[:3], unrestrained.restraints.rows[:3])]
print("bond shifts:", ", ".join(f"{s:.4f}" for s in shift))
assert max(shift) < 0.002
