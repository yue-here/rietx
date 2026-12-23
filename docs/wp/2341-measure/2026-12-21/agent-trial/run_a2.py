import rietx as rx
from models import start, impurity, LIMITS

data, structure, instrument = start()
ref = rx.Refinement(structure, instrument)

WIDTHS = ["instrument.profile.u", "instrument.profile.v", "instrument.profile.w",
          "instrument.profile.x", "instrument.profile.y"]
BASE = ["phases.0.scale", "phases.0.cell.*", "instrument.background.*"]


def run(turn_on, name):
    plan = rx.RefinementPlan(stages=[rx.Stage(name, turn_on=turn_on)])
    return ref.fit(data, plan=plan, two_theta_limits=LIMITS)


# Step 1: scale, background, cell only.
r1 = run(BASE, "step1")
open("step1.json", "w").write(r1.model_dump_json())

# Step 2: add the five widths and the zero shift.
r2 = run(BASE + WIDTHS + ["instrument.zero_shift"], "step2")
open("step2.json", "w").write(r2.model_dump_json())

# Step 3: hold the zero shift at its step-2 value, free every atom's Biso.
ref.hold("instrument.zero_shift")
r3 = run(BASE + WIDTHS + ["phases.0.atoms.*.biso"], "step3")
open("step3.json", "w").write(r3.model_dump_json())

# Step 4: add CaF2; its scale and cell refine, its Biso does not.
ref.edit(structure=rx.Structure(phases=[*ref.structure.phases, impurity()]),
         label="add CaF2")
r4 = run(BASE + WIDTHS + ["phases.0.atoms.*.biso", "phases.1.scale", "phases.1.cell.*"],
         "step4")
open("step4.json", "w").write(r4.model_dump_json())

for n, r in [("step1", r1), ("step2", r2), ("step3", r3), ("step4", r4)]:
    print(n, "Rwp", round(r.rwp, 4) if hasattr(r, "rwp") else r.statistics if hasattr(r, "statistics") else "?",
          "n_free", getattr(r, "n_free_parameters", "?"))
