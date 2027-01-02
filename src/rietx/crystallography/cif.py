"""CIF import/export via gemmi (MPL-2.0 dependency, isolated to this module)."""

from __future__ import annotations

import gzip
import math
import os
import re
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation
from pathlib import Path
from typing import NamedTuple

import gemmi
import numpy as np

from .. import _atom_paths
from ..schemas.common import Diagnostic, Parameter
from ..schemas.structure import (
    BISO_SEED,
    AnisoU,
    Atom,
    Cell,
    Phase,
    Structure,
    label_segment_fault,
)
from . import magcif, parent_record
from .magnetic.scattering import check_group_is_structure_symmetry
from .symmetry import (
    DUPLICATE_COORD_TOL,
    OperatorGroup,
    _closest_type,
    _ops_from_xyz,
    cell_constraints,
    check_cell_angles,
    check_cell_ties,
    complete_cell,
    free_cell_names,
    setting_alternatives,
    setting_diagnostics,
    site_orbit,
    snap_diagnostics,
    split_group_label,
    unnamed_label,
)


def _strip_su(value: str) -> float:
    """Parse a CIF number, dropping the standard uncertainty: '10.257(1)' → 10.257."""
    return float(re.sub(r"\(\d+\)", "", value))


#: Largest disagreement between a stored cell angle and the value its space
#: group fixes that :func:`structure_from_cif` will **correct and record**
#: rather than leave for ``ParameterTable`` to refuse (WP-1028 §(j)).
#:
#: Chosen by what the two cases look like, not by comfort.  Below it the
#: deviation is the size of a *reported* angle — an experimenter quoting a
#: refined β = 90.002(3) under an orthorhombic symbol is reporting a
#: measurement, not a mistake, and at 0.1° the d-spacing consequence is 830 ppm
#: (linear in the deviation; see ``symmetry.SYMMETRY_ANGLE_TOL_DEG``, which
#: sizes it at 8.3 ppm per 1e-3°).  Above it the disagreement is *structural* —
#: the case WP-1036 found in the wild was a monoclinic β = 93.2° under an
#: orthorhombic symbol, 3.2° out — and there the symbol and the angle
#: contradict each other with no way for a reader to know which is wrong.  So a
#: large deviation is left exactly as written and still raises where it always
#: did, because choosing between "the angle is wrong" and "the symbol is wrong"
#: is the caller's to make.
CIF_ANGLE_CORRECT_MAX_DEG = 0.1

#: How far, in units of a coordinate's last printed digit, the value a file
#: rounded can lie from the number it printed (WP-2037).  A coordinate printed
#: to d decimals is any value within 0.5·10⁻ᵈ of the print, so a snap onto a
#: special position that moves every coordinate of a site by no more than that
#: is the file's own rounding: Ca1 of the bundled fluorapatite is printed
#: ``0.3333333333`` and snaps 3.3e-11 onto 1/3, which is no statement of the
#: file's and is not reported.  A snap past it still is, whatever its size.
#: Arithmetic, not a choice: the half is what rounding to the nearest digit
#: means, ties included.
CIF_PRINTED_ROUNDING = 0.5

#: the grammar both form-factor lookups parse: an element symbol plus an
#: optional *trailing* charge (``Cl1-``) — see ``scattering.normalize_species``
#: and ``dispersion.normalize_element``, which share it deliberately
_CANONICAL_SPECIES = re.compile(r"^([A-Za-z]{1,2})(\d*[+-])?$")
_SIGN_FIRST_CHARGE = re.compile(r"^([A-Za-z]{1,2})([+-])(\d+)$")
_SITE_LABEL = re.compile(r"^([A-Za-z]{1,2})(\d+)$")
#: a label's component 0 (:func:`_label_species`)
_LABEL_ELEMENT = re.compile(r"(?P<element>[A-Za-z]{1,2})(?![A-Za-z])"
                            r"(?P<charge>[1-9]\+|[1-9]-(?!\d)|[+-]$)?")


def _correct_symmetry_angles(sg, angles: dict[str, float], path: str,
                             diagnostics: list[Diagnostic] | None,
                             ) -> dict[str, float]:
    """Snap a symmetry-fixed cell angle onto its exact value, recording it.

    ``ParameterTable`` **refuses** a symmetry-fixed angle that disagrees with
    its space group, and rightly: it has no diagnostics channel, so an edit
    there could not be made visible, and an invisible edit to a stored cell is
    worse than a raise (WP-1036).  A *reader* does have that channel, which is
    why the correction belongs here — the same argument, and the same
    mechanism, as :func:`normalize_cif_species` one field over.

    Only deviations up to :data:`CIF_ANGLE_CORRECT_MAX_DEG` are corrected.  A
    larger one is left exactly as written, so it still raises where it always
    did: past that size the symbol and the angle contradict each other, and
    which of the two is wrong is not a reader's call.
    """
    from .symmetry import SYMMETRY_ANGLE_TOL_DEG, cell_constraints

    out = dict(angles)
    for name, target in cell_constraints(sg).fixed_angles.items():
        delta = out[name] - target
        if abs(delta) <= SYMMETRY_ANGLE_TOL_DEG:
            continue
        if abs(delta) > CIF_ANGLE_CORRECT_MAX_DEG:
            continue                      # structural disagreement — leave it
        out[name] = target
        if diagnostics is not None:
            diagnostics.append(Diagnostic(
                level="warning", code="CIF_CELL_ANGLE_CORRECTED",
                where=[f"phases.0.cell.{name}"],
                message=(f"{path} stores {name} = {angles[name]}° under space "
                         f"group {sg.xhm()!r}, whose symmetry fixes it at "
                         f"{target}°. It was read as {target}° "
                         f"({delta:+.6g}° corrected)."),
                suggestion="If the deviation is real, give the phase a space "
                           "group that leaves this angle free.",
            ))
    return out


def _printed_cell_tokens(source) -> dict[str, Decimal | None]:
    """The six cell numbers as the block prints them, esd dropped, keyed by
    cell name (``None`` where the block states none)."""
    out: dict[str, Decimal | None] = {}
    for name, tag in (("a", "length_a"), ("b", "length_b"), ("c", "length_c"),
                      ("alpha", "angle_alpha"), ("beta", "angle_beta"),
                      ("gamma", "angle_gamma")):
        raw = source.find_value(f"_cell_{tag}") or source.find_value(f"_cell.{tag}")
        out[name] = None if raw is None else _printed_decimal(gemmi.cif.as_string(raw))
    return out


def _token_of(token: Decimal | None, value: float) -> Decimal | None:
    """The printed decimal behind ``value``, or ``None`` where the block
    printed none or printed a number that does not read as ``value``."""
    return token if token is not None and float(token) == value else None


def _correct_cell_ties(sg, cell: dict[str, float],
                       printed: dict[str, Decimal | None], path: str,
                       diagnostics: list[Diagnostic] | None) -> dict[str, float]:
    """Read a tied cell parameter as its source where the file's digits allow it.

    The length counterpart of :func:`_correct_symmetry_angles` (WP-2150, issue
    #1669).  ``ParameterTable`` builds a tied entry (b and c from a on a cubic
    cell; β and γ from α on rhombohedral axes) from its source and refuses a
    stored value further from it than ``symmetry.SYMMETRY_LENGTH_RTOL`` (or
    ``SYMMETRY_ANGLE_TOL_DEG`` for an angle).  A reader has a diagnostics
    channel, so it may repair what is a report and must leave a contradiction.

    The band is the file's own printing, :data:`CIF_PRINTED_ROUNDING` of the
    last digit of each of the two numbers, so two numbers that could be
    roundings of one value are read as one.  Where the table's own tolerance
    is wider than that, the band is the table's, so no disagreement a reader
    leaves can build silently.  A value moved by no more than its own printed
    rounding is the file's rounding and is not reported
    (:data:`CIF_PRINTED_ROUNDING`'s rule for a coordinate).  A larger move is
    reported as ``CIF_CELL_TIE_CORRECTED``.  Past the band the value is left
    as written, so the table refuses it: the symbol and the cell then
    contradict each other, and which is wrong is the caller's call.

    Every edge is compared in decimal, on the numbers as printed, so a value
    exactly on a band's edge is inside it whichever side of its source it
    lies (#2132).  A binary float put ``4.1575`` past a 1e-4 band from
    ``4.1576`` and ``4.1577`` inside it.  The table's own float test is kept
    beside the decimal one, so a value it would build is never left.
    """
    from .symmetry import cell_constraints, cell_tie_deviation, cell_tie_tolerance

    out = dict(cell)
    for name, source in cell_constraints(sg).ties.items():
        value, target = out[name], out[source]
        if value == target or not (math.isfinite(value) and math.isfinite(target)):
            continue
        mine_said, theirs_said = (_token_of(printed.get(name), value),
                                  _token_of(printed.get(source), target))
        mine = mine_said if mine_said is not None else Decimal(repr(value))
        theirs = theirs_said if theirs_said is not None else Decimal(repr(target))
        own = _printed_half(mine_said) if mine_said is not None else Decimal(0)
        rounding = (own + _printed_half(theirs_said)
                    if mine_said is not None and theirs_said is not None
                    else Decimal(0))
        table = (Decimal(repr(cell_tie_tolerance(name)))
                 * (abs(theirs) if name in ("a", "b", "c") else 1))
        gap = abs(mine - theirs)
        if (gap > max(rounding, table)
                and cell_tie_deviation(name, value, target) > cell_tie_tolerance(name)):
            continue                      # a contradiction: the table refuses it
        out[name] = target
        if gap <= own or diagnostics is None:
            continue                      # the file's own rounding of the value
        delta = value - target
        unit = " Å" if name in ("a", "b", "c") else "°"
        why = ("within the digits the file prints" if gap <= rounding
               else "inside the tolerance the parameter table holds a tied "
                    "value to")
        diagnostics.append(Diagnostic(
            level="warning", code="CIF_CELL_TIE_CORRECTED",
            where=[f"phases.0.cell.{name}"],
            message=(f"{path} stores {name} = {value}{unit} and {source} = "
                     f"{target}{unit} under space group {sg.xhm()!r}, whose "
                     f"symmetry makes {name} equal to {source}. The two agree "
                     f"{why}, so {name} was read as {target}{unit} "
                     f"({delta:+.3g}{unit} corrected)."),
            suggestion=(f"If {name} differs from {source} in the specimen, give "
                        f"the phase a space group that leaves {name} free."),
        ))
    return out


def _cell_through_the_parent(sg, cell: dict[str, float], source, parent, path: str,
                             diagnostics: list[Diagnostic] | None):
    """The cell of a child whose group the table lacks: its parent's plus strains.

    :func:`~rietx.crystallography.parent_record.parent_cell_from_file` splits
    it from the digits the block prints.  A value the operations move by more
    than its own precision (its su, else half a unit of its last digit), and by
    no more than the printed digits allow, is reported as
    ``CIF_CELL_TIE_CORRECTED``, as a tied value is.
    """
    half, has_su, precision = {}, {}, {}
    for name, token in _printed_cell_tokens(source).items():
        known = _token_of(token, cell[name])
        half[name] = 0.0 if known is None else float(_printed_half(known))
        su = _su_of(source, name)
        su = su or None                   # an su of 0 says nothing: its last digit weighs it
        has_su[name] = su is not None
        precision[name] = half[name] if su is None else su
    # A writer that prints each number in full drops its trailing zeros, so a
    # number without an su shows as many decimals as the longest of its kind.
    shown = dict(precision)
    for kind in (("a", "b", "c"), ("alpha", "beta", "gamma")):
        bare = [n for n in kind if half[n] > 0.0 and not has_su[n]]
        shown.update(dict.fromkeys(bare, min((half[n] for n in bare), default=0.0)))
    record, derived, moved = parent_record.parent_cell_from_file(
        sg, cell, half, precision, shown, parent, path)
    if diagnostics is not None:
        for name, (was, now) in moved.items():
            unit = " Å" if name in ("a", "b", "c") else "°"
            shift = now - was
            scale = precision[name] or abs(shift)
            own = ("its su" if has_su[name] else
                   "half a unit of its last printed digit")
            diagnostics.append(Diagnostic(
                level="warning", code="CIF_CELL_TIE_CORRECTED",
                where=[f"phases.0.cell.{name}"],
                message=(f"{path} stores {name} = {was}{unit}, and the operations of "
                         f"{sg.xhm()!r} tie it to the other cell parameters at "
                         f"{now:.6g}{unit}, the value nearest the printed six that has "
                         f"their symmetry (each weighted by its printed precision). "
                         f"That is a shift of {shift:+.3g}{unit}, {abs(shift) / scale:.1f} "
                         f"times {own} ({scale:.3g}{unit}). The digits of the other "
                         f"parameters allow it, so {name} was read as {now:.6g}{unit}."),
                suggestion=(f"If {name} differs from that in the specimen, give the "
                            f"phase the operations of the lower symmetry it has."),
            ))
    return record, derived


def _su_of(source, name: str) -> float | None:
    """The su the block gives this cell parameter, in its unit, or ``None``:
    inside the value, ``5.5396(2)`` → 2e-4, or as a number in its own ``_su``
    item, which the core dictionary holds equivalent."""
    tag = f"length_{name}" if name in ("a", "b", "c") else f"angle_{name}"
    raw = source.find_value(f"_cell_{tag}") or source.find_value(f"_cell.{tag}")
    apart = source.find_value(f"_cell_{tag}_su") or source.find_value(f"_cell.{tag}_su")
    if raw is not None:
        held = re.fullmatch(r"\s*([^()\s]+)\((\d+)\)\s*", gemmi.cif.as_string(raw))
        number = _printed_decimal(held.group(1)) if held else None
        if held and number is not None:
            return float(int(held.group(2)) * Decimal(1).scaleb(number.as_tuple().exponent))
    if apart is not None:
        number = _printed_decimal(gemmi.cif.as_string(apart))
        if number is not None:
            return float(number)
    return None


def _parent_not_kept(parent, sg, path: str) -> Diagnostic:
    """``CIF_PARENT_NOT_KEPT``: the file names a parent this phase does not record.

    The group has a tabulated type here, so the cell refines under its own
    constraints and nothing needs the parent; dropping it unsaid would let the
    reader believe the phase came back as it was written (#2466).
    """
    said = " and ".join(f"{tag} {value!r}" for tag, value in zip(
        parent_record.WRITTEN_TAGS, (parent.symbol, parent.transform), strict=True)
        if value is not None)
    checked = ("The file's operations fit that parent."
               if parent.unread is None else
               f"The parent was not matched to the file's operations: {parent.unread}.")
    return Diagnostic(
        level="info", code="CIF_PARENT_NOT_KEPT", where=["phases.0.parent_cell"],
        message=(f"{path} states a parent structure, {said}, and the phase was read "
                 f"without it: its own group, {sg.xhm()!r}, gives the cell its "
                 f"constraints, so the parent is not needed. {checked}"),
        suggestion=("To refine distortion-mode amplitudes, state the child against its "
                    "parent with displacive_statement, which needs the parent's own "
                    "structure. Where rietx wrote the file, the structure's JSON "
                    "(Structure.model_dump_json) keeps what a CIF leaves out."))


def normalize_cif_species(species: str) -> tuple[str, str | None]:
    """Map the two wild CIF type-symbol forms onto the canonical grammar.

    Both form-factor lookups parse an element symbol with an optional
    *trailing* charge (``"Cl1-"``); two forms found in real repositories fail
    that grammar: a **sign-first charge** (``"O-2"``, ``"Ni+3"`` — ICSD
    exports) and a **site label in the type-symbol column** (``"O1"``,
    ``"Cl1"`` — AMCSD-derived files).  This rewrites those onto the canonical
    form, keeping the ion when one was written (``"O-2"`` → ``"O2-"``, so an
    ionic f₀ still resolves) and only when the result actually resolves in
    the Waasmaier-Kirfel table — a symbol this function cannot help
    (``"Wat"``, ``"Xx1"``) passes through verbatim to fail with the lookup's
    own message rather than be half-rewritten. ``"D1"`` reads as deuterium
    (an isotope is its element to X-rays, issue #552), but ``"T1"`` is never
    read as tritium: ``T1``, ``T2`` are the tetrahedral-site labels of every
    zeolite framework, so the rewrite would make a Si/Al site hydrogen.

    Returns ``(species, note)`` where ``note`` names the form that was
    rewritten, or is ``None`` when the input is untouched.  Lives here rather
    than in the lookups because the CIF reader is where a substitution can be
    recorded as provenance; ``scattering.normalize_species`` and
    ``dispersion.normalize_element`` stay strict for hand-built structures.
    """
    from .scattering import normalize_species

    s = species.strip()
    if _CANONICAL_SPECIES.match(s):
        return species, None
    if m := _SIGN_FIRST_CHARGE.match(s):
        candidate = f"{m.group(1).capitalize()}{m.group(3)}{m.group(2)}"
        note = "sign-first charge"
    elif m := _SITE_LABEL.match(s):
        candidate = m.group(1).capitalize()
        if candidate == "T":   # a zeolite T-site label, not tritium (above)
            return species, None
        note = "site label in the type-symbol column"
    else:
        return species, None
    try:
        normalize_species(candidate)
    except KeyError:
        return species, None
    return candidate, note


def _label_species(label: str) -> tuple[str, str | None]:
    """The species an atom site label states, and :func:`normalize_cif_species`'
    note on what was rewritten, ``None`` where the label is the symbol already.

    For a file that states no ``_atom_site_type_symbol``: the core dictionary
    then has "component 0 of the ``_atom_site.label``" give the atom type.
    Component 0 is an element symbol, with an oxidation state where digits and
    a sign follow it, and component 1 starts with a digit that no sign follows
    (``cif_core.dic``, ``templ_attr.cif`` ``label_component``; their examples
    are ``Fe3+17``, ``Ca3g28`` and ``H*251``).  So ``Fe3+`` is Fe3+ and ``C1A``
    is C.  An oxidation state is read only where nothing else can be meant:
    ``C1-2`` may join two numbers, and ``O-1`` puts the sign first, so each
    reads as the element.

    A label that states no element passes through, to fail with the lookup's
    own message: ``Wat1`` and ``M1``, the tetrahedral site ``T1``, which is no
    tritium (:func:`normalize_cif_species`), and ``Al/Si1``, which names two.
    """
    from .scattering import normalize_species

    m = _LABEL_ELEMENT.match(label.strip())
    if m is None or m["element"] == label.strip() or re.search(r"[/,&]", label):
        return label, None
    element = m["element"].capitalize()
    try:
        normalize_species(element)
    except KeyError:
        return label, None
    if element == "T":
        return label, None
    if m["charge"]:
        return element + m["charge"], "the ion its atom site label states"
    return element, "the element its atom site label starts with"


def _names_no_scatterer(species: str) -> bool:
    """True where neither scattering table reads ``species``, so that no fit of
    either radiation can use the atom."""
    from .neutron import b_coh
    from .scattering import normalize_species

    for lookup in (normalize_species, b_coh):
        try:
            lookup(species)
        except KeyError:
            continue
        return False
    return True


def _formula_elements(formula: str) -> frozenset[str] | None:
    """The elements of a ``_chemical_formula_sum``, or None where it is not
    wholly element symbols with counts.

    ``D`` and ``T`` count as H.  Two capitals together in a word without lower
    case give every reading that is made of elements: ``AL2`` is Al, and
    ``CO2`` is C, O and Co.  Three together (``CUSO4``) have no one reading and
    give None.
    """
    def known(symbol: str) -> bool:
        return symbol in ("D", "T") or gemmi.Element(symbol).atomic_number > 0

    found: set[str] = set()
    for word in formula.split():
        if word.islower():          # a formula in lower case: "cu o2"
            word = word.capitalize()
        if (re.search(r"[A-Z]{3}", word)
                or not re.fullmatch(r"(?:[A-Z][a-z]?(?:\d+(?:\.\d*)?|\.\d+)?)+", word)):
            return None
        for token in re.findall(r"[A-Z][a-z]|[A-Z]{2}(?![a-z])|[A-Z]", word):
            readings = [list(token) if token.isupper() else [token]]
            if len(token) == 2 and word.isupper():
                readings.append([token.capitalize()])
            real = [s for symbols in readings if all(map(known, symbols)) for s in symbols]
            if not real:
                return None
            found.update(real)
    return frozenset("H" if s in ("D", "T") else s for s in found) or None


def _doubtful_species(path: str, block, atoms: list[Atom], from_label: set[str]
                      ) -> list[Diagnostic]:
    """What the reader could not settle about the atoms' elements, each fact in
    one warning (issue #752).

    ``CIF_SPECIES_UNREAD`` lists the atoms no element was read for.
    ``CIF_SPECIES_NOT_IN_FORMULA`` lists those of ``from_label``, whose element
    came from the atom label, where the file's own formula has no such element.
    """
    from .dispersion import normalize_element

    def fixes(found) -> str:
        """Four assignments in full, then the index alone: a mineral file can
        name sixty such atoms."""
        spelt = [f'structure.phases[0].atoms[{k}].species = "<element>"'
                 for k in list(found)[:4]]
        rest = ", ".join(f"atoms[{k}]" for k in list(found)[4:])
        return "; ".join([*spelt, *([f"and the same for {rest}"] if rest else [])])

    def where(found) -> list[str]:
        return [f"{_atom_paths.base(0, atoms, k)}.species" for k in found]

    out: list[Diagnostic] = []
    unread = [k for k, a in enumerate(atoms) if _names_no_scatterer(a.species)]
    if unread:
        named = ", ".join(
            repr(atoms[k].label) + ("" if atoms[k].species == atoms[k].label
                                    else f" (species {atoms[k].species!r})")
            for k in unread)
        out.append(Diagnostic(
            level="warning", code="CIF_SPECIES_UNREAD", where=where(unread),
            message=f"{path}: no element could be read for {named}.",
            suggestion=f"Name each element before a fit: {fixes(unread)}"))
    formula = " ".join(gemmi.cif.as_string(
        block.find_value("_chemical_formula_sum")
        or block.find_value("_chemical_formula.sum") or "?").split())
    elements = _formula_elements(formula)
    if elements is None:
        return out
    foreign: dict[int, str] = {}
    for k, atom in enumerate(atoms):
        if atom.label not in from_label:
            continue
        try:
            element = normalize_element(atom.species)
        except KeyError:            # unread, or a form only the neutron table reads
            continue
        if element not in elements:
            foreign[k] = element
    if foreign:
        named = ", ".join(f"{atoms[k].label!r} was read as {element}"
                          for k, element in foreign.items())
        out.append(Diagnostic(
            level="warning", code="CIF_SPECIES_NOT_IN_FORMULA", where=where(foreign),
            message=(f"{path}: the file's formula {formula!r} does not have every "
                     f"element read from its atom labels: {named}."),
            suggestion=("If an atom is another element, name it before a fit: "
                        + fixes(foreign))))
    return out


def species_spelling_hint(species: str) -> str:
    """A refusal-message suffix naming the spelling that would resolve, or ``""``.

    Only the **sign-first charge** form (``"O-2"``, ``"Cu+1"`` — what ICSD
    exports and TOPAS writes) earns a hint: it is by far the commonest wild
    spelling reaching a hand-built structure, and the fix is unambiguous
    (``O2-``, ``Cu1+``).  Everything else returns empty — a three-letter typo
    (``"Wat"``) or a bare label (``"O1"``) has no single obvious correction to
    offer.

    Delegates to :func:`normalize_cif_species` rather than matching the pattern
    again, so the rewrite is **resolved before it is offered**.  Matching alone
    would hand out spellings that fail exactly as the input did — ``"Xx+2"`` →
    ``"Xx2+"`` is no more readable than ``"Xx+2"``, and ``"Og+2"`` → ``"Og2+"``
    names a real element with no row in either table — sending the caller to
    edit a file for nothing.  The two functions then cannot disagree on the same
    input, because there is one decision, made once.

    The division of labour across that one decision:
    :func:`normalize_cif_species` *repairs* this form at read (with a
    ``CIF_SPECIES_NORMALISED`` diagnostic to record it, per ``io/CLAUDE.md``:
    repair only where you can say that you did), and the model-compile boundary
    — which has no diagnostics channel, so it raises rather than repairs —
    reuses the same resolved candidate only to *name* the fix in its refusal.

        >>> species_spelling_hint("Cu+1")
        '; the charge is written after the digits, so Cu1+'
        >>> species_spelling_hint("Xx+2"), species_spelling_hint("O1")
        ('', '')
    """
    candidate, note = normalize_cif_species(species)
    if note != "sign-first charge":
        return ""
    return f"; the charge is written after the digits, so {candidate}"


def _gemmi_or_value_error(call, path: str, what: str):
    """Run a gemmi call, converting **any** exception into a named ``ValueError``.

    `io/CLAUDE.md`'s rule for every reader in this package: it raises
    ``ValueError``/``OSError`` and **names the file**, never its parser's
    exception. gemmi's small-structure reader breaks that on a file that is not
    a CIF at all — an empty or truncated one raises a bare
    ``IndexError('vector')`` from the C++ side, which is a traceback on an API
    caller and a 500 on the GUI's upload route rather than "this file could not
    be read".

    Found by WP-1328's truncation arm in ``tests/test_readers_robust.py``,
    which until then covered the *pattern* readers only — so the structure
    reader had never been handed a file cut mid-token. Pre-existing: measured
    identically on the parent commit, on a plain nuclear CIF, so it is nothing
    the magnetic arm introduced.
    """
    try:
        return call()
    except (ValueError, OSError) as exc:
        raise type(exc)(f"{path}: {what}: {exc}") from exc
    except Exception as exc:                        # noqa: BLE001 - the point
        raise ValueError(
            f"{path}: {what}: {type(exc).__name__}: {exc} — this file does not "
            f"read as a CIF (an empty, truncated or non-CIF file reaches here)"
        ) from exc


def _file_text(path: str) -> tuple[str, str | None]:
    """The CIF's text by lines, and its characters unchanged if not UTF-8.

    A file that is not UTF-8 is decoded as Latin-1, which gives every byte its
    own character: a replacement character would make two labels that differ in
    one accented letter the same label.  A gzipped file, which
    ``gemmi.cif.read`` opens by itself, is decompressed first.

    The second text is for gemmi, which lets a quoted value hold a lone carriage
    return and ends an unclosed one at a newline: ``None`` for a UTF-8 file,
    which gemmi reads itself.
    """
    raw = Path(path).read_bytes()
    if raw.startswith(b"\x1f\x8b"):
        raw = gzip.decompress(raw)
    try:
        text, latin1 = raw.decode("utf-8"), None
    except UnicodeDecodeError:
        text = latin1 = raw.decode("latin-1")
    return text.replace("\r\n", "\n").replace("\r", "\n"), latin1


#: Characters a CIF value takes from a word processor rather than a keyboard:
#: the typographic quotes, which look like delimiters and are not ones.
_TYPOGRAPHIC_QUOTES = "\u2018\u2019\u201c\u201d"


def _syntax_fault(path: str, message: str) -> str | None:
    """What is at the place gemmi stopped, in words, or ``None``.

    gemmi reports a syntax error as ``file:line:column(offset): parse error``
    and nothing else.  On the MAGNDATA mirror (2026-10-06 sweep) every such
    stop is a malformed file, and nearly all have a cause that can be named
    from the bytes of that line: a byte that is not UTF-8 (a MacRoman or
    Latin-1 en dash in a CIF 2.0 file, which must be UTF-8), a typographic
    quote standing where a CIF quote was meant, a control character, or a
    quoted string not closed on its line.  Naming it turns "parse error" into
    the one edit that fixes the file.
    """
    m = re.search(r":(\d+):(\d+)\(\d+\): (.*)$", message)
    if m is None:
        return None
    line_no = int(m.group(1))
    try:
        lines = Path(path).read_bytes().split(b"\n")
    except OSError:
        return None
    if not 0 < line_no <= len(lines):
        return None
    raw = lines[line_no - 1].rstrip(b"\r")
    where = f"line {line_no}"
    try:
        line = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        byte = raw[exc.start]
        return (f"{where}, column {exc.start + 1}: byte 0x{byte:02X} is not "
                f"UTF-8 (a CIF 2.0 file must be UTF-8, and a CIF 1.1 file "
                f"ASCII; 0x{byte:02X} is typically a character saved in a "
                f"legacy encoding such as MacRoman or Latin-1, an en dash or "
                f"an accented letter). Re-save the file as UTF-8, or replace "
                f"the character")
    quotes = [c for c in line if c in _TYPOGRAPHIC_QUOTES]
    if quotes:
        return (f"{where}: the value uses typographic quotes "
                f"({' '.join(f'U+{ord(c):04X}' for c in sorted(set(quotes)))}), "
                f"which CIF does not read as delimiters. Replace them with "
                f"plain ' or \" quotes")
    control = [c for c in line if ord(c) < 32 and c != "\t"]
    if control:
        return (f"{where}: the line holds a control character "
                f"({' '.join(f'U+{ord(c):04X}' for c in sorted(set(control)))}), "
                f"which no CIF value may contain. Delete it")
    if "unterminated" in m.group(3):
        return (f"{where}: a quoted value is not closed on this line. A CIF "
                f"quoted string ends at a matching quote followed by "
                f"whitespace on the same line; a value that runs over lines "
                f"goes in a ;-delimited text field")
    words = line.split()
    if (len(words) >= 3 and words[0].startswith("_")
            and words[1][:1] not in ("'", '"', "[", "{")):
        return (f"{where}: the value of {words[0]} holds whitespace and is not "
                f"quoted. Quote it so it reads as one "
                f"value")
    if (words and not words[0].startswith(("_", "#", "'", '"', ";"))
            and words[0].lower() not in ("loop_", "global_")
            and not words[0].lower().startswith(("data_", "save_"))
            and re.fullmatch(r"[A-Za-z][\w.\-]*_[\w.\-]+", words[0])):
        return (f"{where}: {words[0]!r} stands where a tag is expected, and a "
                f"CIF tag starts with '_' — it looks like a tag that lost its "
                f"underscore")
    if any(ord(c) > 127 for c in line):
        return (f"{where}: the line holds a non-ASCII character outside a "
                f"quoted string; quote the value (CIF 2.0, UTF-8) or replace "
                f"the character")
    return None


def _number_fault(path: str, block, tags, label: str | None = None, *,
                  spelled: dict[str, str] | None = None) -> None:
    """Raise naming a numeric item gemmi read as NaN, which is a malformed number.

    gemmi returns NaN for a number it cannot parse (``5.12(3`` with the
    parenthesis unclosed, ``8.6l(2)`` with a letter for a digit), and the NaN
    then reached the schema as "value nan lies outside bounds" with no file,
    tag or value in the message.  Called only once a NaN has been found, or,
    for the cell, a null token that gemmi read as no number at all.

    A CIF null is refused the same way, by tag and site (issue #913, item 1).
    ``?`` means the value is unknown and ``.`` that it is inapplicable; neither
    is zero, and gemmi reads both as NaN for a coordinate.  The occupancy is the
    one exception: its null reads by the core dictionary's default, which is
    the caller's business (:func:`structure_from_cif`), so it is skipped here.
    ``spelled`` maps a DDL1 tag to the DDLm spelling the file holds
    (:func:`_read_ddlm_names`), so the message names the file's own tag.
    """
    for tag in tags:
        shown = (spelled or {}).get(tag.lower(), tag)
        values = ([block.find_value(tag)] if label is None else
                  [row[1] for row in block.find("_atom_site_", ["label",
                                                                tag[11:]])
                   if row.str(0) == label])
        for value in values:
            if value is None:
                continue
            if value in ("?", "."):
                if tag == "_atom_site_occupancy":
                    continue
                where = "" if label is None else f" for site {label!r}"
                meaning = "unknown" if value == "?" else "inapplicable"
                remedy = (_CELL_REMEDY if tag.startswith("_cell_") else
                          "State the number; a file from a source that writes "
                          "0 as '.' needs that repair before it is read")
                raise ValueError(
                    f"{path}: {shown}{where} is {value!r}, which CIF reads as "
                    f"{meaning}, not as a number, and this reader has no value "
                    f"to put in its place. {remedy}")
            if math.isnan(gemmi.cif.as_number(value)):
                where = "" if label is None else f" for site {label!r}"
                raise ValueError(
                    f"{path}: {shown}{where} is {value!r}, which is not a CIF "
                    f"number (digits, an optional exponent and an optional "
                    f"standard uncertainty in parentheses, as in '5.4307(2)')")


#: What a cell item asks for where the space group cannot be used to fill it
#: (:func:`_fill_cell`).
_CELL_REMEDY = ("State all six cell lengths and angles as numbers, also one the "
                "space group fixes (an angle of 90° or 120°, a length equal to "
                "another)")

#: The six core cell items by cell name, in the order gemmi asks for them.
_CELL_TAGS = {name: f"_cell_{item}" for name, item in (
    ("a", "length_a"), ("b", "length_b"), ("c", "length_c"),
    ("alpha", "angle_alpha"), ("beta", "angle_beta"), ("gamma", "angle_gamma"))}

#: The two core tags of the Hermann-Mauguin symbol.
_HM_TAGS = ("_space_group_name_H-M_alt", "_symmetry_space_group_name_H-M")


class _CellFill(NamedTuple):
    """One cell item :func:`_fill_cell` supplied."""

    name: str              #: cell name, ``"b"``
    value: float           #: Å or degrees
    equal_to: str | None   #: the stated name it equals, or ``None`` for a fixed angle
    written: str | None    #: ``"?"`` or ``"."``, or ``None`` where the item is absent


def _named_settings(symbol: str) -> dict[str, gemmi.SpaceGroup]:
    """Every tabulated setting an H-M symbol can mean, keyed by extended symbol.

    A bare ``R -3 m`` leaves its axes open and a bare ``P n n n`` its origin, so
    gemmi is asked with the angles of each axis choice and for each origin.  A
    monoclinic short symbol (``P 21/m``) leaves out the axes written ``1``, and
    with them which axis is unique.
    """
    found = {sg.xhm(): sg for alpha, gamma in ((90.0, 120.0), (60.0, 60.0))
             for origin in ("1", "2")
             if (sg := gemmi.find_spacegroup_by_name(symbol, alpha, gamma,
                                                     origin)) is not None}

    def short(sg) -> list[str]:
        return [part for part in sg.hm.split() if part != "1"]

    for sg in list(found.values()):
        if (sg.crystal_system_str() == "monoclinic"
                and "".join(symbol.split()).lower() == "".join(short(sg)).lower()):
            found.update({other.xhm(): other for other in gemmi.spacegroup_table()
                          if other.number == sg.number and short(other) == short(sg)})
    return found


def _stated_settings(source, small, spelled: dict[str, str]
                     ) -> tuple[list[gemmi.SpaceGroup], str]:
    """The settings every space-group statement of the block allows, and why none.

    A CIF states its group up to four ways: an operator loop, a Hall symbol, an
    H-M symbol under either tag, and a number.  Each allows a set of tabulated
    settings and the answer is the settings in all of them.  It is empty, with
    the reason, where the block states none, where one names no tabulated
    setting, and where they disagree.  An H-M symbol the tables do not name
    (``P4(2)/mnm``) is passed over where another statement names one, as the
    reader does for a whole cell.  ``small`` is gemmi's reading of the
    block, asked for the loop and the Hall symbol; its group is overwritten.
    """
    said: list[tuple[str, dict[str, gemmi.SpaceGroup]]] = []
    unnamed: list[str] = []
    for present, order, what in ((small.symops, "S", "its operator loop"),
                                 (small.spacegroup_hall, "H",
                                  f"its Hall symbol {small.spacegroup_hall!r}")):
        if present:
            small.determine_and_set_spacegroup(order)
            sg = small.spacegroup
            said.append((what, {} if sg is None else {sg.xhm(): sg}))
    for tag in _HM_TAGS:
        raw = source.find_value(tag)
        if raw is not None and not gemmi.cif.is_null(raw):
            symbol = gemmi.cif.as_string(raw).strip()
            shown = f"{spelled.get(tag.lower(), tag)} {symbol!r}"
            said.append((shown, _named_settings(symbol)))
            if not said[-1][1]:
                unnamed.append(shown)
    if small.spacegroup_number:
        said.append((f"space group number {small.spacegroup_number}",
                     {sg.xhm(): sg for sg in gemmi.spacegroup_table()
                      if sg.number == small.spacegroup_number}))
    if not said:
        return [], "the file names no space group to take it from"
    if len(unnamed) < len(said):
        said = [pair for pair in said if pair[0] not in unnamed]
    for what, settings in said:
        if not settings:
            return [], f"{what} names no setting this reader can take it from"
    common = [sg for xhm, sg in said[0][1].items()
              if all(xhm in settings for _, settings in said)]
    if not common:
        return [], ("the file's statements of its space group disagree: "
                    + ", ".join(what for what, _ in said))
    return common, ""


def _angles_contradict(sg, stated: dict[str, float]) -> bool:
    """Whether the angles a file states rule ``sg`` out, by the band
    (:data:`CIF_ANGLE_CORRECT_MAX_DEG`) past which the reader calls an angle and
    a symbol contradictory."""
    cons = cell_constraints(sg)
    if any(abs(stated[name] - fixed) > CIF_ANGLE_CORRECT_MAX_DEG
           for name, fixed in cons.fixed_angles.items() if name in stated):
        return True
    # rhombohedral axes tie the three angles to one another
    equal = [stated[name] for name in ("alpha", "beta", "gamma") if name in stated
             and cons.ties.get(name, name) == "alpha"]
    return bool(equal) and max(equal) - min(equal) > CIF_ANGLE_CORRECT_MAX_DEG


def _left_out(missing: dict[str, str | None], spelled: dict[str, str]) -> str:
    """The tags of the missing items, as the file spells them, each null one with
    what the file wrote."""
    return ", ".join(spelled.get(_CELL_TAGS[name], _CELL_TAGS[name]) + ("" if token is None else f" (written {token!r})")
                     for name, token in missing.items())


def _fill_cell(path: str, source, small, *, magnetic: bool,
               spelled: dict[str, str]) -> list[_CellFill]:
    """Write into the block each cell item it does not state and symmetry gives.

    gemmi sets a cell only where all six items are stated together.  Otherwise
    it keeps its default, 1, 1, 1, 90, 90, 90, so a rutile file without its b
    lost all six numbers without a diagnostic (WP-1933).  An item the space
    group ties or fixes is supplied from ``symmetry.complete_cell`` and
    returned, so the caller can say so; any stated item of a tied set supplies
    the others.  An item written ``?`` or ``.`` is filled as an absent one is
    (both the maintainer's rulings, 2026-12-22, ``docs/rulings.md``).

    Only a certain setting fills.  Where the file's statements of its group
    allow several settings (a bare R symbol on either axes), the stated angles
    may rule some out, and the rest have to give the same value.  Everything
    else is refused naming each missing tag: an item symmetry leaves free, a
    group that is absent, contradicted or not settled.  No angle defaults to
    90°: COMCIFS withdrew that default in 2018 (COMCIFS/cif_core issue 57).
    A magnetic CIF is refused too, until issue #1075 rules on it.
    """
    raw = {name: next(iter(source.find_values(tag)), None)
           for name, tag in _CELL_TAGS.items()}
    # a magCIF's null keeps the refusal it had, with its absent item beside it
    missing = {name: value for name, value in raw.items()
               if value is None or (gemmi.cif.is_null(value) and not magnetic)}
    if not missing:
        return []
    # a malformed number is named for what it is before it can supply another
    _number_fault(path, source, [_CELL_TAGS[n] for n in raw if n not in missing],
                  spelled=spelled)
    head = f"{path} states no {_left_out(missing, spelled)}"

    if magnetic:
        raise ValueError(f"{head}, and this reader fills in no cell item of a "
                         f"magnetic CIF. {_CELL_REMEDY}")
    settings, why = _stated_settings(source, small, spelled)
    if not settings:
        raise ValueError(f"{head}, and {why}. {_CELL_REMEDY}")

    stated = {name: gemmi.cif.as_number(token) for name, token in raw.items()
              if name not in missing}
    settings = [sg for sg in settings if not _angles_contradict(sg, stated)] or settings
    fills: list[list[_CellFill]] = []
    needs: list[str] = []
    for sg in settings:
        ties = cell_constraints(sg).ties
        supplier = {}
        for name in free_cell_names(sg):
            tied = [name, *(other for other, root in ties.items() if root == name)]
            supplier[name] = next((n for n in tied if n in stated), None)
            if supplier[name] is None:
                needs.append(f"{sg.xhm()!r} does not give {' or '.join(tied)}")
        if None in supplier.values():
            continue
        cell = complete_cell(sg, {name: stated[n] for name, n in supplier.items()})
        fills.append([_CellFill(name, cell[name], supplier.get(ties.get(name, name)),
                                token) for name, token in missing.items()])
    if len(fills) == len(settings) and all(fill == fills[0] for fill in fills):
        for name, value, equal_to, token in fills[0]:
            # the supplier's own digits, since the tie check reads its band off
            # the last one printed
            digits = None if equal_to is None else _printed_decimal(raw[equal_to])
            printed = repr(value) if digits is None else str(digits)
            tag = _CELL_TAGS[name]
            beside = source.find_loop(next(iter(_CELL_TAGS[n] for n in stated)))
            if token is not None:
                source.find_values(tag)[0] = printed
            elif (loop := beside.get_loop()) is not None:
                loop.add_columns([tag], printed)
            else:
                source.set_pair(tag, printed)
        return fills[0]
    if len(settings) == 1:
        raise ValueError(f"{head}, and space group {'; '.join(needs)}. State the "
                         f"number in the file")
    raise ValueError(f"{head}, and what the file says of its space group leaves "
                     f"the value open between "
                     f"{', '.join(repr(sg.xhm()) for sg in settings)}. "
                     f"{_CELL_REMEDY}")


def _report_filled_cell(path: str, sg, cell: dict[str, float],
                        filled: list[_CellFill],
                        diagnostics: list[Diagnostic] | None,
                        spelled: dict[str, str]) -> None:
    """Hold a filled cell to the group the reader resolved, then report the fill.

    :func:`_fill_cell` works before gemmi resolves the group, since gemmi reads
    a bare R symbol's axes off the cell.  So the finished cell is checked
    against ``sg`` by the parameter table's own two tests: a stated number that
    contradicts the symbol is refused here, never used to fill another.
    """
    left_out = _left_out({fill.name: fill.written for fill in filled}, spelled)
    given = ", ".join(
        f"{fill.name} = {'' if fill.equal_to is None else fill.equal_to + ' = '}"
        f"{cell[fill.name]:.10g}{' Å' if fill.name in ('a', 'b', 'c') else '°'}"
        for fill in filled)
    try:
        check_cell_angles(sg, cell)
        check_cell_ties(sg, cell)
    except ValueError as exc:
        raise ValueError(f"{path} states no {left_out}. Filled in from symmetry "
                         f"({given}), its cell contradicts its space group: "
                         f"{exc}") from exc
    if diagnostics is None:
        return
    # no cell value depends on an origin choice, so none is claimed here
    group = sg.hm if sg.ext in ("1", "2") else sg.xhm()
    diagnostics.append(Diagnostic(
        level="warning", code="CIF_CELL_FILLED_FROM_SYMMETRY",
        where=[f"phases.0.cell.{fill.name}" for fill in filled],
        message=(f"{path} states no {left_out}. Its space group {group!r} "
                 f"gives {given}, and the cell was read with that."),
        suggestion=("Compare the cell with the source of the file. If the source "
                    "gives another value, the space group or the stated number "
                    "is wrong."),
    ))


def _refuse_cell_items_apart(path: str, block) -> None:
    """Raise where the six cell items are not together, which gemmi needs: it
    keeps its default cell for a block with some in a loop and some outside it."""
    if not block.find("_cell_", [tag.removeprefix("_cell_")
                                 for tag in _CELL_TAGS.values()]):
        raise ValueError(f"{path} states its six cell items in different places, "
                         f"some in a loop and some outside it, and this reader "
                         f"takes them only together. State each as a single "
                         f"item, outside any loop")


def _impossible_cell(path: str, block, tags, spelled: dict[str, str]) -> None:
    """Raise naming a cell number no lattice can have.

    A length at or below zero, an angle outside 0 to 180 degrees with both ends
    excluded, and three angles that close on no solid corner: each such cell
    encloses no volume, so no specimen has it.  Each read in silence, a zero
    length as 0.0 Å, and a negative length or an angle past 180 went on to give
    d-spacings (WP-1933).
    The core dictionary's ranges (``0.0:`` and ``0.0:180.0``) admit the zeros.

    Read off the tokens, before gemmi builds anything: gemmi raises on a zero
    angle, and that error said the file does not read as a CIF.  An item that
    is absent, null or malformed is passed over here, since
    :func:`_fill_cell` and :func:`_number_fault` name those.  The three
    angles are compared as the decimals the file prints: a binary float sum put
    10.7 + 34.2 a rounding above 44.9 on one Python and not on another.
    """
    angles = []
    for tag in tags:
        raw = block.find_value(tag)
        value = math.nan if raw is None else gemmi.cif.as_number(raw)
        if math.isnan(value):
            continue
        length = tag.startswith("_cell_length_")
        if not length and (said := _printed_decimal(gemmi.cif.as_string(raw))) is not None:
            angles.append(said)
        if value > 0.0 and (length or value < 180.0):
            continue
        allowed = ("a cell length is above 0 Å" if length else
                   "a cell angle lies between 0° and 180°, both excluded")
        raise ValueError(f"{path}: {spelled.get(tag, tag)} is {raw}, and "
                         f"{allowed}. Correct the "
                         f"number in the file")
    if len(angles) == 3 and (sum(angles) >= 360
                             or 2 * max(angles) >= sum(angles)):
        shown = ", ".join(f"{said}°" for said in angles)
        raise ValueError(f"{path}: the cell angles {shown} form no cell: the "
                         f"three add up to less than 360°, and each is less "
                         f"than the other two together. Correct the angle that "
                         f"is wrong")


def _closed_operations(triplets) -> tuple[np.ndarray, np.ndarray] | None:
    """The listed operations as integer arrays, or ``None`` where they are no group.

    Rotations and translations are taken in gemmi's units of 1/``Op.DEN``,
    translations modulo one cell, so the closure test is exact: every product
    of two listed operations must be listed.  A list gemmi cannot parse is
    ``None`` too, since there is then nothing to compare.
    """
    try:
        ops = [gemmi.Op(str(t)).wrap() for t in triplets]
    except (RuntimeError, ValueError):
        return None
    den = gemmi.Op.DEN
    rot = np.array([op.rot for op in ops], dtype=np.int64)
    tran = np.array([op.tran for op in ops], dtype=np.int64) % den
    listed = {r.tobytes() + t.tobytes() for r, t in zip(rot, tran)}
    rr = np.einsum("aij,bjk->abik", rot, rot) // den
    tt = (np.einsum("aij,bj->abi", rot, tran) // den + tran[:, None, :]) % den
    for r, t in zip(rr.reshape(-1, 3, 3), tt.reshape(-1, 3)):
        if r.tobytes() + t.tobytes() not in listed:
            return None
    return rot // den, tran / den


def _spglib_type(arrays: tuple[np.ndarray, np.ndarray]):
    """The space-group type of a closed operation list, or ``None``."""
    import spglib

    # spglib says "no match" as None or as SpglibError depending on a
    # process-wide flag (magnetic.operators.identification says why)
    try:
        return spglib.get_spacegroup_type_from_symmetry(
            np.ascontiguousarray(arrays[0], dtype="intc"), arrays[1])
    except spglib.error.SpglibError:
        return None


def _refuse_operators_against_symbol(path: str, block, hm: str, triplets, *,
                                     spelled: dict[str, str] | None = None) -> None:
    """Refuse a file whose operator loop is a different group from its H-M symbol.

    Issue #913, item (3), ruled "minimum" by the maintainer on 2026-11-02.
    gemmi takes the loop's group where the loop is a tabulated setting and the
    symbol otherwise, so a loop that lost a centring (C2/m written over the
    four operations of P2/m) or a generator (P6₁ under ``P 61 2 2``) built the
    smaller group, half the atoms, with nothing said.  Here the group the loop
    generates is identified by type (spglib, any setting or origin) and
    compared with the symbol's type, and its pure translations (the centring)
    are counted against those of the symbol's tabulated setting.  The same type
    with the same number of centring translations is a choice of setting or
    origin and passes, as before.  A different type is a contradiction the
    reader cannot settle, and so is the same type with another centring: a
    non-standard centred setting of a primitive type (``B 1 21 1``, ``C -1``,
    ``I -1``) whose loop lost its centring is still type 4 or 2, but has half
    the operations.  Either way the reader names both groups and stops.  The
    two settings of an R group are exempt from the count, since a loop on
    rhombohedral axes (1 translation) under a bare ``R`` symbol (hexagonal
    axes, 3) is the same group.  No keyword overrides it.

    A loop that is no group is left alone (the symbol is read, as before), as
    is a symbol gemmi cannot name: the declined part of the ruling.
    """
    symbol = gemmi.find_spacegroup_by_name(hm.strip().strip("'\""))
    arrays = _closed_operations(triplets)
    if symbol is None or arrays is None:
        return
    found = _spglib_type(arrays)
    if found is None:
        return
    centring = len(symbol.operations().cen_ops)
    translations = int(np.all(arrays[0] == np.eye(3, dtype=np.int64), axis=(1, 2)).sum())
    if int(found.number) == symbol.number and (
            translations == centring or symbol.hm.startswith("R")):
        return
    generated = gemmi.find_spacegroup_by_number(int(found.number))
    tag = next((t for t in ("_space_group_symop_operation_xyz",
                            "_symmetry_equiv_pos_as_xyz")
                if block.find_values(t)), "operator")
    tag = (spelled or {}).get(tag.lower(), tag)
    lattice = ("" if int(found.number) != symbol.number else
               f" with {translations} pure translation"
               f"{'s' if translations != 1 else ''} a cell against the symbol's "
               f"{centring}")
    # the loop lists x,y,z alone (one operation) under a symbol that is not
    # P 1: two shapes write it, and each has its own remedy (maintainer's
    # ruling, 2026-11-18).  A centred P1 loop has type 1 too, but "write 'P 1'"
    # would drop its centred copies, so it keeps the short remedy
    remedy = ("correct the symbol or the loop" if len(triplets) != 1 else
              "if the listed atoms are the whole cell, write 'P 1' as the "
              "symbol or drop the symbol; if they are only the asymmetric "
              "unit, the loop was dropped: delete the loop and the structure "
              "is built from the symbol")
    raise ValueError(
        f"{path}: the H-M symbol {hm.strip()!r} names {symbol.hm} (No. "
        f"{symbol.number}, {len(symbol.operations())} operations a cell), and "
        f"the {tag} loop's {len(triplets)} operations generate a group of type "
        f"{generated.hm} (No. {generated.number}){lattice}: a different group, "
        f"not another setting or origin of the same one. One of the two "
        f"statements is wrong and the file does not say which, so it is not "
        f"read; {remedy}")


def _untabulated_loop_group(triplets) -> OperatorGroup | None:
    """The operator loop's own group where no tabulated setting has its operations.

    ``None`` where a tabulated setting has them (gemmi has taken it), where the
    loop is no group, and where the rotations are in no tabulated orientation,
    which leaves the cell ties undefined (``symmetry._closest_type``).

    gemmi looks a loop up in its table and, finding nothing, falls back on the
    H-M symbol, whose tabulated operations then act on coordinates stated at
    another origin.  Quartz over ``y,x,1/3-z`` is the common case: Si at
    (x, 0, 0) lies on that file's two-fold axis and on none of the table's
    ``P 31 2 1``, so the site read as six atoms where the file means three.
    The core dictionary has the operations define the group, and the symbol's
    type has been checked against theirs already
    (:func:`_refuse_operators_against_symbol`), so the list is carried under
    the bracketed label a magCIF's own group takes (``magcif.UNNAMED_NOTE``).
    """
    if _closed_operations(triplets) is None:
        return None
    # one row per operation: a repeated row is no second operation
    xyz = tuple(dict.fromkeys(gemmi.Op(str(t)).wrap().triplet() for t in triplets))
    if gemmi.find_spacegroup_by_ops(_ops_from_xyz(xyz)) is not None:
        return None
    if _closest_type(xyz) is None:
        return None
    found = _spglib_type(_closed_operations(xyz))
    closest = (_closest_type(xyz) if found is None else
               gemmi.find_spacegroup_by_number(int(found.number)))
    return OperatorGroup(label=unnamed_label(closest.hm, magcif.UNNAMED_NOTE),
                         xyz=xyz)


#: Two occupancies agree, and two sites fill a position without overfilling it,
#: to within this (absolute).  Occupancies are quoted to two or three decimals
#: with su up to a few 1e-3, so two refined values summing to 1.004
#: (0.523(1) + 0.481(1)) are a quoted split, not an overfill; 0.01 is the sum
#: of two roundings to the second decimal, the coarsest a file prints.
OCCUPANCY_TOLERANCE = 0.01

#: Two statements of one site agree on their displacement to within this
#: (U, Å²).  Two copies of one value differ by at most 1e-4 where U is printed to
#: four decimals, by 1.3e-4 where B is printed to two, and by 1.1e-4 across the two; the
#: rest is margin.
#: Isotropic B is held to the same bar through B = 8π²U.
DUPLICATE_U_TOLERANCE = 2e-4


def _coordinate_gap(d) -> float:
    """The largest |component| of a fractional difference, to the nearest lattice image.

    Rounded to 1e-9, so a coordinate exactly on a bar is inside it whatever its
    last bits are (0.335 - 0.33 is 5.0000000000000044e-3).
    """
    d = np.asarray(d, dtype=np.float64)
    return round(float(np.max(np.abs(d - np.round(d)))), 9)


def _past(excess: float, bar: float) -> bool:
    """Whether ``excess`` (signed) is more than ``bar``, rounded as
    :func:`_coordinate_gap` is: 0.51 - 0.50 is 1.0000000000000009e-2."""
    return round(excess, 9) > bar


def _merge_twins(path: str, sg, cell, atoms, diagnostics) -> list:
    """A site within :data:`TWIN_COORD_TOL` of a special position, put on it where the gate says.

    ``site_orbit`` snaps a site within ``SITE_TOL`` (1e-4, fractional) of a
    special position.  A file stating the 6h site (x, 2x, ¼) of P6₃/mmc as
    (0.828, 0.657, ¼) is 1e-3 off it, so every image counts as a distinct atom
    0.005 Å from its twin and the site scatters as two atoms per position.
    Where the special position is within :data:`TWIN_COORD_TOL` of every
    coordinate (fractional) and the occupancy summed over the atoms at that
    position, each × (images before / images after), is above 1
    (:func:`.twins.applied_twin_merges`, the one gate at every boundary), the
    unmerged model puts more than one atom at one place: the site is taken at
    the special position its orbit collapses to, and ``CIF_SITE_TWINS_MERGED``
    says so, with the site's atoms per cell before and after.  At most 1 the
    stated numbers read both as one atom off its position and as a split pair
    of part-atoms (#1088); the site is kept as stated and ``SITE_TWINS_KEPT``
    gives both readings.  A split site, whose images stay apart, is untouched.

    The rule is :func:`.symmetry.site_twin_merge`'s, which
    :func:`.twins.merge_site_twins` applies at every other boundary that builds
    or changes a structure (issue #1007, reported there as
    ``SITE_TWINS_MERGED``); this reader says the move on its own channel and
    leaves nothing for them to move.  The orbit
    and its collapse are those of International Tables for Crystallography
    vol. A (Wyckoff positions), with the tolerance-based site-symmetry search
    of Grosse-Kunstleve & Adams (2002), Acta Cryst. A58, 60.
    """
    from .twins import _content_change, _kept_message, applied_twin_merges

    xyzs = [np.array([a.x.value, a.y.value, a.z.value]) for a in atoms]
    applied, kept = applied_twin_merges(sg, cell, xyzs,
                                        [a.occ.value for a in atoms])
    out = []
    for j, atom in enumerate(atoms):
        xyz = xyzs[j]
        if j in kept and diagnostics is not None:
            merge = kept[j]
            message, suggestion = _kept_message(
                atom, None, path, xyz, merge,
                [float(v) for v in merge.position])
            diagnostics.append(Diagnostic(
                level="warning", code="SITE_TWINS_KEPT", where=[atom.label],
                value=merge.gap, message=message, suggestion=suggestion))
        merge = applied.get(j)
        if merge is None:
            out.append(atom)
            continue
        gap = merge.gap
        snapped = [float(v) for v in merge.position % 1.0]
        out.append(atom.model_copy(update={
            n: getattr(atom, n).model_copy(update={"value": v})
            for n, v in zip("xyz", snapped)}))
        if diagnostics is not None:
            content = _content_change(atom.occ.value, merge)
            diagnostics.append(Diagnostic(
                level="warning", code="CIF_SITE_TWINS_MERGED",
                where=[atom.label], value=gap,
                message=(
                    f"{path}: site {atom.label!r} at "
                    f"{[round(float(v), 6) for v in xyz]} puts {merge.before} "
                    f"positions in the cell in pairs {gap:.2g} Å apart. It was "
                    f"read on the special position "
                    f"{[round(v, 6) for v in snapped]} "
                    f"({merge.after} positions), with its occupancy unchanged. "
                    f"{content}"),
                suggestion="Check the coordinates against the source."))
    return out


def _sites_listed_twice(sg, atoms) -> list[tuple[int, int]]:
    """``(i, j)``: site j within :data:`DUPLICATE_COORD_TOL` of an image of site i, overfilling it.

    Same species, occupancies summing above 1 by more than
    :data:`OCCUPANCY_TOLERANCE`: one orbit listed twice, which the forward
    model would count twice.  Site j is on the orbit of site i when some
    operation of the space group (International Tables vol. A; Grosse-Kunstleve
    & Adams 2002, Acta Cryst. A58, 60) carries i within
    :data:`DUPLICATE_COORD_TOL` of j on every axis.
    """
    ops = [(np.asarray(op.rot, dtype=np.float64) / gemmi.Op.DEN,
            np.asarray(op.tran, dtype=np.float64) / gemmi.Op.DEN)
           for op in sg.operations()]
    pairs = []
    for j, b in enumerate(atoms):
        xb = np.array([b.x.value, b.y.value, b.z.value])
        for i in range(j):
            a = atoms[i]
            if a.species != b.species or not _past(
                    a.occ.value + b.occ.value - 1.0, OCCUPANCY_TOLERANCE):
                continue
            xa = np.array([a.x.value, a.y.value, a.z.value])
            if any(_coordinate_gap(rot @ xa + tran - xb) <= DUPLICATE_COORD_TOL
                   for rot, tran in ops):
                pairs.append((i, j))
    return pairs


def _distinguishing_field(a, b) -> str | None:
    """The first thing, besides occupancy, that tells site ``a`` from site ``b``, or ``None``.

    Displacement to :data:`DUPLICATE_U_TOLERANCE`, the disorder assembly and
    group exactly: a copy that differs in any of them says something the
    site it repeats does not, so dropping it would discard a statement.
    """
    if _past(abs(a.biso.value - b.biso.value) / (8.0 * math.pi ** 2), DUPLICATE_U_TOLERANCE):
        return f"isotropic B ({a.biso.value:.4g} and {b.biso.value:.4g} Å^2)"
    if (a.aniso is None) != (b.aniso is None) or (
            a.aniso is not None and any(
                _past(abs(u - v), DUPLICATE_U_TOLERANCE)
                for u, v in zip(a.aniso.values(), b.aniso.values()))):
        return "anisotropic displacement"
    if a.disorder_assembly != b.disorder_assembly or a.disorder_group != b.disorder_group:
        return (f"disorder assembly or group "
                f"({(a.disorder_assembly, a.disorder_group)} and "
                f"{(b.disorder_assembly, b.disorder_group)})")
    return None


def _drop_listed_twice(path, atoms, twice, moment_labels, diagnostics,
                       moments=None, group=None, repeats=None) -> set[int]:
    """Indices of sites that repeat another site's orbit, and are dropped.

    A copy is dropped only where nothing distinguishes it: the same occupancy,
    displacement (isotropic B, and U^ij where read, to
    :data:`DUPLICATE_U_TOLERANCE`) and disorder assembly and group, and, where either site carries a moment, the copy's moment equal to the
    image of the other's under the magnetic operation relating them (to
    :data:`~.magcif.MOMENT_FORM_AGREEMENT_MU_B`).  Anything else is refused by
    name: choosing between two statements of one position is not a reader's
    call.  ``moments`` is ``None`` on the first pass, which settles the pairs
    no moment touches; the second runs once the moments are read.  ``repeats``,
    where given, collects ``{dropped label: label of the site it repeats}``, so
    a diagnostic naming a site that is then dropped can be pointed at the
    survivor.
    """
    dropped: set[int] = set()
    kept_as: dict[int, int] = {}
    for i, j in twice:
        a, b = atoms[i], atoms[j]
        has_moment = a.label in moment_labels or b.label in moment_labels
        if has_moment != (moments is not None):
            continue
        what = (f"{path}: site {b.label!r} lies within {DUPLICATE_COORD_TOL:g} "
                f"of a cell edge, on every axis, of an image of site {a.label!r}")
        if _past(abs(a.occ.value - b.occ.value), OCCUPANCY_TOLERANCE):
            raise ValueError(
                f"{what}, with occupancies {a.occ.value:g} and "
                f"{b.occ.value:g}; together they overfill one position, and "
                f"which statement the file means cannot be read off it")
        differs = _distinguishing_field(a, b)
        if differs is not None:
            raise ValueError(
                f"{what}, but they differ in {differs}; the copy would be "
                f"dropped with that statement, and which one the file means "
                f"cannot be read off it")
        if has_moment:
            mi, mj = moments.get(a.label), moments.get(b.label)
            xa = np.array([a.x.value, a.y.value, a.z.value])
            xb = np.array([b.x.value, b.y.value, b.z.value])
            agree = False
            if mi is not None and mj is not None:
                # the closest operation: a site just off a special position has
                # several within the bar, and only one of them is the copy's
                gap, op = min(((_coordinate_gap(np.asarray(
                    op.act_on_site(xa), dtype=np.float64) - xb), op)
                    for op in group.all_operations()), key=lambda pair: pair[0])
                if gap <= DUPLICATE_COORD_TOL:
                    image = op.moment_matrix() @ np.asarray(mi[0].values())
                    agree = bool(np.all(np.abs(image - np.asarray(
                        mj[0].values())) <= magcif.MOMENT_FORM_AGREEMENT_MU_B))
            if not agree:
                raise magcif.MagCifError(
                    f"{what}, and its moment is not that image's moment: one "
                    f"position carries two moments, a supercell this file "
                    f"does not state")
        dropped.add(j)
        kept_as[j] = i
        if repeats is not None:
            repeats[b.label] = a.label
        while i in kept_as:     # the site it repeats was itself a repeat
            i = kept_as[i]
        if diagnostics is not None:
            diagnostics.append(Diagnostic(
                level="warning", code="CIF_SITE_LISTED_TWICE",
                where=[atoms[i].label],
                message=(f"{what}, with the same occupancy"
                         f"{' and the image moment' if has_moment else ''}. "
                         f"The file lists that orbit twice, so {b.label!r} "
                         f"was dropped."),
                suggestion=("Keep the file if the two labels are one site. "
                            "Otherwise check their coordinates against the "
                            "source.")))
    return dropped


def _locate(diagnostics, atoms, codes, *, start=0, repeats=None) -> None:
    """Rewrite the site labels the reader's own diagnostics carry in ``where`` as final paths.

    A site is dropped or merged after earlier diagnostics were written, so an
    index taken at the time names a neighbour afterwards.  Those diagnostics
    carry the label while sites change, and this turns it into
    ``phases.0.atoms.<index>`` once the list is final.  Only
    ``diagnostics[start:]`` is rewritten: rows a caller's list held on entry
    already carry final paths from an earlier read.  A label that was dropped
    resolves, through ``repeats``, to the site it repeats.
    """
    index = {a.label: k for k, a in enumerate(atoms)}
    repeats = repeats or {}

    def final(label):
        while label not in index and label in repeats:
            label = repeats[label]
        return index.get(label)

    for n in range(start, len(diagnostics)):
        d = diagnostics[n]
        if d.code in codes:
            diagnostics[n] = d.model_copy(update={"where": [
                _atom_paths.base(0, atoms, k) for k in map(final, d.where)
                if k is not None]})


#: The tag prefixes of the one category a data block may carry and still state
#: nothing a structure is read from.  ``cif_core.dic`` 3.3.0 files AUDIT and
#: its children (AUDIT_AUTHOR, AUDIT_CONFORM, AUDIT_LINK, ...) under
#: PUBLICATION: "details about the creation and subsequent updating of the
#: data block", never a cell, a site or a symmetry operation.  Both spellings,
#: since CIF tags are case-blind and DDLm writes the dot.
_AUDIT_PREFIXES = ("_audit_", "_audit.")

#: The items whose presence makes a block one with atom sites, in both
#: spellings: what gemmi's small-structure reader builds a site from.
_SITE_TAGS = ("_atom_site_label", "_atom_site.label",
              "_atom_site_fract_x", "_atom_site.fract_x")


#: Where the IUCr modulated-structures dictionary (``cif_ms.dic`` 3.2.5) states
#: the fraction of the modulation period a site exists over: ``(site label,
#: width)``, for a crenel and a sawtooth, each in its flat and its dotted name.
#: A zigzag's ``w`` is none: its two branches cover twice the width, and the
#: dictionary's example gives a fully occupied site the width 0.5.
_EXISTENCE_TAGS = (
    ("_atom_site_occ_special_func_atom_site_label",
     "_atom_site_occ_special_func_crenel_w"),
    ("_atom_site_occ_crenel.atom_site_label", "_atom_site_occ_crenel.w"),
    ("_atom_site_displace_special_func_atom_site_label",
     "_atom_site_displace_special_func_sawtooth_w"),
    ("_atom_site_displace_sawtooth.atom_site_label",
     "_atom_site_displace_sawtooth.w"))


#: The loops this reader reads that name a site by its label, in both
#: spellings: an anisotropic tensor, a magnetic moment, the moment items
#: rietx's own writer adds (``magcif.read_private_moment_items``), and a
#: modulated site's width.
_SITE_REFERENCE_TAGS = ("_atom_site_aniso_label", "_atom_site_aniso.label",
                        "_atom_site_moment_label", "_atom_site_moment.label",
                        "_rietx_atom_site_moment.label",
                        *(label for label, _ in _EXISTENCE_TAGS))


#: Every item gemmi's small-structure builder or this reader reads by its DDL1
#: name, keyed by its DDLm name (the core dictionary's ``_definition.id``,
#: 3.3.0), with the DDL1 spellings read: the dictionary's ``_alias.definition_id``
#: entries for it that a reader here takes, the first being the one a
#: DDLm-spelled item is read as.  gemmi 0.7.5 reads the DDL1 names only, so a
#: file spelling these in DDLm lost its operators, Hall symbol, cell or sites
#: (issue #2324).  This is the reader's own list, not ``io/cif/registry.py``,
#: which is held equal to what the writers emit; ``tests/test_cif_ddlm_names.py``
#: holds each row to the vendored dictionary and each item the builder reads to a
#: row.  ``_symmetry_space_group_name_H-M`` is the dictionary's alias of
#: ``name_H-M_full``, not of ``name_H-M_alt``.
_DDLM_NAMES: dict[str, tuple[str, ...]] = {
    **{f"_cell.{n}": (f"_cell_{n}",) for n in (
        "length_a", "length_b", "length_c",
        "angle_alpha", "angle_beta", "angle_gamma")},
    "_space_group.name_Hall": ("_space_group_name_Hall",
                               "_symmetry_space_group_name_Hall"),
    "_space_group.IT_number": ("_space_group_IT_number",
                               "_symmetry_Int_Tables_number"),
    # before the symbols: two that contradict may mend the list (_mend_operators)
    "_space_group_symop.operation_xyz": ("_space_group_symop_operation_xyz",
                                         "_symmetry_equiv_pos_as_xyz"),
    "_space_group.name_H-M_alt": ("_space_group_name_H-M_alt",),
    "_space_group.name_H-M_full": ("_symmetry_space_group_name_H-M",),
    **{f"_atom_site.{n}": (f"_atom_site_{n}",) for n in (
        "label", "type_symbol", "fract_x", "fract_y", "fract_z", "occupancy",
        "U_iso_or_equiv", "B_iso_or_equiv", "Wyckoff_symbol",
        "disorder_assembly", "disorder_group")},
    "_atom_site.site_symmetry_multiplicity": (
        "_atom_site_site_symmetry_multiplicity", "_atom_site_symmetry_multiplicity"),
    **{f"_atom_site_aniso.{n}": (f"_atom_site_aniso_{n}",) for n in (
        "label", "U_11", "U_22", "U_33", "U_12", "U_13", "U_23",
        "B_11", "B_22", "B_33", "B_12", "B_13", "B_23")},
    "_atom_type.symbol": ("_atom_type_symbol",),
    "_atom_type_scat.dispersion_real": ("_atom_type_scat_dispersion_real",),
    "_atom_type_scat.dispersion_imag": ("_atom_type_scat_dispersion_imag",),
}


#: The current DDL1 name of a site's multiplicity, which rietx writes.
_MULTIPLICITY_TAG = "_atom_site_site_symmetry_multiplicity"


#: The key of each category a CIF loops over, under its DDL1 and DDLm names.
_DDLM_KEYS = (("_atom_site_label", "_atom_site.label"),
              ("_atom_site_aniso_label", "_atom_site_aniso.label"))


def _hall_operations(symbol: str) -> frozenset[str]:
    """The operations a Hall symbol generates, empty where it does not parse."""
    try:
        return frozenset(op.triplet() for op in gemmi.symops_from_hall(symbol))
    except (RuntimeError, ValueError):
        return frozenset()


def _number_and_su(text: str) -> tuple[Decimal, Decimal | None] | None:
    """A CIF number and its uncertainty (``5.430(1)`` is 5.430 and 0.001)."""
    value = _printed_decimal(text)
    if value is None:
        return None
    su = re.search(r"\((\d+)\)$", text.strip())
    try:
        return value, su and Decimal(su[1]).scaleb(value.as_tuple().exponent)
    except ArithmeticError:            # an exponent no Decimal holds
        return None


def _states_nothing(token: str) -> bool:
    """Whether a CIF token is a placeholder, a quoted one (``'?'``) included."""
    return gemmi.cif.as_string(token).strip() in ("", "?", ".")


#: The letter ICSD writes after a symbol with two origins, and gemmi's name for
#: it: ``S`` is the origin at the site of highest symmetry (choice 1) and ``Z``
#: the one at the inversion centre (choice 2).  ``topas._SG_SUFFIX`` holds the
#: same two, since TOPAS takes them from there.
_ORIGIN_LETTERS = {"S": ":1", "Z": ":2"}


def _hm_settings(token: str, *, every: bool = False) -> set[str]:
    """The tabulated settings an H-M token can name.

    P4(2)/mnm is an older print of P42/mnm.  gemmi's table holds the short
    symbols, so a full one it lacks (``P 21/n 21/m 21/a``) is looked up without
    the axes the short form (``P n m a``) leaves out: a twofold beside a plane,
    and in a cubic symbol the fourfold too.  A monoclinic symbol keeps its one
    twofold (``C 1 21/c 1`` is not ``C 1 c 1``).

    These are the settings gemmi reads the symbol as.  ``every`` adds those it
    could have meant, for :func:`_symbols_contradict`: ``C2`` is ``C 1 2 1`` and
    also ``C 1 1 2``, ``P 3 2`` is P32 and also P321 or P312 less an axis written
    ``1``, and ``C m m e`` is ``C m m a`` and also ``C m m b``.  It names two
    settings of one operator list (``C c c a:1``, ``C c c b:1``) alike, and reads
    an origin letter (:data:`_ORIGIN_LETTERS`).
    """
    symbol = re.sub(r"\((\d)\)", r"\1", gemmi.cif.as_string(token).strip())
    known = _named_settings(symbol)
    if not known and (" -3" in symbol or symbol.count("/") > 1):
        symbol = re.sub(r"(?<= )(?:21?|4[1-3]?(?=/\w -3))/(?=\w)", "", symbol)
        known = _named_settings(symbol)
    if not every:
        return set(known)
    if not known and symbol[-1:] in _ORIGIN_LETTERS:
        symbol = symbol[:-1].rstrip() + _ORIGIN_LETTERS[symbol[-1]]
        known = _named_settings(symbol)
    if not known:
        return set()
    parts = symbol.lower().split()
    plain, _, origin = "".join(parts).partition(":")
    numbers = {sg.number for sg in known.values()}
    glides = re.compile(re.escape(plain).replace("e", "[abce]"))
    settings = list(known.values())
    for sg in gemmi.spacegroup_table():
        short = [part.lower() for part in sg.hm.split() if part != "1"]
        if (short == parts
                or sg.crystal_system_str() == "monoclinic" and "".join(short) == plain
                or "e" in plain and sg.number in numbers and origin in ("", sg.ext)
                and glides.fullmatch("".join(sg.hm.lower().split()))):
            settings.append(sg)
    if not origin:
        settings += [gemmi.SpaceGroup(f"{sg.hm}:2") for sg in settings if sg.ext == "1"]
    return {gemmi.find_spacegroup_by_ops(sg.operations()).xhm() for sg in settings}


def _symbols_contradict(first: str, second: str) -> bool:
    """Whether two H-M tokens each name a tabulated setting and can share none."""
    one, two = (_hm_settings(token, every=True) for token in (first, second))
    return bool(one and two) and not one & two


def _one_statement(ddlm: str, a: str, b: str) -> str | None:
    """The token to read where two CIF tokens state one value of ``ddlm``, or
    ``None`` where the values differ.

    What a token means is compared, not how it is typed: an H-M symbol by the
    tabulated settings it can name, a Hall symbol by its operations, a number by
    its value and uncertainty, a species by its element and charge, and any
    other text without its blanks.  One token can say less than the other: a
    bare ``F d -3 m`` beside ``F d -3 m:1``, ``5.43`` beside ``5.430(1)``.  They
    agree, and the one that says more is returned, as :func:`_legacy_origin`
    takes the origin from whichever symbol states it.  Otherwise it is ``a``.
    A symbol no table holds (``P n n n (origin at -1)``) cannot be shown to
    differ, so it gives way to one that a table does.
    """
    x, y = (gemmi.cif.as_string(t).strip() for t in (a, b))
    plain = ["".join(t.split()) for t in (x, y)]
    if ddlm.startswith("_space_group.name_H"):
        if ddlm == "_space_group.name_Hall":
            known = [_hall_operations(t) for t in (x, y)]
            same = known[0] == known[1]
        elif _symbols_contradict(a, b):
            return None
        else:
            known = [_hm_settings(t) for t in (a, b)]
            same = bool(known[0] & known[1])
        if all(known):
            if not same:
                return None
            unread = [gemmi.find_spacegroup_by_name(t) is None for t in (x, y)]
            return min((len(known[0]), unread[0], 0, a),
                       (len(known[1]), unread[1], 1, b))[-1]
        if any(known):
            return a if known[0] else b
        return a if plain[0].lower() == plain[1].lower() else None
    if ddlm == "_atom_site.type_symbol":
        plain = [normalize_cif_species(t)[0].lower() for t in plain]
    if plain[0] == plain[1]:
        return a
    m, n = _number_and_su(x), _number_and_su(y)
    if m is None or n is None or m[0] != n[0] or (
            None not in (m[1], n[1]) and m[1] != n[1]):
        return None
    says_more = [(su is not None, -value.as_tuple().exponent) for value, su in (m, n)]
    return b if says_more[1] > says_more[0] else a


def _settled_setting(block, *, hall_only: bool = False) -> gemmi.SpaceGroup | None:
    """The tabulated setting the block's operators state, or else its Hall symbol.

    ``None`` where neither names one, since gemmi then builds from the H-M
    symbol.  Both spellings are looked up: this runs while
    :func:`_read_ddlm_names` is still renaming.
    """
    def stated(ddlm):
        for tag in (ddlm, *_DDLM_NAMES[ddlm]):
            column = [gemmi.cif.as_string(v) for v in block.find_values(tag)
                      if not _states_nothing(v)]
            if column:
                return column
        return []

    try:
        ops = [] if hall_only else [
            gemmi.Op(v) for v in stated("_space_group_symop.operation_xyz")]
        found = gemmi.find_spacegroup_by_ops(gemmi.GroupOps(ops)) if ops else None
    except (RuntimeError, ValueError):
        found = None
    for symbol in stated("_space_group.name_Hall") if found is None else ():
        try:
            found = gemmi.find_spacegroup_by_ops(gemmi.symops_from_hall(symbol))
        except (RuntimeError, ValueError):
            pass
    return found


def _symbol_settled(block, first: str, second: str) -> tuple[str | None, str]:
    """Which of two H-M tokens that contradict each other the operators or Hall
    symbol bear out, or ``None`` where the file states neither, and why its
    operators settle nothing where it lists some.

    The maintainer's ruling of 2026-12-24 (issue #2548): such a file is refused
    only where nothing in it settles the setting.  The setting decides, then the
    group's number.  Where the file's operators bear out neither token the
    ``first`` is kept, for :func:`_refuse_operators_against_symbol` to judge, or
    the ``second`` where gemmi cannot name the first (``F d -3 m S``).

    This can add a loop to the block, which moves the block's items in memory.
    A gemmi column taken before the call then points at freed memory, and a
    write through it can be lost without an error, so a caller looks its columns
    up again.
    """
    if _symbols_contradict(first, second) and (
            why := _mend_operators(block, first, second)):
        return None, why
    setting = _settled_setting(block)
    if setting is None:
        return None, ""
    for matches in (lambda sg: sg.xhm() == setting.xhm(),
                    lambda sg: sg.number == setting.number):
        for token in (first, second):
            # an origin letter (``F d -3 m S``) is read under ``every`` alone
            named = _hm_settings(token) or _hm_settings(token, every=True)
            if any(matches(gemmi.SpaceGroup(name)) for name in named):
                return token, ""
    return first if _hm_settings(first) else second, ""


def _mend_operators(block, first: str, second: str) -> str:
    """Complete, in the block, a faulty operator list that settles which of two
    contradicting H-M tokens is right, or say why it settles nothing.

    gemmi finds no group in a list without ``x,y,z``, with an operator twice or
    with a blank row, and the primitive group in one that lost a centring
    translation.  The operators are multiplied out here, and the list is
    completed where the group is a setting one token names, no other reading of
    the fault is left, and no setting the tokens name fits the cell better
    (:func:`_cell_misfit`).  Another reading is open where the list has to be
    multiplied out, or has two faulty rows or one operator: it could be the
    other token's list cut short, which generates a subgroup, or that list with
    one operator wrong, which generates a supergroup.

    A Hall symbol that names a setting decides before a faulty list, which is
    then dropped.  A file whose symbols agree never comes here: its faulty list
    is ignored and the symbol read, with no message, since the maintainer
    declined that diagnostic on 2026-11-02 (issue #913).
    """
    ddlm = "_space_group_symop.operation_xyz"
    tags = (ddlm, *_DDLM_NAMES[ddlm])

    def blank(token):                  # quoted twice too, as _unusable_statements
        return _states_nothing(token) or _states_nothing(token.strip("'\" "))

    def operator(token):
        """``x,x,z``, ``h,k,l`` and ``a,b,c`` parse, and are none."""
        try:
            op = gemmi.Op(gemmi.cif.as_string(token)).wrap()
        except (RuntimeError, ValueError):
            return None
        real = "x" in op.triplet() and abs(op.det_rot()) == gemmi.Op.DEN ** 3
        return op if real else None

    columns = [column for tag in tags
               if not all(map(blank, column := list(block.find_values(tag))))]
    if not columns:
        return ""
    lists = [{token if (op := operator(token)) is None else op.triplet(): op
              for token in column if not blank(token)} for column in columns]
    ops = lists[0]
    why = next((f"{token} is not a symmetry operator"
                for token, op in ops.items() if op is None), "")
    closed = {} if why else _closure(ops)
    group = gemmi.find_spacegroup_by_ops(gemmi.GroupOps(list(closed.values())))
    if group is not None and len(columns[0]) == len(ops) == len(closed):
        return ""
    if _settled_setting(block, hall_only=True) is not None:
        for tag in tags:
            block.find_values(tag).erase()
        return ""
    if any(other.keys() != ops.keys() for other in lists):
        return "the file holds another list, which differs"
    if why or group is None:
        return why or "they generate no tabulated setting"
    named = [_hm_settings(token, every=True) for token in (first, second)]
    if not any(group.xhm() in settings for settings in named):
        return f"they generate {group.xhm()!r}, which no symbol in the file names"
    if (len(closed) > len(ops.keys() | {"x,y,z"}) or len(columns[0]) > len(ops) + 1
            or len(closed) == 1):
        for name in sorted(named[1] if group.xhm() in named[0] else named[0]):
            other = {op.wrap().triplet() for op in gemmi.SpaceGroup(name).operations()}
            if closed.keys() < other or (other < closed.keys()
                                         and len(ops.keys() - other) < 2):
                return f"they could be a faulty list of {group.xhm()!r} or of {name!r}"
    misfit = _cell_misfit(group, block)
    for name in named[0] | named[1]:
        other = _cell_misfit(gemmi.SpaceGroup(name), block)
        if other != misfit and other[0] <= misfit[0] and other[1] <= misfit[1]:
            return (f"they generate {group.xhm()!r}, which the cell fits less well "
                    f"than another setting the file names")
    for tag in tags:
        block.find_values(tag).erase()
    loop = block.init_loop("", [tags[1]])
    for triplet in closed:
        loop.add_row([gemmi.cif.quote(triplet)])
    return ""


def _closure(ops: dict[str, gemmi.Op]) -> dict[str, gemmi.Op]:
    """The group ``ops`` generate, by triplet, or nothing where they pass the 192
    operations of the largest space group."""
    group, new = {"x,y,z": gemmi.Op("x,y,z")}, ops
    while new:
        group |= new
        if len(group) > 192:
            return {}
        products = [(a * b).wrap() for a in group.values() for b in ops.values()]
        new = {op.triplet(): op for op in products if op.triplet() not in group}
    return group


def _cell_misfit(sg, block) -> tuple[float, float]:
    """How far the cell a block states is from what ``sg`` asks: the largest
    difference of an angle (degrees) and of a length (Å), of any size."""
    stated = {name: value for name, tag in _CELL_TAGS.items()
              if not math.isnan(value := gemmi.cif.as_number(block.find_value(tag) or "?"))}
    cons = cell_constraints(sg)
    off = {name: abs(stated[name] - fixed)
           for name, fixed in cons.fixed_angles.items() if name in stated}
    off |= {name: abs(stated[name] - stated[root]) for name, root in cons.ties.items()
            if name in stated and root in stated}
    return tuple(max((size for name, size in off.items() if (name in "abc") == lengths),
                     default=0.0) for lengths in (False, True))


def _join_split_loops(block) -> None:
    """Put a category stated in two loops, one under each name, into one loop.

    A reader takes a site's columns from the loop its label is in, so an
    occupancy in the other loop was dropped without a word.  Rows are matched by
    the key, in whatever order each loop lists them.  Loops whose keys differ are
    left apart for :func:`_read_ddlm_names` to refuse.
    """
    for old, new in _DDLM_KEYS:
        loop, other = (block.find_loop(t).get_loop() for t in (old, new))
        if loop is None or other is None or new.lower() in map(str.lower, loop.tags):
            continue
        to, of = ([gemmi.cif.as_string(v) for v in block.find_values(t)]
                  for t in (old, new))
        if to != of and (len(set(to)) < len(to) or sorted(to) != sorted(of)):
            continue
        row_of = {key: k for k, key in enumerate(of)}
        rows = range(len(to)) if to == of else [row_of[key] for key in to]
        tags, values, width = list(other.tags), list(other.values), other.width()
        for tag in tags:
            block.find_values(tag).erase()
        loop.add_columns(tags, "?")
        for column, tag in enumerate(tags):
            moved = block.find_values(tag)
            for k, row in enumerate(rows):
                moved[k] = values[row * width + column]


def _compare_symbols(block, path: str, spelled: dict[str, str]) -> None:
    """Read the H-M symbol that says more, or that the operators bear out.

    ``name_H-M_alt`` and ``name_H-M_full`` (``_symmetry_space_group_name_H-M``)
    are two items, and gemmi reads the first alone.  So a dotted ``alt`` read
    beside the older tag would replace, without a word, the setting that tag
    states.  Where either is dotted, the symbol that names fewer settings is
    read, and one no table holds gives way to the other.

    Two symbols that share no setting contradict each other.  Operators or a
    Hall symbol then decide which is read (:func:`_symbol_settled`): the
    dictionary lets ``alt`` name an unconventional setting.  With neither, the
    file is refused, however its tags are spelled.
    """
    columns = [block.find_values(tag) for tag in _HM_TAGS]
    if any(len(c) != 1 or _states_nothing(c[0]) for c in columns):
        return
    alt, full = (c[0] for c in columns)
    known = [_hm_settings(token) for token in (alt, full)]
    dotted = [tag.lower() in spelled for tag in _HM_TAGS]
    contradict, why = _symbols_contradict(alt, full), ""
    if contradict or all(known) and not known[0] & known[1]:
        read, why = _symbol_settled(block, alt, full)
        if read is None and not contradict and not dotted[0]:
            return
    elif any(known) and any(dotted):
        read = _one_statement("_space_group.name_H-M_alt", alt, full)
    else:
        return
    if read is None:
        tags = [spelled.get(tag.lower(), tag) for tag in _HM_TAGS]
        unusable = _unusable_statements(block, spelled)
        if why:                        # of the first list; a second may be whole
            unusable = [f"{unusable[0]} ({why})", *(
                said for said in unusable[1:] if not said.startswith("lists"))]
        raise ValueError(
            f"{path}: {tags[0]} {alt} and {tags[1]} {full} name different space "
            f"groups or settings, and " + (
                f"the file does not settle which is right: it "
                f"{' and '.join(unusable)}. So it is not read; correct that, or "
                f"delete the symbol that is wrong" if unusable else
                "nothing in the file settles which is right (its symmetry "
                "operators or a Hall symbol would), so it is not read; delete "
                "the one that is wrong, or correct it"))
    if read != alt:
        # looked up again: _symbol_settled may have moved the block's items
        block.find_values(_HM_TAGS[0])[0] = full
        spelled[_HM_TAGS[0].lower()] = spelled.get(_HM_TAGS[1].lower(), _HM_TAGS[1])


def _read_ddlm_names(block, path: str, *, magnetic: bool = False) -> dict[str, str]:
    """Read each item of :data:`_DDLM_NAMES` the block spells in DDLm under its
    DDL1 name, renaming it in the parsed block before anything reads it.

    A block that states an item under both spellings with different values is
    refused, naming both, since the file does not say which it means.  Two H-M
    symbols are the exception where the file's operators or Hall symbol settle
    the setting (:func:`_symbol_settled`).  Two
    tokens that mean one value are one statement (:func:`_one_statement`), and
    so are two operator lists that hold the same operations in any order.  A
    null (``?`` or ``.``) states nothing, so beside a value it is not a second
    one: the value is read, whichever name holds it.  Returns ``{DDL1 tag, lower
    case: the tag as the file spells it}`` for each item whose value was read
    from its DDLm name, so a refusal further on names the tag the file holds.

    A ``magnetic`` file keeps its dotted symbols and operators as they are: its
    nuclear group comes from its magnetic operators, and an ordinary symbol
    gemmi can read would take their place
    (:func:`~rietx.crystallography.magcif.resolve_nuclear_symmetry`).

    :data:`_MULTIPLICITY_TAG` was not read before 1.16.  Two cases keep that
    reading until they are ruled on (WP-1933): beside a different dotted number
    the dotted one is read, and a ``magnetic`` file's column is not read.
    """
    null = _states_nothing
    _join_split_loops(block)
    if magnetic and (unread := block.find_values(_MULTIPLICITY_TAG)):
        unread.erase()
    spelled: dict[str, str] = {}
    for ddlm, aliases in _DDLM_NAMES.items():
        dotted = block.find_values(ddlm)
        if not dotted or (magnetic and ddlm.startswith("_space_group")):
            continue
        # gemmi takes the first DDL1 symmetry item present, null or not: a null
        # one renamed would hide the symbol or operators the file states under
        # another name.
        if all(null(v) for v in dotted) and (
                ddlm.startswith("_space_group")
                or any(block.find_values(alias) for alias in aliases)):
            continue
        stated = False
        for alias in aliases:
            other = block.find_values(alias)
            if not other:
                continue
            ours, theirs = list(dotted), list(other)
            if all(null(v) for v in theirs) and len(ours) != len(theirs):
                other.erase()          # a template's lone "?" beside a loop
                continue
            stated = True
            what = None
            if ddlm == "_space_group_symop.operation_xyz":
                try:
                    listed = [{gemmi.Op(gemmi.cif.as_string(v)).wrap().triplet()
                               for v in column if not null(v)}
                              for column in (ours, theirs)]
                except (RuntimeError, ValueError):
                    pass               # compared as text, row by row
                else:
                    if listed[0] == listed[1]:
                        continue
                    if all(listed):
                        k = 0 if listed[0] - listed[1] else 1
                        what = (f"{min(listed[k] - listed[1 - k])!r} is only "
                                f"under {(dotted, other)[k].tag}")
            if what is None and len(ours) != len(theirs):
                what = f"{len(ours)} values against {len(theirs)}"
            taken = 0
            for k, (value, held) in enumerate(zip(ours, theirs)):
                if what is not None:
                    break
                if null(value):
                    continue
                read = value if null(held) else _one_statement(ddlm, held, value)
                if read is None and ddlm.startswith("_space_group.name_H-M"):
                    read, _ = _symbol_settled(block, held, value)
                    # looked up again: that may have moved the block's items
                    dotted, other = (block.find_values(t) for t in (ddlm, alias))
                if read is None:
                    what = f"{value} against {held}" + (
                        f" in row {k + 1}" if len(ours) > 1 else "")
                elif read != held:
                    other[k] = read
                    taken += 1
            if what is not None and ddlm.startswith("_atom_type"):
                continue               # nothing here reads atom types
            if what is not None and alias == _MULTIPLICITY_TAG and len(ours) == len(theirs):
                for k, value in enumerate(ours):
                    if not null(value):
                        other[k] = value
                continue
            if what is not None:
                raise ValueError(
                    f"{path}: {dotted.tag} and {other.tag} are one item in the "
                    f"core CIF dictionary ({ddlm}, which lists {alias} as its "
                    f"alias), and this file gives them different values "
                    f"({what}). The file does not say which is meant, so it is "
                    f"not read; delete the one that is wrong")
            if taken == len(theirs):
                spelled[alias.lower()] = dotted.tag
        if not stated:
            spelled[aliases[0].lower()] = dotted.tag
            dotted.tag = aliases[0]
    if not magnetic:
        _compare_symbols(block, path, spelled)
    return spelled


#: The label columns of the anisotropic loop.
_ANISO_LABEL_TAGS = ("_atom_site_aniso_label", "_atom_site_aniso.label")


def _alike_rows(block, tag: str, label: str) -> list[int]:
    """The rows of ``tag``'s loop that name ``label``, or none where they differ.

    A mixed site is often listed once per species under one label, with one
    copy of its tensor per species (``M`` for Zn, Ti and Ta at one position).
    """
    column = block.find_loop(tag)
    loop = column.get_loop()
    if loop is None:
        return []
    width, values = loop.width(), loop.values
    key = [t.lower() for t in loop.tags].index(tag)
    rows = {k: [v for j, v in enumerate(values[k * width:(k + 1) * width]) if j != key]
            for k in range(len(column)) if gemmi.cif.as_string(column[k]) == label}
    first = next(iter(rows.values()), None)
    return list(rows) if all(row == first for row in rows.values()) else []


def _rename_labels(block, path: str, spelled: dict[str, str]
                   ) -> list[tuple[int, str, str]]:
    """Give each atom site of ``block`` a label a phase can hold, or refuse (WP-2140).

    Returns the renames, ``(row, old, new)``; the caller says them as
    ``ATOM_LABELS_RENAMED`` once the site list is final, since a site merged
    or dropped later moves every index after it.

    A phase refuses a repeated label and one that cannot be a dot-path
    segment (``Phase._labels_are_unique``).  The core dictionary makes
    ``_atom_site_label`` the key of its category, so a label stated twice
    breaks the file's own rule.  Where nothing else in the file names a
    repeated label, renaming the repeats loses nothing, so they are renamed in
    the block itself, before any column is read by label.  Where a loop this
    reader reads names one (:data:`_SITE_REFERENCE_TAGS`), the file does not
    say which site that row belongs to, so the file is refused, naming the
    labels and the loop.  Alike anisotropic rows, one per site of the label, are
    the exception (:func:`_alike_rows`): every pairing of them is the same
    structure, so the n-th row takes the n-th site's label.  A label stated once that cannot be a segment
    (``O1.a``, ``3``) names one site wherever it appears, so it is renamed in
    those loops too.
    """
    from .twins import renamed_labels

    for tag in ("_atom_site_label", "_atom_site.label"):
        column = block.find_values(tag)
        if len(column):
            break
    else:
        return []
    labels = [gemmi.cif.as_string(column[k]) for k in range(len(column))]
    species = None
    for tag in ("_atom_site_type_symbol", "_atom_site.type_symbol"):
        types = block.find_values(tag)
        if len(types) == len(column):
            species = [gemmi.cif.as_string(types[k]) for k in range(len(types))]
            break
    renames = renamed_labels(labels, species)
    if not renames:
        return []
    counts: dict[str, int] = {}
    for label in labels:
        counts[label] = counts.get(label, 0) + 1
    repeated = sorted({old for _, old, _ in renames if counts[old] > 1})
    alike: dict[str, dict[str, list[int]]] = {}
    for tag in _SITE_REFERENCE_TAGS:
        named = {gemmi.cif.as_string(v) for v in block.find_values(tag)}
        if tag in _ANISO_LABEL_TAGS:
            rows = {old: _alike_rows(block, tag, old) for old in named & set(repeated)}
            alike[tag] = {old: r for old, r in rows.items() if len(r) == counts[old]}
            named -= set(alike[tag])
        if named & set(repeated):
            raise ValueError(
                f"{path}: the atom site label(s) {repeated} are each stated "
                f"more than once, and {spelled.get(tag.lower(), tag)} names "
                f"{sorted(named & set(repeated))}, so the file does not say "
                f"which site that row belongs to. Give every site its own "
                f"label, in both loops, and read the file again.")
    for k, _, new in renames:
        # a column holds raw CIF tokens: quoted where the label needs it
        column[k] = gemmi.cif.quote(new)
    new_at = {k: new for k, _, new in renames}
    for tag, rows in alike.items():
        refs = block.find_values(tag)
        for old, at in rows.items():
            sites = [k for k, label in enumerate(labels) if label == old]
            for site, row in zip(sites, at, strict=True):
                refs[row] = gemmi.cif.quote(new_at.get(site, old))
    # a label stated once is the one site's in every loop that names it
    once = {old: new for _, old, new in renames if counts[old] == 1}
    if once:
        for tag in _SITE_REFERENCE_TAGS:
            refs = block.find_values(tag)
            for k in range(len(refs)):
                old = gemmi.cif.as_string(refs[k])
                if old in once:
                    refs[k] = gemmi.cif.quote(once[old])
    return renames


def _block_tags(block) -> list[str]:
    """Every tag a block states, pairs and loop columns, in file order; a save
    frame counts as a statement, under its name."""
    tags: list[str] = []
    for item in block:
        if item.pair is not None:
            tags.append(item.pair[0])
        elif item.loop is not None:
            tags.extend(item.loop.tags)
        elif item.frame is not None:
            tags.append(f"save_{item.frame.name}")
    return tags


def _block_name(block) -> str:
    return f"data_{block.name.strip()}"


def _structure_block(doc, path: str, diagnostics: list[Diagnostic] | None):
    """The data block :func:`structure_from_cif` reads, or a refusal naming why
    none can be chosen.

    One block is that block.  Of several, one holding atom sites is read where
    **every other block states nothing**: no tag at all, or only the AUDIT
    category's (:data:`_AUDIT_PREFIXES`), which records how the file was made
    and carries no structure: an empty ``data_global`` ahead of the
    structure, as issue #1063 (item 1) reports of FullProf's magnetic CIF.
    ``CIF_EMPTY_BLOCK_SKIPPED`` (info) names each block passed over.  Two
    blocks with atom sites, or one beside a block that states anything else
    (a pdCIF's pattern, a journal's publication block), are refused, naming
    the blocks and saying what each states, because choosing among them is
    not something this reader does yet.  No block at all keeps gemmi's own
    refusal, which is the right one for an empty or truncated file.
    """
    if len(doc) <= 1:
        return _gemmi_or_value_error(
            doc.sole_block, path, "could not be read as a small-molecule CIF")
    tags = [_block_tags(block) for block in doc]
    with_sites = [k for k, own in enumerate(tags)
                  if any(t.lower() in _SITE_TAGS for t in own)]
    stating = [k for k, own in enumerate(tags)
               if k not in with_sites
               and not all(t.lower().startswith(_AUDIT_PREFIXES) for t in own)]
    names = [_block_name(block) for block in doc]
    if len(with_sites) == 1 and not stating:
        (chosen,) = with_sites
        skipped = [f"{names[k]} ({'only ' + ', '.join(tags[k]) if tags[k] else 'no tags'})"
                   for k in range(len(doc)) if k != chosen]
        if diagnostics is not None:
            diagnostics.append(Diagnostic(
                level="info", code="CIF_EMPTY_BLOCK_SKIPPED", where=["phases.0"],
                message=(f"{path} holds {len(doc)} data blocks; the structure "
                         f"was read from {names[chosen]}, the only one with "
                         f"atom sites. Skipped, as stating nothing a structure "
                         f"is read from: {'; '.join(skipped)}.")))
        return doc[chosen]
    if len(with_sites) > 1:
        raise ValueError(
            f"{path}: could not be read as a small-molecule CIF: single data "
            f"block expected, got {len(doc)}, and {len(with_sites)} of them "
            f"hold atom sites ({', '.join(names[k] for k in with_sites)}). "
            f"This reader reads one structure, and choosing a block is not yet "
            f"supported: write each structure to a file of its own.")
    shown = "; ".join(
        f"{names[k]} states {', '.join(tags[k][:3])}"
        + (f" and {len(tags[k]) - 3} more" if len(tags[k]) > 3 else "")
        for k in stating[:3])
    where = (f"the atom sites are in {names[with_sites[0]]}, and"
             if with_sites else "no block holds atom sites, and")
    raise ValueError(
        f"{path}: could not be read as a small-molecule CIF: single data block "
        f"expected, got {len(doc)}: {where} {len(stating)} other block"
        f"{'s' if len(stating) != 1 else ''} state{'' if len(stating) != 1 else 's'} "
        f"more than _audit_ items ({shown}). Only a block with no tags or "
        f"only _audit_ tags is skipped, and choosing a block is not yet "
        f"supported: write the structure to a file of its own.")


#: The items a phase's name is read from, best first: the powder dictionary's
#: name for the phase, then the core dictionary's names for the compound, each
#: in its DDL1 and its DDLm spelling.
_PHASE_NAME_TAGS = ("_pd_phase_name", "_pd_phase.name",
                    "_chemical_name_mineral", "_chemical_name.mineral",
                    "_chemical_name_common", "_chemical_name.common",
                    "_chemical_name_systematic", "_chemical_name.systematic")


def _phase_name(block) -> str:
    """What the file calls its phase: the first of :data:`_PHASE_NAME_TAGS` it
    fills, else its data block's name, else ``"phase_1"``.

    One program writes the same block name into every file it saves: the two
    CIFs of ``tests/data/seqrefine_cucr2o4`` are both ``data_2p10h``, and their
    ``_pd_phase_name`` items say ``CuO`` and ``CuCr2O4`` (WP-2432).  An item
    that is null, blank, or stated for several phases names nothing.
    """
    for tag in _PHASE_NAME_TAGS:
        values = list(block.find_values(tag))
        if len(values) != 1 or gemmi.cif.is_null(values[0]):
            continue
        name = " ".join(gemmi.cif.as_string(values[0]).split())
        if name.strip("?.-"):
            return name
    return block.name.strip() or "phase_1"


#: The core dictionary's item for an origin choice, in both spellings.  Its
#: values are ``1``/``2`` (tetragonal or cubic) and ``1abc``, ``2cab``, ...
#: (orthorhombic): the leading digit is the origin choice.
_COORDINATE_CODE_TAGS = ("_space_group_IT_coordinate_system_code",
                         "_space_group.IT_coordinate_system_code")


#: The legacy core tag for the H-M symbol.  gemmi's small-structure read takes it
#: only where ``_space_group_name_H-M_alt`` is absent.
_LEGACY_HM_TAG = "_symmetry_space_group_name_H-M"

#: The tags gemmi's small-structure read takes operators and a Hall symbol from.
_OPERATOR_TAGS = ("_space_group_symop_operation_xyz", "_symmetry_equiv_pos_as_xyz")
_HALL_TAGS = ("_space_group_name_Hall", "_symmetry_space_group_name_Hall")


def _setting_fixed(block) -> bool:
    """Whether the block's operators or Hall symbol fix a tabulated setting.

    Asked of gemmi rather than of the text, because gemmi falls back on the H-M
    symbol for an entry it cannot use: a template's
    ``_space_group_symop_operation_xyz ?``, an operator it cannot parse, or a
    Hall symbol the tables do not hold.  Such a file states no origin.
    """
    small = gemmi.make_small_structure_from_block(block)
    small.determine_and_set_spacegroup("SH")   # operators, then Hall, never the H-M
    return small.spacegroup is not None


def _bare_two_origin(block, small, sg) -> tuple[str, ...] | None:
    """The two origin choices of a CIF's bare symbol, first first, or ``None``.

    ``None`` unless neither the file's operators nor its Hall symbol fix the
    setting, its H-M symbol names no setting, and the group's two settings are
    origin choices.  A bare rhombohedral symbol is read on the axes its cell
    states (``:H`` or ``:R``), so nothing is open there.
    """
    if not isinstance(sg, gemmi.SpaceGroup) or _setting_fixed(block):
        return None
    stated = (small.spacegroup_hm or "").strip().strip("'\"")
    try:
        first, others = setting_alternatives(stated)
    except ValueError:
        return None
    settings = (first, *others)
    if sg.xhm() not in settings or not all(s.endswith((":1", ":2")) for s in settings):
        return None
    return settings


def _legacy_origin(block, settings: tuple[str, ...]) -> str | None:
    """The one of ``settings`` the legacy H-M tag names, or ``None``.

    A file can carry ``_symmetry_space_group_name_H-M 'F d -3 m:2'`` beside a
    bare ``_space_group_name_H-M_alt 'F d -3 m'``.  The two agree on the group
    and one of them names the origin, so nothing is assumed.
    """
    legacy = (block.find_value(_LEGACY_HM_TAG) or "").strip().strip("'\"")
    if ":" not in legacy:
        return None
    sg = gemmi.find_spacegroup_by_name(legacy)
    return sg.xhm() if sg is not None and sg.xhm() in settings else None


def _unusable_statements(block, spelled: dict[str, str]) -> list[str]:
    """The operator and Hall entries of a block whose setting they do not fix.

    Placeholders (``?``, ``.``) state nothing and are left out.
    """
    def value(tag):
        values = [v.strip().strip("'\"").strip() for v in block.find_values(tag)]
        return next((v for v in values if v not in ("", "?", ".")), None)

    def shown(tag):
        return spelled.get(tag.lower(), tag)

    said = [f"lists operators in {shown(tag)} that this reader cannot use"
            for tag in _OPERATOR_TAGS if value(tag) is not None]
    said += [f"states {shown(tag)} {value(tag)!r}, which names no tabulated setting"
             for tag in _HALL_TAGS if value(tag) is not None]
    return said


def _origin_assumed(path: str, block, small, sg, cell, atoms, *,
                    spelled: dict[str, str]) -> list[Diagnostic]:
    """``SPACE_GROUP_SETTING_ASSUMED`` for a bare two-origin symbol a CIF leaves open.

    The core CIF dictionary's ``_space_group.name_H-M_alt`` "may contain
    information on the choice of basis, but not on the choice of origin"; the
    Hall symbol or the operators fix the setting.  A file stating neither
    leaves the origin open, and ``structure_from_cif`` reads it in origin
    choice 1, as a symbol typed into a ``Phase`` is read: a choice made for
    the caller, which DESIGN-RULES Rule 1 says is surfaced, through the
    builder the typed route uses.

    The suggestion names what the file does state about its origin, so it never
    claims the file is silent where it is not.  A file that states
    ``_space_group_IT_coordinate_system_code`` reaches here: the core dictionary
    says that item "is not computer-interpretable and cannot be used to define
    the coordinate system", so it is named and not read.
    """
    settings = _bare_two_origin(block, small, sg)
    if settings is None or _legacy_origin(block, settings) is not None:
        return []
    stated = (small.spacegroup_hm or "").strip().strip("'\"")
    found = setting_diagnostics(
        stated, source=path, where=["phases.0.space_group"], cell=cell,
        sites=[(a.species, a.x.value, a.y.value, a.z.value, a.occ.value)
               for a in atoms])
    taken = sg.xhm()
    other = next(s for s in settings if s != taken)
    tags = {t.lower() for t in _block_tags(block)}
    unusable = _unusable_statements(block, spelled)
    said = list(unusable)
    named = None
    for tag in _COORDINATE_CODE_TAGS:
        code = ((block.find_value(tag) or "").strip().strip("'\"")
                if tag.lower() in tags else "")
        named = next((s for s in settings if code[:1] in ("1", "2")
                      and s.endswith(":" + code[:1])), None)
        if named is not None:
            said.append(f"states origin choice {code[:1]} in {tag}, which the "
                        f"core dictionary says cannot define the coordinate "
                        f"system, so this reader does not take it")
            break
    head = ("The file " + "; it ".join(said) if said else
            "The file states no _space_group_symop_operation_xyz loop and no "
            "_space_group_name_Hall")
    if named == taken:
        tail = (f"It was read as {taken!r}, the origin the file states there. "
                f"To state that origin in an item that is read, write {taken!r} "
                f"as the symbol or add its operator loop or Hall symbol.")
    elif named is not None:
        tail = (f"If {named!r} is meant, add its operator loop or Hall symbol, "
                f"or write {named!r} as the symbol; otherwise write {taken!r}.")
    elif unusable:
        it = "it" if len(unusable) == 1 else "them"
        tail = (f"Correct {it} to have {it} decide the origin, or write the "
                f"setting meant as the symbol: {taken!r} (the one taken) or "
                f"{other!r}.")
    else:
        tail = (f"If {other!r} is meant, add its operator loop or Hall symbol, "
                f"or write {other!r} as the symbol; otherwise write {taken!r}.")
    return [d.model_copy(update={"suggestion": (
        f"{head}, and an H-M symbol carries no origin. {tail}")}) for d in found]


def _magnetic_content(text: str) -> bool:
    """Whether a CIF's text states a magnetic construct of any kind.

    The gate on the magnetic arm of :func:`structure_from_cif`, and a
    deliberately *textual* test: it decides whether this file is one the
    magnetic vocabulary applies to at all, so a nuclear CIF takes exactly the
    path it always did — including a modulated one, whose average structure
    this reader returns and :func:`_modulation` names as such.
    """
    text = magcif._without_text_fields(text)   # prose is not a tag (review of #1284)
    if re.search(rf"(?m){magcif._INDENT}_atom_site_moment[._]", text):
        return True
    if re.search(rf"(?m){magcif._INDENT}_space_group_(?:symop_)?magn[._]", text):
        return True
    return bool(re.search(rf"(?m){magcif._INDENT}_space_group\.magn_", text))


def _bare_moment_sites_refusal(path, unstated: dict[str, str],
                               stated_g: dict[str, float | None]) -> str:
    """The refusal of every moment site whose type symbol is a bare element,
    named together rather than one site per try: each element's
    ions to choose from (:func:`~.magnetic.form_factor.bare_label_error`) and
    the ``moment_ions=`` (and, for a 4f/5f site with no g, ``moment_g=``)
    entries that state them.  An element the table has no row of has no entry
    to offer, and the refusal says so."""
    from .magnetic import form_factor

    sites = ", ".join(f"{k!r} ({v})" for k, v in unstated.items())
    errors = {k: form_factor.bare_label_error(v) for k, v in unstated.items()}
    reasons = " ".join(dict.fromkeys(
        e.args[0].rstrip(".") + "." for e in errors.values()))
    stateable = {k: v for k, v in unstated.items() if not isinstance(errors[k], KeyError)}
    rowless = [k for k in unstated if k not in stateable]
    ions = ", ".join(f"{k!r}: '<ion>'" for k in stateable)
    fix = f" Pass moment_ions={{{ions}}} to Structure.from_cif." if stateable else ""
    need_g = [k for k, v in stateable.items()
              if stated_g.get(k) is None and form_factor.needs_explicit_g(v)]
    if stateable:
        # the way through where the call cannot be made (the GUI's import reads
        # a file and passes no moment_ions).  The loop rietx writes states the
        # ion, the neutral atom and a Lande g; a charged ion also reads as the
        # site's own type symbol, which then becomes its species too (Yue,
        # review of #2434; the defect review of the answer)
        fix += (f" Or state it in the file, which also reads where moment_ions= "
                f"cannot be passed (the GUI): a `_rietx_atom_site_moment` loop "
                f"with `.label`, `.ion` and, for a 4f/5f ion, `.g` rows for "
                f"{', '.join(map(repr, stateable))}, or a charged ion as that "
                f"site's `_atom_site_type_symbol` (as `Cr3+`), which also makes it "
                f"the site's species, so its X-ray scattering factor reads that ion.")
    if rowless:
        fix += (f" No moment_ions= entry reads {', '.join(map(repr, rowless))}: the file "
                f"reads only without the _atom_site_moment row(s) of those site(s).")
    g_note = (" A 4f/5f ion also needs its Landé g: moment_g={"
              + ", ".join(f"{k!r}: <g>" for k in need_g) + "}."
              if need_g else "")
    return (f"{path}: the moment site(s) {sites} carry a moment, and a "
            f"site's type symbol is the ion it scatters with. {reasons}{fix}{g_note}")


def _tag_columns(block, *prefixes: str) -> dict[str, list[str]]:
    """The raw values of every item of ``block`` under one of ``prefixes``, by
    its lower-case flat name, so an item reads the same flat or dotted."""
    def name(tag: str) -> str:
        return tag.lower().replace(".", "_")

    columns: dict[str, list[str]] = {}
    for item in block:
        if item.pair is not None:
            tag, value = item.pair
            if name(tag).startswith(prefixes):
                columns[name(tag)] = [value]
        elif item.loop is not None:
            for tag in item.loop.tags:
                if name(tag).startswith(prefixes):
                    columns[name(tag)] = list(block.find_values(tag))
    return columns


def _said(values: list[str]) -> list[str]:
    """The stated ones of a column's raw values, unquoted, on one line each."""
    return [" ".join(gemmi.cif.as_string(v).split())
            for v in values if not _states_nothing(v)]


def _refuse_composite(path: str, block) -> None:
    """Raise where the block states a composite crystal, naming its subsystems.

    A composite's subsystems each have a cell of their own (IUCr
    modulated-structures dictionary ``cif_ms.dic``, ``_cell_subsystem.matrix_W``),
    and a phase has one.  Built in the first subsystem's cell the others have
    the wrong number of atoms: the 16 Ge of COD 7713484 are 6.568 by the file's
    own formula (issue #1450).  A file stating one subsystem is no composite.
    """
    columns = _tag_columns(block, "_cell_subsystem", "_atom_site_subsystem_code",
                           "_atom_site_type_symbol", "_atom_site_label")
    number = next((int(n) for v in _said(columns.get("_cell_subsystems_number", []))
                   if (n := gemmi.cif.as_number(v)) > 1), 0)     # NaN compares False
    listed = max((len(_said(values)) for tag, values in columns.items()
                  if tag.startswith("_cell_subsystem_")), default=0)
    # the atoms of each subsystem the sites name
    atoms: dict[str, dict[str, None]] = {}
    kinds = columns.get("_atom_site_type_symbol") or columns.get("_atom_site_label", [])
    for code, kind in zip(columns.get("_atom_site_subsystem_code", []), kinds,
                          strict=False):
        if not _states_nothing(code):
            atoms.setdefault(gemmi.cif.as_string(code), {})[gemmi.cif.as_string(kind)] = None
    stated = [what for what, count in (
        (f"_cell_subsystems_number {number}", number),
        ("the _cell_subsystem loop", listed),
        ("_atom_site_subsystem_code", len(atoms))) if count > 1]
    if not stated:
        return
    names = ([f"{code} ({', '.join(held)})" for code, held in atoms.items()]
             if len(atoms) > 1 else _said(columns.get("_cell_subsystem_code", [])))
    raise ValueError(
        f"{path} describes a composite crystal of {max(number, listed, len(atoms))} "
        f"subsystems{': ' + ', '.join(names) if len(names) > 1 else ''} (from "
        f"{', '.join(stated)}). Each subsystem has a cell of its own and a rietx "
        f"phase has one, so building them together would put the wrong number of "
        f"atoms in it. To read one subsystem, write it to a CIF of its own, in its "
        f"own cell and space group, without the other sites and the subsystem "
        f"items. That gives the subsystem's main reflections only.")


def _modulation(block) -> str | None:
    """What the block states of a modulated structure, or ``None`` (#1450).

    In the names of the IUCr modulated-structures dictionary (``cif_ms.dic``),
    flat or dotted.  It is read from **stated values**, never from the tags:
    Jana writes a modulation loop the structure does not use with a row of
    ``?`` (COD 7243652).
    """
    columns = _tag_columns(block, "_cell_", "_space_group_", "_superspace_group_")

    def said(tag: str) -> list[str]:
        return _said(columns.get(tag, []))

    vectors = [row for row in zip(*(columns.get(f"_cell_wave_vector_{c}", [])
                                    for c in "xyz"), strict=False)
               if not any(_states_nothing(v) for v in row)]
    dimension = [n for v in said("_cell_modulation_dimension")
                 if (n := gemmi.cif.as_number(v)) >= 1]       # NaN compares False
    symbol = next((s for tag in ("_space_group_ssg_name", "_superspace_group_name",
                                 "_space_group_ssg_name_it", "_superspace_group_name_it")
                   for s in said(tag)), None)
    operators = (said("_space_group_symop_ssg_operation_algebraic")
                 or said("_superspace_group_symop_operation_algebraic"))
    if not (vectors or dimension or symbol or operators):
        return None
    parts = []
    if symbol:
        parts.append(f"superspace group {symbol}")
    if vectors:
        parts.append(f"wave vector{'s' if len(vectors) > 1 else ''} "
                     + ", ".join(f"({', '.join(row)})" for row in vectors))
    if not parts:
        parts.append(f"_cell_modulation_dimension {int(dimension[0])}" if dimension
                     else "superspace-group operators")
    return " and ".join(parts)


def _printed_su(token: str) -> float:
    """The su a CIF number carries, 0 where it prints none."""
    number = _number_and_su(gemmi.cif.as_string(token))
    return float(number[1]) if number and number[1] else 0.0


def _existence_widths(block) -> dict[str, tuple[float, float]]:
    """The fraction of the modulation period each site exists over and its su,
    by label, for the sites the block gives one below 1 (:data:`_EXISTENCE_TAGS`).

    A crenel of width w is 1 inside an interval of that length and 0 outside
    (``cif_ms.dic``, ATOM_SITE_OCC_CRENEL; Petricek, van der Lee & Evain 1995,
    Acta Cryst. A51, 529).  A sawtooth displaces the atom on such an interval
    and places none outside it: the dictionary's own example, delta1-CoZn7.8
    (Lind et al. 2003, Acta Cryst. B59, 720), has Zn/Co = 7.80 with its
    sawtooth and crenel widths counted and 2.5 without.  Its text does not say so.
    """
    widths: dict[str, tuple[float, float]] = {}
    for label_tag, width_tag in _EXISTENCE_TAGS:
        for label, width in zip(block.find_values(label_tag),
                                block.find_values(width_tag), strict=False):
            w = gemmi.cif.as_number(width)
            if 0.0 < w < 1.0:                       # NaN compares False
                name = gemmi.cif.as_string(label)
                widths[name] = min((w, _printed_su(width)), widths.get(name, (1.0, 0.0)))
    return widths


def _width_is_apart(occ: float, occ_su: float, width: float, width_su: float) -> int:
    """1 where a listed occupancy is above its site's width, -1 where it is
    below, 0 where the two may be one number.

    One number, refined as the site's average and printed twice, differs by its
    rounding (:data:`OCCUPANCY_TOLERANCE`) or by three of the difference's su.
    """
    bar = max(OCCUPANCY_TOLERANCE, 3.0 * math.hypot(occ_su, width_su))
    return int(_past(occ - width, bar)) - int(_past(width - occ, bar))


def _report_averaged(path: str, atoms, averaged: dict[str, tuple[float, float]],
                     diagnostics: list[Diagnostic]) -> None:
    """Give the listed and the average occupancy of each site read at its average."""
    from ..io.projects.import_loss import listed

    held = {k: (a.label, *averaged[a.label])
            for k, a in enumerate(atoms) if a.label in averaged}
    if not held:
        return
    diagnostics.append(Diagnostic(
        level="warning", code="CIF_OCCUPANCY_AVERAGED",
        where=[f"{_atom_paths.base(0, atoms, k)}.occ" for k in held],
        message=(f"{path} lists an occupancy above the fraction of the modulation "
                 f"period the site exists over, so it is not the average over the "
                 f"period. The average, the listed occupancy times that fraction, "
                 f"was read: "
                 + listed(f"{label} at {occ * width:.4g} ({occ:.4g} × {width:.4g})"
                          for label, occ, width in held.values()) + "."),
        suggestion=("Compare the composition or the density with the file's own. "
                    "Where they differ, check the width and the occupancy against the "
                    "source: a wave on the site's occupancy would add to the average.")))


def _name_left_out(block, path, atoms, diagnostics: list[Diagnostic]) -> None:
    """Name what the block states of the model and the structure does not hold
    (WP-1911).

    ``_atom_site_attached_hydrogens`` counts the hydrogens with no coordinates
    of their own, so the structure's intensities lack them.  A preferred
    orientation and an extinction belong to the specimen the file's authors
    measured, and are named as settings.
    """
    from ..io.projects.import_loss import hydrogens_left_out, settings_left_out

    def column(*tags: str) -> list[str]:
        return next((list(found) for tag in tags
                     if len(found := block.find_values(tag))), [])

    labels = column("_atom_site_label", "_atom_site.label")
    counts = column("_atom_site_attached_hydrogens", "_atom_site.attached_hydrogens")
    held = {}
    for label, count in zip(labels, counts):
        number = gemmi.cif.as_number(count)
        if number == number and number > 0:       # "." and "?" read as NaN
            held[gemmi.cif.as_string(label)] = int(number)
    if held:
        hydrogens_left_out(diagnostics, str(path), held,
                           [_atom_paths.base(0, atoms, k)
                            for k, a in enumerate(atoms) if a.label in held])
    settings = []
    for words, path_, tags in (
            ("a preferred orientation", "phases.0.preferred_orientation",
             ("_pd_proc_ls_pref_orient_corr", "_pd_proc_ls.pref_orient_corr",
              "_pd_pref_orient_special_details", "_pd_pref_orient.special_details",
              "_pd_pref_orient_March_Dollase.r")),
            ("an extinction coefficient", "phases.0.extinction",
             ("_refine_ls_extinction_coef", "_refine_ls.extinction_coef"))):
        for value in column(*tags)[:1]:
            text = " ".join(gemmi.cif.as_string(value).split())
            if (gemmi.cif.is_null(value) or text.lower() in ("", "none", "no")
                    or gemmi.cif.as_number(value) == 0):
                continue
            settings.append((f"{words} ({text[:80]})", path_, ""))
    settings_left_out(diagnostics, str(path), settings,
                      held="Each belongs to the specimen the file's authors "
                           "measured.")


def structure_from_cif(path: str | os.PathLike[str], *, phase_name: str | None = None,
                       aniso: bool = False,
                       moment_ions: dict[str, str] | None = None,
                       moment_g: dict[str, float] | None = None,
                       nuclear_group: str = "auto",
                       diagnostics: list[Diagnostic] | None = None) -> Structure:
    """Read the structure block of a CIF into a single-phase :class:`Structure`.

    ``phase_name`` names the phase.  Without it the phase takes the name the
    file gives it: ``_pd_phase_name``, else ``_chemical_name_mineral``,
    ``_common`` or ``_systematic``, else the data block's name.

    The block is the file's only one, or the one holding atom sites where
    every other block states nothing (no tags, or only ``_audit_`` ones), which
    ``CIF_EMPTY_BLOCK_SKIPPED`` reports; any other file of several blocks is
    refused naming them (:func:`_structure_block`).  A file using the pre-2016
    draft magnetic tags is refused by name
    (:func:`~rietx.crystallography.magcif.refuse_draft_tags`).

    Uses gemmi's small-molecule reader, which resolves the space group from
    the recorded H-M (or Hall) symbol and carries fractional coordinates,
    occupancies, and isotropic/equivalent displacement parameters.  Where the
    file states both an H-M symbol and an operator loop, and the loop is a
    group of another type than the symbol's (a lost centring, a lost
    generator), the file is refused naming both groups (issue #913); another
    setting or origin of the symbol's group reads in the loop's setting, and
    one no symbol names keeps the loop as ``Phase.symmetry_operations`` under
    a bracketed label.  Two H-M symbols that name different groups or settings are refused
    naming both, unless operators or a Hall symbol settle the setting (issue
    #2548).  A coordinate written ``.`` or ``?`` is refused by site and tag, and
    an impossible cell number (a length of 0) by tag.  A cell item the file
    leaves out, or writes ``.`` or ``?``, is filled where its space group ties or
    fixes it, and ``diagnostics`` receives one ``CIF_CELL_FILLED_FROM_SYMMETRY``;
    one that symmetry leaves free is refused.

    ``aniso=True`` keeps ``_atom_site_aniso_U_ij`` (or ``B_ij``, as U = B/8π²) as an
    :class:`~rietx.schemas.structure.AnisoU` block on each site that has
    one, instead of collapsing it to U_eq.  It is opt-in for the same reason
    the schema field is: reading a file must not silently change which
    parameters a refinement plan will free.  Sites without an aniso loop keep
    their isotropic value either way, so a mixed file yields a mixed
    structure.  Without it, ``diagnostics=`` receives one ``CIF_ANISO_COLLAPSED``
    (info) counting the sites whose U_ij were read as U_eq.

    Species are passed through :func:`normalize_cif_species`, so the two wild
    type-symbol forms (``"O1"``, ``"O-2"``) arrive refinable instead of
    failing at the first stage compile.  Pass ``diagnostics=`` a list to
    record what changed: each species the rewritten forms came to appends one
    ``CIF_SPECIES_NORMALISED`` diagnostic naming the forms, with
    ``where`` carrying every affected atom path.  An atom whose element could
    not be read keeps its label as its species, and one ``CIF_SPECIES_UNREAD``
    (warning) lists them all.  An element read off a label that the file's
    ``_chemical_formula_sum`` does not have is kept, with
    ``CIF_SPECIES_NOT_IN_FORMULA`` (warning).

    A **modulated structure** is read as its average, and ``diagnostics`` says so
    with ``IMPORT_CORRECTION_NOT_CARRIED`` (warning).  A site that exists over a
    fraction w of the modulation period (a crenel or sawtooth width) averages at
    most w.  So one listed at a larger occupancy is listed at the value inside
    that part, and is read at the listed occupancy × w, with
    ``CIF_OCCUPANCY_AVERAGED`` (warning) giving both numbers.  One listed at w,
    within the two numbers' errors, or below it is read as listed.  A file naming a superspace
    group and no ordinary space group is refused, and so is a **composite**, whose
    subsystems each have a cell of their own.

    A **bracketed** H-M label beside an operation loop is a phase carrying its
    own operation list (what :func:`write_structure_block` writes for one), and
    comes back as that list in the file's order under that label — never as
    whatever symbol gemmi finds for the operations, which would drop the label
    and reorder the list a symmetry code indexes.

    **A nuclear file that states a parent** (``_parent_space_group.name_H-M_alt``
    with ``.child_transform_Pp_abc``, what :meth:`Structure.to_cif` writes for a
    displacive child) is read against it.  Where the group has no tabulated
    type in the file's axes the parent gives the cell its constraints and comes
    back as ``Phase.parent_cell``
    (:func:`~rietx.crystallography.parent_record.parent_cell_from_file`), and
    there operations that are not the parent's under that transform, or two
    parents that differ, are refused, naming both, and so is a file without it.
    Elsewhere the phase keeps its own cell and nothing built uses the parent:
    ``CIF_PARENT_NOT_KEPT`` (info) names what was not kept, and a parent the
    operations contradict, or two that differ, is dropped with
    ``CIF_PARENT_CONTRADICTED`` (warning), which says that the symbol, the
    transform or the child's group may be the wrong one.  A magCIF's parent is
    refused as before.

    **A magCIF** — a file carrying ``_space_group_symop_magn_operation.xyz``
    and an ``_atom_site_moment`` loop, which is what MAGNDATA, ISODISTORT and
    k-SUBGROUPSMAG emit — arrives as WP-1327's model: the operator list with
    its time-reversal signs on ``Phase.magnetic_symmetry``, the moments in
    crystal-axis components on the sites they name, and the BNS/OG symbol as
    metadata.  The nuclear space group's type comes from
    ``_parent_space_group.name_H-M_alt``, because a magCIF has no ordinary
    ``_space_group_name_H-M_alt`` at all and gemmi therefore resolves no space
    group for one (FullProf's undefined ``_parent_space_group.name_H-M`` is
    read where ``_alt`` is absent, and named:
    :func:`~rietx.crystallography.magcif.parent_space_group`); its setting is checked against the file's own operators
    (:func:`~rietx.crystallography.magcif.resolve_nuclear_symmetry`).  Two magnetic constructs are **refused by name** rather than
    half-read: a modulated structure (any ``_atom_site_moment_Fourier`` or
    special-function loop) and a structure stated in a *supercell* of its
    parent (the generic commensurate k ≠ 0 record) — see
    :mod:`rietx.crystallography.magcif`, which owns the vocabulary and both
    refusals.

    ``moment_ions`` and ``moment_g`` state, per site label, the two quantities
    no magnetic dictionary carries: the ion whose form factor the moment
    scatters with (``{"Mn1": "Mn3+"}``) and the Landé g a 4f moment needs.
    Where ``moment_ions`` says nothing the site's own type symbol is used.  A
    bare one (MAGNDATA writes ``Mn`` for a site that is chemically Mn³⁺) is
    refused, naming the ions to choose from and the ``moment_ions=`` entry
    that states one: the moment depends on the oxidation state, and no ion is
    assumed (the magnetic-path owner's ruling of 2026-12-20, reversing the
    #1806 reading as the most common ICSD ion).  A key of either that names no ``_atom_site_moment`` row is
    refused (:class:`~rietx.crystallography.magcif.MagCifError`), since a
    misspelled label would leave its site on that default in silence.

    ``nuclear_group`` chooses which group a magCIF's atom *positions* refine
    under (the moments always refine under the file's magnetic group).
    ``"auto"`` takes the highest tabulated group the file's atoms satisfy — the
    parent where it contains the file's operators and keeps every site's
    orbit, reported by ``CIF_MAGNETIC_NUCLEAR_GROUP``, else the file's own
    family group, reported by ``CIF_MAGNETIC_NUCLEAR_SETTING`` (issue #457) —
    in its tabulated setting, or, where no tabulated setting has exactly its
    operations, as its own operation list under a bracketed label
    (``Phase.symmetry_operations``); ``"file"`` always takes the file's own group; ``"parent"`` always takes the
    parent and raises by name where it cannot carry the file's atoms.  It acts
    where the nuclear group is derived from ``_parent_space_group``, and a file
    with no magnetic block ignores it
    (:func:`~rietx.crystallography.magcif.resolve_nuclear_symmetry`).
    """
    # gemmi's readers take a str only, so a pathlib.Path is turned into one
    # here, once, before any reader or message sees it.
    path = os.fspath(path)
    if nuclear_group not in magcif.NUCLEAR_GROUP_CHOICES:
        raise ValueError(
            f"nuclear_group={nuclear_group!r}: expected one of "
            f"{', '.join(map(repr, magcif.NUCLEAR_GROUP_CHOICES))}")
    try:
        doc = _gemmi_or_value_error(
            lambda: gemmi.cif.read(path), path,
            "could not be read as a small-molecule CIF")
    except ValueError as exc:
        fault = _syntax_fault(path, str(exc))
        if fault is None:
            raise
        raise ValueError(f"{exc}. {fault}") from exc
    text, latin1 = _file_text(path)
    # gemmi keeps a quoted value's bytes and decodes them as UTF-8 only when
    # asked, so a Latin-1 file parses and then raises a bare UnicodeDecodeError
    # at whichever value is read first (#2508): read such a file from this text
    if latin1 is not None:
        doc = _gemmi_or_value_error(
            lambda: gemmi.cif.read_string(latin1), path,
            "could not be read as a small-molecule CIF")
    # before the atom-site test: a file written wholly in the draft's tags has
    # no atom sites under the dictionary's names, and "no atom sites found"
    # would name the wrong cause (issue #1063, item 3)
    magcif.refuse_draft_tags(text, path)
    source = _structure_block(doc, path, diagnostics)
    # before gemmi's builder and every reader below: they take the DDL1 names
    # only, so a DDLm-spelled cell, operator loop or site was dropped (#2324)
    file_tags = _read_ddlm_names(source, path, magnetic=_magnetic_content(text))
    renames = _rename_labels(source, path, file_tags)
    # a caller keys moment_ions and moment_g by the file's own label; a label
    # stated once and renamed for being no path segment (``Mn(1)`` to
    # ``Mn_1_``) is the one site under either spelling (WP-2140)
    spelled = [old for _, old, _ in renames]
    respelled = {old: new for _, old, new in renames
                 if spelled.count(old) == 1 and label_segment_fault(old) is not None}
    if respelled:
        moment_ions = ({respelled.get(k, k): v for k, v in moment_ions.items()}
                       if moment_ions else moment_ions)
        moment_g = ({respelled.get(k, k): v for k, v in moment_g.items()}
                    if moment_g else moment_g)
    # the tensors as printed, before a B^ij is restated as the U^ij gemmi reads
    letter = _aniso_letter(source)
    printed_aniso = _aniso_statements(source, letter)
    if letter == "B":
        _restate_aniso_b_as_u(source)
    cell_tags = list(_CELL_TAGS.values())
    _impossible_cell(path, source, cell_tags, file_tags)

    def build():
        return _gemmi_or_value_error(
            lambda: gemmi.make_small_structure_from_block(source), path,
            "could not be read as a small-molecule CIF")

    small = build()
    if not small.sites:
        raise ValueError(
            f"no atom sites found in {path}. For a Le Bail or Pawley fit of its "
            "cell alone, rietx.schemas.structure.lebail_scaffold(space_group, "
            "(a, b, c, alpha, beta, gamma)) builds the Structure")
    filled = _fill_cell(path, source, small, magnetic=_magnetic_content(text),
                        spelled=file_tags)
    if filled:
        _impossible_cell(path, source, cell_tags, file_tags)
        small = build()
    _refuse_cell_items_apart(path, source)
    cell_values = (small.cell.a, small.cell.b, small.cell.c,
                   small.cell.alpha, small.cell.beta, small.cell.gamma)
    # A magCIF's null cell *length* reaches gemmi as no cell at all, so it keeps
    # its default (1, 1, 1, 90, 90, 90) and no NaN shows; the tokens are read
    # too, or the file builds a 1 Å cell in silence (#913 item 1's refusal).
    if (any(math.isnan(v) for v in cell_values)
            or any(source.find_value(t) in ("?", ".") for t in cell_tags)):
        _number_fault(path, source, cell_tags, spelled=file_tags)
    for site in small.sites:
        if any(math.isnan(v) for v in (site.fract.x, site.fract.y,
                                       site.fract.z, site.occ)):
            _number_fault(path, source,
                          ["_atom_site_fract_x", "_atom_site_fract_y",
                           "_atom_site_fract_z", "_atom_site_occupancy"],
                          label=site.label, spelled=file_tags)

    # The magnetic arm's refusals run **before** anything is built and
    # whether or not the file also states an ordinary space group: a magCIF
    # from ISODISTORT can carry both, and a refusal that fires only on the
    # branch where the nuclear symbol is missing is a construct dropped
    # exactly where the file was most complete.
    block = None
    magnetic_symmetry = None
    if _magnetic_content(text):
        block = source
        magcif.refuse_modulation(block, text, path)
        magcif.refuse_a_magnetic_supercell(block, text, path)
        magcif.refuse_other_transform_spellings(block, path)
        magnetic_symmetry = magcif.read_magnetic_symmetry(
            block, text, path, diagnostics=diagnostics)
    _refuse_composite(path, source)

    listed = None
    if split_group_label(small.spacegroup_hm or "") is not None and small.symops:
        listed = [str(op) for op in small.symops]
    elif block is None and small.symops and (small.spacegroup_hm or "").strip():
        # a magCIF's nuclear group is magcif.resolve_nuclear_symmetry's to check
        _refuse_operators_against_symbol(path, source, small.spacegroup_hm,
                                         [str(op) for op in small.symops],
                                         spelled=file_tags)
    sg = (OperatorGroup(label=small.spacegroup_hm.strip(), xyz=tuple(listed))
          if listed else small.spacegroup)
    if block is None and listed is None and small.symops:
        own = _untabulated_loop_group([str(op) for op in small.symops])
        if own is not None:
            sg, listed = own, list(own.xyz)
    # A bare two-origin symbol that neither the operators nor a Hall symbol
    # settle leaves the origin open, and gemmi's small-structure read takes
    # origin choice 2.  Where the legacy H-M tag names the origin, that is the
    # one read.  Otherwise it is read in origin choice 1, as the same symbol
    # typed into a Phase is (DESIGN-RULES Rule 1), and reported at read by
    # _origin_assumed.
    if block is None and listed is None:
        bare = _bare_two_origin(source, small, sg)
        if bare is not None:
            sg = gemmi.SpaceGroup(_legacy_origin(source, bare) or bare[0])
    if sg is None:
        # fall back on the raw H-M string in the file, then on the magCIF
        # parent symbol: a magCIF states no ordinary H-M symbol at all — the
        # magnetic block replaces it — so gemmi resolves no space group for
        # one, and the *nuclear* group is the parent's.  The magnetic operator
        # list cannot supply it: a type-III group is an index-2 subgroup of the
        # parent, so the nuclear symmetry is strictly higher than the
        # operators state.
        hm = (source.find_value("_symmetry_space_group_name_H-M")
              or source.find_value("_space_group_name_H-M_alt")
              or (magcif.parent_space_group(source, path,
                                            diagnostics=diagnostics)
                  if block is not None else None)
              or next((v for tag in ("_space_group.name_H-M_alt",
                                     "_space_group.name_H-M_full")
                       if (v := source.find_value(tag)) is not None
                       and not _states_nothing(v)), None))
        if hm is None and block is not None:
            raise magcif.MagCifError(
                f"{path} states a magnetic structure and no space group this "
                f"reader can resolve: neither an ordinary "
                f"_space_group_name_H-M_alt nor the magCIF "
                f"_parent_space_group.name_H-M_alt (or its undefined spelling "
                f"{magcif.PARENT_HM_UNDEFINED}). The magnetic operator list "
                f"alone cannot supply it — a type-III magnetic group is an "
                f"index-2 subgroup of the parent, so the nuclear symmetry is "
                f"strictly *higher* than the operators state, and a phase "
                f"built from them would carry the wrong absences and the wrong "
                f"site multiplicities.")
        if hm is None:
            if (stated := _modulation(source)) is not None:
                raise ValueError(
                    f"{path} describes a modulated structure, with {stated}, "
                    f"and names no ordinary space group. rietx refines no "
                    f"modulation of a nuclear structure. To read the average "
                    f"structure alone, add its space group to a copy of the "
                    f"file as _space_group_name_H-M_alt")
            raise ValueError(f"CIF {path} has no resolvable space group")
        if block is not None and magnetic_symmetry is not None:
            # The nuclear group of a magCIF is derived from the file's own
            # magnetic operators (time reversal dropped), never from the H-M
            # symbol alone: gemmi's tabulated operator set for a symbol can
            # sit at a different origin than the setting this file's cell,
            # coordinates and moments are actually stated in (measured on
            # Ima2/space group 46). The parent is kept where it contains the
            # file's operators and gives every site its own orbit; otherwise the
            # tabulated setting the operators state is taken, or else the
            # file's own operation list under a bracketed label (magcif.resolve_nuclear_symmetry, tier 3).
            sg = magcif.resolve_nuclear_symmetry(
                hm, magnetic_symmetry, path, diagnostics=diagnostics,
                nuclear_group=nuclear_group,
                sites=[(site.label, (site.fract.x, site.fract.y, site.fract.z))
                       for site in small.sites])
            if isinstance(sg, OperatorGroup):
                listed = list(sg.xyz)
        else:
            sg = gemmi.find_spacegroup_by_name(hm.strip("'\""))
            if sg is None:
                raise ValueError(f"unrecognised space group {hm!r} in {path}")

    # a magCIF's parent is magcif's to read; a nuclear file that states one is
    # held to its own operations before anything is built from them
    # (a child whose group has no tabulated type in these axes needs it: the
    # parent gives its cell its constraints; any other child is read without it)
    parent_needed = (block is None and isinstance(sg, OperatorGroup)
                     and _closest_type(sg.xyz) is None)
    parent = (parent_record.stated_parent(source, sg, path, diagnostics,
                                          needed=parent_needed)
              if block is None else None)

    cell = small.cell
    atoms: list[Atom] = []
    rewrites: dict[str, tuple[str, str, list[str]]] = {}
    from_label: set[str] = set()
    # CIF tags are case-insensitive, so the gate that spares an ordered file its
    # second parse is too
    disorder = (_disorder_columns(source)
                if re.search(r"(?i)_atom_site[._]disorder", text) else {})
    site_statements = _site_statements(source)
    # the writer chooses its U against this very arithmetic (io/cif/blocks)
    from ..io.cif.blocks import b_from_u

    # gemmi gives a file with no type column its labels as types, and a null
    # type (``?``) no name at all, so both are read off the file's own label
    typed = len(source.find_values("_atom_site_type_symbol")) > 0
    written = {new: old for _, old, new in renames}
    collapsed: list[str] = []
    # a magnetic file that states a modulation was refused above
    widths = _existence_widths(source) if block is None else {}
    averaged: dict[str, tuple[float, float]] = {}
    unsettled: dict[str, tuple[float, float]] = {}
    for site in small.sites:
        has_aniso = site.aniso.nonzero()
        if has_aniso and not aniso:
            collapsed.append(site.label)
        u_iso = site.u_iso
        said = site_statements.get(site.label, {})
        # a displacement parameter the file states is the file's, zero included:
        # `0.000(75)` is a number at the floor, not an absent column
        if not u_iso and not said.get("iso"):
            # U_eq from the trace is an approximation (the exact form weights
            # by the metric — adp.u_equivalent); it only feeds the isotropic
            # fallback, where the tensor is being discarded anyway
            u_eq = (site.aniso.u11 + site.aniso.u22 + site.aniso.u33) / 3.0
            u_iso = u_eq if u_eq > 0 else BISO_SEED / (8.0 * math.pi ** 2)
        b_iso = b_from_u(u_iso)
        if typed and site.type_symbol:
            raw = site.type_symbol
            species, note = normalize_cif_species(raw)
        else:
            raw = written.get(site.label, site.label)
            species, note = _label_species(raw)
            from_label.add(site.label)
        if note is not None:
            rewrites.setdefault(raw, (species, note, []))[2].append(site.label)
        # an occupancy the file leaves out, or writes as a null ('?' or
        # '.'), reads as 1.0: the default `_enumeration_default 1.0` of
        # `_atom_site_occupancy` in the IUCr core dictionary 2.4.5 (DDL1).
        # The DDLm core 3.3.0 vendored in tests/data states none (#913)
        occ = site.occ if site.occ or said.get("occ") else 1.0
        width, width_su = widths.pop(site.label, (1.0, 0.0))
        apart = 0 if width == 1.0 else _width_is_apart(
            occ, said.get("occ_su", 0.0), width, width_su)
        if apart > 0:
            averaged[site.label] = (occ, width)
            occ *= width            # before the tests below that sum occupancies
        elif apart < 0:
            unsettled[site.label] = (occ, width)
        atoms.append(Atom(
            label=site.label,
            species=species,
            x=Parameter(value=site.fract.x),
            y=Parameter(value=site.fract.y),
            z=Parameter(value=site.fract.z),
            occ=Parameter(value=occ, min=0.0),
            biso=Parameter(value=b_iso, unit="A^2"),
            aniso=(AnisoU.from_values([site.aniso.u11, site.aniso.u22, site.aniso.u33,
                                       site.aniso.u12, site.aniso.u13, site.aniso.u23])
                   if aniso and has_aniso else None),
            disorder_assembly=disorder.get(site.label, (None, None))[0],
            disorder_group=disorder.get(site.label, (None, None))[1],
        ))

    first_own = len(diagnostics) if diagnostics is not None else 0
    repeats: dict[str, str] = {}
    # the file's own statement first: a site it says is on a special position is
    # moved there under its own diagnostic, before the twin merge below can
    # collapse it unannounced.  The rows carry labels until the list is final.
    # Before either, a site the file printed to its own rounding of a special
    # position is read on it (CIF_PRINTED_ROUNDING), which reports nothing.
    _read_rounded_sites_on_position(sg, atoms, site_statements)
    stated_diagnostics = _snap_to_stated_multiplicity(
        sg, atoms, site_statements, path=path, shelxl=_names_shelxl(source))
    if diagnostics is not None:
        diagnostics.extend(stated_diagnostics)
    atoms = _merge_twins(path, sg, cell, atoms, diagnostics)
    twice = _sites_listed_twice(sg, atoms)
    moment_labels = (set(magcif._column(block, "_atom_site_moment.label"))
                     if block is not None else set())
    atoms_listed = atoms
    dropped = _drop_listed_twice(path, atoms, twice, moment_labels,
                                 diagnostics, repeats=repeats)
    atoms = [a for k, a in enumerate(atoms) if k not in dropped]

    angles = {"alpha": cell.alpha, "beta": cell.beta, "gamma": cell.gamma}
    parent_cell = None
    if parent_needed:
        # no tabulated type in these axes, so the table has no angles to fix or
        # lengths to tie: the parent the file states carries the constraints
        parent_cell, tied = _cell_through_the_parent(
            sg, {"a": cell.a, "b": cell.b, "c": cell.c, **angles},
            source, parent, path, diagnostics)
    else:
        angles = _correct_symmetry_angles(sg, angles, path, diagnostics)
        tied = _correct_cell_ties(
            sg, {"a": cell.a, "b": cell.b, "c": cell.c, **angles},
            _printed_cell_tokens(source), path, diagnostics)
        if parent is not None and not parent.dropped and diagnostics is not None:
            diagnostics.append(_parent_not_kept(parent, sg, path))
    if filled:
        _report_filled_cell(path, sg, tied, filled, diagnostics, file_tags)
    lengths = {name: tied[name] for name in ("a", "b", "c")}
    angles = {name: tied[name] for name in ("alpha", "beta", "gamma")}

    if block is not None:
        cell6 = (lengths["a"], lengths["b"], lengths["c"],
                 angles["alpha"], angles["beta"], angles["gamma"])
        written_ions, written_g = magcif.read_private_moment_items(block)
        ions = {**written_ions, **(moment_ions or {})}
        g_factors = {**written_g, **(moment_g or {})}
        moments = magcif.read_moments(block, cell6, path, ions=ions,
                                      g_factors=g_factors)
        if twice and magnetic_symmetry is not None:
            gone = {atoms_listed[k].label for k in _drop_listed_twice(
                path, atoms_listed, twice, moment_labels, diagnostics,
                moments=moments, group=magnetic_symmetry.group(),
                repeats=repeats)}
            for label in gone:
                moments.pop(label, None)
            atoms = [a for a in atoms if a.label not in gone]
        by_label = {a.label: (j, a) for j, a in enumerate(atoms)}
        unmatched = sorted(set(moments) - set(by_label))
        if unmatched:
            raise magcif.MagCifError(
                f"{path}: the _atom_site_moment loop names "
                f"{', '.join(repr(u) for u in unmatched)}, which is not an "
                f"_atom_site_label in this block "
                f"({', '.join(repr(k) for k in by_label)}). A moment whose "
                f"site cannot be found is refused rather than dropped — it is "
                f"the whole magnetic contribution of that site.")
        # A caller's key that names no moment row is a misspelling, and a
        # misspelled ion would leave its site on the neutral atom's form
        # factor with nothing said -- the TOPAS arm refuses a misspelled
        # phase name for the same reason (review of #478, follow-up)
        for argument, stated in (("moment_ions", moment_ions),
                                 ("moment_g", moment_g)):
            stray = sorted(set(stated or {}) - set(moments))
            if stray:
                raise magcif.MagCifError(
                    f"{path}: {argument} names "
                    f"{', '.join(repr(k) for k in stray)}, which "
                    f"{'is' if len(stray) == 1 else 'are'} not a label in this "
                    f"file's _atom_site_moment loop "
                    f"({', '.join(repr(k) for k in moments) or 'no moments'}). "
                    f"A misspelled label would leave that site's moment on the "
                    f"file's own default with nothing said, so it is refused.")
        if moments and magnetic_symmetry is None:
            raise magcif.MagCifError(
                f"{path} states moments on "
                f"{', '.join(repr(k) for k in moments)} and no "
                f"_space_group_symop_magn_operation.xyz loop. A moment is only "
                f"meaningful under a magnetic space group — it is what gives "
                f"the moment an allowed subspace and an orbit — so the "
                f"operator list is not optional here.")
        from .magnetic import form_factor

        group = magnetic_symmetry.group()
        unstated: dict[str, str] = {}
        for label, (moment, row) in moments.items():
            j, atom = by_label[label]
            # A moment the operators constrain, printed to fewer decimals than
            # the constraint needs, sits just off its allowed subspace; within
            # half a unit in each printed place it is put on it, and said so
            # (``CIF_MAGNETIC_MOMENT_ON_ALLOWED``), the moment counterpart of a
            # site snapped onto its special position.  Beyond the print, the
            # phase's own check refuses it as before.
            moved = magcif.moment_within_print(
                moment, row,
                group.allowed_moment_basis((atom.x.value, atom.y.value,
                                            atom.z.value)))
            if moved is not None:
                components, shift = moved
                before = moment.values()
                moment = moment.model_copy(update={
                    f"crystalaxis_{a}": getattr(moment, f"crystalaxis_{a}")
                    .model_copy(update={"value": v})
                    for a, v in zip("xyz", components)})
                if diagnostics is not None:
                    diagnostics.append(Diagnostic(
                        level="info", code="CIF_MAGNETIC_MOMENT_ON_ALLOWED",
                        where=[f"{_atom_paths.base(0, atoms, j)}.moment"], value=shift,
                        message=(
                            f"{path}: site {label!r}'s moment "
                            f"{[round(v, 6) for v in before]} mu_B lies off "
                            f"the subspace its site symmetry allows, within "
                            f"the file's printed precision. It was moved onto "
                            f"it: {[round(v, 6) for v in components]} "
                            f"(largest component moved {shift:.2g} mu_B)."),
                        suggestion=None))
            # The ion is the one quantity a magCIF cannot state (there is no
            # such item in ``cif_mag.dic``), so it falls back on the site's own
            # type symbol. A bare one leaves the oxidation state open, and the
            # moment depends on it, so it is refused, every such site in one
            # message with the ions to state (the 2026-12-20 ruling, reversing
            # #1806's most-common-ion reading).
            ion = moment.ion or atom.species
            g = moment.g
            if not moment.ion and form_factor.is_bare(ion):
                unstated[label] = ion
                continue
            atoms[j] = atom.model_copy(update={
                "moment": moment.model_copy(update={"ion": ion, "g": g})})
        if unstated:
            raise magcif.MagCifError(_bare_moment_sites_refusal(
                path, unstated, {k: m.g for k, (m, _r) in moments.items()}))
        if diagnostics is not None and magnetic_symmetry is not None:
            diagnostics.extend(magcif.magnetic_diagnostics(
                path, {k: (atoms[by_label[k][0]].moment, row)
                       for k, (_m, row) in moments.items()},
                magnetic_symmetry,
                {a.label: (j, a) for j, a in enumerate(atoms)}, cell6))

    if aniso:
        # after the last site is merged, dropped or snapped: the stabiliser
        # that sets the allowed tensors is the final position's
        projected = _project_printed_adps(sg, atoms, printed_aniso, letter)
        if projected and diagnostics is not None:
            diagnostics.append(_adp_projected_diagnostic(path, atoms, projected, letter))

    if diagnostics is not None:
        # after the last site is merged or dropped, so every path below names
        # the site it is about
        _locate(diagnostics, atoms, {"CIF_SITE_TWINS_MERGED", "SITE_TWINS_KEPT", "CIF_SITE_LISTED_TWICE",
                                      "SITE_SNAPPED_TO_SPECIAL_POSITION",
                                      "CIF_SITE_MULTIPLICITY_DISAGREES"},
                start=first_own, repeats=repeats)
        index = {a.label: k for k, a in enumerate(atoms)}
        if renames:
            # every rename is said, since a dropped repeat's own note names
            # its new label; ``where`` holds the sites that are still there
            from .twins import labels_renamed
            renamed = labels_renamed(
                path, phase_name or _phase_name(source), renames, None)
            diagnostics.append(renamed.model_copy(update={"where": [
                f"{_atom_paths.base(0, atoms, index[new])}.label"
                for _, _, new in renames if new in index]}))
        # one line per reading, not per label: a file with no type column has a
        # different raw form for every atom (``S1`` … ``S14``, all read as S)
        readings: dict[tuple[str, str], tuple[list[str], list[str]]] = {}
        for raw, (canonical, note, labels) in rewrites.items():
            raws, atoms_of = readings.setdefault((canonical, note), ([], []))
            raws.append(raw)
            atoms_of.extend(labels)
        for (canonical, note), (raws, labels) in readings.items():
            # a form that is more than its element and a number is named first
            raws.sort(key=lambda raw: re.fullmatch(r"[A-Za-z]{1,2}\d*", raw) is not None)
            named = ", ".join(repr(raw) for raw in raws[:4])
            if len(raws) > 4:
                named += f" and {len(raws) - 4} more"
            diagnostics.append(Diagnostic(
                level="info", code="CIF_SPECIES_NORMALISED",
                message=(f"Species {named} in {path} "
                         f"{'was' if len(raws) == 1 else 'were'} read as "
                         f"{canonical!r} ({note})."),
                where=[f"{_atom_paths.base(0, atoms, index[label])}.species"
                       for label in labels if label in index]))
        diagnostics.extend(_doubtful_species(path, source, atoms, from_label))
        diagnostics.extend(snap_diagnostics(
            sg, [(a.label, (a.x.value, a.y.value, a.z.value)) for a in atoms],
            source=path, prefix="phases.0"))
        if block is None and listed is None:
            diagnostics.extend(_origin_assumed(
                path, source, small, sg, (*lengths.values(), *angles.values()),
                atoms, spelled=file_tags))
        # the loop's tensors are dropped here, so the reader says how many
        # (WP-1468, #1056): an ellipsoid figure of this structure is spheres
        collapsed_labels = set(collapsed)
        kept = [k for k, a in enumerate(atoms) if a.label in collapsed_labels]
        if kept:
            # a stated zero is read as stated, so such a site is not at its U_eq
            zeros = [atoms[k].label for k in kept if atoms[k].biso.value == 0.0]
            message = (f"{path}: {_sites(len(kept), letter)} in the file and "
                       f"{'was' if len(kept) == 1 else 'were'} read as U_eq; "
                       f"pass aniso=True to keep {'it' if len(kept) == 1 else 'them'}.")
            if zeros:
                message = message.replace(
                    "read as U_eq", "read as the isotropic value the file states")
                message += (f" That value is 0 for {', '.join(zeros)}, so "
                            f"{'its' if len(zeros) == 1 else 'their'} B was read as 0.")
            diagnostics.append(Diagnostic(
                level="info", code="CIF_ANISO_COLLAPSED",
                message=message,
                where=[f"{_atom_paths.base(0, atoms, k)}.biso" for k in kept]))

        _name_left_out(source, path, atoms, diagnostics)
        # a magnetic file is magcif.refuse_modulation's to judge
        stated = _modulation(source) if block is None else None
        if stated is None and (averaged or unsettled or widths):
            stated = "a site that exists over part of the modulation period"
        if stated is not None:
            from ..io.projects.import_loss import modulation_left_out

            modulation_left_out(diagnostics, str(path), stated,
                                unsettled=unsettled, no_site=widths)
        _report_averaged(path, atoms, averaged, diagnostics)

    phase = Phase(
        # gemmi names a bare `data_` block " ", which is no name
        name=phase_name or _phase_name(source),
        space_group=sg.xhm(),
        symmetry_operations=listed,
        cell=Cell(
            # bounds deliberately left open: a finite bound here would read
            # as a claim by the caller
            a=Parameter(value=lengths["a"]),
            b=Parameter(value=lengths["b"]),
            c=Parameter(value=lengths["c"]),
            alpha=Parameter(value=angles["alpha"]),
            beta=Parameter(value=angles["beta"]),
            gamma=Parameter(value=angles["gamma"]),
        ),
        atoms=atoms,
        magnetic_symmetry=magnetic_symmetry,
        parent_cell=parent_cell,
    )
    check_group_is_structure_symmetry(phase)
    structure = Structure(phases=[phase])
    return structure


def _sites(n: int, letter: str = "U") -> str:
    return f"{n} site carries {letter}_ij" if n == 1 else f"{n} sites carry {letter}_ij"


def format_su(value: float, esd: float | None, *, decimals: int = 6) -> str:
    """A number with its standard uncertainty in ``value(su)`` notation.

    Parameters
    ----------
    value
        The number to write.
    esd
        Its standard uncertainty, in the same unit. ``None``, zero, a negative or a
        non-finite one writes the number alone.
    decimals
        How many decimals the number has when it is written alone. With an esd, the esd
        sets them.

    Notes
    -----
    The su carries **two significant figures** and the value is quoted to
    exactly that precision — ``4.59370(25)``, not ``4.593700(250)`` — the
    crystallographic convention (IUCr; Schwarzenbach et al., 1989, Acta Cryst.
    A45, 63): an esd of 2.5·10⁻⁴ says the sixth decimal is not knowledge.  The
    esd therefore sets the number of decimals; ``decimals`` governs only the
    no-esd case.

    Three traps this handles:

    - **Decade boundary.**  An esd like 0.0999 rounds *up* to two figures as
      ``100``; that is renormalised to ``0.10`` → ``value(10)`` with one fewer
      decimal, never the spurious three-figure ``(100)``.
    - **esd ≥ 1.**  The value loses decimals and the su keeps its trailing
      magnitude: 123.4 ± 2.5 → ``123.4(25)``; 12345 ± 250 → ``12340(250)``.
    - **No esd** (``None``, non-positive, or non-finite — a fixed parameter or
      one the fit could not estimate): the plain number is written, never an
      implied uncertainty.
    """
    if esd is None or not (esd > 0.0) or not math.isfinite(esd):
        return f"{value:.{decimals}f}"
    p = math.floor(math.log10(esd))       # decade of the esd's leading digit
    ndp = 1 - p                            # decimals so the su shows two figures
    su = round(esd * 10 ** ndp)            # 2-figure integer, normally 10..99
    if su >= 100:                          # rounded up across a decade (99.6→100)
        su //= 10
        ndp -= 1
    if su <= 0:                            # esd underflowed the printable range
        return f"{value:.{decimals}f}"
    if ndp > 0:
        return f"{value:.{ndp}f}({su})"
    scale = 10 ** (-ndp)                    # esd ≥ ~10: su carries trailing zeros
    return f"{round(value / scale) * scale:.0f}({su * scale})"


#: How far :func:`structure_from_cif` will move a site to reach the special
#: position the file's own ``_atom_site_site_symmetry_multiplicity`` states.  The
#: orbit tolerance (``symmetry.SITE_TOL``, 1e-4) reads a site further off as a
#: general position of twice the multiplicity.  This is as far as a print to
#: three decimals takes a site: each coordinate is off by at most 5e-4, a row
#: carries up to three of them (y against x − y), and three-decimal numbers leave
#: a whole number of thousandths, so 1e-3 and never 1.5e-3.  Positions at thirds,
#: which no decimal holds, were swept over every tabulated setting and need no
#: more.  In a file printed finer it is an allowance: the 6e site of
#: rhombohedral-axes hematite, x + y = 1.5002, is 2e-4 off where four decimals
#: explain 1e-4, and it is moved because the file states multiplicity 6.
CIF_STATED_MULTIPLICITY_SNAP_TOL = 1e-3


def _site_statements(block) -> dict[str, dict]:
    """What each site label's row states, per column, where gemmi cannot say.

    ``small.sites`` holds ``u_iso = 0`` and ``occ = 1`` for a column the file
    does not carry and for one that states them, so "stated zero" and "absent"
    are not told apart there.  Returns ``{label: {"iso": bool, "occ": bool, "occ_su": float,
    "multiplicity": int | None, "may_be_order": bool, "printed": tuple | None}}`` read from the
    block itself; a null (``.`` or ``?``) is not a statement.  The multiplicity comes
    from ``_atom_site_site_symmetry_multiplicity``, else from its older name
    ``_atom_site_symmetry_multiplicity``, else it is the number leading a
    ``_atom_site_Wyckoff_symbol`` (``6e``).  The core dictionary deprecates the
    older name because programs disagreed about what it holds, so
    ``may_be_order`` marks a number read from it, and a null under the current
    name is filled from it only where no row gives the two different numbers.
    ``printed`` is the three fractional
    coordinates as the file prints them, esd dropped, which is what
    :func:`_within_printed_rounding` reads the file's precision from; ``None``
    where any of the three is not a plain decimal.
    """
    table = block.find("_atom_site_", [
        "label", "?U_iso_or_equiv", "?B_iso_or_equiv", "?occupancy",
        "?site_symmetry_multiplicity", "?symmetry_multiplicity", "?Wyckoff_symbol",
        "?fract_x", "?fract_y", "?fract_z"])
    out: dict[str, dict] = {}

    def number(row, k):
        if not row.has(k) or gemmi.cif.is_null(row[k]):
            return None
        digits = re.match(r"\d+", gemmi.cif.as_string(row[k]).strip())
        return int(digits.group()) if digits else None

    both = [(number(row, 4), number(row, 5)) for row in table]
    fill = all(new is None or old in (None, new) for new, old in both)
    for row, (new, old) in zip(table, both, strict=True):
        def stated(k):
            return row.has(k) and not gemmi.cif.is_null(row[k])
        older = new is None and fill and old is not None
        multiplicity = old if older else new if new is not None else number(row, 6)
        printed = tuple(_printed_decimal(gemmi.cif.as_string(row[k]))
                        if stated(k) else None for k in (7, 8, 9))
        out.setdefault(gemmi.cif.as_string(row[0]), {
            "iso": stated(1) or stated(2), "occ": stated(3),
            "occ_su": _printed_su(row[3]) if stated(3) else 0.0,
            "multiplicity": multiplicity, "may_be_order": older,
            "printed": None if None in printed else printed})
    return out


def _printed_decimal(token: str) -> Decimal | None:
    """A CIF number as the decimal it prints, its esd dropped: ``0.24198(3)`` →
    ``Decimal('0.24198')``, which keeps the printed digit count.  ``None`` for
    anything that is not a plain number."""
    try:
        value = Decimal(re.sub(r"\(\d+\)$", "", token.strip()))
    except InvalidOperation:
        return None
    return value if value.is_finite() else None


def _printed_half(token: Decimal) -> Decimal:
    """Half a unit in ``token``'s last printed digit
    (:data:`CIF_PRINTED_ROUNDING` scaled by its exponent): ``0.0123`` → 5e-5."""
    return Decimal(repr(CIF_PRINTED_ROUNDING)).scaleb(token.as_tuple().exponent)


def _within_printed_rounding(position, printed) -> bool:
    """Whether moving a site to ``position`` changes no coordinate by more than
    the file's own rounding of it (:data:`CIF_PRINTED_ROUNDING` of its last
    printed digit).  Exact in decimal, so a special value that falls on a
    rounding tie (1/8 printed ``0.12``) is within it rather than a float's
    width outside.  The difference is taken modulo a lattice translation, the
    snap's own convention."""
    if printed is None:
        return False
    for value, token in zip(position, printed, strict=True):
        diff = Decimal(float(value)) - token
        diff -= diff.to_integral_value(rounding=ROUND_HALF_EVEN)
        if abs(diff) > _printed_half(token):
            return False
    return True


#: The tensor components in the order :class:`AnisoU` holds them.
_ANISO_IJ = ("11", "22", "33", "12", "13", "23")


def _aniso_letter(block) -> str:
    """``"B"`` where the block states its tensors as B^ij and none as U^ij."""
    def stated(letter):
        return any(not _states_nothing(v) for ij in _ANISO_IJ
                   for v in block.find_values(f"_atom_site_aniso_{letter}_{ij}"))
    return "B" if stated("B") and not stated("U") else "U"


def _restate_aniso_b_as_u(block) -> None:
    """Write the block's B^ij columns as the U^ij gemmi's builder reads.

    B = 8 pi^2 U (core dictionary, ``_atom_site_aniso.B_11``).
    gemmi 0.7.5 carries no ``_atom_site_aniso_B_ij`` onto a site, so such a
    tensor was dropped in silence, and a file with no isotropic column read at
    the 0.5 A^2 seed.  A token that is no number stays as it is written.
    """
    for ij in _ANISO_IJ:
        tag = f"_atom_site_aniso_U_{ij}"
        empty = block.find_values(tag)
        if len(empty):
            empty.erase()
        column = block.find_values(f"_atom_site_aniso_B_{ij}")
        if not len(column):
            continue
        for k in range(len(column)):
            value = gemmi.cif.as_number(column[k])
            if math.isfinite(value):
                column[k] = repr(value / (8.0 * math.pi ** 2))
        column.tag = tag


def _aniso_statements(block, letter: str = "U") -> dict[str, tuple[Decimal, ...]]:
    """Each aniso row's six U^ij (or B^ij) as the file prints them, esd dropped.

    Keyed by ``_atom_site_aniso_label`` in (U11, U22, U33, U12, U13, U23)
    order; a row with any component null or not a plain decimal is left out,
    since its precision is not a box on the six components.
    """
    table = block.find("_atom_site_aniso_", [
        "label", *(f"{letter}_{ij}" for ij in _ANISO_IJ)])
    out: dict[str, tuple[Decimal, ...]] = {}
    for row in table:
        printed = tuple(
            None if gemmi.cif.is_null(row[k])
            else _printed_decimal(gemmi.cif.as_string(row[k]))
            for k in range(1, 7))
        if None not in printed:
            out.setdefault(gemmi.cif.as_string(row[0]), printed)
    return out


def _adp_within_print(basis: np.ndarray, u: np.ndarray,
                      printed: tuple[Decimal, ...]) -> np.ndarray | None:
    """The allowed tensor nearest the printed one inside the file's rounding.

    Each component printed to d decimals stands for any value within
    :data:`CIF_PRINTED_ROUNDING` of its last digit, so the tensor the file
    rounded lies in that box around the print.  Returns the point of the
    allowed subspace (rows of ``basis``) nearest the print in the box's own
    units, a Chebyshev fit solved as a linear programme like
    :func:`~rietx.crystallography.magcif.moment_within_print`, or ``None``
    where no allowed tensor lies inside the box.

    A component printed as **zero**, at any number of decimals, or as a whole
    number is held **exact**.  A zero is how a writer states a component the
    symmetry zeroes, and the one error this repair must not absorb is a
    writer's zero where the site needs a value: U12 written ``0`` or ``0.0``
    on a hexagonal three-fold axis, where U12 = U11/2.  Read as a rounding,
    ``0.0`` is ±0.05 Å² and would take U12 to 0.00615 Å² as a repair.  And no
    crystal's U^ij is quoted to a whole Å², so a whole-number token is the
    writer's exact value too.  The cost: a 2:1 tie between components small
    enough that one prints as zero stays refused, as it was before.
    """
    from .wyckoff import nearest_allowed_within_print

    half = np.array([float(_printed_half(token))
                     if token.as_tuple().exponent < 0 and token != 0 else 0.0
                     for token in printed])
    return nearest_allowed_within_print(
        np.asarray(basis, dtype=np.float64).T, u, half)


def _project_printed_adps(sg, atoms: list[Atom],
                          printed: dict[str, tuple[Decimal, ...]], letter: str = "U",
                          ) -> list[tuple[int, str, list[str], float]]:
    """Put a printed U^ij on its site's allowed subspace where the print admits it.

    ``ParameterTable`` refuses a tensor off the subspace
    (:func:`~rietx.crystallography.wyckoff.adp_projection`), and rightly, since
    it has no channel to say it moved one.  But a file printing U11 = 0.0123
    and U12 = 0.0062 on ZnO's 3m site, which needs U12 = U11/2, is that
    relation rounded to four decimals, not a contradiction of it (WP-2016).
    So a tensor with an allowed point inside the box of its own rounding
    (:func:`_adp_within_print`) is stored at that point, in place; one without
    is left as printed, for the table to refuse.  A file printing B^ij
    (``letter``) is judged in B, whose rounding its digits state.  Returns
    ``(index, label, components moved, largest move in Å²)`` per site moved.
    """
    from .adp import U_NAMES
    from .wyckoff import adp_basis, adp_projection, stabilizer_rotations

    moved: list[tuple[int, str, list[str], float]] = []
    for j, atom in enumerate(atoms):
        if atom.aniso is None or atom.label not in printed:
            continue
        u = np.array(atom.aniso.values(), dtype=np.float64)
        try:
            basis = adp_basis(stabilizer_rotations(
                sg, (atom.x.value, atom.y.value, atom.z.value)))
        except ValueError:
            continue                      # the table names an unbuildable orbit
        if adp_projection(basis, u)[2]:
            continue
        scale = 8.0 * math.pi ** 2 if letter == "B" else 1.0
        target = _adp_within_print(basis, u * scale, printed[atom.label])
        target = None if target is None else target / scale
        # the table's own test, so a point the solver left off the subspace
        # by its tolerance is left for the table to refuse, never reported moved
        if target is None or not adp_projection(basis, target)[2]:
            continue
        names = [n for n, a, t in zip(U_NAMES, u, target, strict=True) if a != t]
        atoms[j] = atom.model_copy(update={"aniso": atom.aniso.model_copy(update={
            n: getattr(atom.aniso, n).model_copy(update={"value": float(t)})
            for n, t in zip(U_NAMES, target, strict=True)})})
        moved.append((j, atom.label, names, float(np.max(np.abs(target - u)))))
    return moved


def _adp_projected_diagnostic(path: str, atoms: list[Atom],
                              moved: list[tuple[int, str, list[str], float]],
                              letter: str = "U") -> Diagnostic:
    named = ", ".join(f"{label} ({', '.join(n.upper().replace('U', letter) for n in names)})"
                      for _, label, names, _ in moved[:4])
    if len(moved) > 4:
        named += f", and {len(moved) - 4} more"
    largest = max(shift for *_, shift in moved)
    return Diagnostic(
        level="info", code="CIF_ADP_SYMMETRY_PROJECTED",
        where=[f"{_atom_paths.base(0, atoms, j)}.{n}" for j, _, names, _ in moved for n in names],
        value=largest,
        message=(f"{path}: {len(moved)} site(s) print {letter}^ij that miss the form "
                 f"their site symmetry allows by no more than the file's own "
                 f"rounding, and were read on it: {named}. The largest "
                 f"component moved {largest:.2g} A^2{' in U' if letter == 'B' else ''}, "
                 f"inside half a unit of its last printed digit."))


def _read_rounded_sites_on_position(sg, atoms: list[Atom], stated: dict[str, dict]) -> None:
    """Store a site on its special position where the file printed its rounding.

    A site whose snap moves no coordinate by more than
    :data:`CIF_PRINTED_ROUNDING` of the digit it is printed to is a site the
    file *placed* there: ``0.3333333333`` is 1/3 to the ten decimals the file
    gives, and the 3.3e-11 between them is not a number of the file's.  So the
    value stored is the position itself, and neither this reader nor the fit's
    own check (``refine._symmetry_silence_diagnostics``) reports a snap the
    file did not make.  A site moved by more is left as printed, for
    ``SITE_SNAPPED_TO_SPECIAL_POSITION`` to report, since there the deviation
    is the file's number and may be real.  A site whose orbit cannot be built
    is left alone, so the snap report raises its refusal naming the file.
    """
    for atom in atoms:
        printed = stated.get(atom.label, {}).get("printed")
        if printed is None:
            continue
        xyz = np.array([atom.x.value, atom.y.value, atom.z.value])
        try:
            orbit = site_orbit(sg, xyz)
        except ValueError:
            continue
        if not orbit.shift or not _within_printed_rounding(orbit.position, printed):
            continue
        delta = orbit.position - xyz
        delta -= np.rint(delta)
        for axis, value in zip(("x", "y", "z"), xyz + delta, strict=True):
            setattr(atom, axis, getattr(atom, axis).model_copy(
                update={"value": float(value)}))


#: Where a CIF names the program that wrote its atom list.
_REFINED_BY_TAGS = ("_audit_creation_method", "_computing_structure_refinement",
                    "_refine_ls_extinction_method")


def _names_shelxl(block) -> bool:
    return any("shelxl" in v.lower() for tag in _REFINED_BY_TAGS
               for v in block.find_values(tag))


def _states_site_symmetry_orders(sg, atoms: list[Atom], stated: dict[str, dict],
                                 *, shelxl: bool = False) -> bool:
    """Whether the multiplicity column holds the order of the site symmetry.

    SHELXL-97 wrote that number under the multiplicity's tag, 1 for a general
    position, and the core dictionary (3.3.0, ``_atom_site.site_symmetry_order``)
    relates the two: order × multiplicity = the general position's multiplicity.
    True where every site that states a number satisfies that, on its coordinates
    or on a position within the stated-multiplicity snap's reach of them, and one
    of two things says the numbers are orders: a site on the general position
    states 1, which no multiplicity of a general position is, or the file names
    SHELXL as its writer (``shelxl``).  With neither, a file of special sites only
    could mean either: P 4/n read at its other origin swaps its 2- and 4-fold
    sites, and 2 × 4 is the general 8.  Only the deprecated name is asked: a number
    under the current one, or off a Wyckoff symbol, is a multiplicity.  A site on
    2b of P 63 m c, printed 0.333, 0.667, computes as 6, and 2 × 6 is the general
    12, so its true 2 would pass for an order.
    """
    general = len(sg.operations())
    if general == 1:
        return False
    states_one = False
    for atom in atoms:
        row = stated.get(atom.label, {})
        want = row.get("multiplicity")
        if want is None:
            continue
        xyz = np.array([atom.x.value, atom.y.value, atom.z.value])
        try:
            have = site_orbit(sg, xyz).multiplicity
        except ValueError:
            continue
        if not row.get("may_be_order"):
            return False
        if want * have != general:
            try:
                have = site_orbit(
                    sg, xyz, tol=CIF_STATED_MULTIPLICITY_SNAP_TOL).multiplicity
            except ValueError:
                return False
            if want * have != general:
                return False
        states_one |= want == 1
    return states_one or shelxl


def _snap_to_stated_multiplicity(sg, atoms: list[Atom], stated: dict[str, dict],
                                 *, path: str, shelxl: bool = False,
                                 ) -> list[Diagnostic]:
    """Put a site on the special position its own row says it occupies.

    Where the file states a multiplicity smaller than the one the stored
    coordinates give, and moving the site by at most
    :data:`CIF_STATED_MULTIPLICITY_SNAP_TOL` makes the orbit exactly the stated
    size, the coordinates are **moved** there: left alone, the forward model
    would put a multiple of the stated atoms in the cell (twice the oxygen of
    hematite, absorbed by a displacement parameter nobody questions).  The
    move is a statement of the file's own, recorded as
    ``SITE_SNAPPED_TO_SPECIAL_POSITION``.  Where the file's multiplicity is not
    reachable, or is larger than the computed one, nothing moves and
    ``CIF_SITE_MULTIPLICITY_DISAGREES`` names the site: the coordinates and the
    stated multiplicity are telling different things.

    A column that holds the order of the site symmetry
    (:func:`_states_site_symmetry_orders`) states a multiplicity through it, the
    general position's over the order, and is read as that.
    """
    import numpy as np

    general = (len(sg.operations())
               if _states_site_symmetry_orders(sg, atoms, stated, shelxl=shelxl) else None)
    moved: list[tuple[str, float, int, str]] = []
    disagree: list[tuple[str, int, int, str]] = []
    for j, atom in enumerate(atoms):
        want = stated.get(atom.label, {}).get("multiplicity")
        if want is None:
            continue
        if general is not None and want:
            want = general // want
        xyz = np.array([atom.x.value, atom.y.value, atom.z.value])
        try:
            have = site_orbit(sg, xyz).multiplicity
        except ValueError:
            continue
        if have == want:
            continue
        where = atom.label
        if want < have:
            try:
                near = site_orbit(sg, xyz, tol=CIF_STATED_MULTIPLICITY_SNAP_TOL)
            except ValueError:
                near = None
            if near is not None and near.multiplicity == want:
                delta = near.position - xyz
                delta -= np.rint(delta)
                new = xyz + delta
                for axis, value in zip(("x", "y", "z"), new, strict=True):
                    setattr(atom, axis, getattr(atom, axis).model_copy(
                        update={"value": float(value)}))
                # moved either way; reported only where the move is more than
                # the file's rounding of what it printed (CIF_PRINTED_ROUNDING)
                if not _within_printed_rounding(
                        near.position, stated[atom.label].get("printed")):
                    moved.append((atom.label, float(np.max(np.abs(delta))), want,
                                  where))
                continue
        disagree.append((atom.label, want, have, where))
    out: list[Diagnostic] = []
    # the number a reader will find in the file is the order, not the multiplicity
    as_order = "" if general is None else (
        f"(as the order of the site symmetry, {general} over the multiplicity) ")
    if moved:
        named = ", ".join(f"{lbl} ({shift:.1e} → multiplicity {m})"
                          for lbl, shift, m, _ in moved[:4])
        if len(moved) > 4:
            named += f", and {len(moved) - 4} more"
        out.append(Diagnostic(
            level="warning", code="SITE_SNAPPED_TO_SPECIAL_POSITION",
            where=[w for *_, w in moved],
            message=(f"{len(moved)} site(s) in {path} state a multiplicity "
                     f"{as_order}their coordinates did not reach and were moved onto "
                     f"the special position that does: {named}. The largest "
                     f"shift is {max(s for _, s, _, _ in moved):.2e} in "
                     f"fractional coordinates."),
            suggestion="Check these multiplicities against the source file."))
    if disagree:
        named = ", ".join(f"{lbl} (file {want}, computed {have})"
                          for lbl, want, have, _ in disagree[:4])
        if len(disagree) > 4:
            named += f", and {len(disagree) - 4} more"
        out.append(Diagnostic(
            level="warning", code="CIF_SITE_MULTIPLICITY_DISAGREES",
            where=[w for *_, w in disagree],
            message=(f"{len(disagree)} site(s) in {path} state a multiplicity "
                     f"that differs from the one their coordinates give under "
                     f"the stated space group, and moving them by at most "
                     f"{CIF_STATED_MULTIPLICITY_SNAP_TOL:g} does not reach it: "
                     f"{named}."),
            suggestion="Check the space group setting and these sites against "
                       "the source file."))
    return out


def _disorder_columns(block) -> dict[str, tuple[str | None, str | None]]:
    """Each site label's ``(_atom_site_disorder_assembly, _atom_site_disorder_group)``.

    Read from the block itself, since gemmi's small-structure site keeps the
    group as an integer and the assembly not at all, and the dictionary types
    both as a ``Word``.  A null (``.`` or ``?``) is ``None``, an ordered site.
    """
    table = block.find("_atom_site_", ["label", "?disorder_assembly", "?disorder_group"])
    out: dict[str, tuple[str | None, str | None]] = {}
    for row in table:
        values = tuple(None if not row.has(k) or gemmi.cif.is_null(row[k])
                       else gemmi.cif.as_string(row[k]) for k in (1, 2))
        out.setdefault(gemmi.cif.as_string(row[0]), values)
    return out


def write_structure_block(block, phase: Phase, *,
                          moment_magnitude_esds: dict[str, float] | None = None,
                          ) -> None:
    """Write one phase's structure block into a gemmi CIF ``block``.

    A thin caller of :func:`rietx.io.cif.blocks.write_structure_block`, the one
    writer of the structure block (WP-1319 C-c), whose module docstring says
    what it writes: the resolved setting with the operation loop, U rather than
    B, the cell contents and the ``_audit`` items.
    """
    from ..io.cif.blocks import write_structure_block as write

    write(block, phase, moment_magnitude_esds=moment_magnitude_esds)


def structure_to_cif(structure: Structure, path: str | os.PathLike[str]) -> None:
    """Write phases to a structure CIF, one data block per phase.

    The blocks are :func:`rietx.io.cif.blocks.write_structure_block`'s, named
    uniquely (:func:`rietx.io.cif.blocks.block_name`), behind the CIF 1.1
    magic line.
    """
    from ..io.cif.blocks import structure_document, write_document

    write_document(structure_document(structure), path)
