# What the series default plan was measured on

The audit table's row for `SequentialRefinement.fit`'s default plan, as it stood until 2026-12-22.
The default was `mccusker_default`.
It is now `None` (WP-2341, F5), and these measurements stand for a caller who names that plan.

## Evidence

the first pattern's plan and, collapsed, every warm refit's. McCusker et al. (1999) J. Appl.
Cryst. 32, 36, the order only (docstring); no program ships a default plan; it frees the zero,
and on bragg_brentano the specimen displacement in its place, never both
(staged._GEOMETRY_SWAPS, WP-2015; Yue's ruling of 2026-11-16 on the first version, which freed
both), leaving the Ka2 ratio and axial terms held. Measured (WP-2015, three Bragg-Brentano
families, cell against reference, zero only -> displacement in its place): NIST SRM 660c a +70
-> -12 ppm (3.2 ppm esd), displacement -0.066 mm against NIST's -0.079; IUCr CPD corundum a -329
-> -130 and c -297 -> -105 ppm, c/a +32 -> +26 ppm (Le Bail c/a -73 -> -82 ppm); GSAS-II LabData
fluorapatite (cross-code) a -6 -> +96 ppm and c -9 -> +94 ppm from GSAS's fit, 0.8 -> 12.8 esd:
GSAS refined the displacement with the zero held at 0 (FAP.EXP), this plan's protocol, and rietx
under GSAS's whole protocol lands +116/+113 ppm (tests/test_acceptance_fap.py), so the new cell
sits inside rietx's recorded cross-code offset and the old -6 was the zero-only plan landing
near GSAS's number by another route. SRM 660c, the corundum and fluorapatite are all development
data. Freeing both raised HIGH_CORRELATION on all three (cell esd 2.7x to 13x) and
FLAT_DIRECTION on fluorapatite. Literature: GSAS-II 5.8.4 (displacement, never with the zero),
Cline et al. 2015 §6, Rowles 2021 §3.4.1, McCusker et al. 1999 §5. Dissent: MAUD's wizard frees
the zero and not the displacement (docs/practice.md). WP-2081 measured the alternatives: held
setups carry frame 0's calibration error to every frame, outside every esd (synthetic LaB6,
-1.83 ppm), and on the CuCr2O4 ramp holding every width put the transition near 60 K, 230 K or
nowhere, where this default closes it between 111 and 123 K. The calibrated-instrument route is
the caller's opt-in preset series_sample_refine (WP-2301), which closes it between 111.4 and
122.7 K and which no default path selects

## Grounds

the maintainer kept today's default on 2026-11-16 (docs/milestones/series.md § Ruled after the
open; WP-2081 question 1, option a). The traditional sequential, which calibrates the instrument
and holds it through the series, is a named dissent (WP-2081 § How a human expert runs a
series), so the unanimity gate fails; whether the setup held still is a fact outside the pattern
(series rule 4). Tier 3 with the plan kept, ruled 2026-11-22.
