import rietx as rx
from models import start, impurity, LIMITS

pat, structure, instrument = start()
ref = rx.Refinement(structure, instrument)


def report(name, result):
    n = result.statistics.n_free_parameters
    print(name, "free parameters:", n, "Rwp:", round(result.statistics.rwp, 4))
    open(name + ".json", "w").write(result.model_dump_json())


# Step 1: scale, background and cell
ref.set_vary("phases.0.scale", True)
ref.set_vary("instrument.background.*", True)
ref.set_vary("phases.0.cell.*", True)
report("step1", ref.fit(pat, two_theta_limits=LIMITS))

# Step 2: add peak-shape widths U, V, W, X, Y and the zero shift
for path in ["instrument.profile.u", "instrument.profile.v", "instrument.profile.w",
             "instrument.profile.x", "instrument.profile.y", "instrument.zero_shift"]:
    ref.set_vary(path, True)
report("step2", ref.fit(pat, two_theta_limits=LIMITS))

# Step 3: hold the zero shift; refine Biso of every atom
ref.set_vary("instrument.zero_shift", False)
ref.set_vary("phases.*.atoms.*.biso", True)
report("step3", ref.fit(pat, two_theta_limits=LIMITS))

# Step 4: add CaF2 as a second phase; refine its scale and cell
structure_now = ref.fitted_structure.model_copy(deep=True)
structure_now.phases.append(impurity())
ref.edit(structure=structure_now, label="add CaF2")
ref.set_vary("phases.1.scale", True)
ref.set_vary("phases.1.cell.*", True)
report("step4", ref.fit(pat, two_theta_limits=LIMITS))
