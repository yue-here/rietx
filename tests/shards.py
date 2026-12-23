"""Which files a CI shard runs: the fast tier split in N by recorded seconds.

A fast leg ran 21-31 min on GitHub's two-core runner, where the worker count is
not a lever (WP-1547).  So each leg runs as N jobs, one ``--shard K/N`` each,
and ``conftest.pytest_collection_modifyitems`` keeps shard K's files.  A shard
takes files whole.  Files that share an ``xdist_group`` go to one shard
together, so a group's shared fixture is still built once, on one runner.  A
whole file also builds each of its module fixtures once.

Units go longest first, each to the least-loaded shard (Graham's LPT rule), by
the seconds in ``shard_times.json``.  The answer depends only on the collected
files, their groups and the record.  It has to: xdist's controller collects
nothing, and every worker selects its shard for itself.  A file the record does
not hold weighs the median recorded file, so a new file lands somewhere sensible
until the record is rewritten.

    python -m tests.shards DIR [SOURCE]

rewrites the record from one CI run's junit files, fetched with ``gh run
download RUN -p 'junit-*' -D DIR``.  Each subdirectory is one job, named
``junit-<leg>`` or ``junit-<leg>-<shard>``, and a leg's shards sum together.  A
file's seconds sum its cases, leaving out skipped ones.

The record holds two profiles, one per state of the documentation switch
(``tests/documentation.py``): ``docs_run`` for the newest leg, which executes
the tutorials, guide scripts and manual builds, and ``docs_skipped`` for every
other.  ``conftest``'s ``--shard`` reads the one its process runs under.  One
profile served both legs until WP-2019 measured what that cost: it weighed the
documentation at the newest leg's price, so on py3.11 the shard holding it ran
light.  A leg skips the documentation when one of its skipped cases gives the
switch's reason, so the record reads which leg is which off the junit files
and names no Python version.  On main run 41407136163 the legs ran different
numbers of cases in four files, and all four hold documentation.

Each file weighs its median seconds over the Python legs, each leg's put on
the median leg's clock, since one run's legs differ by up to 1.6x on the same
tree.  A leg's clock is what it spent on the files every leg ran alike: the
same number of cases, none of them free.  A file every leg ran alike weighs
the same in both profiles.  A file the legs ran differently weighs, in each
profile, what that profile's legs spent on it, among them the ones that ran the
most of its cases.  A run with no leg of one kind gives that profile every
leg's figures.

The jax job is read past.  It held a profile of its own while it ran the whole
tier in shards, its costs differing file by file (``test_cross_backend.py``
~390 s there against ~15 s on numpy), and since WP-2019 it runs
``--jax-cases`` as one job, which no record places.  SOURCE names the run in
the record.
"""

from __future__ import annotations

import json
import math
import re
import statistics
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from collections.abc import Iterable, Mapping
from pathlib import Path

from tests import documentation

RECORD = Path(__file__).with_name("shard_times.json")
_SPEC = re.compile(r"\s*(\d+)\s*/\s*(\d+)\s*")
#: ``junit-py3.11`` is leg ``py3.11``, and so is its shard ``junit-py3.11-2``.
_JOB = re.compile(r"junit-(.+?)(?:-(\d+))?")
#: The record's profiles, for a leg executing the documentation and one skipping it.
DOCS_RUN, DOCS_SKIPPED = "docs_run", "docs_skipped"
#: How a skipped case's junit message starts when the documentation switch skipped it.
_DOCS_SKIP = f"{documentation.ENV}={documentation.SKIP}"


def parse(spec: str) -> tuple[int, int]:
    """``(K, N)`` from ``"K/N"``, or ``ValueError`` saying what is wrong."""
    m = _SPEC.fullmatch(spec)
    if not m:
        raise ValueError(f"--shard takes K/N, such as 1/2, not {spec!r}")
    k, n = int(m[1]), int(m[2])
    if not 1 <= k <= n:
        raise ValueError(f"--shard {spec}: K must run from 1 to N")
    return k, n


def recorded_seconds(path: Path = RECORD, *, docs_skipped: bool = False) -> dict[str, float]:
    """The record's seconds, keyed by repo-relative POSIX file path, for a leg
    that executes the documentation or, with ``docs_skipped``, one that skips it."""
    return json.loads(path.read_text(encoding="utf-8"))[DOCS_SKIPPED if docs_skipped else DOCS_RUN]


def units(pairs: Iterable[tuple[str, str | None]]) -> list[frozenset[str]]:
    """The files that must share a shard, from ``(file, group)`` per item.

    Files sharing a group name merge, transitively.  An item in several groups
    gives a pair for each.  The answer is a set of sets, so it cannot depend on
    the order the items came in, though the list's own order does."""
    parent: dict[tuple[str, str], tuple[str, str]] = {}

    def root(x: tuple[str, str]) -> tuple[str, str]:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for file, group in pairs:
        f = root(("file", file))
        if group is not None:
            g = root(("group", group))
            if f != g:
                parent[max(f, g)] = min(f, g)
    members: dict[tuple[str, str], set[str]] = defaultdict(set)
    for kind, name in list(parent):
        if kind == "file":
            members[root((kind, name))].add(name)
    return [frozenset(files) for files in members.values()]


def assign(parts: Iterable[frozenset[str]], seconds: Mapping[str, float],
           n: int) -> list[tuple[frozenset[str], float]]:
    """Each shard's files and estimated seconds, units placed longest first.

    Ties break on the unit's sorted file names and then on the shard holding
    the fewest units, then the lowest index, so every process given the same
    units gets the same shards.  A unit the record weighs at zero therefore
    goes to an empty shard while one is left, rather than onto the first
    shard at zero.  The largest shard exceeds an even split by at most the
    largest unit."""
    default = statistics.median(seconds.values()) if seconds else 1.0

    def weight(unit: frozenset[str]) -> float:
        return math.fsum(seconds.get(f, default) for f in sorted(unit))

    order = sorted(((weight(u), sorted(u)) for u in parts), key=lambda wu: (-wu[0], wu[1]))
    files: list[set[str]] = [set() for _ in range(n)]
    loads = [0.0] * n
    held = [0] * n
    for w, unit in order:
        i = min(range(n), key=lambda j: (loads[j], held[j], j))
        files[i].update(unit)
        loads[i] += w
        held[i] += 1
    return [(frozenset(f), load) for f, load in zip(files, loads, strict=True)]


def _file_of(classname: str) -> str | None:
    """``tests/test_x.py`` from ``tests.test_x`` or ``tests.test_x.TestK``."""
    parts = classname.split(".") if classname else []
    while parts and parts[-1][:1].isupper():
        parts.pop()                 # a test class, which pytest names Test*
    return "/".join(parts) + ".py" if parts else None


def leg_seconds(directory: Path) -> dict[str, dict[str, float]]:
    """Each leg's seconds per file, a leg's shards summed.

    A file whose every case skipped is kept at zero, which is what it cost.  A
    module skipped at import has no classname and no items, and is left out.
    A leg missing a shard that another leg has is refused: a shard that timed
    out uploads no file, and its files would read as costing nothing."""
    return _legs(directory)[0]


def _legs(directory: Path) -> tuple[dict[str, dict[str, float]], dict[str, dict[str, int]],
                                    set[str]]:
    """``leg_seconds``, and beside it how many of each file's cases each leg ran
    and which legs the documentation switch skipped a case on."""
    legs: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    ran: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    skips_docs: set[str] = set()
    shards_of: dict[str, set[int]] = defaultdict(set)
    for junit in sorted(directory.glob("junit-*/junit.xml")):
        m = _JOB.fullmatch(junit.parent.name)
        if m is None:
            continue
        if m[2] is not None:
            shards_of[m[1]].add(int(m[2]))
        leg, count = legs[m[1]], ran[m[1]]
        for case in ET.parse(junit).iter("testcase"):
            file = _file_of(case.get("classname", ""))
            if file is None:
                continue
            skip = case.find("skipped")
            skipped = skip is not None
            if skipped and skip.get("message", "").startswith(_DOCS_SKIP):
                skips_docs.add(m[1])
            leg[file] += 0.0 if skipped else float(case.get("time", "0"))
            count[file] += 0 if skipped else 1
    want = set(range(1, max(map(max, shards_of.values()), default=0) + 1))
    if short := {name: sorted(want - got) for name, got in shards_of.items() if got != want}:
        raise SystemExit(f"shards missing under {directory}: {short}")
    return ({name: dict(files) for name, files in legs.items()},
            {name: dict(files) for name, files in ran.items()},
            skips_docs)


def record(directory: Path, source: str) -> dict:
    """The record's contents from one run's junit files, its Python legs alone."""
    seconds, ran, skips_docs = _legs(directory)
    python = [name for name in seconds if name.startswith("py")]
    if not python:
        raise SystemExit(f"no junit-py* leg under {directory}")
    every = set().union(*(seconds[name] for name in python))
    alike = {f for f in every if len({ran[name].get(f, 0) for name in python}) == 1}
    common = {f for f in alike if all(seconds[name].get(f, 0.0) > 0.0 for name in python)}
    speed = {name: math.fsum(seconds[name][f] for f in sorted(common)) for name in python}
    median = statistics.median(speed.values())
    factor = {name: (s / median if s and median else 1.0) for name, s in speed.items()}

    def profile(kind: list[str]) -> dict[str, float]:
        out = {}
        for f in every:
            pool = python if f in alike or not kind else kind
            most = max(ran[name].get(f, 0) for name in pool)
            legs = [seconds[name][f] / factor[name] for name in pool
                    if most and ran[name].get(f, 0) == most]
            out[f] = round(statistics.median(legs), 1) if legs else 0.0
        return out

    kinds = {DOCS_RUN: [name for name in python if name not in skips_docs],
             DOCS_SKIPPED: [name for name in python if name in skips_docs]}
    for name, kind in kinds.items():
        if not kind:
            print(f"warning: no leg under {directory} ran as {name}, so that profile "
                  "holds every leg's figures", file=sys.stderr)
    return {"source": source, **{name: profile(kind) for name, kind in kinds.items()}}


def main(argv: list[str]) -> int:
    if not 1 <= len(argv) <= 2:
        print(__doc__, file=sys.stderr)
        return 2
    directory = Path(argv[0])
    source = argv[1] if len(argv) == 2 else directory.name
    out = record(directory, source)
    RECORD.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    for name in (DOCS_RUN, DOCS_SKIPPED):
        print(f"{name}: {len(out[name])} files, {math.fsum(out[name].values()):.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
