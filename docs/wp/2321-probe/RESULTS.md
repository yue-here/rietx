# Where the fluorite excess on CPD sample 1 comes from

WP-2321, acceptance 2's TOPAS clause, measured 2026-12-04 on the branch
`wp2321-fluorite-bias` (base `72a629710`) by `fluorite_bias.py` beside this file.
macOS arm64 (Darwin 25.6), Python 3.12.10, the worktree's own `.venv` with the
`[dev]` install, numpy backend, on a machine shared with other sessions.
**CPD sample 1 is development data**: the round-robin suite and the PONKCS
acceptance test have run on it since v0.3, and their thresholds were chosen
with its results in view.

Every arm is the round-robin suite's `qpa_plan` with dispersion declared on,
changed in the one place a variant names. "Bias" here is measured minus
weighed, in wt %, so a positive bias reads high. The paper's figures plot the
opposite sign; their values are converted below. `fl/zn` is fluorite's weight
fraction over zincite's, divided by the weighed ratio: 1 where the two phases
agree with each other, whatever the third does.

## The reference values

**TOPAS on 1e** (Scarlett & Madsen 2006, Table I, p. 281). The refined scales
and ZMV of the calibration fit give fluorite over zincite as
0.004444·312.2·163.1 / (0.015053·162.8·47.609) = 1.9397, against the weighed
29.62/15.25 = 1.9423. So TOPAS's `fl/zn` on 1e is **0.9986**.

**TOPAS on the eight mixtures** (Fig. 4, p. 282, read from a 400 dpi render to
about ±0.01 wt %). Fluorite's bias, measured minus weighed: 1a +0.01, 1b +0.19,
1c +0.12, 1d −0.06, 1e +0.01, 1f +0.34, 1g +0.11. **1h is not plotted**, for
any of the three phases: the figure holds seven points per phase.

**The organisers' own Rietveld fits** (Madsen et al. 2001, Table 1), on their
mixing-check data (three portions per mixture, no microabsorption correction).
KoalaRiet, TOPAS's predecessor, gives `fl/zn` 1.004 (1d), 1.010 (1e), 1.004
(1f), 1.005 (1g) and 1.011 (1h). SR5 gives 0.978-0.998 on the same five.

**The participants on the CPD's data** (Madsen et al. 2001, Table 4, mean of
41-59 returns). Fluorite bias: 1a +0.06, 1b −0.08, 1c +0.19, 1d +0.61,
1e −0.07, 1f +0.74, 1g +1.08, 1h +0.52, with a spread (s.d.) of 0.37-6.35 wt %.

The paper does not state TOPAS's protocol for fluorite or zincite: whether
the displacement parameters refined, which scattering factors the sites used,
or which dispersion table. On displacement parameters, Madsen et al. (2001,
§ 4.3a) say only that holding every one at zero has "the effect of
misrepresenting the peak intensities".

## The all-Rietveld arm

RESULTS_RIETVELD

## The PONKCS arm

The acceptance test's flow: corundum extracted by Pawley on 1e, held as an |F|² table, its cell mass calibrated against zincite from 1e's weighing, then the eight mixtures measured. A variant applies to every one of those fits. In `biso_pure` corundum's table carries no displacement parameter, so only zincite's and fluorite's are held.

Calibrated cell mass ZM on the table's scale: 781.6 ± 14.2 (base), 782.6 ± 14.2 (fl_biso_pure), 778.3 ± 11.2 (biso_pure), 783.4 ± 14.2 (ionic_fl).

**Corundum** (the hkl phase the TOPAS clause judges), measured − weighed (esd), wt %:

| Variant | 1a | 1b | 1c | 1d | 1e | 1f | 1g | 1h | inside ±0.35 |
|---|---|---|---|---|---|---|---|---|---|
| base | +0.27 (0.31) | -0.56 (0.25) | -0.02 (0.33) | +0.19 (0.32) | -0.36 (0.34) | -0.42 (0.32) | -0.30 (0.30) | -0.66 (0.37) | 4 of 8 |
| fl_biso_pure | +0.28 (0.31) | -0.42 (0.20) | -0.02 (0.33) | +0.32 (0.32) | -0.17 (0.30) | -0.27 (0.32) | -0.14 (0.29) | -0.45 (0.35) | 6 of 8 |
| biso_pure | +0.27 (0.31) | -0.32 (0.16) | -0.04 (0.32) | +0.27 (0.32) | -0.23 (0.29) | -0.30 (0.31) | -0.20 (0.28) | -0.52 (0.34) | 7 of 8 |
| ionic_fl | +0.28 (0.31) | -0.49 (0.25) | -0.02 (0.33) | +0.29 (0.32) | -0.13 (0.34) | -0.34 (0.32) | -0.15 (0.30) | -0.48 (0.37) | 6 of 8 |

**Fluorite**, measured − weighed (esd), wt %:

| Variant | 1a | 1b | 1c | 1d | 1e | 1f | 1g | 1h | inside ±0.35 |
|---|---|---|---|---|---|---|---|---|---|
| base | -0.17 (0.38) | +0.31 (0.20) | +0.20 (0.19) | +0.20 (0.38) | +0.46 (0.32) | +0.73 (0.28) | +0.39 (0.30) | +0.78 (0.37) | 4 of 8 |
| fl_biso_pure | -0.22 (0.39) | +0.18 (0.14) | +0.12 (0.13) | -0.24 (0.33) | +0.20 (0.25) | +0.27 (0.21) | +0.05 (0.24) | +0.38 (0.30) | 7 of 8 |
| biso_pure | -0.17 (0.33) | +0.21 (0.14) | +0.12 (0.13) | -0.19 (0.29) | +0.30 (0.24) | +0.34 (0.20) | +0.15 (0.23) | +0.48 (0.28) | 7 of 8 |
| ionic_fl | -0.23 (0.39) | +0.24 (0.20) | +0.18 (0.18) | -0.15 (0.38) | +0.15 (0.32) | +0.51 (0.28) | +0.06 (0.30) | +0.45 (0.37) | 6 of 8 |

**Zincite**, measured − weighed (esd), wt %:

| Variant | 1a | 1b | 1c | 1d | 1e | 1f | 1g | 1h | inside ±0.35 |
|---|---|---|---|---|---|---|---|---|---|
| base | -0.10 (0.24) | +0.25 (0.15) | -0.17 (0.37) | -0.39 (0.33) | -0.08 (0.22) | -0.31 (0.34) | -0.09 (0.28) | -0.12 (0.32) | 7 of 8 |
| fl_biso_pure | -0.06 (0.24) | +0.25 (0.15) | -0.08 (0.35) | -0.07 (0.31) | -0.03 (0.22) | +0.00 (0.32) | +0.09 (0.26) | +0.07 (0.31) | 8 of 8 |
| biso_pure | -0.10 (0.16) | +0.11 (0.08) | -0.07 (0.35) | -0.09 (0.25) | -0.06 (0.17) | -0.04 (0.29) | +0.05 (0.22) | +0.04 (0.25) | 8 of 8 |
| ionic_fl | -0.05 (0.24) | +0.25 (0.15) | -0.15 (0.37) | -0.14 (0.34) | -0.01 (0.22) | -0.17 (0.34) | +0.08 (0.28) | +0.04 (0.32) | 8 of 8 |

## What this says

**The PONKCS fluorite excess is fluorite against zincite.** In the
all-Rietveld arm fluorite's own bias is −0.52 to +0.39 wt %, with no sign the
data prefer. Zincite reads low and corundum high there. The calibration pins
corundum to zincite, so in the PONKCS arm the ratio's excess lands on fluorite
and, through the sum to 100 %, takes corundum down with it. The 2026-12-02
handover's "fluorite reads high in both arms" holds for the ratio only.

**The lever is fluorite's displacement parameters.** Fluorite's own pure pattern,
fitted under the same plan on the same instrument, gives Ca 0.529(49) and F
0.726(86) Å². On every mixture with all three phases at 13 wt % or more (1d-1h)
fluorite's Biso refines higher: Ca 0.61-0.73, F 0.76-0.87, one to two esds
each and the same sign every time. A larger Biso lowers the high-angle
intensity the model draws, and the scale rises to restore it, so fluorite's
fraction rises with it. Holding fluorite's Biso at the pure value takes the mean
`fl/zn` on 1d-1h from 1.028 to 1.008. Holding corundum's and zincite's at their
pure values instead, with fluorite's free, leaves it at 1.029, and fluorite's
Biso still refines to Ca 0.61-0.73. The shift belongs to fluorite, and the
other phases' Biso do not drive it.

**Why the mixtures move fluorite's Biso** is not established. The pure pattern
and the mixtures share the instrument and the protocol, so what differs is the
company fluorite keeps: overlap with the other two phases' peaks, and
absorption contrast. Neither was isolated here. Brindley's correction has no
angular dependence, so it cannot test an absorption effect on Biso.

**Ruled out**, each by what it moved: the closing stage's windows, the
background's flexibility, surface roughness (Suortti's `a` lands on 1, the
identity, on every mixture), the Brindley correction at the CPD's particle
sizes (it pushes corrected fluorite 1.8-3.4 wt % high on 1d-1h, the
"severe overcorrection" Madsen et al. 2001 § 6.4 report), and anisotropic
strain on zincite or fluorite (both blocks refine to near zero).

**Smaller levers, each a protocol choice the paper does not state.** Ionic
scattering factors for fluorite take `fl/zn` down by 1.5 %. Zn f′ at the ITC
value (−1.612, recalled, not checked; rietx's Cromer-Liberman table gives
−1.546) takes it down by 0.5 %.

**1h.** 1g and 1h were weighed to nearly one composition. In every PONKCS
variant 1h's corundum reads 0.32-0.36 wt % lower than 1g's, and 1h is the one
mixture outside ±0.35 once the Biso are held. Fig. 4 has no 1h point.
