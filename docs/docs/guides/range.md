(guide-range)=
# How to limit the fit range or leave out a region

Pass a range to `Refinement.fit` to fit one stretch of the pattern, and set `PatternData.excluded_regions` to leave intervals inside it out.

Both leave the measured points in the pattern, and both include their end points.
Excluded regions are in the pattern's own abscissa unit: degrees 2θ on a scan, µs on a time-of-flight bank.
The range has one keyword per unit:

| Keyword | Unit | Taken on |
|---|---|---|
| `two_theta_limits` | degrees 2θ | a scan |
| `tof_limits` | µs | a time-of-flight bank |
| `d_limits` | Å | either |

Pass one of them.
The keyword of the other axis is refused before the fit starts, and the message gives the pattern's own range.
So is a range that lies outside the pattern.

## Set the range and exclude a region

This fit uses the GSAS-II tutorial fluorapatite pattern that ships with rietx, which runs from 15° to 130.04° 2θ in 0.02° steps.
It fits 20° to 120° and leaves out 30° to 31°.
Nothing at 30-31° needs excluding in this pattern.
The interval stands in for a sample-holder line or a dead detector strip in yours.

```{literalinclude} ../../../examples/guides/range.py
:language: python
:start-after: "# guide: start"
:end-before: "# guide: end"
```

<!-- output of examples/guides/range.py -->
```text
5753 channels in the file
4950 channels fitted
20.0 to 120.0
```

The range holds 5001 channels, and the excluded degree holds 51 of them.
The result's arrays, such as `RefinementResult.two_theta`, hold only the channels the fit used, and every statistic counts only those.

`excluded_regions` takes a list of `(low, high)` pairs, in degrees on this scan.
An interval written high to low, or with equal ends, is refused with a `ValidationError`.
A range written high to low is refused too.

To see where a pattern's signal stops, plot it before the fit with `data.plot()`.
[How to check a pattern before fitting](check.md) says what to look for.

## Give the range in d-spacing

`d_limits=(1.0, 3.0)` keeps the channels between 1 Å and 3 Å.
rietx turns the two limits into degrees or µs once, when the fit starts.
The range does not move as that fit refines the calibration.
A second `fit` with the same `d_limits` turns them again, with the calibration the first one reached.
The history and `RefinementResult.fit_range` record the degrees or µs it became.

On a scan, the angle is Bragg's law at the primary wavelength, with no zero shift.
On a bank, the flight time is the bank's calibration, `tzero` included.
A joint fit takes one `d_limits` for all its patterns, whichever axis each is on.

## Know which calls keep the range

`fit` never reuses an earlier range.
Called without one, it fits the whole pattern.
`Refinement.run_stage` called without one uses the range of the last fit or stage.

Each history node records the range its stage ran over and the regions it left out.
`rietx.replay` recomputes a node over both, whatever the pattern you pass excludes now:

```{literalinclude} ../../../examples/guides/range.py
:language: python
:start-after: "# guide: replay start"
:end-before: "# guide: replay end"
```

<!-- output of examples/guides/range.py -->
```text
4950 channels in the replay
```

The replay still covers 20° to 120° and leaves out the same 51 channels.
A node written by rietx 1.14 or earlier does not record its regions, so its replay takes the pattern's.
Where that changes the channels, the result carries `HISTORY_OTHER_CHANNELS`.

`Refinement.checkout` restores the node's range for the next `run_stage`.
It leaves the pattern you hold as it is, so set `excluded_regions` yourself before a new fit.
In a project it sets both, as the last section describes.

## Cut the pattern instead

`PatternData.crop(low, high)` returns a new, shorter pattern, and keeps the excluded regions.
Use it to hand a smaller pattern to a tool that reads the whole thing.
For a fit, prefer the range: the pattern stays the file you measured.

## Set them in a project

A project stores both settings in its `project.json`, and its `fit` and `run_stage` use them.
Give them to `Project.create`, or change them afterwards with `Project.set_excluded_regions` and an assignment to `project.doc.two_theta_limits`.
`Project.fitted_mask` returns which channels the next run fits, one value per channel:

```{literalinclude} ../../../examples/guides/range.py
:language: python
:start-after: "# guide: project start"
:end-before: "# guide: project end"
```

<!-- output of examples/guides/range.py -->
```text
4950 channels the next run fits
5751 channels after the change
```

Going back to a node puts back the settings it was made under.
`project.refinement.checkout` sets the project's excluded regions, range and mode to the node's, and the next `fit` or `run_stage` uses them.
A warning says what changed, such as `Excluded regions put back: none.`
The project's plan stays as it is.
A node written by rietx 1.14 or earlier leaves the project's regions, and the warning says that.

`save` writes the settings to `project.json`.
The history needs no save, because it is written as each stage runs.
In the GUI, the Pattern graph's view menu sets the same two fields ([The fitted range and excluded regions](../reference/gui-guide.md#the-fitted-range-and-excluded-regions)).

The full script is `examples/guides/range.py`.

## See also

- [About a project](../concepts/project.md) describes what `project.json` and the history each hold.
