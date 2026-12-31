(guide-next)=
# How to choose the next parameter to free

Call `Refinement.suggest` after a stage to see which fixed parameters the data respond to.
Free one only if it describes something plausible for your specimen or instrument.
Then measure the move with `rietx.report.compare_freed` against a re-solved copy of the fit.

`suggest` scores only the parameters already in the model, and it cannot judge what one means.
A missing phase or an undeclared effect never appears in its list, and the parameter that best absorbs the misfit can lead it.

`suggest` changes nothing.
It scores copies of the model and records no history node.

## Ask after a stage

This runs two stages by hand on the GSAS-II tutorial fluorapatite pattern that ships with rietx, then asks which held parameter to free:

```{literalinclude} ../../../examples/guides/next.py
:language: python
:start-after: "# guide: start"
:end-before: "# guide: end"
```

<!-- output of examples/guides/next.py -->
```text
noise floor 693 | best: None
instrument.profile.x, phases.0.lor_size       gain   320370  dBIC   +783  resolved False
instrument.profile.y, phases.0.lor_strain     gain   187880  dBIC   +329  resolved False
instrument.profile.w                          gain   156360  dBIC   +263  resolved True
phases.0.gauss_size, instrument.profile.v     gain   128990  dBIC   +200  resolved False
instrument.geometry.axial_sl, instrument.geometry.axial_hl gain    88950  dBIC   +126  resolved False
```

Each group's `gain` is the fall in χ² that freeing the group would give, predicted from the derivatives at the current values.
Read each group in this order:

1. `gain` against `noise_floor`.
   Only groups above the floor are listed.
   The floor is {{ SUGGEST_MIN_GAIN }} times χ²/ν, or {{ SUGGEST_MIN_GAIN }} when χ²/ν is below 1: the 3σ point for one parameter.
2. `resolved`.
   A group of two holds parameters whose effects on the pattern the data cannot tell apart.
   Here each instrument width pairs with the sample width of the same shape, Lorentzian with Lorentzian and Gaussian with Gaussian.
   The two axial-divergence ratios pair with each other.
   `best_or_none()` returns `None` when the top group is such a tie, or when its `delta_bic` (the next item) is not positive.
3. `delta_bic`, the change in the Bayesian information criterion.
   It weighs the gain against one more parameter at this pattern's effective number of observations, and a positive value favours freeing.
   The [theory chapter](../theory/estimation.md#which-parameter-to-free-next) derives it.

The data cannot settle a tie, so settle it by protocol.
Without a calibration on a standard, the widths belong to the instrument.
With an instrument profile loaded from a standard, free the sample's widths instead.

## Free the group and ask again

This frees the instrument widths and asks again:

```{literalinclude} ../../../examples/guides/next.py
:language: python
:start-after: "# guide: profile start"
:end-before: "# guide: profile end"
```

<!-- output of examples/guides/next.py -->
```text
instrument.geometry.axial_sl        gain 1385  dBIC +108.9
instrument.geometry.axial_hl        gain 1141  dBIC +87.7
instrument.source.lines.1.weight    gain  475  dBIC +31.5
```

The gain says how far a parameter can move χ², and nothing about whether it should move.
Toby makes the same point about ranking by derivatives, with an example where the largest derivative is an instrument width and the broadening belongs to the sample {cite}`toby2024`.
`axial_sl` and `axial_hl` are the two axial-divergence ratios, held at 0 by this instrument.
A ratio on 0 is scored from where a stage freeing it would start, here 0.02 for S/L and 0.01 for H/L, so its `seeded` is true and `seed_value` says from where.
The start is lower where the asymmetric tail would be longer than the peaks are wide, as in the first ranking above.
The two describe one asymmetry, so free one and ask again before freeing the other.
`instrument.source.lines.1.weight` is the intensity of the Cu Kα2 line relative to Kα1, held at 0.5.

## Narrow the question

`include` and `exclude` take dot-path patterns, so `suggest` scores only the parameters you would consider freeing.
The structure declared extinction at the start, so it is among them: an undeclared correction has no parameter to score.

```{literalinclude} ../../../examples/guides/next.py
:language: python
:start-after: "# guide: narrow start"
:end-before: "# guide: narrow end"
```

<!-- output of examples/guides/next.py -->
```text
no separable held parameter's predicted gain clears the noise floor; the largest below it is Δχ² 25 for phases.0.atoms.O7.biso (24 candidate(s) evaluated, 4 non-separable from the free set, 0 without leverage, 1 held back by a bound; noise floor 25.31)
```

Nothing clears the noise floor: the one Biso left falls a little under it, so the summary names it and `groups` is empty.
An empty ranking does not say that the fit is finished.
Each gain is predicted from one linear step at the current values, and the candidates the free parameters can imitate are counted and not ranked.
`best_or_none()` returns `None` for the same reason: it names a parameter only when the top group clears the floor, is resolved and has a positive `delta_bic`.
It never names `instrument.polarization`, because the beam optics fix that fraction: set it from them and fix it, and the next ranking leaves it out.
Where a group does clear the floor, it reads `delta_bic` on the top group only, and a lower group that ΔBIC admits is yours to weigh from `groups`.

The candidate held back by a bound is extinction.
It sits on its lower bound of 0 and the data push it below 0, so no value it can take moves χ².
`suggest` scores each candidate by the gain it can reach inside its bounds, so extinction scores 0 and is listed in `bound_limited`.
Its `gain_unbounded` of 106.3 is the gain it would have if it could go negative.

The four non-separable candidates are the sample widths, which the free instrument widths already cover.

## Measure the move

Measure on two branches of one history node: one solves again with nothing new free, and the other also frees the candidate.
First, the re-solve:

```{literalinclude} ../../../examples/guides/next.py
:language: python
:start-after: "# guide: again start"
:end-before: "# guide: again end"
```

<!-- output of examples/guides/next.py -->
```text
Rwp before 0.0940, after re-solving 0.0940
```

The re-solve does not move the fit here.
Each stage fixes its peak windows at the values it starts from, and the `profile` stage started from narrower peaks than it ended with.
Its windows dropped 4.4 % of the intensity at its first answer, so the stage already solved once more on windows sized there.
`StageResult.window_refit_loss` records that figure.
A stage that declares its own margin (`Stage.window_slack_deg=1.0`) is never re-solved, and that one ends at Rwp 0.0947.

Then free the Kα2 weight on a branch of the re-solved fit, and compare:

```{literalinclude} ../../../examples/guides/next.py
:language: python
:start-after: "# guide: compare start"
:end-before: "# guide: compare end"
```

<!-- output of examples/guides/next.py -->
```text
instrument.source.lines.1.weight: 0.5 -> 0.464(6), t = -6.0
dBIC +30.5 at N_eff 1295 (raw N: +159)
```

`t_ratio` is how far the parameter moved from where it was held, in its own esds.
`delta_bic` is the measured counterpart of the prediction, positive here.
The raw-N figure counts every channel as an independent observation and overstates the evidence, because neighbouring residuals in a powder pattern are correlated.

Whether to keep the parameter is still your decision.
The data ask for a Kα2 line 7 % weaker than the nominal half.
A line weight can also absorb a peak asymmetry the model lacks, and `suggest` ranked the two axial-divergence ratios above it.
Free one of them on the same re-solved branch and compare the two `delta_bic` values before keeping either.

```{warning}
Compare against the re-solved branch, never against the fit as the stage left it.
A fit that a re-solve would still move carries that gain into any candidate freed on it.
Here the `profile` stage had already re-solved, so extinction scored ΔBIC −7 on either branch and stayed on its floor at 0.
```

The full script is `examples/guides/next.py`.

## The same answer elsewhere

Pass `report=ref.report()` to `suggest` to mark each candidate with the Layer 2 action that names the same parameters, in `ParameterCandidate.action_kind`.
Layer 2 reads the shape of the residual, so the two agreeing is stronger evidence than either alone.

## See also

- [How to run a plan one stage at a time](stage.md) runs the stages this guide pauses between.
- [How to keep a parameter fixed whatever the plan frees](hold.md) keeps a refused candidate out of later stages.
- [About the report](../concepts/report.md) describes the three layers.
