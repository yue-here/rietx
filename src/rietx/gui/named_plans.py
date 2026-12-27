"""Plans saved under a name of the person's own (WP-2378, inventory row 104).

The maintainer ruled where they live on 2026-12-17 ("named plans: settings"):
in the state directory, beside ``settings.json`` and ``recent.json``, so every
project on the machine sees them.  A project still holds one plan
(``ProjectDoc.plan``).  Loading a named plan copies it into the project, as
choosing a preset does, and nothing links the two afterwards.

One file holds them all, ``plans.json``::

    {
      "format_version": "2",
      "plans": [
        {"name": "Capillary, cell first", "saved_utc": "2026-12-17T10:00:00Z",
         "plan": {...}, "counts_atoms": false}
      ]
    }

``plan`` is :class:`~rietx.schemas.plan.PlanSpec` exactly as it serialises
(``model_dump(mode="json")``), so Python reads one back with
``PlanSpec.model_validate(entry["plan"])`` and no GUI.

Four rules carry it, three of them WP-2376's for the saved series.

**A crash leaves the previous file whole.**  The file is replaced through a
temporary file and ``os.replace``.

**A format "1" file is read too.**  Its paths count an atom by its place in the
list, and which atom that is depends on the project the plan is loaded into.  So
each of its plans is marked ``counts_atoms``, a save keeps the mark, and loading
the plan reads its paths onto that project's labels (WP-2140).

**Another major version is refused, never misread.**  A build meeting a
``plans.json`` of another major version lists no plans, says why, and writes
nothing over it (:class:`NamedPlansRefused`'s ``foreign``).  A file that does
not read at all is refused the same way, since it may hold someone's plans.

**A name is the person's, and two plans never share one.**  Names compare
without regard to case or surrounding spaces, so "Cell first" and "cell first "
are one name.
"""

from __future__ import annotations

import json
import os
import threading
from datetime import UTC, datetime
from pathlib import Path

from pydantic import ValidationError

from ..schemas.common import Base, complaint
from ..schemas.plan import PlanSpec

PLANS_FILE = "plans.json"

#: Any change a consumer could observe bumps the last component by one, and
#: its note here says what changed (WP-1117).  A build refuses a file of
#: another major version and leaves it on disk untouched.
#: "1": the layout above, as the maintainer ruled its place on 2026-12-17.
#: "2": a path names its atom by label, and each entry gains ``counts_atoms``,
#: true for one a "1" file held (WP-2140).  Major, since a build before labels
#: would load a plan that frees nothing.  A "1" file is still read.
PLANS_FORMAT_VERSION = "2"
#: The major version whose paths count atoms by their place.
_COUNTING = "1"

#: The longest name a plan takes, in characters.  A name is a menu row's
#: label, and a longer one is cut there.
NAME_MAX = 80

#: Saves and deletes in one process take turns: the GUI server is a
#: ``ThreadingHTTPServer``, and each is a read, a change and a write.
_WRITING = threading.Lock()


class NamedPlansRefused(ValueError):
    """``plans.json`` does not read in this build; the message says why.

    ``foreign`` marks a file of another major version.  Every refusal leaves
    the file as it is, and no write goes over it.
    """

    def __init__(self, message: str, *, foreign: bool = False) -> None:
        super().__init__(message)
        self.foreign = foreign


class NamedPlan(Base):
    """One saved plan: its name, when it was saved, and the plan."""

    name: str
    saved_utc: str
    plan: PlanSpec
    #: whether ``plan``'s paths count an atom by its place in the list, as a
    #: format "1" file's did, rather than name it by its label (WP-2140)
    counts_atoms: bool = False


class NamedPlansDoc(Base):
    """``plans.json``: every plan saved on this machine, in the order saved."""

    format_version: str = PLANS_FORMAT_VERSION
    plans: list[NamedPlan] = []


def plans_path(state_dir: str | Path) -> Path:
    """Where the named plans live under ``state_dir``."""
    return Path(state_dir) / PLANS_FILE


def _key(name: str) -> str:
    return name.strip().casefold()


def read(state_dir: str | Path) -> NamedPlansDoc:
    """The saved plans, or an empty list when none was ever saved."""
    path = plans_path(state_dir)
    if not path.is_file():
        return NamedPlansDoc()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise NamedPlansRefused(
            f"the saved plans in {path} do not read ({exc}). The file is left "
            "as it is") from None
    version = str(raw.get("format_version", "")) if isinstance(raw, dict) else ""
    major = version.split(".")[0]
    if major not in (_COUNTING, PLANS_FORMAT_VERSION.split(".")[0]):
        raise NamedPlansRefused(
            f"the saved plans in {path} are in format {version or '(none)'}, "
            f"written by another version of rietx. This one reads "
            f"{PLANS_FORMAT_VERSION}. The file is left as it is", foreign=True)
    try:
        doc = NamedPlansDoc.model_validate(raw)
    except ValidationError as exc:
        raise NamedPlansRefused(
            f"the saved plans in {path} do not read in this version of rietx "
            f"({complaint(exc)}). The file is left as it is") from None
    if major == _COUNTING:
        doc = NamedPlansDoc(plans=[e.model_copy(update={"counts_atoms": True})
                                   for e in doc.plans])
    return doc


def find(state_dir: str | Path, name: str) -> NamedPlan:
    """The plan saved as ``name``; ``KeyError`` naming the saved ones if none."""
    doc = read(state_dir)
    for entry in doc.plans:
        if _key(entry.name) == _key(name):
            return entry
    known = ", ".join(repr(e.name) for e in doc.plans) or "none"
    raise KeyError(f"no plan is saved as {name!r}; saved: {known}")


def check_name(name: object) -> str:
    """The name as stored, or ``ValueError`` saying what is wrong with it."""
    if not isinstance(name, str) or not name.strip():
        raise ValueError("a plan needs a name")
    text = name.strip()
    if len(text) > NAME_MAX:
        raise ValueError(f"a plan's name takes at most {NAME_MAX} characters")
    if any(ord(c) < 32 for c in text):
        raise ValueError("a plan's name is one line of text")
    return text


def save(state_dir: str | Path, name: str, plan: PlanSpec, *,
         replace: bool = False) -> NamedPlansDoc:
    """Save ``plan`` as ``name``.  A name already saved is refused unless
    ``replace``, which puts the new plan in the old one's place."""
    text = check_name(name)
    entry = NamedPlan(name=text, plan=plan,
                      saved_utc=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"))
    with _WRITING:
        doc = read(state_dir)
        at = next((i for i, e in enumerate(doc.plans) if _key(e.name) == _key(text)), None)
        if at is not None and not replace:
            raise FileExistsError(f"a plan named {doc.plans[at].name!r} is saved already")
        plans = list(doc.plans)
        if at is None:
            plans.append(entry)
        else:
            plans[at] = entry
        out = NamedPlansDoc(plans=plans)
        _write(state_dir, out)
    return out


def delete(state_dir: str | Path, name: str) -> NamedPlansDoc:
    """Delete the plan saved as ``name``; ``KeyError`` if none is."""
    with _WRITING:
        doc = read(state_dir)
        kept = [e for e in doc.plans if _key(e.name) != _key(name)]
        if len(kept) == len(doc.plans):
            find(state_dir, name)  # raises, naming the saved ones
        out = NamedPlansDoc(plans=kept)
        _write(state_dir, out)
    return out


def _write(state_dir: str | Path, doc: NamedPlansDoc) -> None:
    path = plans_path(state_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    # the temporary name carries the process and the thread, as
    # ``recovery._replace``'s does: two writers never share one
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        tmp.write_text(json.dumps(doc.model_dump(mode="json"), indent=1), encoding="utf-8")
        os.replace(tmp, path)  # a crash leaves the previous file, not half of one
    except OSError:
        tmp.unlink(missing_ok=True)
        raise
