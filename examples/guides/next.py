"""The fits behind `docs/docs/guides/next.md`: which held parameter to free next.

The page shows the lines between each pair of `guide:` markers and quotes what
they print; every quoted number is asserted at the end, so a change that moves
one fails `tests/test_examples.py`.

Data: the GSAS-II `LabData` tutorial fluorapatite, shipped in `rietx.examples`.
"""

# guide: start

import rietx as rx
from rietx.examples import examples_dir
from rietx.report import compare_freed

data = rx.read_pattern(examples_dir() / "FAP.XRA")
structure = rx.Structure.from_cif(examples_dir() / "fluorapatite.cif")
structure.phases[0].extinction = 0.0  # declared, so suggest can weigh it
instrument = rx.Instrument.bragg_brentano(radiation="CuKa")
instrument.background = rx.BackgroundChebyshev.with_terms(6)
ref = rx.Refinement(structure, instrument)

ref.run_stage(data, rx.Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
              two_theta_limits=(15, 130))
ref.run_stage(data, rx.Stage("cell", ["instrument.zero_shift", "phases.*.cell.*"]))

s = ref.suggest(data)
print(f"noise floor {s.noise_floor:.0f} | best: {s.best_or_none()}")
for group in s.groups:
    paths = ", ".join(m.path for m in group.members)
    gain = round(group.gain, -1)  # to the nearest ten, against a floor near 700
    print(f"{paths:<45} gain {gain:8.0f}  dBIC {group.delta_bic:+6.0f}  resolved {group.resolved}")
# guide: end
at_cell = s

# guide: profile start
ref.run_stage(data, rx.Stage("profile", ["instrument.profile.*"]))

s = ref.suggest(data)
for group in s.groups[:3]:
    m = group.members[0]
    print(f"{m.path:<35} gain {group.gain:4.0f}  dBIC {group.delta_bic:+5.1f}")
# guide: profile end
at_profile = s

# guide: narrow start
s = ref.suggest(data, include="phases.*", exclude=["*.occ"])
print(s.summary)
# guide: narrow end
narrowed = s

# guide: again start
base = ref.branch()
again = base.run_stage(data, rx.Stage("again", []))
print(f"Rwp before {ref.result_.statistics.rwp:.4f}, after re-solving {again.statistics.rwp:.4f}")
# guide: again end

# guide: compare start
trial = base.branch()
trial.run_stage(data, rx.Stage("kalpha2", ["instrument.source.lines.1.weight"]))
c = compare_freed(base, trial)
for p in c.freed:
    print(f"{p.path}: {p.held_at} -> {p.value:.3f}({p.esd * 1000:.0f}), t = {p.t_ratio:+.1f}")
print(f"dBIC {c.delta_bic:+.1f} at N_eff {c.n_effective:.0f} (raw N: {c.delta_bic_raw_n:+.0f})")
# guide: compare end

# The page's warning: compare against the re-solved branch.  Since WP-2317 R7
# the `profile` stage has re-solved itself, so extinction freed from `ref` or
# from `base` stays on its floor at 0 and scores alike.
direct = ref.branch()
direct.run_stage(data, rx.Stage("extinction", ["phases.0.extinction"]))
c_direct = compare_freed(ref, direct)
paired = base.branch()
paired.run_stage(data, rx.Stage("extinction", ["phases.0.extinction"]))
c_paired = compare_freed(base, paired)
# On the re-solved fit the narrowed query still sets extinction aside: it
# sits on its floor with the data pushing it below.
narrowed_again = base.suggest(data, include="phases.*", exclude=["*.occ"])

# The page's declared-margin stage: a stage that declares its own window
# slack is never re-solved, and ends close to where the re-solve lands.
wide = rx.Refinement(rx.Structure.from_cif(examples_dir() / "fluorapatite.cif"), instrument)
wide.run_stage(data, rx.Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
               two_theta_limits=(15, 130))
wide.run_stage(data, rx.Stage("cell", ["instrument.zero_shift", "phases.*.cell.*"]))
wide_profile = wide.run_stage(
    data, rx.Stage("profile", ["instrument.profile.*"], window_slack_deg=1.0))

# At the cell pause, three of the five groups tie an instrument width to a
# sample width, the two axial ratios tie with each other, `w` stands alone, and
# no group is a defended winner.  Before the start was sized from the peaks
# (WP-2012, 2026-12-26) S/L was scored from 0.02 and stood alone at 97210,
# dBIC +147.  The widths here are still the defaults, so it is scored from
# 0.0175, where H/L's column has the same shape.  Freeing S/L realises
# Δχ² 157929 (WP-1955, 2026-11-30).
assert at_cell.best_or_none() is None
assert [len(g.members) for g in at_cell.groups] == [2, 2, 1, 2, 2]
assert [g.resolved for g in at_cell.groups] == [False, False, True, False, False]
assert round(at_cell.noise_floor) == 693
# To the nearest ten: the fourth gain is 128988.50 to the hundredth, so its
# last digit is rounding's choice on each platform (WP-2317 R6, 2026-11-28).
assert [round(g.gain, -1) for g in at_cell.groups] == [320370, 187880, 156360, 128990, 88950]
assert [round(g.delta_bic) for g in at_cell.groups] == [783, 329, 263, 200, 126]  # 783, 330, 262, 202, 45 before the chi2_red cap of WP-2317 R6 (2026-11-28)
# After the widths: the two axial ratios lead, each scored from its lift
# (WP-1955, 2026-11-30), then the Kα2 weight.  Before, the weight led and the
# ratios were non-separable from the free set (absorption 0.956 at their exact
# column on zero), though freed alone on the re-solved fit S/L reaches
# 0.0314(9), t = +33, Δχ² 932, ΔBIC +69.9.  Seeded, each gain is above that one
# refit (1385, 1141 against 932): the measurement of WP-1955 task 8.
assert [g.members[0].path for g in at_profile.groups[:3]] == [
    "instrument.geometry.axial_sl", "instrument.geometry.axial_hl",
    "instrument.source.lines.1.weight"]
assert [g.members[0].seed_value for g in at_profile.groups[:2]] == [0.02, 0.01]
# Moved with WP-2317 R7 (the `profile` stage re-solves on fresh windows, 2026-11-27):
# gains 478, 215, 182 -> 475, 214, 181 and ΔBIC +15.7, +3.3, +1.7 -> +31.5, +10.1, +7.4.
assert [round(g.gain) for g in at_profile.groups[:3]] == [1385, 1141, 475]
assert [f"{g.delta_bic:+.1f}" for g in at_profile.groups[:3]] == ["+108.9", "+87.7", "+31.5"]
# the weight's and the occupancies' figures did not move (475, 214, 180 and +31.5,
# +10.1, +7.4; 181 before WP-2317 R6, 2026-11-28)
assert [round(g.gain) for g in at_profile.groups[2:5]] == [475, 214, 180]
assert not {"instrument.geometry.axial_sl", "instrument.geometry.axial_hl"} & {
    c.path for c in at_profile.non_separable}
# Narrowed to the phase without occupancies: extinction, on its floor with
# the data pushing it below, can reach none of its gain and is held back by
# its bound (WP-1998); nothing is left, so `groups` is empty and
# `best_or_none` abstains.
[held] = narrowed.bound_limited
assert held.path == "phases.0.extinction" and held.gain == 0.0
assert f"{held.gain_unbounded:.1f}" == "106.3"
assert "1 held back by a bound" in narrowed.summary
assert narrowed.groups == [] and narrowed.best_or_none() is None
assert narrowed.summary.startswith("nothing clears the noise floor")
assert round(narrowed.n_effective) == 1298 and narrowed.n_evaluated == 24  # 1297 before WP-2317 R6 (2026-11-28)
assert round(narrowed.noise_floor, 2) == 25.31
assert sorted(c.path for c in narrowed.non_separable) == [
    "phases.0.gauss_size", "phases.0.gauss_strain", "phases.0.lor_size", "phases.0.lor_strain"]
# The re-solve, and the comparison against it.  Every figure below moved with
# WP-2222 (closing stage off by default, 2026-11-19), the stages ending at their
# own 2 % windows: Rwp 0.0970 -> 0.1022, 0.0945 -> 0.0940, 0.0952 -> 0.0947.
# WP-2317 R7: the `profile` stage re-solved itself ("4.4 %"), 0.1022 -> 0.0940.
assert f"{ref.result_.statistics.rwp:.4f}" == "0.0940"
assert f"{100 * ref.result_.stages[-1].window_refit_loss:.1f}" == "4.4"
assert f"{again.statistics.rwp:.4f}" == "0.0940"
assert f"{wide_profile.statistics.rwp:.4f}" == "0.0947"
assert wide_profile.stages[-1].window_refit_loss is None
assert round(100 * (1 - c.freed[0].value / 0.5)) == 7
assert [p.path for p in c.freed] == ["instrument.source.lines.1.weight"]
assert c.freed[0].held_at == 0.5
assert f"{c.freed[0].value:.3f}" == "0.464" and round(c.freed[0].esd * 1000) == 6
assert f"{c.freed[0].t_ratio:+.1f}" == "-6.0"
assert f"{c.delta_bic:+.1f}" == "+30.5" and round(c.n_effective) == 1295  # +30.9 before both fits were read on one window set (#2648)
assert round(c.delta_bic_raw_n) == 159
# The warning's numbers: extinction does not move, and with the `profile` stage
# re-solved (WP-2317 R7) both branches score it alike (+148 unpaired before).
assert c_direct.freed[0].value == 0.0 and c_paired.freed[0].value == 0.0
assert round(c_direct.delta_bic) == round(c_paired.delta_bic) == -7
[held_again] = narrowed_again.bound_limited
assert held_again.path == "phases.0.extinction" and held_again.gain == 0.0
assert narrowed_again.groups == []
assert c_paired.freed[0].t_ratio == 0.0
