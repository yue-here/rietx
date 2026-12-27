# 9. The trajectory, and the history DAG as a search structure

Load it when one fit is not the answer: reading the trajectory rather than the last state, and using the history DAG as a search structure.

*A reference file of the `rietx` skill. The body it belongs to is [`SKILL.md`](../SKILL.md); section numbers are the ones the body cites.*

## Read the run, not just its last state

**The first thing to do with a fit is read the report at every stage it passed
through, and that costs you one flag.** `fit(stage_reports=True)` fills
`ref.stage_reports_`. It is off by default, because WP-1064 measured that rungs
handed over unasked bought no better decisions at more calls:

```python
ref.fit(data, plan="mccusker_default", stage_reports=True)
for rung in ref.stage_reports_:
    print(rung.stage, rung.rwp, [(a.kind, a.confidence) for a in rung.actions])
```

Each rung is the same three-layer report, projected (`FitReport.for_stage`) to
the numbers §4 judges a fit on, the summary sentence, and the **active**
suggestions — those the plan you ran will *not* fix, since the strategy veto is
applied against the whole plan. It changes no number. It costs several times the fit's wall clock,
so leave it off for a fit you will not read.

What to look for, in order:

1. **A rung that names a cause the final report does not.** That is the
   compensation signature: the plan absorbed a real error. The named
   parameter is the hypothesis; `predict_then_verify` below is how you test
   it rather than believing it. A *diagnostic* on a rung is not that signal
   when its code is revisable (`BOUND_HIT`, `FLOOR_HIT`,
   `RESOLUTION_NOT_POSITIVE`, `BISO_UNUSUALLY_LARGE` and the rest of
   `refine._REVISABLE_CODES`): the final result re-takes it on the converged
   values, so one absent from `result.diagnostics` was repaired by a later
   stage, or is no longer free in it. Read the final one.
2. **`abstained_kind` changing.** `immature` early is ordinary. Ending
   `unreadable` on broad overlapped peaks is a legitimate stopping point for a
   phase-ID deliverable (§4b) — not a licence to escalate corrections.
3. **`n_actions_vetoed`.** These are the suggestions your own plan already
   answers; a rung whose actions are *all* vetoed is telling you the plan is
   already the right one.

The rungs deliberately carry no regions, curves or per-region attribution: a
rung is a pointer to a state worth asking about, and `ref.report()` is where
you ask. There is no declared bootstrap ladder to invoke, because the states are already there —
every preset opens on a background+scale stage, which is that ladder's first
rung (WP-1058). A hand-rolled one-stage plan is the one case with nothing to
report but its end: the turn-on order is what makes a trajectory informative.

## The DAG: branch, verify, roll back

This is the part of the API that exists because the operator might be a search
process rather than a person. Every stage auto-commits an immutable, restorable
node (~10 kB — state, not curves), so branching is cheap and a rejected
experiment leaves no trace in the working state.

The canonical agent loop:

```python
ref = rx.Refinement(structure, instrument, history="session.jsonl")
ref.fit(data, plan="mccusker_default")
ref.history.tag(ref.history.head, "baseline")

# try a hypothesis on a branch — rollback is structural, not manual
rival = ref.branch("baseline")
rival.run_stage(data, rx.Stage("aniso_strain", ["phases.*.microstrain.dof.*"],
                               strain_seed=1000.0))

ref.history.compare([n.id for n in ref.history.leaves()])
# never choose by Rwp: drop the branches with unphysical values, then compare
# nested ones with rx.report.compare_freed, and check out the one you keep
```

To test whether a suggestion improves χ² (whether it is physical is yours to judge):

```python
outcome = rx.report.predict_then_verify(ref, data, report.suggested_actions[0])
# a trial on a branch: accepted if χ² falls by ≥1 %. `ref` keeps its own fit,
# so an accepted reason ends in the run_stage call that makes the change
print(outcome.accepted, outcome.reason, outcome.predicted_delta_chi2,
      outcome.observed_delta_chi2)
```

Note `expected_delta_chi2` on a suggested action is the *linear model's*
prediction — an optimistic upper bound, not a promise. The gap between
predicted and observed is itself information: a large predicted improvement
that does not materialise means the linearisation was invalid there, which is
usually a peak far enough off that it should have been re-detected rather than
shifted.

The same shape answers the other question the report asks and does not
settle — **which of a held and a free parameter is physical** (§4 rule 13):

```python
rows = [e for e in report.identifiability.exchanges if e.partner_significance]
if rows:                             # often empty: no held row trades with a free one
    finding = max(rows, key=lambda e: e.partner_significance)   # read its r2 too
    swap = rx.report.compare_rivals(ref, data, finding)   # two branch fits
    for r in swap.rivals:            # [0] frees the held one, [1] the partner
        print(r.freed_path, r.chi2, r.rwp, r.freed_value, r.freed_esd, r.n_free)
    print(swap.chi2_ratio)           # < 1 ⇒ the parameter the fit HELD wins
```

Three things about it, and each is deliberate. It runs each rival **alone**
with the other held at its **null** — never both together, which is the ridge
(§3), and never with the rival at its last fitted value, which is neither
rival. The free set is otherwise unchanged, so `n_free` matches across the two
and raw χ² is comparable without an information criterion. And there is **no
`decisive` field**: the package states the reading rule and never applies it,
the same fence `predict_then_verify` respects by reporting
`observed_delta_chi2` beside its own threshold. `chi2_ratio` is directional, so
read max(ratio, 1/ratio): how much worse the losing rival fits. On a displaced
SRM 660c pattern it is 1.17; on two fits where either parameter would do it is
1.01 and 1.00. Near 1 the pair has tied and the resolution is protocol. A pair with no
null (a cell edge, a scale) is refused by name — that one is resolved by
protocol, not by measurement.

Three properties worth relying on:

- **Node metrics are as-optimised**, measured on a model frozen at the values
  each stage *started* from. `rx.replay(tree, node_id, data)` recompiles at the
  values the stage *ended* on, so the two can differ marginally. That gap is a
  staleness signal, not a bug.
- **On a project's refinement `checkout` puts back settings too**: the step's
  excluded regions, 2θ range and mode become the project's for the next run. A
  `UserWarning` says what changed. The plan stays.
- **Each node carries the API call that produced it**, so a session doubles as
  a reproducible script, and `cherry_pick` replays another node's stage *action*
  (not its values) on top of the current state.
