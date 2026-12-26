"""Side-by-side comparison of refinement *settings* on the bundled standards.

The question this answers is the one that comes up every time a new correction
lands: **does it actually make the fit better, and where?**  That is hard to
read off two Rietveld panels drawn next to each other — the eye is poor at
differencing two difference curves — and it is not answerable from Rwp alone,
because some corrections provably cannot move Rwp at all (capillary absorption
is an exact reparameterisation of the scale and Biso; see
:mod:`rietx.model.absorption`) while others improve it by absorbing physics
that belongs elsewhere.

So this module runs the same standard under several variants and renders three
views, in increasing order of how much they actually settle:

1. **obs + one calculated curve per variant** — the familiar panel, for
   orientation only.
2. **weighted residual (y_obs − y_calc)/σ per variant, overlaid** — same
   vertical scale for every variant, so "smaller is better" is literal.
3. **cumulative Δχ² against the reference variant** — Σ_{2θ' ≤ 2θ}
   (δ²_variant − δ²_reference), plotted against 2θ
   (:func:`rietx.report.cumulative_delta_chi2` for any two results).  A *falling* curve is a
   variant winning; a rising one is losing; a flat one is a variant doing
   nothing.  The slope localises the improvement to the angles that produced
   it, which is the difference between "this correction helped" and "this
   correction helped *at the low-angle reflections, as its physics says it
   should*".  A correction that improves Rwp by rising sharply somewhere and
   falling elsewhere is absorbing something, not modelling it.

Alongside them go the statistics **and the structured diagnostics**, because a
variant can win panel 3 and still be inadmissible (`STEPHENS_STRAIN_NOT_POSITIVE`,
`ROUGHNESS_UNCONSTRAINED` …).  See the agent skill
§7-8 (`docs/skill/rietx/references/diagnostics.md` and `surprises.md`).

The standards mirror the acceptance suites' protocols exactly — same phases,
same instrument, same staged plan — because a comparison run under a different
protocol is not comparable to the recorded acceptance numbers.
``tests/test_compare_ui.py`` asserts that equality field by field, the plan's
own fields included, so the two cannot drift.  Each plan therefore declares the
suites' closing stage, ``closing_window_tol = CLOSING_WINDOW_TOL``, which the
package default leaves off since WP-2222 (WP-2036).

Datasets live in ``tests/data`` and are **not** shipped in the wheel; every
standard self-skips when its files are absent, exactly as the acceptance tests
do.  Pass ``data_dir`` to point elsewhere.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable
from dataclasses import dataclass, field, fields
from pathlib import Path

import numpy as np

from ..background import arpls
from ..model.profiles.caglioti import gaussian_fwhm
from ..schemas.instrument import (
    CAPILLARY_OFFSETS,
    HUMP_FWHM_MIN,
    BackgroundChebyshev,
    BackgroundFixedPlusChebyshev,
    BackgroundPSpline,
    Dispersion,
    EmissionLine,
    HumpComponent,
    Instrument,
    RoughnessPitschke,
    RoughnessSuortti,
    Source,
)
from ..schemas.peak_equation import PeakEquation
from ..schemas.plan import CLOSING_WINDOW_TOL
from ..schemas.results import require_two_theta_grid
from ..schemas.structure import (
    Parameter,
    Phase,
    PreferredOrientation,
    SphericalHarmonicTexture,
    StephensStrain,
    Structure,
)
from ..strategy.staged import ROUGHNESS_SEED, STRAIN_SEED_PPM, RefinementPlan, Stage
from .packed import CURVES_CEILING, Packed


def default_data_dir() -> Path:
    """``tests/data`` of a source checkout, or the cwd as a last resort."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        candidate = parent / "tests" / "data"
        if candidate.is_dir():
            return candidate
    return Path.cwd()


# ----------------------------------------------------------------------
# standards
# ----------------------------------------------------------------------
@dataclass
class StandardInputs:
    """Everything one comparison run needs, before any variant is applied."""

    data: object                       # PatternData
    structure: Structure
    instrument: Instrument
    plan: RefinementPlan
    two_theta_limits: tuple[float, float] | None = None


@dataclass(frozen=True)
class Standard:
    key: str
    title: str
    #: what the dataset is and what it anchors — shown in the UI, so it is the
    #: place a user learns that SRM 660c is an *absolute* accuracy anchor while
    #: the GSAS-II fluorapatite is only a cross-code consistency check
    description: str
    files: tuple[str, ...]
    #: which of ``files`` is the *measurement*, and the reader call that claims
    #: it.  Declared rather than inferred, for the reason ``DataRef`` records a
    #: reader call at all: ``files[0]`` is only a convention, and a pdCIF
    #: carrying a ``_meas`` and a ``_calc`` block is a different pattern
    #: depending on ``block``.  A consumer building a *project* from a standard
    #: (``rietx.examples``) has to state the call rather than inherit whichever
    #: block a default happens to pick.
    pattern: str
    build: Callable[[Path], StandardInputs]
    geometry: str                      # "bragg_brentano" | "debye_scherrer"
    reader_options: tuple[tuple[str, str], ...] = ()

    def available(self, data_dir: Path) -> bool:
        return all((data_dir / f).exists() for f in self.files)


def _p(v: float, **kw) -> Parameter:
    return Parameter(value=v, **kw)


def _qarr_phase(name, sg, cell, atoms, **kw) -> Phase:
    a, b, c, al, be, ga = cell
    from ..schemas.structure import Atom, Cell

    return Phase(
        name=name, space_group=sg,
        cell=Cell(a=_p(a), b=_p(b), c=_p(c),
                  alpha=_p(al), beta=_p(be), gamma=_p(ga)),
        atoms=[Atom(label=lab, species=sp, x=_p(x), y=_p(y), z=_p(z),
                    biso=_p(biso, min=0.0, max=25.0))
               for lab, sp, x, y, z, biso in atoms],
        scale=_p(1e-3, min=0.0),
        lor_size=_p(0.02, min=0.0),
        lor_strain=_p(0.0, min=0.0),
        **kw)


def qarr_instrument() -> Instrument:
    """CPD round-robin instrument: Philips Bragg-Brentano, R = 173 mm, Cu Kα
    doublet, diffracted-beam graphite monochromator (2θ_m = 26.6°)."""
    ins = Instrument.bragg_brentano(radiation="CuKa", goniometer_radius_mm=173.0,
                                    monochromator_two_theta=26.6)
    # dispersion DECLINED, not inherited: these standards mirror the
    # acceptance suites' protocols (tests/test_compare_ui.py pins that
    # field by field), and those pin the pre-v1.0 dispersion-off
    # baseline so the *comparison* is against a fixed reference.  The
    # `dispersion` variant below is what turns it on.
    ins.source.dispersion = None
    ins.background = BackgroundChebyshev.with_terms(6)
    return ins


def qpa_plan(*, texture: bool = False) -> RefinementPlan:
    """The QPA/round-robin protocol (mirrors ``tests/test_acceptance_qpa_roundrobin``)."""
    stages = [
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("zero_disp", ["instrument.zero_shift",
                            "instrument.geometry.sample_displacement"]),
        Stage("cell", ["phases.*.cell.*"]),
        Stage("profile_w", ["instrument.profile.w"]),
        Stage("profile", ["instrument.profile.u", "instrument.profile.v",
                          "instrument.profile.x", "instrument.profile.y"]),
        Stage("lines_axial", ["instrument.source.lines.*.weight",
                              "instrument.geometry.axial_sl"]),
        Stage("sample_broadening",
              ["phases.*.lor_size", "phases.*.lor_strain",
               "phases.*.gauss_size", "phases.*.gauss_strain"], seed=1e-4),
        Stage("biso", ["phases.*.atoms.*.biso"]),
    ]
    if texture:
        # either orientation model's block; each glob matches only a declared one
        stages.append(Stage("po", ["phases.*.preferred_orientation.r",
                                   "phases.*.texture.*"]))
    return RefinementPlan(stages=stages, closing_window_tol=CLOSING_WINDOW_TOL)


def _seed_scales(structure: Structure, ins: Instrument, data) -> None:
    """Match the summed calculated intensity to the data (equal split).

    One authority, in :func:`rietx.model.forward.seed_phase_scales`, since
    WP-1306 gave it a second caller — the PowderLine recipe reader, which
    assembles a model from a foreign document whose scale carries a foreign
    normalisation.
    """
    from ..model.forward import seed_phase_scales

    seed_phase_scales(structure, ins, data)


def corundum_phase() -> Phase:
    """α-Al₂O₃, R-3c (hexagonal axes); Lewis, Schwarzenbach & Flack (1982)."""
    return _qarr_phase("corundum", "R -3 c", (4.7593, 4.7593, 12.9917, 90, 90, 120),
                       [("Al", "Al", 0.0, 0.0, 0.35216, 0.30),
                        ("O", "O", 0.30624, 0.0, 0.25, 0.30)])


def zincite_phase() -> Phase:
    """ZnO wurtzite, P6₃mc; Kihara & Donnay (1985)."""
    return _qarr_phase("zincite", "P 63 m c", (3.2499, 3.2499, 5.2066, 90, 90, 120),
                       [("Zn", "Zn", 1 / 3, 2 / 3, 0.0, 0.55),
                        ("O", "O", 1 / 3, 2 / 3, 0.3826, 0.55)])


def fluorite_phase() -> Phase:
    """CaF₂, Fm-3m; both sites fully fixed by symmetry."""
    return _qarr_phase("fluorite", "F m -3 m", (5.4631, 5.4631, 5.4631, 90, 90, 90),
                       [("Ca", "Ca", 0.0, 0.0, 0.0, 0.55),
                        ("F", "F", 0.25, 0.25, 0.25, 0.75)])


def brucite_phase(*, textured: bool = False) -> Phase:
    """Mg(OH)₂, P-3m1; Zigan & Rothbauer (1967).  H is X-ray-invisible but
    carries 3.5 % of the molar mass, so it stays in the model with Biso held."""
    kw = {}
    if textured:
        kw["preferred_orientation"] = PreferredOrientation(axis=(0, 0, 1))
    return _qarr_phase("brucite", "P -3 m 1", (3.142, 3.142, 4.766, 90, 90, 120),
                       [("Mg", "Mg", 0.0, 0.0, 0.0, 0.70),
                        ("O", "O", 1 / 3, 2 / 3, 0.2216, 0.90),
                        ("H", "H", 1 / 3, 2 / 3, 0.4303, 2.5)], **kw)


def _build_qarr(phase_fn, filename, *, textured: bool = False):
    def build(data_dir: Path) -> StandardInputs:
        from ..io.readers import read_pattern

        data = read_pattern(data_dir / filename)
        structure = Structure(phases=[phase_fn()])
        ins = qarr_instrument()
        _seed_scales(structure, ins, data)
        return StandardInputs(data=data, structure=structure, instrument=ins,
                              plan=qpa_plan(texture=textured))
    return build


def _build_srm660c(data_dir: Path) -> StandardInputs:
    """NIST SRM 660c LaB6 — the package's **absolute** cell anchor.

    NIST protocol: the divergent-beam diffractometer is angle-calibrated, so
    the zero error is *held at 0* and specimen displacement refines instead;
    LaB6 is opaque to Cu Kα so transparency is held at 0 too.
    """
    from ..io.readers import read_pdcif
    from ..schemas.structure import Atom, Cell

    data = read_pdcif(data_dir / "nist_srm660c_100a.cif", block="_meas")
    structure = Structure(phases=[Phase(
        name="LaB6", space_group="P m -3 m", cell=Cell.cubic(4.1568),
        atoms=[
            Atom(label="La", species="La", x=_p(0.0), y=_p(0.0), z=_p(0.0),
                 biso=_p(0.355, min=0.0, max=25.0)),
            Atom(label="B", species="B", x=_p(0.198), y=_p(0.5), z=_p(0.5),
                 biso=_p(0.276, min=0.0, max=25.0)),
        ],
        scale=_p(1e-4, min=0.0),
    )])
    ins = Instrument.bragg_brentano(monochromator_two_theta=26.6)
    ins.source.dispersion = None   # declined, not inherited (see _qarr_instrument)
    ins.profile.w.value = 2e-3
    ins.profile.x.value = 5e-3
    ins.geometry.axial_sl.value = 0.025
    ins.geometry.axial_hl.value = 0.025
    ins.background = BackgroundChebyshev.with_terms(6)
    plan = RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("disp", ["instrument.geometry.sample_displacement"]),
        Stage("cell", ["phases.*.cell.*"]),
        Stage("profile_w", ["instrument.profile.w"]),
        Stage("profile", ["instrument.profile.u", "instrument.profile.v",
                          "instrument.profile.x", "instrument.profile.y"]),
        # S/L alone, H/L held at its declared 0.025, as the preset (WP-2012).
        Stage("lines_axial", ["instrument.source.lines.*.weight",
                              "instrument.geometry.axial_sl"]),
        Stage("biso", ["phases.*.atoms.*.biso"]),
    ], closing_window_tol=CLOSING_WINDOW_TOL)
    return StandardInputs(data=data, structure=structure, instrument=ins, plan=plan)


def _build_fap(data_dir: Path) -> StandardInputs:
    """GSAS-II's "LabData" fluorapatite — the **cross-code** row.

    Every other standard here is measured against a certificate or a weighed
    composition.  This one is measured against another Rietveld code's own
    converged answer for the same file, so what it shows is a *convention*
    difference rather than an error: the two cells sit +116 and +113 ppm apart,
    the same relative offset on both axes, which is a d-scale disagreement and
    not a structural one.  ±300 ppm is the honest band.

    Mirrors ``tests/test_acceptance_fap`` field for field (the anti-drift test
    in ``tests/test_compare_ui`` asserts it).  Since WP-1118 both read the
    protocol from ``FAP.EXP`` through :func:`~rietx.io.projects.gsas.read_gsas_exp`
    rather than restating it, so there is **one** authority for these numbers
    and it is the file; this builder used to be the second transcription of
    them.  Three parts of the protocol are GSAS's rather than ours and matter
    more than they look:

    * the tutorial's own 1.5405/1.5443 Å doublet, not the NIST/Hölzer preset —
      a 60 ppm wavelength difference lands straight on the cell being compared;
    * zero held at 0 with the specimen **displacement** refining instead, and
      the Caglioti terms held at the ``INST_XRY.PRM`` starting values, because
      those are GSAS's own refine flags;
    * dispersion **declined**, because GSAS's converged run did not apply
      f′/f″ either.  Adopting another code's protocol means adopting what it
      did not model as much as what it did.
    """
    from ..io.projects.gsas import gaussian_fwhm_squared_degrees, read_gsas_exp, to_structure
    from ..io.readers import read_pattern
    from ..schemas.pattern import PatternData

    exp = read_gsas_exp(data_dir / "FAP.EXP")
    hist = exp.histogram()
    terms = exp.profile().by_name()

    raw = read_pattern(data_dir / "FAP.XRA")
    # GSAS's own excluded region, as its ``EXC 2`` record states it.  Excluding
    # it reproduces GSAS's 5750 channels exactly, which is what makes the two
    # codes' agreement indices comparable at all.
    data = PatternData(two_theta=raw.two_theta, intensity=raw.intensity,
                       sigma=raw.sigma,
                       excluded_regions=list(hist.excluded_regions),
                       metadata=raw.metadata, diagnostics=raw.diagnostics)
    structure = to_structure(exp)
    phase = structure.phases[0]
    phase.name = "fluorapatite"
    # the file's refine flags are not this standard's: the staged plan below
    # frees parameters in order, so each is left to it (``None``; ``False``
    # is a fix no stage frees, WP-2341)
    for name in ("a", "b", "c", "alpha", "beta", "gamma"):
        edge = getattr(phase.cell, name)
        edge.vary = None
        if name in ("a", "b", "c"):
            edge.min = 1.0
    for atom in phase.atoms:
        for name in ("x", "y", "z", "occ", "biso"):
            getattr(atom, name).vary = None
    phase.scale = _p(1e-3, min=0.0)
    phase.lor_size = _p(terms["LX"].degrees, min=0.0)
    phase.lor_strain = _p(terms["LY"].degrees, min=0.0)

    lam1, lam2 = hist.wavelengths
    ins = Instrument.bragg_brentano()
    ins.source = Source(
        lines=[EmissionLine(wavelength=lam1),
               # the file's KRATIO field is blank, so this 0.5 is ours; the 0.5
               # it does state is the polarization below (WP-1118)
               EmissionLine(wavelength=lam2, weight=_p(0.5, min=0.0, max=1.0))],
        polarization=_p(hist.polarization, min=0.0, max=1.0),
        dispersion=None)
    # held, as their N flags say; GU GV GW are a Gaussian variance (#735)
    ins.profile.u.value = gaussian_fwhm_squared_degrees(terms["GU"])
    ins.profile.v.value = gaussian_fwhm_squared_degrees(terms["GV"])
    ins.profile.w.value = gaussian_fwhm_squared_degrees(terms["GW"])
    # S/L and H/L are near-degenerate (see Geometry docstring); refine one
    ins.geometry.axial_sl.value = 0.02
    ins.geometry.axial_hl.value = 0.02
    ins.background = BackgroundChebyshev.with_terms(6)

    plan = RefinementPlan(stages=[
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("disp", ["instrument.geometry.sample_displacement"]),
        Stage("cell", ["phases.*.cell.*"]),
        Stage("sample_lor", ["phases.*.lor_size", "phases.*.lor_strain"]),
        Stage("axial", ["instrument.geometry.axial_sl"]),
        Stage("biso", ["phases.*.atoms.*.biso"]),
    ])
    plan.intermediate_ftol = 1e-6
    plan.closing_window_tol = CLOSING_WINDOW_TOL
    return StandardInputs(data=data, structure=structure, instrument=ins,
                          plan=plan)


def _build_nac(data_dir: Path) -> StandardInputs:
    """APS 11-BM NAC + the CaF₂ impurity — synchrotron capillary geometry.

    The only standard here whose geometry can carry the cylindrical absorption
    correction, so it is the one to compare that variant on.

    The plan is ``mccusker_default`` **plus a Biso stage**, which is what
    ``tests/test_acceptance_nac`` runs — and freeing Biso is load-bearing for
    the absorption variant rather than incidental. Measured here at µR = 0.5,
    λ = 0.4139090 Å:

    * **Biso free** (this plan): Rwp 0.0930604 → 0.0930352, i.e. 2.5 × 10⁻⁵,
      and *every* displacement parameter moves by the same +0.0096 Å² — which
      is ΔB = c(µR)·λ²/2 = 0.11215 × 0.41391²/2 = 0.009606 to four decimals.
      That uniform shift is the correction's entire content. The residual
      2.5 × 10⁻⁵ in Rwp is not physics either: one impurity Biso sits on its
      lower bound and therefore cannot take its share of the shift.
    * **Biso held**: the two runs separate by 1.4 × 10⁻⁴ in Rwp — larger, and
      reading *that* as the correction working is exactly the mistake
      the agent skill §8.1 warns about. It is the leftover of an exact
      degeneracy that a frozen parameter turned into an inexact one.

    Unlike the acceptance test this goes straight to Rietveld rather than
    seeding from a Le Bail pass — one fit per variant instead of two, and it
    converges to the same place (Rwp 9.57 %).
    """
    from ..io.readers import read_pattern
    from ..schemas.structure import Atom, Cell

    data = read_pattern(data_dir / "11BM_NAC.fxye")
    structure = Structure.from_cif(str(data_dir / "cod_1000236.cif"))
    structure.phases.append(Phase(
        name="CaF2", space_group="F m -3 m", cell=Cell.cubic(5.4631),
        atoms=[
            Atom(label="Ca", species="Ca2+", x=_p(0.0), y=_p(0.0), z=_p(0.0),
                 biso=_p(0.6, min=0.0, max=25.0)),
            Atom(label="F", species="F1-", x=_p(0.25), y=_p(0.25), z=_p(0.25),
                 biso=_p(0.9, min=0.0, max=25.0)),
        ],
        scale=_p(1e-7, min=0.0),
    ))
    ins = Instrument.debye_scherrer(wavelength=0.4139090)
    ins.source.dispersion = None   # declined, not inherited (see _qarr_instrument)
    ins.profile.w.value = 2e-5
    ins.profile.x.value = 2e-3
    ins.background = BackgroundChebyshev.with_terms(6)
    plan = RefinementPlan.mccusker_default()
    plan.stages.append(Stage("biso", ["phases.*.atoms.*.biso"]))
    plan.closing_window_tol = CLOSING_WINDOW_TOL
    return StandardInputs(data=data, structure=structure, instrument=ins,
                          plan=plan, two_theta_limits=(2.0, 24.0))


def _build_lab6_capillary(data_dir: Path) -> StandardInputs:
    """APS 11-BM SRM 660a LaB₆ — the documented-bore capillary standard.

    Mirrors ``tests/test_acceptance_capillary`` field for field (the anti-drift
    test in ``tests/test_compare_ui`` asserts it), which is what makes the
    numbers in the UI the same numbers the acceptance asserts.

    This is the standard the capillary-absorption variant exists for.  Measured
    at µR = 0.679 over 2-60° 2θ: Rwp 0.0887609 moves 4e-9 and a moves 2e-11 Å,
    while **both** displacement parameters move by +0.01687 Å² — ΔB =
    c(µR)·λ²/2 = 0.016875.  Compare that against ``nac``, where one impurity Biso sits
    on its bound and cannot take its share, leaving a spurious 2.5e-5 in Rwp.
    """
    from ..io.readers import read_pattern

    data = read_pattern(data_dir / "11BM_LaB6_660a.fxye")
    structure = Structure.from_cif(str(data_dir / "cod_1000055.cif"))
    structure.phases[0].scale = _p(1e-4, min=0.0)
    for atom in structure.phases[0].atoms:
        atom.biso = _p(0.3, min=0.0, max=5.0)
    ins = Instrument.debye_scherrer(wavelength=0.4131280)
    ins.source.dispersion = None   # declined, not inherited (see _qarr_instrument)
    ins.profile.w.value = 2e-5
    ins.profile.x.value = 2e-3
    ins.background = BackgroundChebyshev.with_terms(8)
    plan = RefinementPlan.mccusker_default()
    plan.stages.append(Stage("biso", ["phases.*.atoms.*.biso"]))
    plan.closing_window_tol = CLOSING_WINDOW_TOL
    return StandardInputs(data=data, structure=structure, instrument=ins,
                          plan=plan, two_theta_limits=(2.0, 60.0))


STANDARDS: tuple[Standard, ...] = (
    Standard(
        key="srm660c", title="NIST SRM 660c — LaB₆ (lab CuKα)",
        description=("Certified line-profile standard on the NIST divergent-beam "
                     "diffractometer. The package's **absolute** cell anchor "
                     "(a = 4.156882(21) Å, +24 ppm). Zero held at 0, displacement "
                     "refined — the NIST protocol."),
        files=("nist_srm660c_100a.cif",), pattern="nist_srm660c_100a.cif",
        reader_options=(("block", "_meas"),), build=_build_srm660c,
        geometry="bragg_brentano"),
    Standard(
        key="corundum", title="Round-robin corundum — α-Al₂O₃ (lab CuKα)",
        description=("IUCr CPD round-robin pure phase, set beside SRM 676a's "
                     "certified cell, which belongs to another specimen: c/a "
                     "drifts +30 ppm from it and the absolute axes carry a "
                     "≈−300 ppm lab d-scale offset."),
        files=("qarr/corundum.prn",), pattern="qarr/corundum.prn",
        build=_build_qarr(corundum_phase, "qarr/corundum.prn"),
        geometry="bragg_brentano"),
    Standard(
        key="zincite", title="Zincite — ZnO (lab CuKα)",
        description=("Round-robin pure phase. The sharpest demonstration of "
                     "neglected anomalous scattering: applying f′/f″ barely moves "
                     "Rwp but takes B(O) from 0.02 to 0.43 Å² — a displacement "
                     "parameter that had been spending itself on Zn's missing f′."),
        files=("qarr/zincite.prn",), pattern="qarr/zincite.prn",
        build=_build_qarr(zincite_phase, "qarr/zincite.prn"),
        geometry="bragg_brentano"),
    Standard(
        key="fluorite", title="Fluorite — CaF₂ (lab CuKα)",
        description=("Round-robin pure phase; both sites fully fixed by symmetry, "
                     "so displacement parameters are the only structural freedom "
                     "and intensity-correction degeneracies show up cleanly."),
        files=("qarr/fluorite.prn",), pattern="qarr/fluorite.prn",
        build=_build_qarr(fluorite_phase, "qarr/fluorite.prn"),
        geometry="bragg_brentano"),
    Standard(
        key="brucite", title="Brucite — Mg(OH)₂ (lab CuKα)",
        description=("Round-robin pure phase and its designated preferred-orientation "
                     "specimen: strongly platy on (001). The anisotropic-strain test "
                     "case — where the improvement is real, passes ΔBIC, and is still "
                     "rejected by the positivity cone."),
        files=("qarr/brucite.prn",), pattern="qarr/brucite.prn",
        build=_build_qarr(brucite_phase, "qarr/brucite.prn"),
        geometry="bragg_brentano"),
    Standard(
        key="fap", title="GSAS-II LabData — fluorapatite (lab CuKα doublet)",
        description=("The **cross-code** row: measured against GSAS's own "
                     "converged refinement of the same file rather than a "
                     "certificate. Seven sites with real coordinate freedom, "
                     "counts only (Poisson σ), and GSAS's 130° exclusion, so "
                     "the two codes' agreement indices cover the same 5750 "
                     "channels. The cells sit +116 and +113 ppm apart — the "
                     "same relative offset on both axes, which is a d-scale "
                     "convention difference, not a structural one."),
        files=("FAP.XRA", "FAP.EXP"), pattern="FAP.XRA", build=_build_fap,
        geometry="bragg_brentano"),
    Standard(
        key="nac", title="APS 11-BM — NAC + CaF₂ (synchrotron capillary)",
        description=("Na₂Ca₃Al₂F₁₄ with a fluorite impurity, λ = 0.4139090 Å, fitted "
                     "2-24° 2θ. The only debye_scherrer standard here, so the only "
                     "one where the capillary absorption variant applies."),
        files=("11BM_NAC.fxye", "cod_1000236.cif"), pattern="11BM_NAC.fxye",
        build=_build_nac,
        geometry="debye_scherrer"),
    Standard(
        key="lab6_capillary", title="APS 11-BM — NIST SRM 660a LaB₆ (capillary)",
        description=("The only standard here whose specimen container is "
                     "documented: 11-BM's mail-in 0.81 mm Kapton tube, giving "
                     "µR ≈ 0.5-0.7 from the composition. λ = 0.4131280 Å was "
                     "calibrated at the beamline against LaB₆ itself, so the "
                     "cell is circular here and is not an anchor — the "
                     "absorption variant's Biso shift is what this one shows."),
        files=("11BM_LaB6_660a.fxye", "cod_1000055.cif"),
        pattern="11BM_LaB6_660a.fxye",
        build=_build_lab6_capillary, geometry="debye_scherrer"),
)

STANDARD_BY_KEY = {s.key: s for s in STANDARDS}


# ----------------------------------------------------------------------
# variants — the "settings" axis
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class Variant:
    key: str
    title: str
    #: what to *look* for, not just what it does — a variant whose whole point
    #: is that it cannot move Rwp needs to say so where the user reads it
    description: str
    apply: Callable[[StandardInputs], None]
    #: geometry kinds this variant is meaningful for; empty = all
    geometries: tuple[str, ...] = ()

    def applies_to(self, standard: Standard) -> bool:
        return not self.geometries or standard.geometry in self.geometries


def _noop(_inputs: StandardInputs) -> None:
    pass


def _with_dispersion(inputs: StandardInputs) -> None:
    inputs.instrument.source.dispersion = Dispersion()


def _with_voigt(inputs: StandardInputs) -> None:
    inputs.instrument.profile.shape = "voigt"


def _with_pspline(inputs: StandardInputs) -> None:
    lo, hi = inputs.two_theta_limits or (None, None)
    tt = np.asarray(inputs.data.two_theta)
    lo = float(tt.min()) if lo is None else lo
    hi = float(tt.max()) if hi is None else hi
    inputs.instrument.background = BackgroundPSpline.for_range(lo, hi,
                                                               knot_step_deg=8.0)


def _with_fixed_curve_scale(inputs: StandardInputs) -> None:
    """An arPLS baseline held under a low-order polynomial, with its scale free.

    The shape WP-1309 added is ``y = Σ c_n T_n + s·f``, and what it exists for is
    a **measured** f: an empty can, a blank capillary, a matrix-only scan.  None
    of these standards ships with the blank that was scanned beside it, so the
    curve here is the pattern's own arPLS baseline (λ = 1e7, the λ
    ``background.peak_mask`` already quotes) and the comparison is about the
    *scale*, not about the curve.

    One pair in the repository does have both halves, and it is not a standard
    here: ``11BM_Si640c.xy`` with ``11BM_Kapton.xy``, the same capillary scanned
    empty.  `tests/test_acceptance_si640c.py`'s blank arms are where that pair
    is refined, and they are what this variant's mechanism looks like on a
    measured curve.

    The expectation was s ≈ 1, on the grounds that an estimated baseline is on
    the pattern's own scale by construction.  Measured on the NAC standard it is
    **0.850(67)**, with Rwp 0.09317 → 0.08603: a stiff arPLS baseline sits some
    15 % high in level over a peaky range, and the scale is the only parameter in
    the model that can say so, because the Chebyshev on top is additive.  So this
    variant does move Rwp, and what it demonstrates is the mechanism the feature
    is for rather than an estimator's failing.

    `HIGH_CORRELATION` fires, against c0, and that is the correct report rather
    than a fit failure: the curve and the constant term are largely parallel.
    Read the scale beside it, and keep the polynomial low-order — given enough
    terms the polynomial describes the curve itself and the scale becomes a
    number about the polynomial (WP-1309's Findings has that row measured).

    With a *measured* blank the same scale answers a physical question instead:
    a blank is never on the specimen's scale, because the two scans differ in
    monitor normalisation and the specimen attenuates the container's own
    scattering.
    """
    tt = np.asarray(inputs.data.tt())
    baseline = arpls(np.asarray(inputs.data.y()), 1e7)
    inputs.instrument.background = BackgroundFixedPlusChebyshev(
        fixed_two_theta=tt.tolist(),
        fixed_intensity=baseline.tolist(),
        fixed_source="arPLS λ=1e7 baseline of this pattern (rietx compare)",
        scale=Parameter(value=1.0, min=0.0),
        chebyshev=BackgroundChebyshev.with_terms(3),
    )


def _with_hump(inputs: StandardInputs) -> None:
    """Declare one broad Gaussian at the low-angle third of the range and free it.

    Placed at 1/3 of the fitted range and 6° wide because that is where a
    diffuse hump lives on a real pattern (the motivating BT-1 case is 5.8° wide
    at 14.4° over 5-152°), and because the *comparison* has to be reproducible
    across standards that share no 2θ range.  **None of these standards has a
    known hump**, which is what makes this variant informative in the honest
    direction: three free parameters over a background that is already right
    should buy essentially nothing, and what says so is
    ``identifiability.background_absorption`` plus ``hump_width_ratios`` — not Rwp, which a
    free peak can always improve.

    The stage is appended rather than merged into ``scale_bkg`` for the reason
    ``strategy/staged._EXTRA_COMPONENT_STAGE`` gives: a free position over
    peaks that have not been placed yet hunts the wrong misfit.
    """
    lo, hi = inputs.two_theta_limits or (None, None)
    tt = np.asarray(inputs.data.two_theta)
    lo = float(tt.min()) if lo is None else lo
    hi = float(tt.max()) if hi is None else hi
    y = np.asarray(inputs.data.intensity, dtype=float)
    inputs.instrument.extra_components = [HumpComponent(
        label="comparison hump",
        position=Parameter(value=lo + (hi - lo) / 3.0, unit="deg"),
        height=Parameter(value=0.05 * float(np.median(y)), min=0.0,
                         unit="counts"),
        fwhm=Parameter(value=6.0, min=HUMP_FWHM_MIN, unit="deg"))]
    inputs.plan.stages.append(
        Stage("extra_components", ["instrument.extra_components.*"]))


def _with_tail(inputs: StandardInputs) -> None:
    """Declare a constant one-sided tail, ``tail_extent = m0``, and free it late.

    Constant because a comparison has to mean the same thing on standards
    that share no 2θ range, and because it is the one shape a zero shift half
    absorbs: to first order in m a tail moves every centroid by the same
    0.14·m, so what this variant measures is the *asymmetry* left once the
    position is placed (WP-2351 § Measured: zero alone took a constant tail's
    cells to within 2.5 esd, never an angle-dependent one's).

    Seeded at minus the instrument's Gaussian FWHM at mid-range, never at
    zero.  At m = 0 the tail's column is exactly a constant shift's, the
    zero shift's column, so a fit started there starts on a singular normal
    matrix; one Gaussian width below the line is a size every standard here
    can resolve, on its own width scale, and on the side transparency and a
    beam footprint put a tail.  It is a *declared assumption of the
    comparison*, like the capillary variant's radius.

    The stage is appended, as the hump's is: a free extent over lines whose
    positions and widths are not yet placed hunts whatever misfit they leave.

    Measured 2026-12-16 (``[dev,jax,torch]``, Linux x86-64, other fits
    sharing the machine, two runs each): corundum m0 = -0.456(11)°, Rwp
    0.1436 → 0.1159, zero -0.075 → -0.053(30), displacement 0.0075 →
    -0.042(47), cell a 1.2 esd; 322-339 s against the baseline's 2 s, since
    the closed form's E₁ is paid at every point of windows widened by |m|.
    NAC m0 = -0.0057(7)°, Rwp 0.09288 → 0.09185; 12-19 s against 4 s.  No
    correlation with m0 flagged on either.
    """
    lo, hi = inputs.two_theta_limits or (None, None)
    tt = np.asarray(inputs.data.two_theta)
    lo = float(tt.min()) if lo is None else lo
    hi = float(tt.max()) if hi is None else hi
    profile = inputs.instrument.profile
    width = float(gaussian_fwhm(np.asarray([(lo + hi) / 4.0]), profile.u.value,
                                profile.v.value, profile.w.value)[0])
    j = len(inputs.instrument.peak_equations)
    inputs.instrument.peak_equations = [*inputs.instrument.peak_equations,
                                        PeakEquation(
        target="tail_extent", expression="m0",
        coefficients={"m0": Parameter(value=-width, unit="deg")})]
    inputs.plan.stages.append(
        Stage("tail", [f"instrument.peak_equations.{j}.m0"]))


def _with_roughness_suortti(inputs: StandardInputs) -> None:
    inputs.instrument.geometry.surface_roughness = RoughnessSuortti()
    inputs.plan.stages.append(
        Stage("roughness", ["instrument.geometry.surface_roughness.*"],
              seed=ROUGHNESS_SEED))


def _with_roughness_pitschke(inputs: StandardInputs) -> None:
    inputs.instrument.geometry.surface_roughness = RoughnessPitschke()
    inputs.plan.stages.append(
        Stage("roughness", ["instrument.geometry.surface_roughness.*"],
              seed=ROUGHNESS_SEED))


def _with_extinction(inputs: StandardInputs) -> None:
    for phase in inputs.structure.phases:  # opt-in since WP-1944
        if phase.extinction is None:
            phase.extinction = 0.0
    inputs.plan.stages.append(
        Stage("extinction", ["phases.*.extinction"]))


def _with_preferred_orientation(inputs: StandardInputs) -> None:
    for phase in inputs.structure.phases:
        if phase.preferred_orientation is None:
            phase.preferred_orientation = PreferredOrientation(
                axis=_dominant_axis(phase))
    inputs.plan.stages.append(
        Stage("preferred_orientation", ["phases.*.preferred_orientation.r"]))


def _with_texture(inputs: StandardInputs) -> None:
    """The spherical-harmonics texture to order 4 on every phase (WP-1960).

    No axis to guess, unlike March-Dollase, and order 4 is the lowest every
    Laue class has a term at.  A phase already carrying a March-Dollase block
    keeps it: the two are one effect, and a phase declares one of them.
    """
    for phase in inputs.structure.phases:
        if phase.preferred_orientation is None and phase.texture is None:
            phase.texture = SphericalHarmonicTexture(order=4)
    inputs.plan.stages.append(Stage("texture", ["phases.*.texture.*"]))


def _dominant_axis(phase: Phase) -> tuple[int, int, int]:
    """(001) for a hexagonal/trigonal/tetragonal cell, (100) otherwise.

    A guess, and labelled one in the UI: the March axis is a property of the
    crystallite habit, not of the cell.  It is the right guess for the layered
    and prismatic minerals here (brucite plates on (001)) and a harmless one
    elsewhere, because r ≡ 1 is the exact identity — a PO block that finds no
    texture simply stays at 1.
    """
    cell = phase.cell
    if abs(cell.gamma.value - 120.0) < 1e-6 or (
            abs(cell.a.value - cell.b.value) < 1e-9
            and abs(cell.c.value - cell.a.value) > 1e-6):
        return (0, 0, 1)
    return (1, 0, 0)


def _with_stephens(inputs: StandardInputs) -> None:
    """Attach an isotropic-seeded Stephens block and free it *in* the
    sample-broadening stage.

    Not in a stage of its own, and this is not a style choice: a microstrain
    block **locks** ``lor_strain`` (its isotropic direction is literally that
    residual column), so a later stage would leave the isotropic width
    unrefined right up to the moment several correlated patterns turn on at
    once — the worst possible starting point.  See ``strategy/staged.py``'s
    ``sample_refine``, which is built the same way.
    """
    for phase in inputs.structure.phases:
        if phase.microstrain is None:
            phase.microstrain = StephensStrain.isotropic(STRAIN_SEED_PPM, phase.cell)
    _extend_broadening_stage(inputs.plan, ["phases.*.microstrain.dof.*"],
                             strain_seed=STRAIN_SEED_PPM)


def _extend_broadening_stage(plan: RefinementPlan, globs: list[str],
                             **kw) -> None:
    """Add ``globs`` to the plan's sample-broadening stage, or append one."""
    for stage in plan.stages:
        if stage.name in ("sample_broadening", "sample_profile"):
            stage.turn_on = list(stage.turn_on) + globs
            for name, value in kw.items():
                setattr(stage, name, value)
            return
    plan.stages.append(Stage("sample_broadening", globs, **kw))


def _with_capillary_absorption(inputs: StandardInputs) -> None:
    """µR = 0.5 for an 0.8 mm-bore capillary at typical packing.

    Fixed rather than estimated so the comparison is reproducible across
    standards, and because µR is *not* refinable by construction (it is an
    exactly singular direction alongside the scale and Biso).  Expect Rwp to be
    **identical** to the baseline and Biso to move by ΔB = c(µR)·λ²/2 — that is
    the whole content of the correction, and the reason the results table shows
    Biso next to Rwp.  (The ``lab6_capillary`` standard is the one whose real
    bore is documented — 0.81 mm — so 0.5 there is a round number near the
    composition estimate of 0.67 rather than a stand-in for a missing one.)
    """
    inputs.instrument.geometry.mu_r = 0.5


def _with_capillary_displacement(inputs: StandardInputs) -> None:
    """Free McCusker eq (4)'s two offsets beside the zero shift.

    A *displacement* variant, so unlike the absorption one it is meant to move
    Rwp: the correction adds two position degrees of freedom the baseline
    holds at zero.  What it is really for is the trio — the offsets and
    ``zero_shift`` span {sin2θ, cos2θ, 1} over the measured range, so the
    identifiability panel's correlations and the Δχ² curve together say
    whether this instrument's range *can* separate them, which is the question
    §12.3 asks and no single Rwp answers.

    R = 1000 mm where none is declared: 11-BM's diffraction circle is metres,
    and the offsets are only ever read as x/R, so an R off by a factor moves
    the fitted millimetres by that factor and nothing else.  It is a *declared
    assumption of the comparison*, which is why the panel shows the fitted
    values rather than only the agreement indices.
    """
    geom = inputs.instrument.geometry
    if not geom.goniometer_radius_mm:
        geom.goniometer_radius_mm = 1000.0
    for stage in inputs.plan.stages:
        if "instrument.zero_shift" in stage.turn_on:
            stage.turn_on = list(stage.turn_on) + [
                f"instrument.geometry.{n}" for n in CAPILLARY_OFFSETS]
            return
    inputs.plan.stages.insert(1, Stage("capillary_displacement",
                                       [f"instrument.geometry.{n}"
                                        for n in CAPILLARY_OFFSETS]))


def _with_flat_plate_absorption(inputs: StandardInputs) -> None:
    """µt = 0.5: a *finite-thickness* reflection specimen, ITC (2).

    The one flat-plate variant whose baseline is not "off but harmless": every
    Bragg-Brentano standard here is a thick back-packed mount, for which ITC
    (1a) gives an exactly angle-independent A, so the baseline is the physically
    right model and this variant deliberately mis-declares the specimen.  What
    it demonstrates is the *size* of the mistake in the other direction — a
    genuinely thin mount fitted as though it were thick — and that is large:
    ΔBiso runs to −1.5 Å² at µt = 0.2 over a Cu Kα range, an order of magnitude
    past the capillary case, and unlike the capillary it moves Rwp too.
    """
    inputs.instrument.geometry.mu_t = 0.5


def _with_automatic_slit(inputs: StandardInputs) -> None:
    """Declares a slit no standard here was measured with, so it shows the size
    of the mistake: the calculated peaks are multiplied by sin θ, and Biso and
    the scale absorb what they can of it."""
    inputs.instrument.geometry.divergence_slit = "automatic"


def _with_overspill(inputs: StandardInputs) -> None:
    """Declares a 1° slit on a 20 mm specimen, a common pair, on standards whose
    specimen length no record gives, so it shows the size of the correction."""
    inputs.instrument.geometry.divergence_slit_deg = 1.0
    inputs.instrument.geometry.specimen_length_mm = 20.0


VARIANTS: tuple[Variant, ...] = (
    Variant("baseline", "Baseline",
            "The standard's own acceptance protocol, unmodified. Every other "
            "variant is this plus one change, and the Δχ² panel is measured "
            "against whichever variant you mark as the reference.",
            _noop),
    Variant("dispersion", "+ anomalous f′, f″",
            "Cromer-Liberman dispersion on every species. Watch the displacement "
            "parameters and (multi-phase) the QPA fractions, not Rwp — measured "
            "on the round robin this took QPA RMS error 2.26 → 0.69 wt %.",
            _with_dispersion),
    Variant("voigt", "+ true Voigt peak shape",
            "Exact Gaussian⊗Lorentzian instead of the TCHZ pseudo-Voigt "
            "approximation, from the same U,V,W,X,Y. Differences sit on the "
            "peaks, in their cores as well as their flanks, and the refined "
            "widths move most: measured on SRM 660c, the 11-BM LaB₆ "
            "capillary and NAC, X rose about 7 %.",
            _with_voigt),
    Variant("pspline", "+ P-spline background",
            "Penalised spline (8° knots) instead of Chebyshev-6. If Rwp improves "
            "a lot, read identifiability.background_absorption before "
            "believing it — a "
            "background flexible enough to imitate peaks biases ADPs up and "
            "scales down while Rwp falls.",
            _with_pspline),
    Variant("fixed_curve_scale", "+ a scaled fixed curve",
            "The pattern's own arPLS baseline held additively under a "
            "Chebyshev-3, with the curve's scale refined — TOPAS's "
            "bkg_file(\"f.xy\", @, s) shape. On NAC the scale lands at "
            "0.850(67) and Rwp falls 0.09317 → 0.08603: the stiff baseline is "
            "~15 % high in level and an additive polynomial cannot say so. "
            "Expect HIGH_CORRELATION against c0, which is the correct report "
            "and not a failure — and keep the polynomial low-order, because "
            "enough terms describe the curve themselves.",
            _with_fixed_curve_scale),
    Variant("hump", "+ one explicit hump",
            "One broad Gaussian (6° FWHM, a third of the way up the range) "
            "added on top of the standard's own background, freed in a late "
            "stage. None of these standards has a known hump, so the expected "
            "answer is 'buys nothing': read "
            "identifiability.background_absorption and "
            "hump_width_ratios, never Rwp — three free parameters "
            "with an unconstrained position improve Rwp whether or not there "
            "is anything there.",
            _with_hump),
    Variant("tail", "+ one-sided tail",
            "Every line convolved with a one-sided exponential of constant "
            "extent m0, seeded one Gaussian width below the line and freed in a "
            "late stage. To first order a tail is a shift, so read m0 beside the "
            "zero shift and displacement and the difference curve's asymmetry "
            "under each peak, not Rwp alone. On corundum (lab, Bragg-Brentano) "
            "m0 lands at -0.456(11)° and Rwp falls 0.1436 → 0.1159; on NAC "
            "(synchrotron capillary) at -0.0057(7)°. Slow: every window point "
            "pays the tail's E₁, and corundum's fit took minutes against the "
            "baseline's seconds.",
            _with_tail),
    Variant("roughness_suortti", "+ surface roughness (Suortti)",
            "Low-angle intensity decrease, Suortti (1972). Bounded ≤ 1 "
            "everywhere. Note b is bimodal — both b → 0 and b → ∞ are the "
            "identity — so read result.roughness_intensity_decrease, not the value of b.",
            _with_roughness_suortti, geometries=("bragg_brentano",)),
    Variant("roughness_pitschke", "+ surface roughness (Pitschke)",
            "The same aberration, Pitschke et al. (1993). Empirical below "
            "sinθ = 2τ (ROUGHNESS_PAST_TURNOVER) and *amplifying* below "
            "sinθ = τ (ROUGHNESS_OUTSIDE_REGIME).",
            _with_roughness_pitschke, geometries=("bragg_brentano",)),
    Variant("extinction", "+ primary extinction",
            "Sabine polycrystalline blend on the strongest low-angle reflections. "
            "Correlates with the scale at ρ ≈ 0.97 — a genuine degeneracy, so "
            "expect HIGH_CORRELATION and treat any 'improvement' sceptically.",
            _with_extinction),
    Variant("preferred_orientation", "+ March-Dollase texture",
            "Single-axis March-Dollase on a guessed axis ((001) for hexagonal/"
            "trigonal/tetragonal cells, (100) otherwise). r ≡ 1 is the exact "
            "identity, so an untextured specimen simply stays there.",
            _with_preferred_orientation),
    Variant("texture", "+ spherical-harmonics texture",
            "Symmetrised harmonics to order 4 on every phase: no axis to guess, "
            "and 1-14 coefficients by Laue class. Every C = 0 is the exact "
            "identity. Judge it by result.texture's J and minimum P beside the "
            "composition, never by Rwp alone; TEXTURE_NOT_POSITIVE rejects the "
            "coefficients whatever the statistics say.",
            _with_texture),
    Variant("stephens", "+ Stephens anisotropic strain",
            "hkl-dependent Lorentzian widths, seeded on the isotropic ray. "
            "Judge with ΔBIC, not Hamilton's R-ratio (useless at 7000 channels). "
            "The default LM driver holds the strain cone, and CONSTRAINT_ACTIVE "
            "says when the cone bound: the coefficients are then admissible, "
            "not measured. Under solver='trf' check STEPHENS_STRAIN_NOT_POSITIVE, "
            "which rejects the coefficients whatever the statistics say.",
            _with_stephens),
    Variant("absorption", "+ capillary absorption (µR = 0.5)",
            "Rouse cylinder transmission. It is an exact reparameterisation of "
            "{scale, Biso}, so **Rwp cannot change** — if it does, something is "
            "wrong. The whole effect is the Biso column of the results table.",
            _with_capillary_absorption, geometries=("debye_scherrer",)),
    Variant("capillary_displacement", "+ capillary displacement (eq 4)",
            "McCusker eq (4): the capillary off the centre of the 2θ circle, "
            "sin2θ along the beam and cos2θ across it, freed beside the zero "
            "shift. Read the correlations, not only Rwp — the three span "
            "{sin2θ, cos2θ, 1} and a short range cannot separate them. At a "
            "synchrotron with a crystal analyser the expected answer is "
            "'both ≈ 0'.",
            _with_capillary_displacement, geometries=("debye_scherrer",)),
    Variant("flat_plate", "+ finite specimen thickness (µt = 0.5)",
            "ITC (2) flat-plate absorption — declares a thin layer where the "
            "baseline assumes an infinitely thick mount. Unlike the capillary "
            "case it is *not* an exact reparameterisation, so Rwp moves too; the "
            "point is the scale of the Biso shift a mis-declared thickness "
            "causes, which reaches Å².",
            _with_flat_plate_absorption, geometries=("bragg_brentano",)),
    Variant("automatic_slit", "+ automatic divergence slit",
            "Declares an automatic divergence slit, so every calculated peak is "
            "multiplied by sin θ. These standards were measured with a fixed slit, "
            "so the shift of Biso is the size of the error of the opposite "
            "mistake: an automatic-slit scan fitted as a fixed-slit one moves "
            "Biso as far the other way.",
            _with_automatic_slit, geometries=("bragg_brentano",)),
    Variant("overspill", "+ beam overspill (1° slit, 20 mm)",
            "Declares a 1° divergence slit and a 20 mm specimen, so each peak "
            "below the angle where the beam outgrows the specimen is "
            "calculated weaker. No standard here states its specimen's length, "
            "so read this as the size of the correction: a better fit is no "
            "evidence that the specimen was 20 mm long.",
            _with_overspill, geometries=("bragg_brentano",)),
)

VARIANT_BY_KEY = {v.key: v for v in VARIANTS}


# ----------------------------------------------------------------------
# running
# ----------------------------------------------------------------------
#: The per-channel arrays a record carries, which leave it only through
#: :meth:`RunRecord.curves`.
CURVES = ("two_theta", "y_obs", "y_calc", "y_background", "delta",
          "cumulative_chi2")


@dataclass
class RunRecord:
    """One (standard, variant) refinement, reduced to what the UI needs.

    The six :data:`CURVES` are float64 arrays over the fitted channels, every
    one of them up to ``CURVES_CEILING`` (WP-1461, D4). A page polls
    :meth:`summary`, which leaves them out, and fetches :meth:`curves` once
    per variant.

    **Every variant of a standard has the same channels**, because a variant
    changes the model and never the data or its limits
    (``test_no_variant_moves_the_channels_a_standard_fits``). That is what lets
    the page draw every variant over one x and take a Δχ² by subtraction.
    """

    standard: str
    variant: str
    status: str
    seconds: float
    rwp: float
    rp: float
    gof: float
    chi2: float
    n_free: int
    n_points: int
    durbin_watson: float | None
    esd_inflation: float | None
    two_theta: np.ndarray
    y_obs: np.ndarray
    y_calc: np.ndarray
    y_background: np.ndarray
    #: weighted residual δ = (y_obs − y_calc)/σ
    delta: np.ndarray
    #: cumulative Σδ², summed over every fitted channel before any decimation:
    #: the reference-independent half of the Δχ² panel, so the client can
    #: re-reference to any variant without a server round trip
    #: (:func:`rietx.report.cumulative_chi2`, decimated)
    cumulative_chi2: np.ndarray
    ticks: dict[str, list[float]] = field(default_factory=dict)
    #: which reflection each tick is, index for index (WP-1438); a phase whose
    #: result carried no indices is absent rather than empty
    tick_hkl: dict[str, list[list[int]]] = field(default_factory=dict)
    diagnostics: list[dict] = field(default_factory=list)
    parameters: list[dict] = field(default_factory=list)
    error: str | None = None

    @classmethod
    def failed(cls, standard: str, variant: str, *, status: str, error: str,
               seconds: float) -> RunRecord:
        """A record with no fit behind it: no statistics and no curves."""
        nan, empty = float("nan"), np.zeros(0)
        return cls(standard=standard, variant=variant, status=status,
                   seconds=seconds, rwp=nan, rp=nan, gof=nan, chi2=nan,
                   n_free=0, n_points=0, durbin_watson=None, esd_inflation=None,
                   **{name: empty for name in CURVES}, error=error)

    def summary(self) -> dict:
        """Every field but the curves and their ticks, ready for ``json.dumps``.

        A value that is not a finite number is ``None``. A failed fit's
        statistics are NaN, which ``json.dumps`` writes as a bare ``NaN`` that
        no browser's ``JSON.parse`` reads, so one failed variant would stop the
        page's every poll.
        """
        return _finite({f.name: getattr(self, f.name) for f in fields(self)
                        if f.name not in (*CURVES, "ticks", "tick_hkl")})

    def curves(self) -> Packed:
        """The arrays and the tick rows drawn over them, packed (D4)."""
        return Packed({"ticks": self.ticks, "tick_hkl": self.tick_hkl},
                      {name: getattr(self, name) for name in CURVES})


def _finite(value):
    """``value`` with every float that is not finite made ``None``, all the way down."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {k: _finite(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_finite(v) for v in value]
    return value


#: parameters worth showing next to Rwp.  Deliberately includes the displacement
#: parameters: several variants here are *designed* to move Biso without moving
#: Rwp, and a table that showed only agreement indices would report them as
#: doing nothing.
_REPORT_PATHS = (
    ".cell.a", ".cell.b", ".cell.c", ".biso", ".scale",
    "instrument.zero_shift", "instrument.geometry.sample_displacement",
    "instrument.geometry.capillary_offset",
    "instrument.geometry.surface_roughness", ".extinction",
    ".preferred_orientation.r", ".texture.", "instrument.peak_equations.",
)


def _reported_parameters(result) -> list[dict]:
    out = []
    for p in result.parameters:
        if not p.vary:
            continue
        if not any(k in p.path for k in _REPORT_PATHS):
            continue
        out.append({"path": p.path, "value": p.value, "stderr": p.stderr})
    return out


def run(standard_key: str, variant_key: str, *,
        data_dir: Path | None = None,
        max_points: int = CURVES_CEILING) -> RunRecord:
    """Refine one standard under one variant and reduce it for the UI.

    Never raises on a refinement failure: a variant that blows up is a *result*
    (it means the correction is not usable on this specimen), so the record
    comes back with ``error`` set and the UI shows it beside the ones that
    worked.  Programming errors in the registry itself still propagate.

    Past ``max_points`` channels the curves are decimated on the observed
    points alone. Those are the same for every variant of a standard, so every
    variant keeps the same channels and the page's Δχ² stays a subtraction.
    """
    from ..refine import Refinement
    from ..report.localisation import cumulative_chi2, weighted_residual

    data_dir = Path(data_dir) if data_dir is not None else default_data_dir()
    standard = STANDARD_BY_KEY[standard_key]
    variant = VARIANT_BY_KEY[variant_key]
    if not standard.available(data_dir):
        missing = [f for f in standard.files if not (data_dir / f).exists()]
        raise FileNotFoundError(
            f"standard {standard_key!r} needs {missing} under {data_dir}")

    started = time.perf_counter()
    inputs = standard.build(data_dir)
    variant.apply(inputs)

    ref = Refinement(inputs.structure, inputs.instrument, history=False)
    try:
        result = ref.fit(inputs.data, plan=inputs.plan,
                         two_theta_limits=inputs.two_theta_limits)
    except Exception as exc:  # a failed variant is a finding, not a crash
        return RunRecord.failed(standard_key, variant_key, status="failed",
                                error=f"{type(exc).__name__}: {exc}",
                                seconds=time.perf_counter() - started)

    tt = require_two_theta_grid(result, "the comparison page")
    y_obs = np.asarray(result.y_obs, dtype=float)
    y_calc = np.asarray(result.y_calc, dtype=float)
    y_bkg = np.asarray(result.y_background, dtype=float)
    # the package's authority for both, so the page's Δχ² (a subtraction of
    # two records' cumulatives) is report.cumulative_delta_chi2 (WP-1339).
    # σ is result.sig(): it puts √max(y, 1) at a σ ≤ 0 (WP-1952) where
    # this line used to floor at 1.0, so a record differs from its
    # predecessors only on a pattern with a non-positive σ.
    delta = weighted_residual(result)
    cumulative = cumulative_chi2(result)

    idx = decimation_index(tt, [y_obs], max_points)
    stats = result.statistics
    return RunRecord(
        standard=standard_key, variant=variant_key, status=result.status,
        seconds=time.perf_counter() - started,
        rwp=stats.rwp, rp=stats.rp, gof=stats.gof, chi2=stats.chi2,
        n_free=stats.n_free_parameters, n_points=stats.n_points,
        durbin_watson=stats.durbin_watson, esd_inflation=stats.esd_inflation,
        two_theta=tt[idx], y_obs=y_obs[idx], y_calc=y_calc[idx],
        y_background=y_bkg[idx], delta=delta[idx],
        cumulative_chi2=cumulative[idx],
        ticks={k: v for k, v in result.ticks.items()},
        tick_hkl={k: v for k, v in result.tick_hkl.items()},
        diagnostics=[{"level": d.level, "code": d.code, "where": list(d.where),
                      "message": d.message, "suggestion": d.suggestion or ""}
                     for d in result.diagnostics],
        parameters=_reported_parameters(result),
    )


def decimation_index(tt: np.ndarray, curves: list[np.ndarray],
                     max_points: int) -> np.ndarray:
    """Indices keeping each bucket's min AND max of every curve.

    Never plain striding: at 4000 points from a 40 000-point pattern, striding
    drops peak tops and the "which fit is better" comparison would be decided
    by which variant happened to be sampled at a maximum.  The cumulative-χ²
    curve is monotone, so sampling it on the same index set is exact at those
    points and loses only the within-bucket path.

    Public because a second consumer arrived: the GUI's window routes
    (WP-1008) sent a 2θ window to a browser under the same budget, as its
    curves routes do past ``CURVES_CEILING`` (WP-1461), and a
    second implementation would be a second answer to "which points survive" —
    the one question a plot must not disagree with the comparison UI about.

    **The index set is the contract, not the way it is found** (WP-1413).  Three
    consumers read it and a plot that disagreed with the comparison UI about
    which points it drew would be a picture of a different fit, so the segmented
    scan below is held to returning what the ``argmin``/``argmax`` loop it
    replaced returned, element for element, by
    ``test_decimation_is_the_loop_it_replaced``.  The loop cost 6.5-6.8 ms a
    snapshot on every pattern size, because its work is ``2000`` buckets of
    python rather than anything the data does.
    """
    n = len(tt)
    if n <= max_points:
        return np.arange(n)
    n_buckets = max(max_points // 2, 1)
    edges = np.linspace(0, n, n_buckets + 1, dtype=int)
    # Distinct edges are the non-empty buckets: ``reduceat`` reduces
    # ``starts[i]:starts[i+1]`` and the last one to the end, which is the
    # ``b > a`` guard the loop spelled out.
    starts = np.unique(edges[:-1])
    widths = np.diff(np.append(starts, n))
    positions = np.arange(n)
    keep = [np.array([0, n - 1])]
    for y in curves:
        y = np.asarray(y)
        if np.isnan(y).any():
            # ``argmin`` returns the first NaN; ``minimum.reduceat`` propagates
            # it and the equality below then matches nothing.  Rare enough to
            # pay the loop for rather than to reproduce.
            keep.append(_extrema_by_loop(y, starts, n))
            continue
        for reduction in (np.minimum, np.maximum):
            best = np.repeat(reduction.reduceat(y, starts), widths)
            # first index attaining it, which is what argmin/argmax return: a
            # tie keeps the earliest, so the sentinel is n and the reduce is min
            keep.append(np.minimum.reduceat(
                np.where(y == best, positions, n), starts))
    return np.unique(np.concatenate(keep))


def _extrema_by_loop(y: np.ndarray, starts: np.ndarray, n: int) -> np.ndarray:
    """Each bucket's ``argmin`` and ``argmax``, one bucket at a time.

    The NaN path of :func:`decimation_index`, kept because it is also the
    statement of what that function's vectorised body has to reproduce.
    """
    stops = np.append(starts[1:], n)
    out = []
    for a, b in zip(starts, stops):
        out.append(int(a) + int(np.argmin(y[a:b])))
        out.append(int(a) + int(np.argmax(y[a:b])))
    return np.array(out, dtype=np.int64)


def catalog(data_dir: Path | None = None) -> dict:
    """The UI's menu: standards (with availability) and applicable variants."""
    data_dir = Path(data_dir) if data_dir is not None else default_data_dir()
    return {
        "data_dir": str(data_dir),
        "standards": [
            {"key": s.key, "title": s.title, "description": s.description,
             "geometry": s.geometry, "available": s.available(data_dir),
             "variants": [v.key for v in VARIANTS if v.applies_to(s)]}
            for s in STANDARDS
        ],
        "variants": [
            {"key": v.key, "title": v.title, "description": v.description,
             "geometries": list(v.geometries)}
            for v in VARIANTS
        ],
    }
