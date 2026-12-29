"""Example projects, shipped in the wheel (WP-1204).

A new user's first problem is not the refinement; it is having nothing to
refine.  So the GUI's empty state offers a short list of real specimens, each
one click from an open project, and this module is what stands behind that
click: a data directory inside the package, and a build that is a plain
:meth:`Project.create` with the standard's own protocol.

**The protocol is quoted, never restated.**  Each example *is* an entry in
:data:`rietx.viz.compare.STANDARDS` — the same registry the settings-comparison
UI ranks corrections on, pinned field by field against the acceptance suites by
``tests/test_compare_ui.py``.  So an example's model, limits and excluded
regions are the ones the suite measures, and there is no second copy to drift.
What this module adds is a sentence for a person who has not refined anything
yet, which is a different reader from the one comparing corrections.

**The plan is not quoted.**  A shipped example stores none, as a new project
does, so it opens on the package's default preset under that preset's name.  A
standard's plan is its suite's own list of stages and matches no preset, so the
window called it "this project's plan" on the first open of a project nobody
had planned (WP-2341, the maintainer, 2026-12-23).

**The list is derived from what shipped.**  :func:`list_examples` is
``STANDARDS`` filtered by :meth:`Standard.available` against
:func:`examples_dir`, so adding a file to the package data adds an example and
removing one removes it — there is no hand-written list to fall out of step
with the directory.  Which standards ship is a *licensing* question and not a
size one: the IUCr CPD round-robin patterns carry no explicit licence (see
``tests/data/README.md``) and are already kept out of the sdist, so the four
pure-phase standards built on them cannot ship here either.  Everything below
is APS, NIST or COD material.

**A series example is downloaded, and declared here** (:data:`SERIES`,
WP-2433).  ``STANDARDS`` holds one pattern an entry, so a set of patterns has a
declaration of its own.  Its files come through :func:`fetch` on the first
build, so a 7 MB ramp costs the wheel nothing.  The build saves the patterns
and their temperatures in the project's ``series/`` folder
(:mod:`rietx.gui.series_store`), as the GUI saves a series a person staged.  It
also stores a plan, the preset made for a series, and the window calls it by
that preset's name.

**Nothing here fits anything.**  A build writes a project at its starting
values; the refinement is the user's first click, not ours.

**A file a guide needs but no shipped example uses is fetched, not shipped**
(:func:`fetch`, WP-1986).  The 11-BM silicon scan and its empty capillary are
3 MB the wheel would carry for two manual pages, so each is downloaded on
first use from the repository at a pinned commit and checked against its
sha256.  The test suite fills the cache from ``tests/data/`` and never reaches
the network.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from ._about import DATA_PACKAGE, PROJECT_SUFFIX, REPO_URL

if TYPE_CHECKING:  # pragma: no cover - import cost, not behaviour
    from .project import Project
    from .schemas.instrument import Instrument
    from .schemas.structure import Structure

#: One line for someone who has not refined anything yet: what the specimen is,
#: and what opening it teaches.  Deliberately *not* ``Standard.description``,
#: which is written for a reader comparing corrections ("watch the displacement
#: parameters, not Rwp") and answers a question a first-time user has not asked
#: yet.  Keyed by standard, and ``tests/test_example_projects.py`` fails on a
#: key that is not a shipped standard or a shipped standard with no key, so the
#: two cannot drift apart in either direction.
#:
#: **A standard can be worth shipping and wrong to offer here.**  SRM 660c is
#: the package's absolute cell anchor and stays a ``STANDARDS`` entry and an
#: acceptance suite, but it is not an example: NIST step-scanned only the 24
#: windows containing peaks, so 39 % of its 20.3-150.9° span is measured and
#: the rest is not there at all.  That is normal for a certification
#: measurement and reads as broken data to someone meeting the package for the
#: first time.  An example is what a stranger opens with no provenance to go
#: on, so the bar is higher than "a good dataset".
DESCRIPTIONS: dict[str, str] = {
    "fap": (
        "Fluorapatite from the GSAS-II tutorial, on a lab Cu Kα doublet: an "
        "ordinary powder pattern from an ordinary diffractometer. Seven atomic "
        "sites with real positional freedom, which is where a refinement "
        "starts to need a plan rather than a button. The reference values come "
        "from GSAS's own converged fit of the same file."),
    "nac": (
        "A synchrotron capillary pattern from APS 11-BM: Na₂Ca₃Al₂F₁₄ with a "
        "fluorite impurity. Two phases, very sharp peaks and a short "
        "wavelength — open this one to see what a phase you did not ask for "
        "looks like in the difference curve."),
    "cucr2o4": (
        "A series: 17 patterns of CuCr₂O₄ from 6.8 to 288.7 K in a cryostat at "
        "APS 11-BM, with CuO as the second phase. The crystal is orthorhombic "
        "when cold and becomes tetragonal near 130 K, so b and c meet as it "
        "warms. Choose Series from the workflow menu and run it to see where. "
        "The structures are the GSAS-II tutorial's starting models. Its Uiso "
        "for oxygen is negative, so oxygen starts at a Biso of 0.3 Å² here. "
        "The first open downloads 7 MB."),
}


@dataclass(frozen=True)
class ExampleInfo:
    """One example, as a client lists it."""

    #: the standard's key, and the argument :func:`build_example` takes
    name: str
    title: str
    description: str
    #: total size of this example's input files, on disk or as downloaded.  A
    #: build copies the patterns into the project, so this is roughly what one
    #: costs.
    bytes: int


def examples_dir() -> Path:
    """The packaged input files.

    A real filesystem path rather than a ``Traversable``: the readers and
    :func:`~rietx.crystallography.cif.structure_from_cif` open files by path,
    and every install that carries this package also carries compiled
    extensions (rietx-kernels, gemmi), so it is never imported from a zip.
    """
    from importlib import resources

    return Path(str(resources.files(DATA_PACKAGE))) / "examples"


def _standards():
    """The shipped subset of the comparison registry, in its order."""
    from .viz.compare import STANDARDS

    root = examples_dir()
    return [s for s in STANDARDS if s.available(root)]


def list_examples() -> list[ExampleInfo]:
    """Every example: the ones this build carries, then the ones it downloads."""
    root = examples_dir()
    return [ExampleInfo(
        name=s.key, title=s.title, description=DESCRIPTIONS[s.key],
        bytes=sum((root / f).stat().st_size for f in s.files))
        for s in _standards()] + [ExampleInfo(
            name=s.key, title=s.title, description=DESCRIPTIONS[s.key],
            bytes=s.bytes) for s in SERIES]


def build_example(name: str, into: str | Path) -> "Project":
    """Create ``<into>/<name>.rex`` from the example's inputs, and open it.

    ``into`` is the *parent* directory; the project is named after the example,
    so two builds into the same place collide rather than overwriting — which
    is :meth:`Project.create`'s refusal, with its own remedy in it.

    The reader call travels with the pattern.  ``Standard.reader_options`` is
    passed rather than left to the default, because a pdCIF carrying a
    ``_meas`` and a ``_calc`` block is a different pattern depending on
    ``block``, and the project records which one was read.

    A series example (``"cucr2o4"``) downloads its files the first time, about
    7 MB, and raises :class:`OSError` saying how to fetch one by hand when it
    cannot.  Its project is on the series' first pattern, and the GUI's Series
    panel opens with the whole list.  In Python, the patterns are in the
    project's ``series/data`` folder.
    """
    from .project import Project

    for series in SERIES:
        if series.key == name:
            return _build_series(series, Path(into) / f"{name}{PROJECT_SUFFIX}")

    root = examples_dir()
    for std in _standards():
        if std.key == name:
            break
    else:
        raise KeyError(
            f"unknown example {name!r}; this build carries "
            f"{[e.name for e in list_examples()]}")

    inputs = std.build(root)
    return Project.create(
        Path(into) / f"{name}{PROJECT_SUFFIX}",
        pattern=root / std.pattern,
        structure=inputs.structure, instrument=inputs.instrument,
        two_theta_limits=inputs.two_theta_limits,
        excluded_regions=list(inputs.data.excluded_regions) or None,
        reader_options=dict(std.reader_options) or None)


@dataclass(frozen=True)
class RemoteFile:
    """A data file fetched on first use rather than shipped (WP-1986)."""

    #: of the bytes as published, checked on every download and every cache hit
    sha256: str
    #: what the file holds and who measured it
    description: str
    #: why it may be redistributed, as ``tests/data/README.md`` states it
    licence: str


#: The repository commit the files are fetched from.  A commit and never a
#: branch, so the bytes behind each URL cannot change under the hashes below.
REMOTE_COMMIT = "223d44ff64d87c708e3c66876baffc2dd150dd9e"

_APS_STANDARD = ("APS 11-BM's published standard-reference scan, a U.S. "
                 "Government work, publicly distributed")

#: The notice the GSAS-II licence asks each copy of the tutorial files to carry.
_GSAS2_NOTICE = "gsas2_tutorials_LICENSE"
_GSAS2 = ("GSAS-II Open Source License (UChicago Argonne): royalty-free use and "
          f"redistribution with the notice, {_GSAS2_NOTICE}")

_CUCR2O4 = "seqrefine_cucr2o4"
#: The CuCr₂O₄ ramp: each scan, the temperature in K its header states and the
#: sha256 of its file, coldest first (``tests/data/README.md`` § WP-2003 series
#: family B).
_CUCR2O4_SCANS: tuple[tuple[str, float, str], ...] = (
    ("OH_00", 6.778,
     "99b269c7c136ac7e175ecc250eaf3d5913bea335cca12ee180102ad082c979a4"),
    ("OH_04", 16.702,
     "c0425923eb0e26cd3c9d28da0ed95f38103ff6ed3426751dcc17ec1a41bfee21"),
    ("OH_09", 46.97,
     "7ce62cac596b33f16941523de6ced9399a79b9d6e2c902fddfdf7eedb92ef75d"),
    ("OH_14", 75.42,
     "f609fdd8b736bbbabf721a07bc97dc79c967e5fd56c616f53419bd30fb38345a"),
    ("OH_19", 98.89,
     "73f4fac7da75e8ff6b86a97f20877b5fde46ba9d314b22c92506b143e728d794"),
    ("OH_22", 111.43,
     "d910c697066b697268cea05494e1f4f37fbcebd2b2e0e11ba51e1c7e296254d0"),
    ("OH_24", 122.73,
     "0e4a3933e460134846a5f76da49d39203680351c5f3bb6612fa0538c73f6d77a"),
    ("OH_26", 134.02,
     "d7e18d7f2f380ce766a5cc6e5b81e4d53ed76e6d0bf28b4164e1d2dde356d0c3"),
    ("OH_28", 145.47,
     "a9891f7a2ed4b00d55fb26396b1b8c1916b572a859936e5b308c88e8f6384ce2"),
    ("OH_30", 156.9,
     "947a64d706fffa1a72db3ba90def59f76d43b95dc9b7c3d64bf98b1e82637ae1"),
    ("OH_32", 168.43,
     "855ee6daf5365074943782420d469a9baca4060be4dc5bea05a33b918c89222c"),
    ("OH_35", 185.67,
     "2501da0196e31eaf6833c5c3fe54912ba6c39a5e3b6985282f069e333d997b44"),
    ("OH_38", 203.0,
     "78400e3744b1d76a089e7cba06b55077098bae6e7a2575be092f7e1a23cc835d"),
    ("OH_41", 220.3,
     "d8a799118bc04bd250f0e1e2c5296dcefa61f657898ec896a6c0b83ee43699cf"),
    ("OH_45", 243.4,
     "7a1dfbced2a5099eb8c0340fa6e41c551a466c0469d1ad79659c895b08ffdda5"),
    ("OH_49", 266.9,
     "cbb729d73645ef004e96639ce186dbf2d7b39d26fa14562e9c414bff2a98b00d"),
    ("OH_53", 288.7,
     "960671e175830c6c46fd9e2d254d80c03bdfea2bc3c84e93540a2de035dd0f65"),
)

#: Files the wheel does not carry, for two guides and the series example.  They
#: live in the repository's ``tests/data/``, whose README holds their provenance.
REMOTE_FILES: dict[str, RemoteFile] = {
    "11BM_Si640c.xy": RemoteFile(
        sha256="a10f555ed01e10f488eaaf5b7a22500dde1fe9b21dceb5429f4c0eb771621578",
        description=("NIST SRM 640c silicon in a Kapton capillary, APS 11-BM run "
                     "4918, 25 Feb 2010, λ 0.412359 Å, 1.996-49.995° 2θ"),
        licence=_APS_STANDARD),
    "11BM_Kapton.xy": RemoteFile(
        sha256="5f313c296f7efdf3c7150124604c0796451582c7b10342cfeadc1f34ea0d4e49",
        description=("the same Kapton capillary scanned empty, APS 11-BM run "
                     "4736, 11 Feb 2010, λ 0.412225 Å, 0.500-49.996° 2θ"),
        licence=_APS_STANDARD),
    **{f"{_CUCR2O4}/{scan}.fxye": RemoteFile(
        sha256=sha256,
        description=(f"CuCr₂O₄ with CuO at {kelvin:g} K, APS 11-BM, 25 Apr 2011, "
                     "λ 0.413263 Å, 0.500-26.096° 2θ, from the GSAS-II SeqRefine "
                     "tutorial"),
        licence=_GSAS2) for scan, kelvin, sha256 in _CUCR2O4_SCANS},
    f"{_CUCR2O4}/OH_00.prm": RemoteFile(
        sha256="2ab05eebadbdc382495ea1fb87333c46e36da385595d64099bf66665a0ed11db",
        description="the ramp's GSAS instrument file, one for all 17 patterns",
        licence=_GSAS2),
    f"{_CUCR2O4}/CuCr2O4.cif": RemoteFile(
        sha256="f459c16f6d2cbc788e172dd20530115dc16b2e13984f4523ed4bd907008f5c41",
        description="the tutorial's starting model of CuCr₂O₄, in F d d d",
        licence=_GSAS2),
    f"{_CUCR2O4}/CuO.cif": RemoteFile(
        sha256="bf4d157c15775a4bdcb116751a0e1ae8976bb81f68cad41c6e732f30d11ead27",
        description="the tutorial's starting model of CuO, in C 1 2/c 1",
        licence=_GSAS2),
    _GSAS2_NOTICE: RemoteFile(
        sha256="eb80a17984592b28cd7624238a93abc3dfd6f7cb27233a88ba3bbf5448e947c2",
        description="the GSAS-II licence, kept with the tutorial files",
        licence="the licence's own text"),
}


def fetch(name: str) -> Path:
    """The local path of a :data:`REMOTE_FILES` entry, downloaded on first use.

    The copy is kept under the per-user state directory (``~/.rietx/data``,
    moved by ``$RIETX_STATE_DIR``), and its sha256 is checked before the path
    is returned, so a truncated or altered copy is fetched again rather than
    read.  A failed download raises :class:`OSError` naming the URL and the
    path to save the file at by hand, the route for a machine with no network.
    """
    import hashlib
    import http.client
    import os
    import tempfile
    import urllib.request

    from .viz.theme import state_dir

    if name not in REMOTE_FILES:
        raise KeyError(f"unknown data file {name!r}; fetch() knows "
                       f"{sorted(REMOTE_FILES)}")
    want = REMOTE_FILES[name].sha256
    path = state_dir() / "data" / name
    if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == want:
        return path

    raw = REPO_URL.replace("github.com", "raw.githubusercontent.com")
    url = f"{raw}/{REMOTE_COMMIT}/tests/data/{name}"
    try:
        with urllib.request.urlopen(url, timeout=60) as response:
            body = response.read()
    # IncompleteRead, a connection dropped mid-body, is an HTTPException and
    # not an OSError, and is as much a failed download as a refused one.
    except (OSError, http.client.HTTPException) as exc:
        raise OSError(f"could not download {name} from {url} ({exc}). Download "
                      f"it by another route and save it as {path}.") from exc
    got = hashlib.sha256(body).hexdigest()
    if got != want:
        raise OSError(f"{name} from {url} has sha256 {got[:12]}, not {want[:12]}, "
                      "so it is not the published file. Nothing was saved.")
    path.parent.mkdir(parents=True, exist_ok=True)
    # A partial file of its own per call: two processes fetching at once must
    # not install each other's half-written bytes under the checked name.
    fd, partial = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".",
                                   suffix=".part")
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(body)
        os.replace(partial, path)
    except BaseException:
        Path(partial).unlink(missing_ok=True)
        raise
    return path


@dataclass(frozen=True)
class SeriesExample:
    """A series example: its patterns, their coordinate and its models."""

    key: str
    title: str
    #: each pattern as :func:`fetch` names it, with its coordinate, in order
    patterns: tuple[tuple[str, float], ...]
    x_label: str
    #: the preset the project stores
    plan: str
    #: the licence notice, copied into the project beside the files it covers
    notice: str
    #: total size of the files the first build downloads
    bytes: int
    #: the starting structure and instrument, from the fetched files
    models: Callable[[], tuple[Structure, Instrument]]


def _cucr2o4_models() -> tuple[Structure, Instrument]:
    """The tutorial's starting models and instrument, made ready to refine.

    Three changes to the files, as ``tests/test_series_preset_ramp.py`` makes
    them.  An oxygen whose stated Uiso is negative starts at a Biso of 0.3 Å².
    The geometry is 11-BM's capillary, which a ``.prm`` does not state.  The
    background has eight Chebyshev terms.
    """
    from .crystallography.cif import structure_from_cif
    from .io.instrument_profile import read_gsas_prm
    from .schemas.instrument import BackgroundChebyshev

    structure = structure_from_cif(fetch(f"{_CUCR2O4}/CuCr2O4.cif"))
    structure.phases += structure_from_cif(fetch(f"{_CUCR2O4}/CuO.cif")).phases
    for phase, name, scale in zip(structure.phases, ("CuCr2O4", "CuO"), (1.0, 0.05),
                                  strict=True):
        phase.name, phase.scale.value = name, scale
        for atom in phase.atoms:
            if atom.biso.value <= 0.0:
                atom.biso.value = 0.3
    instrument = read_gsas_prm(fetch(f"{_CUCR2O4}/OH_00.prm"))
    instrument.geometry.kind = "debye_scherrer"
    instrument.background = BackgroundChebyshev.with_terms(8)
    return structure, instrument


#: The series examples, in the order the list shows them.
SERIES: tuple[SeriesExample, ...] = (
    SeriesExample(
        key="cucr2o4",
        title="APS 11-BM — CuCr₂O₄ + CuO (17 temperatures, 6.8 to 288.7 K)",
        patterns=tuple((f"{_CUCR2O4}/{scan}.fxye", kelvin)
                       for scan, kelvin, _ in _CUCR2O4_SCANS),
        x_label="Temperature (K)",
        # The default preset frees no width for the specimen, and above the
        # transition it reads the missing width as b and c 0.003 Å apart
        # (WP-2433 § What was measured).
        plan="series_sample_refine",
        notice=_GSAS2_NOTICE, bytes=7143936, models=_cucr2o4_models),
)


def _fetch_inputs(name: str) -> None:
    """Download what a build of ``name`` needs and this machine lacks.

    For a caller about to delete a copy it will rebuild.  A shipped example
    needs nothing.
    """
    for series in SERIES:
        if series.key == name:
            for file, _ in series.patterns:
                fetch(file)
            fetch(series.notice)
            series.models()


def _build_series(series: SeriesExample, root: Path) -> Project:
    """Create the project at ``root`` on the first pattern, its series saved.

    Every file is fetched before the project is made, so a download that fails
    leaves nothing behind.  A failure after that removes the project, which
    would otherwise open as one pattern with no series.
    """
    import shutil

    from .gui import series as gui_series
    from .gui import series_store
    from .io.readers import read_pattern
    from .project import Project, _data_ref

    paths = [fetch(name) for name, _ in series.patterns]
    notice = fetch(series.notice)
    structure, instrument = series.models()
    project = Project.create(root, pattern=paths[0], structure=structure,
                             instrument=instrument, plan=series.plan)
    try:
        shutil.copyfile(notice, root / notice.name)
        reader, options = project.data_ref.reader, dict(project.data_ref.options)
        refs = [_data_ref(path, read_pattern(path), reader, options) for path in paths]
        stored = series_store.store_files(
            root, [(path, path.name, ref.sha256)
                   for path, ref in zip(paths, refs, strict=True)])
        series_store.write_setup(root, series_store.SeriesDoc(
            members=[series_store.StoredMember(
                label=path.stem, x=x, data=ref.model_copy(update={"filename": filename}))
                for path, (_, x), ref, filename in zip(
                    paths, series.patterns, refs, stored, strict=True)],
            **{**gui_series.DEFAULTS, "x_label": series.x_label}))
    except BaseException:
        shutil.rmtree(root, ignore_errors=True)
        raise
    return project
