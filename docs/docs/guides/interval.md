(guide-interval)=
# How to quote a parameter that ended on its bound

Call `Refinement.profile_interval` with the pattern and the parameter's path, and quote the interval it returns instead of the value ± esd.

A value on its bound is not a measurement, and value ± esd reaches into values the bound forbids.
A profile interval is read off the data's χ² instead: it pins the parameter at a value, refits everything else the fit freed, and finds where χ² has risen by a threshold.

## Find the rows on a bound

This runs `mccusker_structural` on the fluorapatite pattern that ships with rietx.
The phase declares extinction, so the plan's extinction stage frees the Sabine extinction coefficient, in µm²:

```{literalinclude} ../../../examples/guides/interval.py
:language: python
:start-after: "# guide: start"
:end-before: "# guide: end"
```

<!-- output of examples/guides/interval.py -->
```text
phases.0.extinction  0.000 ± 1.958  at_bound True
```

`RefinedParameter.at_bound` is `True` for a row the fit stopped against a bound with the data still pushing outward.
The same rows appear in the `FLOOR_HIT` diagnostic for a floor at 0, and in `BOUND_HIT` for any other bound.
`at_bound` is `None` on a tied row, which is never tested.

## Profile the row

```{literalinclude} ../../../examples/guides/interval.py
:language: python
:start-after: "# guide: interval start"
:end-before: "# guide: interval end"
```

<!-- output of examples/guides/interval.py -->
```text
one-sided True: 0.000 to 0.736
```

A row on its bound gets a one-sided interval: the bound is one end, and the other is where χ² has risen by 2.71 × χ²<sub>red</sub> × f², with f the fit's `Statistics.esd_inflation`.
At 95 %, read this one as "extinction is below 0.736 µm²", mosaic blocks no larger than about 0.9 µm.
A one-sided bound read from the esd would reach 1.645 × 1.958 = 3.2 µm², more than four times as far.
The data push extinction below 0, so χ² rises from the floor faster than the esd assumes.

`interval.lower_stop` and `interval.upper_stop` say why each end is where it is: `"bound"` for the parameter's own limit or the one its ties leave it, `"threshold"` for the χ² rise.
A side that ran out of refits stops on `"refits"`, one whose refit failed on `"error"`, and either end is then `None` rather than a guess.

## Profile a row away from its bounds

The same call on a row inside its bounds gives a two-sided interval, at 3.84 × χ²<sub>red</sub> × f² on each side.
Here it is on the Biso of Ca1:

```{literalinclude} ../../../examples/guides/interval.py
:language: python
:start-after: "# guide: biso start"
:end-before: "# guide: biso end"
```

<!-- output of examples/guides/interval.py -->
```text
0.479 ± 0.060  one-sided False: 0.368 to 0.593
```

The ends are 1.8 esd below the value and 1.9 esd above it.
Where χ² is a parabola in the parameter they would both be 1.96 esd, so here the esd is a fair summary and the interval adds little.
Profile a row away from its bounds when it is strongly correlated with a row that is on one: the bound can stop it on one side.

## Profile a joint fit

`JointRefinement.profile_interval` takes the list of patterns the fit had and refits all of them at each pinned value.
This is the oxygen B of the corundum pair from [the scan guide](scan.md), an X-ray and a neutron pattern of one structure:

```{literalinclude} ../../../examples/guides/interval.py
:language: python
:start-after: "# guide: joint start"
:end-before: "# guide: joint end"
```

<!-- output of examples/guides/interval.py -->
```text
0.333 ± 0.017  0.299 to 0.367  20 refits
```

Name the row as the result prints it.
A shared parameter has a bare path, and one pattern's own starts with `pattern.{h}.`, as in `pattern.1.instrument.zero_shift`.
χ² here is the sum over the patterns, each one's own times its `weights` entry, and χ²<sub>red</sub> is that of the sum.
The serial-correlation factor f is read over every pattern's Δ/σ, without the weights.

We measured how often the 95 % interval holds the true value on simulated X-ray and neutron patterns of rutile, 100 noise draws a row.
The first column is the mean over five parameters away from any bound: the cell a, the oxygen B and x, and each pattern's zero shift.
The second column is a Lorentzian size width whose true value is its floor of 0.

| Case | Away from a bound | On its floor |
|---|---|---|
| σ right, unit weights | 97 % | 100 % |
| X-ray σ stated at half its size | 99 % | 100 % |
| The same, with `weights=[0.25, 1]` | 98 % | 100 % |
| σ right, `weights=[1, 4]` | 92 % | 99 % |

The first row is above 95 % because f was 1.12 here, which widens every esd and interval.
One χ²<sub>red</sub> × f² scales the whole sum, so the interval is off where one pattern's σ is misstated and the other's is not, or where `weights` upsets a right balance.
In the last row the oxygen x fell to 86 %.
The joint esd is off by the same ratio ([An interval from a joint fit](../theory/esds.md#an-interval-from-a-joint-fit)).
Before you quote either one, multiply each pattern's own χ²<sub>red</sub>, in `RefinementResult.patterns`, by its weight: the two hold where the products agree.

A two-sided interval took 20 refits and about 1 s for that pair, with 2,500 and 1,500 points and 14 free parameters on a Windows desktop.

## Choose the level and the effort

`level` sets the confidence level, 0.95 by default, and moves both thresholds.
`max_refits` caps the refits on each side, {{ PARAMETER_INTERVAL_MAX_REFITS }} by default.
Each side steps outward by 1, 2, 4, … esd until χ² passes the threshold, then solves for the end to a thousandth of an esd.
Where the first step already passes the threshold, the esd was far too large to step in, and the side steps back in until a probe lands inside.
A moment's modulus on its dead column at m = 0 is the usual case: an esd of 1e4 μ<sub>B</sub> against an end near 0.06 μ<sub>B</sub>.
Every refit keeps the fit's own free set, so a parameter the fit held is not freed by a pinned value.
It also runs on the fit's own peak windows and with the settings of its last stage, such as the restraint weight, so its χ² can be compared with the fit's.
`interval.n_refits` counts the refits, and `interval.points` holds each pinned value with its χ².
To stop a long search from another thread, pass a `CancelToken` as `cancel`: the search raises `RefinementCancelled` and the fit stays as it was.

Every refit runs on a branch of the history, or on a copy of the tables for a joint fit, which keeps no history.
The working models, `Refinement.result_` and the history's head are left as the fit left them.

The path must have been free in the last fit.
A tied, locked or fixed path is refused, and the message says which.

`interval.fit_is_minimum` is `False` when one of the refits found a lower χ² than the fit itself.
The fit then stopped short of its minimum along that parameter, and ends measured from it are too wide.
Run the last stage again and profile the new result.

## See also

- [Esds and intervals](../theory/esds.md) derives the esd and the Bérar-Lelann inflation f.
- [How to choose the next parameter to free](next.md) shows how a row on its floor can still score as a candidate.
