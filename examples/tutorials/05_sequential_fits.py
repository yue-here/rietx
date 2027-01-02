# %% [markdown]
# # Sequential fits
#
# An in-situ experiment measures one specimen many times while something changes, such as temperature, time, pressure or gas.
# rietx fits such a series pattern by pattern, and starts each fit from the answer before it.
# We load a synthetic heating ramp from files, fit it and grade the result against the truth.
# Then we break one pattern twice to see what the series reports.
# By the end you can load and fit a series, read a parameter's trajectory, and check that the trajectory does not depend on the fitting order.
#
# *Written by Claude Code, Anthropic's coding agent, for the rietx project.*
#
# **You need** rietx 1.10 or later, which the next cell installs.
# Notebook 02 introduces plans and a single refinement.
#
# **The data** is made in the notebook: seven LaB₆ patterns on a synchrotron capillary instrument, each computed with [`predict`](https://rietx.org/docs/stable/reference/refinement.html#entry-points) and given Poisson noise.
#
# **Runtime** is under 30 seconds on a laptop.

# %%
# %pip install rietx

# %% [markdown]
# ## A synthetic heating ramp
#
# Write LaB₆'s structure to a CIF and read it back.

# %%
import csv
import re
import tempfile
from pathlib import Path

import numpy as np

import rietx as rx

work = Path(tempfile.mkdtemp())
cif = work / "LaB6.cif"
cif.write_text(
    "data_LaB6\n_space_group_name_H-M_alt 'P m -3 m'\n"
    "_cell_length_a 4.1566\n_cell_length_b 4.1566\n_cell_length_c 4.1566\n"
    "_cell_angle_alpha 90\n_cell_angle_beta 90\n_cell_angle_gamma 90\n"
    "loop_\n_atom_site_label\n_atom_site_type_symbol\n_atom_site_fract_x\n"
    "_atom_site_fract_y\n_atom_site_fract_z\n_atom_site_B_iso_or_equiv\n"
    "La1 La 0 0 0 0.4\n"
    "B1  B  0.1996 0.5 0.5 0.4\n",
    encoding="utf-8",
)
lab6 = rx.Structure.from_cif(cif)

# %% [markdown]
# The ramp runs from 300 K to 900 K in steps of 100 K.
# The lattice parameter a grows by 5 × 10⁻⁶ of its 300 K length per kelvin, which is 0.05 % a step.
# `TRUE_A` holds the edge each pattern is made with.

# %%
TEMPERATURES = [300, 400, 500, 600, 700, 800, 900]
A0 = 4.1566  # Å, the lattice parameter a at 300 K
EXPANSION = 5e-6  # per K
TRUE_A = [A0 * (1 + EXPANSION * (t - 300)) for t in TEMPERATURES]

# %% [markdown]
# Next, the instrument every pattern is measured on, with a zero shift and a three-term background.

# %%
true_instrument = rx.Instrument.debye_scherrer(wavelength=0.4139)
true_instrument.zero_shift.value = 0.008
true_instrument.profile.w.value = 2.5e-4
true_instrument.background = rx.BackgroundChebyshev.with_terms(3)
true_instrument.background.coefficients[0].value = 40.0
true_instrument.background.coefficients[1].value = -6.0
true_instrument.background.coefficients[2].value = 1.5

# %% [markdown]
# `simulate` makes one pattern at a given lattice parameter a: `predict` computes it, and Poisson counts are drawn from it.
# It stays a function because the ramp calls it once a pattern, and the last two sections call it again.

# %%
two_theta = np.arange(3.0, 24.0, 0.005)


def simulate(a, seed):
    specimen = lab6.model_copy(deep=True)
    for edge in "abc":
        getattr(specimen.phases[0].cell, edge).value = a
    specimen.phases[0].scale.value = 5e-4
    y = rx.Refinement(specimen, true_instrument).predict(two_theta)
    rng = np.random.default_rng(seed)
    counts = rng.poisson(np.maximum(y, 1.0)).astype(float)
    return rx.PatternData(two_theta=two_theta, intensity=counts)


patterns = [simulate(a, seed=11 + k) for k, a in enumerate(TRUE_A)]
patterns[0]

# %% [markdown]
# ## Load a series from files
#
# To rietx a series is an ordinary Python list of [`PatternData`](https://rietx.org/docs/stable/reference/data.html#pattern), in the order to fit them.
# A real series arrives as a folder of files, so the work is putting them in that order with the right temperatures.
# Write the synthetic patterns out as an instrument might: numbered by scan from 8, with the temperatures in a separate log.

# %%
folder = work / "ramp"
folder.mkdir()
for scan, pattern in enumerate(patterns, start=8):
    np.savetxt(
        folder / f"scan{scan}.xy",
        np.column_stack([pattern.two_theta, pattern.intensity]),
        fmt="%.4f %.0f",
        encoding="utf-8",
    )
log = "scan,temperature_K\n" + "".join(
    f"{scan},{t}\n" for scan, t in enumerate(TEMPERATURES, start=8)
)
(folder / "temperatures.csv").write_text(log, encoding="utf-8")

sorted(path.name for path in folder.glob("*.xy"))

# %% [markdown]
# Sorted as text, `scan10` comes before `scan8`, because names compare character by character.
# Sort on the number in the name instead, and look each temperature up in the log rather than assuming the order.

# %%
files = sorted(
    folder.glob("*.xy"),
    key=lambda path: int(re.search(r"\d+", path.stem).group()),
)
with open(folder / "temperatures.csv", encoding="utf-8", newline="") as handle:
    temperature_of = {
        f"scan{row['scan']}": float(row["temperature_K"])
        for row in csv.DictReader(handle)
    }

loaded = [rx.read_pattern(path) for path in files]
loaded_x = [temperature_of[path.stem] for path in files]
scans = [path.stem for path in files]
dict(zip(scans, loaded_x))

# %% [markdown]
# Print the names and their temperatures once like this before fitting.
#
# Other naming conventions need only a different sort key.
# When the temperature is in the file name, read it with a regular expression and sort on it.

# %%
names = ["LaB6_1000K.xye", "LaB6_300K.xye", "LaB6_650.5K.xye"]
sorted(names, key=lambda name: float(re.search(r"([\d.]+)K", name).group(1)))

# %% [markdown]
# One of rietx's readers takes each scan's temperature from the file header.
# [Read the temperatures from your files](https://rietx.org/docs/stable/guides/series.html#read-the-temperatures-from-your-files) names it.
#
# ## The starting model
#
# Start from what you would have before the first fit: the cell 0.1 % too large and no zero shift.
# The width term W is 50 % too large, so the peaks start about 20 % too wide.

# %%
structure = lab6.model_copy(deep=True)
for edge in "abc":
    getattr(structure.phases[0].cell, edge).value = A0 * 1.001
instrument = rx.Instrument.debye_scherrer(wavelength=0.4139)
instrument.profile.w.value = 2.5e-4 * 1.5
instrument.background = rx.BackgroundChebyshev.with_terms(3)

# %% [markdown]
# [`refine_sequential`](https://rietx.org/docs/stable/reference/series.html#entry-points) works on copies of the two, so the same pair starts every series in this notebook.
#
# ## Fit the series
#
# `refine_sequential` fits the patterns in list order, and starts each fit from the parameters the previous one finished with.
# [`x`](https://rietx.org/docs/stable/reference/series.html#series-coordinate) places each pattern on the series axis, and `labels` names it.
#
# [`carry`](https://rietx.org/docs/stable/reference/series.html#carried-parameters) says which parameters pass along the chain.
# It is a list of [parameter-path globs](https://rietx.org/docs/stable/reference/parameter-table.html#names), as in a plan's stages.
# A parameter that matches one starts each fit from the previous fit's value, and any other restarts from the starting model on every pattern.
# `["*"]` carries everything and is the default, written out here.
# `carry=["phases.*", "instrument.zero_shift"]` would restart the background and the peak widths on every pattern.
# Each fit runs the [`mccusker_default`](https://rietx.org/docs/stable/reference/plans.html#mccusker-default) plan, which refines the instrument on every pattern, since this notebook measures no standard.
# On a calibrated instrument, use the route in [How to fit a temperature series](https://rietx.org/docs/stable/guides/series.html).

# %%
series = rx.refine_sequential(
    loaded,
    structure,
    instrument,
    carry=["*"],
    plan="mccusker_default",
    x=loaded_x,
    x_label="T (K)",
    labels=scans,
)
series

# %% [markdown]
# Every pattern converged, and the series reports no finding of its own.
# [`series.code_counts`](https://rietx.org/docs/stable/reference/series.html#per-pattern-codes-counted) counts each per-pattern diagnostic over the series, and the summary names the largest counts.
# Both codes here fired on every pattern, so they describe the model rather than any one fit.
# [Read the diagnostics first](https://rietx.org/docs/stable/guides/series.html#read-the-diagnostics-first) explains these two.
#
# Each entry records [which attempt](https://rietx.org/docs/stable/reference/series.html#restart-ladder) gave its values.

# %%
[entry.rung for entry in series]

# %% [markdown]
# The first pattern ran the whole plan from the starting model.
# Each later one started warm, from its neighbour's answer.
# [Check where each fit started](https://rietx.org/docs/stable/guides/series.html#check-where-each-fit-started) describes the other attempts.
#
# ## The trajectory
#
# [`series.trajectory`](https://rietx.org/docs/stable/reference/series.html#trajectories) returns one parameter across the series, with each point's esd.

# %%
a = series.trajectory("phases.0.cell.a")
a

# %% [markdown]
# Grade each point against the edge its pattern was made with, in esds.

# %%
x, value, esd = a.arrays()
np.round((value - TRUE_A) / esd, 1)

# %% [markdown]
# Every point lies within two esds of its true value.
# The expansion is the slope of a weighted straight line through the points, divided by the edge at 300 K.
# Print it beside the true value.

# %%
slope = np.polyfit(x, value, 1, w=1 / esd)[0]
print(slope / A0, EXPANSION)

# %%
series.plot("phases.0.cell.a")

# %% [markdown]
# Each point carries its esd bar, too short to see at this scale.
#
# ## Check for path dependence
#
# Each answer depends on the one before it.
# An error in one fit can therefore travel down the chain and still draw a smooth curve.
# [`direction="both"`](https://rietx.org/docs/stable/reference/series.html#forward-and-backward-chains) fits the chain from cold to hot and again from hot to cold, and compares the two.
# `both.direction_gaps` lists each parameter's gap between the two at each pattern, in esds, largest first.
#
# [`summary(deliverable="series")`](https://rietx.org/docs/stable/reference/result.html#printing-a-result) prints the rows that decide whether a trajectory can be quoted.

# %%
both = rx.refine_sequential(
    loaded,
    structure,
    instrument,
    plan="mccusker_default",
    x=loaded_x,
    x_label="T (K)",
    labels=scans,
    direction="both",
)
print(both.summary(deliverable="series"))

# %% [markdown]
# The `ordering artefact` row says the comparison ran and names the largest gap.
# The `2θ-scale anchor` row and the two after it are yours to answer.
# Nothing in a pattern file says what pins the 2θ scale.
#
# `both.backward` holds the hot-to-cold chain.
# Its trajectory matches the one above.

# %%
both.backward.trajectory("phases.0.cell.a")

# %% [markdown]
# [How to check a series for path dependence](https://rietx.org/docs/stable/guides/path.html) explains how to read a disagreement.
#
# ## A jump in the series
#
# Give the 700 K pattern a cell 2 % larger than its neighbours', as a phase transition might.

# %%
jumped = list(loaded)
jumped[4] = simulate(TRUE_A[4] * 1.02, seed=15)
series_jump = rx.refine_sequential(
    jumped,
    structure,
    instrument,
    plan="mccusker_default",
    x=loaded_x,
    x_label="T (K)",
    labels=scans,
)
series_jump

# %% [markdown]
# The trajectory block names the largest step in [`series_jump.steps`](https://rietx.org/docs/stable/reference/series.html#steps-between-patterns).
# That list holds every parameter's step between neighbouring patterns, in combined esds of the two fits, largest first.
# The cubic cell ties b and c to a, so the three step together.

# %%
series_jump.steps[:3]

# %% [markdown]
# rietx calls no step a jump.
# A large one may be a phase transition, a sample shift, a beam dump or a failed fit, and only the sample's history can say which, so check the pattern's own fit before reading it as physics.
# [Check a step against two independent fits](https://rietx.org/docs/stable/guides/path.html#check-a-step-against-two-independent-fits) shows the check rietx runs for you, `verify_steps=k`.
#
# Here the 700 K fit found the larger cell.

# %%
series_jump.trajectory("phases.0.cell.a")

# %% [markdown]
# Now read which attempt gave each pattern its values.

# %%
[entry.rung for entry in series_jump]

# %% [markdown]
# The 700 K pattern took its values from the plain [`warm`](https://rietx.org/docs/stable/reference/series.html#restart-ladder) attempt.
# Started from the 600 K answer, that fit reached the cell 2 % larger on its own.
# A step of 2 % sits near the limit of what a series reaches.
# Over 100 noise draws of a series like this one, the series, restarts included, reached the cell 98 times at 2 %, 83 times at 2.25 % and 39 times at 2.5 %.
# When a warm start fails, the series fits the pattern again with the whole plan from the same start.
# That attempt is `warm_staged`, and this list shows it wherever it ran.
#
# The 800 K pattern started from that answer, 2 % too long.
# That step is as near the limit, so rounding decides it.
# With numpy 2.6.0 the fit comes back to its own cell, at Rwp 0.04.
# With numpy 2.5.5 on the same computer it stops at its evaluation limit, `max_iter`, with Rwp 0.91.
# The series does not fit such a pattern again, because it compares no Rwp unless you ask: a high one can also mean few counts.
# So read the Rwp column before you quote a cell.
#
# [`reseed_factor=2`](https://rietx.org/docs/stable/reference/series.html#restart-ladder) asks: a pattern whose Rwp is over twice the median of the accepted ones is fitted again.

# %%
series_again = rx.refine_sequential(
    jumped,
    structure,
    instrument,
    plan="mccusker_default",
    x=loaded_x,
    x_label="T (K)",
    labels=scans,
    reseed_factor=2,
)
[(entry.rung, round(entry.statistics.rwp, 3)) for entry in series_again]

# %% [markdown]
# Every pattern ends near one Rwp.
# One that was fitted again reads `warm_staged` here.
#
# ## A pattern the chain cannot fit
#
# Make the jump 5 %, beyond what any starting point here can reach.

# %%
broken = list(loaded)
broken[4] = simulate(TRUE_A[4] * 1.05, seed=15)
series_broken = rx.refine_sequential(
    broken,
    structure,
    instrument,
    plan="mccusker_default",
    x=loaded_x,
    x_label="T (K)",
    labels=scans,
)
series_broken

# %% [markdown]
# The 700 K row reads Rwp 0.97 against 0.04 for its neighbours.
# Its fit converged, so the status does not say what went wrong.
# The background alone gives the number to compare with.

# %%
broken_stats = series_broken[4].statistics
broken_stats.rwp, broken_stats.rwp_without_phases

# %% [markdown]
# The two are equal, so the LaB₆ phase explains nothing of this pattern.
# Every attempt the ladder made ended there, and the chain [stepped over the pattern](https://rietx.org/docs/stable/reference/series.html#quarantine): it seeds no successor, and its Rwp stays out of the median.
# `carried` records that.

# %%
series_broken[4].carried

# %% [markdown]
# The entry still records how far the Rwp sits above the median of the patterns accepted before it.

# %%
series_broken[4].rwp_over_median

# %% [markdown]
# A high ratio is not yet a bad fit, since a pattern with fewer counts has a higher Rwp too.
# Read that pattern's own diagnostics.

# %%
series_broken[4].diagnostics

# %% [markdown]
# The fit put the LaB₆ scale on its floor of zero ([`FLOOR_HIT`](https://rietx.org/docs/stable/reference/diagnostics-refinement.html#floor-hit)).
# [`PHASE_UNCONSTRAINED`](https://rietx.org/docs/stable/reference/diagnostics-refinement.html#phase-unconstrained) says the cell was held, because a phase with no scale does not constrain it.
# A held value is not a measurement, so the trajectory has no 700 K point.

# %%
series_broken.trajectory("phases.0.cell.a")

# %% [markdown]
# The other six points match the clean series to every printed digit.
#
# The 800 K fit started from the 600 K answer, the last pattern the chain accepted, and `seeded_from` records it.

# %%
series_broken[5].seeded_from

# %% [markdown]
# A fit that diverges on every attempt is stepped over the same way, and [`SEQUENTIAL_UNRECOVERED`](https://rietx.org/docs/stable/reference/diagnostics-series.html#sequential-unrecovered) names it.
#
# A hold or a tie belongs to one refinement, so a series declares it per pattern.
# [Keep a parameter fixed or tied on every pattern](https://rietx.org/docs/stable/guides/series.html#keep-a-parameter-fixed-or-tied-on-every-pattern) shows how.
