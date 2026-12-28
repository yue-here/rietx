import rietx as rx
from models import LIMITS, start, impurity

data, structure, instrument = start()
ref = rx.Refinement(structure, instrument)

# Each stage lists exactly what refines; nothing else is freed.
S1 = ["phases.*.scale", "instrument.background.*", "phases.*.cell.*"]
S2 = S1 + ["instrument.profile.%s" % c for c in "uvwxy"] + ["instrument.zero_shift"]
S3 = [p for p in S2 if p != "instrument.zero_shift"] + ["phases.0.atoms.*.biso"]
S4 = S3  # phases.* scale and cell globs also reach the impurity


def plan(*groups):
    return rx.RefinementPlan(stages=[rx.Stage("s%d" % n, list(g)) for n, g in enumerate(groups)])


def values():
    return {p.path: p.value for p in ref.parameters()}


def run(n, pl):
    before = values()
    result = ref.fit(data, plan=pl, two_theta_limits=LIMITS)
    open("step%d.json" % n, "w").write(result.model_dump_json())
    rows = ref.parameters()
    free = [p.path for p in rows if p.free]
    moved = [p.path for p in rows if p.path in before and p.value != before[p.path]]
    print("STEP", n, result.status, "n_free", len(free), "rwp", result.statistics.rwp)
    print("  free:", free)
    print("  moved but not free:", sorted(set(moved) - set(free)))
    print("  held:", [(s.name, s.held) for s in result.stages if s.held])
    print("  diagnostics:", [(d.level, d.code, d.message) for d in result.diagnostics])


run(1, plan(S1[:2], S1))
run(2, plan(S1, S2))
ref.set_vary("instrument.zero_shift", False)
run(3, plan(S3))
two = ref.fitted_structure
two = two() if callable(two) else two
ref.edit(structure=two.model_copy(update={"phases": list(two.phases) + [impurity()]}))
run(4, plan(["phases.*.scale", "instrument.background.*"], S4))
print("zero", values()["instrument.zero_shift"])
