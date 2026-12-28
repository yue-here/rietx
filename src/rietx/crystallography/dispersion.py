"""Anomalous scattering factors f′, f″ from the Cromer-Liberman tabulation.

The atomic scattering factor at a wavelength near an absorption edge is

    f(s, λ) = f₀(s) + f′(λ) + i·f″(λ)

with f₀ the elastic form factor of ``scattering.py``.  f′ and f″ (the real and
imaginary *dispersion corrections*, in electrons) depend on the photon energy
and not on the scattering angle — they are core-level resonance effects, so
they are tabulated per **element** and are essentially independent of valence.
f″ ≥ 0 in this convention.

Values are read from ``f1f2_CromerLiberman.dat``, an energy-trimmed extract of
the ESRF DABAX file of the same name (see ATTRIBUTION.md), generated with
D. T. Cromer's FPRIME program.  The **Kissel & Pratt (1990) high-energy-limit
correction is included** — they showed Cromer-Liberman's relativistic term
(5/3)·E_tot/mc² should carry a coefficient of 1, and the difference reaches
−1.3 e at uranium.  That is verified rather than taken on trust: gemmi computes
Cromer-Liberman with the same correction from an independent code path, and
agrees with this table to 1e-4 e in f′ for every element checked including U.

**Above 70 keV**, where the Cromer-Liberman tabulation ends, the values come
from ``f1f2_EPDL2025_high.dat`` and reach 200 keV (WP-1925).  f″ there is the
optical theorem applied to the photoelectric cross section of EPDL2025, the
photon library of Lawrence Livermore National Laboratory.  f′ is its
Kramers-Kronig integral, subtracted once at 70 keV::

    f″(E) = σ_photo(E) / (2·r_e·λ)
    f′(E) = f′_CL(E₀) + K(E) − K(E₀),   E₀ = 70 keV
    K(E)  = (2/π) P∫ ω·f″(ω) / (E² − ω²) dω

The constant is the last Cromer-Liberman row, so f′ has no step at 70 keV and
carries the same Kissel-Pratt limit on both sides.  Kissel's S-matrix factors,
an independent calculation, agree to 1.1 % in f″.  In f′ they agree to 0.17 e
up to uranium, more than 5 % in energy from a K edge
(``tests/test_dispersion_high_energy.py`` holds a sample).  No
measured f′ or f″ above 70 keV has been compared.

Cromer-Liberman is chosen for two reasons, neither of which is "best
available".  It is the crystallographic *reference* calculation — what
*International Tables* Vol. C §4.2.6 tabulates and what GSAS-II computes at
runtime — so a disagreement with another Rietveld code is attributable rather
than mysterious, which is this project's cross-code rule applied to a data
table.  And it is redistributable: the Chantler/NIST-FFAST tabulation is
better physics but is NIST Standard Reference Data, the statutory *exception*
to US-Government-works-are-public-domain, and the DABAX copy of it carries an
ESRF-only use restriction.

Its known weaknesses, recorded so they are not rediscovered as bugs:

* **Near an edge it is wrong in principle.** From DABAX's own header, it "does
  not account for the effects of neighboring atoms, which can be critical near
  an absorption edge" — within a few tens of eV the true f″ is the XANES of
  the *compound*, which no atomic table knows.  Hence the
  ``overrides`` escape hatch on the schema block, and :func:`near_edge` for a
  caller who wants to ask.
* **It produces occasional spurious f′** at the extremes of its range;
  xraylarch, which ships both, recommends Chantler over it wherever the two
  differ.  Between edges in the 3–70 keV powder band the two agree closely.

**Edges are not interpolated across.**  f″ falls smoothly with energy between
edges and jumps by nearly an order of magnitude at one (Fe K: 0.47 → 3.95 e
across a single grid interval), so a rise across the bracketing interval means
an edge sits inside it, and the request is refused rather than smeared — the
same policy, detected the same way, as ``attenuation.total_cross_section``.

Reference
---------
Cromer, D. T. & Liberman, D. (1970). *J. Chem. Phys.* **53**, 1891–1898.
Cromer, D. T. & Liberman, D. (1981). *Acta Cryst.* **A37**, 267–268.
Kissel, L. & Pratt, R. H. (1990). *Acta Cryst.* **A46**, 170–175.
Kissel, L., Zhou, B., Roy, S. C., Sen Gupta, S. K. & Pratt, R. H. (1995).
*Acta Cryst.* **A51**, 271–288 (the dispersion integral and its limit).
Cullen, D. E., Hubbell, J. H. & Kissel, L. (1997). *EPDL97*, UCRL-50400 vol. 6
rev. 5; the data used are EPDL2025, <https://nuclear.llnl.gov/EPICS/>.
"""

from __future__ import annotations

import re
from functools import lru_cache
from importlib import resources

import numpy as np

from .._about import DATA_PACKAGE as _DATA_PACKAGE
from .attenuation import _HC_EV_ANGSTROM

#: In energy order: the second file continues each element's grid above the
#: first's last row, 70 keV.
_DATA_FILES = ("f1f2_CromerLiberman.dat", "f1f2_EPDL2025_high.dat")

#: Z = 1, 2 are absent from the Cromer-Liberman tabulation.  Hydrogen and
#: helium have no absorption edge anywhere in the X-ray band (the H K edge is
#: 13.6 eV), so their dispersion corrections are ~1e-3 electrons on a form
#: factor of 1-2: exactly zero is a better answer than a refusal, and it lets a
#: hydrous phase (brucite, fluorapatite) refine with dispersion on.
_ZERO_DISPERSION = frozenset({"H", "D", "He"})

#: The way out a refusal outside the tabulated band names (issue #661,
#: WP-1532).  An agent at a 74 keV beamline met the refusal and found the
#: escape only in the :class:`~rietx.schemas.instrument.Dispersion`
#: docstring.  A caller that has already taken it (the recipe reader, which
#: declines and says so) strips it with ``str.removesuffix``.  The cost of
#: the escape is stated as it is: ``refine._dispersion_diagnostics`` reads
#: this same table, so out of band DISPERSION_NEGLECTED names every element
#: and sizes none (WP-2005).
OUT_OF_BAND_ESCAPE = (
    "; set `instrument.source.dispersion = None` to use f = f0 there "
    "(DISPERSION_NEGLECTED then names the elements and cannot size the "
    "neglect: it reads this same table), or supply a measured pair "
    "through the source's dispersion overrides")


@lru_cache(maxsize=None)
def _read_blocks(name: str) -> dict[str, np.ndarray]:
    """Parse one DABAX-layout file into {element: (n, 3) [E_eV, f′, f″]}."""
    text = (resources.files(_DATA_PACKAGE) / name).read_text(encoding="utf-8")
    table: dict[str, np.ndarray] = {}
    element: str | None = None
    rows: list[list[float]] = []
    for line in text.splitlines():
        if line.startswith("#S"):
            if element is not None and rows:
                table[element] = np.array(rows, dtype=np.float64)
            parts = line.split()
            element = parts[2] if len(parts) >= 3 else None
            rows = []
        elif element is not None and line.strip() and not line.startswith("#"):
            rows.append([float(v) for v in line.split()])
    if element is not None and rows:
        table[element] = np.array(rows, dtype=np.float64)
    if not table:
        raise RuntimeError(f"failed to parse the f′/f″ table {name}")
    return table


@lru_cache(maxsize=1)
def _load_table() -> dict[str, np.ndarray]:
    """{element: (n, 3) [E_eV, f′, f″]} over 3-200 keV, the two files joined."""
    low, high = map(_read_blocks, _DATA_FILES)
    return {sym: np.vstack([grid, high[sym]]) for sym, grid in low.items()}


def normalize_element(species: str) -> str:
    """Strip an ionic charge from a species label: ``"Zn2+"`` → ``"Zn"``.

    Deliberately *not* ``scattering.normalize_species``, which keeps the ion
    when an ionic f₀ is tabulated.  f′/f″ come from core levels that the
    valence electrons barely perturb, so every tabulation is per element; the
    asymmetry between the two lookups is physical, not an oversight. An
    isotope reads as its element (``scattering.xray_scatterer``), so ``"D"``
    and ``"2H"`` → ``"H"``, and ``"7Li1+"`` → ``"Li"``.
    """
    from .scattering import xray_scatterer

    s = xray_scatterer(species)
    m = re.match(r"^([A-Za-z]{1,2})(\d*[+-])?$", s)
    if not m:
        raise KeyError(f"cannot read an element symbol from species {species!r}")
    return m.group(1).capitalize()


@lru_cache(maxsize=None)
def edge_intervals(element: str) -> tuple[tuple[float, float], ...]:
    """Grid intervals (E_lo, E_hi) that contain an absorption edge.

    Detected from f″, which decreases monotonically with energy between edges
    and jumps upward at one.  These are exactly the intervals in which the
    tabulation cannot be interpolated.
    """
    sym = normalize_element(element)
    if sym in _ZERO_DISPERSION:
        return ()
    grid = _table_for(sym)
    rise = np.flatnonzero(np.diff(grid[:, 2]) > 0.0)
    return tuple((float(grid[i, 0]), float(grid[i + 1, 0])) for i in rise)


def edges(element: str) -> tuple[float, ...]:
    """Absorption-edge energies (eV) inside the tabulated band.

    Each is the geometric midpoint of the grid interval the jump falls in, so
    it is only located to that interval's ~0.4 % width — enough to say "the
    wavelength is near an edge", not enough to quote as an edge energy.
    """
    return tuple(float(np.sqrt(lo * hi)) for lo, hi in edge_intervals(element))


def _table_for(sym: str) -> np.ndarray:
    table = _load_table()
    if sym not in table:
        raise KeyError(
            f"no tabulated f'/f'' for element {sym!r} "
            "(the Cromer-Liberman tabulation and its continuation above "
            "70 keV cover Z = 3-98)")
    return table[sym]


def table_source(element: str, wavelength: float) -> str:
    """The table :func:`dispersion` reads there, in the words a CIF states."""
    low = _read_blocks(_DATA_FILES[0]).get(normalize_element(element))
    if low is None or _HC_EV_ANGSTROM / wavelength <= low[-1, 0]:
        return "Cromer & Liberman (1981)"
    return "rietx, from EPDL2025"


def near_edge(element: str, wavelength: float, window_ev: float) -> float | None:
    """The absorption edge within ``window_ev`` of this wavelength, or None.

    Near an edge f″ is the near-edge structure of the compound, which depends
    on coordination and oxidation state, so the atomic values
    :func:`dispersion` returns there are unreliable and a measured override is
    better.  How near matters is the caller's, so the window has no default.
    """
    energy = _HC_EV_ANGSTROM / wavelength
    for e in edges(element):
        if abs(energy - e) <= window_ev:
            return e
    return None


def dispersion(element: str, wavelength: float) -> tuple[float, float]:
    """(f′, f″) in electrons at ``wavelength`` (Å).

    f′ is interpolated linearly in log E and f″ log-log, matching how each
    behaves: f″ is a near-power-law between edges (as the photoelectric cross
    section it is proportional to is), while f′ changes sign and cannot be
    logged.  To 70 keV, on the 0.4 %-spaced grid, the choice is worth < 1e-4 e
    either way.  Above, the grid is 2 % apart and closes up around a K edge, and
    interpolating costs at most 0.005 e in f′ and 0.1 % of f″.

    Raises ``KeyError`` for an untabulated element and ``ValueError`` outside
    the tabulated band or inside a grid interval containing an edge.
    """
    sym = normalize_element(element)
    if sym in _ZERO_DISPERSION:
        return 0.0, 0.0
    grid = _table_for(sym)
    energy = _HC_EV_ANGSTROM / wavelength
    e = grid[:, 0]
    if not (e[0] <= energy <= e[-1]):
        raise ValueError(
            f"wavelength {wavelength} A (E = {energy / 1e3:.3f} keV) is outside "
            f"the tabulated {e[0] / 1e3:.0f}-{e[-1] / 1e3:.0f} keV band for {sym}"
            + OUT_OF_BAND_ESCAPE)
    i = int(np.searchsorted(e, energy)) - 1
    i = max(0, min(i, len(e) - 2))
    if grid[i + 1, 2] > grid[i, 2]:
        raise ValueError(
            f"E = {energy / 1e3:.4f} keV falls in the tabulation interval "
            f"[{e[i] / 1e3:.4f}, {e[i + 1] / 1e3:.4f}] keV that contains an "
            f"absorption edge of {sym}; f' and f'' cannot be interpolated "
            "there (f' has a cusp and f'' a step), and the tabulated atomic "
            "values would be wrong anyway — supply a measured pair through "
            "the source's dispersion overrides")
    t = (np.log(energy) - np.log(e[i])) / (np.log(e[i + 1]) - np.log(e[i]))
    fp = (1.0 - t) * grid[i, 1] + t * grid[i + 1, 1]
    fpp = np.exp((1.0 - t) * np.log(grid[i, 2]) + t * np.log(grid[i + 1, 2]))
    return float(fp), float(fpp)


def photoabsorption_barn(f_double_prime: float, wavelength: float) -> float:
    """Photoelectric cross section (barn/atom) implied by f″ — optical theorem.

        σ_photo = 2·r_e·λ·f″,   r_e = 2.8179403262e-5 Å,  1 Å² = 1e8 barn

    Only the *photoelectric* part: a total-attenuation table (Rayleigh +
    Compton included, as ``attenuation.total_cross_section`` returns) is larger
    by the elastic/inelastic scattering share — a few per cent, and largest for
    light elements, since photoabsorption grows about as Z⁴ and Rayleigh as Z².
    That is why µ is *not* re-sourced from f″; the two tables cross-check each
    other instead.
    """
    return 2.0 * 2.8179403262e-5 * wavelength * f_double_prime * 1e8


def dispersion_map(species: list[str], wavelength: float) -> dict[str, complex]:
    """{species label: f′ + i·f″} for every distinct label given.

    Keyed by the **raw** ``Atom.species`` string (``"Zn2+"``), which is what
    ``structure_factor.compile_phase_sites`` looks up, even though the lookup
    behind it is per element.
    """
    return {s: complex(*dispersion(s, wavelength)) for s in dict.fromkeys(species)}


#: An emission line takes its own f′/f″, and so its own |F|², where an
#: element's f′ or f″ at the line differs from line 0's by more than this
#: fraction of Z (:func:`resolve_lines`).  Below it the line shares line 0's
#: |F|², which saves a structure factor.  At 0.5 % of Z sharing moves a phase
#: scale by at most 0.4 %, so a weight fraction by at most 0.1 wt % (0.2
#: where two phases move oppositely), and a Biso by at most 0.04 Å², over Z = 3-98, the six tabulated Kα doublets and
#: a Kβ line at 14 % of its doublet (``tests/test_line_dispersion.py``).
#: *(Chosen: WP-2416, 2026-12-23 — the round number that keeps that bar.)*
LINE_SHARE_TOL = 0.005


def resolve(species: list[str], wavelength: float,
            overrides: dict[str, tuple[float, float]] | None = None
            ) -> dict[str, complex]:
    """{species label: f′ + i·f″} at one wavelength (Å).

    ``overrides`` maps an element symbol to a measured (f′, f″) pair, which
    replaces the table for that element at every wavelength.  An override is
    how a user supplies a value the table cannot give, inside an edge
    interval above all.
    """
    overrides = overrides or {}
    out: dict[str, complex] = {}
    for label in dict.fromkeys(species):
        sym = normalize_element(label)
        out[label] = complex(*(overrides[sym] if sym in overrides
                               else dispersion(sym, wavelength)))
    return out


def resolve_lines(species: list[str], wavelengths: tuple[float, ...],
                  overrides: dict[str, tuple[float, float]] | None = None
                  ) -> list[dict[str, complex]]:
    """:func:`resolve` per emission line, sharing line 0's where it serves.

    An entry **is** line 0's dict where no species' f′ or f″ moves by more
    than :data:`LINE_SHARE_TOL` of Z between the two lines.  Otherwise it is
    the line's own, for every species.  An override holds one pair for all
    lines, so an overridden element never splits a line; where another
    element does, the pair enters that line's |F|² too.
    """
    import gemmi

    first = resolve(species, wavelengths[0], overrides)
    out = [first]
    for lam in wavelengths[1:]:
        own = resolve(species, lam, overrides)
        apart = any(
            max(abs(f.real - first[label].real), abs(f.imag - first[label].imag))
            > LINE_SHARE_TOL * (gemmi.Element(normalize_element(label)).atomic_number or 1)
            for label, f in own.items())
        out.append(own if apart else first)
    return out
