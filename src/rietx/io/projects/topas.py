"""Read a TOPAS ``.inp`` refinement input into a rietx model.

Format: Bruker TOPAS (Academic/v4-v7) input files. TOPAS itself is closed
source; this reader is written from the *file syntax* only, as
``ATTRIBUTION.md``'s fence requires — no TOPAS code or macro library is used,
and the emission-profile macros (``CuKa5`` and friends) are deliberately **not**
expanded here: only the anode is reported, and the caller supplies the
wavelengths from :data:`rietx.schemas.instrument._RADIATIONS`.

Why this belongs in the package: a ``.inp`` carries the whole solved model —
phases, sites, cell, instrument geometry, and the converged ``r_wp`` — so it is
the cheapest possible source of a *validated* refinement to test against. The
alternative is hunting CIFs that may not match what was actually fitted.

**The format, as this reader understands it.** Five rounds of this reader were
written from archive files, which finds the bugs one lab's dialect happens to
contain and does not terminate. The archive is the maintainer's own unpublished
research data, so its files are cited as **archive file 1** onwards and the map
from number to file is not public; the maintainer holds it in the private
repository ``yue-here/rietx-corpus-map``. The model below is derived from TOPAS
Academic's own *Technical Reference* instead, and the archive is used to
corroborate and to prioritise. Where the two disagreed, the reference won and the code moved.

1. **A lexer, then a pre-processor, then a grammar — in that order** (§1.2, §19).
   A line comment is ``'`` to end of line; a block comment is ``/* … */`` **and
   nests**. The pre-processor then decides what text there even is: ``macro``
   definitions, ``#include``/``#ingest``/``#external_INP``,
   ``#define``/``#undef``, the ``#if``/``#ifdef``/``#ifndef``/``#elseif``/
   ``#else``/``#endif`` family, ``#delete_macros``, ``#list``, and the ``#m_*``
   directives invoked on macro expansion. This reader evaluates ``macro``
   excision, the ``#ifdef``/``#ifndef`` family and ``#prm``/``#if``/``#elseif``
   over hash parameters (§19.1.2, WP-1433); the rest is refused by name,
   because a directive it does not evaluate means the text in hand is not the
   text TOPAS parsed. See :func:`refuse_unevaluable_directives`.
2. **Everything is a token; nothing is a line.** The format is
   whitespace-insensitive, so a keyword, a value or a directive is wherever it is
   written. Every line anchor this reader ever had was typography mistaken for
   syntax, and each cost real files — the cell scan (a whole cell on one line),
   the site split (two sites on one line), and the conditional resolver
   (``#else #ifdef X``, 283 files). :func:`_masked` is the one mechanism that
   makes a token scan safe.
3. **The scope is four levels**, and §5.1's tree is the authority for it::

       Ttop → xdd → {str | dummy_str | hkl_Is | xo_Is | d_Is} → site → occ

   with ``xdd``, the phase kinds, ``site`` and ``occ`` all arrays. So a phase is
   a fact about one **pattern**, a ``beq`` is a fact about one ``occ``, and
   ``r_wp`` exists at both the top and the dataset level. A block runs to "the
   next keyword of the same type" (§5.1), which is what :data:`_BLOCK` slices —
   and ``for``/``load``/``move_to`` suspend that. ``for xdds``/``for strs`` are
   expanded into the blocks they reach (:func:`expand_for_loops`); the rest
   refuse (:func:`refuse_moved_attachment`).
4. **One value grammar, and a name is a flag** (§1.2, §2.1-2.3). ``#`` is a
   number, ``$`` a string, ``N`` a name, ``E`` "an equation (i.e. ``= a+b;``) or
   constant (i.e. ``1.245``) or a parameter name with a value (i.e. ``lp
   5.4013``) that can be refined", ``!E`` the same but not refinable. Crucially:
   "*a parameter is flagged for refinement by giving it a name*" — so ``beq b1
   0.5`` is **refined**, ``!b1`` holds it, ``@`` refines it anonymously, and a
   bare number is a constant. :func:`_read_tail` is the one place that knows all
   of this and :func:`_flag` the one place that decides the refine state.
5. **What the reference does not settle.** It gives the notation and the tree; it
   does not give a lexical grammar for a *value* as it is actually written. The
   write-back backtick, the
   ``_esd``/``_LIMIT_*`` suffixes, the ``A1``/``A2``/``A3`` coordinate macros and
   the ``ADPs { … }`` six-slot ordering are archive-derived and recorded as such
   in ``tests/data/README.md``. The authority that would settle them is a TOPAS
   ``.OUT`` writer specification, which is not published. The number in
   ``= expr;: value`` it does settle (version 9, § 2.9): TOPAS writes the
   equation's value there and reads the equation (:func:`_read_tail`).

Four properties of these files cause silent, not loud, failures, and each is
handled explicitly below. All four were found by refining real archives, not by
reading the syntax:

1. **Dead text outnumbers live text.** ``/* … */`` blocks and ``'`` line
   comments routinely disable several instrument blocks per file. Reading a
   wavelength without stripping them picks up whichever block was commented out.
   A ``'`` inside a ``"…"`` string is *not* a comment, though: cutting there
   turned ``xdd "C:\\data\\o'brien.xy"`` into ``C:\\data\\o`` and a phase called
   ``d'Alembert`` into ``d``, a silently mislabelled phase.
2. **``#ifdef`` gates real content.** A phase inside a disabled branch is not in
   the model. Nesting is shallow but real.
3. **A coordinate is not always a literal.** Special positions are conventionally
   written as equations (``x = 1/3;``), and refinable values carry a *name*
   before the number (``y ph1_o_y 0.24625```). A parser that demands a bare
   number silently drops the first and mis-reads the second — dropping two heavy
   atoms out of seven cost a 98 wt% phase-fraction error with a *better* Rwp,
   which is why :func:`read_topas_inp` counts sites and raises.
4. **The refine flags are the payload, not the numbers** (WP-1118). A control
   file says which parameters were free and which were held, and that is the
   part a person cannot reconstruct from a CIF plus a pattern — it is also what
   decides whether a cross-code comparison means anything. ``!`` is held, ``@``
   is refined, and a trailing backtick means TOPAS wrote the value back after
   refining it; the *absence* of that backtick is the inference WP-1110's agent
   round named as the hardest single thing about transcribing an ``.inp`` by
   hand. :func:`refined` is that reading, and it is a tri-state: a file that
   says nothing is not a file that said "held".
5. **Symbols use TOPAS spellings.** Space-group origin choices are letter
   suffixes (``Pn-3mZ``), and ionic charge is written sign-first (``Cu+1``).
   Both are translated; the origin one matters because dropping the suffix
   silently selects the *other* origin.

**A silent default or a clamp is the same bug as a wrong parse.** Four places
answered where they should have refused, and each returned a number no file
states: a *stated* cell key that could not be read fell back on ``c["a"]`` or
90° (so a monoclinic phase arrived orthorhombic — see
:func:`read_topas_inp`'s cell loop); a ``str`` chunk that ran into the next
block took the neighbour's cell, scale and weight_percent (:data:`_BLOCK`); a
schema refusal raised above the boundary that converts it; and a negative
``beq`` was moved to zero (:func:`to_structure`). ``STR(...)`` was the same
class one level up — answered with "this file has no phases" — and is now
read from what §19.3.12 says it does (:func:`expand_str_macros`); the calls
that reference does not describe are refused by name.

**A cell edge coupled to another is read through the scope, not guessed.** The
spelling the archive uses for a tetragonal or cubic phase written without a cell
macro is ``b = Get(a);`` — 4 files, the PbPdO2/PdO fits — and it is the one
place a cell edge may name another edge: §2.5 documents ``Get(xx)`` as the value
of ``xx``, found locally and then outward, and says why the built-in exists,
which is that a bare name in an equation reaches a *parameter* (§2.3-2.4) and a
cell keyword is not one. So the coupling is resolved against the keys already
read for the same phase (:func:`_resolve`'s ``getters``), and a name in no scope
at all still refuses. What that buys is measured: those 4 files went from
refusing outright to reading every phase, cBN at a = b = c = 3.615 Å and PdO at
a = b = 3.042, c = 5.337. The coupled edge carries **no** refine flag of its own
— it states an equation, so it is a dependent parameter, and only the edge it
names is refined.

What resolution copies is the **value**; the tie does not travel with it, and
that is a repair, so it is reported. Whether it costs anything turns on the
space group, which is why ``TOPAS_CELL_COUPLING_DROPPED`` asks it: where the
phase's symmetry ties the pair anyway the built model states what the file
stated and the code stays silent — all 11 couplings across those 4 files are
tetragonal or cubic and raise none. Where it does not, one edge refines and the
other is held at the value it was handed, which is a third thing neither the
file nor rietx meant, and the reader may make that trade only because it can
say here that it made it (:func:`_symmetry_reproduces`).

Reading a *reference* is not reading a statement, which is why the cell scan has
two views of the mask: ``b = Get(a);`` states ``b`` and merely mentions ``a``, so
the text that **locates** a key hides the referenced name while the text that
**resolves** its value keeps it. Conflating them reports a phase as stating an
edge nobody wrote — and on ``ga = Get(al);`` it refuses a whole file over a
missing ``al``.

**One grammar, read once, and it carries the flag with the value.** Every scalar
in a ``.inp`` — a coordinate, a cell edge, a scale, an occupancy, a lattice
macro's argument — is the same four spellings of one production, so
:func:`_read_tail` is the only place that knows them and every caller goes
through it. Five ad-hoc spellings of it disagreed on real files before WP-1118;
a *sixth*, the cell loop's own regex, then disagreed with the unified one about
the ``= expr;: value`` tail and cost **320 phases in 15 archive files**. The
flag travels with the value for the same reason: a second regex re-reading the
line for the flag alone lost it wherever the two grammars disagreed, and a lost
tri-state reads as "held", which is a confident wrong protocol.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import TYPE_CHECKING, Literal

import numpy as np

from ... import _atom_paths
from ..._atom_paths import SEGMENT
from ...crystallography.symmetry import (
    OperatorGroup,
    get_spacegroup,
    refuse_distortion_modes,
    refuse_operation_list,
    refuse_parent_cell,
    setting_diagnostics,
    site_orbit,
)
from ...crystallography.twins import labels_renamed, merge_site_twins, renamed_labels
from ...schemas.common import Diagnostic, Parameter
from ...schemas.structure import BISO_SEED
from ..formats.base import decode
from . import coverage as _coverage
from ._held_widths import (
    dip_outside,
    hold_at,
    judge_spans,
    negative_spans,
    one_width_for_every_phase,
)
from .import_loss import polarization_left_out, polarization_unread

if TYPE_CHECKING:  # pragma: no cover - typing only
    from ...schemas import Structure

#: What a phase scope keyword this reader does not build into the model costs a
#: caller, decided per construct in :mod:`.coverage` rather than at each call
#: site. Compiled here because the *scan* is this module's — it owns the mask
#: that makes a token scan safe — while what a stance means is the registry's.
#: Longest first, so ``\b`` never truncates ``occ_merge_radius`` to
#: ``occ_merge`` or ``min_r`` to ``min``.
_COVERED = re.compile(
    r"\b(?:" + "|".join(sorted((re.escape(k) for k in _coverage.SCANNED),
                               key=len, reverse=True)) + r")\b")

#: The library macros :mod:`.coverage` gives a stance, matched as an
#: **invocation** — the name, then ``(`` — on the text with only its quoted
#: strings blanked (:func:`_unquoted`). Not on THE mask: that blanks every
#: ``name(...)`` call, name included, which is why a registry of keywords alone
#: never met a ``TCHZ_Peak_Type(...)`` and the import said nothing (#649). The
#: ``(`` is what keeps a parameter that happens to share a short form (a
#: ``prm SD``, an equation reading ``CS``) from reading as the macro; every
#: macro listed takes arguments. Longest first, as above.
_MACRO_CALL = re.compile(
    r"\b(" + "|".join(sorted((re.escape(m) for m in _coverage.MACROS),
                              key=len, reverse=True)) + r")\s*\(")


#: A call, ``name(``, anywhere in the text. Not preceded by ``.`` or a word
#: character, so the tail of a longer name is not a call.
_ANY_CALL = re.compile(r"(?<![\w.])([A-Za-z_]\w*)\s*\(")

#: The emission macros this reader reads into ``emission_macro`` and ``anode``:
#: an element, ``Ka`` and an optional digit (``CuKa5``). §22.1.3's others
#: (``CuKa4_Holzer``, ``CuKb4_Holzer``) carry a registry row instead.
_EMISSION_MACRO = re.compile(r"(?:Cu|Co|Cr|Fe|Mo|Ag)Ka\d?")

#: The macros this reader reads by name elsewhere, so a call to one is never
#: unread: ``Radius`` and ``LP_Factor`` (instrument fields), ``STR`` (a phase),
#: the ``A1``-``A3`` coordinate macros (:data:`_AXIS_MACROS`), and the
#: time-of-flight macros :data:`_TOF_CONSTRUCT` names, whose dataset
#: ``to_structure`` refuses by name (#193). ``Multiplicities_Sum`` stands in the
#: March-Dollase equation :mod:`.topas_texture` reads, and one it does not read
#: is named through its ``scale_pks``. The cell, emission and data-file
#: macros are added at the scan from their own tables (:func:`_unread_calls`).
_READ_MACROS = frozenset({
    "Radius", "LP_Factor", "Multiplicities_Sum", "STR", "A1", "A2", "A3", "TOF_LAM",
    "TOF_x_axis_calibration", "TOF_Exponential", "TOF_PV", "TOF_CS_L",
    "TOF_CS_G"})

#: The standard macros called with no argument (``coverage.STANDARD_MACROS``
#: lists the rest), so a bare name that is one states no value.
_BARE_MACROS = frozenset({"No_Th_Dependence", "Lorentz_Factor", "ADPs_Keep_PD",
                          "Temperature_Regime", "Exclude"})

#: ``Out…`` and ``Create_…`` macros write files and states about the run, not
#: the model (the registry's IGNORED stance, by name), so their calls are not
#: unread in the sense that matters.
_RUN_LEVEL_CALL = re.compile(r"(?:Out|Create)_\w*")


def _unread_calls(unquoted: str, stripped: str) -> tuple[str, ...]:
    """The names ``unquoted`` calls that nothing here defines or reads (#651).

    A name is accounted for by the Technical Reference's equation functions
    and standard macros (:data:`.coverage.EQUATION_FUNCTIONS`, a registry row,
    :data:`.coverage.MODEL_FREE_MACROS`), by a read here, or by the file's own
    ``macro`` definition. What is left is a call TOPAS would stop on unless an
    include the reader does not have defines it, and the structure built from
    it is missing whatever the call states either way.
    """
    known = (_coverage.EQUATION_FUNCTIONS | _coverage.MACROS
             | _coverage.MODEL_FREE_MACROS | _READ_MACROS | set(_CELL_MACROS)
             | set(_DATA_FILE_MACROS)
             | set(re.findall(r"\bmacro\s+(\w+)", stripped)))
    return tuple(sorted({
        m.group(1) for m in _ANY_CALL.finditer(unquoted)
        if m.group(1) not in known
        and m.group(1).rstrip("_") not in known
        and not _EMISSION_MACRO.fullmatch(m.group(1))
        and not _RUN_LEVEL_CALL.fullmatch(m.group(1))}))


def _unquoted(text: str) -> str:
    """``text`` with its ``"…"`` strings blanked, offset-for-offset, so a macro
    name inside a path or a phase name is not an invocation."""
    return re.sub(r'"[^"\n]*"', lambda m: _blank(m.group()), text)

#: TOPAS origin/axis suffixes → the Hermann-Mauguin extension gemmi wants.
#: ``Z`` is *Zentrum*, the centrosymmetric origin (choice 2); ``S`` is the
#: site-symmetry origin (choice 1). Dropping the letter is not harmless: for
#: #224 a bare ``Pn-3m`` resolves to choice **1**, so a Cu2O described on
#: choice 2 (Cu at 0,0,0; O at ¼,¼,¼) would be given the wrong origin's
#: symmetry with nothing raised.
_SG_SUFFIX: dict[str, str] = {"Z": ":2", "S": ":1", "R": ":R", "H": ":H"}

#: A number has digits on at least one side of its point: ``1.e-3``, ``5.`` and
#: ``.5`` are numbers. A pattern that wants a digit after the point stops at the
#: 1 of ``1.e-3``. The value is then wrong, and the write-back backtick after it
#: is lost with its refine flag. An ``e`` with no digits after it is no exponent,
#: so ``1.exclude`` is 1 and then a keyword.
_NUM = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"

#: One background coefficient as a file writes it: an optional ``@``, the
#: number, the write-back backtick, and the ``_esd``/``_LIMIT_*`` annotation a
#: refinement with errors attaches to it (``40`_0.2``,
#: ``1e-6`_2e-7_LIMIT_MIN_1e-6``). The annotation is *inside* the slot because
#: it is a number too: counting every number in the list would double the
#: answer, and leaving it out of the repeated group ended the list at its first
#: coefficient, so every written-back file reported one term (#652). The
#: annotation is the one `_ADP_ANNOTATION` skips between ADP slots.
#: The refine marker is ``@`` (refined) or ``!`` (held), and it **stays** for the
#: numbers after it until the other one appears, so ``bkg ! c0 c1`` holds the
#: whole list (#652). The space after the marker is matched only where there is
#: one: two ``\s*`` side by side tried every split of the blank lines that
#: comments after the list leave, quadratic in their number (WP-2006).
_BKG_SLOT = rf"\s*(?:(?P<flag>[@!])\s*)?{_NUM}`?(?:_[^\s;{{}}]*)?"

#: A TOPAS parameter name. Leading character is deliberately **not** ``\w``:
#: ``\w`` matches a digit, so ``(?:\w+\s+)?`` in front of a value silently eats
#: the integer part of a *nameless* one — ``weight_percent 97.9`` came back
#: 0.9, and ``Cubic_(4.15689)`` came back 0.15689, a wrong number with nothing
#: raised, which is the whole failure class this reader exists to avoid.
_NAME = r"[A-Za-z_]\w*"

#: Refinement flags, in every spelling the archive actually contains: ``@``
#: (refine), ``!`` (fix), and either followed by a comma — ``@, 0.0013`` is
#: how TOPAS writes a refined value it did not name, and appears on 100+ files
#: here. Flags may sit before the name, after it, or both.
_FLAG = r"(?:[@!]\s*,?\s*)"


class TopasInpError(ValueError):
    """Raised naming the file and the offending line, never a bare regex miss."""


@dataclass
class TopasSite:
    label: str
    species: str
    x: float
    y: float
    z: float
    occupancy: float = 1.0
    #: TOPAS's B, exactly as the file states it — ``None`` where the site line
    #: gives no ``beq`` (WP-1118). :class:`TopasModel` is "what a ``.inp``
    #: states", and a seeded 0.5 a caller cannot tell from a stated 0.5 is the
    #: silent-default class this reader exists to avoid; the 0.5 seed a builder
    #: needs is applied in :func:`to_structure`, not stored here. ``occ``'s 1.0
    #: default stays — it is the *format's* own default, measured on three
    #: files, not a value this reader invents.
    beq: float | None = None
    #: The anisotropic displacement tensor exactly as the file states it, keyed
    #: ``"u11"``…``"u23"`` (WP-1118). TOPAS's ``u_ij`` are U^ij in Å² — the CIF
    #: ``_atom_site_aniso_U_ij`` convention rietx's :class:`~rietx.AnisoU` holds,
    #: so no 8π² conversion. ``None`` where the site states no tensor. Like
    #: ``beq``, this is *what the file states*: the isotropic 0.5 seed a
    #: tensor-free site needs and the :class:`~rietx.AnisoU` a tensor-bearing one
    #: needs are both :func:`to_structure`'s, behind its ``aniso=`` opt-in.
    adps: dict | None = None
    #: The site's magnetic moment exactly as the file states it, keyed
    #: ``"mlx"``/``"mly"``/``"mlz"`` and ``"mg"`` for the Landé factor
    #: (WP-1328). ``None`` where the site states no moment; a *key* is absent
    #: where that component is not stated, which is not the same as zero — the
    #: same tri-state ``beq`` and ``adps`` keep, and for the same reason.
    #:
    #: **The basis is fractional**: m = mlx·**a** + mly·**b** + mlz·**c**, the
    #: edges in Å, so the crystal-axis μ_B that
    #: :class:`~rietx.schemas.structure.Moment` stores (magCIF's
    #: ``_atom_site_moment.crystalaxis_*``, unit vectors along a, b, c) is
    #: ``(mlx·|a|, mly·|b|, mlz·|c|)`` — a per-axis scale on every cell, never a
    #: rotation. Stored here as the file writes it; :func:`to_structure`
    #: converts. The evidence is the TOPAS 6 Technical Reference § 9 "Magnetic
    #: Structure Refinement", p. 65: Fmagc = L·Fmag with m = {mlx, mly, mlz}
    #: and L "the Cartesian lattice parameters in 3x3 matrix form", which is
    #: m_Cartesian = L·m. The Durham LaMnO₃ magnetic tutorial prints
    #: ``mlx mly mlz`` beside the values TOPAS reports for its
    #: ``MM_CrystalAxis_Display`` line, and those values are mlx·a, mly·b,
    #: mlz·c to the printed digits (TOPAS output; the macro's body is not
    #: evidence here). It is
    #: also **measured** (2026-09-25, TOPAS-64 v6): one Mn²⁺ site in BNS 1.1 on
    #: a 5.2 / 6.9 / 8.4 Å, β = 115° cell with ``mlx 0.4 mly -0.3 mlz 0.3``.
    #: TOPAS's magnetic intensity ratios over 54 strong equal-d pairs
    #: (h k l)/(h −k l), which cancel form factor, Lorentz factor and scale,
    #: match this reading to four digits on every pair, and its absolute
    #: magnetic intensity gives |m| = 3.2452 μ_B, this reading's value. The
    #: crystal-axis and Cartesian readings miss the median pair by factors of
    #: 1.58 and 1.80. A moment along b alone, where all three readings
    #: coincide, matches under all three, which is the control that the
    #: comparison can separate them. The same holds on the orthogonal cell.
    #: TOPAS's table for the three-axis moment is vendored
    #: (``tests/data/topas_moment_basis_A_mono3_mag_hkl.txt``) and the pair
    #: check re-runs against it in ``tests/test_magcif.py``.
    #: Until WP-1328's review this reader took the crystal-axis reading
    #: (``mlx`` as μ_B along a unit vector), which made an imported moment too
    #: small by roughly the edge length and, wherever the edges differ and the
    #: moment has two or more components, point elsewhere.
    moment: dict | None = None
    #: Which of this site's parameters the file records as having been free.
    #: Keyed by field name (``"x"``, ``"beq"``, ``"u11"``…, …); a key is absent
    #: where the file said nothing, which is not the same as "held" — see
    #: :func:`refined`.
    vary: dict = field(default_factory=dict)
    #: The site keyword ``mag_only``: this site's nuclear scattering is off.
    mag_only: bool = False
    #: How each value was stated, keyed as :attr:`vary` (plus ``"occ"`` and the
    #: moment keys): the parameter *name* the file gave it and the *equation* it
    #: was computed from, where it had either. A name shared by two values, or
    #: an equation over names, is a constraint the numbers alone do not carry;
    #: :mod:`.topas_ties` reads them back as rietx ties (#721 item 4).
    stated: dict = field(default_factory=dict)


@dataclass
class TopasPhase:
    name: str
    #: The nuclear ``space_group`` as written (origin suffix normalised), or
    #: ``""`` where the ``str`` states only ``mag_space_group`` — TOPAS's own
    #: magnetic examples do — and :func:`to_structure` derives the nuclear
    #: group from the magnetic one (``TOPAS_MAGNETIC_GROUP_READ``).
    space_group: str
    cell: dict = field(default_factory=dict)
    cell_limits: dict = field(default_factory=dict)
    sites: list = field(default_factory=list)
    scale: float | None = None
    weight_percent: float | None = None
    #: The phase-level half of the same protocol, keyed as the cell dict is
    #: (``"a"``, ``"be"``, …) plus ``"scale"``.
    vary: dict = field(default_factory=dict)
    #: Which dataset this phase belongs to — the index of the ``xdd``-family
    #: block it sits inside, or ``None`` where the file opens no explicit one.
    #: The grammar makes ``str`` a **child** of ``xdd`` and ``xdd`` an array, so
    #: a phase is a fact about one pattern and not about the file.
    dataset: int | None = None
    #: ``mag_space_group`` exactly as written (WP-1328): a BNS number
    #: (``62.448``, ``1.1`` — how the Durham LaMnO₃ tutorial and ISODISTORT's
    #: TOPAS export write it), an OG number (three integers), or a Shubnikov
    #: **symbol**. :func:`to_structure` takes a number as the phase's magnetic
    #: group (:func:`_magnetic_group_number`); a symbol is metadata only,
    #: because no dependency here parses one, and the group then has to come
    #: from ``to_structure(magnetic_symmetry=...)``.
    mag_space_group: str | None = None
    #: How the scale, ``weight_percent``, each cell key and the March parameter
    #: (``"preferred_orientation.r"``) were stated (name and equation), as
    #: :attr:`TopasSite.stated`.
    stated: dict = field(default_factory=dict)
    #: The March-Dollase correction as ``((h, k, l), r)``, from its equation
    #: (:mod:`.topas_texture`). ``None`` where the ``str`` states none
    #: this reader reads; one it does not read is in ``TopasModel.coverage``.
    preferred_orientation: tuple[tuple[int, int, int], float] | None = None


@dataclass
class SkippedBlock:
    """A ``str`` block this reader saw but could not read as a phase: it stated
    no ``space_group``, or no ``phase_name`` beside a magnetic group, a moment or
    no cell (:func:`read_topas_inp` names the others). Recorded rather than passed
    over in silence (WP-1118), and recording *what it lacked and what it did
    carry*, so :func:`to_structure` can tell a block that plainly states a cell
    or a site — a phase in all but its name, whose loss unbalances the weight
    fractions — from an empty one."""

    lacked: str                       # "phase_name", "space_group", or both
    n_sites: int
    cell: dict = field(default_factory=dict)
    scale: float | None = None
    weight_percent: float | None = None
    #: What the block states of its cell and scale that this reader cannot read,
    #: each with what to type: a named block would be refused for it.
    _unread: list = field(default_factory=list, repr=False, compare=False)
    #: Whether a macro of the file's states a ``site`` here, which no count holds.
    _hidden_site: bool = field(default=False, repr=False, compare=False)

    @property
    def _states_a_phase(self) -> bool:
        """Whether dropping the block would leave a phase out."""
        return bool(self.cell or self.n_sites or self._hidden_site)

    def __str__(self) -> str:
        carried = []
        if self.cell:
            carried.append("a cell (" + ", ".join(sorted(self.cell)) + ")")
        if self.scale is not None:
            carried.append(f"scale {self.scale}")
        if self.weight_percent is not None:
            carried.append(f"weight_percent {self.weight_percent}")
        tail = f", carrying {', '.join(carried)}" if carried else ""
        return (f"a `str` block stating {self.n_sites} site line"
                f"{'' if self.n_sites == 1 else 's'} but no {self.lacked}{tail}")


def _skipped_remedy(blocks) -> str:
    """The one line each skipped block is missing, as the sentence a refusal ends on.

    A block is skipped for lacking a ``phase_name``, a ``space_group``, or both,
    and nothing else: a ``mag_space_group`` stands in for the ``space_group``
    (how TOPAS's magnetic examples write a phase), so a magnetic ``str`` with no
    ``phase_name`` is one ``phase_name`` line from reading. Saying *that* is the
    difference between a refusal a caller can act on and one that only reports
    — "no phase carries a cell" about a file carrying one sent a caller looking
    for a missing cell.
    """
    want = [f'a `{word} "…"` line' for word in _skipped_wants(blocks)]
    return ("a `str` block is read as a phase once it states a `phase_name` and "
            "a `space_group` (or a `mag_space_group`), so add "
            + " and ".join(want) + (" to it" if len(blocks) == 1 else " to each")
            + " from the phase's own source, or delete the block to leave that "
              "phase out")


def _skipped_unread(blocks) -> str:
    """The values in ``blocks`` a caller has to change as well, or ``""``."""
    items = [item for sb in blocks for item in sb._unread]
    text = "".join(f"\nIn a skipped block{f', line {u.line}' if u.line else ''}, this "
                   f"reader {u}" for u in items)
    if items and any(sb.n_sites for sb in blocks):
        text += "\nThe sites of a skipped block are read once it is named."
    return text


def _skipped_wants(blocks) -> list[str]:
    """The keywords a skipped block lacks, in the order a phase states them."""
    lacked = {w for sb in blocks for w in sb.lacked.split(" or ")}
    return [word for word in ("phase_name", "space_group") if word in lacked]


@dataclass
class TopasModel:
    """What a ``.inp`` states. Deliberately not a :class:`Structure` yet — the
    caller decides which phases to keep and how to seed what the file omits."""

    phases: list = field(default_factory=list)
    #: The file this was read from, so :func:`to_structure` can name it in a
    #: refusal — a reader raises naming the file, never its parser's exception,
    #: and pydantic's report names a field rather than a file.
    path: str | None = None
    anode: str | None = None          # "CuKa" from a CuKa5(...) macro
    emission_macro: str | None = None  # "CuKa5" verbatim, for provenance
    #: The profile's **reference** wavelength — the ``lo`` of the ``lo_ref``
    #: line, else of the line with the largest ``la`` (the reference's own rule
    #: for what ``Lam`` takes), and ``None`` where the file states no
    #: ``la``/``lo`` profile at all, where that line turns on an ``la`` or
    #: ``lo`` this reader cannot read, or where ``no_th_dependence`` makes
    #: ``lo`` an angle in degrees 2θ. Not the first line written.
    wavelength: float | None = None
    #: Every emission line the file states, in file order — the grammar makes
    #: ``la``/``lo`` an array, and a doublet is two of them.
    emission_lines: list = field(default_factory=list)
    goniometer_radius_mm: float | None = None
    #: ``"debye_scherrer"`` where the file states a capillary construct
    #: (:data:`_CAPILLARY`), and ``None`` where it states none or where every
    #: dataset is time of flight.  ``None`` says nothing about the experiment: a
    #: ``Radius(…)`` alone names no geometry.  So choose the
    #: :class:`~rietx.schemas.instrument.Instrument` preset from the radiation
    #: and the experiment you know.
    geometry: str | None = None
    #: The run's own converged ``r_wp``/``gof`` — the one stated at top level,
    #: above every block opener. ``None`` where the file states none there or
    #: states several, because ``Tr_wp`` hangs off ``Txdd`` as well and picking
    #: one dataset's number as the file's is the confident wrong singleton this
    #: reader exists to avoid. Every value stated is on ``r_wp_all``/``gof_all``.
    r_wp: float | None = None
    gof: float | None = None
    r_wp_all: list = field(default_factory=list)
    gof_all: list = field(default_factory=list)
    #: How many ``xdd``-family blocks the file opens. Zero is normal — a macro
    #: may supply the dataset — and anything above one means the phases below
    #: belong to different patterns.
    n_datasets: int = 0
    #: The pattern file each dataset opener names, in file order, as the file
    #: writes it (:func:`_data_file`): ``RAW(a)`` gives ``a``. An opener naming
    #: none (``xdd_sum``) adds nothing, so this is not indexed by dataset.
    data_files: list = field(default_factory=list)
    #: How many coefficients the ``bkg`` list states, refined or held.
    background_terms: int | None = None
    #: Whether any of them is refined (``@``). ``False`` is a held list
    #: (``bkg ! c0 c1``), ``None`` is a file stating no ``bkg`` list.
    background_refined: bool | None = None
    #: One :class:`SkippedBlock` per ``str`` block that states no
    #: ``space_group``, or no ``phase_name`` beside a magnetic group, a moment
    #: or no cell, saying what it lacked and what it did carry (its cell, scale
    #: and weight_percent). A block with a group and a cell and no
    #: ``phase_name`` is a phase, read as ``phase N``. Taking a name from the
    #: next block is the bleed :data:`_BLOCK` fixes. But *silence* about it is the other half of that bug, because the
    #: zero-phase refusal then reports "a Pawley or indexing-only .inp is legal
    #: and has none" about a file carrying a cell and two sites. So it is
    #: recorded, and :func:`to_structure` quotes it instead.
    skipped_blocks: list = field(default_factory=list)
    #: What the phases state that this import does **not** carry
    #: (:mod:`.coverage`). A ``.inp`` states more than a structure, and before
    #: this the difference was invisible: a construct nobody had written a
    #: branch for was dropped exactly as silently as one that does not matter.
    #: It is on the model rather than only on the ``diagnostics`` channel for
    #: the reason ``skipped_blocks`` is — a fact about the answer should not
    #: depend on the caller having asked for messages. ``coverage.partial`` is
    #: the yes/no; ``coverage.reported`` and ``.refused`` are the story.
    coverage: _coverage.Coverage = field(default_factory=_coverage.Coverage)
    #: The datasets that are **time of flight**, each with the constructs that
    #: say so — ``{1: ("TOF_XYE", "TOF_x_axis_calibration")}`` — keyed like
    #: :attr:`TopasPhase.dataset`, ``None`` where the file opens no dataset.
    #: rietx models constant-wavelength diffraction only (time of flight is
    #: issue #193), so such a dataset's phases are refused by
    #: :func:`to_structure`; on the model for the reason ``coverage`` is, and
    #: empty for a file with none.
    time_of_flight: dict = field(default_factory=dict)
    #: Each time-of-flight dataset read toward a rietx bank
    #: (:class:`~rietx.io.projects.topas_tof.TopasTOFBank`): its calibration
    #: and profile mapped onto ``TOFSource``/``ProfileTOF``, and by name
    #: every construct rietx cannot carry. Keyed like ``time_of_flight``;
    #: :func:`~rietx.io.projects.topas_tof.to_tof_refinement` builds from it.
    tof_banks: dict = field(default_factory=dict)
    #: Every parameter the file declares (``prm``, a named value), by name,
    #: each with its value and refine flag: what a name in an equation refers
    #: to. One declared by an equation (``prm u = f*k;``) is here with the value
    #: this reader evaluated where TOPAS wrote no ``: value`` tail, its equation
    #: as ``expr``, and in ``refs`` every declared parameter that equation
    #: reaches, transitively — the ones whose refine flags it depends on.
    symbols: dict = field(default_factory=dict)
    #: Whether the file states ``neutron_data``, and the first ``LP_Factor``
    #: angle it states (``None`` where none): the two facts TOPAS's scale
    #: convention depends on (``to_structure(scale="rietx")``). A file of
    #: several datasets may state one each, and a build reads its own dataset's.
    neutron: bool = False
    lp_factor: float | None = None
    #: Every ``TCHZ_Peak_Type(…)`` call the file makes, in file order, one
    #: :class:`TopasTCHZ` each, read but not judged: :func:`to_instrument` is
    #: what refuses a call it cannot map, so a structure import never fails on
    #: a profile it does not use.
    tchz: list = field(default_factory=list)
    #: Every **secondary** radius the file states, in mm and in file order: the
    #: ``Rs`` keyword's value, and a ``Radius(…)`` call's where it says which
    #: one that is (:func:`_secondary_radii`). The Technical Reference v6
    #: (2015) names ``Rs`` the "secondary radius … of the diffractometer"
    #: (§ 2.11, p. 15; the keyword ``[Rp #] [Rs #]``, p. 139, "in mm. The
    #: default is 217.5 mm") and divides a specimen displacement by it (the
    #: ``th2_offset`` entry, p. 144: ``th2_offset = -2 Rad (c) Cos(Th) / Rs;``),
    #: which is what rietx's ``goniometer_radius_mm`` does too. Measured in
    #: TOPAS 6 with ``Rp`` ≠ ``Rs`` (issue #1650, 2026-12-25): the peaks of a
    #: displaced specimen shift by the ``Rs`` of the file. That field
    #: above is set from this list where it holds one value however often
    #: stated and positive, and is ``None`` otherwise: where it holds two
    #: values, which :func:`to_instrument` then refuses rather than picks, or
    #: one that is not a radius.
    secondary_radii: list = field(default_factory=list)
    #: The dataset each of ``secondary_radii`` is stated in, in the same
    #: order: the index of the ``xdd``-family block it sits in, as
    #: :attr:`TopasPhase.dataset`, and ``None`` above every one, where it
    #: applies to them all. Two datasets may state two radii, and
    #: :func:`to_instrument`'s ``dataset=`` reads one dataset's.
    secondary_radius_datasets: list = field(default_factory=list)
    #: Every phase block's name — ``str``, ``hkl_Is``, ``xo_Is``, ``d_Is``,
    #: named as :attr:`TopasTCHZ.phase` names them — with the datasets it
    #: sits in, as :attr:`TopasPhase.dataset`. Unlike ``phases`` it holds the
    #: Pawley and Le Bail blocks too: the names :func:`to_instrument`'s
    #: ``phase=`` accepts.
    phase_datasets: dict = field(default_factory=dict)
    #: The ``Radius(…)`` calls that give no secondary radius, each as its
    #: argument values (``None`` for one that did not resolve): a call whose
    #: last argument this reader could not evaluate, or one of more than two.
    #: An ``Rs`` statement whose value does not resolve is listed as
    #: ``("Rs",)``.
    radius_unread: list = field(default_factory=list)
    #: Why a ``TCHZ_Peak_Type`` argument, an ``Rs`` or a ``Radius(…)`` has no
    #: value (:attr:`_Symbols.unread`), for :func:`to_instrument`'s refusal.
    _unread: dict = field(default_factory=dict, repr=False, compare=False)
    #: ``(dataset, the call's text, the angle)`` per ``LP_Factor`` call, the
    #: angle ``None`` where it does not resolve (:func:`_lp_calls`).
    _lp_calls: list = field(default_factory=list, repr=False, compare=False)
    #: ``(dataset, lines)`` per emission profile the file states, ``lines`` the
    #: ``(wavelength, area)`` pairs with the reference line first, or ``None``
    #: where the statement gives no lines (:func:`_emission_profiles`).
    _profiles: list = field(default_factory=list, repr=False, compare=False)
    #: ``dataset -> (start_X, finish_X)`` (:func:`_fitted_ranges`), the range
    #: :func:`to_instrument` judges a width in.
    _ranges: dict = field(default_factory=dict, repr=False, compare=False)
    #: What :func:`~.topas_left_out.scan` found, for :func:`to_structure` to
    #: name, or ``None`` on a model built by hand.
    _found: object = field(default=None, repr=False, compare=False)


def strip_comments(text: str) -> str:
    """Remove ``/* */`` blocks and ``'`` line comments (rule 1).

    A ``'`` inside a ``"…"`` string is a character, not a comment opener: TOPAS
    quotes file paths and phase names, and both may hold an apostrophe. Cutting
    at the first ``'`` regardless read ``xdd "C:\\data\\o'brien.xy"`` as the
    data file ``C:\\data\\o`` and named a phase ``d`` — a truncated path is a
    loud failure later, but a truncated ``phase_name`` is a silently
    mislabelled phase, which is the class this reader exists to avoid. Nothing
    in the 606-file archive carries one, so this is latent rather than measured.

    A block comment **nests** — "a block comment is delimited by ``/*`` and
    ``*/`` and may be nested" (Technical Reference §1.2). A boolean ``in_block``
    therefore ended the outer comment at the *inner* ``*/`` and read the rest of
    it as live input; the counter is what the sentence asks for. Nothing in the
    606-file archive nests one, so this is the specification closing a hole the
    files never opened — which is the only way this particular hole could ever
    be closed, since a nested comment that reads as code raises nothing.

    The block and line comments are stripped in **one pass**, not block-first,
    because the two interact: the ``'/*`` idiom comments out the block-comment
    *delimiter itself*, so the phase between a ``'/*`` and a ``'*/`` is **live**
    (real, measured — an archive file uses it to hold three refinements in one
    input and enable one of them). Stripping ``/* */`` first with
    a regex read the ``/*`` in ``'/*`` as opening a block and deleted that live
    phase. So a ``/*`` or ``*/`` preceded on its line by an unquoted ``'`` is
    itself comment text and opens/closes nothing: the ``'`` line comment is
    seen first, char by char, and the delimiter never reached.
    """
    out_lines: list[str] = []
    depth = 0
    for line in text.split("\n"):
        result: list[str] = []
        i, n, quoted = 0, len(line), False
        while i < n:
            if depth:
                # Inside a block comment nothing is code, so `\'` opens no line
                # comment here and only the two delimiters matter — and both do,
                # because the reference says a block comment "may be nested".
                opened = line.find("/*", i)
                closed = line.find("*/", i)
                if closed == -1 and opened == -1:
                    i = n
                elif opened != -1 and (closed == -1 or opened < closed):
                    depth += 1
                    i = opened + 2
                else:
                    depth -= 1
                    i = closed + 2
                continue
            ch = line[i]
            if ch == '"':
                quoted = not quoted
                result.append(ch)
                i += 1
            elif quoted:
                result.append(ch)
                i += 1
            elif ch == "'":
                break  # line comment: the rest of the line is dead
            elif line.startswith("/*", i):
                depth += 1
                i += 2
            else:
                result.append(ch)
                i += 1
        out_lines.append("".join(result))
    return "\n".join(out_lines)


#: A conditional directive, **as a token**. TOPAS is whitespace-insensitive, so
#: a directive is wherever it is written and not only at the start of a line:
#: `#else #ifdef individual_contributions_` on one line occurs in **283 of the
#: 606 archive files**, `#define gsas_convolution #ifdef gsas_convolution` in
#: 13, and one file gates a site's `beq` with an `#ifdef` *inside the site line*.
#: The alternation is ordered so `#ifdef`/`#ifndef` win over `#if` and `#elseif`
#: over `#else`; the symbol is captured only for the two that take one, so a
#: `#else` never swallows the directive that follows it. `#prm` is here because
#: a hash parameter is declared *in sequence* with the conditionals that read it
#: — one declared inside a dead branch was never declared (WP-1433).
_DIRECTIVE = re.compile(
    r"#(?:(?P<cond>ifdef|ifndef)\s+(?P<sym>\S+)"
    r"|prm\s+(?P<prm>[A-Za-z_]\w*)\s*="
    r"|(?P<kw>elseif|else|endif|if)\b)")

#: A `#define`d symbol, read with the **same** charset the `#ifdef` above uses.
#: `\w+` on one side and a bare token on the other is how `#define ABO3-x_fit`
#: comes to define `ABO3` while `#ifdef ABO3-x_fit` asks for something else:
#: two spellings of one name, disagreeing in silence (5 archive files).
_DEFINE = re.compile(r"#define\s+(\S+)")


# ----------------------------------------------- `#prm` and `#if` (WP-1433)
#
# Technical Reference §19.1.2, "Pre-processor equations and `#prm`, `#if`,
# `#elseif`, `#out`", is the whole specification. A `#prm` is a *hash
# parameter*, evaluated at the pre-processor stage and "totally separate to
# parameters defined using `prm`" — unknown to the kernel — so this namespace is
# its own and `symbol_table` is never consulted: mixing the two would read a
# kernel parameter's value into a pre-processor condition. `#if E;` …
# `[#elseif E;]` … `#endif` selects text by the value of `E`, and the
# reference's worked example is `And(space_group_number >= 75,
# space_group_number <= 142)`, so comparisons, `And` and arithmetic over `#prm`s
# reach every case the archive and the workshop files write. Not a TOPAS
# equation engine (WP-1433 § Non-goals): a function other than `And` is refused
# by name, and so are the two the reference itself shows have no answer a
# reader can give — `Rand` (its own example is `#prm ran = Constant(Rand(0,1));
# #if ran < 0.5;`) and a string-valued condition.

#: `Run_Number` is the one name a condition reads that no `#prm` declares: the
#: index of the current `num_runs` iteration, 0 on the first (§ `num_runs`;
#: the reference's own idiom is `#if (Run_Number) … #else … #endif` to tell the
#: first run from the rest). A file with no `num_runs` has one run, so it is 0.
_RUN_NUMBER = "Run_Number"

_HASH_TOKEN = re.compile(r"""
    (?P<ws>[ \t\r]+)
  | (?P<num>(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)
  | (?P<out>\#out\b)
  | (?P<name>[A-Za-z_]\w*)
  | (?P<str>"[^"\n]*")
  | (?P<op>==|!=|<=|>=|<|>|[-+*/^(),;])
""", re.X)


def _juxtaposed(tok: str) -> _Undecidable:
    """The refusal for a value straight after a complete equation. Table 3-1:
    "Multiply is optional, x*y = x y", so `#if n 2 > 3;` is `n*2 > 3`, and
    ending the condition at `n` decided it from its prefix (#587 review,
    round 2). A *name* there still ends the condition — the reference's own
    inline `#if (Run_Number) type out.txt` — so only a number, a `(` or an
    `#out` is refused."""
    return _Undecidable(
        f"a value ({tok!r}) follows it with no operator between, and Table 3-1 "
        f"makes that an implied multiply (`x y` = `x*y`), which this reader "
        f"does not evaluate")


def _starts_a_value(kind: str | None, tok: str) -> bool:
    return kind in ("num", "out") or tok == "("


def _unknown(char: str) -> _Undecidable:
    """The refusal for a character no hash equation here contains. Without it
    the equation was decided from the part before it: `#if n^2 > 5;` from `n`,
    `#prm n = 2 % 3;` as 2 (#587 review)."""
    return _Undecidable(
        f"it reaches {char!r}, which is not an operator this reader evaluates "
        f"(numbers, + - * / ^, the six comparisons, `And` and parentheses), "
        f"so deciding it from the text before {char!r} would be a guess")


#: The reference's own example of a condition with no answer (§19.1.2).
_RAND = ("it reaches `Rand`, so the branch is chosen by a random draw at load "
         "time and no reader can say which one TOPAS took")


class _Undecidable(Exception):
    """A pre-processor equation this reader will not decide, and why — in the
    words the refusal quotes."""


@dataclass(frozen=True)
class _HashValue:
    """One evaluated hash equation. ``error`` is set instead of ``value`` when
    it could not be decided — kept rather than raised, because a `#prm` nothing
    tests costs nothing; only a condition that reaches it refuses."""

    value: float | None = None
    run_dependent: bool = False
    error: str | None = None


def _hash_tokens(text: str, start: int, stop: int | None = None):
    """``(kind, text, offset)`` from ``start`` until a newline, a ``;`` (which
    is yielded), or ``stop``. A character no hash equation contains ends the
    tokens as one ``("bad", char, offset)`` token, so the parser refuses it if
    it reaches it (:func:`_unknown`) and not otherwise — the reference's
    inline `#if (Run_Number) type out.txt` ends at `)`, before the `.`."""
    pos, stop = start, len(text) if stop is None else stop
    while pos < stop:
        m = _HASH_TOKEN.match(text, pos, stop)
        if not m:
            if text[pos] != "\n":
                yield "bad", text[pos], pos
            return
        pos = m.end()
        if m.lastgroup != "ws":
            yield m.lastgroup, m.group(), m.start()
            if m.group() == ";":
                return


class _HashParser:
    """Recursive descent over one hash equation, stopping at the first token
    that cannot continue it — so ``#if (Run_Number) type out.txt`` ends the
    condition at ``)``, which is how the reference's own example writes it."""

    def __init__(self, tokens, params: dict[str, _HashValue]):
        self.toks = list(tokens)
        self.i = 0
        self.params = params
        self.run_dependent = False

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else (None, "", -1)

    def take(self, want: str | None = None):
        kind, tok, off = self.peek()
        if kind == "bad":
            raise _unknown(tok)
        if kind is None or (want is not None and tok != want):
            raise _Undecidable(f"expected {want or 'a value'}, found "
                               f"{tok or 'the end of the line'!r}")
        self.i += 1
        return kind, tok, off

    def end(self) -> int:
        """Offset just past the last token consumed."""
        if not self.i:
            return -1
        _, tok, off = self.toks[self.i - 1]
        return off + len(tok)

    def expression(self) -> float:
        left = self.additive()
        _, tok, _ = self.peek()
        if tok in ("==", "!=", "<", ">", "<=", ">="):
            self.take()
            right = self.additive()
            left = float({"==": left == right, "!=": left != right,
                          "<": left < right, ">": left > right,
                          "<=": left <= right, ">=": left >= right}[tok])
        return left

    def additive(self) -> float:
        value = self.multiplicative()
        while self.peek()[1] in ("+", "-"):
            _, op, _ = self.take()
            right = self.multiplicative()
            value = value + right if op == "+" else value - right
        return value

    def multiplicative(self) -> float:
        value, _ = self.power()
        while self.peek()[1] in ("*", "/"):
            _, op, _ = self.take()
            right, raised = self.power()
            if raised:
                raise _Undecidable(
                    f"it writes `^` to the right of `{op}`, and Table 3-1 "
                    f"states `x^y*z = (x^y)*z` and `x^y/z = (x^y)/z` but not "
                    f"which of `(x{op}y)^z` and `x{op}(y^z)` `x{op}y^z` is")
            if op == "/" and right == 0:
                raise _Undecidable("it divides by zero")
            value = value * right if op == "*" else value / right
        return value

    def power(self) -> tuple[float, bool]:
        """``x^y`` as Table 3-1 (Equation Operators and Functions) states it:
        "Calculates x to the power of y", binding left — `x^y^z = (x^y)^z`,
        `x^y*z = (x^y)*z`, `x^y/z = (x^y)/z`. Only what those three forms
        settle is decided: a signed base (`-x^y`) and a `^` right of `*` or
        `/` are refused, since the table orders neither. Whether a `^` was
        read is returned for :meth:`multiplicative`'s check."""
        signed = self.peek()[1] in ("-", "+")
        value = self.unary()
        raised = False
        while self.peek()[1] == "^":
            if signed:
                raise _Undecidable(
                    "it raises a signed value to a power, and Table 3-1 does "
                    "not state whether `-x^y` is `(-x)^y` or `-(x^y)`")
            self.take()
            exponent = self.unary()
            if value == 0 and exponent < 0:
                raise _Undecidable("it divides by zero")
            if value < 0 and exponent != int(exponent):
                raise _Undecidable(
                    "it raises a negative number to a non-integer power")
            try:
                value = math.pow(value, exponent)
            except OverflowError:
                raise _Undecidable("its power overflows") from None
            raised = True
        return value, raised

    def unary(self) -> float:
        if self.peek()[1] in ("-", "+"):
            _, op, _ = self.take()
            value = self.unary()
            return -value if op == "-" else value
        return self.primary()

    def primary(self) -> float:
        kind, tok, _ = self.take()
        if kind == "num":
            return float(tok)
        if kind == "str":
            raise _Undecidable(
                f"it compares the string {tok}, and a string condition is not "
                f"evaluated here — only numbers over `#prm`s")
        if tok == "(":
            value = self.expression()
            self.take(")")
            return value
        if kind == "out":
            kind, tok, _ = self.take()
            if kind != "name":
                raise _Undecidable(f"`#out` names no hash parameter ({tok!r})")
            return self.lookup(tok)
        if kind == "name":
            if self.peek()[1] == "(":
                return self.call(tok)
            return self.lookup(tok)
        raise _Undecidable(f"{tok!r} cannot start a value")

    def call(self, name: str) -> float:
        if name == "Rand":
            raise _Undecidable(_RAND)
        if name != "And":
            depth, j = 0, self.i          # `Constant(Rand(0,1))`: name Rand
            while j < len(self.toks):
                tok = self.toks[j][1]
                depth += (tok == "(") - (tok == ")")
                if tok == "Rand" and self.toks[j][0] == "name":
                    return self.call("Rand")
                if depth <= 0 and j > self.i:
                    break
                j += 1
            raise _Undecidable(
                f"it calls `{name}`, and this reader evaluates `And`, the "
                f"comparisons and arithmetic over `#prm`s — not TOPAS's "
                f"function library")
        self.take("(")
        values = [self.expression()]
        while self.peek()[1] == ",":
            self.take()
            values.append(self.expression())
        self.take(")")
        return float(all(values))

    def lookup(self, name: str) -> float:
        if name in self.params:
            hv = self.params[name]
            if hv.error:
                raise _Undecidable(f"`{name}` is a `#prm` that {hv.error}")
            self.run_dependent |= hv.run_dependent
            return hv.value
        if name == _RUN_NUMBER:
            self.run_dependent = True
            return 0.0
        raise _Undecidable(
            f"`{name}` is no `#prm` declared above it in live text — a kernel "
            f"`prm` is not a hash parameter, and the reference keeps the two "
            f"namespaces apart")


def _precheck(tokens) -> None:
    """Name `Rand` before anything else does: `Constant(Rand(0,1))` is the
    reference's own spelling, and refusing it as "calls `Constant`" would name
    the wrapper rather than the reason."""
    for kind, tok, _ in tokens:
        if kind == "name" and tok == "Rand":
            raise _Undecidable(_RAND)


def _hash_condition(text: str, start: int,
                    params: dict[str, _HashValue]) -> tuple[bool, bool, int]:
    """Evaluate the condition of an ``#if``/``#elseif`` whose keyword ends at
    ``start``: ``(live, read Run_Number, offset past the condition)``. A
    trailing ``;`` is the reference's form and is consumed with it."""
    parser = _HashParser(_hash_tokens(text, start), params)
    value = parser.expression()
    stop = parser.end()
    kind, tok, _ = parser.peek()
    if tok == ";":
        parser.take()
        stop = parser.end()
    elif kind == "bad":
        raise _unknown(tok)
    elif _starts_a_value(kind, tok):
        raise _juxtaposed(tok)
    elif kind == "op":
        raise _Undecidable(f"this reader cannot evaluate past {tok!r}")
    return value != 0, parser.run_dependent, stop


def _hash_definition(text: str, start: int,
                     params: dict[str, _HashValue]) -> tuple[_HashValue, int]:
    """Evaluate a ``#prm name = E;`` whose ``=`` ends at ``start``: the value
    (or the reason it has none) and the offset past its ``;``. Evaluated where
    it is written — the pre-processor reads in order — and an undecidable one
    is kept as its reason, not raised, until a condition reaches it."""
    semi = text.find(";", start)
    if semi == -1:                        # never blank the rest of the file
        stop = text.find("\n", start)
        return _HashValue(error="has no closing `;`"), (
            len(text) if stop == -1 else stop)
    stop = semi + 1
    tokens = list(_hash_tokens(text.replace("\n", " "), start, semi))
    parser = _HashParser(tokens, params)
    try:
        _precheck(tokens)
        if bad := [tok for kind, tok, _ in tokens if kind == "bad"]:
            raise _unknown(bad[0])
        if any(kind == "str" for kind, _, _ in tokens):
            raise _Undecidable("is a string, and a string condition is not "
                               "evaluated here — only numbers")
        value = parser.expression()
        if _starts_a_value(*parser.peek()[:2]):
            raise _juxtaposed(parser.peek()[1])
        if parser.i != len(tokens):
            raise _Undecidable(
                f"this reader cannot evaluate past {parser.peek()[1]!r}")
    except _Undecidable as exc:
        reason = str(exc)
        return _HashValue(error=reason if reason.startswith("is ")
                          else f"could not be evaluated: {reason}"), stop
    return _HashValue(value=value, run_dependent=parser.run_dependent), stop


@dataclass
class _Conditionals:
    """What resolving the conditionals found beyond the text itself."""

    text: str
    #: Whether a live/dead decision read `Run_Number` (directly or through a
    #: `#prm`), so the text is the first run's (:data:`_RUN_NUMBER`).
    run_dependent: bool = False
    #: The `#prm`s live at the end of the file, for `num_runs = #out n;`.
    params: dict[str, _HashValue] = field(default_factory=dict)


_NUM_RUNS = re.compile(r"\bnum_runs\b\s*=?")


def _num_runs(active: str, params: dict[str, _HashValue]) -> float | None:
    """The run count ``num_runs`` states — 1 where it is absent, ``None`` where
    its equation (``num_runs = #out pattern_count;``) is not one this reader
    decides."""
    m = _NUM_RUNS.search(active)
    if not m:
        return 1.0
    try:
        parser = _HashParser(_hash_tokens(active, m.end()), params)
        value = parser.expression()
    except _Undecidable:
        return None
    if parser.peek()[0] == "bad":         # `num_runs = 2^3 % 2`: not 8
        return None
    return None if parser.run_dependent else value


def resolve_ifdefs(text: str, path: str | Path = "<text>") -> str:
    """Blank the conditional branches that are not live (rule 2).

    ``#ifdef``/``#ifndef`` test a ``#define``; symbols are collected first
    because TOPAS permits a ``#define`` after its own use; the stack keeps
    nesting honest. ``#if``/``#elseif`` test a hash equation over the ``#prm``s
    declared above them in live text (WP-1433, see :func:`_resolve_conditionals`).

    **Token-oriented, not line-oriented** — the same correction the cell scan
    and the site split already made, for the same reason: the format is
    whitespace-insensitive, so a line anchor is an assumption about typography
    rather than a fact about the format. A line-anchored resolver saw the
    `#else` in `#else #ifdef X` and not the `#ifdef`, so the nested frame was
    never pushed and its `#endif` then popped the **enclosing** one — the dead
    branch and everything after it came back live. That is 283 of the 606
    archive files, and no count moves when it happens.

    Dead text is **blanked rather than deleted** (:func:`_blank`), so a line
    number in a later refusal still names the line the file has.
    """
    return _resolve_conditionals(text, path).text


def _resolve_conditionals(text: str, path: str | Path) -> _Conditionals:
    """:func:`resolve_ifdefs`, with what a caller reporting on it needs.

    One mechanism for both families, as WP-1433 asks: an ``#if`` frame is the
    same ``[keeping_here, branch_already_taken]`` an ``#ifdef`` frame is, and
    only how ``keeping_here`` is decided differs. A condition is evaluated only
    where every enclosing frame is live — a dead branch is text TOPAS never
    pre-processed, so its ``#if`` can be anything — and a directive inside a
    ``macro`` body is left alone, since the body is excised whole
    (:func:`_excise_macro_defs`) and its ``#if`` tests the macro's arguments,
    which only an expansion binds. The directive and its condition are blanked,
    and so is a live ``#prm`` declaration: the kernel never sees one, so leaving
    it in reads ``#prm n = 4;`` as the kernel ``prm n`` (:func:`symbol_table`).
    """
    defined = set(_DEFINE.findall(text))
    in_macro = _excise_macro_defs(text)
    params: dict[str, _HashValue] = {}
    run_dependent = False
    out: list[str] = []
    stack: list[list[bool]] = []          # [keeping_here, branch_already_taken]
    position = 0

    def refuse(at: int, directive: str, reason: str) -> TopasInpError:
        line = text.count("\n", 0, at) + 1
        snippet = text[at:].split("\n", 1)[0]
        return TopasInpError(
            f"{path}:{line}: `{directive}` in {snippet.strip()[:60]!r} is not "
            f"decided here: {reason}. Which branch TOPAS read is unknown, and "
            f"reading on would report a model mixing both.")

    for m in _DIRECTIVE.finditer(text):
        if m.start() < position:
            continue                      # inside a condition already consumed
        live_here = all(frame[0] for frame in stack)
        chunk = text[position:m.start()]
        out.append(chunk if live_here else _blank(chunk))
        position = m.end()
        opaque = in_macro[m.start()] != text[m.start()]
        if m["prm"]:
            if live_here and not opaque:
                value, position = _hash_definition(text, m.end(), params)
                params[m["prm"]] = value
                out.append(_blank(text[m.start():position]))
            else:
                out.append(m.group() if live_here else _blank(m.group()))
            continue
        if m["kw"] in ("if", "elseif") and not opaque:
            decide = live_here if m["kw"] == "if" else (
                all(frame[0] for frame in stack[:-1]) and bool(stack)
                and not stack[-1][1])
            live = False
            if decide:
                try:
                    live, by_run, position = _hash_condition(text, m.end(), params)
                except _Undecidable as exc:
                    raise refuse(m.start(), f"#{m['kw']}", str(exc)) from None
                run_dependent |= by_run
            out.append(_blank(text[m.start():position]))
            if m["kw"] == "if":
                stack.append([live, live])
            elif stack:
                stack[-1] = [live, stack[-1][1] or live]
            continue
        out.append(_blank(m.group()))
        if m["kw"] in ("if", "elseif"):   # inside a macro body: excised later
            if m["kw"] == "if":
                stack.append([True, True])
        elif m["cond"]:
            live = (m["sym"] in defined) != (m["cond"] == "ifndef")
            stack.append([live, live])
        elif m["kw"] == "else":
            if stack:
                stack[-1] = [not stack[-1][1], True]
        elif m["kw"] == "endif":
            if stack:
                stack.pop()
    tail = text[position:]
    out.append(tail if all(frame[0] for frame in stack) else _blank(tail))
    return _Conditionals("".join(out), run_dependent, params)


#: Every pre-processor directive the reference names, by what it does to the
#: text (Technical Reference §19, which lists them verbatim). The reader
#: evaluates exactly one family and must say so about the rest, because a
#: directive it does not evaluate means **the text it is holding is not the text
#: TOPAS parsed** — the ``/* */`` problem one level up.
#:
#: * *evaluated here* — ``macro`` (excised whole by :func:`_excise_macro_defs`),
#:   ``#define`` and the ``#ifdef``/``#ifndef``/``#else``/``#endif`` family
#:   (:func:`resolve_ifdefs`), and ``#prm``/``#if``/``#elseif`` over hash
#:   parameters (WP-1433, :func:`_resolve_conditionals`).
#: * *brings in text that is not in this file* — ``#include``, ``#ingest``,
#:   ``#external_INP``. Refused: no amount of care with the bytes in hand can
#:   recover bytes that are somewhere else.
#: * *changes which definitions are live* — ``#delete_macros``, ``#undef``.
#:   Refused: the first un-defines macros, the second un-defines the symbols
#:   :func:`resolve_ifdefs` collects, and neither is honoured.
#: * *a condition this reader cannot decide* — an ``#if``/``#elseif`` reaching
#:   ``Rand``, a string, or a function other than ``And``. Refused by name where
#:   it is evaluated (:class:`_HashParser`), not here: whether a condition is
#:   decidable depends on the ``#prm``s live above it.
#: * *invoked on macro expansion* — the ``#m_*`` family. These live only inside
#:   a macro body, so :func:`_excise_macro_defs` removes them; one surviving in
#:   the excised text means the body was not balanced, and is refused.
_INCLUDE_DIRECTIVES = ("#include", "#ingest", "#external_INP")
_UNDEFINING_DIRECTIVES = ("#delete_macros", "#undef")


def refuse_unevaluable_directives(text: str, path) -> None:
    """Refuse a file whose *active text* this reader cannot determine.

    Called on the comment-stripped, macro-excised text — before
    :func:`resolve_ifdefs`, which is the thing being checked.

    Five rounds of this reader treated ``#ifdef`` as "one more spelling to
    handle". The reference makes it a **class**: §19 lists the whole
    pre-processor, and the reader evaluates one family of it. So the rule is
    stated once over the class rather than patched per file, and the shape that
    matters is not which directive appears but whether the text left afterwards
    is the text TOPAS read.

    ``#if``/``#elseif`` used to be refused here; WP-1433 evaluates them
    (:func:`_resolve_conditionals`), and the conditions it cannot decide refuse
    there, by name. One conditional form is still refused here because *either*
    reading of it is a guess:

    * ``#ifdef !name``, which the reference does not describe at all: it says
      ``#ifdef``/``#ifndef`` "test whether a name has (or hasn't) been
      previously ``#define``'d", and says nothing about ``!``. Read as a
      negation the branch is live; read as a plain name it never matches and the
      branch is dead. 6 archive files, and choosing between two opposite wrong
      answers is not a reader's to do.

    What is **not** refused is a conditional merely written somewhere other than
    the start of a line. That was this reader's assumption rather than the
    format's, it cost 283 files, and :func:`resolve_ifdefs` now scans tokens.
    """
    lines = text.split("\n")
    depth = 0
    for number, line in enumerate(lines, 1):
        s = line.strip()
        for directive in _INCLUDE_DIRECTIVES:
            if re.search(rf"{re.escape(directive)}\b", s):
                raise TopasInpError(
                    f"{path}:{number}: `{directive}` pulls text from another "
                    f"file at the pre-processor stage, so the model this file "
                    f"states is not in this file. Reading on would report "
                    f"whatever happens to be left. Inline it, or read the "
                    f"expanded .OUT TOPAS writes beside the refinement.")
        for directive in _UNDEFINING_DIRECTIVES:
            if re.search(rf"{re.escape(directive)}\b", s):
                raise TopasInpError(
                    f"{path}:{number}: `{directive}` un-defines names this "
                    f"reader has already collected, and it is not honoured "
                    f"here — so a `#ifdef` below it would be resolved against a "
                    f"symbol table TOPAS no longer had.")
        if m := re.search(r"#m_\w+", s):
            raise TopasInpError(
                f"{path}:{number}: `{m.group()}` is invoked on macro expansion "
                f"and should only ever sit inside a `macro ... {{ ... }}` body; "
                f"one surviving here means the body's braces are unbalanced and "
                f"the excision could not find its end.")
        for m in re.finditer(r"#ifn?def\s+(\S+)", s):
            if m.group(1).startswith("!"):
                raise TopasInpError(
                    f"{path}:{number}: `{m.group()}` — the technical reference "
                    f"says `#ifdef`/`#ifndef` \"test whether a name has (or "
                    f"hasn't) been previously #define'd\" and describes no `!` "
                    f"form, so whether this branch is live is a guess. Both "
                    f"readings are wrong in opposite directions: as a negation "
                    f"the branch is live, as a plain name it never matches and "
                    f"the branch is dead. Write `#ifndef NAME` instead.")
        for m in re.finditer(r"#if(?:n?def)?\b|#elseif\b|#endif\b", s):
            if m.group() == "#elseif":
                if not depth:
                    raise TopasInpError(
                        f"{path}:{number}: `#elseif` with no `#if` open, so "
                        f"which text it selects is this reader's guess.")
                continue
            depth += 1 if m.group().startswith("#if") else -1
            if depth < 0:
                raise TopasInpError(
                    f"{path}:{number}: `#endif` with no `#ifdef` open. An "
                    f"unbalanced conditional silently changes which of the "
                    f"*following* text is live, so it is refused rather than "
                    f"absorbed.")
    if depth:
        raise TopasInpError(
            f"{path}: {depth} `#if`/`#ifdef`/`#ifndef` here {'is' if depth == 1 else 'are'} "
            f"never closed by an `#endif`, so where the conditional text ends "
            f"is this reader's guess rather than the file's statement.")


#: Every keyword this reader takes a value from, split by the tree level it
#: belongs to, because the two levels are affected differently by a card that
#: moves (below).
_KEYWORDS_READ = ("phase_name", "space_group", "site", "occ", "beq", "scale",
                  "weight_percent", "a", "b", "c", "al", "be", "ga",
                  "x", "y", "z", "u11", "u22", "u33", "u12", "u13", "u23",
                  "adps", "r_wp", "gof", "bkg", "la", "lo")

#: The **phase and site** half of it — what a `str` block is made of. A cell
#: edge is included only where it opens a line, the same discrimination
#: :data:`_CELL_LINE_START` already makes: one-letter keywords are cell edges
#: inside a phase and ordinary words everywhere else, and a body full of
#: `Simple_Axial_Model` and `start_X` is not a phase. Matching them anywhere
#: refused 62 archive files where 36 carry a phase.
_PHASE_CONTENT = re.compile(
    r"(?m)\b(?:phase_name|space_group|site|occ|beq|scale|weight_percent"
    r"|u11|u22|u33|u12|u13|u23|adps)\b|^[ \t]*(?:al|be|ga|a|b|c)\b")

#: TOPAS's data-tree verbs (Technical Reference §2.20, §2.21, §2.23 and
#: `TMisc_keywords`). Each **moves where a card attaches**, and this reader's
#: whole block model is "a card belongs to the block it is lexically inside" —
#: which `_BLOCK` implements by slicing the text between openers.
#:
#: * ``for $object_type { … }`` — "a pre-processor loop that expands its body
#:   once for every existing instance of the given object type". So its body is
#:   *every* phase's, not the one whose slice it happens to land in.
#: * ``load $keyword { … }`` — "allows keywords of the same type to be entered
#:   once instead of repeated", so the brace body is a list of that keyword's
#:   values rather than ordinary input.
#: * ``move_to $keyword`` — walks the tree to somewhere else entirely.
_FOR_LOOP = re.compile(r"\bfor\s+\w+(?:\s+\d+\s+to\s+\d+)?\s*\{")
_LOAD = re.compile(r"\bload\s+(\w+)")
_MOVE_TO = re.compile(r"\bmove_to\b")


def _brace_body(text: str, open_brace: int) -> str:
    """The balanced ``{ … }`` body whose opening brace is at ``open_brace``."""
    depth = 0
    for i in range(open_brace, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[open_brace + 1:i]
    return text[open_brace + 1:]


def refuse_moved_attachment(active: str, path) -> None:
    """Refuse a file whose cards do not attach where they are written.

    This reader's block model — ``_BLOCK`` slicing the text between openers —
    *is* the assumption that a card belongs to the block it sits inside. The
    reference's §5.1 licenses it ("the keyword ``str`` signifies that all
    information occurring between it and the next keyword of the same type
    belongs to that ``str``"), and three verbs suspend it.

    ``for`` is the one the archive uses, and it is not decoration: the
    ``archive file 27`` series and ``archive file 1`` declare a **whole phase** —
    ``phase_name``, ``space_group``, all six cell edges, every ``site`` line —
    inside ``for xdds { for strs 1 to 1 { … } }``. ``_BLOCK`` looks for ``str``
    at the start of a line and ``for strs`` is not that, so such a phase is
    invisible to the split; and where a real ``str`` exists elsewhere in the
    file, the loop body's cell and sites are swept into *it* instead. Those two
    object types are now expanded before this runs (:func:`expand_for_loops`:
    54 of the 468 archive files it was measured on went from refused to read,
    and none the other way), so what reaches this check is a loop over
    another object type — ``for site_recs { … }`` — or one left as written
    because its body states nothing the model carries.

    Only a loop whose body carries **phase or site** content refuses: a
    ``for strs { r_bragg 0 }``, a loop of ``out`` records, or a ``for xdds``
    setting ``start_X`` and an instrument macro moves nothing this reader would
    have got wrong. A cell edge counts only where it opens a line — the
    discrimination :data:`_CELL_LINE_START` already makes, since one-letter
    keywords are cell edges inside a phase and ordinary words everywhere else.

    ``load`` is likewise refused only where it loads a keyword this reader
    reads. The five spellings the archive uses — ``load out_record``,
    ``hkl_m_d_th2``, ``sh_Cij_prm``, ``xo``, ``index_th2`` — load none of them,
    which is why 276 files carry one and none is refused.
    """
    for m in _FOR_LOOP.finditer(active):
        body = _brace_body(active, m.end() - 1)
        if found := _PHASE_CONTENT.search(_masked(body)):
            raise TopasInpError(
                f"{path}: `{' '.join(m.group().split())}` is a pre-processor loop — the "
                f"reference expands its body \"once for every existing instance "
                f"of the given object type\" — and its body states "
                f"`{found.group().strip()}`, which this reader reads. A value inside it "
                f"belongs to *every* phase or dataset, not to the one whose "
                f"text it happens to sit in, and a phase declared inside it is "
                f"invisible to the block split altogether. Reading on would "
                f"report one phase's worth of a statement about all of them. "
                f"Write the phases out, or read the .OUT TOPAS writes with the "
                f"loops already expanded.")
    masked = _masked(active)
    for m in _LOAD.finditer(masked):
        if m.group(1) in _KEYWORDS_READ:
            raise TopasInpError(
                f"{path}: `load {m.group(1)}` enters a list of `{m.group(1)}` "
                f"values in one brace block instead of repeating the keyword, "
                f"so this reader — which reads `{m.group(1)}` where it is "
                f"written — would see one of them and silently drop the rest.")
    if m := _MOVE_TO.search(masked):
        raise TopasInpError(
            f"{path}: `move_to` walks TOPAS's internal data tree, so the cards "
            f"after it attach somewhere this reader cannot follow from the "
            f"text's own nesting.")


#: A ``for`` loop's head, with the ``N to M`` range the archive writes
#: (``for strs 1 to 1``) captured. The reference's grammar node is
#: ``[for { .. } ]`` and gives no range form; what the range selects is
#: measured, and :func:`expand_for_loops` records the measurement. The brace
#: may sit on a later line, as :data:`_FOR_LOOP` allows: TOPAS input is
#: free-format, and a head that stopped at the newline missed an outer
#: ``for xdds`` and expanded its inner ``for strs`` as if it were top-level.
#: ``rest`` stops at a ``;`` or a brace, so it never runs into a statement.
_FOR_HEAD = re.compile(
    r"\bfor\s+(?P<kind>\w+)(?:\s+(?P<lo>\d+)\s+to\s+(?P<hi>\d+))?"
    r"(?P<rest>[^{};]*?)\s*\{")

#: The data-file macros, the one list every reader of them takes (WP-1530):
#: the dataset openers, the unread-call scan, ``data_files`` and the loop
#: refusal below. §22.1.1 of the version 9 reference lists ``RAW``, ``DAT``,
#: ``XDD``, ``XY``, ``XYE``, ``SCR`` and ``SHELX_HKL4`` as its "xdd macros";
#: ``BRML`` and ``SST`` are from the macro index the reporter of #616 quoted,
#: and version 9 does not list them. None is in :data:`_BLOCK_OPENERS`, so
#: ``registry._TOPAS_LINE`` does not claim a file on a bare ``XY`` or ``DAT``.
#: Each opens a dataset only **as a call**, hence the lookahead in
#: :data:`_BLOCK`. The time-of-flight pair (§22.1.11) are block openers and
#: are expanded over, so they are :data:`_TOF_DATA_MACROS`, kept apart.
_DATASET_MACROS = ("RAW", "XDD", "XYE", "XY", "DAT", "SCR", "SHELX_HKL4",
                   "BRML", "SST")
_TOF_DATA_MACROS = ("TOF_XYE", "TOF_GSAS")
_DATA_FILE_MACROS = _DATASET_MACROS + _TOF_DATA_MACROS

#: The data-file macros whose datasets this reader sees as openers but whose
#: loops it still does not expand (WP-1530 counted them, and left the refusal
#: alone: no file here exercises the expansion). A ``for xdds`` loop iterates over every
#: dataset that exists, so where one of these supplies a dataset the reader
#: cannot see, the iteration count is unknown and the loop is refused rather
#: than expanded over the datasets it happens to see. ``yobs_eqn`` is the
#: keyword form of the same thing — a dataset made from an equation.
_UNSEEN_DATASETS = re.compile(
    rf"\b(?:(?:{'|'.join((*_DATASET_MACROS, 'Create_XDDs'))})\s*\(|yobs_eqn\b)")


def _brace_close(text: str, open_brace: int) -> int | None:
    """One past the ``}`` balancing the ``{`` at ``open_brace``, or ``None``."""
    depth = 0
    for i in range(open_brace, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return i + 1
    return None


def _top_level_loops(text: str) -> list[tuple[re.Match, int]]:
    """The ``for`` loops of ``text`` that no other loop encloses, each with the
    offset one past its closing brace."""
    loops: list[tuple[re.Match, int]] = []
    reached = 0
    for m in _FOR_HEAD.finditer(text):
        if m.start() < reached:
            continue
        close = _brace_close(text, m.end() - 1)
        if close is None:
            return loops        # unbalanced: left to refuse_moved_attachment
        loops.append((m, close))
        reached = close
    return loops


def _bears_on_the_model(body: str) -> bool:
    """Does a loop body state anything this reader reads or reports?

    Phase or site content, a time-of-flight construct, or a phase-scope
    keyword :mod:`.coverage` gives a stance with an outcome. A loop stating
    none of these (``for strs { Remove_Phase(0.3, 0.5) }``, ``for xdds {
    th2_offset = … }``) changes nothing the built model carries, so it is left
    as written — and is not refused for a target TOPAS would not have found.
    """
    masked = _masked(body)
    return bool(_PHASE_CONTENT.search(masked) or _TOF_CONSTRUCT.search(body)
                or _COVERED.search(masked))


def expand_for_loops(active: str, path) -> tuple[str, list[tuple[int, int]]]:
    """Expand ``for xdds { … }`` and ``for strs [N to M] { … }`` textually.

    The reference defines ``for $object_type { … }`` as "a pre-processor loop
    that expands its body once for every existing instance of the given object
    type" (Technical Reference, the ``for`` entry under ``TMisc_keywords``), and
    its own examples place the loop *after* the objects (§2.22-2.23,
    ``str … str … for strs { … }``). What "existing" means, and what the range
    form selects — which the reference does not state — was measured on TOPAS
    v6 as a black box, on two-``xdd`` synthetic files whose loop body sets a
    distinguishable peak shift (``tests/data/README.md`` § ``for`` loops):

    * a ``for xdds`` loop reaches **every dataset opened above it** and none
      below (a loop between two ``xdd``\\ s shifted the first only), and one
      with no dataset above it stops TOPAS with ``Error loading sstring_in``;
    * a ``for strs`` loop reaches the phases of the **dataset it is written
      in** — at the end of the file, the last one's, not every phase in the
      file — and inside ``for xdds`` each dataset's own in turn;
    * a "phase" there is a ``str``: an ``hkl_Is`` above it is not counted and
      not reached;
    * ``N to M`` counts phases from 1 **within that dataset**, and on
      ``for xdds`` counts datasets from 1; a range past the last instance, or
      a loop with nothing to reach, stops TOPAS too (``invalid index``).

    So the expansion is textual and positional, which is what the block model
    needs: a ``for xdds`` body's own text is inserted at the head of each
    dataset above the loop, before its first ``str``, where a dataset-level
    card belongs; a ``for strs`` body at the end of each phase it reaches; the
    loop itself is blanked. A loop whose body states nothing this reader reads
    is left as written (:func:`_bears_on_the_model`). Everything TOPAS refuses
    is refused here, and so is everything the reader cannot place — a body
    that opens a block of its own,
    a loop over another object type nested inside one of these two, and a file
    whose datasets come from a macro this reader does not open
    (:data:`_UNSEEN_DATASETS`), because then the number of datasets the loop
    iterates over is not in the text. A loop over another object type is left
    as it is, for :func:`refuse_moved_attachment` to judge. Offsets after the
    first insertion move, so this runs after every check that reports a line.

    Returns the text, and where in ``active`` each insertion stands with its
    length, in order.
    """
    quoted = re.sub(r'"[^"\n]*"', lambda m: _blank(m.group()), active)
    # The two head scanners must agree: a head `refuse_moved_attachment` sees
    # and this expansion does not would be a loop left in place while the
    # loops around or inside it are rewritten.
    heads = {m.start() for m in _FOR_HEAD.finditer(quoted)}
    for m in _FOR_LOOP.finditer(quoted):
        if m.start() not in heads:
            raise TopasInpError(
                f"{path}: `{' '.join(m.group().rstrip('{').split())}` is a "
                f"pre-processor loop this reader's loop expansion does not "
                f"parse as one (its head runs into the text before it), so "
                f"which instances its body reaches, and where its body lands, "
                f"is not something it can place.")
    loops = [(m, close) for m, close in _top_level_loops(quoted)
             if m["kind"] in ("xdds", "strs")
             and _bears_on_the_model(quoted[m.end():close - 1])]
    if not loops:
        return active, []
    if hit := _UNSEEN_DATASETS.search(quoted):
        raise TopasInpError(
            f"{path}: `{' '.join(loops[0][0].group().rstrip('{').split())}` expands its "
            f"body once per dataset or phase that exists, and this file opens "
            f"a dataset through `{hit.group().rstrip('(').strip()}`, which "
            f"this reader does not expand a loop over (it counts a data-file "
            f"macro as one dataset, but a loop would need each phase placed "
            f"in its dataset) — so how many times the body is expanded, and "
            f"into which phases, is not something it can place.")
    openers = list(_BLOCK.finditer(active))
    datasets = [o for o in openers if o["kw"] in _DATASET_OPENERS]

    def head(m: re.Match) -> str:
        return " ".join(m.group().rstrip("{").split())

    def phases_of(start: int, stop: int) -> list[re.Match]:
        return [o for o in openers if o["kw"] == "str" and start < o.start() < stop]

    def phase_end(phase: re.Match, stop: int) -> int:
        later = [o.start() for o in openers if o.start() > phase.start()]
        return min([stop, *later])

    def selected(m: re.Match, phases: list[re.Match], where: str) -> list[re.Match]:
        if m["rest"].strip():
            raise TopasInpError(
                f"{path}: `{head(m)}` selects its instances with "
                f"`{m['rest'].strip()}`, which is not an `N to M` range this "
                f"reader can read — a macro, most likely, standing for one — "
                f"so which instances the body reaches is not in the text.")
        if not phases:
            raise TopasInpError(
                f"{path}: `{head(m)}` has nothing this reader can see to "
                f"reach in {where}. Either there is none, which TOPAS itself "
                f"refuses (measured: `Error loading sstring_in`), or a macro "
                f"whose body this reader does not expand states it — and "
                f"either way the text the loop would have filled is not here.")
        if m["lo"] is None:
            return phases
        lo, hi = int(m["lo"]), int(m["hi"])
        if not 1 <= lo <= hi <= len(phases):
            raise TopasInpError(
                f"{path}: `{head(m)}` asks for instances {lo} to {hi} of "
                f"{where}, which states {len(phases)} — TOPAS itself stops on "
                f"this (measured: `invalid index`).")
        return phases[lo - 1:hi]

    def checked_body(m: re.Match, body: str, qbody: str) -> None:
        if (inner := _FOR_HEAD.search(qbody)):
            raise TopasInpError(
                f"{path}: `{head(m)}` holds `{head(inner)}`, a loop this "
                f"reader does not expand inside another, so where its body "
                f"lands is not something it can place.")
        if (block := _BLOCK.search(body)):
            raise TopasInpError(
                f"{path}: `{head(m)}` opens a `{block['kw']}` block inside its "
                f"body — a new object per iteration, which this reader does "
                f"not expand.")

    inserts: list[tuple[int, int, str]] = []        # (offset, loop order, text)
    for order, (m, close) in enumerate(loops):
        body = active[m.end():close - 1]
        qbody = quoted[m.end():close - 1]
        above = [d for d in datasets if d.start() < m.start()]
        if not above:
            raise TopasInpError(
                f"{path}: `{head(m)}` is written above every dataset this "
                f"reader can see, and a loop reaches only the instances that "
                f"exist where it is written. Either the file opens none above "
                f"it, which TOPAS itself refuses (measured: `Error loading "
                f"sstring_in`), or a macro whose body this reader does not "
                f"expand opens them — and then how many there are is not in "
                f"the text in hand.")
        def span_end(d: re.Match) -> int:
            later = [o.start() for o in datasets if o.start() > d.start()]
            return min([m.start(), *later])
        if m["kind"] == "strs":
            checked_body(m, body, qbody)
            current = above[-1]
            stop = span_end(current)
            for ph in selected(m, phases_of(current.start(), stop),
                               f"the dataset `{current['kw']}` above it"):
                inserts.append((phase_end(ph, stop), order, body))
            continue
        # `for xdds`: its own text goes to each dataset's head; a nested
        # `for strs` goes to that dataset's phases.
        nested = _top_level_loops(qbody)
        own = list(body)
        for inner, inner_close in nested:
            if inner["kind"] != "strs":
                raise TopasInpError(
                    f"{path}: `{head(m)}` holds `{head(inner)}`, a loop this "
                    f"reader does not expand, so where its body lands is not "
                    f"something it can place.")
            own[inner.start():inner_close] = _blank(qbody[inner.start():inner_close])
        own_text = "".join(own)
        checked_body(m, own_text, re.sub(r'"[^"\n]*"',
                                         lambda q: _blank(q.group()), own_text))
        for d in selected(m, above, "the file above it"):
            k = datasets.index(d)
            stop = span_end(d)
            if own_text.strip():
                blocks = [o.start() for o in openers if d.start() < o.start() < stop]
                inserts.append((blocks[0] if blocks else stop, order, own_text))
            for inner, inner_close in nested:
                inner_body = body[inner.end():inner_close - 1]
                checked_body(inner, inner_body, qbody[inner.end():inner_close - 1])
                for ph in selected(inner, phases_of(d.start(), stop),
                                   f"dataset {k}"):
                    inserts.append((phase_end(ph, stop), order, inner_body))
    out = list(active)
    for m, close in loops:
        out[m.start():close] = _blank(active[m.start():close])
    text = "".join(out)
    # Insert from the end so every offset above is still the original's; at one
    # offset the earlier loop's text comes first, as TOPAS reads them in order.
    ranked = sorted(((offset, order, seq, body)
                     for seq, (offset, order, body) in enumerate(inserts)),
                    key=lambda i: i[:3], reverse=True)
    for offset, _, _, body in ranked:
        text = text[:offset] + "\n" + body + "\n" + text[offset:]
    return text, [(offset, len(body) + 2) for offset, _, _, body in reversed(ranked)]


def normalize_species(species: str) -> str:
    """``Cu+1`` → ``Cu1+``, ``7Li+1`` → ``7Li1+`` (rule 4). IUCr order is digit-first.

    A leading mass number is TOPAS's isotope spelling and rietx's alike
    (``7Li``, ``60Ni``), so it is carried through unchanged.
    """
    s = re.sub(r"[^A-Za-z0-9+-]", "", species)
    if m := re.fullmatch(r"(\d*)([A-Za-z]{1,2})([+-])(\d*)", s):
        mass, element, sign, magnitude = m.groups()
        return f"{mass}{element}{magnitude or ''}{sign}"
    return s


def topas_species(species: str) -> str:
    """``Cu1+`` → ``Cu+1``: the inverse of :func:`normalize_species`, for writing.

    TOPAS reads an ion sign-first and stops on the IUCr order rietx stores:
    ``occ O2-`` ends the run with "Cannot find o2 in file isotopes.txt", for
    X-ray and neutron data alike, and ``occ O-2`` runs (issue #550; TOPAS 6,
    run as a black box). An isotope keeps its leading mass number, which is
    TOPAS's order too: ``7Li1+`` → ``7Li+1`` (``7Li1+`` stops TOPAS with
    "Cannot find 7li1 in file isotopes.txt"; ``7Li+1`` runs and gives ⁷Li's b).
    A neutral atom or isotope, or any label that is not an element plus a
    charge, is written as it is.

    The species written is the one rietx computes
    (:func:`~rietx.crystallography.scattering.written_species`, WP-1527). A
    one-charge ion without its digit is the tabulated ion, so ``Cu+`` →
    ``Cu+1``, which TOPAS reads as that ion. An ion rietx's table lacks is
    computed as the neutral atom, so ``Fe+`` → ``Fe``, and
    :func:`from_structure` reports it as ``TOPAS_SPECIES_WRITTEN_NEUTRAL``.
    """
    from ...crystallography.scattering import written_species

    return _sign_first(written_species(species)[0])


def _sign_first(species: str) -> str:
    """``Fe4+`` → ``Fe+4``, and nothing else: TOPAS's spelling of a label."""
    if m := re.fullmatch(r"(\d*)([A-Za-z]{1,2})(\d*)([+-])", species):
        mass, element, magnitude, sign = m.groups()
        return f"{mass}{element}{sign}{magnitude}"
    return species


def normalize_space_group(symbol: str) -> str:
    """``Pn-3mZ`` → ``Pn-3m:2`` (rule 4, and see :data:`_SG_SUFFIX`)."""
    s = symbol.strip()
    if s.endswith(tuple(_SG_SUFFIX)) and not s.endswith(":"):
        stem, suffix = s[:-1], s[-1]
        # only a real suffix, not the final letter of a symbol like "Fm-3m"
        if re.search(r"[a-z\-0-9/]$", stem):
            return stem + _SG_SUFFIX[suffix]
    return s


#: TOPAS's ``Get`` built-in. Its argument is a *name* — a keyword or a
#: parameter — not an expression, which is why it is matched exactly and never
#: handed to the evaluator as a call. §2.5 is explicit about what it returns
#: and where it looks: the value of that name, searched for locally first and
#: then outward through the enclosing scopes. That makes ``Get`` the one
#: spelling in which a cell edge may name **another cell edge**, because a bare
#: name in an equation reaches a *parameter* (§2.3-2.4) and a cell keyword is
#: not one — which is the reason the reference gives for the built-in existing.
_GET = re.compile(rf"\bGet\s*\(\s*(?P<name>{_NAME})\s*\)")


def _resolve(expr: str, symbols: dict[str, float],
             getters: dict[str, float] | None = None,
             refs: set[str] | None = None) -> float | None:
    """An equation's value: resolve ``Get(...)``, then evaluate over the named
    parameters, or None where the equation cannot be evaluated.

    The evaluator is :class:`~.topas_tof._Eq`, the one the time-of-flight laws
    are read with: ``+ - * / ^``, TOPAS's juxtaposition for a product
    (``2 a1``), parentheses and the elementary functions, each measured on
    TOPAS (that module's docstring). Its floats overflow where an integer power
    would not end, so a malformed ``9^9^9`` is a refusal and not an unbounded
    computation. An equation over ``D_spacing`` has no one value and is None.

    ``getters`` is the **local** scope a ``Get(name)`` sees before the file's
    own symbol table — for a cell key, the keys of the same phase already read.
    A name it does not hold is left standing as a bare name, so the symbol
    table gets its turn: that is §2.5's "searches for xx locally, if not found
    it searches its parent's scope", with this reader's flat symbol table as the
    parent. A name in neither scope still resolves to None and the caller still
    refuses, so widening what *can* be read has not widened what can be silently
    guessed.

    ``refs`` collects the **file symbols** this expression names, because a
    value copied out of a shared symbol is a coupling in exactly the way
    ``Get(a)`` is: ``a = edge; b = edge;`` under one ``prm edge`` is the format's
    other way of tying two cell edges, and the number arrives with the tie left
    behind either way. Collected here rather than re-matched off the expression
    by a caller, for the reason the flag travels with the value — a second
    reading of the same text is a second grammar, and the two drift.
    """
    from .topas_tof import _Eq

    scope = getters or {}
    expr = _GET.sub(
        lambda m: (f"({scope[m['name']]!r})" if m["name"] in scope else m["name"]),
        expr)
    if refs is not None:
        refs.update(n for n in _named(expr) if n in symbols)
    try:
        value = _Eq(expr, symbols)(math.nan)      # nan: an equation in D_spacing
    except (ValueError, ArithmeticError, RecursionError):
        return None
    return value if math.isfinite(value) else None


# --------------------------------------------------------------- one grammar

#: An equation, and the number TOPAS may have written after it:
#: ``x = 1/3;``, ``a = mlpa;``, ``= 1/4 + Fe1_1_dx;: 0.25```. The number is
#: **output**. A file asks for it by writing ``: 0``, and TOPAS puts the
#: equation's value there after the run (Technical Reference version 9, § 2.9;
#: version 6, § 2.5). TOPAS never reads it back, so the equation is the value
#: wherever this reader can evaluate it (:func:`_read_tail`). The write-back
#: backtick sits *after* that number, which is where a flag regex reading the
#: line a second time could not reach it.
_TAIL_EQUATION = re.compile(
    rf"\s*(?P<pre>{_FLAG})?(?:(?P<name>{_NAME})\s*)?(?P<post>{_FLAG})?"
    rf"=\s*(?P<expr>[^;\n]*);(?:\s*:\s*(?P<written>{_NUM})(?P<tick>`?))?")

#: A stated number: ``[flags] [name] [flags] <number>[`]``. The trailing
#: ``_esd`` and ``_LIMIT_*`` annotations need no stripping, because ``_`` ends
#: :data:`_NUM` — ``5.17632205e-006_3.88e-006_LIMIT_MIN_1e-015`` is one match.
_TAIL_VALUE = re.compile(
    rf"\s*(?P<pre>{_FLAG})?(?:(?P<name>{_NAME})\s+(?P<post>{_FLAG})?)?"
    rf"(?P<value>{_NUM})(?P<tick>`?)")

#: A1/A2/A3 are x/y/z, written as a macro because the axis letter does not
#: appear on the line at all. The flag sits *inside* the parenthesis, which is
#: the one place the flag grammar could not follow the value grammar.
_AXIS_MACROS = {
    axis: re.compile(rf"\b{macro}\(\s*(?P<pre>{_FLAG})?(?P<name>{_NAME})\s*,\s*"
                     rf"(?P<value>{_NUM})(?P<tick>`?)")
    for axis, macro in (("x", "A1"), ("y", "A2"), ("z", "A3"))}


@dataclass(frozen=True)
class _Read:
    """One scalar exactly as the file states it.

    ``value`` is None only where an equation could not be resolved — the caller
    is the only place that knows whether that is fatal. ``vary`` is the
    tri-state :func:`refined` returns. ``name`` is the parameter's own name
    where the file gave one, which is what makes the value a *declaration*
    another equation can reference. ``rest`` is the text after the number,
    where a ``min``/``max`` window sits.

    ``expr`` is the **equation this value was computed from**. It stays None
    where the file states a number, and where the value is the number TOPAS
    wrote after an equation this reader could not evaluate. It is what lets a
    caller ask *how* a number was arrived at rather than only what it is — the
    cell scan uses it to see that ``b`` came from ``Get(a)``, which is a coupling
    and not just a 5.128. Carried on the read rather than re-matched off the line
    because the line may state several keys, and re-matching would attribute one
    key's equation to another.
    """

    value: float | None
    vary: bool | None
    name: str | None = None
    rest: str = ""
    expr: str | None = None
    #: The file symbols the equation was resolved **through**, from
    #: :func:`_resolve`. Empty for the two non-equation forms, which reference
    #: nothing. Its use is the same as ``expr``'s — asking *how* a number was
    #: arrived at — one step further out: ``expr`` says the value came from an
    #: equation, this says which declared parameters that equation reached, and
    #: those are what carry a refine flag of their own.
    refs: tuple[str, ...] = ()
    #: Why the value may not be the one TOPAS uses, one sentence per cause;
    #: empty where nothing is in doubt. :func:`read_topas_inp` reports each as
    #: ``TOPAS_VALUE_UNSETTLED``.
    doubt: tuple[str, ...] = ()
    #: On a declaration, whether ``value`` is the number TOPAS wrote after the
    #: equation and not the equation's own.
    written: bool = False
    #: Where ``value`` is None, the equation as the file writes it, with any
    #: ``: 0`` after it, for a refusal to quote.
    statement: str = ""

    @property
    def asked(self) -> bool:
        """Whether a ``: 0`` stands after an equation that has no value here."""
        return bool(re.search(r";\s*:", self.statement))


class _Symbols(dict):
    """The declared values, as :func:`_read_tail` takes them, with what it needs
    to judge an equation's value and a list of what it could not settle.

    ``doubts`` maps a parameter to why its value may not be TOPAS's, and
    ``several`` holds the parameters the file gives more than one value, with
    every parameter computed from one (:func:`_declarations`). ``edited`` holds
    the parameters an ``existing_prm`` changes and this reader could not follow,
    which is in doubt even where a slot states the value. ``said`` collects
    the doubt of every slot read through this table, whichever reader asked: a
    slot of the peak profile lands on no phase, so walking the phases afterwards
    would miss it. A plain dict works in its place and collects nothing.

    ``unresolved`` is the declarations with no value and ``unread`` why each
    macro argument read through this table had none, by the argument's text:
    the profile and the radius are refused where they are used, after the read.
    ``macros`` is the macros the file defines (:func:`_macro_bodies`). No reader expands one, and :func:`_macro_cards` says
    which cards it states.
    """

    def __init__(self, reads: dict[str, _Read] | None = None,
                 several: frozenset[str] = frozenset(),
                 edited: frozenset[str] = frozenset(),
                 unresolved: dict[str, _Read] | None = None):
        super().__init__((n, r.value) for n, r in (reads or {}).items())
        self.doubts = {n: r.doubt for n, r in (reads or {}).items() if r.doubt}
        self.several = several
        self.edited = edited
        self.said: dict[str, None] = {}
        self.unresolved = unresolved or {}
        self.unread: dict[str, str] = {}
        self.macros: dict[tuple[str, int], str] = {}


def _say_doubt(names, symbols: dict[str, float]) -> None:
    """Add to ``symbols.said`` why the value of any of ``names`` may not be
    TOPAS's, for a value taken by name and not through :func:`_read_tail`."""
    if doubts := getattr(symbols, "doubts", None):
        for name in sorted(names):
            symbols.said.update(dict.fromkeys(doubts.get(name, ())))


def _flag(*tokens: str | None, named: str | None = None) -> bool | None:
    """The refine tri-state a set of flag tokens, a name and a write-back tick.

    ``!`` outranks everything: TOPAS writes the converged value back into a
    *held* parameter too, so a backtick beside a ``!`` is a write, not a claim
    that the parameter moved.

    **A name is itself the refine flag.** Technical Reference §2.1, *When is a
    parameter refined*, opens with the rule and gives all three spellings::

        A parameter is flagged for refinement by giving it a name.
            site Zr x 0 y 0 z 0 occ Zr+4 1 beq b1 0.5      ' b1 is refined
            site Zr x 0 y 0 z 0 occ Zr+4 1 beq !b1 0.5     ' ! holds it
            site Zr x 0 y 0 z 0 occ Zr+4 1 beq @ 0.5       ' @ refines it

    So ``beq b1 0.5`` is *not* a file that says nothing about b1 — it is a file
    that says b1 was free — and reading it as ``None`` made it arrive
    ``vary=False``. **3891 named-but-unflagged values across 89 archive files**
    were reported as unstated and built as held. That is this reader's own
    headline claim ("the refine flags are the payload, not the numbers")
    getting the payload backwards on the format's *primary* spelling, and no
    archive sweep could find it: a wrong `vary` raises nothing and changes no
    parsed number.

    ``named`` is passed only where the file states a **value** — ``[name]
    <number>`` and the ``A1(name, value)`` coordinate macro. It is deliberately
    *not* passed for the ``= expr;`` forms: §2.4 makes an equation a
    *constraint*, so a named equation is a dependent parameter rather than an
    independent refined one, and its write-back backtick already says whether
    it moved.

    A bare number with no name and no flag stays ``None`` rather than becoming
    ``False``. The reference calls it a constant, but the tri-state's caution is
    worth keeping at the one boundary where nothing was written: a caller can
    tell "the file did not flag this" from "the file held this", and
    ``rx.Parameter`` defaults it to fixed either way.
    """
    joined = "".join(t or "" for t in tokens)
    if "!" in joined:
        return False
    if "@" in joined or "`" in joined:
        return True
    return True if named else None


def _is_request(written: str | None) -> bool:
    """Whether the number after ``;:`` is the ``0`` that asks TOPAS for a value,
    and not one TOPAS wrote. TOPAS writes five decimals, so a value of zero
    comes back as ``0.00000`` (Technical Reference version 9, § 2.9 and the
    ``Round`` examples)."""
    return bool(written) and float(written) == 0.0 and not written.endswith("00000")


def _read_tail(tail: str, symbols: dict[str, float],
               getters: dict[str, float] | None = None) -> _Read | None:
    """The one grammar, applied to the text that follows a keyword.

    Two forms, both real: an equation, and a stated number. The third spelling —
    the ``A1(…)`` coordinate macro — is not a tail at all and is handled by
    :func:`_read`. Each form yields the value *and* its flag off a single match,
    which is what stops the two grammars drifting apart.

    **The equation is the value, and the number after ``;:`` is what TOPAS last
    wrote for it** (:data:`_TAIL_EQUATION`), so the equation wins wherever this
    reader can evaluate it. The written number stands in two cases. The reader
    cannot evaluate the equation. Or the equation names a parameter the file
    gives several values, as a ``local`` may have one per phase, and this
    reader's one table for the file cannot say which applies. A ``: 0`` nobody
    has run is a request and no result (:func:`_is_request`), so it never
    stands: the read has no value, as if nothing were written, and the caller
    refuses it (Yue, 2026-12-24: "Topas: refuse. Let the user remove/refactor it
    themselves").

    ``getters`` is passed through to :func:`_resolve` as the local scope a
    ``Get(...)`` in the equation form may name. A stated value names nothing.
    """
    if (m := _TAIL_EQUATION.match(tail)) and (m["written"] or m["expr"].strip()):
        expr = m["expr"].strip()
        refs: set[str] = set()
        value = _resolve(expr, symbols, getters, refs)
        vary = _flag(m["pre"], m["post"], m["tick"])
        doubts = getattr(symbols, "doubts", {})
        several = refs & getattr(symbols, "several", frozenset())
        written = None if _is_request(m["written"]) else m["written"]
        if written and (value is None or several):
            read = _Read(float(written), vary, m["name"], tail[m.end():])
        elif value is None:
            read = _Read(None, vary, m["name"], tail[m.end():], expr=expr,
                         refs=tuple(sorted(refs)),
                         statement=" ".join(m.group().split()))
        else:
            doubt = tuple(sorted({d for r in refs for d in doubts.get(r, ())}))
            read = _Read(value, vary, m["name"], tail[m.end():], expr=expr,
                         refs=tuple(sorted(refs)), doubt=doubt)
        if hasattr(symbols, "said"):
            symbols.said.update(dict.fromkeys(read.doubt))
        return read
    if m := _TAIL_VALUE.match(tail):
        # `beq b1 0.5` states the value and names the parameter, so an edit to
        # `b1` that was not applied is in doubt here as well.
        doubt = (getattr(symbols, "doubts", {}).get(m["name"], ())
                 if m["name"] in getattr(symbols, "edited", ()) else ())
        if doubt:
            symbols.said.update(dict.fromkeys(doubt))
        return _Read(float(m["value"]),
                     _flag(m["pre"], m["post"], m["tick"], named=m["name"]),
                     m["name"], tail[m.end():], doubt=doubt)
    return None


#: Every keyword the grammar allows *inside* a ``site``, and therefore every
#: token that can follow ``occ`` and bound its text. That boundary is what makes
#: an *absent* occupancy different from one whose value is the next keyword's:
#: ``occ Sr+2 beq 0.765`` is a full occupancy and a B of 0.765, and reading the
#: token after the species gave it occupancy 0.765.
#:
#: The list is the technical reference's own (``Tstr_details``), not a set
#: collected from files, because a name that is missing here is a *silently
#: wrong occupancy* and the archive cannot enumerate what it happens not to
#: contain. The grammar states::
#:
#:     [site $site [x E] [y E] [z E]]...
#:       [occ $atom E [beq E] [scale_occ E]]...
#:       [num_posns #] [rand_xyz !E] [inter !E #]
#:       [[adps] | [[u11 E] [u22 E] [u33 E] [u12 E] [u13 E] [u23 E]]]
#:       Tmin_max_r                       ' min_r, max_r
#:       [adps_scale E]
#:       [mlx E] [mly E] [mlz E] [mg E]
#:       [mag_only] [co #] [g !N] [q E] [s E] [track !E] [layer $layer]
#:
#: Thirteen of those were missing before this round. None of them misreads a
#: file in the 606-file archive — every site there states its occupancy — so
#: this is latent cover, closed from the specification rather than from a
#: failure. ``vcocc`` is kept though the reference's table does not name it: it
#: was already here, and a spurious terminator can only end an occupancy early,
#: never lengthen one. ``site`` itself terminates because the next site's token
#: bounds this one.
#: ``adps`` is the one child the archive spells in two cases (``ADPs``/``adps``),
#: so it carries a scoped case-insensitive flag rather than two entries — the
#: same spelling :data:`_ADPS_KW` already reads. Longest first, so ``\b`` never
#: truncates ``adps_scale`` to ``adps`` or ``min_r`` to ``min``.
_SITE_CHILDREN = ("beq", "scale_occ", "num_posns", "rand_xyz", "inter",
                  "(?i:adps_scale)", "(?i:adps)", "min_r", "max_r",
                  "mlx", "mly", "mlz", "mg", "mag_only",
                  "co", "g", "q", "s", "track", "layer",
                  "vcocc", "site", r"u\d\d")
_SITE_KEYWORDS = r"\b(?:" + "|".join(
    sorted(_SITE_CHILDREN, key=len, reverse=True)) + r")\b"

#: The six anisotropic displacement components TOPAS writes, in the order
#: :meth:`rietx.AnisoU.from_values` expects. TOPAS's ``u_ij`` are U^ij in Å² —
#: the CIF ``_atom_site_aniso_U_ij`` convention, crystal frame — the same
#: numbers rietx's :class:`~rietx.AnisoU` holds, so no 8π² conversion (a
#: NaCl u11 = 0.013 is B_eq = 8π²·0.013 = 1.026, not 0.013).
#:
#: That magnitude is *corroboration*, and it is all there is: unlike the scale
#: convention beside it, this one is **not measured against TOPAS's own
#: output**, which ``io/CLAUDE.md`` asks for first. The row in
#: ``tests/data/README.md`` says so and says what would settle it — the claim
#: names the state of its own evidence rather than reading as established.
_ADP_KEYS = ("u11", "u22", "u33", "u12", "u13", "u23")

#: The site's magnetic keywords, in the order :class:`~rietx.Moment` stores
#: them plus the Landé factor last (WP-1328).  ``mlx``/``mly``/``mlz`` are
#: fractional-basis components, converted to crystal-axis μ_B by
#: :func:`to_structure` — see :attr:`TopasSite.moment` for what that rests
#: on — and ``mg`` is the g the ⟨j₂⟩ term of a 4f form factor
#: needs (``crystallography.magnetic.form_factor.resolve_g``).
_MOMENT_KEYS = ("mlx", "mly", "mlz", "mg")

#: The three components of :data:`_MOMENT_KEYS`, without the g.
_MOMENT_COMPONENT_KEYS = _MOMENT_KEYS[:3]

#: Any anisotropic component marks a site anisotropic — with or without the
#: ``adps`` keyword, which introduces the tensor but carries no value itself.
_ADP_TOKEN = re.compile(r"\bu(?:11|22|33|12|13|23)\b")

#: The ``ADPs`` keyword, in any case the archive spells it. ``ADPs_Keep_PD``
#: does not match — the ``_`` is a word character, so ``\b`` refuses it.
_ADPS_KW = re.compile(r"\badps\b", re.I)

#: The archive's live anisotropic spelling: a six-slot positional brace block,
#: ``ADPs { u11 u22 u33 u12 u13 u23 }``, each slot any spelling of the one
#: grammar (named, flagged, equation, written number). The slot order is an
#: archive-evidenced **specification fact** (`io/CLAUDE.md`'s rule 2):
#: `archive file 2:187` names its slots ``Ho1_u11 … Ho1_u23`` in exactly that
#: order, and `archive file 3:73` names slots 1, 2, 3 and 6
#: ``u11Se``/``u22Se``/``u33Se``/``u23Se`` with the two zeros in the
#: ``u12``/``u13`` positions.
_ADPS_BRACE = re.compile(r"\badps\b\s*\{([^}]*)\}", re.I)

#: An ``_esd``/``_LIMIT_*`` annotation attached to the previous value with no
#: whitespace — ``0.01835`_0.00053`` — which sequential slot reading must skip.
#: Anchored (used with ``.match``), so a *name* after whitespace never matches.
_ADP_ANNOTATION = re.compile(r"_[^\s;{}]*")

#: A ``min``/``max`` window between slots — ``min 0.0001 max=0.1;`` — the
#: author's search box, inert on rietx's AnisoU components (the schema refines
#: tensor patterns, not boxes), so it is skipped rather than carried.
_ADP_WINDOW = re.compile(rf"\s*\b(?:min|max)\b\s*(?:=[^;\n]*;|{_NUM})")


def _adps_slots(inner: str, symbols: dict[str, float] | None = None
                ) -> tuple[list[str], list[_Read], str]:
    """The slots of an ``ADPs { … }`` block in order: the text each starts at,
    what each reads as, and what follows the sixth or did not read."""
    tails: list[str] = []
    reads: list[_Read] = []
    text = inner
    while True:
        while m := _ADP_ANNOTATION.match(text) or _ADP_WINDOW.match(text):
            text = text[m.end():]
        if len(reads) == 6 or (read := _read_tail(text, symbols or {})) is None:
            return tails, reads, text
        tails.append(text)
        reads.append(read)
        text = read.rest


def _read_adps_slots(inner: str, symbols: dict[str, float]) -> list[_Read] | None:
    """The six slot reads of an ``ADPs { … }`` block, in slot order, or None
    where the block does not read as exactly six values of the one grammar."""
    _, reads, rest = _adps_slots(inner, symbols)
    return reads if len(reads) == 6 and not rest.strip() else None


def _read(name: str, text: str, symbols: dict[str, float] | None = None,
          getters: dict[str, float] | None = None, *,
          mask: str | None = None) -> _Read | None:
    """What ``text`` states for the keyword ``name``, value and flag together.

    The keyword is looked for in ``mask``, :func:`_masked` of ``text`` (made
    here where the caller holds none), and its value is read off ``text`` at the
    same offset. A name inside an equation is therefore never the keyword it is
    spelled like: ``x = y -0.05;`` states no ``y``.

    Two keywords are not simply "name then value" and both are handled here
    rather than by a second grammar:

    * ``x``/``y``/``z`` may be written as the ``A1(…)``/``A2(…)``/``A3(…)``
      macro, whose flag is inside the parenthesis.
    * ``occ``'s next token is a **species**, not a parameter name. The grammar
      has one name slot and on an ``occ`` line the species consumes it, so
      ``occ Ca @ 0.6`` used to work by accident while ``occ Ca+2 @ 0.6`` and
      ``occ Ca !n 0.6`` both lost their flag — 38 real site lines, including a
      Si/Ge solid solution deliberately held at 0.8/0.2. Widening
      :data:`_NAME` to admit ``+``/``-`` is not the fix: it is load-bearing
      everywhere else, and a held-by-default occupancy cannot be told from a
      held-by-file one.

    ``getters`` is the local scope a ``Get(...)`` in this keyword's value may
    name, passed straight through to :func:`_read_tail`.
    """
    symbols = symbols or {}
    mask = _masked(text) if mask is None else mask
    if (macro := _AXIS_MACROS.get(name)) and (m := macro.search(text)):
        return _Read(float(m["value"]),
                     _flag(m["pre"], m["tick"], named=m["name"]), m["name"],
                     text[m.end():])
    if name == "occ":
        return next((read for _, read, _ in _site_occupancies(text, symbols, mask)
                     if read is not None), None)
    for m in re.finditer(rf"\b{re.escape(name)}\b", mask):
        if (read := _read_tail(text[m.end():], symbols, getters)) is not None:
            return read
    return None


#: What ends an occupancy that states no value: the **next ``occ``**, a site
#: keyword, or a line opening with a keyword of the phase. ``occ Al+3 0.9 occ
#: Cr+3 0.1`` is two pairs, and ``occ Ni`` above a line ``scale 0.02`` is a full
#: occupancy and a scale.
_AFTER_OCC = r"(?:\b(?:occ|x|y|z|min|max)\b|" + _SITE_KEYWORDS + ")"
_OCC_TERMINATOR = re.compile(
    _AFTER_OCC + r"|(?m:^)[ \t]*(?:"
    + "|".join(sorted(map(re.escape, _coverage.PHASE_SCOPE), key=len, reverse=True))
    + r")\b")


def _site_occupancies(text: str, symbols: dict[str, float],
                      mask: str | None = None
                      ) -> list[tuple[str, "_Read | None", bool | str]]:
    """Every ``(species, value-read, stated)`` the ``occ`` tokens of a site
    segment state, in file order (WP-1118, findings 2 and 3).

    A mixed site is written either as two ``site`` lines sharing a label or as
    **one** line carrying several ``occ`` tokens — ``occ Al+3 0.9 occ Cr+3 0.1``.
    The predecessor read the species off the *first* ``\\bocc\\b`` match and the
    value off a *separate* walk that returned the first tail to parse, so three
    things went wrong at once: every species after the first was dropped, and
    ``occ Al+3 occ Cr+3 0.1`` gave **Al** the 0.1 that is Cr's (species from
    match one, value from match two). Here each ``occ`` token is read **once**:
    its species is the token immediately after it, and its value travels with
    that same species, bounded by the next ``occ`` or site keyword so one pair's
    value can never be read off the next. The bound is looked for in ``mask``,
    so a parameter called ``q`` or ``s`` in an equation does not end it. A flag
    is followed by a value and never by a keyword, so ``occ Ni @ q 0.5`` is read
    whole.

    A read of ``None`` is a token with no value: ``occ Al+3`` with nothing after
    is the format's own 1.0 default, established in round two. ``stated`` then
    says whether something stands in the value's place (:func:`_occupancy_stated`):
    True, which the site loop refuses, False, or a sentence where that cannot be
    told, which takes the default and is said. An equation with no value here
    (``occ Na+1 =mystery;``) is a read whose value is ``None``, which the site
    loop refuses rather than defaulting (finding 4).
    """
    mask = _masked(text) if mask is None else mask
    out: list[tuple[str, "_Read | None", bool | str]] = []
    for m in re.finditer(r"\bocc\b", mask):
        if not (species := re.match(r"\s*(\S+)", text[m.end():])):
            continue
        start = m.end() + species.end()
        flag = re.match(rf"\s*{_FLAG}", text[start:])
        end = _OCC_TERMINATOR.search(mask, start)
        if flag and not (end and end.group() in _SITE_READS
                         and not text[start + flag.end():end.start()].strip()):
            end = None
        rest = text[start:end.start() if end else len(text)]
        stated = _occupancy_stated(rest, symbols)
        word = end.group() if end else ""
        if flag and end:
            stated = True               # `@ beq 0.4`: the 0.4 is the `beq`'s
        elif word in symbols and not rest.strip() and "\n" not in rest:
            # A keyword of the site takes a value, so one that stands alone is
            # the parameter. `mag_only` takes none.
            if re.match(rf"\s*(?:\n|\Z|{_SITE_KEYWORDS})", text[end.end():]):
                stated = word != "mag_only"
            elif re.match(rf"\s*{_FLAG}?=|\s+{_FLAG}?{_NUM}", text[end.end():]):
                stated = (f"can be read two ways, as an occupancy of "
                          f"{species.group(1)} named {word} or as the site's keyword "
                          f"{word}, so the occupancy was read as 1.0")
        out.append((species.group(1), _read_tail(rest, symbols), stated))
    return out


#: The keywords of a site whose value this reader takes, so that a number after
#: one is never an occupancy as well.
_SITE_READS = frozenset({"x", "y", "z", "min", "max", "beq", "occ", "site", "mlx", "mly", "mlz", *_ADP_KEYS})


def _occupancy_stated(rest: str, symbols: dict[str, float]) -> bool | str:
    """Whether ``rest``, the text between a species and the next card, holds an
    occupancy in no form :func:`_read_tail` takes.

    True for an equation with no ``;``, a declared parameter or a macro with no
    number, and a call nothing here knows, each also after a name
    (``occ Na+1 n Half(1)``). False for nothing, a keyword, and a macro that
    states something else: a standard one (``Keep_Atom_Within_Box``), or one of
    the file's whose body opens with a card. Text on a later line may belong to
    the phase, so only a macro of the file's, whose body tells, or a bare ``=``
    counts there. A sentence for a name nothing declares, which states no number:
    ``occ Na+1 !n``, how three archive files write one.
    """
    macros = getattr(symbols, "macros", {})
    known = (_coverage.MACROS | _coverage.MODEL_FREE_MACROS | _READ_MACROS
             | _coverage.PHASE_SCOPE | {*_CELL_MACROS, *_DECLARING_KEYWORDS})
    word = re.compile(rf"\s*{_FLAG}?({_NAME})\s*(\()?")

    def is_value(text: str, chain: tuple[str, ...] = ()) -> bool | None:
        """Whether ``text`` opens with a value, or None for a name that is
        neither known nor declared, alone or first in a macro's body."""
        if not (m := word.match(text)):
            return bool(re.match(rf"\s*{_FLAG}?(?:=|{_NUM})", text))
        name = m[1]
        if name in chain or re.fullmatch(_SITE_KEYWORDS, name):
            return False
        if (body := _macro_called(macros, text, m.start(1), name)) is not None:
            return is_value(body, (*chain, name))
        if (name in known or name.rstrip("_") in known or name in _BARE_MACROS
                or _RUN_LEVEL_CALL.fullmatch(name)):
            return False
        if m[2] or name in symbols or name in getattr(symbols, "unresolved", {}):
            return True
        return None

    line, _, below = rest.partition("\n")
    if not line.strip():
        m = word.match(below)
        return bool(re.match(r"\s*=", below) or m and is_value(below) and
                    _macro_called(macros, below, m.start(1), m[1]) is not None)
    stated = is_value(line)
    if stated is None:
        m = word.match(line)
        if _macro_called(macros, line, m.start(1), m[1]) is not None:
            return (f"may state an occupancy in `{m[1]}`, a macro this reader does "
                    f"not expand, and it was read as 1.0")
        after = line[m.end(1):]
        if re.match(rf"\s*{_FLAG}?=", after) or after.strip() and is_value(after):
            return True
        return "gives the occupancy a name and no number, so it was read as 1.0"
    if not stated and re.match(rf"\s*{_FLAG}", line) and not word.match(line):
        return "refines an occupancy it states no number for, so it was read as 1.0"
    return stated


def refined(name: str, text: str) -> bool | None:
    """Was this parameter free in the refinement the file records?

    **The refine flags are the payload, not the numbers** (WP-1118): a control
    file says which parameters were free, which were held and what was
    excluded, and that is the part a person cannot reconstruct from a CIF plus
    a pattern. It is also the part that decides whether a cross-code comparison
    means anything — DESIGN.md's v0.2 lesson, that a guessed protocol gave
    Rwp 16 % and +390 ppm on fluorapatite against 9.73 % for the mirrored one.

    Three signals, in decreasing order of authority:

    * ``!`` before the value or its name — explicitly **held**.
    * ``@`` before either — explicitly **refined**.
    * a trailing backtick — TOPAS wrote this value back after refining it, so
      it was free. Its *absence* is the inference WP-1110's agent round named
      as the hardest single thing about transcribing an ``.inp`` by hand.

    None means the file says nothing either way, which is not the same as
    "fixed" and is why this is a tri-state rather than a bool.

    Read off the **same match as the value**, through :func:`_read`, rather
    than by a second regex over the line: the value grammar was unified before
    the flag grammar was, and wherever the two disagreed — the ``A1(@xO3, …)``
    macro, a backtick after a ``;:`` tail, any ``occ`` with a species — the
    flag came back None, which ``rx.Parameter`` then defaults to
    ``vary=False``. The tri-state collapsed to "held" at the one boundary
    where the file had been explicit.
    """
    read = _read(name, text)
    return read.vary if read else None


# -------------------------------------------------------- symbol declarations

#: The keywords this reader reads a value for, and therefore the only places a
#: **name slot** can sit. ``x ph1_O1_x 0.29935`` declares ``ph1_O1_x``, which
#: ``y = ph1_O1_x;`` two tokens later references; refusing that cost 14 of the
#: 606 archive files, the tier-1 references among them. ``prm`` and
#: ``local`` are TOPAS's explicit declarations.
#:
#: The *keyword* slot is never a declaration, and that is the whole narrowing:
#: the predecessor swept every ``<name> <number>`` pair in the file, which on a
#: realistic 30-line file bound 21 symbols including ``beq``, ``bkg``, ``gof``,
#: ``min``, ``max``, ``r_wp``, ``x``, ``y``, ``z``. Nothing raises when one is
#: substituted into an equation — ``_resolve`` returns a plausible number — and
#: the first match won, so a real ``prm x 0.9999`` lost to an earlier site's
#: ``x 0.1111``.
_DECLARING_KEYWORDS = ("prm", "local", "a", "b", "c", "al", "be", "ga",
                       "x", "y", "z", "beq", "occ", "scale", "weight_percent",
                       "la", "lo", *_ADP_KEYS, *_MOMENT_KEYS)

_DECLARATION = re.compile(rf"\b(?P<kw>{'|'.join(_DECLARING_KEYWORDS)})\b")

#: A macro's *named* argument is a declaration too — ``CS_L(csl1, 210.4)`` names
#: a crystallite size an equation elsewhere may reach, and ``Cubic_(lpa …)``
#: names a lattice parameter. Comma- or space-separated, because TOPAS writes
#: both, and bounded by the separator so a nameless argument cannot be read as
#: a name.
_DECLARED_ARG = re.compile(
    rf"[(,]\s*(?:{_FLAG})?(?P<name>{_NAME})\s*[,\s]\s*(?:{_FLAG})?"
    rf"(?P<value>{_NUM})")


def symbol_table(text: str) -> dict[str, float]:
    """Every parameter the file **declares**, by name.

    Needed because a coordinate equation routinely *references another
    parameter* rather than being self-contained: ``y = ph1_O1_x;`` is how a
    tetragonal oxygen site says y is tied to x. Refusing those cost 14 of the
    606 archive files, so the reference is resolved instead — and an
    unresolvable one still returns None and still raises, because inventing a
    coordinate is the one outcome worse than refusing to read the file.

    A *declaration*, never any ``<name> <number>`` pair: see
    :data:`_DECLARING_KEYWORDS` for what that bought and what it cost.

    The values half of :func:`_symbol_reads`, kept as its own name because it is
    what every resolver takes and what the tests read.
    """
    return {name: read.value for name, read in _symbol_reads(text).items()}


def _symbol_reads(text: str, unplaced: dict[str, str] | None = None
                  ) -> dict[str, _Read]:
    """:func:`symbol_table`'s single pass, keeping the whole read.

    The flag is on it because **a declared parameter carries a refine state and
    a value that copies it does not** — ``prm edge @ 5.0`` with ``a = edge;``
    refines the cell edge, and reading only the number made that file
    byte-identical to one declaring a constant. This module's own rule is that
    the flag travels *with* the value through one grammar, and re-reading the
    declaration for its flag alone would be the second grammar that rule exists
    to prevent, so the whole :class:`_Read` is kept and the callers take the
    half they need.
    """
    return _declarations(text, unplaced)[0]


#: ``existing_prm`` and the parameter it names. The operator and the equation
#: are matched from where this ends (:data:`_EDIT_BODY`), so a statement that
#: does not parse is still met and still named.
_EDIT = re.compile(rf"\bexisting_prm\s+(?P<name>{_NAME})")
_EDIT_BODY = re.compile(r"\s*(?P<op>[-+*/^]?)=(?P<expr>[^;\n]+);")


def _edits(text: str) -> list[tuple[str, str, str | None, str, bool]]:
    """Every ``existing_prm`` of ``text`` in file order: the parameter, the
    operator (``""`` for ``=``), the equation (None where the statement does not
    parse), the statement as written, and whether it stands outside every
    brace. A brace is a loop or a condition, so what is inside one may run
    several times or not at all."""
    out = []
    depth = reached = 0
    located = _outside_equations(text)
    for m in _EDIT.finditer(located):
        depth += (located.count("{", reached, m.start())
                  - located.count("}", reached, m.start()))
        reached = m.start()
        body = _EDIT_BODY.match(text, m.end())
        end = body.end() if body else (text.find("\n", m.end()) + 1 or len(text))
        out.append((m["name"], body["op"] if body else "",
                    body["expr"].strip() if body else None,
                    " ".join(text[m.start():end].split()), depth <= 0))
    return out


def _macro_bodies(live: str) -> dict[tuple[str, int], str]:
    """``{(name, number of arguments): body}`` for each macro ``live`` defines,
    its arguments 0 there: TOPAS puts text in their place, so an argument called
    ``a`` is no edge. Macros may share a name and differ in the count."""
    out: dict[tuple[str, int], str] = {}
    for m in _MACRO_DEF.finditer(live):
        head = re.match(r"macro\s*(\w*)\s*(?:\(([^)]*)\))?", m.group())
        given = re.findall(_NAME, head[2] or "")
        if head[1]:
            out[head[1], len(given)] = _with_arguments(
                _brace_body(live, m.end() - 1), dict.fromkeys(given, "0"))
    return out


def _with_arguments(body: str, given: dict[str, str]) -> str:
    """A macro's ``body`` with the text of each argument of ``given`` in its
    place, and apart from a factor before it: ``2s`` is ``2 1.5``, not ``21.5``."""
    return _EQUATION_NAME.sub(
        lambda m: m.group() if m.group() not in given else
        " " * (body[m.start() - 1:m.start()] in tuple("0123456789."))
        + given[m.group()], body)


def _macro_called(table: dict, text: str, at: int, name: str):
    """The entry of ``table``, keyed as :func:`_macro_bodies`, for ``name``
    standing at ``text[at:]``, or None: a macro that takes arguments is called
    only with them, so the boron of ``occ B 1`` is no ``macro B(v)``."""
    opens = re.match(r"[ \t]*\(", text[at + len(name):])
    if not opens:
        return table.get((name, 0))
    args = _call_args(text, at + len(name) + opens.end() - 1) or []
    return table.get((name, 0 if args == [""] else len(args)), table.get((name, 0)))


#: The cards a macro may state for a site and for a phase, which this reader
#: would then take for left out.
_SITE_CARDS = ("x", "y", "z", "beq", "occ", "ADPs", "mlx", "mly", "mlz", "mg")
_PHASE_CARDS = ("a", "b", "c", "al", "be", "ga", "scale", "site")


def _macro_cards(macros: dict[tuple[str, int], str]) -> dict[tuple[str, int], frozenset[str]]:
    """The cards each macro states for the block it is called in, itself or
    through another it calls, and ``str`` where it opens a phase of its own."""
    opener = re.compile(rf"\b(?:{'|'.join(_BLOCK_OPENERS)})\b")
    names = {name for name, _ in macros}
    cards: dict[tuple[str, int], set[str]] = {}
    calls: dict[tuple[str, int], tuple[set, set]] = {}
    for key, body in macros.items():
        text, mask, cell = _unquoted(body), _masked(body), _cell_search_text(body)
        # what follows a block opener belongs to that block
        end = found.start() if (found := opener.search(mask)) else len(body)
        cards[key] = {k for k in {*_SITE_CARDS, *_PHASE_CARDS} if re.search(
            rf"(?i:\badps\b)|{_ADP_TOKEN.pattern}" if k == "ADPs" else rf"\b{k}\b",
            (cell if k in _CELL_KEYS else mask)[:end])}
        for name, macro in _CELL_MACROS.items():
            if (name, len(macro.slots)) not in macros and re.search(
                    rf"\b{name}_?\(", text[:end]):
                cards[key].update(macro.angles, *macro.slots)
        if re.search(r"\bstr\b", mask) or re.search(r"\bSTR\(", text):
            cards[key].add("str")
        inner = {(called, m.start()) for m in _EQUATION_NAME.finditer(text)
                 if m.group() in names and m.group() != key[0]
                 for called in macros if called[0] == m.group()
                 and _macro_called({called: True}, text, m.start(), m.group())}
        calls[key] = ({c for c, at in inner if at < end}, {c for c, _ in inner})

    def grown(key) -> set[str]:
        inside, anywhere = calls[key]
        return cards[key].union(*(cards[c] - {"str"} for c in inside),
                                *(cards[c] & {"str"} for c in anywhere))
    while any(grown(key) - cards[key] for key in cards):
        for key in cards:
            cards[key] = grown(key)
    # the cards beside a `site` are that site's, and not the caller's
    return {key: frozenset(found - set(_SITE_CARDS) if "site" in found else found)
            for key, found in cards.items() if found}


def _unplaced_edits(active: str, stripped: str) -> dict[str, str]:
    """The parameters edited where this reader cannot say what the edit does,
    each with the statement and why: inside a brace of ``active`` (the text
    before its loops are expanded, since a loop runs its edit once per pattern),
    or in the body of a macro ``active`` uses, itself or through another. The
    name edited may be the macro's own argument, so each call is read with its
    arguments in place."""
    out = {name: f"`{statement}` stands inside a loop or a condition"
           for name, _, _, statement, placed in _edits(active) if not placed}
    if "existing_prm" not in stripped:
        return out
    macros = []                     # (name, its parameters, its body)
    for m in _MACRO_DEF.finditer(stripped):
        head = re.match(r"macro\s*(\w*)\s*(?:\(([^)]*)\))?", m.group())
        if head[1]:
            macros.append((head[1], re.findall(_NAME, head[2] or ""),
                           _brace_body(stripped, m.end() - 1)))
    # Only a macro that edits, or calls one that does, is followed.
    editing: set[str] = set()
    while grown := {n for n, _, body in macros if n not in editing and (
            _EDIT.search(body) or _named(body) & editing)}:
        editing |= grown

    def follow(text: str, chain: tuple[str, ...]) -> None:
        for macro, params, body in macros:
            if macro not in editing or macro in chain:
                continue
            # one expansion per distinct call
            calls = {tuple(_call_args(text, m.end() - 1) or ()) if m[1] else ()
                     for m in re.finditer(rf"\b{macro}\b(\s*\()?", text)}
            for args in sorted(calls):
                given = {p: a.lstrip("!@ \t") for p, a in zip(params, args)}
                inner = _with_arguments(body, given)
                for name, _, _, statement, _ in _edits(inner):
                    out.setdefault(name, f"`{statement}` stands in the macro "
                                         f"{macro}, whose body is not expanded")
                follow(inner, (*chain, macro))

    follow(active, ())
    return out


@dataclass
class _Declared:
    """One parameter as declared, before any equation is evaluated."""

    read: _Read                  # `value` for a number, `expr` for an equation
    written: str | None = None   # the number after `;:`
    statement: str = ""          # the equation as written, to quote


def _declarations(text: str, unplaced: dict[str, str] | None = None,
                  outer: tuple[dict[str, _Read], _Symbols] | None = None
                  ) -> tuple[dict[str, _Read], dict[str, _Read], _Symbols]:
    """Every declaration in ``text``: ``(resolved, unresolved, symbols)``.

    Two forms bind a value: a stated number (``prm k 2.0``) and an **equation**
    (``prm uA = 0.006*k;``). Equations are evaluated against everything bound,
    repeatedly, because the Technical Reference says "Equations in general are
    not evaluated sequentially" (version 9, § 2.10; version 6, § 2.6 p. 12), so
    ``prm a2 = 2 a1;`` above ``prm a1 = 3;`` is a legal file. The number after an
    equation (``; : 0.012``) is what TOPAS last wrote there, and it is bound only
    where the equation cannot be evaluated or rests on a parameter with several
    values, as in :func:`_read_tail`. A ``: 0`` binds nothing.

    **``existing_prm`` edits are applied in file order** (version 9, § 2.11;
    version 6, § 2.7): "Evaluated sequentially and allows for the modification
    of an existing prm/local parameters", with ``=``, ``+=``, ``-=``, ``*=``,
    ``/=`` and ``^=``. The reference's own example turns 1 into 6 in three of
    them. Each edit is folded into the parameter's equation, so an equation
    elsewhere sees the edited value whatever its place in the file, and an
    edit over a refined parameter keeps the coupling. An edit is left out where
    the reference does not say what it gives (:func:`_unapplied_edits`). The
    parameter then keeps its declared value and says so in ``doubt``.

    An equation over names is a *dependent* parameter (§2.6), so its read keeps
    the equation as ``expr`` and the flag its own spelling states — none, for
    ``prm uA = …;`` — and ``refs`` holds **every** declared parameter the
    equation reaches, transitively: ``u = f*k`` over ``f = 4.8e-5*(T + 273.15)``
    reaches ``f``, ``k`` and ``T``. Those are what carry a refine state, and a
    value resolved through ``u`` inherits the state of the chain, not of ``u``.
    A declaration bound to its written number keeps its equation and ``refs``
    too, for the same reason.

    ``unresolved`` holds the equation declarations that never resolve — over a
    name nothing declares, in a cycle (``prm a = b; prm b = a;``), or over
    something :func:`_resolve` does not evaluate. They bind nothing, so a slot
    naming one still refuses; they are kept so the refusal can say why
    (:func:`_why_unresolved`). ``symbols`` is the resolved values as every
    resolver takes them (:class:`_Symbols`).

    Where ``text`` is one dataset of the file, ``outer`` is the file's own reads
    and symbols. A name ``text`` does not declare has its value there, and is not
    returned.
    """
    declared: dict[str, _Declared] = {}
    #: every distinct value or equation the file gives a name, to tell a
    #: parameter with several values from one stated several times
    spelled: dict[str, set] = {}
    foreign: set[str] = set()       # named by a keyword that is not prm/local
    # Located outside every equation and string, and read off the text itself.
    located = _outside_equations(text)
    slots = [(m["kw"], text[m.end():]) for m in _DECLARATION.finditer(located)]
    # The brace form of a tensor names its slots by place, with no keyword.
    slots += [("adps", tail) for m in _ADPS_BRACE.finditer(located)
              for tail in _adps_slots(text[m.start(1):m.end(1)])[0]]
    for kw, tail in slots:
        if kw == "occ":
            # `occ La 1.` puts the *species* where the name slot is, so the old
            # sweep bound `La` to 1.0 and a `prm La` would silently have got
            # lanthanum's occupancy. Read past the species, as `_read` does.
            if not (species := re.match(r"\s*\S+", tail)):
                continue
            tail = tail[species.end():]
            if re.match(rf"\s*{_AFTER_OCC}", tail):
                continue            # `occ Ni beq 0.4` declares no `beq`
        eq = _TAIL_EQUATION.match(tail)
        if eq and (eq["written"] or eq["expr"].strip()):
            one = _Declared(
                _Read(None, _flag(eq["pre"], eq["post"], eq["tick"]), eq["name"],
                      tail[eq.end():], expr=eq["expr"].strip()),
                eq["written"], " ".join(eq.group().split()))
        elif read := _read_tail(tail, {}):
            one = _Declared(read)
        else:
            continue
        if not (name := one.read.name):
            continue
        spelled.setdefault(name, set()).add(
            one.read.value if one.read.expr is None else one.read.expr)
        if kw not in ("prm", "local"):
            foreign.add(name)
        # A stated number outranks an equation of the same name, and the first
        # of either is the one kept.
        if name not in declared or (declared[name].read.expr is not None
                                    and one.read.expr is None):
            declared[name] = one
    for m in _DECLARED_ARG.finditer(located):
        # A macro's named argument states a value and may carry a flag with it,
        # which `_DECLARED_ARG` captures as part of the same match rather than
        # by a second look at the text. It binds only a name nothing declares.
        if m["name"] not in declared:
            foreign.add(m["name"])
            declared[m["name"]] = _Declared(_Read(
                float(m["value"]), _flag(named=m["name"]), m["name"]))
    several = {name for name, seen in spelled.items() if len(seen) > 1}
    file_reads, file_symbols = outer or ({}, _Symbols())
    beyond = {n: r for n, r in file_reads.items() if n not in declared}
    known = {**{n: _Declared(r) for n, r in beyond.items()}, **declared}
    edits = [e for e in _edits(text) if e[0] in known]
    left_out = {name: why for name, why in _unapplied_edits(
        edits, known, several, foreign, unplaced or {}).items() if name in declared}
    edits = [e for e in edits if e[0] in declared]
    while True:
        applied = _with_edits(declared, [e for e in edits if e[0] not in left_out],
                              known)
        out, pending, unsure = _settled(
            applied,
            several | left_out.keys() | (file_symbols.several & beyond.keys()),
            {n: r.value for n, r in beyond.items()})
        laws = _over_reflections({n: r.expr for n, r in
                                  {**beyond, **out, **pending}.items() if r.expr},
                                 frozenset(("D_spacing",)))
        # An edited parameter whose equation does not evaluate goes back to
        # what was declared: refusing the file is not this function's choice.
        # One over `D_spacing` has no value to give, and its edit stands.
        failed = {name: f"`{statement}` holds an equation this reader does not "
                        f"evaluate"
                  for name, _, _, statement, _ in edits
                  if name not in left_out and name not in out and name not in laws}
        if not failed:
            break
        left_out.update(failed)
    own: dict[str, str] = {}        # why a name's own value may not be TOPAS's
    for name, why in left_out.items():
        if name in out or name in laws:
            read_as = (f"`= {(out.get(name) or pending[name]).expr};`"
                       if name in laws else repr(out[name].value))
            own[name] = (f"{why}, so the edit was not applied and {name} was "
                         f"read as {read_as}")
    for name in several - set(own):
        read_as = (f"`= {(out.get(name) or pending[name]).expr};`, a law no one "
                   f"number stands for, so give each of them a name of its own"
                   if name in laws else repr(out[name].value) if name in out else "")
        own[name] = (f"{name} has more than one value in the file, as a "
                     f"`local` may have one per phase, and every equation naming "
                     f"it was read with {read_as}" if read_as else "")
    # What each equation reaches, once every value is known. Direct first,
    # then closed over the table, so a chain of any depth names its roots.
    reads = {**beyond, **out}
    values = {name: read.value for name, read in reads.items()}
    direct: dict[str, set[str]] = {n: set(r.refs) & reads.keys()
                                   for n, r in beyond.items()}
    for name, read in out.items():
        if read.expr is not None:
            refs: set[str] = set()
            _resolve(read.expr, values, refs=refs)
            direct[name] = refs - {name}

    def closure(name: str, follow) -> set[str]:
        reach, stack = set(), list(direct.get(name, ()))
        while stack:
            if (r := stack.pop()) in reach or r == name:
                continue
            reach.add(r)
            if follow(r):
                stack.extend(direct.get(r, ()))
        return reach

    for name, read in list(out.items()):
        reach = closure(name, lambda r: True)
        # A value TOPAS wrote rests on nothing this reader computed, so the
        # doubt of what its equation names stops there.
        computed = (set() if read.written else
                    closure(name, lambda r: not reads[r].written))
        doubt = tuple(sorted(
            {own[r] for r in {name, *computed} if own.get(r)}
            | {d for r in computed & beyond.keys() for d in beyond[r].doubt}))
        if reach or doubt:
            out[name] = replace(read, refs=tuple(sorted(reach)), doubt=doubt)
    symbols = _Symbols(out, frozenset(unsure), frozenset(left_out), pending)
    # an equation over a reflection binds no value and may be in doubt all the same
    symbols.doubts.update({n: (why,) for n, why in own.items()
                           if why and n not in out})
    return out, pending, symbols


def _named(expr: str) -> set[str]:
    """The names an equation holds, its functions' among them."""
    return {m["name"] for m in _name_matches(expr)}


def _named_or_called(expr: str, table) -> set[str]:
    """:func:`_named`, with a call ``M(3)`` of a macro ``table`` holds as ``M(``."""
    return {call if (call := m["name"] + "(") in table
            and expr[m.end():].lstrip().startswith("(") else m["name"]
            for m in _name_matches(expr)}


def _name_matches(expr: str) -> list[re.Match]:
    """:data:`_EQUATION_NAME`'s matches that are a name."""
    return [m for m in _EQUATION_NAME.finditer(expr) if m["name"]]


#: TOPAS's own names whose value changes from one reflection to the next, and
#: which a profile law may take (Technical Reference version 9, § 2.18, Tables
#: 2-2 and 2-3). TOPAS refuses a parameter declared under one of them.
_PER_REFLECTION = frozenset(("D_spacing", "H", "K", "L", "M", "Th", "Xo"))
#: And the macro that sums an equation over a reflection's equivalents (§ 17.17).
_REFLECTION_CALLS = frozenset(("Multiplicities_Sum",))


def _over_reflections(exprs: dict[str, str],
                      moving: frozenset[str] = _PER_REFLECTION | _REFLECTION_CALLS
                      ) -> set[str]:
    """The names of ``exprs`` whose equations reach one of ``moving``,
    themselves or through each other: a function of the reflection, with no one
    value.  A macro of ``exprs`` called ``M`` is its text and not TOPAS's ``M``,
    and one called with arguments is under ``M(``, beside what ``M`` alone is."""
    over: set[str] = set()
    moving = moving - exprs.keys()
    held = {n: _named_or_called(e, exprs) for n, e in exprs.items()}
    while grown := {n for n, names in held.items()
                    if n not in over and names & (over | moving)}:
        over |= grown
    return over


def _unapplied_edits(edits, declared, several, foreign, unplaced) -> dict[str, str]:
    """The edited parameters whose edits this reader does not apply, each with
    why. One edit it cannot follow leaves out all of that parameter's, since
    applying the others alone gives a value nobody states."""
    out = {name: why for name, why in unplaced.items() if name in declared}
    last = {name: i for i, (name, *_) in enumerate(edits)}

    def reached(expr: str) -> set[str]:
        seen, stack = set(), list(_named(expr))
        while stack:
            if (n := stack.pop()) not in seen and n in declared:
                seen.add(n)
                stack.extend(_named(declared[n].read.expr or ""))
        return seen

    for i, (name, op, expr, statement, placed) in enumerate(edits):
        if not placed:
            why = f"`{statement}` stands inside a loop or a condition"
        elif expr is None:
            why = f"`{statement}` is not a form this reader parses"
        elif name in several:
            why = f"`{statement}` edits a parameter with more than one value"
        elif name in foreign:
            # § 2.11 defines the edit for a `prm` or a `local`.
            why = f"`{statement}` edits a parameter no `prm` or `local` declares"
        elif later := sorted(n for n in reached(f"{name} {expr}" if op else expr) - {name}
                             if last.get(n, -1) > i):
            # Whether the edit takes the value of the moment or keeps the
            # equation is not stated, and here the two differ.
            why = f"`{statement}` names {later[0]}, which is edited further down"
        else:
            continue
        out.setdefault(name, why)
    return out


def _with_edits(declared: dict[str, _Declared], edits,
                known: dict[str, _Declared]) -> dict[str, _Declared]:
    """``declared`` with each edit folded into its parameter's equation.
    ``known`` is every parameter an edit may name, the file's own included."""
    out = dict(declared)
    for name, op, expr, statement, _ in edits:
        read = out[name].read
        before = f"({read.expr if read.expr is not None else repr(read.value)})"
        expr = _EQUATION_NAME.sub(
            lambda m: before if m.group() == name else m.group(), expr)
        if op:
            expr = f"{before}{op}({expr})"
        vary = read.vary
        if not any(n in known for n in _named(expr)):
            # Still a constant: an independent parameter, with its own flag.
            value = _resolve(expr, {})
            if value is not None:
                out[name] = _Declared(replace(read, value=value, expr=None))
                continue
        elif read.expr is None and vary:
            vary = None          # now a dependent one, moved by what it names
        out[name] = _Declared(replace(read, value=None, expr=expr, vary=vary),
                              statement=statement)
    return out


def _settled(declared: dict[str, _Declared], several: set[str],
             beyond: dict[str, float]
             ) -> tuple[dict[str, _Read], dict[str, _Read], set[str]]:
    """Evaluate ``declared`` to a fixed point: ``(resolved, unresolved, the names
    resting on one of ``several``)``.
    ``several`` is every name whose value this reader cannot settle: one with
    several values, or one whose edits were left out.
    ``beyond`` holds the values of the names ``declared`` does not."""
    out = {n: d.read for n, d in declared.items() if d.read.expr is None}
    pending = {n: d for n, d in declared.items() if d.read.expr is not None}
    # The names TOPAS wrote a number for. A `: 0` is a request and binds nothing.
    results = {n for n, d in pending.items()
               if d.written and not _is_request(d.written)}

    def bind(name: str) -> None:
        one = pending.pop(name)
        out[name] = replace(one.read, value=float(one.written), written=True)

    names = {n: _named(d.read.expr) for n, d in pending.items()}
    unsure = set(several)
    grew = True
    while grew:
        grew = False
        for name in [n for n in pending if n not in unsure and names[n] & unsure]:
            if name in results:
                bind(name)
            else:
                unsure.add(name)
                grew = True
    while pending:
        # Each sweep sees what the last one bound, so a cycle or an undeclared
        # name cannot loop.
        values = {**beyond, **{name: read.value for name, read in out.items()}}
        bound = {name: value for name, one in pending.items()
                 if (value := _resolve(one.read.expr, values)) is not None}
        for name, value in bound.items():
            out[name] = replace(pending.pop(name).read, value=value)
        if bound:
            continue
        # Nothing evaluates: take the numbers TOPAS wrote, first where no
        # other pending name is waited for.
        ready = [n for n in pending if n in results]
        ready = ([n for n in ready if not names[n] & (pending.keys() - {n})]
                 or ready)
        if not ready:
            break
        for name in ready:
            bind(name)
    return (out, {n: replace(d.read, statement=d.statement)
                  for n, d in pending.items()}, unsure)


def _reach(read: _Read, symbol_reads: dict[str, _Read]) -> set[str]:
    """Every declared parameter ``read``'s equation reached: the ones it named,
    and every one *their* equations reach (:func:`_declarations`), so a value
    resolved through ``u = f*k`` reaches ``k`` as surely as ``= 0.006*k;`` does."""
    out = set(read.refs)
    for ref in read.refs:
        if ref in symbol_reads:
            out.update(symbol_reads[ref].refs)
    return {ref for ref in out if ref in symbol_reads}


#: A number or a ``name`` in an equation, told apart as the evaluator does
#: (:class:`~.topas_tof._Eq`): ``4.8e-5`` holds no name and ``3k`` holds ``k``,
#: a product. A function's name matches too, since ``k (1 + x)`` is a product
#: over ``k`` and reads like a call: a caller keeps the names the file declares.
_EQUATION_NAME = re.compile(
    rf"(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?|(?P<name>{_NAME})")


#: What an equation may hold for :func:`_resolve` to evaluate it, for a refusal.
_EVALUATES = ("it takes + - * / ^, parentheses, Pi and Ln, Exp, Sqrt, Sin, Cos, "
              "Tan, ArcTan and Abs")


def _rests_on_request(read: _Read | None, symbols: dict[str, float]) -> bool:
    """Whether ``read`` has no value and a ``: 0`` stands after its equation, or
    after that of a parameter with no value which it reaches."""
    if read is None or read.value is not None:
        return False
    if read.asked:
        return True
    unresolved = getattr(symbols, "unresolved", {})
    seen: set[str] = set()
    stack = list(_named(read.expr or ""))
    while stack:
        if (name := stack.pop()) in unresolved and name not in seen:
            if unresolved[name].asked:
                return True
            seen.add(name)
            stack.extend(_named(unresolved[name].expr or ""))
    return False


def _why_unresolved(read: _Read | None, symbols: dict[str, float],
                    getters: dict[str, float] | None = None,
                    remedy: str | None = None) -> str:
    """The sentences a refusal adds when a stated equation did not resolve:
    what stopped it and what to do (``remedy``, or a number in its place), or
    ``""`` where ``read`` is not an equation.

    Each cause is named: a name the file does not declare (a typo, or a
    parameter defined in a file this one includes); names whose equations reach
    each other, which TOPAS refuses too (§2.6); a function this reader does not
    have, or arithmetic it does not take (:data:`_EVALUATES` says what it
    takes); and a ``Get`` of a keyword with no value yet, ``getters`` holding
    those that have one. ``symbols`` is the reader's own table, which holds the
    declarations that did not resolve.
    """
    if read is None or read.expr is None:
        return ""
    from .topas_tof import _Eq

    unresolved = getattr(symbols, "unresolved", {})
    undeclared: set[str] = set()
    cycles: list[list[str]] = []
    unevaluated: set[str] = set()
    walked: set[str] = set()        # each declaration once, however often named

    def unknown_call(expr: str, m: re.Match) -> bool:
        """Whether ``m`` is a function, or cannot be told from one."""
        return (m.group() not in symbols and m.group() not in unresolved
                and re.match(r"\s*\(", expr[m.end():]) is not None)

    def stopper(expr: str) -> str:
        """Why ``expr`` has no value, every name in it having one."""
        calls = dict.fromkeys(m.group() for m in _name_matches(expr)
                              if unknown_call(expr, m)
                              and m.group() not in (*_Eq._FUNCS, "Pi"))
        if calls:
            return (f"it calls {', '.join(calls)}, which this reader does not "
                    f"evaluate ({_EVALUATES})")
        return (f"it names only parameters that resolve, so it is arithmetic "
                f"this reader does not evaluate ({_EVALUATES})")

    def walk(expr: str, chain: list[str]) -> bool:
        """Whether ``expr`` reaches a missing name or a cycle."""
        found = False
        for m in _name_matches(expr):
            name = m.group()
            if name == "Pi" or unknown_call(expr, m) or (
                    name in symbols and name not in unresolved):
                continue
            if name in chain:
                cycle = chain[chain.index(name):] + [name]
                if sorted(cycle[:-1]) not in [sorted(c[:-1]) for c in cycles]:
                    cycles.append(cycle)
                found = True
            elif name in unresolved:
                if name not in walked and not walk(unresolved[name].expr,
                                                   chain + [name]):
                    unevaluated.add(name)
                walked.add(name)
                found = True
            else:
                undeclared.add(name)
                found = True
        return found

    # A `Get(key)` names a keyword in a local scope, not a parameter, so it is
    # taken out before the parameters are walked.
    without_get = _GET.sub("0", read.expr)
    parts = []
    if not walk(without_get, []):
        waiting = [m["name"] for m in _GET.finditer(read.expr)
                   if m["name"] not in symbols and m["name"] not in (getters or {})]
        parts.append(
            f"it takes Get({waiting[0]}), and {waiting[0]} has no value where "
            f"this is read" if waiting else stopper(without_get))
    own = _PER_REFLECTION - {n for n, _ in getattr(symbols, "macros", None) or ()}
    if taken := sorted(undeclared & own):
        parts.append(f"it takes {', '.join(taken)}, which changes from one "
                     f"reflection to the next, so it has no one value")
    if undeclared := undeclared - own:
        parts.append(f"it names {', '.join(sorted(undeclared))}, which the "
                     f"file does not declare")
    for cycle in cycles:
        parts.append(f"{' -> '.join(cycle)} is a cycle of equations, so none "
                     f"of them has a value")
    for name in sorted(unevaluated):
        stated = unresolved[name].statement or f"= {unresolved[name].expr};"
        parts.append(f"{name} is declared as '{stated}', and "
                     f"{stopper(unresolved[name].expr)}")
    if remedy is None:
        moving = "" in _over_reflections(
            {**{n: r.expr for n, r in unresolved.items() if r.expr}, "": read.expr})
        remedy = (" One number in its place is another model, so write one only if "
                  "that is meant, or remove the equation." if moving else
                  " Write the value as a number in place of the equation, or remove "
                  "the equation.")
    stated = read.statement or f"= {read.expr};"
    return ((f" Its equation '{stated}'" if ";" in stated else f" '{stated}'")
            + " does not resolve: " + "; ".join(parts) + "."
            + (" The 0 after an equation asks TOPAS to write the value there, "
               "so it is no value." if _rests_on_request(read, symbols) else "")
            + remedy)


@dataclass(frozen=True)
class _Unreadable:
    """One value the file states and this reader cannot read."""

    at: int             # offset in the text the reader parsed, for the order
    line: int | None    # line of the file, where it can be told
    what: str           # "Ni: cannot read beq from site line"
    text: str           # that line, to quote
    why: str            # what stopped it
    fix: str            # what to type in its place
    run: bool = False   # an equation whose number a TOPAS run writes

    def __str__(self) -> str:
        return f"{self.what}: {self.text!r}. {self.why} {self.fix}".rstrip()


#: The unreadable values one refusal explains. The lines of the rest are listed:
#: a file whose own macro places every atom has hundreds of one kind, and the
#: message is read by whoever has to act on it.
_EXPLAINED = 20


def _refuse_unreadable(path, unreadable: list[_Unreadable],
                       skipped: list[SkippedBlock]) -> None:
    """Raise one :class:`TopasInpError` naming every value of ``unreadable``, so
    a caller mends the file once and not once per value, or return.

    ``skipped`` is the blocks :func:`to_structure` would refuse next. They are
    named here for the same reason, with what in them cannot be read either.
    """
    if not unreadable:
        return
    found = sorted(unreadable, key=lambda u: u.at)
    if len(found) == 1:
        message = f"{path}{f':{found[0].line}' if found[0].line else ''}: {found[0]}"
    else:
        message = (f"{path}: this reader cannot read {len(found)} values the file "
                   f"states. Change each and read the file again:")
        before, kinds, more = None, set(), []
        for i, u in enumerate(found, 1):
            # past the first few, one of each kind: a scale after 200 sites
            kind = u.what.split(": ", 1)[-1]
            if i > _EXPLAINED and kind in kinds:
                more.append(u)
                continue
            kinds.add(kind)
            quoted = ("the same line" if before and (u.line, u.text)
                      == (before.line, before.text) else repr(u.text))
            message += (f"\n{i}. {f'line {u.line}: ' if u.line else ''}{u.what}: "
                        f"{quoted}. {u.why} {u.fix}")
            before = u
        if more:
            lines = sorted({u.line for u in more if u.line})
            lost = sum(u.line is None for u in more)
            message += (f"\nand {len(more)} more of the same kinds"
                        + (f", on line{'' if len(lines) == 1 else 's'} "
                           f"{', '.join(map(str, lines))}" if lines else "")
                        + (f", {lost} on a line this reader cannot number"
                           if lost else "") + ".")
    carrying = [sb for sb in skipped if sb._states_a_phase]
    if carrying:
        message += ("\nto_structure would then refuse: the file has "
                    + "; ".join(map(str, carrying)) + f"; {_skipped_remedy(carrying)}."
                    + _skipped_unread(carrying))
    everywhere = [*found, *(u for sb in carrying for u in sb._unread)]
    if any(u.run for u in everywhere):
        message += ("\nFor the number an equation gives, work it out, or run the file "
                    "in TOPAS with `: 0` after the equation and read the output file, "
                    "where TOPAS has written the value in place of the 0. A number in "
                    "place of an equation drops the relation the equation states.")
    # what an equation may hold is said once, however many equations there are
    head, sep, rest = message.partition(f" ({_EVALUATES})")
    raise TopasInpError(head + sep + rest.replace(sep, "") if sep else message)


#: The words that end a value with no ``;``: the next card on its line.
_NEXT_CARD = re.compile(
    r"\s*$|\s+(?:" + _SITE_KEYWORDS + r"|\b(?:"
    + "|".join(sorted(map(re.escape, {*_coverage.PHASE_SCOPE, *_DECLARING_KEYWORDS,
                                      "min", "max"}), key=len, reverse=True))
    + r")\b)")


def _why_unread(keyword: str, tail: str, read: _Read | None,
                symbols: dict[str, float],
                getters: dict[str, float] | None = None
                ) -> tuple[str, str]:
    """``(what stopped it, what to type)`` for a stated value that did not read.

    ``tail`` is the text after ``keyword`` and ``read`` its read, if it is an
    equation. Every other form is told from the start of ``tail``: an equation
    with no ``;``, a macro, a name alone, or nothing.
    """
    number = f"`{keyword} <number>`"
    line = tail = next(iter(re.findall(r"[^\n]*\S[^\n]*", tail)), "")
    # a second `=` is the next card's: `beq = 0.4 scale = k;`
    if read is not None and read.expr is not None and not re.search(
            r"(?<![=<>!])=(?!=)", read.expr):
        roots = sorted(_unresolved_roots(read.expr, symbols))
        where = (f"Type a number where {' and '.join(roots)} "
                 f"{'is' if len(roots) == 1 else 'are'} declared, or " if roots
                 else "Type ")
        return (_why_unresolved(read, symbols, getters, remedy="").strip(),
                f"{where}{number}{' here' if roots else ''}.")
    m = re.match(rf"\s*(?P<flag>{_FLAG}?)(?:(?P<name>{_NAME})\s*)?"
                 rf"(?P<post>{_FLAG}?)(?P<eq>=)?", tail)
    if m["eq"]:
        held = re.match(r"\s*(?P<text>[^;\n]*)(?P<end>;?)", tail[m.end():])
        if held["end"] and not held["text"].strip():
            return "Its equation is empty.", f"Type {number}."
        stated = re.match(rf"\s*({_NUM})", held["text"])
        after = _NEXT_CARD.match(held["text"], stated.end()) if stated else None
        if after and not (set(re.findall(_NAME, after.group())) & set(symbols)):
            return ("Its equation has no `;`, which ends an equation in TOPAS.",
                    f"Type `{keyword} {tail[:m.end()].strip()} {stated[1]};`.")
        return ("Its equation has no `;`, which ends an equation in TOPAS.",
                "Type the `;` where the equation ends.")
    name, flag = m["name"], m["flag"].strip()
    if flag and name in _SITE_READS:
        return (f"No number stands between `{flag}` and `{name}`.",
                f"Type `{keyword} {flag} <number>`.")
    if name in _coverage.EQUATION_FUNCTIONS and name not in symbols:
        return (f"`{_balanced_call(line, m.start('name'))}` is an equation with "
                f"no `=` before it.", f"Type {number}.")
    typed = f"`{keyword} {flag + ' ' if flag else ''}<number>`"
    macros = getattr(symbols, "macros", {})
    start = m.start("name")
    own = _macro_called(macros, line, start, name) is not None if name else False
    if name and not own and (inner := re.match(
            rf"\s+{_FLAG}?({_NAME})\s*(\()?", line[m.end("name"):])) and (
            inner[2] or (inner[1], 0) in macros) and not re.fullmatch(
            _SITE_KEYWORDS, inner[1]):
        # `beq b1 Foo(3)`: the value has a name, which an equation may use
        typed = f"`{keyword} {line[:m.end('name')].strip()} <number>`"
        start, name = m.end("name") + inner.start(1), inner[1]
        own = _macro_called(macros, line, start, name) is not None
    if name and line[start + len(name):].lstrip().startswith("("):
        call = _balanced_call(line, start)
        return (f"`{call}` is a macro call, and this reader does not expand it.",
                f"Type {typed}, with the number the macro gives."
                + (f" If it states something else, type `{keyword} 1` before it."
                   if keyword.startswith("occ ") and not own else ""))
    if own:
        return (f"`{name}` is a macro, and this reader does not expand it.",
                f"Type {typed}, with the number the macro gives.")
    if name and (name in symbols or name in getattr(symbols, "unresolved", ())):
        return (f"`{name}` is a parameter the file declares, and no `=` and no "
                f"number stands with it.",
                f"Type `{keyword} = {name};` for its value, or {typed}.")
    if name:
        return f"`{name}` is not a number.", f"Type {typed}."
    return "No number follows it.", f"Type {typed}."


def _unresolved_roots(expr: str, symbols: dict[str, float]) -> set[str]:
    """The declared parameters that leave ``expr`` with no value and name no
    other such parameter: a number in the place of each is enough."""
    unresolved = getattr(symbols, "unresolved", {})
    roots, seen, stack = set(), set(), list(_named(expr))
    while stack:
        if (name := stack.pop()) in unresolved and name not in seen:
            seen.add(name)
            below = _named(unresolved[name].expr or "") & unresolved.keys()
            stack.extend(below)
            if not below:
                roots.add(name)
    return roots


def _balanced_call(text: str, start: int) -> str:
    """The macro call opening at ``start``, to the parenthesis that closes it."""
    depth = 0
    for i in range(start, len(text)):
        depth += {"(": 1, ")": -1}.get(text[i], 0)
        if text[i] == ")" and depth == 0:
            return text[start:i + 1]
    return text[start:].strip()


# ------------------------------------------------------------ lattice macros

@dataclass(frozen=True)
class _CellMacro:
    """What one TOPAS cell macro couples, in this reader's own idiom.

    ``slots`` holds one entry per positional argument, naming every cell key
    that argument sets; ``angles`` holds the angles the macro's crystal system
    fixes outright, which take no argument and so can never be refined. Between
    them they say the whole of what a cell macro is for — which keys move
    together, and which are not the file's to state.

    Written this way rather than as "angles plus a count" because the count is
    not enough: ``Rhombohedral`` also takes two arguments, and its second is an
    **angle**, so a table that assumed argument two was ``c`` would give a
    rhombohedral phase a 60 Å edge and three right angles with nothing raised.
    """

    slots: tuple[tuple[str, ...], ...]
    angles: dict[str, float] = field(default_factory=dict)


#: The cell macros this reader implements, each enumerated and cited
#: individually. A macro's name, its arity and which cell key each argument
#: carries are **specification facts** (`io/CLAUDE.md`'s rule 2) taken from
#: TOPAS Academic's Technical Reference; the coupling below is stated in this
#: reader's own terms and no macro body is reproduced here or anywhere else.
#: §19.3 fixes how to read the argument names the reference prints — a ``c``
#: suffix is a parameter name, ``v`` a value, ``cv`` either — so ``a_cv`` names
#: the ``a`` edge and ``al_cv`` the ``al`` angle, and the order is the
#: reference's, not a guess. How each argument then propagates is
#: crystallography rietx already owns: the reference names only the independent
#: keys, and the crystal system says which others follow.
#:
#: * ``Cubic(cv)`` — §19.3.2, and §19.1, whose prose says the single argument
#:   "defines the a, b and c lattice parameters". One edge, all three coupled,
#:   all angles 90°.
#: * ``Tetragonal(a_cv, c_cv)`` — §19.3.2. ``a`` and ``c`` stated, ``b``
#:   following ``a``, all angles 90°.
#: * ``Hexagonal(a_cv, c_cv)`` — §19.3.2. As tetragonal, with ``ga`` 120°.
#: * ``Rhombohedral(a_cv, al_cv)`` — §19.3.2. An **edge and an angle**, in that
#:   order: all three edges follow the first argument and all three angles the
#:   second. This is the one the argument-order question was about, and the
#:   reference answers it in the names themselves.
#: * ``Trigonal(a_cv, c_cv)`` — **not** in §19.3.2's list, which has only the
#:   four above. Its authority is §1.3, the reference's own worked input file,
#:   where ``Trigonal(@ 4.759, @ 12.992)`` gives the cell of a ``R-3C``
#:   corundum — a hexagonal-setting a and c, so the same shape as ``Hexagonal``.
#:   The archive corroborates it in 4 files. Kept in this table because it is
#:   evidenced twice over, and flagged here because its citation is an example
#:   rather than the list.
_CELL_MACROS: dict[str, _CellMacro] = {
    "Cubic": _CellMacro((("a", "b", "c"),),
                        {"al": 90.0, "be": 90.0, "ga": 90.0}),
    "Tetragonal": _CellMacro((("a", "b"), ("c",)),
                             {"al": 90.0, "be": 90.0, "ga": 90.0}),
    "Hexagonal": _CellMacro((("a", "b"), ("c",)),
                            {"al": 90.0, "be": 90.0, "ga": 120.0}),
    "Trigonal": _CellMacro((("a", "b"), ("c",)),
                           {"al": 90.0, "be": 90.0, "ga": 120.0}),
    "Rhombohedral": _CellMacro((("a", "b", "c"), ("al", "be", "ga"))),
}

#: The macro names a refusal message may offer, derived from
#: :data:`_CELL_MACROS` so the two cannot drift. Spelled out because the two
#: lists are **not** the same list and a message that conflated them would be
#: wrong either way round: §19.3.2 defines four (``Trigonal`` is §1.3's), while
#: this reader reads five. A refusal's job is to say what the author may write
#: *here*, so it enumerates the reader's — the citation for each stays in
#: `_CELL_MACROS`' comment and in `ATTRIBUTION.md`, which is where a claim about
#: the reference belongs.
_CELL_MACRO_LIST = (", ".join(list(_CELL_MACROS)[:-1])
                    + f" and {list(_CELL_MACROS)[-1]}")

#: Cell-shaped macro names that are **not** cell macros of this format. The
#: reference's lattice-parameter list (§19.3.2) has exactly four entries, and
#: none of these is among them: across the whole manual the three words occur
#: only as English — crystal-system labels in the indexing tables, and a
#: ``Orthorhombic_Bipyramide`` bond-length restraint, which is not a cell at
#: all. They occur in **no** archive file either, in live text or in a comment.
#:
#: So a file invoking one is invoking a macro somebody defined themselves, whose
#: body `_excise_macro_defs` has already removed and whose argument order
#: nothing establishes — and a wrong order is a wrong cell with nothing raised.
#: Refused by name, and only where the macro is the phase's *only* cell: beside
#: explicit ``a``/``b``/``c`` lines there is nothing left to get wrong. A name
#: is added to :data:`_CELL_MACROS` only with its own citation, never by
#: analogy with the ones already there.
_UNDEFINED_CELL_MACROS = ("Orthorhombic", "Monoclinic", "Triclinic")

#: What **ends** a ``str`` block. A `.inp` has no closing brace, so a phase's
#: text runs to the next block opener — and splitting on ``str`` alone made a
#: trailing ``hkl_Is``/``xo_Is`` Pawley block part of the phase above it, so
#: `_read` swept the neighbour's numbers: `archive file 4`
#: gave tungsten b = 3.814 and c = 19.299 off the Nb2O5 ``load hkl_m_d_th2 I``
#: table (a d-spacing column, read as a cell edge), and a `scale` or a
#: `weight_percent` the ``str`` block itself omits is still read off the block
#: below with nothing raised. Each opener is a **specification fact**
#: (`io/CLAUDE.md`'s rule 2) and the ones with a count are what the archive
#: states at the start of a line: ``str`` (1601), ``xdd`` (609),
#: ``xo_Is`` (277), ``hkl_Is`` (139), ``STR`` (7), ``fit_obj`` (2).
#: ``d_Is``, ``xdd_scr`` and ``xdd_sum`` occur in no file here and are listed
#: because they open a block of the same two kinds — a peak-phase and a
#: dataset — so leaving them out could only re-create the bleed. ``macro`` is
#: **not** here (WP-1118): it opens no phase and no dataset — it is a reusable
#: *definition* — so treating it as an opener truncated any ``str`` a ``macro
#: dummy { 1 }`` sat inside, dropping every site below it, and the per-phase
#: count guard was blind to it because both sides of that guard read the same
#: truncated chunk. Macro definitions are excised whole by
#: :func:`_excise_macro_defs` before the file is split, braces and body and all.
#: ``TOF_XYE`` and ``TOF_GSAS`` are the two macros here, and they open a dataset
#: (:data:`_DATASET_OPENERS` says why) — so a phase above one ends at it rather
#: than running on through the next bank's dataset-level cards.
#: ``dummy_str`` is a sibling of ``str`` in the § 5.1 tree (WP-1911): its cell
#: and sites are its own and not the phase's above it.
_BLOCK_OPENERS = ("str", "dummy_str", "hkl_Is", "xo_Is", "d_Is", "xdd_scr", "xdd_sum",
                  "xdd", "fit_obj", "STR", *_TOF_DATA_MACROS)

#: ``xdd`` must follow ``xdd_scr``/``xdd_sum`` in the alternation above, and the
#: pattern is anchored with ``[ \t]`` rather than ``\s`` because ``\s`` matches
#: the newline and would let one match span two lines.
_BLOCK = re.compile(
    rf"^[ \t]*(?P<kw>{'|'.join(_BLOCK_OPENERS)}"
    rf"|(?:{'|'.join(_DATASET_MACROS)})(?=[ \t]*\())\b", re.M)

#: The openers that start a **dataset** rather than a phase. The grammar's
#: `Txdd`/`Txdd_scr` put every phase kind — `str`, `hkl_Is`, `xo_Is`, `d_Is` —
#: *inside* one of these, so an opener from this set is where one pattern ends
#: and the next begins. ``TOF_XYE(path, calc_step)`` and ``TOF_GSAS(…)`` are
#: macros, and are here because the reference says what they open: §19.3.11
#: lists them as the time-of-flight data-file macros, and its macro index
#: lists both among the macros stating ``xdd``. Without them every bank of a
#: multi-bank time-of-flight file was the dataset above it — 44 of the 68
#: archive files carrying a `for` loop open their datasets this way. The other
#: data-file macros (:data:`_DATASET_MACROS`) open one too since WP-1530: a file
#: opening two datasets with ``RAW(a)`` and ``RAW(b)`` read as none, and
#: ``to_structure`` built both specimens' phases into one ``Structure``. A
#: phase above a single such macro is dataset 0 now, not ``None``.
_DATASET_OPENERS = ("xdd", "xdd_scr", "xdd_sum", *_DATA_FILE_MACROS)

#: What says a dataset is **time of flight**. Each is the reference's: the
#: macros of §19.3.11 ("Neutron TOF" — the data-file macros, the emission
#: profile ``TOF_LAM``, the calibration ``TOF_x_axis_calibration`` that "writes
#: the pk_xo equation … converting d-spacing to x-axis space", and the three
#: profile macros), and ``pk_xo`` written in ``D_spacing`` (§5.2: "the peak
#: position for neutron time-of-flight data is typically calculated in
#: time-of-flight space, tof = t0 + t1 d + t2 d²"). ``gui_tof_*`` is not in the
#: reference and is here from the archive, which writes it beside ``pk_xo``.
#: ``neutron_data`` is not: constant-wavelength neutron data states it too.
_TOF_CONSTRUCT = re.compile(
    r"\b(?:(?P<macro>TOF_XYE|TOF_GSAS|TOF_x_axis_calibration|TOF_LAM"
    r"|TOF_Exponential|TOF_PV|TOF_CS_L|TOF_CS_G)\s*\("
    r"|(?P<gui>gui_tof_\w+)|(?P<pk>pk_xo\b[^;{}]*?\bD_spacing\b))")


#: The file a dataset opener names: ``xdd``/``xdd_scr`` take it as the next
#: token, quoted or bare, and a data-file macro as its first argument. A bare
#: argument may hold one level of balanced parentheses (``RAW(C:\d (old)\a)``).
#: A bare ``xdd`` path is taken on the opener's own line only, so an ``xdd``
#: naming no file does not record the next line's keyword as one.
_KEYWORD_FILE = re.compile(
    r'(?:\s+"(?P<q>[^"\n]*)"|[ \t]+(?P<bare>[^\s"{};]+))')
_MACRO_FILE = re.compile(
    r'[ \t]*\(\s*(?:"(?P<q>[^"\n]*)"'
    r'|(?P<bare>(?:[^,()\n]|\([^,()\n]*\))*?))\s*[,)]')


def _data_file(active: str, opener: re.Match) -> str | None:
    """The pattern file one dataset opener names, as the file writes it, or
    ``None`` where it names none (``xdd_sum``).

    A data-file macro's first argument is recorded verbatim (WP-1530). §22.1.1
    gives ``RAW``, ``DAT``, ``XDD``, ``XY``, ``SCR`` and ``SHELX_HKL4`` a
    ``path_no_ext``, so ``RAW(a)`` records ``a``: the macro supplies the
    extension, and which one is in its body, which this reader does not have.
    A bare ``xdd`` path is one token. Taking the rest of the line made
    ``xdd a.xy x_calculation_step 0.01`` a file of that whole name.
    """
    kw = opener["kw"]
    if kw in ("xdd", "xdd_scr"):
        m = _KEYWORD_FILE.match(active, opener.end())
    elif kw in _DATA_FILE_MACROS:
        m = _MACRO_FILE.match(active, opener.end())
    else:
        return None
    if m is None:
        return None
    path = (m["q"] if m["q"] is not None else m["bare"]).strip()
    return path or None


def _time_of_flight(stripped: str, active: str) -> dict:
    """The datasets of ``active`` that state a time-of-flight construct, each
    with the names of the constructs (:data:`_TOF_CONSTRUCT`).

    A user macro whose body states one is a construct too, named by the macro:
    the archive's time-of-flight files write the ``pk_xo`` equation inside a
    macro of their own and invoke it once per bank, and the definition is
    excised before the text is read. A construct above every
    dataset opener is charged to **every** dataset, since this reader cannot
    say which one TOPAS gave it to and the cost of guessing low is a
    time-of-flight bank read as constant wavelength.
    """
    def names(text: str) -> list[tuple[int, str]]:
        return [(m.start(), m["macro"] or ("gui_tof_*" if m["gui"] else
                                           "pk_xo in D_spacing"))
                for m in _TOF_CONSTRUCT.finditer(text)]

    bodies = {}
    for m in _MACRO_DEF.finditer(stripped):
        name = re.match(r"macro\s*(\w*)", m.group())[1]
        if name:
            bodies[name] = _brace_body(stripped, m.end() - 1)
    tof_macros: set[str] = set()
    while True:     # a macro invoking a time-of-flight macro is one too
        grown = {n for n, b in bodies.items() if n not in tof_macros and (
            names(b) or any(re.search(rf"\b{re.escape(t)}\b", b)
                            for t in tof_macros))}
        if not grown:
            break
        tof_macros |= grown
    quoted = re.sub(r'"[^"\n]*"', lambda m: _blank(m.group()), active)
    found = names(quoted)
    for name in tof_macros:
        found += [(m.start(), name)
                  for m in re.finditer(rf"\b{re.escape(name)}\b", quoted)]
    starts = [o.start() for o in _BLOCK.finditer(active)
              if o["kw"] in _DATASET_OPENERS]
    out: dict = {}
    for at, name in found:
        before = sum(1 for s in starts if s <= at)
        for k in ([before - 1] if before else range(len(starts)) or [None]):
            out.setdefault(k, set()).add(name)
    return {k: tuple(sorted(v)) for k, v in sorted(
        out.items(), key=lambda kv: (kv[0] is not None, kv[0] or 0))}

#: TOPAS's ``STR(...)`` macro, which opens a phase. Its body is in a macro
#: library this reader does not have and may not reproduce (``ATTRIBUTION.md``'s
#: fence), so it is expanded from what the Technical Reference **says it does**
#: rather than from what it is: §19.3.12 lists ``STR(sg)`` as "signals the start
#: of structure information with a space group of sg" — a ``str`` stating
#: ``space_group sg``. The reference's own example inputs also write a second
#: argument, the phase's name (``STR(R_-3_c, "Corundum Al2 O3")``), read as
#: ``phase_name``. That is a special case and not a macro pass (WP-1433's
#: decision, :func:`expand_str_macros`): the archive's every macro-opened phase
#: is this one macro, and a general pass would need the library's bodies.
#: Before WP-1433 it was refused by name, because *saying nothing* — "a Pawley
#: or indexing-only .inp is legal and has none" — was the alternative.
_STR_MACRO = re.compile(r"^[ \t]*STR\s*\(([^)\n]*)\)", re.M)

#: A file's **own** ``STR`` macro. Its body, not the reference's description,
#: is what TOPAS expands, so the special case would read the wrong text.
_STR_DEFINED = re.compile(r"\bmacro\s+STR\s*\(")


def expand_str_macros(active: str, live: str, path) -> str:
    """Rewrite each ``STR(sg[, name])`` as the ``str`` block it opens (WP-1433).

    ``active`` is the live text; ``live`` is the same text with the macro
    definitions still in it, which is where a file's own ``macro STR`` would
    be. Live, not all the comment-stripped text: a ``macro STR`` in a branch
    the conditionals ruled out is a definition TOPAS never reads (#587). The rewrite stays on its line, so every later line number is the
    file's. Values are written **quoted**, so the ``space_group``/``phase_name``
    scans and :func:`_masked` take exactly the argument and not the rest of the
    line. Refused by name, never guessed:

    * a file defining its own ``STR`` (``_STR_DEFINED``);
    * a call with no argument or more than two, which the reference describes
      neither of;
    * a space group carrying ``#`` — ``STR(######, "#name#")`` is a template's
      slot that a script fills before TOPAS runs, not a symbol (2 archive
      files), and reading it as one would hand ``to_structure`` a group no
      table has.
    """
    calls = list(_STR_MACRO.finditer(active))
    if not calls:
        return active
    if m := _STR_DEFINED.search(live):
        line = live.count("\n", 0, m.start()) + 1
        raise TopasInpError(
            f"{path}:{line}: this file defines its own `STR` macro, and that "
            f"body — not the reference's description of TOPAS's own — is what "
            f"its {len(calls)} `STR(...)` call(s) expand to. This reader does "
            f"not expand macro bodies, so the phases are not read.")
    out: list[str] = []
    position = 0
    for m in calls:
        # Split on the commas outside quotes: a name may hold one.
        args = [a.strip() for a in
                re.split(r',(?=(?:[^"]*"[^"]*")*[^"]*$)', m.group(1))]
        line = active.count("\n", 0, m.start()) + 1
        if not 1 <= len(args) <= 2 or not args[0]:
            raise TopasInpError(
                f"{path}:{line}: `STR({m.group(1).strip()})` — the reference "
                f"describes `STR(sg)` and its examples `STR(sg, name)`; "
                f"{len(args)} arguments is neither, so what it opens is unknown.")
        sg, name = args[0].strip('"').strip(), (
            args[1].strip('"').strip() if len(args) == 2 else "")
        if "#" in sg:
            raise TopasInpError(
                f"{path}:{line}: `STR({m.group(1).strip()})` — {sg!r} is a "
                f"template's placeholder, filled by whatever writes this file "
                f"before TOPAS reads it, not a space group. Read the filled-in "
                f"copy.")
        indent = m.group()[:len(m.group()) - len(m.group().lstrip())]
        out.append(active[position:m.start()])
        out.append(f'{indent}str space_group "{sg}"'
                   + (f' phase_name "{name}"' if name else ""))
        position = m.end()
    out.append(active[position:])
    return "".join(out)

#: What declares a capillary (Debye-Scherrer) geometry, as the archive spells
#: it: the two ``Cylindrical_…`` correction macros and TOPAS's ``capillary_…``
#: keywords (``capillary_diameter_mm``, ``capillary_parallel_beam``,
#: ``capillary_divergent_beam``, ``capillary_u_cm_inv``), which is how the 26
#: capillary files here say it. Anchored to the start of a line because a
#: geometry is a **statement**: the predecessor matched
#: ``Cylindrical_|capillary|Debye`` case-insensitively over the whole file, so a
#: phase called ``Debye_test_material`` flipped a file carrying ``Radius(217.5)``
#: and ``LP_Factor(26.4)`` — unambiguously Bragg-Brentano — and so did a data
#: file named ``debye_run3.xy`` and a ``prm capillary_diam``. ``Debye`` itself is
#: gone: it names no TOPAS keyword and occurs in none of the 606 files.
_CAPILLARY = re.compile(r"^[ \t]*(?:capillary_\w+|Cylindrical_\w*\s*\()", re.M)


#: One emission-profile line, exactly as the file states it. The technical
#: reference's ``Tcomm_2`` grammar is ``[la E lo E [lh E] | [lg E] [lo_ref]]...``
#: — an **array**, one entry per line of the profile — and it names what each
#: slot means: ``la`` is the *area* under the line, ``lo`` its wavelength in Å,
#: ``lh``/``lg`` the Lorentzian/Gaussian half-widths in mÅ.
@dataclass(frozen=True)
class TopasEmissionLine:
    area: float | None
    wavelength: float | None
    lo_ref: bool = False


#: One ``TCHZ_Peak_Type(n1, v1, …, n6, v6)`` call, exactly as the file states
#: it: six (name, value) pairs **by position**.
#:
#: What each position does was **measured against TOPAS 6's own output**
#: (TOPAS-64 v6 run as a black box, 2026-10-08, issue #732): slots 1-3 add
#: v1·tan²θ + v2·tanθ + v3 to Γ_G², slot 4 adds v4/cos²θ to Γ_G², slot 5 adds
#: v5·tanθ to Γ_L and slot 6 adds v6/cosθ to Γ_L, each in degrees 2θ with
#: factor 1. Rewritten as ``pv_fwhm``/``pv_lor`` equations under that reading,
#: TOPAS reproduces its own TCHZ Y_calc to 2.5e-9 and 1.1e-7; the reading
#: that takes the Technical Reference's printed signature
#: ``(u, uv, v, vv, w, wv, x, xv, y, yv, z, zv)`` by position misses by 0.69
#: and 0.091. In the formula's own letters (§ 5.2, Γ_G² = U tan²θ + V tanθ +
#: W + Z/cos²θ, Γ_L = X tanθ + Y/cosθ) the positions are (U, V, W, Z, X, Y).
#: So a slot is mapped by its position and never by its name, which is a user
#: label: tutorial inputs call the fourth pair ``pkx`` in some files and
#: ``pkz`` in others. TOPAS 6 accepts only the twelve-argument form (a
#: ten-argument call stops it), so a call of any other length keeps
#: ``values`` empty and :func:`to_instrument` refuses it by its count.
@dataclass(frozen=True)
class TopasTCHZ:
    #: The twelve arguments as written, whitespace trimmed.
    args: tuple
    #: The six values in slot order, ``None`` where one did not resolve to a
    #: number, and empty where the call does not have twelve arguments.
    values: tuple
    #: The refine tri-state of each slot (:func:`_flag`), in slot order.
    vary: tuple
    #: The ``phase_name`` of the phase block the call sits in (``str``,
    #: ``hkl_Is``, ``xo_Is``, ``d_Is``; ``"<unnamed hkl_Is>"`` where it names
    #: none), and ``""`` where it sits at dataset or top level and so applies
    #: to every phase of its dataset.
    phase: str = ""
    #: Which dataset the call belongs to, as :attr:`TopasPhase.dataset`.
    dataset: int | None = None


#: What rietx's :class:`~rietx.schemas.instrument.ProfileTCHZ` takes from the
#: six measured slots: ``slot`` index → (rietx term, where it lands). The
#: 1/cos²θ Gaussian term has no instrument field of its own and needs none:
#: Z/cos²θ = Z·tan²θ + Z exactly, so slot 4 adds to U and to W. rietx's own
#: 1/cos²θ Gaussian term is the per-phase ``gauss_size``, which is λ-scaled
#: across histograms (WP-1131) and so is the wrong home for an instrument
#: term. rietx's X is the 1/cosθ term and Y the tanθ term, the opposite of
#: the TOPAS formula's letters with the same physics.
TCHZ_SLOT_TERMS = (("u",), ("v",), ("w",), ("u", "w"), ("y",), ("x",))


def tchz_widths(values) -> dict[str, float]:
    """rietx's ``u, v, w, x, y`` from a ``TCHZ_Peak_Type`` call's six slot
    values (:data:`TCHZ_SLOT_TERMS`), with slot 4's Z folded into U and W.

    The widths are those of the Thompson-Cox-Hastings pseudo-Voigt: a Gaussian
    FWHM² of U·tan²θ + V·tanθ + W and a Lorentzian FWHM of X/cosθ + Y·tanθ
    (Thompson, Cox & Hastings 1987, J. Appl. Cryst. 20, 79-83)."""
    out = dict.fromkeys(("u", "v", "w", "x", "y"), 0.0)
    for value, terms in zip(values, TCHZ_SLOT_TERMS, strict=True):
        for term in terms:
            out[term] += float(value)
    return out


def _call_args(text: str, open_paren: int) -> list[str] | None:
    """The comma-separated arguments of the call whose ``(`` is at
    ``open_paren``, split at depth zero, or ``None`` if it never closes."""
    depth, start, args = 0, open_paren + 1, []
    for i in range(open_paren, len(text)):
        ch = text[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                args.append(text[start:i].strip())
                return args
        elif ch == "," and depth == 1:
            args.append(text[start:i].strip())
            start = i + 1
    return None


#: A macro argument holding a number, with the write-back backtick and the
#: ``_esd``/``_LIMIT_*`` annotation TOPAS appends to a refined one.
_ARG_NUMBER = re.compile(rf"({_NUM})`?(?:_\S*)?")

#: What may follow an equation's value in a macro argument: that annotation and
#: a ``min``/``max`` window. Anything else means the value was not read whole.
_ARG_EQUATION_REST = re.compile(rf"(?:_\S*)?(?:{_ADP_WINDOW.pattern})*\s*")


def _enclosing_phase(active: str, openers: list, offset: int,
                     read: dict[int, str] | None = None) -> str:
    """The phase a card at ``offset`` belongs to: the ``phase_name`` of the
    phase block it sits in (``str``, ``hkl_Is``, ``xo_Is``, ``d_Is``), and ``""``
    where it sits at dataset or top level. A block that names none goes by the
    name ``read`` gives it (``opener end -> phase name``, the phases as read),
    else by its opener's keyword."""
    block = None
    for opener in openers:
        if opener.start() > offset:
            break
        block = opener
    if block is None or block["kw"] in _DATASET_OPENERS:
        return ""
    end = next((o.start() for o in openers if o.start() > block.start()),
               len(active))
    body = active[block.end():end]
    name = _stated_text("phase_name", r'"?([^"\n]+)', body, _masked(body))
    if name:
        return name.group(1).strip()
    return (read or {}).get(block.end(), f"<unnamed {block['kw']}>")


def _slot_value(raw: str, symbols: dict[str, float]) -> float | None:
    """One macro argument's value: a number as written (with TOPAS's
    write-back annotation), an equation as TOPAS writes one (``=expr;``, read
    by :func:`_read_tail`, the one grammar, so an equation counts), else
    a bare name or expression over the file's symbols. A bare argument is not
    an equation, so two values side by side there are two values and no
    product: it reads as nothing."""
    if n := _ARG_NUMBER.fullmatch(raw):
        return float(n.group(1))
    if raw.startswith("="):
        read = _read_tail(raw, symbols)
        if read is None or not _ARG_EQUATION_REST.fullmatch(read.rest):
            return None
        if read.value is None:
            _note_unread(raw, read, symbols)
        return read.value
    from .topas_tof import explicit_products

    if explicit_products(raw) != raw:
        return None
    refs: set[str] = set()
    value = _resolve(raw, symbols, refs=refs)
    if value is not None:
        _say_doubt(refs, symbols)
    elif _named(raw):
        _note_unread(raw, _Read(None, None, expr=raw, statement=raw), symbols)
    return value


def _note_unread(key: str, read: _Read | None, symbols: dict[str, float]) -> None:
    """Keep why ``read`` has no value under ``key`` (:attr:`_Symbols.unread`)."""
    if hasattr(symbols, "unread"):
        symbols.unread.setdefault(key, _why_unresolved(read, symbols))


def _dataset_at(openers: list, offset: int) -> int | None:
    """The dataset a card at ``offset`` belongs to: the index of the last
    ``xdd``-family opener before it, ``None`` above every one
    (:attr:`TopasPhase.dataset`)."""
    n = sum(1 for o in openers
            if o["kw"] in _DATASET_OPENERS and o.start() < offset)
    return n - 1 if n else None


def _fitted_ranges(located: str, text: str, symbols: dict[str, float],
                   openers: list) -> dict:
    """The 2θ range each dataset states with ``start_X`` and ``finish_X``.

    A dataset stating one of the two is open at the other end of the axis, and
    one stating neither, or a value this reader cannot resolve, is left out.
    A keyword is looked for in ``located``, :func:`_outside_equations` of
    ``text``, and its value read off ``text``.
    """
    stated: dict = {}
    unread = set()
    for m in re.finditer(r"\b(start_X|finish_X)\b(?=\s)", located):
        at = _dataset_at(openers, m.start())
        read = _read_tail(text[m.end():], symbols)
        if read is None or read.value is None:
            unread.add(at)
            continue
        stated.setdefault(at, {}).setdefault(m.group(1), []).append(read.value)
    return {at: (min(ends.get("start_X", [0.0])), max(ends.get("finish_X", [180.0])))
            for at, ends in stated.items() if at not in unread}


#: The block openers that start a **phase**, whose name ``phase=`` takes.
_PHASE_OPENERS = ("str", "STR", "dummy_str", "hkl_Is", "xo_Is", "d_Is")


def _phase_datasets(active: str, openers: list,
                    read: dict[int, str] | None = None) -> dict[str, tuple]:
    """Every phase block's name (:func:`_enclosing_phase`) with the datasets
    it sits in (``TopasModel.phase_datasets``)."""
    out: dict[str, list] = {}
    for opener in openers:
        if opener["kw"] in _PHASE_OPENERS:
            name = _enclosing_phase(active, openers, opener.start(), read)
            at = out.setdefault(name, [])
            if (ds := _dataset_at(openers, opener.start())) not in at:
                at.append(ds)
    return {name: tuple(ds) for name, ds in out.items()}


def _made_name(ordinal: int, taken) -> str:
    """The name of a ``str`` that states no ``phase_name``: ``phase N``, the
    N-th ``str`` of the file, or the next N no phase of the file goes by."""
    while f"phase {ordinal}" in taken:
        ordinal += 1
    return f"phase {ordinal}"


def _tchz_calls(unquoted: str, active: str, symbols: dict[str, float],
                openers: list, read: dict[int, str] | None = None) -> list[TopasTCHZ]:
    """Every ``TCHZ_Peak_Type(…)`` call, read into a :class:`TopasTCHZ`."""
    calls = []
    for m in re.finditer(r"\bTCHZ_Peak_Type\s*\(", unquoted):
        args = _call_args(unquoted, m.end() - 1)
        if args is None:
            continue
        values: list = []
        vary: list = []
        if len(args) == 12:
            for name, raw in zip(args[0::2], args[1::2], strict=True):
                values.append(_slot_value(raw, symbols))
                # a name flags a value for refinement, never an equation (§2.4)
                named = (None if raw.startswith("=")
                         else re.sub(r"[@!,\s`]", "", name) or None)
                vary.append(_flag(name, "`" if "`" in raw else None,
                                  named=named))
        calls.append(TopasTCHZ(
            args=tuple(args), values=tuple(values), vary=tuple(vary),
            phase=_enclosing_phase(active, openers, m.start(), read),
            dataset=_dataset_at(openers, m.start())))
    return calls


def _lp_calls(unquoted: str, symbols: dict[str, float], openers: list) -> list:
    """Every ``LP_Factor(c)`` or ``LP_Factor(name, c)`` call, as
    ``TopasModel._lp_calls``. The angle is the last argument of both forms, as
    TOPAS's other macros of one value state theirs."""
    calls = []
    for m in re.finditer(r"\bLP_Factor\s*\(", unquoted):
        args = _call_args(unquoted, m.end() - 1)
        if args is None:
            continue
        angle = _slot_value(args[-1].strip(), symbols) if len(args) in (1, 2) else None
        if angle is not None and not math.isfinite(angle):
            angle = None
        calls.append((_dataset_at(openers, m.start()),
                      f"LP_Factor({', '.join(a.strip() for a in args)})", angle))
    return calls


def _the_lp_factor(model: TopasModel, datasets: set) -> tuple[float | None, list[str]]:
    """The one ``LP_Factor`` angle the ``datasets`` state, and the calls that
    leave it open: several angles, or one that does not resolve. A call above
    every dataset (``None``) holds for all of them."""
    read = next((a for _, _, a in model._lp_calls if a is not None), None)
    if not model._lp_calls or model.lp_factor != read:   # set by the caller
        return model.lp_factor, []
    calls = [c for c in model._lp_calls if c[0] is None or c[0] in datasets
             or None in datasets]
    angles = {angle for _, _, angle in calls}
    if len(angles) == 1 and None not in angles:
        return angles.pop(), []
    return None, list(dict.fromkeys(text for _, text, _ in calls))


def _lp_polarization(angle: float) -> float:
    """rietx's K for ``LP_Factor(angle)``: 1/(1 + cos² angle), measured against
    TOPAS 6's own intensities (:mod:`.topas_refined`)."""
    return 1.0 / (1.0 + math.cos(math.radians(angle)) ** 2)


def _the_beam(model: TopasModel) -> float | None:
    """The wavelength of the file's one beam: its emission lines' or its tube
    macro's. ``None`` where neither is stated, and for a file of several
    datasets, whose lines the model does not sort by dataset."""
    from ...schemas.instrument import _KA_DOUBLETS

    if model.n_datasets > 1:
        return None
    return model.wavelength or _KA_DOUBLETS.get(model.anode or "", (None,))[0]


def _secondary_radii(unquoted: str, masked: str, symbols: dict[str, float],
                     openers: list) -> tuple[list[float], list[tuple], list]:
    """The secondary radii the file states (``TopasModel.secondary_radii``),
    the ``Radius`` calls and ``Rs`` statements that give none
    (``radius_unread``), and the
    dataset each radius is stated in (``secondary_radius_datasets``).

    ``Rs`` is a statement only where it opens one: where the text before it
    ends a statement rather than continuing an expression, so the ``Rs`` of
    ``… Cos(Th) / Rs - 0.002;`` is a use of the radius, not a value of it.
    The value is read with :func:`_read_tail`, the one grammar, across a line
    break as TOPAS reads it.

    ``Radius(r)`` states one radius. In ``Radius(rp, rs)`` the second argument
    is ``Rs``: the order the Technical Reference prints, measured in TOPAS 6
    (issue #1650, 2026-12-25), where the peak shifts of a displaced specimen
    gave 200.00 mm for ``Radius(100, 200)`` and 100.00 mm for
    ``Radius(200, 100)``. An argument may be an equation.
    """
    radii: list[float] = []
    unread: list[tuple] = []
    datasets: list = []
    for m in re.finditer(r"\bRs\b(?=\s)", masked):
        before = unquoted[:m.start()].rstrip()
        if before and before[-1] in "+-*/^=(,<>&|":
            continue
        read = _read_tail(unquoted[m.end():], symbols)
        if read is not None and read.value is not None:
            radii.append(read.value)
            datasets.append(_dataset_at(openers, m.start()))
        else:
            # an ``Rs`` that opens a statement and has no value this reader
            # can read is refused as a ``Radius`` that does not resolve is,
            # not dropped: the file would otherwise read as stating no radius
            unread.append(("Rs",))
            _note_unread("Rs", read, symbols)
    for m in re.finditer(r"\bRadius\s*\(", unquoted):
        args = _call_args(unquoted, m.end() - 1) or []
        values = tuple(_slot_value(a, symbols) for a in args)
        if len(values) in (1, 2) and values[-1] is not None:
            radii.append(values[-1])
            datasets.append(_dataset_at(openers, m.start()))
        else:
            unread.append(values)
            if values and values[-1] is None:
                symbols.unread.setdefault("Radius", symbols.unread.get(args[-1], ""))
    return radii, unread, datasets


def _line_numbers(stripped: str, active: str):
    """``offset in active -> the line of the file``, or None where it is not
    certain. ``stripped`` has the file's own lines and ``active`` may have fewer
    (an equation over several lines is joined) or more (a loop is written out).
    Where the counts agree the lines do too, and elsewhere a line is known by its
    text, if the file holds it once."""
    lines = [" ".join(ln.split()) for ln in stripped.split("\n")]
    aligned = len(lines) == active.count("\n") + 1

    def line_of(offset: int) -> int | None:
        text = " ".join(_line_at(active, offset).split())
        n = active.count("\n", 0, offset)
        if aligned and lines[n] == text:
            return n + 1
        return lines.index(text) + 1 if lines.count(text) == 1 else None
    return line_of


def _line_at(text: str, offset: int) -> str:
    """The line of ``text`` holding ``offset``, to quote."""
    end = text.find("\n", offset)
    return text[text.rfind("\n", 0, offset) + 1:
                end if end >= 0 else len(text)].replace("\r", " ").strip()


def _stated_text(keyword: str, value: str, text: str, mask: str):
    """The match of ``value`` after the first ``keyword`` of ``mask`` that has
    one, off ``text``, or None."""
    return next((m for k in re.finditer(rf"\b{keyword}\b", mask)
                 if (m := re.compile(rf"\s+{value}").match(text, k.end()))), None)


def _stated_at(keyword: str, text: str, mask: str, read: _Read | None,
               symbols: dict[str, float]) -> int:
    """Where ``text`` states ``keyword`` as ``read``: the first in ``mask`` with a
    value of the grammar after it, or the first where ``read`` is None. -1 where
    ``mask`` holds none."""
    found = [m.end() for m in re.finditer(rf"\b{re.escape(keyword)}\b", mask)]
    return next((end - len(keyword) for end in found
                 if read is None or _read_tail(text[end:], symbols) is not None),
                found[0] - len(keyword) if found else -1)


def _line_stating(text: str, mask: str, keyword: str, read: _Read | None) -> str:
    """The line of ``text`` that states ``keyword`` as ``read``, to quote, the
    keyword looked for in ``mask``."""
    lines = [_line_at(text, m.start())
             for m in re.finditer(rf"\b{keyword}\b", mask)]
    return next((ln for ln in lines if read and (read.expr or "") in ln), lines[0])


def _emission_lines(active: str, masked: str,
                    symbols: dict[str, float]) -> tuple[list, list[tuple]]:
    """Every ``la … lo …`` line of the emission profile, in file order.

    Located on THE masked text — so an ``la`` inside a quoted path or a macro's
    arguments is not one — and read off ``active`` at the same offsets, which is
    the invariant :func:`_masked` exists to provide.

    Each line's text runs to the next ``la`` token, so one line's ``lo`` can
    never be read off the next's; both values go through :func:`_read_tail`, the
    one grammar, rather than through a bare-number regex. The predecessor's
    ``\\bla\\s+NUM\\s+lo\\s+(NUM)`` demanded a literal number for ``la`` and so
    matched no profile whose lines are named or flagged — **16 of the 606
    archive files** state an emission profile and came back with no wavelength
    at all.

    Beside the lines, ``(index, keyword, offset, read)`` for each ``la`` and
    ``lo`` the file states and this reader cannot read, for the caller to judge:
    its value here is None, as an absent one's is.
    """
    starts = [m.start() for m in re.finditer(r"\bla\b", masked)]
    lines, unread = [], []
    for i, start in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else len(active)
        segment, mseg = active[start:end], masked[start:end]
        lo = re.search(r"\blo\b", mseg)
        first = lo.start() if lo else len(segment)
        area = _read_tail(segment[len("la"):first], symbols)
        wavelength = _read_tail(segment[lo.end():], symbols) if lo else None
        unread += [(i, keyword, start + at, read) for keyword, read, at in (
            ("la", area, 0), *([("lo", wavelength, lo.start())] if lo else []))
            if read is None or read.value is None]
        lines.append(TopasEmissionLine(
            area=area.value if area else None,
            wavelength=wavelength.value if wavelength else None,
            lo_ref=bool(re.search(r"\blo_ref\b", mseg))))
    return lines, unread


def _reference_line(lines: list, unread=frozenset()) -> int | None:
    """The index of the profile's *reference* line — the one TOPAS's ``Lam`` takes.

    The reference is explicit about which line that is: ``Lam`` "is taken from
    the emission profile line with the **largest ``la`` value**", and ``lo_ref``
    "marks a specific line's ``lo`` as the one to use as the reference
    wavelength instead". Neither rule is "the first one written".

    Taking ``lo[0]`` was right in the archive by accident — a CuKα doublet is
    conventionally written ``la 0.6605`` then ``la 0.3395``, so the larger area
    happens to come first — and **51 of the 606 files** state more than one
    line, none of which is obliged to be ordered that way. An accident that
    survives a test suite is the class this reader keeps finding.

    ``unread`` holds ``(index, keyword)`` for each ``la`` and ``lo`` the file
    states and this reader could not read. Where the answer turns on one it is
    None: the reference line's own ``lo``, or an ``la`` beside another line's,
    since the largest is then not known. Taking the line that did read gave a
    CuKα doublet its Kα2 (WP-1455). A line that states no ``lo`` contributes
    nothing, and a profile no line of which states one is None.
    """
    stated = [i for i, ln in enumerate(lines)
              if ln.wavelength is not None or (i, "lo") in unread]
    if not stated:
        return None
    if marked := [i for i in stated if lines[i].lo_ref]:
        return marked[0]
    if len(stated) > 1 and any((i, "la") in unread for i in stated):
        return None
    return max(stated, key=lambda i: (
        lines[i].area if lines[i].area is not None else -math.inf))


#: A macro that states an emission profile whose lines the file does not give.
_PROFILE_MACRO = re.compile(
    rf"\b(?:{_EMISSION_MACRO.pattern}|" + "|".join(sorted(
        next(f.macros for f in _coverage.FEATURES if f.name == "emission profile"),
        key=len, reverse=True)) + r")\s*\(|\bNo_Th_Dependence\b")


def _emission_profiles(masked: str, unquoted: str, openers: list, lines: list,
                       ) -> tuple[list, set[int]]:
    """``TopasModel._profiles``, and the indices of the lines whose ``lo`` is
    an angle.

    A profile is the ``la`` lines of one ``lam`` card. The reference line comes
    first (:func:`_reference_line`), as the line whose weight
    :class:`~rietx.schemas.instrument.EmissionLine` fixes at 1. One line whose
    ``la`` or ``lo`` is unstated or unread, or that is no wavelength and area,
    leaves the whole profile ``None``. So does ``no_th_dependence``, or its
    macro ``No_Th_Dependence``, under which TOPAS 6 draws a line ``lo``
    degrees from the peak (issue #1650).
    """
    starts = [m.start() for m in re.finditer(r"\bla\b", masked)]
    cards = [m.start() for m in re.finditer(r"\blam\b", masked)]
    blocks = [o.start() for o in openers]

    def last(offsets: list[int], at: int) -> int:
        return max((o for o in offsets if o <= at), default=-1)

    groups: dict[tuple[int, int], list[int]] = {}
    for i, at in enumerate(starts):
        groups.setdefault((last(blocks, at), last(cards, at)), []).append(i)
    profiles, angles = [], set()
    for (block, card), members in groups.items():
        start = max(block, card, 0)
        end = min((o for o in (*blocks, *cards) if o > starts[members[-1]]),
                  default=len(masked))
        stated = None
        if re.search(r"\b(?:no_th_dependence|No_Th_Dependence)\b", masked[start:end]):
            angles.update(members)
        else:
            own = [lines[i] for i in members]
            if all(ln.area is not None and 0.0 <= ln.area < math.inf
                   and ln.wavelength is not None and 0.0 < ln.wavelength < math.inf
                   for ln in own):
                first = own.pop(_reference_line(own))
                if first.area > 0.0:
                    stated = tuple((ln.wavelength, ln.area) for ln in (first, *own))
        profiles.append((_dataset_at(openers, starts[members[0]]), stated))
    profiles += [(_dataset_at(openers, m.start()), None)
                 for m in _PROFILE_MACRO.finditer(unquoted)]
    return profiles, angles


def _the_lines(model: TopasModel, datasets: set) -> tuple | None:
    """The emission lines the ``datasets`` state, as ``TopasModel._profiles``
    holds them, or ``None`` where they state none that can be read, or several
    different ones."""
    stated = {lines for d, lines in model._profiles
              if d is None or d in datasets or None in datasets}
    return stated.pop() if len(stated) == 1 else None


def _cell_macro(chunk: str, symbols: dict[str, float],
                symbol_reads: dict[str, _Read] | None = None,
                ) -> tuple[dict, dict] | None:
    """The cell and refine flags a cell macro states, or None if it states no
    complete one.

    The first macro in :data:`_CELL_MACROS` that reads completely wins, which is
    deterministic and only ever matters in a chunk holding two. A macro whose
    argument count does not match its entry does **not** read: the arity is part
    of what the reference states, and taking "the first and last argument that
    happened to parse" is how a two-argument reading of a one-argument macro
    would put an unrelated number in ``c``.

    Every key the macro couples takes the flag of the argument it came from, so
    a refined ``Cubic(@ 4.15)`` refines all three edges rather than only ``a``.
    An angle the macro's symmetry fixes takes no flag at all, because the file
    states no parameter for it — the one exception being ``Rhombohedral``, where
    the angle *is* an argument and so carries its own.

    An argument written as an equation (``Cubic(=lp;)``) has no flag of its
    own, so it takes the one the cell lines take in that case: refined where
    any declared parameter the equation reaches is (``symbol_reads``,
    :func:`_reach`).
    """
    for name, macro in _CELL_MACROS.items():
        if not (m := re.search(rf"\b{name}_?\(", chunk)):
            continue
        args = _call_args(chunk, m.end() - 1)
        if args is None or len(args) != len(macro.slots):
            continue
        reads = [_read_tail(arg, symbols) for arg in args]
        if any(r is None or r.value is None for r in reads):
            continue
        cell: dict[str, float] = dict(macro.angles)
        vary: dict[str, bool] = {}
        for keys, read in zip(macro.slots, reads):
            for key in keys:
                cell[key] = read.value
                if read.vary is not None:
                    vary[key] = read.vary
                elif symbol_reads and any(
                        symbol_reads[r].vary
                        for r in _reach(read, symbol_reads)):
                    vary[key] = True
        # Emitted in `_CELL_KEYS` order, so a macro-stated cell iterates the
        # same way a line-stated one does whatever order the table filled it in.
        return {k: cell[k] for k in _CELL_KEYS if k in cell}, vary
    return None


# --------------------------------------------------- whitespace-insensitive scan

#: A ``macro name [(...)] { ... }`` definition head. The body is brace-balanced
#: and excised by :func:`_excise_macro_defs`, so this only has to find the open.
_MACRO_DEF = re.compile(r"\bmacro\b\s*\w*\s*(?:\([^)]*\))?\s*\{")


def _blank(text: str) -> str:
    """Replace every non-newline character with a space, so a span can be
    removed from a token scan without moving any line or shifting any offset."""
    return re.sub(r"[^\n]", " ", text)


def _excise_macro_defs(text: str) -> str:
    """Blank ``macro name [(...)] { ...balanced... }`` definitions (WP-1118).

    A macro definition is neither a phase nor a dataset, so it must not open or
    end a block — and its body's ``site`` and cell tokens must not be swept into
    whatever phase held it. Removed here, before the file is split, with a
    brace counter rather than a regex because a macro body may itself nest
    braces. An unterminated definition (a truncated file) blanks to EOF, which
    is a loud absence rather than a bad parse.
    """
    out: list[str] = []
    i, n = 0, len(text)
    while i < n:
        m = _MACRO_DEF.search(text, i)
        if not m:
            out.append(text[i:])
            break
        out.append(text[i:m.start()])
        depth, j = 0, m.end() - 1          # j points at the opening '{'
        while j < n:
            if text[j] == "{":
                depth += 1
            elif text[j] == "}":
                depth -= 1
                if depth == 0:
                    j += 1
                    break
            j += 1
        out.append(_blank(text[m.start():j]))
        i = j
    return "".join(out)


#: A cell key at the **start of its own line** — where the real cell edges
#: resume below a site block. It ends a ``site`` segment (see :func:`_blank_sites`):
#: a continuation like ``beq b 0.5`` starts with ``beq`` and is site text, while
#: ``b 6.0`` starts with the edge itself and is the cell. The two-letter keys
#: precede the one-letter ones so ``\b`` never truncates ``al``/``be``/``ga``.
_CELL_LINE_START = re.compile(r"(?m)^[ \t]*(?:al|be|ga|a|b|c)\b")


#: What a scan for equations meets: a comparison, which is no ``=``, what ends or
#: outlives an equation, and a line opening with a keyword and its value.
_EQUATION_TOKEN = re.compile(
    r"[<>=!]=|[=;(){}]|\n[ \t]*(?:prm|local|existing_prm|site|occ|str|xdd|la|lo|lh|lg|bkg|Rs|"
    + "|".join(sorted(map(re.escape, {*_coverage.PHASE_SCOPE, *_DECLARING_KEYWORDS,
                                      *_ADP_KEYS, *_MOMENT_KEYS}),
                      key=len, reverse=True))
    + r")[ \t]+(?:[@!][ \t]*)?[\w.\"]")


def _equation_spans(text: str) -> list[tuple[int, int]]:
    """Where each equation's text stands in ``text``, between its ``=`` and its
    ``;``. ``text`` has its strings blanked. An ``=`` that no ``;`` answers
    before a brace, the parenthesis around it or the next ``=`` opens none, so
    one missing ``;`` does not swallow the cards after it. Nor does one whose
    text is already whole where the next line opens with a card: ``scale 0.02``
    under ``= 2`` is a scale, and under ``= 2 *`` a product."""
    spans: list[tuple[int, int]] = []
    start, depth = None, 0
    for m in _EQUATION_TOKEN.finditer(text):
        token = m.group()
        if token == "=" or (token == "!=" and start is None):   # `beq != 0.5;`
            start, depth = m.end(), 0
        elif start is None:
            continue
        elif token[0] == "\n":
            before = text[start:m.start()].rstrip()
            if depth == 0 and before and before[-1] not in "+-*/^%,<>=&|?:":
                start = None
        elif token in "{}":
            start = None
        elif token == "(":
            depth += 1
        elif token == ")":
            depth -= 1
            if depth < 0:
                start = None
        elif token == ";":
            spans.append((start, m.start()))
            start = None
    return spans


def _one_line_equations(text: str) -> str:
    """``text`` with every equation on one line, offset-for-offset. TOPAS takes
    a line break inside an equation as a space, and :data:`_TAIL_EQUATION` and
    the cell scan stop at one."""
    out, at = [], 0
    for start, end in _equation_spans(_unquoted(text)):
        out += [text[at:start], text[start:end].replace("\n", " ")]
        at = end
    return "".join([*out, text[at:]])


#: The value of a ``space_group`` or ``phase_name``: the string where it is
#: quoted. An unquoted one runs to the end of its line, or to a keyword or a
#: library macro that is read wherever it stands, so ``phase_name Foo scale
#: 0.01`` still states a scale.
_NAMING_VALUE = re.compile(
    r'\b(?:space_group|phase_name)[ \t]+("[^"\n]*"|[^"\n]+?(?=["\n]|\Z|[ \t]+(?:'
    r"(?:phase_name|space_group|mag_space_group|scale|weight_percent|prm|local"
    rf"|existing_prm)\b|{_MACRO_CALL.pattern})))")


def _outside_equations(text: str) -> str:
    """``text`` with its strings, its ``space_group`` and ``phase_name`` values
    and the text of its equations blanked, offset-for-offset: where a keyword is
    a keyword. A name in an equation is a parameter's, whatever it is spelled
    like, so no scan for a keyword reads one (WP-1455)."""
    masked = _unquoted(text)
    out, at = [], 0
    for start, end in _equation_spans(masked):
        out += [masked[at:start], _blank(masked[start:end])]
        at = end
    masked = "".join([*out, masked[at:]])
    for m in _NAMING_VALUE.finditer(text):
        if masked[m.start()] == text[m.start()]:            # not in an equation
            masked = masked[:m.start(1)] + _blank(m[1]) + masked[m.end():]
    return masked


#: One attribute of the value before it, with the write-back tick, the ``_esd``
#: and the ``;`` that may stand between (``min 3.61; max 3.66;``), and the number
#: TOPAS wrote after its equation. ``min`` and ``max`` are the two read.
_ATTRIBUTE = re.compile(
    rf"`?(?:_[^\s;{{}}]*)?\s*(?:;\s*)?\b(?P<kw>min|max|del|update|stop_when|val_on_continue)\b"
    rf"(?P<value>\s*(?:=[^;]*;(?:\s*:\s*{_NUM}`?)?|{_NUM}`?))")

#: The keywords that take one value, bar ``occ``, whose next word is a species.
_VALUE_KEYWORDS = (*(k for k in _DECLARING_KEYWORDS if k not in ("prm", "local", "occ")),
                   *_ADP_KEYS, *_MOMENT_KEYS, "la", "lo", "lh", "lg")

#: A ``prm`` or ``local`` with the name it declares and its value, in a text
#: whose equations are blank. One of neither form runs to the end of its line.
_PRM_STATEMENT = re.compile(
    rf"\b(?:prm|local)\b(?:\s*{_FLAG}?(?:{_NAME}\s*)?{_FLAG}?"
    rf"(?:=[^;\n]*;(?:\s*:\s*{_NUM}`?)?|{_NUM}`?)|[^\n]*)"
    r"|\bexisting_prm\b[^;\n]*;?")

#: The words that are names by their place and may be spelled like a keyword: a
#: site's label, an ``occ``'s species, and the parameter's name between a
#: keyword and its value (``x y 0.3``). Matched left to right, so a name used up
#: here is not read as the keyword opening the next match.
_NAMED_SLOT = re.compile(
    rf"\b(?:site|occ)\s+(\S+)"
    rf"|\b(?:{'|'.join(_VALUE_KEYWORDS)})\b"
    rf"\s*{_FLAG}?({_NAME})(?=\s+{_FLAG}?{_NUM}|\s*{_FLAG}?=)")


def _blank_calls(text: str) -> str:
    """``text`` with each ``name(…)`` blank to the parenthesis that closes it, or
    to the first one after it where none does."""
    closes: dict[int, int] = {}
    opened: list[int] = []
    for m in re.finditer(r"[()]", text):
        if m.group() == "(":
            opened.append(m.start())
        elif opened:
            closes[opened.pop()] = m.end()
    out, at = [], 0
    for m in re.finditer(r"\b\w+\(", text):
        end = closes.get(m.end() - 1) or text.find(")", m.end()) + 1
        if m.start() >= at and end:
            out += [text[at:m.start()], _blank(text[m.start():end])]
            at = end
    return "".join([*out, text[at:]])


def _masked(text: str) -> str:
    """**The** masked text every token scan reads (WP-1118).

    The scan is token-oriented — a key wherever it sits, because TOPAS is
    whitespace-insensitive and ``a 5.4 b 6.1 c 7.2`` is a whole cell on one
    line. With the line anchor gone, the *only* safety is that every span a key
    (or a ``site`` token) must not be read from is blanked first, once, into a
    text every scan shares — the cell-key scan, the site split, the fields of a
    site, and the file-level site count — so a span nobody blanked cannot be
    read by one scan while another is safe. The unmasked text stays for the
    values, each read at the offset its keyword was found at, and for the
    messages, which quote the original line. Blanked here, offset-for-offset
    (:func:`_blank`):

    * a ``"…"`` string, so the ``a`` in ``space_group "P21/a"``, or the word in
      ``xdd "C:\\data\\site\\run1.xy"``, or a phase name, is not a token;
    * the ``space_group`` and ``phase_name`` **values**, over the same span the
      reader's own value-regexes consume, so an unquoted Hermann-Mauguin symbol
      ``P 1 21/c 1`` does not read ``/c 1`` as ``c = 1.0`` — legal, and the
      reader's own regex accepts it, so the mask has to know the spelling too;
    * an equation's text (:func:`_outside_equations`), so ``occ Ni = q;`` holds
      no ``q``, and ``b = Get(a);`` states ``b`` and no ``a``;
    * a macro's parenthesised arguments, so a named ``a`` in ``Cubic_(a, …)`` is
      the macro's argument and ``site`` in ``Out_X_Ycalc("site.xy")`` is not a
      site (the reason the cell scan's line anchor once existed);
    * a ``prm``/``local`` declaration, so ``prm a 0.9`` declares a symbol and is
      not an ``a`` line, and an ``existing_prm`` edit to its ``;``, so
      ``existing_prm a += 1;`` is not one either;
    * a word that is a name by its place (:data:`_NAMED_SLOT`), so ``x y 0.3``
      states no ``y``.

    A ``site`` **segment** is not blanked here — the site split and the count
    need the ``site`` tokens to survive. :func:`_blank_sites` blanks the segments
    on top of this, for the cell scan alone.
    """
    # The names first: a macro's blanked arguments would leave a keyword whose
    # value they are next to the keyword after them.
    masked = _NAMED_SLOT.sub(
        lambda m: m.group()[:-len(m[1] or m[2])] + _blank(m[1] or m[2]),
        _outside_equations(text))
    masked = _blank_calls(masked)
    return _PRM_STATEMENT.sub(lambda m: _blank(m.group()), masked)


def _blank_sites(masked: str) -> str:
    """``masked`` with each ``site`` **segment** blanked, for the cell-key scan.

    A ``site`` declaration does not end at the newline: its fields may continue
    on the next line (``beq b 0.5`` on its own), and the ``b`` there naming the
    ``beq`` parameter is not the cell edge ``b`` (WP-1118). So the segment runs
    from a ``site`` token to the next ``site``, the chunk end, **or** the next
    line that begins with a cell edge — whichever comes first. The last of those
    is the one refinement to the reviewer's "to the next site or block end":
    where the site block sits *above* the cell lines, "block end" would blank the
    real ``a``/``b``/``c`` below it and default the cell, so the segment stops
    where the edges resume at a line start instead.
    """
    site_pos = [m.start() for m in re.finditer(r"\bsite\b", masked)]
    if not site_pos:
        return masked
    cell_pos = [m.start() for m in _CELL_LINE_START.finditer(masked)]
    chars = list(masked)
    for i, start in enumerate(site_pos):
        nxt_site = site_pos[i + 1] if i + 1 < len(site_pos) else len(masked)
        nxt_cell = next((p for p in cell_pos if p > start), len(masked))
        for j in range(start, min(nxt_site, nxt_cell)):
            if chars[j] != "\n":
                chars[j] = " "
    return "".join(chars)


def _cell_search_text(chunk: str) -> str:
    """The cell-scan view of a chunk: :func:`_masked` with the ``site`` segments
    blanked on top (:func:`_blank_sites`). Kept as a named successor so a test
    can pin what survives a chunk without a whole file per hole."""
    return _blank_sites(_masked(chunk))


_CELL_KEYS = ("a", "b", "c", "al", "be", "ga")

#: TOPAS's cell keys spelled the way `crystallography.symmetry` keys its ties.
#: The two vocabularies meet here and nowhere else, so a comparison against the
#: constraint table cannot quietly compare ``ga`` with ``gamma`` and conclude
#: nothing is tied.
_CELL_KEY_LONG = {"a": "a", "b": "b", "c": "c",
                  "al": "alpha", "be": "beta", "ga": "gamma"}


def _symmetry_reproduces(space_group: str, target: str, source: str) -> bool:
    """Would this phase's own symmetry tie ``target`` to ``source`` anyway?

    ``Get`` resolution copies a **value**; the constraint that produced it does
    not reach the model, so ``b = Get(a);`` builds a ``b`` that is merely
    *numerically equal* to ``a``. Whether that loses anything turns entirely on
    the space group, which is why this asks it rather than reporting every
    coupling: under ``P 4/m m m`` rietx ties ``b ← a`` itself, so the built
    model states exactly what the file did and there is nothing to report;
    under ``P 1`` it does not, and ``a`` refines away from a frozen ``b`` —
    a third thing neither the file nor rietx meant.

    Ties are followed to their **root**, because a tie table names one
    representative and not every pair: cubic ties both ``b`` and ``c`` to ``a``,
    so ``c = Get(b);`` is reproduced even though no entry says ``c → b``. An
    angle pair is also reproduced where symmetry fixes *both* to the same
    constant — they then move together by not moving at all, which is what the
    file said.

    A symbol this package cannot resolve returns False, i.e. **report**. Not
    being able to show that the model carries the coupling is not the same as
    showing that it does, and the quiet answer is the one this reader owes an
    argument for.
    """
    try:
        import gemmi

        from ...crystallography.symmetry import cell_constraints
        cons = cell_constraints(gemmi.SpaceGroup(space_group))
    except Exception:
        return False

    def root(key: str) -> str:
        seen: set[str] = set()
        while key in cons.ties and key not in seen:
            seen.add(key)
            key = cons.ties[key]
        return key

    lo_t, lo_s = _CELL_KEY_LONG[target], _CELL_KEY_LONG[source]
    if lo_t in cons.ties and root(lo_t) == root(lo_s):
        return True
    fixed = cons.fixed_angles
    return lo_t in fixed and lo_s in fixed and fixed[lo_t] == fixed[lo_s]


def _cell_reads(chunk: str, mask: str, located: str, symbols: dict[str, float]
                ) -> tuple[dict[str, float | None], list[tuple]]:
    """``{key: value}`` for the cell ``chunk`` states, raising nothing, for
    recording what a :class:`SkippedBlock` carried, and ``(keyword, offset,
    read)`` for each part of it this reader cannot read.

    ``mask`` is the chunk's cell mask and ``located`` its text with the equations
    blank. A key that cannot be read is kept as None, whatever its form, and so
    is every edge of a cell macro that does not read: a block that states a cell
    is one :func:`to_structure` refuses to drop, and that does not turn on how
    the cell is written (WP-1455).
    """
    out: dict[str, float | None] = {}
    lost: list[tuple] = []
    for key in _CELL_KEYS:
        read = _read(key, chunk, symbols, out, mask=mask)
        at = _stated_at(key, chunk, mask, read, symbols)
        if at < 0:
            continue
        out[key] = read.value if read is not None else None
        if out[key] is None:
            lost.append((key, at, read))
    if "a" not in out:
        for name in (*_CELL_MACROS, *_UNDEFINED_CELL_MACROS):
            if not (m := re.search(rf"\b{name}_?\(", located)):
                continue
            if macro := _cell_macro(chunk, symbols):
                return {**macro[0], **out}, lost
            slots = _CELL_MACROS[name].slots if name in _CELL_MACROS else [_CELL_KEYS]
            out = {**{k: None for slot in slots for k in slot}, **out}
            lost.append((name, m.start(), None))
            break
    return out, lost


def _unsettled(said, phases) -> dict[str, list[str]]:
    """Each doubt a slot was read under, with the values it bears on."""
    out: dict[str, list[str]] = {sentence: [] for sentence in said}
    for phase in phases:
        slots = [(f"phases.{phase.name}."
                  + (k if k in ("scale", "weight_percent") else f"cell.{k}"), r)
                 for k, r in phase.stated.items()]
        for i, site in enumerate(phase.sites):
            slots += [(f"phases.{phase.name}.sites.{i}.{k}", r)
                      for k, r in site.stated.items()]
        for where, read in slots:
            for sentence in read.doubt:
                out.setdefault(sentence, []).append(where)
    return out


def read_topas_inp(path: str | Path, *,
                   diagnostics: list[Diagnostic] | None = None) -> TopasModel:
    """Parse a ``.inp``. Raises :class:`TopasInpError` naming the file and line.

    Parameters
    ----------
    path
        The ``.inp`` file.
    diagnostics
        A list that gains a :class:`Diagnostic` for each spelling the read translated
        and each block or value it left out. The model is the same without it. ``None``
        collects none.

    Notes
    -----
    Pass ``diagnostics=`` a list to record the repairs this reader makes on a
    successful parse — the ones the model carries but a caller reading it back
    cannot tell from a stated value (the same channel
    :func:`~rietx.crystallography.cif.structure_from_cif` and
    :func:`~rietx.io.readers.read_pattern` take). Each distinct rewritten species
    (``occ La+3`` read as ``La3+``, IUCr digit-first order) appends one
    ``TOPAS_SPECIES_NORMALISED`` naming the substitution and every atom path it
    touched; each translated space-group origin suffix (``Pn-3mZ`` → ``Pn-3m:2``,
    which *selects* the origin — dropping it silently takes the other) appends
    one ``TOPAS_ORIGIN_TRANSLATED``. Each ``str`` block with a space group and a
    cell and no ``phase_name`` is read as ``phase N``, the file's N-th ``str``,
    and appends one ``TOPAS_PHASE_UNNAMED``. Each one that could not be read as a
    phase — recorded on ``model.skipped_blocks`` whether
    or not a list is passed, so the read never drops it in silence — also reports
    one ``TOPAS_BLOCK_SKIPPED`` naming what it lacked and what it carried. A cell
    key read through ``Get`` on another key (``b = Get(a);``) appends one
    ``TOPAS_CELL_COUPLING_DROPPED`` — but **only** where the phase's space group
    does not tie the pair itself, because where it does the built model states
    what the file stated and there is nothing to report
    (:func:`_symmetry_reproduces`). A value read from a parameter an
    ``existing_prm`` changes in a way this reader could not follow, or from one
    the file gives several values, appends one ``TOPAS_VALUE_UNSETTLED`` quoting
    the statement. So does a ``weight_percent``, a cell limit or an emission
    line this reader cannot read, each read as absent, and an occupancy that may
    or may not be stated (:func:`_occupancy_stated`), read as 1. All of this
    happens whether or not a list is passed — the model is the same — so
    ``diagnostics`` makes it *visible*, it does not change what is built.

    The channel is the **report** arm of "report or refuse, never drop", not a
    way to turn a refusal into a silent drop. A stated-but-unreadable key still
    **refuses** here where the model uses it, whatever its form, a bare ``: 0``
    after an equation being no value (:func:`_read_tail`). One error names every
    such value of the file (:func:`_refuse_unreadable`). And :func:`to_structure` still refuses to build a
    ``Structure`` that omits a cell-bearing skipped block while other phases build
    (the weight fractions would no longer sum) — that refusal must hold whether
    or not a caller passed a list, so it is not routed through the channel.
    """
    path = Path(path)
    try:
        raw_bytes = path.read_bytes()
    except OSError as exc:
        raise TopasInpError(f"{path}: cannot read: {exc}") from exc
    # `base.decode` is the seam `head()` already goes through, shared rather
    # than duplicated: a `read_text(encoding="utf-8")` on a UTF-16 export gave
    # zero phases and `to_structure` then reported "a Pawley or indexing-only
    # .inp is legal and has none" — a confident wrong diagnosis of a decode
    # failure, which is the class this reader exists to remove.
    raw, codec, _bom = decode(raw_bytes)
    # What a mark cannot name is refused, per `io/CLAUDE.md`'s `xy` row:
    # ASCII-range UTF-16 is *valid* UTF-8 with interleaved NULs, so a surviving
    # NUL means no byte-order mark said which of LE and BE this is. Guessing is
    # a repair this reader could not say it made.
    if "\x00" in raw:
        raise TopasInpError(
            f"{path}: not text this reader can decode — NUL bytes survive a "
            f"{codec} decode, which is what an ASCII-range UTF-16 export with "
            f"no byte-order mark looks like. Re-save it as UTF-8.")
    # Macro definitions are excised before anything reads the text: they open no
    # block (so they may not end a `str`), and their bodies' `site`/cell tokens
    # are not any phase's — see `_excise_macro_defs`.
    # The pre-processor runs before any of the grammar is true, so what it does
    # to the text is checked before the text is read. Macro definitions come out
    # first (their bodies legitimately hold `#m_*` directives and conditionals
    # of their own), then what is left has to be text this reader can resolve.
    stripped = strip_comments(raw)
    refuse_unevaluable_directives(_excise_macro_defs(stripped), path)
    conditionals = _resolve_conditionals(stripped, path)
    active = _one_line_equations(expand_str_macros(
        _excise_macro_defs(conditionals.text), conditionals.text, path))
    # Where a card attaches is decided before any card is read: the block split
    # below *is* the assumption that a card belongs to the block it sits in.
    unplaced = _unplaced_edits(active, stripped)
    written = active
    active, inserted = expand_for_loops(active, path)
    refuse_moved_attachment(active, path)
    # THE masked text, built once and sliced by every token scan below (the
    # cell-key scan, the site split, the file-level site count) — offset-for-
    # offset with `active`, so a slice of one indexes the other. The mask is the
    # invariant that keeps a token-oriented scan honest; see `_masked`.
    masked = _masked(active)
    outside = _outside_equations(active)
    model = TopasModel(path=str(path))
    # The declarations, whole: the values every resolver takes, and the refine
    # flag a value resolved *through* one of them has to inherit (`_symbol_reads`).
    symbol_reads, _, symbols = _declarations(active, unplaced)
    model.symbols = dict(symbol_reads)

    symbols.macros = _macro_bodies(conditionals.text)
    macro_cards = _macro_cards(symbols.macros)
    macro_names = {name for name, _ in macro_cards}
    line_of = _line_numbers(stripped, active)
    #: Every value the file states and this reader cannot read, for one refusal
    #: at the end that names them all (:func:`_refuse_unreadable`).
    unreadable: list[_Unreadable] = []

    def topas_can_run(read: _Read | None, cause: str) -> bool:
        """Whether TOPAS has a value for an equation this reader does not
        evaluate: not over a name nothing declares, nor in a cycle."""
        return (read is not None and read.expr is not None and "no `;`" not in cause
                and "does not declare" not in cause and "a cycle" not in cause)

    def refuse(what: str, keyword: str, at: int, tail: str, read: _Read | None,
               absent: str = "", getters: dict[str, float] | None = None,
               into: list[_Unreadable] = unreadable) -> None:
        """Keep ``what`` for the refusal. ``at`` is where the value is stated in
        ``active``, ``tail`` the text after ``keyword``, and ``absent`` what the
        model holds where the file states no value, so that deleting it is not
        taken for a way out."""
        cause, fix = _why_unread(keyword, tail, read, symbols, getters)
        into.append(_Unreadable(
            at, line_of(at), what, _line_at(active, at), cause,
            f"{fix} {absent}".rstrip(), topas_can_run(read, cause)))

    def refuse_macro(phase_name: str, name: str, chunk: str, at: int, base: int,
                     into: list[_Unreadable] = unreadable) -> None:
        """Keep the cell macro ``name`` at ``chunk[at:]`` for the refusal: one of
        the format's that does not read, or a name that is not one of them."""
        what = (f"{phase_name}: " if phase_name else "") + "cannot read the cell from"
        lines = "ype the a/b/c/al/be/ga lines out instead."
        run = False
        if name in _CELL_MACROS:
            n_args = len(_CELL_MACROS[name].slots)
            args = _call_args(chunk, chunk.index("(", at)) or []
            why = (f"{name} takes {n_args} argument{'' if n_args == 1 else 's'}, "
                   f"each resolving to a number.")
            for arg in args if len(args) == n_args else ():
                read = _read_tail(arg, symbols)
                if read is None or read.value is None:
                    cause, _ = _why_unread(name, arg, read, symbols)
                    why, run = f"{why} {cause}", topas_can_run(read, cause)
                    break
            fix = f"Type `{name}({', '.join(['<number>'] * n_args)})`, or t{lines}"
        else:
            why = (f"{name}(...) is not one of this format's cell macros — "
                   f"{_CELL_MACRO_LIST} are the ones this reader reads, and "
                   f"nothing establishes which cell key each argument carries.")
            fix = f"T{lines}"
        into.append(_Unreadable(base + at, line_of(base + at), what,
                                _balanced_call(chunk, at), why, fix, run))

    def own_cell(chunk: str, at: int) -> bool:
        """Whether the cell macro called at ``chunk[at:]`` is the file's own and
        states a cell key, so that ``refuse_hidden`` names it."""
        name = re.match(r"\w+", chunk[at:]).group()
        return not {*_CELL_KEYS}.isdisjoint(
            _macro_called(macro_cards, chunk, at, name) or ())

    def refuse_hidden(phase_name: str, text: str, base: int, cards,
                      into: list[_Unreadable] = unreadable) -> set[str]:
        """Keep for the refusal each call in ``text`` of a macro the file defines
        that states one of ``cards``, which the reader would take for left out."""
        hidden: set[str] = set()
        if not macro_cards:
            return hidden
        unquoted = _unquoted(text)
        for m in _EQUATION_NAME.finditer(unquoted):
            if m.group() not in macro_names:
                continue
            stated = _macro_called(macro_cards, unquoted, m.start(), m.group()) or ()
            # a phase holds many sites and a site several `occ`, one of the rest
            states = [k for k in cards if k in stated
                      and (k in ("str", "site", "occ") or k not in hidden)]
            if not states:
                continue
            hidden.update(states)
            at, opens = base + m.start(), re.match(r"[ \t]*\(", text[m.end():])
            call = _balanced_call(text, m.start()) if opens else m.group()
            listed = ", ".join(f"`{k}`" for k in states)
            into.append(_Unreadable(
                at, line_of(at), (f"{phase_name}: " if phase_name else "")
                + f"cannot read {'a phase' if states == ['str'] else ', '.join(states)} "
                "from line", _line_at(active, at),
                f"`{call}` is a macro the file defines, which states {listed}, and "
                f"this reader does not expand it.",
                "Type the macro's body in place of the call, with the arguments "
                "filled in."))
        return hidden

    refuse_hidden("", active, 0, ("str",))
    _unq = _unquoted(active)
    model.neutron = re.search(r"\bneutron_data\b", masked) is not None

    # A `str` block ends at the next block opener of any kind, not at the next
    # `str`: see `_BLOCK_OPENERS` for the numbers, and `test_projects_topas.py`
    # for the neighbour's cell, scale and weight_percent this stops arriving on
    # the phase above. Read before the figures of merit, because *where* an
    # opener sits is what decides which of them is the file's own.
    openers = list(_BLOCK.finditer(active))
    model.n_datasets = sum(1 for o in openers if o["kw"] in _DATASET_OPENERS)

    # `Tr_wp` hangs off **both** `Ttop` and `Txdd`, and `xdd` is an array, so a
    # multi-dataset file states one r_wp per dataset *and* the run's own. The
    # first match is therefore not "the" r_wp: `archive file 5` states
    # 4.408 above its `xdd` and 14.188 inside it, and 81 of the 606 archive
    # files state more than one. What the grammar does settle is *which* one is
    # the file's: the one at top level, above every block opener. Where there is
    # no such statement, or more than one, the number is withheld rather than
    # picked — the converged r_wp is the reason this format is worth reading and
    # a confident wrong one is worse than none. Every value is carried either
    # way, in file order.
    top = openers[0].start() if openers else len(active)
    for key, scalar, every in (("r_wp", "r_wp", "r_wp_all"),
                               ("gof", "gof", "gof_all")):
        found = [(m.start(), float(m.group(1)))
                 for m in re.finditer(rf"\b{key}\s+({_NUM})", masked)]
        setattr(model, every, [value for _, value in found])
        at_top = [value for start, value in found if start < top]
        if len(at_top) == 1:
            setattr(model, scalar, at_top[0])
        elif not at_top and len(found) == 1:
            setattr(model, scalar, found[0][1])
    if m := re.search(rf"\b({_EMISSION_MACRO.pattern})\s*\(", active):
        model.emission_macro = m.group(1)
        model.anode = re.sub(r"\d$", "", m.group(1))
    #: ``sentence -> the values it bears on``, for each value stated and read as
    #: absent because it is neither a number nor an equation.
    unvalued: dict[str, list[str]] = {}
    typed: dict[str, str] = {}      # what to type for one, if it has its own advice
    model.emission_lines, unread_lines = _emission_lines(active, masked, symbols)
    # An `la` or `lo` that does not read costs the wavelength and no more: no
    # model is built from it. A `: 0` nobody has run is refused in every slot.
    model._profiles, angles = _emission_profiles(
        masked, _unq, openers, model.emission_lines)
    # `no_th_dependence` makes `lo` an angle, so that line states no wavelength
    reference = _reference_line(
        [replace(ln, wavelength=None) if i in angles else ln
         for i, ln in enumerate(model.emission_lines)],
        {(i, keyword) for i, keyword, *_ in unread_lines if i not in angles})
    if reference is not None:
        model.wavelength = model.emission_lines[reference].wavelength
    for i, keyword, at, read in unread_lines:
        if _rests_on_request(read, symbols):
            refuse(f"cannot read {keyword} from line", keyword, at,
                   active[at + len(keyword):], read)
            continue
        cause, _ = _why_unread(keyword, active[at + len(keyword):], read, symbols)
        unvalued.setdefault(
            f"`{_line_at(active, at)}` states {keyword} and this reader cannot read "
            f"it, so it was read as absent"
            + (" and the model's `wavelength` is None" if model.wavelength is None
               else "") + f". {cause.rstrip('.')}", []).append(
            f"emission_lines.{i}.{'area' if keyword == 'la' else 'wavelength'}")
    # The secondary radius is the one a displacement divides by (WP-1455), and
    # a file may state it as `Rs`, through `Radius(…)`, or both: one value
    # however often stated is the radius, two are withheld for `to_instrument`
    # to refuse rather than pick.
    (model.secondary_radii, model.radius_unread,
     model.secondary_radius_datasets) = _secondary_radii(_unq, masked, symbols, openers)
    if (len(set(model.secondary_radii)) == 1 and not model.radius_unread
            and 0.0 < model.secondary_radii[0] < math.inf):
        model.goniometer_radius_mm = model.secondary_radii[0]
    if _CAPILLARY.search(active):
        model.geometry = "debye_scherrer"
    model.time_of_flight = _time_of_flight(stripped, active)
    if model.time_of_flight:
        from .topas_tof import read_tof_banks
        model.tof_banks = read_tof_banks(stripped, active, model.time_of_flight,
                                         unplaced, symbols.said, written, inserted)
    if model.time_of_flight and set(model.time_of_flight) >= (
            set(range(model.n_datasets)) or {None}):
        model.geometry = None
    # the list may carry a name, which is its refine flag (`_flag`): `bkg bk 9 1`
    if m := re.search(rf"\bbkg(?:\s+(?P<held>!?)\s*(?P<name>{_NAME}))?"
                      rf"(?P<slots>(?:{_BKG_SLOT})+)", masked):
        refined, flags = m["name"] is not None and not m["held"], []
        for slot in re.finditer(_BKG_SLOT, m["slots"]):
            refined = (slot["flag"] == "@") if slot["flag"] else refined
            flags.append(refined)
        model.background_terms = len(flags)
        model.background_refined = any(flags)
    model.data_files = [f for o in openers if o["kw"] in _DATASET_OPENERS
                        if (f := _data_file(active, o)) is not None]

    parsed_site_tokens = 0        # site *tokens* read into phases, not atoms
    #: Which dataset the `str` blocks below currently sit in. `None` until an
    #: `xdd`-family opener is seen: the grammar makes `str` a child of `xdd`, and
    #: a dataset a macro supplies (`RAW(...)`, `TOF_XYE(...)`) is an opener too
    #: (:data:`_DATASET_OPENERS`, WP-1530). A phase above every opener stays
    #: `None`: inventing dataset 0 for a file that states none would be a fact
    #: the reader made up.
    dataset: int | None = None
    # Repairs to surface on `diagnostics` (finding 4): a distinct rewritten
    # species keyed to its raw form, carrying every atom path it touched (the
    # `structure_from_cif` shape), and each translated origin suffix keyed to
    # the phase. Collected here and emitted once at the end, so N atoms sharing
    # a rewrite are one diagnostic, not N.
    species_rewrites: dict[str, tuple[str, list[tuple[int, int]]]] = {}
    origin_translations: list[tuple[str, str, str]] = []
    #: ``(phase, space group, key, the key it is coupled to, how the file wrote
    #: it)`` — see :func:`_symmetry_reproduces` for why the space group travels
    #: with it. The last field is there because the format has **two** ways of
    #: coupling two edges, `Get(a)` and a parameter both edges name, and a
    #: message that names the wrong one sends a reader looking for a line that
    #: is not in the file.
    cell_couplings: list[tuple[str, str, str, str, str]] = []
    #: ``(start, end, phase name)`` of each `str` chunk that became a phase, so
    #: a construct found by the file-wide scan below says which phase stated it.
    phase_spans: list[tuple[int, int, str]] = []
    #: The phases named here, each with its block's line, and every name a
    #: phase of the file goes by.
    made_names: list[tuple[str, int | None]] = []
    taken = set(_phase_datasets(active, openers))
    ordinal = 0
    from .topas_texture import R_KEY, read_march

    #: The statements of each March-Dollase correction read, so the scans below
    #: do not report what the phase carries.
    march_read: list[tuple[int, int]] = []
    for index, opener in enumerate(openers):
        if opener["kw"] in _DATASET_OPENERS:
            dataset = 0 if dataset is None else dataset + 1
        if opener["kw"] != "str":
            continue
        ordinal += 1
        end = (openers[index + 1].start() if index + 1 < len(openers)
               else len(active))
        chunk = active[opener.end():end]
        mchunk = masked[opener.end():end]      # the same span of THE masked text
        cmask = _blank_sites(mchunk)           # and of the cell scan's
        located = outside[opener.end():end]    # equations and strings blank only
        name = _stated_text("phase_name", r'"?([^"\n]+)', chunk, mchunk)
        sg = _stated_text("space_group", r'"?([^"\n]+)', chunk, mchunk)
        # A *magnetic* space group used to raise here, because rietx had no
        # magnetic model at all and a nuclear-only import would have looked
        # complete. WP-1327 gave it one, so the construct is now **read** and
        # the refusal moved to where the impossible thing is actually asked
        # for: the value is carried as written (:mod:`.coverage`'s `magnetic
        # space group` row), the site moments are read below, and
        # :func:`to_structure` takes a BNS/OG number as the group and refuses
        # a phase whose moments have no operator list to be propagated over —
        # a Shubnikov symbol, which no dependency here parses, with no
        # caller-supplied group. `\b` is what keeps the unanchored
        # `space_group` search above off this keyword — `mag_space_group`
        # offers no word boundary before `space` — and
        # `test_mag_space_group_is_not_read_as_the_nuclear_one` pins it, since
        # arriving as the *symbol* "62.448" is how this went wrong once.
        # A quoted value is the symbol inside the quotes; an unquoted one is one
        # token (`mag_space_group 62.448`), so a keyword later on the same line
        # is not read into it — the BNS number is matched on this value.
        if mag := _stated_text("mag_space_group", r'(?:"([^"\n]*)"|(\S+))',
                               chunk, mchunk):
            mag_space_group = (mag.group(1) if mag.group(1) is not None
                               else mag.group(2)).strip()
        else:
            mag_space_group = None
        # A `str` stating `mag_space_group` and **no** `space_group` is a phase:
        # it is how TOPAS's own magnetic examples and the Durham LaMnO3
        # tutorial write one, TOPAS generating the atoms with the magnetic
        # group's operators. Its nuclear group is `to_structure`'s to derive
        # (from the file's BNS/OG number, `_nuclear_groups`), so it is stored
        # here as "" — what the file states — and never as the number.
        # TOPAS runs a `str` that states no `phase_name`, and a name is a label,
        # so a block with a group and a cell is a phase under a made one
        # (WP-1911). A magnetic one stays skipped: its nuclear and magnetic
        # parts are paired by their names (`split_magnetic_parts`).
        made = None
        if not name and sg and mag_space_group is None and not re.search(
                r"\b(?:ml[xyz]|mag_only)\b", mchunk) and "a" in _cell_reads(
                chunk, cmask, located, symbols)[0]:
            made = _made_name(ordinal, taken)
            taken.add(made)
            made_names.append((made, line_of(opener.start())))
        if not ((name or made) and (sg or mag_space_group)):
            # Recorded rather than passed over in silence: a block that states
            # a cell and two sites used to arrive named "CaO" with scale 1.0,
            # both read off the `hkl_Is` block below it (`archive file 6`). It
            # records what it lacked *and* what it
            # carried (cell/scale/weight_percent), because that is what lets
            # `to_structure` tell a phase in all but its name from an empty
            # block — and `to_structure` refuses where such a block is dropped.
            n_sites = len(re.findall(r"\bsite\b", mchunk))
            lacks = " or ".join(w for w, got in
                                (("phase_name", name),
                                 ("space_group", sg or mag_space_group))
                                if not got)
            cell, lost = _cell_reads(chunk, cmask, located, symbols)
            scale_read = _read("scale", chunk, symbols, mask=mchunk)
            if (scale_read is None or scale_read.value is None) and (
                    at := _stated_at("scale", chunk, mchunk, scale_read, symbols)) >= 0:
                lost.append(("scale", at, scale_read))
            wp_read = _read("weight_percent", chunk, symbols, mask=mchunk)
            model.skipped_blocks.append(SkippedBlock(
                lacked=lacks, n_sites=n_sites,
                cell=cell,
                scale=scale_read.value if scale_read else None,
                weight_percent=wp_read.value if wp_read else None))
            items: list[_Unreadable] = []
            for keyword, at, read in lost:
                if keyword in _CELL_KEYS or keyword == "scale":
                    refuse(f"cannot read {keyword} from line", keyword,
                           opener.end() + at, chunk[at + len(keyword):], read,
                           getters=cell, into=items)
                elif not own_cell(chunk, at):
                    refuse_macro("", keyword, chunk, at, opener.end(), items)
            named = {keyword for keyword, _, _ in lost}
            hidden = refuse_hidden("", chunk, opener.end(), [
                k for k in _PHASE_CARDS if k == "site" or k not in named and (
                    scale_read is None if k == "scale" else cell.get(k) is None)],
                items)
            cell.update(dict.fromkeys(k for k in _CELL_KEYS if k in hidden))
            model.skipped_blocks[-1]._unread = items
            model.skipped_blocks[-1]._hidden_site = "site" in hidden
            continue
        raw_sg = sg.group(1).strip() if sg else ""
        norm_sg = normalize_space_group(sg.group(1)) if sg else ""
        phase = TopasPhase(name=made or name.group(1).strip(), space_group=norm_sg,
                           dataset=dataset, mag_space_group=mag_space_group)
        if norm_sg != raw_sg:
            origin_translations.append((phase.name, raw_sg, norm_sg))
        march = None if dataset in model.time_of_flight else read_march(
            _unquoted(chunk), symbols)
        march_spans = []
        if march is not None:
            axis, read, march_spans = march
            phase.preferred_orientation = (axis, read.value)
            phase.stated[R_KEY] = read
            if read.vary is not None:
                phase.vary[R_KEY] = read.vary
            elif any(symbol_reads[r].vary for r in _reach(read, symbol_reads)):
                phase.vary[R_KEY] = True
            march_read += [(opener.end() + a, opener.end() + b)
                           for a, b in march_spans]
        phase_spans.append((opener.end(), end, phase.name))
        # The cell keys are read token-wise (WP-1118): the grammar is unified per
        # keyword but the scan was still per line, and TOPAS is whitespace-
        # insensitive, so `a 5.4 b 6.1 c 7.2` on one line read only `a` and built
        # a=b=c — an orthorhombic phase arrived cubic with nothing raised, and
        # `al 90 be 90 ga 120` read only `al` so a P6/mmm built with gamma 90.
        # The line anchor existed to keep `lpa` inside `Cubic_(lpa …)` off the
        # `a` scan; that job is THE mask's now — `_blank_sites(mchunk)` is the
        # shared masked span with the `site` segments blanked on top, so the key
        # is read wherever it sits in what is left and no `beq b`/`space_group`
        # letter is read as a cell edge.
        # A key is *located* on the mask and its value *read* off the line
        # itself. `b = Get(a);` states `b` and only references `a`, so the
        # locator must not see that `a` (else the phase is reported as stating
        # an edge it never wrote, and `ga = Get(al);` refuses on a missing `al`)
        # while the value read must.
        masked_lines = []               # (offset in the chunk, line, mask)
        at = 0
        for line, mask in zip(chunk.split("\n"), cmask.split("\n")):
            masked_lines.append((at, line, mask))
            at += len(line) + 1
        cell_stated: dict[str, _Read] = {}
        cell_lost: set[str] = set()     # the keys stated and refused
        #: ``declared parameter -> the first cell key that resolved through it``,
        #: for this phase. A second key reaching the same parameter is the
        #: format's other coupled-edge idiom, and the pair is what gets reported
        #: — the parameter itself is not a cell key and has nowhere on the phase
        #: to live, which is exactly why the coupling used to vanish.
        from_symbol: dict[str, str] = {}
        for key in _CELL_KEYS:
            stated = [ln for ln in masked_lines
                      if re.search(rf"\b{key}\b", ln[2])]
            read = unread = None
            for at, orig, mask in stated:
                # `phase.cell` is this key's *local* scope: the keys already
                # read for this phase, which is what a `Get(a)` on a coupled
                # edge names. `_CELL_KEYS` is in a/b/c/al/be/ga order, so the
                # edge a coupling refers back to has been read by the time the
                # coupled one is; a forward reference resolves to nothing and
                # refuses, which is the honest answer to `b = Get(c);` above `c`.
                if (read := _read(key, orig, symbols, getters=phase.cell,
                                  mask=mask)) is not None \
                        and read.value is not None:
                    break
                unread = read if read is not None else unread
                read = None
            if read is None:
                # A **stated** key that could not be read refuses, naming the
                # key and the line. Defaulting it is `to_structure` putting
                # `c["a"]` in for a length or 90° in for an angle, so whether
                # the cell is right turns on whether the author happened to
                # *name* the edge — which no caller can see. `c = a*1.633;`
                # unnamed came back 3.0 for a stated 4.899 (63 % low), and an
                # unresolvable `be = …;` made a monoclinic phase orthorhombic.
                # An *absent* line is a different fact and keeps its default.
                # A `Get` of an edge refused above is that edge's fault, and is
                # not named: a number there would drop the coupling.
                if stated and not (unread and any(
                        g["name"] in cell_lost
                        for g in _GET.finditer(unread.expr or ""))):
                    at, orig, mask = stated[0]
                    pos = _stated_at(key, orig, mask, unread, symbols)
                    refuse(f"{phase.name}: cannot read {key} from cell line", key,
                           opener.end() + at + pos, orig[pos + len(key):], unread,
                           "" if key == "a" else f"If you delete it, `{key}` is read as "
                           f"{'90 degrees' if key in ('al', 'be', 'ga') else '`a`'}.",
                           getters=phase.cell)
                if stated:
                    cell_lost.add(key)
                continue
            phase.cell[key] = read.value
            # A `Get` names a keyword and no parameter: the coupling below has it.
            if not _GET.search(read.expr or ""):
                cell_stated[key] = read
            if read.vary is not None:
                phase.vary[key] = read.vary
            elif any(symbol_reads[r].vary for r in _reach(read, symbol_reads)):
                # **A cell edge resolved through a declared parameter inherits
                # that parameter's refine flag.** `prm edge @ 5.0` with
                # `a = edge;` is a refined cell edge, and reading the number
                # alone made it byte-identical to a file declaring a constant —
                # a Structure saying "this cell was not refined" about a fit
                # that refined it. The equation is a *constraint* (§2.4), so the
                # edge is a dependent parameter and has no flag of its own to
                # read; the flag it depends on is the one it is dependent on.
                # Any source, because a dependent value moves when any of them
                # does. Where the phase's symmetry ties the key this is absorbed
                # (a tied entry is not a column of theta), so the inheritance
                # costs nothing where the tie already carries it and restores a
                # refined edge where it does not.
                phase.vary[key] = True
            # A key resolved through another cell key (`b = Get(a);`) or through
            # a parameter a second key also names (`a = edge; b = edge;`) was
            # **coupled** to it, and resolution copies only the number. Both
            # idioms are recorded from this key's own equation — not from the
            # line, which may state several — and reported past the guards
            # below, where the space group can say whether the model reproduces
            # the tie or has dropped it.
            for g in _GET.finditer(read.expr or ""):
                if g["name"] in _CELL_KEYS and g["name"] != key:
                    cell_couplings.append(
                        (phase.name, phase.space_group, key, g["name"],
                         f"Get({g['name']})"))
            for ref in read.refs:
                if (twin := from_symbol.get(ref)) is not None and twin != key:
                    cell_couplings.append(
                        (phase.name, phase.space_group, key, twin,
                         f"the parameter {ref} that {twin} also names"))
                from_symbol.setdefault(ref, key)
            # TOPAS bounds a cell explicitly (`min 3.61 max 3.66;`). Those
            # are part of the author's model: without them a phase the data
            # cannot see is a flat direction and its cell runs away.
            # They are read off the attributes that follow this value, so the
            # next key's on the same line are not this one's. A `prm` between
            # them has to be seen, as its `min` is its own, and the cell mask
            # blanks it.
            limits: dict[str, float | None] = {}
            at += len(orig) - len(read.rest)
            while m := _ATTRIBUTE.match(located, at):
                at = m.end()
                if m["kw"] not in ("min", "max") or m["kw"] in limits:
                    continue
                stated_limit = chunk[slice(*m.span("value"))]
                # `Val` is the value of the moment (Technical Reference, Table
                # 2-1), so a limit over it bounds a step and no cell, and the
                # number TOPAS wrote after it is one iteration's. Inside a
                # function, as in `Max(3.8, Val - 0.1)`, it may hold a fixed
                # limit too, and losing that is said.
                over_val = re.search(r"\bVal\b", stated_limit)
                limit = None if over_val else _read_tail(stated_limit, symbols)
                if limit and limit.value is not None:
                    limits[m["kw"]] = limit.value
                elif not over_val or re.search(r"\w\s*\(", stated_limit):
                    unvalued.setdefault(
                        f"`{orig.strip()}` states a {m['kw']} for {key} this "
                        f"reader cannot evaluate, so it was read as no limit",
                        []).append(f"phases.{phase.name}.cell.{key}.{m['kw']}")
            if limits:
                phase.cell_limits[key] = (limits.get("min"), limits.get("max"))
        if "a" not in phase.cell:
            if macro := _cell_macro(chunk, symbols, symbol_reads):
                phase.cell.update(macro[0])
                phase.vary.update(macro[1])
            # A **stated** cell macro this reader could not read refuses too, as
            # a stated-but-unreadable `a` line does. Passing it by left
            # `phase.cell` empty, which is the *absent* fact, and `to_structure`
            # then said the phase states no cell.
            elif "a" not in cell_lost and (call := next(
                    ((n, m.start()) for n in (*_UNDEFINED_CELL_MACROS, *_CELL_MACROS)
                     if (m := re.search(rf"\b{n}_?\(", chunk))), None)) \
                    and not own_cell(chunk, call[1]):
                refuse_macro(phase.name, call[0], chunk, call[1], opener.end())
                cell_lost.update(_CELL_KEYS)
        refuse_hidden(phase.name, chunk, opener.end(), [
            k for k in _PHASE_CARDS if k == "site" or not (
                re.search(r"\bscale\b", mchunk) if k == "scale"
                else k in cell_lost or k in phase.cell)])
        read = _read("scale", chunk, symbols, mask=mchunk)
        if (read is None or read.value is None) and (
                at := _stated_at("scale", chunk, mchunk, read, symbols)) >= 0:
            # A stated scale this reader cannot read refuses, as a stated `beq`
            # or `a` does: arriving None, it was seeded 1e-4 at build, and a
            # phase's scale is its weight fraction's numerator.
            refuse(f"{phase.name}: cannot read scale from line", "scale",
                   opener.end() + at, chunk[at + len("scale"):], read,
                   "If you delete it, `scale` starts at 1e-4.")
        phase.scale = read.value if read else None
        if read is not None and read.vary is not None:
            phase.vary["scale"] = read.vary
        if read is not None:
            phase.stated["scale"] = read
        phase.stated.update(cell_stated)
        read = _read("weight_percent", chunk, symbols, mask=mchunk)
        if (re.search(r"\bweight_percent\b", mchunk)
                and (read is None or read.value is None)):
            # TOPAS's own answer, which nothing here builds from: absent and
            # said, where a slot the model uses refuses.
            read = replace(read or _Read(None, None), doubt=(
                f"`{_line_stating(chunk, mchunk, 'weight_percent', read)}` states "
                f"a weight_percent that was read as no value, because this reader "
                f"cannot evaluate "
                + ("the equation" if read else "what stands there")
                + (" and the 0 after it asks TOPAS to write the value there"
                   if _rests_on_request(read, symbols) else ""),))
            symbols.said.update(dict.fromkeys(read.doubt))
        if read:
            phase.stated["weight_percent"] = read
            phase.weight_percent = read.value

        # Sites are split token-wise, not per line (WP-1118): TOPAS is
        # whitespace-insensitive, so `site A1 … beq b 0.5 site B1 x 0.5 …` is
        # two atoms on one line and a per-line scan read one, dropping the
        # second silently — `_SITE_KEYWORDS` already lists `site` as an
        # occupancy terminator, so the grammar half knew. The boundaries come
        # off THE masked chunk, so a `site` inside a quoted path or a macro
        # (`Out_X_Ycalc("site.xy")`) is not one; the segments are sliced from the
        # *original* chunk, so an `x`/`y`/`z` written as an `A1(…)` coordinate
        # macro — which the mask blanks — is still there to read.
        site_pos = [m.start() for m in re.finditer(r"\bsite\b", mchunk)]
        bounds = site_pos + [len(chunk)]
        site_spans = [slice(site_pos[i], bounds[i + 1])
                      for i in range(len(site_pos))]
        for span in site_spans:
            text, mask = chunk[span], mchunk[span]
            label = re.match(r"\s*site\s+(\S+)", text)
            occs = _site_occupancies(text, symbols, mask)
            here = opener.end() + span.start
            if not (label and occs):
                unreadable.append(_Unreadable(
                    here, line_of(here), f"{phase.name}: no label/occ in site",
                    _line_at(active, here), "A site has a label and a species.",
                    "Type it as `site <label> x <number> y <number> z <number> "
                    "occ <species> <number>`."))
                continue

            def refuse_site(what: str, keyword: str, read: _Read | None,
                            absent: str = "") -> None:
                """Refuse ``keyword`` of this site, quoting the line that holds
                it, or the site's own where the mask shows none."""
                at = _stated_at(keyword, text, mask, read, symbols)
                what = f"{phase.name}: cannot read {what} from site line"
                if at >= 0:
                    refuse(what, keyword, here + at, text[at + len(keyword):],
                           read, absent)
                    return
                unreadable.append(_Unreadable(
                    here, line_of(here), what, _line_at(active, here),
                    f"The site states no `{keyword}` this reader can read, and a "
                    f"macro it does not expand may state one.",
                    f"Type `{keyword} <number>`."))

            # One read per field, so the value and its flag come off one match.
            reads: dict[str, _Read] = {}
            stated: dict[str, _Read] = {}
            held = {axis: _read(axis, text, symbols, mask=mask) for axis in "xyz"}
            displaced = (re.search(r"\bbeq\b", mask) or _ADPS_KW.search(mask)
                         or _ADP_TOKEN.search(mask))
            hidden = refuse_hidden(phase.name, text, here, [
                *(k for k, read in held.items() if read is None), "occ",
                *(() if displaced else ("beq", "ADPs")),
                *(k for k in _MOMENT_KEYS if not re.search(rf"\b{k}\b", mask))])
            for axis, read in held.items():
                if axis in hidden:
                    read = _Read(None, None)
                elif read is None or read.value is None:
                    refuse_site(axis, axis, read)
                    read = _Read(None, None)
                reads[axis] = read
            # A **stated** `beq` the reader cannot resolve refuses, naming the
            # line, exactly as `x` on the same line already does — defaulting it
            # is seeding 0.5 for a number the file states, the silent-default
            # class this reader exists to avoid (WP-1118, finding 4). A site that
            # states no `beq` at all is a different fact: it keeps the None that
            # becomes the 0.5 seed at build time, so `model.phases` stays "what
            # the file states" and a caller can tell a seed from a stated value.
            beq_read = _read("beq", text, symbols, mask=mask)
            if re.search(r"\bbeq\b", mask) and (beq_read is None
                                                or beq_read.value is None):
                refuse_site("beq", "beq", beq_read,
                            f"If you delete it, `beq` starts at {BISO_SEED}.")
            if beq_read is not None:
                reads["beq"] = beq_read
            beq = beq_read.value if beq_read is not None else None
            # The anisotropic displacement tensor, carried as what the file
            # states (WP-1118, finding 1), in both spellings: the six-slot
            # positional `ADPs { … }` block (the archive's live form, 6 files)
            # and the named `u11 … u23` site keywords. A component the site
            # states but this reader cannot resolve refuses, naming the line —
            # the same rule beq and x follow, extended to the tensor: defaulting
            # it would put 0 in for a stated U^ij. `to_structure` builds it
            # behind `aniso=True` and refuses to seed 0.5 over it otherwise.
            adps: dict | None = None
            brace = _ADPS_BRACE.search(mask)
            if brace is not None:
                slots = _read_adps_slots(text[slice(*brace.span(1))], symbols)
                if slots is None or any(r.value is None for r in slots):
                    lost = next((r for r in slots or () if r.value is None), None)
                    at = here + brace.start()
                    cause = (_why_unread("ADPs", "", lost, symbols)[0] if lost else
                             "This reader cannot read six values in the block.")
                    unreadable.append(_Unreadable(
                        at, line_of(at),
                        f"{phase.name}: cannot read the ADPs block on site line",
                        _line_at(active, at), cause, "Type six numbers, in the "
                        "order `ADPs { u11 u22 u33 u12 u13 u23 }`.",
                        topas_can_run(lost, cause)))
                    slots = []
                adps = dict(zip(_ADP_KEYS, (r.value for r in slots)))
                for u, r in zip(_ADP_KEYS, slots):
                    stated[u] = r
                    if r.vary is not None:
                        reads[u] = r
            elif _ADP_TOKEN.search(mask):
                adps = {}
                for u in _ADP_KEYS:
                    if not re.search(rf"\b{u}\b", mask):
                        continue                 # off-diagonal absent -> 0 later
                    uread = _read(u, text, symbols, mask=mask)
                    if uread is None or uread.value is None:
                        refuse_site(u, u, uread)
                        continue
                    adps[u] = uread.value
                    stated[u] = uread
                    if uread.vary is not None:
                        reads[u] = uread
            elif _ADPS_KW.search(mask):
                # `ADPs` with no brace and no named component: TOPAS generates
                # the tensor at run time, so the file says "anisotropic" and
                # states no numbers this reader could carry.
                at = here + _ADPS_KW.search(mask).start()
                unreadable.append(_Unreadable(
                    at, line_of(at),
                    f"{phase.name}: site line states `ADPs` but no tensor "
                    f"components this reader can read", _line_at(active, at),
                    "TOPAS generates the tensor when it runs.",
                    "Type the six numbers after it, in the order "
                    "`ADPs { u11 u22 u33 u12 u13 u23 }`."))
            # The site's magnetic moment, carried as what the file states
            # (WP-1328). A stated component this reader cannot resolve refuses
            # naming the line, the same rule `beq`, `x` and the ADP tensor
            # follow: substituting 0 for a stated `mlx` is a moment pointing
            # somewhere else, and |F_m|² is quadratic in it so the error does
            # not announce itself as an obviously broken pattern.
            moment: dict | None = None
            for key in _MOMENT_KEYS:
                if not re.search(rf"\b{key}\b", mask):
                    continue
                mread = _read(key, text, symbols, mask=mask)
                if mread is None or mread.value is None:
                    refuse_site(key, key, mread)
                    continue
                moment = {} if moment is None else moment
                moment[key] = mread.value
                stated[key] = mread
                if mread.vary is not None:
                    reads[key] = mread
            # A site carrying several `occ` tokens is a **mixed** site: one atom
            # per species, sharing this site's label, coordinates and B, exactly
            # as the two-`site`-line spelling already builds (WP-1118, finding 2).
            # The species and its occupancy travel together off
            # `_site_occupancies`, so `occ Al+3 occ Cr+3 0.1` no longer gives Al
            # the value that is Cr's (finding 3); a species stating no value at
            # all keeps the format's own 1.0.
            base_vary = {f: r.vary for f, r in reads.items() if r.vary is not None}
            occ_at = [m.start() for m in re.finditer(r"\bocc\b", mask)
                      if re.match(r"\s*\S", text[m.end():])]
            for at, (species, occ_read, occ_stated) in zip(occ_at, occs):
                # A stated occupancy the reader cannot resolve refuses too — the
                # 1.0 default is for an occupancy the file *omits*, not for one it
                # states and this reader could not read (finding 4).
                if (occ_stated is True if occ_read is None else occ_read.value is None):
                    after = text.index(species, at + len("occ")) + len(species)
                    refuse(f"{phase.name}: cannot read occ for species {species!r} "
                           f"from site line", f"occ {species}", here + at,
                           text[after:], occ_read,
                           "If you delete it, the occupancy is read as 1.")
                if isinstance(occ_stated, str) and occ_read is None:
                    doubt = f"`{_line_at(active, here + at)}` {occ_stated}"
                    unvalued.setdefault(doubt, []).append(
                        f"phases.{phase.name}.sites.{len(phase.sites)}.occ")
                    typed[doubt] = (
                        f"Type `occ {species} <number>` if the line states an "
                        f"occupancy, or `occ {species} 1` before what follows "
                        f"{species} if it does not.")
                occupancy = occ_read.value if occ_read is not None else None
                vary = dict(base_vary)
                if occ_read is not None and occ_read.vary is not None:
                    vary["occ"] = occ_read.vary
                norm_species = normalize_species(species)
                if norm_species != species:
                    # this atom-to-be: this phase's future index, this site's
                    # index within it (both before their appends)
                    species_rewrites.setdefault(species, (norm_species, []))[1].append(
                        (len(model.phases), len(phase.sites)))
                site_stated = {**reads, **stated}
                if occ_read is not None:
                    site_stated["occ"] = occ_read
                phase.sites.append(TopasSite(
                    label=label.group(1), species=norm_species,
                    occupancy=occupancy if occupancy is not None else 1.0,
                    beq=beq, adps=dict(adps) if adps is not None else None,
                    moment=dict(moment) if moment is not None else None,
                    vary=vary,
                    mag_only=re.search(r"\bmag_only\b", mask) is not None,
                    stated=site_stated,
                    **{axis: reads[axis].value for axis in "xyz"}))
        # A site token that read no atom is a silently wrong structure factor, so
        # every segment produced at least one atom above or raised; the count of
        # site *tokens* landed in phases is what the file-level guard balances.
        parsed_site_tokens += len(site_spans)
        model.phases.append(phase)
    _refuse_unreadable(path, unreadable, model.skipped_blocks)

    # What the file states that the import does not carry, inside a phase and
    # outside one, as a keyword or as a macro (#649, WP-1911). A `for` body
    # stating only macros is not a reason to expand the loop
    # (`_bears_on_the_model`): left where it is written it is still met here.
    from .topas_left_out import scan

    found = model._found = scan(
        active, masked, outside, conditionals.text, openers, symbols=symbols,
        time_of_flight=model.time_of_flight, phase_spans=phase_spans,
        march_read=march_read)
    # The TCHZ profile's slots, read for `to_instrument` and judged there
    # (WP-1455): a structure import never fails on a profile it does not use.
    names = {start: name for start, _, name in phase_spans}
    model.tchz = _tchz_calls(_unquoted(active), active, symbols, openers, names)
    model._lp_calls = _lp_calls(_unquoted(active), symbols, openers)
    model.lp_factor = next((a for _, _, a in model._lp_calls if a is not None), None)
    model._unread = symbols.unread
    model._ranges = _fitted_ranges(outside, active, symbols, openers)
    model.phase_datasets = _phase_datasets(active, openers, names)
    # Set before the site-count guard's refusal has a chance to fire, so that on
    # every path where a model exists at all it carries its own coverage.
    # A `"<name> magnetic part"` str of `mag_only` sites is the one form of
    # `mag_only` this reader builds (`to_structure` merges it), so it is not
    # among the refused: the same predicate the merge uses.
    from .topas_ties import lift_magnetic_parts

    model.coverage = lift_magnetic_parts(
        _coverage.classify(found.by_keyword(),
                           _unread_calls(_unquoted(active), stripped),
                           own_macros=tuple(sorted(found.own_macros)),
                           unread_words=tuple(sorted(found.words))),
        model.phases)

    # A file-level count of `site` tokens, computed over THE masked text and so
    # independent of how the file was split into blocks (WP-1118). A splitter
    # error — a `macro` truncating a `str`, a `str` chunk cut short — that drops
    # sites is invisible to a per-phase count read off that same truncated chunk;
    # this one is not: every `site` token the reader saw must land in a phase (as
    # one or more atoms) or be recorded on a skipped block. Over the mask, not
    # `active`, so a `site` inside a quoted path (`xdd "C:\data\site\run1.xy"`)
    # or a macro is not counted and does not refuse a file that dropped nothing.
    # Counted in `site` **tokens**, not atoms: a mixed site (`occ A occ B`) is
    # one token and several atoms (WP-1118, finding 2), so the balance is over
    # the tokens landed in phases (`parsed_site_tokens`), not `len(ph.sites)`.
    declared = len(re.findall(r"\bsite\b", masked))
    parsed = parsed_site_tokens
    skipped = (sum(sb.n_sites for sb in model.skipped_blocks)
               + sum(b.n_sites for b in found.unbuilt if b.keyword == "dummy_str"))
    if declared != parsed + skipped:
        raise TopasInpError(
            f"{path}: counted {declared} `site` tokens in the file but read "
            f"{parsed} into phases and recorded {skipped} on blocks that could "
            f"not be named as phases — the {declared - parsed - skipped} "
            f"unaccounted for are sites dropped by how the file split into "
            f"blocks. Read `model.phases` for what was parsed.")

    # Report the two repairs that reached the model, and the `str` blocks the
    # reader saw but could not name as phases (finding 4). Emitted only past the
    # site-count guard above, so a file that is about to refuse does not also
    # leave a half-list of diagnostics behind on the caller's list.
    if diagnostics is not None:
        # The `Run_Number` arm (WP-1433). A condition on `Run_Number` was read as
        # the first run's, which is the only run a file with no `num_runs` has;
        # where it states more, later runs read other branches, and the model
        # here is run 0's — said, because nothing in the model shows it.
        runs = _num_runs(active, conditionals.params)
        if conditionals.run_dependent and runs != 1:
            stated = ("a num_runs this reader could not evaluate"
                      if runs is None else f"num_runs = {runs:g}")
            diagnostics.append(Diagnostic(
                level="warning", code="TOPAS_FIRST_RUN_READ",
                message=(f"{path}: a #if or #elseif here tests Run_Number, "
                         f"and the file states {stated}. The branches were "
                         f"read as the first run (Run_Number 0) reads them."),
                where=["Run_Number"]))
        # The values this reader could not settle: each cause once, with every
        # phase and site value resting on it. A cause met only outside the
        # phases (a peak profile, a wavelength) has no path to give.
        for sentence, where in {**_unsettled(symbols.said, model.phases),
                                **unvalued}.items():
            diagnostics.append(Diagnostic(
                level="warning", code="TOPAS_VALUE_UNSETTLED",
                message=f"{path}: {sentence}.",
                suggestion=typed.get(sentence) or (
                    "Run the file in TOPAS with `: 0` after the equation of each "
                    "value named in `where` and read the output file, or write each "
                    "value as a number in place of its equation, name or macro, "
                    "which drops any tie it states. A law of D_spacing has no "
                    "one value: keep it as an equation, under a name of its own."),
                where=where))
        for raw, (canonical, sites) in species_rewrites.items():
            diagnostics.append(Diagnostic(
                level="info", code="TOPAS_SPECIES_NORMALISED",
                message=f"Species {raw!r} in {path} was read as {canonical!r}.",
                where=[f"{_atom_paths.base(ip, _built_labels(model.phases[ip]), j)}.species"
                       for ip, j in sites]))
        # The coupled-edge arm. `b = Get(a);` is *read* now where it used to
        # refuse the whole file, and the trade costs the tie: resolution copies
        # `a`'s number into `b` and nothing carries "these move together". Where
        # the phase's symmetry ties them anyway the built model states what the
        # file did, so there is nothing to report and this stays silent — which
        # is why the archive's four PbPdO2/PdO fits (tetragonal and cubic) raise
        # none of these. Where it does not, one edge refines and the other sits
        # frozen at the value it was copied: a third thing neither the file nor
        # rietx meant, and a repair the reader may make only because it can say
        # here that it made it.
        for phase_name, sg, key, source, via in cell_couplings:
            if _symmetry_reproduces(sg, key, source):
                continue
            diagnostics.append(Diagnostic(
                level="warning", code="TOPAS_CELL_COUPLING_DROPPED",
                message=(f"{path}: {phase_name}: {key} is tied to {source} in "
                         f"the file ({via}). The value was copied and the tie "
                         f"was not, and space group {sg!r} does not tie them "
                         f"either."),
                suggestion=f"Tie {key} to {source} on the refinement before "
                           f"you fit.",
                where=[f"phases.{phase_name}.cell.{key}"]))
        # The coverage arm (:mod:`.coverage`): a `.inp` states more than a
        # structure, and the constructs in between used to be dropped exactly as
        # silently as the ones that do not matter. One diagnostic per stance,
        # not per keyword — a file stating six convolutions is one partial
        # import, and a caller reading a message wants the feature's name. Only
        # a construct whose loss changes the numbers is warned of: every file
        # states a peak shape, and rietx fits its own (`Feature.changes_numbers`).
        lost = tuple(h for h in model.coverage.reported
                     if h.feature.changes_numbers)
        if lost:
            diagnostics.append(Diagnostic(
                level="warning", code="TOPAS_FEATURES_NOT_IMPORTED",
                message=(f"{path}: this import is partial. The file states "
                         f"{model.coverage.summary_of(lost)}"
                         f", and none of it reaches the built structure."),
                suggestion="Restate each in rietx before you quote a fraction, "
                           "Biso, occupancy or coordinate as the file's model.",
                where=[f"coverage.reported.{h.feature.name}" for h in lost]))
        if model.coverage.unread_calls:
            names = ", ".join(f"{n}(…)" for n in model.coverage.unread_calls)
            diagnostics.append(Diagnostic(
                level="warning", code="TOPAS_FEATURES_NOT_IMPORTED",
                message=(f"{path}: the file calls {names} without defining "
                         f"it, and this reader has no row for it."),
                suggestion="Check the name for a misspelling, then read "
                           "model.coverage.unread_calls.",
                where=[f"coverage.unread_calls.{n}"
                       for n in model.coverage.unread_calls]))
        if model.coverage.refused:
            diagnostics.append(Diagnostic(
                level="warning", code="TOPAS_FEATURE_REFUSED",
                message=(f"{path}: the file states "
                         f"{model.coverage.summary_of(model.coverage.refused)}"
                         f", and to_structure refuses to build without it."),
                suggestion="Read model.phases for what the file states.",
                where=[f"coverage.refused.{h.feature.name}"
                       for h in model.coverage.refused]))
        for k, bank in model.tof_banks.items():
            if not bank.refused:
                continue
            diagnostics.append(Diagnostic(
                level="warning", code="TOPAS_FEATURE_REFUSED",
                message=(f"{path}: "
                         f"{'the file' if k is None else f'dataset {k}'} is "
                         f"time of flight and states "
                         + "; ".join(f"`{c}` ({why})" for c, why in bank.refused)
                         + ", each refused rather than approximated, so "
                           "`topas_tof.to_tof_refinement` refuses this bank."),
                suggestion="Read model.tof_banks for what the file states.",
                where=[f"tof_banks.{k}"]))
        for phase_name, line in made_names:
            diagnostics.append(Diagnostic(
                level="info", code="TOPAS_PHASE_UNNAMED",
                message=(f"{path}: the `str` block{f' on line {line}' if line else ''} "
                         f"states no phase_name, so its phase is named "
                         f"{phase_name!r}."),
                where=[f"phases.{phase_name}.name"]))
        for phase_name, raw, canonical in origin_translations:
            diagnostics.append(Diagnostic(
                level="info", code="TOPAS_ORIGIN_TRANSLATED",
                message=(f"Space group {raw!r} on phase {phase_name!r} in "
                         f"{path} was read as {canonical!r}."),
                where=[f"phases.{phase_name}.space_group"]))
        # The other half of the same question (issue #101).  A trailing `Z`/`S`/
        # `R`/`H` is TOPAS saying which setting it meant, and the line above
        # reports the translation; a symbol written **bare** says nothing, and
        # `.inp` carries no operators to settle it the way a `.gpx` does.  So it
        # is reported as assumed, from the package-wide builder, at read.
        for phase in model.phases:
            if not phase.space_group:
                continue
            cell = phase.cell
            try:
                diagnostics.extend(setting_diagnostics(
                    phase.space_group,
                    source=f"{path}: phase {phase.name!r}",
                    # by name, as `TOPAS_ORIGIN_TRANSLATED` addresses the very
                    # same field of the very same phase two rows up: one field
                    # reached two ways is worse for a consumer than either way
                    where=[f"phases.{phase.name}.space_group"],
                    cell=([cell[k] for k in ("a", "b", "c", "al", "be", "ga")]
                          if all(k in cell for k in
                                 ("a", "b", "c", "al", "be", "ga")) else None),
                    sites=[(s.species, s.x, s.y, s.z, s.occupancy)
                           for s in phase.sites] or None))
            except ValueError:
                # an unresolvable symbol is `to_structure`'s refusal to make,
                # naming the file; a read's report must not raise
                pass
        # The skipped-block "report" arm (WP-1118): a `str` block that stated no
        # `phase_name`/`space_group` is recorded on `model.skipped_blocks`
        # regardless, so the read never drops it in silence. When a channel is
        # passed it is *reported* here too, naming what the block lacked and what
        # it did carry. This does not turn the block's build-time refusal into a
        # silent drop — `to_structure` still refuses to build a `Structure` that
        # omits a cell-bearing block while other phases build (the weight
        # fractions would no longer sum), because that refusal must hold whether
        # or not a caller passed a list. Report at read; refuse at build; drop
        # never.
        for i, sb in enumerate(model.skipped_blocks):
            diagnostics.append(Diagnostic(
                level="warning", code="TOPAS_BLOCK_SKIPPED",
                message=f"{path}: {sb}. It is on model.skipped_blocks.",
                where=[f"skipped_blocks.{i}"],
                suggestion="Add " + " and ".join(
                    f'a {word} "…" line' for word in _skipped_wants([sb]))
                + " to the block."))
    return model


def _magnetic_group_number(mag_space_group: str | None) -> str | None:
    """The BNS or OG number a ``mag_space_group`` value *is*, or ``None``.

    TOPAS's grammar writes ``mag_space_group $symbol``, and the files write a
    number there: the Durham LaMnO₃ magnetic tutorial's ``mag_space_group
    62.448`` and ``mag_space_group 1.1`` (the latter under a ``'BNS:1.1 P1``
    comment ISODISTORT's TOPAS export writes). Two dotted integers are a BNS
    number and three an OG one, which is exactly the syntax
    :class:`~rietx.schemas.structure.MagneticSymmetry` resolves (spglib, the
    standard setting); anything else is a Shubnikov symbol, and no dependency
    here parses one (M-5 D-c), so it returns ``None`` and the group has to come
    from the caller.
    """
    if mag_space_group is None:
        return None
    text = mag_space_group.strip()
    return text if re.fullmatch(r"\d+\.\d+(?:\.\d+)?", text) else None


def _magnetic_specs(model: TopasModel, phases_in, magnetic_symmetry
                    ) -> tuple[dict[str, object], set[str]]:
    """``{phase name: magnetic-symmetry spec}``, or a refusal naming the phase.

    The rule, and the whole of WP-1328's TOPAS stance in one place:

    * a phase whose sites state **no** moment is nuclear and gets nothing —
      passing a group for it would put a magnetic space group on a phase with
      no moment, which the schema allows and which means nothing;
    * a phase whose sites **do** state a moment needs a group. A
      ``mag_space_group`` stating a BNS or OG number is one
      (:func:`_magnetic_group_number`) and is used where the caller supplied
      none for that phase; a symbol is not (M-5 D-c: no dependency here parses
      a Shubnikov symbol). With a spec supplied it is used; without one the
      build **refuses by name**;
    * a spec naming a phase that is not being built, or one that states no
      moment, refuses too — a caller who passes ``{"Cr2WO6": 58.395}`` and gets
      silence because the phase is spelled differently in the file has been
      handed a nuclear structure that looks complete, which is the exact
      failure this whole registry exists to prevent.

    A bare spec (an ``int``, a number string, a
    :class:`~rietx.schemas.structure.MagneticSymmetry`) is accepted where
    exactly **one** phase being built states a moment; with two, the mapping
    form is required, because guessing which phase a single group belongs to is
    a choice a reader does not get to make.

    Returns the resolved specs and the names of the phases whose group came
    from the file's own number rather than from the caller.
    """
    magnetic_phases = [ph.name for ph in phases_in
                       if any(s.moment is not None for s in ph.sites)]
    from_file = {ph.name: number for ph in phases_in
                 if ph.name in magnetic_phases
                 and (number := _magnetic_group_number(ph.mag_space_group))}
    if magnetic_symmetry is None:
        if not magnetic_phases:
            return {}, set()
        unresolved = [n for n in magnetic_phases if n not in from_file]
        if unresolved:
            named = "; ".join(
                f"{ph.name!r} (mag_space_group "
                f"{ph.mag_space_group!r}, moments on "
                f"{', '.join(repr(s.label) for s in ph.sites if s.moment)})"
                for ph in phases_in if ph.name in unresolved)
            raise TopasInpError(
                f"{model.path or '<model>'}: {len(unresolved)} phase"
                f"{'' if len(unresolved) == 1 else 's'} "
                f"state{'s' if len(unresolved) == 1 else ''} site magnetic "
                f"moments and this build was not given a magnetic space "
                f"group: {named}. A BNS or OG number in mag_space_group is "
                f"read as the group; this states a Shubnikov *symbol* (or "
                f"none), and rietx's model is the operator list — no "
                f"dependency here parses a symbol, and guessing one is how a "
                f"fit lands under the wrong group — so the group has to come "
                f"from the caller: pass to_structure(magnetic_symmetry=<BNS/"
                f"OG/UNI number or operator list>), or {{phase name: spec}} "
                f"for more than one. Building the phase without its moments "
                f"would return the nuclear half of a magnetic refinement, and "
                f"`model.phases[i].sites[j].moment` is what the file states.")
        specs = dict(from_file)
    elif isinstance(magnetic_symmetry, dict) and not (
            set(magnetic_symmetry) <= {"operations", "centerings", "bns_number",
                                       "og_number", "uni_number", "symbol",
                                       "setting"}):
        specs = dict(magnetic_symmetry)
    elif not magnetic_phases:
        # No phase being built states a moment, so a group has nowhere to
        # attach. Refused with the same sentence the named-phase arm below
        # uses, because it is the same mistake: a magnetic space group on a
        # phase with no moment constrains nothing and contributes nothing.
        raise TopasInpError(
            f"{model.path or '<model>'}: magnetic_symmetry was given and no "
            f"phase being built states a site moment: none of "
            f"{', '.join(repr(ph.name) for ph in phases_in)} writes "
            f"mlx/mly/mlz. A magnetic space group on a phase with no moment "
            f"constrains nothing and contributes nothing, so it is refused "
            f"rather than stored as a claim the file does not make.")
    else:
        if len(magnetic_phases) != 1:
            raise TopasInpError(
                f"{model.path or '<model>'}: magnetic_symmetry was given as one "
                f"spec and {len(magnetic_phases)} phases being built state "
                f"moments ({', '.join(map(repr, magnetic_phases))}). Which "
                f"phase it belongs to is not something this reader may guess: "
                f"pass {{phase name: spec}}.")
        specs = {magnetic_phases[0]: magnetic_symmetry}
    building = {ph.name for ph in phases_in}
    unknown = sorted(set(specs) - building)
    if unknown:
        raise TopasInpError(
            f"{model.path or '<model>'}: magnetic_symmetry names phase"
            f"{'' if len(unknown) == 1 else 's'} "
            f"{', '.join(map(repr, unknown))}, which "
            f"{'is' if len(unknown) == 1 else 'are'} not being built here. "
            f"This file states {', '.join(repr(n) for n in sorted(building))}. "
            f"A misspelled phase name would otherwise hand back a nuclear "
            f"structure with no magnetic model and nothing said.")
    momentless = sorted(set(specs) - set(magnetic_phases))
    if momentless:
        raise TopasInpError(
            f"{model.path or '<model>'}: magnetic_symmetry was given for phase"
            f"{'' if len(momentless) == 1 else 's'} "
            f"{', '.join(map(repr, momentless))}, whose sites state no "
            f"mlx/mly/mlz. A magnetic space group on a phase with no moment "
            f"constrains nothing and contributes nothing, so it is refused "
            f"rather than stored as a claim the file does not make.")
    # a phase the caller's mapping leaves out takes the file's own number
    taken_from_file = {n for n in set(magnetic_phases) - set(specs)
                       if n in from_file} | (
        set(specs) if magnetic_symmetry is None else set())
    for n in taken_from_file:
        specs.setdefault(n, from_file[n])
    missing = sorted(set(magnetic_phases) - set(specs))
    if missing:
        raise TopasInpError(
            f"{model.path or '<model>'}: phase"
            f"{'' if len(missing) == 1 else 's'} "
            f"{', '.join(map(repr, missing))} "
            f"state{'s' if len(missing) == 1 else ''} site moments and "
            f"magnetic_symmetry names no group for "
            f"{'it' if len(missing) == 1 else 'them'}. Every phase with a "
            f"moment needs one, or its moments would be dropped in silence.")
    # Resolved here rather than at `rx.Phase(...)`, so a spec this schema
    # cannot read is refused naming the *argument* and the phase instead of
    # arriving as a pydantic report about a field. The commonest such spec is a
    # BNS number written as a float: `58.395` is a dotted pair of integers, not
    # a number — as a float it is the same value as 58.3950, which is a
    # different entry — so the schema takes an int (UNI) or a string, and this
    # says which.
    from ...schemas.structure import MagneticSymmetry

    resolved: dict[str, object] = {}
    for name, spec in specs.items():
        try:
            resolved[name] = (spec if isinstance(spec, MagneticSymmetry)
                              else MagneticSymmetry.model_validate(spec))
        except Exception as exc:
            if (two := _two_settings_text(spec)) is not None:
                raise TopasInpError(
                    f"{model.path or '<model>'}: phase {name!r}: {two}. Give "
                    f"the phase's operator list as to_structure(model, "
                    f"magnetic_symmetry={{{name!r}: <that MagneticSymmetry>}})"
                ) from exc
            hint = (" A BNS or OG number is a dotted pair of integers and has "
                    "to be a *string* — '58.395', not 58.395 — because as a "
                    "float it is the same value as 58.3950, a different entry; "
                    "a UNI number is a plain int."
                    if isinstance(spec, float) else "")
            raise TopasInpError(
                f"{model.path or '<model>'}: magnetic_symmetry for phase "
                f"{name!r} is not a magnetic space group this schema can read "
                f"({spec!r}): {exc}.{hint}") from exc
    return resolved, taken_from_file


def _two_settings_text(spec) -> str | None:
    """The number route's refusal text where ``spec`` is a number naming one of
    the nine groups with two settings, else ``None``."""
    from ...crystallography.magnetic.operators import (
        _number_with_two_settings,
        magnetic_group,
    )

    if isinstance(spec, bool) or not isinstance(spec, (str, int)):
        return None
    try:
        return _number_with_two_settings(magnetic_group(spec), spec)
    except Exception:  # not a number at all: the caller's own refusal
        return None


def _nuclear_groups(model: TopasModel, phases_in, specs) -> dict:
    """``{phase name: nuclear group}`` for every phase stating none.

    A ``str`` with ``mag_space_group`` and no ``space_group`` — TOPAS's own
    magnetic examples, the Durham LaMnO₃ tutorial — has its atoms generated by
    the magnetic group's operators, so its nuclear group is the magnetic
    group's operators with time reversal dropped: tier 2 of
    :func:`~rietx.crystallography.magcif.resolve_nuclear_symmetry` (issue
    #457's rule), there being no parent for tier 1 to try, or tier 3 — the
    operation list under a bracketed label — where no tabulated setting has
    exactly those operations. The value is the group object
    (``gemmi.SpaceGroup`` or ``symmetry.OperatorGroup``). The magnetic group
    is the phase's spec where it has one, else the file's own number (a phase
    stating no moment still needs its nuclear group); a phase with neither is
    refused, naming the symbol it wrote.
    """
    from ...crystallography.magcif import MagCifError, resolve_nuclear_symmetry
    from ...crystallography.magnetic.operators import magnetic_group
    from ...schemas.structure import MagneticSymmetry

    path = model.path or "<model>"
    out: dict[str, str] = {}
    for ph in phases_in:
        if ph.space_group:
            continue
        spec = specs.get(ph.name)
        if spec is None and (number := _magnetic_group_number(
                ph.mag_space_group)) is not None:
            # built inside the guard, as every schema object a conversion
            # builds is (io/CLAUDE.md): a number the schema cannot resolve
            # (``999.1``) raises naming the file and the phase, never as a
            # bare pydantic report about a field (review of #478, item 2)
            try:
                spec = MagneticSymmetry.model_validate(number)
            except Exception as exc:
                if _two_settings_text(number) is None:
                    raise TopasInpError(
                        f"{path}: phase {ph.name!r} states no space_group, and "
                        f"its mag_space_group {ph.mag_space_group!r} is not a "
                        f"magnetic space group this schema can resolve, so "
                        f"there is no operator list to derive the nuclear "
                        f"group from: {exc}") from exc
                # One of the nine numbers that name two settings.  Both share
                # the family group, so the database's operators give the
                # nuclear group; a phase with moments was refused already
                # (_magnetic_specs), and one without carries no group back.
                operations, centerings = magnetic_group(number).xyz_strings()
                spec = MagneticSymmetry(operations=list(operations),
                                        centerings=list(centerings))
        if spec is None:
            raise TopasInpError(
                f"{path}: phase {ph.name!r} states no space_group, and its "
                f"mag_space_group {ph.mag_space_group!r} is a Shubnikov "
                f"symbol rather than a BNS or OG number, so there is no "
                f"operator list to derive the nuclear group from — no "
                f"dependency here parses a symbol. State the nuclear "
                f"space_group beside it, write the BNS number, or pass "
                f"to_structure(magnetic_symmetry={{{ph.name!r}: <number>}}) "
                f"where the phase states moments.")
        try:
            group = resolve_nuclear_symmetry(
                None, spec, f"{path}: phase {ph.name!r}",
                nuclear_group="file")
        except MagCifError as exc:
            raise TopasInpError(str(exc)) from exc
        out[ph.name] = group
    return out


def _built_labels(phase: TopasPhase) -> list[str]:
    """The labels :func:`to_structure` gives a phase's atoms: the file's site
    names, with one that repeats or cannot be a path segment renamed."""
    labels = [site.label for site in phase.sites]
    for k, _, new in renamed_labels(labels, [site.species for site in phase.sites]):
        labels[k] = new
    return labels


def _magnetic_build_diagnostics(model: TopasModel, phases_in, specs,
                                group_from_file=frozenset(),
                                nuclear_groups=None) -> list[Diagnostic]:
    """What the magnetic build assumed, said once per phase it applies to.

    Four things, each an assumption or a derivation rather than a reading,
    which is exactly why they are on a channel instead of in a comment:

    * ``TOPAS_MAGNETIC_GROUP_READ`` — the magnetic group is the file's own
      ``mag_space_group`` number, resolved to operators in the standard BNS
      setting (the caller supplied none for that phase), and, where the ``str``
      stated no ``space_group``, the nuclear group was derived from it
      (:func:`_nuclear_groups`). The file's coordinates are taken to be in that
      standard setting, as TOPAS takes them to be in the setting of its own
      table. Nothing here compares the two tables, but the phase does: a
      number whose standard-setting operations are not a symmetry of the
      file's nuclear ``space_group``, cell and sites (a b-unique 14.79 beside
      ``P 1 1 21/b``) is refused when the phase is read, by
      :func:`~rietx.crystallography.magnetic.scattering.check_group_is_structure_symmetry`
      (issue #597), never read into a different structure.
    * ``TOPAS_MOMENT_CONVENTION`` — ``mlx mly mlz`` are read as
      **fractional-basis** components and stored as crystal-axis μ_B
      (component × edge; :attr:`TopasSite.moment` carries the evidence). The
      reading is the TOPAS Technical Reference's own formula, and it is
      **measured** against TOPAS's own calculated intensities, so the
      diagnostic says both.

    A moment on a site written ``occ Cr`` (no charge) is refused, naming the
    ions to choose from: the moment depends on the oxidation state, and no ion
    is assumed (the 2026-12-20 ruling, reversing #1806's most-common-ion
    reading).  ``occ Cr+3``, TOPAS's own spelling, states it.
    """
    out: list[Diagnostic] = []
    path = model.path or "<model>"
    nuclear_groups = nuclear_groups or {}
    for ip, ph in enumerate(phases_in):
        derived = nuclear_groups.get(ph.name)
        if ph.name in group_from_file or derived is not None:
            parts = []
            if ph.name in group_from_file:
                parts.append(
                    f"The mag_space_group {ph.mag_space_group!r} was read as "
                    f"a BNS or OG number with operators in its standard "
                    f"setting.")
            if derived is not None:
                parts.append(
                    f"The file states no space_group, so the positions "
                    f"refine under {derived.xhm()!r}, the magnetic group's "
                    f"operators with time reversal dropped.")
            out.append(Diagnostic(
                level="info", code="TOPAS_MAGNETIC_GROUP_READ",
                where=[f"phases.{ip}.magnetic_symmetry"] * (
                    ph.name in group_from_file)
                + [f"phases.{ip}.space_group"] * (derived is not None),
                message=f"{path}: phase {ph.name!r}: " + " ".join(parts),
                suggestion="Pass to_structure(magnetic_symmetry=...) with an "
                           "operator list if the file uses another setting."))
        if ph.name not in specs:
            continue
        moment_sites = [s for s in ph.sites if s.moment is not None]
        out.append(Diagnostic(
            level="info", code="TOPAS_MOMENT_CONVENTION",
            where=[f"{_atom_paths.base(ip, _built_labels(ph), j)}.moment"
                   for j, s in enumerate(ph.sites) if s.moment is not None],
            message=(f"{path}: phase {ph.name!r}: mlx, mly and mlz on "
                     f"{', '.join(repr(s.label) for s in moment_sites)} were "
                     f"read as fractional-basis components and stored as "
                     f"crystal-axis mu_B (mlx*|a|, mly*|b|, mlz*|c|)."),
            suggestion="Check the stored components against the file's "
                       "MM_CrystalAxis_Display values."))
        # `mg` is refinable in TOPAS (Technical Reference § 9, p. 66: "The Lande
        # splitting factor can be refined using the site-dependent parameter
        # mg") and `Moment.g` is a plain float, so a refined g arrives held at
        # the file's value: one free parameter fewer than the file's own
        # refinement, the same loss `TOPAS_CELL_COUPLING_DROPPED` reports for
        # a cell tie.
        g_free = [(j, s) for j, s in enumerate(ph.sites)
                  if s.moment is not None and s.vary.get("mg")]
        if g_free:
            out.append(Diagnostic(
                level="warning", code="TOPAS_MOMENT_G_HELD",
                where=[f"{_atom_paths.base(ip, _built_labels(ph), j)}.moment.g"
                       for j, _ in g_free],
                message=(f"{path}: phase {ph.name!r}: the file refines the "
                         f"Landé g (mg) on "
                         + ", ".join(f"{s.label!r} (g = {s.moment['mg']:g})"
                                     for _, s in g_free)
                         + ". It is read as held at that value."),
                suggestion="Set Atom.moment.g on the built structure to try "
                           "another value."))
    return out


def _cell_values_missing(path, stated: dict, phase, ip: int) -> list[Diagnostic]:
    """One warning where phase ``ip`` was built with a cell value its ``.inp``
    does not state and its space group leaves free (WP-1455).

    :func:`to_structure` builds an absent edge as ``a`` and an absent angle as
    90°. Where symmetry ties or fixes the value that is no choice, and nothing is
    said.
    """
    from ...crystallography.symmetry import (
        cell_constraints,
        constrained_cell,
        free_cell_names,
    )

    found = constrained_cell(phase)
    if found is None:           # the parameter table refuses the group by name
        return []
    free = free_cell_names(found[1])
    missing = {key: name for key, name in _CELL_KEY_LONG.items()
               if key not in stated and name in free}
    if not missing:
        return []
    edges = [key for key in missing if key in ("b", "c")]
    angles = [key for key in missing if key not in edges]
    used = [f"{key} = a = {phase.cell.a.value:g} Å" for key in edges]
    used += [f"{key} = 90°" for key in angles]
    # a value tied to a missing one was built beside it, and is set with it
    ties = cell_constraints(found[1]).ties
    fixes = "; ".join(f"structure.phases[{ip}].cell.{name}.value = <{of}>"
                      for of in missing.values()
                      for name in (of, *(t for t, s in ties.items() if s == of)))
    named = " or ".join(filter(None, [", ".join([*missing][:-1]), [*missing][-1]]))
    return [Diagnostic(
        level="warning", code="TOPAS_CELL_VALUE_MISSING",
        where=[f"phases.{ip}.cell.{name}" for name in missing.values()],
        message=(f"{path}: phase {phase.name!r} states no {named}, "
                 f"which space group {phase.space_group!r} leaves free. The cell "
                 f"was built with {', '.join(used)}."),
        suggestion=f"Add what is missing to the file, or set it before a fit: {fixes}")]


def to_structure(model: TopasModel, *, cell_limits: bool = True,
                 aniso: bool = False, dataset: int | None = None,
                 magnetic_symmetry=None,
                 diagnostics: list[Diagnostic] | None = None,
                 scale: str = "file", constraints=None):
    """Build a :class:`~rietx.schemas.Structure` from a parsed model.

    A **module-level** name, not a package export. WP-1118 is "read a refinement
    in, **write one back**", so this format grows four things, not two — a reader,
    a writer, this model-to-:class:`~rietx.schemas.Structure` conversion and its
    inverse — and ``to_structure`` / ``from_structure`` is the symmetry that pair
    wants; renaming one half would make it awkward later. The collision with
    #111's own ``to_structure`` is resolved one level up, in the **package
    export**: ``io/projects/__init__.py`` exports only the format-named entry
    points (``read_topas_inp``, ``TopasInpError``), so this is reached as
    ``projects.topas.to_structure`` and there is nothing for a sibling module's
    ``to_structure`` to shadow.

    ``beq`` is TOPAS's B and rietx's ``biso`` is also B — no 8π² conversion. A
    site that states no ``beq`` gets a **0.5 seed here**, at build time, not on
    ``model.phases`` — the model is "what the ``.inp`` states", and a seed a
    caller cannot tell from a stated value is the silent-default class this
    reader avoids (WP-1118).
    ``cell_limits`` applies the file's own ``min``/``max`` where it stated them
    **and where the stated value lies inside them**. A bound the value falls
    outside is *dropped* and the value kept, one bound at a time: TOPAS writes
    the converged value back into the ``.inp``, so an edited or re-run window
    can end up on the wrong side of it, and the value is the measurement while
    the bound is the author's search window. So ``a lpa 6.2977 min 6.26 max
    6.29`` builds 6.2977 carrying the ``min`` and **no** ``max`` — see ``_p()``
    for why keeping both is not an option a reader has.

    ``aniso`` is the opt-in for the **anisotropic displacement tensor**, the same
    one :func:`~rietx.crystallography.cif.structure_from_cif` uses and for the
    same reason: reading a file must not silently change which parameters a
    refinement plan will free. TOPAS's ``u11``…``u23`` are U^ij in Å² — the CIF
    ``_atom_site_aniso_U_ij`` convention rietx's :class:`~rietx.AnisoU` holds, so
    the numbers transfer unchanged (a NaCl ``u11 = 0.013`` is B_eq = 8π²·0.013 =
    1.026, not the 0.5 an ADP-blind reader seeds). With ``aniso=True`` a site's
    tensor becomes an :class:`~rietx.AnisoU` block that alone drives the
    Debye-Waller factor (``biso`` is then the inert record the schema requires,
    ``vary=False``); a site without a tensor stays isotropic either way, so a
    mixed file yields a mixed structure. **What it may not do is seed 0.5 in
    silence:** with the default ``aniso=False``, a site that *states* a tensor is
    refused, naming the site — the same report-or-refuse this reader applies to a
    dropped phase — rather than built isotropic with the anisotropy discarded.
    The numbers stay readable on ``model.phases`` either way.

    A **negative** ``beq`` is read as the file states it. A slightly negative
    refined B is an ordinary outcome of a converged refinement (the column
    absorbs absorption and normalisation error), and 75 sites across 11
    archive files state one. ``Atom.biso`` has no default bound (WP-1534), so
    the number is kept, and a fit that keeps it reports ``BISO_NEGATIVE``.
    Every structure reader treats it the same way.

    ``magnetic_symmetry`` names a **magnetic** phase's group where the file
    does not. A ``mag_space_group`` stating a BNS or OG number (``62.448``,
    ``1.1`` — how the Durham LaMnO₃ tutorial and ISODISTORT's TOPAS export
    write it) *is* the group, resolved to its standard-setting operators and
    reported as ``TOPAS_MAGNETIC_GROUP_READ``; a Shubnikov *symbol*
    (``mag_space_group "P n' n m"``) is not, because rietx's model is the
    operator list and no dependency here parses a symbol — spglib exposes UNI,
    BNS and OG *numbers* and no symbol table, and guessing one is how a fit
    lands under the wrong group (M-5, decision D-c). For a symbol the group has
    to come from here: pass a BNS/OG/UNI number, a
    :class:`~rietx.schemas.structure.MagneticSymmetry`, or a ``{phase name:
    spec}`` mapping when the file has more than one magnetic phase; a spec
    passed here outranks the file's number for its phase.

    A ``str`` stating ``mag_space_group`` and **no** ``space_group`` is built
    under its magnetic group's operators with time reversal dropped — the
    nuclear group TOPAS generates its atoms with — through tier 2 of
    :func:`~rietx.crystallography.magcif.resolve_nuclear_symmetry`, the magCIF
    reader's rule (:func:`_nuclear_groups`). The moments ``mlx mly mlz`` are
    fractional-basis components and are stored as crystal-axis μ_B,
    component × edge (:attr:`TopasSite.moment`, ``TOPAS_MOMENT_CONVENTION``).

    A phase whose sites state a moment and for which no group was supplied or
    read is **refused, naming the phase, the sites and the symbol the file
    wrote** — building it without the moments would return the nuclear half of
    a magnetic refinement, which is the failure every one of this reader's
    magnetic refusals existed to prevent; and building it *with* them is not
    possible, since a moment with no ``magnetic_symmetry`` has no allowed
    subspace and no orbit and the schema refuses it. Pass
    ``magnetic_symmetry={...}`` to build the magnetic model, or drop the
    moments from the phase to declare that the nuclear subset is what you want.
    ``mag_only``/``mag_only_for_mag_sites`` stay refused (:mod:`.coverage`'s
    ``magnetic-only phase`` row says why dropping them is not an option), with
    one exception: a ``"<name> magnetic part"`` ``str`` whose every site is
    ``mag_only`` and carries a moment is the magnetic half of ``<name>``, the
    form :func:`write_topas_inp` writes a magnetic-only width in, and is merged
    back into it (:func:`~.topas_ties.split_magnetic_parts`), its moments onto
    the same-label sites. That form's phase terms TOPAS has no keyword for are
    read back by the names ``p<i>_extinction``, ``p<i>_magnetic_lor_size``
    and ``p<i>_magnetic_lor_strain``, each one read reported as
    ``TOPAS_PHASE_TERM_READ``. :func:`write_topas_inp` writes the two widths
    in that form; it refuses a phase carrying both a magnetic-only width and
    extinction, so ``p<i>_extinction`` reaches this form only from another
    writer. The merge is
    equal-or-refuse: the part's scale, cell, space group and each site's
    position, element and occupancy must equal the nuclear ``str``'s, every
    part site needs a nuclear counterpart, and the merge is reported as
    ``TOPAS_MAGNETIC_PART_MERGED``. Every other refusal the part states stays in
    force.

    A cell value the ``str`` does not state is built as ``a`` (an edge) or 90°
    (an angle), and ``TOPAS_CELL_VALUE_MISSING`` names each one that the space
    group leaves free.

    ``scale="file"`` (the default) reads ``scale`` as the file states it.
    ``scale="rietx"`` converts it to rietx's convention from what the file says
    about its own radiation: ÷ 100 under ``neutron_data`` (TOPAS's |F|² is in
    barn, rietx's in fm²), ÷ K under ``LP_Factor(c)`` for X-rays with
    K = 1/(1 + cos² c); a file stating neither is refused, since the constant
    is then unknown (#722). It is multiplied by the ``la`` of the file's
    reference emission line, where the file states its lines as ``la``/``lo``:
    TOPAS's pattern grows with ``la`` (measured, issue #1650) and rietx's first
    line has weight 1, as on the instrument :func:`to_instrument` builds. The
    scale counts that ``la`` as 1 where the lines are not read as one profile: a
    tube macro such as ``CuKa5(…)`` states no ``la``, and a line with no readable
    ``la`` or ``lo``, a second ``lam`` card stating other lines or
    ``no_th_dependence`` leaves the whole profile out. Nothing on ``diagnostics``
    says that the factor was left out.

    ``constraints=`` a :class:`~.topas_ties.TopasConstraints` to have the
    file's names and affine equations read back as ties
    (:func:`~.topas_ties.derive_ties`); declare them on a ``Refinement`` with
    :func:`~.topas_ties.apply_ties` (#721 item 4).
    """
    import rietx as rx

    from .topas_ties import RESERVED_PHASE_TERMS, derive_ties, split_magnetic_parts

    if scale not in ("file", "rietx"):
        raise ValueError(f"scale must be 'file' or 'rietx', not {scale!r}")
    scale_divisor = 1.0
    reserved_read: list[tuple[int, str]] = []

    # **A phase belongs to a pattern, and this reader will not concatenate two.**
    # The manual's own keyword tree (Technical Reference S5.1) makes `str` a
    # child of `xdd`, and `xdd` an array: `[xdd $file ...]...` whose children are
    # `[str | dummy_str]...`. So a file stating several datasets states several
    # *specimens*, and putting all of their phases into one `Structure` builds a
    # model that never existed. It is not a subtle error either -- of the 23
    # multi-dataset archive files, every one that reaches the weight-percent
    # oracle states a sum of 189, 300, 400 or 600 %, which is exactly N
    # specimens' phase fractions added together.
    #
    # `io/CLAUDE.md`'s rule for the pattern readers, one rank up: a multi-range
    # file's ranges are *scans selected by* `scan=`, **never concatenated**. Here
    # the selector is `dataset=`, and the refusal names it rather than picking.
    stated = sorted({ph.dataset for ph in model.phases}, key=lambda d: (d is not None, d))
    if dataset is not None:
        phases_in = [ph for ph in model.phases if ph.dataset == dataset]
        if not phases_in:
            raise TopasInpError(
                f"{model.path or '<model>'}: no phase belongs to dataset "
                f"{dataset}; this file states "
                f"{', '.join(repr(d) for d in stated) or 'none'}.")
    elif len(stated) > 1:
        raise TopasInpError(
            f"{model.path or '<model>'}: this file states {len(stated)} datasets "
            f"({', '.join(repr(d) for d in stated)}) and its "
            f"{len(model.phases)} phases are not all one specimen's — `str` is a "
            f"child of `xdd` and `xdd` repeats, so building them together would "
            f"be a Structure that never existed and weight fractions that sum "
            f"over every pattern in the file. Pass dataset=N to build one of "
            f"them, or read `model.phases` (each carries its own `.dataset`).")
    else:
        phases_in = list(model.phases)
    lp_angle, lp_open = _the_lp_factor(model, {ph.dataset for ph in phases_in})
    if scale == "rietx":
        if model.neutron:
            scale_divisor = 100.0
        elif lp_angle is not None:
            scale_divisor = _lp_polarization(lp_angle)
        else:
            raise TopasInpError(
                f"{model.path or '<model>'}: scale='rietx' needs the file's "
                f"radiation (neutron_data, or an LP_Factor for X-rays), and "
                + (f"{', '.join(lp_open)} give no one angle" if lp_open else
                   "this file states neither")
                + ", so TOPAS's scale cannot be converted")
        if lines := _the_lines(model, {ph.dataset for ph in phases_in}):
            scale_divisor /= lines[0][1]
    phases_in, magnetic_parts = split_magnetic_parts(phases_in, model.path or "<model>")
    merged_part_names = {p.name for p in magnetic_parts.values()}

    # **Refuse the constructs whose absence would misrepresent the file**, and
    # refuse them here rather than at read (:mod:`.coverage`). The split is the
    # skipped-block one: `read_topas_inp` returns what the text states, so a
    # caller can always look; `to_structure` is where a *claim about a
    # refinement* is made, and that is where a claim it cannot support has to
    # stop. Filtered to the phases actually being built, so `dataset=` selecting
    # a specimen without the rigid body still builds.
    # **A time-of-flight dataset is refused by name** (issue #193), the same
    # read-reports/build-refuses split as the coverage arm below, at dataset
    # rather than phase scope — so `dataset=` selecting a constant-wavelength
    # dataset of a mixed file still builds.
    tof = sorted({ph.dataset for ph in phases_in
                  if ph.dataset in model.time_of_flight},
                 key=lambda d: (d is not None, d or 0))
    if tof:
        stated = "; ".join(
            f"{'the file' if d is None else f'dataset {d}'}: "
            f"{', '.join(model.time_of_flight[d])}" for d in tof)
        raise TopasInpError(
            f"{model.path or '<model>'}: the phases asked for belong to a "
            f"time-of-flight pattern ({stated}), whose scale is TOPAS's "
            f"d⁴-only intensity and not a constant-wavelength one. Build the "
            f"bank with `rietx.io.projects.topas_tof.to_tof_refinement(model, "
            f"dataset=N, two_theta_bank_deg=…)`, which converts the scale and "
            f"builds the instrument, or pass dataset=N for a "
            f"constant-wavelength dataset of this file.")
    # A merged part is still a phase this call builds from, so every refusal
    # its str states stays in force; the `mag_only` that *makes* it a part is
    # not among them (`lift_magnetic_parts`, at read).
    building = {ph.name for ph in phases_in} | merged_part_names
    blocked = [h for h in model.coverage.refused
               if not h.phases or building.intersection(h.phases)]
    if blocked:
        raise TopasInpError(
            f"{model.path or '<model>'}: "
            f"{model.coverage.summary_of(blocked)} — this reader has no model "
            f"for it, and building the phase without it would not simplify the "
            f"refinement but misrepresent it: "
            f"{'; '.join(h.feature.why for h in blocked if h.feature.why)}. "
            f"Read `model.phases` for what the file states, and "
            f"`model.coverage` for every construct this import does not carry.")

    # **The magnetic arm** (WP-1328). A phase whose sites state a moment needs
    # an operator list, and the file states a *symbol*: so either the caller
    # supplied the group or this refuses, naming the phase, the sites and the
    # symbol. Resolved before anything is built, so a two-phase file with one
    # magnetic phase refuses before the nuclear one is half-constructed.
    magnetic_specs, group_from_file = _magnetic_specs(model, phases_in,
                                                      magnetic_symmetry)
    nuclear_groups = _nuclear_groups(model, phases_in, magnetic_specs)
    if diagnostics is not None:
        diagnostics.extend(_magnetic_build_diagnostics(
            model, phases_in, magnetic_specs, group_from_file,
            nuclear_groups))

    phases = []
    for ph in phases_in:
        # Report or refuse, never drop. A phase whose cell could not be read
        # used to be skipped here with nothing said, while `model.phases` still
        # carried its `weight_percent` — so the QPA numbers looked complete with
        # a phase missing from the `Structure`, which is worse than the dropped-
        # *site* case this reader already makes a hard error.
        if "a" not in ph.cell:
            raise TopasInpError(
                f"{model.path or '<model>'}: phase {ph.name!r} states no cell, "
                f"so it cannot be built — and dropping it would leave its "
                f"weight_percent reporting for a phase the Structure lacks. "
                f"Read `model.phases` for what the file does state.")
        for s in ph.sites:
            # A stated tensor the caller did not ask for is refused, never
            # collapsed to the isotropic seed in silence (WP-1118, finding 1):
            # NaCl at U = 0.013 is B_eq = 8π²·0.013 = 1.026 against the seeded
            # 0.5 — max |ΔI|/I_max 3.6 % across the pattern and +34.7 % on the
            # strongest 90-140° peak, with nothing raised. Same opt-in shape as
            # `structure_from_cif(aniso=...)`, and for the same reason: reading
            # a file must not silently change which parameters a plan will free.
            if s.adps is not None and not aniso:
                raise TopasInpError(
                    f"{model.path or '<model>'}: phase {ph.name!r}: site "
                    f"{s.label!r} states an anisotropic displacement tensor "
                    f"({', '.join(k for k in _ADP_KEYS if k in s.adps)}) and "
                    f"this build was not asked to carry one — building it "
                    f"isotropic would discard the stated anisotropy"
                    f"{' and seed 0.5 over it' if s.beq is None else ''} in "
                    f"silence. Pass aniso=True to build the tensor, or read "
                    f"`model.phases` for the file's own numbers.")
            if s.adps is not None and any(u not in s.adps
                                          for u in ("u11", "u22", "u33")):
                # An off-diagonal the file omits is 0 by the format's own
                # convention; a *diagonal* it omits has no such default, and
                # filling one in would be a number no file states.
                raise TopasInpError(
                    f"{model.path or '<model>'}: phase {ph.name!r}: site "
                    f"{s.label!r} states a partial anisotropic tensor "
                    f"({', '.join(k for k in _ADP_KEYS if k in s.adps)}) — a "
                    f"missing off-diagonal is 0 by convention, but a missing "
                    f"diagonal U has no default this reader may invent.")
        c = ph.cell

        def _p(key: str, default: float):
            lo, hi = ph.cell_limits.get(key, (None, None)) if cell_limits else (None, None)
            value = c.get(key, default)
            kw = {}
            # A stated bound that excludes the stated value is dropped, not
            # enforced. The two disagree in real files — TOPAS writes the
            # converged value back into the .inp, so an edited or re-run bound
            # can end up on the wrong side of it — and the *value* is the
            # measurement while the bound is the author's search window. Keeping
            # both raised a pydantic error out of a reader, which this package's
            # readers may not do.
            if lo is not None and value >= lo:
                kw["min"] = lo
            if hi is not None and value <= hi:
                kw["max"] = hi
            # the file's flag is parsed and not carried until a setting can
            # record that it came from a file (WP-2341 B2): left to the plan
            return rx.Parameter(value=value, **kw)

        def _sp(site, field_: str, value: float, **kw):
            """A site parameter; the file's own refine flag is left to B2 (WP-2341)."""
            return rx.Parameter(value=value, **kw)

        def _atom(s):
            """One atom; a tensor site builds its `AnisoU` (guarded above)."""
            if s.adps is not None and aniso:
                # TOPAS u_ij are U^ij (Å², CIF convention) — see `_ADP_KEYS`.
                # `biso` is the schema's inert record when `aniso` is present
                # (vary must be False): the file's own beq where stated, else
                # 8π²·U_eq from the trace — the same fallback the CIF path
                # uses — never the 0.5 seed over a stated tensor.
                b_record = (s.beq if s.beq is not None else
                            8.0 * math.pi ** 2
                            * (s.adps["u11"] + s.adps["u22"] + s.adps["u33"]) / 3.0)
                block = rx.AnisoU(**{
                    u: rx.Parameter(value=s.adps.get(u, 0.0), unit="A^2")
                    for u in _ADP_KEYS})
                displacement = {
                    "biso": rx.Parameter(value=b_record, vary=False),
                    "aniso": block}
            else:
                # The file's own number, not `max(beq, 0.0)`: a negative one is
                # kept rather than moved. A site that stated none is
                # seeded BISO_SEED here, at build time — the model keeps it as None.
                b_iso = BISO_SEED if s.beq is None else s.beq
                displacement = {"biso": _sp(s, "beq", b_iso)}
            magnetic = {}
            if s.moment is not None and ph.name in magnetic_specs:
                # `mlx/mly/mlz` are fractional-basis components (see
                # `TopasSite.moment`), so the crystal-axis mu_B rietx stores is
                # each one times its own edge in Å (measured against TOPAS 6,
                # 2026-09-25) — never a rotation, on any cell. The edges are
                # the ones the `Cell` below is built from. A component the file
                # did not state is 0, which is what a moment along one axis
                # writes. The ion is the
                # site's own species where TOPAS wrote a charge (`occ Cr+3`
                # normalises to `Cr3+`, which is a magnetic form-factor key);
                # where it did not, the site is refused, because <j0> for
                # Mn2+ and for Mn3+ are different curves and nothing in the
                # file says which (the 2026-12-20 ruling).
                from ...crystallography.magnetic.form_factor import (
                    bare_label_error,
                    has_moment_ion,
                    is_bare,
                    needs_explicit_g,
                )
                if is_bare(s.species):
                    refusal = bare_label_error(s.species).args[0].rstrip(".") + "."
                    head = (f"{model.path or '<model>'}: phase {ph.name!r}: site "
                            f"{s.label!r} carries a moment, and its species "
                            f"is the ion it scatters with. {refusal}")
                    if not has_moment_ion(s.species):  # no charge gives it one
                        raise TopasInpError(
                            f"{head} No charge on the site line changes that: write "
                            f"mlx/mly/mlz only on a site line whose element has an "
                            f"ion in the table.")
                    need_g = (" A 4f/5f ion also needs its Landé g on that line: mg."
                              if needs_explicit_g(s.species) and s.moment.get("mg") is None
                              else "")
                    # the example is the first ion the refusal offers, never a
                    # fixed charge (Eu3+ would be the J = 0 ion it refuses)
                    first = re.search(r"'([A-Z][a-z]?)(\d)\+'", refusal)
                    example = (f" (occ {first[1]}+{first[2]} for "
                               f"{first[1]}{first[2]}+)" if first else "")
                    raise TopasInpError(
                        f"{head} Write the charge on the site line, TOPAS's own "
                        f"spelling{example}.{need_g}")
                edges = (c["a"], c.get("b", c["a"]), c.get("c", c["a"]))
                magnetic["moment"] = rx.Moment.from_values(
                    [s.moment.get(k, 0.0) * edge
                     for k, edge in zip(_MOMENT_COMPONENT_KEYS, edges)],
                    ion=s.species,
                    g=s.moment.get("mg"))
            return rx.Atom(label=s.label, species=s.species,
                           x=_sp(s, "x", s.x), y=_sp(s, "y", s.y),
                           z=_sp(s, "z", s.z),
                           occ=_sp(s, "occ", s.occupancy), **displacement,
                           **magnetic)

        # Every schema refusal from here is converted at this boundary: a
        # reader raises naming the file, and pydantic's report names a field.
        # Reached in practice by a phase whose site lines all sat inside a
        # disabled #ifdef branch, which arrives as "phase has no atoms".
        #
        # `rx.Cell(...)` and the `atoms` comprehension used to sit *above* this
        # try, one line up from the only handler that converts them — so
        # `beq bA 26.0` left as a raw `pydantic_core.ValidationError`. The
        # truncation pin cannot catch that class: a ragged cut rarely leaves a
        # well-formed line carrying an out-of-range number, so the case has its
        # own test.
        try:
            cell = rx.Cell(a=_p("a", c["a"]), b=_p("b", c["a"]), c=_p("c", c["a"]),
                           alpha=_p("al", 90.0), beta=_p("be", 90.0),
                           gamma=_p("ga", 90.0))
            atoms = [_atom(s) for s in ph.sites]
            # A mixed site is written as two `site` lines sharing a name, or
            # as one line with several `occ` tokens, each built as its own
            # atom here.  Nothing this reader reads names a site afterwards,
            # so the repeats are renamed and said, as is a name that cannot
            # be a path segment; a phase refuses either (WP-2140).
            renames = renamed_labels([a.label for a in atoms],
                                     [a.species for a in atoms])
            for k, _, new in renames:
                atoms[k].label = new
            if renames and diagnostics is not None:
                diagnostics.append(labels_renamed(
                    model.path or "<model>", ph.name, renames, atoms,
                    prefix=f"phases.{len(phases)}"))
            phases.append(rx.Phase(
                name=ph.name,
                space_group=(nuclear_groups[ph.name].xhm()
                             if ph.name in nuclear_groups else ph.space_group),
                symmetry_operations=(
                    list(nuclear_groups[ph.name].xyz)
                    if isinstance(nuclear_groups.get(ph.name), OperatorGroup)
                    else None),
                cell=cell, atoms=atoms,
                magnetic_symmetry=magnetic_specs.get(ph.name),
                # `or 1e-4` substituted the seed for a *stated* zero: 20 real
                # phases across 9 files record `scale 0`, a phase refined to
                # absent, and this repo already treats that as a real state
                # (`weight_percent cBN_wtpct 0.000`). None is the only absence.
                scale=rx.Parameter(value=(1e-4 if ph.scale is None
                                          else ph.scale / scale_divisor),
                                   min=0.0),
                preferred_orientation=(
                    None if ph.preferred_orientation is None
                    else _march_block(*ph.preferred_orientation)),
                **_reserved_phase_terms(model, len(phases), RESERVED_PHASE_TERMS,
                                        reserved_read)))
            from ...crystallography.magnetic.scattering import check_group_is_structure_symmetry
            from ...crystallography.symmetry import check_phase_cell_ties
            check_group_is_structure_symmetry(phases[-1])
            check_phase_cell_ties(phases[-1], prefix=f"phases.{len(phases) - 1}")
            if diagnostics is not None:
                diagnostics.extend(_cell_values_missing(
                    model.path or "<model>", c, phases[-1], len(phases) - 1))
        except TopasInpError:
            raise
        except Exception as exc:
            raise TopasInpError(
                f"{model.path or '<model>'}: phase {ph.name!r}: {exc}") from exc

    # Report or refuse, never drop — the skipped-block half (WP-1118). A `str`
    # block that could not be read as a phase but *plainly states a cell or a
    # site* is a phase in all but its name, and `skipped_blocks` was quoted only
    # in the zero-phase branch below — so when another phase read, the nameless
    # one vanished and the weight fractions no longer summed, silently. There is
    # no diagnostics channel on this branch to report through on a successful
    # return (io/CLAUDE.md: a reader repairs only where it can say it did), so
    # the choice consistent with "report or refuse, never drop" and with the
    # dropped-site and no-cell hard errors this reader already raises is to
    # refuse, naming what was dropped.
    carrying = [sb for sb in model.skipped_blocks if sb._states_a_phase]
    if phases and carrying:
        # The pronouns agree in number with the blocks, as the verbs already do:
        # "1 block … states … so IT cannot be built — and dropping IT", "2
        # blocks … state … so THEY cannot be built — and dropping THEM".
        one = len(carrying) == 1
        raise TopasInpError(
            f"{model.path or '<model>'}: {len(carrying)} `str` block"
            f"{'' if one else 's'} here state"
            f"{'s' if one else ''} a cell or a site "
            f"but no phase_name/space_group, so {'it' if one else 'they'} "
            f"cannot be built — and "
            f"dropping {'it' if one else 'them'} while {len(phases)} other phase"
            f"{'' if len(phases) == 1 else 's'} build"
            f"{'s' if len(phases) == 1 else ''} would leave the weight "
            f"fractions no longer summing. " + "; ".join(str(sb) for sb in carrying)
            + f"; {_skipped_remedy(carrying)}, or read `model.phases` for what "
            f"the file does state." + _skipped_unread(carrying))

    if not phases:
        # Never "this file has no phases" about a file whose `str` blocks this
        # reader saw and could not name: that is the same confident wrong
        # diagnosis a UTF-16 decode and a `STR(` macro used to get.
        why = ("A Pawley or indexing-only .inp is legal and has none"
               if not model.skipped_blocks else
               f"{len(model.skipped_blocks)} `str` block"
               f"{'' if len(model.skipped_blocks) == 1 else 's'} here could not "
               f"be read as a phase — "
               + "; ".join(str(sb) for sb in model.skipped_blocks)
               + f"; {_skipped_remedy(model.skipped_blocks)}")
        raise TopasInpError(
            f"{model.path or '<model>'}: no phase carries a cell, so there is no "
            f"structure to build. {why} — read `model.phases` directly for what "
            f"it does state." + _skipped_unread(model.skipped_blocks))
    try:
        structure = rx.Structure(phases=phases)
    except Exception as exc:
        # e.g. a phase whose site lines were all inside a disabled #ifdef branch
        raise TopasInpError(f"{model.path or '<model>'}: {exc}") from exc
    # a site whose own images coincide is one atom on its special position
    # (#1007), said here because this is the channel the schema lacks
    structure = merge_site_twins(structure, diagnostics=diagnostics,
                                 source=model.path or "<model>")
    if diagnostics is not None:
        for ip, ph in enumerate(phases_in):
            part = magnetic_parts.get(ph.name)
            if part is None:
                continue
            labels = {s.label for s in part.sites}
            diagnostics.append(Diagnostic(
                level="info", code="TOPAS_MAGNETIC_PART_MERGED",
                where=[f"phases.{ip}.magnetic_symmetry"] + [
                    f"{_atom_paths.base(ip, _built_labels(ph), j)}.moment"
                    for j, s in enumerate(ph.sites) if s.label in labels],
                message=(f"{model.path or '<model>'}: str {part.name!r} was "
                         f"read as the magnetic half of {ph.name!r} and merged "
                         f"into it, with its moments on {len(labels)} sites, "
                         f"its charge state and its mag_space_group "
                         f"{part.mag_space_group!r}. Its scale, cell, space "
                         f"group and each site's position, element and "
                         f"occupancy were checked equal to {ph.name!r}'s."),
                suggestion="Refine the merged phase as one."))
        for ip, term in reserved_read:
            diagnostics.append(Diagnostic(
                level="info", code="TOPAS_PHASE_TERM_READ",
                where=[f"phases.{ip}.{term}"],
                message=(f"{model.path or '<model>'}: prm p{ip}_{term} was "
                         f"read as phase {ip}'s {term}."),
                suggestion="If the name is the file's own and means something "
                           "else, set the phase term back on the built "
                           "Structure."))
    from .topas_left_out import left_out

    left_out(model, building, {ph.dataset for ph in phases_in}, diagnostics,
             ties=None if constraints is not None or diagnostics is None else
             _unread_ties(model, phases_in, structure))
    if not model.neutron:
        if lp_open:
            polarization_unread(diagnostics, model.path or "<model>",
                                ", ".join(lp_open), "its angle is not one number")
        elif lp_angle is not None:
            polarization_left_out(
                diagnostics, model.path or "<model>",
                [(_lp_polarization(lp_angle), f"LP_Factor({lp_angle:g})",
                  _the_beam(model), "")],
                reader="topas.to_instrument" if model.tchz else "")
    if constraints is not None:
        found = derive_ties(model, phases_in, structure)
        constraints.ties.extend(found.ties)
        constraints.free.update(found.free)
        constraints.skipped.extend(found.skipped)
    return structure


def _unread_ties(model, phases_in, structure) -> int:
    """How many constraints a build with no ``constraints=`` leaves out.

    A name the file states at two values is refused where a caller asks for the
    ties, and is one constraint here: the structure itself still builds.
    """
    from .topas_ties import derive_ties

    try:
        found = derive_ties(model, phases_in, structure)
    except TopasInpError:
        return 1
    return len(found.ties) + len(found.skipped)


def _march_block(axis: tuple[int, int, int], r: float):
    """``PreferredOrientation`` at the file's r, with rietx's own bounds."""
    from ...schemas.structure import PreferredOrientation

    po = PreferredOrientation(axis=axis)
    po.r.value = r
    return po


#: What was measured about a negative Gaussian variance (issue #1650): the
#: reason the refusal stands, in both messages that give it.
_TOPAS_ABSOLUTE_VARIANCE = (
    "TOPAS 6 takes the absolute value of a negative Gaussian variance "
    "(measured in three zero-cycle runs, issue #1650), and ProfileTCHZ has no "
    "such term, so the widths would be wrong; the profile is refused. "
)


def to_instrument(model: TopasModel, instrument, *,
                  phase: str | None = None, dataset: int | None = None,
                  radius_mm: float | None = None,
                  diagnostics: list[Diagnostic] | None = None):
    """The ``Instrument`` a ``.inp``'s TCHZ profile, radius and source state.

    Parameters
    ----------
    model
        The file as :func:`read_topas_inp` read it.
    instrument
        What supplies everything the file does not state, such as the
        geometry kind. A changed copy is returned, and the one
        passed in never changes.
    phase
        The phase whose ``TCHZ_Peak_Type`` call to take, where phases state
        different ones. ``None`` takes every phase's, and is refused where they
        differ or only some state one. The instrument gives every phase the
        chosen one's width, so choose the narrowest and put a broader phase's
        difference on that phase: ``lor_size`` for slot 6 and ``lor_strain``
        for slot 5.
    dataset
        The file's dataset to read, 0 for its first ``xdd``-family block, where
        datasets state different calls or radii. ``None`` reads ``phase``'s own
        datasets, or without ``phase`` all of them, and is refused where they
        differ or only some state one.
    radius_mm
        The goniometer's secondary radius in millimetres, in place of the
        file's. ``None`` reads the file's where it states one.
    diagnostics
        A list that gets one ``TOPAS_PROFILE_ADJUSTED`` (``info``) per profile
        parameter, or neutron wavelength, the read raised or widened a bound for,
        and one for widths
        that go negative outside the range the file fits. An ``LP_Factor``
        that gives no one angle gets an ``IMPORT_CORRECTION_NOT_CARRIED``
        (``warning``). ``None`` reads silently and returns the same instrument.

    Notes
    -----
    Returns a copy of ``instrument`` whose ``profile`` U, V, W, X, Y are the
    file's ``TCHZ_Peak_Type(…)`` call and whose
    ``geometry.goniometer_radius_mm`` is the file's secondary radius
    (``TopasModel.secondary_radii``) where it states one. An X-ray file's
    ``LP_Factor(c)`` sets ``source.polarization`` to 1/(1 + cos² c), measured
    against TOPAS 6 (issue #661). The file's ``la``/``lo`` lines
    replace the source's, the reference line (:attr:`TopasModel.wavelength`)
    first at weight 1 and the others at their ``la`` over its. The lines passed
    stay where the file states its lines through a tube macro such as
    ``CuKa5(…)`` or with an ``la`` or ``lo`` that does not read, where the
    datasets read state different ones, under ``no_th_dependence``, and where
    file and instrument are not of the same radiation. A line's natural width
    (``lh``, ``lg``) has no place on an instrument, so peaks come out narrower than
    TOPAS's by it. ``instrument``
    supplies the rest — the geometry kind and everything a
    ``TopasModel`` carries no field for — and is chosen from the radiation and
    the experiment, as ``TopasModel.geometry`` says. Every profile parameter
    comes back ``vary=False``, the contract of
    :func:`~rietx.io.instrument_profile.read_gsas_prm` and every other
    constant-wavelength reader: the file is a calibration, not a starting guess.

    The widths follow the Thompson-Cox-Hastings pseudo-Voigt (Thompson, Cox &
    Hastings 1987, J. Appl. Cryst. 20, 79-83), as :class:`ProfileTCHZ` states.
    The six slots are mapped **by position**, as TOPAS 6 computes them
    (:class:`TopasTCHZ`), never by the names the file gives them:
    U = v1 + v4, V = v2, W = v3 + v4, Y = v5 (the tanθ Lorentzian term) and
    X = v6 (the 1/cosθ one). Slot 4 is TOPAS's Z/cos²θ Gaussian term, and
    Z/cos²θ = Z·tan²θ + Z exactly, so the fold changes no width at any angle
    (:data:`TCHZ_SLOT_TERMS`).

    A call at dataset level applies to every phase of its dataset, and one
    above every dataset to all of them. An instrument describes one pattern, so
    ``dataset`` reads one dataset's calls and radius. A ``phase`` reads its own
    datasets' calls and radii only. ``radius_mm`` also serves a file whose
    radius this reader refuses. Refused, each naming the file:

    - a ``phase`` that names no phase block of the file, or a ``dataset`` the
      file does not open;
    - no call, a call without twelve arguments, or a slot that does not
      resolve to a number;
    - calls stating different values, naming what tells them apart: datasets
      (``dataset=``), phases (``phase=``), or a phase's own call against a
      dataset-level one;
    - with neither ``dataset=`` nor ``phase=``, a file where only some
      datasets or phases state the call: no dataset or phase of the file
      states the instrument that would come back, so the refusal names what
      does and which keyword chooses;
    - a negative W (= v3 + v4) or X, which ``TCHZ_BOUNDS`` holds at or
      above zero — TOPAS 6 takes the absolute value of a negative Gaussian
      variance (three zero-cycle runs, issue #1650) and ``ProfileTCHZ`` has no
      such term, so the widths would be wrong; for a negative X what TOPAS does
      is not measured;
    - a Gaussian FWHM² U·tan²θ + V·tanθ + W that goes negative inside the 2θ
      range the file fits (a W or V that is zero to rounding does not), and a
      Lorentzian FWHM X/cosθ + Y·tanθ that does. The range is the dataset's
      ``start_X`` and ``finish_X``, or 0 to 180° where it states neither. A
      width negative only outside it is read, and reported;
    - a value that is not finite;
    - with no ``radius_mm``: two different secondary radii (an ``Rs`` and a
      ``Radius`` disagreeing, or two datasets' radii), a radius stated in
      some datasets and not in others (with neither ``dataset=`` nor
      ``phase=``), a radius that is not positive, or an ``Rs`` or a
      ``Radius(…)`` call that gives none (``TopasModel.radius_unread``).

    A W from 0 up to the Γ_G² clamp (``caglioti._MIN_GAMMA_G2``) is raised to
    it, as the schema raises a stored one. A value outside ``instrument``'s own
    box widens the box rather than being clipped, as the ``.instprm`` reader
    does. ``diagnostics`` names the file's value and what was moved, as
    :func:`to_structure` reports its repairs.
    """
    from ...model.profiles.caglioti import _MIN_GAMMA_G2
    from ...schemas.instrument import _WAVELENGTH_MIN_A, EmissionLine, ProfileTCHZ

    where = model.path or "<model>"

    def datasets_named(found) -> str:
        return ", ".join(str(d) for d in sorted(found))

    # Which datasets are read: every one, the one named, or the chosen
    # phase's. A card above every dataset (``None``) applies to all of them.
    scope: set | None = None
    if dataset is not None:
        if not 0 <= dataset < model.n_datasets:
            raise ValueError(
                f"{where}: dataset={dataset!r}, and the file opens "
                + (f"{model.n_datasets} dataset(s), numbered 0 to "
                   f"{model.n_datasets - 1}" if model.n_datasets
                   else "no xdd-family block, so there is no dataset to choose"))
        scope = {dataset}
    if phase is not None:
        named = {**dict.fromkeys(p.name for p in model.phases),
                 **dict.fromkeys(c.phase for c in model.tchz if c.phase),
                 **model.phase_datasets}
        if phase not in named:
            raise ValueError(
                f"{where}: phase={phase!r} names no phase of the file (its "
                f"phases: {', '.join(repr(n) for n in named) or 'none'})")
        held = set(model.phase_datasets.get(phase, ()))
        held |= {p.dataset for p in model.phases if p.name == phase}
        held |= {c.dataset for c in model.tchz if c.phase == phase}
        held.discard(None)
        if held:
            if scope is not None and not scope & held:
                raise ValueError(
                    f"{where}: phase {phase!r} sits in dataset(s) "
                    f"{datasets_named(held)}, not in dataset {dataset}")
            scope = held if scope is None else scope & held

    def in_scope(ds) -> bool:
        return scope is None or ds is None or ds in scope

    calls = [c for c in model.tchz
             if (phase is None or c.phase in ("", phase)) and in_scope(c.dataset)]
    if not calls:
        chosen = [f"for phase {phase!r}" if phase is not None else "",
                  f"in dataset {dataset}" if dataset is not None else ""]
        raise ValueError(
            f"{where}: states no TCHZ_Peak_Type(…) call"
            + "".join(f" {c}" for c in chosen if c and model.tchz)
            + ", so there is no TCHZ profile to read")
    if dataset is None and phase is None:
        _refuse_a_partly_stated_profile(model, calls, where, datasets_named)
    for call in calls:
        if len(call.args) != 12:
            raise ValueError(
                f"{where}: TCHZ_Peak_Type has {len(call.args)} arguments. TOPAS 6 "
                f"accepts only the twelve-argument form, six (name, value) pairs "
                f"(measured: a ten-argument call stops the program)")
        bad = [k for k, v in enumerate(call.values)
               if v is None or not math.isfinite(v)]
        if bad:
            slot = bad[0] + 1
            raise ValueError(
                f"{where}: TCHZ_Peak_Type's slot {slot} value "
                f"{call.args[2 * slot - 1]!r} does not resolve to a finite "
                f"number.{model._unread.get(call.args[2 * slot - 1], '')}")
    distinct = {c.values for c in calls}
    if len(distinct) > 1:
        owners = sorted({(f"phase {c.phase!r}" if c.phase else "dataset level")
                         + (f" of dataset {c.dataset}" if c.dataset is not None
                            else "")
                         for c in calls})
        # Advice from what tells the calls apart: datasets first, since an
        # instrument describes one pattern; then phases within one dataset.
        spread = {c.dataset for c in calls if c.dataset is not None}
        per_dataset = {frozenset(c.values for c in calls if c.dataset in (d, None))
                       for d in spread}
        if len(per_dataset) > 1:
            advice = (f"They sit in datasets {datasets_named(spread)}, and an "
                      f"instrument describes one pattern: pass dataset= to read "
                      f"one dataset's")
        elif phase is None:
            advice = ("Pass phase= to choose the phase whose call to read"
                      + one_width_for_every_phase("slot 6", "slot 5"))
        else:
            advice = (f"The call in phase {phase!r} and a dataset-level call "
                      f"disagree, and which one TOPAS applies to it is not "
                      f"measured here")
        raise ValueError(
            f"{where}: {len(calls)} TCHZ_Peak_Type calls state {len(distinct)} "
            f"different profiles ({'; '.join(owners)}), and an instrument has "
            f"one. {advice}")
    values = calls[0].values
    widths = tchz_widths(values)
    if -1e-9 * sum(abs(v) for v in values) < widths["w"] < 0.0:
        # W = slot 3 + slot 4 where the two cancel: rounding, not a negative
        # variance (the same part in 1e9 as _held_widths.gaussian_negative_above)
        widths["w"] = 0.0
    if widths["w"] < 0.0 or widths["x"] < 0.0:
        name = "w" if widths["w"] < 0.0 else "x"
        what = ("W = slot 3 + slot 4 (the Z/cos²θ term folds into W)"
                if name == "w" else "X = slot 6 (the 1/cosθ Lorentzian term)")
        raise ValueError(
            f"{where}: TCHZ_Peak_Type{tuple(values)} gives {what} = "
            f"{widths[name]:g}, and this package's "
            f"{'Gaussian FWHM²' if name == 'w' else 'Lorentzian FWHM'} constant is "
            f"bounded below at zero. "
            + (_TOPAS_ABSOLUTE_VARIANCE if name == "w" else
               "What TOPAS does with a negative X is not measured here, so the "
               "profile is refused rather than clamped. ")
            + "Refine the instrument profile from this package's own start "
            "instead")
    # Judged in the 2θ range the file fits (WP-2326). A dataset stating none is
    # judged on the whole axis, as a time-of-flight bank with no window is.
    ranges = [model._ranges.get(ds) for ds in {c.dataset for c in calls}]
    fitted = ((0.0, 180.0) if None in ranges else
              (min(a for a, _ in ranges), max(b for _, b in ranges)))
    inside, outside = judge_spans(negative_spans(**widths), fitted)
    if inside:
        raise ValueError(
            f"{where}: TCHZ_Peak_Type{tuple(values)} gives "
            + ", ".join(f"{n.upper()} = {v:g}" for n, v in widths.items())
            + f", whose {' and '.join(inside)}"
            + ("" if None in ranges else
               f", inside the {fitted[0]:g} to {fitted[1]:g}° the file fits")
            + ". "
            + (_TOPAS_ABSOLUTE_VARIANCE if inside[0].startswith("Gaussian") else
               "A negative width is not a shape. ")
            + "Refine the instrument profile from this package's own start "
              "instead")

    radius = _the_radius(model, where, radius_mm, in_scope, datasets_named,
                         chosen=dataset is not None or phase is not None)
    out = instrument.model_copy(deep=True)
    if not isinstance(out.profile, ProfileTCHZ):
        raise ValueError(
            f"{where}: the instrument passed has a "
            f"{type(out.profile).__name__} profile, and a TCHZ profile reads "
            f"into a ProfileTCHZ")
    for name in ("u", "v", "w", "x", "y"):
        stated = value = widths[name]
        moved: list[str] = []
        if name == "w" and value < _MIN_GAMMA_G2:
            value = _MIN_GAMMA_G2
            moved.append(f"raised to {value:g}, the floor this package holds "
                         f"the Gaussian variance Γ_G² at, as a stored W is")
        param = getattr(out.profile, name)
        # W and X sit on their floors at worst (refused below them above), so
        # their box opens to the value itself and never past a floor
        moved += hold_at(param, value, floored=name in ("w", "x"))
        if moved and diagnostics is not None:
            diagnostics.append(Diagnostic(
                level="info", code="TOPAS_PROFILE_ADJUSTED",
                where=[f"instrument.profile.{name}"],
                message=(f"{where}: TCHZ_Peak_Type gives {name.upper()} = "
                         f"{stated:g}, " + "; and ".join(moved) + ". The value "
                         "is held (vary=False).")))
    if outside and diagnostics is not None:
        diagnostics.append(dip_outside(
            "TOPAS_PROFILE_ADJUSTED", where, outside,
            f"the {fitted[0]:g} to {fitted[1]:g}° the file fits"))
    if radius is not None:
        out.geometry.goniometer_radius_mm = radius
    lines = _the_lines(model, {None} if scope is None else scope) or ()
    if out.source.kind == "neutron_cw" and model.neutron and len(lines) == 1:
        moved = hold_at(out.source.wavelength, lines[0][0], floored=True)
        if moved and diagnostics is not None:
            diagnostics.append(Diagnostic(
                level="info", code="TOPAS_PROFILE_ADJUSTED",
                where=["instrument.source.wavelength"],
                message=(f"{where}: the emission line gives lo = {lines[0][0]:g}, "
                         + "; and ".join(moved) + ". The value is held "
                         "(vary=False).")))
    if out.source.kind == "xray_cw" and not model.neutron:
        if lines:
            out.source.lines = [EmissionLine(
                wavelength=Parameter(value=lam, vary=False, unit="A",
                                     min=min(lam, _WAVELENGTH_MIN_A)),
                weight=Parameter(value=area / lines[0][1], min=0.0, vary=False))
                for lam, area in lines]
        angle, unsettled = _the_lp_factor(model, {None} if scope is None else scope)
        if angle is not None:
            hold_at(out.source.polarization, _lp_polarization(angle))
        elif unsettled:
            polarization_unread(diagnostics, where, ", ".join(unsettled),
                                "its angle is not one number, so the instrument "
                                "passed keeps its own")
    return out


def _refuse_a_partly_stated_profile(model: TopasModel, calls, where: str,
                                    datasets_named) -> None:
    """Refuse a file where some datasets or phases state a TCHZ call and
    others do not, read with neither ``dataset=`` nor ``phase=`` (the review
    of #1646, Rule 1). Each phase block of each dataset is a place the profile
    can be stated: by a call of its own or by a dataset-level one (``phase``
    ``""``), and a call above every dataset (``dataset`` ``None``) covers
    them all. A dataset with no phase block counts as one place. Where some
    places are covered and some are not, no place of the file states the
    instrument that would come back, so the refusal names what does and which
    keyword chooses. A file with a phase that has no name (or an ``hkl_Is`` or
    ``xo_Is`` block inside a ``str``) is refused at dataset level only: no
    ``phase=`` could name those places, so the phase-level test does not run."""
    places: set = set()
    for name, datasets in model.phase_datasets.items():
        places.update((d, name) for d in (tuple(datasets) or (None,)))
    places.update((c.dataset, c.phase) for c in model.tchz if c.phase)
    for d in range(model.n_datasets):
        if not any(pd in (d, None) for pd, _ in places):
            places.add((d, None))

    def covered(place) -> bool:
        pd, pn = place
        return any((c.dataset is None or pd is None or c.dataset == pd)
                   and (c.phase == "" or pn is None or c.phase == pn)
                   for c in calls)

    stating = {p for p in places if covered(p)}
    silent = places - stating
    if not stating or not silent:
        return
    stating_ds = {d for d, _ in stating if d is not None}
    silent_ds = {d for d, _ in silent if d is not None}
    if silent_ds - stating_ds:
        raise ValueError(
            f"{where}: dataset(s) {datasets_named(stating_ds)} state a "
            f"TCHZ_Peak_Type(…) call and dataset(s) "
            f"{datasets_named(silent_ds - stating_ds)} state none, and an "
            f"instrument describes one pattern, so no dataset of the file "
            f"states the instrument that would come back. Pass dataset= to "
            f"read one dataset's")
    if any(str(n).startswith("<unnamed") for _, n in places if n):
        # a phase with no name, or the second block an ``hkl_Is``/``xo_Is``
        # opens inside one ``str``, is not told apart from the others by any
        # keyword, so a phase-level refusal would be a guess
        return
    named = sorted({n for _, n in stating if n}, key=str)
    silent_names = sorted({n for _, n in silent if n}, key=str)
    raise ValueError(
        f"{where}: phase(s) {', '.join(repr(n) for n in named) or 'none'} "
        f"state a TCHZ_Peak_Type(…) call and phase(s) "
        f"{', '.join(repr(n) for n in silent_names)} state none (another "
        f"peak shape or no call), so no phase of the file states the "
        f"instrument that would come back. Pass phase= to choose the phase "
        f"whose call to read. The instrument then gives every phase that one "
        f"width")


def _the_radius(model: TopasModel, where: str, radius_mm, in_scope,
                datasets_named, *, chosen: bool = True) -> float | None:
    """The secondary radius :func:`to_instrument` sets: ``radius_mm`` where
    the caller states one, else the one radius the datasets read state, else
    ``None`` (the caller's instrument keeps its own). Each refusal names the
    keyword that gets past it."""
    way_out = "Pass radius_mm= to state the radius yourself"
    if radius_mm is not None:
        if not 0.0 < float(radius_mm) < math.inf:
            raise ValueError(f"{where}: radius_mm={radius_mm!r} is not a radius")
        return float(radius_mm)
    if model.radius_unread and model.radius_unread[0] == ("Rs",):
        raise ValueError(
            f"{where}: states an Rs whose value does not resolve to a number, "
            f"so the file's secondary radius is not known."
            f"{model._unread.get('Rs', '')} {way_out}")
    if model.radius_unread:
        raise ValueError(
            f"{where}: states Radius{tuple(model.radius_unread[0])}, which gives "
            f"no secondary radius: that is the last value of Radius(rs) or "
            f"Radius(rp, rs).{model._unread.get('Radius', '')} {way_out}")
    if not chosen and model.secondary_radii:
        # No dataset or phase chosen: every dataset of the file is read, so a
        # dataset that states no radius beside one that does is a file whose
        # instrument is stated by none of its datasets.
        stating = set(model.secondary_radius_datasets)
        silent = (set() if None in stating
                  else set(range(model.n_datasets)) - stating)
        if silent:
            raise ValueError(
                f"{where}: states a secondary radius in dataset(s) "
                f"{datasets_named(stating)} and none in dataset(s) "
                f"{datasets_named(silent)}, and an instrument has one, so no "
                f"dataset of the file states the instrument that would come "
                f"back. Pass dataset= to read one dataset's, or radius_mm= to "
                f"state the radius yourself")
    stated = [(r, d) for r, d in zip(model.secondary_radii,
                                     model.secondary_radius_datasets, strict=True)
              if in_scope(d)]
    radii = {r for r, _ in stated}
    if len(radii) > 1:
        spread = {d for _, d in stated if d is not None}
        per_dataset = {d: {r for r, e in stated if e in (d, None)} for d in spread}
        across = len(spread) > 1 and all(len(v) == 1 for v in per_dataset.values())
        raise ValueError(
            f"{where}: states "
            + (f"a different secondary radius in datasets {datasets_named(spread)}"
               if across else "the secondary radius two ways")
            + f" ({', '.join(f'{r:g}' for r in sorted(radii))} mm), and an "
            f"instrument has one. "
            + ("Pass dataset= to read one dataset's, or radius_mm= to state "
               "the radius yourself" if across else way_out))
    if radii and not 0.0 < next(iter(radii)) < math.inf:
        raise ValueError(
            f"{where}: states a secondary radius of {next(iter(radii)):g} mm, "
            f"which is not a radius. {way_out}")
    return next(iter(radii)) if radii else None


def _reserved_phase_terms(model: TopasModel, ip: int, terms, reported=None) -> dict:
    """The phase terms read from the names ``p<i>_<term>``, which TOPAS has no
    keyword for. A file that states one is taken to mean it, so each one read
    is appended to ``reported`` as ``(phase index, term)`` for
    ``TOPAS_PHASE_TERM_READ``."""
    import rietx as rx

    out = {}
    for term in terms:
        read = model.symbols.get(f"p{ip}_{term}")
        if read is None or read.value is None:
            continue
        if reported is not None:
            reported.append((ip, term))
        out[term] = rx.Parameter(value=read.value, min=0.0)
    return out



def _tail(param: Parameter, value: float | None = None) -> str:
    """One value grammar, one direction: ``@ <value>`` (free) or ``! <value>``
    (held) — Technical Reference §2.1's ``@``/``!`` spellings, never the bare
    "a name is itself the refine flag" form, so nothing here depends on a
    symbol table. ``repr`` rather than a fixed format: it is the shortest
    decimal that reads back to the same double (:func:`_resolve`/``_NUM`` parse
    ordinary decimal and exponent notation alike), which is what a *value*
    round trip needs — a fixed precision would round every number written.

    A **non-finite** value is refused. ``Parameter`` does not forbid one and a
    converged fit cannot reach one, but ``repr`` spells it ``inf``/``nan``,
    which TOPAS does not parse — so the file would be written and fail
    somewhere else, in someone else's program. Surfaced by the review pass on
    this writer and answered for all three GSAS/TOPAS/FullProf writers at once
    (WP-1118). The check lives in :func:`_number`, not here, because an
    anisotropic site's ``beq`` is the one number this writer spells without a
    tail — held unconditionally, whatever its ``vary`` says — and a guard only
    the tail carried would have let exactly that one through.
    """
    return (f"{'@' if param.vary else '!'} "
            f"{_number(param.value if value is None else value)}")


def _number(value: float) -> str:
    """One value, as the shortest decimal that reads back to the same double.

    See :func:`_tail` for why ``repr``, and for why the non-finite refusal is
    at this rank rather than one up.
    """
    if not math.isfinite(value):
        raise ValueError(
            f"a parameter's value is {value!r}, which `repr` spells "
            f"'{value}' and TOPAS does not parse — refused here rather "
            f"than written into a file that fails in another program")
    return repr(value)


def _operation_set(group) -> frozenset[str]:
    """A nuclear group's operations as a set, translations wrapped into [0, 1).

    ``gemmi.SpaceGroup`` and :class:`~rietx.crystallography.symmetry.OperatorGroup` both answer
    ``operations()``, so a symbol and a list compare as the groups they are,
    never by spelling.
    """
    return frozenset(op.wrap().triplet() for op in group.operations())


class _GroupIdentityRefusal(ValueError):
    """A refusal about which group the phase is (parent k, untabulated, setting,
    family): the ones a P 1 restatement answers, unlike a missing moment or a
    phase's own k, which P 1 carries no better."""


def _magnetic_group_line(phase, *, ion_species_ok: bool = False) -> str | None:
    """The ``mag_space_group`` value to write for ``phase``, or a refusal.

    ``None`` for a nuclear phase.  TOPAS names a magnetic group only by its
    BNS number or symbol from its own table (Technical Reference § 9, p. 65,
    ``[mag_space_group $symbol]``; there is no operator-list form), and
    :func:`to_structure` resolves a number to spglib's **standard-setting**
    operators.  So the writer states the number exactly when the phase's
    operator set *is* that number's standard setting, and refuses by name
    otherwise, because the file would propagate the moments over a
    different group than the one they refined under.  One of the nine
    numbers that name two settings (BNS 16.3, 27.80, 32.137, 34.158, 35.167,
    37.182, 42.221, 43.226 and 44.231) is refused in either setting.  TOPAS 6
    builds the published setting from the number for 27.80 and 16.3
    (measured, rietx #2322; the other seven are not measured), while
    ``magnetic_group`` here returns spglib's database setting, so for those
    two the same number means one setting to TOPAS and the other to rietx; the
    text quotes both operator lists.  Three more things
    TOPAS's ``str`` cannot state are refused rather than dropped:

    * a phase whose **nuclear** group is not the magnetic group's family group
      (its operations with time reversal dropped).  TOPAS generates a magnetic
      ``str``'s atoms with the magnetic operators, and TOPAS's own magnetic
      examples comment ``space_group`` out beside ``mag_space_group``, so the
      writer states no ``space_group`` and the reader derives the family group
      (tier 2 of :func:`~rietx.crystallography.magcif.resolve_nuclear_symmetry`).  A phase refined
      under a larger parent (issue #457's tier 1, Cr₂WO₆'s ``Pn'nm`` in
      ``P4₂/mnm``) lists one site per *parent* orbit, which the magnetic group
      splits, so part of each such orbit would vanish from the file;
    * a magnetic group on a phase with **no** site moment: the reader carries
      no group back for it (:func:`_magnetic_specs`), so the write would lose
      it — and a group with no moment constrains nothing;
    * a **propagation vector** in either of its two forms: the parent k a
      supercell records (``MagneticSymmetry.parent.propagation_vectors``,
      any that is not Γ) and
      a phase's own k hypothesis (``Phase.propagation_vector``).  A ``str``
      states neither, and the file would read back as k = 0 in its cell.
    """
    from ...crystallography.magcif import (
        MagCifError,
        is_commensurate_zero,
        resolve_nuclear_symmetry,
    )
    from ...crystallography.magnetic.operators import (
        _two_settings,
        identification,
        magnetic_group,
    )
    from ...crystallography.symmetry import resolve_group
    from ...schemas.structure import MagneticSymmetry

    where = f"phase {phase.name!r} cannot be written to a TOPAS `.inp`"
    if getattr(phase, "propagation_vector", None) is not None:
        raise ValueError(
            f"{where}: it carries the propagation vector k = "
            f"({', '.join(phase.propagation_vector)}), and a TOPAS `str` has no "
            f"keyword for one, so the file would read back as k = 0. The "
            f"Structure's own JSON (Structure.model_dump_json) carries a k "
            f"hypothesis; no CIF this package writes does")
    mag = phase.magnetic_symmetry
    if mag is None:
        return None
    moments = [a for a in phase.atoms if a.moment is not None]
    if not moments:
        raise ValueError(
            f"{where}: it carries a magnetic group and no site moment, and a "
            f"TOPAS reader builds no magnetic group for a phase whose sites "
            f"state no mlx/mly/mlz, so the group would be lost on the way "
            f"back. A group with no moment constrains nothing; drop "
            f"magnetic_symmetry, or give the magnetic sites their moments")
    stated_k = mag.parent.propagation_vectors if mag.parent is not None else None
    parent_k = next((k for k in stated_k or () if not is_commensurate_zero(k)), None)
    if parent_k is not None:
        raise _GroupIdentityRefusal(
            f"{where}: it is a magnetic supercell built from the parent "
            f"propagation vector k = ({', '.join(parent_k)}"
            f"), and a TOPAS `str` has no keyword for the parent k, so the file "
            f"would read back as a k = 0 structure in this cell. A magCIF "
            f"(Structure.to_cif) states it the same way, as k = 0 in this "
            f"cell, and drops the parent k too; the Structure's own JSON "
            f"(Structure.model_dump_json) is the export that keeps it")
    group = mag.group()
    found = identification(group)
    if not found.named:
        raise _GroupIdentityRefusal(
            f"{where}: its magnetic group ({group.order} operations) is not "
            f"one of the tabulated magnetic space groups ({found.reason}), and "
            f"TOPAS states a magnetic group only by its number or symbol. A "
            f"magCIF (Structure.to_cif) carries the operator list")
    number = found.bns_number
    lists = _two_settings(magnetic_group(number))
    if lists is not None:
        # One of the nine numbers that name two settings: a file stating the
        # number would not say which the moments are in, whichever setting the
        # phase is in.  A group-identity refusal, so p1_expand="auto" restates
        # the phase in P 1 instead.
        symbol, _, pair, published, database = lists
        raise _GroupIdentityRefusal(
            f"{where}: its magnetic group is BNS {number} ({symbol}), which a "
            f"TOPAS file states as `mag_space_group {number}`, one of "
            f"nine numbers that name two settings (the published reference "
            f"setting: {'; '.join(published)}; spglib's database setting, the "
            f"published one with {pair} exchanged: {'; '.join(database)}; the "
            f"centring translations are the same in both). For 27.80 and "
            f"16.3, TOPAS 6 builds the published setting from "
            f"`mag_space_group` (measured, rietx #2322), while "
            f"`magnetic_group` here returns the database's; for the other seven "
            f"numbers which setting TOPAS builds is not measured. A moment on "
            f"the crystal axes is a different "
            f"magnetic structure in the two. Export a magCIF "
            f"(Structure.to_cif), which keeps the operator list, or pass "
            f"p1_expand='auto', which writes the phase in P 1 "
            f"(mag_space_group 1.1) with every atom of the cell and its "
            f"moment stated, each copy tied to the parameter it copies")
    standard = MagneticSymmetry.model_validate(number)
    if set(standard.group().all_operations()) != set(group.all_operations()):
        raise _GroupIdentityRefusal(
            f"{where}: its magnetic group is BNS {number} in a setting other "
            f"than the standard one, and TOPAS's `mag_space_group {number}` "
            f"generates the standard setting's operators, so the moments "
            f"would be propagated over a different set of operations than the "
            f"one they refined under. Transform the phase to the standard "
            f"setting first, or export a magCIF (Structure.to_cif), which "
            f"carries the operator list")
    try:
        family = resolve_nuclear_symmetry(None, standard, f"phase {phase.name!r}",
                                          nuclear_group="file")
    except MagCifError as exc:  # pragma: no cover - a named group has a family
        raise ValueError(f"{where}: {exc}") from exc
    nuclear = resolve_group(phase.space_group, phase.symmetry_operations)
    if _operation_set(family) != _operation_set(nuclear):
        # The test is the groups; the message names the orbits it costs,
        # since a phase read from a magCIF lists every orbit whole (#715).
        from ...crystallography.magcif import _orbit_size

        nuclear_ops = list(nuclear.operations())
        family_ops = list(family.operations())
        # The family group need not be the smaller one: a phase under P 1
        # with a P2₁/c magnetic group gains positions rather than losing them.
        split, grown = [], []
        for atom in phase.atoms:
            xyz = (atom.x.value, atom.y.value, atom.z.value)
            n_nuclear = _orbit_size(nuclear_ops, xyz)
            n_family = _orbit_size(family_ops, xyz)
            if n_family < n_nuclear:
                split.append(f"{atom.label!r} ({n_family} of {n_nuclear})")
            elif n_family > n_nuclear:
                grown.append(f"{atom.label!r} ({n_family} against {n_nuclear})")
        under = (f"(positions under the magnetic operators, against those "
                 f"under {phase.space_group!r})")
        clauses = []
        if split:
            clauses.append(f"these sites would each generate only part of "
                           f"their orbit {under}: {', '.join(split)}")
        if grown:
            clauses.append(f"these sites would each generate positions the "
                           f"fitted model does not hold {under}: "
                           f"{', '.join(grown)}")
        cost = (
            f", so {'; and '.join(clauses)}. List one site for each orbit of "
            f"the magnetic group and"
            if clauses else
            ". Every listed site keeps its orbit, but TOPAS would refine the "
            "positions under the magnetic group's site symmetry, a different "
            "model from the one fitted. To accept that,")
        raise _GroupIdentityRefusal(
            f"{where}: its positions refine under {phase.space_group!r} and "
            f"its moments under BNS {number}, whose family group (its "
            f"operations with time reversal dropped) is {family.xhm()!r}. A "
            f"TOPAS magnetic `str` generates its atoms with the magnetic "
            f"operators alone{cost} state the phase under "
            f"{family.xhm()!r} yourself (a CIF round trip with "
            f"nuclear_group='file' keeps the parent's sites and does not "
            f"restate them), or export a magCIF (Structure.to_cif)")
    for atom in moments:
        # On a neutron pattern the `occ` species can state the ion: the nuclear
        # length is the element's whatever the charge, so writing the ion
        # changes the magnetic form factor only, to the one rietx computed
        if atom.moment.ion != atom.species and not ion_species_ok:
            raise ValueError(
                f"{where}: site {atom.label!r} has species {atom.species!r} "
                f"and magnetic ion {atom.moment.ion!r}, and TOPAS takes the "
                f"magnetic form factor from the site's `occ` species, so the "
                f"file cannot state the two apart. Set the species to the ion "
                f"(or the ion to the species) first")
    return number


#: Origin-choice-1 groups of these space-group numbers are the ones TOPAS 6
#: stops on when written with its ``S`` suffix: they are axis permutations of
#: #50 and #68, and only their bare symbols generate (checked over all 33
#: groups with an origin choice).
_TOPAS_NO_S_SUFFIX = frozenset({50, 68})


def _topas_space_group(symbol: str) -> str:
    """The space group as TOPAS's ``sgcom5`` names it.

    ``get_spacegroup(...).xhm()`` spells origin choice 1 ``F d -3 m:1``, and
    TOPAS stops on that ("Space group not found in sgcom5.cpp"): the Technical
    Reference (``space_group``, p. 127) suffixes only the *second* setting
    (``I_41/A_M_D:2``).  The first setting is spelled with TOPAS's own ``S``
    (site-symmetry origin) suffix, ``Fd-3mS``, which :data:`_SG_SUFFIX` reads
    back as ``:1`` and which is not an assumption on the way in the way a bare
    symbol is.  Measured on TOPAS 6 over all 33 groups with an origin choice,
    ``S`` generates the operators of the bare symbol in 24, is not found for
    the nine axis permutations of #50 and #68 (written bare), and the bare
    symbol alone stops on ``P 4/n c c``.  ``:2``, ``:H`` and ``:R`` are
    accepted as written.
    """
    sg = get_spacegroup(symbol)
    name = sg.xhm()
    if not name.endswith(":1"):
        return name
    base = name[:-2]
    return base if sg.number in _TOPAS_NO_S_SUFFIX else base.replace(" ", "") + "S"


def _snapped_xyz(sg, atom) -> list[float]:
    """The atom's coordinates, moved onto its special position if it sits near one.

    rietx expands a site within ``SITE_TOL`` of a special position at that
    position (:func:`~rietx.crystallography.symmetry.site_orbit`), so its
    multiplicity is the special one while the *stored* coordinate stays the
    caller's rounded number.  A program with a tighter tolerance reads the
    rounded number as a general position: TOPAS, given ``x 0.3333 y 0.6667`` in
    ``P 63 m c``, generates 12 positions where rietx's own forward model has 2,
    and warns "equivalent positions at a distance of 0.000325 Angstroms".
    The written number is the one rietx computes with.  A site already on its
    position, or one whose orbit rietx refuses, is written as stored.
    """
    xyz = np.array([atom.x.value, atom.y.value, atom.z.value], dtype=float)
    try:
        orbit = site_orbit(sg, xyz)
    except ValueError:
        return xyz.tolist()
    if not orbit.shift:
        return xyz.tolist()
    delta = orbit.position - xyz
    return (xyz + delta - np.rint(delta)).tolist()


#: A site's displacement, ADP or moment DOF.
_SITE_DOF = re.compile(rf"\.atoms\.{SEGMENT}\.(dof\.|adp\.|moment\.)")


def _flags_misstate_the_table(structure: Structure) -> bool:
    """True when the ``@``/``!`` form would misstate what the stored flags refine.

    The rows are the scale, the cell and each atom's coordinates, occupancy
    and displacement, which that form writes from each ``Parameter``'s own
    flag. The table (:func:`~.topas_refined.stored_rows`) says what those flags
    refine. The form is right when every row moves exactly when its flag is
    set, and every moving row is a parameter of its own: free itself, or
    following one site DOF that no other row follows (a general position's
    ``x``). A tetragonal ``b`` following ``a``, a flagged symmetry-fixed angle
    and a special position's ``y`` following its ``x`` each fail it (#1853).
    So does a free parameter outside those rows, such as a sample width, which
    that form writes as a held number (WP-1911).
    """
    from collections import Counter

    from ..instrument_profile import _parameters_in
    from .topas_refined import stored_rows

    plain: dict[str, Parameter] = {}
    for ip, phase in enumerate(structure.phases):
        base = f"phases.{ip}"
        plain[f"{base}.scale"] = phase.scale
        for name in ("a", "b", "c", "alpha", "beta", "gamma"):
            plain[f"{base}.cell.{name}"] = getattr(phase.cell, name)
        for ia, atom in enumerate(phase.atoms):
            site = _atom_paths.base(ip, phase.atoms, ia)
            for name in ("x", "y", "z", "occ"):
                plain[f"{site}.{name}"] = getattr(atom, name)
            if atom.aniso is None:
                plain[f"{site}.biso"] = atom.biso
            else:
                for name in _ADP_KEYS:
                    plain[f"{site}.{name}"] = getattr(atom.aniso, name)
    if not any(p.vary for p in _parameters_in(structure)):
        return False
    rows = {r.path: r for r in stored_rows(structure)}
    free = {path for path, r in rows.items() if r.vary}
    # a site's own DOFs are behind its rows, and `_moment_tail` states a moment's
    if any(path not in plain and not _SITE_DOF.search(path) for path in free):
        return True
    followers = Counter(src for r in rows.values() if r.tie is not None
                        for src, _ in r.tie.terms)
    for path, param in plain.items():
        row = rows.get(path)
        if row is None:
            continue
        if row.tie is None:
            moving, own = row.vary, True
        else:
            moving = any(src in free for src, _ in row.tie.terms)
            (src, coeff), *rest = row.tie.terms or (("", 0.0),)
            own = (not rest and coeff == 1.0 and src not in plain
                   and followers[src] == 1)
        if moving != (param.vary is True) or (moving and not own):
            return True
    return False


def from_structure(structure: Structure, *,
                   diagnostics: list[Diagnostic] | None = None,
                   p1_expand: bool | Literal["auto"] = False,
                   free=None, scale: str | None = None, instrument=None,
                   pattern=None, data_name: str | None = None,
                   names: dict | None = None) -> str:
    """Serialise ``structure`` as TOPAS ``.inp`` text — the inverse of
    :func:`to_structure`.

    Carries exactly what :func:`to_structure` reads back and nothing more:
    per phase, the space group, the six cell edges, and every atom's
    coordinates, occupancy and displacement (isotropic ``beq`` or, when
    ``atom.aniso`` is set, the six ``u11``…``u23`` components alongside a
    held ``beq`` record — the same asymmetry :func:`to_structure` builds).
    Each :class:`~rietx.schemas.Parameter`'s own ``vary`` is written as the
    format's ``@``/``!`` flag where that states what the flags refine (else
    the named form under **After a fit**), never a bare backtick, so reading
    the file back
    needs no symbol table to recover it (WP-1118's own finding: a *name* also
    means "free" in TOPAS's primary spelling, but that form ties the flag to
    a fresh symbol per parameter for no gain here).

    **A magnetic phase** (WP-1328) is written the way TOPAS's own magnetic
    examples state one: ``mag_space_group`` with the BNS number and no
    ``space_group``, and on each moment-bearing site ``mlx mly mlz`` in
    TOPAS's fractional basis (the stored crystal-axis μ_B divided by the
    edge, :func:`_moment_tail`) plus ``mg`` where a Landé g is stated.  The
    round trip returns each component within one ulp, most to the bit.
    What such a ``str`` cannot state is refused by name
    (:func:`_magnetic_group_line`): a group in a non-standard setting or with
    no number, a nuclear group larger than the magnetic group's family group,
    a group with no moment, a magnetic ion different from the site's species,
    and a propagation vector in either form.  ``mag_only`` and
    ``mag_only_for_mag_sites`` are never written, because the model has no
    magnetic-only phase; nor is a Fourier-component moment, which the model
    has no form for.  The group's ``symbol`` rides as a comment and its
    ``setting``/``og_number``/``uni_number`` come back as the number's own.

    **What does not round-trip, because it is not built from a ``.inp`` at
    all**: the emission profile and instrument geometry TOPAS states are on
    ``TopasModel``, not ``Structure`` — :func:`to_structure` never builds an
    ``Instrument`` — and cell/site bound windows (``min``/``max``) are
    dropped rather than written, since :func:`to_structure`'s own ``_p()``
    only ever narrows a *stated* bound and a Structure carries no window a
    caller cannot already see on the ``Parameter`` itself. A phase's size
    and strain widths and its Stephens anisotropic-strain block are written
    as ``str``-level ``lor_fwhm``/``gauss_fwhm`` equations
    (:func:`_width_lines`), after the cell and before the sites, which TOPAS
    convolves into whatever peak type the input carries; a phase at every
    identity writes none, so its file is what it always was. The
    magnetic-only widths, extinction and a spherical-harmonics texture are
    stated only with ``instrument=``, since the last two depend on the radiation
    or the specimen's geometry. Without it a phase carrying a non-default value
    there is written without it, and TOPAS computes narrower magnetic lines
    or untextured, unextinguished intensities than rietx does. A peak equation
    is not translated either. A March-Dollase preferred orientation is written
    as its own equation (:mod:`.topas_texture`). Pass
    ``diagnostics=`` a list to have each such term named,
    ``TOPAS_FIELD_NOT_WRITTEN``, and with them a phase whose intensities rietx
    does not take from its atoms, the restraints, the rigid bodies
    (whose atoms are written where the body puts them) and any stored refine
    flag the file cannot state, such as an extinction's (WP-1911).
    :func:`to_structure` reads back the preferred orientation; the reader
    reports the widths under ``coverage``.

    Space groups are written ``get_spacegroup(phase.space_group).xhm()``
    (:func:`_topas_space_group`: origin choice 1 is TOPAS's ``S`` suffix, since
    it has no ``:1`` and stops on one), never the phase's own stored spelling:
    the ``:1``/``:2``/``:H``/``:R``
    suffix a bare symbol can leave ambiguous is what a reader may have
    *resolved* (root CLAUDE.md § "Where a file states its symmetry twice"),
    and re-exporting the stored string would launder that resolution back
    into the ambiguous form. ``normalize_space_group`` only strips a
    *trailing* TOPAS-shaped suffix letter (``Z``/``S``/``R``/``H``), so a
    colon-suffixed ``xhm()`` string passes through unrecognised and lands on
    ``phase.space_group`` exactly as written; compare space groups with
    ``get_spacegroup(...).xhm()`` on both sides, not by string, since the
    written spacing (``"P n -3 m"``) need not match a caller's own.

    **A site near a special position is written on it** (:func:`_snapped_xyz`):
    TOPAS reads the ICSD's ``x 0.3333`` as a general position and generates a
    multiple of the atoms rietx computes with.  The stored coordinate is
    unchanged; a fit's free coordinate is written at the same value.

    A species is written as the atom rietx computes, in TOPAS's spelling
    (:func:`topas_species`), and none is refused. Where rietx computes the
    neutral atom for an ion its table lacks (``Fe+``), the file states the
    neutral element. Pass ``diagnostics=`` a list to have each such label
    named, ``TOPAS_SPECIES_WRITTEN_NEUTRAL``. A site carrying a moment keeps
    its ion (``Fe4+`` → ``Fe+4``), since TOPAS reads the magnetic form factor
    from it and rietx computes the moment from that ion.

    **``p1_expand=True``** writes every phase as the explicit list of the atoms
    of its cell, in ``P 1``, each with its own moment
    (:func:`~rietx.crystallography.magnetic.p1.restate_in_p1`, the model's own
    expansion with time reversal and the axial rule), and a magnetic phase as
    ``mag_space_group 1.1`` with the species set to the magnetic ion.  It is the
    one route by which a magnetic phase the writer refuses (a k ≠ 0 supercell,
    a family group TOPAS has no number for, a setting other than the standard
    one, one of the nine numbers that name two settings) reaches TOPAS.
    Every flag is written ``!``: the ties that made the
    copies one parameter are not stated, so TOPAS refines nothing until the
    caller frees what they choose. The exception is a structure whose stored
    flags the ``@`` form cannot state (:func:`_flags_misstate_the_table`),
    which is written with its ties, as under **P1 with ties** below.

    **After a fit** (#722, #721 item 3): ``free=`` a ``Refinement`` writes the
    fit's free set and its ties instead of the stored flags, which a plan-driven
    fit leaves ``False``; each free parameter under a name derived from its path
    (a name is TOPAS's refine flag, Technical Reference § 2.1) and each tie as an
    equation over its source's name or, for an equality, as one shared name
    (§ 2.3), with the source's finite bounds as ``min``/``max``
    (:mod:`.topas_input`, :mod:`.topas_refined`). ``free=`` also takes a
    ``RefinementResult`` or a list of paths, which carry no ties. ``scale=
    "topas"`` writes the scale in TOPAS's convention (× 100 for neutrons, × K for
    X-rays, :func:`~.topas_refined.topas_scale_factor`) and needs
    ``instrument=``, which names the radiation; ``"rietx"`` writes rietx's. Without
    ``free=`` the stored ``Parameter.vary`` flags are the free set, read through
    one ``ParameterTable`` (:func:`~.topas_refined.stored_rows`, #1853). TOPAS
    imposes no Laue-class tie from ``space_group``, so a tetragonal ``b`` is
    written as ``a``'s name, a symmetry-fixed angle is held whatever its flag
    says, and a fully fixed site asking to vary is refused, as the table
    refuses it. A ``@`` flag cannot state a tie, so where the ``@``/``!`` form
    above would refine something other than the table does, a freed sample
    width included, the file is written this way even with nothing else given
    (:func:`_flags_misstate_the_table`). The file's header says which. ``names=`` a dict to collect ``{TOPAS name: (path, a, b)}``, the
    named value being ``a·path + b``. Without ``free``, ``scale``,
    ``instrument``, and with flags the ``@`` form states, nothing below changes.

    **A whole input** (#732): with ``instrument=`` the ``str`` also carries the
    peak shape (rietx's TCHZ width laws as ``pv_fwhm``/``pv_lor`` equations) and
    the Sabine extinction (a ``scale_pks`` equation), and with ``pattern=`` as
    well the file is a whole input: the ``xdd`` block naming ``data_name`` (the
    data written beside it by :func:`write_topas_inp`), the weighting, the
    emission lines, ``neutron_data``, ``LP_Factor``, zero and displacement, the
    background (a P-spline as ``fit_obj`` pieces with its smoothing penalty),
    FCJ axial divergence as ``Finger_et_al`` and the calculation step
    (:mod:`.topas_input`). On a neutron pattern a moment-bearing site's
    species is written as its moment ion. A term with no TOPAS statement here is
    refused by name. The sample widths are stated once: folded into
    ``pv_fwhm``/``pv_lor`` with ``instrument=``, as :func:`_width_lines`'
    ``str``-level lines without it (a free width written over its name). A
    whole input also states a spherical-harmonics texture, as rietx's own series
    (:func:`~.topas_texture.texture_items`).  The refusals include a peak equation and an absorption correction:
    one you state, one rietx works out from a capillary radius or a thickness,
    and the sec(theta) factor of a transmission plate, which that geometry
    cannot switch off (WP-1911).

    With ``instrument=`` and no ``pattern=`` the file is the ``str`` blocks
    with their peak shape.  It never states the data, the wavelengths, the
    background, the polarisation or the calculation step, and its header says
    so.  ``TOPAS_FIELD_NOT_WRITTEN`` names each other instrument term that is
    away from its off state (:func:`~.topas_input.no_pattern_terms`); nothing
    is refused for it.

    **P1 with ties** (#721): beside ``free=``, ``scale=``, ``instrument=`` or
    ``pattern=``, ``p1_expand=True`` writes every phase the same way but each
    copy as an equation over the parameter it copies (``R·x + t`` of its site's
    coordinates, its site's B, its site's moment carried by the image's axial
    matrix), so the file refines as the model does. ``"auto"`` restates only a
    phase this writer would refuse for its magnetic group (a k ≠ 0 supercell,
    an untabulated family group, a non-standard setting, one of the nine
    numbers that name two settings) and says so,
    ``TOPAS_PHASE_RESTATED_IN_P1``; a bare ``"auto"`` with no such phase writes the
    plain form ``False`` writes. ``p1_expand`` is ``False``, ``True`` or ``"auto"``
    and raises on anything else. A phase with a magnetic-only width is
    written as two ``str`` sharing every parameter, the nuclear part and
    ``"<name> magnetic part"`` whose ``mag_only`` sites and magnetic group carry
    the moments and whose Lorentzian terms add the width. A phase that also has
    extinction is refused: one Sabine factor on both components has no two-``str`` form.

    Four refusals besides the phase-name quote check above, the fourth being
    :func:`_tail`'s on a non-finite value. A label or
    species carrying whitespace: a ``site`` line is space-separated, so an
    embedded space is read back as an extra, silently dropped token rather
    than part of the name. A label or species carrying a single quote:
    unlike ``phase_name``, a site's label and species are not quoted, so an
    unquoted ``'`` opens a line comment (:func:`strip_comments`) and drops
    everything after it on that line, x/y/z/occ/beq included.
    """
    from ..._about import DIST_NAME
    from ...crystallography.symmetry import refuse_modulation
    from .export_loss import refuse_without_atoms
    from .topas_input import any_phase_needs_p1, check_p1_expand

    refuse_without_atoms(structure, "write_topas_inp()")
    check_p1_expand(p1_expand)
    for phase in structure.phases:
        refuse_modulation(phase, "a TOPAS `.inp`")
    refined_path = (free is not None or scale is not None
                    or instrument is not None or pattern is not None
                    or _flags_misstate_the_table(structure))
    if p1_expand == "auto" and not refined_path and not any_phase_needs_p1(structure):
        p1_expand = False    # nothing to restate: the plain form, as False writes it
    stated = structure
    if p1_expand is True and not refined_path:
        from ...crystallography.magnetic.p1 import restate_in_p1

        structure = restate_in_p1(structure, species_as_ion=True)
    elif refined_path or p1_expand:
        from .topas_input import from_structure_refined

        text, _ = from_structure_refined(structure, free=free, scale=scale,
                                         instrument=instrument, pattern=pattern,
                                         data_name=data_name, p1_expand=p1_expand,
                                         diagnostics=diagnostics, names=names)
        return text
    start = len(diagnostics) if diagnostics is not None else 0
    lines: list[str] = [f"' Written by {DIST_NAME}.io.projects.topas.write_topas_inp"]
    from .topas_texture import march_lines

    for ip, phase in enumerate(structure.phases):
        if '"' in phase.name:
            raise ValueError(
                f"phase name {phase.name!r} cannot be written to a TOPAS "
                f"`.inp`: it contains a double quote, which the reader takes "
                f"as the closing one. Set phase.name to a name without it")
        if "\n" in phase.name or "\r" in phase.name:
            raise ValueError(
                f"phase name {phase.name!r} cannot be written to a TOPAS "
                f"`.inp`: it carries a line break, and an `.inp` is read line "
                f"by line — the name comes back cut at the break, a silent "
                f"rename rather than a failure, and the remainder is read as "
                f"a keyword line of its own.  The same accident the `.EXP` "
                f"writer's `write_record` refuses one format over")
        refuse_operation_list(phase, "a TOPAS `.inp`")
        refuse_distortion_modes(phase, "a TOPAS `.inp`")
        refuse_parent_cell(phase, "a TOPAS `.inp`")
        magnetic_number = _magnetic_group_line(phase)
        lines.append("str")
        lines.append(f'  phase_name "{phase.name}"')
        if magnetic_number is None:
            lines.append(f'  space_group "{_topas_space_group(phase.space_group)}"')
        else:
            # No `space_group` beside it: TOPAS generates a magnetic `str`'s
            # atoms with the magnetic operators, and the reader derives the
            # nuclear group from the number (`_magnetic_group_line` checked
            # that it is this phase's own). The symbol is metadata the number
            # does not carry, so it rides as a comment, the way ISODISTORT's
            # TOPAS export writes `'BNS:1.1 P1`, and is not read back.
            lines.append(f"  mag_space_group {magnetic_number}")
            symbol = phase.magnetic_symmetry.symbol
            if symbol and "\n" not in symbol and "\r" not in symbol:
                lines.append(f"  ' magnetic group symbol (not read): {symbol}")
        lines.append(f"  scale {_tail(phase.scale)}")
        cell = phase.cell
        nuclear = get_spacegroup(phase.space_group)
        for key, param in (("a", cell.a), ("b", cell.b), ("c", cell.c),
                           ("al", cell.alpha), ("be", cell.beta),
                           ("ga", cell.gamma)):
            lines.append(f"  {key} {_tail(param)}")
        lines.extend(_width_lines(phase))
        lines.extend(march_lines(ip, phase))
        for atom in phase.atoms:
            if any(ch.isspace() for ch in atom.label) or any(
                    ch.isspace() for ch in atom.species):
                raise ValueError(
                    f"phase {phase.name!r}: atom label {atom.label!r} / "
                    f"species {atom.species!r} contains whitespace, which a "
                    f"`site` line cannot carry — the line is space-separated "
                    f"and a space inside either field is read as an extra, "
                    f"silently dropped token rather than part of the name")
            if "'" in atom.label or "'" in atom.species:
                raise ValueError(
                    f"phase {phase.name!r}: atom label {atom.label!r} / "
                    f"species {atom.species!r} contains a single quote — "
                    f"unlike `phase_name`, a `site` line's label and species "
                    f"are not quoted, so `strip_comments` reads an unquoted "
                    f"``'`` as opening a line comment and drops everything "
                    f"after it on that line, including x/y/z/occ/beq")
            # A magnetic site keeps its ion. TOPAS takes the magnetic form
            # factor from the `occ` species, and rietx computes the moment's
            # from that ion (moment.ion == species, checked above), so the
            # X-ray table's fallback (Fe4+ → Fe) is not what rietx computed.
            species = (topas_species(atom.species) if atom.moment is None
                       else _sign_first(atom.species))
            x, y, z = _snapped_xyz(nuclear, atom)
            site = (f"  site {atom.label} x {_tail(atom.x, x)} "
                    f"y {_tail(atom.y, y)} z {_tail(atom.z, z)} "
                    f"occ {species} {_tail(atom.occ)}")
            if atom.aniso is not None:
                # `to_structure` always builds an aniso site's `biso` held
                # (`vary=False`) — it is the schema's inert record, not a
                # refinable column — so the write-back forces `!` rather than
                # trusting `atom.biso.vary`, which keeps a malformed input
                # Structure from round-tripping into a file that lies about
                # which number the fit actually moved.
                tensor = " ".join(f"{u} {_tail(getattr(atom.aniso, u))}"
                                  for u in _ADP_KEYS)
                site = f"{site} beq ! {_number(atom.biso.value)} {tensor}"
            else:
                site = f"{site} beq {_tail(atom.biso)}"
            if atom.moment is not None:
                tail = _moment_tail(atom.moment, cell,
                                    _allowed_components(phase, atom))
                site = f"{site} {tail}"
            lines.append(site)
    if diagnostics is not None:
        from ...crystallography.scattering import written_neutral_diagnostics
        diagnostics.extend(written_neutral_diagnostics(
            structure, level="info", code="TOPAS_SPECIES_WRITTEN_NEUTRAL",
            program="TOPAS"))
        diagnostics.extend(_not_written_diagnostics(stated))
        if stated is not structure:
            # the restated copies are written held (WP-1911)
            from .export_loss import flags_left_out
            from .topas_refined import stored_rows

            flags_left_out(diagnostics, stated,
                           [r.path for r in stored_rows(stated) if r.vary],
                           {w for d in diagnostics[start:] if d.level == "warning"
                            for w in d.where},
                           code="TOPAS_FIELD_NOT_WRITTEN", file=".inp",
                           program="TOPAS")
    return "\n".join(lines) + "\n"


#: The degrees-per-radian × 10⁻⁶ of Stephens' equation (2), spelled once, so
#: the written constant is the double ``stephens.strain_width_deg`` multiplies by.
_STEPHENS_K = 180.0 / math.pi * 1e-6


def _spell_number(value: float, key: str) -> str:
    """The default ``spell`` of :func:`_width_lines`: the number, whatever the term."""
    return _number(value)


def _stephens_lambda_expr(block, spell=_spell_number, keep=None) -> str | None:
    """Λ(hkl), the Stephens block's tanθ coefficient, as a TOPAS expression.

    Stephens (1999), J. Appl. Cryst. 32, 281, equation (2) as
    :mod:`rietx.crystallography.stephens` states it:
    Λ(hkl) = (180/π)·10⁻⁶·d²·√(Σ S_HKL h^H k^K l^L), in deg-2θ FWHM, with
    S_HKL in 10⁻¹² Å⁻⁴ multiplying the literal monomials. TOPAS evaluates it
    per reflection over ``H``, ``K``, ``L`` and ``D_spacing`` (Technical
    Reference Table 2-3 lists ``lor_fwhm`` as a function of those), and
    convolves a ``str``-level ``lor_fwhm`` analytically into FP and PV peak
    types (§ 5.2). ``Max(…, 0)`` is rietx's ``where(sigma2 > 0)`` mask: a
    point outside the physical cone gets zero width, not a complex one.

    Monomials go in :data:`~rietx.crystallography.stephens.S_NAMES` order,
    each coefficient with ``|S| > 1e-6·max(1, max|S|)``: the Laue-forced
    zeros of a block seeded from the isotropic limit carry its roundoff
    (measured −1.2e-12 to −4.6e-12 on a tetragonal case), which is not a
    term, unless ``keep(key)`` says it is free. ``spell(value, key)`` renders
    each coefficient, ``key`` its phase-relative path (``microstrain.s400``):
    the number here, a refinable slot in the refined writer
    (:func:`~.topas_input.width_items`), so the string's *shape* is the
    contract both callers share. ``None`` when no monomial survives.

    Measured against TOPAS-64 v6 at zero cycles on a synthetic tetragonal
    case (``tests/data/topas_export_stephens_str_lor_fwhm_ycalc.txt``):
    2.0e-3 of the strongest peak from rietx's pattern, against 5.8e-4 where
    the same Λ is folded into a TCH profile's widths. Neither form is the
    exact Voigt: TOPAS's analytic convolution onto a PV peak type is its own
    pseudo-Voigt approximation (Technical Reference § 5.6), as rietx's TCH
    blend is, and the two approximations differ at the peak top by that
    2e-3.
    """
    from ...crystallography.stephens import S_EXPONENTS, S_NAMES

    values = block.values()
    floor = 1e-6 * max(1.0, max(abs(v) for v in values))
    terms = []
    for s_name, (h, k, l_), value in zip(S_NAMES, S_EXPONENTS, values):
        key = f"microstrain.{s_name}"
        if abs(value) <= floor and not (keep is not None and keep(key)):
            continue
        factors = [name if power == 1 else f"{name}^{power}"
                   for name, power in (("H", h), ("K", k), ("L", l_)) if power]
        terms.append(f"({spell(value, key)})*" + "*".join(factors))
    if not terms:
        return None
    return (f"{_number(_STEPHENS_K)}*D_spacing^2*Sqrt(Max("
            + " + ".join(terms) + ", 0))")


def _width_lines(phase, spell=_spell_number, keep=None) -> list[str]:
    """The phase's sample widths as ``str``-level ``lor_fwhm``/``gauss_fwhm``.

    The forward model's laws (:mod:`rietx.model.profiles.caglioti`):
    Γ_L = lor_size/cosθ + (lor_strain + Λ(hkl))·tanθ and
    Γ_G² = gauss_strain·tan²θ + gauss_size/cos²θ beside the instrument's
    terms, Λ from :func:`_stephens_lambda_expr`. A Stephens block *replaces*
    ``lor_strain``: it locks the path (``Phase._one_strain_model``) without
    zeroing the stored value, and the forward model reads zero for it
    (``CompiledModel.lor_strain_term``, WP-1467), so only Λ is written. Each zero part is
    dropped, and a line with no part is not written, so a phase at every
    identity writes nothing and its file is byte-identical to one written
    before these lines existed. ``spell``/``keep`` are
    :func:`_stephens_lambda_expr`'s, over every term (``lor_size``…): the
    refined writer keeps a free term at zero, which TOPAS must be able to move.
    """
    def on(key, value):
        return value != 0.0 or (keep is not None and keep(key))

    size, strain = phase.lor_size.value, phase.lor_strain.value
    block = phase.microstrain
    aniso = None if block is None else _stephens_lambda_expr(block, spell, keep)
    lines = []
    lor = []
    if on("lor_size", size):
        lor.append(f"{spell(size, 'lor_size')}/Cos(Th)")
    tan = (([spell(strain, "lor_strain")]
            if block is None and on("lor_strain", strain) else [])
           + ([aniso] if aniso else []))
    if len(tan) == 1:
        lor.append(f"{tan[0]}*Tan(Th)")
    elif tan:
        lor.append(f"({' + '.join(tan)})*Tan(Th)")
    if lor:
        lines.append(f"  lor_fwhm = {' + '.join(lor)};")
    gauss = []
    if on("gauss_strain", phase.gauss_strain.value):
        gauss.append(f"{spell(phase.gauss_strain.value, 'gauss_strain')}*Tan(Th)^2")
    if on("gauss_size", phase.gauss_size.value):
        gauss.append(f"{spell(phase.gauss_size.value, 'gauss_size')}/Cos(Th)^2")
    if gauss:
        lines.append(f"  gauss_fwhm = Sqrt({' + '.join(gauss)});")
    return lines


#: The phase terms a ``str`` written here does not state, each zero at its
#: identity. Away from zero each changes the computed pattern, and
#: :func:`from_structure` writes no statement for any of them; the size and
#: strain widths and the Stephens block are :func:`_width_lines`'.
_PHASE_TERMS_NOT_WRITTEN = (
    ("magnetic_lor_size", "the magnetic Lorentzian size width"),
    ("magnetic_lor_strain", "the magnetic Lorentzian strain width"),
    ("extinction", "the extinction coefficient"),
)


#: A term's words in the export dialog's list (WP-2378).
_TERM_WORDS = {
    "the magnetic Lorentzian size width": "Magnetic size broadening",
    "the magnetic Lorentzian strain width": "Magnetic strain broadening",
    "the extinction coefficient": "Extinction",
    "the spherical-harmonics texture": "Spherical-harmonics texture",
}


def _not_written_diagnostics(structure: Structure, instrument=None
                             ) -> list[Diagnostic]:
    """``TOPAS_FIELD_NOT_WRITTEN``: each phase term away from its identity that
    the written ``str`` does not state, so TOPAS computes the phase without it.

    The magnetic-only widths (they apply to magnetic reflections alone, which
    a structure-only ``str`` cannot single out), extinction and a
    spherical-harmonics texture coefficient away from zero. With ``instrument``
    the file writes the extinction and the texture as ``scale_pks`` and a
    magnetic-only width as a ``mag_only`` magnetic part, so only the texture of
    an instrument with no stated geometry is left to name. One diagnostic
    per file; ``where`` names each term by its parameter-table path
    (``…texture.c4_1``, not the block).
    """
    from .export_loss import (
        PEAK_EQUATION,
        constraints_left_out,
        intensities_not_written,
        peak_equations,
        record,
    )
    from .topas_texture import texture_stated

    whole = instrument is not None
    out: list[Diagnostic] = []
    intensities_not_written(out, structure, code="TOPAS_FIELD_NOT_WRITTEN",
                            file=".inp", program="TOPAS")
    constraints_left_out(out, structure, code="TOPAS_FIELD_NOT_WRITTEN",
                         file=".inp", program="TOPAS")
    where, named = [], []
    for i, phase in enumerate(structure.phases):
        here = []
        for name, what in () if whole else _PHASE_TERMS_NOT_WRITTEN:
            term = getattr(phase, name)  # extinction is opt-in: None
            if term is not None and term.value != 0.0:
                here.append((name, what))
        if phase.texture is not None and not texture_stated(instrument):
            here += [(f"texture.{name}", "the spherical-harmonics texture")
                     for name, c in phase.texture.coefficients.items()
                     if c.value != 0.0]
        if here:
            where += [f"phases.{i}.{name}" for name, _ in here]
            # the export dialog's lines (WP-2378), one per term
            for what in dict.fromkeys(w for _, w in here):
                record([f"phases.{i}.{n}" for n, w in here if w == what],
                       _TERM_WORDS[what])
            # one texture names several paths and one term
            named.append(f"{phase.name!r}: "
                         + ", ".join(dict.fromkeys(w for _, w in here)))
    # with instrument= an equation is refused, or named as left out
    # (topas_input.whole_input)
    for path, words in () if whole else peak_equations(structure):
        record(path, PEAK_EQUATION)
        where.append(path)
        named.append(words)
    if named:
        out.insert(0, Diagnostic(
            level="warning", code="TOPAS_FIELD_NOT_WRITTEN",
            message=("The file states no "
                     + ("texture" if whole else
                        "magnetic-only width, extinction, texture or peak equation")
                     + ", so TOPAS computes each phase without what it "
                     "carries here (" + "; ".join(named) + ")."),
            suggestion="State them in TOPAS before you compare results.",
            where=where))
    return out


def _refined_diagnostics(structure: Structure, instrument,
                         pattern=None) -> list[Diagnostic]:
    """What the refined writer (:mod:`.topas_input`) reports: the neutral
    species, and the terms its file does not state."""
    from ...crystallography.scattering import written_neutral_diagnostics

    out = written_neutral_diagnostics(
        structure, level="info", code="TOPAS_SPECIES_WRITTEN_NEUTRAL",
        program="TOPAS")
    out += _not_written_diagnostics(structure, instrument)
    if instrument is not None and pattern is None:
        out += _no_pattern_diagnostics(instrument)
    return out


def _no_pattern_diagnostics(instrument) -> list[Diagnostic]:
    """One ``TOPAS_FIELD_NOT_WRITTEN`` per instrument term a file written
    without ``pattern=`` leaves out (:func:`~.topas_input.no_pattern_terms`)."""
    from .export_loss import record
    from .topas_input import no_pattern_terms

    out = []
    for path, words, setting, written in no_pattern_terms(instrument):
        record(path, setting)
        out.append(Diagnostic(
            level="warning", code="TOPAS_FIELD_NOT_WRITTEN", where=[path],
            message=(f"{words}. The file states none"
                     + (", because it was written without pattern=." if written
                        else ".")),
            suggestion=("Pass pattern= to write it, or set it in TOPAS before you "
                        "compare results." if written else
                        "Set it in TOPAS before you compare results.")))
    return out


def _allowed_components(phase, atom) -> tuple[bool, bool, bool]:
    """Which crystal-axis components of ``atom``'s moment its site symmetry allows.

    A component outside the span of the magnetic group's allowed moments at the
    site (:meth:`~rietx.crystallography.magnetic.operators.MagneticGroup.
    allowed_moment_basis`) is zero by symmetry.  TOPAS refuses to refine it
    ("Magnetic moment mlx of site Mn cannot be refined as it has no
    derivative") and stops, so it is written held.  A setting whose integer
    action is not the crystal-axis one (``axis_mixing``) cannot be asked, and
    every component is then taken as allowed, which is what was written before.
    """
    try:
        basis = np.asarray(phase.magnetic_symmetry.group().allowed_moment_basis(
            np.array([atom.x.value, atom.y.value, atom.z.value])))
    except ValueError:
        return (True, True, True)
    if basis.size == 0:
        return (False, False, False)
    return tuple(bool(np.any(np.abs(basis[:, i]) > 1e-12)) for i in range(3))


def _moment_tail(moment, cell, allowed=(True, True, True)) -> str:
    """``mlx … mly … mlz … [mg …]`` for one site: :func:`to_structure` inverted.

    The stored components are crystal-axis μ_B and ``mlx mly mlz`` are
    fractional-basis ones (:attr:`TopasSite.moment`, measured against TOPAS),
    so each is divided by its own edge.  ``(m / a) * a`` is not always ``m``
    in floating point, and no neighbouring double does better: over 20 000
    moments on real edges 88 % come back to the bit and every other one
    within one ulp, and trying the quotient's two neighbours hit on none of
    the misses (``test_projects_topas``'s
    ``test_write_topas_inp_moment_round_trips_within_one_ulp``).  The
    components' ``vary`` is the intent that frees the moment's DOFs
    (:class:`~rietx.schemas.structure.Moment`), written ``@`` on each component
    the site's symmetry ``allowed`` and ``!`` on the others, which TOPAS cannot
    refine; the reader gives all three the flag any one of them carries.
    ``mg`` is written only where the model states a Landé g: ``None`` is the
    spin-only default, which TOPAS takes from its own table.
    """
    parts = [f"{key} {'@' if moment.vary and ok else '!'} "
             f"{_number(value / edge)}"
             for key, value, edge, ok in zip(
                 _MOMENT_COMPONENT_KEYS, moment.values(),
                 (cell.a.value, cell.b.value, cell.c.value), allowed)]
    if moment.g is not None:
        parts.append(f"mg ! {_number(moment.g)}")
    return " ".join(parts)


def write_topas_inp(structure: Structure, path: str | Path, *,
                    diagnostics: list[Diagnostic] | None = None,
                    p1_expand: bool | Literal["auto"] = False, free=None, scale=None,
                    instrument=None, pattern=None, verify: bool = True,
                    strict: bool = True) -> None:
    """Write. See
    :func:`from_structure` for exactly what carries and what does not, and
    for ``p1_expand``, ``free``, ``scale``, ``instrument`` and ``pattern``.
    With ``pattern=`` the data are written beside it as ``<stem>.xye`` (2θ,
    intensity and the σ rietx fits with), which the ``xdd`` line names.

    Parameters
    ----------
    structure
        The phases to write. A phase with a cell and no atoms is refused.
    path
        The file to write. An existing one is overwritten.
    diagnostics
        A list that gains a :class:`Diagnostic` naming what the file leaves out or
        states differently. ``None`` collects none.
    p1_expand
        ``True`` writes each phase as the atoms of its whole cell in ``P 1``, and
        ``"auto"`` only a magnetic phase whose group TOPAS cannot state. ``False`` never
        does, and such a phase is refused. The copies of an atom stay tied, except that
        ``True`` with none of ``free``, ``scale``, ``instrument`` and ``pattern`` holds
        every value, unless ``structure`` frees a sample width or a value that symmetry
        ties.
    free
        Which parameters TOPAS refines. A :class:`Refinement` gives those its last fit
        refined, with every tie; a ``RefinementResult`` gives them with the symmetry's
        ties only; a list of dot-paths gives those and no ties. ``None`` takes the flags
        stored on ``structure``, which a fit run by a plan does not set.
    scale
        ``"topas"`` multiplies each phase scale into TOPAS's own convention and needs
        ``instrument``. ``"rietx"`` writes it unchanged. ``None`` is ``"topas"`` when
        ``instrument`` is given.
    instrument
        Adds the peak shape and the extinction to each phase. ``None`` writes the
        structure and the sample broadening alone.
    pattern
        Makes the file a whole input for TOPAS, with the background and corrections of
        ``instrument``, which it needs. The data are written beside it as
        ``<stem>.xye``. ``None`` leaves the file without data.
    verify
        ``True`` checks each phase carrying moments with
        :func:`~rietx.crystallography.magnetic.validate.validate_magnetic_phase` and
        refuses one it finds in error (``MAGNETIC_P1_MISMATCH``) before anything is
        written. ``False`` writes it anyway.
    strict
        ``True`` raises on a setting this writer refuses because the file cannot
        state it. ``False`` writes its closest equivalent, or leaves it out, and
        names it in ``diagnostics=`` (``EXPORT_SETTING_CHANGED``), which it then
        requires. Neither changes what the writer only warns about, such as
        a phase's extinction in a structure-only file, or always refuses, such
        as a time-of-flight bank.

    Notes
    -----
    The refusal policy is in :mod:`.export_loss`.

    The name ``EXPORT_SETTING_CHANGED`` is provisional (WP-2378).
    """
    from ...crystallography.magnetic.validate import check_verify, refuse_if_invalid
    from .export_loss import policy

    check_verify(verify)
    if verify:
        for phase in structure.phases:
            refuse_if_invalid(phase, "write_topas_inp",
                              "Pass verify=False to write it anyway.")
    with policy(strict, diagnostics):
        _write_topas_inp(structure, path, diagnostics=diagnostics,
                         p1_expand=p1_expand, free=free, scale=scale,
                         instrument=instrument, pattern=pattern)


def _write_topas_inp(structure, path, *, diagnostics, p1_expand, free, scale,
                     instrument, pattern) -> None:
    from ...schemas.pattern import require_two_theta

    if instrument is not None or pattern is not None:
        require_two_theta(pattern, "write_topas_inp()", instrument=instrument)
    path = Path(path)
    if pattern is None:
        path.write_text(
            from_structure(structure, diagnostics=diagnostics,
                           p1_expand=p1_expand, free=free, scale=scale,
                           instrument=instrument), encoding="utf-8")
        return
    from .topas_input import from_structure_refined, write_data_file

    data_name = f"{path.stem}.xye"
    text, columns = from_structure_refined(
        structure, free=free, scale=scale, instrument=instrument, pattern=pattern,
        data_name=data_name, p1_expand=p1_expand, diagnostics=diagnostics)
    write_data_file(path.with_name(data_name), columns)
    path.write_text(text, encoding="utf-8")
