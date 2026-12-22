# Background models

This page gives the fields of each model `Instrument.background` can hold.

Four models describe the curve under the peaks.
The choice is about what the background is allowed to imitate.
[Background](../concepts/parameters.md#background) explains why a background flexible enough to follow the peaks biases the displacement parameters and the scales.

`Instrument.background` is a union discriminated on `kind`.
`BackgroundChebyshev.kind`, `BackgroundPSpline.kind`, `BackgroundFixedPlusChebyshev.kind` and `BackgroundManual.kind` make a saved instrument come back as the model it was.

## Chebyshev polynomial

`BackgroundChebyshev` is a shifted Chebyshev polynomial over the fitted range.
`BackgroundChebyshev.coefficients` is a list of parameters, four zeros by default.
`BackgroundChebyshev.with_terms` builds n of them.
`rietx.background.select_chebyshev_order` chooses the number of terms for a pattern by BIC.

## P-spline

`BackgroundPSpline` is a cubic spline co-refined with the structure under the second-difference penalty of {eq}`bg-penalty`.

| Field | Type | Default | Meaning |
|---|---|---|---|
| `BackgroundPSpline.breakpoints` | `list[float]` | required | the knots in 2θ, at least two, strictly increasing |
| `BackgroundPSpline.coefficients` | `list[Parameter]` | required | exactly `len(breakpoints) + 2` of them, for the clamped cubic basis |
| `BackgroundPSpline.lambda_smooth` | `float` | 1.0, ≥ 0 | the penalty weight, a pure number against the data's own weight per coefficient |
| `BackgroundPSpline.lambda_units` | `"dimensionless"` or `"intensity"` | `"dimensionless"` | `"intensity"` restores the rows of 1.5 and earlier, whose λ moved with the intensity unit |
| `BackgroundPSpline.air_scatter` | `Parameter` or `None` | `None` | the scale of an additive 1/2θ term for the low-angle air-scatter rise |

One `lambda_smooth` means the same stiffness in counts, in a normalised unit and at any step size.
It does not make the penalty's cost independent of the counts: on a well-counted pattern with a broad hump, the default of 1 can be stiffer than the data supports ([What the pure number leaves to the counts](../theory/background.md#what-the-pure-number-leaves-to-the-counts)).

The air term is absent unless you declare it, for example with `Parameter(value=1e-3, min=0.0)`, or `auto_background` does.
`auto_background` declares it only when the pattern diagnostics report the rise.
Absent, it has no parameter name, so no plan can free it.
A P-spline fit without it reports [`AIR_SCATTER_UNDECLARED`](diagnostics-corrections.md#air_scatter_undeclared) when its own residual says the term would have lowered χ².

`BackgroundPSpline.for_range` builds uniform knots over a 2θ range, about `knot_step_deg` apart (default 5°), with no air term.

```python
from rietx.schemas.instrument import BackgroundPSpline

bkg = BackgroundPSpline.for_range(2.0, 40.0, knot_step_deg=5.0)
assert len(bkg.coefficients) == len(bkg.breakpoints) + 2
```

`auto_background` sizes a model to a pattern.
It takes the knot spacing from the amorphous-hump score, and adds the air term only where the diagnostics ask for it.
With `kind="chebyshev"` it gives a polynomial whose order BIC chose.
It returns a `BackgroundChoice`, which carries the model and the scores each choice was made on.
Assign `BackgroundChoice.background` to `Instrument.background`, as in `ins.background = rx.auto_background(data).background`.
Before 1.10 the call returned the model alone.

| Field | Meaning |
|---|---|
| `BackgroundChoice.background` | the model, a P-spline or a Chebyshev |
| `BackgroundChoice.kind` | `"pspline"` or `"chebyshev"` |
| `BackgroundChoice.amorphous_hump_score`, `BackgroundChoice.hump_trigger` | the score the knot spacing was chosen on, and the trigger above which the knots are 3° apart rather than 8° |
| `BackgroundChoice.knot_step_deg` | the knot spacing chosen, in degrees 2θ |
| `BackgroundChoice.air_scatter_gain`, `BackgroundChoice.air_scatter_trigger` | the score the 1/(2θ) term was chosen on, and the trigger above which it is declared |
| `BackgroundChoice.air_scatter` | whether the model carries the 1/(2θ) term |
| `BackgroundChoice.selection` | the Chebyshev order scan: every order tried, with its BIC and Durbin-Watson d, and whether d reached the stop |
| `BackgroundChoice.seed_level` | the count every coefficient starts at under `seed=True` |

A field the kind made no choice on is `None`: the P-spline fields on a Chebyshev, `selection` on a P-spline, and `seed_level` without `seed=True`.

The order scan is a `BackgroundSelection`, the same object `rietx.background.select_chebyshev_order` returns.

| Field | Meaning |
|---|---|
| `BackgroundSelection.method` | `"chebyshev_order"`, or `"arpls_lambda"` from `rietx.background.select_arpls_lambda` |
| `BackgroundSelection.selected` | the order chosen, the minimum-BIC order of the scan |
| `BackgroundSelection.n_masked_channels` | the background channels the scan scored, after the peaks were masked |
| `BackgroundSelection.scores` | one `CandidateScore` per order tried: `CandidateScore.complexity` (the order), `CandidateScore.bic` and `CandidateScore.durbin_watson` |
| `BackgroundSelection.stopped_by_whiteness` | whether Durbin-Watson d reached the stop, 1.8, and ended the scan |
| `BackgroundSelection.diagnostics` | `BACKGROUND_ORDER_AT_CAP` when the order is the scan's cap rather than a choice; on an arPLS scan, `BACKGROUND_SMOOTHING_AT_FLEXIBLE_END` when no strength reached the floor and the grid's most flexible end came back |

## Fixed curve plus Chebyshev

`BackgroundFixedPlusChebyshev` holds a fixed curve in the model and refines a polynomial on top of it.
The curve is normally a measured blank.
An estimated curve can be held the same way, but this is not recommended. SNIP is the measured case: a held SNIP curve takes intensity from the tails of the reflections and biases Biso high, and the background-absorption screen cannot see a held curve.
Holding it in the model keeps the counting statistics intact, where subtracting it would not.

| Field | Type | Default | Meaning |
|---|---|---|---|
| `BackgroundFixedPlusChebyshev.fixed_two_theta` | `list[float]` | required | the curve's 2θ values |
| `BackgroundFixedPlusChebyshev.fixed_intensity` | `list[float]` | required | the curve, one value per 2θ |
| `BackgroundFixedPlusChebyshev.fixed_sigma` | `list[float]` or `None` | `None` | the curve's own esds, non-negative; `None` claims nothing |
| `BackgroundFixedPlusChebyshev.fixed_source` | `str` or `None` | `None` | where the curve came from, free text |
| `BackgroundFixedPlusChebyshev.scale` | `Parameter` | 1.0, ≥ 0 | a multiplier on the curve as stored |
| `BackgroundFixedPlusChebyshev.chebyshev` | `BackgroundChebyshev` | four terms | the refinable polynomial on top |

`BackgroundFixedPlusChebyshev.from_pattern` builds the model from a blank read with `read_pattern`.
It takes `n_terms` (default 4), `vary_scale` (default `None`), `scale` (default 1.0) and `source`.
It carries the blank's own σ where the file had one, and leaves out channels in the blank's own excluded regions.
[How to use a measured blank as the background](../guides/blank.md) is the procedure.

With `fixed_sigma` set, each channel's weight becomes σ² + s²·σ<sub>f</sub>², with s the scale, {eq}`bg-measured-weight`.
The weight then depends on the scale, so Rwp is not comparable between fits that declare different scales.
Compare a scan of scales under one σ.

`fixed_source` separates a measurement from an estimate for anything that reads the model back.
The CIF export calls the background measured only when it is set.

A scale at its floor of 0 comes back as [`FLOOR_HIT`](diagnostics-refinement.md#floor_hit).
A fitted channel outside the curve's 2θ range, by more than about one of its steps, is refused, naming both ranges.
Crop the fit range, or supply a curve that covers it.
A curve of fewer than two points, or one whose 2θ values decrease, is refused when the model compiles.

## Manual background

`BackgroundManual` is a manual background: a curve drawn through points you place on the pattern, with a height at each point.
The curve passes through every height, so the heights are what the fit refines.
[A manual background](../theory/background.md#a-manual-background) gives the curves and why a placed point should be refined.

| Field | Type | Default | Meaning |
|---|---|---|---|
| `BackgroundManual.two_theta` | `list[float]` | required | each point's 2θ in degrees, at least two, strictly increasing |
| `BackgroundManual.heights` | `list[Parameter]` | required | one height per point, in intensity units; paths `instrument.background.h0`, `h1`, … |
| `BackgroundManual.curve` | `"cubic"` or `"linear"` | `"cubic"` | the natural cubic spline through the heights, or straight lines between neighbouring points |

`BackgroundManual.from_points` builds one from positions and heights in any order, sorted by 2θ, with every height undecided (`vary=None`).
Every preset plan refines them.
A fit that names no plan stops and asks, so pass `vary=True` for one.
A point placed in the GUI arrives ticked.
The points must cover the fitted range: a channel outside them is refused at the fit rather than extrapolated.
A time-of-flight bank refuses a manual background, because it has no 2θ axis to place the points on.

```python
import rietx as rx

bkg = rx.BackgroundManual.from_points([10.0, 30.0, 50.0], [120.0, 100.0, 95.0])
assert [p.vary for p in bkg.heights] == [None, None, None]
assert bkg.curve == "cubic"
```

To fix a height you trust, set it fixed: `ref.set_vary("instrument.background.h2", False)`, which `ref.hold` also does.
Adding or deleting a point renumbers the heights after it.
A fix is the height's own setting, so it moves with its point, and `Refinement.edit` moves each tie and free path to its point's new number, a point told by its 2θ.
The report names every held height (`BACKGROUND_POINTS_HELD`), since the background-absorption screen cannot see one.
It warns where a held point sits above the data (`BACKGROUND_POINT_ABOVE_DATA`).
