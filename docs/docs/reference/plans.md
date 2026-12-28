# Plan presets

A plan preset is a named list of stages, and this page draws each one from the plan objects rietx runs.

A stage frees the parameters its globs match.
Staging is cumulative, so each stage refines with every earlier stage's parameters still free.
Pass a preset by name, as `fit(plan="instrument_calibrate")`, or build one with `RefinementPlan` and edit its `stages` list.

Release 1.15 renamed two presets.
`lab_calibrate` runs `instrument_calibrate` and warns.
`lab_sample_refine` raises, naming `sample_refine`.

```{include} ../_generated/plans.md
```
