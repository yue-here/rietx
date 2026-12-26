"""A series saved with its project: the ``series/`` folder (WP-2376).

The maintainer ruled the layout on 2026-12-17 (WP-2376, option B)::

    my_ramp.rex/
        project.json            unchanged, and still format 1.7
        series/
            series.json         the list and the walk's settings for the next run
            data/               each member's file, byte for byte
            answer/             the last run, replaced whole by the next
                run.json        what that run used
                result.json     the reported walk's SeriesResult
                result.backward.json   the reverse walk's, when it went both ways
                history/        the library's per-pattern logs, its own layout

Four rules carry it.

**One authority per fact.**  ``series.json`` says what the next run will use
and ``run.json`` what the last one used, the split ``project.json`` makes
against a history node.  "Changed since this run" is their comparison
(:func:`rietx.gui.series.walk_key`).  The curves are stored nowhere (the maintainer's ruling
of 2026-12-16, "save without curves"): a pattern's are recomputed from its
history log by ``refine.replay``.

**A crash leaves the previous state whole.**  Each document is replaced through
a temporary file and ``os.replace``.  A run's answer is built in ``answer.new``
and swapped in only once ``run.json``, written last, is there.  The swap moves
``answer`` to ``answer.old`` first, and :func:`read_answer` puts that back when
it finds the swap half done.  A member file is copied under a hidden name and
renamed, so a file named by a document is always whole.

**The bytes are the contract.**  A member is named by the project's own
:class:`~rietx.schemas.project.DataRef`: its filename under ``series/``, the
sha256 of its bytes, the fingerprint of its parsed numbers and the reader call.
The sha256 is checked here when the folder is read.  The fingerprint needs the
file parsed, so the session checks it on the member's first read.  A file of
several scans is stored once and named by several members, ``options`` telling
them apart (WP-2243 Q12).  A file keeps its own name, numbered on a clash, and
is stored once per distinct sha256.

**An older rietx opens the project.**  ``Project.open`` never looks in
``series/``, so the single-pattern work opens and the series is not shown.  A
build meeting a ``series.json`` of a major version it does not read opens the rest of the
project, refuses the series naming both versions, and refuses to write over it
(:class:`StoredSeriesRefused`'s ``foreign``).
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path

from pydantic import ValidationError

from .. import runs
from ..history.tree import RefinementTree
from ..schemas.common import Base, Mode
from ..schemas.plan import PlanSpec
from ..schemas.project import DataRef
from ..schemas.sequential import SeriesResult
from ..sequential import RUNGS

SERIES_DIR = "series"
SERIES_FILE = "series.json"
DATA_DIR = "data"
ANSWER_DIR = "answer"
RUN_FILE = "run.json"
RESULT_FILE = "result.json"
BACKWARD_FILE = "result.backward.json"
HISTORY_DIR = "history"
#: the answer being written, and the one being replaced, during a swap
_NEW = ANSWER_DIR + ".new"
_OLD = ANSWER_DIR + ".old"

#: Any change a consumer could observe bumps the last component by one, and
#: its note here says what changed (WP-1117).  A build refuses a stored
#: series of another major version and leaves it on disk untouched.
#: "1": WP-2376's layout, as the maintainer ruled it on 2026-12-17.
#: "2": a carried or held path, and one in the plan of ``run.json``, names its
#: atom by label (WP-2140).  Major, since a build before labels would carry
#: nothing.  A "1" document is still read, its ``format_version`` as stored, and
#: the session reads its paths onto labels (``GuiSession._series_restore``).
SERIES_FORMAT_VERSION = "2"
#: The major version whose paths count atoms by their place.
COUNTING = "1"


class StoredSeriesRefused(ValueError):
    """The saved series does not read in this build.

    The message is one short sentence saying why, about "it": the saved
    series, or the last run's answer in it.  The session puts it between
    "could not be read" and what was left open (``GuiSession._series_restore``;
    Yue's ruling of 2026-12-17 on short sentences).

    ``foreign`` marks a document of another major version.  Such a series is
    another build's, so this one writes nothing over it.  Any other refusal
    (a member file changed or missing, a document that does not validate)
    leaves the series to be replaced by the next one staged.
    """

    def __init__(self, message: str, *, foreign: bool = False) -> None:
        super().__init__(message)
        self.foreign = foreign


class StoredMember(Base):
    """One member of a saved series: its name, its coordinate and its file."""

    label: str
    #: the series coordinate, or ``None`` where the pattern index is the axis
    x: float | None
    #: ``filename`` is relative to the ``series/`` folder, ``data/<name>``
    data: DataRef


class SeriesDoc(Base):
    """``series.json``: the list and the walk's settings for the next run."""

    format_version: str = SERIES_FORMAT_VERSION
    members: list[StoredMember]
    x_label: str
    carry: list[str]
    refit: str
    direction: str
    held: list[str]


class RunDoc(SeriesDoc):
    """``run.json``: what the last run used, the list and walk as it ran plus
    the project protocol it was fitted under."""

    plan: PlanSpec
    mode: Mode
    two_theta_limits: tuple[float, float] | None
    #: the project's excluded regions when the run started.  A replay reads
    #: each member with these, never the document's regions now, since the
    #: fit's channels were these
    excluded_regions: list[tuple[float, float]]
    #: whether the walk's first pattern started from the First fit's models
    #: (WP-2243 task 9), which the record's cold rung alone does not say
    first_fit: bool


def series_dir(root: str | Path) -> Path:
    """The ``series/`` folder of the project at ``root``."""
    return Path(root) / SERIES_DIR


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _replace_text(path: Path, text: str) -> None:
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(text, encoding="utf-8")
    runs._replace(tmp, path)   # a crash leaves the previous document, not half of one


def _load(path: Path, model: type[Base]):
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except OSError:
        raise StoredSeriesRefused(f"Its file {path.name} could not be opened.") from None
    except ValueError:
        raise StoredSeriesRefused(f"Its file {path.name} is damaged.") from None
    version = str(raw.get("format_version", "")) if isinstance(raw, dict) else ""
    major, ours = version.split(".")[0], SERIES_FORMAT_VERSION.split(".")[0]
    if major not in (COUNTING, ours):
        # each case in its own words, and no format number on screen (Yue,
        # 2026-12-17); a missing or unparsable version is a damaged file
        newer = major.isdigit() and int(major) > int(ours)
        older = major.isdigit() and int(major) < int(ours)
        raise StoredSeriesRefused(
            "A newer version of rietx wrote it." if newer
            else "An older version of rietx wrote it." if older
            else f"Its file {path.name} is damaged.", foreign=True)
    try:
        return model.model_validate(raw)
    except ValidationError:
        raise StoredSeriesRefused(
            f"Its file {path.name} does not match this version of rietx.") from None


def member_path(root: str | Path, member: StoredMember) -> Path:
    """Where a member's file sits, refused outside ``series/data/``.

    The filename comes from a document a person can edit, so it is checked
    by containment, never trusted (gui/CLAUDE.md § Server and wire).
    """
    data = (series_dir(root) / DATA_DIR).resolve()
    path = (series_dir(root) / member.data.filename).resolve()
    if path.parent != data:
        raise StoredSeriesRefused(
            f"It names the pattern file {member.data.filename} outside its folder.")
    return path


def _check_files(root: str | Path, members: list[StoredMember]) -> None:
    """Refuse a member whose file is missing or whose bytes have changed."""
    seen: dict[Path, str] = {}
    for member in members:
        path = member_path(root, member)
        if not path.is_file():
            raise StoredSeriesRefused(
                f"Its pattern file {Path(member.data.filename).name} is missing.")
        if path not in seen:
            seen[path] = _sha256(path)
        if seen[path] != member.data.sha256:
            raise StoredSeriesRefused(
                f"Its pattern file {Path(member.data.filename).name} has changed since the save.")


# ----------------------------------------------------------------------
# the list
# ----------------------------------------------------------------------
def read_setup(root: str | Path) -> SeriesDoc | None:
    """``series.json``, its member files checked, or ``None`` when none was saved."""
    path = series_dir(root) / SERIES_FILE
    if not path.is_file():
        return None
    doc = _load(path, SeriesDoc)
    _check_files(root, doc.members)
    return doc


def foreign_version(root: str | Path) -> bool:
    """Whether a document under ``series/`` is another major version's,
    which this build must not write over."""
    for path in (series_dir(root) / SERIES_FILE,
                 series_dir(root) / ANSWER_DIR / RUN_FILE):
        if path.is_file():
            try:
                _load(path, SeriesDoc if path.name == SERIES_FILE else RunDoc)
            except StoredSeriesRefused as exc:
                if exc.foreign:
                    return True
    return False


def _named(root: Path) -> dict[str, str]:
    """``sha256 → filename`` for every file the saved documents name and hold."""
    out: dict[str, str] = {}
    for path, model in ((series_dir(root) / SERIES_FILE, SeriesDoc),
                        (series_dir(root) / ANSWER_DIR / RUN_FILE, RunDoc)):
        if not path.is_file():
            continue
        try:
            doc = _load(path, model)
        except StoredSeriesRefused:
            continue
        for m in doc.members:
            if (series_dir(root) / m.data.filename).is_file():
                out.setdefault(m.data.sha256, m.data.filename)
    return out


def store_files(root: str | Path, files: list[tuple[Path, str, str]]) -> list[str]:
    """Copy each ``(source, filename, sha256)`` into ``series/data/``, byte
    for byte, and return the name each is stored under, relative to ``series/``.

    A file whose bytes are already stored is not copied again: one copy per
    distinct sha256, whatever its name (a file of several scans, or the same
    file staged twice).  A new file keeps its name, numbered before the suffix
    on a clash (``OH_19_1.fxye``), since a reader may dispatch on the suffix.
    The index is the saved documents' own sha256s, so nothing on disk is hashed
    again.
    """
    root = Path(root)
    data = series_dir(root) / DATA_DIR
    data.mkdir(parents=True, exist_ok=True)
    known = _named(root)
    out = []
    for source, filename, sha in files:
        if sha not in known:
            name, stem, suffix = filename, Path(filename).stem, Path(filename).suffix
            n = 1
            while (data / name).exists():
                name = f"{stem}_{n}{suffix}"
                n += 1
            part = data / f".{name}.part"
            shutil.copyfile(source, part)       # bytes, not a re-serialisation
            os.replace(part, data / name)
            known[sha] = f"{DATA_DIR}/{name}"
        out.append(known[sha])
    return out


def write_setup(root: str | Path, doc: SeriesDoc) -> None:
    """Replace ``series.json``, then drop each stored file nothing names.

    The member files must already be stored (:func:`store_files`): the
    document is written after them, so it never names a file that is not
    there.
    """
    folder = series_dir(root)
    folder.mkdir(parents=True, exist_ok=True)
    _replace_text(folder / SERIES_FILE, doc.model_dump_json(indent=1))
    prune(root)


def prune(root: str | Path) -> None:
    """Remove each file in ``series/data/`` that neither document names.

    A file a crash left half copied goes too.  Nothing is pruned while a
    document does not read, since what it names is then unknown.
    """
    data = series_dir(root) / DATA_DIR
    if not data.is_dir():
        return
    names: set[str] = set()
    for path, model in ((series_dir(root) / SERIES_FILE, SeriesDoc),
                        (series_dir(root) / ANSWER_DIR / RUN_FILE, RunDoc)):
        if not path.is_file():
            continue
        try:
            doc = _load(path, model)
        except StoredSeriesRefused:
            return
        names |= {Path(m.data.filename).name for m in doc.members}
    for f in data.iterdir():
        if f.is_file() and f.name not in names:
            f.unlink()


# ----------------------------------------------------------------------
# the answer
# ----------------------------------------------------------------------
def new_history_dir(root: str | Path) -> Path:
    """Where a run's per-pattern logs go: ``answer.new/history``.

    Only a path: :func:`begin_answer` empties it, and is called by the run's
    worker, once the session has published that a run is in flight.
    """
    return series_dir(root) / _NEW / HISTORY_DIR


def begin_answer(root: str | Path) -> Path:
    """An empty ``answer.new/history`` for a run's per-pattern logs.

    A leftover ``answer.new`` is a run that never finished, so it goes: the
    library refuses a history folder already holding a log (WP-2031).  Call
    it only while this run holds the session's one run slot, or it deletes
    the logs of a run in flight.
    """
    new = series_dir(root) / _NEW
    if new.exists():
        shutil.rmtree(new)
    history = new_history_dir(root)
    history.mkdir(parents=True)
    return history


def discard_answer(root: str | Path) -> None:
    """Drop a run's unfinished answer; the previous one stays as it was."""
    shutil.rmtree(series_dir(root) / _NEW, ignore_errors=True)


def commit_answer(root: str | Path, run: RunDoc, result: SeriesResult,
                  backward: SeriesResult | None) -> None:
    """Write the run's documents into ``answer.new`` and swap it in.

    ``run.json`` is written last, so an ``answer`` without one is never read
    as complete.  The swap is two renames with ``answer.old`` between them,
    and :func:`read_answer` finishes a swap a crash interrupted.
    """
    folder = series_dir(root)
    new, cur, old = folder / _NEW, folder / ANSWER_DIR, folder / _OLD
    _replace_text(new / RESULT_FILE, result.model_dump_json())
    if backward is not None:
        _replace_text(new / BACKWARD_FILE, backward.model_dump_json())
    _replace_text(new / RUN_FILE, run.model_dump_json(indent=1))
    if old.exists():
        shutil.rmtree(old)
    if cur.exists():
        os.replace(cur, old)
    os.replace(new, cur)
    shutil.rmtree(old, ignore_errors=True)
    prune(root)


def read_answer(root: str | Path
                ) -> tuple[RunDoc, SeriesResult, SeriesResult | None] | None:
    """The last run's record, its member files checked, or ``None`` when no
    run was saved.

    A swap a crash interrupted left ``answer.old`` and no ``answer``; the old
    answer is put back, as the previous state a crash must leave whole.
    """
    folder = series_dir(root)
    cur, old = folder / ANSWER_DIR, folder / _OLD
    if not cur.exists() and old.is_dir():
        os.replace(old, cur)
    if not (cur / RUN_FILE).is_file():
        return None
    run = _load(cur / RUN_FILE, RunDoc)
    _check_files(root, run.members)
    out = []
    for name in (RESULT_FILE, BACKWARD_FILE):
        path = cur / name
        if not path.is_file():
            out.append(None)
            continue
        try:
            out.append(SeriesResult.model_validate_json(path.read_text(encoding="utf-8")))
        except ValidationError as exc:
            # pydantic reports text that is not JSON as a validation error too
            damaged = exc.errors()[0]["type"] == "json_invalid"
            raise StoredSeriesRefused(
                f"Its file {name} is damaged." if damaged
                else f"Its file {name} does not match this version of rietx.") from None
        except OSError:
            raise StoredSeriesRefused(f"Its file {name} could not be opened.") from None
        except ValueError:
            raise StoredSeriesRefused(f"Its file {name} is damaged.") from None
    if out[0] is None:
        raise StoredSeriesRefused(f"Its file {RESULT_FILE} is missing.")
    return run, out[0], out[1]


def history_dir(root: str | Path) -> Path:
    """The saved answer's per-pattern history folder."""
    return series_dir(root) / ANSWER_DIR / HISTORY_DIR


def load_tree(root: str | Path, label: str, node_id: str | None) -> RefinementTree | None:
    """The saved log of pattern ``label`` holding ``node_id``, or ``None``.

    The library writes a pattern's fit to ``<label>.jsonl`` and each later
    rung of its ladder to ``<label>.<rung>.jsonl``
    (``SequentialRefinement._history_spec``), so the log holding the node the
    entry kept is found by asking each in ladder order.
    """
    if node_id is None:
        return None
    folder = history_dir(root)
    for suffix in ("", *(f".{r}" for r in RUNGS)):
        path = folder / f"{label}{suffix}.jsonl"
        # the label comes from a document a person can edit, so the log it
        # names is checked by containment, as :func:`member_path` checks a file
        if path.resolve().parent != folder.resolve():
            return None
        if path.is_file():
            tree = RefinementTree.load(path)
            if node_id in tree:
                return tree
    return None
