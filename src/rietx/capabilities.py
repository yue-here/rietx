"""What this build of rietx can do, as data (WP-1007).

One call a client makes once, so it never has to guess: which backends exist and
which are *installed*, which solvers and plan presets are registered, which
intensity modes and anodes are known, what ``read_pattern`` actually opens, and
which of the seven versioned contracts it is talking to.

**Every arm is quoted from the live registry, never restated.** The lesson is
measured rather than stylistic: the fourth backend name arrived two days after
the third (WP-0408), and a hand-written list would have been wrong for those two
days while looking authoritative. ``tests/test_capabilities.py`` fails if a
member of ``BACKEND_NAMES``, ``SOLVERS``, ``PLAN_PRESETS``, ``Mode``, the anode
table or ``PATTERN_FORMATS`` is missing from its arm — the registry-membership
meta-test WP-0602 wrote for the JSON tool schema, which outlived it (that
schema and its module went in WP-1303; this call is what a client asks now).

The same rule shapes :attr:`Capabilities.features`: each flag is a **derived
predicate** — a schema field's presence, a top-level export's existence — and not
a literal ``True``. A literal is a claim that cannot rot loudly; a derivation
either keeps telling the truth or stops importing.  **But a derived flag rots
too, and it rots silently** (WP-1037): ``features["indexing"]`` asked
``hasattr(rx, "index")`` from the day it was written, while the export that
landed (WP-1024) is ``index_pattern`` — so the flag read ``False`` for the whole
life of the feature, and its test asserted the same ``hasattr`` and could never
fail.  The repair is to make the *name* data: :data:`_SURFACE_FLAGS` pairs each
flag with the export it claims, ``_features()`` derives the flags from that one
table, and the meta-test checks every name in it against ``rietx.__all__`` —
an authority the predicate itself never consults, which is what a tautology
lacks.
"""

from __future__ import annotations

import dataclasses
import importlib.util
from typing import get_args

from pydantic import Field

from .backend.api import (
    BACKEND_NAMES,
    BACKEND_REQUIRES,
    EXPERIMENTAL_BACKENDS,
    backend_dtype_note,
)

# The anode and Kβ tables are module-private by history (several tests import
# them the same way), and are quoted rather than copied: the registry meta-test
# fails loudly if either name moves, which is the property that matters — see the
# module docstring on derivation over restatement.
from .background.diagnostics import _KBETA
from .crystallography.magnetic.scattering import MAGNETIC_SOURCE_KINDS
from .crystallography.standards import standards
from .history.events import EVENT_SCHEMA_VERSION

# The plans arm iterates PLAN_INFO, not PLAN_PRESETS: the two are held in
# bijection by tests/test_params_surface.py, so quoting the one that carries the
# four facts a chooser needs keeps the arm complete without a second assertion
# about the same pair (WP-1007's inherited note from WP-1004).  The search
# presets follow the identical pattern one registry over (WP-1042, bijection
# held by tests/test_indexing_scheduler.py).
from .indexing.engines import (
    CENTRINGS,
    DEFAULT_SEARCH_PRESET,
    SEARCH_PRESET_INFO,
    SEARCH_PRESETS,
    SYSTEM_ORDER,
    engine_descriptions,
)
from .io.projects import PROJECT_FORMATS
from .io.readers import PATTERN_FORMATS, READER_OPTIONS
from .model.forward_tof import CompiledTOFModel
from .optimize.least_squares import SOLVERS
from .optimize.qpa import LINEAR_ATTENUATION_BY_SOURCE
from .params.expression import GRAMMAR_VERSION as EXPRESSION_GRAMMAR_VERSION
from .refine import _VERSION
from .report.schemas import THRESHOLDS_VERSION
from .schemas.common import SCHEMA_VERSION, Base, Mode
from .schemas.indexing import INDEXING_THRESHOLDS_VERSION, SHIFT_TEMPLATES
from .schemas.instrument import _KA_DOUBLETS, _RADIATIONS
from .schemas.project import PROJECT_FORMAT_VERSION
from .strategy.staged import PLAN_INFO


class BackendCapability(Base):
    """A Jacobian backend, and whether this machine can actually run it."""

    name: str
    #: is its optional dependency importable *here* — the question a GUI's
    #: backend menu needs answered, which the registry alone cannot answer
    available: bool
    #: kept for validation and future work, not for production refinements
    #: (torch is an order of magnitude slower than the analytic numpy path and
    #: MPS two — see docs/milestones/v0.4.md)
    experimental: bool
    #: the distribution to install, or ``None`` when always available
    requires: str | None
    #: precision this backend computes at, for ``Provenance.dtype``
    dtype: str


class PlanCapability(Base):
    """A staged-plan preset with the four facts a chooser needs (``PLAN_INFO``)."""

    name: str
    title: str
    description: str
    modes: list[Mode]
    when_to_use: str


class SearchPresetCapability(Base):
    """An indexing search preset (WP-1042): the ceiling and the measured cost.

    ``total_budget_seconds`` is the whole-run ceiling the preset fills in
    (``None`` = unbounded — ``estimate_ceiling`` is then the worst-case
    arithmetic); ``typical_seconds`` is the **measured** range over the
    known-cell corpus, which is a different kind of number and says so by
    being a range.
    """

    name: str
    title: str
    description: str
    when_to_use: str
    default: bool
    total_budget_seconds: float | None
    typical_seconds: tuple[float, float]


class EngineCapability(Base):
    """An indexing search engine, with the one-line description registration
    carries (WP-1045) — quoted so a client's engine checkboxes and the agent
    schema cannot name different sets."""

    name: str
    description: str


class AnodeCapability(Base):
    """A laboratory anode this package knows the emission wavelengths of."""

    name: str
    wavelengths: list[float]
    #: ``True`` for the ``"CuKa1"``-style entries: an incident-side
    #: monochromator has removed Kα2, so there is one line rather than two
    kalpha1_only: bool
    #: Kβ1,3 for the contamination check, or ``None`` when untabulated.  Not a
    #: modelled emission line: a beam that carries Kβ declares it as an
    #: ``EmissionLine`` of its own.
    kbeta: float | None


class StandardCapability(Base):
    """A certified standard :meth:`rietx.Structure.from_standard` builds."""

    #: what ``from_standard`` takes, the certificate's own name
    name: str
    material: str
    formula: str
    space_group: str
    #: certified length in Å and its uncertainty as the certificate states it,
    #: per free cell axis (``a``, and ``c`` where the symmetry frees it)
    cell: dict[str, tuple[float, float]]
    #: what that uncertainty is: an expanded one (k = 2), or an older
    #: certificate's 95 % interval without systematic error
    uncertainty: str
    #: the temperature the cell is certified at (°C); no fit corrects for it
    temperature_c: float
    #: the use NIST states for the material
    stated_use: str
    #: what the certificate says of the powder's own size and strain
    own_width: str
    #: the certificate's issue date (ISO) and where it was read
    issued: str
    certificate: str
    #: where the atomic coordinates come from: no certificate states them
    coordinates: str


class RadiationCapability(Base):
    """One kind of source this build can refine against, and what differs.

    Not a feature flag, because "neutron: true" answers no question a caller
    has.  What a caller needs is which discriminator value to write and what
    changes underneath it, since the *shape* of a source differs between the
    two: an X-ray source carries an emission-line list and a dispersion
    channel, a neutron source carries one wavelength and neither.
    """

    #: the ``kind`` discriminator, written verbatim into ``Instrument.source``
    kind: str
    title: str
    #: what does the scattering, and therefore whether the amplitude falls off
    #: with Q — the single physical difference the rest follows from
    scatterer: str
    #: ``True`` where the source carries a ``Dispersion`` channel.  Derived
    #: from the class, never asserted: f′/f″ is an X-ray core-level effect, and
    #: a neutron source has no field for it to be set on
    anomalous_dispersion: bool
    #: how many emission lines the source can carry.  ``None`` is unbounded —
    #: an anode with a Kα doublet declares its own list, and a source that can
    #: declare λ/n harmonics grows its spectrum the same way, so this stopped
    #: being 1 for neutrons the moment harmonics landed.  1 means the spectrum
    #: is one wavelength and can be nothing else.
    max_emission_lines: int | None
    #: ``True`` where the Lorentz-polarisation K is refinable.  For neutrons it
    #: is pinned at 1, which collapses the factor to the bare Lorentz factor
    polarization_refinable: bool
    #: ``True`` where the source accepts declared λ/n monochromator harmonics.
    #: Read off ``Source.harmonics_supported`` — the same attribute the schema's
    #: own refusal reads — so this cannot claim a support the validator denies.
    #: False for X-rays, where one shared f′/f″ cannot serve λ and λ/n.
    harmonic_contamination: bool
    #: ``True`` where a pattern of this radiation carries the magnetic
    #: structure factor of a phase that declares a moment (WP-1327).  Read off
    #: ``crystallography.magnetic.scattering.MAGNETIC_SOURCE_KINDS``, the table
    #: ``model.forward.magnetic_wanted`` dispatches on, so it cannot claim a
    #: term the forward model does not build
    magnetic_scattering: bool
    #: ``True`` where a fit turns a declared capillary radius or flat-plate
    #: thickness into an estimated µR or µt from the composition, when
    #: ``Geometry.mu_r``/``mu_t`` is left unset (X-ray µR since WP-0501 and µt
    #: since WP-0508, constant-wavelength neutron since WP-1132).  Derived from
    #: the two dispatches that make the estimate, so a source kind joining
    #: either flips its own flag: membership in
    #: ``optimize.qpa.LINEAR_ATTENUATION_BY_SOURCE`` for a constant-wavelength
    #: source, and the time-of-flight arm ``compile_tof_model`` builds, read
    #: off ``model.forward_tof.CompiledTOFModel``.  A time-of-flight fit
    #: estimates a capillary's µR only, as µR(λ) per reflection, and takes no
    #: explicit ``mu_r`` or ``mu_t``.  ``False`` means the fit does not
    #: estimate µR or µt and says so; an explicit ``mu_r``/``mu_t`` is still
    #: honoured on a constant-wavelength source.
    #: ``True`` is not a promise for every specimen, since the estimate still
    #: declines for an absorption edge, an untabulated species or a resonant
    #: neutron absorber
    absorption_estimable: bool


class ReaderCapability(Base):
    """A pattern format, how it is recognised, and where its σ comes from."""

    name: str
    title: str
    extensions: list[str]
    sniff: str
    sigma: str
    #: reader keywords a caller may need to supply *and* record — ``block`` for
    #: pdCIF, because the same file reads as a different pattern without it.
    #: Names only; what each one *means* is :class:`ReaderOptionCapability`,
    #: which is build-wide rather than per format
    options: list[str]
    #: set when this entry is a format the build **recognises in order to
    #: decline** — a ``.dif`` peak list is not a profile — carrying why.  A
    #: client reads it to tell "we can open this" from "we know what this is
    #: and it is the wrong kind of file", which are different answers
    refuses: str | None = None
    #: whether this build can read the format *here* — ``False`` when the
    #: optional dependency it needs does not import (WP-1316).  The entry is
    #: still listed, because the file is still recognised and refused by name
    available: bool = True
    #: the module the format needs beyond the base install, or ``None``
    requires: str | None = None


class ProjectFormatCapability(Base):
    """A foreign *refinement* format this build reads, and what it carries.

    Separate from :class:`ReaderCapability` because the question is different.
    ``reader_formats`` answers "what pattern can I open"; this answers "someone
    handed me another program's refinement — can I read it, and what will I
    get".  Two registries, two arms, and the membership meta-test applies to
    each: a member of ``PROJECT_FORMATS`` missing from here fails.

    ``carries`` is the honest alternative to a union answer whose optional
    fields a client has to guess about.  The reader returns the format's own
    model rather than a common shape with blanks, so this says in words what
    each format's model holds beyond a structure, and a client reads it before
    reading the model rather than reading ``None`` and guessing.
    """

    name: str
    title: str
    extensions: list[str]
    sniff: str
    #: what the file carries beyond a structure, in words
    carries: list[str]
    #: ``"build"`` or ``"both"`` — where this format's repairs are
    #: reported, so a caller knows which call to hand its diagnostics list to.
    #: A real per-format difference: a ``.pcr``'s repairs happen while
    #: converting codewords, a ``.inp``'s both while parsing and while building
    reports_at: str
    #: the top-level verb that writes this format (``"write_topas_inp"``), or
    #: ``None`` where this build has no writer for it (WP-1118).  The **name**
    #: rather than a flag, so a client learns what to call; ``None`` rather than
    #: ``False``, so an unwired format does not answer a question nobody asked
    #: (WP-1076).  Quoted from ``ProjectFormat.write.__name__`` and meta-tested
    #: against ``rietx.__all__``, which is ``_SURFACE_FLAGS``' rule — a declared
    #: name drifts from its export in silence otherwise
    writes: str | None = None


class ReaderOptionCapability(Base):
    """One reader keyword in the build's vocabulary, and what it does.

    Separate from :class:`ReaderCapability` because the vocabulary is shared:
    ``scan`` means the same thing in five formats, and a client rendering a
    control for it should not have to pick which format's copy of the prose to
    quote.  ``ReaderCapability.options`` names the subset each format honours.
    """

    name: str
    #: ``"str"`` or ``"int"`` — a form needs to know which control to draw, and
    #: a project records every option as a string, so someone must coerce
    kind: str
    help: str


class Capabilities(Base):
    """The whole answer.  JSON-serialisable; WP-1008 serves it verbatim."""

    package_version: str
    #: the seven versioned contracts a client can be talking to, all live values.
    #: The count moved from four to five when WP-1009 added the text document,
    #: which is the argument for putting them here rather than in prose: a client
    #: reads the arm, not a paragraph that has to be remembered — and from five
    #: to six when WP-1003's review found the indexing thresholds riding on
    #: every ``IndexingResult`` without being quoted here.
    schema_version: str
    report_thresholds_version: str
    event_schema_version: str
    project_format_version: str
    #: ``rxt N`` — the line-oriented project document (WP-1009).  A client that
    #: offers a text pane needs it *before* fetching a document
    textdoc_format_version: str
    #: gates/vocabulary contract of the indexing answer (caveat and grade
    #: vocabularies, gate thresholds) — ``schemas.indexing``'s peer of
    #: ``report_thresholds_version``, stamped on every ``IndexingResult``
    indexing_thresholds_version: str
    #: the grammar a parametric equation is written in (WP-1964,
    #: ``params.expression``): a stored expression is read under it
    expression_grammar_version: str

    backends: list[BackendCapability] = Field(default_factory=list)
    solvers: list[str] = Field(default_factory=list)
    plans: list[PlanCapability] = Field(default_factory=list)
    search_presets: list[SearchPresetCapability] = Field(default_factory=list)
    #: the indexing control vocabularies (WP-1045), quoted from the live
    #: registries so the GUI form, the agent schema and ``SearchSpec`` cannot
    #: disagree about what may be asked for
    indexing_engines: list[EngineCapability] = Field(default_factory=list)
    #: the structure-solution engines (#562 S2b), quoted from the live
    #: registry, as the indexing ones are
    solve_engines: list[EngineCapability] = Field(default_factory=list)
    #: ``SYSTEM_ORDER`` verbatim — the order *is* information (cheapest first)
    crystal_systems: list[str] = Field(default_factory=list)
    #: Bravais centrings a search tries by default in each system,
    #: ``engines.CENTRINGS`` verbatim.  A caller may ask for monoclinic A and I
    #: and orthorhombic A and B too (``engines.ASKABLE_CENTRINGS``)
    centrings: dict[str, list[str]] = Field(default_factory=dict)
    shift_templates: list[str] = Field(default_factory=list)
    modes: list[Mode] = Field(default_factory=list)
    #: the source kinds ``Instrument.source`` discriminates on, derived from the
    #: union itself.  ``anodes`` below is a *sub*-vocabulary of the X-ray entry
    #: and says nothing about the others, which is why both arms are here
    radiations: list[RadiationCapability] = Field(default_factory=list)
    #: the ``kind`` discriminators of ``Instrument.extra_components``'s union
    #: (WP-1102), derived from the union itself the way ``radiations`` is.  The
    #: ``extra_components`` feature flag says the seam exists; this says which
    #: members this build has, which is the question a client asking "can I
    #: declare a hump here" is actually asking.  A member added without a row
    #: here is impossible, since the row is read off the union.
    extra_component_kinds: list[str] = Field(default_factory=list)
    anodes: list[AnodeCapability] = Field(default_factory=list)
    standards: list[StandardCapability] = Field(default_factory=list)
    reader_formats: list[ReaderCapability] = Field(default_factory=list)
    #: the foreign *refinement* formats ``read_project_model`` opens (WP-1118).
    #: A second arm rather than an entry in ``reader_formats`` because the
    #: answer's shape differs: a project reader returns a whole solved model,
    #: not a ``PatternData``, and nothing re-opens one through a ``DataRef``
    project_formats: list[ProjectFormatCapability] = Field(default_factory=list)
    #: every keyword ``read_pattern`` accepts, across all formats — the
    #: allowlist itself, so a client renders a control per option rather than
    #: keeping a second copy of the vocabulary
    reader_options: list[ReaderOptionCapability] = Field(default_factory=list)
    features: dict[str, bool] = Field(default_factory=dict)
    #: Why the compiled kernels did not load here (WP-1940), or ``None`` when
    #: they did.  ``features["compiled_kernels"]`` is the flag; this is the
    #: reason, read from ``model.compiled.unavailable()``, so a client asking
    #: why a build is slow can say what to install.
    compiled_kernels_unavailable: str | None = None
    #: Absolute path of the agent skill this build carries (WP-1304), or
    #: ``None`` where neither the wheel's copy nor a repository tree is present.
    #: A *path* rather than the text: the skill is ~156 kB across nine files and
    #: a harness wants to point at the directory, not to be handed it — and this
    #: call is the one place a client already asks "what does this build have?".
    skill_path: str | None = None


def capabilities() -> Capabilities:
    """Everything this build can do.  The module docstring says what each field means."""
    # Local, and not for cost: ``rietx.gui`` imports the session, which imports
    # this module, so a top-level import here would be a cycle.  By call time the
    # package is initialised and the constant is reachable — still quoted from
    # where it is defined, never copied.
    from .gui.textdoc import FORMAT_VERSION as TEXTDOC_FORMAT_VERSION
    from .model import compiled
    from .skill import skill_path
    from .solve.engines import engine_descriptions as solve_engine_descriptions

    _skill = skill_path()

    return Capabilities(
        skill_path=str(_skill) if _skill is not None else None,
        package_version=_VERSION,
        schema_version=SCHEMA_VERSION,
        report_thresholds_version=THRESHOLDS_VERSION,
        event_schema_version=EVENT_SCHEMA_VERSION,
        project_format_version=PROJECT_FORMAT_VERSION,
        textdoc_format_version=TEXTDOC_FORMAT_VERSION,
        indexing_thresholds_version=INDEXING_THRESHOLDS_VERSION,
        expression_grammar_version=EXPRESSION_GRAMMAR_VERSION,
        backends=[_backend(name) for name in BACKEND_NAMES],
        solvers=list(SOLVERS),
        plans=[PlanCapability(name=name, title=info.title,
                              description=info.description,
                              modes=list(info.modes),
                              when_to_use=info.when_to_use)
               for name, info in sorted(PLAN_INFO.items())],
        search_presets=[
            SearchPresetCapability(
                name=name, title=info.title, description=info.description,
                when_to_use=info.when_to_use,
                default=name == DEFAULT_SEARCH_PRESET,
                total_budget_seconds=SEARCH_PRESETS[name],
                typical_seconds=info.typical_seconds)
            for name, info in sorted(SEARCH_PRESET_INFO.items())],
        indexing_engines=[
            EngineCapability(name=name, description=desc)
            for name, desc in sorted(engine_descriptions().items())],
        solve_engines=[EngineCapability(name=name, description=desc)
                       for name, desc in solve_engine_descriptions().items()],
        crystal_systems=list(SYSTEM_ORDER),
        centrings={system: list(letters)
                   for system, letters in CENTRINGS.items()},
        shift_templates=list(SHIFT_TEMPLATES),
        modes=list(get_args(Mode)),
        radiations=[_radiation(cls) for cls in _source_classes()],
        extra_component_kinds=_extra_component_kinds(),
        anodes=[_anode(name) for name in sorted(_RADIATIONS)],
        standards=[StandardCapability(name=name, **{
            f: entry[f] for f in StandardCapability.model_fields if f != "name"})
            for name, entry in standards().items()],
        reader_formats=[
            ReaderCapability(name=f.name, title=f.title,
                             extensions=list(f.extensions), sniff=f.sniff,
                             sigma=f.sigma, options=list(f.options),
                             refuses=f.refuses,
                             available=_importable(f.requires),
                             requires=f.requires)
            for f in PATTERN_FORMATS],
        project_formats=[
            ProjectFormatCapability(name=f.name, title=f.title,
                                    extensions=list(f.extensions), sniff=f.sniff,
                                    carries=list(f.carries),
                                    reports_at=f.reports_at,
                                    writes=None if f.write is None else f.write.__name__)
            for f in PROJECT_FORMATS],
        reader_options=[
            ReaderOptionCapability(name=o.name, kind=o.kind, help=o.help)
            for _, o in sorted(READER_OPTIONS.items())],
        features=_features(),
        compiled_kernels_unavailable=compiled.unavailable(),
    )


def _importable(module: str | None) -> bool:
    """Whether ``module`` would import here, without importing it.  ``None``
    needs nothing.  A module set to ``None`` in ``sys.modules`` (how an import
    is blocked) gets ``None`` back from ``find_spec`` and counts as absent; a
    spec lookup that raises counts as absent too."""
    if module is None:
        return True
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


def _backend(name: str) -> BackendCapability:
    requires = BACKEND_REQUIRES.get(name)
    return BackendCapability(
        name=name,
        available=requires is None or importlib.util.find_spec(requires) is not None,
        experimental=name in EXPERIMENTAL_BACKENDS,
        requires=requires,
        dtype=backend_dtype_note(name),
    )


#: What is physically different about each radiation, one line each.  Prose
#: only — every *derivable* field of :class:`RadiationCapability` is read off
#: the class below, so a new source kind with no entry here still appears in the
#: arm (titled by its own discriminator) rather than being silently absent.
_RADIATION_NOTES: dict[str, tuple[str, str]] = {
    "xray_cw": ("Constant-wavelength X-ray",
                "the electron density, so f falls off with Q"),
    "neutron_cw": ("Constant-wavelength neutron",
                   "the nucleus, a point scatterer, so b is independent of Q"),
    # What a client reads to decide whether to hand the build a bank, so it
    # may not overstate the answer: one bank refines, several refine as one
    # joint residual (T-5), and Le Bail and Pawley on a bank are not written.
    "neutron_tof": ("Neutron time-of-flight",
                    "the nucleus, as for CW neutron — but the bank sees the "
                    "whole moderator spectrum and separates reflections by "
                    "arrival time, so the abscissa is a flight time in µs and "
                    "the forward model is the flight-time one: positions from "
                    "the bank's DIFC/DIFA/TZERO/DIFB, a back-to-back "
                    "exponential profile, the bank's own d⁴·sinθ Lorentz "
                    "factor, the incident spectrum and the channel width per "
                    "channel. Rietveld refinement of one bank against a "
                    "structure, with the phase's own size and microstrain; "
                    "JointRefinement fits several banks, or a bank beside a "
                    "constant-wavelength scan, as one residual. Le Bail and "
                    "Pawley extraction on a bank are not written"),
}


def _source_classes() -> list[type]:
    """The ``Instrument.source`` union, in declaration order.

    Read off the annotation rather than listed, so a source kind added to the
    union cannot be missing from the arm — the ``_SURFACE_FLAGS`` lesson
    (WP-1037) applied to a vocabulary instead of a flag.  A single class, before
    a second radiation existed, is not a union and is handled as one member.
    """
    from .schemas.instrument import Instrument

    annotation = Instrument.model_fields["source"].annotation
    members = get_args(annotation)
    return list(members) if members else [annotation]


def _extra_component_kinds() -> list[str]:
    """The ``kind`` discriminators of the ``ExtraComponent`` union (WP-1102).

    Read off the field's annotation for the same reason ``_source_classes``
    is: a member added to the union cannot then be missing from the arm.  The
    union is a single class while it has one member, which
    ``get_args`` reports as no members — handled here exactly as the source
    union's one-member era was, rather than by special-casing the count.
    """
    from .schemas.instrument import Instrument

    annotation = Instrument.model_fields["extra_components"].annotation
    (element,) = get_args(annotation)          # list[ExtraComponent]
    members = get_args(element) or (element,)
    return [get_args(m.model_fields["kind"].annotation)[0] for m in members]


def _radiation(cls: type) -> RadiationCapability:
    kind = get_args(cls.model_fields["kind"].annotation)[0]
    title, scatterer = _RADIATION_NOTES.get(kind, (kind, "undocumented"))
    lines_field = cls.model_fields.get("lines")
    # Not "does the class have a harmonics field" — both source classes do, so
    # that predicate would report X-ray support the validator refuses.  The
    # class attribute is the one authority for the answer and
    # ``check_harmonics`` reads the same one.
    harmonics = bool(getattr(cls, "harmonics_supported", False))
    return RadiationCapability(
        kind=kind,
        title=title,
        scatterer=scatterer,
        # all derived predicates, never literals: a source that grows a
        # dispersion channel flips its own flag
        anomalous_dispersion="dispersion" in cls.model_fields,
        # a declared spectrum *or* a harmonic declaration lifts the cap: a
        # single-wavelength source that can carry λ/n is not a one-line source.
        # So does a *continuum*: a white beam has no line list to declare and
        # would otherwise report 1 — "the spectrum is one wavelength and can be
        # nothing else" — which is the one statement a derived predicate must
        # not make about a time-of-flight bank.
        max_emission_lines=None if (lines_field is not None or harmonics
                                    or getattr(cls, "continuous_spectrum",
                                               False)) else 1,
        polarization_refinable="polarization" in cls.model_fields,
        harmonic_contamination=harmonics,
        magnetic_scattering=kind in MAGNETIC_SOURCE_KINDS,
        absorption_estimable=(kind in LINEAR_ATTENUATION_BY_SOURCE
                              or _tof_estimates_absorption(kind)),
    )


def _tof_estimates_absorption(kind: str) -> bool:
    """Whether ``kind`` is the time-of-flight arm, which estimates µR(λ).

    ``compile_tof_model`` turns a declared capillary radius into µR(λ) = a·λ + b
    from the composition and stores it on ``CompiledTOFModel.absorption_terms``,
    outside ``LINEAR_ATTENUATION_BY_SOURCE``, because a bank has no single µ.
    Both halves are read off the TOF module's own class, the kind it compiles
    and the field it carries the estimate in, rather than a literal kind.
    """
    return (kind == CompiledTOFModel.source_kind
            and "absorption_terms" in {
                f.name for f in dataclasses.fields(CompiledTOFModel)})


def _anode(name: str) -> AnodeCapability:
    lines = _RADIATIONS[name]
    doublet = name if name in _KA_DOUBLETS else name[:-1]
    return AnodeCapability(
        name=name,
        wavelengths=list(lines),
        kalpha1_only=name not in _KA_DOUBLETS,
        kbeta=_KBETA.get(doublet),
    )


#: Entry-point-shaped feature flags: flag → the top-level export whose existence
#: it reports.  One table, two consumers — ``_features()`` derives the flags from
#: it, and ``tests/test_capabilities.py`` checks every name in it against
#: ``rietx.__all__`` — because the two halves of a derived predicate (the name
#: asked about and the name that exists) can otherwise drift with the guarding
#: test asserting the same ``hasattr``, which is how ``indexing`` stayed
#: ``False`` from the day the feature shipped (see the module docstring).
_SURFACE_FLAGS: dict[str, str] = {
    "joint_refinement": "refine_joint",
    "sequential_series": "refine_sequential",
    "project_container": "Project",
    "background_estimation": "auto_background",
    "pattern_diagnostics": "diagnose",
    "peak_picking": "pick_peaks",
    "peak_fitting": "fit_peaks",
    "indexing": "index_pattern",
    # run control (WP-1006): a client that cannot cancel must not offer to
    "cancellation": "CancelToken",
    # the PowderLine interchange format (WP-1306).  Deliberately here and not
    # in ``reader_formats``: that arm answers "what can ``read_pattern``
    # open", and a recipe is a whole refinement rather than a pattern, so it
    # is a *feature* of the build and not a pattern format.
    "powderline_recipe": "read_recipe",
    # magnetic structure *determination* (M-9), which ``magnetic_moments``
    # does not answer: that flag says a stated moment model is expressible and
    # refinable, this one says the package will go from a nuclear fit with
    # unexplained intensity to a ranked list of candidate structures on its
    # own.  A client offering "solve" as a button needs the second.
    "magnetic_determination": "solve_magnetic",
    # foreign refinement files (WP-1118).  The flag reports the *front door*,
    # not a format: which formats there are is ``project_formats``, and a build
    # that grows one should not need this flag edited.
    "project_readers": "read_project_model",
}


def _features() -> dict[str, bool]:
    """Feature flags, every one of them derived (see the module docstring).

    The schema-shaped ones ask the model whether it has the field, so a
    correction that is removed or renamed cannot leave a flag behind claiming
    it; the surface-shaped ones ask the package for the export
    :data:`_SURFACE_FLAGS` names, so a flag flips on its own when its entry
    point lands — provided the name is right, which is the meta-test's job.
    """
    import inspect

    import rietx as rx

    from .model import compiled
    from .refine import Refinement
    from .schemas.instrument import Geometry, Instrument, Source
    from .schemas.structure import Atom, Phase, Structure

    return {
        # corrections and model extensions, asked of the schemas
        "anisotropic_adp": "aniso" in Atom.model_fields,
        "preferred_orientation": "preferred_orientation" in Phase.model_fields,
        "spherical_harmonics_texture": "texture" in Phase.model_fields,
        "stephens_strain": "microstrain" in Phase.model_fields,
        "primary_extinction": "extinction" in Phase.model_fields,
        "restraints": "restraints" in Phase.model_fields,
        # an equation over a reflection on a width, position or intensity
        # (WP-2107): both levels, since a calibration curve is the
        # instrument's and an hkl term the phase's
        "peak_equations": ("peak_equations" in Phase.model_fields
                           and "peak_equations" in Instrument.model_fields),
        # a table of one variable a peak equation calls by name (WP-2155),
        # held at both levels like the equations
        "peak_equation_tables": ("tables" in Phase.model_fields
                                 and "tables" in Instrument.model_fields),
        # a commensurate propagation vector, hence satellites at G ± k
        # (WP-1326).  Derived from the field, so it flips on its own
        # exactly as the rest of this arm does.
        "satellites": "propagation_vector" in Phase.model_fields,
        # a magnetic moment on a site under a magnetic space group, refined
        # against a neutron pattern (WP-1327).  Derived from the fields, like
        # every flag here: the two together are what makes a moment model
        # expressible at all, and either alone is not.  Which *radiations* carry
        # the term is reported per source kind, as
        # ``RadiationCapability.magnetic_scattering``, rather than as a second
        # flag here.
        "magnetic_moments": ("magnetic_symmetry" in Phase.model_fields
                             and "moment" in Atom.model_fields),
        # whether a magCIF reads and writes — the interchange half (WP-1328),
        # which `magnetic_moments` does not answer: a build could carry the
        # model and not the format.  Derived from the reader's own signature
        # rather than from a module's existence, so it flips if the arm is
        # removed and not merely if a file is renamed.
        "magnetic_interchange": "moment_ions" in inspect.signature(
            Structure.from_cif).parameters,
        "surface_roughness": "surface_roughness" in Geometry.model_fields,
        "capillary_absorption": "mu_r" in Geometry.model_fields,
        "flat_plate_absorption": "mu_t" in Geometry.model_fields,
        "automatic_divergence_slit": "divergence_slit" in Geometry.model_fields,
        "beam_overspill": "specimen_length_mm" in Geometry.model_fields,
        "anomalous_dispersion": "dispersion" in Source.model_fields,
        # the additive component seam (WP-1102).  Schema-shaped rather than
        # surface-shaped because the seam is a *field*, not an export: a client
        # asks whether this build takes declared extra components at all, and
        # ``extra_component_kinds`` below says which members it has — one flag
        # for "is the seam here", a vocabulary for "what can go in it", the
        # ``radiations`` split one rank down.
        "extra_components": "extra_components" in Instrument.model_fields,
        # …and whether dispersion is ON unless declined, which moved in WP-1001
        # and is the one default whose position changes published numbers.  Read
        # off the field rather than by constructing a Source, which would need
        # arguments and could run validators — a capability query must not.
        "anomalous_dispersion_default_on": Source.model_fields["dispersion"]
        .get_default(call_default_factory=True) is not None,
        # execution, asked of the tier itself (WP-1115, WP-1940).  Two flags
        # because they answer different questions and can disagree.  The first
        # is whether the ``rietx-kernels`` wheel loaded here: it is a required
        # dependency, but a ``--no-deps`` or distro install can lack it, and a
        # wheel of another interface is declined.  The second is whether the
        # next residual will use the kernels, which ``RIETX_COMPILED=0``
        # decides.  ``Capabilities.compiled_kernels_unavailable`` says why the
        # first is false.  A switch forced on over a wheel that did not load
        # still runs numpy, so the second needs the first (WP-1521).
        "compiled_kernels": compiled.available(),
        "compiled_kernels_active": compiled.enabled() and compiled.available(),
        # delivery (WP-1058): whether a fit can hand back the report at every
        # stage boundary as well as at the end.  Asked of the keyword that
        # turns it on, because the envelope whose field this used to read was
        # deleted in WP-1303 and ``Refinement.fit`` is where the feature now
        # lives — a signature is as derived as a ``model_fields`` lookup and
        # stops importing the same way if the keyword is renamed
        "report_trajectory": "stage_reports" in inspect.signature(
            Refinement.fit).parameters,
        # entry points, asked of the package through the one table the
        # meta-test also reads
        **{flag: hasattr(rx, name) for flag, name in _SURFACE_FLAGS.items()},
    }
