from models import *

data, structure, instrument = start()
ref = rx.Refinement(structure, instrument)


def fit(n):
    result = ref.fit(data, two_theta_limits=LIMITS)
    open(f"step{n}.json", "w").write(result.model_dump_json())
    rows = ref.parameters()
    free = [p.path for p in rows if p.vary is True and p.refinable]
    print(f"--- step {n}: {len(free)} refined, Rwp {result.statistics.rwp:.5f}, {result.status}")
    print(" ".join(free))
    print("result rows:", [p.path for p in result.parameters])
    print("zero:", ref.instrument.zero_shift.value)
    for d in result.diagnostics:
        print(" ", d.level, d.code, d.message[:200])


ref.set_vary(["phases.*.scale", "instrument.background.*", "phases.*.cell.*"], True)
fit(1)

ref.set_vary([f"instrument.profile.{c}" for c in "uvwxy"] + ["instrument.zero_shift"], True)
fit(2)

ref.set_vary("instrument.zero_shift", False)
ref.set_vary("phases.*.atoms.*.biso", True)
fit(3)

new = ref.structure.model_copy(deep=True)
new.phases.append(impurity())
ref.edit(structure=new, label="add CaF2")
ref.set_vary(["phases.1.scale", "phases.1.cell.*"], True)
fit(4)
