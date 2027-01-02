"""What each project reader does with everything the file states (WP-1911).

``test_export_loss.py`` asks this of the writers.  Two checks here, and each
fails where a term could be read or skipped in silence:

* **The records.**  Every record or key in the repository's own files has a row
  in the reader's stance table, and one no row matches is named at read.
* **The fields.**  Every field a reader parses has a row below: ``carried``
  (the structure or the instrument built moves with it), ``named`` (a
  diagnostic does), ``refused``, or a sentence saying why it is silent.  Each
  row is measured by planting another value, so none can go stale.
"""

from __future__ import annotations

import dataclasses
import pickle
from pathlib import Path

import pytest

import rietx as rx
from rietx.io.projects import gsas, gsas2, jana
from rietx.io.projects.import_loss import (
    CODE_INTENSITY,
    CODE_SETTING,
    polarization_left_out,
    preset_polarization,
)
from tests.test_projects_gsas import _MINIMAL, _card, _exp
from tests.test_reader_mfile import _keyed, m41, m50, write_set

DATA = Path(__file__).parent / "data"

# --- planting ---------------------------------------------------------------


def _first_paths(node, classes, path=()):
    """``{(class, field): path to the first instance}`` over a parsed model."""
    found = {}
    if dataclasses.is_dataclass(node) and type(node).__name__ in classes:
        for f in dataclasses.fields(node):
            found.setdefault((type(node).__name__, f.name), (*path, f.name))
            for k, v in _first_paths(getattr(node, f.name), classes,
                                     (*path, f.name)).items():
                found.setdefault(k, v)
    elif isinstance(node, dict):
        for key, value in node.items():
            for k, v in _first_paths(value, classes, (*path, ("key", key))).items():
                found.setdefault(k, v)
    elif isinstance(node, (list, tuple)):
        for i, value in enumerate(node):
            for k, v in _first_paths(value, classes, (*path, i)).items():
                found.setdefault(k, v)
    return found


def _replaced(node, path, value):
    """``node`` with the value at ``path`` changed, copying as it goes."""
    if not path:
        return value(node) if callable(value) else value
    step, rest = path[0], path[1:]
    if isinstance(step, tuple):
        return {k: _replaced(v, rest, value) if k == step[1] else v
                for k, v in node.items()}
    if isinstance(step, int):
        out = [_replaced(v, rest, value) if i == step else v
               for i, v in enumerate(node)]
        return type(node)(out)
    return dataclasses.replace(node, **{step: _replaced(getattr(node, step), rest, value)})


def _other(value):
    """Another value of the same kind, for a field whose kind says what to write."""
    if isinstance(value, bool):
        return not value
    if isinstance(value, (int, float)):
        return value + 1
    if isinstance(value, str):
        return value + "9"
    raise AssertionError(f"say what to plant in place of {value!r}")


def _outcome(build, model):
    """What a caller has: the built objects, the notes, or the refusal."""
    notes = []
    try:
        built = build(model, notes)
    except ValueError as exc:
        return None, [], str(exc)
    return built, [(n.level, n.code, n.message) for n in notes], None


def _measure(build, model, path, plant):
    before, after = _outcome(build, model), _outcome(build, _replaced(model, path, plant))
    if after[2] is not None:
        return "refused"
    if after[0] != before[0]:
        return "carried"
    return "named" if after[1] != before[1] else "silent"


def _check(fate, measured):
    if fate in ("carried", "named", "refused"):
        assert measured == fate
    else:
        assert measured == "silent" and len(fate) > 20, (fate, measured)


def _classes(module, prefix, *leave):
    """The reader's parsed records, off the module, so a new one is met."""
    return {n for n, c in vars(module).items()
            if n.startswith(prefix) and dataclasses.is_dataclass(c)} - set(leave)


def _dumped(structure):
    return structure.model_dump(mode="json")


_FIGURE = "a figure of the run that wrote the file, not a term of its model"
_LABEL = "the file's own number for the block, which finds it and says nothing else"
_ESD = "an esd of the other program's fit; rietx's own fit gives its own"
_COUNT = "a count the reader does not need, since it reads the rows themselves"
_USUAL = ("nearly every file states one and a structure has no place for it, so a "
          "note would fire on every file; the value stays on the parsed model")
_FLAG = "a refine flag, which stays on the parsed model until a plan reads it (WP-2341)"
_EQUATION = ("fitted to a finished series by rx.fit_trajectory, which takes it from "
             "the parsed model; no pattern depends on it")
_DAMPING = "a damping of the other program's steps; no pattern depends on it"

# --- GSAS .EXP ----------------------------------------------------------------

_EXP_CARDS = (
    *_MINIMAL,
    _card("CRS1  CHMF 1", "  NA            1.00"),
    _card(" EXPR  HTYP1", "  PXC"),
    _card("HST  1 ICONS", "  1.540500  1.544300       0.0         0"
                          "       0.5    0       0.5"),
    _card("HST  1 IRAD ", "    3"),
    _card("HST  1 TRNGE", "  15.00000 129.98000"),
    _card("HST  1BAKGD ", "    1    1    Y    0    Y"),
    _card("HST  1BAKGD1", "   0.418073E+02"),
    _card("HAP1 1PHSFR ", "         1.0000    N    0"),
    _card("HAP1 1EXTPOW", "    0.00000E+00    N    0"),
    _card("HAP1 1PRCF  ", "    2   18   0.01000    0NNNYYNNYNNNNNNNNNNNNNNN"),
    *(_card(f"HAP1 1PRCF {i}", "   0.200000E+01" * 4) for i in range(1, 6)),
    _card("HAP1 1PREFO1", "  1.000000  0.000000  0.000000  1.000000    1.0000"
                          "   NN    0    0"),
)


def _gsas_model(tmp_path):
    """The profile's terms reversed, so the first is an anisotropic one."""
    model = gsas.read_gsas_exp(_exp(tmp_path, "one.EXP", *_EXP_CARDS))
    return _replaced(model, ("hap", ("key", (1, 1)), "profile", "terms"),
                     lambda terms: terms[::-1])


def _gsas_build(model, notes):
    gsas._report(model, notes)
    return _dumped(gsas.to_structure(model, phase=1, diagnostics=notes))


_GSAS_PLANTS = {
    "GsasPhase.kind": 2,
    "GsasPhase.space_group": "P 4 3 2",
    "GsasPhase.formula": (("NA", 2.0),),
    "GsasPhase.atoms": lambda atoms: atoms * 2,
    "GsasPhase.cell": lambda c: dataclasses.replace(c, a=5.0, b=5.0, c=5.0),
    "GsasAtom.species": "K",
    "GsasAtom.uij": (0.01,) * 6,
    "GsasAtom.damping": (1, 1, 1),
    "GsasCell.esd_a": 0.1, "GsasCell.esd_b": 0.1, "GsasCell.esd_c": 0.1,
    "GsasCell.esd_alpha": 0.1, "GsasCell.esd_beta": 0.1, "GsasCell.esd_gamma": 0.1,
    "GsasCell.volume": 70.0, "GsasCell.volume_esd": 0.1,
    "GsasHistogram.data_file": "a.xra", "GsasHistogram.instrument_file": "a.prm",
    "GsasHistogram.bank": 2, "GsasHistogram.wavelengths": (0.7,),
    "GsasHistogram.excluded_regions": ((20.0, 21.0),),
    "GsasHistogram.two_theta_range": (20.0, 90.0),
    "GsasHistogram.n_channels_total": 9, "GsasHistogram.n_channels_used": 9,
    "GsasHistogram.scale": 5.0, "GsasHistogram.default_profiles": (),
    "GsasHistogram.background": None,
    "GsasHistogram.rwp": 0.1, "GsasHistogram.rp": 0.1,
    "GsasBackground.coefficients": (1.0,),
    "GsasProfile.terms": (),
    "GsasProfileTerm.degrees": 9.0,
    "GsasHap.preferred_orientation": ((0.7, (0.0, 0.0, 1.0), False, 0),),
    "GsasHap.profile": None,
    "GsasModel.phases": (), "GsasModel.histograms": (), "GsasModel.hap": {},
    "GsasModel.rwp": 0.1, "GsasModel.rp": 0.1, "GsasModel.reduced_chi2": 2.0,
    "GsasModel.n_variables": 3, "GsasModel.n_observations": 3,
    "GsasModel.unsupported": ("something",),
}

_GSAS_FATES = {
    "GsasModel": {
        "title": "the experiment's title; the phase carries its own name",
        "version": "the version of the program that wrote it",
        "phases": "refused", "histograms": "named", "hap": "named",
        **dict.fromkeys(("rwp", "rp", "reduced_chi2", "n_variables",
                         "n_observations"), _FIGURE),
        "path": "named", "unsupported": "named",
    },
    "GsasPhase": {
        "number": "refused", "name": "carried", "space_group": "carried",
        "cell": "carried", "atoms": "carried", "kind": "refused",
        "formula": "the cell contents, which the sites and their occupancies state",
    },
    "GsasCell": {
        # a cubic symbol ties the lengths, so moving one alone contradicts it
        **dict.fromkeys(("a", "b", "c"), "refused"),
        **dict.fromkeys(("alpha", "beta", "gamma"), "carried"),
        "refined": _FLAG, "damping": _DAMPING,
        **dict.fromkeys(("esd_a", "esd_b", "esd_c", "esd_alpha", "esd_beta",
                         "esd_gamma"), _ESD),
        **dict.fromkeys(("volume", "volume_esd"), "the volume of the cell already read"),
    },
    "GsasAtom": {
        **dict.fromkeys(("label", "species", "x", "y", "z", "occupancy", "uiso"),
                        "carried"),
        "multiplicity": "rietx takes it from the space group and the position",
        "uij": "refused",
        **dict.fromkeys(("refine_occupancy", "refine_u"), _FLAG),
        "refine_xyz": "named",  # where symmetry fixes the coordinate it frees
        "damping": _DAMPING,
    },
    "GsasHistogram": {
        **dict.fromkeys(("data_file", "instrument_file", "zero", "ka2_ratio",
                         "anode", "two_theta_range", "scale"), _USUAL),
        # K where a preset at this wavelength sets another, and IPOLA's code
        **dict.fromkeys(("wavelengths", "polarization", "polarization_type"), "named"),
        **dict.fromkeys(("refine_zero", "refine_scale"), _FLAG),
        "excluded_regions": "named", "background": "named",
        "number": "named",
        "kind": "the reader names a type it cannot read at read, from the record",
        "bank": "which bank of the data file, which read_pattern asks for itself",
        "n_channels_total": _COUNT, "n_channels_used": _COUNT,
        "default_profiles": "the instrument file's start values, which "
                            "read_gsas_prm reads; the refined set is named",
        "rwp": _FIGURE, "rp": _FIGURE,
    },
    "GsasBackground": {
        "function": "named", "n_coefficients": "named", "refined": _FLAG,
        "coefficients": "the note names the function and the number of terms, "
                        "and says where the coefficients are",
        "damping": _DAMPING,
    },
    "GsasProfile": {
        "function": _USUAL, "terms": "named", "n_coefficients": _COUNT,
        "cutoff": "how far the other program computes a peak; rietx has its own "
                  "window tolerance",
        "damping": _DAMPING,
    },
    "GsasProfileTerm": {
        # named where the term is an anisotropic broadening; the rest are usual
        "name": "named", "value": "named", "refined": _FLAG, "index": _LABEL,
        "degrees": "the same number in degrees, which the note gives in the "
                   "file's own unit",
    },
    "GsasHap": {
        **dict.fromkeys(("profile", "preferred_orientation", "extinction"), "named"),
        "phase_fraction": _USUAL,
        **dict.fromkeys(("refine_phase_fraction", "refine_extinction"), _FLAG),
        "phase": _LABEL, "histogram": _LABEL,
    },
}

# --- GSAS-II .gpx -------------------------------------------------------------

_V = gsas2.Gsas2Value


def _gsas2_model(tmp_path):
    """The repository's PbSO4 project with its X-ray histogram alone, a texture
    that converts, one constraint, a surface roughness and two anisotropic broadenings."""
    parsed = gsas2.read_gsas2_gpx(DATA / "gsas2_pbso4.gpx")
    [hist] = [h for h in parsed.histograms if "Bragg" in h.geometry]
    [(key, hap)] = [(k, v) for k, v in parsed.hap.items() if k[1] == hist.name]
    hist = dataclasses.replace(hist, sample={
        "SurfRoughA": _V(0.4, False), "SurfRoughB": _V(0.2, False),
        **{k: v for k, v in hist.sample.items() if not k.startswith("SurfRough")}})
    row = gsas2.Gsas2Broadening(kind="uniaxial", values=(_V(0.5, False),) * 3,
                                axis=(0, 0, 1), terms=(_V(9.0, False),) * 6)
    return dataclasses.replace(
        parsed, histograms=(hist,), hap={key: dataclasses.replace(
            hap, size=row, mustrain=dataclasses.replace(
                row, kind="generalized", values=(_V(0.5, False),) * 2 + (_V(1.0, False),)),
            texture=gsas2.Gsas2Texture(order=2, coefficients={"C(2,0)": 0.3}))},
        constraints=(gsas2.Gsas2Constraint("e", "Global", ((1.0, "0::A0"),)),),
        sequential_equations=(gsas2.Gsas2SequentialEquation(
            "Sequential results", "m*T", "m*T", dependent="0::a",
            dependent_text="a", dependent_expression="a", refused="a word"),))


def _gsas2_build(model, notes):
    gsas2._report(model, notes, {})
    # a pair's Pref.Ori. entry is one kind, so a planted ratio replaces the texture
    model = dataclasses.replace(model, hap={
        k: h if h.preferred_orientation[1] == 1.0 else dataclasses.replace(h, texture=None)
        for k, h in model.hap.items()})
    return _dumped(gsas2.to_structure(model, diagnostics=notes))


_GSAS2_PLANTS = {
    "Gsas2Phase.space_group": "P 21 21 21",
    "Gsas2Phase.kind": "magnetic",
    "Gsas2Phase.space_group_from_operators": "P 21 21 21",
    "Gsas2Phase.cell": (8.5, 5.4, 7.0, 90.0, 90.0, 90.0),
    "Gsas2Phase.atoms": lambda atoms: atoms[:1],
    "Gsas2Phase.magnetic_partner": "PWDR other",
    "Gsas2Phase.isotope": {"O": "18"},
    "Gsas2Phase.number": 4, "Gsas2Phase.volume": 5.0,
    "Gsas2Phase.harmonic_texture_order": 4,
    "Gsas2Atom.species": "K", "Gsas2Atom.refine_flags": "XUF", "Gsas2Atom.adp": "A",
    "Gsas2Atom.uij": (0.01,) * 6,
    "Gsas2Histogram.kind": "PNC", "Gsas2Histogram.terms": lambda t: t[1:],
    "Gsas2Histogram.limits": (20.0, 90.0), "Gsas2Histogram.measured_limits": (1.0, 9.0),
    "Gsas2Histogram.excluded_regions": ((20.0, 21.0),),
    "Gsas2Histogram.background": None, "Gsas2Histogram.geometry": "Bragg-Brentano2",
    "Gsas2Histogram.sample": lambda s: {**s, "SurfRoughB": _V(0.9, False)},
    "Gsas2Histogram.name": lambda name: name,
    "Gsas2Histogram.n_points": 5,
    "Gsas2Term.degrees": 9.0,
    "Gsas2Background.coefficients": (1.0,),
    "Gsas2Hap.preferred_orientation": ("MD", 0.7, False, (0, 0, 1)),
    "Gsas2Hap.extinction": _V(0.1, False), "Gsas2Hap.scale": _V(0.5, False),
    "Gsas2Hap.size": None, "Gsas2Hap.mustrain": None,
    "Gsas2Hap.hstrain": (_V(1e-5, False),), "Gsas2Hap.texture": None,
    "Gsas2Broadening.kind": "isotropic",
    "Gsas2Broadening.values": (_V(0.9, False),) * 3,
    "Gsas2Broadening.axis": (1, 1, 1), "Gsas2Broadening.terms": (_V(0.9, False),) * 6,
    "Gsas2Texture.order": 4, "Gsas2Texture.coefficients": {"C(2,0)": 0.5},
    "Gsas2Constraint.kind": "h", "Gsas2Constraint.terms": (),
    "Gsas2Constraint.value": 1.0, "Gsas2Constraint.vary": True,
    "Gsas2Model.phases": (), "Gsas2Model.histograms": (), "Gsas2Model.hap": {},
    "Gsas2Model.constraints": (), "Gsas2Model.vary_list": ("0::A0",),
    "Gsas2Model.esds": (0.1,), "Gsas2Model.converged": False,
    "Gsas2Model.unsupported": ("something",),
    "Gsas2Model.sequential_equations": (),
    **{f"Gsas2SequentialEquation.{name}": {"m": "x"}
       for name in ("variables", "names", "bindings", "dependent_bindings")},
    "Gsas2SequentialEquation.shared": ("m",),
    "Gsas2SequentialEquation.rewrites": ("cos",),
}

_GSAS2_FATES = {
    "Gsas2Model": {
        "phases": "refused", "histograms": "carried", "hap": "carried",
        "constraints": "named",
        "vary_list": "the other program's names for the flags, which stay on the "
                     "parsed model until a plan reads them (WP-2341)",
        "esds": _ESD,
        **dict.fromkeys(("rwp", "gof", "chi2", "n_observations", "n_variables",
                         "converged"), _FIGURE),
        "version": "the version of the program that wrote it",
        "saved_as": "where the file was saved last, which is not where it is now",
        "path": "named", "unsupported": "named",
        "sequential_equations": _EQUATION,
    },
    "Gsas2SequentialEquation": {
        **dict.fromkeys(("source", "text", "expression", "variables", "names",
                         "bindings", "dependent", "dependent_text",
                         "dependent_expression", "dependent_bindings", "rewrites"),
                        _EQUATION),
        **dict.fromkeys(("shared", "refused"),
                        "the read of the file names it, before a structure is built"),
    },
    "Gsas2Phase": {
        # the pair is keyed on the phase's name, so another name loses its texture
        "name": "carried", "cell": "carried", "atoms": "carried",
        "isotope": "carried", "space_group_from_operators": "carried",
        "space_group": "carried", "kind": "refused", "pawley": "refused",
        "refine_cell": _FLAG, "magnetic_partner": "named",
        "volume": "the volume of the cell already read",
        "number": _LABEL,
        # above 0 GSAS-II reads no pair's Pref.Ori. entry, so none is built
        "harmonic_texture_order": "carried",
    },
    "Gsas2Atom": {
        **dict.fromkeys(("label", "species", "x", "y", "z", "occupancy", "uiso"),
                        "carried"),
        "refine_flags": _FLAG, "adp": "refused",
        "uij": "an isotropic site writes it unused; an anisotropic one is refused",
        "site_symmetry": "rietx takes it from the space group and the position",
        "multiplicity": "rietx takes it from the space group and the position",
    },
    "Gsas2Histogram": {
        # the type and the terms where they state another K than a preset's
        **dict.fromkeys(("excluded_regions", "background", "sample", "kind",
                         "terms"), "named"),
        **dict.fromkeys(("limits", "geometry", "gonio_radius"), _USUAL),
        "name": "the key the pair is found by, and the name in every note",
        "number": _LABEL,
        "measured_limits": "the range the data were loaded with; the fitted one is read",
        "temperature": "a condition of the measurement; no intensity reads it",
        "n_points": _COUNT,
    },
    "Gsas2Term": {
        "name": "named", "value": "named", "refined": _FLAG,
        "initial": "the start value of a coefficient whose last value is read too",
        "degrees": "the same number in degrees",
    },
    "Gsas2Background": {
        **dict.fromkeys(("function", "coefficients", "n_debye", "n_peaks"), "named"),
        "refined": _FLAG,
    },
    "Gsas2Hap": {
        **dict.fromkeys(("size", "hstrain"), "named"),
        "scale": _USUAL,
        # carried from the histograms the phase was fitted in, where they agree
        **dict.fromkeys(("texture", "preferred_orientation", "extinction", "mustrain",
                         "lebail", "used"), "carried"),
        "phase": _LABEL, "histogram": _LABEL,
    },
    "Gsas2Broadening": {
        # an isotropic row is what nearly every file states, and is silent
        "kind": "named", "values": "named", "axis": "named",
        "terms": "a uniaxial row writes them unused; a generalized one's are named",
    },
    "Gsas2Texture": {
        "order": "carried", "coefficients": "carried", "refined": _FLAG,
    },
    "Gsas2Constraint": {
        "kind": "named",
        **dict.fromkeys(("group", "terms", "value", "vary"),
                        "the note counts the constraints and says where they are"),
    },
    "Gsas2Value": {"value": "named", "refined": _FLAG},
}

# --- Jana .m50/.m40/.m41 --------------------------------------------------------

def _jana_model(tmp_path):
    return jana.read_jana(write_set(tmp_path, m50=m50(
        extra_phase="fneutron 5.8", refine="autkeys 0\ncycles 10")))


def _jana_build(model, notes):
    jana._report(model, notes)
    return _dumped(jana.to_structure(model, phase=0, diagnostics=notes))


_NO_MASS = "rietx has its own atomic masses and radii, and no intensity reads them"
_NEW = jana.Keyed([0.3], [False])
_JANA_PLANTS = {
    "JanaModel.files": {".m50": "a", ".m40": "b", ".m41": "c"},
    "JanaModel.experiment": {"monangle": "13"}, "JanaModel.phases": [],
    "JanaModel.constraints": ["restric O1 1"], "JanaModel.refine_commands": ["fullmatrix"],
    "JanaModel.sections": ["fourier"],
    "JanaModel.scale": jana.Keyed([0.5, 0, 0, 0, 0, 0.5], [False] * 6),
    "JanaModel.extinction": jana.Keyed([0.5], [False]),
    "JanaModel.atoms": lambda atoms: [atoms[0][:2], atoms[1]],
    "JanaModel.m41_header": {},
    "JanaModel.m41_common": lambda s: {**s, "New parameters": _NEW},
    "JanaModel.m41_phases": lambda blocks: [
        jana.JanaM41Phase(b.name, {**b.sections, "New parameters": _NEW})
        for b in blocks],
    "JanaPhase.cell": (9.0, 9.2, 4.3, 90.0, 90.0, 90.0),
    "JanaPhase.esdcell": (0.1,) * 6, "JanaPhase.space_group": "Pnnn",
    "JanaPhase.name": None, "JanaM41Phase.name": None,
    "JanaPhase.lattice": "I", "JanaPhase.lattvec": [(0.5, 0.5, 0.5)],
    "JanaPhase.centro": False, "JanaPhase.symmetry": lambda ops: ops[:-1],
    "JanaPhase.sgshift": (0.1, 0.0, 0.0),
    "JanaPhase.atom_types": lambda types: types[::-1],
    "JanaPhase.other": {"unitsnumb": "9"},
    "JanaAtomType.symbol": "Sr", "JanaAtomType.values": {"atweight": 9.0},
    "JanaAtom.type_index": 3, "JanaAtom.adp_type": 2, "JanaAtom.ai": 0.25,
    "JanaAtom.xyz": (0.5, 0.0, 0.0), "JanaAtom.adp": (0.5, 0, 0, 0, 0, 0),
    "JanaAtom.keys": (False,) * 10, "JanaAtom.ai_half": 0.5,
    "JanaAtom.adp_half": (0.5,) * 6,
    "JanaM41Phase.sections": lambda s: {**s, "New parameters": _NEW},
    "Keyed.values": [0.5] * 6, "Keyed.keys": [False] * 6,
}
_JANA_FATES = {
    "JanaModel": {
        "path": "named",
        "files": "the three paths, which only a refusal names",
        "title": "the set's title; a phase carries its own name",
        **dict.fromkeys(("wavelength", "scale", "m41_header"), _USUAL),
        "radtype": "what says a monochromator angle is an X-ray beam's, and this "
                   "file states no angle",
        **dict.fromkeys(("experiment", "autkeys", "constraints", "refine_commands",
                         "m40_trailing", "m41_common", "m41_phases"), "named"),
        "phases": "refused",
        "sections": "the names of the other programs' sections, which hold the "
                    "settings of a map or a listing",
        "overall_temperature": "refused", "extinction": "refused",
        "atoms": "carried",
    },
    "JanaPhase": {
        "name": "carried",
        "cell": "the .m41 states the refined cell, and that one is read",
        "esdcell": _ESD,
        **dict.fromkeys(("space_group", "space_group_number", "symmetry",
                         "lattice", "sgshift", "centro", "lattvec"), "refused"),
        "crystal_system": "the number and the operators settle the group",
        "atom_types": "carried",
        "other": "the formula and the formula units, which the sites and their "
                 "occupancies state",
    },
    "JanaAtomType": {"symbol": "carried", "values": _NO_MASS},
    "JanaAtom": {
        **dict.fromkeys(("label", "type_index", "adp_type", "ai", "xyz", "adp"),
                        "carried"),
        "keys": "named",
        "ai_half": "carried",  # how near one an occupancy is read as full
        "adp_half": "half the last printed digit, read only to round a tensor",
    },
    "Keyed": {
        "values": "the first block is the scales, which every set states; a .m41 "
                  "section's values are named by its title",
        "keys": _FLAG,
    },
    "JanaM41Phase": {
        "name": "the key the block is found by, and read_jana refuses another", "sections": "named"},
}

# --- the harness, over every program --------------------------------------------

#: program -> (module, class prefix, fates, plants, model, build)
_PROGRAMS = {
    "gsas": (gsas, "Gsas", ("GsasIcons", "GsasPrcfHeader"), _GSAS_FATES,
             _GSAS_PLANTS, _gsas_model, _gsas_build),
    "gsas2": (gsas2, "Gsas2", ("Gsas2Arrays",), _GSAS2_FATES, _GSAS2_PLANTS,
              _gsas2_model, _gsas2_build),
    "jana": (jana, ("Jana", "Keyed"), (), _JANA_FATES, _JANA_PLANTS,
             _jana_model, _jana_build),
}


@pytest.mark.parametrize("program", sorted(_PROGRAMS))
def test_every_field_a_reader_parses_is_sorted(program):
    """A new record or field fails here until somebody decides where it goes."""
    module, prefix, leave, fates, *_ = _PROGRAMS[program]
    classes = _classes(module, prefix, *leave)
    assert set(fates) == classes
    for name in classes:
        fields = {f.name for f in dataclasses.fields(getattr(module, name))}
        assert set(fates[name]) == fields, name


@pytest.mark.parametrize(("program", "row"), [
    (program, f"{name}.{field}")
    for program, (_, _, _, fates, *_) in sorted(_PROGRAMS.items())
    for name, rows in fates.items() for field in rows])
def test_a_reader_does_with_each_field_what_the_table_says(tmp_path, program, row):
    """Measured on the built objects and the notes, so no row can go stale."""
    _, _, _, fates, plants, model, build = _PROGRAMS[program]
    name, field = row.split(".")
    parsed = model(tmp_path)
    paths = _first_paths(parsed, set(fates))
    assert (name, field) in paths, f"the test's own file holds no {name}"
    assert _outcome(build, parsed)[2] is None
    _check(fates[name][field],
           _measure(build, parsed, paths[name, field], plants.get(row, _other)))


# --- the records of the repository's files -------------------------------------

@pytest.mark.parametrize("path", [
    DATA / "FAP.EXP",
    Path(gsas.__file__).parents[2] / "data" / "examples" / "FAP.EXP"],
    ids=["tests", "examples"])
def test_every_record_of_a_gsas_file_is_sorted(path):
    keys = {key for key, _ in gsas._records(path) if key != gsas.TERMINATOR}
    assert not [k for k in sorted(keys) if gsas.record_stance(k) is None]


@pytest.mark.parametrize("name", ["gsas2_lacamno3_magnetic", "gsas2_mn3o4_setting",
                                  "gsas2_pbso4"])
def test_every_key_of_a_gsas2_project_is_sorted(name):
    """``_unread_keys`` names an unknown key in a note, and none is left here."""
    items = gsas2._read_tree(DATA / f"{name}.gpx")
    assert not any(gsas2._unread_keys(items))
    kinds = {gsas2.item_kind(gsas2._labelled(item)[0]) for item in items}
    assert kinds <= set(gsas2.TREE_ITEM_STANCE)


def _planted_project(where, key, value):
    items = gsas2._read_tree(DATA / "gsas2_pbso4.gpx")
    [phases] = [i for i in items if i[0][0] == "Phases"]
    data = phases[1][1]
    pwdr = next(i for i in items if str(i[0][0]).startswith("PWDR"))
    held = {"phase": data, "General": data["General"],
            "HAP": next(iter(data["Histograms"].values())),
            "histogram data": pwdr[0][1][0],
            "Sample Parameters": dict((str(k), v) for k, v in pwdr[1:])[
                "Sample Parameters"]}[where]
    held[key] = value
    return gsas2._unread_keys(items)


@pytest.mark.parametrize(("where", "key", "value", "kind"), [
    ("phase", "RBModels", {"Residue": [{"RBId": 1}]}, "body"),
    ("General", "Modulated", True, "correction"),
    ("General", "Super", 1, "correction"),
    ("General", "SpnIds", {"Ferrocene": 1}, "setting"),
    ("General", "SH Texture", {"Order": 4, "SH Coeff": [False, {"C(4,1,1)": 0.2}]},
     "correction"),
    ("HAP", "Babinet", {"BabA": [0.4, False], "BabU": [0.0, False]}, "correction"),
    ("HAP", "Flack", [0.3, False], "correction"),
    ("HAP", "Twins", [[[[1]], [0.6, False]], [[[2]], [0.4, False]]], "correction"),
    ("HAP", "Layer Disp", [0.1, False], "setting"),
    ("histogram data", "wtFactor", 2.0, "setting"),
    ("histogram data", "BackFile", ["empty.xye", -1.0], "correction"),
    ("HAP", "Not A Key", 0, "setting"),
    ("Sample Parameters", "Not A Key", 0, "setting"),
])
def test_a_gsas2_key_the_reader_does_not_carry_is_named(where, key, value, kind):
    corrections, settings, bodies = _planted_project(where, key, value)
    assert [len(corrections), len(settings), len(bodies)] == [
        kind == k for k in ("correction", "setting", "body")]
    assert all(repr(key) in text for text, _, _ in corrections + settings)


def test_a_gsas2_broadening_is_named_by_the_row_its_model_uses():
    """GSAS-II writes every row whatever the model, so the unused ones stay out."""
    row = gsas2.Gsas2Broadening(
        kind="uniaxial", values=(_V(0.5, False), _V(0.7, True), _V(1.0, False)),
        axis=(1, 0, 1), terms=(_V(9.0, True),))
    assert gsas2._broadening_phrase(row) == "uniaxial along (1 0 1) 0.5/0.7/1"
    row = dataclasses.replace(row, kind="generalized")
    assert gsas2._broadening_phrase(row) == "generalized 9"


def test_every_reported_key_of_a_gsas2_project_has_a_case():
    """The rows above are the REPORTED ones, so a new row needs a case."""
    reported = {(level, key) for level, rows in gsas2.KEY_STANCES.items()
                for key, row in rows.items() if row[0] is gsas2.Stance.REPORTED}
    mark, = test_a_gsas2_key_the_reader_does_not_carry_is_named.pytestmark
    assert reported == {(w, k) for w, k, *_ in mark.args[1] if k != "Not A Key"}


# --- the polarisation -----------------------------------------------------------

@pytest.mark.parametrize(("k", "wavelength", "said"), [
    (0.5, 1.5406, False), (0.5, 1.5418, False), (0.99, 0.4131, False),
    (0.5004, 1.5406, False),                       # 0.5 to a file's digits
    (0.7, 1.5406, True), (0.99, 1.5406, True), (0.522, 1.5406, True),
    (0.5, 0.4131, True), (1.0, 0.4131, True),
    # no wavelength: silent where one of the two presets sets it
    (0.5, None, False), (0.99, None, False), (0.7, None, True)])
def test_a_polarisation_is_named_only_where_a_preset_sets_another(k, wavelength, said):
    notes = []
    polarization_left_out(notes, "a file", [(k, "its words", wavelength, "")])
    assert [n.code for n in notes] == [CODE_INTENSITY] * said
    if said:
        [note] = notes
        assert note.level == "warning" and note.value == k
        assert note.where == ["instrument.polarization"]
        assert f"instrument.source.polarization.value = {k:.4g}" in note.suggestion


@pytest.mark.parametrize("k", [7.2777, -0.1, float("nan")])
def test_a_polarisation_that_is_no_fraction_gives_no_value_to_type(k):
    """A public GSAS-II project holds a refined ``Polariz.`` of 7.28."""
    notes = []
    polarization_left_out(notes, "a file", [(k, "Polariz. x", 1.54, "histogram 'a'")])
    [note] = notes
    assert note.value is None and "Polariz. x in histogram 'a'" in note.message


def test_the_polarisation_presets_are_what_the_presets_set():
    """The rule quotes the presets, so a preset that moves takes it along."""
    for made in (rx.Instrument.bragg_brentano(), rx.Instrument.debye_scherrer(wavelength=0.4131)):
        lam = made.source.lines[0].wavelength.value
        assert preset_polarization(lam) == (made.source.polarization.value,)


@pytest.mark.parametrize(("change", "words"), [
    ({"polarization": 0.5}, None), ({"polarization": None}, None),
    ({"polarization": 0.7}, "K = 0.7 (POLA 0.7) in histogram 1"),
    ({"polarization": 0.7, "kind": "PNC"}, None),
    ({"polarization_type": 1}, "POLA 0.5 under IPOLA 1 in histogram 1"),
    ({"polarization_type": 1, "kind": "PNC"}, None)])
def test_a_gsas_polarisation_is_named(tmp_path, change, words):
    model = gsas.read_gsas_exp(_exp(tmp_path, "one.EXP", *_EXP_CARDS))
    model = dataclasses.replace(model, histograms=tuple(
        dataclasses.replace(h, **change) for h in model.histograms))
    _check_polarisation(gsas.to_structure, model, words, phase=1)


@pytest.mark.parametrize(("change", "words"), [
    ({"Polariz.": 0.5}, None), ({"Polariz.": 0.7}, "K = 0.7 (Polariz. 0.7)"),
    ({"Polariz.": 0.7, "Azimuth": 90.0}, "Polariz. 0.7 at Azimuth 90"),
    ({"Polariz.": 0.0, "Type": "PNC"}, None)])
def test_a_gsas2_polarisation_is_named(change, words):
    model = gsas2.read_gsas2_gpx(DATA / "gsas2_pbso4.gpx")
    change = {**change}
    kind = change.pop("Type", "PXC")
    terms = {**{t.name: t for h in model.histograms[:1] for t in h.terms}}
    terms = {k: t for k, t in terms.items() if not k.startswith("Lam")}
    for name, value in {**change, "Lam": 1.5406}.items():
        terms[name] = gsas2.Gsas2Term(name, value, value, False)
    model = dataclasses.replace(model, histograms=tuple(
        dataclasses.replace(h, kind=kind, terms=tuple(terms.values()))
        for h in model.histograms))
    _check_polarisation(gsas2.to_structure, model, words)


@pytest.mark.parametrize(("experiment", "radtype", "words"), [
    ({"lpfactor": "1", "monangle": "0"}, 1, None), ({}, 1, None),
    ({"lpfactor": "1", "monangle": "13.3"}, 1, "lpfactor 1 monangle 13.3"),
    ({"lpfactor": "1", "monangle": "13.3"}, 2, None)])
def test_a_jana_monochromator_is_named_in_its_own_words(tmp_path, experiment,
                                                        radtype, words):
    model = dataclasses.replace(_jana_model(tmp_path), experiment=experiment,
                                radtype=radtype)
    _check_polarisation(jana.to_structure, model, words, phase=0)


def _check_polarisation(build, model, words, **kw):
    notes = []
    build(model, diagnostics=notes, **kw)
    said = [n.message for n in notes if n.where == ["instrument.polarization"]]
    assert len(said) == (words is not None)
    assert words is None or words in said[0]


def test_a_jana_section_that_states_an_intensity_is_a_warning(tmp_path):
    """Its own title says which term it is; a title without one is an info."""
    text = m41().replace(
        "# Gaussian parameters - U,V,W,P",
        f"# Preferred orientation parameters\n{_keyed([0.8], '0')}\n"
        f"# New parameters\n{_keyed([0.3], '0')}\n# Gaussian parameters - U,V,W,P", 1)
    notes = []
    jana.to_structure(jana.read_jana(write_set(tmp_path, m41=text)), phase="Alpha",
                      diagnostics=notes)
    [warned] = [n for n in notes if n.code == CODE_INTENSITY]
    assert "Preferred orientation parameters' = 0.8" in warned.message
    [info] = [n for n in notes if n.code == CODE_SETTING]
    assert "New parameters' = 0.3" in info.message


def test_a_gsas2_rigid_body_is_a_constraint_and_not_an_intensity(tmp_path):
    """The atoms are read where their list puts them; what is lost is the tie."""
    items = gsas2._read_tree(DATA / "gsas2_pbso4.gpx")
    [phases] = [i for i in items if i[0][0] == "Phases"]
    phases[1][1]["RBModels"] = {"Residue": [{"RBId": 1}]}
    # that branch alone: the reader refuses to load a re-pickled masked array
    path = tmp_path / "body.gpx"
    path.write_bytes(pickle.dumps(phases, protocol=1))
    notes = []
    model = gsas2.read_gsas2_gpx(path, diagnostics=notes)
    [note] = [n for n in notes if n.code == "GSAS2_GPX_CONSTRAINT_NOT_CARRIED"]
    assert note.level == "warning" and "rigid body" in note.message
    assert any("rigid bodies" in line for line in model.unsupported)


def test_an_ordinary_file_says_nothing_about_its_settings(tmp_path):
    """A note on every file would tell nobody which one to look at."""
    built = [(gsas, gsas.read_gsas_exp(DATA / "FAP.EXP")),
             (jana, jana.read_jana(write_set(tmp_path)))]
    for module, model in built:
        notes = []
        module.to_structure(model, phase=1 if module is gsas else 0, diagnostics=notes)
        assert not [n for n in notes if n.code in (CODE_INTENSITY, CODE_SETTING)]


def test_an_exp_record_nobody_sorted_is_named(tmp_path):
    notes = []
    model = gsas.read_gsas_exp(_exp(tmp_path, "one.EXP", *_EXP_CARDS, _card(
        "HAP1 1  ODF ", "    4    1")), diagnostics=notes)
    [note] = [n for n in notes if n.code == CODE_SETTING]
    assert "HAP1 1 ODF" in note.message and note.level == "info"
    assert any("ODF" in line for line in model.unsupported)


@pytest.mark.parametrize(("card", "words"), [
    (_card("HST  1ABSCOR", "   0.120000E+01   0.000000E+00    N    0"), "absorption"),
    (_card("HAP1 1RADDAM", "    0.20000E+00    N    0      0.00"), "radiation-damage"),
])
def test_an_exp_correction_the_reader_does_not_parse_is_named(tmp_path, card, words):
    """Zero is the off state, as in every file GSAS writes, and says nothing."""
    notes = []
    gsas.read_gsas_exp(_exp(tmp_path, "one.EXP", *_EXP_CARDS, card), diagnostics=notes)
    [note] = [n for n in notes if n.code == CODE_INTENSITY]
    assert words in note.message and note.level == "warning"
    notes = []
    gsas.read_gsas_exp(DATA / "FAP.EXP", diagnostics=notes)
    assert not [n for n in notes if n.code in (CODE_INTENSITY, CODE_SETTING)]


def test_a_gsas_preferred_orientation_is_a_warning_naming_the_file(tmp_path):
    """The build has none, so its intensities are not the file's."""
    model = _gsas_model(tmp_path)
    planted = _replaced(model, ("hap", ("key", (1, 1)), "preferred_orientation"),
                        ((0.7, (0.0, 0.0, 1.0), False, 0),))
    notes = []
    gsas.to_structure(planted, diagnostics=notes)
    [note] = [n for n in notes if n.code == CODE_INTENSITY]
    assert note.level == "warning"
    assert note.where == ["phases.0.preferred_orientation"]
    assert "0.7 along (0 0 1)" in note.message and "histogram 1" in note.message
    notes = []
    gsas.to_structure(model, diagnostics=notes)
    assert not [n for n in notes if n.code == CODE_INTENSITY]


# --- the instrument files: GSAS .prm and GSAS-II .instprm ------------------------

def _prm_records(path):
    from rietx.io.instrument_profile import _ins_records
    return _ins_records(path.read_text(encoding="latin-1"))


_PRMS = sorted(p for p in DATA.rglob("*") if p.suffix.lower() in (".prm", ".inst"))


@pytest.mark.parametrize("path", _PRMS, ids=lambda p: p.name)
def test_every_record_of_a_prm_is_sorted(path):
    from rietx.io.instrument_profile import _unknown_prm_records
    assert not _unknown_prm_records(_prm_records(path))


def test_a_prm_record_nobody_sorted_is_named(tmp_path):
    from rietx.io.instrument_profile import read_gsas_prm
    text = (DATA / "11bm_gsas.prm").read_text(encoding="latin-1")
    line = next(row for row in text.splitlines(keepends=True) if "INAME" in row)
    end = line[len(line.rstrip("\r\n")):]
    card = f"{'INS  1ABSCOR':<12}{'   0.120000E+01':<68}"[:len(line) - len(end)] + end
    path = tmp_path / "one.prm"
    path.write_bytes(text.replace(line, line + card).encode("latin-1"))
    notes, before = [], []
    read_gsas_prm(DATA / "11bm_gsas.prm", diagnostics=before)
    read_gsas_prm(path, diagnostics=notes)
    [note] = [n for n in notes if n.where == ["ABSCOR"]]
    assert "0.120000E+01, not read" in note.message
    assert len(notes) == len(before) + 1


def test_an_instprm_item_nobody_sorted_is_named(tmp_path):
    from rietx.io.instrument_profile import read_gsas2_instprm
    text = (DATA / "gsas2_hb2a.instprm").read_text(encoding="utf-8")
    path = tmp_path / "one.instprm"
    path.write_text(text.rstrip("\n") + "\nNewTerm:0.3\n", encoding="utf-8", newline="\n")
    notes = []
    read_gsas2_instprm(path, diagnostics=notes)
    assert any(n.code == "GSAS2_INSTPRM_FIELD_NOT_READ" and "NewTerm" in n.message
               for n in notes)


# --- a CIF: the structure block's own terms ---------------------------------------

_CIF = """data_one
_cell_length_a 4
_cell_length_b 4
_cell_length_c 4
_cell_angle_alpha 90
_cell_angle_beta 90
_cell_angle_gamma 90
_space_group_name_H-M_alt 'P m -3 m'
{pairs}
loop_
_atom_site_label
_atom_site_type_symbol
_atom_site_fract_x
_atom_site_fract_y
_atom_site_fract_z
_atom_site_attached_hydrogens
N1 N 0 0 0 {n}
"""


def _cif_structure(tmp_path, pairs="", notes=None, n="."):
    from rietx.crystallography.cif import structure_from_cif
    path = tmp_path / "one.cif"
    path.write_text(_CIF.format(pairs=pairs, n=n), encoding="utf-8", newline="\n")
    return structure_from_cif(path, diagnostics=notes)


def _cif_notes(tmp_path, pairs="", n="."):
    notes = []
    _cif_structure(tmp_path, pairs, notes, n)
    return [n for n in notes if n.code in (CODE_INTENSITY, CODE_SETTING)]


def test_hydrogens_a_cif_only_counts_are_a_warning(tmp_path):
    """The dictionary's count is of hydrogens with no coordinates in the file, so
    the structure's intensities lack them."""
    [note] = _cif_notes(tmp_path, n="4")
    assert (note.code, note.level) == (CODE_INTENSITY, "warning")
    assert "N1 (4)" in note.message and note.where == ["phases.0.atoms.N1"]
    for off in ("0", ".", "?"):
        assert not _cif_notes(tmp_path, n=off)


#: The tags Jana writes for a (3+1)D structure (issue #1450, synthetic numbers).
_WAVE = """loop_
_cell_wave_vector_seq_id
_cell_wave_vector_x
_cell_wave_vector_y
_cell_wave_vector_z
"""


def test_a_modulated_cif_is_read_as_its_average_and_says_so(tmp_path):
    """#1450: the wave vector and every amplitude were dropped with no word."""
    plain = _cif_structure(tmp_path)
    notes = []
    built = _cif_structure(tmp_path, "_cell_modulation_dimension 1\n"
                           "_space_group_ssg_name 'P1(\\a\\b\\g)0'\n"
                           + _WAVE + "1 0.25 0 0.31(2)", notes)
    assert built == plain
    [note] = notes
    assert (note.code, note.level, note.where) == (CODE_INTENSITY, "warning", ["phases.0"])
    assert r"superspace group P1(\a\b\g)0 and wave vector (0.25, 0, 0.31(2))" in note.message
    assert "average alone" in note.message


@pytest.mark.parametrize(("stated", "said"), [
    ("_cell_modulation_dimension 2", "_cell_modulation_dimension 2"),
    (_WAVE + "1 0.2 0.2 0\n2 0.2 -0.2 0", "wave vectors (0.2, 0.2, 0), (0.2, -0.2, 0)"),
    (_WAVE.replace("vector_", "vector.") + "1 0.2 0 0", "wave vector (0.2, 0, 0)"),
    ("_superspace_group.name 'P1(a,b,g)0'", "superspace group P1(a,b,g)0"),
    ("loop_\n_space_group_symop_ssg_id\n_space_group_symop_ssg_operation_algebraic\n"
     "1 x1,x2,x3,x4", "superspace-group operators"),
])
def test_each_statement_of_a_modulation_is_enough(tmp_path, stated, said):
    notes = []
    _cif_structure(tmp_path, stated, notes)
    [note] = notes
    assert f"with {said}. " in note.message


@pytest.mark.parametrize("stated", [
    _WAVE + "? ? ? ?",
    "_cell_modulation_dimension 0",
    "_cell_modulation_dimension ?\n_space_group_ssg_name .",
    "loop_\n_atom_site_occ_Fourier_atom_site_label\n_atom_site_occ_Fourier_param_cos\n? ?",
])
def test_a_modulation_tag_with_no_value_states_none(tmp_path, stated):
    """Jana writes an unused modulation loop with a row of ``?``."""
    notes = []
    _cif_structure(tmp_path, stated, notes)
    assert not notes


def _composite(tmp_path, pairs="", codes="1 2", hm=True):
    """Two sites, each with its ``_atom_site_subsystem_code``."""
    one, two = codes.split()
    text = _CIF.format(pairs=pairs, n=".").replace(
        "_atom_site_attached_hydrogens\n", "_atom_site_subsystem_code\n").replace(
        "N1 N 0 0 0 .", f"N1 N 0 0 0 {one}\nO1 O 0.5 0.5 0.5 {two}")
    path = tmp_path / "two.cif"
    path.write_text("".join(line for line in text.splitlines(True)
                            if hm or "H-M" not in line), encoding="utf-8", newline="\n")
    return path


_SUBSYSTEMS = "loop_\n_cell_subsystem_code\n_cell_subsystem_description\n"


@pytest.mark.parametrize(("pairs", "codes", "said"), [
    ("", "1 2", "2 subsystems: 1 (N), 2 (O) (from _atom_site_subsystem_code)"),
    ("_cell_subsystems_number 2", ". .", "2 subsystems (from _cell_subsystems_number 2)"),
    ("_cell_subsystems.number 3", "1 2",
     "3 subsystems: 1 (N), 2 (O) (from _cell_subsystems_number 3, _atom_site_subsystem_code)"),
    (_SUBSYSTEMS + "NbS2 'the layer'\nLaS ?", ". .",
     "2 subsystems: NbS2, LaS (from the _cell_subsystem loop)"),
])
@pytest.mark.parametrize("hm", [True, False])
def test_a_composite_is_refused_naming_its_subsystems(tmp_path, pairs, codes, said, hm):
    """#1450: each subsystem has a cell of its own, so sites built in one cell
    are the wrong number of atoms (COD 7713484: 16 Ge for the formula's 6.568)."""
    from rietx.crystallography.cif import structure_from_cif
    path = _composite(tmp_path, pairs, codes, hm)
    with pytest.raises(ValueError, match="a CIF of its own") as refused:
        structure_from_cif(path)
    assert f"{path} describes a composite crystal of {said}. " in str(refused.value)


@pytest.mark.parametrize(("pairs", "codes"), [
    ("", "1 1"), ("", "1 ."), ("_cell_subsystems_number 1", "1 1"),
    ("_cell_subsystems_number ?", "? ?"),
    (_SUBSYSTEMS + "1 'the only one'", "1 1"), (_SUBSYSTEMS + "? ?", ". ."),
])
def test_a_file_of_one_subsystem_reads(tmp_path, pairs, codes):
    """What a composite's refusal advises, a file of one subsystem, reads."""
    from rietx.crystallography.cif import structure_from_cif
    notes = []
    structure = structure_from_cif(_composite(tmp_path, pairs, codes), diagnostics=notes)
    assert len(structure.phases[0].atoms) == 2 and not notes


def test_a_superspace_group_alone_is_refused_by_its_own_name(tmp_path):
    """The error was "no resolvable space group"; what it advises then reads."""
    from rietx.crystallography.cif import structure_from_cif
    text = _CIF.format(pairs="_space_group_ssg_name 'P1(a,b,g)0'", n=".")
    path = tmp_path / "ssg.cif"
    named = [line for line in text.splitlines() if "H-M" in line]
    assert len(named) == 1
    path.write_text(text.replace(named[0], ""), encoding="utf-8", newline="\n")
    with pytest.raises(ValueError, match=r"superspace group P1\(a,b,g\)0.*_space_group_name_H-M_alt"):
        structure_from_cif(path)
    path.write_text(text.replace(named[0], "_space_group_name_H-M_alt 'P 1'"),
                    encoding="utf-8", newline="\n")
    assert structure_from_cif(path).phases[0].space_group == "P 1"


@pytest.mark.parametrize(("pair", "path"), [
    ("_pd_proc_ls_pref_orient_corr 'March-Dollase [010] 0.829'",
     "phases.0.preferred_orientation"),
    ("_refine_ls_extinction_coef 0.0121(3)", "phases.0.extinction"),
])
def test_a_specimen_term_of_a_cif_is_named(tmp_path, pair, path):
    [note] = _cif_notes(tmp_path, pair)
    assert (note.code, note.level, note.where) == (CODE_SETTING, "info", [path])
    for off in ("none", "?", "."):
        assert not _cif_notes(tmp_path, f"{pair.split()[0]} {off}")
