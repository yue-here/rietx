"""Magnetic form factors in the dipole approximation.

The neutron sees the *magnetization density* of an ion, not a point, so the
magnetic scattering amplitude falls off with angle through a form factor
f(s), s = sinθ/λ = 1/2d.  In the **dipole approximation** — the one this
package offers, and the one every powder Rietveld code uses —

    f(s) = ⟨j₀⟩(s) + (2/g − 1)·⟨j₂⟩(s)

with g the Landé factor of the ion and ⟨jₙ⟩ the radial integrals of the 4f/3d
wavefunction, for most ions fitted to the analytic form (Brown, P. J.,
*International Tables for Crystallography* Vol. C, § 4.4.5; the 5d rows have a
fourth exponential, below)

    ⟨j₀⟩(s) = A·e^(−a·s²) + B·e^(−b·s²) + C·e^(−c·s²) + D
    ⟨jₙ⟩(s) = s²·[A·e^(−a·s²) + B·e^(−b·s²) + C·e^(−c·s²) + D]   (n ≥ 2)

**The s² factor on ⟨j₂⟩ is not decoration**: it is what makes ⟨j₂⟩(0) = 0, so
f(0) = ⟨j₀⟩(0) = 1 for every ion and the moment refined from the low-angle
data is the moment, whatever g is.  Dropping it multiplies the rare-earth form
factor by roughly 1/s² near the origin.

**Why (2/g − 1) and not (1 − 2/g).**  In the dipole approximation the
amplitude is [⟨j₀⟩·(L + 2S) + ⟨j₂⟩·L] / (L + 2S) with the normalisation
f(0) = 1.  For a J-multiplet ⟨L⟩ = (2 − g)J and ⟨S⟩ = (g − 1)J, so
L + 2S = gJ and L = (2 − g)J, giving f = ⟨j₀⟩ + ((2 − g)/g)·⟨j₂⟩.  The
coefficient is **2/g − 1**.  ``periodictable``'s module docstring writes
"(1 − 2/g)" and then says of its own pre-combined ``J`` table that it "does
not seem to be the case in practice"; only the ⟨jₙ⟩ coefficients are taken
from it here, never the combined table, and the combination is done in
:func:`magnetic_form_factor` from the expression above.

**g is an input, and for a 4f or 5f ion it is required.**  For a spin-only 3d
ion g = 2, the ⟨j₂⟩ coefficient vanishes identically and f = ⟨j₀⟩ — so g = 2
is the default *there*.  For a rare earth or an actinide the orbital moment is
not quenched, g ≠ 2, and the ⟨j₂⟩ term is the difference between FullProf's
``MHO3`` and ``JHO3`` for the same ion (FullProf manual, § form factors).
Defaulting g to 2 for those would silently drop a term of order 10-30 % at
high angle, so :func:`magnetic_form_factor` **refuses by name** instead
(issue #257 A5).

**An ion the table does not carry is refused by name, never mapped to a
neighbour** (issue #202's rule for a new data table): Fe³⁺ and Fe²⁺ have
visibly different form factors and "the nearest ion" is how a moment comes out
5 % wrong with a small esd.

Provenance
----------
The coefficients are Brown's ITC Vol. C § 4.4.5 tabulation (3rd ed., 2004,
Tables 4.4.5.1-4.4.5.8, pp. 454-457).  Most rows were transcribed from the
public-domain ``periodictable`` package, which carries the CrysFML Fortran
table; ``ATTRIBUTION.md`` carries the row, and ``periodictable`` is **not** a
dependency of this package — the numbers are here, in source.

**Verified 2026-10-01 (#593), whole table.** Every ⟨j₀⟩ and ⟨j₂⟩ row
was compared, as curves on Brown's fit ranges, with two independent
renderings of Brown's fits: the 2004 print (read from the page image) and P.
J. Brown's own data file (signed "Jane Brown", dated 2013-09-19, mirrored in
the McPhase manual at
http://www2.cpfs.mpg.de/~rotter/homepage_mcphase/manual/node137.html; the
ILL "ffacts" pages are gone). The file was read for verification only and
nothing is copied from it (``ATTRIBUTION.md``). Of the 190 rows the print
carries, 188 agree with both renderings to the print's rounding. Two did
not: **Ni³⁺ ⟨j₀⟩ and ⟨j₂⟩**. Those rows were CrysFML's, and both of Brown's
renderings disagree with them (CrysFML's Ni³⁺ ⟨j₂⟩ is Brown's Ni⁴⁺ row digit
for digit). The physics agrees with Brown: with CrysFML's rows the ⟨r²⟩
steps Ni²⁺ → Ni³⁺ → Ni⁴⁺ are −25 to −28 % and then 0 to +1 %, where every
other 3d element steps −14 to −19 % and then −11 to −15 %. Ni³⁺ is now the
print's row, and so is V ⟨j₂⟩. CrysFML's V ⟨j₂⟩ is a refit that differs from
the print by at most 5 × 10⁻⁴ in f, and it was aligned with the print so
that the citation covers it. Both rows carry the print's three decimals on
the exponents. The rare-earth rows also reproduce the Dirac-Fock values
Brown fitted (Freeman & Desclaux 1979, *J. Magn. Magn. Mater.* **12**,
11-21, Table 7) to his printed fit error. The table is pinned by a
fingerprint and a self-consistency battery in
``tests/test_magnetic_form_factor_table.py``.

**Ce³⁺ is Brown's row printed as "Ce²⁺"** (issue #626, 2026-10-01).  The
row ITC Vol. C labels Ce²⁺ in Tables 4.4.5.3/.7/.11/.13 reproduces Freeman &
Desclaux's (1979, *J. Magn. Magn. Mater.* **12**, 11-21, Table 7) Dirac-Fock
**Ce³⁺** values at Brown's own printed fit error in all four orders.  Freeman
& Desclaux computed no Ce²⁺, and the row's ⟨r²⟩ (1.29 a.u., their Ce³⁺ is
1.31) lies below Nd²⁺'s, where a Ce²⁺ would lie above.  The label is a
misprint, carried by Brown's own data file too.  So the row is stored here
under ``"Ce3+"``, and ``"Ce2+"`` is refused by name with that reason
(:data:`_RETIRED`): no Ce²⁺ form factor is tabulated in any source this
module holds, and serving Ce³⁺ physics under a Ce²⁺ key would be silent.

Cross-checked against published rows: Fe³⁺ ⟨j₀⟩ against Gupta *et al.*
(arXiv:1309.3683), which cites Dianoux & Lander's *Neutron Data Booklet*, and
Mn²⁺ ⟨j₀⟩ against the MnF₂ polarised-neutron study of 2025 — seven of seven
coefficients each.

**Pr³⁺ and Pu³⁺ are computed tables, not published rows** (rietx #1804,
#1691).  ITC Vol. C carries no Pr row of any charge; the Pr³⁺ row this
table held until 2026-11 was Lisher & Forsyth's (1971) 5-parameter fit to
non-relativistic Hartree-Fock values, off the Dirac-Fock footing of every
other rare-earth row (its ⟨j₀⟩ misses a Dirac-Fock Pr³⁺ curve by 23 times its
printed fit error).  Brown's printed Pu³⁺ rows are fits to the **Pu⁵⁺** curve:
against Desclaux & Freeman's (1978, *J. Magn. Magn. Mater.* **8**, 119-129,
Table 6) Pu³⁺ block they score 20.6 (⟨j₀⟩) and 12.3 (⟨j₂⟩) times his printed
fit error, against a Dirac-Fock Pu⁵⁺ curve computed for rietx about 1 (their
Pu⁵⁺ block was not read), and ⟨j₀⟩(0.2 Å⁻¹) is 0.627
against 0.574.  Both ions are served from the computed Dirac-Fock tables
below, on their neighbours' footing; the Pu³⁺ table reproduces Desclaux &
Freeman's printed Pu³⁺ block to within 5.3 × 10⁻⁵ in all 84 cells.

**A bare element label is refused** (the magnetic-path owner's ruling of
2026-12-20, reversing the #1806 ruling of 2026-11-24 that read it as the
element's most common oxidation state).  The moment refined depends on which
oxidation state the form factor is, and a bare ``"Fe"`` leaves that choice
open; DESIGN-RULES Rule 1 has an input that leaves a choice open surfaced,
never settled by which reading most files mean.  So ``"Fe"`` raises
(:func:`bare_label_error`), listing the ions this table carries for Fe with
their share of one census of the ICSD (Ding, Kumagai, Oba & Burton 2020, SI
Table 1; :data:`_ICSD_REPORTS`) and the neutral spelling, and the caller
states one.  The X-ray scattering factor of a bare label is not touched: it
stays the neutral atom.

**The neutral atom is stated with a 0**: ``"Fe0"``.  Brown's bare ``Mo``,
``Tc``, ``Ru``, ``Rh`` and ``Pd`` rows are fits to singly charged M⁺ curves
(each matches an M⁺ 4dⁿ⁻³5s² configuration to his printed fit error and the
neutral ground configuration to nothing), so ``Mo0`` to ``Pd0`` are served
from computed neutral-atom tables (Hartree-Fock for the Hund's-rule term,
Brown's own footing): ``Mo0``, ``Tc0``, ``Ru0`` and ``Rh0`` in the ground
configuration, ``Pd0`` in the excited 4d⁹5s ³D, since the 4d¹⁰ ¹S ground
state has no open shell to carry a moment (its ⟨jₙ⟩ curves exist all the
same; ⟨j₀⟩ at s = 0.2 Å⁻¹ is 0.4646 against 0.4965).  Brown's other neutral
rows are kept, and :func:`approximation_name` names what each is: ``Sc0``
and ``Nb0`` are neutral atoms in an excited configuration, ``Ti0`` the
ground configuration in the non-Hund term ¹G (a state Clementi & Roetti 1974
list), ``V0``, ``Mn0``, ``Fe0``, ``Co0``, ``Cu0`` and ``Y0`` configuration
averages, and ``Cr0`` and ``Ni0`` match no configuration tried (footing not
identified).

**The 5d rows are Kobayashi, Nagao & Ito's (2011), a third stored form**
(rietx #1824, WP-1918 I-e).  ITC Vol. C carries no 5d row.  Their Tables 2-5
give ⟨j₀⟩ and ⟨j₂⟩ for 44 atoms and ions, Hf²⁺ to Au⁵⁺, computed with the
HFR version of Cowan's program for each printed configuration and fitted
over s = 0-1.5 Å⁻¹ with four exponentials and a constant (their eqs 8 and
9, p. 475)

    ⟨j₀⟩(s) = A·e^(−a·s²) + B·e^(−b·s²) + C·e^(−c·s²) + D·e^(−d·s²) + E
    ⟨j₂⟩(s) = s²·[the same form]

so a 5d row is stored and evaluated in its own nine-parameter form
(:data:`_J0_KOBAYASHI`, :func:`_jn_kobayashi`), never pressed into Brown's
seven (:func:`coefficients` refuses it).  For the neutral and singly charged
W, Re, Os and Ir they print two or three configurations.  An explicit label
(``"Re0"``, ``"Re1+"``) is served on the ground configuration (Cowan 1981
Table 4-3; NIST ASD for Ir⁺), and :func:`configuration_assumed` is the
warning that says so and how much the moment changes on the others (the
magnetic-path owner's ruling on #1824, 2026-12-01).  Au⁺'s only row is the
excited 5d⁹6s, since the 5d¹⁰ ¹S ground state has no open shell, as for
``Pd0``.  A bare 5d label (``"Ir"``) is refused as every bare label is,
naming the ions to state (:func:`bare_label_error`); :data:`_ICSD_REPORTS`
has no 5d row, so no share is quoted beside them.  g defaults to 2 for a 5d
ion, as for 3d and 4d: no free-ion Hund's-rule g is offered, because
spin-orbit coupling in a crystal field makes it wrong (Ir⁴⁺ is J_eff = ½),
so a caller who knows g states it, and :func:`g_not_stated` is the warning a
5d ion without one carries.

Computed curves
---------------
:data:`COMPUTED_FILE` (``rietx/data/mff_computed.dat``) holds every curve
this package computed for itself, and its header says so: **computed for
rietx, not peer-reviewed**.  Each block names its code (Cowan's RCN, Mod
36.2.5; GRASP2018), its footing and its configuration, and the repository's
``tools/magnetic_form_factors/`` holds the decks and scripts that regenerate
and check it.  Two kinds of block, both ⟨jₙ⟩ on s = 0.01 Å⁻¹ steps to
:data:`TABLE_S_MAX` = 6 Å⁻¹, read with one cubic spline
(:func:`tabulated_spline`):

* **tables**, s = 0-6, which serve an ion on their own (:data:`_TABLE_KEY`):
  the ten high-charge 4d ions Ru³⁺-Ru⁶⁺, Rh⁴⁺, Tc⁴⁺, Mo³⁺-Mo⁵⁺, Nb⁴⁺ (Cowan
  HFR, the method of Kobayashi, Nagao & Ito 2011, on the configuration
  average);
  the neutral Mo, Tc, Ru, Rh and Pd atoms; Pr³⁺ and Pu³⁺ (GRASP2018
  Dirac-Fock).
  They carry ⟨j₄⟩ too, which nothing here evaluates.
* **tails**, from the end of a row's fitted range to s = 6, one per Brown
  or Kobayashi row, on that row's own footing: Hartree-Fock for the 3d and
  4d rows (Brown's own, Clementi & Roetti's), Dirac-Fock for the rare earths
  and actinides (Freeman & Desclaux 1979; Desclaux & Freeman 1978), Cowan
  HFR configuration averages for the 5d rows (Kobayashi, Nagao & Ito name
  the program and the configuration, not the average; the averaged curves
  reproduce each of their 88 rows to its printed fit error, 100 × rms/e =
  0.98-1.01).

Fitted ranges and tails
-----------------------
**Every Brown row is a least-squares fit over a stated range of s, and past
that range it is not a form factor** (Mn²⁺ ⟨j₀⟩ carries e^(+0.609·s²) and
reached 1.01 at s = 3 Å⁻¹ and 1.4 × 10⁷ at s = 6, rietx #1796).  Brown
fitted the 3d and 4d rows over s = 0-1.5 Å⁻¹, the rare-earth rows over
0-1.2 Å⁻¹ and the actinide rows out to 1.5 Å⁻¹ (ITC Vol. C § 4.4.5,
p. 461); Kobayashi, Nagao & Ito fitted the 5d rows over 0-1.5 Å⁻¹ (p. 475),
and everything said here of a Brown row holds for theirs.  So a Brown row
is his analytic form exactly up to that end
(:func:`fitted_range`), then blended onto its computed tail over
:data:`TAIL_BLEND_WIDTH` = 0.2 Å⁻¹ by the C² quintic 10t³ − 15t⁴ + 6t⁵, and
the tail beyond.  A fit whose reflections pass a Brown row's range carries
``MAGNETIC_FORM_FACTOR_COMPUTED_TAIL`` once per pattern (in a joint fit, on
each histogram that reaches it; :func:`past_fitted_range` is the one
comparison).  Past s = 6 Å⁻¹ every row is refused, before any work,
by :func:`j0`, :func:`j2`, :func:`magnetic_form_factor` and the forward
model's stage compile alike (:func:`past_table_end`).

**Every curve here is a free-ion curve.**  Beyond about s = 1.2 Å⁻¹ a
crystal's form factor departs from any free-ion one: covalency expands the
radial density, and the aspherical ⟨j₄⟩ term the dipole approximation drops
can exceed ⟨j₀⟩ there.  The manual's section on the dipole approximation
states the sizes.

``periodictable`` also carries a pre-combined "J" entry for Ce²⁺, Ce³⁺ and
Pr³⁺ (``add_form_factor("J", ...)``) that looks, at first glance, like it
could supply a Ce³⁺ row — but its own module docstring says the combination
it uses does not actually follow the ⟨j₀⟩ + (2/g − 1)⟨j₂⟩ (or any stated)
formula "in practice", and a single combined curve cannot be decomposed back
into separate ⟨j₀⟩(s) and ⟨j₂⟩(s) without knowing which g it assumed. It was
not used here for that reason either.

References
----------
* Brown, P. J. *International Tables for Crystallography* Vol. C, § 4.4.5 —
  the ⟨jₙ⟩ coefficients and the analytic form.
* Freeman, A. J. & Desclaux, J. P. (1979). *J. Magn. Magn. Mater.* **12**,
  11-21 — the Dirac-Fock ⟨jₙ⟩ values Brown fitted for the rare-earth rows;
  the evidence that his "Ce²⁺" row is Ce³⁺.
* Desclaux, J. P. & Freeman, A. J. (1978). *J. Magn. Magn. Mater.* **8**,
  119-129 — the Dirac-Fock actinide values Brown fitted; Table 6's Pu³⁺ block
  checks the computed Pu³⁺ table and shows his printed Pu³⁺ row is not Pu³⁺
  (it matches a Pu⁵⁺ curve computed for rietx).
* Clementi, E. & Roetti, C. (1974). *At. Data Nucl. Data Tables* **14**,
  177-478 — the Hartree-Fock wavefunctions Brown fitted the 3d/4d rows to.
* Cowan, R. D. (1981). *The Theory of Atomic Structure and Spectra*
  (University of California Press) — RCN, the code of the 3d/4d/5d curves;
  Table 4-3 (p. 119, after Moore 1970, NSRDS-NBS 34), the ground
  configurations of the neutral and singly charged 5d atoms served.
* Froese Fischer, C., Gaigalas, G., Jönsson, P. & Bieroń, J. (2019).
  *Comput. Phys. Commun.* **237**, 184-187 — GRASP2018, the code of the
  4f/5f curves.
* Kobayashi, K., Nagao, T. & Ito, M. (2011). *Acta Cryst.* A **67**, 473-480,
  https://doi.org/10.1107/S010876731102633X — the 5d rows (Tables 2-5) and
  their form (eqs 8 and 9); HFR, the method of the high-charge 4d tables.
* Kramida, A., Ralchenko, Yu., Reader, J. & NIST ASD Team (2024). *NIST
  Atomic Spectra Database* (ver. 5.12), https://doi.org/10.18434/T4W30F —
  the Ir⁺ ground level (⁵F₅, 5d⁷6s), which Cowan's Table 4-3 leaves blank.
* Ding, Y., Kumagai, Y., Oba, F. & Burton, L. A. (2020). *J. Phys. Chem.
  Lett.* **11**, 8264-8267, https://doi.org/10.1021/acs.jpclett.0c02072 —
  the ICSD census of oxidation states (SI Table 1) a bare label is read
  through.
* Halpern, O. & Johnson, M. H. (1939). *Phys. Rev.* **55**, 898 — magnetic
  neutron scattering by an atom with a magnetization density.
* Rodríguez-Carvajal, J. (1993). *Physica B* **192**, 55 — FullProf; the
  manual's § form factors is where the ⟨j₀⟩-only and ⟨j₀⟩ + c₂⟨j₂⟩ spellings
  of the same ion are named apart.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files
from typing import Literal

import numpy as np
from scipy.interpolate import CubicSpline

from ..._about import DATA_PACKAGE
from ...backend import get_backend

#: (A, a, B, b, C, c, D) of one Brown-shaped ⟨jₙ⟩ fit.
Coefficients = tuple[float, float, float, float, float, float, float]

#: Atomic numbers whose ions need an explicit ``g``: the lanthanides (Ce-Lu)
#: and the actinides (Th-Cm).  Not "f block" as a shell-filling statement — it
#: is the list of elements in this table whose ⟨j₂⟩ term is not negligible,
#: and La (Z 57) is excluded because nothing here carries a La row anyway.
_G_REQUIRED_Z = frozenset(range(58, 72)) | frozenset(range(90, 97))

_ION = re.compile(r"^([A-Z][a-z]?)(?:(\d+)([+-])|(0))?$")

#: ⟨j₀⟩ coefficients, keyed by ion (``"Cr"``, ``"Cr3+"``).  89 rows: the 3d
#: and 4d transition series, the 4f rare earths and the 5f actinides Brown's
#: table carries, less the rows served from a computed table instead
#: (:data:`_TABLE_KEY`: his Pu³⁺, and his bare Mo, Tc, Ru, Rh and Pd, which
#: are M⁺ curves).
_J0: dict[str, Coefficients] = {
    "Sc": (0.2512, 90.0296, 0.329, 39.4021, 0.4235, 14.3222, -0.0043),
    "Sc1+": (0.4889, 51.1603, 0.5203, 14.0764, -0.0286, 0.1792, 0.0185),
    "Sc2+": (0.5048, 31.4035, 0.5186, 10.9897, -0.0241, 1.1831, 0.0),
    "Ti": (0.4657, 33.5898, 0.549, 9.8791, -0.0291, 0.3232, 0.0123),
    "Ti1+": (0.5093, 36.7033, 0.5032, 10.3713, -0.0263, 0.3106, 0.0116),
    "Ti2+": (0.5091, 24.9763, 0.5162, 8.7569, -0.0281, 0.916, 0.0015),
    "Ti3+": (0.3571, 22.8413, 0.6688, 8.9306, -0.0354, 0.4833, 0.0099),
    "V": (0.4086, 28.8109, 0.6077, 8.5437, -0.0295, 0.2768, 0.0123),
    "V1+": (0.4444, 32.6479, 0.5683, 9.0971, -0.2285, 0.0218, 0.215),
    "V2+": (0.4085, 23.8526, 0.6091, 8.2456, -0.1676, 0.0415, 0.1496),
    "V3+": (0.3598, 19.3364, 0.6632, 7.6172, -0.3064, 0.0296, 0.2835),
    "V4+": (0.3106, 16.816, 0.7198, 7.0487, -0.0521, 0.302, 0.0221),
    "Cr": (0.1135, 45.199, 0.3481, 19.4931, 0.5477, 7.3542, -0.0092),
    "Cr1+": (-0.0977, 0.047, 0.4544, 26.0054, 0.5579, 7.4892, 0.0831),
    "Cr2+": (1.2024, -0.0055, 0.4158, 20.5475, 0.6032, 6.956, -1.2218),
    "Cr3+": (-0.3094, 0.0274, 0.368, 17.0355, 0.6559, 6.5236, 0.2856),
    "Cr4+": (-0.232, 0.0433, 0.3101, 14.9518, 0.7182, 6.1726, 0.2042),
    "Mn": (0.2438, 24.9629, 0.1472, 15.6728, 0.6189, 6.5403, -0.0105),
    "Mn1+": (-0.0138, 0.4213, 0.4231, 24.668, 0.5905, 6.6545, -0.001),
    "Mn2+": (0.422, 17.684, 0.5948, 6.005, 0.0043, -0.609, -0.0219),
    "Mn3+": (0.4198, 14.2829, 0.6054, 5.4689, 0.9241, -0.0088, -0.9498),
    "Mn4+": (0.376, 12.5661, 0.6602, 5.1329, -0.0372, 0.563, 0.0011),
    "Fe": (0.0706, 35.0085, 0.3589, 15.3583, 0.5819, 5.5606, -0.0114),
    "Fe1+": (0.1251, 34.9633, 0.3629, 15.5144, 0.5223, 5.5914, -0.0105),
    "Fe2+": (0.0263, 34.9597, 0.3668, 15.9435, 0.6188, 5.5935, -0.0119),
    "Fe3+": (0.3972, 13.2442, 0.6295, 4.9034, -0.0314, 0.3496, 0.0044),
    "Fe4+": (0.3782, 11.38, 0.6556, 4.592, -0.0346, 0.4833, 0.0005),
    "Co": (0.4139, 16.1616, 0.6013, 4.7805, -0.1518, 0.021, 0.1345),
    "Co1+": (0.099, 33.1252, 0.3645, 15.1768, 0.547, 5.0081, -0.0109),
    "Co2+": (0.4332, 14.3553, 0.5857, 4.6077, -0.0382, 0.1338, 0.0179),
    "Co3+": (0.3902, 12.5078, 0.6324, 4.4574, -0.15, 0.0343, 0.1272),
    "Co4+": (0.3515, 10.7785, 0.6778, 4.2343, -0.0389, 0.2409, 0.0098),
    "Ni": (-0.0172, 35.7392, 0.3174, 14.2689, 0.7136, 4.5661, -0.0143),
    "Ni1+": (0.0705, 35.8561, 0.3984, 13.8042, 0.5427, 4.3965, -0.0118),
    "Ni2+": (0.0163, 35.8826, 0.3916, 13.2233, 0.6052, 4.3388, -0.0133),
    "Ni3+": (0.0012, 35.000, 0.3468, 11.987, 0.6667, 4.252, -0.0148),   # ITC-C 2004 T 4.4.5.1, p. 454
    "Ni4+": (-0.009, 35.8614, 0.2776, 11.7904, 0.7474, 4.2011, -0.0163),
    "Cu": (0.0909, 34.9838, 0.4088, 11.4432, 0.5128, 3.8248, -0.0124),
    "Cu1+": (0.0749, 34.9656, 0.4147, 11.7642, 0.5238, 3.8497, -0.0127),
    "Cu2+": (0.0232, 34.9686, 0.4023, 11.564, 0.5882, 3.8428, -0.0137),
    "Cu3+": (0.0031, 34.9074, 0.3582, 10.9138, 0.6531, 3.8279, -0.0147),
    "Cu4+": (-0.0132, 30.6817, 0.2801, 11.1626, 0.749, 3.8172, -0.0165),
    "Y": (0.5915, 67.6081, 1.5123, 17.9004, -1.113, 14.1359, 0.008),
    "Zr": (0.4106, 59.9961, 1.0543, 18.6476, -0.4751, 10.54, 0.0106),
    "Zr1+": (0.4532, 59.5948, 0.7834, 21.4357, -0.2451, 9.036, 0.0098),
    "Nb": (0.3946, 49.2297, 1.3197, 14.8216, -0.7269, 9.6156, 0.0129),
    "Nb1+": (0.4572, 49.9182, 1.0274, 15.7256, -0.4962, 9.1573, 0.0118),
    "Mo1+": (0.35, 48.0354, 1.0305, 15.0604, -0.3929, 7.479, 0.0139),
    "Tc1+": (0.2674, 48.9566, 0.9569, 15.1413, -0.2387, 5.4578, 0.016),
    "Ru1+": (0.441, 33.3086, 1.4775, 9.5531, -0.9361, 6.722, 0.0176),
    "Rh1+": (0.3342, 29.7564, 1.2209, 9.4384, -0.5755, 5.332, 0.021),
    "Pd1+": (0.5033, 24.5037, 1.9982, 6.9082, -1.524, 5.5133, 0.0213),
    "Ce3+": (0.2953, 17.6846, 0.2923, 6.7329, 0.4313, 5.3827, -0.0194),   # printed "Ce2+"
    "Nd2+": (0.1645, 25.0453, 0.2522, 11.9782, 0.6012, 4.9461, -0.018),
    "Nd3+": (0.054, 25.0293, 0.3101, 12.102, 0.6575, 4.7223, -0.0216),
    "Sm2+": (0.0909, 25.2032, 0.3037, 11.8562, 0.625, 4.2366, -0.02),
    "Sm3+": (0.0288, 25.2068, 0.2973, 11.8311, 0.6954, 4.2117, -0.0213),
    "Eu2+": (0.0755, 25.296, 0.3001, 11.5993, 0.6438, 4.0252, -0.0196),
    "Eu3+": (0.0204, 25.3078, 0.301, 11.4744, 0.7005, 3.942, -0.022),
    "Gd2+": (0.0636, 25.3823, 0.3033, 11.2125, 0.6528, 3.7877, -0.0199),
    "Gd3+": (0.0186, 25.3867, 0.2895, 11.1421, 0.7135, 3.752, -0.0217),
    "Tb2+": (0.0547, 25.5086, 0.3171, 10.5911, 0.649, 3.5171, -0.0212),
    "Tb3+": (0.0177, 25.5095, 0.2921, 10.5769, 0.7133, 3.5122, -0.0231),
    "Dy2+": (0.1308, 18.3155, 0.3118, 7.6645, 0.5795, 3.1469, -0.0226),
    "Dy3+": (0.1157, 15.0732, 0.327, 6.7991, 0.5821, 3.0202, -0.0249),
    "Ho2+": (0.0995, 18.1761, 0.3305, 7.8556, 0.5921, 2.9799, -0.023),
    "Ho3+": (0.0566, 18.3176, 0.3365, 7.688, 0.6317, 2.9427, -0.0248),
    "Er2+": (0.1122, 18.1223, 0.3462, 6.9106, 0.5649, 2.7614, -0.0235),
    "Er3+": (0.0586, 17.9802, 0.354, 7.0964, 0.6126, 2.7482, -0.0251),
    "Tm2+": (0.0983, 18.3236, 0.338, 6.9178, 0.5875, 2.6622, -0.0241),
    "Tm3+": (0.0581, 15.0922, 0.2787, 7.8015, 0.6854, 2.7931, -0.0224),
    "Yb2+": (0.0855, 18.5123, 0.2943, 7.3734, 0.6412, 2.6777, -0.0213),
    "Yb3+": (0.0416, 16.0949, 0.2849, 7.8341, 0.6961, 2.6725, -0.0229),
    "U3+": (0.5058, 23.2882, 1.3464, 7.0028, -0.8724, 4.8683, 0.0192),
    "U4+": (0.3291, 23.5475, 1.0836, 8.454, -0.434, 4.1196, 0.0214),
    "U5+": (0.365, 19.8038, 3.2199, 6.2818, -2.6077, 5.301, 0.0233),
    "Np3+": (0.5157, 20.8654, 2.2784, 5.893, -1.8163, 4.8457, 0.0211),
    "Np4+": (0.4206, 19.8046, 2.8004, 5.9783, -2.2436, 4.9848, 0.0228),
    "Np5+": (0.3692, 18.19, 3.151, 5.85, -2.5446, 4.9164, 0.0248),
    "Np6+": (0.2929, 17.5611, 3.4866, 5.7847, -2.8066, 4.8707, 0.0267),
    "Pu4+": (0.4934, 16.8355, 1.6394, 5.6384, -1.1581, 4.1399, 0.0248),
    "Pu5+": (0.3888, 16.5592, 2.0362, 5.6567, -1.4515, 4.2552, 0.0267),
    "Pu6+": (0.3172, 16.0507, 3.4654, 5.3507, -2.8102, 4.5133, 0.0281),
    "Am2+": (0.4743, 21.7761, 1.58, 5.6902, -1.0779, 4.1451, 0.0218),
    "Am3+": (0.4239, 19.5739, 1.4573, 5.8722, -0.9052, 3.9682, 0.0238),
    "Am4+": (0.3737, 17.8625, 1.3521, 6.0426, -0.7514, 3.7199, 0.0258),
    "Am5+": (0.2956, 17.3725, 1.4525, 6.0734, -0.7755, 3.6619, 0.0277),
    "Am6+": (0.2302, 16.9533, 1.4864, 6.1159, -0.7457, 3.5426, 0.0294),
    "Am7+": (0.3601, 12.7299, 1.964, 5.1203, -1.356, 3.7142, 0.0316),
}

#: ⟨j₂⟩ coefficients, same keys: every ion of :data:`_J0`.
_J2: dict[str, Coefficients] = {
    "Sc": (10.8172, 54.327, 4.7353, 14.847, 0.6071, 4.218, 0.0011),
    "Sc1+": (8.5021, 34.285, 3.2116, 10.994, 0.4244, 3.605, 0.0009),
    "Sc2+": (4.3683, 28.654, 3.7231, 10.823, 0.6074, 3.668, 0.0014),
    "Ti": (4.3583, 36.056, 3.823, 11.133, 0.6855, 3.469, 0.002),
    "Ti1+": (6.1567, 27.275, 2.6833, 8.983, 0.407, 3.052, 0.0011),
    "Ti2+": (4.3107, 18.348, 2.096, 6.797, 0.2984, 2.548, 0.0007),
    "Ti3+": (3.3717, 14.444, 1.8258, 5.713, 0.247, 2.265, 0.0005),
    "V": (3.7600, 21.831, 2.4026, 7.546, 0.4464, 2.663, 0.0017),   # ITC-C 2004 T 4.4.5.5, p. 456
    "V1+": (4.7474, 23.323, 2.3609, 7.808, 0.4105, 2.706, 0.0014),
    "V2+": (3.4386, 16.53, 1.9638, 6.141, 0.2997, 2.267, 0.0009),
    "V3+": (2.3005, 14.682, 2.0364, 6.13, 0.4099, 2.382, 0.0014),
    "V4+": (1.8377, 12.267, 1.8247, 5.458, 0.3979, 2.248, 0.0012),
    "Cr": (3.4085, 20.127, 2.1006, 6.802, 0.4266, 2.394, 0.0019),
    "Cr1+": (3.7768, 20.346, 2.1028, 6.893, 0.401, 2.411, 0.0017),
    "Cr2+": (2.6422, 16.06, 1.9198, 6.253, 0.4446, 2.372, 0.002),
    "Cr3+": (1.6262, 15.066, 2.0618, 6.284, 0.5281, 2.368, 0.0023),
    "Cr4+": (1.0293, 13.95, 1.9933, 6.059, 0.5974, 2.346, 0.0027),
    "Mn": (2.6681, 16.06, 1.7561, 5.64, 0.3675, 2.049, 0.0017),
    "Mn1+": (3.2953, 18.695, 1.8792, 6.24, 0.3927, 2.201, 0.0022),
    "Mn2+": (2.0515, 15.556, 1.8841, 6.063, 0.4787, 2.232, 0.0027),
    "Mn3+": (1.2427, 14.997, 1.9567, 6.118, 0.5732, 2.258, 0.0031),
    "Mn4+": (0.7879, 13.886, 1.8717, 5.743, 0.5981, 2.182, 0.0034),
    "Fe": (1.9405, 18.473, 1.9566, 6.323, 0.5166, 2.161, 0.0036),
    "Fe1+": (2.629, 18.66, 1.8704, 6.331, 0.469, 2.163, 0.0031),
    "Fe2+": (1.649, 16.559, 1.9064, 6.133, 0.5206, 2.137, 0.0035),
    "Fe3+": (1.3602, 11.998, 1.5188, 5.003, 0.4705, 1.991, 0.0038),
    "Fe4+": (1.5582, 8.275, 1.1863, 3.279, 0.1366, 1.107, -0.0022),
    "Co": (1.9678, 14.17, 1.4911, 4.948, 0.3844, 1.797, 0.0027),
    "Co1+": (2.4097, 16.161, 1.578, 5.46, 0.4095, 1.914, 0.0031),
    "Co2+": (1.9049, 11.644, 1.3159, 4.357, 0.3146, 1.645, 0.0017),
    "Co3+": (1.7058, 8.859, 1.1409, 3.309, 0.1474, 1.09, -0.0025),
    "Co4+": (1.311, 8.025, 1.1551, 3.179, 0.1608, 1.13, -0.0011),
    "Ni": (1.0302, 12.252, 1.4669, 4.745, 0.4521, 1.744, 0.0036),
    "Ni1+": (2.104, 14.866, 1.4302, 5.071, 0.4031, 1.778, 0.0034),
    "Ni2+": (1.708, 11.016, 1.2147, 4.103, 0.315, 1.533, 0.0018),
    "Ni3+": (1.4683, 8.671, 0.1794, 1.106, 1.1068, 3.257, -0.0023),   # ITC-C 2004 T 4.4.5.5, p. 456
    "Ni4+": (1.1612, 7.7, 1.0027, 3.263, 0.2719, 1.378, 0.0025),
    "Cu": (1.9182, 14.49, 1.3329, 4.73, 0.3842, 1.639, 0.0035),
    "Cu1+": (1.8814, 13.433, 1.2809, 4.545, 0.3646, 1.602, 0.0033),
    "Cu2+": (1.5189, 10.478, 1.1512, 3.813, 0.2918, 1.398, 0.0017),
    "Cu3+": (1.2797, 8.45, 1.0315, 3.28, 0.2401, 1.25, 0.0015),
    "Cu4+": (0.9568, 7.448, 0.9099, 3.396, 0.3729, 1.494, 0.0049),
    "Y": (14.4084, 44.658, 5.1045, 14.904, -0.0535, 3.319, 0.0028),
    "Zr": (10.1378, 35.337, 4.7734, 12.545, -0.0489, 2.672, 0.0036),
    "Zr1+": (11.8722, 34.92, 4.0502, 12.127, -0.0632, 2.828, 0.0034),
    "Nb": (7.4796, 33.179, 5.0884, 11.571, -0.0281, 1.564, 0.0047),
    "Nb1+": (8.7735, 33.285, 4.6556, 11.605, -0.0268, 1.539, 0.0044),
    "Mo1+": (7.2367, 28.128, 4.0705, 9.923, -0.0317, 1.455, 0.0049),
    "Tc1+": (6.4056, 24.824, 3.54, 8.611, -0.0366, 1.485, 0.0044),
    "Ru1+": (5.2826, 23.683, 3.5813, 8.152, -0.0257, 0.426, 0.0131),
    "Rh1+": (4.026, 18.95, 3.1663, 7.0, -0.0296, 0.486, 0.0127),
    "Pd1+": (4.2749, 17.9, 2.7021, 6.354, -0.0258, 0.7, 0.0071),
    "Ce3+": (0.9809, 18.063, 1.8413, 7.769, 0.9905, 2.845, 0.012),   # printed "Ce2+"
    "Nd2+": (1.453, 18.34, 1.6196, 7.285, 0.8752, 2.622, 0.0126),
    "Nd3+": (0.6751, 18.342, 1.6272, 7.26, 0.9644, 2.602, 0.015),
    "Sm2+": (1.036, 18.425, 1.4769, 7.032, 0.881, 2.437, 0.0152),
    "Sm3+": (0.4707, 18.43, 1.4261, 7.034, 0.9574, 2.439, 0.0182),
    "Eu2+": (0.897, 18.443, 1.3769, 7.005, 0.906, 2.421, 0.019),
    "Eu3+": (0.3985, 18.451, 1.3307, 6.956, 0.9603, 2.378, 0.0197),
    "Gd2+": (0.7756, 18.469, 1.3124, 6.899, 0.8956, 2.338, 0.0199),
    "Gd3+": (0.3347, 18.476, 1.2465, 6.877, 0.9537, 2.318, 0.0217),
    "Tb2+": (0.6688, 18.491, 1.2487, 6.822, 0.8888, 2.275, 0.0215),
    "Tb3+": (0.2892, 18.497, 1.1678, 6.797, 0.9437, 2.257, 0.0232),
    "Dy2+": (0.5917, 18.511, 1.1828, 6.747, 0.8801, 2.214, 0.0229),
    "Dy3+": (0.2523, 18.517, 1.0914, 6.736, 0.9345, 2.208, 0.025),
    "Ho2+": (0.5094, 18.515, 1.1234, 6.706, 0.8727, 2.159, 0.0242),
    "Ho3+": (0.2188, 18.516, 1.024, 6.707, 0.9251, 2.161, 0.0268),
    "Er2+": (0.4693, 18.528, 1.0545, 6.649, 0.8679, 2.12, 0.0261),
    "Er3+": (0.171, 18.534, 0.9879, 6.625, 0.9044, 2.1, 0.0278),
    "Tm2+": (0.4198, 18.542, 0.9959, 6.6, 0.8593, 2.082, 0.0284),
    "Tm3+": (0.176, 18.542, 0.9105, 6.579, 0.897, 2.062, 0.0294),
    "Yb2+": (0.3852, 18.55, 0.9415, 6.551, 0.8492, 2.043, 0.0301),
    "Yb3+": (0.157, 18.555, 0.8484, 6.54, 0.888, 2.037, 0.0318),
    "U3+": (4.1582, 16.534, 2.4675, 5.952, -0.0252, 0.765, 0.0057),
    "U4+": (3.7449, 13.894, 2.6453, 4.863, -0.5218, 3.192, 0.0009),
    "U5+": (3.0724, 12.546, 2.3076, 5.231, -0.0644, 1.474, 0.0035),
    "Np3+": (3.717, 15.133, 2.3216, 5.503, -0.0275, 0.8, 0.0052),
    "Np4+": (2.9203, 14.646, 2.5979, 5.559, -0.0301, 0.367, 0.0141),
    "Np5+": (2.3308, 13.654, 2.7219, 5.494, -0.1357, 0.049, 0.1224),
    "Np6+": (1.8245, 13.18, 2.8508, 5.407, -0.1579, 0.044, 0.1438),
    "Pu4+": (2.7244, 12.926, 2.3387, 5.163, -0.13, 0.046, 0.1177),
    "Pu5+": (2.1409, 12.832, 2.5664, 5.152, -0.1338, 0.046, 0.121),
    "Pu6+": (1.7262, 12.324, 2.6652, 5.066, -0.1695, 0.041, 0.155),
    "Am2+": (3.5237, 15.955, 2.2855, 5.195, -0.0142, 0.585, 0.0033),
    "Am3+": (2.8622, 14.733, 2.4099, 5.144, -0.1326, 0.031, 0.1233),
    "Am4+": (2.4141, 12.948, 2.3687, 4.945, -0.249, 0.022, 0.2371),
    "Am5+": (2.0109, 12.053, 2.4155, 4.836, -0.2264, 0.027, 0.2128),
    "Am6+": (1.6778, 11.337, 2.4531, 4.725, -0.2043, 0.034, 0.1892),
    "Am7+": (1.8845, 9.161, 2.0746, 4.042, -0.1318, 1.723, 0.002),
}

#: (A, a, B, b, C, c, D, d, E) of one Kobayashi-shaped ⟨jₙ⟩ fit: four
#: exponentials and a constant, not Brown's three (:data:`Coefficients`).
KobayashiCoefficients = tuple[float, float, float, float, float, float, float,
                              float, float]

#: ⟨j₀⟩ coefficients of the 5d rows, keyed as :data:`_J0` is (a neutral atom
#: by its bare symbol, ``"W"``; the public label is ``"W0"``).  44 rows:
#: Kobayashi, Nagao & Ito (2011), *Acta Cryst.* A **67**, 473-480,
#: doi:10.1107/S010876731102633X, Tables 2 (Hf-Re) and 3 (Os-Au), p. 477,
#: transcribed digit for digit from the page images (every one of the 1704
#: cells of Tables 2-7 checked against the render, none disagreeing).  Their
#: form, eq. (8), p. 475:
#: A e^(−a s²) + B e^(−b s²) + C e^(−c s²) + D e^(−d s²) + E, fitted over
#: s = 0-1.5 Å⁻¹ at 0.01 to radial integrals from Cowan's program (HFR).
#: Where they print several configurations of one label (W, Re, Os, Ir neutral
#: and singly charged) the row here is the ground configuration
#: (:data:`_KOBAYASHI_GROUND_SOURCE`) and the others are in
#: :data:`_KOBAYASHI_OTHER`.  Their only Au⁺ row is the excited 6s¹5d⁹: the
#: 5d¹⁰ ¹S ground state has no open shell to carry a moment (as for ``Pd0``).
_J0_KOBAYASHI: dict[str, KobayashiCoefficients] = {
    "Hf2+": (0.4229, 50.465, 0.7333, 23.865, -0.3798, 4.051, 0.2252, 2.497, -0.0018),
    "Hf3+": (0.3555, 40.954, 0.8483, 21.726, -0.4116, 4.305, 0.2101, 2.349, -0.0023),
    "Ta2+": (0.3976, 45.095, 0.7746, 21.028, -0.6098, 3.471, 0.4395, 2.570, -0.0020),
    "Ta3+": (0.3611, 36.921, 0.8579, 19.195, -0.4945, 3.857, 0.2781, 2.303, -0.0026),
    "Ta4+": (0.3065, 31.817, 0.9611, 17.749, -0.5463, 3.979, 0.2816, 2.232, -0.0030),
    "W": (0.3653, 53.965, 0.7926, 20.078, -0.8142, 3.030, 0.6581, 2.476, -0.0023),
    "W1+": (0.3834, 46.233, 0.7890, 19.278, -1.4650, 2.947, 1.2945, 2.628, -0.0022),
    "W2+": (0.3876, 40.340, 0.8008, 18.621, -1.3911, 2.995, 1.2048, 2.627, -0.0023),
    "W3+": (0.3610, 33.519, 0.8717, 17.176, -0.6183, 3.445, 0.3883, 2.276, -0.0028),
    "W4+": (0.3221, 29.047, 0.9574, 15.979, -0.6287, 3.597, 0.3525, 2.174, -0.0033),
    "W5+": (0.2725, 25.966, 1.0558, 14.954, -0.6990, 3.643, 0.3745, 2.145, -0.0037),
    "Re": (0.3548, 47.108, 0.8210, 17.769, -9.8674, 2.599, 9.6938, 2.556, -0.0027),
    "Re1+": (0.3736, 41.151, 0.8160, 17.158, -7.0396, 2.642, 6.8523, 2.577, -0.0026),
    "Re2+": (0.3825, 36.336, 0.8218, 16.636, -8.7220, 2.657, 8.5201, 2.601, -0.0026),
    "Re3+": (0.3585, 30.671, 0.8863, 15.527, -0.8682, 3.047, 0.6263, 2.280, -0.0030),
    "Re4+": (0.2974, 27.372, 0.9826, 14.807, -1.8869, 2.840, 1.6100, 2.476, -0.0031),
    "Re5+": (0.3143, 23.522, 1.0276, 13.505, -0.7438, 3.393, 0.4059, 2.030, -0.0041),
    "Re6+": (0.2146, 22.496, 1.1616, 13.064, -1.0455, 3.162, 0.6734, 2.196, -0.0041),
    "Os": (0.3467, 41.778, 0.8458, 15.918, -5.6370, 2.459, 5.4472, 2.381, -0.0032),
    "Os1+": (0.3666, 36.997, 0.8390, 15.425, -2.6944, 2.537, 2.4916, 2.360, -0.0031),
    "Os2+": (0.3786, 33.005, 0.8412, 14.990, -7.0632, 2.503, 6.8462, 2.433, -0.0030),
    "Os3+": (0.3557, 28.222, 0.9002, 14.140, -2.5972, 2.601, 2.3444, 2.376, -0.0032),
    "Os4+": (0.3337, 24.723, 0.9655, 13.288, -0.9653, 2.906, 0.6698, 2.117, -0.0037),
    "Os5+": (0.3055, 22.152, 1.0395, 12.529, -0.9158, 3.016, 0.5750, 2.032, -0.0042),
    "Os6+": (0.2714, 20.218, 1.1211, 11.851, -0.9773, 3.050, 0.5894, 2.005, -0.0046),
    "Os7+": (0.2101, 19.108, 1.2240, 11.347, -1.2543, 2.933, 0.8250, 2.088, -0.0048),
    "Ir": (0.3400, 37.499, 0.8675, 14.402, -2.3703, 2.370, 2.1661, 2.177, -0.0037),
    "Ir1+": (0.3604, 33.570, 0.8597, 13.993, -2.1686, 2.412, 1.9518, 2.188, -0.0036),
    "Ir2+": (0.3802, 30.032, 0.8550, 13.567, -1.6185, 2.488, 1.3866, 2.162, -0.0035),
    "Ir3+": (0.3678, 25.828, 0.9065, 12.788, -0.8587, 2.745, 0.5883, 1.960, -0.0040),
    "Ir4+": (0.3969, 22.050, 0.9310, 11.768, -0.7090, 3.017, 0.3857, 1.778, -0.0047),
    "Ir5+": (0.3059, 20.759, 1.0432, 11.622, -1.3457, 2.655, 1.0008, 2.066, -0.0043),
    "Ir6+": (0.2854, 18.867, 1.1123, 10.982, -1.1403, 2.782, 0.7475, 1.959, -0.0049),
    "Pt1+": (0.3664, 33.503, 0.8449, 13.303, -2.6192, 2.227, 2.4116, 2.059, -0.0041),
    "Pt2+": (0.3701, 27.799, 0.8761, 12.480, -3.2959, 2.258, 3.0535, 2.106, -0.0040),
    "Pt3+": (0.3606, 24.052, 0.9205, 11.833, -4.0612, 2.271, 3.7841, 2.133, -0.0041),
    "Pt4+": (0.3429, 21.358, 0.9753, 11.261, -2.2859, 2.357, 1.9719, 2.074, -0.0043),
    "Pt5+": (0.3649, 18.762, 1.0102, 10.456, -0.8785, 2.765, 0.5087, 1.737, -0.0053),
    "Pt6+": (0.2877, 17.780, 1.1111, 10.263, -1.9416, 2.432, 1.5477, 2.015, -0.0049),
    "Au1+": (0.3475, 28.294, 0.8964, 11.794, -4.5383, 2.086, 4.2988, 1.983, -0.0047),
    "Au2+": (0.3664, 25.714, 0.8919, 11.488, -1.7302, 2.207, 1.4763, 1.908, -0.0046),
    "Au3+": (0.3639, 22.330, 0.9313, 10.883, -1.1359, 2.355, 0.8455, 1.809, -0.0048),
    "Au4+": (0.3472, 19.944, 0.9807, 10.424, -3.8228, 2.169, 3.4995, 2.009, -0.0047),
    "Au5+": (0.3292, 18.073, 1.0376, 9.957, -2.2028, 2.257, 1.8410, 1.938, -0.0050),
}

#: ⟨j₂⟩ coefficients, same keys: Kobayashi, Nagao & Ito (2011) Tables 4 and
#: 5, p. 478; eq. (9) puts s² in front of the same form.
_J2_KOBAYASHI: dict[str, KobayashiCoefficients] = {
    "Hf2+": (9.6670, 33.435, 5.2429, 13.529, -0.5533, 1.402, 0.4934, 1.254, -0.0033),
    "Hf3+": (7.5646, 27.367, 5.0743, 12.402, -0.4133, 1.742, 0.3163, 1.437, -0.0012),
    "Ta2+": (8.1746, 29.871, 4.9405, 12.188, -1.1294, 1.254, 1.0658, 1.181, -0.0046),
    "Ta3+": (6.5998, 25.026, 4.7913, 11.303, -0.7801, 1.529, 0.6820, 1.382, -0.0019),
    "Ta4+": (5.5048, 21.620, 4.6734, 10.556, -0.2181, 2.100, 0.0810, 1.049, -0.0016),
    "W": (5.4017, 47.110, 6.9113, 18.760, 7.0586, 6.363, -5.4525, 5.802, 0.0040),
    "W1+": (4.5118, 41.281, 6.7136, 17.964, 7.6331, 6.269, -6.0365, 5.758, 0.0042),
    "W2+": (7.0301, 26.990, 4.6604, 11.083, -0.8220, 1.145, 0.7581, 1.042, -0.0068),
    "W3+": (5.8036, 22.969, 4.5243, 10.361, -0.7897, 1.388, 0.6927, 1.248, -0.0031),
    "W4+": (4.9006, 20.117, 4.4360, 9.765, -2.0009, 1.497, 1.8714, 1.431, -0.0014),
    "W5+": (4.1973, 17.967, 4.3791, 9.255, -1.8830, 1.603, 1.7205, 1.518, -0.0004),
    "Re": (4.4322, 41.798, 6.2063, 16.844, 9.8763, 5.751, -8.3294, 5.406, 0.0043),
    "Re1+": (3.7875, 37.254, 6.0587, 16.264, 6.9896, 5.786, -5.4457, 5.279, 0.0045),
    "Re2+": (3.0708, 33.896, 5.9941, 15.817, 6.7816, 5.768, -5.2056, 5.231, 0.0047),
    "Re3+": (1.7870, 31.248, 5.9068, 15.160, 17.4262, 5.551, -15.6856, 5.339, 0.0053),
    "Re4+": (4.4033, 18.733, 4.1971, 9.047, -2.3106, 1.352, 2.1866, 1.299, -0.0025),
    "Re5+": (3.8162, 16.843, 4.1400, 8.605, -4.0882, 1.443, 3.9333, 1.408, -0.0012),
    "Re6+": (3.3349, 15.341, 4.1015, 8.213, -2.3511, 1.531, 2.1651, 1.459, -0.0003),
    "Os": (3.7421, 37.491, 5.6137, 15.256, 10.0488, 5.293, -8.5683, 4.991, 0.0046),
    "Os1+": (3.2611, 33.818, 5.4945, 14.808, 5.7610, 5.391, -4.2811, 4.827, 0.0048),
    "Os2+": (2.7289, 30.900, 5.4357, 14.396, 18.6546, 5.151, -17.1708, 4.993, 0.0050),
    "Os3+": (4.5913, 19.692, 4.0615, 8.862, -0.9950, 1.086, 0.9081, 0.986, -0.0077),
    "Os4+": (3.9724, 17.514, 3.9817, 8.421, -0.7719, 1.264, 0.6552, 1.107, -0.0042),
    "Os5+": (3.4764, 15.826, 3.9241, 8.032, -0.6854, 1.397, 0.5394, 1.184, -0.0024),
    "Os6+": (3.0642, 14.479, 3.8847, 7.686, -4.7235, 1.384, 4.5485, 1.352, -0.0012),
    "Os7+": (2.7164, 13.366, 3.8554, 7.370, -5.0211, 1.439, 4.8166, 1.405, -0.0004),
    "Ir": (3.2263, 33.922, 5.1086, 13.921, 6.5993, 4.978, -5.1841, 4.549, 0.0048),
    "Ir1+": (2.8732, 30.809, 5.0094, 13.522, 6.8656, 4.933, -5.4669, 4.526, 0.0050),
    "Ir2+": (2.4419, 28.356, 4.9470, 13.222, 4.7478, 5.029, -3.3259, 4.393, 0.0052),
    "Ir3+": (1.5883, 25.969, 4.8472, 12.711, 5.6507, 4.949, -4.1190, 4.388, 0.0056),
    "Ir4+": (3.5964, 16.439, 3.7872, 7.873, -1.2303, 1.092, 1.1232, 1.003, -0.0068),
    "Ir5+": (3.1710, 14.923, 3.7320, 7.529, -1.5400, 1.200, 1.4048, 1.119, -0.0040),
    "Ir6+": (2.8163, 13.697, 3.6906, 7.219, -5.2957, 1.254, 5.1328, 1.228, -0.0024),
    "Pt1+": (3.0783, 30.198, 4.7065, 12.857, 5.7270, 4.650, -4.4425, 4.222, 0.0048),
    "Pt2+": (2.2407, 26.003, 4.5300, 12.118, 6.7189, 4.557, -5.3954, 4.187, 0.0053),
    "Pt3+": (1.5391, 23.689, 4.4263, 11.645, 8.5673, 4.482, -7.1591, 4.181, 0.0057),
    "Pt4+": (0.9477, 22.775, 4.3337, 11.319, 7.2374, 4.500, -5.7086, 4.106, 0.0062),
    "Pt5+": (0.5132, 23.124, 4.1835, 11.009, 7.4312, 4.478, -5.7759, 4.065, 0.0066),
    "Pt6+": (2.5907, 12.991, 3.5155, 6.801, -0.7511, 1.206, 0.6014, 1.022, -0.0043),
    "Au1+": (2.3189, 25.954, 4.2267, 11.444, 9.0997, 4.215, -7.8523, 3.981, 0.0052),
    "Au2+": (2.0676, 23.960, 4.1678, 11.164, 13.3827, 4.151, -12.1447, 3.996, 0.0054),
    "Au3+": (1.4776, 21.784, 4.0585, 10.746, 5.9059, 4.242, -4.5905, 3.842, 0.0058),
    "Au4+": (2.9775, 14.632, 3.4472, 6.956, -1.9784, 0.794, 1.8980, 0.745, -0.0182),
    "Au5+": (0.5763, 20.517, 3.8572, 10.171, 6.0222, 4.213, -4.5020, 3.760, 0.0067),
}

#: ``{ion: (configuration as printed, e of ⟨j₀⟩, e of ⟨j₂⟩)}`` for every row
#: above: e is the paper's printed fit error, 100 × the rms of the fit's
#: departure from the computed values over its grid (eq. 7, p. 475).
_KOBAYASHI_ROW: dict[str, tuple[str, float, float]] = {
    "Hf2+": ("6s0 5d2", 0.0080, 0.0448),
    "Hf3+": ("6s0 5d1", 0.0051, 0.0251),
    "Ta2+": ("6s0 5d3", 0.0077, 0.0411),
    "Ta3+": ("6s0 5d2", 0.0057, 0.0239),
    "Ta4+": ("6s0 5d1", 0.0050, 0.0154),
    "W": ("6s2 5d4", 0.0247, 0.0400),
    "W1+": ("6s1 5d4", 0.0138, 0.0405),
    "W2+": ("6s0 5d4", 0.0081, 0.0381),
    "W3+": ("6s0 5d3", 0.0041, 0.0229),
    "W4+": ("6s0 5d2", 0.0034, 0.0145),
    "W5+": ("6s0 5d1", 0.0045, 0.0088),
    "Re": ("6s2 5d5", 0.0248, 0.0327),
    "Re1+": ("6s1 5d5", 0.0139, 0.0329),
    "Re2+": ("6s0 5d5", 0.0083, 0.0343),
    "Re3+": ("6s0 5d4", 0.0052, 0.0374),
    "Re4+": ("6s0 5d3", 0.0036, 0.0158),
    "Re5+": ("6s0 5d2", 0.0037, 0.0132),
    "Re6+": ("6s0 5d1", 0.0035, 0.0067),
    "Os": ("6s2 5d6", 0.0222, 0.0259),
    "Os1+": ("6s1 5d6", 0.0140, 0.0261),
    "Os2+": ("6s0 5d6", 0.0098, 0.0268),
    "Os3+": ("6s0 5d5", 0.0041, 0.0206),
    "Os4+": ("6s0 5d4", 0.0050, 0.0131),
    "Os5+": ("6s0 5d3", 0.0022, 0.0098),
    "Os6+": ("6s0 5d2", 0.0021, 0.0063),
    "Os7+": ("6s0 5d1", 0.0022, 0.0064),
    "Ir": ("6s2 5d7", 0.0214, 0.0203),
    "Ir1+": ("6s1 5d7", 0.0142, 0.0199),
    "Ir2+": ("6s0 5d7", 0.0094, 0.0208),
    "Ir3+": ("6s0 5d6", 0.0049, 0.0218),
    "Ir4+": ("6s0 5d5", 0.0045, 0.0127),
    "Ir5+": ("6s0 5d4", 0.0043, 0.0091),
    "Ir6+": ("6s0 5d3", 0.0035, 0.0109),
    "Pt1+": ("6s0 5d9", 0.0189, 0.0156),
    "Pt2+": ("6s0 5d8", 0.0098, 0.0147),
    "Pt3+": ("6s0 5d7", 0.0049, 0.0160),
    "Pt4+": ("6s0 5d6", 0.0033, 0.0166),
    "Pt5+": ("6s0 5d5", 0.0033, 0.0176),
    "Pt6+": ("6s0 5d4", 0.0026, 0.0070),
    "Au1+": ("6s1 5d9", 0.0143, 0.0120),
    "Au2+": ("6s0 5d9", 0.0102, 0.0130),
    "Au3+": ("6s0 5d8", 0.0068, 0.0116),
    "Au4+": ("6s0 5d7", 0.0040, 0.0123),
    "Au5+": ("6s0 5d6", 0.0035, 0.0129),
}

#: Where a label has several configurations in the paper, the source of the
#: ground configuration served: Cowan (1981), Table 4-3, p. 119 (after Moore,
#: NSRDS-NBS 34, 1970), for W, Re, Os, Ir and W⁺, Re⁺, Os⁺; NIST ASD (Kramida,
#: Ralchenko, Reader & NIST ASD Team 2024, ver. 5.12, doi:10.18434/T4W30F;
#: Ir II ground level ⁵F₅ of 5d⁷6s) for Ir⁺, which Cowan's table leaves blank.
_KOBAYASHI_GROUND_SOURCE: dict[str, str] = {
    **{k: "Cowan 1981, Table 4-3" for k in ("W", "Re", "Os", "Ir",
                                            "W1+", "Re1+", "Os1+")},
    "Ir1+": "NIST ASD, Ir II ground level 5F5",
}

#: The configurations the paper also prints for a multi-configuration label,
#: not served: ``{ion: ((configuration, e of ⟨j₀⟩, ⟨j₀⟩ coefficients), ...)}``
#: from Tables 2 and 3, kept so :func:`configuration_assumed` can say how much
#: the moment changes on each.
_KOBAYASHI_OTHER: dict[str, tuple[tuple[str, float, KobayashiCoefficients], ...]] = {
    "W": (
        ("6s0 5d6", 0.0524,
         (0.3990, 73.810, 0.7138, 22.815, -2.0436, 2.710, 1.9319, 2.559, -0.0023)),
        ("6s1 5d5", 0.0365,
         (0.3811, 62.707, 0.7523, 21.434, -12.5449, 2.702, 12.4130, 2.674, -0.0023)),
    ),
    "W1+": (
        ("6s0 5d5", 0.0198,
         (0.4077, 51.367, 0.7436, 20.256, -9.8283, 2.780, 9.6788, 2.740, -0.0021)),
    ),
    "Re": (
        ("6s0 5d7", 0.0480,
         (0.3807, 63.042, 0.7497, 19.967, -6.5300, 2.501, 6.4013, 2.451, -0.0028)),
        ("6s1 5d6", 0.0333,
         (0.3691, 53.934, 0.7837, 18.790, -9.1491, 2.558, 8.9983, 2.517, -0.0027)),
    ),
    "Re1+": (
        ("6s0 5d6", 0.0192,
         (0.3944, 45.427, 0.7742, 17.948, -3.1692, 2.653, 3.0028, 2.521, -0.0026)),
    ),
    "Os": (
        ("6s0 5d8", 0.0446,
         (0.3676, 54.835, 0.7793, 17.716, -2.0669, 2.418, 1.9224, 2.247, -0.0034)),
        ("6s1 5d7", 0.0314,
         (0.3571, 47.458, 0.8123, 16.770, -1.2072, 2.556, 1.0404, 2.211, -0.0033)),
    ),
    "Os1+": (
        ("6s0 5d7", 0.0190,
         (0.3837, 40.665, 0.8006, 16.096, -3.5305, 2.487, 3.3488, 2.366, -0.0030)),
    ),
    "Ir": (
        ("6s0 5d9", 0.0420,
         (0.3564, 48.464, 0.8049, 15.923, -2.5258, 2.265, 2.3675, 2.121, -0.0040)),
        ("6s1 5d8", 0.0296,
         (0.3492, 42.195, 0.8350, 15.113, -5.1496, 2.279, 4.9686, 2.201, -0.0038)),
    ),
    "Ir1+": (
        ("6s0 5d8", 0.0191,
         (0.3744, 36.764, 0.8240, 14.576, -8.8616, 2.303, 8.6664, 2.255, -0.0035)),
    ),
}

#: Keys this table refuses with a reason rather than the generic "no row".
_RETIRED: dict[str, str] = {
    "Ce2+": ("ITC Vol. C prints a row labelled Ce2+, but it is a Ce3+ "
             "calculation: it reproduces Freeman & Desclaux's (1979) "
             "Dirac-Fock Ce3+ values at Brown's own fit error, and they "
             "computed no Ce2+. No Ce2+ magnetic form factor is tabulated in "
             "any source this table holds, so the key is refused rather than "
             "serve Ce3+ physics under a Ce2+ name. Write 'Ce3+' if the site "
             "is Ce3+"),
}


def _element(ion: str) -> tuple[str, int]:
    """``("Cr3+")`` → ``("Cr", 3)``, ``("Cr0")`` and bare ``("Cr")`` →
    ``("Cr", 0)``; raises on anything this table cannot key."""
    m = _ION.match(ion.strip())
    if m is None:
        raise ValueError(
            f"{ion!r} is not a magnetic-ion spelling. Write the element symbol "
            f"with its charge — 'Cr3+', 'Fe2+', 'Ho3+' — or the neutral atom "
            f"with a 0 — 'Cr0'. Available: {', '.join(magnetic_ions())}")
    sym, n, sign = m.group(1), m.group(2), m.group(3)
    charge = 0 if n is None or sign is None else int(n) * (1 if sign == "+" else -1)
    return sym, charge


def is_bare(label: str) -> bool:
    """Whether ``label`` is a bare element symbol (``"Fe"``): no charge and no
    explicit ``0``.  A bare label is refused as a magnetic ion
    (:func:`bare_label_error`)."""
    m = _ION.match(label.strip())
    return m is not None and m.group(2) is None and m.group(4) is None


def is_unstated_ion(label: str) -> bool:
    """Whether ``label`` is a bare element the table has a row for, so stating
    the ion mends it: :func:`bare_label_error` is a ``ValueError`` naming the
    ions, not the ``KeyError`` of an element with no row."""
    try:
        return is_bare(label) and isinstance(bare_label_error(label), ValueError)
    except (KeyError, ValueError):
        return False


def is_stored_bare(label: str) -> bool:
    """Whether ``label`` is a bare element 1.14.0 could have saved as a moment's ion.

    That release read a bare label as its census ion, so only an element its
    table carried a row of was ever stored: those of :data:`_ICSD_REPORTS`,
    which has no 5d row, as that release had none.  The stored read opens such
    a label; any other bare string was never valid and stays refused.
    """
    return is_unstated_ion(label) and _element(label)[0] in _ICSD_REPORTS


def stored_bare_ion(label: str) -> str | None:
    """The ion release 1.14.0 fitted a bare label as: the element's most common
    ion in :data:`CENSUS` (the #1806 reading).  ``None`` where that release
    refused the label (the common ion carries no moment, or has no row), so
    that an earlier release saved it.  Only for a label :func:`is_stored_bare`
    accepts, and only to say what saved numbers used."""
    sym, _ = _element(label)
    counts = _ICSD_REPORTS.get(sym)
    if counts is None:
        return None
    ion = f"{sym}{max(counts, key=counts.__getitem__)}+"
    return ion if carries_moment(ion) and (ion in _J0 or ion in _TABLE_KEY) else None


def _public(key: str) -> str:
    """The spelling a caller writes for an internal key: a neutral row (keyed
    by the bare symbol inside this module) is written ``"Fe0"``."""
    return key + "0" if is_bare(key) else key


def magnetic_ions() -> tuple[str, ...]:
    """Every ion the table serves, Brown's rows, the computed tables and
    Kobayashi's 5d rows, sorted, as a caller spells it (a neutral atom as
    ``"Fe0"``)."""
    return tuple(sorted({_public(k) for k in set(_J0) | set(_TABLE_KEY)
                         | set(_J0_KOBAYASHI)}))


def _served(key: str) -> bool:
    """Whether an internal key has a row of any of the three stored forms."""
    return key in _J0 or key in _TABLE_KEY or key in _J0_KOBAYASHI


#: Reports per positive oxidation state in the ICSD, for every element with a
#: Brown row or a computed table: Ding, Kumagai, Oba & Burton (2020), Supporting
#: Information Table 1 ("number of matches returned from ICSD repository",
#: 169 800 entries scanned, charges −4 to +8; read from the arXiv:2007.02085
#: v1 SI; the published SI was not compared).  The most common state is the
#: largest count, which is not always the paper's own recommended state (its
#: SI Table 2 recommends both +2 and +3 for Fe and Eu, +1 and +2 for Cu).  The
#: census the refusal of a bare element label quotes beside each ion it
#: offers, so the caller choosing one sees how often each is reported
#: (:func:`bare_label_error`).  Nothing is read from it: a bare label is never
#: given an ion (the magnetic-path owner's ruling of 2026-12-20, reversing
#: #1806).  Zero counts are omitted.  No 5d element is here, so the refusal of
#: a bare 5d label offers its ions without shares.
_ICSD_REPORTS: dict[str, dict[int, int]] = {
    "Sc": {1: 36, 2: 38, 3: 1795},
    "Ti": {1: 5, 2: 220, 3: 789, 4: 12191},
    "V": {1: 16, 2: 194, 3: 1509, 4: 2613, 5: 5405, 6: 1},
    "Cr": {1: 11, 2: 597, 3: 4364, 4: 213, 5: 174, 6: 965},
    "Mn": {1: 95, 2: 9504, 3: 3188, 4: 1399, 5: 53, 6: 15, 7: 89},
    "Fe": {1: 119, 2: 10580, 3: 14439, 4: 222, 5: 6, 6: 8},
    "Co": {1: 93, 2: 5655, 3: 2215, 4: 102},
    "Ni": {1: 102, 2: 5319, 3: 652, 4: 84},
    "Cu": {1: 6773, 2: 8924, 3: 375, 4: 2},
    "Y": {1: 14, 2: 51, 3: 5468, 4: 16},
    "Zr": {1: 28, 2: 97, 3: 110, 4: 4398},
    "Nb": {1: 18, 2: 92, 3: 315, 4: 576, 5: 6940, 6: 3},
    "Mo": {1: 18, 2: 409, 3: 455, 4: 549, 5: 1947, 6: 11523, 7: 6},
    "Tc": {1: 13, 2: 15, 3: 80, 4: 56, 5: 7, 6: 1, 7: 73},
    "Ru": {1: 14, 2: 310, 3: 258, 4: 774, 5: 533, 6: 93, 7: 1, 8: 6},
    "Rh": {1: 27, 2: 81, 3: 549, 4: 104, 5: 12},
    "Pd": {1: 88, 2: 1452, 3: 31, 4: 95},
    "Ce": {2: 87, 3: 3313, 4: 1043},
    "Pr": {2: 51, 3: 3213, 4: 114},
    "Nd": {2: 97, 3: 4899, 4: 11, 5: 1},
    "Sm": {1: 1, 2: 165, 3: 2464, 4: 5},
    "Eu": {1: 2, 2: 1230, 3: 1712, 4: 7},
    "Gd": {1: 3, 2: 49, 3: 2866, 4: 6},
    "Tb": {1: 11, 2: 34, 3: 1309, 4: 104},
    "Dy": {2: 59, 3: 1712, 4: 3},
    "Ho": {2: 18, 3: 1702, 4: 2},
    "Er": {2: 28, 3: 1971, 4: 3},
    "Tm": {2: 37, 3: 943, 4: 2},
    "Yb": {2: 281, 3: 1734, 4: 4},
    "U": {1: 1, 2: 66, 3: 325, 4: 1002, 5: 160, 6: 4382},
    "Np": {2: 6, 3: 40, 4: 114, 5: 176, 6: 59, 7: 21},
    "Pu": {2: 13, 3: 89, 4: 92, 5: 3, 6: 30, 7: 7},
    "Am": {2: 6, 3: 47, 4: 11, 5: 2, 6: 1},
}

#: The census :data:`_ICSD_REPORTS` is read from, as every message cites it.
CENSUS = ("Ding, Kumagai, Oba & Burton (2020), J. Phys. Chem. Lett. 11, "
          "8264-8267, SI Table 1 (ICSD reports per oxidation state)")


def _open_shell(sym: str, charge: int) -> tuple[str, int] | None:
    """``("d", n)`` or ``("f", n)``: the open shell of the ion ``sym``
    ``charge``+ and its electron count, from the atomic number alone (the
    group count less the charge); ``None`` outside the 3d, 4d, 5d, 4f and 5f
    rows this table carries."""
    import gemmi

    z = gemmi.Element(sym).atomic_number
    for lo, hi, base, shell in ((21, 30, 18, "d"), (39, 48, 36, "d"),
                                (72, 80, 68, "d"), (58, 71, 54, "f"),
                                (90, 103, 86, "f")):
        if lo <= z <= hi:
            return shell, z - base - charge
    return None


def carries_moment(ion: str) -> bool:
    """Whether the free ion ``ion`` has a moment: an open d shell (d¹-d⁹), or
    an open f shell whose Hund's-rule ground term has J > 0 (every fⁿ but f⁰,
    f⁶ (⁷F₀: Eu³⁺, Sm²⁺, Am³⁺) and f¹⁴).  Sc³⁺, Ti⁴⁺, Nb⁵⁺, Mo⁶⁺ (d⁰), Cu⁺
    (d¹⁰) and U⁶⁺ (f⁰) carry none."""
    sym, charge = _element(ion)
    shell = _open_shell(sym, charge)
    if shell is None:
        return False
    kind, n = shell
    if kind == "d":
        return 0 < n < 10
    return 0 < n < 14 and n != 6


def _pct(share: float) -> str:
    return "<1%" if 0.0 < share < 0.005 else f"{share:.0%}"


def has_moment_ion(label: str) -> bool:
    """Whether the table carries an ion with a moment of ``label``'s element.
    ``False`` for an element it has no row of (Ga, Hg) and for one it carries
    as the neutral atom alone (Y: Y³⁺ is d⁰)."""
    return bool(_ions_of(_element(label)[0]))


def _ions_of(sym: str) -> list[str]:
    """The ions this table serves for ``sym`` that carry a moment."""
    return [i for i in magnetic_ions() if _element(i)[0] == sym
            and _element(i)[1] > 0 and carries_moment(i)]


def bare_label_error(label: str) -> KeyError | ValueError:
    """The refusal of a bare element label as a magnetic ion (``"Fe"``).

    The moment a fit returns depends on which oxidation state the form factor
    is, and a bare label leaves that choice open, so no ion is assumed for
    it: the caller states one (the magnetic-path owner's ruling of 2026-12-20,
    reversing the #1806 reading as the most common ICSD ion; DESIGN-RULES
    Rule 1, "an input that leaves a choice open is surfaced").  The message
    lists every ion with a moment this table carries for the element, each
    with its share of the element's cation reports in :data:`CENSUS`, and the
    neutral spelling where the table has it.  A ``ValueError``, or the
    table's ``KeyError`` (:func:`_no_row_error`) for an element it carries no
    row of at all.
    """
    sym, _ = _element(label)
    ions = _ions_of(sym)
    neutral = f"{sym}0" if f"{sym}0" in magnetic_ions() else None
    if not ions and neutral is None:
        return _no_row_error(label)
    counts = _ICSD_REPORTS.get(sym, {})
    total = sum(counts.values())

    def share(ion: str) -> float:
        return counts.get(_element(ion)[1], 0) / total if total else 0.0

    ranked = sorted(ions, key=lambda i: (-share(i), i))
    offered = [f"{i!r} ({_pct(share(i))})" if total else repr(i) for i in ranked]
    if neutral is not None:
        offered.append(f"{neutral!r} for the neutral atom")
    rest = (" They do not add to 100%: the rest are reports of ions that "
            "carry no moment or that this table has no row for."
            if total and ranked and sum(share(i) for i in ranked) < 0.995 else "")
    census = (f" The shares are of {sym} cation reports in one ICSD census "
              f"({CENSUS}); they say how often each is reported, not which "
              f"one this site is.{rest}" if total and ranked else
              " An ion not listed carries no moment or has no row in this table."
              if not total else "")
    return ValueError(
        f"{label!r} states no oxidation state, and a magnetic form factor "
        f"depends on it: the moment a fit returns moves with the ion chosen. "
        f"No ion is assumed for a bare label; state it: "
        f"{', '.join(offered)}.{census}")


@lru_cache(maxsize=None)
def _key(label: str) -> str:
    """The internal row key of a caller's label: a charged ion is itself,
    ``"Fe0"`` the neutral row (keyed ``"Fe"`` here); a bare ``"Fe"`` is
    refused (:func:`bare_label_error`)."""
    if is_bare(label):
        raise bare_label_error(label)
    sym, charge = _element(label)
    return sym if charge == 0 else label.strip()


def has_ion(ion: str) -> bool:
    """Whether the table carries a ⟨j₀⟩ row for this ion as spelled.

    ``"Fe0"`` is the neutral atom and ``"Fe3+"`` the ion; a bare ``"Fe"`` is
    not an ion string (it is refused: :func:`bare_label_error`), so it is
    ``False`` here.  A Brown row, a computed table and a Kobayashi row all
    count.
    """
    if is_bare(ion) or _ION.match(ion.strip()) is None:
        return False
    return _served(_key(ion))


def lande_g(S: float, L: float, J: float) -> float:
    """The free-ion Landé g-factor, from Hund's-rule (S, L, J).

        g_J = 1 + [J(J+1) + S(S+1) - L(L+1)] / [2·J(J+1)]

    the standard result for a single J-multiplet (Ashcroft & Mermin,
    *Solid State Physics* (1976), ch. 31, eq. 31.27). ``J = 0`` (a non-magnetic
    ground state, e.g. Sm2+ or Eu3+) has no g of its own; the caller should
    never reach here for one, so this raises rather than dividing by zero.
    """
    if J <= 0.0:
        raise ValueError(
            f"g_J is undefined for J = {J!r} (a J = 0 ground state carries no "
            f"magnetic moment, let alone a g-factor)")
    return 1.0 + (J * (J + 1) + S * (S + 1) - L * (L + 1)) / (2.0 * J * (J + 1))


#: (S, L, J) Hund's-rule ground-term quantum numbers for the 4f/5f ions a
#: site's species commonly states (each element's most common ICSD ion where
#: that ion carries a moment, and Eu2+, U4+, Np4+, Pu3+), keyed by the ion (not the bare element) so a caller
#: need not re-derive the term itself.  Source: the
#: standard rare-earth 4fⁿ ground terms tabulated in Ashcroft & Mermin,
#: *Solid State Physics* (1976) Table 31.3 (S, L, J and g_J for every
#: trivalent lanthanide plus Eu2+/Gd3+'s shared 4f7 term); the actinide 5fⁿ
#: rows are not in that table -- they follow by the same Hund's-rule
#: construction applied to the isoelectronic 5fⁿ configuration (5f2, 5f3, 5f5
#: parallel 4f2, 4f3, 4f5 exactly: the (S, L, J) triple depends on n and the
#: orbital degeneracy of an f shell, not on the principal quantum number).
#: This is a declared table, deliberately **not** copying a pre-combined g_J
#: column from anywhere: :func:`lande_g` recomputes g from (S, L, J) here, so
#: the two can never silently disagree the way a hand-typed g could drift
#: from its own quantum numbers.
_ASSUMED_ION_SLJ: dict[str, tuple[float, float, float]] = {
    # Ln3+, 4f^n ground terms (Hund's rules: maximise S, then L, then
    # J = |L-S| for a shell under half full, J = L+S over half full).
    "Ce3+": (0.5, 3.0, 2.5),   # 4f1,  2F5/2
    "Pr3+": (1.0, 5.0, 4.0),   # 4f2,  3H4
    "Nd3+": (1.5, 6.0, 4.5),   # 4f3,  4I9/2
    "Sm3+": (2.5, 5.0, 2.5),   # 4f5,  6H5/2
    "Eu2+": (3.5, 0.0, 3.5),   # 4f7,  8S7/2  (half-filled shell: L = 0)
    "Gd3+": (3.5, 0.0, 3.5),   # 4f7,  8S7/2  (same configuration as Eu2+)
    "Tb3+": (3.0, 3.0, 6.0),   # 4f8,  7F6    (over half full: J = L+S)
    "Dy3+": (2.5, 5.0, 7.5),   # 4f9,  6H15/2
    "Ho3+": (2.0, 6.0, 8.0),   # 4f10, 5I8
    "Er3+": (1.5, 6.0, 7.5),   # 4f11, 4I15/2
    "Tm3+": (1.0, 5.0, 6.0),   # 4f12, 3H6
    "Yb3+": (0.5, 3.0, 3.5),   # 4f13, 2F7/2
    # An3+/An4+, 5f^n ground terms -- same (S, L, J) as the isoelectronic 4f^n
    # ion above (5f2/4f2, 5f3/4f3, 5f5/4f5 share a shell degeneracy, so Hund's
    # rules place them at the same term).
    "U4+": (1.0, 5.0, 4.0),    # 5f2,  3H4    (== Pr3+'s term)
    "Np4+": (1.5, 6.0, 4.5),   # 5f3,  4I9/2  (== Nd3+'s term)
    "Np5+": (1.0, 5.0, 4.0),   # 5f2,  3H4    (== Pr3+'s term)
    "Pu3+": (2.5, 5.0, 2.5),   # 5f5,  6H5/2  (== Sm3+'s term)
    "Pu4+": (2.0, 6.0, 4.0),   # 5f4,  5I4    (== Nd2+'s 4f4 term)
}


def assumed_lande_g(ion: str) -> float | None:
    """The free-ion Hund's-rule g_J for ``ion``, or ``None`` if not declared.

    Declared for the 4f/5f ions of :data:`_ASSUMED_ION_SLJ` (WP-1327
    D-lande-g).  ``solve_magnetic`` uses it for a site whose own species
    states the ion (``"Dy3+"``) and which has no g, since a species has no way
    to state a Landé g, and reports it as ``LANDE_G_ASSUMED``.  **Not**
    offered for an ion a caller *stated*
    explicitly (``moment_ions={"Dy1": "Dy3+"}``) -- there the absent g is a
    caller who supplied one fact and not the other, unrelated to this default
    (issue #257 A5 continues to require it explicitly), and offering a silent
    g there would be the wrong-shaped fix for a different gap.
    """
    slj = _ASSUMED_ION_SLJ.get(ion)
    if slj is None:
        return None
    return lande_g(*slj)


#: Every ion served from a whole computed table, public label -> key in
#: ``mff_computed.dat`` (module docstring, "Computed curves").  The ten
#: high-charge 4d ions (rietx #1691), the neutral Mo, Tc, Ru, Rh and Pd
#: atoms (keyed ``Mo0`` ... in the file; the bare symbol is the public label),
#: Pr³⁺ and Pu³⁺ (#1804).  Held equal to the file's ``table`` blocks by test.
_TABLE_KEY: dict[str, str] = {
    "Mo": "Mo0", "Tc": "Tc0", "Ru": "Ru0", "Rh": "Rh0", "Pd": "Pd0",
    "Ru3+": "Ru3+", "Ru4+": "Ru4+", "Ru5+": "Ru5+", "Ru6+": "Ru6+",
    "Rh4+": "Rh4+", "Tc4+": "Tc4+", "Mo3+": "Mo3+", "Mo4+": "Mo4+",
    "Mo5+": "Mo5+", "Nb4+": "Nb4+", "Pr3+": "Pr3+", "Pu3+": "Pu3+",
}

#: The shipped data file of computed curves (module docstring, "Computed
#: curves"): computed for rietx, not peer-reviewed, and says so in its header.
COMPUTED_FILE = "mff_computed.dat"

#: Every computed curve, table or tail, ends here: s = sinθ/λ in Å⁻¹ (ruled
#: on 2026-11-23, https://github.com/yue-here/rietx/issues/1691#issuecomment-7095775367).
#: Past it every row is refused.
TABLE_S_MAX = 6.0
#: The s step of every computed curve, Å⁻¹ (the same ruling).
TABLE_STEP = 0.01
#: Width in s, Å⁻¹, of the blend from a Brown row onto its computed tail,
#: starting at the end of his fitted range (the same ruling).
TAIL_BLEND_WIDTH = 0.2

#: Upper end, s = sinθ/λ in Å⁻¹, of the range Brown fitted his rows over, and
#: so where each row's computed tail begins.  Brown, ITC Vol. C § 4.4.5
#: (2004), p. 461: the 3d and 4d rows are fits to Clementi & Roetti's form
#: factors "in the range (sin θ)/λ = 0 to 1.5 Å⁻¹"; the rare-earth rows to
#: Freeman & Desclaux's values over 0-0.5 and 0.5-1.2 Å⁻¹; for the actinides
#: "the calculations extend to 1.5 Å⁻¹".
S_MAX_BROWN_3D_4D = 1.5
S_MAX_BROWN_RARE_EARTH = 1.2
S_MAX_BROWN_ACTINIDE = 1.5
#: Upper end, Å⁻¹, of the range Kobayashi, Nagao & Ito fitted their 5d rows
#: over: their radial integrals run from s = 0 to 1.5 Å⁻¹ at 0.01 Å⁻¹ (2011,
#: *Acta Cryst.* A **67**, p. 475).
S_MAX_KOBAYASHI = 1.5

#: Element symbols of Brown's rare-earth tables (4.4.5.3/.7) and actinide
#: tables (4.4.5.4/.8), so a row's range is read off its element without
#: importing gemmi.
_RARE_EARTHS = frozenset({"Ce", "Pr", "Nd", "Pm", "Sm", "Eu", "Gd", "Tb",
                          "Dy", "Ho", "Er", "Tm", "Yb", "Lu"})
_ACTINIDES = frozenset({"Th", "Pa", "U", "Np", "Pu", "Am", "Cm"})

_BROWN = "Brown, ITC Vol. C § 4.4.5 (2004), p. 461"


def _range_of(ion: str) -> float:
    sym, _ = _element(ion)
    if sym in _RARE_EARTHS:
        return S_MAX_BROWN_RARE_EARTH
    if sym in _ACTINIDES:
        return S_MAX_BROWN_ACTINIDE
    return S_MAX_BROWN_3D_4D


#: ``{ion: s_end}`` for every Brown and Kobayashi row: where the fit ends and
#: its computed tail begins.
_FITTED_RANGE: dict[str, float] = {
    **{ion: _range_of(ion) for ion in sorted(_J0)},
    **{ion: S_MAX_KOBAYASHI for ion in sorted(_J0_KOBAYASHI)},
}


def has_j2(ion: str) -> bool:
    """Whether the table carries ⟨j₂⟩ for this ion (every row it serves does)."""
    k = _key(ion)
    return k in _J2 or k in _TABLE_KEY or k in _J2_KOBAYASHI


def needs_explicit_g(ion: str) -> bool:
    """Whether ``g`` must be supplied for this ion rather than defaulted to 2.

    True for the lanthanides and actinides, whose orbital moment is not
    quenched: there g ≠ 2, the ⟨j₂⟩ term does not vanish, and a silent g = 2
    would drop it (issue #257 A5).  False for the 3d and 4d ions, where the
    spin-only g = 2 is the physical default and makes the ⟨j₂⟩ coefficient
    exactly zero, and for a 5d ion, whose free-ion g does not hold in a crystal
    field, so it is served at 2 with a warning (:func:`g_not_stated`).
    """
    import gemmi

    sym, _ = _element(ion)
    try:
        z = gemmi.Element(sym).atomic_number
    except Exception:  # pragma: no cover - _element already validated the symbol
        return False
    return z in _G_REQUIRED_Z


def _no_row_error(ion: str) -> KeyError:
    """The "no row for this ion" refusal: names the ion, lists what the table
    carries for its element, and gives the reason for a retired key."""
    if ion in _RETIRED:
        return KeyError(f"no magnetic form factor for {ion!r}: {_RETIRED[ion]}")
    sym, _ = _element(ion)
    near = sorted(k for k in magnetic_ions() if _element(k)[0] == sym)
    hint = (f" This table carries {', '.join(near)} for {sym}."
            if near else f" It carries no {sym} at all.")
    return KeyError(
        f"no magnetic form factor for {ion!r}.{hint} A magnetic ion absent "
        f"from the table is refused rather than mapped to a neighbour: "
        f"Fe2+ and Fe3+ are visibly different form factors and the "
        f"substitution would come back as a wrong moment with a small esd")


def _require_row(ion: str) -> None:
    """Refuse an ion the table does not serve, before any work is done: a
    bare label is refused here too (:func:`bare_label_error`)."""
    if not _served(_key(ion)):
        raise _no_row_error(ion)


def coefficients(ion: str) -> tuple[Coefficients, Coefficients]:
    """``(⟨j₀⟩ coefficients, ⟨j₂⟩ coefficients)`` in Brown's 7-parameter form,
    for one ion.

    Refuses an ion the table does not carry **by name**, listing the ions of
    the same element that are carried — the useful reply when someone typed
    ``Fe4+`` for a table that stops at Fe⁴⁺, or ``Mn3`` for ``Mn3+``.  An ion
    served from a computed table (:data:`_TABLE_KEY`) is refused too: it has
    no coefficients, and :func:`j0`/:func:`j2` evaluate it.  So is a 5d ion,
    whose Kobayashi row has nine coefficients, not seven: read as Brown's, it
    would be a wrong curve, not a refusal.
    """
    _require_row(ion)
    ion = _key(ion)
    if ion not in _J0:
        if ion in _J0_KOBAYASHI:
            raise KeyError(
                f"{_public(ion)!r} is a Kobayashi, Nagao & Ito (2011) row: four "
                f"exponentials and a constant, nine coefficients, not Brown's "
                f"7-parameter form, so it has no Brown coefficients: use j0/j2 "
                f"to evaluate it")
        if ion in _TABLE_KEY:
            raise KeyError(
                f"{ion!r} is served from a computed table ({COMPUTED_FILE}), "
                f"not Brown's 7-parameter form, so it has no coefficients: "
                f"use j0/j2 to evaluate it")
        raise _no_row_error(ion)
    return _J0[ion], _J2[ion]


def fitted_range(ion: str) -> float | None:
    """The upper end, s = sinθ/λ in Å⁻¹, of the range Brown (or, for a 5d
    ion, Kobayashi, Nagao & Ito) fitted ``ion``'s rows over, where its
    computed tail begins; ``None`` for an ion served from
    a computed table, which nothing was fitted to (module docstring,
    "Computed curves").  Both orders of one ion share it."""
    _require_row(ion)
    return _FITTED_RANGE.get(_key(ion))


# --------------------------------------------------------- the computed curves

@dataclass(frozen=True)
class ComputedCurve:
    """One block of :data:`COMPUTED_FILE`: a whole table or a tail.

    ``stol`` is its grid (s = sinθ/λ, Å⁻¹), ``values`` maps ``"j0"``,
    ``"j2"`` (and ``"j4"`` on a table) to the ⟨jₙ⟩ on it, and the three
    strings are the block's own provenance lines; ``row`` is empty except on
    a bare (neutral-labelled) Brown row (a neutral 5d tail's configuration
    line names its state).
    """

    key: str
    kind: Literal["table", "tail"]
    stol: np.ndarray
    values: dict
    footing: str
    configuration: str
    row: str = ""


@lru_cache(maxsize=None)
def computed_curves() -> dict[str, ComputedCurve]:
    """Parse :data:`COMPUTED_FILE` once: ``{key: ComputedCurve}``.

    Each block's grid is checked to be s = s_first, s_first + 0.01, ..., 6, so
    a malformed file fails here and never as a wrong value.
    """
    text = (files(DATA_PACKAGE) / COMPUTED_FILE).read_text(encoding="utf-8")
    out: dict[str, ComputedCurve] = {}
    for chunk in text.split("\n@ ")[1:]:
        head, *body = chunk.split("\n")
        key, kind, *orders = head.split()
        meta = {}
        rows = []
        for line in body:
            if line.startswith("% "):
                name, _, value = line[2:].partition(": ")
                meta[name] = value
            elif line.strip() and not line.startswith("#"):
                rows.append(line)
        data = np.array(" ".join(rows).split(), dtype=np.float64).reshape(
            len(rows), 1 + len(orders))
        stol = data[:, 0]
        k0 = round(stol[0] / TABLE_STEP)
        want = np.round(np.arange(k0, round(TABLE_S_MAX / TABLE_STEP) + 1)
                        * TABLE_STEP, 2)
        if stol.shape != want.shape or not np.array_equal(stol, want):
            raise ValueError(f"{COMPUTED_FILE}: block {key!r} is not on "
                             f"s = {stol[0]:g}-{TABLE_S_MAX:g} at {TABLE_STEP:g}")
        out[key] = ComputedCurve(
            key=key, kind=kind, stol=stol,
            values={o: data[:, 1 + i] for i, o in enumerate(orders)},
            footing=meta["footing"], configuration=meta["configuration"],
            row=meta.get("row", ""))
    return out


def tabulated_spline(stol, values) -> CubicSpline:
    """The one interpolant of a tabulated ⟨jₙ⟩(s): a cubic spline through
    every point (not-a-knot end conditions; scipy's ``CubicSpline``).

    ``stol`` is the grid, s = sinθ/λ in Å⁻¹, strictly increasing, and
    ``values`` the ⟨jₙ⟩ on it.  On the shipped 0.01 Å⁻¹ grid the spline errs
    by at most 3.9 × 10⁻⁶ between the points on s = 0-1.5, at the first
    midpoint of a neutral 4d table (1.6 × 10⁻⁶ from s = 0.015), and by the
    file's rounding beyond, 8 × 10⁻⁸ (every table measured against its curve
    computed at 0.005 Å⁻¹, rietx #1691 and #1806); a linear interpolant on a
    0.05 grid errs by up to 0.011 in ⟨j₀⟩.
    The spline is C², so a refined cell moving s moves the value smoothly.
    The caller keeps s inside the grid: this evaluates nothing outside it.
    """
    x = np.asarray(stol, dtype=np.float64)
    y = np.asarray(values, dtype=np.float64)
    if x.ndim != 1 or x.shape != y.shape or len(x) < 4:
        raise ValueError(f"a tabulated form factor needs matching 1-D s and "
                         f"value arrays of at least 4 points; got {x.shape} "
                         f"and {y.shape}")
    if not (np.all(np.isfinite(x)) and np.all(np.isfinite(y))):
        raise ValueError("a tabulated form factor must be finite everywhere")
    if not np.all(np.diff(x) > 0.0):
        raise ValueError("a tabulated form factor's s grid must be strictly "
                         "increasing")
    return CubicSpline(x, y)


@lru_cache(maxsize=None)
def _spline(key: str, order: str) -> CubicSpline:
    curve = computed_curves()[key]
    return tabulated_spline(curve.stol, curve.values[order])


def _smoothstep(t):
    """The C² quintic 10t³ − 15t⁴ + 6t⁵ on [0, 1]: 0 → 1 with zero first and
    second derivatives at both ends, so the blended curve is C² wherever its
    two parts are."""
    t = np.clip(t, 0.0, 1.0)
    return t * t * t * (t * (6.0 * t - 15.0) + 10.0)


def _blend_onto_tail(ion: str, order: int, stol: np.ndarray, fit) -> np.ndarray:
    """The fitted row's value where s ≤ s_end, the row blended onto its
    computed tail over [s_end, s_end + :data:`TAIL_BLEND_WIDTH`], the tail
    beyond."""
    s_end = _FITTED_RANGE[ion]
    out = np.array(fit, dtype=np.float64)
    shape = out.shape
    out = np.atleast_1d(out)
    s = np.atleast_1d(stol)
    past = s > s_end
    w = _smoothstep((s[past] - s_end) / TAIL_BLEND_WIDTH)
    tail = _spline(ion, f"j{order}")(s[past])
    out[past] = np.where(w < 1.0, (1.0 - w) * out[past] + w * tail, tail)
    return out.reshape(shape)


def _value(ion: str, order: int, stol):
    """⟨j_order⟩(s), unchecked: the one evaluator of every row."""
    ion = _key(ion)
    key = _TABLE_KEY.get(ion)
    if key is not None:
        return _spline(key, f"j{order}")(np.asarray(stol, dtype=np.float64))
    coef, form = (_J0 if order == 0 else _J2).get(ion), _jn
    if coef is None:
        coef = (_J0_KOBAYASHI if order == 0 else _J2_KOBAYASHI).get(ion)
        form = _jn_kobayashi
    if coef is None:
        raise _no_row_error(ion)
    xp = get_backend()
    s = xp.asarray(stol, dtype=np.float64)
    fit = form(coef, s * s, stol2_factor=order > 0)
    s_np = np.asarray(stol, dtype=np.float64)
    if not np.any(s_np > _FITTED_RANGE[ion]):
        return fit
    return _blend_onto_tail(ion, order, s_np, fit)


@dataclass(frozen=True)
class PastFittedRange:
    """One fitted row (Brown's, or Kobayashi, Nagao & Ito's for a 5d ion)
    asked for past the range it was fitted over, where its value is the
    blend onto (then) its computed tail.

    ``stol`` is the largest s = sinθ/λ requested, ``s_max`` where the fit
    ends, ``footing`` the tail's code and footing, ``fitted_by`` whose fit
    the row is (``"Brown"`` or ``"Kobayashi, Nagao & Ito"``).
    """

    ion: str
    order: int
    s_max: float
    stol: float
    footing: str
    fitted_by: str

    @property
    def d_min(self) -> float:
        """The smallest d spacing, Å, inside the row's fitted range."""
        return 1.0 / (2.0 * self.s_max)


def past_fitted_range(ion: str, stol, g: float | None = None,
                      *, orders: tuple[int, ...] | None = None,
                      ) -> tuple[PastFittedRange, ...]:
    """Every fitted row ``ion`` uses that ``stol`` (a scalar or an array,
    Å⁻¹) reaches past its fitted range, so onto its computed tail.

    The one comparison of an s with a row's range.  ``orders`` defaults to the
    rows :func:`magnetic_form_factor` evaluates at this ``g``: ⟨j₀⟩ always,
    ⟨j₂⟩ when g ≠ 2.  Empty when every s is inside the range, and always for
    an ion served from a computed table.  Raises nothing for s ≤ 6.
    """
    _require_row(ion)
    k = _key(ion)
    s_max = _FITTED_RANGE.get(k)
    s_hi = float(np.max(np.asarray(stol, dtype=np.float64)))
    if s_max is None or not s_hi > s_max:
        return ()
    if orders is None:
        orders = (0,) if resolve_g(ion, g) == 2.0 else (0, 2)
    footing = computed_curves()[k].footing
    fitted_by = "Kobayashi, Nagao & Ito" if k in _J0_KOBAYASHI else "Brown"
    return tuple(PastFittedRange(ion=_public(k), order=order, s_max=s_max,
                                 stol=s_hi, footing=footing, fitted_by=fitted_by)
                 for order in orders)


def past_table_end(ion: str, stol) -> str | None:
    """The fact, without a fix, when ``stol`` reaches past s = 6 Å⁻¹, where
    every curve this table serves ends; ``None`` inside.  The caller names
    the fix, since only it knows how the s arose."""
    s_hi = float(np.max(np.asarray(stol, dtype=np.float64)))
    if not s_hi > TABLE_S_MAX:
        return None
    return (f"the {ion} magnetic form factor is asked for at s = sinθ/λ = "
            f"{s_hi:.3g} Å⁻¹ (d = {1.0 / (2.0 * s_hi):.3g} Å), past "
            f"s = {TABLE_S_MAX:g} Å⁻¹, where every curve the form-factor "
            f"table serves ends; no value is served beyond it.")


def _checked(ion: str, stol) -> None:
    """The direct evaluators' range check: an unknown ion, then s past the
    table's end, each refused before any value is computed."""
    _require_row(ion)
    msg = past_table_end(ion, stol)
    if msg is not None:
        raise ValueError(
            f"{msg} Evaluate it only at s ≤ {TABLE_S_MAX:g} Å⁻¹ "
            f"(d ≥ {1.0 / (2.0 * TABLE_S_MAX):.4g} Å).")


def _jn(coef: Coefficients, stol2, *, stol2_factor: bool):
    """Brown's analytic form, ITC Vol. C § 4.4.5 eq. (4.4.5.2)."""
    xp = get_backend()
    a0, a1, b0, b1, c0, c1, d = coef
    out = (a0 * xp.exp(-a1 * stol2) + b0 * xp.exp(-b1 * stol2)
           + c0 * xp.exp(-c1 * stol2) + d)
    return stol2 * out if stol2_factor else out


def _jn_kobayashi(coef: KobayashiCoefficients, stol2, *, stol2_factor: bool):
    """Kobayashi, Nagao & Ito's form: four exponentials and a constant
    (2011, *Acta Cryst.* A **67**, 473-480, eqs 8 and 9, p. 475)."""
    xp = get_backend()
    a0, a1, b0, b1, c0, c1, d0, d1, e = coef
    out = (a0 * xp.exp(-a1 * stol2) + b0 * xp.exp(-b1 * stol2)
           + c0 * xp.exp(-c1 * stol2) + d0 * xp.exp(-d1 * stol2) + e)
    return stol2 * out if stol2_factor else out


def j0(ion: str, stol):
    """⟨j₀⟩(s) for ``ion``; ``stol`` = s = sinθ/λ in Å⁻¹.  ⟨j₀⟩(0) = 1.

    A Brown or Kobayashi row is its analytic form up to the end of its
    fitted range, then blended onto its computed tail; a computed-table ion
    is the table's cubic
    spline (module docstring, "Computed curves").  Past s = 6 Å⁻¹, where
    every curve ends, it raises before computing anything.
    """
    _checked(ion, stol)
    return _value(ion, 0, stol)


def _j0_value(ion: str, stol):
    """:func:`j0` without the range check: the forward model's hot path, whose
    reflections were checked once at stage compile."""
    return _value(ion, 0, stol)


def j2(ion: str, stol):
    """⟨j₂⟩(s), **including its s² factor** on a fitted row, so ⟨j₂⟩(0) = 0
    exactly.  Evaluated and range-checked as :func:`j0` is."""
    _checked(ion, stol)
    return _value(ion, 2, stol)


def _j2_value(ion: str, stol):
    """:func:`j2` without the range check (see :func:`_j0_value`)."""
    return _value(ion, 2, stol)


#: What ``magnetic_form_factor`` used, for the report and the diagnostics: the
#: string is the approximation *in force*, not a label chosen per call site.
#: :func:`approximation_name` adds the row's footing after a "; ".
J0_ONLY = "dipole, <j0> only (g = 2)"
J0_J2 = "dipole, <j0> + (2/g - 1)<j2>"

#: Said of every computed curve wherever it is named (Yue, rietx #1691,
#: 2026-11-21: the computed rows ship labelled).
COMPUTED_LABEL = "computed for rietx, not peer-reviewed"


def _short_footing(footing: str) -> str:
    """A block's footing line without its parenthesised run settings."""
    return re.sub(r" \([^)]*\)", "", footing)


def footing_name(ion: str, *, stol_max: float | None = None) -> str:
    """What the row ``ion`` is, as :func:`approximation_name` names it: a
    computed table's code and footing, or Brown's or Kobayashi's row with its
    computed tail's footing, plus, for a bare (neutral-labelled) Brown row or
    a 5d row that is one configuration of several or an excited one, which
    configuration it is.  Reads the data file's own provenance lines.

    ``stol_max`` (s = sinθ/λ, Å⁻¹) is the largest s an evaluation reaches.
    Given, a Brown row names its computed tail only when ``stol_max`` passes
    the end of his fitted range (:func:`past_fitted_range`, the one
    comparison), since inside it his numbers are all that is used (rietx
    #1806, round 1 point 14).  ``None`` names the row over its whole range,
    tail included: what it serves before anything says how far a fit reaches.
    """
    _require_row(ion)
    k = _key(ion)
    key = _TABLE_KEY.get(k)
    if key is not None:
        c = computed_curves()[key]
        return (f"computed table ({_short_footing(c.footing)}, "
                f"{c.configuration}; {COMPUTED_LABEL})")
    c = computed_curves()[k]
    kob = _KOBAYASHI_ROW.get(k)
    out = ("Brown ITC Vol. C § 4.4.5" if kob is None else
           f"Kobayashi, Nagao & Ito 2011 ({kob[0]})")
    out += f" to s = {_FITTED_RANGE[k]:g} Å⁻¹"
    # the caller's spelling, never the internal key: a neutral row is keyed by
    # the bare symbol here, which the public lookups refuse as a bare label
    if stol_max is None or past_fitted_range(ion, stol_max, orders=(0,)):
        out += (f", computed tail beyond ({_short_footing(c.footing)}; "
                f"{COMPUTED_LABEL})")
    row = c.row or _kobayashi_note(k)
    return out + (f"; row: {row}" if row else "")


def _kobayashi_note(key: str) -> str:
    """What a 5d row is when that needs saying: the ground configuration of
    a label printed in several, or Au⁺'s excited one; empty otherwise."""
    others = _KOBAYASHI_OTHER.get(key)
    if others is not None:
        return (f"ground configuration ({_KOBAYASHI_GROUND_SOURCE[key]}); "
                f"also tabulated, not served: "
                f"{', '.join(cfg for cfg, _, _ in others)}")
    if key == "Au1+":
        return ("excited configuration 6s1 5d9; the ground 5d10 1S has no open "
                "shell to carry a moment")
    return ""


def configuration_assumed(label: str) -> str | None:
    """The fact behind ``MAGNETIC_CONFIGURATION_ASSUMED``, or ``None``.

    Kobayashi, Nagao & Ito (2011) print the neutral and singly charged W,
    Re, Os and Ir in two or three configurations, and a label names only
    the atom and its charge.  An explicit label (``"Re0"``, ``"Ir1+"``) is
    served on the free atom's or ion's ground configuration (Cowan 1981
    Table 4-3; NIST ASD for Ir⁺), and this says so, naming each other
    configuration with how much the moment would change on it at g = 2.
    A moment goes as 1/⟨j₀⟩, so the change is served/other − 1, signed.  It
    is given where ⟨j₀⟩ differs most over their fitted range, s = 0-1.5 Å⁻¹,
    and at s = 0.3, short of ⟨j₀⟩'s zero at 0.34-0.39 (the magnetic-path
    owner's ruling on #1824, 2026-12-01).  ``None`` for every
    other label, including a bare one, which is refused
    (:func:`bare_label_error`).
    """
    if is_bare(label) or _ION.match(label.strip()) is None:
        return None
    key = _key(label)
    others = _KOBAYASHI_OTHER.get(key)
    if others is None:
        return None
    stol = np.round(np.arange(151) * 0.01, 2)
    s2 = stol * stol
    served = np.asarray(_jn_kobayashi(_J0_KOBAYASHI[key], s2, stol2_factor=False))
    parts = []
    for cfg, _, coef in others:
        other = np.asarray(_jn_kobayashi(coef, s2, stol2_factor=False))
        i = int(np.argmax(np.abs(other - served)))
        at, end = (100 * (served[n] / other[n] - 1) for n in (i, 30))
        parts.append(f"{cfg} (moment {at:+.0f} % at s = {stol[i]:.2f} Å⁻¹, "
                     f"{end:+.0f} % at s = 0.3 Å⁻¹)")
    name = _public(key)
    return (f"{label!r} is served on {name}'s ground configuration, "
            f"{_KOBAYASHI_ROW[key][0]} ({_KOBAYASHI_GROUND_SOURCE[key]}); "
            f"Kobayashi, Nagao & Ito (2011) also tabulate {name} in "
            + "; ".join(parts))


def g_not_stated(ion: str, g: float | None) -> str | None:
    """The fact behind ``MAGNETIC_G_NOT_STATED``, or ``None``.

    A 5d ion with no stated g is served at g = 2, f = ⟨j₀⟩ alone.  Its orbital
    moment depends on the crystal field, so no free-ion g is offered in its
    place, and this says what the choice leaves out, in the dipole
    approximation (Brown, International Tables for Crystallography Vol. C
    § 4.4.5, 2004) on the rows of Kobayashi, Nagao & Ito (2011, Acta Cryst. A
    67, 473).  2/g − 1 = L/(L + 2S) is the orbital share of the moment,
    negative where the orbital moment opposes a larger spin moment.  A moment
    goes as 1/f, so a share w changes it by ⟨j₀⟩/(⟨j₀⟩ + w·⟨j₂⟩) − 1, given
    for this ion at w = ±0.25 and s = 0.1 and 0.2 Å⁻¹.
    *(Chosen: WP-1918, 2026-12-25 — an example of the size with both signs,
    not an estimate for the ion; every row is far from f's zero there)*
    ``None`` for a stated g, 2 included, and for every ion that is not 5d.
    """
    if g is not None or is_bare(ion) or _ION.match(ion.strip()) is None \
            or _key(ion) not in _J0_KOBAYASHI:
        return None
    stol = np.array([0.1, 0.2])
    served = np.asarray(magnetic_form_factor(ion, stol))
    along, against = (
        [round(abs(100 * float(c))) for c in
         served / np.asarray(magnetic_form_factor(ion, stol, 2 / (1 + share))) - 1]
        for share in (0.25, -0.25))
    return (f"states no Landé g, so the fit uses g = 2: a spin-only form factor, "
            f"⟨j₀⟩ alone. In a 5d ion the orbital moment often survives. Then "
            f"f = ⟨j₀⟩ + (2/g − 1)⟨j₂⟩, where 2/g − 1 is the orbital share of the "
            f"moment. With, for example, a share of +0.25 (g = 1.6) the moment would be "
            f"{along[0]} % smaller at s = sinθ/λ = 0.1 Å⁻¹ and {along[1]} % "
            f"smaller at 0.2; with −0.25 (g = 2.67), {against[0]} % and "
            f"{against[1]} % larger. That share is an example, not an estimate for this ion.")


def approximation_name(ion: str, g: float | None, *,
                       stol_max: float | None = None) -> str:
    """The name of the approximation :func:`magnetic_form_factor` will use,
    and the footing of the row it uses (:func:`footing_name`).

    Resolved without evaluating anything, so a report can name it before a fit
    runs and a caller can compare two species' treatment.  Every result that
    uses a row carries this name, so a computed row, a bare row that is not
    the neutral ground state, and a row whose footing is not identified are
    each said where the moment is reported (rietx #1691).  A stage compile
    passes its reflection list's largest s as ``stol_max``, so a fit that
    stays inside Brown's fitted range is not told it used a computed tail
    (:func:`footing_name`).
    """
    gg = resolve_g(ion, g)
    name = J0_ONLY if gg == 2.0 else f"{J0_J2}, g = {gg:g}"
    return f"{name}; {footing_name(ion, stol_max=stol_max)}"


def resolve_g(ion: str, g: float | None) -> float:
    """``g`` with the 3d default applied, or a refusal naming the ion.

    ``None`` on a 3d, 4d or 5d ion is the spin-only g = 2, which a 5d ion is
    warned about (:func:`g_not_stated`).  ``None`` on a 4f or 5f
    ion raises: see :func:`needs_explicit_g`.
    """
    if g is not None:
        if not np.isfinite(g) or g <= 0.0:
            raise ValueError(
                f"g = {g!r} for {ion!r} is not a Landé factor; it must be a "
                f"finite positive number (2 for a spin-only ion)")
        return float(g)
    if needs_explicit_g(ion):
        raise ValueError(
            f"{ion!r} is a 4f/5f ion, so its Landé g factor is not 2 and the "
            f"⟨j2⟩ term of the dipole approximation does not vanish. Give g "
            f"explicitly (Atom.moment.g); defaulting it to 2 would silently "
            f"drop a term worth tens of percent at high angle")
    return 2.0


def magnetic_form_factor(ion: str, stol, g: float | None = None):
    """f(s) = ⟨j₀⟩ + (2/g − 1)·⟨j₂⟩ — the dipole approximation.

    ``stol`` is s = sinθ/λ = 1/2d in Å⁻¹, the same argument the X-ray form factor and
    the Debye-Waller factor take (``crystallography.structure_factor``); it is
    **not** Q, and it is not Q/4π expressed in some other unit.

    At g = 2 the ⟨j₂⟩ coefficient is exactly zero and the term is not
    evaluated at all, so a 3d ion's f is ⟨j₀⟩ bit-for-bit.  An unknown ion and
    an s past 6 Å⁻¹ are refused before anything is evaluated.

    **A bare element label is refused.**  ``magnetic_form_factor("Mn", s)``
    raises, listing the Mn ions the table carries (:func:`bare_label_error`):
    the value depends on the oxidation state, so state it (``"Mn3+"``), or
    ``"Mn0"`` for the neutral atom.
    """
    _checked(ion, stol)
    gg = resolve_g(ion, g)
    c2_weight = 2.0 / gg - 1.0
    f = _value(ion, 0, stol)
    if c2_weight == 0.0:
        return f
    return f + c2_weight * _value(ion, 2, stol)
