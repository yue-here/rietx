"""A value typed as a formula in the Parameters panel (WP-2378 row 94).

The value popover's ``=`` button, or a typed ``=``, turns a value into a
formula, as in a spreadsheet.  This module reads that text and says which of
the package's verbs it is:

* a formula of **numbers alone** (``= 2*0.25``) is a value, ``set_values``;
* a formula **linear in its names** (``= O5.biso``, ``= 1 - CA1.occ``) is a
  linear tie, ``Refinement.tie(path, {source: c}, offset=k)``;
* anything else is a **formula tie**, ``Refinement.tie(path, expression=…)``,
  which reads user variables and numbers only (the maintainer's ruling of
  2026-11-07).  A non-linear formula naming a parameter is refused here, with
  that rule's own fix: make a user variable and tie the parameter to it.

The grammar is the package's own (``params.expression``), so a formula reads
the same here as in ``tie(expression=)``.  Its names carry no dots, and a
parameter's do, so each parameter name is swapped for a stand-in before the
parse and back after it.  A name is one of these, tried in order:

1. a user variable, by its bare name (``B0``);
2. a parameter's full dot-path (``phases.0.atoms.O4.biso``);
3. a path inside the only phase (``cell.a``, ``scale``);
4. a path inside the instrument (``zero``, ``profile.w``);
5. an atom's label and a field (``O5.biso``), the label unique across phases.

A bare atom label (``CA1``), in its own case, is refused with a field it
could mean, since an atom has several values and the text does not say
which.  A name matching a label only with case folded is a user variable.

The design is the GUI workshop's round 10 (8 November 2026): linear ties are
stored as ties and never as text, and nothing is created behind the user's
back.  The verbs refuse what they refuse in their own words; this module adds
only the refusals that belong to the reading of the text.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from .. import _atom_paths
from .._atom_paths import SEGMENT
from ..params.expression import (
    BinOp,
    Call,
    ExpressionError,
    Name,
    Neg,
    Num,
    names_in,
    parse,
    to_text,
)
from ..params.vector import VAR_PREFIX

#: a name as written in a formula: letters, digits and _, dotted segments
#: allowed.  The look-behind keeps a number's exponent (``1e5``) and the
#: middle of a dotted name from starting a match.
_NAME = re.compile(r"(?<![\w.])([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)*)")
#: an atom's own value, whose last segment names its field
_ATOM_PATH = re.compile(rf"^phases\.\d+\.atoms\.{SEGMENT}\.(occ|biso)$")
#: the stand-in a parameter's name becomes for the parse
_STAND_IN = "__rx_p{}"


class FormulaRefused(ValueError):
    """A formula that cannot be read, in a sentence for the popover.

    Two refusals carry a fix the popover offers as a button (the GUI
    workshop's round 10), so they name it: ``code`` says which, and
    ``target`` is the path the fix makes.  ``UNKNOWN_VARIABLE`` is a bare
    name nothing defines, offered as ``Create <name>`` (``target`` the
    ``vars.`` path it would declare); ``PARAMETER_IN_FORMULA`` is a parameter
    named in a formula that is not linear in its names, offered as ``Make <name> a
    user variable`` (``target`` that parameter's path).  Every other refusal
    has neither.
    """

    def __init__(self, message: str, *, code: str | None = None,
                 target: str | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.target = target


@dataclass(frozen=True)
class Reading:
    """What a typed formula is, ready to apply.

    ``kind`` is ``"value"`` (``value`` set), ``"linear"`` (``terms`` and
    ``offset``) or ``"expression"`` (``expression``, in variable names).
    """

    path: str
    kind: str
    value: float | None = None
    terms: dict[str, float] = field(default_factory=dict)
    offset: float = 0.0
    expression: str | None = None

    def call(self) -> str:
        """The verb call this reading makes, as the console echoes it."""
        if self.kind == "value":
            return f"ref.set_values({{{self.path!r}: {self.value!r}}})".replace("'", '"')
        if self.kind == "expression":
            return f'ref.tie("{self.path}", expression="{self.expression}")'
        if len(self.terms) == 1:
            (src, c), = self.terms.items()
            extra = ("" if c == 1.0 else f", scale={c!r}") + (
                "" if self.offset == 0.0 else f", offset={self.offset!r}")
            return f'ref.tie("{self.path}", "{src}"{extra})'
        terms = ", ".join(f'"{p}": {c!r}' for p, c in self.terms.items())
        extra = "" if self.offset == 0.0 else f", offset={self.offset!r}"
        return f'ref.tie("{self.path}", {{{terms}}}{extra})'

    def as_json(self) -> dict:
        return {"path": self.path, "kind": self.kind, "value": self.value,
                "terms": self.terms, "offset": self.offset,
                "expression": self.expression, "call": self.call()}


def _resolver(ref):
    """``name → path or None`` for one refinement as it stands now."""
    paths = [row.path for row in ref.parameters()]
    known = set(paths)
    variables = {p[len(VAR_PREFIX):] for p in paths if p.startswith(VAR_PREFIX)}
    phases = ref.structure.phases
    labels: dict[str, list[tuple[int, int]]] = {}
    for i, phase in enumerate(phases):
        for j, atom in enumerate(phase.atoms):
            labels.setdefault(atom.label, []).append((i, j))

    def resolve(name: str) -> str | None:
        if name in variables:
            return VAR_PREFIX + name
        if name in known:
            return name
        if len(phases) == 1 and f"phases.0.{name}" in known:
            return f"phases.0.{name}"
        if f"instrument.{name}" in known:
            return f"instrument.{name}"
        label, _, rest = name.partition(".")
        if rest:
            sites = labels.get(label)
            if sites is None:
                folded = [k for k in labels if k.lower() == label.lower()]
                sites = labels[folded[0]] if len(folded) == 1 else None
            if sites:
                hits = [path for i, j in sites if
                        (path := f"{_atom_paths.base(i, phases[i].atoms, j)}.{rest}") in known]
                if len(hits) > 1:
                    raise FormulaRefused(
                        f"{name} names an atom in more than one phase. "
                        f"Write the full path, such as {hits[0]}.")
                if hits:
                    return hits[0]
        return None

    def atom(name: str) -> bool:
        """Whether ``name`` is an atom's label, in its own case.  A name that
        matches only when case is folded (``b`` in LaB6) stays free for a
        user variable, so ``Create b`` is still offered."""
        return name in labels

    return resolve, variables, atom


def _affine(node) -> tuple[float, dict[str, float]] | None:
    """``node`` as ``k + Σ c·name``, or ``None`` where it is not linear."""
    if isinstance(node, Num):
        return float(node.value), {}
    if isinstance(node, Name):
        if node.id == "pi":
            return math.pi, {}
        return 0.0, {node.id: 1.0}
    if isinstance(node, Neg):
        inner = _affine(node.arg)
        return None if inner is None else (-inner[0], {n: -c for n, c in inner[1].items()})
    if isinstance(node, Call):
        if names_in(node):
            return None
        return _constant(node), {}
    if isinstance(node, BinOp):
        a, b = _affine(node.left), _affine(node.right)
        if a is None or b is None:
            return None
        if node.op in "+-":
            sign = 1.0 if node.op == "+" else -1.0
            terms = dict(a[1])
            for n, c in b[1].items():
                terms[n] = terms.get(n, 0.0) + sign * c
            return a[0] + sign * b[0], terms
        if node.op == "*":
            if not a[1]:
                return a[0] * b[0], {n: a[0] * c for n, c in b[1].items()}
            if not b[1]:
                return a[0] * b[0], {n: b[0] * c for n, c in a[1].items()}
            return None
        if node.op == "/":
            if b[1] or b[0] == 0.0:
                return None
            return a[0] / b[0], {n: c / b[0] for n, c in a[1].items()}
        if node.op == "^":
            if a[1] or b[1]:
                return None
            try:
                power = a[0] ** b[0]
            except (OverflowError, ZeroDivisionError):
                power = math.nan
            if isinstance(power, complex) or not math.isfinite(power):
                raise FormulaRefused(
                    f"{to_text(node)} gives no finite real number.")
            return power, {}
    return None


def _constant(node) -> float:
    from ..params.expression import Expression

    return float(Expression(to_text(node)).evaluate({}))


def read(ref, path: str, text: str) -> Reading:
    """What ``text``, typed as ``path``'s value, means for ``ref``.

    A leading ``=`` is optional.  Raises :class:`FormulaRefused` with a
    sentence for the popover; the verbs' own refusals come later, at apply.
    """
    body = text.strip()
    if body.startswith("="):
        body = body[1:].strip()
    if not body:
        raise FormulaRefused("Type a formula after the =, or press Escape.")
    resolve, variables, atom = _resolver(ref)
    stand_in: dict[str, str] = {}     # stand-in → path
    shown: dict[str, str] = {}        # stand-in → the name as typed
    shifts: list[tuple[int, int]] = []  # (end in the typed text, length change)

    def swap(match: re.Match) -> str:
        name = match.group(1)
        after = body[match.end():].lstrip()
        if after.startswith("(") or name in variables or "." not in name and (
                name in ("pi", "and", "or", "not")):
            return name
        target = resolve(name)
        if target is None and "." in name:
            # the grammar's names carry no dots, so the parse would only
            # say it cannot read the dot
            raise FormulaRefused(f"There is no parameter called {name}.")
        if target is None and atom(name):
            # an atom has several values, so a bare label leaves the choice
            # open: surfaced, never settled by which one is likelier
            # (design Rule 1; the maintainer's round-3 question, 2026-12-18)
            field = path.rsplit(".", 1)[-1] if _ATOM_PATH.match(path) else "occ"
            raise FormulaRefused(
                f"{name} is an atom. Name one of its values, such as {name}.{field}.")
        if target is None:
            return name
        key = next((k for k, v in stand_in.items() if v == target), None)
        if key is None:
            key = _STAND_IN.format(len(stand_in))
            stand_in[key] = target
            shown[key] = name
        shifts.append((match.end(), len(key) - len(name)))
        return key

    def typed_column(column: int) -> int:
        """A column of the swapped text, as a column of what was typed."""
        at = column
        for end, change in shifts:
            if end + change <= at:
                at -= change
            else:
                break
        # what was typed before the formula itself: spaces and the "="
        return at + len(text.rstrip()) - len(body)

    swapped = _NAME.sub(swap, body)
    try:
        tree = parse(swapped)
    except ExpressionError as exc:
        where = "" if exc.column is None else f" at character {typed_column(exc.column) + 1}"
        reason = exc.reason
        for key, name in shown.items():
            reason = reason.replace(key, name)
        raise FormulaRefused(f"Can't read the formula{where}: {reason}.") from None
    names = names_in(tree)
    for name in names:
        if name not in stand_in and name not in variables:
            raise FormulaRefused(f"There is no user variable called {name}.",
                                 code="UNKNOWN_VARIABLE", target=VAR_PREFIX + name)
    linear = _affine(tree)
    if linear is not None:
        k, coeffs = linear
        terms = {(stand_in.get(n) or VAR_PREFIX + n): c
                 for n, c in coeffs.items() if c != 0.0}
        if not terms:
            if not math.isfinite(k):
                raise FormulaRefused(f"The formula gives {k}.")
            return Reading(path, "value", value=k)
        if path in terms:
            raise FormulaRefused("A value can't follow itself.")
        return Reading(path, "linear", terms=terms, offset=k)
    params = [n for n in names if n in stand_in]
    if params:
        typed = [shown[n] for n in params]
        raise FormulaRefused(
            f"{' and '.join(typed)} {'are parameters' if len(typed) > 1 else 'is a parameter'}. "
            "A formula that is not linear may name user variables only.",
            code="PARAMETER_IN_FORMULA", target=stand_in[params[0]])
    return Reading(path, "expression", expression=body)


def apply(ref, reading: Reading) -> None:
    """Make ``reading`` true on ``ref`` through the package's own verb."""
    if reading.kind == "value":
        ref.set_values({reading.path: reading.value})
    elif reading.kind == "expression":
        ref.tie(reading.path, expression=reading.expression)
    else:
        ref.tie(reading.path, reading.terms, offset=reading.offset)
