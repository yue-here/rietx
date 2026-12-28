(guide-hold)=
# How to keep a parameter fixed whatever the plan frees

Call `Refinement.set_vary(path, False)` before the fit, and no stage of any plan will refine the parameter until you change its setting.

Use it for a value you know from elsewhere, such as a standard's certified lattice parameters during an instrument calibration.

## The refine setting

Every parameter carries one refine setting, `Parameter.vary`, with three values.

| Setting | What a fit does |
|---|---|
| `None`, the default | a fit with no plan leaves it at its value; a plan you name frees it at a stage whose `turn_on` names it |
| `False` | fixed: no stage of any plan frees it |
| `True` | refined in every fit; a plan you name must free it at one of its stages |

The setting is written on the model, so it lasts through a save, a checkout and every later fit.
`vary=False` set by hand on a parameter of the model fixes it the same way.
A stage's `turn_off` list fixes a parameter inside one plan only, and a later stage of that plan can free it again ([Fix parameters in a stage](plan.md#fix-parameters-in-a-stage)).
`Refinement.hold` and `Refinement.unhold` are older names for `set_vary(path, False)` and `set_vary(path, None)`.

## Fix the parameter

Pass `set_vary` a parameter's name, such as `phases.0.cell.a`, or a list of names.
A `*` in a name matches any run of characters, dots included, so `phases.0.cell.*` is every lattice parameter of the first phase.
A name with `*`, `?` or `[` in it is called a glob, and the messages use that word.
[Parameter map](../reference/parameters.md) and [Instrument parameter map](../reference/parameters-instrument.md) list every name.
It returns the paths whose setting it changed.

```python
import rietx as rx
from rietx.examples import examples_dir

structure = rx.Structure.from_cif(examples_dir() / "fluorapatite.cif")
ref = rx.Refinement(structure, rx.Instrument.bragg_brentano(radiation="CuKa"))
fixed = ref.set_vary("phases.0.cell.*", False)
assert fixed == ["phases.0.cell.a", "phases.0.cell.c"]
assert ref.structure.phases[0].cell.a.vary is False
```

Only `a` and `c` are fixed.
In this hexagonal cell the space group ties `b` to `a` and fixes the three angles, so those four take no setting.
A setting never overrides the space group.

## Run the fit and read what the setting blocked

This fit uses the GSAS-II tutorial fluorapatite pattern that ships with rietx.
The `lab_bragg_brentano` plan has a `cell` stage that frees the lattice parameters.

```{literalinclude} ../../../examples/guides/hold.py
:language: python
:start-after: "# guide: start"
:end-before: "# guide: end"
```

<!-- output of examples/guides/hold.py -->
```text
9.3717
cell ['phases.0.cell.a', 'phases.0.cell.c']
2 held parameters were matched by the turn_on glob of stage 'cell' and stayed fixed: phases.0.cell.a, phases.0.cell.c.
```

The lattice parameter `a` ends at the value the CIF gave it.
`StageResult.blocked_by_hold` names what each stage tried to free and could not.
The fit also reports [`HOLD_BLOCKED_PLAN`](../reference/diagnostics-stages.md#hold_blocked_plan) at level `info`.
Nothing is wrong when it appears.
It records that your setting overrode the plan.

Without the setting, the same plan moves `a` by about 230 ppm.
The figure differs between platforms by tens of ppm, so the script prints the floor they all clear:

<!-- output of examples/guides/hold.py -->
```text
without the hold: a moves by more than 150 ppm
```

The full script is `examples/guides/hold.py`.

## Return the parameter to the plan

`set_vary(path, None)` takes the same names.
The parameter keeps its current value, and the next plan that names it frees it.

```python
import rietx as rx
from rietx.examples import examples_dir

structure = rx.Structure.from_cif(examples_dir() / "fluorapatite.cif")
ref = rx.Refinement(structure, rx.Instrument.bragg_brentano(radiation="CuKa"))
ref.set_vary("phases.0.cell.*", False)
returned = ref.set_vary(["phases.0.cell.a", "phases.0.cell.c"], None)
assert returned == ["phases.0.cell.a", "phases.0.cell.c"]
```

A literal path the model lacks raises `ValueError` and names the nearest real path.
A glob that matches no parameter warns and returns an empty list.
A later call replaces an earlier one, so `set_vary("*", False)` followed by `set_vary("phases.0.scale", None)` fixes every parameter and then returns the scale to the plan.

## Refine a parameter in every fit

`set_vary(path, True)` asks every fit to refine the parameter.
The plan must free it at one of its own stages, because the package does not choose where in the order a parameter joins.
A plan that frees it at none is refused before any work, and the message names the parameter and the two fixes: a plan with a stage that frees it, or `set_vary(path, None)`.
[Plan presets](../reference/plans.md#family-order) lists the order in which the presets free each family of parameters, as advice for writing that stage.

A stage's `turn_off` does not fix a parameter set to refine, and `StageResult.kept_by_setting` lists each one it left free.
A Le Bail or Pawley fit has no structure to refine, so it fixes the atoms, the phase scale and the texture whatever the setting says, and `StageResult.fixed_by_mode` lists them.

## Check each parameter's setting

`Refinement.parameters` lists every parameter.
`ParameterRow.vary` is the setting, `ParameterRow.free` says whether the last fit refined the parameter, and `held_because` says why a parameter cannot move:

```python
import rietx as rx
from rietx.examples import examples_dir

structure = rx.Structure.from_cif(examples_dir() / "fluorapatite.cif")
ref = rx.Refinement(structure, rx.Instrument.bragg_brentano(radiation="CuKa"))
ref.set_vary("phases.0.cell.*", False)
rows = {row.path: row for row in ref.parameters()}
assert rows["phases.0.cell.a"].vary is False
assert rows["phases.0.cell.a"].held_because.startswith("fixed by its refine setting")
assert rows["phases.0.cell.b"].held_because == "tied: = 1·phases.0.cell.a"
```

When several reasons apply, `held_because` gives the one that wins.
The space group outranks the setting, and the setting outranks a plan.
So `b` still reads as tied to `a`, which no setting can change.
A fixed parameter stays `refinable`, because you can change its setting.

## Fix a parameter across a series

A sequential refinement builds a new `Refinement` for each pattern.
To fix a parameter in every pattern, call `set_vary` inside the function you pass as `SequentialRefinement.fit`'s `constrain` argument.
rietx calls it with each pattern's index and its `Refinement` before that pattern's fit.

<!-- api-doc: no-exec — it needs a list of patterns to fit -->
```python
def constrain(index, ref):
    ref.set_vary("phases.0.cell.*", False)

series = rx.SequentialRefinement(structure, instrument)
result = series.fit(patterns, plan="mccusker_default", constrain=constrain)
```

## See also

- [About a fit](../concepts/fit.md) describes the plan, its stages and the other reasons a parameter stays fixed.
- [About correlations and esds](../concepts/correlations.md) explains when fixing a parameter is the right answer to a correlation.
