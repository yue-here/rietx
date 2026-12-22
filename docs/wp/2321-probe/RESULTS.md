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

`fl/zn` per mixture, and its mean over 1d-1h, where every phase is 13 wt % or more. On 1a-1c one of the two phases is a trace, so the ratio there carries a few per cent of counting noise.

| Variant | 1a | 1b | 1c | 1d | 1e | 1f | 1g | 1h | mean 1d-1h |
|---|---|---|---|---|---|---|---|---|---|
| base: the suite's protocol, dispersion on | 1.026 | 0.930 | 1.152 | 1.017 | 1.028 | 1.048 | 1.016 | 1.029 | 1.028 |
| nodisp: dispersion declined | 1.198 | 1.086 | 1.336 | 1.189 | 1.200 | 1.225 | 1.188 | 1.203 | 1.201 |
| fl_biso_pure: fluorite's Biso held at its pure-phase value | 1.015 | 0.905 | 1.086 | 0.999 | 1.015 | 1.016 | 1.001 | 1.011 | 1.008 |
| fl_biso_048_069: fluorite's Biso held at Ca 0.48, F 0.69 (recalled, unsourced) | 1.006 | 0.899 | 1.080 | 0.990 | 1.006 | 1.007 | 0.993 | 1.003 | 1.000 |
| biso_pure: zincite's and fluorite's Biso held at their pure-phase values; corundum's too in the Rietveld arm | 1.024 | 0.968 | 1.085 | 0.999 | 1.014 | 1.019 | 1.003 | 1.012 | 1.009 |
| others_biso_pure: corundum's and zincite's Biso held at pure-phase values, fluorite's free | 1.034 | 0.998 | 1.152 | 1.018 | 1.028 | 1.052 | 1.019 | 1.031 | 1.029 |
| biso_start: no Biso stage: every Biso held at the phase constructors' start | 1.038 | 0.979 | 1.101 | 1.015 | 1.028 | 1.034 | 1.018 | 1.027 | 1.024 |
| ionic_fl: fluorite scatters as Ca2+ and F1- | 1.012 | 0.917 | 1.135 | 1.003 | 1.013 | 1.033 | 1.002 | 1.015 | 1.013 |
| ionic_all: every site scatters as its ion | 1.014 | 0.912 | 1.135 | 1.005 | 1.015 | 1.035 | 1.004 | 1.017 | 1.015 |
| window_1e5: closing-stage windows drop 1e-5 of each peak, not 1e-3 | 1.026 | 0.930 | 1.151 | 1.017 | 1.028 | 1.048 | 1.016 | 1.029 | 1.028 |
| bkg12: 12 Chebyshev background terms, not 6 | 1.055 | 0.965 | 1.059 | 1.018 | 1.031 | 1.039 | 1.015 | 1.029 | 1.027 |
| roughness: Suortti surface roughness refined in a last stage | 1.026 | 0.930 | 1.138 | 1.017 | 1.028 | 1.048 | 1.016 | 1.029 | 1.028 |
| brindley: Brindley correction at the CPD's particle sizes (28, 1.4, 3.6 um diameters) | 1.026 | 0.930 | 1.152 | 1.017 | 1.028 | 1.048 | 1.016 | 1.029 | 1.028 |
| voigt: true Voigt peak shape, not TCHZ | 1.029 | 0.915 | 1.156 | 1.018 | 1.027 | 1.047 | 1.016 | 1.029 | 1.028 |
| range20: fit 20-150 deg 2theta, not 5-150 | 1.071 | 0.973 | 1.058 | 1.021 | 1.034 | 1.042 | 1.017 | 1.031 | 1.029 |
| no_monochromator: polarisation K = 0.5, as for no monochromator (the suite: 0.5557) | 1.028 | 0.950 | 1.145 | 1.015 | 1.027 | 1.045 | 1.014 | 1.027 | 1.026 |
| zn_fprime_itc: Zn f' = -1.612, f'' = 0.678 (ITC Vol. C Table 4.2.6.8, recalled) | 1.021 | 0.926 | 1.146 | 1.012 | 1.023 | 1.043 | 1.011 | 1.024 | 1.023 |
| stephens_zn: Stephens anisotropic strain on zincite | 1.026 | 0.932 | 1.146 | 1.017 | 1.028 | 1.048 | 1.016 | 1.029 | 1.028 |
| stephens_fl: Stephens anisotropic strain on fluorite | 1.026 | 0.930 | 1.152 | 1.017 | 1.027 | 1.048 | 1.015 | 1.028 | 1.027 |

How large the excess is against the noise. Under `base`, fluorite's and
zincite's fractions on 1d-1h carry esds of 0.29-0.44 and 0.23-0.42 wt %.
Propagated through the ratio from the diagonal alone, that puts an esd of
0.014-0.021 on each mixture's `fl/zn`. The record holds no covariance between
the two fractions. They normalise to one sum, so the true esd is likely
larger. Against TOPAS's 0.9986, rietx's 1d-1h values sit 1.3-2.7 of those esds
high, each the same sign. The weighing's own uncertainty is not taken from the
papers here. The comparison between variants needs no esd of this kind: every
variant fits the same counts, so a shift between rows is a model change.

Under `base`, measured − weighed in wt %: corundum +0.82 to +1.23 on 1d-1h,
zincite −0.64 to −1.37 on 1c-1h, fluorite −0.52 to +0.39 on all eight. The
Brindley row leaves the uncorrected fractions alone by design; its corrected
fractions put fluorite 1.8-3.4 wt % high and corundum 2.5-5.0 low on 1d-1h.
In the `roughness` row the correction returns to the identity (b = 0 after the
0.3 seed, checked on 1d, 1e and 1h). Both Stephens blocks refine to near zero.

Pure-phase Biso (`pure`, the three single-phase patterns under the same plan),
in Å²: corundum Al 0.314(36), O 0.202(57); zincite Zn 0.615(28), O 0.441(116);
fluorite Ca 0.529(49), F 0.726(86). Under `base` the 1d-1h mixtures refine
fluorite to Ca 0.608-0.728 and F 0.760-0.872, and zincite's Zn to 0.62-0.63.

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
fluorite's Biso refines higher: Ca 0.61-0.73, F 0.76-0.87, the same sign every
time. That is Ca 0.08-0.20 Å² above the pure value, 1.3-2.2 times the
mixture fit's own esd, and F 0.03-0.15 Å² above, 0.3-1.0 times its esd. A larger Biso lowers the high-angle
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
background's flexibility, surface roughness (Suortti's `b` lands on its floor
of 0, the identity, on 1d, 1e and 1h), the Brindley correction at the CPD's particle
sizes (it pushes corrected fluorite 1.8-3.4 wt % high on 1d-1h, the
"severe overcorrection" Madsen et al. 2001 § 6.4 report), and anisotropic
strain on zincite or fluorite (both blocks refine to near zero).

**Smaller levers, each a protocol choice the paper does not state.** Ionic
scattering factors for fluorite take `fl/zn` down by 1.5 %. Zn f′ at the ITC
value (−1.612, recalled, not checked; rietx's Cromer-Liberman table gives
−1.546) takes it down by 0.5 %.

**1h.** 1g and 1h were weighed to nearly one composition. In every PONKCS
variant 1h's corundum reads 0.31-0.36 wt % lower than 1g's, and 1h is the one
mixture outside ±0.35 once the Biso are held. Fig. 4 has no 1h point.

## Why fluorite's Biso rises (2026-12-20)

Measured by `biso_rise.py` beside this file, on `origin/main` at `3f33e4f74`,
macOS arm64, Python 3.12, the worktree's `[dev]` venv, numpy backend with the
compiled tier on, on a machine shared with another runner. The protocol is the
suite's, dispersion on. "Pure" is fluorite's own pattern, `fluorite.prn`.

**The premise reproduces.** Pure fluorite: Ca 0.529(49), F 0.726(86) Å², as on
2026-12-04. Mixtures:

| | 1d | 1e | 1g | 1h |
|---|---|---|---|---|
| Ca Biso (Å²) | 0.628(47) | 0.608(59) | 0.623(51) | 0.638(61) |
| F Biso (Å²) | 0.810(85) | 0.760(106) | 0.775(92) | 0.780(110) |
| Zn Biso (Å²) | 0.621(50) | 0.627(79) | 0.628(40) | 0.625(54) |
| `fl/zn` | 1.017 | 1.028 | 1.016 | 1.030 |

**Not the background.** The background-absorption screen (R² of a column on
the background's span; the warning fires at 0.25) gives fluorite's Ca Biso
0.062-0.069 in the mixtures and 0.058 in the pure fit. F's is 0.003-0.005 in
both. The background can imitate almost none of either column, and no more in
a mixture than alone.

**Not a correlation with another phase.** The six largest correlations of
fluorite's Ca Biso are with fluorite's own parameters and the background: its
scale (ρ 0.56-0.58 in the mixtures, 0.53 pure), its Lorentzian strain (−0.30 to
−0.33) and size (0.26-0.28), then background terms (|ρ| ≤ 0.14). No corundum
or zincite parameter is among them.

**Not peak overlap in a correct model.** Each mixture's fitted model was
rebuilt with fluorite's Biso set to the pure values, given Poisson noise, and
refitted with the same protocol from the same start. Five refits (1e seeds 1-3,
1g seeds 1-2) return Ca 0.521-0.545 and F 0.650-0.750 against the 0.529 and
0.726 put in. So the protocol recovers fluorite's Biso through the overlap
without a bias of the size seen. The real mixtures carry something the model
lacks, and fluorite's Biso absorbs it. Note the esd: 0.019 on the synthetic
patterns against 0.059 on the real 1e, so the real data's misfit inflates it
threefold.

**Where it sits in the pattern.** With fluorite's Biso held at the pure value,
fluorite's integrated obs/calc per reflection (window −0.35 to +0.6° about
Kα1; rows where fluorite carries over 80 % of the calculated Bragg intensity):

| hkl | 2θ | pure (Biso free) | 1d | 1e | 1g | 1h |
|---|---|---|---|---|---|---|
| 111 | 28.3 | 1.000 | 1.022 | 1.023 | 1.021 | 1.029 |
| 220 | 47.0 | 1.016 | 1.009 | 1.009 | 1.006 | 1.000 |
| 311 | 55.8 | 1.003 | 0.996 | 0.991 | 0.996 | 1.010 |
| 331 | 75.8 | 1.004 | 0.954 | 0.985 | 0.932 | 0.970 |
| 422 | 87.4 | 1.007 | 0.961 | 0.968 | 0.955 | 0.964 |
| 511/333 | 94.2 | 0.999 | 0.986 | 0.991 | 1.010 | 1.043 |
| 440 | 105.8 | 0.947 | 1.003 | 1.019 | 1.039 | 1.008 |
| 531 | 113.0 | 1.028 | 1.019 | 1.016 | 1.023 | 1.010 |
| 620 | 126.2 | 1.008 | 0.994 | 1.035 | 1.006 | 0.998 |
| 533 | 135.2 | 0.992 | 0.928 | 0.943 | 0.923 | 0.907 |

Each ratio's counting esd is 0.004-0.005 at 111 and 0.01-0.03 elsewhere. A
weighted line through ln(obs/calc) against s² gives the Biso the held fit
lacks: 0.06-0.15 Å² on the four mixtures, ±0.024-0.030, and −0.002 ± 0.019 on
the pure pattern. The excess is not smooth in s². 111 reads 2-3 % strong on
every mixture, and 331, 422 and 533 read 3-9 % weak, while 440, 531 and 620
sit near 1.

**Not {111} texture.** Fluorite cleaves on {111}, so a March-Dollase block
along [111] was refined last, started at r = 0.9 (at r = 1 its column is zero
for a cubic phase, since the first-order term averages out over the cubic
orbit). It returns r 0.97(30) pure, 1.000 on 1d and 0.92(9) on 1e, and moves
Ca by at most 0.011 Å².

**Not 111 alone.** Cutting fluorite's 111 region (27.6-29.0°) leaves the
mixtures' Ca at 0.603-0.639 and `fl/zn` within 0.007 of the uncut fit. It
raises the pure fit's Ca to 0.558(55) and F to 0.764(94). So the pure
pattern's 111 pulls its own Biso down by 0.03 Å², a third of the gap.

**Uninformative.** Suortti roughness on the pure pattern correlates with Ca
Biso at ρ 0.95 and takes its esd to 0.27 Å². On 1e it refines to its identity
(b = 0) and leaves Ca at 0.608.

**What this says.** The rise is a property of the mixture data, not of the
protocol, the background, or another phase's parameters. It sits in a few of
fluorite's reflections, in a pattern that is not a smooth function of s². The
zoomed 111 and 220 lines show a derivative-shaped residual (calc left of obs
on the low-angle flank) on the pure pattern and on 1d alike, so a peak-position
or asymmetry misfit is present in both. Its mechanism is still not
established.

## The three next measurements (2026-12-20, second runner)

Measured by `biso_next.py` beside this file, on `origin/main` at `6ae3f6652`,
macOS arm64, Python 3.12, the worktree's `[dev]` venv, numpy backend with the
compiled tier on, on a machine shared with another runner. Same protocol as
above (the suite's plan, dispersion on). Each fit took about 11 s.

### 1. Is the per-reflection misfit fluorite's own?

Every phase's Biso held at its own pure-phase value (no Biso stage), then each
phase's integrated obs/calc per reflection, on rows where that phase carries
over 80 % of the calculated Bragg intensity. Two read-outs per phase and
mixture. *ΔB* is the Biso a weighted line through ln(mixture ratio / pure
ratio) against s² says the mixture lacks relative to the pure pattern. The
*scatter* is the reduced χ² of those ratios about a flat line, with counting
esds only: 1 means the mixture's intensities follow the pure pattern's to
counting noise. Lines above 145° 2θ are left out (corundum's backscatter lines
read 1.25-3.7 in the mixtures and carry the corundum fit's misfit).

| phase | | 1d | 1e | 1g | 1h |
|---|---|---|---|---|---|
| corundum | ΔB (Å²) | −0.12(8) | +0.009(16) | −0.04(3) | −0.05(3) |
| | scatter χ²/dof | 3.8 | 4.4 | 3.3 | 2.9 |
| zincite | ΔB (Å²) | −0.018(14) | −0.096(28) | −0.021(15) | −0.029(16) |
| | scatter χ²/dof | 4.7 | 13.9 | 9.9 | 3.6 |
| fluorite | ΔB (Å²) | +0.068(16) | +0.025(19) | +0.043(19) | +0.051(18) |
| | scatter χ²/dof | 7.9 | 5.8 | 9.3 | 7.9 |

`fl/zn` with all three phases' Biso held at their pure values: 0.999 (1d),
1.014 (1e), 1.003 (1g), 1.012 (1h), against 1.016-1.030 with every Biso free.

**What it says.** The scatter is sample-wide: each phase's intensities in a
mixture differ from its own pure pattern beyond counting noise, by a χ²/dof of
3-14. Much of each phase's misfit to its structure model is shared between its
pure and mixture patterns (zincite's 100 reads 1.050-1.065 in all five,
corundum's 113 1.086-1.108 in all five), and it cancels in the ratio. The
smooth s² part, which is what a free Biso absorbs, is fluorite's alone: it is
positive on all four mixtures, 1.3-4.3 of its esd. Zincite's and corundum's
are negative or zero. So the Biso rise is fluorite's own, while the
reflection-to-reflection scatter it rides on is not.

### 2. A structure-free comparison: fluorite by Pawley

Fluorite fitted as a Pawley phase (its intensities free; corundum and zincite
Rietveld, their Biso free) on its pure pattern and on 1d, 1e, 1g and 1h. Each
fit's extracted table (|F|² with multiplicity, Lorentz-polarisation and
absorption divided out) over the pure pattern's, normalised to the geometric
mean of the ten lines. 511 and 333 overlap exactly, so their row is one split.

| hkl | s² (Å⁻²) | 1d | 1e | 1g | 1h | mean | sd |
|---|---|---|---|---|---|---|---|
| 111 | 0.025 | 1.047 | 1.041 | 1.045 | 1.049 | 1.046 | 0.003 |
| 220 | 0.067 | 1.018 | 1.009 | 1.014 | 1.007 | 1.012 | 0.005 |
| 311 | 0.092 | 1.015 | 1.000 | 1.014 | 1.022 | 1.013 | 0.009 |
| 331 | 0.159 | 0.971 | 0.999 | 0.945 | 0.982 | 0.974 | 0.023 |
| 422 | 0.201 | 0.966 | 0.966 | 0.959 | 0.964 | 0.964 | 0.004 |
| 511/333 | 0.226 | 0.992 | 0.999 | 1.021 | 1.047 | 1.015 | 0.025 |
| 440 | 0.268 | 1.067 | 1.064 | 1.106 | 1.073 | 1.078 | 0.020 |
| 531 | 0.293 | 0.997 | 0.980 | 0.996 | 0.976 | 0.987 | 0.011 |
| 620 | 0.335 | 0.991 | 1.027 | 1.001 | 1.000 | 1.005 | 0.016 |
| 533 | 0.360 | 0.941 | 0.922 | 0.912 | 0.892 | 0.917 | 0.021 |

The slope of ln(ratio) against s² gives ΔB 0.075, 0.064, 0.069 and 0.107 Å²
on 1d, 1e, 1g and 1h.

**What it says.** With the structure model taken out, fluorite's intensities
still differ between the pure specimen and the mixtures, by up to 11 % a line.
The four mixtures agree with each other to an rms of 1.6 %, and differ from
the pure pattern by an rms of 4.2 %. So the difference is a property of the
data, reproduced in four separately weighed specimens. It is not a gap in
rietx's structure-factor model, which this comparison does not use. It is not
preferred orientation either: 220 and 440 share the [110] direction, which is
all a texture model sees, yet they differ by 6.5 % (about three of the
mixture-to-mixture sd). The data cannot say from these four whether the pure
specimen or the mixtures carry the odd intensities. Against the structure
model both misfit about equally (the s²-line χ²/dof is 5.7 pure and 4.6-7.8
mixed, § Why fluorite's Biso rises).

### 3. Zero, displacement and axial divergence held at the pure fit's values

The pure-fluorite fit gives zero shift −0.0404°, specimen displacement
−0.0768 mm and axial S/L 0.0375. Each mixture refitted with those three held,
everything else as the suite's protocol:

| | 1d | 1e | 1g | 1h |
|---|---|---|---|---|
| Ca Biso (Å²) | 0.629(48) | 0.624(62) | 0.619(51) | 0.617(86) |
| F Biso (Å²) | 0.832(87) | 0.745(112) | 0.772(91) | 0.864(155) |
| `fl/zn` | 1.014 | 1.031 | 1.016 | 1.014 |
| Rwp | 0.132 | 0.128 | 0.118 | 0.173 |

Against the free fits (Ca 0.608-0.638, `fl/zn` 1.016-1.030), nothing moved
beyond 0.02 Å² or 0.016 in `fl/zn`. 1h's Rwp rises from 0.121 to 0.173: its
peaks sit about 0.03° above where the pure specimen's height puts them, so a
held displacement does not transfer between mounts. The derivative-shaped
residual at 111 stays (zoomed plots `instfix_*_zoom28.png`). **Ruled out**:
the peak-position terms do not drive fluorite's Biso.

### What the three say together

Fluorite's Biso rises in the mixtures because fluorite's measured intensities
in the mixtures differ from its pure pattern, reproducibly, by a pattern that
is neither smooth in s² nor a function of direction. The Pawley comparison
shows it without any structure model, so no correction to rietx's fluorite
model removes it. Its physical cause is not established. The four mixtures
agree with each other better than any of them agrees with the pure pattern,
which leaves open that the pure specimen is the odd one, in which case the
pure-phase Biso (Ca 0.529) is not a clean reference for the mixtures.
