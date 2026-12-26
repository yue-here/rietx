"""What a ``.inp`` states that a build from it leaves out (WP-1911).

:func:`scan` finds each construct :mod:`.coverage` gives an outcome, inside a
phase and outside one, with the text that states it.  It reads the text
:func:`~.topas.read_topas_inp` has already resolved, so it is called from there.

:func:`left_out` names what the caller of :func:`~.topas.to_structure` is
otherwise not told.  A construct that changes the calculated numbers is named at
read, as ``TOPAS_FEATURES_NOT_IMPORTED``, and is not repeated here.  A setting
that nearly every file states is not named: a ``Structure`` has no instrument,
and the value stays on the ``TopasModel`` or in the file.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ...schemas.common import Diagnostic
from . import coverage as _coverage
from . import topas as _topas
from .coverage import Stance
from .import_loss import (
    Item,
    listed,
    settings_left_out,
)

#: The blocks a ``Structure`` is not built from.  ``dummy_str`` is a sibling of
#: ``str`` in the § 5.1 tree.
BLOCKS = {"hkl_Is": "a Pawley or Le Bail phase",
          "xo_Is": "a phase of peaks at stated angles",
          "d_Is": "a phase of peaks at stated d-spacings",
          "dummy_str": "a phase"}

#: How many characters of a statement a message quotes.
_QUOTED = 48


def _words(names) -> re.Pattern:
    return re.compile(r"\b(?:" + "|".join(
        sorted((re.escape(n) for n in names), key=len, reverse=True)) + r")\b")


#: A keyword with an outcome, wherever it is legal.
_ANY = _words(_coverage.SCANNED | _coverage.FILE_SCANNED)
#: Those of the dataset and file levels alone, which a phase block above them
#: does not own.
_FILE = _words(_coverage.FILE_SCANNED)
_WORD = re.compile(r"[A-Za-z_]\w*")
#: A word that opens a line or follows a ``;``.
_OPENING_WORD = re.compile(r"(?:^|;)[ \t]*([A-Za-z_]\w*)", re.M)
#: What a macro body can state that the reader reads from a phase.
_PHASE_WORD = re.compile(r"\b(?:site|occ|beq|space_group|scale)\b"
                         r"|^[ \t]*(?:a|b|c|al|be|ga)[ \t]", re.M)

#: Where :func:`bare` stops: a loop header, whose body is ordinary text; a
#: declaration; a call; an equation; a brace body.
_STOP = re.compile(r"(?P<loop>\bfor\b[^{\n]*\{)"
                   r"|(?P<prm>\b(?:prm|local|existing_prm)\b[ \t]*[!@]?[ \t]*\w*)"
                   r"|(?P<call>\b[A-Za-z_]\w*[ \t]*\()|(?P<eq>=)|(?P<brace>\{)")


def _closes(text: str, at: int) -> int:
    """The offset past the bracket that closes the one at ``at``, or the end of
    its line where none does."""
    opened = text[at]
    closed = {"(": ")", "{": "}"}[opened]
    depth = 0
    for i in range(at, len(text)):
        if text[i] == opened:
            depth += 1
        elif text[i] == closed:
            depth -= 1
            if depth == 0:
                return i + 1
    end = text.find("\n", at)
    return len(text) if end == -1 else end


def bare(text: str) -> str:
    """``text`` with only its keywords, names and numbers left, offset for
    offset.  Strings, calls, equations, brace bodies and the name of a
    declaration are blanked.  What follows a declaration on its line stays."""
    text = _topas._outside_equations(text)
    out, at = [], 0
    while m := _STOP.search(text, at):
        if m["loop"]:
            out.append(text[at:m.end()])
            at = m.end()
            continue
        if m["eq"] or m["prm"]:             # an equation's text is blank already
            end = m.end()
        else:
            end = _closes(text, m.end() - 1)
        out += [text[at:m.start()], _topas._blank(text[m.start():end])]
        at = end
    return "".join(out) + text[at:]


@dataclass(frozen=True)
class Statement:
    """One construct where the file states it."""

    keyword: str
    #: The built phase, or ``""`` outside one.
    phase: str
    dataset: int | None
    text: str


@dataclass(frozen=True)
class Unbuilt:
    """A block that states a phase and no ``str``."""

    keyword: str
    name: str
    dataset: int | None
    n_sites: int


@dataclass
class Found:
    """What :func:`scan` found, for ``TopasModel``."""

    statements: list[Statement] = field(default_factory=list)
    unbuilt: list[Unbuilt] = field(default_factory=list)
    own_macros: set[str] = field(default_factory=set)
    words: set[str] = field(default_factory=set)

    def by_keyword(self) -> dict[str, set[str]]:
        """The map :func:`.coverage.classify` takes."""
        out: dict[str, set[str]] = {}
        for s in self.statements:
            out.setdefault(s.keyword, set()).add(s.phase)
        return out


def _text(active: str, plain: str, start: int) -> str:
    """The statement at ``start`` as the file writes it: its equation, its call,
    or the values up to the next keyword on its line."""
    word = _WORD.match(active, start).end()
    line = active.find("\n", start)
    line = len(active) if line == -1 else line
    rest = active[word:line].lstrip()
    if rest.startswith("("):
        end = _closes(active, active.index("(", word))
    else:
        end = next((m.start() for m in _WORD.finditer(plain, word, line)
                    if _coverage.sorted_word(m.group())), line)
        equation = active.find("=", word, end)
        if equation != -1:
            end = active.find(";", equation)
            end = line if end == -1 else end
    said = " ".join(active[start:end].split()).rstrip(" ;}")
    return said if len(said) <= _QUOTED else said[:_QUOTED].rstrip() + "…"


def _macro_bodies(text: str) -> dict[str, tuple[set[str], str]]:
    """``name -> (its parameters, its body)`` of each macro the file defines."""
    out = {}
    for m in re.finditer(r"\bmacro\s+(\w+)\s*(?:\(([^)]*)\))?\s*\{", text):
        out[m[1]] = (set(_WORD.findall(m[2] or "")),
                     text[m.end():_closes(text, m.end() - 1) - 1])
    return out


def _macro_states(bodies) -> tuple[dict[str, set[str]], set[str]]:
    """What each macro of the file states: the registry's names, and the macros
    that state a value the reader reads from a phase or a refused construct."""
    states: dict[str, set[str]] = {}
    whole: set[str] = set()
    for name, (parameters, body) in bodies.items():
        plain = bare(body)
        words = {m.group() for m in _ANY.finditer(plain)} - parameters
        words |= {m[1] for m in _topas._MACRO_CALL.finditer(_topas._outside_equations(body))}
        refused = {w for w in words if _coverage.stance(w) is Stance.REFUSED}
        states[name] = words - refused
        if refused or any(m.group().strip() not in parameters
                          for m in _PHASE_WORD.finditer(plain)):
            whole.add(name)
    calls = {name: {w for w in _WORD.findall(body) if w in bodies} - {name}
             for name, (_, body) in bodies.items()}
    for _ in bodies:                    # a macro states what it calls states
        grown = False
        for name, called in calls.items():
            for other in called:
                if not states[other] <= states[name]:
                    states[name] |= states[other]
                    grown = True
                if other in whole and name not in whole:
                    whole.add(name)
                    grown = True
        if not grown:
            break
    return states, whole


def scan(active: str, masked: str, outside: str, definitions: str, openers: list, *,
         symbols, time_of_flight, phase_spans, march_read) -> Found:
    """Every construct with an outcome in ``active``, with its statement.

    ``outside`` is ``active`` with its strings and equations blank, where a
    macro's name is a call.  ``definitions`` is the text that still holds the file's ``macro``
    definitions.  ``phase_spans`` is ``(start, end, name)`` of each ``str`` read
    as a phase, and ``march_read`` the spans of the March-Dollase corrections
    the reader took.  The keywords and unknown words of a time-of-flight
    dataset outside its phases belong to its
    :class:`~.topas_tof.TopasTOFBank`, and are left to it.
    """
    found = Found()
    plain = bare(active)
    names = {start: name for start, _, name in phase_spans}     # by opener end
    bodies = _macro_bodies(definitions)
    macro_states, whole = _macro_states(bodies)
    # one block after another, so a position's block is met in order
    first = openers[0].start() if openers else len(active)
    blocks: list[tuple[int, int, str, int | None, str]] = [(0, first, "", None, "")]
    dataset = None
    for k, opener in enumerate(openers):
        if opener["kw"] in _topas._DATASET_OPENERS:
            dataset = 0 if dataset is None else dataset + 1
        end = openers[k + 1].start() if k + 1 < len(openers) else len(active)
        blocks.append((opener.start(), end, opener["kw"], dataset,
                       names.get(opener.end(), "")))
    every_tof = bool(time_of_flight) and set(time_of_flight) >= (
        set(range(dataset + 1)) if dataset is not None else {None})
    known = set(symbols) | set(bodies) | _coverage.STANDARD_MACROS | set(
        _coverage.EQUATION_FUNCTIONS)

    def say(keyword, phase, dataset, start):
        found.statements.append(Statement(
            keyword, phase, dataset, _text(active, plain, start)))

    own = _words(bodies) if bodies else None
    for start, end, kw, dataset, phase in blocks:
        tof = dataset in time_of_flight or (dataset is None and every_tof)
        in_phase = kw in _topas._PHASE_OPENERS
        if kw in BLOCKS:
            name = re.search(r'phase_name\s+"?([^"\n]+)', active[start:end])
            found.unbuilt.append(Unbuilt(
                kw, name[1].strip() if name else "", dataset,
                len(re.findall(r"\bsite\b", masked[start:end]))))

        at = {m.start(): m.group() for m in _ANY.finditer(plain, start, end)}
        if phase:
            at |= {m.start(): m.group()
                   for m in _topas._COVERED.finditer(masked, start, end)}
        for pos, word in sorted(at.items()):
            if any(a <= pos < b for a, b in march_read):
                continue
            of_file = _FILE.fullmatch(word) is not None
            if phase and not of_file:
                say(word, phase, dataset, pos)
            elif not of_file and (tof or in_phase):
                continue
            elif _coverage.stance(word) is Stance.REFUSED:
                found.words.add(word)       # legal inside a phase alone
            else:
                say(word, "", dataset, pos)

        for m in _topas._MACRO_CALL.finditer(outside, start, end):
            if not any(a <= m.start() < b for a, b in march_read):
                say(m[1], phase, dataset, m.start())
        for m in own.finditer(outside, start, end) if own and not tof else ():
            if m.group() in _coverage.MACROS:
                continue
            for word in sorted(macro_states[m.group()]):
                say(word, phase, dataset, m.start())
            if m.group() in whole:
                found.own_macros.add(m.group())
                say(m.group(), phase, dataset, m.start())

        if not tof:
            found.words |= {
                w for w in _OPENING_WORD.findall(plain[start:end])
                if not (_coverage.sorted_word(w) or w in known
                        or w in _topas._READ_MACROS or w in _topas._CELL_MACROS
                        or w in _topas._DATASET_MACROS
                        or w in _topas._BLOCK_OPENERS
                        or _topas._EMISSION_MACRO.fullmatch(w)
                        or _topas._RUN_LEVEL_CALL.fullmatch(w))}
    return found


# ------------------------------------------------------------------ the build

#: The rows of :data:`.coverage.FEATURES` that few files state, so a build names
#: them.  The other rows that change no number are silent there: nearly every
#: file states a peak shape or a zero, a ``Structure`` has no instrument, and
#: ``TopasModel.coverage`` lists them.
_UNUSUAL = frozenset({"displacement limits", "internal standard"})

#: The two weightings that are the same as rietx's own: the data file's esds,
#: and TOPAS's default.
_USUAL_WEIGHTING = re.compile(
    r"weighting=1/(?:SigmaYobs\^2|Max\(Yobs,1\))", re.I)
#: A width that depends on the reflection's indices.
_WIDTH = re.compile(r"(?:lor|gauss)_fwhm\s*=.*\b[HKL]\b")


def _names(row: _coverage.Feature, text: str) -> str:
    """What a build says of one statement, or ``""``."""
    if row.changes_numbers or row.stance is not Stance.REPORTED:
        return ""
    if row.name == "peak profile" and _WIDTH.match(text):
        return "a peak width that depends on hkl"
    if row.name == "background functions" and text.startswith("PV"):
        return "a peak of no phase"
    if row.name == "weighting" and _USUAL_WEIGHTING.fullmatch(
            re.sub(r"\s", "", text)):
        return ""
    return row.what if row.name in _UNUSUAL or row in _coverage.FILE_FEATURES else ""


def left_out(model, building: set[str], datasets: set,
             diagnostics: list[Diagnostic] | None, *, ties: int | None = None) -> None:
    """Name the unusual constructs a build of the phases ``building``, which
    belong to ``datasets``, leaves out, and the ``ties`` nobody asked for."""
    if diagnostics is None or model._found is None:
        return
    reach = datasets | {None}

    def owner(dataset) -> str:
        return (f"dataset {dataset}" if model.n_datasets > 1
                and dataset is not None else "")

    settings: list[Item] = [
        (f"{BLOCKS[b.keyword]} (`{b.keyword}`{f' {b.name!r}' if b.name else ''}), "
         f"which is not built", "", owner(b.dataset))
        for b in model._found.unbuilt if b.dataset in reach]
    if ties:
        settings.append((f"{ties} constraint(s), as names or equations over the "
                         f"parameters, which constraints=TopasConstraints() reads",
                         "", ""))
    if words := model.coverage._unread_words:
        settings.append((f"{listed(words)}, which this reader has no row for there",
                         "", ""))
    rows: dict[tuple[str, str], list[str]] = {}
    for s in model._found.statements:
        if s.dataset not in reach or (s.phase and s.phase not in building):
            continue
        row = _coverage.feature(s.keyword)
        if row is not None and (what := _names(row, s.text)):
            at = f"phase {s.phase!r}" if s.phase else owner(s.dataset)
            rows.setdefault((at, what), []).append(s.text)
    settings += [(f"{what} ({listed(dict.fromkeys(texts), 3)})", "", at)
                 for (at, what), texts in rows.items()]
    settings_left_out(diagnostics, model.path or "<model>", settings,
                      held="The file holds the text of each.")
