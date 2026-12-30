"""Instrument-profile files: export a calibrated instrument, import it frozen.

The calibrate → freeze → refine-sample workflow (the reason the profile is
split into instrument ⊕ sample terms — see ``profiles.caglioti``):

1. **Calibrate** — refine a line-profile standard (NIST SRM 660c LaB6) with
   the ``lab_bragg_brentano`` plan; the instrument resolution function
   (U V W X Y), axial ratios, zero and emission-line ratio absorb everything
   the standard cannot broaden.
2. **Freeze** — :func:`save_instrument_profile` writes those values to a JSON
   file, *excluding* what belongs to the measurement rather than the
   instrument: the background model and the specimen displacement /
   transparency (properties of the mounted sample, reset to 0 on load).
3. **Refine the sample** — :func:`load_instrument_profile` returns an
   ``Instrument`` with every stored parameter ``vary=False``; run the
   ``sample_refine`` plan, which frees only the four sample broadening
   terms (lor_size, lor_strain, gauss_size, gauss_strain), displacement,
   cell, scale/background and Biso.

This mirrors the instrument-parameter-file practice of GSAS-II (.instprm)
and FullProf (resolution files), with the whole instrument schema in one
typed JSON document.

:func:`read_gsas_prm` is a second, **foreign** importer living beside the
native JSON one: a GSAS-I ``.prm`` text file (Larson & Von Dreele, *GSAS —
General Structure Analysis System*, LAUR 86-748) is exactly the same kind of
object — a beamline calibration, not a starting guess — so it returns an
``Instrument`` through the same frozen (``vary=False``) contract
:func:`load_instrument_profile` does, rather than a third shape a caller has
to special-case.
"""

from __future__ import annotations

import json
import math
import re
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, ValidationError

from .._about import PROFILE_FORMAT_KEY
from .._nearmiss import near_misses
from ..model.profiles.caglioti import (
    _MIN_GAMMA_G2,
    GAUSSIAN_VARIANCE_TO_FWHM_SQUARED,
    lorentzian_negative_above,
)
from ..schemas.common import SCHEMA_VERSION, STORED_DOCUMENT, Diagnostic, complaint
from ..schemas.instrument import (
    DEBYE_SCHERRER_POLARIZATION,
    TCHZ_BOUNDS,
    BackgroundChebyshev,
    EmissionLine,
    Geometry,
    Instrument,
    NeutronSource,
    Parameter,
    ProfileTCHZ,
    Source,
    box_in_use,
    tail_in_use,
)

# The GSAS record grammar, not the .EXP reader's: an instrument-parameter file
# and an experiment file write the same ICONS and PRCF records, so both readers
# in this package take them from one place (WP-1118).  `projects/gsas.py` is
# where the "read by column" doctrine is written down, which is why the grammar
# lives beside it; the registry it stays out of is about dispatch, not parsing.
from ..schemas.migrate import (
    UNSTAMPED_SCHEMA,
    declared_range_repairs,
    newest_declared_since,
    restore_declared_ranges,
    schema_key,
)
from .projects.gsas import (
    CW_PROFILE_COEFFICIENTS,
    KEY_BYTES,
    GsasIcons,
    GsasPrcfHeader,
    _naming_the_file,
    read_icons,
    read_prcf_header,
    split_records,
)

# GSAS-II's own grammar, on the same footing and for the same reason: the
# ``.instprm`` key vocabulary, its centidegree conversion and its bank layout
# belong beside the ``.gpx`` reader that shares them, and the Instrument this
# module builds from them belongs here beside the ``.prm`` pair (WP-1118).
from .projects.gsas2 import (
    CW_TYPES,
    HISTOGRAM_TYPES,
    INSTPRM_CW_DOUBLET,
    INSTPRM_CW_SINGLE,
    INSTPRM_DIFF_TYPES,
    instprm_factor,
    read_instprm,
    write_instprm,
)

#: Tag a profile file is recognised by.  A format contract, so the token lives
#: in :mod:`.._about` free of the brand (WP-1062).
FORMAT_KEY = PROFILE_FORMAT_KEY
FORMAT_VERSION = "1"


def save_instrument_profile(instrument: Instrument, path: str | Path) -> None:
    """Write the instrument's calibrated state to a JSON profile file.

    Parameters
    ----------
    instrument
        The calibrated instrument. The background, the extra peaks and the values that
        describe one specimen (displacement, transparency, roughness and absorption) are
        left out of the file. The instrument passed in does not change.
    path
        The JSON file to write. An existing file is replaced.

    Notes
    -----
    The background, the specimen displacement/transparency, any surface
    roughness and the **specimen absorption** (µR/µt and the dimensions they
    are computed from) are stripped: they describe one measurement, not the
    goniometer.  Roughness is a property of how *this* specimen was packed and
    pressed, and µt of how thick *this* mount is, so carrying either into the
    next sample's refinement would be worse than useless — it would silently
    pre-bias that sample's ADPs, which is precisely the bias these corrections
    exist to remove (WP-0501, WP-0508).

    ``geometry.divergence_slit`` is kept, with the radius and the polarisation:
    it is optics, not specimen.  So a profile holds for scans measured with the
    slit it names, and one that names an automatic slit biases Biso on a
    fixed-slit scan (WP-2424).

    ``extra_components`` are stripped on the same grounds and it is the clearer
    case of the two: a diffuse hump belongs to this specimen, this can and this
    cryostat, so carrying one into the next sample would put a free peak at an
    angle nothing measured — and a free peak improves any Rwp.

    The whole list goes, including a
    :class:`~rietx.schemas.instrument.PeakComponent` whose declared cause — a
    holder, a mount, a window — really is the goniometer's and really would
    recur on the next specimen (WP-1103).  Stripped anyway, and stated here
    rather than left to be discovered: the field is one list with two members,
    the profile format has no way to carry half of it, and a component restored
    frozen at the wrong 2θ range would be refused at compile
    (``_compile_extra_peaks``) rather than ignored.  Re-declare the holder line
    on the sample's own instrument; it is three lines and it is where the
    centre bounds belong.
    """
    # The profile format is constant-wavelength (the loader refuses a bank), so
    # a bank is refused here rather than written into a file nothing reads.
    from ..schemas.pattern import require_two_theta

    require_two_theta(None, "save_instrument_profile()", instrument=instrument)
    ins = instrument.model_copy(deep=True)
    for per_sample in _per_sample_parameters(ins):
        per_sample.value, per_sample.vary = 0.0, None
    ins.geometry.surface_roughness = None
    ins.geometry.mu_r = ins.geometry.capillary_radius_mm = None
    ins.geometry.mu_t = ins.geometry.thickness_mm = None
    doc = {
        FORMAT_KEY: FORMAT_VERSION,
        # what the reader's declared-range repair is gated on (WP-1321)
        "schema_version": SCHEMA_VERSION,
        "created_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "instrument": ins.model_dump(mode="json",
                                     exclude={"background", "extra_components"}),
    }
    Path(path).write_text(json.dumps(doc, indent=1), encoding="utf-8")


def load_instrument_profile(path: str | Path, *,
                            diagnostics: list[Diagnostic] | None = None) -> Instrument:
    """Read a profile file back as a **frozen** instrument.

    Parameters
    ----------
    path
        A profile file written by :func:`save_instrument_profile`. Any other file raises
        ``ValueError``.
    diagnostics
        A list that collects what the read repaired in a file from an older version.
        ``None`` drops those notes.

    Notes
    -----
    Every stored parameter comes back with ``vary=False`` — the calibration
    is data, not a starting guess, and no plan frees it (WP-2341, ruled
    2026-12-06).  That covers every parameter the file holds: the widths, the
    zero, the axial ratios, the emission lines' weights and wavelengths, the
    capillary offsets, a neutron source's harmonic weights and a peak
    equation's coefficients.  The background is a fresh default (attach the
    model the new measurement needs); displacement and transparency are 0 and
    left to the plan (``vary=None``), which refines them per sample.  Surface
    roughness and specimen absorption are absent from a file
    :func:`save_instrument_profile` wrote (declare them per specimen if the fit
    needs them); a hand-written file that carries them gets them back held.

    ``diagnostics``, when a list is passed, collects what the read repaired:
    a profile saved before a class inherited its declared ranges (issue #204)
    stores a caller's own ``Parameter`` at ``(-inf, inf)``, and it gets its
    field's range back as ``DECLARED_RANGE_RESTORED``, or is left as stored
    where its value lies outside that range, as ``DECLARED_RANGE_NOT_RESTORED``
    (:func:`~rietx.schemas.migrate.restore_declared_ranges`).  A profile with
    no ``schema_version`` predates the stamp and is read as the oldest.
    """
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    if doc.get(FORMAT_KEY) != FORMAT_VERSION:
        raise ValueError(
            f"{path}: not a rietx instrument-profile file "
            f"(missing/unknown {FORMAT_KEY!r} tag)")
    if "instrument" not in doc:
        near = near_misses("instrument", [k for k in doc if k != FORMAT_KEY], n=1)
        raise ValueError(f"{path}: holds no 'instrument' block"
                         + (f"; it has {near[0]!r}" if near else ""))
    try:
        ins = Instrument.model_validate(
            {**doc["instrument"],
             "background": BackgroundChebyshev().model_dump(mode="json")},
            context=STORED_DOCUMENT)
    except ValidationError as exc:
        raise ValueError(f"{path}: {complaint(exc)}") from exc
    written = doc.get("schema_version", UNSTAMPED_SCHEMA)
    if schema_key(written) < newest_declared_since():
        where = f"the profile {Path(path).name}"
        found = {c["path"]: [(where, c)]
                 for c in declared_range_repairs(ins, written, "instrument.")}
        notes = restore_declared_ranges(found, where)
        if diagnostics is not None:
            diagnostics.extend(notes)
    # A profile file holding a bank (written by a version that did not refuse
    # one) is refused by name, because the format is constant-wavelength and
    # the writer refuses one.  The first reason given here, that the freeze
    # below would leave a bank's ``difc`` and ``profile_tof.*`` free, expired
    # when the freeze began walking every field (WP-2365).
    # The file leads the message, as every other refusal here does: a reader
    # raises naming the file (CLAUDE.md § Invariants, WP-1047).
    from ..schemas.pattern import require_two_theta

    require_two_theta(None, f"{path}: load_instrument_profile()", instrument=ins)
    for p in _calibration_parameters(ins):
        p.vary = False
    # a file states the setting it was saved with; the per-sample pair is the
    # next specimen's, so a hand-written or older file's ``True`` is not kept
    for p in _per_sample_parameters(ins):
        p.vary = None
    return ins


def _calibration_parameters(ins: Instrument):
    """The parameters a loaded calibration fixes (WP-2341, Q3 ruled 2026-12-06).

    Every stored parameter but the sample displacement and transparency,
    which refine per sample and arrive left to the plan (``vary=None``), so
    ``sample_refine``'s displacement stage still frees them.
    """
    per_sample = {id(p) for p in _per_sample_parameters(ins)}
    for p in _iter_parameters(ins):
        if id(p) not in per_sample:
            yield p


def _per_sample_parameters(ins: Instrument):
    """The sample displacement and transparency: one specimen's, never the goniometer's."""
    return (ins.geometry.sample_displacement, ins.geometry.sample_transparency)


#: Each stated geometry in the words a message uses.
_GEOMETRY_WORDS = {"debye_scherrer": "a capillary (Debye-Scherrer)",
                   "bragg_brentano": "a flat plate in reflection (Bragg-Brentano)",
                   "flat_plate_transmission": "a flat plate in transmission"}


def _unwritten_geometry(geometry: Geometry) -> list[str]:
    """The geometry fields neither a ``.prm`` nor an ``.instprm`` can state that
    this instrument has away from their default, each in the GUI's words
    (WP-2378).  A field at its default loses nothing, so it is not named
    (WP-2006 Ruling 9).  ``axial_sl``/``axial_hl`` are written by both formats.
    The kind and the radius are an ``.instprm``'s to state; that no ``.prm``
    states them holds for every instrument, so its writer's docstring says it.
    """
    from ..help import INSTRUMENT_FIELD_HELP, _setting_words

    default = Geometry()
    out = []
    for name in type(geometry).model_fields:
        if name in ("kind", "goniometer_radius_mm", "axial_sl", "axial_hl"):
            continue
        a, b = getattr(geometry, name), getattr(default, name)
        if isinstance(a, Parameter) and isinstance(b, Parameter):
            differ = a.value != b.value
        else:
            differ = a != b
        if not differ:
            continue
        if name in INSTRUMENT_FIELD_HELP:
            title = INSTRUMENT_FIELD_HELP[name].title
            out.append(title if title.startswith("µ")
                       else "the " + title[0].lower() + title[1:])
        else:
            out.append("the " + _setting_words([f"instrument.geometry.{name}"],
                                               start=False))
    return out


def _chosen_dispersion(source) -> str | None:
    """What the caller chose for f′ and f″ in place of the table's, in words, or
    ``None`` for a source that has the table's (WP-1911). GSAS and GSAS-II look
    both up themselves, and neither file has an item for them."""
    if source.kind == "neutron_cw":
        return None
    if source.dispersion is None:
        return "that anomalous dispersion is off (f′ = f″ = 0)"
    if source.dispersion.overrides:
        return ("the f′ and f″ given for "
                + ", ".join(sorted(source.dispersion.overrides)))
    return None


def _iter_parameters(ins: Instrument):
    """Every :class:`Parameter` the instrument carries, bar the background's.

    Found by walking the model's fields rather than listed by name, so a field
    added to the schema is frozen with the rest (WP-2365).  The list it
    replaced named eleven fields and missed a peak equation's coefficients,
    the wavelengths, the capillary offsets and a neutron source's harmonic
    weights.  The background is left out because it belongs to the next
    measurement: the loader replaces it with a fresh default.
    """
    for name in type(ins).model_fields:
        if name != "background":
            yield from _parameters_in(getattr(ins, name))


def _parameters_in(node):
    """Every :class:`Parameter` inside a schema value, in field order."""
    if isinstance(node, Parameter):
        yield node
    elif isinstance(node, BaseModel):
        for name in type(node).model_fields:
            yield from _parameters_in(getattr(node, name))
    elif isinstance(node, list | tuple):
        for item in node:
            yield from _parameters_in(item)
    elif isinstance(node, dict):
        for item in node.values():
            yield from _parameters_in(item)


# ---------------------------------------------------------------------------
# GSAS-I .prm (Larson & Von Dreele, LAUR 86-748) — read_gsas_prm
# ---------------------------------------------------------------------------

#: ``HTYPE`` values this reader reads, and the radiation each names.  Both are
#: constant-wavelength, so both state a Caglioti/TCH **angular** resolution
#: law, which is what :class:`~rietx.schemas.instrument.ProfileTCHZ` holds —
#: for ``PNCR`` it is where :meth:`Instrument.constant_wavelength_neutron`
#: puts its own.  Whether a file of either reads is then decided by its
#: ``PRCF`` type, never by its ``HTYPE`` (issue #437, WP-1312): the ``INS
#: bbPRCFn`` record (``PTYP, NCOF, CTOF``; Larson & Von Dreele, LAUR 86-748)
#: is defined by profile function, not by radiation, so type 3 reads under
#: either and the other types are refused under either, each refusal naming
#: the type the file in hand carries.  The first real type-3 ``PNCR`` file,
#: ``tests/data/gsas2_hb2a_cr2wo6.prm`` (HFIR HB-2A), is what pins that down.
_HTYPE_PXCR = "PXCR"
_HTYPE_PNCR = "PNCR"
_HTYPES_READ: dict[str, str] = {
    _HTYPE_PXCR: "constant-wavelength X-ray",
    _HTYPE_PNCR: "constant-wavelength neutron",
}

#: ``HTYPE`` values this reader recognises in order to refuse them **by
#: name** rather than approximate them.  ``PNTR`` is the one the corpus this
#: reader was built against actually contains (2 of 1508 files): powder
#: neutron time-of-flight, whose ``BNKPAR``/per-bank ``PRCF`` records
#: parameterise a flight-time peak shape (moderator pulse, L2, DIFC/DIFA) with
#: no 2θ resolution law inside them at all — the *scope, not evidence*
#: argument ``io/formats/gsas.py`` makes for its non-``CONS`` bintypes.
_HTYPE_REFUSALS: dict[str, str] = {
    "PNTR": (
        "powder neutron time-of-flight data.  Its bank records carry BNKPAR "
        "(flight path, 2θ, DIFC/DIFA/DIFB) and per-bank PRCF coefficients "
        "that parameterise a flight-time peak shape (incident-pulse and "
        "moderator terms), not a 2θ Caglioti/TCH resolution function — there "
        "is nowhere in ProfileTCHZ for those numbers to go, and reading them "
        "as if they were GU/GV/GW would be a plausible wrong instrument "
        "rather than a near miss.  A time-of-flight bank is read by "
        "rietx.read_gsas_tof_iparm, which returns one Instrument per bank "
        "with a neutron_tof source."
    ),
}

#: ``INS n PRCF1 <type> <ncoef> <cutoff>`` — the profile-function type this
#: reader reads.  Only type 3 (pseudo-Voigt with microstrain, GSAS's
#: ``NPROF=3``) is read: it is the **only** type present in every real,
#: non-template ``.prm`` this reader was built against (1499 of 1500 real
#: ``PXCR`` files; the 1500th is a stock GSAS example carrying dummy type
#: 2/3/4 blocks side by side under one bank — see below).  Each ``NPROF``
#: value has its **own**, independently-defined Fortran coefficient layout —
#: type 2's 6 coefficients and type 4's 12 are not a truncation or extension
#: of type 3's 19, so a real corpus example with real numbers is what a type
#: needs before it can be read at all, not a guess by position.  None was
#: found for 1, 2 or 4 (the only examples are the stock file's placeholder
#: GU=2, GV=-2, GW=5 dummy values), so all three are refused by name.
_PRCF_TYPE_3 = 3
_PRCF_TYPE_REFUSALS: dict[int, str] = {
    1: "GSAS profile function 1 (simple Gaussian, no Lorentzian term)",
    2: "GSAS profile function 2",
    4: "GSAS profile function 4",
}

#: The type-3 coefficients this reader maps, **named from the one table that
#: holds them** (``CW_PROFILE_COEFFICIENTS``, ``io/projects/gsas.py``) rather
#: than restated here: ``GU GV GW`` and ``LX LY`` onto ``ProfileTCHZ``, ``S/L``
#: and ``H/L`` onto ``Geometry``, ``GP`` refused unless it is zero.  Two
#: readers unpacking one coefficient order from two lists is how they come to
#: disagree, so this one is a slice of the other's.
_PRCF_MAPPED = CW_PROFILE_COEFFICIENTS[_PRCF_TYPE_3][:8]

def _prcf_labels(function: int) -> frozenset[str]:
    """Label tokens this profile function may print beside its coefficients.

    Some real files print the coefficient's name beside its number on the
    ``PRCF11``/``PRCF12`` continuation records (2 of 1500; e.g.
    ``PRCF11   GU  1.163000     GV -0.126000 ...``).  The count in the header
    counts **numeric** coefficients only, so a label is skipped rather than
    counted — it is prose, not a coefficient.  Confirmed against ``.LST``
    refinement logs for this instrument, which print the same eight names in
    the same order.

    The names are **this function's own**, from the one table that holds them,
    so a token that names a coefficient of some other profile function is not
    skipped here: it is refused, which is what a file the reader has
    misunderstood should do.
    """
    return frozenset(name.upper()
                     for name in CW_PROFILE_COEFFICIENTS.get(function, ()))


#: A ``.prm`` record's 12-byte key, by column: ``INS``, a three-column bank
#: number, then the record's own name from column 6.  The bank columns are
#: blank on the file-wide records (``BANK``, ``HTYPE``) and carry the bank
#: number on the rest.
_INS = "INS"
_BANK_COLUMNS = slice(3, 6)
_NAME_COLUMNS = slice(6, KEY_BYTES)


def _ins_records(text: str) -> list[tuple[str, str]]:
    """Every bank-1 (or bank-less) ``INS`` record, as ``(name, payload)``.

    A ``.prm`` is the same card index a ``.EXP`` is, so the payload starts at
    column 12 and every field in it is read at the offset
    ``projects/gsas.py`` states.  Records of another bank are dropped here;
    the reader refuses a multi-bank file outright a few lines on, and this
    keeps a bank-2 ``ICONS`` from being counted as a second bank-1 one in the
    meantime.
    """
    records = []
    for key, payload in split_records(text):
        if key[:len(_INS)].upper() != _INS:
            continue
        if key[_BANK_COLUMNS].strip() not in ("", "1"):
            continue
        records.append((key[_NAME_COLUMNS].strip().upper(), payload))
    return records


#: The bank records this reader reads or names one by one, and the ones it
#: passes over with the reason (WP-1911).  Any other record is named in
#: ``GSAS_PRM_FIELD_DROPPED``, because nobody has said what it holds.
_PRM_RECORDS_KNOWN = re.compile(r"BANK|HTYPE|ICONS|PRCF ?\d ?\d*|IRAD|I ITYP")
_PRM_RECORDS_SILENT: dict[str, str] = {
    "I HEAD": "the file's title",
    "INAME": "the instrument's name",
    "DTYPE": "the detector's name",
}


def _unknown_prm_records(records: list[tuple[str, str]]) -> dict[str, str]:
    """``{record name: payload}`` of what this reader does not know, less a
    detector azimuth of zero."""
    unknown = {}
    for name, payload in records:
        if _PRM_RECORDS_KNOWN.fullmatch(name) or name in _PRM_RECORDS_SILENT:
            continue
        if name == "DETAZM" and not payload.strip(" 0."):
            continue
        unknown.setdefault(name, " ".join(payload.split()))
    return unknown


def _payloads(records: list[tuple[str, str]], name: str) -> list[str]:
    """Every payload under this record name, in file order."""
    return [payload for got, payload in records if got == name]


@_naming_the_file(ValueError)
def read_gsas_prm(path: str | Path, *, profile_set: int | None = None,
                  diagnostics: list[Diagnostic] | None = None) -> Instrument:
    """Read a GSAS-I ``.prm`` instrument-parameter file as a **frozen** ``Instrument``.

    Parameters
    ----------
    path
        The ``.prm`` file.
    profile_set
        Which of the file's profile coefficient sets to read, by the number the file
        gives it. ``None`` reads set 1, and says so in ``diagnostics`` when the file
        holds more. Only a set for profile function 3 can be read.
    diagnostics
        A list that gains a :class:`Diagnostic` for each record or field that was read
        and not carried onto the instrument. ``None`` collects none.

    Notes
    -----
    Larson & Von Dreele (2004), *GSAS — General Structure Analysis System*,
    LAUR 86-748 (``ATTRIBUTION.md``: manual-as-spec, no code taken).  Reads
    the dominant case this format actually ships — a single ``BANK``,
    ``HTYPE PXCR`` (constant-wavelength X-ray), profile function 3 — and
    its neutron twin, ``HTYPE PNCR`` with profile function 3, which lands on
    :meth:`Instrument.constant_wavelength_neutron` at ``LAM1`` with the same
    coefficient mapping (the ``PRCF`` record is defined by profile function,
    not by radiation; WP-1312, issue #437).  Everything else is refused
    **by name**, following ``read_gsas``'s policy in
    ``io/formats/gsas.py``: a record this reader cannot map onto
    ``ProfileTCHZ`` is a refusal, not an approximation.

    Like :func:`load_instrument_profile`, every returned parameter comes back
    ``vary=False`` — an instrument-parameter file is a beamline calibration,
    not a starting guess (the module docstring's calibrate → freeze →
    refine-sample workflow).

    **The unit conversion** (GSAS's CW convention, centidegrees/-squared, to
    ``ProfileTCHZ``'s degrees/-squared)::

        1 centidegree  = 1e-2 degree        =>  LX, LY          /= 1e2
        1 centidegree² = (1e-2 degree)²     =>  GU, GV, GW      /= 1e4
        Gaussian variance σ² -> FWHM² (Γ² = 8 ln 2 · σ²)
                                              =>  GU, GV, GW      *= 8 ln 2

    ``GU GV GW`` are the coefficients of a Gaussian **variance**, σ² = GU tan²θ
    + GV tanθ + GW (the GSAS manual, "CW profile functions", functions 3 and 4:
    "The Gaussian variance of the peak, σ²"), and ``profile.u/v/w`` those of
    the Gaussian FWHM², so the unit change is followed by the factor 8 ln 2
    (#735; the same factor as the GSAS-II ``.instprm``'s ``U V W``, #705).

    S/L and H/L are already dimensionless ratios and cross unconverted.
    The unit change and the field order are corroborated by a GSAS ``.LST``
    refinement log for this exact instrument, which prints ``GU/GV/GW/S/L/H/L``
    at the same numeric magnitude as the ``.prm``.  The 8 ln 2 is the manual's
    statement that these coefficients are a variance.  Two earlier checks, a
    converted ``W`` landing inside the width an 11-BM LaB6 line shows and
    agreeing to 4 % with a rietx-fitted ``W`` of the same beamline, were read
    as confirming the unit change alone; both are consistent with it and
    neither can tell a factor 2.35 from a specimen contribution, so they are
    not evidence against the variance reading.

    **Every record is read by column**, through the grammar
    ``io/projects/gsas.py`` holds: a ``.prm``'s ``INS`` records and a
    ``.EXP``'s ``HST`` records are the same GSAS records under different
    four-character keys, so both readers here call
    :func:`~rietx.io.projects.gsas.read_icons` and
    :func:`~rietx.io.projects.gsas.read_prcf_header` rather than each parsing
    one (WP-1118).  ``ICONS``'s fields are ``LAM1 LAM2 ZERO [IREF] [IDAMP]
    POLA IPOLA KRATIO``, and the optional ones are why a whitespace split
    cannot do this: a file leaving ``IREF`` and ``IDAMP`` blank splits into
    six tokens that happen to land on the right meanings, and one writing
    ``IDAMP`` splits into seven that do not.

    Its fields are then read or refused individually, never guessed.
    ``LAM1`` and ``POLA`` (0.990 in every real 11-BM file, matching this
    package's own :meth:`Instrument.debye_scherrer` default) are read.  A
    **doublet is read too**: ``LAM2`` becomes a second
    :class:`~rietx.schemas.instrument.EmissionLine` weighted by ``KRATIO``,
    which is the Kα2/Kα1 intensity ratio and so is exactly what
    ``EmissionLine.weight`` holds — a line's intensity relative to the first,
    which the parameter table pins at 1.  A ``LAM2`` with no ``KRATIO`` to
    weight it by is refused, because supplying the conventional 0.5 would be
    this reader's number rather than the file's, and the polarization two
    fields earlier is conventionally 0.5 as well.

    A non-zero ``ZERO`` is refused, because its unit is not established.
    GSAS-II's importer reads the field as centidegrees; GSAS's own reading is
    not measured, and degrees would be 100x more.  Real files hold one (NIST
    BT-1's Cu(311) file states 0.04), so the refusal gives both readings and
    the way through: set the field to 0 and state the offset on
    ``instrument.zero_shift``.  A non-zero ``IPOLA`` (the polarization *type*,
    which says which convention ``POLA`` is stated in) is refused too; every
    real file in the corpus has it at 0.  The refine flags and ``IDAMP`` are
    refinement controls, which a frozen calibration has no use for, and are
    dropped with a diagnostic.
    ``IRAD`` and ``ITYP`` (radiation-table code and angular range) are
    deliberately ignored: the wavelength is read directly from ``ICONS``
    rather than looked up from ``IRAD``'s table, and an angular range belongs
    to the pattern, not the instrument.

    **A bank may offer several profile sets**, each its own ``PRCFn`` block
    (``BT1_Cu311.inst`` from GSAS-II's tutorials states types 1, 2 and 3 as
    sets 1, 2 and 3).  ``profile_set`` names the one to read, as ``scan=``
    names a scan in :func:`~rietx.read_pattern`.  Left ``None``, set 1 is
    read, which is what GSAS-II's own importer reads, and a file offering more
    than one says so; a file with no set 1 is refused, naming the sets it
    does state.  A set that is not type 3 is refused, and the refusal names a
    type-3 set when the file offers one.

    Similarly for ``PRCF``: only the eight coefficients this package has room
    for are read, **named from the one table that names them**
    (``CW_PROFILE_COEFFICIENTS``, keyed by profile function because type 2's
    fourth coefficient is ``LX`` and type 3's is ``GP``), and they land on
    **two** objects — ``GU GV GW`` →
    ``profile.u/v/w`` and ``LX LY`` → ``profile.x/y``, but ``S/L H/L`` →
    ``geometry.axial_sl``/``geometry.axial_hl``.  So state the geometry by
    setting ``geometry.kind`` in place: replacing the geometry wholesale
    discards two coefficients the file *did* state.
    ``GP`` (position 4) and every coefficient past position 8 (``trns``,
    ``shft``, ``sfec`` and further reserved slots) are refused if non-zero
    and dropped only at their identity value (0) — every real file in the
    corpus is 0 there, so this is the same "refuse a value at drift, never a
    value at the model's identity" rule ``io/CLAUDE.md``'s ``recipe.py``
    section already states, applied to a second format's version of it.

    A value the file states that lies outside the range the ``Instrument``
    schema holds — a negative ``GW``, a ``POLA`` on some other convention's
    0-100 scale — is refused **naming the file**, by ``_build_instrument``,
    rather than escaping as pydantic's own report on a field.

    **``diagnostics``** completes that rule's other half: a value dropped at
    the model's identity is dropped *with a diagnostic*, so a caller can learn
    that the file said something the ``Instrument`` does not carry.  Pass a
    list to collect them; the codes are

    * ``GSAS_PRM_FIELD_DROPPED`` — once per record that this reader does not
      know, and once per record that carried a field this
      reader does not map: ``ICONS``, ``PRCF`` (``GP`` and every coefficient
      past position 8, all at 0), and ``IRAD``/``ITYP``, which are ignored by
      design.  The ``ICONS`` row names ``IPOLA``, the refine flags and
      ``IDAMP``, and says what became of ``KRATIO`` — carried as the second
      line's weight where the file states a doublet, read and **not applied**
      where it does not.  A zero ``LAM2`` and a zero ``ZERO`` are dropped at
      their identity without being named, because "LAM2 = 0" *is* "no second
      line" and naming it would add nothing.  Each
      row describes a record **this file carried**: the ``IRAD``/``ITYP`` row
      is absent for a file holding neither, and the "past position 8" clause
      is absent for a ``PRCF`` declaring exactly eight.
    * ``GSAS_PRM_PROFILE_SET_DEFAULTED`` — the bank offers more than one
      profile set and ``profile_set`` named none, so set 1 was read.

    A ``PNCR`` file differs in three places, each because a
    :class:`~rietx.schemas.instrument.NeutronSource` has one wavelength and
    no polarisation: a non-zero ``LAM2`` is refused, and ``POLA`` (which
    such files still write) and ``KRATIO`` are read and not applied, named
    in the ``ICONS`` row of ``GSAS_PRM_FIELD_DROPPED``.

    **The geometry comes back** ``kind="unstated"``: a ``.prm`` states none,
    and ``PXCR`` spans Bragg-Brentano and Debye-Scherrer, whose position and
    absorption corrections differ.  GSAS-II picks one from the wavelength
    count (``GSASIIfiles.py:252-261``, 5.8.4), which reads a Kα1-only flat
    plate and a doublet capillary wrong, so this reader picks none (ruled
    2026-12-22, WP-2006 § Inherited).  A fit on the instrument applies no
    geometry correction and says so (``GEOMETRY_UNSTATED``) until the caller
    sets ``geometry.kind``.
    """
    p = Path(path)
    # latin-1, never utf-8 with errors ignored.  A ``.prm``'s ``I HEAD`` record
    # holds whatever the experimenter typed, and a decode that *drops* an
    # undecodable byte shortens that record — which no longer matters for a
    # record read as prose, but does the moment every other record is read at a
    # column (the same trap the .EXP sniff was moved onto bytes for).
    raw = p.read_bytes()
    records = _ins_records(raw.decode("latin-1"))

    htypes = _payloads(records, "HTYPE")
    banks = _payloads(records, "BANK")
    # HTYPE is the only field on its record, so stripping the whole payload
    # cannot re-assign anything — and it reports what the file states rather
    # than the four columns the layout allows, which is what a refusal by name
    # owes a reader whose file says something longer.
    htype = htypes[0].strip().upper() if htypes else ""
    # BANK's count is ``I5``, so it is read at its column like every other
    # field here.  Testing the *whole* payload for digits reads a record that
    # carries anything after the number as an absent record, and the refusal
    # then says "no BANK/HTYPE record found" about a file that has one.
    bank_field = banks[0][:5].strip() if banks else ""
    if not htype or not bank_field.isdigit():
        raise ValueError(
            f"{p.name}: not a GSAS-I instrument-parameter file — no "
            f"BANK/HTYPE record found (Larson & Von Dreele, LAUR 86-748)")

    _check_htype(htype, p)

    nbank = int(bank_field)
    if nbank != 1:
        raise ValueError(
            f"{p.name}: declares BANK {nbank} — only a single-bank "
            f"instrument file is read.  No real multi-bank PXCR file was "
            f"found in the corpus this reader was built against (the only "
            f"multi-bank files seen are HTYPE PNTR, refused above); reading "
            f"one bank of several would silently pick a bank rather than "
            f"letting the caller choose")

    # The profile type is asked before ICONS' values, because it is what
    # decides whether this file can be read at all: a type-1 PNCR file
    # hears about its type, not about a field of a record that would not
    # have been read either way.
    neutron = htype == _HTYPE_PNCR
    sets = _prcf_sets(records)
    # Set 1 by default, as GSAS-II's importer reads it, never "the lowest
    # stated": a file with no PRCF1 is not one GSAS-II reads either.
    chosen = 1 if profile_set is None else profile_set
    if chosen not in sets and (sets or profile_set is not None):
        asked = (f"profile_set={profile_set!r}" if profile_set is not None
                 else "no profile_set was named, so set 1 is the one read")
        raise ValueError(
            f"{p.name}: {asked}, and bank 1 states "
            f"profile set(s) {', '.join(map(str, sorted(sets))) or 'none'}")
    prof_type, coeffs = _read_prcf(records, p, chosen, sets.get(chosen))
    if prof_type != _PRCF_TYPE_3:
        what = _PRCF_TYPE_REFUSALS.get(prof_type)
        # The file may offer a type-3 set beside the one read (BT1_Cu311.inst
        # states types 1, 2 and 3), and a refusal that names it is one the
        # caller can act on.
        offered = [n for n, h in sorted(sets.items())
                   if h.function == _PRCF_TYPE_3 and n != chosen]
        other = (
            f"  This file also states a type-3 profile as set "
            f"{offered[0]}; read_gsas_prm(..., profile_set={offered[0]}) "
            f"reads it" if offered else "")
        if what is None:
            raise ValueError(
                f"{p.name}: unrecognised GSAS PRCF profile type "
                f"{prof_type!r} — only type 3 (pseudo-Voigt with "
                f"microstrain) is read.  Types "
                f"{', '.join(sorted(_PRCF_TYPE_REFUSALS))} are recognised "
                f"and refused, each for lacking a real fixture to derive "
                f"its coefficient layout from; this is not one of those "
                f"either, so what its coefficients mean is not established "
                f"at all.{other}")
        # Worded about *this file's* type and HTYPE, never about a fixture:
        # the PNCR refusal this replaced told a type-3 file that it carried
        # type 1, because it described the repository's one PNCR file rather
        # than the file in hand (issue #437).
        raise ValueError(
            f"{p.name}: HTYPE {htype} ({_HTYPES_READ[htype]}), and this "
            f"bank's profile is {what} (GSAS PRCF type {prof_type}) — only "
            f"type 3 is read, under PXCR and PNCR alike.  Each GSAS profile "
            f"function has its own, independently-defined coefficient "
            f"layout (type 3's 19 are not a superset of type {prof_type}'s "
            f"{len(coeffs)}), and this reader has no verified layout for "
            f"type {prof_type} to read this file's {len(coeffs)} "
            f"coefficient(s) by.  Reading them by position off type 3 would "
            f"be a guess, not a parser.{other}")

    icons = _read_icons(records, p, neutron=neutron)
    if neutron and icons.lam2:
        raise ValueError(
            f"{p.name}: HTYPE PNCR (constant-wavelength neutron) and ICONS "
            f"states a second wavelength, LAM2 = {icons.lam2!r}.  A neutron "
            f"source here is one monochromated wavelength (NeutronSource), "
            f"with no emission-line doublet to put a second one in, and a "
            f"λ/2 contaminant is a harmonic, which the format does not state "
            f"as a LAM2 — so what this field means in this file is not "
            f"established, and it is refused rather than dropped")

    if len(coeffs) < len(_PRCF_MAPPED):
        raise ValueError(
            f"{p.name}: this bank's PRCF{chosen} header declares a type-3 profile "
            f"with {len(coeffs)} coefficient(s), but positions "
            f"1-{len(_PRCF_MAPPED)} ({' '.join(_PRCF_MAPPED)}) are what this "
            f"reader maps onto ProfileTCHZ and Geometry — a type-3 record "
            f"shorter than that is refused rather than read as a subset, "
            f"because nothing in the file says which of the eight is the "
            f"missing one.  The count in the header is what this reader "
            f"trusts (see _read_prcf), so this is a header declaring fewer "
            f"than the mapping needs, not a truncated file")
    named = dict(zip(_PRCF_MAPPED, coeffs, strict=False))
    gu, gv, gw = named["GU"], named["GV"], named["GW"]
    gp, lx, ly = named["GP"], named["LX"], named["LY"]
    sl, hl = named["S/L"], named["H/L"]
    rest = coeffs[len(_PRCF_MAPPED):]
    if gp != 0.0:
        raise ValueError(
            f"{p.name}: PRCF coefficient 4 (GSAS 'GP') is {gp!r}, not 0 — "
            f"this reader has no mapping for it (every real file in the "
            f"corpus this was built against carries 0 here, so it was never "
            f"identified), and dropping a non-zero value silently is what "
            f"this refusal exists to prevent")
    for i, v in enumerate(rest, start=9):
        if v != 0.0:
            raise ValueError(
                f"{p.name}: PRCF coefficient {i} of {len(coeffs)} "
                f"(GSAS 'trns'/'shft'/'sfec' or a further reserved slot) is "
                f"{v!r}, not 0 — this reader maps only GU/GV/GW/GP/LX/LY/"
                f"S/L/H/L (positions 1-8) onto ProfileTCHZ and Geometry, and "
                f"every real "
                f"file this reader was built against carries 0 past "
                f"position 8, so a non-zero one here is unidentified rather "
                f"than dropped")

    instrument = _build_instrument(icons, (gu, gv, gw, lx, ly, sl, hl), p,
                                   neutron=neutron)

    if diagnostics is not None:
        # The drop half of io/CLAUDE.md's rule: a field at the model's
        # identity is dropped *with a diagnostic*, one per record, naming the
        # values so the caller can see what was in the file.  Emitted only
        # here, past every refusal above — the build on the line above is the
        # last thing that can refuse — so a file about to be refused does
        # not leave a half-list behind on the caller's list.
        # Each row is a statement about *this file*, so a row is only built
        # where the file carried the thing it describes.  A drop diagnostic
        # for a record that is absent is the same shape as a defaulted field
        # answering a question nobody asked (WP-1076): it is `info`, and the
        # corpus makes it true often enough that it would not be noticed.
        blank = "blank"
        ratio = blank if icons.ka2_ratio is None else icons.ka2_ratio
        ratio_note = (
            f"KRATIO = {ratio} is carried as the second emission line's weight."
            if icons.lam2 else
            f"KRATIO = {ratio}, read and not applied (LAM2 states no second "
            f"line).")
        # A neutron file still writes POLA (HB-2A's says 0.990), and the
        # NeutronSource pins the polarisation term at 1, so the value is the
        # file's and is not carried — which is a drop, and says so.
        pola = blank if icons.polarization is None else icons.polarization
        pola_note = (
            f"POLA = {pola}, read and not applied (HTYPE PNCR is a neutron "
            f"source, and NeutronSource pins the polarisation term at 1). "
            if neutron else "")
        dropped = [
            ("ICONS", f"{pola_note}IPOLA (the polarization type) = "
                      f"{blank if icons.polarization_type is None else icons.polarization_type}, "
                      f"the refine flags and IDAMP = "
                      f"{blank if icons.damping is None else icons.damping} "
                      f"were not kept. {ratio_note}"),
        ]
        past_8 = (f" and {len(rest)} coefficient(s) past position "
                  f"{len(_PRCF_MAPPED)} = 0" if rest else "")
        dropped.append(
            ("PRCF", f"GP (position 4) = 0{past_8} were not kept. Positions "
                     f"1-3 and 5-6 map onto ProfileTCHZ and 7-8 "
                     f"(S/L, H/L) onto Geometry."))
        if any(name.endswith(("IRAD", "ITYP")) for name, _ in records):
            dropped.append(
                ("IRAD/ITYP", "read and not kept. The wavelength comes from "
                              "ICONS, and an angular range belongs to the "
                              "pattern."))
        for name, payload in _unknown_prm_records(records).items():
            dropped.append((name, f"{payload or 'blank'}, not read. This "
                                  f"reader does not know the record."))
        for record, what in dropped:
            diagnostics.append(Diagnostic(
                level="info", code="GSAS_PRM_FIELD_DROPPED",
                message=f"{p.name}, {record}: {what}",
                where=[record]))
        if profile_set is None and len(sets) > 1:
            offered = ", ".join(f"set {n} (type {h.function})"
                                for n, h in sorted(sets.items()))
            diagnostics.append(Diagnostic(
                level="warning", code="GSAS_PRM_PROFILE_SET_DEFAULTED",
                message=(f"{p.name}: bank 1 offers {len(sets)} profile sets "
                         f"({offered}) and none was named, so set {chosen} "
                         f"was read."),
                where=[f"PRCF{chosen}"],
                suggestion=("Name the set with read_gsas_prm(..., "
                            "profile_set=N).")))

    return instrument


def _hold_width(param: Parameter, attr: str, degrees: float) -> None:
    """Assign a file's width, widening the default box where it is past it.

    ``ProfileTCHZ``'s box is a seed for a lab pattern and the file is the
    caller's claim, so a finite value past it widens the box
    (:mod:`~rietx.io.recipe`'s ``_widen``, the same rule).  One assignment for
    both GSAS readers since WP-2375: the ``.prm`` reader refused such a value
    while the ``.instprm`` reader took it.  Two things are never widened.  A
    floor that is the width's own domain (W and X, :data:`TCHZ_BOUNDS`), so a
    negative one still fails on assignment and the caller's guard names the
    file.  And a non-finite value, which no bound should be moved to admit.
    """
    if math.isfinite(degrees):
        if degrees < param.min and TCHZ_BOUNDS[attr][0] < 0.0:
            param.min = degrees - abs(degrees) - 1.0
        if degrees > param.max:
            param.max = degrees + abs(degrees) + 1.0
    param.value = degrees


def _build_instrument(icons: GsasIcons,
                      coefficients: tuple[float, ...], p: Path, *,
                      neutron: bool = False) -> Instrument:
    """The ``Instrument`` this bank states, frozen, or a refusal naming the file.

    ``neutron`` (an ``HTYPE PNCR`` file) starts from
    :meth:`Instrument.constant_wavelength_neutron` at ``LAM1`` — a
    :class:`~rietx.schemas.instrument.NeutronSource`, one wavelength, the
    polarisation term pinned at 1, the profile box every preset builds — and
    maps the same eight ``PRCF`` coefficients onto it as a ``PXCR`` file,
    because the type-3 record is the same record under either radiation.

    Every value here is the file's own, and the schema holds each to a range
    (``ProfileTCHZ.w`` is non-negative, ``Source.polarization`` sits in [0, 1],
    a wavelength is at least 1e-3 Å).  ``Base`` validates on assignment, so a
    value outside one of those raises **here** rather than at stage compile.
    Measured 2026-09-15: assigning a negative ``GW`` raises a
    ``ValidationError`` naming ``Parameter``, with no file in it.  How often a
    real GSAS refinement writes one is **not** measured, and the conversion is
    refused on its own terms either way.

    Reading by column is what makes it worth converting.  A whitespace split
    could put any number in any slot, so an out-of-range value was evidence of
    a misaligned read; located by column it is the file's own statement, and
    the refusal is the reader's to make **naming the file** rather than
    pydantic's to make naming a field (``io/CLAUDE.md`` § Refusals).
    """
    gu, gv, gw, lx, ly, sl, hl = coefficients
    try:
        if neutron:
            instrument = Instrument.constant_wavelength_neutron(
                wavelength=icons.lam1)
        else:
            instrument = Instrument.debye_scherrer(
                wavelength=icons.lam1, polarization=icons.polarization)
        if icons.lam2 and not neutron:
            # A second line's weight is relative to the first, which the
            # parameter table pins at 1 (EmissionLine) — so KRATIO, the
            # Kα2/Kα1 intensity ratio, is exactly the number this slot wants.
            # Reading it is what locating the field by column bought: the old
            # reader could not tell KRATIO from the polarization two fields
            # earlier, both conventionally 0.5, and refused every doublet
            # rather than guess (WP-1118).
            instrument.source.lines.append(EmissionLine(
                wavelength=icons.lam2,
                weight=Parameter(value=icons.ka2_ratio, min=0.0)))
        # A .prm states no geometry, so the preset's capillary is not kept
        instrument.geometry = Geometry()
        prof = instrument.profile
        # W's floor is the Γ_G² clamp (ProfileTCHZ): a W in [0, floor) is
        # raised to it, as the schema raises a stored one; a negative W is
        # still refused below
        w = gw * _PRM_GAUSS_TO_DEG2
        for attr, degrees in (
                ("u", gu * _PRM_GAUSS_TO_DEG2), ("v", gv * _PRM_GAUSS_TO_DEG2),
                ("w", _MIN_GAMMA_G2 if 0.0 <= w < _MIN_GAMMA_G2 else w),
                ("x", lx / 1e2), ("y", ly / 1e2)):
            _hold_width(getattr(prof, attr), attr, degrees)
        _refuse_negative_lorentzian(prof.x.value, prof.y.value, p)
        instrument.geometry.axial_sl.value = sl
        instrument.geometry.axial_hl.value = hl
    except ValidationError as exc:
        raise ValueError(
            f"{p.name}: this bank states a value outside the range this "
            f"package's Instrument holds — ICONS LAM1 {icons.lam1}, LAM2 "
            f"{icons.lam2}, POLA {icons.polarization}, KRATIO "
            f"{icons.ka2_ratio}; PRCF converted to U {gu * _PRM_GAUSS_TO_DEG2}, V "
            f"{gv * _PRM_GAUSS_TO_DEG2}, W {gw * _PRM_GAUSS_TO_DEG2}, X {lx / 1e2}, Y {ly / 1e2}, S/L "
            f"{sl}, H/L {hl}.  Read by column every one of those is the "
            f"file's own number rather than a field landing in the wrong "
            f"slot, so the calibration is refused here, naming the file, "
            f"rather than arriving later as a schema error that names none: "
            f"{exc}") from exc
    for param in _calibration_parameters(instrument):
        param.vary = False
    return instrument


def _check_htype(htype: str, p: Path) -> None:
    """Pass ``PXCR`` and ``PNCR``; refuse any other ``HTYPE`` **by name**.

    Passing is not reading: a ``PNCR`` or ``PXCR`` file is read only if its
    ``PRCF`` type is, which ``read_gsas_prm`` asks next.
    """
    if htype in _HTYPES_READ:
        return
    what = _HTYPE_REFUSALS.get(htype)
    if what is not None:
        raise ValueError(f"{p.name}: HTYPE {htype} is {what}")
    raise ValueError(
        f"{p.name}: unrecognised GSAS HTYPE {htype!r} — only "
        f"{' and '.join(f'{h} ({what})' for h, what in _HTYPES_READ.items())}"
        f" are read.  "
        f"{', '.join(sorted(_HTYPE_REFUSALS))} "
        f"{'is' if len(_HTYPE_REFUSALS) == 1 else 'are'} recognised and "
        f"refused by name; this is not one of those either, so what this "
        f"file's HTYPE means is not established at all")


def _read_icons(records: list[tuple[str, str]], p: Path, *,
                neutron: bool = False) -> GsasIcons:
    """Read bank 1's ``ICONS`` record, **by column**, and refuse what it states
    that this reader cannot carry.

    The fields are ``LAM1 LAM2 ZERO [IREF] [IDAMP] POLA IPOLA KRATIO``, read
    through :func:`~rietx.io.projects.gsas.read_icons` — the same call the
    ``.EXP`` reader makes, because it is the same GSAS record.  **Reading it
    by column is the correction this function exists for** (WP-1118): it used
    to split on whitespace and require exactly six tokens, which is right only
    for a file that leaves ``IREF`` and ``IDAMP`` blank.  Every 11-BM file in
    ``tests/data`` does, so the six lined up and the reader looked correct;
    ``INST_XRY.PRM`` writes ``IDAMP`` and was refused for having seven.  The
    failure was safe rather than silent, but only by luck of the corpus, and
    the two GSAS readers here disagreed about one record.

    What the *values* must be is unchanged, with one exception.  A non-zero
    ``ZERO`` is still refused (centidegrees to GSAS-II's importer, and GSAS's
    own unit is not measured), and so is a polarization type this
    reader does not carry.  A **doublet is now read** rather than refused:
    the reason for refusing it was that no file here stated the intensity
    weight, and that reason was an artefact of not knowing which field
    ``KRATIO`` was.

    ``neutron`` (``HTYPE PNCR``) waives the two polarisation checks: a
    :class:`~rietx.schemas.instrument.NeutronSource` pins its polarisation
    term at 1, so neither a blank ``POLA`` nor an ``IPOLA`` convention can
    change the instrument, and refusing on one would refuse a file for a
    reason that is not true of it.
    """
    payloads = _payloads(records, "ICONS")
    if len(payloads) != 1:
        raise ValueError(
            f"{p.name}: expected exactly one ICONS record for bank 1, found "
            f"{len(payloads)} — a bank declaring its constants more than once "
            f"(or not at all) is ambiguous, not a single instrument")
    icons = read_icons(payloads[0], required=(
        ("lam1",) if neutron else ("lam1", "polarization")))

    if not icons.lam1:
        raise ValueError(
            f"{p.name}: bank 1's ICONS record states no primary wavelength "
            f"(LAM1, columns 12-22) — the field is blank or zero, and an "
            f"instrument file without a wavelength describes no instrument")
    if icons.polarization is None and not neutron:
        raise ValueError(
            f"{p.name}: bank 1's ICONS record states no polarization (POLA, "
            f"columns 52-62) — the field is blank.  Every "
            f"real file in the corpus states it, and falling back on "
            f"Instrument.debye_scherrer's {DEBYE_SCHERRER_POLARIZATION:g} would put this package's "
            f"number into an instrument the caller will read as the file's")
    if icons.zero:
        raise ValueError(
            f"{p.name}: ICONS field ZERO is {icons.zero:g}, and the unit GSAS "
            f"itself gives this field is not established. In centidegrees, as "
            f"GSAS-II's importer reads it, it is a 2θ offset of "
            f"{icons.zero / 100.0:g}°. In degrees it is {icons.zero:g}°. To "
            f"read the file, set ZERO (columns 33-42 of the ICONS line) to 0 "
            f"without moving the other columns. Then set "
            f"instrument.zero_shift.value to the offset you choose, in "
            f"degrees and with the same sign (rietx adds it to the calculated "
            f"2θ, as GSAS-II does), or leave it at 0 and refine it")
    if icons.polarization_type and not neutron:
        raise ValueError(
            f"{p.name}: ICONS field IPOLA (the polarization type) is "
            f"{icons.polarization_type!r}, not 0 — every real file in the "
            f"corpus this reader was built against carries 0, which is the "
            f"convention Instrument.debye_scherrer's POLA follows, so what "
            f"another code means is not established here.  Reading POLA "
            f"under a type this reader cannot name would apply the right "
            f"number under the wrong convention")
    if icons.lam2 and not icons.ka2_ratio:
        raise ValueError(
            f"{p.name}: ICONS states a second wavelength line (LAM2 = "
            f"{icons.lam2!r}) and no KRATIO to weight it by — the field is "
            f"blank or zero.  A line's weight is relative to the first "
            f"(EmissionLine), so a doublet needs the ratio the file did not "
            f"state, and supplying the conventional 0.5 would be this "
            f"reader's number rather than the file's")
    if icons.lam2 and not 0.0 < icons.ka2_ratio <= 2.0:
        raise ValueError(
            f"{p.name}: ICONS field KRATIO is {icons.ka2_ratio!r}, which is "
            f"not a Kα2/Kα1 intensity ratio (EmissionLine.weight holds "
            f"0 < w <= 2; a sealed tube is ≈0.5) — refused rather than "
            f"clamped, since a value this far from the convention says the "
            f"field means something else in this file")
    return icons


def _prcf_sets(records: list[tuple[str, str]]) -> dict[int, GsasPrcfHeader]:
    """Every profile set bank 1 states, as {set number: its first header}.

    A ``.prm`` may offer several profile functions for one bank, each under its
    own header ``PRCFn`` (``BT1_Cu311.inst`` states types 1, 2 and 3 as sets 1,
    2 and 3, with the same ``GU GV GW`` in each).  GSAS-II's importer reads set
    1 alone (``GSASIIfiles.SetPowderInstParms``).  A type this file leaves blank
    is ``None`` here and refused by :func:`_read_prcf` if that set is read.

    Each header is read **once**, here: an optional field that overflowed is
    reported by :func:`~rietx.io.projects.gsas._naming_the_file` once per read,
    so a second read of the same header would report it twice.
    """
    sets: dict[int, GsasPrcfHeader] = {}
    for name, payload in records:
        if (len(name) == 5 and name.startswith("PRCF")
                and name[4].isdecimal() and int(name[4]) not in sets):
            sets[int(name[4])] = read_prcf_header(payload,
                                                  required=("function",))
    return sets


def _read_prcf(records: list[tuple[str, str]], p: Path, profile_set: int,
               header: GsasPrcfHeader | None
               ) -> tuple[int | None, list[float]]:
    """Read bank 1's ``PRCFn`` block for set ``n``: (profile type, coefficients).

    The **header** is a fixed-format record like every other, read by column
    through :func:`~rietx.io.projects.gsas.read_prcf_header`.  The block is a
    **counted** layout: the header states how many numeric coefficients follow
    across the ``PRCFn1``…``PRCFnm`` continuation records, and that count — not
    the number of records present — is what is consumed.

    **The continuation records are the one place a whitespace split is right**,
    and this is the exception rather than an oversight.  GSAS's own
    instrument-file editor prints coefficient labels *inside* the 15-column
    fields on some files, which pushes every later field off its column:
    ``11BM_LaB6_cBN_mg2044.prm`` in ``tests/data`` is 61 characters where
    ``4E15.6`` is 60, and reading its second field by column returns
    ``'     GV -0.1260'``.  A token read survives that; a column read does not,
    and the ``.EXP`` reader can use a column read on its own continuations
    only because no ``.EXP`` carries labels.  What the token read must not do
    is *skip* a field it cannot parse, which compacts the list and renames
    every coefficient after it — so an unreadable token is refused by name,
    which is the half of the hazard the ``.EXP`` review found the other end of.
    """
    key = f"PRCF{profile_set}"
    headers = _payloads(records, key)
    if len(headers) != 1:
        raise ValueError(
            f"{p.name}: expected exactly one {key} header for bank 1, found "
            f"{len(headers)} — a bank declaring one profile set more than "
            f"once is ambiguous about which applies, not a richer instrument")
    assert header is not None    # one header under ``key``, so _prcf_sets read it
    prof_type, ncoef = header.function, header.n_coefficients
    if prof_type is None:
        raise ValueError(
            f"{p.name}: this bank's {key} header states no profile function "
            f"type (columns 12-17 are blank) — the coefficients below it "
            f"cannot be named without one, because each GSAS function has its "
            f"own order and type 2's fourth is LX where type 3's is GP")
    labels = _prcf_labels(prof_type)

    coeffs: list[float] = []
    for name, payload in records:
        if not (name.startswith(key) and name[5:].isdigit()):
            continue
        for tok in payload.split():
            if tok.upper() in labels:
                continue
            try:
                coeffs.append(float(tok))
            except ValueError:
                raise ValueError(
                    f"{p.name}: {key}1..{key}n holds an unrecognised token "
                    f"{tok!r} that is neither a number nor a label of profile "
                    f"function {prof_type} ({sorted(labels)}) — refusing "
                    f"rather than silently skipping it, since a genuine "
                    f"coefficient dropped this way would shift every one "
                    f"after it") from None
            if len(coeffs) >= ncoef:
                break
        if len(coeffs) >= ncoef:
            break

    if len(coeffs) < ncoef:
        raise ValueError(
            f"{p.name}: {key} declares {ncoef} coefficients but only "
            f"{len(coeffs)} were found across its {key}1..{key}n "
            f"continuation lines before the record ended — the count in "
            f"the header, not the number of lines present, is what this "
            f"reader trusts, so a short file is refused rather than padded")
    return prof_type, coeffs[:ncoef]


# ---------------------------------------------------------------------------
# GSAS-I .prm — write_gsas_prm, the inverse of read_gsas_prm
# ---------------------------------------------------------------------------

#: The ``PRCF`` continuation records are ``4E15.6``, so a coefficient gets
#: fifteen columns where a ``.EXP``'s cell edge gets ten.  Both go through
#: :func:`~rietx.io.projects.gsas.write_field`, which takes the width for
#: exactly this reason.
_PRM_COEFFICIENT_COLUMNS = 15
_PRM_PER_RECORD = 4

#: One of those fifteen columns is **reserved as a separator**, so a value is
#: written into fourteen and right-justified into fifteen.  A ``.EXP``'s fields
#: are read back by column and may fill themselves; a ``.prm``'s continuation
#: records are the one place :func:`_read_prcf` splits on whitespace instead
#: (its docstring says why — GSAS's own editor prints labels inside the
#: fields), and :func:`~rietx.io.projects.gsas.write_field` right-justifies, so
#: a value whose shortest exact decimal is fifteen characters long abuts its
#: neighbour and the pair reads as one unparseable token.  Fourteen columns
#: still hold more digits than any esd a calibration reports, and the leading
#: blank is what a real ``4E15.6`` record has anyway.  Un-reserved, a converged
#: ``GU`` of 43.710000000000996 wrote a file this package's own reader refused
#: (WP-1118, the review pass on this writer).
_PRM_COEFFICIENT_DIGITS = _PRM_COEFFICIENT_COLUMNS - 1

#: What this writer states on the two file-wide records.  ``PXCR`` is the one
#: :func:`read_gsas_prm` reads, and type 3 the one profile function it maps, so
#: writing anything else would produce a file this package refuses.
_PRM_BANK = 1
_PRM_CUTOFF = 0.001

#: A profile shape in a message's words (WP-2378): the export dialog lists
#: these messages, and a person reads the shape's name, never its literal.
_SHAPE_WORDS = {"tchz_pv": "the Thompson-Cox-Hastings pseudo-Voigt",
                "voigt": "the exact Voigt"}

#: The parameter each ``.prm`` ``ICONS`` and ``PRCF`` type-3 field writes,
#: so a narrowed value is named by its dot-path in ``where`` and by its words
#: and the file's own name in the message (WP-2378).  ``GP`` writes the
#: constant 0 and so has no parameter.
_PRM_FIELD_PATHS = {
    "LAM1": "instrument.source.lines.0.wavelength",
    "LAM2": "instrument.source.lines.1.wavelength",
    "ZERO": "instrument.zero_shift",
    "POLA": "instrument.source.polarization",
    "KRATIO": "instrument.source.lines.1.weight",
    "GU": "instrument.profile.u", "GV": "instrument.profile.v",
    "GW": "instrument.profile.w", "LX": "instrument.profile.x",
    "LY": "instrument.profile.y", "S/L": "instrument.geometry.axial_sl",
    "H/L": "instrument.geometry.axial_hl",
}

#: ``S/L`` and ``H/L`` are dimensionless and cross unconverted; the rest are
#: the inverse of :func:`read_gsas_prm`'s own centidegree division, written
#: here as the multiplication it is so the two cannot drift apart.
_PRM_CENTIDEG_SQUARED = 1e4
_PRM_CENTIDEG = 1e2
#: ``GU GV GW`` are the coefficients of a Gaussian *variance* in centidegrees²;
#: ``profile.u/v/w`` those of the Gaussian FWHM² in degrees² (Γ² = 8 ln 2 · σ²).
#: What a ``GU`` is multiplied by to give a ``u`` (the reader), and what a ``u``
#: is divided by to give a ``GU`` (the writer).
_PRM_GAUSS_TO_DEG2 = GAUSSIAN_VARIANCE_TO_FWHM_SQUARED / _PRM_CENTIDEG_SQUARED


def _refuse_widths_the_reader_refuses(profile, reader: str) -> None:
    """The width refusals both calibration readers make, made on the way out.

    ``io/CLAUDE.md`` § Project writers: a writer refuses whatever its reader
    refuses, while the value is still in hand.  The two GSAS readers refuse
    three things about the widths by name, and this is their mirror, called by
    both writers before any text is built (WP-2375).  A negative W or X, the
    two terms :data:`TCHZ_BOUNDS` floors at or above zero
    (:func:`_instprm_width`; the ``.prm`` reader meets the same floor as a
    schema range).  And an (X, Y) pair whose Lorentzian FWHM goes negative
    below 2θ = 180° (:func:`_refuse_negative_lorentzian`), which needs no
    widened bound: Y has had no floor of its own since WP-2002, and a fit
    holds the width at or above zero only at the reflections it fitted.

    A non-finite value is left to each writer's own refusal, which names it.
    """
    values = {attr: getattr(profile, attr).value for attr in "wxy"}
    if not all(math.isfinite(v) for v in values.values()):
        return
    for attr, value in values.items():
        if TCHZ_BOUNDS[attr][0] >= 0.0 and value < 0.0:
            raise ValueError(
                f"instrument.profile.{attr} is {value!r}, and {reader} "
                f"refuses a negative "
                f"{'Gaussian FWHM²' if attr == 'w' else 'Lorentzian FWHM'} "
                f"term on the way in: a width that is negative is not a "
                f"shape.  Writing it would leave a file this package does not "
                f"read back, so set instrument.profile.{attr} at or above "
                f"zero first")
    x, y = values["x"], values["y"]
    edge = lorentzian_negative_above(x, y)
    if edge >= 180.0:
        return
    raise ValueError(
        f"instrument.profile.x is {x!r} and instrument.profile.y is {y!r}, so "
        f"the Lorentzian FWHM X/cosθ + Y·tanθ is negative above 2θ = "
        f"{edge:.3f}°.  {reader} refuses that pair on the way in, checking to "
        f"the end of the 2θ axis because a calibration is applied to patterns "
        f"it has not seen, so the file is not written.  Raise "
        f"instrument.profile.y to {0.0 - x!r} or above, where the width stays "
        f"at or above zero up to 2θ = 180°; or keep the pair as it stands with "
        f"save_instrument_profile, whose loader makes no such check")


def _refuse_outside_prm_box(instrument: Instrument) -> None:
    """A value :func:`read_gsas_prm` would refuse as outside its range.

    That reader builds on :meth:`Instrument.debye_scherrer` and assigns the
    wavelengths, the polarization and the axial pair inside the preset's own
    bounds (:func:`_build_instrument`), so one a caller widened a bound to
    hold is written and then refused on the way in.  Each bound is read off
    the same preset here, never restated, so the two cannot drift.  The widths
    are not in this list: the reader widens its box for them
    (:func:`_hold_width`), and :func:`_refuse_widths_the_reader_refuses` holds
    the floors it keeps.  A non-finite value is left to ``write_field``.
    """
    reference = Instrument.debye_scherrer(wavelength=1.0)
    source, geometry = instrument.source, instrument.geometry
    line = reference.source.lines[0]
    rows = [(f"source.lines.{i}.wavelength", mine.wavelength, line.wavelength)
            for i, mine in enumerate(source.lines)]
    rows.append(("source.polarization", source.polarization,
                 reference.source.polarization))
    rows += [(f"geometry.{attr}", getattr(geometry, attr),
              getattr(reference.geometry, attr))
             for attr in ("axial_sl", "axial_hl")]
    for path, mine, theirs in rows:
        if (math.isfinite(mine.value)
                and not theirs.min <= mine.value <= theirs.max):
            raise ValueError(
                f"instrument.{path} is {mine.value!r}, outside the "
                f"[{theirs.min:g}, {theirs.max:g}] read_gsas_prm holds it to: that "
                f"reader builds on Instrument.debye_scherrer and refuses a "
                f"value past the preset's bounds.  Writing it would leave a "
                f"file this package does not read back.  Bring the value "
                f"inside that range, or keep it as it stands with "
                f"save_instrument_profile, which stores the bounds too")


def from_instrument(instrument: Instrument, *, header: str = "",
                    diagnostics: list[Diagnostic] | None = None) -> str:
    """Serialise ``instrument`` as GSAS-I ``.prm`` text — :func:`read_gsas_prm`'s
    inverse, and the fourth of this package's foreign-format writers.

    Named for the shape the three in :mod:`rietx.io.projects` use
    (``from_structure``) rather than for this module's own
    ``save_instrument_profile``: what varies between the four writers is the
    format, not the verb.  A ``.prm`` carries a machine and no model, which is
    why it lives here and stays out of the project registry (``io/CLAUDE.md``
    § Project readers) — but the card grammar is GSAS's, so the fields and
    records are written by :func:`~rietx.io.projects.gsas.write_field` and
    :func:`~rietx.io.projects.gsas.write_record`, the two functions the ``.EXP``
    writer uses.  Two writers spelling one record two ways is how the two
    *readers* came to disagree about ``ICONS``.

    What crosses is exactly what :func:`read_gsas_prm` reads back: the primary
    wavelength and, where the source states a second line, its wavelength and
    its weight as ``KRATIO``; the polarization; ``profile.u/v/w`` as ``GU/GV/GW``
    and ``profile.x/y`` as ``LX/LY``, multiplied back into GSAS's centidegrees;
    and ``geometry.axial_sl``/``axial_hl`` as ``S/L`` and ``H/L``, which are
    dimensionless and cross unconverted.  ``GP`` and the coefficients past
    position 8 are written at 0, the identity the reader requires them at.

    **Every parameter's ``vary`` is dropped, and that is not a loss.**  An
    instrument-parameter file is a beamline calibration rather than a starting
    guess, which is why :func:`read_gsas_prm` and
    :func:`load_instrument_profile` both return everything frozen; the
    ``PRCF`` header's flag columns are left blank for the same reason, which is
    what a real calibration file does.  So unlike the three structure writers,
    the refine flags are deliberately *not* the payload here.

    **A non-zero ``zero_shift`` is refused.**  ``ICONS``' ``ZERO`` field is the
    one number here whose unit this package has not established: GSAS-I's
    constant-wavelength pattern axis is centidegrees (``io/formats/gsas.py``
    measured that on real ``CONS`` banks), which would make ``ZERO``
    centidegrees too, and GSAS-II's importer reads it so, but no GSAS run has
    confirmed it and :func:`read_gsas_prm` refuses one on the way in for
    exactly that reason.  Writing a guess would produce a file this package
    will not read back, and a ``ZERO`` wrong by 100× puts every peak in the wrong place.
    ``io/CLAUDE.md``'s own rule settles which way it goes: magnitude decides
    drop against refuse, so a zero crosses silently and a non-zero raises.  A
    zero shift is per-mount anyway — set it to 0 and let the receiving program
    refine it.

    Three more refusals, each naming what ``ICONS`` cannot state.  A neutron
    source, which would be ``HTYPE PNCR`` — :func:`read_gsas_prm` reads a
    type-3 one, but what its ``POLA`` and ``KRATIO`` should say for a source
    with neither is spelled by one real file only, so it is not written.  More than two emission lines, ``ICONS`` holding ``LAM1`` and
    ``LAM2`` and nothing further.  And a second line whose weight is outside the
    ``0 < w <= 2`` a ``KRATIO`` means, which is the bound the reader checks.

    **A value the reader refuses is refused here** (WP-2375): a negative W or
    X; an ``x`` and ``y`` whose Lorentzian FWHM X/cosθ + Y·tanθ goes negative
    below 2θ = 180°, which a fit can reach inside the default bounds; and a
    wavelength, a polarization or an axial ratio outside the bounds of
    :meth:`Instrument.debye_scherrer`, the preset :func:`read_gsas_prm` builds
    on.  Each would otherwise be a file this package wrote and does not read
    back.

    **What no ``.prm`` states**, for every instrument: the geometry beyond
    ``S/L`` and ``H/L`` (the kind, the sample displacement and transparency,
    the capillary offsets, the specimen absorption) and the background.
    Reading the file back gives ``geometry.kind = "unstated"``, and GSAS-II's
    importer picks Bragg-Brentano for two wavelengths and Debye-Scherrer for
    one.

    ``diagnostics`` collects one row, ``GSAS_PRM_FIELD_NOT_WRITTEN``, only
    where this instrument loses something by that (WP-2006 Ruling 9): a
    geometry GSAS-II's importer would read as the other one, a displacement
    or another geometry field away from its default, a true-Voigt profile
    (GSAS's type 3 is a pseudo-Voigt and has no Voigt option, the widths are
    the content either way, and what changes is the target's own shape
    model), or an extra component.  The header's flag columns are blank for
    every instrument, so no refine flag crosses.
    """
    from ..schemas.instrument import NeutronSource
    from .projects.gsas import write_field, write_record

    if isinstance(instrument.source, NeutronSource):
        raise ValueError(
            "a GSAS-I .prm written by this package states HTYPE PXCR, "
            "constant-wavelength X-ray.  A constant-wavelength neutron source "
            "would be HTYPE PNCR, which read_gsas_prm reads (profile type 3) "
            "but this writer does not write: what a PNCR file's POLA and "
            "KRATIO fields should hold for a source that has neither is "
            "spelled only by the one real file this package holds, which is "
            "a reading, not a convention to write by")

    from .projects.export_loss import lost, record
    source = instrument.source
    if len(source.lines) > 2:
        lost(f"this source states {len(source.lines)} emission lines and an "
             f"ICONS record holds two, LAM1 and LAM2.  Dropping the rest would "
             f"hand back an instrument with a different spectrum under a file "
             f"that looks complete", where="instrument.source.lines",
             message=f"{len(source.lines)} emission lines. The file states "
                     f"the first two.", setting="Emission lines",
             instead="first two only")
        source = source.model_copy(update={"lines": list(source.lines[:2])})
    zero = 0.0
    if instrument.zero_shift.value != 0.0:
        # GSAS-II reads ICONS' ZERO as centidegrees (GSASIIfiles.py:251 in
        # 5.8.4, `sfloat(s[20:30])/100.`), the closest statement this package
        # has; GSAS-I itself has not confirmed the unit
        zero = 100.0 * float(instrument.zero_shift.value)
        lost(
            f"zero_shift is {instrument.zero_shift.value!r}, and ICONS' ZERO "
            f"field is the one number here whose unit this package has not "
            f"established — GSAS-I's CW pattern axis is centidegrees, which "
            f"would make ZERO centidegrees, but no GSAS run has confirmed "
            f"that, and read_gsas_prm refuses a non-zero one on the way in "
            f"for the same reason.  A ZERO wrong by 100x "
            f"puts every peak in the wrong place.  A zero shift belongs to the "
            f"mount rather than to the goniometer, so set it to 0 and let the "
            f"receiving program refine it", where="instrument.zero_shift",
            message=f"Zero shift {instrument.zero_shift.value:g}°. The file "
                    f"states ZERO = {zero:g} centidegrees, the unit GSAS-II "
                    f"reads it in. GSAS itself has not confirmed that unit.",
            setting="Zero-point shift", instead="as ZERO, unit unconfirmed")
    second = source.lines[1] if len(source.lines) > 1 else None
    if second is not None and not 0.0 < second.weight.value <= 2.0:
        raise ValueError(
            f"the second emission line's weight is {second.weight.value!r}, "
            f"and it is written as ICONS' KRATIO — the Ka2/Ka1 intensity "
            f"ratio, which read_gsas_prm holds to 0 < w <= 2 (a sealed tube is "
            f"about 0.5).  A value outside that is refused rather than written "
            f"into a field it would not mean")
    _refuse_widths_the_reader_refuses(instrument.profile, "read_gsas_prm")
    _refuse_outside_prm_box(instrument)

    # A calibration's numbers are well inside fourteen significant characters,
    # so this list is ordinarily empty — but the channel is what makes
    # `write_field` refuse a non-finite value rather than writing a token GSAS
    # cannot parse, and a value multiplied into centidegrees carries the
    # product's own float noise, which is what spends the columns.
    narrowed: list[tuple[str, float, float]] = []

    def field(value: float, what: str, width: int = _PRM_COEFFICIENT_COLUMNS) -> str:
        # a field writing a parameter carries its dot-path, so a refusal
        # and `narrowed` both name the parameter (WP-2378)
        return write_field(value, width, what=_PRM_FIELD_PATHS.get(what, what),
                           narrowed=narrowed)

    def coefficient(value: float, what: str) -> str:
        """One ``PRCF`` coefficient, in fourteen columns of its fifteen.

        See :data:`_PRM_COEFFICIENT_DIGITS`: the spare column is the separator
        the reader's whitespace split needs.
        """
        return field(value, what, _PRM_COEFFICIENT_DIGITS).rjust(
            _PRM_COEFFICIENT_COLUMNS)

    profile, geometry = instrument.profile, instrument.geometry
    # The inverse of read_gsas_prm's conversion, written as the multiplication
    # it is: GU/GV/GW are a Gaussian variance in centidegrees squared (÷ 8 ln 2
    # from the FWHM² this package holds) and LX/LY centidegrees, while
    # S/L and H/L are ratios.  GP (position 4) and everything past position 8
    # are 0, which is the identity the reader requires them at.
    coefficients = [
        profile.u.value / _PRM_GAUSS_TO_DEG2,
        profile.v.value / _PRM_GAUSS_TO_DEG2,
        profile.w.value / _PRM_GAUSS_TO_DEG2,
        0.0,
        profile.x.value * _PRM_CENTIDEG,
        profile.y.value * _PRM_CENTIDEG,
        geometry.axial_sl.value,
        geometry.axial_hl.value,
    ]
    names = CW_PROFILE_COEFFICIENTS[_PRCF_TYPE_3][:len(coefficients)]

    cards = [
        write_record("INS   BANK  ", f"{_PRM_BANK:5d}"),
        write_record("INS   HTYPE ", f"  {_HTYPE_PXCR}"),
        write_record("INS  1 ICONS",
                     field(source.lines[0].wavelength.value, "LAM1", 10)
                     + field(second.wavelength.value if second else 0.0,
                             "LAM2", 10)
                     + field(zero, "ZERO", 10)
                     # the three refine flags sit at 32-35 and IDAMP at 39: a
                     # calibration has refined nothing, so both stay blank
                     + " " * 10
                     + field(source.polarization.value, "POLA", 10)
                     + f"{0:5d}"
                     + field(second.weight.value if second else 0.0,
                             "KRATIO", 10)),
    ]
    if header:
        cards.append(write_record("INS  1I HEAD", f"  {header}"))
    cards.append(write_record(
        "INS  1PRCF1 ",
        f"{_PRCF_TYPE_3:5d}{len(coefficients):5d}" + field(_PRM_CUTOFF, "cutoff", 10)))
    for i in range(0, len(coefficients), _PRM_PER_RECORD):
        chunk = coefficients[i:i + _PRM_PER_RECORD]
        cards.append(write_record(
            f"INS  1PRCF1{i // _PRM_PER_RECORD + 1}",
            "".join(coefficient(v, name)
                    for v, name in zip(chunk, names[i:i + _PRM_PER_RECORD],
                                       strict=True))))

    if diagnostics is not None:
        if narrowed:
            # The twin of the `.EXP` writer's GSAS_EXP_VALUE_NARROWED, and owed
            # for the same reason: this writer collected `narrowed` from the
            # first and read it nowhere, so a value that did not fit its field
            # crossed in silence while its sibling reported one (WP-1118, the
            # 5th session's review pass).  A PRCF coefficient multiplied into
            # centidegrees carries the product's float noise, so a converged
            # calibration reaches this routinely.
            from ..help import _setting_words

            what, value, written = max(
                narrowed,
                key=lambda row: abs(row[2] - row[1]) / (abs(row[1]) or 1.0))
            # `where` holds the parameters' dot-paths; the message names the
            # largest in words and by the file's own field name, since the
            # value is in that field's unit (WP-2378)
            field_name = {v: k for k, v in _PRM_FIELD_PATHS.items()}.get(what)
            named = (f"the {_setting_words([what], start=False)}, written as "
                     f"{field_name}" if field_name else f"the {what} field")
            diagnostics.append(Diagnostic(
                level="info", code="GSAS_PRM_VALUE_NARROWED",
                message=(
                    f"{len(narrowed)} value(s) need more characters than a "
                    f".prm's fixed columns hold and were written to what fits. "
                    f"The largest change is {named}: {value!r} -> {written!r}."),
                where=[row[0] for row in narrowed]))
        # the .EXP beside a .prm holds no histogram, so the pair states no
        # background either
        _record_not_written(instrument, background=True)
        clauses = []
        # GSAS-II's importer picks the geometry a .prm cannot state from its
        # wavelength count (GSASIIfiles.py:252-261, 5.8.4), so the kind is
        # named only where that pick is wrong for this instrument
        kind = instrument.geometry.kind
        picked = "bragg_brentano" if second else "debye_scherrer"
        if kind not in ("unstated", picked):
            record("instrument.geometry.kind", "Geometry",
                   f"GSAS-II reads {_GEOMETRY_WORDS[picked]}")
            clauses.append(
                f"The file cannot state the geometry. GSAS-II will read it as "
                f"{_GEOMETRY_WORDS[picked]}, and this instrument is "
                f"{_GEOMETRY_WORDS[kind]}. Set it there.")
        unwritten = _unwritten_geometry(instrument.geometry)
        if unwritten:
            clauses.append(
                f"The file cannot state {', '.join(unwritten)}.")
        if profile.shape != "tchz_pv":
            clauses.append(
                f"The peak shape is {_SHAPE_WORDS[profile.shape]}. PRCF type 3 cannot "
                f"state it, so the widths were written and the shape model "
                f"was not.")
        if box_in_use(profile):
            clauses.append(
                "The monochromator box has no PRCF type 3 term, so it was "
                "not written.")
        if tail_in_use(instrument):
            clauses.append(
                "The peak tail has no PRCF type 3 term, so it was not "
                "written.")
        if (chosen := _chosen_dispersion(instrument.source)) is not None:
            clauses.append(f"The file cannot state {chosen}. Set them in the "
                           f"project.")
        clauses += _peak_equation_clauses(instrument)
        if instrument.extra_components:
            clauses.append(
                f"{len(instrument.extra_components)} extra component(s) were "
                f"not written.")
        if clauses:
            diagnostics.append(Diagnostic(
                level="warning", code="GSAS_PRM_FIELD_NOT_WRITTEN",
                message="The .prm omits part of the instrument. " + " ".join(clauses),
                where=["instrument.geometry"]))
    return "\r\n".join(cards) + "\r\n"


def write_gsas_prm(instrument: Instrument, path: str | Path, *,
                   header: str = "",
                   diagnostics: list[Diagnostic] | None = None,
                   strict: bool = True) -> None:
    """Write ``instrument`` to ``path`` as a GSAS-I ``.prm``.

    Parameters
    ----------
    instrument
        The instrument to write. The wavelengths, polarization, peak widths and axial
        divergence are what a ``.prm`` holds. A neutron source and a time-of-flight bank
        are refused.
    path
        The file to write. An existing one is overwritten.
    header
        A line of your own for the file's title record. Empty writes no title.
    diagnostics
        A list that gains a :class:`Diagnostic` naming what the file leaves out or
        states differently. ``None`` collects none.
    strict
        ``True`` raises on a setting this writer refuses because the file cannot
        state it. ``False`` writes its closest equivalent, or leaves it out, and
        names it in ``diagnostics=`` (``EXPORT_SETTING_CHANGED``), which it then
        requires. Neither changes what the writer only warns about, such as
        a specimen displacement, or always refuses, such as a neutron source.

    Notes
    -----
    ``latin-1``, the encoding :func:`read_gsas_prm` decodes one with: the
    ``I HEAD`` record holds whatever the experimenter typed.  See
    :func:`from_instrument` for what carries and what does not.

    The name ``EXPORT_SETTING_CHANGED`` is provisional (WP-2378).
    """
    from ..schemas.pattern import require_two_theta
    from .projects.export_loss import policy

    require_two_theta(None, "write_gsas_prm()", instrument=instrument)
    with policy(strict, diagnostics):
        text = from_instrument(instrument, header=header, diagnostics=diagnostics)
    Path(path).write_bytes(text.encode("latin-1"))


# ---------------------------------------------------------------------------
# GSAS-II ``.instprm``
# ---------------------------------------------------------------------------
#
# The GSAS-I ``.prm`` pair above and this one are the same kind of object under
# two programs' grammars, so they live together and stay out of the project
# registry for the reason ``io/CLAUDE.md`` § Project readers gives: an
# instrument file carries a machine and no model.  What differs is that an
# ``.instprm`` is a *token* format — ``item:value`` lines, no columns — so none
# of the field-budget rules the ``.EXP``/``.prm`` writers obey apply, and a
# value's own ``repr`` crosses exactly.

#: GSAS-II floors the axial-divergence sum at this when it evaluates a profile
#: (``GSASIIpwd.SetInstParms``: ``max(instDict['SH/L'], 0.002)``), so a smaller
#: one is written faithfully and still read as 0.002 by the program the file is
#: for.  Named here because the writer reports it, which is the only thing this
#: package can do about another program's floor.
INSTPRM_SHL_FLOOR = 0.002

#: What a bank's ``Polariz.`` means, by histogram type.  GSAS-II applies the
#: polarization factor only where the type carries ``XC`` or ``XB``
#: (``GSASIIstrMath.GetIntensityCorr``), so on a ``PNC`` bank the field is inert
#: in GSAS-II exactly as it is here: :class:`NeutronSource` pins K = 1, the bare
#: Lorentz factor.  Both of the corpus's neutron files state ``0.0``.
_INSTPRM_NEUTRON_POLARIZATION = "0.0"


def _instprm_bank(banks: tuple, bank: int | None, p: Path):
    """The one bank to read, or a refusal naming what the file holds.

    A multi-bank file is a **selection**, following ``read_pattern``'s ``scan=``
    (``io/CLAUDE.md`` § Options): reading the first of several would pick a
    detector rather than read one.  GSAS-II's own reader takes the
    lowest-numbered bank silently; here that is a refusal naming the numbers,
    because the caller knows which detector their pattern came from and this
    reader does not.

    Duplicate numbers are refused rather than resolved, and the corpus is why:
    three of its twelve files write ``#Bank 6`` twice, so "bank 6" names two
    different calibrations in one file.
    """
    if not banks:
        raise ValueError(
            f"{p.name}: the header is there and no bank follows it, so this "
            f"file states no instrument")
    if bank is None:
        if len(banks) > 1:
            numbers = ", ".join(str(b.number) for b in banks)
            raise ValueError(
                f"{p.name}: states {len(banks)} banks ({numbers}) and an "
                f"Instrument describes one.  Name the one you measured with, "
                f"read_gsas2_instprm(..., bank=N) — reading the first would "
                f"pick a detector rather than read one")
        return banks[0]
    matched = [b for b in banks if b.number == bank]
    if len(matched) > 1:
        raise ValueError(
            f"{p.name}: states bank {bank} {len(matched)} times, so the number "
            f"names two calibrations here rather than one.  Three of the "
            f"twelve files in GSAS-II's own tutorial corpus write one bank "
            f"twice, so this is the format's normal accident rather than a "
            f"corrupt file")
    if not matched:
        have = ", ".join(str(b.number) for b in banks)
        raise ValueError(
            f"{p.name}: asked for bank {bank} and the file states {have}")
    return matched[0]


def _instprm_float(items: dict[str, str], key: str, p: Path) -> float | None:
    """One item as a number, or ``None`` when the file does not state it."""
    raw = items.get(key)
    if raw is None or not raw.strip():
        return None
    try:
        return float(raw)
    except ValueError:
        raise ValueError(
            f"{p.name}: {key} is {raw!r}, which is not a number.  GSAS-II "
            f"floats every item it can and leaves the rest as text, so a "
            f"coefficient that does not float is a damaged file rather than a "
            f"convention this reader has not met") from None


def _instprm_width(profile, letter: str, attr: str, value: float,
                   p: Path) -> None:
    """One profile coefficient, converted out of centidegrees and bounded.

    Two rules, both :mod:`~rietx.io.recipe`'s and both earned there rather than
    here (``_refuse_negative_width``, ``_widen``).  A **negative** width (a
    term :data:`TCHZ_BOUNDS` bounds at or above zero, W and X) is refused by
    name, so a fit never answers from a model the file does not describe.  It
    is the ordinary case rather than a corner —
    GSAS-II bounds none of U V W X Y Z, and **two of the four**
    constant-wavelength files in its own tutorial corpus converged to a
    negative ``X``.  A negative U, V or Y is read, those three having no
    floor of their own.  And a value outside this package's default box **widens**
    the box rather than being clipped, because the box is a lab-pattern seed
    and the file is the caller's claim.

    Not shared with :mod:`~rietx.io.recipe`'s pair: they raise that reader's own
    exception type and name a recipe's JSON path, while these name a file and a
    GSAS-II letter.  The rule is one and the message is each format's own.
    """
    param = getattr(profile, attr)
    factor = instprm_factor(letter)
    assert factor is not None  # every letter here is in CW_CENTIDEGREE_POWER
    degrees = value / factor
    if TCHZ_BOUNDS[attr][0] >= 0.0 and degrees < 0.0:
        raise ValueError(
            f"{p.name}: {letter} = {value:g} converts to "
            f"instrument.profile.{attr} = {degrees:g}, and this package's "
            f"{'Gaussian FWHM²' if attr == 'w' else 'Lorentzian FWHM'} term "
            f"is bounded below at zero — a width that is negative is not a "
            f"shape.  GSAS-II bounds none of U V W X Y Z, so a calibration "
            f"saved from a converged fit can carry one.  Refine {attr} from "
            f"this package's own zero instead")
    if attr == "w":
        # W's floor is the Γ_G² clamp (ProfileTCHZ): a W in [0, floor) is
        # raised to it, as the schema raises a stored one
        degrees = max(degrees, _MIN_GAMMA_G2)
    _hold_width(param, attr, degrees)


def _refuse_negative_lorentzian(x: float, y: float, p: Path) -> None:
    """A calibration whose Lorentzian width goes negative below 2θ = 180°.

    Y has no floor of its own since 2026-10-23 (WP-2002), so a negative Y is
    read where X carries the width X/cosθ + Y·tanθ over it.  A calibration is
    applied to a pattern this reader has not seen, so the check runs to the
    end of the 2θ axis.  Past the crossing GSAS-II clamps the width at a
    floor, this package has no such clamp, and a negative Lorentzian width is
    not a peak shape.  :mod:`~rietx.io.recipe` makes the same check against
    its own fitted range.
    """
    edge = lorentzian_negative_above(x, y)
    if edge >= 180.0:
        return
    raise ValueError(
        f"{p.name}: converts to instrument.profile.x = {x:g} and "
        f"instrument.profile.y = {y:g}, whose Lorentzian FWHM X/cosθ + Y·tanθ "
        f"is negative above 2θ = {edge:.3f}°.  GSAS-II clamps that width at a "
        f"floor and this package has no such clamp, so the calibration is "
        f"refused: refine X and Y from this package's own start instead")


def _instprm_instrument(items: dict[str, str], p: Path,
                        diagnostics: list[Diagnostic] | None) -> Instrument:
    """The ``Instrument`` one bank states, frozen, or a refusal naming the file.

    Every schema object is built inside the one guard below, so a value outside
    this package's ranges is refused **here**, naming the file, rather than
    arriving as a pydantic error naming a ``Parameter`` (``io/CLAUDE.md``
    § Project readers).
    """
    read: list[str] = []

    def number(key: str) -> float | None:
        value = _instprm_float(items, key, p)
        if value is not None:
            read.append(key)
        return value

    kind = (items.get("Type") or "").strip()
    read.append("Type")
    if kind not in CW_TYPES:
        what = HISTOGRAM_TYPES.get(kind)
        raise ValueError(
            f"{p.name}: states Type {kind!r}"
            + (f", {what}" if what else "")
            + f", and this reader takes the constant-wavelength types "
              f"({', '.join(CW_TYPES)}) and the time-of-flight one (PNT).  An "
              f"energy-dispersive bank puts a quantity on the x axis that "
              f"PatternData has no field for")

    for key in ("Z", "Azimuth"):
        value = number(key)
        if value:
            raise ValueError(
                f"{p.name}: states {key} = {value:g}, and this package has no "
                + ("constant Lorentzian term: ProfileTCHZ is u, v, w, x, y "
                   "exactly, so Z has nowhere to land.  Z is zero in all 95 "
                   "constant-wavelength histograms of GSAS-II's own tutorial "
                   "corpus, which is why it is refused here rather than "
                   "carried"
                   if key == "Z" else
                   "azimuth: the polarization factor this package applies is "
                   "the in-plane one, K + (1-K)cos^2(2th), and GSAS-II mixes "
                   "the two polarization components at a non-zero azimuth.  "
                   "Reading Polariz. as K would not then mean what the file "
                   "states"))

    lam, lam1, lam2 = number("Lam"), number("Lam1"), number("Lam2")
    neutron = kind == "PNC"
    if lam is None and lam1 is None:
        raise ValueError(
            f"{p.name}: states neither Lam nor Lam1, and a calibration "
            f"without a wavelength describes no instrument")
    if neutron and (lam1 is not None or lam2 is not None):
        raise ValueError(
            f"{p.name}: is a PNC (constant-wavelength neutron) bank stating "
            f"the Lam1/Lam2 pair a sealed X-ray tube's doublet uses.  A "
            f"monochromator selects one wavelength, so NeutronSource holds "
            f"one, and which of the two this file means is the caller's to "
            f"say rather than this reader's to pick")
    ratio = number("I(L2)/I(L1)")
    if lam2 is not None and ratio is None:
        raise ValueError(
            f"{p.name}: states the Lam2 line and no I(L2)/I(L1), so the "
            f"second line's weight is unstated.  A doublet without its "
            f"intensity ratio is an incomplete emission profile, and the "
            f"conventional 0.5 is this reader's guess rather than the file's "
            f"statement")
    # Read for an X-ray bank and left unread for a neutron one, so the reports
    # below name it: GSAS-II applies the factor only to an XC or XB type.
    polarization = _instprm_float(items, "Polariz.", p)
    if polarization is not None and not neutron:
        read.append("Polariz.")

    diff_type = (items.get("Diff-type") or "").strip()
    if diff_type:
        read.append("Diff-type")
        if diff_type not in INSTPRM_DIFF_TYPES:
            raise ValueError(
                f"{p.name}: states Diff-type {diff_type!r} and GSAS-II names "
                f"two, {' and '.join(INSTPRM_DIFF_TYPES)}")
        geometry_kind = INSTPRM_DIFF_TYPES[diff_type]
    else:
        # GSAS-II falls back on the wavelength count (GSASIIfiles.py:418-420,
        # 5.8.4), which reads a Kα1-only flat plate wrong; the caller states it
        # (ruled 2026-12-22, WP-2006 § Inherited)
        geometry_kind = "unstated"

    radius = _instprm_float(items, "Gonio.radius", p)
    if radius is not None:
        read.append("Gonio.radius")

    try:
        source: Source | NeutronSource
        if neutron:
            source = NeutronSource(wavelength=Parameter(value=lam, unit="A"))
        else:
            lines = [EmissionLine(
                wavelength=Parameter(value=lam if lam is not None else lam1,
                                     unit="A"))]
            if lam2 is not None:
                lines.append(EmissionLine(
                    wavelength=Parameter(value=lam2, unit="A"),
                    weight=Parameter(value=ratio, min=0.0)))
            source = Source(
                lines=lines,
                polarization=Parameter(
                    value=(DEBYE_SCHERRER_POLARIZATION if polarization is None
                           else polarization),
                    min=0.0, max=1.0))

        profile = ProfileTCHZ()
        for letter, attr in (("U", "u"), ("V", "v"), ("W", "w"),
                             ("X", "x"), ("Y", "y")):
            value = number(letter)
            if value is not None:
                _instprm_width(profile, letter, attr, value, p)
        _refuse_negative_lorentzian(profile.x.value, profile.y.value, p)

        geometry = Geometry(kind=geometry_kind, goniometer_radius_mm=radius)
        shl = number("SH/L")
        if shl is not None and shl < 0.0:
            shl = INSTPRM_SHL_FLOOR     # what GSAS-II draws it with
        if shl:
            half = 0.5 * shl
            geometry.axial_sl = Parameter(value=half, min=0.0)
            geometry.axial_hl = Parameter(value=half, min=0.0)

        instrument = Instrument(source=source, geometry=geometry,
                                profile=profile)
        zero = number("Zero")
        if zero:
            instrument.zero_shift.value = zero
    except ValidationError as exc:
        raise ValueError(
            f"{p.name}: this bank states a value outside the range this "
            f"package's Instrument holds, so the calibration is refused here, "
            f"naming the file, rather than arriving later as a schema error "
            f"that names none: {exc}") from exc

    for param in _calibration_parameters(instrument):
        param.vary = False

    if diagnostics is not None:
        _instprm_reports(items, read, instrument, neutron, lam2 is not None,
                         diagnostics)
    return instrument


#: The parameters each ``.instprm`` item is read into, for a report on one that
#: is absent.  An item with no parameter here is skipped before it is looked up.
_INSTPRM_PATHS: dict[str, tuple[str, ...]] = {
    "Lam": ("instrument.source.lines.0.wavelength",),
    "Lam1": ("instrument.source.lines.0.wavelength",),
    "Lam2": ("instrument.source.lines.1.wavelength",),
    "I(L2)/I(L1)": ("instrument.source.lines.1.weight",),
    "Zero": ("instrument.zero_shift",),
    "Polariz.": ("instrument.polarization",),
    "SH/L": ("instrument.geometry.axial_sl", "instrument.geometry.axial_hl"),
    **{k: (f"instrument.profile.{k.lower()}",) for k in "UVWXY"},
}


def _instprm_reports(items: dict[str, str], read: list[str],
                     instrument: Instrument, neutron: bool, doublet: bool,
                     diagnostics: list[Diagnostic]) -> None:
    """What this read assumed, and what of the file it did not carry."""
    geometry = instrument.geometry
    # An item the format declares and this file omits: GSAS-II's own header
    # says "do not add/delete items", so a missing one is the file breaking
    # that rule rather than a convention.  Reported rather than refused, and
    # reported because the alternative is a silence becoming a number — the
    # value used is this package's default, and a writer would spell it out.
    declared = INSTPRM_CW_DOUBLET if doublet else INSTPRM_CW_SINGLE
    # Z and Azimuth reach no parameter of rietx, and the reader refuses either
    # away from zero, so an omitted one is no value a default stands in for.
    skip = {"Bank", "Z", "Azimuth"} | ({"Polariz."} if neutron else set())
    # ``Lam`` and ``Lam1`` are two spellings of one item, so a file stating
    # either is not a file missing the other.  Un-skipped, a ``Lam1`` with no
    # ``Lam2`` reported "this file states no Lam, so that came back at this
    # package's own default" about a wavelength read from the file.
    if "Lam" in items:
        skip.add("Lam1")
    elif "Lam1" in items:
        skip.add("Lam")
    absent = [k for k in declared if k not in items and k not in skip]
    if absent:
        diagnostics.append(Diagnostic(
            level="warning", code="GSAS2_INSTPRM_VALUE_DEFAULTED",
            message=(
                f"This file states no {', '.join(absent)}, so "
                f"{'those came' if len(absent) > 1 else 'that came'} back at "
                f"this package's own default."),
            where=[path for k in absent for path in _INSTPRM_PATHS[k]]))
    if geometry.axial_sl.value:
        half = geometry.axial_sl.value
        stated = float(items["SH/L"])      # read above, so it parses
        floored = stated < 0.0
        diagnostics.append(Diagnostic(
            level="info", code="GSAS2_INSTPRM_CONVENTION_ASSUMED",
            message=(
                (f"SH/L = {stated:g} is negative, and GSAS-II draws any value "
                 f"below {INSTPRM_SHL_FLOOR:g} as {INSTPRM_SHL_FLOOR:g}. That "
                 if floored else
                 f"SH/L = {2.0 * half:g} is GSAS-II's combined (S+H)/L. It ")
                + f"was split evenly into axial_sl = axial_hl = {half:g}."
                + ("" if floored else
                   " On broad peaks GSAS-II draws the asymmetry of a ratio up "
                   "to 1.59 times larger.")),
            where=["instrument.geometry.axial_sl",
                   "instrument.geometry.axial_hl"],
            value=half))
    not_read = [k for k in items if k not in read]
    if not_read:
        why = {
            "Bank": "the bank number",
            "Polariz.": ("inert on a neutron bank, since GSAS-II applies it "
                         "to an XC or XB type only and NeutronSource pins "
                         "K = 1"),
            "InstrName": "a name",
            "Diff-type": "not one of the two sample types GSAS-II names",
        }
        clauses = [f"{k} ({why[k]})" if k in why else k for k in not_read]
        diagnostics.append(Diagnostic(
            level="info", code="GSAS2_INSTPRM_FIELD_NOT_READ",
            message=("This file states items the Instrument has no place "
                     "for: " + ", ".join(clauses)),
            where=["instrument"]))


#: A ``Type`` line stating a time-of-flight histogram — the whole of
#: :func:`read_gsas2_instprm`'s dispatch.  ``Type`` is the file's own
#: statement of which quantity it holds, so it is read rather than inferred.
_TOF_TYPE_LINE = re.compile(r"^[^\S\n]*Type\s*:\s*PNT", re.M)


def read_gsas2_instprm(path: str | Path, *, bank: int | None = None,
                       diagnostics: list[Diagnostic] | None = None
                       ) -> Instrument:
    """Read a GSAS-II ``.instprm`` file as a **frozen** ``Instrument``.

    Parameters
    ----------
    path
        The ``.instprm`` file.
    bank
        The number of the bank to read, for a file that holds several. ``None`` reads a
        file's only bank, and is refused when there are more. A time-of-flight file is
        read as one bank and refuses a number.
    diagnostics
        A list that gains a :class:`Diagnostic` for each value assumed and each item
        read and not carried. ``None`` collects none.

    Notes
    -----
    The text half of GSAS-II's pair: a project is the binary ``.gpx``
    :func:`~rietx.read_gsas2_gpx` opens, while a calibration travels as this.
    Like :func:`read_gsas_prm` and :func:`load_instrument_profile` every
    parameter comes back ``vary=False``, because an instrument-parameter file is
    a beamline calibration rather than a starting guess (the module docstring's
    calibrate → freeze → refine-sample workflow).

    **The unit conversion** is one function with the writer
    (:func:`~rietx.io.projects.gsas2.instprm_factor`).  GSAS-II's ``U V W`` are
    the coefficients of a Gaussian *variance* in centidegrees² and this
    package's ``profile.u/v/w`` those of the Gaussian FWHM² in degrees², so
    ``u = U × 8 ln 2 × 1e-4`` (Γ² = 8 ln 2 · σ²); ``X`` and ``Y`` are
    centidegrees of Lorentzian FWHM, a factor 1e2.  ``Zero`` is already in
    degrees, and ``SH/L`` and ``Polariz.`` are ratios.  The same constant
    converts a recipe (:data:`~rietx.io.recipe.GAUSS_CENTIDEG2_TO_DEG2`).

    ``Zero`` is a **constant added to the calculated 2θ**, the same sense
    ``instrument.zero_shift`` has: GSAS-II corrects an observed position as
    ``tth = pos - Zero``.

    Read: ``Type``, the wavelengths and the doublet's intensity ratio,
    ``Polariz.``, ``U V W X Y``, ``SH/L``, ``Zero``, ``Diff-type`` and
    ``Gonio. radius``.  A time-of-flight bank (``Type: PNT``) is read too,
    into an ``Instrument`` whose source is ``kind="neutron_tof"``
    (:func:`rietx.io.instrument_tof.read_tof_instprm` lists its keys):
    one reader dispatching on the file's own ``Type``, since the suffix is the
    same either way.  Refused by name: an energy-dispersive or unknown
    ``Type``; a non-zero ``Z``, which ``ProfileTCHZ`` has no term for; a
    non-zero ``Azimuth``, which changes what ``Polariz.`` means; a negative
    width; and a multi-bank file with no ``bank=`` to select one.

    A constant-wavelength file with no ``Diff-type`` states no geometry, so it
    comes back ``geometry.kind = "unstated"``.  A fit on it applies no geometry
    correction and says so (``GEOMETRY_UNSTATED``).  Set ``geometry.kind`` in
    place, since ``SH/L`` and the radius were read onto that geometry.

    ``bank`` names the bank of a multi-bank file, as ``#Bank n:`` states it.
    ``diagnostics`` collects what the read assumed or could not carry.
    """
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(
            f"{p.name}: is not text this reader can decode as UTF-8, and "
            f"GSAS-II writes an .instprm as plain text.  A binary GSAS-II "
            f"file is the project itself, which read_gsas2_gpx opens: "
            f"{exc}") from exc
    except OSError:
        raise
    if _TOF_TYPE_LINE.search(text):
        # Handed over by path, before the grammar below: that parser was
        # written from GSAS-II's own modules (ATTRIBUTION.md), and the
        # time-of-flight reader is a literature-only build that keeps its own.
        if bank is not None:
            raise ValueError(
                f"{p.name}: states a time-of-flight bank (Type PNT), which is "
                f"read as the file's one bank; bank={bank} selects among the "
                f"banks of a constant-wavelength file")
        from .instrument_tof import read_tof_instprm

        return read_tof_instprm(p, diagnostics=diagnostics)
    try:
        banks = read_instprm(text)
    except ValueError as exc:
        raise ValueError(f"{p.name}: {exc}") from exc
    return _instprm_instrument(_instprm_bank(banks, bank, p).items, p,
                               diagnostics)


def from_instrument_gsas2(instrument: Instrument, *,
                          diagnostics: list[Diagnostic] | None = None) -> str:
    """Serialise ``instrument`` as GSAS-II ``.instprm`` text.

    :func:`read_gsas2_instprm`'s inverse, and the fifth of this package's
    foreign-format writers.  Named as
    :func:`from_instrument` is, with the format appended because both live here:
    a ``.prm`` and an ``.instprm`` are one kind of object under two programs'
    grammars.

    What crosses is what the reader reads back: the wavelengths and the
    doublet's ratio, the polarization, ``profile.u/v/w`` as ``U/V/W`` (÷ 8 ln 2,
    FWHM² → variance, and × 1e4 into centidegrees²) and ``profile.x/y`` as
    ``X/Y`` multiplied back into centidegrees, the axial
    divergence as ``SH/L``, ``zero_shift`` as ``Zero`` in degrees, and the
    geometry as ``Diff-type``.  ``Z`` is written at 0, the identity the reader
    requires it at.

    **The axial pair is merged and the merge is named.**  GSAS-II models one
    ``(S+H)/L`` where this package holds ``axial_sl`` and ``axial_hl``
    separately, so the sum crosses and an uneven split does not — the
    "a field narrower than the model merges, and the group is named" rule of
    ``io/CLAUDE.md`` § Project writers, met here on a value rather than a refine
    flag.

    **Every ``vary`` is dropped**, as :func:`from_instrument` drops them and for
    the same reason: an ``.instprm`` states no refine flags at all, a
    calibration having refined nothing by the time it ships.

    **What no ``.instprm`` states**, for every instrument: the background,
    which belongs to the next measurement, and the geometry beyond its kind,
    radius and ``SH/L`` (the specimen absorption, displacement, transparency
    and capillary offsets).  ``GSAS2_INSTPRM_FIELD_NOT_WRITTEN`` names only
    what this instrument loses by that: a geometry field away from what
    reading back gives, a Voigt shape or an extra component
    (WP-2006 Ruling 9).

    Refused by name: a ``flat_plate_transmission`` or ``unstated`` geometry,
    GSAS-II's ``Diff-type`` naming two sample kinds and neither of those (under
    :func:`write_gsas2_instprm`'s ``strict=False`` an ``unstated`` one leaves the
    item out and is named); more than two
    emission lines; a declared λ/n harmonic, which GSAS-II's constant-wavelength
    model has no term for; and a non-finite value, which ``repr`` spells ``inf``
    and no real program parses.

    **A value the reader refuses is refused here** (WP-2375): a negative W or
    X; an ``x`` and ``y`` whose Lorentzian FWHM X/cosθ + Y·tanθ goes negative
    below 2θ = 180°, which a fit can reach inside the default bounds; an X-ray
    polarization outside [0, 1]; a negative weight on the second line; and a
    negative ``axial_sl + axial_hl``.  Each would otherwise be a file this
    package wrote and does not read back.
    """
    from .projects.export_loss import export_strict, lost

    source, profile, geometry = (instrument.source, instrument.profile,
                                 instrument.geometry)
    neutron = isinstance(source, NeutronSource)
    if geometry.kind == "unstated" and not export_strict():
        lines_stated = 1 if neutron else len(source.lines)
        picked = "bragg_brentano" if lines_stated > 1 else "debye_scherrer"
        lost("the instrument states no geometry",
             where="instrument.geometry.kind",
             message=(f"The instrument states no geometry, so the file has no "
                      f"Diff-type. GSAS-II will read it as "
                      f"{_GEOMETRY_WORDS[picked]}, from the number of "
                      f"wavelengths. Set it there."),
             setting="Geometry",
             instead="GSAS-II reads " + next(
                 k for k, v in INSTPRM_DIFF_TYPES.items() if v == picked))
    elif geometry.kind not in set(INSTPRM_DIFF_TYPES.values()):
        raise ValueError(
            f"this instrument's geometry is {geometry.kind!r}, and GSAS-II's "
            f"Diff-type names two sample kinds: "
            f"{' and '.join(INSTPRM_DIFF_TYPES)}.  Writing one of those would "
            f"hand over a different experiment, and leaving the item out would "
            f"let GSAS-II's own fallback pick one"
            + (".  Set instrument.geometry.kind first"
               if geometry.kind == "unstated" else ""))
    if neutron:
        if source.harmonics:
            raise ValueError(
                f"this source declares {len(source.harmonics)} harmonic "
                f"line(s), and a GSAS-II constant-wavelength bank states one "
                f"wavelength with no lambda/n term.  Dropping them would hand "
                f"back an instrument with a different spectrum under a file "
                f"that looks complete")
        lines = [(source.wavelength, None)]
    else:
        if len(source.lines) > 2:
            raise ValueError(
                f"this source states {len(source.lines)} emission lines and a "
                f"constant-wavelength bank holds two, Lam1 and Lam2.  "
                f"Dropping the rest would hand back an instrument with a "
                f"different spectrum under a file that looks complete")
        lines = [(line.wavelength, line.weight) for line in source.lines]
    _refuse_widths_the_reader_refuses(profile, "read_gsas2_instprm")
    shl = geometry.axial_sl.value + geometry.axial_hl.value
    # The reader's own schema ranges (_instprm_instrument): Polariz. in [0, 1]
    # on an X-ray bank, I(L2)/I(L1) and each half of SH/L at or above zero.
    # NaN fails none of these and is refused by name in value() below.
    for what, number, low, high in (
            ("source.polarization",
             math.nan if neutron else source.polarization.value, 0.0, 1.0),
            ("source.lines.1.weight",
             lines[1][1].value if len(lines) == 2 else math.nan, 0.0, math.inf),
            ("geometry.axial_sl + axial_hl", shl, 0.0, math.inf)):
        if number < low or number > high:
            raise ValueError(
                f"instrument.{what} is {number!r}, and read_gsas2_instprm "
                f"holds it to [{low:g}, {high:g}] on the way in.  Writing it "
                f"would leave a file this package does not read back.  Bring "
                f"the value inside that range, or keep it as it stands with "
                f"save_instrument_profile, which stores the bounds too")

    def value(number: float, what: str) -> str:
        """One item's value, spelled as the number's own ``repr``.

        A token format has no field to spend, so the shortest string that
        reads back as this double is exactly right and nothing narrows
        (``io/CLAUDE.md`` § Project writers).  Non-finite is refused here
        rather than written: ``repr`` spells it ``inf`` and no real program
        parses that.
        """
        if not math.isfinite(number):
            raise ValueError(
                f"{what} is {number!r}, and a file states numbers a program "
                f"can read: repr spells this 'inf' or 'nan' and GSAS-II's "
                f"reader floats every value it can")
        return repr(float(number))

    def centidegrees(letter: str, param) -> str:
        factor = instprm_factor(letter)
        return value(param.value * factor, f"profile.{letter.lower()}")

    stated: dict[str, str] = {
        "Type": "PNC" if neutron else "PXC",
        "Zero": value(instrument.zero_shift.value, "zero_shift"),
        "Polariz.": (_INSTPRM_NEUTRON_POLARIZATION if neutron
                     else value(source.polarization.value,
                                "source.polarization")),
        "Z": "0.0",
        "SH/L": value(shl, "geometry.axial_sl + axial_hl"),
        "Azimuth": "0.0",
        "Bank": "1.0",
    }
    if len(lines) == 1:
        stated["Lam"] = value(lines[0][0].value, "source wavelength")
    else:
        stated["Lam1"] = value(lines[0][0].value, "source.lines.0.wavelength")
        stated["Lam2"] = value(lines[1][0].value, "source.lines.1.wavelength")
        stated["I(L2)/I(L1)"] = value(lines[1][1].value,
                                      "source.lines.1.weight")
    for letter, attr in (("U", "u"), ("V", "v"), ("W", "w"),
                         ("X", "x"), ("Y", "y")):
        stated[letter] = centidegrees(letter, getattr(profile, attr))

    # Ordered by the format's own key list rather than by the order this
    # function happened to build them in: the tuples are the specification's,
    # and a second statement of the order here would be a second grammar.
    keys = INSTPRM_CW_DOUBLET if len(lines) == 2 else INSTPRM_CW_SINGLE
    items = {k: stated[k] for k in keys}
    if geometry.kind != "unstated":
        items["Diff-type"] = next(k for k, v in INSTPRM_DIFF_TYPES.items()
                                  if v == geometry.kind)
    if geometry.goniometer_radius_mm is not None:
        # GSAS-II writes the space and reads the key with every space stripped,
        # so this item is written `Gonio. radius` and read `Gonio.radius`.
        items["Gonio. radius"] = value(geometry.goniometer_radius_mm,
                                       "geometry.goniometer_radius_mm")

    if diagnostics is not None:
        _instprm_write_reports(instrument, shl, diagnostics)
    return write_instprm(items)


def _peak_equation_clauses(instrument: Instrument) -> list[str]:
    """What a ``.prm`` or an ``.instprm`` says of each equation it leaves out."""
    from .projects.export_loss import peak_equations

    return [f"The {words} was not written, since the file has no term for one."
            for _, words in peak_equations(instrument=instrument)]


def _record_not_written(instrument: Instrument, *, background: bool = False) -> None:
    """The export dialog's lines for what a ``.prm`` or an ``.instprm`` does
    not state (WP-2378): each setting in use, one line each, in the order the
    writer's message names them.  ``background``: the file has no background
    item (an ``.instprm``; a ``.prm`` has none to lose, as it never holds one).
    """
    from ..help import _setting_words
    from .projects.export_loss import PEAK_EQUATION, peak_equations, record
    geometry, profile = instrument.geometry, instrument.profile
    if background and instrument.background is not None:
        record("instrument.background", "Background")
    absorbing = (geometry.kind == "flat_plate_transmission"
                 or bool(geometry.mu_r) or geometry.mu_t is not None
                 or geometry.thickness_mm is not None
                 or (geometry.kind == "debye_scherrer"
                     and geometry.capillary_radius_mm is not None))
    if absorbing:
        record("instrument.geometry", "Absorption correction")
    if geometry.divergence_slit == "automatic":
        record("instrument.geometry.divergence_slit", "Automatic divergence slit")
    for name in ("sample_displacement", "sample_transparency"):
        p = getattr(geometry, name)
        if p.value != 0.0 or p.vary:
            record(f"instrument.geometry.{name}",
                   _setting_words([f"instrument.geometry.{name}"]))
    if profile.shape != "tchz_pv":
        # `_SHAPE_WORDS` has one shape besides the TCHZ pseudo-Voigt
        record("instrument.profile.shape", "Exact Voigt peak shape", "widths only")
    if box_in_use(profile):
        record("instrument.profile.box_a", "Monochromator box")
    if tail_in_use(instrument):
        record("instrument.profile.tail_extent", "Peak tail")
    if _chosen_dispersion(instrument.source) is not None:
        record("instrument.source.dispersion", "Anomalous dispersion")
    for path, _ in peak_equations(instrument=instrument):
        record(path, PEAK_EQUATION)
    if instrument.extra_components:
        record("instrument.extra_components", "Extra background peaks")
    if any(p.vary for p in _iter_parameters(instrument)):
        record("instrument", "Refine flags")


def _instprm_write_reports(instrument: Instrument, shl: float,
                           diagnostics: list[Diagnostic]) -> None:
    """What this instrument carries that an ``.instprm`` cannot state."""
    from .projects.export_loss import record
    geometry, profile = instrument.geometry, instrument.profile
    if geometry.axial_sl.value != geometry.axial_hl.value:
        record(["instrument.geometry.axial_sl", "instrument.geometry.axial_hl"],
               "Axial divergence", "as one SH/L")
        diagnostics.append(Diagnostic(
            level="warning", code="GSAS2_INSTPRM_VALUE_MERGED",
            message=(
                f"Axial divergence S/L = {geometry.axial_sl.value:g} and H/L = "
                f"{geometry.axial_hl.value:g} were written as one SH/L = "
                f"{shl:g}. Reading this file back gives {0.5 * shl:g} for "
                f"each."),
            where=["instrument.geometry.axial_sl",
                   "instrument.geometry.axial_hl"],
            value=shl))
    if shl < INSTPRM_SHL_FLOOR:
        record("instrument.geometry.axial_sl", "Axial divergence",
               f"floored at {INSTPRM_SHL_FLOOR} by GSAS-II")
        diagnostics.append(Diagnostic(
            level="info", code="GSAS2_INSTPRM_VALUE_FLOORED",
            message=(
                f"SH/L = {shl:g} was written as it stands, and GSAS-II floors "
                f"it at {INSTPRM_SHL_FLOOR} when it evaluates a profile."),
            where=["instrument.geometry.axial_sl"],
            value=shl))
    _record_not_written(instrument, background=True)
    clauses = []
    unwritten = _unwritten_geometry(geometry)
    if unwritten:
        clauses.append(
            f"The file cannot state {', '.join(unwritten)}. Reading it back "
            f"gives {'that' if len(unwritten) == 1 else 'those'} at the default.")
    if profile.shape != "tchz_pv":
        clauses.append(
            f"The peak shape is {_SHAPE_WORDS[profile.shape]}. An .instprm cannot state "
            f"it, so the widths were written and the shape model was not.")
    if box_in_use(profile):
        clauses.append(
            "The monochromator box has no .instprm item, so it was not "
            "written.")
    if tail_in_use(instrument):
        clauses.append(
            "The peak tail has no .instprm item, so it was not written.")
    if (chosen := _chosen_dispersion(instrument.source)) is not None:
        clauses.append(f"The file cannot state {chosen}. Set them in the project.")
    clauses += _peak_equation_clauses(instrument)
    if instrument.extra_components:
        clauses.append(
            f"{len(instrument.extra_components)} extra component(s) were not "
            f"written.")
    if clauses:
        diagnostics.append(Diagnostic(
            level="warning", code="GSAS2_INSTPRM_FIELD_NOT_WRITTEN",
            message="The .instprm omits part of the instrument. " + " ".join(clauses),
            where=["instrument"]))


def write_gsas2_instprm(instrument: Instrument, path: str | Path, *,
                        diagnostics: list[Diagnostic] | None = None,
                        strict: bool = True) -> None:
    """Write ``instrument`` to ``path`` as a GSAS-II ``.instprm``.

    Parameters
    ----------
    instrument
        The instrument to write. The wavelengths, polarization, peak widths, axial
        divergence, zero shift and geometry are what a ``.instprm`` holds. The
        background is not. A time-of-flight bank is refused.
    path
        The file to write. An existing one is overwritten.
    diagnostics
        A list that gains a :class:`Diagnostic` naming what the file leaves out or
        states differently. ``None`` collects none.
    strict
        ``True`` raises on an instrument whose geometry is unstated. ``False``
        writes it with no ``Diff-type`` item, which GSAS-II fills in from the
        number of wavelengths, and names the omission in ``diagnostics=``
        (``EXPORT_SETTING_CHANGED``), which it then requires. Every other
        refusal of the writer stands.

    Notes
    -----
    UTF-8, which is what GSAS-II writes and what :func:`read_gsas2_instprm`
    decodes.  See :func:`from_instrument_gsas2` for what crosses and what does
    not.

    The names ``strict`` and ``EXPORT_SETTING_CHANGED`` are provisional
    (WP-2378).
    """
    from ..schemas.pattern import require_two_theta
    from .projects.export_loss import policy

    require_two_theta(None, "write_gsas2_instprm()", instrument=instrument)
    with policy(strict, diagnostics):
        text = from_instrument_gsas2(instrument, diagnostics=diagnostics)
    Path(path).write_text(text, encoding="utf-8")
