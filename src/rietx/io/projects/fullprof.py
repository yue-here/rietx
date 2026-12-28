"""Read a FullProf ``.pcr`` refinement control file into a rietx model.

Format: FullProf Suite (Rodríguez-Carvajal) ``.pcr`` control files. FullProf is
closed source; **this reader is written from the file layout alone plus the
published format description**, as ``ATTRIBUTION.md``'s fence requires — no
FullProf code was read, no source file was consulted, and every layout fact
below is quoted in a comment from a real file at a real line so that the
evidence for it is checkable. The corpus is the maintainer's own unpublished
research data, so the files are cited as **corpus file 1** to **6** and the map
from number to file is not public; the maintainer holds it in the private
repository ``yue-here/rietx-corpus-map``. ``hobk.pcr`` and ``lab.pcr`` are
files of FullProf's own example set, which the ILL distributes publicly, so
they keep their names. Where a real file is the *only*
evidence for a block's position, that is said, and where there is no evidence at all the construct is **refused
by name** rather than parsed on a guess.

Why the format is worth reading: a ``.pcr`` carries the whole solved model — the
phases, the sites, the cell, the instrument resolution function and, in the
header comments FullProf rewrites on every cycle, the converged χ² and per-phase
R_Bragg. That makes it the cheapest possible source of a *validated* refinement
to test against, exactly as a TOPAS ``.inp`` is (the sibling ``projects/topas.py``
reader, where it has landed — PR #98).

Scope — what this reader claims
-------------------------------

**Handled completely: the single-pattern, constant-wavelength, nuclear case**
(``Job`` 0 or 1, one diffraction pattern, ``Jbt = 0`` phases). For those, every
value and every refinement codeword is read, the counts the file declares are
asserted against the lines actually parsed, and :func:`to_structure` builds a
:class:`~rietx.schemas.Structure`.

**Magnetic phases** (``Jbt = ±1``, both ``Isy = -1`` and ``Isy = -2``
sub-grammars) are read in full onto :attr:`FullProfModel.phases`, and **built**
only in the one shape that maps onto rietx's model (WP-1328): a pure magnetic
phase restating a nuclear phase of the same file in the same cell with k = 0,
its SYMM/MSYM pairs a magnetic space group. :func:`to_structure` then puts the
moments and the group on that nuclear phase (:func:`magnetic_reading`,
``FULLPROF_MAGNETIC_PHASE_READ``). A ``Jbt = ±10`` phase — nuclear and magnetic
in one block, LINE 25b — is that same pair written once, and is read by
splitting it into the two (:func:`combined_reading`), so the two spellings of
one structure cannot read differently. Every other magnetic phase — the
Fourier-component forms, basis functions, a non-axial moment matrix, a phase
with no nuclear counterpart in its cell — is **refused** by
:func:`to_structure`, naming the phase and its reason
(:data:`MAGNETIC_PHASE_REFUSAL`); nothing is dropped. See the design note below — four of the six real files this
reader was written against have a magnetic phase, so silently returning their
nuclear half is the single most damaging thing it could do.

**Read at every value the manual defines:** ``Nor`` (the preferred-orientation
function, built as March-Dollase where it is one, :func:`_preferred_orientation`),
``Dum`` and ``Opt`` (recorded; no line, no model effect), ``Nre`` (its LINE-47
limits read onto :attr:`FullProfModel.parameter_limits`, applied as the built
entry's ``min``/``max`` where the manual's mapping holds and reported where it
does not, :func:`limit_readings`), and the analytic backgrounds ``Nba = 0, -1, -3, -4, -5`` (their
coefficients read onto :attr:`FullProfModel.background_coefficients`, and
reported by :func:`to_instrument`, which builds only a list of points).

**A nuclear phase's options and anisotropic strain**, in both layouts
(WP-2058). ``More`` other than 0 adds LINE 19-1, whose ``Jvi`` and ``Jdi``
choose printed output (``Jdi`` 3 or 4 adding LINES 20 to 21-2) and whose other
fields read at 0. ``Str = 1`` adds the strain coefficients of the phase's Laue
class and their Lorentzian share. They stay on :attr:`FullProfPhase.profile`,
as every width of a ``.pcr`` does. Positions are the July 2001 manual's
(pp. 88-94 and 117-121), checked against public files FullProf rewrote.

**The multi-pattern ``NPATT`` layout, constant wavelength** (WP-2058): each
pattern is read as the single-pattern file it would be, onto
:attr:`FullProfModel.patterns`, and ``to_structure(model, dataset=N)`` builds
one of them (design decision 2 below). Its phases are nuclear (``Jbt = 0``).

**Refused by name, at read:** neutron time-of-flight (``Job = -1``, in a
multi-pattern file too), a background held in a companion ``.bac``
file (``Nba = 1, -2``), single-crystal/integrated-intensity jobs (``Cry``), a
second wavelength's own widths (``Ratio < 0``), a profile with a shape-parameter
line (``Npr = 4`` or above 7), and every control-line flag whose non-zero
meaning would add lines this reader has no file to establish the position of.
The one such flag read is ``Nsc``. On a
neutron file its LINE-12 user scattering lengths are FullProf's only way to
state an isotope (issue #558), so each is read as the isotope whose Sears b it
states. On an X-ray file each line must be ``ITY = 2`` anomalous dispersion
(f′, f″ on FullProf's own f₀), which is read into
:attr:`FullProfModel.dispersion` and refused where it differs from rietx's
Cromer-Liberman value at the file's wavelength; anything else LINE 12 can
carry is refused. Each refusal names the file, the field and the value.

The three design decisions, and why
-----------------------------------

1. **A magnetic phase is carried, and the refusal is at build time.** Root
   CLAUDE.md's rule is *report or refuse, never drop*, and the choice here is
   between refusing the whole file at read and refusing only the build. Refusing
   at read throws away facts the reader read correctly — the nuclear phases, the
   wavelength, the agreement factors — because of a phase nobody asked it to
   build; and it would make 4 of the 6 real files simply unreadable, which is a
   reader nobody can use on the archive it was written for. Refusing at
   :func:`to_structure` puts the refusal exactly where the impossible thing is
   asked for, and :attr:`FullProfModel.magnetic_phases` is how the model
   *says* what it read. A caller who genuinely wants the nuclear subset passes
   ``nuclear_only=True``: the omission is then a caller's declared choice, named
   in the refusal message it replaces, rather than a reader's silence.

2. **TOF is refused at read; a multi-pattern file is read pattern by
   pattern, and building one is the caller's selection.** ``Job = -1``
   changes the meaning of the abscissa (TOF in µs, not degrees 2θ) and of the
   whole profile block (Sig-2/Sig-1/Sig-0, Gam-2/Gam-1/Gam-0, α₀/β₀/α₁ in place
   of Caglioti U/V/W and the asymmetry terms), and this reader has neither, so
   a pattern stating it is refused, naming the pattern. A constant-wavelength
   ``NPATT`` file (the manual's multi-pattern format, pp. 65-110) is one set of
   atoms with, per pattern, a control line, a wavelength, a background, a zero
   line and a copy of each contributing phase's profile block: a joint
   refinement, ``rietx.refine_joint``'s shape. It is read as one single-pattern
   model per pattern, every split line merged back into the single-pattern
   table so that each pattern meets every check a single-pattern file does.
   Which pattern to build is a question the file does not answer, so
   :func:`to_structure` asks for ``dataset=N`` and refuses without it, as the
   TOPAS reader does for a file stating several datasets. The layout was
   checked line by line against a public joint neutron and X-ray file (named at
   :data:`_COMMON_CONTROL_FIELDS`), whose later FullProf writes a few fields
   the July 2001 manual lacks and the program's release notes define
   (:data:`_LATER_FIELDS`); each is read at its off value, and refused by
   name with the fix otherwise.

3. **FullProf's ``Occ`` column is not rietx's ``occ``, and the difference is
   verified rather than assumed.** FullProf writes an occupancy already scaled
   by the site multiplicity over the general multiplicity, and the *absolute*
   normalisation of that column is degenerate with the phase scale factor —
   doubling every ``Occ`` and halving ``Scale`` is the same pattern. So the
   quantity a file states is a set of site occupancies *up to one arbitrary
   common factor*, and the corpus proves the factor is not conventional: two
   corpus files carry a factor of 2 where two others carry 1. What is recoverable is the *ratio* between sites, so
   :func:`to_structure` divides each ``Occ`` by its site multiplicity, adds the
   atoms at one position, and
   **requires the result to be the same for every site in the phase** — which
   is the statement "this phase is fully occupied", the only case where the
   arbitrary factor cancels. A phase where it is not constant is **refused**,
   naming the ratios, because a partially occupied site's chemical occupancy is
   not in the file. Handing the column straight through would be a silently
   wrong structure factor, which is the failure class this whole module exists
   to avoid.

Four traps, all verified against the real files
-----------------------------------------------

1. **The ``!  Data for PHASE number: N`` comments lie.** In
   ``corpus file 1`` the *third* phase block is labelled ``PHASE number:
   1``. Phases are therefore parsed **positionally against ``Nph``** and the
   comment's index is recorded as :attr:`FullProfPhase.labelled_index` for
   provenance only. The parsed count is asserted against ``Nph``.

2. **Field names change with ``Jbt``.** The third column of a phase's control
   line is headed ``Ang`` when ``Jbt = 0`` and ``Mom`` when ``Jbt = 1``, in the
   same position — so a parser keyed on the header comment breaks on exactly
   the phase that matters. Nothing here reads a header comment: every block is
   located by walking the *data* lines in order, comments are dropped before the
   walk begins, and the column names are this module's own tables
   (:data:`_CELL_COLUMNS` and friends) zipped positionally.

3. **A stale λ sits in the refinable-λ slot.** ``corpus file 2`` has
   ``2.370100`` in the ``Zero Code SyCos Code SySin Code Lambda Code`` line
   while the refinement's real wavelength is the ``2.077100`` of the
   ``Lambda1 Lambda2`` line. Its codeword is ``0.00``, so it is inert and
   FullProf never used it. It is read into :attr:`FullProfModel.lambda_slot`,
   which is documented as *not* the wavelength; :attr:`FullProfModel.lambda1`
   is.

4. **The file's own refined-parameter count can be stale.**
   ``corpus file 3`` declares 64 refined parameters and carries a
   codeword for parameter 65. Both numbers are reported —
   :attr:`FullProfModel.refined_parameter_count` is the declaration and
   :attr:`FullProfModel.parameter_numbers` the set actually referenced — and
   neither is silently corrected into the other, because which of the two is
   wrong is not something the file says.

One grammar for a refined value
-------------------------------

Every refinable scalar in a ``.pcr`` is a number paired with a **codeword**,
and the codeword carries two facts at once: ``10 × parameter_number +
multiplier``, signed. So it says *which* free parameter drives the value and
with what sign — which is how a ``.pcr`` writes a tie. ``corpus file 1``'s
two Cr sublattices carry ``11.00`` and ``-11.00`` on the same basis-vector
coefficient: one parameter, opposite signs, i.e. the antiferromagnetic
constraint, and a reader that recorded only "refined" would lose the physics.
:class:`Code` is that decoding and :class:`Value` is the pair.

``0.00`` means fixed, and unlike a TOPAS ``.inp`` the slot is *always written* —
so the tri-state's third state is not "the file said nothing about this
parameter" but "the codeword column is not there at all", which happens only on
a ragged or truncated line. :attr:`Value.vary` is ``None`` exactly then, and
never collapses an absent column into ``False``.

Where the codeword sits is **not** uniform, and both spellings are real: the
atom, profile, cell and asymmetry blocks put it on the *following* line, while
the background points, the zero-shift line and the absorption line carry it
**inline** as the next column. Nothing here assumes one.
"""

from __future__ import annotations

import copy
import dataclasses
import itertools
import math
import re
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

from ... import _atom_paths
from ..._about import DIST_NAME
from ..._atom_paths import SEGMENT
from ...crystallography.symmetry import resolve_group, site_twin_merge
from ...crystallography.twins import (
    labels_renamed,
    merge_site_twins,
    message_notes,
    renamed_labels,
)
from ...schemas.common import Diagnostic, Parameter
from ..formats.base import decode
from ._held_widths import (
    dip_outside,
    hold_at,
    judge_spans,
    negative_spans,
    one_width_for_every_phase,
)
from .coverage import Stance
from .import_loss import (
    Item,
    corrections_left_out,
    listed,
    polarization_left_out,
    settings_left_out,
)

if TYPE_CHECKING:  # pragma: no cover - typing only
    from ...schemas import Structure
    from ...schemas.instrument import Instrument

# --------------------------------------------------------------------- errors


#: When a ``Jbt = ±1`` phase is refused, once, so the read-time report and the
#: build-time refusal cannot drift apart (WP-1328). The history below is why
#: the rule is narrow; :func:`magnetic_reading` is the rule, and settled the
#: MSYM question from the FullProf manual's own formula (eq. 3.52: the matrix
#: M_js carries the moment of the first atom to the s-th, so a pair is a
#: Shubnikov operation exactly when M is ±det(R)·R).
#:
#: **The reason changed and the old one had gone stale**, which is the failure
#: worth naming here: until WP-1327 the sentence was "rietx has no magnetic
#: scattering model", and that is now false — rietx has one. What it does not
#: have is a shape for *this* construct, and the two are different refusals with
#: different remedies. A ``Jbt = 1`` phase is a **pure magnetic** phase, which
#: is FullProf's spelling of what a TOPAS ``.inp`` writes as ``mag_only``
#: (:mod:`.coverage` refuses that keyword for the same argument): only the
#: magnetic atoms are listed (``Nat 1`` in the corpus's ``Isy = -1`` file), the
#: species is a magnetic form-factor table name rather than an element
#: (``MCR3``), the symbol line is the placeholder ``P -1`` rather than a space
#: group, and the phase carries its **own** ``Scale``. WP-1327's model is a
#: moment on a site of a *nuclear* phase sharing one scale, so there is nothing
#: here for the file's own decomposition to land in.
#:
#: The symmetry is the second half, and it is the harder one. FullProf states a
#: magnetic phase's symmetry as a **magnetic representation** — ``SYMM`` with
#: one or more magnetic matrices ``MSYM`` *and a phase*, or basis vectors of an
#: irrep (``BASR``/``BASI``) — and those matrices are not required to be the
#: Shubnikov axial action ε·det(R)·R that WP-1327's operator list stores. The
#: corpus's own ``Isy = -1`` pair is the evidence for the caution rather than
#: against it: ``SYMM Y, X, -Z+1`` with ``MSYM -u,-v,w`` gives a moment matrix
#: of diag(−1,−1,1) where ε·det(R)·R for that rotation is the off-diagonal
#: (v, u, −w), so the two cannot both be read as a Shubnikov operator, and
#: **which reading is right is not something any file on this tree settles**.
#: So the conversion is refused rather than guessed, per ``io/CLAUDE.md``'s rule
#: for a construct with no evidence: a wrong ε is a fit under the wrong magnetic
#: group, reported with a confident esd.
MAGNETIC_PHASE_REFUSAL = (
    "A Jbt = ±1 phase is a *pure magnetic* phase — no nuclear structure "
    "factor, its own Scale, only the magnetic atoms listed, and a magnetic "
    "form-factor label in the species column — and rietx's magnetic model is a "
    "moment on a site of a nuclear phase sharing one scale (WP-1327). So it is "
    "read only as the moments of the nuclear phase it restates: stated in that "
    "phase's own cell with k = 0 (the magnetic cell), its symmetry as "
    "SYMM/MSYM pairs (Isy = -1) whose moment matrices are the Shubnikov axial "
    "action eps*det(R)*R, each atom on a site of that phase with its Biso, and "
    "Scale x f^2 equal to that phase's. A magnetic *representation* whose "
    "matrices are not that action, basis vectors of an irrep (Isy = -2) and "
    "the Fourier-component form (a k other than 0, an imaginary part, a "
    "magnetic phase) are outside it. What reads in every case: the structure "
    "restated as a nuclear phase carrying moments, which is what a magCIF "
    "states, and `rietx.Structure.from_cif` reads one (WP-1328).")


#: When a ``Jbt = ±10`` phase's moments are refused, the rule they were held
#: to, once: :func:`combined_reading` splits the phase into the nuclear phase
#: and the ``Jbt = ±1`` phase it is the union of, so every condition
#: :data:`MAGNETIC_PHASE_REFUSAL` states applies to its magnetic half.
COMBINED_PHASE_REFUSAL = (
    "A Jbt = ±10 phase is a nuclear phase and the Jbt = ±1 phase restating it, "
    "written as one block, and it is read as that pair: its symmetry as "
    "SYMM/MSYM pairs (Isy = -1) that are the space group's own operators, each "
    "moment matrix the Shubnikov axial action eps*det(R)*R, k = 0, a real "
    "moment per site (no imaginary part or magnetic phase) and an M + element "
    "+ charge form-factor label. What reads in every case: the structure "
    "restated as a magCIF, which `rietx.Structure.from_cif` reads (WP-1328).")


class FullProfPcrError(ValueError):
    """Raised naming the file and the offending line, never a bare parse miss.

    `io/CLAUDE.md`'s refusal rule: a reader raises naming the file, never its
    parser's exception. A ``.pcr`` is a positional format, so an unexpected
    field count desynchronises everything after it — which is why this is
    raised on the *first* line that does not fit rather than carried forward.
    """


# ------------------------------------------------------- the column-name tables
#
# These names are **this module's**, not the file's. A `.pcr` states its columns
# in a `!` comment line whose text changes with `Jbt` (trap 2), so reading them
# is how a parser comes to mis-key exactly the magnetic phase. Every block below
# is therefore a fixed tuple zipped positionally onto the numbers of one line,
# and the header comment is dropped before the walk starts.
#
# Each tuple was read off a real file, named in the comment above it.

#: ``!Job Npr Nph Nba Nex Nsc Nor Dum Iwg Ilo Ias Res Ste Nre Cry Uni Cor Opt Aut``
#: — corpus file 2:4, values on :5. Nineteen fields; the count is
#: asserted, because an eighteen-field (pre-``Aut``) form would shift every
#: field after it and nothing in the corpus establishes which one is missing.
_CONTROL_FIELDS = (
    "job", "npr", "nph", "nba", "nex", "nsc", "nor", "dum", "iwg", "ilo",
    "ias", "res", "ste", "nre", "cry", "uni", "cor", "opt", "aut")

#: The control-line flags whose only observed value is 0 and whose non-zero
#: meaning either adds lines this reader has no file to place, or changes what
#: the abscissa *is*. Refused by name rather than ignored: ignoring a flag that
#: adds a line desynchronises the whole positional walk, and ignoring ``Uni``
#: would read a non-2θ abscissa as 2θ, which `io/CLAUDE.md`'s "the axis is never
#: trusted" forbids outright.
#:
#: ``Iwg``, ``Ilo``, ``Ias``, ``Npr`` and ``Aut`` are deliberately *not* here:
#: they change weighting, the profile function or FullProf's own parameter
#: numbering, none of which moves a line. ``corpus file 4`` has ``Aut 1``.
_MUST_BE_ZERO = {
    "res": "a resolution-function filename line follows it",
    "ste": "its meaning is not established by any file here",
    "cry": "it selects a single-crystal or integrated-intensity job, which is "
           "not a powder profile refinement",
    "uni": "it changes what the abscissa is, and reading a non-2θ axis as 2θ "
           "is the one repair a reader may never make",
    "cor": "its meaning is not established by any file here",
}

#: The control-line flags read at every value the FullProf manual defines
#: (*An Introduction to the Program FullProf 2000*, July 2001; PDF pages), and
#: refused by name at any other. None of them adds a line before the phases.
#:
#: * ``Nor`` (p. 70) selects the preferred-orientation function: 0 the
#:   exponential one (eq. 3.31, p. 54), 1 the modified March function (eq. 3.32,
#:   p. 55). Which one decides how :func:`to_structure` reads ``Pref1``/``Pref2``.
#: * ``Dum`` (p. 68) controls convergence and R_Bragg bookkeeping inside
#:   FullProf (1 drops the shift criterion, 2 stops on local divergence, 3 leaves
#:   reflections near excluded regions out of R_Bragg). Recorded, no model effect.
#: * ``Opt`` (p. 68) lets FullProf choose faster code paths. Recorded, no model
#:   effect.
#:
#: ``Nre`` (p. 68) is a count, read separately: it adds that many LINE-47
#: parameter-limit lines after the last phase (p. 126), read by
#: :func:`_read_trailing` onto :attr:`FullProfModel.parameter_limits`.
_DEFINED_VALUES = {
    "nor": (0, 1),
    "dum": (0, 1, 2, 3),
    "opt": (0, 1),
}

#: ``!Ipr Ppl Ioc Mat Pcr Ls1 Ls2 Ls3 NLI Prf Ins Rpa Sym Hkl Fou Sho Ana`` —
#: corpus file 2:7, values on :8. Output-control switches only; recorded
#: for provenance and never acted on, because none of them moves a line.
_OUTPUT_FIELDS = (
    "ipr", "ppl", "ioc", "mat", "pcr", "ls1", "ls2", "ls3", "nli", "prf",
    "ins", "rpa", "sym", "hkl", "fou", "sho", "ana")

#: ``! Lambda1  Lambda2    Ratio    Bkpos    Wdt    Cthm     muR   AsyLim
#: Rpolarz  2nd-muR -> Patt# 1`` — corpus file 2:10, values on :11. The
#: manual's LINE 8 is the first nine ("9 reals", p. 75) and 15 of FullProf's
#: own example files write only those, so ``mur2`` is read where present.
_PATTERN_FIELDS = (
    "lambda1", "lambda2", "ratio", "bkpos", "wdt", "cthm", "mur", "asylim",
    "rpolarz", "mur2")

#: ``!NCY  Eps  R_at  R_an  R_pr  R_gl     Thmin       Step       Thmax    PSD
#: Sent0`` — corpus file 2:13, values on :14.
_CYCLE_FIELDS = (
    "ncy", "eps", "r_at", "r_an", "r_pr", "r_gl", "thmin", "step", "thmax",
    "psd", "sent0")

#: ``!Nat Dis Ang Pr1 Pr2 Pr3 Jbt Irf Isy Str Furth       ATZ    Nvk Npr More``
#: — corpus file 2:83, values on :84; and the *same* fifteen positions
#: under the ``Mom`` spelling on :141/:142, which is trap 2. ``ang_or_mom`` is
#: deliberately one field: it is one column, and which of the two names it
#: carries is a function of ``Jbt``, not of the file's prose.
_PHASE_FIELDS = (
    "nat", "dis", "ang_or_mom", "pr1", "pr2", "pr3", "jbt", "irf", "isy",
    "str", "furth", "atz", "nvk", "npr", "more")

#: Which of :data:`_PHASE_FIELDS` are counts and selectors rather than
#: quantities. The line as a whole **cannot** go through :meth:`_Cursor.ints`
#: the way the top-level control lines do, and that is a fact about the format
#: rather than an oversight: ``Pr1 Pr2 Pr3`` are ``0.0 0.0 1.0`` and ``ATZ`` is
#: ``963.500`` in corpus file 2:84 and ``154213.406`` in
#: corpus file 4:66, so requiring the whole line to be integral would refuse
#: every real file. The eleven fields below are the ones whose value is a count
#: (``Nat``, ``Nvk``), a flag (``Dis``, ``Str``, ``Furth``, ``More``) or a
#: grammar selector (``Jbt``, ``Irf``, ``Isy``, ``Npr``, and ``Ang``/``Mom``),
#: and each is read through ``int()`` somewhere below. They get
#: :meth:`_Cursor.ints`'s ``.is_integer()`` guard field by field, because
#: truncating ``Jbt 1.5`` to nuclear — or ``Nat 3.5`` to three atoms — reads a
#: different file from the one on disk and desynchronises the positional walk.
_PHASE_INTEGER_FIELDS = (
    "nat", "dis", "ang_or_mom", "jbt", "irf", "isy", "str", "furth", "nvk",
    "npr", "more")

#: ``!  Zero    Code    SyCos    Code   SySin    Code  Lambda     Code MORE``
#: — corpus file 2:76, values on :77. The value/codeword pairs are
#: **inline** here, not on a following line. ``lambda_slot`` is trap 3: a stale
#: number with an inert codeword, and never the wavelength.
_ZERO_FIELDS = ("zero", "sycos", "sysin", "lambda_slot")

# The multi-pattern (``NPATT``) layout splits some single-pattern lines into a
# common line and one line per pattern (manual pp. 65-67: "LINES 2, 3, 4, 5, 7,
# 9, 19, 19-1, 19-3, and 19-4"). Each tuple below is one such half, and the
# reader merges the halves back into the single-pattern tables above, so every
# check a single-pattern file meets applies to each pattern unchanged. The
# manual is the July 2001 one; where a later FullProf writes more fields, the
# public file named is the evidence: ``enhantica/edi``'s
# ``knowledge/fitting/fullprof/pd-neut-xray-cwl_pbso4-d1a-lab/fit.pcr``
# (BSD-3), a joint D1A neutron and laboratory X-ray refinement of PbSO4.

#: LINE 4, common: ``!Nph Dum Ias Nre Cry Opt Aut`` (p. 67, and the PbSO4 file's
#: line 5). The manual's caption says six integers and names seven; the file
#: writes seven.
_COMMON_CONTROL_FIELDS = ("nph", "dum", "ias", "nre", "cry", "opt", "aut")

#: LINE 4n, one per pattern: ``!Job Npr Nba Nex Nsc Nor Iwg Ilo Res Ste Uni
#: Cor`` (p. 67, twelve integers). Later FullProfs write more
#: (:data:`_PATTERN_CONTROL_EXTRA`, defined at :data:`_LATER_FIELDS`):
#: ``corpus file 5`` writes ``Anm`` (thirteen fields) and the PbSO4 file
#: ``Anm Int`` (fourteen).
_PATTERN_CONTROL_FIELDS = ("job", "npr", "nba", "nex", "nsc", "nor", "iwg",
                           "ilo", "res", "ste", "uni", "cor")
_PATTERN_CONTROL_EXTRA = ("anm", "int")

#: LINE 7, common, ``!Mat Pcr Syo Rpa Sym Sho`` (p. 72; the PbSO4 file heads the
#: third column ``NLI``, as single-pattern files do), and LINE 7n, one per
#: pattern, ``!Ipr Ppl Ioc Ls1 Ls2 Ls3 Prf Ins Hkl Fou Ana``.
_COMMON_OUTPUT_FIELDS = ("mat", "pcr", "nli", "rpa", "sym", "sho")
_PATTERN_OUTPUT_FIELDS = ("ipr", "ppl", "ioc", "ls1", "ls2", "ls3", "prf",
                          "ins", "hkl", "fou", "ana")

#: LINE 9, common, ``!NCY Eps R_at R_an R_pr R_gl``, and LINE 9n, one per
#: pattern, ``!Thmin Step Thmax PSD Sent0`` for a 2θ pattern (p. 76).
_COMMON_CYCLE_FIELDS = ("ncy", "eps", "r_at", "r_an", "r_pr", "r_gl")
_PATTERN_CYCLE_FIELDS = ("thmin", "step", "thmax", "psd", "sent0")

#: LINE 19 of a multi-pattern file: ``Nat Dis Ang Jbt Isy Str Furth ATZ Nvk
#: More`` (p. 88). ``Pr1 Pr2 Pr3``, ``Irf`` and ``Npr`` move to the per-pattern
#: lines below.
_MULTI_PHASE_FIELDS = ("nat", "dis", "ang_or_mom", "jbt", "isy", "str",
                       "furth", "atz", "nvk", "more")

#: LINE 19-1, read where ``More`` is not 0 (pp. 88-92). A multi-pattern file
#: writes six integers, between LINE 19 and ``JCONTR``. A single-pattern file
#: writes the per-pattern ``Brind``, ``Rmua``-``Rmuc`` and ``Jtyp`` after them.
#: Later FullProfs append the :data:`_LATER_FIELDS` named here, in this order:
#: public files write seven fields in the multi-pattern layout, and twelve to
#: fourteen in the single-pattern one.
_MORE_FIELDS = ("jvi", "jdi", "hel", "sol", "mom", "ter")
_MORE_EXTRA = ("n_domains",)
_SINGLE_MORE_FIELDS = _MORE_FIELDS + ("brind", "rmua", "rmub", "rmuc", "jtyp")
_SINGLE_MORE_EXTRA = ("nsp_ref", "ph_shift", "n_domains")

#: The LINE 19-1 fields read only at 0: the name as the file spells it, what a
#: value other than 0 does (pp. 91-92), and the edit that lets the file read.
_MORE_OFF = {
    "hel": ("Hel", "constrains the Fourier components of a magnetic moment to "
                   "a helix, a constraint rietx does not have",
            "Set it to 0 to read the phase without that constraint"),
    "sol": ("Sol", "adds a block of hkl-dependent peak shifts (LINES 34-35) "
                   "after the Pref/Asy line, a shift rietx does not have",
            "Remove those lines and set it to 0 to read the phase without "
            "those shifts"),
    "mom": ("Mom", "the FullProf manual calls unused (p. 92)", "Set it to 0"),
    "ter": ("Ter", "the FullProf manual calls unused (p. 92)", "Set it to 0"),
}

#: ``Jvi`` and ``Jdi`` choose files FullProf writes beside the refinement and
#: change nothing it computes, so every value here is recorded and has no other
#: effect. The manual defines Jvi 1, 2 and 11 (p. 91). It does not define 3, 5
#: and -5, and no public file that states one has a line added for it. Jdi = 3
#: or 4 adds LINE 20, and LINES 21 to 21-2 after it for a bond-valence sum.
_JVI_VALUES = (0, 1, 2, 3, 5, -5, 11)
_JDI_VALUES = (0, 1, -1, 2, 3, 4)

#: LINE 19-3n, one per pattern the phase contributes to: ``Irf Npr Jtyp``
#: (p. 88, three numbers). The PbSO4 file writes two more, ``Nsp_Ref
#: Ph_Shift`` (:data:`_LATER_FIELDS`).
_PHASE_PATTERN_FIELDS = ("irf", "npr", "jtyp")
_PHASE_PATTERN_EXTRA = ("nsp_ref", "ph_shift")

#: The five fields a later FullProf writes that the July 2001 manual lacks:
#: the name as the file spells it, what a value other than 0 does, and the
#: edit that lets the file be read. 0 is each one's off value. The definitions
#: are the program's own release notes, ``fp2k.inf`` (Rodríguez-Carvajal,
#: shipped with FullProf; entries of 5 March 2003, 7 April, 14 April and 3 May
#: 2004, 8 January 2007 and 31 August 2022). All but ``Anm`` change which lines
#: come next, so a value ignored would misread the file. ``N_Domains`` is the
#: exception to the source: no public document read here defines it, and its 0
#: is what the 96 public phase lines that write it state.
_LATER_FIELDS = {
    "anm": ("Anm", "asks FullProf for anomalous-scattering difference plots",
            "Set it to 0: it changes only the plot files FullProf writes"),
    "int": ("Int", "says this pattern is a list of integrated intensities, "
                   "not a powder profile",
            "To read the file's powder patterns, remove this one: its lines, "
            "and its place in the NPATT count and flags, W_PAT and JCONTR"),
    "nsp_ref": ("Nsp_Ref", "counts the special-reflection lines (an extra "
                           "broadening and a shift of their own) that follow the phase's "
                           "profile parameters",
                "Remove those lines and set it to 0; the reflections then "
                "take the phase's own widths and positions"),
    "ph_shift": ("Ph_Shift", "adds this phase's own peak-shift lines "
                             "(Zero_ph, SyCos_ph, SySin_ph)",
                 "Remove those lines and set it to 0; the phase then takes "
                 "only the pattern's zero, displacement and transparency shifts"),
    "n_domains": ("N_Domains", "no FullProf document this reader was written "
                               "against defines, so what it adds to the file "
                               "is not known",
                  "Remove any lines it added and set it to 0"),
}

#: LINE 19-4n: ``Pr1 Pr2 Pr3 Brind Rmua Rmub Rmuc`` (p. 88, seven reals).
_PHASE_ORIENTATION_FIELDS = ("pr1", "pr2", "pr3", "brind", "rmua", "rmub",
                             "rmuc")

#: ``!  Scale        Shape1      Bov      Str1      Str2      Str3
#: Strain-Model`` — corpus file 2:97, values on :98, codewords on :99.
#: Six values plus a trailing integer model selector that has no codeword.
_SCALE_COLUMNS = ("scale", "shape1", "bov", "str1", "str2", "str3")

#: ``!       U         V          W           X          Y        GauSiz
#: LorSiz Size-Model`` — corpus file 2:100/:101/:102. Seven values plus
#: a trailing integer model selector. U/V/W are Caglioti in deg²(2θ); X/Y are
#: the Lorentzian pair, and note the root CLAUDE.md convention warning — GSAS
#: and FullProf swap the X/Y labels, so these are carried under FullProf's own
#: spelling and translated nowhere in this module.
_WIDTH_COLUMNS = ("u", "v", "w", "x", "y", "gausiz", "lorsiz")

#: ``!     a          b         c        alpha      beta       gamma`` —
#: corpus file 2:103/:104/:105. The codeword line is where a `.pcr`
#: writes a symmetry tie: ``51.00000 51.00000 61.00000`` ties a and b to
#: parameter 5 and c to parameter 6, which is the tetragonal constraint.
_CELL_COLUMNS = ("a", "b", "c", "alpha", "beta", "gamma")

#: ``!  Pref1    Pref2      Asy1     Asy2     Asy3     Asy4      S_L      D_L``
#: — corpus file 2:106/:107/:108. Eight values, eight codewords, no
#: trailing model selector.
_ASYM_COLUMNS = ("pref1", "pref2", "asy1", "asy2", "asy3", "asy4", "s_l", "d_l")

#: LINE 36 where ``Size-Model`` is 1 or -1 (manual p. 117), headed ``Platelet-Needle
#: vector (Size)``: the axis of the platelet or needle, three numbers and no
#: codeword line. A FullProf-run public file puts it after the Pref/Asy line.
_SIZE_AXIS_COLUMNS = ("sz1", "sz2", "sz3")

#: LINE 37 where ``Str`` is 0 and ``Strain-Model`` is 7 (manual p. 119), headed
#: ``Axial vector Microstrain``: three numbers and no codeword line.
_STRAIN_AXIS_COLUMNS = ("st1", "st2", "st3")

#: LINE 37 where ``Str`` is 1 and ``Strain-Model`` is not 0 (manual
#: pp. 119-120): the coefficients S_HKL of the quartic strain form that each
#: Laue class leaves free, in Stephens's notation (1999, *J. Appl. Cryst.* 32,
#: 281), by ``Strain-Model``. Each inner tuple is one value line with its
#: codeword line under it. FullProf-run public files show models 2, 3, 4 and 7
#: with these columns, their comment lines naming them. Model 1 is absent: the
#: manual prints S_301 twice among its fifteen names and never S_310.
_STRAIN_QUARTIC_LINES = {
    2: (("s_400", "s_040", "s_004", "s_220", "s_202"),
        ("s_022", "s_121", "s_301", "s_103")),
    -2: (("s_400", "s_040", "s_004", "s_220", "s_202"),
         ("s_022", "s_112", "s_310", "s_130")),
    3: (("s_400", "s_040", "s_004", "s_220", "s_202", "s_022"),),
    **dict.fromkeys((4, 5), (("s_400", "s_004", "s_220", "s_202"),)),
    **dict.fromkeys((6, 7), (("s_400", "s_004", "s_112", "s_211"),)),
    **dict.fromkeys((8, 9, 10, 11, 12), (("s_400", "s_004", "s_112"),)),
    **dict.fromkeys((13, 14), (("s_400", "s_220"),)),
}

#: The other values of ``Str`` the manual defines (p. 91), and what each adds.
_STR_REFUSED = {
    -1: "which adds six generalised size parameters before the strain ones",
    2: "which adds six generalised size parameters",
    3: "which adds six generalised size and twelve generalised strain "
       "parameters",
}

#: The profile columns that follow the Pref/Asy line, in file order: LINE 36's
#: axis, LINE 37's axis or coefficients and LINE 38's ``XI``, the Lorentzian share of
#: the strain broadening.
_AFTER_ASYM_COLUMNS = _SIZE_AXIS_COLUMNS + _STRAIN_AXIS_COLUMNS + tuple(dict.fromkeys(
    name for lines in _STRAIN_QUARTIC_LINES.values() for line in lines
    for name in line)) + ("xi",)

#: ``!Atom   Typ       X        Y        Z     Biso       Occ     In Fin N_t
#: Spc /Codes`` — corpus file 2:87, atom on :88, codewords on :89. The
#: label and the type consume the first two tokens; ``In``/``Fin``/``N_t``/
#: ``Spc`` are trailing integers with no codewords.
_ATOM_COLUMNS = ("x", "y", "z", "biso", "occ")

#: ``!Atom   Typ  Mag Vek    X      Y      Z       Biso    Occ      Rx  Ry  Rz``
#: then ``!     Ix     Iy     Iz    beta11  beta22  beta33    MagPh`` —
#: corpus file 2:157-162 (``Isy = -1``, real/imaginary moment
#: components) and corpus file 1:166-171 (``Isy = -2``, where the same
#: two columns are basis-vector coefficients ``C1..C3`` and ``C4..C9``). Same
#: positions, different physical meaning, so the names are neutral: a magnetic
#: atom occupies **four** lines — values, codewords, continuation, codewords.
_MAGNETIC_COLUMNS = ("x", "y", "z", "biso", "occ", "m1", "m2", "m3")
_MAGNETIC_CONTINUATION = ("m4", "m5", "m6", "m7", "m8", "m9", "magph")

#: What a nuclear phase's ``N_t`` adds to each atom. ``0`` is the isotropic
#: form every single-pattern file here uses; ``2`` adds an anisotropic β line
#: and its codeword line, evidenced by corpus file 5:187-190. Any
#: other value is refused, because how many lines it occupies is then a guess
#: and a wrong guess desynchronises the rest of the file.
_N_T_EXTRA_LINES = {0: 0, 2: 2}

#: FullProf writes ``beta11 beta22 beta33 beta12 beta13 beta23`` in this order
#: (corpus file 5:186). Read, and refused at :func:`to_structure` —
#: the β → U^ij conversion needs a convention (whether the stored off-diagonal
#: already carries the factor 2 of the exponent) that no file here settles, and
#: a wrong factor is a silently wrong Debye-Waller factor at high Q.
_BETA_COLUMNS = ("beta11", "beta22", "beta33", "beta12", "beta13", "beta23")

#: ``Ilo`` (LINE 4, manual p. 70): what each value does to the intensities
#: where the Lorentz-polarisation factor is not the standard one. 0 is the
#: standard factor. 3 is the same formula with the polarisation the file states
#: in Rpolarz, which is an instrument's, so neither has a row.
_ILO_FACTORS = {
    1: "the Lorentz-polarisation factor of the flat-plate PSD geometry",
    2: "the Lorentz-polarisation factor of a flat plate in transmission",
    -1: "no Lorentz-polarisation factor, since the data were already corrected",
}

#: ``Iwg`` (LINE 4, manual p. 70) where it is not 0, the usual 1/σ² weights.
_IWG_WEIGHTS = {1: "maximum-likelihood weights", 2: "unit weights"}


def _stance(stance: Stance, why: str, *names: str) -> dict:
    return dict.fromkeys(names, (stance, why))


#: What this reader does with each column of a ``.pcr`` (WP-1911), by the line
#: it stands on: ``coverage.py``'s rule and vocabulary. A ``.pcr`` has no
#: keywords, so a column is its key. READ reaches the Structure or the
#: Instrument. REPORTED is named by :func:`to_structure` where it is not off.
#: What nearly every file states and a Structure has no place for is IGNORED: a
#: note on every file tells nobody anything (WP-1911).
#: REFUSED is refused at read or build at any value but the one that reads.
#: IGNORED carries the argument for the silence. A number past the columns
#: known here is named too (:meth:`_Cursor.beyond`). Pages are the July 2001
#: manual's.
COLUMN_STANCES: dict[str, dict[str, tuple[Stance, str]]] = {
    # LINE 4 and LINE 4n
    "control": {
        **_stance(Stance.READ, "a count of lines or phases, asserted",
                  "nph", "nba", "nex", "nsc", "nre"),
        **_stance(Stance.READ, "the radiation", "job"),
        **_stance(Stance.READ, "the preferred-orientation function", "nor"),
        **_stance(Stance.IGNORED, "the peak shape of a phase whose own Npr is 0. "
                  "A structure has no peak shape, and the value stays on the model",
                  "npr"),
        **_stance(Stance.REPORTED, "the weighting scheme", "iwg"),
        **_stance(Stance.REPORTED, "the Lorentz-polarisation factor", "ilo"),
        **_stance(Stance.REFUSED, "it changes the layout, the axis or the data",
                  "res", "ste", "cry", "uni", "cor", "int"),
        **_stance(Stance.REFUSED, "it asks for plots a later FullProf writes", "anm"),
        **_stance(Stance.IGNORED, "when the run stops, reorders its reflections "
                  "or takes a faster path, and how it numbers codewords",
                  "dum", "ias", "opt", "aut"),
    },
    # LINE 7 and LINE 7n
    "output": _stance(Stance.IGNORED, "which files the run reads and writes, and in "
                      "what form", *_OUTPUT_FIELDS),
    # LINE 8
    "pattern": {
        **_stance(Stance.READ, "the wavelengths", "lambda1", "lambda2", "ratio"),
        **_stance(Stance.READ, "the X-ray polarisation", "cthm", "rpolarz"),
        **_stance(Stance.IGNORED, "the origin of a polynomial background. A "
                  "structure has no background, and to_instrument names the kinds "
                  "it does not build", "bkpos"),
        **_stance(Stance.REPORTED, "the specimen absorption", "mur", "mur2"),
        **_stance(Stance.REPORTED, "the angle below which peaks are asymmetric",
                  "asylim"),
        **_stance(Stance.IGNORED, "how far the other program computes a peak; "
                  "rietx has its own window tolerance", "wdt"),
    },
    # LINE 9 and LINE 9n
    "cycles": {
        **_stance(Stance.IGNORED, "cycles, the stop and the damping of the other "
                  "program's steps; no pattern depends on them",
                  "ncy", "eps", "r_at", "r_an", "r_pr", "r_gl"),
        **_stance(Stance.IGNORED, "the 2θ range. A structure has none, and the "
                  "value stays on the model", "thmin", "thmax"),
        **_stance(Stance.IGNORED, "the step of a calculated pattern; the data file "
                  "states the measured one (p. 77)", "step"),
        **_stance(Stance.REPORTED, "the incident beam angle", "psd"),
        **_stance(Stance.REPORTED, "the angle below which the beam misses part of "
                  "the specimen", "sent0"),
    },
    # LINE 14
    "zero": {
        **_stance(Stance.READ, "the zero and the two specimen shifts",
                  "zero", "sycos", "sysin"),
        **_stance(Stance.IGNORED, "a slot FullProf leaves stale where its codeword "
                  "is 0, and Lambda1 again where it is refined", "lambda_slot"),
    },
    # LINES 19, 19-3n and 19-4n
    "phase": {
        **_stance(Stance.READ, "a count of lines, asserted", "nat", "nvk"),
        **_stance(Stance.READ, "the preferred-orientation axis", "pr1", "pr2", "pr3"),
        **_stance(Stance.READ, "the peak shape and the lines that follow",
                  "npr", "jbt", "isy", "str", "more"),
        **_stance(Stance.REPORTED, "a reflection list of satellites alone", "irf"),
        **_stance(Stance.REFUSED, "restraint, shift or user-parameter lines follow",
                  "dis", "ang_or_mom", "furth", "nsp_ref", "ph_shift"),
        **_stance(Stance.REFUSED, "a Structure has no stated Brindley factor", "brind"),
        **_stance(Stance.IGNORED, "it turns a scale into a weight fraction (p. 91), "
                  "which rietx computes from the cell and the sites", "atz"),
        **_stance(Stance.IGNORED, "it acts on a list of integrated intensities alone "
                  "(Irf = 4, p. 93), which is refused",
                  "rmua", "rmub", "rmuc", "jtyp"),
    },
    # LINE 19-1
    "more": {
        **_stance(Stance.IGNORED, "which files the run writes beside the fit",
                  "jvi", "jdi"),
        **_stance(Stance.REFUSED, "a constraint or a shift rietx does not have, or "
                  "a meaning no document gives", "hel", "sol", "mom", "ter",
                  "n_domains"),
    },
    # LINE 26
    "scale": {
        **_stance(Stance.READ, "the scale and the overall B", "scale", "bov"),
        **_stance(Stance.IGNORED, "the mixing of a shape other than Npr 7, which "
                  "to_instrument refuses. The value stays on the model", "shape1"),
        **_stance(Stance.REPORTED, "a strain broadening", "str1", "str2", "str3",
                  "strain_model"),
    },
    # LINE 27
    "width": {
        **_stance(Stance.READ, "the widths", "u", "v", "w", "x", "y", "gausiz"),
        **_stance(Stance.REPORTED, "an anisotropic size broadening", "lorsiz",
                  "size_model"),
    },
    # LINE 29
    "cell": _stance(Stance.READ, "the cell", *_CELL_COLUMNS),
    # LINE 30
    "asymmetry": {
        **_stance(Stance.READ, "the March coefficient", "pref1"),
        **_stance(Stance.REFUSED, "an untextured fraction rietx does not have", "pref2"),
        **_stance(Stance.REPORTED, "FullProf's empirical asymmetry",
                  "asy1", "asy2", "asy3", "asy4"),
        **_stance(Stance.READ, "the axial divergence", "s_l", "d_l"),
    },
    # LINES 36 to 38
    "broadening": _stance(Stance.REPORTED, "an anisotropic size or strain "
                          "broadening", *_AFTER_ASYM_COLUMNS),
    # LINE 25
    "atom": {
        **_stance(Stance.READ, "the site", *_ATOM_COLUMNS),
        **_stance(Stance.READ, "the lines that follow", "n_t"),
        **_stance(Stance.REPORTED, "the subset of operators applied to the atom",
                  "in", "fin"),
        **_stance(Stance.IGNORED, "it numbers the ion for a printed bond-valence "
                  "sum (p. 102)", "spc"),
    },
    "beta": _stance(Stance.REFUSED, "a tensor whose convention no file settles",
                    *_BETA_COLUMNS),
    # LINE 25 of a magnetic phase, and the moment columns of a Jbt ±10 one
    "magnetic": {
        **_stance(Stance.READ, "the site and its moment", *_MAGNETIC_COLUMNS),
        **_stance(Stance.REFUSED, "a Fourier component or a diagonal β",
                  *_MAGNETIC_CONTINUATION),
        **_stance(Stance.IGNORED, "which moment matrix and which propagation vector "
                  "act on the atom, where only one matrix and k = 0 read",
                  "mag", "vek"),
    },
}

#: The analytic backgrounds' LINE 17, by ``Nba``: which coefficient groups
#: follow the zero-shift line, each **six values on one line and their six
#: codewords on the next**. From the manual (pp. 85-86): ``Nba = 0`` is the
#: 6-coefficient 2θ polynomial, ``-3`` the 12-coefficient one, ``-1`` the
#: polynomial plus the Debye-like terms ``Bc`` and ``D``. From FullProf's
#: release notes, which postdate the manual's background table, ``-4`` is a
#: cosine Fourier series (13 May 2001) and ``-5`` Chebyshev polynomials "up to
#: 24 coefficients" (17 June 2011), both "in the usual place (like for the case
#: Nba=-3)". The counts for those two are FullProf 8.20's: every one of its
#: example files writes ``-4`` as three groups ("Fourier cosine series, up to
#: 18 coefficients", 3 files) and ``-5`` as four (7 files), where the 2001 note
#: says 12 for ``-4`` — so a 12-term ``-4`` file is refused at its third group
#: rather than read on a guess. The position, right after LINE 14 (and LINE 15,
#: refused here), is the manual's "The right place to input this line is
#: detailed in the LINE 14", and FullProf's ``hobk.pcr`` writes its ``Nba = 0``
#: pair exactly there. ``Nba = 1`` and ``-2`` also read LINE 17, but over a
#: background from a companion ``.bac`` file, and are refused at the control
#: line.
_BACKGROUND_LINES = {
    0: ("back",),
    -1: ("back", "bc", "d"),
    -3: ("back", "back"),
    -4: ("back", "back", "back"),
    -5: ("back", "back", "back", "back"),
}


def _background_kind(nba: int) -> str:
    """What :attr:`FullProfModel.background` and its coefficients mean."""
    if nba >= 2:
        return "linear_interpolation"
    return {0: "polynomial_6", -1: "polynomial_6_debye", -3: "polynomial_12",
            -4: "fourier_cosine_18", -5: "chebyshev_24"}[nba]


# ------------------------------------------------------------ codeword grammar


@dataclass(frozen=True)
class Code:
    """A FullProf refinement codeword, decoded.

    The encoding is ``10 × number + multiplier``, signed, so one number carries
    both *which* free parameter drives this value and the linear coefficient
    (usually ±1) with which it does. That is how a ``.pcr`` writes a tie: the
    two Cr sublattices of ``corpus file 1`` carry ``11.00`` and ``-11.00``
    on the same basis-vector coefficient — one parameter, opposite sign, the
    antiferromagnetic constraint — and the tetragonal cell of
    ``corpus file 2`` carries ``51.00000`` on both ``a`` and ``b``.

    A reader that recorded only "refined" would lose all of that, which is the
    same class of loss as the TOPAS reader's collapsed tri-state.
    """

    number: int
    multiplier: float
    #: The codeword exactly as the file wrote it, so a consumer can check the
    #: decoding rather than trust it.
    codeword: float


def decode_codeword(codeword: float) -> Code | None:
    """``601.0`` → parameter 60, multiplier +1; ``-11.00`` → parameter 1, −1.

    ``0.0`` is FullProf's spelling of *fixed* and returns None — the absence of
    a driving parameter, not parameter zero.

    A non-zero codeword that decodes to parameter **0** raises: that is a number
    no FullProf run writes — a truncated ``601.0`` reading as ``6`` is how one
    arises — and returning None for it would report a refined parameter as held,
    which is exactly the distinction a consumer of this function is making.
    """
    if codeword == 0.0:
        return None
    magnitude = abs(codeword)
    number = int(magnitude // 10)
    if number == 0:
        raise FullProfPcrError(
            f"codeword {codeword!r} decodes to parameter number 0, which no "
            f"FullProf refinement writes — the encoding is 10*number+multiplier")
    multiplier = round(magnitude - 10.0 * number, 6)
    return Code(number=number, multiplier=math.copysign(multiplier, codeword),
                codeword=codeword)


@dataclass(frozen=True)
class Value:
    """One scalar as the file states it, with its codeword.

    :attr:`vary` is a tri-state and the third state is narrower than a TOPAS
    ``.inp``'s. FullProf *always* writes the codeword slot, so "the file said
    nothing" is not reachable for a value whose line is intact; ``None`` means
    the codeword **column is absent** — a ragged or truncated line — and is
    never a stand-in for ``False``. Collapsing the two is how a reader comes to
    report a refined parameter as held.
    """

    value: float
    #: The codeword verbatim, or None where the codeword column is not there.
    codeword: float | None = None

    @property
    def vary(self) -> bool | None:
        """Was this value free in the refinement the file records?"""
        return None if self.codeword is None else self.codeword != 0.0

    @property
    def code(self) -> Code | None:
        """The decoded codeword: which parameter drives this, and with what sign."""
        return None if not self.codeword else decode_codeword(self.codeword)


# ------------------------------------------------------------------ the model


@dataclass
class FullProfAtom:
    """One site of a nuclear phase, or of a magnetic one.

    ``values`` is keyed by :data:`_ATOM_COLUMNS` for a nuclear site and by
    :data:`_MAGNETIC_COLUMNS` + :data:`_MAGNETIC_CONTINUATION` for a magnetic
    one — the *positions* named, never the header comment's words.
    """

    label: str
    #: The scattering-species token as the file wrote it (``CR``, ``MCR3``).
    species_raw: str
    #: The same token in IUCr spelling where it names an element (``Cr``); a
    #: magnetic form-factor label (``MCR3``) is left verbatim, since it names a
    #: table rietx has no counterpart for.
    species: str
    values: dict = field(default_factory=dict)
    #: ``In Fin N_t Spc`` — trailing integers with no codewords.
    flags: tuple = ()
    #: The anisotropic β block, where ``N_t = 2`` states one. Keyed by
    #: :data:`_BETA_COLUMNS`.
    betas: dict = field(default_factory=dict)
    #: Half a unit in the last digit the file printed ``Occ`` to; ``None`` for
    #: a site built in code.  Read by the occupancy gate only.
    _occ_rounding: float | None = field(default=None, repr=False, compare=False)

    @property
    def n_t(self) -> int:
        """FullProf's displacement-model selector for this site."""
        return int(self.flags[2]) if len(self.flags) > 2 else 0


@dataclass
class MagneticSymmetry:
    """A magnetic phase's symmetry sub-block, in whichever spelling it uses.

    ``Isy`` switches the whole grammar and both branches are in the corpus:

    * ``Isy = -1`` — ``Nsym Cen Laue MagMat`` then ``Nsym`` × (``SYMM``,
      ``MagMat`` × ``MSYM``); the atoms then carry real moment components
      ``Rx Ry Rz`` and imaginary ``Ix Iy Iz``
      (``corpus file 2``:145-162).
    * ``Isy = -2`` — ``Nsym Cen Laue Ireps N_Bas``, a real/imaginary indicator
      line of ``N_Bas`` values, then ``Nsym`` × (``SYMM``, ``|Ireps|`` ×
      (``BASR``, ``BASI``)) with ``3 × N_Bas`` numbers per basis line; the
      atoms then carry basis-vector coefficients ``C1..C9``
      (``corpus file 3``:145-161, ``corpus file 1``:145-164,
      ``corpus file 4``:98-108).

    Every count above is asserted, which is what makes the walk past an
    unmodelled block safe: this reader has to land on the next phase's first
    line exactly, and there is no keyword it could resynchronise on.
    """

    isy: int
    nsym: int
    cen: int
    laue: int
    #: ``MagMat`` under ``Isy = -1``; None under ``Isy = -2``.
    magmat: int | None = None
    #: ``Ireps`` and ``N_Bas`` under ``Isy = -2``; None under ``Isy = -1``.
    ireps: int | None = None
    n_bas: int | None = None
    #: The ``N_Bas`` real(0)/imaginary(1) indicators, ``Isy = -2`` only.
    real_imaginary: tuple = ()
    #: One entry per ``SYMM``: the operator text and the lines that follow it,
    #: verbatim. Verbatim because nothing here models them — carrying a parsed
    #: form would be a claim about a magnetic symmetry algebra this package does
    #: not have.
    operators: list = field(default_factory=list)


@dataclass
class SoftMomentConstraint:
    """One soft moment restraint: a target moment and its σ, keyed to a site.

    Both spellings in the corpus are the *same* production — an atom label
    truncated to the field's width — which is why this resolves the key by
    **prefix** against the phase's labels rather than switching on a shape:

    * ``CR   1.000 0.01000`` (``corpus file 6``:177),
      whose phase's one atom is labelled ``CR``;
    * ``1C  1.00 0.01`` / ``2C  1.00 0.01`` (``corpus file 1``:190-191),
      whose phase's two atoms are labelled ``1CR`` and ``2CR``. The moment and
      its σ stand in for the corpus numbers; the **spelling** of each — how many
      digits, in how many columns — is the file's own, and it is the spelling
      this production turns on.

    Reading the second as a *site index* also fits those two lines, and would
    then read ``CR`` as a label — two productions where one explains both. The
    prefix reading is recorded, the raw key is kept beside it, and an
    unresolvable key is reported as such rather than guessed at.
    """

    key: str
    moment: float
    sigma: float
    #: Index into the phase's ``atoms`` where the key resolves to exactly one
    #: label by prefix; None where it resolves to none or to several.
    atom_index: int | None = None


@dataclass(frozen=True)
class ParameterLimit:
    """One LINE-47 hard limit (``Nre``), as the manual states it (p. 126).

    ``NUMPAR LowLIMIT HighLIMIT Step IBOUND NAMPAR``: the refined parameter's
    *number* (a codeword's ``INT(CODEWORD/10)``, so it names a parameter of
    this file, never a value), the interval FullProf holds it in, the step,
    which only a simulated-annealing job uses (``Cry = 3``), and the boundary
    type, hard (0) or periodic (1). ``name`` is the file's own label for it.
    :func:`limit_readings` says where each lands on the built model.
    """

    number: int
    low: float
    high: float
    step: float | None = None
    ibound: int | None = None
    name: str = ""


@dataclass
class FullProfPhase:
    """One phase block, nuclear or magnetic.

    ``index`` is **positional** — its ordinal among the ``Nph`` blocks — and
    ``labelled_index`` is what the ``!  Data for PHASE number: N`` comment
    claimed. They disagree in a real file (``corpus file 1``'s third block
    says 1), which is why nothing keys on the comment.
    """

    index: int
    name: str
    control: dict = field(default_factory=dict)
    space_group: str = ""
    #: The symbol exactly as written, before case normalisation.
    space_group_raw: str = ""
    atoms: list = field(default_factory=list)
    magnetic: MagneticSymmetry | None = None
    #: :data:`_SCALE_COLUMNS` ∪ :data:`_WIDTH_COLUMNS` ∪ :data:`_ASYM_COLUMNS`,
    #: and where they are read :data:`_AFTER_ASYM_COLUMNS`: the axis
    #: ``sz1``-``sz3`` of ``Size-Model`` ±1, the axis ``st1``-``st3`` of
    #: ``Strain-Model`` 7, and under ``Str = 1`` the strain coefficients
    #: ``s_400``… in FullProf's units, with ``xi``.
    profile: dict = field(default_factory=dict)
    #: :data:`_CELL_COLUMNS`.
    cell: dict = field(default_factory=dict)
    strain_model: int | None = None
    size_model: int | None = None
    #: ``Nvk`` propagation vectors, each a ``(k, codewords)`` pair.
    propagation_vectors: list = field(default_factory=list)
    soft_moment_constraints: list = field(default_factory=list)
    labelled_index: int | None = None
    r_bragg: float | None = None
    #: LINE 22's comment, after column 20, where a ``Jbt = ±10`` phase writes
    #: ``Mag…`` to announce LINE 23a; empty for every other phase.
    symbol_comment: str = ""
    #: LINE 23a's ``TIME_REV`` flags (±1 per operator of the space group, in the
    #: order FullProf lists them in its own output), read where the comment
    #: starts ``Mag``.
    time_reversal: tuple = ()
    #: LINES 20 to 21-2, what ``Jdi = 3`` or ``4`` asks FullProf to print:
    #: ``dis_max`` and ``ang_max`` in Å, whether bond-valence sums are asked for
    #: (``bvs``), and then ``n_cations``, ``n_anions``, ``tolerance`` (%),
    #: ``cations`` and ``anions``. Empty for any other ``Jdi``. It changes
    #: nothing the refinement computes.
    distance_output: dict = field(default_factory=dict)
    #: A multi-pattern file's LINE 19-2, ``JCONTR``: 1 for each pattern the
    #: phase contributes to and 0 for each it does not, in pattern order.
    #: ``None`` in a single-pattern file, which has no such line.
    contributes: tuple | None = None
    #: Half a unit in the last digit the file printed ``Scale`` to; ``None`` for
    #: a phase built in code.  Read by the magnetic Scale match only.
    _scale_rounding: float | None = field(default=None, repr=False, compare=False)

    @property
    def jbt(self) -> int:
        return int(self.control["jbt"])

    @property
    def is_combined(self) -> bool:
        """``Jbt = ±10``: one phase with nuclear and magnetic parts (manual
        p. 90), its atoms in LINE 25b's layout. Built as a nuclear phase whose
        moments :func:`magnetic_reading` reads, or refused naming why."""
        return abs(self.jbt) == 10

    @property
    def is_magnetic(self) -> bool:
        """``Jbt = ±1``, a pure magnetic phase: built only as the moments of
        the nuclear phase it restates (:func:`magnetic_reading`), and
        otherwise reported but not built — the module docstring's decision 1."""
        return abs(self.jbt) == 1

    @property
    def isy(self) -> int:
        return int(self.control["isy"])

    @property
    def nvk(self) -> int:
        """How many propagation vectors this phase declares."""
        return int(self.control["nvk"])


@dataclass
class FullProfModel:
    """What a ``.pcr`` states.

    Deliberately not a :class:`~rietx.schemas.Structure`: the caller decides
    which phases to keep, and this object's whole job is to be able to *say*
    what it read — including the parts rietx cannot model, which is the only
    alternative to dropping them.
    """

    #: The file this was read from, so every refusal downstream can name it.
    path: str | None = None
    #: The title line, without a leading ``COMM`` keyword (LINE 1, manual
    #: p. 66: any 80 characters, ``COMM`` optional).
    title: str | None = None
    #: ``! Current global Chi2 (Bragg contrib.) =`` — FullProf rewrites this
    #: comment every cycle, so it is the converged value, and it is the reason
    #: the format is worth reading at all.
    chi2: float | None = None
    #: The data file the header comment names. **Reported, never chased**: the
    #: reference is routinely stale, naming a pattern that is not the one
    #: beside the file on disk. Resolving it would be a reader inventing a
    #: filename.
    data_file: str | None = None
    #: The ``PCR-file:`` name from the same comment, which is likewise often
    #: another refinement's (``corpus file 1`` says ``corpus file 3``).
    pcr_name: str | None = None
    control: dict = field(default_factory=dict)
    output: dict = field(default_factory=dict)
    pattern: dict = field(default_factory=dict)
    cycles: dict = field(default_factory=dict)
    #: ``(2θ position, Value)`` per interpolated background point. The codeword
    #: is **inline** as the third column here, not on a following line. Empty
    #: under a polynomial ``Nba``, whose terms are
    #: :attr:`background_coefficients`.
    background: list = field(default_factory=list)
    #: How the background is stated, from ``Nba`` (:data:`_BACKGROUND_LINES`):
    #: ``"linear_interpolation"`` (``Nba >= 2`` points), ``"polynomial_6"`` (0),
    #: ``"polynomial_6_debye"`` (-1), ``"polynomial_12"`` (-3),
    #: ``"fourier_cosine_18"`` (-4) or ``"chebyshev_24"`` (-5).
    #: :func:`to_instrument` builds the points and reports the rest.
    background_kind: str | None = None
    #: An analytic ``Nba``'s LINE-17 coefficients: ``"back"`` (6, 12, 18 or 24
    #: terms of the form :attr:`background_kind` names), and under ``Nba = -1``
    #: the Debye-like ``"bc"`` and ``"d"`` (6 each), each a :class:`Value` with
    #: its codeword.
    background_coefficients: dict = field(default_factory=dict)
    #: ``Nre``'s LINE-47 hard limits, one :class:`ParameterLimit` per line.
    #: :func:`to_structure` applies each as a bound where FullProf's mapping
    #: holds and reports the rest (:func:`limit_readings`).
    parameter_limits: list = field(default_factory=list)
    #: ``(low, high)`` per excluded region, in file order.
    excluded_regions: list = field(default_factory=list)
    #: A neutron file's LINE-12 user scattering lengths (``Nsc > 0``), keyed by
    #: the ``NAM`` an atom's ``Typ`` names: ``{"LI7": (-2.22, "7Li")}``, b in
    #: fm (the file's ``DFP`` is in 10⁻¹² cm) and the isotope it was read as.
    #: This is FullProf's only route for an isotope (issue #558), so a ``NAM``
    #: that is not an element plus a mass number whose Sears b it states is
    #: refused at read rather than kept as a b rietx has no species for.
    user_scatterers: dict = field(default_factory=dict)
    #: An X-ray file's LINE-12 anomalous dispersion (``ITY = 2``), keyed by
    #: element: ``{"Fe": (f′, f″)}`` in electrons, as the file states them.
    #: Read so the file can be compared with rietx's own table
    #: (:func:`_check_stated_dispersion`), which refuses a pair that differs.
    dispersion: dict = field(default_factory=dict)
    #: The count the file declares. Compare with :attr:`parameter_numbers`
    #: rather than trusting either: they disagree in a real file (trap 4).
    refined_parameter_count: int | None = None
    #: Zero shift, cos/sin sample displacement, and trap 3's stale λ slot.
    zero_shift: dict = field(default_factory=dict)
    phases: list = field(default_factory=list)
    #: ``(2θ_low, 2θ_high, pattern)`` — the range actually fitted, from the
    #: trailing ``!  2Th1/TOF1  2Th2/TOF2  Pattern #`` block.
    fitted_range: tuple | None = None
    #: A multi-pattern (``NPATT``) file's patterns, each read as the
    #: single-pattern file it would be: its own control, wavelength,
    #: background and zero lines, and each phase that contributes to it
    #: (``JCONTR``) with that pattern's profile block and cell. Empty for a
    #: single-pattern file. :func:`to_structure` builds one with
    #: ``dataset=N``, counted from 0 (the file's ``Pattern# N + 1``). On the
    #: file's own model :attr:`control`, :attr:`output` and :attr:`cycles`
    #: then hold the common lines only, and :attr:`phases` is empty.
    patterns: list = field(default_factory=list)
    #: ``W_PAT``'s weights as written (LINE 3, manual p. 66). FullProf
    #: normalises them to sum to 1; nothing here does. ``None`` where the file
    #: has no ``W_PAT`` line.
    pattern_weights: tuple | None = None
    #: The integers a later FullProf writes after the count on the ``NPATT``
    #: line, one per pattern: 1 refined, 0 excluded (``fp2k.inf``, 12 October
    #: 2003; the July 2001 manual has the count alone). Only 1 is read.
    #: ``None`` where the line has no more.
    pattern_flags: tuple | None = None
    #: Numbers past the columns this reader knows, one phrase per line, which
    #: :func:`to_structure` names.
    _unread: list = field(default_factory=list, repr=False, compare=False)

    def _one_pattern(self, what: str) -> None:
        """Refuse a per-pattern field on a multi-pattern file's own model,
        whose control line is the common one and states no such field."""
        if self.patterns:
            raise FullProfPcrError(
                f"{self.path or '<model>'}: {what} is stated once per pattern "
                f"in this multi-pattern file (NPATT {len(self.patterns)}); "
                f"read it on model.patterns[N], counted from 0")

    @property
    def job(self) -> int:
        """0 = X-ray CW, 1 = neutron CW. −1 (neutron TOF) is refused at read."""
        self._one_pattern("Job")
        return int(self.control["job"])

    @property
    def lambda1(self) -> float | None:
        """The refinement's wavelength — **not** :attr:`lambda_slot` (trap 3)."""
        self._one_pattern("Lambda1")
        return self.pattern.get("lambda1")

    @property
    def lambda2(self) -> float | None:
        self._one_pattern("Lambda2")
        return self.pattern.get("lambda2")

    @property
    def lambda_slot(self) -> Value | None:
        """The refinable-λ slot of the zero-shift line.

        Trap 3: ``corpus file 2`` has ``2.370100`` here against a real λ
        of 2.077100, with codeword ``0.00`` so FullProf never used it. Read for
        provenance; :attr:`lambda1` is the wavelength.
        """
        self._one_pattern("The zero-shift line's lambda slot")
        return self.zero_shift.get("lambda_slot")

    @property
    def nuclear_phases(self) -> list:
        return [ph for ph in self.phases if not ph.is_magnetic]

    @property
    def magnetic_phases(self) -> list:
        """The phases rietx has no model for. Reported, never dropped."""
        return [ph for ph in self.phases if ph.is_magnetic]

    @property
    def parameter_numbers(self) -> frozenset:
        """Every parameter number any codeword in the file references."""
        numbers: set[int] = set()
        for view in self.patterns:
            numbers |= view.parameter_numbers

        def gather(values) -> None:
            for value in values:
                code = value.code
                if code is not None:
                    numbers.add(code.number)

        gather(self.zero_shift.values())
        gather(v for _, v in self.background)
        for values in self.background_coefficients.values():
            gather(values)
        for ph in self.phases:
            gather(ph.profile.values())
            gather(ph.cell.values())
            for atom in ph.atoms:
                gather(atom.values.values())
                gather(atom.betas.values())
            for _, codes in ph.propagation_vectors:
                gather(codes)
        return frozenset(numbers)


# --------------------------------------------------------------- normalisation


def normalize_species(token: str) -> str:
    """``CR`` → ``Cr``, ``CA+2`` → ``Ca2+``; a magnetic label is left alone.

    FullProf writes the scattering-species token in whatever case the author
    typed — ``CR``, ``AL``, ``Co``, ``W`` all appear in the corpus — and rietx's
    species are element symbols in IUCr spelling. Title-casing a one- or
    two-letter element token is unambiguous, and the charge is reordered
    digit-first to the IUCr house convention — the same spelling the sibling
    ``projects/topas.py`` reader hands back where it has landed (PR #98), so a
    species reads identically whichever project file it came from.

    A token that does not look like an element with an optional charge —
    ``MCR3``, a magnetic form-factor table name — is returned **verbatim**.
    It is not an element, so inventing ``Mc`` + charge from it would be a
    species that means nothing, and the phase carrying it is refused
    at :func:`to_structure` anyway.
    """
    stripped = re.sub(r"[^A-Za-z0-9+-]", "", token)
    if m := re.fullmatch(r"([A-Za-z]{1,2})([+-])(\d*)", stripped):
        element, sign, magnitude = m.groups()
        return f"{element.capitalize()}{magnitude or ''}{sign}"
    if m := re.fullmatch(r"([A-Za-z]{1,2})(\d*)([+-])", stripped):
        element, magnitude, sign = m.groups()
        return f"{element.capitalize()}{magnitude}{sign}"
    if re.fullmatch(r"[A-Za-z]{1,2}", stripped):
        return stripped.capitalize()
    return token.strip()


#: A LINE-12 ``NAM`` this module writes and reads back as an isotope: the
#: element in upper case, then the mass number (``LI7``, ``H2``, ``NI60``).
_ISOTOPE_NAM = re.compile(r"([A-Z][A-Z]?)(\d+)")

#: LINE 12's ``NAM`` field width (manual: "Character A4"). Measured: a
#: five-character ``GD157`` stops FullProf 8.20's parse.
_NAM_WIDTH = 4

#: How far a LINE-12 ``DFP`` may sit from the Sears b of the isotope its
#: ``NAM`` names and still be read as that isotope, in fm. FullProf writes
#: ``DFP`` to five decimals of 10⁻¹² cm; a file at four is off by at most
#: 4e-4 fm. The natural element's b, where the isotope's differs from it, is
#: never closer than 1.6e-3 fm, so no other element of the table is admitted.
_USER_B_ATOL_FM = 1e-3


def fullprof_species(species: str, *, neutron: bool) -> tuple[str, float | None]:
    """The ``Typ`` FullProf reads for ``species``, and the user b it needs.

    Returns ``(typ, b_fm)``; ``b_fm`` is ``None`` unless ``typ`` names a
    LINE-12 user scattering length the file must also carry. Measured against
    FullProf.2k 8.20 run as a black box (issue #558), and read against the
    manual (Rodríguez-Carvajal, *An Introduction to the Program FullProf*,
    2001: Typ "use only upper case letters", LINE 25; the ion form ``CU+2``,
    LINE 12 note; the user-b route, LINE 12):

    * **X-rays** key the form factor on element, sign and magnitude:
      ``Zr4+`` → ``ZR+4``, ``O2-`` → ``O-2``, ``Mn`` → ``MN``. The IUCr order
      rietx stores stops the run ("Scattering coefficients NOT FOUND for
      * Zr4+ *"). An isotope is refused: FullProf's X-ray tables have no
      isotope label, and LINE 12 on an X-ray file is anomalous dispersion, so
      the file has no slot that could state one.
    * **Neutrons** key b on the element symbol alone, so the charge is not
      written (``Zr4+`` → ``ZR``): ``O-2`` and ``O2-`` both stop the run, and
      the charge does not change b. An isotope is written as a LINE-12 user b
      (``7Li`` → ``LI7`` with b = −2.22 fm), which FullProf uses; a bare
      ``LI7`` with no LINE 12 runs **at natural abundance** with no message, so
      the isotope is never written without its b.

    An isotope whose name would not fit ``NAM``'s four characters is refused
    (``157Gd`` → ``GD157``; FullProf stops on it).

    The species spelled is the one rietx computes
    (:func:`~rietx.crystallography.scattering.written_species`, WP-1527). A
    one-charge ion without its digit is the tabulated ion, so ``Cu+`` →
    ``CU+1`` on an X-ray file, which FullProf reads as that ion. An ion
    rietx's X-ray table lacks is computed as the neutral atom, so ``Fe+`` →
    ``FE``, and :func:`from_structure` reports it on an X-ray file as
    ``FULLPROF_SPECIES_WRITTEN_NEUTRAL``. A neutron file writes the element
    for every ion, whose b both programs give it.
    """
    from ...crystallography.scattering import written_species

    s = written_species(species)[0].strip()
    mass = ""
    if s in ("D", "T"):
        mass, s = ("2" if s == "D" else "3"), "H"
    m = re.fullmatch(r"(\d*)([A-Za-z]{1,2})(?:(\d*)([+-]))?", s)
    if not m:
        raise ValueError(
            f"species {species!r} is not an element, an ion or an isotope, and "
            f"a FullProf Typ names one of those")
    lead, element, magnitude, sign = m.groups()
    mass = mass or lead
    element = element.upper()
    if not neutron:
        if mass:
            raise ValueError(
                f"species {species!r} is an isotope, and an X-ray .pcr cannot "
                f"state one: FullProf's X-ray form factors are the element's, "
                f"it has no isotope label (it stops on '{mass}{element}'), and "
                f"LINE 12 on an X-ray file carries anomalous dispersion, not a "
                f"scattering length. Write a neutron file "
                f"(instrument=Instrument.constant_wavelength_neutron(...)), "
                f"where the isotope goes as a LINE-12 user b, or respell the "
                f"site as the element if natural abundance is what you mean")
        return f"{element}{sign or ''}{magnitude or ''}", None
    if not mass:
        return element, None
    from ...crystallography.neutron import b_coh
    isotope = f"{mass}{element.capitalize()}"
    if len(element + mass) > _NAM_WIDTH:
        raise ValueError(
            f"species {species!r} would be the LINE-12 name "
            f"{element + mass!r}, and FullProf reads NAM as "
            f"{_NAM_WIDTH} characters (manual: 'Character A4'; FullProf "
            f"8.20 stops on 'GD157' with 'FindFMT: separator missing'), so "
            f"no name this reader can map back to the isotope fits. Any "
            f"shorter spelling would be a name that is not the isotope")
    try:
        b = b_coh(isotope)
    except KeyError as exc:
        raise ValueError(
            f"species {species!r}: {exc.args[0]}, so there is no b to write "
            f"as FullProf's LINE-12 user scattering length") from exc
    return f"{element}{mass}", b


#: A LINE-12 ``NAM`` on an X-ray file: the element, then an optional charge
#: (``zr+4``, ``o-2``, ``fe``), in the lower case :func:`from_structure` writes.
_DISPERSION_NAM = re.compile(r"([a-z]{1,2})(?:[+-]\d*)?")

#: How far a stated f′ or f″ may sit from rietx's Cromer-Liberman value at the
#: file's wavelength and still be read as the same model, in electrons. A file
#: this module wrote carries ``repr`` of rietx's own number, and FullProf prints
#: its tabulated pairs to three decimals; the pairs the two tables disagree on
#: are the ones that matter (Fe at 1.85 Å: 0.45 e in f′, #568 review). It reads
#: every pair printed to two decimals or more, and reading one at the bar moves
#: a lone atom's |f|² by at most 2.5 % up to sinθ/λ = 0.6 Å⁻¹ (Li; 0.7 % from
#: Na on). Past it f₀ falls: 1.8 % from Na on at Ag Kα's limit, 36 % for Li.
_DISPERSION_ATOL_E = 0.01


def _dispersion_disagreement(element: str, fp: float, fpp: float,
                             lam: float) -> str | None:
    """Why a stated ``(f', f'')`` is not rietx's at ``lam``, or ``None`` if it is.

    The one test the reader applies to a file's pair and the writer applies to
    the pair it is about to write (a writer refuses what its reader refuses,
    ``io/CLAUDE.md`` § Project writers): within :data:`_DISPERSION_ATOL_E` of
    the bundled table at ``lam``, and rietx has a value there.
    """
    from ...crystallography.dispersion import OUT_OF_BAND_ESCAPE, dispersion
    try:
        ours = dispersion(element, lam)
    except (KeyError, ValueError) as exc:
        # the table's own way out is no advice here: a file's stated pair is
        # being checked, and its writer refuses `dispersion = None` (WP-1532)
        reason = str(exc).removesuffix(OUT_OF_BAND_ESCAPE)
        return f"rietx has no value for it at {lam} Å ({reason})"
    if max(abs(fp - ours[0]), abs(fpp - ours[1])) > _DISPERSION_ATOL_E:
        return f"rietx computes {ours[0]:.4g} / {ours[1]:.4g} at {lam} Å"
    return None


def _check_stated_dispersion(line: _Line, tokens: list, path: Path,
                             model: FullProfModel) -> None:
    """Record an X-ray file's ``NAM DFP DFPP 2`` line; refuse one rietx would not compute.

    FullProf computes the structure factor with the f′/f″ the file states
    here, and a :class:`~rietx.schemas.Structure` carries none: the fit rietx
    builds from it takes the bundled table's values at the instrument's
    wavelength. So a stated pair is *read* — into :attr:`FullProfModel.dispersion`,
    keyed by element, in electrons — and **refused** where it differs from
    rietx's by more than :data:`_DISPERSION_ATOL_E` at the file's primary
    wavelength (or where rietx has no value there, an absorption edge), because
    reading past it would run the fit on numbers the file did not state. A file
    :func:`from_structure` wrote with its instrument's own dispersion reads back
    clean. :func:`from_structure` refuses at write the pairs this refuses at
    read (a measured override, ``source.dispersion = None``'s zeros), so no
    file this module wrote is one it cannot read.
    """
    m = _DISPERSION_NAM.fullmatch(tokens[0].lower())
    try:
        fp, fpp = float(tokens[1]), float(tokens[2])
    except ValueError:
        m = None
    if m is None:
        raise FullProfPcrError(
            f"{path}: line {line.number}: {line.text!r} is not "
            f"'NAM DFP DFPP 2' with an element NAM and two numbers")
    element = m.group(1).capitalize()
    model.dispersion[element] = (fp, fpp)
    lam = model.lambda1
    why = _dispersion_disagreement(element, fp, fpp, lam)
    if why is not None:
        raise FullProfPcrError(
            f"{path}: line {line.number}: the file states f' = {fp!r}, "
            f"f'' = {fpp!r} for {element}, and {why}. FullProf computes with "
            f"the stated pair and a Structure carries no dispersion, so "
            f"building one would run the fit on other numbers than the "
            f"file's. Set the pair as `Dispersion.overrides[{element!r}]` on "
            f"the instrument you refine with, and delete this line (or "
            f"Nsc) to read the rest")


def _read_user_scatterers(cur: _Cursor, path: Path, model: FullProfModel) -> None:
    """LINE 12: ``Nsc`` lines of ``NAM DFP DFPP ITY``, read on a neutron file.

    The manual's user-defined scattering block. On a neutron file with
    ``ITY = 0`` it is "a user defined atomic Fermi length b for the species
    NAM in DFP" (10⁻¹² cm), and it is FullProf's only way to state an isotope
    (issue #558): each ``NAM`` must be an element and a mass number
    (``LI7``) whose ``DFP`` is that isotope's Sears b, and is then read as the
    isotope. On an X-ray file an ``ITY = 2`` line is anomalous dispersion
    alone ("just Df′ and Df″", with FullProf's own tabulated f₀; manual
    pp. 79–80), which is the wavelength's and not the structure's, so it is
    read past as LINE 8's wavelengths are: :func:`from_structure` writes one
    per X-ray ``Typ``. Everything else the block can mean is refused by name:
    an X-ray ``ITY = 0`` (user form-factor coefficients, a different f₀), a
    negative ``Nsc`` (a tabulated form factor), a neutron ``ITY ≠ 0`` (a
    magnetic form factor), and a b rietx has no species for.
    """
    nsc = model.control["nsc"]
    if nsc == 0:
        return
    if nsc < 0:
        raise FullProfPcrError(
            f"{path}: control-line field Nsc = {nsc} on a Job = {model.job} "
            f"file, and a negative count introduces tabulated form factors, "
            f"which this reader does not read")
    if model.job != 1:
        for i in range(nsc):
            line = cur.take(f"anomalous-dispersion line {i + 1} of Nsc = {nsc}")
            tokens = line.text.split()
            if len(tokens) < 4 or tokens[3] != "2":
                raise FullProfPcrError(
                    f"{path}: line {line.number}: Nsc = {nsc} on an X-ray file "
                    f"declares a LINE-12 entry here, and this reader reads only "
                    f"'NAM DFP DFPP 2' (ITY = 2, Df'/Df'' with FullProf's "
                    f"tabulated form factor); {line.text!r} is not one. ITY = 0 "
                    f"is a user form factor, a different f0 from rietx's table")
            _check_stated_dispersion(line, tokens, path, model)
        return
    from ...crystallography.neutron import b_coh
    for i in range(nsc):
        line = cur.take(f"user scattering length {i + 1} of Nsc = {nsc}")
        tokens = line.text.split()
        try:
            nam, dfp, ity = tokens[0].upper(), float(tokens[1]), float(tokens[3])
        except (IndexError, ValueError):
            raise FullProfPcrError(
                f"{path}: line {line.number}: Nsc = {nsc} declares a LINE-12 "
                f"user scattering length here, 'NAM DFP DFPP ITY', and "
                f"{line.text!r} is not one") from None
        if ity != 0:
            raise FullProfPcrError(
                f"{path}: line {line.number}: ITY = {tokens[3]} for {nam!r}; "
                f"on a neutron file ITY 0 is a scattering length and ITY 1 a "
                f"magnetic form factor, which is read from further lines this "
                f"reader does not place")
        b = 10.0 * dfp
        isotope = None
        if m := _ISOTOPE_NAM.fullmatch(nam):
            candidate = f"{m.group(2)}{m.group(1).capitalize()}"
            try:
                if abs(b_coh(candidate) - b) <= _USER_B_ATOL_FM:
                    isotope = candidate
            except KeyError:
                pass
        if isotope is None:
            raise FullProfPcrError(
                f"{path}: line {line.number}: LINE-12 user scattering length "
                f"{nam!r} = {b!r} fm. A rietx species takes its b from the "
                f"Sears table, so a user b is read only where NAM is an element "
                f"and a mass number (LI7) and DFP is that isotope's Sears b; "
                f"this one is neither, and reading it as anything would change "
                f"the scattering FullProf computed")
        model.user_scatterers[nam] = (b, isotope)


#: How far a cell may stray from ``a = b = c``/``α = β = γ`` and still be called
#: rhombohedral axes. Generous on purpose: the discrimination it has to make is
#: against the *hexagonal* setting of the same R symbol, whose metric is
#: ``α = β = 90°, γ = 120°`` — thirty degrees away, not a rounding. So any
#: angle band from a printed cell's rounding to 30° picks the same setting.
_RHOMBOHEDRAL_LENGTH_RTOL = 1e-3
_RHOMBOHEDRAL_ANGLE_ATOL = 1e-2


def _is_rhombohedral_metric(cell: dict) -> bool:
    """``a = b = c`` with ``α = β = γ`` — an R lattice on rhombohedral axes.

    The hexagonal setting of the same symbol has ``a = b ≠ c`` and
    ``α = β = 90°, γ = 120°``, so requiring all three angles equal is what tells
    the two apart; every R phase in the corpus is hexagonal, carrying two
    equal edges and a third that differs, with γ = 120°.
    """
    try:
        a, b, c = (float(cell[k]) for k in ("a", "b", "c"))
        alpha, beta, gamma = (float(cell[k]) for k in ("alpha", "beta", "gamma"))
    except (KeyError, TypeError, ValueError):
        return False
    if a <= 0.0:
        return False
    lengths_equal = (abs(b - a) <= _RHOMBOHEDRAL_LENGTH_RTOL * a
                     and abs(c - a) <= _RHOMBOHEDRAL_LENGTH_RTOL * a)
    angles_equal = (abs(beta - alpha) <= _RHOMBOHEDRAL_ANGLE_ATOL
                    and abs(gamma - alpha) <= _RHOMBOHEDRAL_ANGLE_ATOL)
    return lengths_equal and angles_equal


def normalize_space_group(symbol: str, cell: dict | None = None) -> str:
    """``F D -3 M`` → ``F d -3 m:2``; ``P 42/m n m`` unchanged.

    Three repairs, and each is a *report* rather than a contradiction:

    **Case.** FullProf carries the Hermann-Mauguin symbol in whatever case the
    author typed: ``F D -3 M`` (``corpus file 4``:68) and ``I A -3 D``
    (``corpus file 5``:184) against ``P 42/m n m`` and ``R -3 c`` in
    the same corpus. Only the lattice letter is upper case in a HM symbol —
    everything after it is drawn from ``m a b c d n`` plus digits, ``/`` and
    ``-`` — so lower-casing the tail is lossless.

    **Origin choice.** FullProf writes no origin suffix at all, which is the
    TOPAS ``Pn-3mZ`` trap in a worse form: gemmi resolves a bare ``F d -3 m`` to
    origin choice **1**, and the corpus's spinel is on choice 2 (the A cation at
    ⅛⅛⅛ and ½½½, O at x,x,x — the standard spinel description). Choice 2 is
    therefore
    preferred wherever the bare symbol lands on choice 1.

    **Rhombohedral axes.** An R-lattice symbol is likewise written bare, and
    gemmi resolves a bare ``R -3 c`` to the **hexagonal** setting (``:H``, 36
    operations). Its rhombohedral setting (``:R``) has 12. That factor of three
    is the general multiplicity :func:`occupancy_factor` divides by, so reading
    a rhombohedral-axes cell under ``:H`` is a wrong multiplicity on every site
    — root CLAUDE.md's own invariant ("an R lattice on **rhombohedral** axes
    needs a = b = c with α = β = γ free... ``read_small_structure`` picks the R
    setting from the cell", the trap that served 79 of gemmi's 564 settings
    wrong under a correct free-parameter count). So the setting is picked **from
    the cell**, the same way, and ``cell`` is why this function takes one.

    ``cell`` is a mapping of :data:`_CELL_COLUMNS` to floats. Without it the R
    case cannot be decided and the bare symbol is returned unchanged, which is
    the hexagonal setting — so :func:`_read_phase` calls this a second time once
    the phase's cell line has been read, the cell block sitting *after* the
    atoms in a ``.pcr``.

    Every corpus R phase is hexagonal — two equal edges, a third that differs,
    γ = 120°. FullProf itself reads a bare R symbol on hexagonal axes whatever
    the cell says (#716, FullProf.2k 8.50), so a rhombohedral-axes cell beside
    one is a file FullProf would refine as a different crystal. rietx's own
    writer wrote such files before PR #733. The maintainer ruled on 2026-11-03
    to read them on the axes the cell states and say so:
    :func:`to_structure` reports ``FULLPROF_RHOMBOHEDRAL_AXES_ASSUMED``.

    The case and origin preferences are *conventions*, so they are not left to
    be trusted: :func:`to_structure` re-derives every site's multiplicity under
    whichever setting this returns and refuses the phase unless the occupancy
    column reduces consistently (module docstring, decision 3). A wrong origin
    gives wrong multiplicities and is refused, not returned.
    """
    text = " ".join(symbol.split())
    if not text:
        return text
    normalised = text[0].upper() + text[1:].lower()
    try:
        import gemmi
    except ImportError:  # pragma: no cover - gemmi is a hard dependency
        return normalised
    try:
        sg = gemmi.SpaceGroup(normalised)
    except Exception:
        return normalised
    # An R symbol and an origin-choice symbol are disjoint cases: gemmi reports
    # `ext` "H"/"R" for the former and "1"/"2" for the latter, never both.
    if sg.ext == "H" and cell is not None and _is_rhombohedral_metric(cell):
        try:
            gemmi.SpaceGroup(f"{normalised}:R")
        except Exception:
            return normalised
        return f"{normalised}:R"
    if sg.ext == "1":
        try:
            gemmi.SpaceGroup(f"{normalised}:2")
        except Exception:
            return normalised
        return f"{normalised}:2"
    return normalised


# ---------------------------------------------------------------- the line walk


def _strip(raw: str) -> str:
    """One line with its comments removed.

    Three markers, all real and all needed:

    * ``!`` opens a comment, and does so **inline** as well as at column 1 —
      ``61    !Number of refined parameters`` is a data line with a comment on
      it (``corpus file 2``:74), so cutting at ``!`` is what makes the
      count readable *and* what makes the header lines disappear.
    * ``<--`` annotates the space-group line
      (``P 42/m n m               <--Space group symbol``).
    * ``#`` annotates an atom line (``#color cyan`` on every site of one
      corpus file's phases).

    A line that is empty after the cut is a comment line and never reaches the
    walk. The risk this accepts is a phase *name* containing one of the three
    markers, which no file here does; the alternative — position-only comment
    detection — would lose the refined-parameter count.
    """
    for marker in ("!", "#", "<--"):
        index = raw.find(marker)
        if index >= 0:
            raw = raw[:index]
    return raw.strip()


@dataclass(frozen=True)
class _Line:
    number: int
    text: str
    #: The line as written, for the one field located by column: LINE 22's
    #: space-group symbol, "in the first 20 positions" (manual p. 95).
    raw: str = ""


class _Cursor:
    """A walk over the file's **data** lines, in order.

    Positional by construction, which is the answer to trap 2: the column names
    live in this module's tables and the file's ``!`` header comments are gone
    before the first ``take``. Every exhaustion and every field-count surprise
    raises :class:`FullProfPcrError` naming the file and the line, because a
    ``.pcr`` has no keyword a reader could resynchronise on — one wrong field
    count silently reinterprets everything after it.
    """

    def __init__(self, path: Path, lines: list) -> None:
        self.path = path
        self.lines = lines
        self.at = 0
        #: See :attr:`FullProfModel._unread`.
        self.unread: list[str] = []

    def _fail(self, what: str, detail: str, line: _Line | None = None) -> FullProfPcrError:
        where = f" line {line.number}" if line is not None else ""
        return FullProfPcrError(f"{self.path}:{where} {what}: {detail}")

    @property
    def exhausted(self) -> bool:
        return self.at >= len(self.lines)

    def peek(self) -> _Line | None:
        return None if self.exhausted else self.lines[self.at]

    def take(self, what: str) -> _Line:
        if self.exhausted:
            raise FullProfPcrError(
                f"{self.path}: the file ends where {what} was expected — "
                f"{len(self.lines)} data lines read. A .pcr is positional, so a "
                f"truncated file cannot be partially interpreted.")
        line = self.lines[self.at]
        self.at += 1
        return line

    def beyond(self, line: _Line, numbers: list, known: int, what: str) -> None:
        """Keep the numbers past the ``known`` columns of a line, to be named.

        A zero is the off state of every column a later FullProf added
        (:data:`_LATER_FIELDS`), so a line of zeros says nothing.
        """
        extra = [v for v in numbers[known:] if v]
        if extra:
            self.unread.append(f"{', '.join(f'{v:g}' for v in extra)} at the end of "
                               f"line {line.number} ({what})")

    def remaining(self) -> list:
        rest = self.lines[self.at:]
        self.at = len(self.lines)
        return rest

    def floats(self, what: str, *, at_least: int, skip: int = 0,
               leading: bool = False) -> tuple[_Line, list]:
        """The numbers of the next data line, and the line itself.

        ``skip`` drops leading non-numeric tokens (an atom's label and species).
        ``leading`` parses only the leading numeric *run* and stops at the first
        token that is not a number, which one block genuinely needs: FullProf
        writes ``0.0000000 0.0000000 0.0000000          Propagation Vector  1``
        (``corpus file 4``:130), where the trailing words carry no comment
        marker for :func:`_strip` to cut at.
        """
        line = self.take(what)
        tokens = line.text.split()[skip:]
        numbers: list[float] = []
        for token in tokens:
            try:
                numbers.append(float(token))
            except ValueError as exc:
                if leading:
                    break
                raise self._fail(
                    what, f"{token!r} is not a number in {line.text!r}", line) from exc
        if len(numbers) < at_least:
            raise self._fail(
                what, f"expected at least {at_least} numbers, found "
                      f"{len(numbers)} in {line.text!r}", line)
        return line, numbers

    def ints(self, what: str, *, expect: int) -> tuple[_Line, list]:
        """Exactly ``expect`` integers.

        Exact rather than "at least": these are the control lines, where an
        extra or a missing field shifts the meaning of every field after it, so
        a count surprise is refused instead of being read off the front.
        """
        # `at_least=0`, so a *narrow* line is reported by the exact-count
        # message below rather than by the generic one: the actionable fact is
        # which form the reader expects, not that it wanted more numbers.
        line, numbers = self.floats(what, at_least=0)
        if len(numbers) != expect:
            raise self._fail(
                what, f"expected {expect} fields, found {len(numbers)} in "
                      f"{line.text!r} — only the {expect}-field form is "
                      f"evidenced by any file this reader was written against",
                line)
        out = []
        for value in numbers:
            if not float(value).is_integer():
                raise self._fail(what, f"{value!r} is not an integer in "
                                       f"{line.text!r}", line)
            out.append(int(value))
        return line, out


def _row(names: tuple, values: list, codewords: list | None) -> dict:
    """Zip a value line and its codeword line onto positional names.

    A codeword column the line does not reach is ``None``, which
    :attr:`Value.vary` reports as "the column is absent" rather than as
    "held" — the tri-state kept honest at the one place it could collapse.
    """
    out: dict[str, Value] = {}
    for i, name in enumerate(names):
        if i >= len(values):
            break
        codeword = None
        if codewords is not None and i < len(codewords):
            codeword = codewords[i]
        out[name] = Value(value=values[i], codeword=codeword)
    return out


def _block(cur: _Cursor, names: tuple, what: str, *, trailing: int = 0
           ) -> tuple[dict, int | None]:
    """A value line, its codeword line, and an optional trailing model selector.

    ``trailing`` is the integer model code that ends the scale and width lines
    (``Strain-Model``, ``Size-Model``) and carries **no** codeword, which is why
    it is taken off the value line rather than being a column.

    That selector is an **integer** and is checked as one. The line as a whole
    cannot go through :meth:`_Cursor.ints` — every column before the selector is
    a genuine float — so the ``.is_integer()`` guard that :meth:`_Cursor.ints`
    applies to a control line is applied here to the one field that needs it.
    Casting through a bare ``int()`` would read a corrupted ``1.5`` as model 1,
    which selects a *different* strain or size broadening model without saying
    so; a model selector is a discrete choice and a truncated one is a wrong
    answer, not a rounded one.
    """
    line, values = cur.floats(what, at_least=len(names) + trailing)
    cur.beyond(line, values, len(names) + trailing, what)
    _, codewords = cur.floats(f"{what} codewords", at_least=1)
    model = None
    if trailing and len(values) > len(names):
        selector = values[len(names)]
        if not float(selector).is_integer():
            raise cur._fail(
                what, f"the trailing model selector is {selector!r}, and it "
                      f"names a discrete strain/size broadening model — a "
                      f"non-integer cannot be truncated into one",
                line)
        model = int(selector)
    return _row(names, values, codewords), model


def _read_background_coefficients(cur: _Cursor, model: FullProfModel) -> None:
    """A polynomial ``Nba``'s LINE 17: groups of six values and six codewords.

    Exactly six on each line, because the manual writes each as "(6 reals)" and
    a count surprise is the only sign a positional walk gets that it is on the
    wrong line.
    """
    nba = model.control["nba"]
    for n, group in enumerate(_BACKGROUND_LINES.get(nba, ())):
        what = (f"the Nba = {nba} background {group!r} line (group {n + 1} of "
                f"{len(_BACKGROUND_LINES[nba])})")
        lines = []
        for part in (what, f"{what}'s codewords"):
            line, numbers = cur.floats(part, at_least=0)
            if len(numbers) != 6:
                raise cur._fail(part, f"expected 6 numbers, found {len(numbers)} "
                                      f"in {line.text!r}", line)
            lines.append(numbers)
        values, codewords = lines
        model.background_coefficients.setdefault(group, ())
        model.background_coefficients[group] += tuple(
            Value(value=v, codeword=c) for v, c in zip(values, codewords,
                                                         strict=True))


# ------------------------------------------------------------------- the reader


#: ``! Current global Chi2 (Bragg contrib.) =      5.144`` — the converged χ²,
#: rewritten by FullProf on every cycle, so it is the answer and not a seed.
_CHI2 = re.compile(r"Current\s+global\s+Chi2[^=]*=\s*([-+0-9.eE]+)")

#: ``! Files => DAT-file: sample.dat,  PCR-file: another``
_FILES = re.compile(r"DAT-file:\s*([^,]+?)\s*,\s*PCR-file:\s*(\S+)")

#: ``!  Data for PHASE number:   1  ==> Current R_Bragg for Pattern#  1: 1.79``
#: The phase number here is trap 1 and is recorded for provenance only.
_PHASE_COMMENT = re.compile(
    r"Data\s+for\s+PHASE\s+number:\s*(\d+).*?R_Bragg[^:]*:\s*([-+0-9.eE]+)")

#: The pattern an R_Bragg comment is for: a multi-pattern file writes one per
#: phase per pattern (manual p. 87, ``Current R_Bragg for Pattern# n_pat``).
_COMMENT_PATTERN = re.compile(r"Pattern#\s*(\d+)")

#: A further pattern's R_Bragg for the phase named on the comment line above,
#: written as a comment line of its own:
#: ``!                     ==> Current R_Bragg for Pattern#  2:     5.12``.
#: Read in either spelling, since no FullProf-run multi-pattern file here
#: settles which one FullProf writes.
_PATTERN_BRAGG_CONTINUATION = re.compile(
    r"^\s*!\s*==>\s*Current\s+R_Bragg\s+for\s+Pattern#\s*(\d+)\s*:\s*"
    r"([-+0-9.eE]+)")


def _title_keyword(title: str) -> str | None:
    """Which of LINE 1's two reserved words opens *title*: ``"COMM"``,
    ``"TITL"`` or ``None`` (manual p. 66).

    A keyword is a whole word, the line's first whitespace-delimited token,
    because a free title may open with the same letters (``Comments on run 4``,
    ``Title: NiO, 2 K``) and a prefix match cut the first to ``ents on run 4``
    and refused the second as command mode. The two words differ in case
    because a wrong match costs them differently. ``COMM`` read where it was
    not meant drops four characters of a title, and #2189 pinned ``comm`` as
    the keyword, so it matches in any case. ``TITL`` read where it was not
    meant refuses the file, so it matches only as the manual spells it; a real
    command-mode file spelled otherwise still fails, at the control line. The
    sniff calls this too, so the two agree on what line 1 holds.
    """
    words = title.split(maxsplit=1)
    if not words:
        return None
    if words[0] == "TITL":
        return "TITL"
    if words[0].upper() == "COMM":
        return "COMM"
    return None


def read_fullprof_pcr(path: str | Path) -> FullProfModel:
    """Parse a ``.pcr``. Raises :class:`FullProfPcrError` naming file and line.

    Parameters
    ----------
    path
        The ``.pcr`` file, for constant-wavelength data. One with several patterns is
        read pattern by pattern.

    Notes
    -----
    Handles the single-pattern constant-wavelength layout completely, reads a
    constant-wavelength multi-pattern (``NPATT``) file pattern by pattern onto
    :attr:`FullProfModel.patterns`, and refuses everything else by name — see
    the module docstring for the exact boundary.
    """
    path = Path(path)
    try:
        raw_bytes = path.read_bytes()
    except OSError as exc:
        raise FullProfPcrError(f"{path}: cannot read: {exc}") from exc
    # `base.decode` is the seam `head()` already goes through, shared rather
    # than duplicated — the same reasoning the sibling `projects/topas.py`
    # reader uses where it has landed.
    raw, codec, _bom = decode(raw_bytes)
    if "\x00" in raw:
        # `io/CLAUDE.md`'s `xy` row: ASCII-range UTF-16 is valid UTF-8 with
        # interleaved NULs, so a surviving NUL means no byte-order mark said
        # which of LE and BE this is, and guessing is a repair a reader cannot
        # say it made.
        raise FullProfPcrError(
            f"{path}: not text this reader can decode — NUL bytes survive a "
            f"{codec} decode, which is what an ASCII-range UTF-16 export with "
            f"no byte-order mark looks like. Re-save it as UTF-8.")

    raw_lines = raw.split("\n")
    model = FullProfModel(path=str(path))

    # The comments are read *first* and separately, for provenance only: the
    # agreement factors and the file references live nowhere else, and the phase
    # index one of them states is trap 1. Nothing structural comes from here.
    r_braggs: list[tuple[int, float]] = []
    #: The ``Pattern# N`` each R_Bragg comment names, ``None`` where it names none.
    bragg_patterns: list[int | None] = []
    for text in raw_lines:
        if m := _CHI2.search(text):
            model.chi2 = float(m.group(1))
        if m := _FILES.search(text):
            model.data_file, model.pcr_name = m.group(1), m.group(2)
        if m := _PHASE_COMMENT.search(text):
            r_braggs.append((int(m.group(1)), float(m.group(2))))
            named = _COMMENT_PATTERN.search(text)
            bragg_patterns.append(int(named.group(1)) if named else None)
        elif r_braggs and (m := _PATTERN_BRAGG_CONTINUATION.search(text)):
            # A later pattern's R_Bragg for the same phase, on a line of its
            # own without the `Data for PHASE number` prefix: it carries the
            # phase number the comment above it states.
            r_braggs.append((r_braggs[-1][0], float(m.group(2))))
            bragg_patterns.append(int(m.group(1)))

    data = [_Line(number=i + 1, text=stripped, raw=raw_lines[i])
            for i, stripped in ((i, _strip(text)) for i, text in enumerate(raw_lines))
            if stripped]
    cur = _Cursor(path, data)

    # LINE 1 is "a title line, made of any 80 characters" (manual p. 66).
    # ``COMM`` at its start is a reserved keyword that only asks FullProf to
    # *rewrite* the file in the single-pattern form; a title without it is as
    # much a title, and with no ``NPATT`` line after it "the rest of the file
    # follows the same format as that of previous versions of FullProf for
    # single pattern refinement" (p. 66). ``TITL`` is the other reserved word,
    # the "command mode" the manual says is "not available yet".
    first = cur.take("the title line")
    # Which line is the title is the walk's answer (the first line left after
    # the cut), but its *text* is read as written: "any 80 characters" may hold
    # the `!` and `#` that `_strip` cuts at, and `NiO #2, 2 K` came back as
    # `NiO` (#2189's review, follow-up 3).
    title_line = first.raw.strip()
    keyword = _title_keyword(title_line)
    if keyword == "TITL":
        raise FullProfPcrError(
            f"{path}: line {first.number} is {title_line!r}, and a title line "
            f"opening with the word TITL is FullProf's reserved \"command mode\", which "
            f"its manual says is not available (LINE 1, p. 66). Only the "
            f"positional layout is read; put COMM, or no keyword, before the "
            f"title.")
    commented = keyword == "COMM"
    words = title_line.split(maxsplit=1)
    if commented:
        model.title = words[1] if len(words) > 1 else None
    else:
        model.title = title_line or None

    # The multi-pattern layout announces itself on the line after the title,
    # and it is a different grammar from here down: per-pattern control lines
    # that shed `Nph` (it moves to a line of its own), per-pattern background
    # and excluded regions, and one copy of every phase's profile block per
    # pattern. Each pattern is read as the single-pattern file it would be
    # (`_read_npatt`); see the module docstring's decision 2.
    if (nxt := cur.peek()) is not None and nxt.text.upper().startswith("NPATT"):
        _read_npatt(cur, path, model, cur.take("the NPATT line"), r_braggs,
                    bragg_patterns)
        _read_trailing(cur, path, model)
        _check_codewords(path, model)
        model._unread = cur.unread
        for view in model.patterns:
            view._unread = cur.unread
            # A limit belongs to the pattern whose codewords carry its number.
            view.parameter_limits = [lim for lim in model.parameter_limits
                                     if lim.number in view.parameter_numbers]
            view.control["nre"] = len(view.parameter_limits)
        return model

    try:
        _, control = cur.ints("the Job/Npr/Nph control line",
                              expect=len(_CONTROL_FIELDS))
    except FullProfPcrError as exc:
        if commented:
            raise
        # With no COMM, line 1 was read as a free title, so a file that is
        # not a .pcr at all reaches here rather than failing on its first
        # line; the refusal says which reading failed, not only the count.
        raise FullProfPcrError(
            f"{path}: line {first.number}, {title_line!r}, was read as the "
            f"title (a .pcr's first line, with or without COMM), and the line "
            f"after it is not the {len(_CONTROL_FIELDS)}-field control line: "
            f"this is not a FullProf control file, or its header was edited "
            f"away. {exc}") from exc
    model.control = dict(zip(_CONTROL_FIELDS, control, strict=True))

    _check_control(path, model)

    _, output = cur.ints("the Ipr/Ppl output-control line",
                         expect=len(_OUTPUT_FIELDS))
    model.output = dict(zip(_OUTPUT_FIELDS, output, strict=True))

    _read_lambda_line(cur, path, model)
    line, cycles = cur.floats("the NCY/Eps/Thmin line", at_least=len(_CYCLE_FIELDS))
    cur.beyond(line, cycles, len(_CYCLE_FIELDS), "the NCY/Eps/Thmin line")
    model.cycles = dict(zip(_CYCLE_FIELDS, cycles[:len(_CYCLE_FIELDS)],
                            strict=True))

    _read_points(cur, path, model)

    _read_user_scatterers(cur, path, model)

    model.refined_parameter_count = _read_count(cur, path)

    _read_zero_line(cur, path, model)
    _read_background_coefficients(cur, model)

    for index in range(1, model.control["nph"] + 1):
        model.phases.append(_read_phase(cur, path, index))
    if len(model.phases) != model.control["nph"]:  # pragma: no cover
        raise FullProfPcrError(
            f"{path}: parsed {len(model.phases)} phases from a declared "
            f"Nph = {model.control['nph']}")
    # A `Typ` naming a LINE-12 `NAM` scatters with that line's b, which is the
    # isotope `_read_user_scatterers` resolved; `species_raw` keeps the token.
    for ph in model.nuclear_phases:
        for atom in ph.atoms:
            if (user := model.user_scatterers.get(atom.species_raw.upper())):
                atom.species = user[1]

    # Trap 1, recorded rather than trusted: the R_Bragg comments are attached in
    # *file order*, and the index each one claims is kept beside it so a consumer
    # can see the disagreement instead of inheriting it.
    #
    # The count is asserted before the zip, the way the `Nph`/parsed-phase count
    # above is. `strict=False` here would *truncate* on a mismatch, which is the
    # one failure this attachment cannot afford: the comments are matched by file
    # order, so a file carrying four comments for three phases would attach the
    # first three — silently giving phase 3 the R_Bragg of some other phase. An
    # agreement factor reported against the wrong phase is worse than none, and
    # the whole point of "recorded rather than trusted" is that the disagreement
    # is *visible*. Zero comments is not a mismatch: a `.pcr` that has never been
    # run through FullProf carries no `R_Bragg` at all, and there is then nothing
    # to misattribute.
    if r_braggs:
        if len(r_braggs) != len(model.phases):
            raise FullProfPcrError(
                f"{path}: {len(r_braggs)} '! Data for PHASE number: N ... "
                f"R_Bragg' comments for {len(model.phases)} phases. They are "
                f"attached by file order, so an unequal count would report an "
                f"agreement factor against the wrong phase. The comment's own "
                f"phase number is trap 1 and cannot be used to re-key them — the "
                f"third block of one real file is labelled "
                f"'PHASE number: 1'.")
        for phase, (labelled, r_bragg) in zip(model.phases, r_braggs,
                                              strict=True):
            phase.labelled_index, phase.r_bragg = labelled, r_bragg

    _read_trailing(cur, path, model)
    _check_codewords(path, model)
    model._unread = cur.unread
    return model


def _read_lambda_line(cur: _Cursor, path, model: FullProfModel) -> None:
    """LINE 8: the wavelengths and the instrument terms beside them."""
    lambda_line, pattern = cur.floats("the Lambda1/Lambda2 line",
                                      at_least=len(_PATTERN_FIELDS) - 1)
    model.pattern = dict(zip(_PATTERN_FIELDS, pattern[:len(_PATTERN_FIELDS)]))
    cur.beyond(lambda_line, pattern, len(_PATTERN_FIELDS), "the Lambda1/Lambda2 line")
    if model.pattern["ratio"] < 0:
        raise FullProfPcrError(
            f"{path}: line {lambda_line.number}: Ratio = "
            f"{model.pattern['ratio']!r}. A negative ratio adds a U2/V2/W2 line "
            f"for the second wavelength to every phase (LINE 32, manual p. 109), "
            f"and rietx's emission lines share one Caglioti U/V/W.")


def _read_count(cur: _Cursor, path) -> int:
    """LINE 13: the refined-parameter count the file declares (trap 4)."""
    count_line, counts = cur.floats("the refined-parameter count", at_least=1)
    if not float(counts[0]).is_integer():
        raise FullProfPcrError(
            f"{path}: line {count_line.number}: refined-parameter count "
            f"{counts[0]!r} is not an integer")
    return int(counts[0])


def _check_codewords(path, model: FullProfModel) -> None:
    """Decode every codeword, and refuse a limit on a parameter none refines."""
    # Decode every codeword now rather than lazily. A garbled one — a truncated
    # `601.0` reading as `6` — decodes to parameter 0, which is not a number any
    # FullProf run writes; refusing it here means the refusal names the *file*,
    # which `io/CLAUDE.md` requires, instead of surfacing from whatever consumer
    # first touched `Value.code`.
    try:
        numbers = model.parameter_numbers
    except FullProfPcrError as exc:
        raise FullProfPcrError(f"{path}: {exc}") from exc
    # A limit on a parameter no codeword refines limits nothing, and is the
    # signature of a line read in the wrong place (`_parameter_limit`).
    unrefined = [lim for lim in model.parameter_limits
                 if lim.number not in numbers]
    if unrefined:
        raise FullProfPcrError(
            f"{path}: Nre limit(s) on parameter "
            f"{', '.join(str(lim.number) for lim in unrefined)}, which no "
            f"codeword in the file refines — a limit names a parameter by the "
            f"number its codewords carry (manual p. 126), so these lines are "
            f"not limits on this refinement")


def _check_control(path, model: FullProfModel) -> None:
    """Refuse a control line this reader cannot follow, by field name.

    One pattern's merged control line in a multi-pattern file meets the same
    checks, with ``path`` naming the pattern.
    """
    job = model.control["job"]
    if job not in (0, 1):
        # The manual's LINE 4 (p. 69): 2 and 3 are FullProf's *pattern
        # calculation* modes for X-rays and constant-wavelength neutrons, -3
        # for time of flight. -2 is not in it.
        kind = {-1: "neutron time-of-flight",
                2: "pattern calculation, X-ray",
                3: "pattern calculation, neutron constant wavelength",
                -3: "pattern calculation, neutron time-of-flight"}
        named = kind.get(job, "a job this reader does not know")
        raise FullProfPcrError(
            f"{path}: Job = {job} ({named}). rietx models "
            f"constant-wavelength diffraction only: a TOF pattern's abscissa is "
            f"microseconds, and its whole profile block is Sig-2/Sig-1/Sig-0 and "
            f"alpha0/beta0/alpha1 in place of Caglioti U/V/W. Job 0 (X-ray) and "
            f"Job 1 (neutron CW) are read.")
    for name, why in _MUST_BE_ZERO.items():
        if model.control[name] != 0:
            raise FullProfPcrError(
                f"{path}: control-line field {name.capitalize()} = "
                f"{model.control[name]}, and this reader only handles 0, because "
                f"{why}. No file it was written against states a non-zero value, "
                f"so reading on would be a guess at the layout.")
    for name, defined in _DEFINED_VALUES.items():
        if model.control[name] not in defined:
            raise FullProfPcrError(
                f"{path}: control-line field {name.capitalize()} = "
                f"{model.control[name]}, and the FullProf manual defines "
                f"{', '.join(map(str, defined))} only, so what this value does to "
                f"the file's layout or model is not stated anywhere")
    # A negative count is not "none of them": `range(-1)` is empty, so an
    # excluded-region block declared negative would leave its lines to be
    # reinterpreted by whatever reads next. Refused rather than clamped.
    for name, what in (("nex", "an excluded-region count"),
                       ("nre", "a parameter-limit count")):
        if model.control[name] < 0:
            raise FullProfPcrError(
                f"{path}: {name.capitalize()} = {model.control[name]} — {what} "
                f"cannot be negative")
    if model.control["nph"] < 1:
        raise FullProfPcrError(
            f"{path}: Nph = {model.control['nph']} — a .pcr with no phase states "
            f"no model to read")
    nba = model.control["nba"]
    if nba not in _BACKGROUND_LINES and nba < 2:
        raise FullProfPcrError(
            f"{path}: Nba = {nba}. "
            + (f"It selects a background read from a companion CODFIL.bac file "
               f"({'refined as four polynomial coefficients over it' if nba == 1 else 'smoothed by a Fourier filter'}, "
               f"manual pp. 69-70), and the model this reader would return "
               f"lacks that file's points."
               if nba in (1, -2) else
               "Nba >= 2 interpolated points, the analytic forms 0, -1, -3, -4 "
               "and -5, and 1 and -2 (a companion background file) are what the "
               "FullProf manual and release notes define. Below -5 the manual's "
               "'cubic splines' (p. 69) and the -5 Chebyshev series of the "
               "2011 notes cannot both hold, and no file here settles which."))
    model.background_kind = _background_kind(nba)


def _read_points(cur: _Cursor, path, model: FullProfModel) -> None:
    """LINE 10 and LINE 11: the background points, then the excluded regions."""
    nba = model.control["nba"]
    # The background points carry their codeword *inline* as the third column,
    # unlike the atom and profile blocks. Read as `Nba` lines exactly, and the
    # count is the invariant rather than something the loop is trusted for: a
    # dropped point moves the interpolated background under every peak it spans.
    points = nba if nba >= 2 else 0
    for i in range(points):
        what = f"background point {i + 1} of {points}"
        line, numbers = cur.floats(what, at_least=2)
        cur.beyond(line, numbers, 3, what)
        codeword = numbers[2] if len(numbers) > 2 else None
        model.background.append(
            (numbers[0], Value(value=numbers[1], codeword=codeword)))
    if len(model.background) != points:  # pragma: no cover - the loop is exact
        raise FullProfPcrError(
            f"{path}: parsed {len(model.background)} background points from a "
            f"declared Nba = {nba}")

    for i in range(model.control["nex"]):
        what = f"excluded region {i + 1} of {model.control['nex']}"
        line, numbers = cur.floats(what, at_least=2)
        cur.beyond(line, numbers, 2, what)
        model.excluded_regions.append((numbers[0], numbers[1]))


def _read_zero_line(cur: _Cursor, path, model: FullProfModel) -> None:
    """LINE 14: zero shift, SyCos, SySin and the λ slot, each with its codeword."""
    # Value and codeword interleaved on one line: zero, SyCos, SySin, Lambda.
    zero_line, zero = cur.floats("the Zero/SyCos/SySin/Lambda line", at_least=8)
    model.zero_shift = {
        name: Value(value=zero[2 * i], codeword=zero[2 * i + 1])
        for i, name in enumerate(_ZERO_FIELDS)}
    if len(zero) > 8 and zero[8] != 0:
        raise FullProfPcrError(
            f"{path}: line {zero_line.number}: MORE = {zero[8]!r} on the "
            f"zero-shift line, which adds instrument lines whose position no "
            f"file here establishes")
    cur.beyond(zero_line, zero, 9, "the Zero/SyCos/SySin/Lambda line")


def _int_fields(cur: _Cursor, line: _Line, what: str, numbers: list) -> list:
    """*numbers* as integers, or a refusal naming the line (``_Cursor.ints``)."""
    for value in numbers:
        if not float(value).is_integer():
            raise cur._fail(what, f"{value!r} is not an integer in "
                                  f"{line.text!r}", line)
    return [int(v) for v in numbers]


def _later_fields_zero(label: str, line: _Line, own: dict, names: tuple,
                       where: str) -> None:
    """Refuse a field of :data:`_LATER_FIELDS` on *where* that is not off,
    naming what it does and the edit that lets the file be read."""
    for name in names:
        if own.get(name, 0) != 0:
            spelled, does, fix = _LATER_FIELDS[name]
            raise FullProfPcrError(
                f"{label}: line {line.number}: {spelled} = {own[name]!r} on "
                f"{where}, which {does}. Only {spelled} = 0 is read. {fix}.")


def _read_more(cur: _Cursor, where: str, index: int, *, single: bool) -> dict:
    """LINE 19-1, the optional codes a phase with ``More`` other than 0 states.

    Exact counts, one per FullProf generation (:data:`_MORE_EXTRA`,
    :data:`_SINGLE_MORE_EXTRA`), because the line is positional and an extra
    field is one whose meaning nothing here knows.
    """
    base, extra = ((_SINGLE_MORE_FIELDS, _SINGLE_MORE_EXTRA) if single
                   else (_MORE_FIELDS, _MORE_EXTRA))
    names = base + extra
    what = f"phase {index}'s Jvi/Jdi/Hel/Sol line (LINE 19-1, read because More is not 0)"
    line, numbers = cur.floats(what, at_least=0)
    if not len(base) <= len(numbers) <= len(names):
        raise cur._fail(
            what, f"expected {len(base)} fields (the manual's LINE 19-1), or up "
                  f"to {len(names)} (a later FullProf's, adding "
                  f"{', '.join(_LATER_FIELDS[name][0] for name in extra)}), "
                  f"found {len(numbers)} in {line.text!r}", line)
    row: dict = {}
    for name, value in zip(names, numbers):
        if name in ("brind", "rmua", "rmub", "rmuc"):
            row[name] = value
        else:
            [row[name]] = _int_fields(cur, line, what, [value])
    for name, (spelled, does, fix) in _MORE_OFF.items():
        if row[name] != 0:
            raise FullProfPcrError(
                f"{where}: line {line.number}: {spelled} = {row[name]} on LINE "
                f"19-1, which {does}. Only {spelled} = 0 is read. {fix}.")
    _later_fields_zero(where, line, row, extra, "LINE 19-1")
    for name, spelled, known in (("jvi", "Jvi", _JVI_VALUES),
                                 ("jdi", "Jdi", _JDI_VALUES)):
        if row[name] not in known:
            raise FullProfPcrError(
                f"{where}: line {line.number}: {spelled} = {row[name]} on LINE "
                f"19-1. The field chooses files FullProf writes beside the "
                f"refinement, and this value is not one of "
                f"{', '.join(map(str, known))}, the ones known to add no line "
                f"this reader cannot place. Remove any line it adds and set it "
                f"to 0: it changes nothing the refinement computes.")
    return row


def _read_distance_output(cur: _Cursor, where: str, index: int) -> dict:
    """LINES 20 to 21-2, read where ``Jdi`` is 3 or 4 (manual p. 94).

    ``DIS_MAX ANG_MAX BVS``, and where the third word is ``BVS`` the counts and
    tolerance, then one line of cation and one of anion names. All of it asks
    for printed output. It is read so the walk stays in step, and kept on
    :attr:`FullProfPhase.distance_output`.
    """
    what = f"phase {index}'s distance and angle output line (LINE 20, read because Jdi is 3 or 4)"
    line = cur.take(what)
    tokens = line.text.split()
    numbers = _leading_numbers(tokens[:2])
    if len(numbers) != 2 or len(tokens) > 3:
        raise cur._fail(what, f"expected two distances and an optional word "
                              f"(BVS for bond-valence sums), found "
                              f"{line.text!r}", line)
    out: dict = {"dis_max": numbers[0], "ang_max": numbers[1],
                 "bvs": len(tokens) == 3 and tokens[2].upper() == "BVS"}
    if not out["bvs"]:
        if len(tokens) == 3 and tokens[2] != "0":
            raise cur._fail(what, f"the third word is BVS, for bond-valence "
                                  f"sums, or 0; found {tokens[2]!r}", line)
        return out
    what = f"phase {index}'s N_cations/N_anions/Tolerance line (LINE 21)"
    line, numbers = cur.floats(what, at_least=0)
    if len(numbers) != 3:
        raise cur._fail(what, f"expected 3 numbers, found {len(numbers)} in "
                              f"{line.text!r}", line)
    counts = _int_fields(cur, line, what, numbers[:2])
    out.update(n_cations=counts[0], n_anions=counts[1], tolerance=numbers[2])
    for name, count, part in (("cations", counts[0], "LINE 21-1"),
                              ("anions", counts[1], "LINE 21-2")):
        what = f"phase {index}'s {name} line ({part})"
        line = cur.take(what)
        words = tuple(line.text.split())
        if len(words) != count:
            raise cur._fail(what, f"expected {count} names, as LINE 21 "
                                  f"declares, found {len(words)} in "
                                  f"{line.text!r}", line)
        out[name] = words
    return out


def _leading_numbers(tokens: list) -> list[float]:
    """The numbers *tokens* opens with, up to the first that is not one."""
    numbers: list[float] = []
    for token in tokens:
        try:
            numbers.append(float(token))
        except ValueError:
            break
    return numbers


def _read_npatt(cur: _Cursor, path: Path, model: FullProfModel,
                npatt_line: _Line, r_braggs: list, bragg_patterns: list) -> None:
    """The multi-pattern layout: ``NPATT`` patterns sharing one set of phases.

    Each pattern is read as the single-pattern file it would be, onto
    :attr:`FullProfModel.patterns`: its half of each split line is merged with
    the common half into the single-pattern table, and the result meets every
    check a single-pattern file meets, the refusal naming the pattern. The
    order is the manual's (pp. 65-110): the lines of one pattern loop
    (``NPATT_Lines``) are written pattern by pattern, and the background points
    and excluded regions (LINES 10-11), the user scatterers (LINE 12) and the
    zero line with its background coefficients (LINES 14-17) are each written
    "for each pattern, in the order they are given in LINE 5". The public PbSO4
    file named at :data:`_COMMON_CONTROL_FIELDS` agrees at every line.
    """
    # The leading numeric run only: FullProf writes an unmarked comment after
    # the flags, ``<- Flags for patterns (1:refined, 0: excluded)``
    # (corpus file 5:3), which `_strip` has no marker to cut at.
    numbers = _leading_numbers(npatt_line.text.split()[1:])
    if (not numbers or not all(float(x).is_integer() for x in numbers)
            or numbers[0] < 1):
        raise FullProfPcrError(
            f"{path}: line {npatt_line.number}: {npatt_line.text!r} — the NPATT "
            f"line is the keyword and the number of patterns, at least 1 "
            f"(LINE 2, manual p. 66)")
    n = int(numbers[0])
    flags = tuple(int(x) for x in numbers[1:])
    if flags:
        if len(flags) != n or any(f != 1 for f in flags):
            raise FullProfPcrError(
                f"{path}: line {npatt_line.number}: {npatt_line.text!r}. After "
                f"the count comes one flag per pattern, 1 for refined and 0 for "
                f"excluded; {n} flags, each 1, are read, or none at all. Set "
                f"every flag to 1 if each pattern's lines are all in the file, "
                f"or remove an excluded pattern: its lines, and its place in "
                f"the count, the flags, W_PAT and JCONTR.")
        model.pattern_flags = flags
    label = [f"{path} (pattern {k + 1} of NPATT {n})" for k in range(n)]

    if (nxt := cur.peek()) is not None and nxt.text.split()[0].upper() == "W_PAT":
        line = cur.take("the W_PAT line")
        weights = _leading_numbers(line.text.split()[1:])
        if len(weights) != n or not all(math.isfinite(w) and w > 0
                                        for w in weights):
            raise FullProfPcrError(
                f"{path}: line {line.number}: {line.text!r} — W_PAT is one "
                f"weight per pattern, {n} here, and FullProf normalises them "
                f"to sum to 1 (LINE 3, manual p. 66), so each must be a "
                f"positive number")
        model.pattern_weights = tuple(weights)

    _, common = cur.ints("the common Nph/Dum/Ias control line (LINE 4)",
                         expect=len(_COMMON_CONTROL_FIELDS))
    model.control = dict(zip(_COMMON_CONTROL_FIELDS, common, strict=True))
    views = [FullProfModel(path=model.path, title=model.title, chi2=model.chi2,
                           pcr_name=model.pcr_name) for _ in range(n)]
    for k, view in enumerate(views):
        what = f"pattern {k + 1}'s Job/Npr/Nba control line (LINE 4n)"
        line, numbers = cur.floats(what, at_least=0)
        short, long = (len(_PATTERN_CONTROL_FIELDS),
                       len(_PATTERN_CONTROL_FIELDS) + len(_PATTERN_CONTROL_EXTRA))
        if not short <= len(numbers) <= long:
            raise cur._fail(
                what, f"expected {short} fields (the manual's LINE 4n), or up "
                      f"to {long} (a later FullProf's, adding Anm and Int), "
                      f"found {len(numbers)} in {line.text!r}", line)
        own = dict(zip(_PATTERN_CONTROL_FIELDS + _PATTERN_CONTROL_EXTRA,
                       _int_fields(cur, line, what, numbers)))
        _later_fields_zero(label[k], line, own, _PATTERN_CONTROL_EXTRA,
                           "the pattern's control line")
        merged = {**model.control, **own}
        view.control = {name: merged[name] for name in _CONTROL_FIELDS}
        _check_control(label[k], view)

    for k, view in enumerate(views):
        view.data_file = cur.take(f"pattern {k + 1}'s data file name (LINE 5)").text

    _, out_common = cur.ints("the common Mat/Pcr output line (LINE 7)",
                             expect=len(_COMMON_OUTPUT_FIELDS))
    model.output = dict(zip(_COMMON_OUTPUT_FIELDS, out_common, strict=True))
    for k, view in enumerate(views):
        _, own = cur.ints(f"pattern {k + 1}'s Ipr/Ppl output line (LINE 7n)",
                          expect=len(_PATTERN_OUTPUT_FIELDS))
        merged = {**model.output,
                  **dict(zip(_PATTERN_OUTPUT_FIELDS, own, strict=True))}
        view.output = {name: merged[name] for name in _OUTPUT_FIELDS}

    for k, view in enumerate(views):
        _read_lambda_line(cur, label[k], view)

    line, cycles = cur.floats("the common NCY/Eps line (LINE 9)",
                              at_least=len(_COMMON_CYCLE_FIELDS))
    cur.beyond(line, cycles, len(_COMMON_CYCLE_FIELDS), "the NCY/Eps line")
    model.cycles = dict(zip(_COMMON_CYCLE_FIELDS,
                            cycles[:len(_COMMON_CYCLE_FIELDS)], strict=True))
    for k, view in enumerate(views):
        what = f"pattern {k + 1}'s Thmin/Step/Thmax line (LINE 9n)"
        line, span = cur.floats(what, at_least=len(_PATTERN_CYCLE_FIELDS))
        cur.beyond(line, span, len(_PATTERN_CYCLE_FIELDS), what)
        view.cycles = {**model.cycles, **dict(zip(
            _PATTERN_CYCLE_FIELDS, span[:len(_PATTERN_CYCLE_FIELDS)], strict=True))}

    for k, view in enumerate(views):
        _read_points(cur, label[k], view)
    for k, view in enumerate(views):
        _read_user_scatterers(cur, label[k], view)

    count = _read_count(cur, path)
    model.refined_parameter_count = count
    for k, view in enumerate(views):
        view.refined_parameter_count = count
        _read_zero_line(cur, label[k], view)
        _read_background_coefficients(cur, view)

    for index in range(1, model.control["nph"] + 1):
        _read_npatt_phase(cur, path, index, views)
    # The specimen has one isotope, so the one a neutron pattern's LINE 12
    # names is the X-ray patterns' too, whose LINE 12 cannot name one and whose
    # form factor is the element's. Another neutron pattern keeps its own LINE
    # 12: FullProf runs a bare LI7 there at natural abundance.
    named = {nam: user for view in views
             for nam, user in view.user_scatterers.items()}
    for view in views:
        # The view is the single-pattern file this pattern would be, which
        # declares the phases it holds: those whose JCONTR names it.
        view.control["nph"] = len(view.phases)
        isotopes = view.user_scatterers if view.job == 1 else named
        for ph in view.nuclear_phases:
            for atom in ph.atoms:
                if (user := isotopes.get(atom.species_raw.upper())):
                    atom.species = user[1]

    # One R_Bragg comment per phase per pattern, each naming its pattern; they
    # attach by file order within a pattern, as a single-pattern file's do.
    if r_braggs:
        if None in bragg_patterns:
            raise FullProfPcrError(
                f"{path}: an R_Bragg comment names no pattern, and a "
                f"multi-pattern file states one per phase per pattern ('... "
                f"R_Bragg for Pattern# N', manual p. 87), so it cannot be "
                f"attached to a pattern")
        for k, view in enumerate(views):
            mine = [rb for rb, p in zip(r_braggs, bragg_patterns, strict=True)
                    if p == k + 1]
            if mine and len(mine) != len(view.phases):
                raise FullProfPcrError(
                    f"{label[k]}: {len(mine)} R_Bragg comments for the "
                    f"{len(view.phases)} phases that contribute to it. They "
                    f"attach by file order, so an unequal count would report an "
                    f"agreement factor against the wrong phase.")
            for phase, (labelled, r_bragg) in zip(view.phases, mine):
                phase.labelled_index, phase.r_bragg = labelled, r_bragg
    model.patterns = views


def _read_npatt_phase(cur: _Cursor, path: Path, index: int, views: list) -> None:
    """One phase of a multi-pattern file, onto each pattern it contributes to.

    LINE 19's shared fields, ``JCONTR`` (LINE 19-2), then LINE 19-3n and 19-4n
    for each pattern with ``JCONTR = 1``; the space group and atoms once; then
    one profile block per contributing pattern, in pattern order (manual
    pp. 87-89). Each pattern's view gets its own copy of the phase, its control
    line merged into the single-pattern table and checked as one.
    """
    n = len(views)
    name = cur.take(f"the name of phase {index}").text
    where = f"{path}: phase {index} ({name!r})"
    what = f"phase {index} ({name}) control line (LINE 19)"
    control_line, numbers = cur.floats(what, at_least=0)
    if len(numbers) != len(_MULTI_PHASE_FIELDS):
        raise cur._fail(
            what, f"expected {len(_MULTI_PHASE_FIELDS)} fields (Nat Dis Ang Jbt "
                  f"Isy Str Furth ATZ Nvk More), found {len(numbers)} in "
                  f"{control_line.text!r}", control_line)
    shared = dict(zip(_MULTI_PHASE_FIELDS, numbers, strict=True))
    for name_ in ("jbt", "nvk", "more"):
        if not float(shared[name_]).is_integer():
            raise cur._fail(what, f"{shared[name_]!r} is not an integer in "
                                  f"{control_line.text!r}", control_line)
    if int(shared["jbt"]) != 0:
        raise FullProfPcrError(
            f"{where}: Jbt = {int(shared['jbt'])} in a multi-pattern file. Only "
            f"nuclear phases (Jbt 0) are read in the NPATT layout: the file this "
            f"layout was checked against has no other kind, so where such a "
            f"phase's own lines sit among the per-pattern blocks is not "
            f"established here.")
    if int(shared["nvk"]) != 0:
        raise FullProfPcrError(
            f"{where}: Nvk = {int(shared['nvk'])}, which adds "
            f"{abs(int(shared['nvk']))} propagation vector(s), two lines each. "
            f"They are not read in the NPATT layout. Remove those lines and set "
            f"Nvk to 0 to read the phase without them.")
    options = (_read_more(cur, where, index, single=False)
               if int(shared["more"]) != 0 else {})
    _, jcontr = cur.ints(f"phase {index} ({name}) pattern contributions "
                         f"(JCONTR, LINE 19-2)", expect=n)
    if any(j not in (0, 1) for j in jcontr) or not any(jcontr):
        raise FullProfPcrError(
            f"{where}: JCONTR = {' '.join(map(str, jcontr))}. Each is 1 where the "
            f"phase contributes to that pattern and 0 where it does not "
            f"(manual p. 89), and a phase contributing to no pattern is the "
            f"integrated-intensity form (Cry ≠ 0), not a powder phase.")
    merged: dict[int, dict] = {}
    for k in range(n):
        if not jcontr[k]:
            continue
        what = f"phase {index} pattern {k + 1}'s Irf/Npr/Jtyp line (LINE 19-3n)"
        line, numbers = cur.floats(what, at_least=0)
        short, long = (len(_PHASE_PATTERN_FIELDS),
                       len(_PHASE_PATTERN_FIELDS) + len(_PHASE_PATTERN_EXTRA))
        if len(numbers) not in (short, long):
            raise cur._fail(
                what, f"expected {short} fields (the manual's LINE 19-3) or "
                      f"{long} (a later FullProf's, with Nsp_Ref and Ph_Shift), "
                      f"found {len(numbers)} in {line.text!r}", line)
        own = dict(zip(_PHASE_PATTERN_FIELDS + _PHASE_PATTERN_EXTRA,
                       _int_fields(cur, line, what, numbers)))
        _later_fields_zero(f"{where}, pattern {k + 1}", line, own,
                           _PHASE_PATTERN_EXTRA, "the phase's per-pattern line")
        what = (f"phase {index} pattern {k + 1}'s Pr1/Pr2/Pr3/Brind line "
                f"(LINE 19-4n)")
        line, numbers = cur.floats(what, at_least=0)
        if len(numbers) != len(_PHASE_ORIENTATION_FIELDS):
            raise cur._fail(
                what, f"expected {len(_PHASE_ORIENTATION_FIELDS)} numbers (Pr1 "
                      f"Pr2 Pr3 Brind Rmua Rmub Rmuc), found {len(numbers)} in "
                      f"{line.text!r}", line)
        # Brind, the Brindley coefficient, is read at any value: it enters only
        # the weight fractions, never the calculated pattern (manual p. 89),
        # so a value other than 1 is refused at build (`_brindley`), where the
        # file's other numbers stay readable (design decision 1).
        orientation = dict(zip(_PHASE_ORIENTATION_FIELDS, numbers, strict=True))
        merged[k] = {**shared, **options, **own, **orientation}

    def control_for(k: int) -> dict:
        row = {name_: merged[k][name_] for name_ in _PHASE_FIELDS}
        # Recorded beside the single-pattern fields: LINE 19-1's options, and
        # Jtyp and Rmua-Rmuc, which act only on an integrated-intensity list
        # (Irf = 4, refused).
        row.update({name_: merged[k][name_] for name_ in merged[k]
                    if name_ not in row})
        return row

    first = min(merged)
    phase = FullProfPhase(index=index, name=name, control=control_for(first),
                          contributes=tuple(jcontr))
    for k in merged:
        _check_phase_control(
            dataclasses.replace(phase, control=control_for(k)),
            f"{where}, pattern {k + 1}", control_line)
    if options.get("jdi") in (3, 4):
        phase.distance_output = _read_distance_output(cur, where, index)
    _read_phase_sites(cur, phase, where, index)
    for k in sorted(merged):
        view_phase = dataclasses.replace(
            phase, control=control_for(k), atoms=copy.deepcopy(phase.atoms),
            distance_output=dict(phase.distance_output), profile={}, cell={})
        _read_phase_profile(cur, view_phase, f"{where}, pattern {k + 1}", index)
        views[k].phases.append(view_phase)


def _read_phase(cur: _Cursor, path: Path, index: int) -> FullProfPhase:
    """One phase block, walked positionally.

    The order is the file's and every count is asserted: name, control line,
    space group, the magnetic symmetry sub-block where ``Isy < 0``, ``Nat``
    atoms, four profile blocks, then ``Nvk`` propagation vectors. There is no
    keyword to resynchronise on, so a surprise anywhere here is a refusal.
    """
    name_line = cur.take(f"the name of phase {index}")
    phase = FullProfPhase(index=index, name=name_line.text)

    control_line, control = cur.floats(
        f"phase {index} ({phase.name}) control line", at_least=len(_PHASE_FIELDS))
    phase.control = dict(zip(_PHASE_FIELDS, control[:len(_PHASE_FIELDS)],
                             strict=True))
    cur.beyond(control_line, control, len(_PHASE_FIELDS),
               f"phase {index}'s control line")
    where = f"{path}: phase {index} ({phase.name!r})"
    _check_phase_control(phase, where, control_line)
    if int(phase.control["more"]) != 0:
        phase.control.update(_read_more(cur, where, index, single=True))
        if phase.control["jdi"] in (3, 4):
            phase.distance_output = _read_distance_output(cur, where, index)
    _read_phase_sites(cur, phase, where, index)
    _read_phase_profile(cur, phase, where, index)

    # Nvk propagation vectors, one value line and one codeword line each,
    # positioned after the Pref/Asy block. Evidenced by exactly one file
    # (`corpus file 4`:129-131, Nvk = 1) whose phase happens to be the last,
    # so the *position* rests on one observation and is said to.
    for i in range(phase.nvk):
        _, k = cur.floats(f"phase {index} propagation vector {i + 1}",
                          at_least=3, leading=True)
        _, codes = cur.floats(
            f"phase {index} propagation vector {i + 1} codewords", at_least=3,
            leading=True)
        phase.propagation_vectors.append(
            (tuple(k[:3]), tuple(Value(value=k[j], codeword=codes[j])
                                 for j in range(3))))
    return phase


def _check_phase_control(phase: FullProfPhase, where: str,
                         control_line: _Line) -> None:
    """Refuse a phase control line this reader cannot follow, by field name."""
    # Every field below that is read through `int()` is checked to *be* one
    # first — the guard `_Cursor.ints` gives a control line, applied field by
    # field because `ATZ` and `Pr1..Pr3` on this same line are genuine floats.
    for name in _PHASE_INTEGER_FIELDS:
        if not float(phase.control[name]).is_integer():
            raise FullProfPcrError(
                f"{where}: line {control_line.number}: the phase control line "
                f"states {name.capitalize()} = {phase.control[name]!r}, and it "
                f"is a count or a grammar selector rather than a quantity. "
                f"Truncating it would read a different phase block from the one "
                f"written — and a .pcr is positional, so that desynchronises "
                f"every line after this one.")

    jbt = phase.jbt
    if jbt not in (0, 1, -1, 10, -10):
        raise FullProfPcrError(
            f"{where}: Jbt = {jbt}. Only Jbt 0 (nuclear), Jbt ±1 (magnetic, "
            f"the moment in components or in spherical form) and Jbt ±10 "
            f"(nuclear and magnetic in one phase) are read here; the others "
            f"select Le Bail intensity extraction, a rigid-body or a "
            f"form-factor phase, each of which changes the atom block's own "
            f"layout. In "
            f"particular the **Fourier-component** magnetic forms — a phase "
            f"whose moments are stated as amplitudes per propagation vector "
            f"rather than as one moment per site — are outside rietx's "
            f"magnetic model whatever their Jbt: WP-1327 carries a single "
            f"commensurate moment per site, and a (3+d)-dimensional "
            f"modulation has no shape here (the same fence "
            f"`rietx.Structure.from_cif` states by name for a magCIF's "
            f"_atom_site_moment_Fourier loop). Which Jbt selects which of "
            f"those layouts is **not** something this reader claims to know: "
            f"no file it was written against states one, and guessing would "
            f"desynchronise every line after this — a .pcr is positional.")
    # `Ang` when Jbt = 0, `Mom` when Jbt = 1 — one column, two header words
    # (trap 2). A nuclear phase's non-zero `Ang` opens an angle-restraint block
    # whose position nothing here establishes; a magnetic phase's `Mom` is the
    # declared soft-moment-constraint count and adds no line to *this* block.
    ang_or_mom = int(phase.control["ang_or_mom"])
    for name, why in (
            ("dis", "distance-restraint lines follow it"),
            ("furth", "further-parameter lines follow it")):
        if int(phase.control[name]) != 0:
            raise FullProfPcrError(
                f"{where}: {name.capitalize()} = {int(phase.control[name])} and "
                f"{why}, at a position no file this reader was written against "
                f"establishes")
    strain, more = int(phase.control["str"]), int(phase.control["more"])
    if jbt != 0 and (strain != 0 or more != 0):
        raise FullProfPcrError(
            f"{where}: Str = {strain}, More = {more} on a magnetic phase (Jbt = "
            f"{jbt}). The lines each adds (LINE 19-1; LINES 37-38) are read for "
            f"a nuclear phase (Jbt = 0) only. Remove them and set both to 0 to "
            f"read the phase without them.")
    if strain not in (0, 1):
        what = _STR_REFUSED.get(strain, "which the FullProf manual does not define")
        raise FullProfPcrError(
            f"{where}: Str = {strain}, {what}. Only Str = 0 and Str = 1 are "
            f"read. Remove the lines it adds after the Pref/Asy line and set it "
            f"to 0 to read the phase without that broadening.")
    if jbt in (0, 10, -10) and ang_or_mom != 0:
        raise FullProfPcrError(
            f"{where}: Ang = {ang_or_mom} and angle-restraint lines follow it, "
            f"at a position no file here establishes")
    if int(phase.control["irf"]) not in (0, -1):
        raise FullProfPcrError(
            f"{where}: Irf = {int(phase.control['irf'])}, which reads the "
            f"reflection list from a companion file rather than generating it "
            f"from the atoms — so the model this reader would return is not the "
            f"model that was refined")


def _read_phase_sites(cur: _Cursor, phase: FullProfPhase, where: str,
                      index: int) -> None:
    """The space group, any magnetic symmetry block, and the ``Nat`` atoms."""
    jbt = phase.jbt
    sg_line = cur.take(f"phase {index} space-group symbol")
    symbol = sg_line.text
    if phase.is_combined:
        # LINE 22: "Space group symbol must be given in the first 20 positions
        # of the line" and the comment "must start after the 20th column"
        # (Rodríguez-Carvajal 2001, manual p. 95). Read by column for Jbt ±10
        # only, the one phase whose comment carries meaning, so every other
        # phase keeps its old reading.
        # A comment marker is cut first: `<--` written from column 20 would
        # otherwise leave its `<` inside the symbol's field.
        raw = sg_line.raw
        cut = min((i for i in (raw.find(m) for m in ("!", "#", "<--")) if i >= 0),
                  default=len(raw))
        symbol = raw[:min(20, cut)].strip()
        phase.symbol_comment = raw[20:cut].strip() if cut > 20 else ""
        if not symbol:
            raise FullProfPcrError(
                f"{where}: line {sg_line.number}: {sg_line.raw!r} has no "
                f"space-group symbol in its first 20 columns, where the manual "
                f"puts it (p. 95)")
    phase.space_group_raw = symbol
    phase.space_group = normalize_space_group(symbol)

    isy = phase.isy
    if abs(jbt) == 1 and isy not in (-1, -2):
        raise FullProfPcrError(
            f"{where}: a magnetic phase (Jbt {jbt}) with Isy = {isy}. The magnetic "
            f"sub-grammar is selected by Isy and only -1 (SYMM/MSYM pairs) and "
            f"-2 (SYMM/BASR/BASI triples) are evidenced here")
    if phase.is_combined:
        _read_combined_symmetry(cur, phase, where, sg_line)
    elif jbt == 0 and isy != 0:
        raise FullProfPcrError(
            f"{where}: a nuclear phase (Jbt 0) with Isy = {isy}, which supplies "
            f"the symmetry operators explicitly instead of deriving them from "
            f"the space-group symbol — a block no file here states the shape of")
    if isy != 0 and not phase.is_combined:
        phase.magnetic = _read_magnetic_symmetry(cur, where, isy)

    nat = int(phase.control["nat"])
    if nat < 0 or phase.nvk < 0:
        # `range(-1)` is empty, so a negative count reads as "none" and leaves
        # the block's lines to be reinterpreted by whatever comes next.
        raise FullProfPcrError(
            f"{where}: Nat = {nat}, Nvk = {phase.nvk} — neither count can be "
            f"negative")
    for i in range(nat):
        phase.atoms.append(
            _read_magnetic_atom(cur, where, i + 1, nat) if abs(jbt) == 1
            else _read_combined_atom(cur, where, i + 1, nat) if abs(jbt) == 10
            else _read_nuclear_atom(cur, where, i + 1, nat))
    # A dropped site is a silently wrong structure factor, so the count is an
    # invariant rather than something the walk is trusted to get right — the
    # TOPAS reader's rule, and it costs nothing to restate here.
    if len(phase.atoms) != nat:  # pragma: no cover - the loop is exact
        raise FullProfPcrError(
            f"{where}: parsed {len(phase.atoms)} atoms from a declared Nat = {nat}")


def _read_phase_profile(cur: _Cursor, phase: FullProfPhase, where: str,
                        index: int) -> None:
    """One profile block: scale, widths, cell, then preferred orientation and
    asymmetry. A multi-pattern file writes one per pattern the phase
    contributes to."""
    if (line := cur.peek()) is not None and line.text.split():
        phase._scale_rounding = _occ_rounding(line.text.split()[0])
    scale, phase.strain_model = _block(
        cur, _SCALE_COLUMNS, f"phase {index} scale/shape line", trailing=1)
    quartic = int(phase.control["str"]) == 1
    if quartic:
        _check_strain_model(phase, where)
    elif (phase.strain_model or 0) > 8:
        # FullProf's own writer labels the block that follows: "! 5 additional
        # strain parameters (IstrainModel>8)" (its example lab.pcr).
        raise FullProfPcrError(
            f"{where}: Strain-Model = {phase.strain_model} adds a block of "
            f"strain parameters after the Pref/Asy line, a model rietx's "
            f"strain terms do not state")
    width, phase.size_model = _block(
        cur, _WIDTH_COLUMNS, f"phase {index} U/V/W width line", trailing=1)
    # LINE 36 (a Size-Model of +-1, below -1 or above 13) and the LINES 37-38 a
    # Strain-Model adds under Str = 0 are walked only where More or Str is not
    # 0. Elsewhere this reader has always read a file without them, and refusing
    # one it reads is the maintainer's call (docs/rulings.md; WP-2058).
    model_lines = quartic or int(phase.control["more"]) != 0
    if model_lines:
        _check_size_model(phase, where)
    phase.cell, _ = _block(cur, _CELL_COLUMNS, f"phase {index} cell line")
    # The cell line sits *after* the atoms, so the space-group symbol above was
    # normalised without it and an R symbol landed on gemmi's default hexagonal
    # setting. Re-derive it now that the metric is known: a rhombohedral-axes
    # cell selects `:R`, whose general multiplicity is a third of `:H`'s. Case
    # and origin choice are unaffected — the R branch is disjoint from them.
    phase.space_group = normalize_space_group(
        phase.space_group_raw, {k: v.value for k, v in phase.cell.items()})
    # LINE 30 (manual p. 109): six values, and the two FCJ axial-divergence
    # terms S_L/D_L only for the TCH-FCJ profile Npr = 7, which every corpus
    # file uses. FullProf's own examples write six under Npr 0 and 5.
    npr = int(phase.control["npr"])
    if npr == 4 or npr > 7:
        raise FullProfPcrError(
            f"{where}: Npr = {npr} adds a shape-parameter line (LINE 33, manual "
            f"p. 109) whose profile function rietx does not have")
    columns = _ASYM_COLUMNS if npr == 7 else _ASYM_COLUMNS[:6]
    asym, _ = _block(cur, columns, f"phase {index} Pref/Asy line")
    phase.profile = {**scale, **width, **asym}
    if not model_lines:
        return
    if abs(phase.size_model or 0) == 1:
        phase.profile.update(_read_axis(
            cur, _SIZE_AXIS_COLUMNS, f"phase {index}'s platelet or needle axis "
            f"(LINE 36, read because Size-Model is {phase.size_model})"))
    if quartic:
        _read_strain_quartic(cur, phase, index)
    elif phase.strain_model == 7:
        phase.profile.update(_read_axis(
            cur, _STRAIN_AXIS_COLUMNS, f"phase {index}'s microstrain axis (LINE "
            f"37, read because Strain-Model is 7)"))
    if quartic or (phase.strain_model and npr == 7):
        what = (f"phase {index}'s Lorentzian strain coefficient and its codeword "
                f"(LINE 38, read because Str is {int(phase.control['str'])} and "
                f"Strain-Model {phase.strain_model})")
        line, numbers = cur.floats(what, at_least=0)
        if len(numbers) != 2:
            raise cur._fail(what, f"expected 2 numbers, found {len(numbers)} in "
                                  f"{line.text!r}", line)
        phase.profile["xi"] = Value(value=numbers[0], codeword=numbers[1])


def _read_axis(cur: _Cursor, names: tuple, what: str) -> dict:
    """Three direction numbers, which FullProf may follow with a label.

    No codeword line follows one, so no codeword: the axis cannot refine.
    """
    line, numbers = cur.floats(what, at_least=3, leading=True)
    if len(numbers) != 3:
        raise cur._fail(what, f"expected 3 numbers, found {len(numbers)} in "
                              f"{line.text!r}", line)
    return _row(names, numbers, None)


def _check_size_model(phase: FullProfPhase, where: str) -> None:
    """Refuse a ``Size-Model`` whose LINE 36 is not the ±1 axis (p. 117)."""
    model = phase.size_model or 0
    if -1 <= model <= 13:
        return
    if model < -1:
        why = (f"which adds {-model} line(s) of selective (hkl) size "
               f"broadening, a model rietx does not have")
    elif 15 <= model <= 22:
        why = ("which adds spherical-harmonic size coefficients, a model rietx "
               "does not have")
    else:
        why = "which the FullProf manual (pp. 117-118) does not define"
    raise FullProfPcrError(
        f"{where}: Size-Model = {model}, {why}. Remove the lines it adds after "
        f"the Pref/Asy line and set it to 0 to read the phase without that "
        f"broadening.")


def _check_strain_model(phase: FullProfPhase, where: str) -> None:
    """Refuse a ``Strain-Model`` whose ``Str = 1`` lines are not established."""
    model = phase.strain_model or 0
    if model in _STRAIN_QUARTIC_LINES:
        return
    if model == 0:
        why = ("which selects twelve generalised strain parameters STR4 to "
               "STR15, a model rietx's strain terms do not state")
    elif model == 1:
        why = ("the triclinic model, whose fifteen coefficients the FullProf "
               "manual (p. 119) names with S_301 twice and S_310 missing, so "
               "which column is which cannot be told")
    else:
        why = "which the FullProf manual (pp. 119-120) does not define"
    raise FullProfPcrError(
        f"{where}: Str = 1 with Strain-Model = {model}, {why}. Remove the "
        f"strain lines after the Pref/Asy line and set Str and Strain-Model to "
        f"0 to read the phase without its anisotropic strain.")


def _read_strain_quartic(cur: _Cursor, phase: FullProfPhase, index: int) -> None:
    """LINE 37 under ``Str = 1``: the strain coefficients and their codewords.

    FullProf's FWHM of the strain part goes as the square root of
    Σ S_HKL h^H k^K l^L (manual pp. 22 and 121), and LINE 38's ``XI`` is the
    Lorentzian share of it.
    """
    model = phase.strain_model
    lines = _STRAIN_QUARTIC_LINES[model]
    for n, names in enumerate(lines):
        what = (f"phase {index}'s strain coefficients, line {n + 1} of "
                f"{len(lines)} (LINE 37, Str = 1 with Strain-Model = {model})")
        rows = []
        for part in (what, f"{what}, its codewords"):
            line, numbers = cur.floats(part, at_least=0)
            if len(numbers) != len(names):
                raise cur._fail(
                    part, f"expected {len(names)} numbers "
                          f"({' '.join(name.upper() for name in names)}), found "
                          f"{len(numbers)} in {line.text!r}", line)
            rows.append(numbers)
        phase.profile.update(_row(names, *rows))


def _labelled(cur: _Cursor, keyword: str, what: str, where: str) -> str:
    """A ``SYMM``/``MSYM`` line, verbatim, with its label checked.

    Verbatim because nothing here models a magnetic symmetry operator: carrying
    a parsed form would be a claim about an algebra this package does not have.
    The label is still checked, because it is the only thing that says the walk
    is still where it thinks it is — a `.pcr` has no other landmark.
    """
    line = cur.take(what)
    if not line.text.upper().startswith(keyword):
        raise FullProfPcrError(
            f"{where}: line {line.number}: expected a {keyword} line, found "
            f"{line.text!r}")
    return line.text


def _keyworded(cur: _Cursor, keyword: str, what: str, where: str,
               count: int) -> list:
    """A ``BASR``/``BASI`` line: the keyword, then exactly ``count`` numbers.

    The keyword is **checked**, not skipped. It is the one place a ``.pcr``
    labels a line, and the label is what says whether the numbers are the real
    or the imaginary part of the basis vector; reading past it on trust would
    let a file with the pair in the other order arrive silently transposed.
    """
    line = cur.take(what)
    tokens = line.text.split()
    if not tokens or tokens[0].upper() != keyword:
        raise FullProfPcrError(
            f"{where}: line {line.number}: expected a {keyword} line, found "
            f"{line.text!r}")
    numbers: list[float] = []
    for token in tokens[1:]:
        try:
            numbers.append(float(token))
        except ValueError as exc:
            raise FullProfPcrError(
                f"{where}: line {line.number}: {token!r} is not a number in "
                f"{line.text!r}") from exc
    if len(numbers) < count:
        # 3 * N_Bas is the invariant: three components per basis vector, so a
        # short line means the declared N_Bas and the written vectors disagree.
        raise FullProfPcrError(
            f"{where}: line {line.number}: {keyword} states {len(numbers)} "
            f"numbers where 3 x N_Bas = {count} are declared")
    return numbers[:count]


def _read_magnetic_symmetry(cur: _Cursor, where: str, isy: int) -> MagneticSymmetry:
    """The ``Isy < 0`` sub-block, in whichever of the two spellings it uses.

    Every count is asserted because this is the one block the reader has to walk
    *past* without modelling: it must land on the next phase's first line
    exactly, and a `.pcr` offers nothing to resynchronise on. The two shapes and
    their evidence are in :class:`MagneticSymmetry`'s docstring.
    """
    if isy == -1:
        _, header = cur.ints("the Nsym/Cen/Laue/MagMat line", expect=4)
        nsym, cen, laue, magmat = header
        block = MagneticSymmetry(isy=isy, nsym=nsym, cen=cen, laue=laue,
                                 magmat=magmat)
        for i in range(nsym):
            symm = _labelled(cur, "SYMM", f"SYMM {i + 1} of {nsym}", where)
            msyms = [_labelled(cur, "MSYM", f"MSYM {j + 1} of SYMM {i + 1}", where)
                     for j in range(max(magmat, 1))]
            block.operators.append((symm, tuple(msyms)))
        return block

    _, header = cur.ints("the Nsym/Cen/Laue/Ireps/N_Bas line", expect=5)
    nsym, cen, laue, ireps, n_bas = header
    if ireps >= 0:
        raise FullProfPcrError(
            f"{where}: Ireps = {ireps}. Only a negative Ireps — basis vectors "
            f"given explicitly — is evidenced here; a positive one names an "
            f"irreducible representation from FullProf's own tables, which this "
            f"reader has no copy of and may not reproduce.")
    block = MagneticSymmetry(isy=isy, nsym=nsym, cen=cen, laue=laue,
                             ireps=ireps, n_bas=n_bas)
    # The indicator line carries one flag per basis vector: `0 0 0 0` for
    # N_Bas = 4 (corpus file 3:148), a single `0` for N_Bas = 1
    # (corpus file 4:101). The count is what pins the reading.
    _, indicators = cur.ints("the Real(0)/Imaginary(1) indicator line",
                             expect=n_bas)
    block.real_imaginary = tuple(indicators)
    # Each BASR/BASI line holds 3 * N_Bas numbers — three components per basis
    # vector — and there are |Ireps| pairs per SYMM. Both counts are asserted:
    # `corpus file 1` has Nsym 3, Ireps -2, N_Bas 4 (3 x 5 = 15 lines,
    # 12 numbers each) and `corpus file 4` has Nsym 2, Ireps -1, N_Bas 1
    # (2 x 3 = 6 lines, 3 numbers each), which is what makes the rule a rule
    # rather than one file's coincidence.
    for i in range(nsym):
        symm = _labelled(cur, "SYMM", f"SYMM {i + 1} of {nsym}", where)
        basis: list = []
        for j in range(abs(ireps)):
            real = _keyworded(cur, "BASR", f"BASR {j + 1} of SYMM {i + 1}",
                              where, 3 * n_bas)
            imaginary = _keyworded(cur, "BASI", f"BASI {j + 1} of SYMM {i + 1}",
                                   where, 3 * n_bas)
            basis.append((tuple(real), tuple(imaginary)))
        block.operators.append((symm, tuple(basis)))
    return block


def _atom_floats(tokens: list, value_names: tuple, where: str,
                 line: _Line) -> list:
    """Parse an atom line's numeric tokens, naming the column a bad one sits in.

    Finding 4, the TOPAS reader's rigor: a *stated* site value that cannot be
    read is refused naming **which** column it was, not merely that some token on
    the line is not a number. A positional format cannot silently default a value
    the way a TOPAS ``.inp`` fell back on ``c["a"]`` — the token is always
    refused — so what naming the column buys is a reviewer being able to see
    whether it was ``x``, the ``occ`` or a trailing flag, rather than counting
    tokens by hand. Positions past the named columns are the trailing integer
    flags (``In Fin N_t Spc``), named generically.
    """
    numbers: list[float] = []
    for j, token in enumerate(tokens):
        try:
            numbers.append(float(token))
        except ValueError as exc:
            col = (f"{value_names[j]!r}" if j < len(value_names)
                   else f"trailing integer {j - len(value_names) + 1}")
            raise FullProfPcrError(
                f"{where}: line {line.number}: {token!r} is not a number for the "
                f"{col} column in {line.text!r} — a stated site value that "
                f"cannot be read is refused, never defaulted") from exc
    return numbers


def _read_nuclear_atom(cur: _Cursor, where: str, i: int, nat: int) -> FullProfAtom:
    """One nuclear site: a value line, a codeword line, and ``N_t``'s extras."""
    line = cur.take(f"atom {i} of {nat}")
    tokens = line.text.split()
    if len(tokens) < 2 + len(_ATOM_COLUMNS):
        raise FullProfPcrError(
            f"{where}: line {line.number}: an atom line needs a label, a "
            f"species and {len(_ATOM_COLUMNS)} numbers; found {len(tokens)} "
            f"tokens in {line.text!r}")
    numbers = _atom_floats(tokens[2:], _ATOM_COLUMNS, where, line)
    cur.beyond(line, numbers, len(_ATOM_COLUMNS) + 4, f"atom {tokens[0]!r}")
    _, codewords = cur.floats(f"atom {i} codewords", at_least=1)
    atom = FullProfAtom(
        label=tokens[0], species_raw=tokens[1],
        species=normalize_species(tokens[1]),
        values=_row(_ATOM_COLUMNS, numbers, codewords),
        flags=tuple(numbers[len(_ATOM_COLUMNS):]),
        _occ_rounding=_occ_rounding(tokens[2 + _ATOM_COLUMNS.index("occ")]))
    extra = _N_T_EXTRA_LINES.get(atom.n_t)
    if extra is None:
        raise FullProfPcrError(
            f"{where}: atom {atom.label!r} declares N_t = {atom.n_t}, and how "
            f"many lines that adds to the site is not established by any file "
            f"this reader was written against. Guessing it would desynchronise "
            f"every line after this one (N_t 0 and 2 are read).")
    if extra:
        _, betas = cur.floats(f"atom {i} anisotropic betas",
                              at_least=len(_BETA_COLUMNS))
        _, beta_codes = cur.floats(f"atom {i} beta codewords", at_least=1)
        atom.betas = _row(_BETA_COLUMNS, betas, beta_codes)
    return atom


def _read_magnetic_atom(cur: _Cursor, where: str, i: int, nat: int) -> FullProfAtom:
    """One magnetic site: **four** lines, values and codewords twice over.

    The moment columns are ``Rx Ry Rz`` / ``Ix Iy Iz`` under ``Isy = -1`` and
    basis-vector coefficients ``C1..C9`` under ``Isy = -2`` — the same
    positions, so they are read under the neutral names of
    :data:`_MAGNETIC_COLUMNS`. Nothing here models them; the point of reading
    them is that :attr:`FullProfModel.magnetic_phases` can *say* what it read,
    which is the alternative to dropping the phase.
    """
    line = cur.take(f"magnetic atom {i} of {nat}")
    tokens = line.text.split()
    # label, species, Mag, Vek, then the eight columns. `Mag` and `Vek` are
    # integer selectors (which magnetic form factor, which propagation vector)
    # and carry no codeword, so they sit with the label rather than in the row.
    if len(tokens) < 4 + len(_MAGNETIC_COLUMNS):
        raise FullProfPcrError(
            f"{where}: line {line.number}: a magnetic atom line needs a label, "
            f"a species, Mag, Vek and {len(_MAGNETIC_COLUMNS)} numbers; found "
            f"{len(tokens)} tokens in {line.text!r}")
    numbers = _atom_floats(tokens[2:], ("Mag", "Vek") + _MAGNETIC_COLUMNS,
                           where, line)
    cur.beyond(line, numbers, 2 + len(_MAGNETIC_COLUMNS), f"atom {tokens[0]!r}")
    _, codewords = cur.floats(f"magnetic atom {i} codewords", at_least=1)
    _, continuation = cur.floats(f"magnetic atom {i} continuation",
                                 at_least=len(_MAGNETIC_CONTINUATION))
    _, continuation_codes = cur.floats(
        f"magnetic atom {i} continuation codewords", at_least=1)
    values = _row(_MAGNETIC_COLUMNS, numbers[2:], codewords)
    values.update(_row(_MAGNETIC_CONTINUATION, continuation, continuation_codes))
    return FullProfAtom(label=tokens[0], species_raw=tokens[1],
                        species=normalize_species(tokens[1]), values=values,
                        flags=tuple(numbers[:2]),
                        _occ_rounding=_occ_rounding(
                            tokens[4 + _MAGNETIC_COLUMNS.index("occ")]))


#: LINE 25b (c) of a ``Jbt = ±10`` site carrying a moment, ``N_t = 1``
#: (manual p. 105): ``Rx Ry Rz Ix Iy Iz MagPh`` (``Rm Rphi Rtheta Im Iphi
#: Itheta MagPh`` in spherical form). Named as :data:`_MAGNETIC_COLUMNS`'s
#: moment slots so :func:`magnetic_reading` reads either phase kind's moments.
_COMBINED_MOMENT_COLUMNS = ("m1", "m2", "m3", "m4", "m5", "m6", "magph")

#: A magnetic form-factor label: ``M`` (⟨j0⟩) or ``J`` (⟨j0⟩ + c2⟨j2⟩) + element
#: + charge, ``MNI2``, ``JHO3`` (manual pp. 80-81). In a ``Jbt = ±10`` phase a
#: site carrying a moment names its form factor this way and "the program
#: extracts internally the Fermi length symbol from Typ" (p. 105).
_FORM_FACTOR_LABEL = re.compile(r"([MJ])([A-Z]{1,2})(\d)")


def _read_combined_symmetry(cur: _Cursor, phase: FullProfPhase, where: str,
                            sg_line: _Line) -> None:
    """A ``Jbt = ±10`` phase's magnetic symmetry, in whichever form it is given.

    The manual allows two (pp. 90, 95-96). ``Isy = -1`` or ``-2`` lists the
    operators (LINE 23b/24, the ``Jbt = ±1`` grammar, read by
    :func:`_read_magnetic_symmetry`). ``Isy = 0`` with a LINE-22 comment
    starting ``Mag`` instead reads LINE 23a, one ``TIME_REV`` flag per operator
    of the space group. Both at once is refused: two statements of one
    symmetry, and the file does not say which FullProf used.
    """
    isy = phase.isy
    mag = phase.symbol_comment.startswith("Mag")
    if isy not in (0, -1, -2):
        raise FullProfPcrError(
            f"{where}: a nuclear+magnetic phase (Jbt {phase.jbt}) with Isy = "
            f"{isy}. Its symmetry is read as SYMM/MSYM pairs (Isy = -1), "
            f"SYMM/BASR/BASI (Isy = -2) or a 'Mag' comment and time-reversal "
            f"flags (Isy = 0); the numeric matrices of Isy = +1 are not "
            f"evidenced by any file this reader was written against")
    if mag and isy != 0:
        raise FullProfPcrError(
            f"{where}: line {sg_line.number}: the space-group line's comment "
            f"{phase.symbol_comment!r} announces time-reversal flags and Isy = "
            f"{isy} lists the operators too — two statements of one magnetic "
            f"symmetry, and the file does not say which one FullProf used")
    if mag:
        line, flags = cur.floats("the LINE 23a time-reversal flags",
                                 at_least=1)
        if any(f not in (1.0, -1.0) for f in flags):
            raise FullProfPcrError(
                f"{where}: line {line.number}: {line.text!r} is read as LINE "
                f"23a's time-reversal flags (manual p. 96), each 1 or -1")
        phase.time_reversal = tuple(int(f) for f in flags)
    elif isy != 0:
        phase.magnetic = _read_magnetic_symmetry(cur, where, isy)


def _read_combined_atom(cur: _Cursor, where: str, i: int, nat: int) -> FullProfAtom:
    """One LINE-25b site of a ``Jbt = ±10`` phase (manual p. 105).

    ``Atom Typ Mag Vek X Y Z Biso Occ N_t Spc`` and its five codewords, then —
    for ``N_t = 1`` only — the moment line ``Rx Ry Rz Ix Iy Iz MagPh`` (the
    spherical ``M phi theta`` under ``Jbt = -10``) and its seven codewords.
    ``N_t`` decides the line count, so it is read as the positional walk's
    selector: 0 is a nuclear site, 1 a site with a moment. ``-1`` is refused:
    the manual gives it the spherical form, and FullProf 8.20 does not read it
    (measured). The β and form-factor forms (2, ±3, 4) are refused, the manual
    stating the β lines' condition as "N_t=2,3,-3, and Isy=-2", which is not a
    rule a reader can apply without guessing at the ``and``.

    ``flags`` is ``(Mag, Vek, N_t, Spc)``, so :attr:`FullProfAtom.n_t` reads it
    where it reads a nuclear site's ``(In, Fin, N_t, Spc)``.
    """
    line = cur.take(f"atom {i} of {nat}")
    tokens = line.text.split()
    names = ("Mag", "Vek") + _ATOM_COLUMNS + ("N_t",)
    if len(tokens) < 2 + len(names):
        raise FullProfPcrError(
            f"{where}: line {line.number}: a Jbt ±10 atom line needs a label, "
            f"a species, Mag, Vek, {len(_ATOM_COLUMNS)} numbers and N_t "
            f"(LINE 25b); found {len(tokens)} tokens in {line.text!r}")
    numbers = _atom_floats(tokens[2:], names, where, line)
    for j, name in ((0, "Mag"), (1, "Vek"), (7, "N_t")):
        if not float(numbers[j]).is_integer():
            raise FullProfPcrError(
                f"{where}: line {line.number}: {name} = {numbers[j]!r} is a "
                f"selector, not a quantity, in {line.text!r}")
    _, codewords = cur.floats(f"atom {i} codewords", at_least=1)
    values = _row(_ATOM_COLUMNS, numbers[2:7], codewords)
    flags = tuple(numbers[:2]) + tuple(numbers[7:])
    cur.beyond(line, numbers, len(names) + 1, f"atom {tokens[0]!r}")
    n_t = int(numbers[7])
    if n_t == -1:
        # The manual (p. 105) reads the spherical form "if N_t=-1,-3", and
        # FullProf 8.20 itself does not: given that line under N_t = -1 it
        # stops with "FindFMT: separator missing" (fp2k, measured 2026-10-28),
        # and reads the spherical form under Jbt = -10 with N_t = 1.
        raise FullProfPcrError(
            f"{where}: atom {tokens[0]!r} of a Jbt ±10 phase declares N_t = -1. "
            f"FullProf 8.20 does not read a moment line under it (measured: "
            f"'separator missing'), though the manual's p. 105 says it states "
            f"the spherical form; FullProf's spherical form is Jbt = -10 with "
            f"N_t = 1, which reads")
    if n_t == 1:
        # FullProf writes `<-MagPar` after the seven numbers with no comment
        # marker (its example hobk.pcr), so the leading numeric run is read.
        _, moment = cur.floats(f"atom {i} moment line",
                               at_least=len(_COMBINED_MOMENT_COLUMNS),
                               leading=True)
        _, moment_codes = cur.floats(f"atom {i} moment codewords", at_least=1)
        values.update(_row(_COMBINED_MOMENT_COLUMNS, moment, moment_codes))
    elif n_t != 0:
        raise FullProfPcrError(
            f"{where}: atom {tokens[0]!r} of a Jbt ±10 phase declares N_t = "
            f"{n_t}. N_t 0 (a nuclear site) and ±1 (a site with a moment) are "
            f"read; 2 and ±3 add anisotropic beta lines whose condition the "
            f"manual states as 'N_t=2,3,-3, and Isy=-2' (p. 105), and 4 a "
            f"special form factor, so how many lines follow is not settled")
    species = normalize_species(tokens[1])
    label = _FORM_FACTOR_LABEL.fullmatch(tokens[1].upper())
    if label and (n_t or numbers[0]):
        species = label.group(2).capitalize()
    return FullProfAtom(label=tokens[0], species_raw=tokens[1], species=species,
                        values=values, flags=flags,
                        _occ_rounding=_occ_rounding(
                            tokens[4 + _ATOM_COLUMNS.index("occ")]))


def _read_trailing(cur: _Cursor, path: Path, model: FullProfModel) -> None:
    """The lines after the last phase: soft moment constraints and the 2θ range.

    Two productions share this region and they are told apart by whether the
    line **opens with a number**, which is a structural difference rather than a
    sniff: the fitted-range line is three numbers
    (``9.000 157.000 1``, ``corpus file 2``:177) and a soft moment
    constraint opens with a site key that is not one (``CR``, ``1C``).

    The constraints are attached to the last phase, which is where every real
    file puts them; a *non-final* phase declaring ``Mom > 0`` is refused above,
    because nothing here establishes where its block would sit. The declared
    ``Mom`` and the number of lines found are both recorded and neither is
    corrected into the other — they disagree in ``corpus file 1``, which
    declares ``Mom = 1`` and writes two constraints.

    A multi-pattern file writes one fitted-range line per pattern, its third
    number the pattern's (the PbSO4 file's ``15.025 159.975 2``), and each is
    attached to that pattern's view.
    """
    last = model.phases[-1] if model.phases else None
    ranges: list[tuple] = []
    nre = model.control["nre"]
    for line in cur.remaining():
        tokens = line.text.split()
        # LINE 47 (p. 126) follows the phase loop, so the soft moment
        # constraints (LINE 46, inside it) come first and the fitted range last:
        # the first `Nre` numeric lines are the limits. A line that is not one
        # — the range line read early because `Nre` overstates the count — is
        # refused by `_parameter_limit`, and a count the file falls short of
        # below.
        if len(model.parameter_limits) < nre and not ranges:
            try:
                float(tokens[0])
            except ValueError:
                pass
            else:
                model.parameter_limits.append(_parameter_limit(path, line, nre))
                continue
        try:
            float(tokens[0])
        except ValueError:
            if len(tokens) < 3 or last is None:
                raise FullProfPcrError(
                    f"{path}: line {line.number}: {line.text!r} follows the "
                    f"last phase and is neither a fitted-range line (three "
                    f"numbers) nor a soft moment constraint (a site key, a "
                    f"moment and a sigma)") from None
            try:
                moment, sigma = float(tokens[1]), float(tokens[2])
            except ValueError as exc:
                raise FullProfPcrError(
                    f"{path}: line {line.number}: {line.text!r} looks like a "
                    f"soft moment constraint but its moment/sigma do not "
                    f"parse") from exc
            # One production, not two: both real spellings are an atom label
            # truncated to the field's width, so the key is resolved by prefix
            # and an unresolvable one is *reported* as unresolved rather than
            # guessed at. See SoftMomentConstraint's docstring.
            matches = [j for j, atom in enumerate(last.atoms)
                       if atom.label.startswith(tokens[0])]
            last.soft_moment_constraints.append(SoftMomentConstraint(
                key=tokens[0], moment=moment, sigma=sigma,
                atom_index=matches[0] if len(matches) == 1 else None))
            continue
        numbers = []
        for token in tokens:
            try:
                numbers.append(float(token))
            except ValueError:
                break
        if len(numbers) < 2:
            raise FullProfPcrError(
                f"{path}: line {line.number}: {line.text!r} follows the last "
                f"phase and states fewer than two numbers, so it is neither a "
                f"fitted 2theta range nor anything else this reader knows")
        ranges.append(tuple(numbers[:3]))
    if len(model.parameter_limits) != nre:
        raise FullProfPcrError(
            f"{path}: Nre = {nre} declares {nre} parameter-limit lines after "
            f"the last phase, and the file has {len(model.parameter_limits)}")
    if model.patterns:
        _attach_ranges(path, model, ranges)
        return
    if len(ranges) > 1:
        raise FullProfPcrError(
            f"{path}: {len(ranges)} fitted-range lines follow the last phase, "
            f"and a single-pattern .pcr states one")
    model.fitted_range = ranges[0] if ranges else None


def _attach_ranges(path, model: FullProfModel, ranges: list) -> None:
    """Give each pattern of a multi-pattern file the range line naming it."""
    n = len(model.patterns)
    seen: set[int] = set()
    for numbers in ranges:
        number = numbers[2] if len(numbers) > 2 else None
        if (number is None or not float(number).is_integer()
                or not 1 <= number <= n or int(number) in seen):
            raise FullProfPcrError(
                f"{path}: the fitted-range line {numbers!r} after the last "
                f"phase does not name one of the file's {n} patterns, once: a "
                f"multi-pattern file writes '2Th1 2Th2 pattern' per pattern")
        seen.add(int(number))
        model.patterns[int(number) - 1].fitted_range = tuple(numbers)


def _parameter_limit(path: Path, line: _Line, nre: int) -> ParameterLimit:
    """One LINE-47 limit, or a refusal naming why the line is not one.

    Two of its own gates, because a wrong ``Nre`` puts some *other* numeric
    line here (the fitted range ``9.000 157.000 1`` is the likeliest): the
    parameter number must be a positive integer and the interval must not be
    inverted. The third — that the number is one a codeword of this file
    refines — is checked by :func:`read_fullprof_pcr` once every codeword is
    decoded.
    """
    tokens = line.text.split()
    numbers: list[float] = []
    for token in tokens:
        try:
            numbers.append(float(token))
        except ValueError:
            break
    name = " ".join(tokens[len(numbers):])
    where = (f"{path}: line {line.number}: {line.text!r} is read as one of the "
             f"Nre = {nre} parameter limits (NUMPAR LowLIMIT HighLIMIT Step "
             f"IBOUND NAMPAR, manual p. 126)")
    if len(numbers) < 3:
        raise FullProfPcrError(f"{where}, and it states {len(numbers)} numbers "
                               f"where a limit needs at least a parameter "
                               f"number and two bounds")
    number, low, high = numbers[:3]
    if not float(number).is_integer() or number < 1:
        raise FullProfPcrError(f"{where}, and NUMPAR = {number!r} is not a "
                               f"parameter number")
    if low > high:
        raise FullProfPcrError(f"{where}, and its interval [{low!r}, {high!r}] "
                               f"is inverted — Nre may overstate the count, "
                               f"making this the fitted-range line")
    ibound = numbers[4] if len(numbers) > 4 else None
    if ibound is not None and not float(ibound).is_integer():
        raise FullProfPcrError(f"{where}, and IBOUND = {ibound!r} is not an "
                               f"integer")
    return ParameterLimit(
        number=int(number), low=low, high=high,
        step=numbers[3] if len(numbers) > 3 else None,
        ibound=None if ibound is None else int(ibound), name=name)


# --------------------------------------------------- to_structure


#: Where an occupancy gate starts to refuse: the largest difference between two
#: sites' ``Occ x M_general/M_site``, over the largest ratio.  Below it a phase
#: is built full, and ``FULLPROF_OCCUPANCY_UNEQUAL`` warns where the difference
#: is more than the file's own printing allows (:func:`_occ_rounding`).  A
#: magnetic phase's ``Occ`` column and its ``Scale x f^2`` match take the same
#: rule (:func:`magnetic_reading`; Mike on #1059, 2026-12-26).
#: *(Chosen: WP-2006, 2026-12-22 — ruled: a file off by less than 0.5 % is read
#: with a warning, and one off by 0.5 % or more is refused.)*
_OCCUPANCY_REFUSED_FROM = 5e-3


def _occ_rounding(token: str) -> float:
    """Half a unit in the last digit ``token`` is printed to, the reach of the
    file's own rounding (``crystallography.cif.CIF_PRINTED_ROUNDING``'s rule):
    ``0.16667`` gives 5e-6, ``0.2083E-01`` gives 5e-6 too."""
    from decimal import Decimal, InvalidOperation

    from ...crystallography.cif import CIF_PRINTED_ROUNDING

    try:
        exponent = Decimal(token).as_tuple().exponent
    except InvalidOperation:
        return math.nan
    return CIF_PRINTED_ROUNDING * 10.0 ** exponent if isinstance(exponent, int) else math.nan


@dataclass(frozen=True)
class _OccupancyCheck:
    """What :func:`occupancy_factor`'s gate read off one phase's ``Occ`` column."""

    factor: float
    #: ``Occ x M_general/M_site`` per site, in the file's order.
    ratios: tuple[float, ...]
    #: The sites whose ratio lies below another site's by more than the two
    #: printed roundings together; empty where a site carries no printing.
    unequal: tuple[int, ...]
    #: The largest such difference, over ``factor``.
    spread: float
    #: Each atom's part of its own site: 1.0 where it has the site to itself.
    shares: tuple[float, ...]
    #: How many sites the ratios were compared between.
    n_sites: int


def occupancy_factor(phase: FullProfPhase, where: str | None = None) -> float:
    """The common factor FullProf's ``Occ`` column carries, or a refusal.

    FullProf's ``Occ`` is the chemical occupancy times the site multiplicity
    over the general multiplicity, and the *absolute* normalisation of the
    column is degenerate with the phase scale — doubling every ``Occ`` and
    halving ``Scale`` is the same pattern, which is why the corpus carries a
    factor of 2 on two of its files and 1 on two others.

    So ``Occ_i × M_general / M_i`` is the site occupancy up to one unknown
    common factor. Atoms at one position share a site, and theirs are added
    before anything is compared: a solid solution writes one line per element.
    Where the total is the *same* for every site the phase is fully occupied and
    the factor cancels, so every rietx ``occ`` is the atom's part of its site
    (1.0 where it is alone there) — which is the only case a chemical occupancy
    is recoverable in. Where it is not, the
    factor and the partial occupancies are not separable and the phase is
    refused, naming the ratios: handing the column through would be a silently
    wrong structure factor.

    A phase whose ratios differ by :data:`_OCCUPANCY_REFUSED_FROM` or more is
    refused.  A smaller difference reads, since a rounded ``Occ`` and a small
    vacancy look alike there, and :func:`to_structure` warns where the file's
    printed digits do not account for it.  A site built in code states no
    printing, so a phase holding one warns of nothing.

    Returns the common factor, for the record.  A site whose own images
    coincide is read on its special position, and the gate that decides whether
    it merges is fed the occupancy *divided by that factor*: the column carries
    one free common factor (1 and 2 in the corpus, 0.5 as legal), and a gate fed
    ``Occ x M/m x F`` decided differently at each F for the same file (#1014
    round 7, item 3).
    """
    return _check_occupancies(phase, where).factor


def _check_occupancies(phase: FullProfPhase,
                       where: str | None = None) -> _OccupancyCheck:
    """:func:`occupancy_factor`'s gate, with the ratios it compared."""
    import gemmi
    import numpy as np

    from ...crystallography.symmetry import expand_positions, site_twin_merge
    from ...crystallography.twins import applied_twin_merges

    where = where or f"phase {phase.index} ({phase.name!r})"
    try:
        sg = gemmi.SpaceGroup(phase.space_group)
    except Exception as exc:
        raise FullProfPcrError(
            f"{where}: space group {phase.space_group_raw!r} (read as "
            f"{phase.space_group!r}) is not one gemmi resolves: {exc}") from exc
    if not phase.atoms:
        raise FullProfPcrError(
            f"{where}: the phase states Nat = 0, so it has no sites to build a "
            f"structure factor from — and dropping it would leave its R_Bragg "
            f"reporting for a phase the Structure lacks")
    general = len(list(sg.operations()))
    # a site whose own images coincide is counted on the special position it
    # collapses to, as the ``Phase`` built from it will hold it (#1007)
    cell = (tuple(phase.cell[k].value for k in _CELL_COLUMNS)
            if all(k in phase.cell for k in _CELL_COLUMNS) else None)
    xyzs = [np.array([a.values[k].value for k in ("x", "y", "z")], float)
            for a in phase.atoms]
    # ``Occ`` is occupancy x m/M, so the gate is fed an occupancy: Occ x M/m,
    # with m the multiplicity the file's own site has.  A site within reach of
    # its special position is written *on* it (a few 1e-5 off is the usual
    # cause), so its m is the special multiplicity, and a full atom reads 1 and
    # merges on the gate's own arithmetic (1 x 2 > 1) (#1014 round 6, item 8)
    candidates = {} if cell is None else {
        j: site_twin_merge(sg, cell, xyz) for j, xyz in enumerate(xyzs)}
    occupancies = [
        a.values["occ"].value * general / (
            candidates[j].after if candidates.get(j) is not None
            else len(expand_positions(sg, xyzs[j])))
        for j, a in enumerate(phase.atoms)]
    # ...divided by the phase's reference ratio: the column carries one free
    # common factor F (the corpus has 1 and 2, and 0.5 is as legal), and a gate
    # fed Occ x M/m x F decides differently at each F for the same file
    # (#1014 round 7, item 3).  What the gate asks is the chemical occupancy.
    sites = _shared_sites(phase.atoms)
    top = max(abs(o) for o in _site_totals(sites, occupancies))
    if top > 0.0:
        occupancies = [o / top for o in occupancies]
    applied, _ = ({}, {}) if cell is None else applied_twin_merges(
        sg, cell, xyzs, occupancies)

    def ratios_under(merges: dict) -> list[float]:
        return [a.values["occ"].value * general / (
                    merges[j].after if j in merges
                    else len(expand_positions(sg, xyzs[j])))
                for j, a in enumerate(phase.atoms)]

    ratios = ratios_under(applied)
    limit = _OCCUPANCY_REFUSED_FROM - 1e-12
    totals = _site_totals(sites, ratios)
    if len(sites) < len(ratios) and not _agree(totals, limit) and _agree(ratios, limit):
        # every line states a full atom, so the file's own reading is one site
        # each, whatever positions they repeat
        sites, totals = [[j] for j in range(len(ratios))], ratios
    reference = max(totals, key=abs)
    # refused first, whatever the file printed: an Occ spelled ``1.`` prints to
    # the units place, and its half-unit reach would let the factor-of-two
    # origin error through.  1e-12 keeps a difference of exactly the limit on
    # the refused side of the division's own rounding
    if not _agree(totals, limit):
        stated = ", ".join(
            f"{'+'.join(phase.atoms[j].label for j in site)}={total:.6f}"
            for site, total in zip(sites, totals, strict=True))
        raise FullProfPcrError(
            f"{where}: FullProf's Occ column does not reduce to one chemical "
            f"occupancy. Occ x M_general/M_site is [{stated}] under "
            f"{phase.space_group!r}, and those must agree for the arbitrary "
            f"common factor to cancel — FullProf's Occ normalisation is "
            f"degenerate with the phase scale, so a partial occupancy is not "
            f"separable from it. Unequal ratios mean either a genuinely "
            f"partially occupied phase, whose chemical occupancies are not in "
            f"the file, or the wrong origin choice for this symbol, or an Occ "
            f"typed to too few digits (1/48 as 0.021). For the last, write Occ "
            f"to five decimals (0.02083). Read "
            f"`phase.atoms[i].values['occ']` for what the file does state.")
    below = _below_another(phase.atoms, ratios, reference, sites)
    shares = [1.0] * len(ratios)
    for site, total in zip(sites, totals, strict=True):
        if len(site) > 1:
            for j in site:
                shares[j] = ratios[j] / total
    return _OccupancyCheck(reference, tuple(ratios), tuple(sorted(below)),
                           max(below.values(), default=0.0), tuple(shares),
                           len(sites))


def _shared_sites(atoms: list) -> list[list[int]]:
    """The atom indices at each position, in the file's order.

    One position is one printed coordinate triple, modulo a lattice translation
    (:data:`_MAGNETIC_MATCH_ATOL`): a mixed site repeats its triple per element.
    """
    sites: list[list[int]] = []
    for j, atom in enumerate(atoms):
        for site in sites:
            gaps = [abs(atom.values[k].value - atoms[site[0]].values[k].value) % 1.0
                    for k in ("x", "y", "z")]
            if all(min(g, 1.0 - g) <= _MAGNETIC_MATCH_ATOL for g in gaps):
                site.append(j)
                break
        else:
            sites.append([j])
    return sites


def _site_totals(sites: list[list[int]], values: list[float]) -> list[float]:
    """``values`` added over each site, one lone value coming back untouched."""
    return [values[site[0]] if len(site) == 1 else math.fsum(values[j] for j in site)
            for site in sites]


def _agree(ratios: list[float], limit: float) -> bool:
    """Whether every ratio is within ``limit`` of the largest, over it."""
    reference = max(ratios, key=abs)
    return reference != 0.0 and all(
        abs(r - reference) < limit * abs(reference) for r in ratios)


def _below_another(atoms: list, ratios: list[float], reference: float,
                   sites: list[list[int]] | None = None) -> dict[int, float]:
    """The atoms whose site's ratio lies below another's by more than the printing.

    Each ratio is ``Occ x M/m``, so its rounding is the printed ``Occ``'s times
    M/m, and two ratios agree when they differ by no more than the two
    roundings together (WP-2006 Ruling 7).  A site built in code carries no
    printing, so nothing is claimed about one.  Every pair is asked, since one
    coarsely printed site (``1.``) agrees with all the others and hides none.
    Atoms on one of ``sites`` are asked as one, their ratios and roundings
    added.  Returns each such atom's largest difference, over ``reference``.
    """
    sites = sites or [[j] for j in range(len(ratios))]
    below: dict[int, float] = {}
    printed = [a._occ_rounding for a in atoms]
    if all(p is not None and math.isfinite(p) for p in printed):
        slack = [abs(p * r / o) if (o := a.values["occ"].value) else 0.0
                 for p, r, a in zip(printed, ratios, atoms, strict=True)]
        slack = _site_totals(sites, slack)
        share = [r / reference for r in _site_totals(sites, ratios)]
        for a, b in itertools.permutations(range(len(sites)), 2):
            gap = share[b] - share[a]
            if gap > (slack[a] + slack[b]) / abs(reference) + 1e-12:
                for j in sites[a]:
                    below[j] = max(gap, below.get(j, 0.0))
    return below


def _scale_f2_rounding(phase: FullProfPhase, ratios: list[float]) -> float | None:
    """How far the file's printing lets ``Scale x f^2`` lie from the value it
    states, relative to it: the printed ``Scale``'s rounding plus twice the
    reference site's ``Occ``'s.  ``None`` where the phase states no printing."""
    atom = phase.atoms[max(range(len(ratios)), key=lambda j: abs(ratios[j]))]
    scale, occ = phase.profile["scale"].value, atom.values["occ"].value
    printed = (phase._scale_rounding, atom._occ_rounding)
    if (not scale or not occ
            or any(p is None or not math.isfinite(p) for p in printed)):
        return None
    return abs(printed[0] / scale) + 2 * abs(printed[1] / occ)


#: How close two numbers the stance below compares must be, and why each is
#: what it is. A cell, a coordinate and a Biso are the *same* stated number
#: twice (FullProf's manual requires the magnetic phase's "scale factor and
#: structural parameters" constrained to their crystallographic counterpart's),
#: so they are compared at the precision a `.pcr` prints them. The scale
#: product is a derived number and takes the occupancy gate's rule above.
_MAGNETIC_MATCH_ATOL = 1e-4


@dataclass
class MagneticReading:
    """A ``Jbt = ±1`` phase read onto its nuclear partner (WP-1328).

    ``partner`` indexes :attr:`FullProfModel.nuclear_phases`; ``operations``
    is the magCIF ``x,y,z,±1`` list the SYMM/MSYM pairs state; ``moments``
    maps an atom index of the partner to ``(components, ion, vary)`` in
    crystal-axis μ_B.
    """

    partner: int
    operations: list
    moments: dict
    #: The space group the built phase carries where it is not the file's
    #: symbol: a ``Jbt = ±10`` phase's is the group its SYMM operators generate
    #: (:func:`combined_reading`), its symbol only generating reflections.
    space_group: str | None = None
    #: What the build evens out, each relative and 0 where the printed digits
    #: account for it: the spread of the magnetic sites' ``Occ`` ratios, and the
    #: difference between the two phases' ``Scale x f^2``.
    occ_spread: float = 0.0
    scale_spread: float = 0.0


def _parse_msym(text: str) -> tuple[list[list[int]], float]:
    """``MSYM -u, v,-w, 0.0`` → the integer moment matrix and the phase.

    The manual: "The symbols U,V,W (lower or capital case) are used for the
    Fourier components of the magnetic moments … along X,Y,Z. The numerical
    value following the MSYM … operator is the magnetic … phase in units of
    2π." So the three components are a linear map read as a triplet in
    ``x,y,z`` with no translation.
    """
    import gemmi

    body = text.strip()[4:].strip()
    parts = [t.strip() for t in body.split(",")]
    if len(parts) != 4:
        raise ValueError(f"expected three components and a phase, found {text!r}")
    triplet = ",".join(parts[:3]).lower().translate(str.maketrans("uvw", "xyz"))
    op = gemmi.Op(triplet)
    if any(op.tran):
        raise ValueError(f"a moment matrix carries no translation: {text!r}")
    return [[v // gemmi.Op.DEN for v in row] for row in op.rot], float(parts[3])


def _orbit_size(ops, xyz) -> int:
    """How many distinct images ``xyz`` has under ``ops`` (wrapped, 1e-4)."""
    images = []
    for op in ops:
        image = [(op.apply_to_xyz(list(xyz))[i]) % 1.0 for i in range(3)]
        if not any(all(min(abs(a - b), 1 - abs(a - b)) < _MAGNETIC_MATCH_ATOL
                       for a, b in zip(image, seen)) for seen in images):
            images.append(image)
    return len(images)


def magnetic_reading(model: FullProfModel, phase: FullProfPhase, *,
                     partners: list | None = None) -> MagneticReading | str:
    """A ``Jbt = ±1`` phase as moments on a nuclear phase, or why it is not one.

    Returns a :class:`MagneticReading` or the **reason** it is refused, as one
    sentence :func:`to_structure` quotes by phase. Everything here is read
    from the FullProf manual's own statement of the format, never from a
    program, and each condition is the manual's:

    * **Jbt = ±1 is a pure magnetic phase** whose "scale factor and structural
      parameters must be constrained to have the same values … that their
      crystallographic counterpart", so it is read as the moments of a
      nuclear phase *of this file*: the one ``Jbt = 0`` phase in **the same
      cell**, every magnetic atom on one of its sites (same position, same
      B, which is Biso plus the phase's overall ``Bov``), and the two phases' ``Scale × f²`` equal, f being the Occ factor
      :func:`occupancy_factor` measures — the intensity of each is
      Scale·f²·|orbit sum|², so that product is what must agree for the merged
      model to predict the file's magnetic intensity. A nuclear phase in the
      chemical cell beside a magnetic one in the supercell has no partner here.
    * **In the magnetic cell, k = 0.** "If the propagation vector k is
      commensurate one can use the magnetic unit cell and S_kj can be
      identified with the magnetic moment at site j … with Ψ_kj = 0": so no
      propagation vector other than (0, 0, 0), every MSYM phase and every
      atom's MagPh zero, and the imaginary components Ix Iy Iz zero. Anything
      else is the **Fourier-component** form (S_k = ½(R_k + i I_k)
      exp(−2πi MagPh)), which rietx's model — one real moment per site — has
      no shape for; refused by name.
    * **Isy = −1, one matrix per operator, each an axial action.** A
      SYMM/MSYM pair is a Shubnikov operation exactly when the moment matrix
      is ε·det(R)·R with ε = ±1, ε being the time reversal. The manual allows
      any matrix (a representation need not be a group), so one that is not
      axial is refused rather than guessed at. ``Isy = −2`` states basis
      functions of irreducible representations, not operators: refused. So is
      ``Cen = 2``, under which the listed operators are half the group and the
      inversion's moment action is not written.
    * The moments are "components along the crystallographic axis …, in units
      of Bohr magnetons", "with respect to a basis of unit vectors along the
      crystallographic unit cell" — magCIF's crystal-axis basis, so they carry
      over unchanged. ``Jbt = −1`` states them as (µ, φ, θ), "φ and θ …
      spherical angles", φ from X and θ from Z, which "works only if the Z
      axis is perpendicular to the XY plane"; the manual does not say whether
      the in-plane frame is (a, b) or a Cartesian one, and the two differ
      wherever γ ≠ 90°, so only an orthogonal cell is read.
    * The species is a magnetic form-factor label, ``M`` + element + charge
      (``MCR3``); it names the ion (``Cr3+``). Any other label is refused.
    * A soft moment constraint, a diagonal β, and a tie between moment
      columns are each something the built phase cannot carry, so each is a
      refusal naming it.

    ``partners`` replaces :attr:`FullProfModel.nuclear_phases` as the phases
    a counterpart is looked for in, and ``partner`` then indexes it. A
    ``Jbt = ±10`` phase is read by passing its magnetic half (from
    :func:`combined_reading`) with ``partners=[phase]``: its own nuclear half
    is the only counterpart it has.
    """
    import gemmi
    import numpy as np

    from ...crystallography.symmetry import expand_positions

    if phase.isy != -1:
        return (f"Isy = {phase.isy} states basis functions of irreducible "
                f"representations (BASR/BASI), not symmetry operators, and a "
                f"combination of basis functions is not a magnetic space group")
    if not phase.atoms:
        return ("it states no magnetic site, so there is no moment to put on a "
                "nuclear phase, and a magnetic group with no moment constrains "
                "nothing")
    sym = phase.magnetic
    if sym.cen != 1:
        return (f"Cen = {sym.cen}: the listed operators are half the group, and "
                f"the moment action of the inversion that completes it is not "
                f"written in the file")
    if sym.magmat != 1:
        return (f"MagMat = {sym.magmat}: more than one moment matrix per "
                f"operator is a representation, not one magnetic operation")
    if any(any(abs(v) > 0 for v in k) for k, _ in phase.propagation_vectors):
        ks = "; ".join(str(tuple(k)) for k, _ in phase.propagation_vectors)
        return (f"propagation vector {ks}: a moment stated per k is the "
                f"Fourier-component form, which rietx's magnetic model (one "
                f"real moment per site, in the magnetic cell) has no shape for "
                f"— restate the structure in its magnetic cell with k = 0 (a "
                f"propagation vector is WP-1918's, issue #757)")
    operations: list[str] = []
    ops = []
    for symm, (msym,) in sym.operators:
        try:
            op = gemmi.Op(symm.strip()[4:].strip().lower().replace(" ", ""))
            m, ph = _parse_msym(msym)
        except (RuntimeError, ValueError) as exc:
            return f"{symm!r} / {msym!r} cannot be read as an operator: {exc}"
        if abs(ph) > 0:
            return (f"{msym!r} carries the magnetic phase {ph}: a phase is the "
                    f"Fourier-component form, not one real moment per site")
        r = [[v // gemmi.Op.DEN for v in row] for row in op.rot]
        det = round(float(np.linalg.det(np.array(r, dtype=float))))
        axial = [[det * v for v in row] for row in r]
        if m == axial:
            eps = "+1"
        elif m == [[-v for v in row] for row in axial]:
            eps = "-1"
        else:
            return (f"{symm!r} with {msym!r}: the moment matrix is not "
                    f"±det(R)·R, so the pair is not a Shubnikov operation — a "
                    f"magnetic representation need not be a group, and reading "
                    f"it as one would be a guess about the physics")
        operations.append(f"{op.triplet()},{eps}")
        ops.append(op)

    nuclear = model.nuclear_phases if partners is None else partners
    same_cell = [i for i, n in enumerate(nuclear)
                 if all(abs(n.cell[k].value - phase.cell[k].value)
                        <= _MAGNETIC_MATCH_ATOL for k in _CELL_COLUMNS)]
    if len(same_cell) != 1:
        return (f"{len(same_cell)} nuclear phases of this file share its cell "
                f"({', '.join(f'{phase.cell[k].value:g}' for k in _CELL_COLUMNS)}), "
                f"and exactly one is the counterpart a pure magnetic phase's "
                f"moments belong to — a nuclear phase stated in the chemical "
                f"cell beside a magnetic one in the supercell is refused here "
                f"(build the supercell with magnetic_supercell, or read a magCIF)")
    partner = nuclear[same_cell[0]]
    orthogonal = all(abs(phase.cell[k].value - 90.0) <= _MAGNETIC_MATCH_ATOL
                     for k in ("alpha", "beta", "gamma"))
    if phase.jbt == -1 and not orthogonal:
        return ("Jbt = -1 states each moment as (M, phi, theta) and the manual "
                "does not say whether phi is measured in the (a, b) plane's own "
                "axes or a Cartesian frame, which differ on a cell that is not "
                "orthogonal")
    try:
        nuclear_sg = gemmi.SpaceGroup(partner.space_group)
        occupancy = _check_occupancies(partner)
    except (FullProfPcrError, ValueError) as exc:
        # gemmi raises ValueError on a symbol it cannot parse; returned as a
        # reason, like every other refusal here, so to_structure names the file.
        return f"its counterpart {partner.name!r} does not build: {exc}"
    moments: dict = {}
    reduced: list[float] = []
    moment_codes: list[int] = []
    for atom in phase.atoms:
        v = atom.values
        label = f"magnetic site {atom.label!r}"
        ion = re.fullmatch(r"M([A-Z]{1,2})(\d)", atom.species_raw.strip().upper())
        if ion is None:
            return (f"{label} has the form-factor label {atom.species_raw!r}, "
                    f"which is not M + element + charge (MCR3), so it names no "
                    f"ion rietx's magnetic form factors carry")
        for key, what in (("m4", "Ix"), ("m5", "Iy"), ("m6", "Iz")):
            if abs(v[key].value) > 0:
                return (f"{label} states the imaginary component {what} = "
                        f"{v[key].value}: that is the Fourier-component form "
                        f"S_k = (R_k + i I_k)/2, not one real moment per site")
        if abs(v["magph"].value) > 0:
            return (f"{label} states MagPh = {v['magph'].value}: a magnetic "
                    f"phase is the Fourier-component form")
        if any(abs(v[k].value) > 0 for k in ("m7", "m8", "m9")):
            return (f"{label} states a diagonal beta, an anisotropic magnetic "
                    f"Debye-Waller factor the nuclear site does not carry")
        xyz = [v[k].value for k in ("x", "y", "z")]
        hits = [j for j, a in enumerate(partner.atoms)
                if all(min(abs(a.values[k].value - c) % 1.0,
                           1 - abs(a.values[k].value - c) % 1.0)
                       <= _MAGNETIC_MATCH_ATOL for k, c in zip("xyz", xyz))]
        if len(hits) != 1:
            return (f"{label} at {tuple(xyz)} sits on {len(hits)} sites of "
                    f"{partner.name!r}, where its moment needs exactly one")
        site = partner.atoms[hits[0]]
        # FullProf adds each phase's overall B to its own atoms, so the B of a
        # site is Biso + Bov on both sides (WP-2058, Mike's session on #1075)
        b_m, bov_m = v["biso"].value, _stated(phase, "bov")
        b_n, bov_n = site.values["biso"].value, _stated(partner, "bov")
        if abs((b_n + bov_n) - (b_m + bov_m)) > _MAGNETIC_MATCH_ATOL:
            return (f"{label} has B = {b_m + bov_m:g} (Biso {b_m:g} + Bov "
                    f"{bov_m:g}) and its site {site.label!r} in "
                    f"{partner.name!r} has B = {b_n + bov_n:g} (Biso {b_n:g} + "
                    f"Bov {bov_n:g}); the manual requires them constrained "
                    f"equal, and one B is all the built site has")
        m_mag = _orbit_size(ops, xyz)
        m_nuc = len(expand_positions(nuclear_sg, np.array(xyz)))
        if m_mag != m_nuc:
            return (f"{label} has {m_mag} images under the listed operators and "
                    f"{m_nuc} under {partner.space_group!r}: the file gives the "
                    f"other {m_nuc - m_mag} no moment, which a magnetic space "
                    f"group on the nuclear phase cannot state")
        reduced.append(v["occ"].value * len(ops) / m_mag)
        rx_, ry_, rz_ = (v[k].value for k in ("m1", "m2", "m3"))
        if phase.jbt == -1:
            mu, phi, theta = rx_, math.radians(ry_), math.radians(rz_)
            rx_, ry_, rz_ = (mu * math.sin(theta) * math.cos(phi),
                             mu * math.sin(theta) * math.sin(phi),
                             mu * math.cos(theta))
        element, charge = ion.groups()
        moments[hits[0]] = ((rx_, ry_, rz_),
                            f"{element.capitalize()}{charge}+",
                            any(v[k].vary for k in ("m1", "m2", "m3")))
        moment_codes += [v[k].code.number for k in ("m1", "m2", "m3")
                         if v[k].code is not None]
    if phase.soft_moment_constraints:
        return (f"{len(phase.soft_moment_constraints)} soft moment constraint"
                f"{'' if len(phase.soft_moment_constraints) == 1 else 's'}, "
                f"a restraint the built phase does not carry")
    tied = sorted({n for n in moment_codes if moment_codes.count(n) > 1})
    if tied:
        return (f"moment columns share refinement parameter"
                f"{'' if len(tied) == 1 else 's'} {tied}, a tie the built "
                f"phase's moment DOFs do not reproduce")
    f_m = max(reduced, key=abs)
    limit = _OCCUPANCY_REFUSED_FROM - 1e-12
    if f_m == 0.0 or any(abs(r - f_m) >= limit * abs(f_m) for r in reduced):
        return (f"its Occ column does not reduce to one factor "
                f"({', '.join(f'{r:.4f}' for r in reduced)})")
    s_m = phase.profile["scale"].value * f_m ** 2
    s_n = partner.profile["scale"].value * occupancy.factor ** 2
    if s_m != s_n and abs(s_m - s_n) >= limit * max(abs(s_n), abs(s_m)):
        return (f"its Scale x f^2 is {s_m:.6g} and {partner.name!r}'s is "
                f"{s_n:.6g}; the manual requires the two constrained equal, and "
                f"one scale is all the built phase has, so its moments would "
                f"come out scaled by {math.sqrt(s_m / s_n) if s_n else float('inf'):.4g}")
    off = abs(s_m - s_n) / max(abs(s_n), abs(s_m)) if s_m != s_n else 0.0
    printing = [_scale_f2_rounding(phase, reduced),
                _scale_f2_rounding(partner, list(occupancy.ratios))]
    return MagneticReading(
        partner=same_cell[0], operations=operations, moments=moments,
        occ_spread=max(_below_another(phase.atoms, reduced, f_m).values(),
                       default=0.0),
        scale_spread=(off if None not in printing
                      and off > sum(printing) + 1e-12 else 0.0))


def _refined_apart(phase: FullProfPhase, partner: FullProfPhase,
                   reading: MagneticReading) -> list[str]:
    """What a ``Jbt = ±1`` phase refines under a codeword its nuclear phase does
    not share, of the quantities the built phase holds once: Scale, Bov, the
    cell, and each magnetic site's position and Biso.

    :func:`magnetic_reading` holds their *values* equal, as the manual asks, so
    the numbers come over, and the freedom to refine the two apart does not.
    """
    def own(value: Value | None, theirs: Value | None) -> bool:
        code = None if value is None else value.code
        other = None if theirs is None else theirs.code
        return code is not None and (other is None or other.number != code.number)

    out = [name for name, key in (("Scale", "scale"), ("Bov", "bov"))
           if own(phase.profile.get(key), partner.profile.get(key))]
    if any(own(phase.cell[k], partner.cell[k]) for k in _CELL_COLUMNS):
        out.append("the cell")
    # `magnetic_reading` fills `moments` in the order of the phase's atoms
    for atom, j in zip(phase.atoms, reading.moments, strict=False):
        out += [f"{name} of {atom.label!r}"
                for name, key in (("x", "x"), ("y", "y"), ("z", "z"), ("Biso", "biso"))
                if own(atom.values.get(key), partner.atoms[j].values.get(key))]
    return out


def _moment_sites(phase: FullProfPhase) -> list:
    """The sites of a ``Jbt = ±10`` phase that state a moment (``N_t = ±1``)."""
    return [atom for atom in phase.atoms if atom.n_t != 0]


def combined_reading(model: FullProfModel, phase: FullProfPhase
                     ) -> MagneticReading | str | None:
    """A ``Jbt = ±10`` phase's moments on its own sites, or why they are not.

    The manual's ``Jbt = ±10`` (Rodríguez-Carvajal 2001, p. 90) is a phase that "can contain nuclear
    and magnetic contributions", its atoms in LINE 25b (p. 105): every site's
    nuclear columns, and a moment line on the sites whose ``N_t`` is ±1. That
    is exactly a ``Jbt = 0`` phase and the ``Jbt = ±1`` phase restating it
    written as one block, so it is read by splitting it into those two halves
    and handing the magnetic half to :func:`magnetic_reading` with the phase
    itself as the only counterpart — one rule, so a ``Jbt 0`` + ``Jbt 1`` pair
    and the same structure as one ``Jbt 10`` phase cannot read differently.

    ``None`` where no site states a moment and no magnetic symmetry is given:
    the manual's X-ray use of LINE 25b, a nuclear phase. A reason string where
    the phase cannot be read, quoted by :func:`to_structure`, beyond those of
    :func:`magnetic_reading`:

    * ``Mag`` and ``N_t`` disagree on whether a site carries a moment
      ("If N_t = 1 give the lines (a), (b), (c) and (d)"; ``Mag`` is the
      ordinal of the moment matrix applied to it, 0 for none, p. 102);
    * the symmetry is a ``Mag`` comment with LINE 23a's time-reversal flags,
      which are keyed to "the same [order] as in CODFIL.out" (p. 96), an order
      FullProf prints and the ``.pcr`` does not state;
    * a site states a moment and no magnetic symmetry is given at all;
    * a propagation vector is given, even k = 0: FullProf computes the
      magnetic part on the fundamentals only when none is (p. 90), and fp2k
      8.20's pattern did not move with the moment when k = 0 was stated;
    * the symbol extinguishes a reflection its lattice allows, or the SYMM
      list is not a tabulated group (:func:`_combined_group`).

    Where it reads, the built phase's space group is the group of the SYMM
    list (:attr:`MagneticReading.space_group`), the symbol having only
    generated the reflections. ``Jbt = -10`` makes the moment line spherical
    (``M``, φ, θ) under ``N_t = 1``. The positive arm is FullProf's own: the
    same structure as a ``Jbt 0`` + ``Jbt 1`` pair, as one ``Jbt 10`` phase
    (``P -1`` over the P 2₁/c operators) and as one ``Jbt -10`` phase gave the
    same calculated pattern in fp2k 8.20, within 0.09 counts of ~5000.
    """
    sites = _moment_sites(phase)
    for atom in phase.atoms:
        mag = int(atom.flags[0])
        if (mag != 0) != (atom.n_t != 0):
            return (f"site {atom.label!r} states Mag = {mag} and N_t = "
                    f"{atom.n_t}, which disagree on whether it carries a "
                    f"moment")
    if phase.time_reversal:
        return ("its magnetic symmetry is a 'Mag' comment with LINE 23a's "
                "time-reversal flags, which follow the order FullProf lists the "
                "space group's operators in its own output file (manual p. 96) "
                "— an order the .pcr does not state; restate the phase with "
                "Isy = -1 SYMM/MSYM pairs")
    if not sites and phase.magnetic is None:
        return None
    if phase.magnetic is None:
        return (f"{len(sites)} site(s) state a moment and the phase gives no "
                f"magnetic symmetry (Isy = 0 with no 'Mag' comment)")
    sym = phase.magnetic
    half = FullProfPhase(
        index=phase.index, name=phase.name,
        control={**phase.control, "jbt": 1 if phase.jbt > 0 else -1},
        space_group=phase.space_group, space_group_raw=phase.space_group_raw,
        atoms=[FullProfAtom(
            label=atom.label, species_raw=atom.species_raw,
            species=atom.species, flags=atom.flags[:2],
            values={**atom.values, **{k: Value(value=0.0, codeword=0.0)
                                      for k in ("m7", "m8", "m9")}})
            for atom in sites],
        magnetic=sym, profile=phase.profile, cell=phase.cell,
        propagation_vectors=phase.propagation_vectors,
        soft_moment_constraints=phase.soft_moment_constraints)
    if any(any(abs(v) > 0 for v in k) for k, _ in phase.propagation_vectors):
        # The propagation vector is the more basic refusal, and the one whose
        # remedy is named, so it is given before the operator-list tests.
        return magnetic_reading(model, half, partners=[phase])
    if phase.propagation_vectors:
        return (f"it declares Nvk = {phase.nvk} with k = 0. FullProf computes a "
                f"Jbt ±10 phase's magnetic intensity on the fundamental "
                f"reflections only when no propagation vector is given (manual "
                f"p. 90), and fp2k 8.20 bears that out: with k = (0, 0, 0) "
                f"stated, flipping a moment changes its calculated pattern by "
                f"nothing (measured), so the refinement this file records had no "
                f"magnetic scattering there. Give Nvk = 0")
    if phase.isy != -1 or sym.cen != 1:
        return magnetic_reading(model, half, partners=[phase])
    group, why = _combined_group(phase)
    if why is not None:
        return why
    built = dataclasses.replace(phase, space_group=group)
    reading = magnetic_reading(model, dataclasses.replace(half, space_group=group),
                               partners=[built])
    if isinstance(reading, MagneticReading):
        reading.space_group = group
    return reading


def _lattice_absent(hkl, centrings) -> bool:
    """Whether the lattice centring alone extinguishes ``hkl`` (Σ e^{2πi h·t} = 0).

    The structure factor of the centring translations t alone, F(h) = Σ e^{2πi
    h·t}: it vanishes exactly where the lattice type is systematically absent
    (the centred-lattice reflection conditions of *International Tables for
    Crystallography* Vol. A, Hahn ed., 2005).
    """
    import cmath

    import gemmi

    total = sum(cmath.exp(2j * math.pi * sum(h * t / gemmi.Op.DEN
                                              for h, t in zip(hkl, c, strict=True)))
                for c in centrings)
    return abs(total) < 1e-9


def _combined_group(phase: FullProfPhase) -> tuple[str | None, str | None]:
    """The space group a ``Jbt = ±10`` phase's SYMM list states, or why not.

    FullProf builds the phase's structure factor from the listed operators and
    generates its reflections from the symbol ("The reflections … will be
    generated according to the space group symbol", Rodríguez-Carvajal 2001,
    manual p. 95), so the two play different parts and FullProf's own examples
    write an extinction-free symbol (``I -1``) over the full operator list. Two conditions make that
    reading the one FullProf computed, both measured with fp2k 8.20:

    * the **symbol extinguishes nothing its lattice does not**. A symbol with a
      glide or screw drops those reflections for the magnetic part too: a
      ``P 1 21/c 1`` symbol over a primed c-glide lost the magnetic (001) the
      moments give, 2062 counts against the same structure as a ``Jbt 0`` +
      ``Jbt 1`` pair, while ``P -1`` over the same operators matched the pair to
      print precision;
    * the listed operators with the symbol's lattice centring **are a group**
      gemmi tabulates, which is then the built phase's space group.

    Returns ``(symbol, None)``, the extended H-M symbol, or ``(None, reason)``.
    """
    import gemmi

    try:
        symbol = gemmi.SpaceGroup(phase.space_group).operations()
        listed = [gemmi.Op(symm.strip()[4:].strip().lower().replace(" ", ""))
                  for symm, _ in phase.magnetic.operators]
    except (RuntimeError, ValueError) as exc:
        return None, f"its symbol or a SYMM operator cannot be read: {exc}"
    centrings = [list(c) for c in symbol.cen_ops]
    # |h|, |k|, |l| <= 4 is enough, not a tuned bound: a glide or screw
    # condition shows at an index of 1 or 2 along its axis, so every
    # systematic absence the symbol adds to its lattice's has a member inside.
    extinct = [hkl for hkl in itertools.product(range(-4, 5), repeat=3)
               if any(hkl) and symbol.is_systematically_absent(list(hkl))
               and not _lattice_absent(hkl, centrings)]
    if extinct:
        return None, (f"its symbol {phase.space_group!r} extinguishes reflections its "
                f"lattice allows ({len(extinct)} with |h|,|k|,|l| <= 4, e.g. "
                f"{extinct[0]}), and FullProf generates a Jbt ±10 phase's "
                f"reflections from the symbol, magnetic ones included — so the "
                f"refinement had no magnetic intensity there whatever the moments "
                f"(measured with fp2k 8.20). The symbol FullProf's own examples "
                f"write here is the lattice's extinction-free one (P -1, I -1) "
                f"over the full SYMM list")
    # The zero translation is the identity already listed; gemmi counts a
    # second copy of it as a second centring.
    seeds = listed + [gemmi.Op("x,y,z").translated(c) for c in centrings
                      if any(c)]
    group = gemmi.GroupOps(seeds)
    stated = len(group.sym_ops)
    group.add_missing_elements()
    found = gemmi.find_spacegroup_by_ops(group)
    if len(group.sym_ops) != stated or found is None:
        return None, (f"its {len(listed)} SYMM operators with the lattice of "
                f"{phase.space_group!r} "
                + ("are not closed under composition, so they are not a space "
                   "group" if len(group.sym_ops) != stated else
                   "form no tabulated space-group setting")
                + ", and the built phase needs the group the structure factor "
                  "was computed under")
    return normalize_space_group(found.xhm()), None


#: The atom columns :func:`to_structure` puts on a :class:`~rietx.schemas.Atom`
#: and whose codeword can therefore state a tie that has somewhere to go. The
#: magnetic moment columns are deliberately absent: their phase is refused
#: whole, so a tie among them is reported by that refusal, not this one.
_TIED_ATOM_COLUMNS = ("x", "y", "z", "biso", "occ")


def nuclear_parameter_ties(phase: FullProfPhase, where: str | None = None
                           ) -> tuple[list[str], list[str]]:
    """Which of a nuclear phase's codeword ties rietx reproduces, and which not.

    A ``.pcr`` writes a tie by giving two values the **same parameter number**
    in their codewords (``Code.number``), signed by ``Code.multiplier``. rietx
    reproduces some of those by construction and cannot express others on a
    :class:`~rietx.schemas.Structure` at all, and the difference decides whether
    a built structure has the same number of free parameters as the fit it came
    from. Returns ``(carried, dropped)``, each a list of human-readable group
    descriptions.

    **Carried** — a group whose members are all *coordinates of one atom*.
    ``ParameterTable._collect_atom_coords`` gives each site one ``dof.k`` per
    site-symmetry-allowed direction and writes x, y, z as affine rows onto them,
    so ``x = y = z`` on a cubic ``32e`` site is already one free parameter and
    re-declaring it would be redundant. This is *checked*, not assumed: the
    site's DOF count is re-derived here and the group is only called carried
    where rietx's freedom is no larger than FullProf's. Both real cases in the
    corpus land here — ``corpus file 4``'s O1 ties x, y and z to parameter 41
    on ``F d -3 m:2``'s 32e site (one DOF), and ``corpus file 3`` ties
    O1's and O2's x to their y (parameters 56 and 57) on ``P 42/m n m``'s 4f
    (one DOF each). The phase's **cell** ties are the same kind of shared-number
    tie, but whether rietx reproduces one turns on the space group rather than on
    a site's DOFs, so they are analysed by :func:`cell_parameter_ties` against
    ``crystallography.symmetry.cell_constraints`` — the one authority on which
    edges a setting holds equal — not here. The corpus's ``a = b`` (parameter 5,
    tetragonal) and ``a = b = c`` (parameter 40, cubic) land carried there
    because their symmetry ties the edges; the same codewords under an
    orthorhombic or triclinic symbol do not, and are reported dropped.

    **Dropped** — anything else, and the two that matter are a group spanning
    **two atoms** (a shared ``Biso`` across sites) and a group involving a
    non-coordinate column. Neither is derivable from symmetry, so nothing on the
    built ``Structure`` would hold them together and the refinement would carry
    strictly more free parameters than FullProf's did.

    Being dropped does not decide whether :func:`to_structure` refuses. That
    turns on whether the caller can put the tie back in one unambiguous call,
    which :func:`atom_tie_recoverability` answers per group: a recoverable drop
    reports, an ambiguous one refuses.
    """
    import gemmi

    from ...crystallography.wyckoff import coordinate_basis, stabilizer_rotations

    where = where or f"phase {phase.index} ({phase.name!r})"
    groups: dict[int, list[tuple[int, str, str, float]]] = {}
    for atom_index, atom in enumerate(phase.atoms):
        for column in _TIED_ATOM_COLUMNS:
            value = atom.values.get(column)
            if value is None:
                continue
            code = value.code
            if code is None:
                continue
            groups.setdefault(code.number, []).append(
                (atom_index, atom.label, column, code.multiplier))

    try:
        sg = gemmi.SpaceGroup(phase.space_group)
    except Exception:  # the symbol is refused with a better message elsewhere
        sg = None

    def dof_count(atom_index: int) -> int | None:
        """How many free coordinates rietx will give this site, or None."""
        if sg is None:
            return None
        atom = phase.atoms[atom_index]
        try:
            xyz = [atom.values[k].value for k in ("x", "y", "z")]
            return len(coordinate_basis(stabilizer_rotations(sg, xyz)))
        except Exception:
            return None

    carried: list[str] = []
    dropped: list[str] = []
    for number in sorted(groups):
        members = groups[number]
        if len(members) < 2:
            continue
        described = ", ".join(
            f"{label}.{column}(x{multiplier:+g})"
            for _, label, column, multiplier in members)
        text = f"parameter {number}: {described}"
        atom_indices = {m[0] for m in members}
        columns = {m[2] for m in members}
        if len(atom_indices) == 1 and columns <= {"x", "y", "z"}:
            # One site's coordinates. rietx's site-symmetry DOFs already unify
            # them — but only where its DOF count is no larger than the number
            # of distinct parameters FullProf spent on this site's coordinates.
            atom_index = next(iter(atom_indices))
            atom = phase.atoms[atom_index]
            fullprof_free = {
                value.code.number
                for k in ("x", "y", "z")
                if (value := atom.values.get(k)) is not None
                and value.code is not None}
            n_dof = dof_count(atom_index)
            if n_dof is not None and n_dof <= len(fullprof_free):
                carried.append(text)
                continue
        dropped.append(text)
    return carried, dropped


def atom_tie_recoverability(phase: FullProfPhase) -> dict[str, bool]:
    """For each tie :func:`nuclear_parameter_ties` drops, can the caller restore it?

    Keyed by the same ``parameter N: ...`` description that function returns, so
    the two compose. The value answers the only question that decides whether
    dropping a tie is a *stated, recoverable loss* or a reading the reader would
    have to choose between — the distinction ``io/CLAUDE.md`` draws between
    reporting and refusing.

    ``True`` where the constraint can be re-declared on the ``Refinement`` with
    one unambiguous call, measured rather than assumed:

    * a group in ``biso`` or ``occ`` alone — those are direct parameter paths
      (``phases.i.atoms.j.biso``), and ``Refinement.tie_equal`` accepts a
      cross-atom pair of them.
    * a group in **one** coordinate column where every site involved has
      **exactly one** DOF — the site's only freedom is ``dof.0``, so the
      correspondence between the two paths is forced rather than picked. Note
      the call must be written on the ``dof.k`` paths, not the ``.x``/``.y``/
      ``.z`` columns the group description names: a coordinate column already
      follows its own dof by site symmetry, and ``tie_equal`` refuses to
      outrank that. The three user-facing strings say so.

    ``False`` where writing the call would mean choosing:

    * a group spanning **different** columns (``A.x`` to ``B.y``, and equally
      ``A.x`` to ``A.y`` on one atom — the branch is ``len(columns) != 1``):
      coordinates refine through site-symmetry directions, and two ``dof``
      bases are not the same direction, so which index stands for the tied
      direction is a decision the file does not make.
    * a coordinate group touching a site whose DOF count is not 1 — with two or
      more DOFs the index correspondence is again a choice, and with none there
      is no path to tie.

    The corpus reaches none of these: its three shared-number groups are all
    *single-atom* coordinate ties, which :func:`nuclear_parameter_ties` carries.
    So this function's job is to keep a case the corpus cannot reach from being
    decided by accident — the same argument that moved the cell ties onto
    ``cell_constraints`` rather than onto corpus faith.
    """
    import gemmi

    from ...crystallography.wyckoff import coordinate_basis, stabilizer_rotations

    groups: dict[int, list[tuple[int, str, str, float]]] = {}
    for atom_index, atom in enumerate(phase.atoms):
        for column in _TIED_ATOM_COLUMNS:
            value = atom.values.get(column)
            if value is None or value.code is None:
                continue
            groups.setdefault(value.code.number, []).append(
                (atom_index, atom.label, column, value.code.multiplier))

    try:
        sg = gemmi.SpaceGroup(phase.space_group)
    except Exception:
        sg = None

    def dof_count(atom_index: int) -> int | None:
        if sg is None:
            return None
        atom = phase.atoms[atom_index]
        try:
            xyz = [atom.values[k].value for k in ("x", "y", "z")]
            return len(coordinate_basis(stabilizer_rotations(sg, xyz)))
        except Exception:
            return None

    out: dict[str, bool] = {}
    for number in sorted(groups):
        members = groups[number]
        if len(members) < 2:
            continue
        described = ", ".join(
            f"{label}.{column}(x{multiplier:+g})"
            for _, label, column, multiplier in members)
        text = f"parameter {number}: {described}"
        columns = {m[2] for m in members}
        if len(columns) != 1:
            out[text] = False
            continue
        (column,) = columns
        if column in ("biso", "occ"):
            out[text] = True
            continue
        out[text] = all(
            dof_count(index) == 1 for index in {m[0] for m in members})
    return out


def _symmetry_reproduces(space_group: str, target: str, source: str) -> bool:
    """Would this phase's own symmetry tie cell edge ``target`` to ``source``?

    A ``.pcr`` ties two cell parameters the same way it ties two coordinates —
    one shared ``Code.number`` — but rietx carries such a tie on a
    :class:`~rietx.schemas.Structure` only where the space group's own metric
    already holds the edges equal, which
    ``crystallography.symmetry.cell_constraints`` is the authority on. ``b = a``
    is rietx's own constraint under a tetragonal or cubic setting, so the built
    cell states exactly what the file did and there is nothing to report; under
    an orthorhombic or triclinic one it is not, and the built ``b`` refines away
    from an ``a`` the file tied it to — a free parameter FullProf did not spend.

    Ties are followed to their **root**, because a cubic constraint table names
    ``b -> a`` and ``c -> a`` but not ``c -> b``, yet a codeword shared by ``b``
    and ``c`` is one parameter and both root to ``a``. An angle pair is also
    reproduced where symmetry fixes *both* at the same value — they then move
    together by not moving at all, which is what the file said.

    This is the same discriminator ``io/projects/topas.py`` makes for
    ``TOPAS_CELL_COUPLING_DROPPED``, one reader over, so the two agree on the same
    defect. A symbol this package cannot resolve returns ``False``, i.e.
    **report**: not being able to show the model carries the tie is not the same
    as showing it does.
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

    if target in cons.ties and root(target) == root(source):
        return True
    fixed = cons.fixed_angles
    return target in fixed and source in fixed and fixed[target] == fixed[source]


def cell_parameter_ties(phase: FullProfPhase, where: str | None = None
                        ) -> tuple[list[str], list[str]]:
    """Which of a nuclear phase's **cell** codeword ties rietx reproduces.

    The cell analogue of :func:`nuclear_parameter_ties`. FullProf ties two cell
    parameters by giving them one ``Code.number``, signed by ``Code.multiplier``:
    ``51.00000`` on both ``a`` and ``b`` ties ``a = b``, while ``52.00000`` on
    ``b`` against ``51.00000`` on ``a`` ties ``b = 2a`` — a scaled relation, not
    an equality. Whether rietx reproduces such a tie is decided entirely by the
    space group, through :func:`_symmetry_reproduces`, and *not* by any site's
    DOFs. Returns ``(carried, dropped)``, each a list of human-readable group
    descriptions.

    **Carried** — a group whose members share one multiplier (so the tie is an
    *equality*) and whose edges ``cell_constraints`` already holds equal: ``a =
    b`` on a tetragonal cell, ``a = b = c`` on a cubic one. rietx's own metric
    carries these, so re-declaring them is redundant and the built cell has the
    free parameters the file refined.

    **Dropped** — anything the setting does not already hold: ``a = b`` under an
    orthorhombic or triclinic symbol (symmetry leaves both free — the reviewer's
    round-three case), or any scaled relation such as ``b = 2a`` (symmetry only
    *equates* edges, so it never expresses a multiplier), which stays dropped
    even under a symbol that ties the edges. A dropped cell tie means the built
    ``Cell`` carries one more free length or angle than the refinement did.
    """
    where = where or f"phase {phase.index} ({phase.name!r})"
    groups: dict[int, list[tuple[str, float]]] = {}
    for key in _CELL_COLUMNS:
        value = phase.cell.get(key)
        if value is None:
            continue
        code = value.code
        if code is None:
            continue
        groups.setdefault(code.number, []).append((key, code.multiplier))

    carried: list[str] = []
    dropped: list[str] = []
    for number in sorted(groups):
        members = groups[number]
        if len(members) < 2:
            continue
        described = ", ".join(
            f"{key}(x{multiplier:+g})" for key, multiplier in members)
        text = f"parameter {number}: {described}"
        ref_key, ref_multiplier = members[0]
        # compared exactly: one parameter number and one multiplier are one
        # codeword, which decode_codeword turns into one float
        equality_reproduced = all(
            multiplier == ref_multiplier
            and _symmetry_reproduces(phase.space_group, key, ref_key)
            for key, multiplier in members[1:])
        (carried if equality_reproduced else dropped).append(text)
    return carried, dropped


# ------------------------------------------------------------ LINE-47 limits


@dataclass(frozen=True)
class LimitReading:
    """Where one ``Nre`` hard limit lands on the built model, or why it does not.

    ``value`` is the value the limit belongs to: the first, from the top of
    the file, whose codeword carries the limit's parameter number (FullProf
    manual, Rodríguez-Carvajal 2001, p. 126). ``label`` says where that value
    is, in the file's own words. ``path`` is the
    :class:`~rietx.schemas.Structure` entry the value builds, or ``None`` where
    it builds none. ``reason`` is ``None`` where the limit is applied as that
    entry's ``min`` and ``max``, and otherwise says why it is not.
    """

    limit: ParameterLimit
    value: Value
    label: str
    path: str | None
    reason: str | None

    @property
    def applied(self) -> bool:
        """The limit is the built entry's ``min`` and ``max``."""
        return self.reason is None

    @property
    def binding(self) -> bool:
        """The file's own value sits on its limit, or past it.

        FullProf holds a limited parameter inside its interval in least squares
        (``docs/practice.md`` § Limits a control file declares), so a value on
        the limit is an answer that rested on it. Compared exactly, as the file
        prints both, and read only where the value's multiplier is +1: under
        any other the value is not the parameter the limit bounds.
        """
        code = self.value.code
        if code is None or code.multiplier != 1.0:
            return False
        return not self.limit.low < self.value.value < self.limit.high

    @property
    def past(self) -> bool:
        """The file's own value lies strictly outside its limit.

        :attr:`binding` also holds on the limit itself, where the refinement
        the file records ended against it. Past it, the file's value is not
        one that FullProf's least squares could have returned under the limit.
        """
        return self.binding and not (
            self.limit.low <= self.value.value <= self.limit.high)


def _column_label(key: str) -> str:
    """A profile column as the file's comment line spells it: ``W``, ``Pref1``."""
    return key.upper() if len(key) == 1 else key.capitalize()


def _values_in_file_order(model: FullProfModel):
    """Every value a codeword can sit on, from the top of the file down.

    Yields ``(value, label, structure_index, entry)``: ``structure_index`` is
    the phase's position among the built phases (``None`` for a magnetic phase,
    which builds no phase of its own), and ``entry`` is ``(kind, …)``, which
    :func:`limit_readings` maps to a Structure path. The order is the reader's
    walk: background points, the zero-shift line, LINE 17, then each phase's
    atoms (each site's values and then its β block), scale line, width line,
    cell line, Pref/Asy line, strain coefficients and propagation vectors.
    """
    for i, (position, value) in enumerate(model.background):
        yield value, f"background point {i + 1} (2theta {position:g})", None, ("none",)
    for name in _ZERO_FIELDS:
        if name in model.zero_shift:
            yield (model.zero_shift[name], f"{name} on the zero-shift line", None,
                   ("none",))
    for key, values in model.background_coefficients.items():
        for j, value in enumerate(values):
            yield value, f"background coefficient {key}{j + 1}", None, ("none",)
    nuclear = {id(ph): i for i, ph in enumerate(model.nuclear_phases)}
    for ph in model.phases:
        si = nuclear.get(id(ph))
        where = f"phase {ph.index}"
        for j, atom in enumerate(ph.atoms):
            for column, value in atom.values.items():
                yield (value, f"{where} atom {atom.label!r} {column}", si,
                       ("atom", j, column))
            for column, value in atom.betas.items():
                yield (value, f"{where} atom {atom.label!r} {column}", si,
                       ("beta", j, column))
        for key in _SCALE_COLUMNS + _WIDTH_COLUMNS:
            if key in ph.profile:
                yield (ph.profile[key], f"{where} {_column_label(key)}", si,
                       ("profile", key))
        for key in _CELL_COLUMNS:
            if key in ph.cell:
                yield ph.cell[key], f"{where} cell {key}", si, ("cell", key)
        for key in _ASYM_COLUMNS + _AFTER_ASYM_COLUMNS:
            if key in ph.profile:
                yield (ph.profile[key], f"{where} {_column_label(key)}", si,
                       ("profile", key))
        for i, (_, codes) in enumerate(ph.propagation_vectors):
            for value in codes:
                yield (value, f"{where} propagation vector {i + 1}", si, ("none",))


def _entry_reason(model: FullProfModel, si: int | None, entry: tuple,
                  built) -> tuple[str | None, str | None]:
    """``(path, reason)`` for one value's entry before the limit's own checks.

    ``reason`` is ``None`` where the value builds an entry that refines in
    FullProf's own units, which is where the manual's mapping can hold.
    """
    kind = entry[0]
    if kind == "none" or si is None and kind != "atom":
        return None, "it builds no entry of the Structure"
    if si is not None:
        atoms = (_built_labels(model.nuclear_phases[si])[0] if built is None
                 else built[si].atoms)
    if kind == "atom":
        _, j, column = entry
        if column in ("m1", "m2", "m3"):
            path = None if si is None else f"{_atom_paths.base(si, atoms, j)}.moment"
            return path, ("a moment refines through its modulus and angles "
                          "(moment.dof), where a bound on a component binds "
                          "nothing")
        if si is None:
            return None, ("it is a column of a magnetic phase, which builds no "
                          "entry of its own")
        path = f"{_atom_paths.base(si, atoms, j)}.{column}"
        if column in ("x", "y", "z"):
            return path, ("a coordinate refines through its site's displacement "
                          "DOFs, where a bound on x, y or z binds nothing")
        if column == "occ":
            return path, ("an occupancy never maps: the file's Occ is "
                          "multiplicity-scaled, and the built occ is the site's "
                          "fraction")
        if column == "biso":
            return path, None
        return None, "it builds no entry of the Structure"
    if kind == "beta":
        return None, "it builds no entry of the Structure"
    if kind == "cell":
        return f"phases.{si}.cell.{entry[1]}", None
    key = entry[1]
    if key == "scale":
        return f"phases.{si}.scale", (
            "a phase scale never maps: rietx's scale is not in FullProf's units, "
            "which fold ATZ and the profile normalisation into it")
    if key == "bov":
        return None, "an overall B builds no entry of its own"
    if key == "pref1" and model.control.get("nor", 0) == 1 and (
            built is None or built[si].preferred_orientation is not None):
        return f"phases.{si}.preferred_orientation.r", None
    return None, ("it builds no entry of the Structure, and a limit on a "
                  "width or the zero shift is not carried")


def _undefined_at(entry: tuple, model: FullProfModel,
                  limit: ParameterLimit) -> str | None:
    """A limit whose interval reaches a value where the model is undefined.

    Root CLAUDE.md's bound rule: a bound must be a value where the model *and
    its columns* are defined. March-Dollase r has a pole at 0
    (:data:`~rietx.schemas.structure.MARCH_R_MIN`), and Caglioti W at 0 puts
    Γ_G² under its clamp at every reflection, so the U, V, W columns are zero
    there (``caglioti._MIN_GAMMA_G2``, W's floor, in deg² as FullProf's W).
    """
    from ...model.profiles.caglioti import _MIN_GAMMA_G2
    from ...schemas.structure import MARCH_R_MIN

    if entry[0] == "cell":
        # a cell length of 0 has no metric; an angle at 0 or 180 degrees has a
        # singular one (volume zero), so neither end may reach them
        if entry[1] in ("a", "b", "c"):
            if limit.low <= 0.0:
                return (f"its low end {limit.low:g} reaches a cell length of 0, "
                        f"where the metric is undefined")
        elif limit.low <= 0.0 or limit.high >= 180.0:
            end = limit.low if limit.low <= 0.0 else limit.high
            return (f"its interval end {end:g} reaches a cell angle of "
                    f"{0 if limit.low <= 0.0 else 180} degrees, where the "
                    f"metric is singular")
        return None
    if entry[0] != "profile":
        return None
    if (entry[1] == "pref1" and model.control.get("nor", 0) == 1
            and limit.low < MARCH_R_MIN):
        return (f"its low end {limit.low:g} reaches March r's pole at 0, where "
                f"the March-Dollase factor is undefined (rietx's floor is "
                f"MARCH_R_MIN = {MARCH_R_MIN:g})")
    if entry[1] == "w" and limit.low < _MIN_GAMMA_G2:
        return (f"its low end {limit.low:g} reaches Caglioti W at 0, where the "
                f"Gaussian width is clamped and the U, V, W columns are zero "
                f"(rietx's floor is {_MIN_GAMMA_G2:g} deg^2)")
    return None


def limit_readings(model: FullProfModel, built=None) -> list[LimitReading]:
    """Where each of the file's ``Nre`` hard limits lands, one per limit.

    The FullProf manual (Rodríguez-Carvajal, *An Introduction to the Program
    FullProf 2000*, July 2001, p. 126, LINE 47) gives the mapping: a limit
    goes on the value "appearing for the first time" from the top of the file
    with the parameter's codeword, and that value must carry a positive sign
    and a unit multiplier. Other values tied to it follow through their own
    multipliers, which on a Structure is the tie, carried or reported by
    :func:`cell_parameter_ties` and :func:`nuclear_parameter_ties`. The units
    are the file's own, so the limit is applied unchanged, and only to an
    entry that refines in those units: a cell length or angle (Å, degrees),
    ``biso`` (B in Å², no 8π²; moved by the ``Bov`` added to it) and March r (``Pref1`` under ``Nor = 1``).
    FullProf clamps such a parameter in least squares, not only in simulated
    annealing: Yue Wu ran fp2k 8.20 on FullProf's own ``ce1.pcr`` with a cell-a
    limit of [5.400, 5.405] Å below its converged 5.41222(3) Å, and a was held
    at 5.40500(3) Å from the first cycle (``docs/practice.md`` § Limits a
    control file declares). A file read without its limits would fit a
    different model from the one its author ran.

    A limit is **not applied**, with the reason, where:

    * its interval reaches a value where the model or its columns are
      undefined (March r or Caglioti W at 0; :func:`_undefined_at`);
    * the value builds no entry that refines in FullProf's units: a scale or an
      occupancy (never, since rietx refines neither in FullProf's units), a
      coordinate or a moment component (they refine through DOFs, where a bound
      binds nothing), a profile width, the zero shift or the background (none
      is on the Structure), or a magnetic phase's own column;
    * the value's multiplier is not +1, where the manual's mapping does not hold;
    * it is on a ``Biso`` whose phase refines ``Bov`` beside it: the built
      ``biso`` holds the sum, and no fixed interval on that is the limit;
    * ``IBOUND = 1``, a periodic boundary, which a box bound is not, and which
      no one has measured in FullProf's least squares;
    * the file's own value lies outside the interval, so the file was not
      refined under it, and a bound there would refuse the value;
    * rietx's own cell constraints tie or fix the entry by the space group,
      where a bound on it binds nothing.

    ``built`` is the list of built :class:`~rietx.schemas.Phase` objects,
    which :func:`to_structure` passes so the cell constraints and the March
    block are those of the phases it built. Without it the file's own space
    group is resolved, and ``Nor = 1`` is taken to build the March block.
    """
    model._one_pattern("Each Nre limit's landing")
    readings: list[LimitReading] = []
    nuclear = model.nuclear_phases
    for limit in model.parameter_limits:
        found = None
        for value, label, si, entry in _values_in_file_order(model):
            code = value.code
            if code is not None and code.number == limit.number:
                found = (value, label, si, entry)
                break
        if found is None:  # pragma: no cover - read_fullprof_pcr refuses it
            raise FullProfPcrError(
                f"{model.path or '<model>'}: Nre limit on parameter "
                f"{limit.number}, which no codeword in the file refines")
        value, label, si, entry = found
        # The entry's own reason first: a value that builds no entry (W, which
        # no .pcr builds an instrument for) says so, whatever its interval
        # reaches, since that is the first fact about it (Yue's review of
        # #1285). Where it builds one (March r), the interval's reason stands.
        path, why = _entry_reason(model, si, entry, built)
        reason = why or _undefined_at(entry, model, limit)
        multiplier = value.code.multiplier
        if reason is None and multiplier != 1.0:
            reason = (f"the value it belongs to carries the multiplier "
                      f"{multiplier:+g}, and the manual's mapping needs +1 "
                      f"(p. 126)")
        if reason is None and limit.ibound == 1:
            reason = ("IBOUND = 1 asks for periodic boundaries, which a box "
                      "bound is not, and FullProf's least squares under it is "
                      "unmeasured")
        if reason is None and not limit.low <= value.value <= limit.high:
            reason = (f"the file's own value {value.value:g} lies outside it, "
                      f"and a bound there would refuse the value")
        if (reason is None and entry[-1] == "biso"
                and (bov := nuclear[si].profile.get("bov")) is not None
                and bov.code is not None):
            reason = ("the file refines the phase's overall B (Bov) beside it, "
                      "and the built biso holds their sum")
        if reason is None and entry[0] == "cell":
            reason = _cell_entry_tied(nuclear[si], entry[1],
                                      None if built is None else built[si])
        readings.append(LimitReading(limit=limit, value=value, label=label,
                                     path=path, reason=reason))
    return readings


def _built_labels(phase: FullProfPhase) -> tuple[list[str], list[tuple[int, str, str]]]:
    """The labels a phase's atoms are built with, and the renames behind them.

    FullProf names an atom by its place in the list, so a repeated label, or
    one that cannot be a path segment, is legal there and renaming it loses
    nothing; a phase here refuses one (WP-2140).
    """
    labels = [atom.label for atom in phase.atoms]
    renames = renamed_labels(labels, [atom.species for atom in phase.atoms])
    for k, _, new in renames:
        labels[k] = new
    return labels, renames


def _cell_entry_tied(phase: FullProfPhase | None, key: str,
                     built) -> str | None:
    """Why a bound on cell ``key`` binds nothing under rietx's constraints.

    ``phase`` is the file's phase, ``None`` where only the built one exists
    (the writer, :func:`_limit_not_written`, asks the reader's question of
    the phase it is about to write).
    """
    from ...crystallography.symmetry import cell_constraints

    if phase is None:
        phase = built
    try:
        if built is not None:
            group = resolve_group(built.space_group, built.symmetry_operations)
        else:
            import gemmi
            group = gemmi.SpaceGroup(phase.space_group)
        cons = cell_constraints(group)
    except Exception as exc:
        return (f"the space group {phase.space_group!r} does not resolve "
                f"({exc}), so which cell entries rietx refines is unknown")
    if key in cons.ties:
        return (f"rietx ties cell {key} to cell {cons.ties[key]} by the space "
                f"group, so a bound on {key} binds nothing")
    if key in cons.fixed_angles:
        return (f"the space group fixes cell {key} at "
                f"{cons.fixed_angles[key]:g} degrees")
    return None


def _set_bounds(phases: list, reading: LimitReading,
                overall_b: dict[int, float]) -> None:
    """Set an applied limit as the ``min`` and ``max`` of the entry it names.

    A limit on a ``Biso`` moves by the ``Bov`` that phase's ``biso`` holds
    besides (``overall_b``), which :func:`limit_readings` lets through only
    where the file fixes it."""
    at = _atom_paths.locate(reading.path, phases)
    if at is None:
        _, phase, *rest = reading.path.split(".")
        index = int(phase)
        target = phases[index]
    else:
        index, j = at
        target = phases[index].atoms[j]
        rest = _atom_paths.split(reading.path).rest.split(".")
    for part in rest:
        target = target[int(part)] if part.isdigit() else getattr(target, part)
    shift = overall_b.get(index, 0.0) if rest[-1] == "biso" else 0.0
    target.min, target.max = reading.limit.low + shift, reading.limit.high + shift


def _brindley(phase: FullProfPhase, where: str) -> None:
    """Refuse a stated Brindley coefficient other than 1.

    ``Brind`` is the Brindley particle-absorption contrast factor t of a
    multi-pattern file's LINE 19-4n (Rodríguez-Carvajal, *An Introduction to
    the Program FullProf 2000*, July 2001, pp. 41 and 89; Brindley 1945,
    *Phil. Mag.* 36, 347). It divides the phase's term in the weight fraction
    W_j = (S_j Z_j M_j V_j / t_j) / Σ_i (S_i Z_i M_i V_i / t_i) and touches
    nothing else, "required for quantitative phase analysis only". A
    :class:`~rietx.schemas.Structure` has no slot for a stated t (rietx
    computes Brindley's correction from a particle radius instead), so a value
    other than 1 would be dropped from every phase fraction in silence.
    """
    brind = phase.control.get("brind", 1.0)
    if brind != 1.0:
        raise FullProfPcrError(
            f"{where}: Brind = {brind!r}, the Brindley coefficient this pattern "
            f"states for the phase. It corrects the weight fractions for "
            f"microabsorption and nothing else, and a Structure has no field "
            f"for a stated value, so building would drop it from every phase "
            f"fraction. Only Brind = 1 builds; the value stays readable on "
            f"model.patterns[N].phases[...].control.")


def _preferred_orientation(model: FullProfModel, phase: FullProfPhase,
                           where: str, parameter):
    """``Pref1``/``Pref2`` under the file's ``Nor``, as rietx's March-Dollase.

    The FullProf manual's two functions (Rodríguez-Carvajal, *An Introduction
    to the Program FullProf 2000*, July 2001, pp. 54-55), with α the angle
    between the scattering vector and the reciprocal-lattice direction
    ``Pr1 Pr2 Pr3``:

    * ``Nor = 1``, the modified March function (eq. 3.32),
      P = G₂ + (1 − G₂)·[(G₁ cos α)² + sin²α/G₁]^(−3/2). With G₂ = 0 that is
      the March-Dollase factor (Dollase 1986, *J. Appl. Cryst.* 19, 267) with
      r = G₁, which is what :class:`~rietx.schemas.PreferredOrientation`
      computes, so ``Pref1`` becomes ``r`` with its refine flag. A non-zero
      G₂, the untextured fraction, has no rietx term: refused. The formula is
      the same in every geometry, so nothing is flipped. The manual reads
      G₁ < 1 as platy and G₁ > 1 as needle-like in Bragg-Brentano and the
      opposite in Debye-Scherrer. rietx's model module agrees except for needles
      along a capillary, which it derives as r > 1. That is a reading of the
      number, and the number is carried as it stands.
    * ``Nor = 0``, the exponential function (eq. 3.31),
      P = G₂ + (1 − G₂)·exp(−G₁α²). rietx has no such function, so a non-zero
      G₁ is refused; at G₁ = 0 it is P ≡ 1 whatever G₂, and nothing is built —
      unless G₁ carries a refine codeword, which is refused for the same
      reason: the file refines a coefficient that nothing in the built model
      can take.

    The ``Nor = 1`` mapping is measured, not only read: fp2k 8.20 run on a
    synthetic tetragonal file (March-Dollase G₁ = 0.6, axes 100, 001, 110, 101)
    applies P as the mean over the reflection's symmetry equivalents, as rietx
    does, and reads ``Pr1 Pr2 Pr3`` as reciprocal-lattice indices. Its 50
    reflections above 100 counts agree with rietx's P to 1.1e-4, where the
    representative-only P is off by up to 1.9 and the axis read as a
    direct-space direction by 1.9
    (``test_nor_1_reproduces_the_preferred_orientation_fullprof_applied``).

    ``Nor = 1`` at G₁ = 1 with G₁ held is also P ≡ 1 and builds nothing, so a
    file that differs from its ``Nor = 0`` twin only in that flag reads to the
    same :class:`~rietx.schemas.Structure`.
    """
    import rietx as rx

    g1, g2 = phase.profile.get("pref1"), phase.profile.get("pref2")
    if g1 is None:
        return None
    nor = model.control.get("nor", 0)
    if nor == 0:
        if g1.value != 0.0:
            raise FullProfPcrError(
                f"{where}: Nor = 0 with Pref1 = {g1.value!r}, the exponential "
                f"preferred-orientation function P = G2 + (1-G2)*exp(-G1*alpha^2) "
                f"(FullProf manual eq. 3.31), which rietx does not have; its "
                f"March-Dollase correction is FullProf's Nor = 1. Building "
                f"without it would return intensities the refinement did not "
                f"compute.")
        if g1.codeword != 0.0:
            raise FullProfPcrError(
                f"{where}: Nor = 0 with Pref1 = 0 refined (codeword "
                f"{g1.codeword!r}): the exponential function (FullProf manual "
                f"eq. 3.31) is P = 1 at G1 = 0, but the file refines G1 under "
                f"it, and rietx has no exponential function for that refine "
                f"flag to reach. Building without it would drop a refined "
                f"parameter in silence; its March-Dollase correction is "
                f"FullProf's Nor = 1.")
        return None
    if g2 is not None and g2.value != 0.0:
        raise FullProfPcrError(
            f"{where}: Nor = 1 with Pref2 = {g2.value!r}, the untextured fraction "
            f"G2 of the modified March function (FullProf manual eq. 3.32). "
            f"rietx's March-Dollase correction is that function at G2 = 0 and has "
            f"no untextured-fraction term.")
    if g1.value == 1.0 and g1.codeword == 0.0:
        return None
    if not g1.value > 0.0:
        # The schema would clamp it onto its pole guard in silence.
        raise FullProfPcrError(
            f"{where}: Nor = 1 with Pref1 = {g1.value!r}; the March coefficient "
            f"G1 divides the function (eq. 3.32), so it is positive in any "
            f"refinement FullProf completed")
    axis =[phase.control[k] for k in ("pr1", "pr2", "pr3")]
    if not all(float(h).is_integer() for h in axis):
        raise FullProfPcrError(
            f"{where}: the preferred-orientation direction Pr1 Pr2 Pr3 = "
            f"{tuple(axis)} is not integral, and rietx's March-Dollase axis is "
            f"a reciprocal-lattice direction given by integer indices")
    return rx.PreferredOrientation(
        axis=tuple(int(h) for h in axis),
        r=parameter(g1, "Pref1, the March coefficient G1"))


def _numbered(names: dict[str, float]) -> str:
    """``U 0.2, W 0.1``: the values that are not zero, by the file's names."""
    return ", ".join(f"{k} {v:g}" for k, v in names.items() if v)


def _axis_phrase(row: dict, names: tuple) -> str:
    if names[0] not in row:
        return ""
    return f" along ({' '.join(f'{row[k].value:g}' for k in names)})"


def _orientation(phase: FullProfPhase, nor: int) -> tuple | None:
    """``(Pref1, Pref2, axis)``, or ``None`` where the function is off."""
    g1, g2 = _stated(phase, "pref1"), _stated(phase, "pref2")
    if g1 == (1.0 if nor == 1 else 0.0) and (nor == 0 or not g2):
        return None
    return g1, g2, tuple(phase.control[k] for k in ("pr1", "pr2", "pr3"))


def _phase_left_out(model: FullProfModel, phase: FullProfPhase, base: str,
                    built_from: FullProfPhase
                    ) -> tuple[list[Item], list[Item]]:
    """The corrections and settings one phase states beyond the built one.

    ``built_from`` is the nuclear phase that was built: ``phase`` itself, or
    the phase whose moments ``phase`` gave.
    """
    at = f"phase {phase.index} ({phase.name!r})"
    corrections: list[Item] = []
    settings: list[Item] = []
    own = phase is built_from
    if own and int(phase.control["irf"]) == -1:
        corrections.append(("Irf = -1, which computes the satellite reflections "
                            "alone", base, at))
    if own and phase.propagation_vectors:
        vectors = "; ".join(f"({' '.join(f'{x:g}' for x in k)})"
                            for k, _ in phase.propagation_vectors)
        corrections.append((f"satellite reflections at the propagation vector "
                            f"{vectors}", f"{base}.propagation_vector", at))
    if own and not phase.is_combined:
        subset = [a.label for a in phase.atoms if any(a.flags[:2])]
        if subset:
            corrections.append((
                f"a subset of the symmetry operators (In, Fin) applied to "
                f"{listed(subset)}, where the build applies them all",
                f"{base}.atoms", at))
    nor = int(model.control["nor"])
    if not own and (_orientation(phase, nor)
                    != _orientation(built_from, nor)):
        corrections.append((
            f"a preferred orientation Pref1 = {_stated(phase, 'pref1'):g} on the "
            f"magnetic reflections, where phase {built_from.index} has "
            f"{_stated(built_from, 'pref1'):g} and the built phase has one for "
            f"both", f"{base}.preferred_orientation", at))

    row = phase.profile
    if size := _stated(phase, "lorsiz"):
        settings.append((
            f"a size broadening LorSiz {size:g} of Size-Model "
            f"{phase.size_model or 0}{_axis_phrase(row, _SIZE_AXIS_COLUMNS)}",
            f"{base}.lor_size", at))
    strain = {k: v for k, v in _added_widths(phase).items() if k != "Lorsiz"}
    if strain:
        if xi := _stated(phase, "xi"):
            strain["XI"] = xi
        settings.append((
            f"a strain broadening {_numbered(strain)} of Strain-Model "
            f"{phase.strain_model or 0}{_axis_phrase(row, _STRAIN_AXIS_COLUMNS)}",
            f"{base}.lor_strain", at))
    asymmetry = {_column_label(k): _stated(phase, k)
                 for k in ("asy1", "asy2", "asy3", "asy4")}
    if any(asymmetry.values()):
        settings.append((
            f"a peak asymmetry {_numbered(asymmetry)} below AsyLim = "
            f"{model.pattern['asylim']:g}° 2θ", "instrument.geometry", at))
    if phase.soft_moment_constraints:
        settings.append((f"soft moment constraints on "
                         f"{listed(c.key for c in phase.soft_moment_constraints)}",
                         base, at))
    return corrections, settings


def _pattern_left_out(model: FullProfModel) -> tuple[list[Item], list[Item]]:
    """The corrections and settings one pattern states beside its phases."""
    corrections: list[Item] = []
    settings: list[Item] = []
    line = model.pattern
    ilo, iwg = int(model.control["ilo"]), int(model.control["iwg"])
    if mur := float(line["mur"]):
        corrections.append((f"an absorption muR of {mur:g}",
                            "instrument.geometry.mu_r", ""))
    if (second := float(line.get("mur2", mur))) != mur:
        corrections.append((f"a second absorption 2nd-muR of {second:g}",
                            "instrument.geometry.mu_r", ""))
    psd = float(model.cycles["psd"])
    if ilo not in (0, 3):
        what = _ILO_FACTORS.get(ilo, "a Lorentz-polarisation factor its manual "
                                     "does not define")
        corrections.append((
            f"{what} (Ilo = {ilo})"
            + (f" at an incident angle PSD of {psd:g}°" if psd else ""),
            "instrument.geometry", ""))
    elif psd:
        settings.append((f"an incident beam angle PSD of {psd:g}°",
                         "instrument.geometry", ""))
    if sent0 := float(model.cycles["sent0"]):
        corrections.append((
            f"a factor sin θ/sin(Sent0) on each reflection below θ = Sent0 = "
            f"{sent0:g}°, for a beam wider than the specimen",
            "instrument.geometry", ""))

    if model.excluded_regions:
        settings.append(("excluded regions " + ", ".join(
            f"{lo:g} to {hi:g}" for lo, hi in model.excluded_regions), "", ""))
    if iwg:
        settings.append((_IWG_WEIGHTS.get(iwg, "a weighting its manual does not "
                                               "define") + f" (Iwg = {iwg})", "", ""))
    if model._unread:
        settings.append(("numbers this reader does not know: "
                         + "; ".join(model._unread), "", ""))
    return corrections, settings


def _left_out(model: FullProfModel, named: str, merged: dict,
              diagnostics: list[Diagnostic]) -> None:
    """Name what one pattern of the file states beyond the structure built
    from it (WP-1911). A term at its off state is not named, and neither is
    what nearly every file states: wavelengths, shifts, widths, a background, a
    range, refine flags (:data:`COLUMN_STANCES`).

    ``merged`` is :func:`to_structure`'s: the magnetic phase and its reading,
    by the nuclear phase it was read onto.
    """
    corrections, settings = _pattern_left_out(model)
    phases = [(i, ph, ph) for i, ph in enumerate(model.nuclear_phases)]
    phases += [(i, ph, model.nuclear_phases[i])
               for i, (ph, _) in sorted(merged.items()) if not ph.is_combined]
    for i, ph, built_from in phases:
        more = _phase_left_out(model, ph, f"phases.{i}", built_from)
        corrections += more[0]
        settings += more[1]
    corrections_left_out(diagnostics, named, corrections,
                         held="The numbers are on the FullProfModel.")
    polarization_left_out(diagnostics, named, _file_polarization(model),
                          reader="fullprof.to_instrument")
    settings_left_out(diagnostics, named, settings,
                      held="The numbers are on the FullProfModel.")


def to_structure(model: FullProfModel, *, nuclear_only: bool = False,
                                drop_parameter_ties: bool = False,
                                cell_limits: bool = True,
                                dataset: int | None = None,
                                diagnostics: list[Diagnostic] | None = None):
    """Build a :class:`~rietx.schemas.Structure` from a parsed ``.pcr``.

    A multi-pattern (``NPATT``) file states one pattern's model per pattern:
    its own scale, profile block and cell for each phase, and only the phases
    whose ``JCONTR`` names it. ``dataset=N`` builds pattern ``N``, counted
    from 0 as the TOPAS reader's ``dataset=`` is, so ``dataset=0`` is the
    file's ``Pattern# 1``. With several patterns and no ``dataset=`` the call
    is refused and names them, since building them together would be a
    selection the file does not make (``io/CLAUDE.md``, *a selection, never
    concatenated*). A file with one pattern needs none.

    ``Biso`` is FullProf's B and rietx's ``biso`` is also B — no 8π²
    conversion. The codewords' refine flags on the cell, the coordinates, the
    displacement parameters, the scale and the moments are decoded and not yet
    carried (WP-2341): every parameter arrives left to the plan
    (``vary=None``).  ``vary`` is now the caller's setting, and a flag from a
    file needs a record that it came from one before a plan can replace it,
    as ruled 2026-12-07 (WP-2341 task B2).  Until then the file's flags would
    read as the caller's own fixes.

    The one repair this reader makes on a value it hands to the ``Structure`` is
    the species spelling: :func:`normalize_species` reads FullProf's ``CR`` as
    ``Cr`` and ``CA+2`` as ``Ca2+``, because rietx's species are IUCr-spelled
    element symbols. :func:`read_fullprof_pcr` reports that repair *structurally*
    — ``species_raw`` sits beside ``species`` on every
    :class:`FullProfAtom`, so the model is checkable against the file — but a
    :class:`~rietx.schemas.Structure` carries only the one spelling, so the raw
    token is dropped here. Pass ``diagnostics=`` a list to record it: each
    distinct rewrite appends one ``FULLPROF_SPECIES_NORMALISED`` diagnostic
    naming the substitution, with ``where`` carrying every affected atom path —
    the same channel and code shape as ``crystallography.cif.structure_from_cif``
    (``CIF_SPECIES_NORMALISED``). A file that needs no rewrite appends nothing.

    FullProf multiplies a phase's F² by exp(-Bov·|h|²/2) = exp(-2·Bov·s²),
    s = sinθ/λ, so its overall B adds to every atom's own (manual,
    Rodríguez-Carvajal 2001, p. 58; the page prints |h| without the square that
    a Bov in Å² needs). A non-zero ``Bov`` is therefore added to each ``biso``,
    and ``FULLPROF_OVERALL_B_ADDED_TO_ATOMS`` names the phase and the value. A magnetic
    phase states its own, and the file is refused where a moment's site comes
    out with two values of ``Biso`` + ``Bov`` (:func:`magnetic_reading`).

    ``FULLPROF_OCCUPANCY_UNEQUAL`` warns that a phase was built fully occupied
    although its ``Occ`` column differs between sites by more than its printed
    digits allow, and by less than the 0.5 % :func:`occupancy_factor` refuses.

    Three more repairs are reported the same way where ``diagnostics=`` is
    passed: ``FULLPROF_ORIGIN_CHOICE`` where :func:`normalize_space_group` added
    an origin suffix the file did not write (``F D -3 M`` → ``F d -3 m:2``),
    ``FULLPROF_RHOMBOHEDRAL_AXES_ASSUMED`` where it read a bare R symbol on
    rhombohedral axes from the cell, which FullProf itself would read on
    hexagonal axes, ``FULLPROF_OCCUPANCY_UNCHECKED`` where the occupancy-ratio
    test that licenses that choice had no discriminating power, and
    ``FULLPROF_TIE_DROPPED`` where a **cell** codeword tie the space group does
    not reproduce is lost (see :func:`cell_parameter_ties`). The cell case only
    *reports* — the cell is built either way — matching what the TOPAS reader
    does for the same defect (``TOPAS_CELL_COUPLING_DROPPED``); it does not refuse
    and is not gated on ``drop_parameter_ties``, which the *atom*-tie refusal
    below is.

    The file's ``Nre`` hard limits are applied where FullProf's manual maps
    them onto a built entry: each becomes that entry's ``min`` and ``max``
    (:func:`limit_readings`). Each limit not applied is reported with its
    reason, once: ``FULLPROF_BINDING_LIMIT_NOT_APPLIED`` (warning) where the
    file's own value sits on it or past it (FullProf's answer rested on it,
    or FullProf rerun on the file would hold it there),
    and ``FULLPROF_LIMITS_NOT_APPLIED`` (info) otherwise.

    ``cell_limits=False`` drops the file's limits on the six cell entries,
    which then come back unbounded, as the TOPAS reader's keyword of the same
    name drops a ``.inp``'s own cell ``min``/``max``. It is for a refiner who
    treats a cell limit as the author's search window rather than as part of
    the model. Biso and March r limits keep applying, since the keyword names
    the cell. No diagnostic is added for a cell limit dropped this way,
    whether or not it would have applied: the drop is the caller's stated
    act, so a report of it would tell the caller only what they asked for.
    ``limit_readings(model)`` still lists every limit's landing.

    Five refusals, each naming what it would otherwise have dropped:

    * **A magnetic phase that does not map.** A ``Jbt = ±1`` phase is read
      onto its nuclear counterpart where :func:`magnetic_reading` says it
      maps, and reported as ``FULLPROF_MAGNETIC_PHASE_READ``; any other is
      refused with its reason (:data:`MAGNETIC_PHASE_REFUSAL`), since
      returning the nuclear phases alone would hand back a structure that
      looks complete while the file's magnetic contribution — and its
      R_Bragg — went unmentioned. ``nuclear_only=True`` is how a caller *declares* it wants the
      nuclear subset; the omission is then the caller's, and named in the
      message this refusal replaces.
    * **An anisotropic β block.** The β → U^ij conversion needs a convention no
      file here settles (whether the stored off-diagonal already carries the
      exponent's factor of 2), and a wrong factor is a silently wrong
      Debye-Waller factor.
    * **An occupancy column that does not reduce** — see
      :func:`occupancy_factor`.
    * **A value whose codeword column is absent.** ``Value.vary is None`` means
      the codeword was not on the line at all — a ragged or truncated line — so
      the file does not say whether FullProf refined that value. Skipping the
      ``vary`` kwarg would let ``rx.Parameter``'s schema default supply
      ``False``, making a parameter the file said nothing about
      indistinguishable from one it genuinely fixed. That is the collapse this
      module's own docstring forbids ("never collapses an absent column into
      ``False``"), so it is refused instead of invented.
    * **A codeword tie whose restoring call cannot be written unambiguously** —
      see :func:`nuclear_parameter_ties` for which ties are dropped and
      :func:`atom_tie_recoverability` for which of those refuse. The rule is
      root ``CLAUDE.md``'s: **report a stated, recoverable loss; refuse a
      reading we would have to choose.** Dropping a tie is not a contradiction,
      so it refuses only where putting it back would mean picking one
      correspondence over another — a group spanning *different* columns on
      different atoms, or a coordinate group touching a site whose DOF count is
      not 1, since ``dof.k`` indices on two different sites are not the same
      direction. Where the call *is* unambiguous — a shared ``Biso`` or ``Occ``
      across sites, or one coordinate column across single-DOF sites — the tie
      is dropped, **reported** as ``FULLPROF_TIE_DROPPED``, and the message names
      the ``Refinement.tie_equal`` / ``Refinement.tie`` call that recovers it.
      ``drop_parameter_ties=True`` remains how a caller declares it accepts the
      looser model where the tie *does* refuse. **Cell** ties always report, for
      the same reason — see :func:`cell_parameter_ties`.

    ``Scale`` is carried through **verbatim** as a starting value and a refine
    flag, and is *not* comparable with a rietx scale: FullProf's folds ``ATZ``,
    the occupancy normalisation above and its own profile normalisation into one
    number.
    """
    import rietx as rx

    from ...schemas.structure import MagneticSymmetry as MagneticSymmetry_

    several = bool(model.patterns)
    model = _select_pattern(model, dataset)

    magnetic = model.magnetic_phases
    #: {index into model.nuclear_phases: (magnetic phase, MagneticReading)}
    merged: dict = {}
    #: Jbt ±10 phases whose moments `nuclear_only=True` leaves off.
    combined = [(i, ph) for i, ph in enumerate(model.nuclear_phases)
                if ph.is_combined]
    if not nuclear_only:
        refused = []
        # The combined phases first: each is its own counterpart, so a Jbt ±1
        # phase restating one is then caught by the "already states" arm.
        for i, ph in combined:
            reading = combined_reading(model, ph)
            if isinstance(reading, str):
                refused.append((ph, reading))
            elif reading is not None:
                reading.partner = i
                merged[i] = (ph, reading)
        for ph in magnetic:
            reading = magnetic_reading(model, ph)
            if isinstance(reading, str):
                refused.append((ph, reading))
            elif reading.partner in merged:
                refused.append((ph, (
                    f"phase {merged[reading.partner][0].index} already states "
                    f"the moments of the same nuclear phase, and one phase "
                    f"carries one magnetic group")))
            else:
                merged[reading.partner] = (ph, reading)
        if refused:
            named = "; ".join(
                f"{ph.index}:{ph.name!r} (Jbt {ph.jbt}, Isy {ph.isy}, "
                f"{len(ph.atoms)} sites) — {why}" for ph, why in refused)
            why = (f"{MAGNETIC_PHASE_REFUSAL} "
                   if any(ph.is_magnetic for ph, _ in refused) else
                   f"{COMBINED_PHASE_REFUSAL} ")
            raise FullProfPcrError(
                f"{model.path or '<model>'}: {len(refused)} of "
                f"{len(model.phases)} phases are magnetic and cannot be read: "
                f"{named}. {why}Returning only the nuclear "
                f"phases would hand back a structure that looks complete while "
                f"those phases' contribution went unmentioned. Read "
                f"`model.magnetic_phases` for what the file states about them, "
                f"or pass nuclear_only=True to declare that the nuclear subset "
                f"is what you want.")

    phases = []
    # Keyed by the raw file token, so ``CR`` on two sites is one diagnostic
    # carrying both atom paths — the shape ``structure_from_cif`` uses. The
    # index is the phase's position in the *built* Structure, not the file's
    # ``Nph`` ordinal, because that is what a ``where`` path has to resolve
    # against on the object handed back.
    rewrites: dict[str, tuple[str, list[str]]] = {}
    #: (phase path, group description) per tie the caller declared it would drop.
    dropped_ties: list[tuple[str, str]] = []
    #: (phase path, group description) per *atom* codeword tie that is dropped but
    #: which the caller can re-declare in one unambiguous call. Reported
    #: unconditionally rather than refused, for the same reason the cell arm below
    #: is: the loss is stated and recoverable, so it is not a reading we would have
    #: to choose. ``atom_tie_recoverability`` decides which arm a group lands in.
    recoverable_ties: list[tuple[str, str]] = []
    #: (cell path, group description) per *cell* codeword tie the space group does
    #: not reproduce. Reported unconditionally — never a refusal — because the
    #: cell is built either way and the loss is the same whether or not a caller
    #: passed a list; this matches ``TOPAS_CELL_COUPLING_DROPPED`` one reader over.
    dropped_cell_ties: list[tuple[str, str]] = []
    #: Origin suffixes this reader added that the file did not write.
    origin_choices: list[tuple[str, str, str]] = []
    #: Bare R symbols read on rhombohedral axes from the cell, where FullProf
    #: itself reads hexagonal axes: (phase path, raw, resolved, cell).
    rhombohedral_axes: list[tuple[str, str, str, dict]] = []
    #: Phases built full whose ratios differ by more than their printing allows.
    unequal_occupancy: list[tuple[str, FullProfPhase, _OccupancyCheck]] = []
    #: Phases whose occupancy-ratio cross-check could not discriminate.
    unchecked_occupancy: list[tuple[str, str]] = []
    #: {index of a built phase: the overall B added to each of its atoms' B}
    overall_b: dict[int, float] = {}
    for structure_index, ph in enumerate(model.nuclear_phases):
        where = f"{model.path or '<model>'}: phase {ph.index} ({ph.name!r})"
        stated = merged.get(structure_index, (None, None))[1]
        if stated is not None and stated.space_group is not None:
            # A Jbt ±10 phase is built under the group its SYMM list states;
            # its symbol only generated reflections (`_combined_group`). Raw
            # set too, so no origin choice is reported for a group read off
            # the operators rather than chosen.
            ph = dataclasses.replace(ph, space_group=stated.space_group,
                                     space_group_raw=stated.space_group)
        missing = [k for k in _CELL_COLUMNS if k not in ph.cell]
        if missing:
            raise FullProfPcrError(
                f"{where}: the cell line states no {', '.join(missing)}, so this "
                f"phase cannot be built — and dropping it would leave its "
                f"R_Bragg reporting for a phase the Structure lacks")
        for atom in ph.atoms:
            if atom.betas:
                raise FullProfPcrError(
                    f"{where}: atom {atom.label!r} carries an anisotropic beta "
                    f"block (N_t = {atom.n_t}). Converting FullProf's beta_ij "
                    f"to rietx's U^ij needs a convention no file here settles — "
                    f"whether the stored off-diagonal already carries the "
                    f"exponent's factor of 2 — and a wrong factor is a silently "
                    f"wrong Debye-Waller factor at high Q. Read "
                    f"`atom.betas` for what the file states.")
        # The occupancy check is also what verifies `normalize_space_group`'s
        # origin choice: a wrong origin gives wrong multiplicities, so the
        # ratios stop agreeing and the phase is refused rather than returned.
        check = _check_occupancies(ph, where)
        if check.unequal:
            unequal_occupancy.append((f"phases.{structure_index}", ph, check))
        # ...but only where it has more than one ratio to compare. With a single
        # site the test compares one number with itself and passes for *every*
        # setting, so the licence it grants the origin choice above is vacuous
        # exactly there. That cannot be repaired by a better test — FullProf's
        # Occ carries one arbitrary common factor per phase, so one site is one
        # equation in two unknowns — so it is reported rather than fixed, and
        # only where an origin was chosen: a symbol with one origin setting
        # leaves the check nothing to license (WP-2006 Ruling 8).
        if (check.n_sites == 1 and ph.space_group.endswith((":1", ":2"))
                and ":" not in ph.space_group_raw):
            unchecked_occupancy.append(
                (f"phases.{structure_index}", ph.space_group))
        # Only the *setting* suffix is reported, not the case repair beside it:
        # lower-casing the tail of a HM symbol is lossless (everything after the
        # lattice letter is drawn from `m a b c d n` plus digits, `/` and `-`),
        # whereas choosing an origin or an axes setting the file never wrote is
        # this reader supplying a convention, which is what a caller has to be
        # able to see.
        if ":" in ph.space_group and ":" not in ph.space_group_raw:
            # The axes arm is reported apart from the origin arm, because here
            # the program the file is for reads it the other way: FullProf
            # takes a bare R symbol on hexagonal axes whatever the cell says
            # (#716, FullProf.2k 8.50). The cell decides it, as
            # `read_small_structure` decides it for a CIF (ruled 2026-11-03).
            if ph.space_group.endswith(":R"):
                rhombohedral_axes.append((
                    f"phases.{structure_index}", ph.space_group_raw.strip(),
                    ph.space_group, {k: v.value for k, v in ph.cell.items()}))
            else:
                origin_choices.append((f"phases.{structure_index}",
                                       ph.space_group_raw.strip(),
                                       ph.space_group))

        # A codeword tie is refused before anything is built only where its
        # restoring call would be a choice rather than a statement; the rest
        # report. `atom_tie_recoverability` draws that line.
        carried, dropped = nuclear_parameter_ties(ph, where)
        # A dropped tie the caller can re-declare in one unambiguous call is a
        # stated, recoverable loss, so it reports; one that would make us choose
        # between two readings of the file refuses. `io/CLAUDE.md`'s rule.
        recoverable = atom_tie_recoverability(ph)
        restorable = [g for g in dropped if recoverable.get(g, False)]
        dropped = [g for g in dropped if not recoverable.get(g, False)]
        for group in restorable:
            recoverable_ties.append((f"phases.{structure_index}", group))
        if dropped and not drop_parameter_ties:
            also_carried = (f" It does reproduce {'; '.join(carried)}."
                            if carried else "")
            raise FullProfPcrError(
                f"{where}: the file ties parameters that a Structure cannot "
                f"carry — {'; '.join(dropped)}. A .pcr writes a tie by giving "
                f"two values one parameter number and a signed multiplier, and "
                f"rietx reproduces such a tie on a Structure only where its own "
                f"site symmetry already does.{also_carried} Building anyway "
                f"would hand back a model with strictly more free parameters "
                f"than the refinement this file records, with nothing raised. "
                f"The tie can be re-declared one layer up, on the Refinement: "
                f"`ref.tie_equal(['phases.{structure_index}.atoms.I.biso', "
                f"'phases.{structure_index}.atoms.J.biso'])` for a +1 group in "
                f"Biso or Occ, or the same call on the DOF paths "
                f"(`phases.{structure_index}.atoms.I.dof.k`) for one in a "
                f"coordinate column — a coordinate column already follows its "
                f"own dof by site symmetry, so tie_equal refuses `.x` and takes "
                f"`.dof.k`. `ref.tie(path, source, scale=m, offset=path's "
                f"value - m*source's value)` for a signed one, m being path's "
                f"multiplier over source's. "
                f"Pass drop_parameter_ties=True to declare instead that the "
                f"looser model is what you want.")
        for group in dropped:
            dropped_ties.append((f"phases.{structure_index}", group))

        # The cell's ties are the one tie the atom analysis above does not reach.
        # rietx's own metric carries them where the space group holds the edges
        # equal (the corpus's tetragonal a = b, cubic a = b = c) and drops them
        # where it does not (a = b under an orthorhombic or triclinic symbol, or
        # a scaled b = 2a symmetry never expresses). Unlike a cross-atom group
        # this only *reports*: the cell is built the same either way, so refusing
        # would gate a build on a diagnostic that the sibling reader emits without
        # one. See `cell_parameter_ties` and `_symmetry_reproduces`.
        _, cell_dropped = cell_parameter_ties(ph, where)
        for group in cell_dropped:
            dropped_cell_ties.append((f"phases.{structure_index}.cell", group))

        # A merged magnetic phase's own Bov is not read here: its sites were
        # held to the same Biso + Bov as this phase's (`magnetic_reading`), and
        # one it refines alone is said where the merge is (`_refined_apart`).
        if bov := _stated(ph, "bov"):
            overall_b[structure_index] = bov

        def _p(value: Value, what: str, *, add: float = 0.0, **kw):
            """One rietx Parameter, its file flag checked and left to the plan.

            The tri-state is **not** collapsed here. ``vary is None`` means the
            codeword column was absent from the line, so the file states no
            protocol for this value; letting the schema default supply ``False``
            would report it as definitively fixed. Refused instead — a ragged
            line is a malformed file, and this reader's whole claim is that it
            never turns an absence into a confident answer.
            """
            if (free := value.vary) is None:
                raise FullProfPcrError(
                    f"{where}: {what} states the value {value.value!r} with no "
                    f"codeword column beside it — the line is ragged or "
                    f"truncated, so the file does not say whether FullProf "
                    f"refined this value. FullProf always writes the codeword "
                    f"slot, so an absent column is a damaged line rather than a "
                    f"held parameter, and reading it as vary=False would make it "
                    f"indistinguishable from one the file genuinely fixed.")
            del free    # decoded, carried from WP-2341 task B2
            return rx.Parameter(value=value.value + add, **kw)

        # `rx.Cell` and the atoms are built *inside* the try with the phase: a
        # pydantic refusal on a degenerate cell length or an out-of-bound
        # coordinate is a schema refusal like any other, and the comment below
        # claims every one of them is converted here. Built above the try they
        # escaped as a raw ValidationError naming a field but not the file.
        scale = ph.profile.get("scale")
        try:
            cell = rx.Cell(**{
                name: _p(ph.cell[key], f"the cell's {key}")
                for name, key in zip(("a", "b", "c", "alpha", "beta", "gamma"),
                                     _CELL_COLUMNS, strict=True)})
            magnetic_ph, reading = merged.get(structure_index, (None, None))

            def _moment(atom_index: int):
                if reading is None or atom_index not in reading.moments:
                    return None
                components, ion, _free = reading.moments[atom_index]
                return rx.Moment.from_values(components, ion, vary=None)

            labels, renames = _built_labels(ph)
            if renames and diagnostics is not None:
                diagnostics.append(labels_renamed(
                    model.path or "<model>", ph.name, renames, labels,
                    prefix=f"phases.{len(phases)}"))
            atoms = [
                rx.Atom(label=labels[atom_index], species=atom.species,
                        x=_p(atom.values["x"], f"atom {atom.label!r}'s x"),
                        y=_p(atom.values["y"], f"atom {atom.label!r}'s y"),
                        z=_p(atom.values["z"], f"atom {atom.label!r}'s z"),
                        # A full site, verified above, and the atom's part of
                        # it; the file's own Occ is a multiplicity-scaled
                        # quantity and stays on the model.
                        occ=rx.Parameter(value=check.shares[atom_index], min=0.0),
                        biso=_p(atom.values["biso"],
                                f"atom {atom.label!r}'s Biso",
                                add=overall_b.get(structure_index, 0.0)),
                        moment=_moment(atom_index))
                for atom_index, atom in enumerate(ph.atoms)]
            _brindley(ph, where)
            phases.append(rx.Phase(
                name=ph.name, space_group=ph.space_group, cell=cell, atoms=atoms,
                preferred_orientation=_preferred_orientation(model, ph, where, _p),
                magnetic_symmetry=(None if reading is None else
                                   MagneticSymmetry_(
                                       operations=reading.operations)),
                scale=(rx.Parameter(value=1e-4, min=0.0)
                       if scale is None else
                       _p(scale, "the phase scale", min=0.0))))
            from ...crystallography.magnetic.scattering import check_group_is_structure_symmetry
            from ...crystallography.symmetry import check_phase_cell_ties
            check_group_is_structure_symmetry(phases[-1])
            check_phase_cell_ties(phases[-1], prefix=f"phases.{len(phases) - 1}")
        except FullProfPcrError:
            raise
        except Exception as exc:
            # Every schema refusal is converted at this boundary: a reader raises
            # naming the file, and pydantic's report names a field.
            raise FullProfPcrError(f"{where}: {exc}") from exc
        # Every atom above is past the beta/biso/occupancy refusals and on the
        # Structure — collect its species rewrite now that its path is real.
        for atom_index, atom in enumerate(ph.atoms):
            if atom.species != atom.species_raw:
                rewrites.setdefault(atom.species_raw, (atom.species, []))[1].append(
                    f"{_atom_paths.base(structure_index, phases[-1].atoms, atom_index)}"
                    ".species")
    if not phases:
        raise FullProfPcrError(
            f"{model.path or '<model>'}: no nuclear phase to build. The file "
            f"states {len(model.phases)} phase(s), all magnetic — read "
            f"`model.magnetic_phases` for what it does say about them.")
    # The file's own hard limits are protocol FullProf enforces in least
    # squares, so each is applied where the manual's mapping holds and the
    # rest are reported below (`limit_readings`).
    readings = limit_readings(model, built=phases)
    if not cell_limits:
        # the caller's own drop, so neither applied nor reported (docstring)
        # (a cell value always names its entry, `phases.i.cell.k`)
        readings = [r for r in readings
                    if (r.path or "").split(".")[2:3] != ["cell"]]
    for reading in readings:
        if reading.applied:
            _set_bounds(phases, reading, overall_b)
    if diagnostics is not None:
        named = model.path or "<model>"
        # A merged magnetic phase is a *derivation* — two phases of the file
        # became one of the Structure's — so it is said, once per phase.
        from ...crystallography.magnetic.operators import identification

        for structure_index, (ph, reading) in sorted(merged.items()):
            built = phases[structure_index]
            found = identification(built.magnetic_symmetry.group())
            # `identification` answers `named=False` with no BNS number for a
            # group spglib does not name; its reason is quoted instead, as the
            # TOPAS writer's `_magnetic_group_line` does.
            group = (f"BNS {found.bns_number}" if found.named
                     else f"not a tabulated magnetic space group: {found.reason}")
            # A Moment carries one refine flag, so a site freeing only some of
            # its three moment columns comes in with the whole moment free
            # (the `any` in `magnetic_reading`); said here, since the model
            # has no narrower form to carry it in.
            columns = ("M", "phi", "theta") if ph.jbt < 0 else ("Rx", "Ry", "Rz")
            apart = ([] if ph.is_combined else
                     _refined_apart(ph, model.nuclear_phases[structure_index], reading))
            partial = []
            for atom in (_moment_sites(ph) if ph.is_combined else ph.atoms):
                free = [c for c, k in zip(columns, ("m1", "m2", "m3"), strict=True)
                        if atom.values[k].vary]
                if 0 < len(free) < 3:
                    partial.append(f"{atom.label!r} ({', '.join(free)} free)")
            diagnostics.append(Diagnostic(
                level="info", code="FULLPROF_MAGNETIC_PHASE_READ",
                where=[f"phases.{structure_index}.magnetic_symmetry"] + [
                    f"{_atom_paths.base(structure_index, built.atoms, j)}.moment"
                    for j in sorted(reading.moments)],
                value=ph.r_bragg,
                message=(f"{named}: "
                         + (f"phase {ph.index} ({ph.name!r}, Jbt {ph.jbt}) "
                            f"was read as one nuclear phase carrying its "
                            f"own moments, in {built.space_group!r}, the "
                            f"group of its SYMM operators (its symbol "
                            f"{ph.space_group_raw!r} generated the "
                            f"reflections). " if ph.is_combined else
                            f"magnetic phase {ph.index} ({ph.name!r}, "
                            f"Jbt {ph.jbt}) was read as the moments of "
                            f"nuclear phase {built.name!r}. ")
                         + f"{len(reading.operations)} "
                         f"SYMM/MSYM pairs became a magnetic group ({group}), "
                         f"with moments on {len(reading.moments)} of "
                         f"{len(built.atoms)} sites in crystal-axis mu_B"
                         + (" converted from (M, phi, theta)"
                            if ph.jbt < 0 else "")
                         + "."
                         + (f" The file frees only part of the moment at "
                            f"{', '.join(partial)}. It is read with the whole "
                            f"moment free."
                            if partial else "")
                         + (f" The file refines {', '.join(apart)} of the "
                            f"magnetic phase under a codeword the nuclear phase "
                            f"does not use. The built phase holds one value for "
                            f"both, so rietx cannot refine the two apart."
                            if apart else "")),
                suggestion="Refine the merged phase as one."))
            evened = [
                text for spread, text in (
                    (reading.occ_spread, "the magnetic sites' Occ ratios differ by up "
                                         "to {:.3g} %"),
                    (reading.scale_spread, "its Scale x Occ^2 and the nuclear phase's "
                                           "differ by {:.3g} %")) if spread]
            if evened:
                spreads = [100 * v for v in (reading.occ_spread, reading.scale_spread)
                           if v]
                said = " and ".join(t.format(v) for t, v in
                                    zip(evened, spreads, strict=True))
                diagnostics.append(Diagnostic(
                    level="warning", code="FULLPROF_OCCUPANCY_UNEQUAL",
                    message=(f"{named}: in magnetic phase {ph.index} ({ph.name!r}) "
                             f"{said}, more than the printed digits allow. The built "
                             f"phase has one scale and full sites, and each moment is "
                             f"the file's number."),
                    suggestion="Refine the moments before you quote one.",
                    where=[f"{_atom_paths.base(structure_index, built.atoms, j)}.moment"
                           for j in sorted(reading.moments)],
                    value=max(spreads) / 100))
        # `nuclear_only=True` makes the omission the *caller's* declared choice,
        # which is not the same as the omission being invisible (WP-1328): the
        # channel still says which phases went, what each stated, and its
        # R_Bragg, so a caller who asked for the nuclear subset can still see
        # the size of what they asked to drop.
        for i, ph in (combined if nuclear_only else ()):
            if not _moment_sites(ph):
                continue
            diagnostics.append(Diagnostic(
                level="warning", code="FULLPROF_MAGNETIC_PHASE_OMITTED",
                where=[f"phases.{i}"], value=ph.r_bragg,
                message=(f"{named}: phase {ph.index} ({ph.name!r}) is nuclear "
                         f"and magnetic (Jbt {ph.jbt}), and nuclear_only=True "
                         f"built it without the moments its "
                         f"{len(_moment_sites(ph))} magnetic site(s) state."),
                suggestion="Leave nuclear_only off to read the magnetic "
                           "phase, or to be told why it cannot be read."))
        for ph in (model.magnetic_phases if nuclear_only else ()):
            moment_columns = sorted(
                {k for atom in ph.atoms for k in ("m1", "m2", "m3")
                 if atom.values.get(k)})
            diagnostics.append(Diagnostic(
                level="warning", code="FULLPROF_MAGNETIC_PHASE_OMITTED",
                where=[f"phases.{ph.index}"],
                value=ph.r_bragg,
                message=(f"{named}: phase {ph.index} ({ph.name!r}) is magnetic "
                         f"(Jbt {ph.jbt}, Isy {ph.isy}, {len(ph.atoms)} site"
                         f"{'' if len(ph.atoms) == 1 else 's'}, "
                         f"{len(ph.propagation_vectors)} propagation vector"
                         f"{'' if len(ph.propagation_vectors) == 1 else 's'}, "
                         f"non-zero moment columns "
                         f"{', '.join(moment_columns) or 'none'}"
                         + (f", R_Bragg {ph.r_bragg}" if ph.r_bragg is not None
                            else "")
                         + ") and nuclear_only=True omitted it."),
                suggestion="Leave nuclear_only off to read the magnetic "
                           "phase, or to be told why it cannot be read."))
        for raw, (canonical, wheres) in rewrites.items():
            user = model.user_scatterers.get(raw.upper())
            why = (f"Its LINE-12 user scattering length, b = {user[0]!r} fm, "
                   f"is that isotope's Sears b." if user is not None else
                   "The label is now in IUCr spelling.")
            diagnostics.append(Diagnostic(
                level="info", code="FULLPROF_SPECIES_NORMALISED",
                message=f"Species {raw!r} in {named} was read as "
                        f"{canonical!r}. {why}",
                where=wheres))
        # The origin/axes choice is a *repair* on a value that reaches the
        # Structure, exactly as the species spelling is, so it is reported on
        # the same channel: FullProf writes no suffix at all, and which setting
        # a bare symbol means is a convention this reader supplied.
        # On a one-site phase the occupancy check tested nothing, which
        # FULLPROF_OCCUPANCY_UNCHECKED says, so it is not quoted as support here.
        untested = {path for path, _ in unchecked_occupancy}
        for path, raw, resolved in origin_choices:
            diagnostics.append(Diagnostic(
                level="info", code="FULLPROF_ORIGIN_CHOICE",
                message=(f"Space group {raw!r} in {named} was read as "
                         f"{resolved!r}."
                         + ("" if path in untested else
                            " The occupancy-ratio check accepted this "
                            "setting.")),
                where=[f"{path}.space_group"]))
        for path, raw, resolved, cell in rhombohedral_axes:
            diagnostics.append(Diagnostic(
                level="warning", code="FULLPROF_RHOMBOHEDRAL_AXES_ASSUMED",
                message=(f"Space group {raw!r} in {named} has no axes suffix. "
                         f"Its cell is rhombohedral, with a = b = c = "
                         f"{cell['a']:g} Å and α = β = γ = {cell['alpha']:g}°, "
                         f"so it was read as {resolved!r}. FullProf reads a "
                         f"bare R symbol on hexagonal axes and imposes "
                         f"α = β = 90°, γ = 120°, so FullProf would refine "
                         f"this file as a different cell."),
                where=[f"{path}.space_group"]))
        for i, ph in enumerate(model.nuclear_phases):
            where = [f"{base}.biso" for base in _atom_paths.bases(i, phases[i].atoms)]
            if (bov := overall_b.get(i)) is not None:
                diagnostics.append(Diagnostic(
                    level="info", code="FULLPROF_OVERALL_B_ADDED_TO_ATOMS",
                    where=where, value=bov,
                    message=(f"Phase {ph.index} ({ph.name!r}) of {named} states "
                             f"an overall B, Bov = {bov:g} Å². FullProf adds it "
                             f"to every atom, so each biso here is the file's "
                             f"Biso plus {bov:g} Å².")))
            # One refined Bov moves every atom's B together, from 0 as well.
            if (len(ph.atoms) > 1
                    and (word := ph.profile.get("bov")) is not None
                    and word.code is not None):
                diagnostics.append(Diagnostic(
                    level="warning", code="FULLPROF_TIE_DROPPED", where=where,
                    message=(f"Phase {ph.index} ({ph.name!r}) of {named} refines "
                             f"its overall B (Bov), one parameter that moves "
                             f"every atom's B together. The Structure has no "
                             f"such parameter, so each biso is its own."),
                    suggestion="To move them as one, tie each biso to the first "
                               "with Refinement.tie(path, source, offset=path's "
                               "value - source's value)."))
        for path, ph, check in unequal_occupancy:
            built_atoms = phases[int(path.rpartition(".")[2])].atoms
            stated = ", ".join(
                f"{a.label}={r / check.factor:.6f}"
                for a, r in zip(ph.atoms, check.ratios, strict=True))
            diagnostics.append(Diagnostic(
                level="warning", code="FULLPROF_OCCUPANCY_UNEQUAL",
                message=(f"The Occ column of {path} in {named} gives relative "
                         f"occupancies [{stated}]. They differ by up to "
                         f"{100 * check.spread:.3g} %, more than the printed digits "
                         f"allow. Every site was built fully occupied."),
                suggestion=("If a site is partly vacant, set its occ. An Occ "
                            "typed to too few digits, such as 1/48 as 0.0208, "
                            "needs nothing."),
                where=[f"{_atom_paths.under(path, built_atoms, j)}.occ"
                       for j in check.unequal],
                value=check.spread))
        for path, sg in unchecked_occupancy:
            diagnostics.append(Diagnostic(
                level="warning", code="FULLPROF_OCCUPANCY_UNCHECKED",
                message=(f"The occupancy-ratio check on {path} of {named} "
                         f"compared a single site with itself, so it passed "
                         f"for {sg!r} without testing the origin choice."),
                suggestion="Check the setting against the published "
                           "structure.",
                where=[f"{_atom_paths.under(path, phases[int(path.rpartition('.')[2])].atoms, 0)}.occ"]))
        for path, group in dropped_ties:
            diagnostics.append(Diagnostic(
                level="warning", code="FULLPROF_TIE_DROPPED",
                message=(f"drop_parameter_ties=True: the codeword tie {group} in "
                         f"{named} is not carried onto the Structure."),
                suggestion="Re-declare it with Refinement.tie_equal or "
                           "Refinement.tie.",
                where=[path]))
        # The cell arm of the same code: a cell codeword tie the space group does
        # not reproduce. No `drop_parameter_ties=True` prefix — this is not gated
        # on the flag (the cell builds either way), so the sentence is the loss
        # itself, the same one `TOPAS_CELL_COUPLING_DROPPED` carries.
        # The recoverable atom arm: dropped, reported, and restorable in one call.
        for path, group in recoverable_ties:
            diagnostics.append(Diagnostic(
                level="warning", code="FULLPROF_TIE_DROPPED",
                message=(f"The codeword tie {group} in {named} is not carried "
                         f"onto the Structure."),
                suggestion=("Re-declare it with Refinement.tie_equal on the "
                            "column paths (phases.i.atoms.j.biso or .occ) for "
                            "a Biso or Occ group, and on the DOF paths "
                            "(phases.i.atoms.j.dof.k) for a coordinate group. "
                            "For a signed group use Refinement.tie(path, "
                            "source, scale=m, offset=path's value - m*source's "
                            "value), m being path's multiplier over source's: "
                            "FullProf's multiplier scales the shift, so both "
                            "values stay."),
                where=[path]))
        # A limit not applied is said once per limit. Where the file's own
        # value sits on it, FullProf's answer rested on it, so the loss is a
        # warning (io/CLAUDE.md: a flag the model cannot honour is dropped at
        # warning); otherwise it is a record. Two consequences, two codes.
        for reading in readings:
            if reading.applied:
                continue
            lim = reading.limit
            stated = (f"{named}: the hard limit [{lim.low:g}, {lim.high:g}] on "
                      f"parameter {lim.number}"
                      + (f" ({lim.name})" if lim.name else "")
                      + f", which belongs to {reading.label} = "
                      f"{reading.value.value:g}, is not applied: "
                      f"{reading.reason}.")
            where = [reading.path] if reading.path else []
            if reading.binding:
                if reading.past:
                    tail = (" The file's value lies outside the limit. FullProf, "
                            "rerun on this file, would hold it at the limit, and "
                            "the built parameter is free to leave it.")
                else:
                    tail = (" The file's value sits on that limit, so the "
                            "refinement it records rested on it, and the built "
                            "parameter is free to leave it.")
                diagnostics.append(Diagnostic(
                    level="warning", code="FULLPROF_BINDING_LIMIT_NOT_APPLIED",
                    where=where, value=reading.value.value,
                    message=stated + tail))
            else:
                diagnostics.append(Diagnostic(
                    level="info", code="FULLPROF_LIMITS_NOT_APPLIED",
                    where=where, value=reading.value.value, message=stated))
        for path, group in dropped_cell_ties:
            diagnostics.append(Diagnostic(
                level="warning", code="FULLPROF_TIE_DROPPED",
                message=(f"The cell codeword tie {group} in {named} is not "
                         f"carried onto the Structure, and the space group "
                         f"does not tie these lattice parameters."),
                suggestion="Re-declare it with Refinement.tie_equal or "
                           "Refinement.tie.",
                where=[path]))
        _left_out(model, named + (f": pattern {(dataset or 0) + 1}" if several
                                  else ""), merged, diagnostics)
    try:
        structure = rx.Structure(phases=phases)
    except Exception as exc:
        raise FullProfPcrError(f"{model.path or '<model>'}: {exc}") from exc
    # a site whose own images coincide is one atom on its special position
    # (#1007), said here because this is the channel the schema lacks
    found: list[Diagnostic] = []
    merged = merge_site_twins(structure, diagnostics=found,
                              source=model.path or "<model>")
    for d in found:
        if d.code == "SITE_TWINS_MERGED" and d.where:
            d = d.model_copy(update={"message": _merged_message(d, structure, model.path)})
        if diagnostics is not None:
            diagnostics.append(d)
    return merged


def _select_pattern(model: FullProfModel, dataset: int | None) -> FullProfModel:
    """The single-pattern model ``dataset=`` selects, or a refusal naming the
    patterns there are to select from."""
    where = model.path or "<model>"
    if not model.patterns:
        if dataset not in (None, 0):
            raise FullProfPcrError(
                f"{where}: dataset={dataset!r}, and this is a single-pattern "
                f".pcr, whose one pattern is dataset=0 or no dataset= at all")
        return model
    n = len(model.patterns)
    named = "; ".join(
        f"dataset={k}: Pattern# {k + 1}, {view.data_file or 'no data file named'}"
        f" ({'neutron' if view.job == 1 else 'X-ray'}, "
        f"{len(view.phases)} phase{'s' if len(view.phases) != 1 else ''})"
        for k, view in enumerate(model.patterns))
    if dataset is None and n == 1:
        dataset = 0
    if dataset is None:
        raise FullProfPcrError(
            f"{where}: this file refines {n} patterns jointly (NPATT {n}), and "
            f"each states its own scale, profile block and cell for every "
            f"phase. Pass dataset=N to build one of them: {named}.")
    if isinstance(dataset, bool) or not isinstance(dataset, int) or not (
            0 <= dataset < n):
        raise FullProfPcrError(
            f"{where}: dataset={dataset!r} names none of this file's {n} "
            f"patterns, which are counted from 0: {named}.")
    view = model.patterns[dataset]
    if not view.phases:
        # The single-pattern reader refuses Nph < 1 at read; here the count
        # is the phases whose JCONTR names this pattern, known only after
        # every phase is read.
        raise FullProfPcrError(
            f"{where}: dataset={dataset} (Pattern# {dataset + 1}) has no phase "
            f"contributing to it (every phase's JCONTR is 0 there), so it "
            f"states no model to build: {named}.")
    return view


#: What FullProf's ``Npr = 7`` states about one phase's peak shape, and so what
#: must agree before an instrument can stand for several phases.
_SHAPE_COLUMNS = ("u", "v", "w", "x", "y", "gausiz", "asy1", "asy2", "asy3",
                  "asy4", "s_l", "d_l")


def _stated(phase: FullProfPhase, key: str) -> float:
    value = phase.profile.get(key)
    return 0.0 if value is None else float(value.value)


def _added_widths(phase: FullProfPhase) -> dict[str, float]:
    """The non-zero size and strain parameters (``LorSiz``, ``Str1`` to
    ``Str3``, ``S_HKL``) that broaden ``phase`` beyond U to GauSiz."""
    strain = [name for lines in _STRAIN_QUARTIC_LINES.values()
              for line in lines for name in line]
    return {_column_label(key): _stated(phase, key)
            for key in dict.fromkeys(("lorsiz", "str1", "str2", "str3", *strain))
            if _stated(phase, key)}


def _shape(phase: FullProfPhase) -> dict:
    """What decides ``phase``'s peak shape, by the file's own column names."""
    return {
        "Npr": int(phase.control["npr"]),
        **{_column_label(key): _stated(phase, key) for key in _SHAPE_COLUMNS},
        **_added_widths(phase),
        "Size-Model": phase.size_model or 0,
        "Strain-Model": phase.strain_model or 0}


def _the_phase(view: FullProfModel, phase: str | None, where: str
               ) -> FullProfPhase:
    """The phase whose peak shape :func:`to_instrument` reads."""
    names = ", ".join(repr(ph.name) for ph in view.phases)
    chosen = [ph for ph in view.phases if phase is None or ph.name == phase]
    if not chosen:
        raise FullProfPcrError(
            f"{where}: phase={phase!r} names no phase of this pattern (its "
            f"phases: {names})")
    shapes = [_shape(ph) for ph in chosen]
    differ = [key for key in dict.fromkeys(k for s in shapes for k in s)
              if len({s.get(key, 0.0) for s in shapes}) > 1]
    if differ:
        raise FullProfPcrError(
            f"{where}: the {len(chosen)} phases "
            f"{'of this pattern' if phase is None else f'named {phase!r}'} state "
            f"different {', '.join(differ)}, and an instrument has one peak "
            f"shape. "
            + (f"Pass phase= to choose the phase whose shape to read (its "
               f"phases: {names}){one_width_for_every_phase('Y', 'X')}"
               if phase is None else
               "Give each phase its own name in the file, then pass phase="))
    return chosen[0]


def _fitted_range(view: FullProfModel) -> tuple[float, float] | None:
    """The 2θ range the file fits, less an excluded region at either end.

    ``None`` where it states none: :func:`write_fullprof_pcr` writes a
    placeholder (:data:`_NO_RANGE`), since it is given no pattern. A range that
    is empty, or wholly excluded, bounds nothing, so it is the whole axis.
    """
    start, end = (float(view.cycles[key]) for key in ("thmin", "thmax"))
    if view.title == _OWN_TITLE and (start, end) == _NO_RANGE:
        return None
    if view.fitted_range is not None:
        start, end = (float(x) for x in view.fitted_range[:2])
    regions = sorted(view.excluded_regions)
    for a, b in regions:
        if a <= start < b:
            start = b
    for a, b in reversed(regions):
        if a < end <= b:
            end = a
    return (start, end) if end > start else (0.0, 180.0)


def _total_widths(ph: FullProfPhase, where: str,
                  fitted: tuple[float, float] | None
                  ) -> tuple[dict[str, float], list[str]]:
    """rietx's U, V, W, X, Y for ``ph``'s ``Npr = 7`` total widths and the
    words for each that goes negative outside ``fitted``, or a refusal naming
    what they leave out (:func:`to_instrument`)."""
    of = f"{where}: phase {ph.name!r}"
    npr = int(ph.control["npr"])
    if npr != 7:
        raise FullProfPcrError(
            f"{of} has Npr = {npr}, "
            + ("which takes the pattern's default shape and states no S_L, D_L "
               "of its own" if npr == 0 else
               "a peak shape whose widths and mixing rietx's profile does not "
               "share")
            + ". Only Npr = 7, the Thompson-Cox-Hastings pseudo-Voigt, is read "
            "onto an instrument. Refine the file with Npr = 7 in FullProf, or "
            "calibrate the instrument in rietx")
    if broad := _added_widths(ph):
        raise FullProfPcrError(
            f"{of} adds width of its own through a size or strain model "
            f"(Size-Model {ph.size_model or 0}, Strain-Model "
            f"{ph.strain_model or 0}): "
            f"{', '.join(f'{k} = {v:g}' for k, v in broad.items())}. An "
            f"instrument has no such term. Pass phase= to read a phase without "
            f"one, whose width every phase then gets, or set these to 0 in the "
            f"file and refine the broadening in rietx")
    # HG² = U tan² + V tan + W + IG/cos² and 1/cos² = 1 + tan², so IG folds
    # into both U and W. HL = X tan + Y/cos, whose letters rietx swaps.
    u, v, w, x, y, ig = (_stated(ph, key)
                         for key in ("u", "v", "w", "x", "y", "gausiz"))
    widths = {"u": u + ig, "v": v, "w": w + ig, "x": y, "y": x}
    if not all(math.isfinite(value) for value in widths.values()):
        raise FullProfPcrError(f"{of} states a width that is not a finite number")
    stated = (f"U = {u:g}, V = {v:g}, W = {w:g}, GauSiz = {ig:g}, X = {x:g}, "
              f"Y = {y:g}")
    inside = [f"{name} is negative at 2θ = 0°" for name, value in (
        ("Gaussian FWHM²", widths["w"]), ("Lorentzian FWHM", y)) if value < 0.0]
    outside: list[str] = []
    if not inside:
        inside, outside = judge_spans(negative_spans(**widths), fitted)
        if inside:
            inside[-1] += (f", inside the {fitted[0]:g} to {fitted[1]:g}° the "
                           f"file fits")
    if inside:
        raise FullProfPcrError(
            f"{of} states {stated}, whose {' and '.join(inside)}. A negative "
            f"width is not a shape. Refine the instrument profile from rietx's "
            f"own start instead")
    return widths, outside


def _the_wavelengths(view: FullProfModel, where: str) -> tuple[float, float, float]:
    """``(Lambda1, Lambda2, Ratio)``, with ``Ratio`` 0 where one line is all
    the file computes, or a refusal."""
    lam1, lam2, ratio = (float(view.pattern[key])
                         for key in ("lambda1", "lambda2", "ratio"))
    if not all(map(math.isfinite, (lam1, lam2, ratio))) or lam1 <= 0.0:
        raise FullProfPcrError(
            f"{where}: Lambda1 = {lam1!r}, Lambda2 = {lam2!r}, Ratio = "
            f"{ratio!r} state no wavelength")
    slot = view.zero_shift.get("lambda_slot")
    if slot is not None and slot.codeword and slot.value != lam1:
        raise FullProfPcrError(
            f"{where}: Lambda1 is {lam1:g} and the refined Lambda on the "
            f"zero-shift line is {slot.value:g}, so the file states two "
            f"wavelengths. Make them equal in the file")
    if ratio == 0.0 or lam2 == lam1:
        return lam1, lam1, 0.0
    if lam2 <= 0.0:
        raise FullProfPcrError(
            f"{where}: Ratio = {ratio:g} gives weight to a second wavelength, "
            f"and Lambda2 is {lam2:g}")
    if view.job == 1:
        raise FullProfPcrError(
            f"{where}: a neutron pattern with a second wavelength (Lambda2 = "
            f"{lam2:g}, Ratio = {ratio:g}), and rietx's neutron source has one. "
            f"Set Ratio to 0 in the file, and declare a λ/n contamination on "
            f"instrument.source.harmonics")
    return lam1, lam2, ratio


def _asymmetry_shift(asy: tuple[float, ...], widths: dict[str, float],
                     two_theta: float) -> float:
    """How far ``Asy1`` to ``Asy4`` move the top of a peak at ``two_theta``, in
    degrees 2θ, positive towards higher angle.

    FullProf multiplies the peak by Bérar and Baldinozzi's factor (1993, J.
    Appl. Cryst. 26, 128-129; manual eq. 3.29), which leaves its area alone. In
    rietx's sign, z = (2θ - 2θ_h)/FWHM, it is 1 - [P₁F_a + P₂F_b]/tanθ_h -
    [P₃F_a + P₄F_b]/tan2θ_h with F_a = 2z·exp(-z²) and F_b = (4z² - 3)F_a, and
    0 where that is negative. The manual's text prints another F_b. This form
    gives FullProf's own computed curve of its PbSO4 example to 0.03 %.
    """
    import numpy as np

    from ...model.profiles.caglioti import gaussian_fwhm, lorentzian_fwhm
    from ...model.profiles.pseudovoigt import pseudo_voigt, tch_gamma_eta

    half = two_theta / 2.0
    gamma, eta = tch_gamma_eta(
        gaussian_fwhm(half, widths["u"], widths["v"], widths["w"]),
        lorentzian_fwhm(half, widths["x"], widths["y"]))
    theta = np.radians(half)
    z = np.linspace(-1.5, 1.5, 3001)
    f_a = 2.0 * z * np.exp(-z * z)
    f_b = (4.0 * z * z - 3.0) * f_a
    factor = (1.0 - (asy[0] * f_a + asy[1] * f_b) / np.tan(theta)
              - (asy[2] * f_a + asy[3] * f_b) / np.tan(2.0 * theta))
    peak = pseudo_voigt(z, 1.0, eta) * np.maximum(factor, 0.0)
    return float(z[np.argmax(peak)] * gamma)


def _asymmetry_left_out(ph: FullProfPhase, widths: dict[str, float],
                        fitted: tuple[float, float] | None, limit: float,
                        ) -> tuple[str, float] | None:
    """The words for ``Asy1`` to ``Asy4`` and the largest shift of a peak's top
    they make in the range the file fits, or ``None`` where they are 0."""
    asy = {key: _stated(ph, key) for key in ("asy1", "asy2", "asy3", "asy4")}
    if not any(asy.values()):
        return None
    said = ", ".join(f"{_column_label(k)} = {v:g}" for k, v in asy.items() if v)
    start, end = fitted or (0.0, 180.0)
    # the factor has no value at either end of the axis
    ends = [x for x in (start, min(end, limit)) if start <= limit and 0.0 < x < 180.0]
    shifts = [(_asymmetry_shift(tuple(asy.values()), widths, x), x)
              for x in dict.fromkeys(ends)]
    moved = " and ".join(f"by {s:+.3f}° at 2θ = {x:g}°" for s, x in shifts)
    return (
        f"{said} are the file's empirical asymmetry (manual eq. 3.29), below 2θ = "
        f"AsyLim = {limit:g}°. rietx has no such term, so the peaks here are "
        f"drawn without it"
        + (f". In the file they move the top of a peak {moved}, and its area "
           f"stays" if moved else ", and the file fits no angle below that"),
        max((s for s, _ in shifts), key=abs, default=0.0))


def _the_polarization(view: FullProfModel, where: str) -> float:
    """``Source.polarization``, the fraction K of :class:`Source`.

    Manual eq. 3.26: Lp ~ 1 - K' + K'·Cthm·cos²2θ, with K' = Rpolarz under
    ``Ilo = 3`` and 0.5 otherwise. rietx's is K + (1 - K)·cos²2θ, so
    K = (1 - K')/(1 - K' + K'·Cthm) and the rest falls into the scale.
    """
    k = float(view.pattern["rpolarz"]) if int(view.control["ilo"]) == 3 else 0.5
    cthm = float(view.pattern["cthm"])
    if not 0.0 <= k <= 1.0 or cthm < 0.0 or 1.0 - k + k * cthm <= 0.0:
        raise FullProfPcrError(
            f"{where}: Cthm = {cthm:g} and Rpolarz = {k:g} are no polarisation "
            f"factor (manual eq. 3.26). Rpolarz is a fraction from 0 to 1, and "
            f"Cthm is cos² of twice the monochromator angle")
    return (1.0 - k) / (1.0 - k + k * cthm)


def _file_polarization(view: FullProfModel) -> list[tuple]:
    """:func:`~.import_loss.polarization_left_out`'s row for one X-ray pattern.
    An ``Ilo`` other than 0 or 3 is another factor, which has its own words
    in :data:`_ILO_FACTORS`, and numbers that are no factor say nothing."""
    ilo = int(view.control["ilo"])
    if view.job != 0 or ilo not in (0, 3):
        return []
    try:
        k = _the_polarization(view, "")
    except FullProfPcrError:
        return []
    words = f"Cthm {float(view.pattern['cthm']):g}" + (
        f" and Rpolarz {float(view.pattern['rpolarz']):g} under Ilo 3" if ilo == 3 else "")
    return [(k, words, float(view.pattern["lambda1"]), "")]


#: The background :func:`from_structure` writes where it has none to state:
#: ``Nba = 2``, the fewest points the reader accepts, both held.
_NO_BACKGROUND = ((5.0, 10.0), (155.0, 10.0))
#: The ``Thmin`` and ``Thmax`` :func:`from_structure` writes where it has no
#: range to state.
_NO_RANGE = (5.0, 100.0)

#: The title :func:`from_structure` writes, by which :func:`_the_background`
#: tells its own placeholder from a user's two points.
_OWN_TITLE = f"Written by {DIST_NAME}.io.projects.fullprof.write_fullprof_pcr"

def _the_background(view: FullProfModel, where: str,
                    diagnostics: list[Diagnostic] | None):
    """The file's background points as a ``BackgroundManual``, or ``None``
    where the instrument passed keeps its own, reported.

    Manual (July 2001) p. 69: ``Nba`` >= 2 is "linear interpolation between
    the N given points", which is ``curve="linear"`` exactly. Every height is
    left to the plan, as :func:`to_structure` leaves each flag of the file
    (WP-2341 task B2). The manual states no background outside the points, so
    points short of what the file itself fits are not built: a fit over that
    range would be refused.
    """
    from ...schemas.instrument import BackgroundManual

    def kept(why: str, suggestion: str | None = None) -> None:
        if diagnostics is not None:
            diagnostics.append(Diagnostic(
                level="warning", code="FULLPROF_INSTRUMENT_TERM_NOT_REPRODUCED",
                where=["instrument.background"],
                message=(f"{where}: {why}. The instrument passed keeps its own "
                         f"background, and the file's stays on the "
                         f"FullProfModel."),
                suggestion=suggestion))

    # The words for each analytic form, and whether a Chebyshev background of as
    # many terms draws the same curves. The forms are the manual's
    # eqs 3.4 and 3.4' (p. 45). A polynomial of n terms and a Chebyshev series
    # of n terms on any interval span the same curves, but the coefficients
    # depend on the interval: rietx's is the fitted 2θ range, which a file read
    # without its pattern does not give, so none is converted.
    analytic = {
        "polynomial_6": ("a polynomial in 2θ of 6 terms", True),
        "polynomial_12": ("a polynomial in 2θ of 12 terms", True),
        "polynomial_6_debye": ("a polynomial in 2θ of 6 terms plus 6 Debye-like "
                               "sin(Qr)/(Qr) terms, which no rietx background "
                               "has", False),
        "fourier_cosine_18": ("a cosine series in 2θ, which no rietx background "
                              "has", False),
        "chebyshev_24": ("a Chebyshev series of 24 terms", True),
    }
    points = sorted(view.background, key=lambda point: point[0])
    if not points:
        what, same = analytic[view.background_kind]
        # the terms the file uses, not the slots its format has: a spare term
        # is flexibility that biases Biso and the scale
        used = max((k for k, c in enumerate(
            view.background_coefficients["back"], 1)
            if c.value or c.codeword), default=1)
        kept(f"Nba = {view.control['nba']} is {what}",
             f"Refine BackgroundChebyshev.with_terms({used}), which draws the "
             f"same curves as the terms the file uses." if same else None)
        return None
    if view.title == _OWN_TITLE and _NO_BACKGROUND == tuple(
            (tt, v.value) for tt, v in points) and not any(
            v.codeword for _, v in points):
        return None     # this writer's own placeholder, which states none
    lo, hi = points[0][0], points[-1][0]
    if not all(math.isfinite(x) for tt, v in points for x in (tt, v.value)):
        kept("a background point is not a finite number")
        return None
    if (twice := [a for (a, _), (b, _) in itertools.pairwise(points) if a == b]):
        kept(f"two background points stand at 2θ = {twice[0]:g}°, and rietx's "
             f"curve has one height at each position",
             "Remove one of the two from the file.")
        return None
    step = abs(float(view.cycles["step"]))
    start, end = _fitted_range(view) or (lo, hi)
    if start < lo - step or end > hi + step:
        kept(f"the background points run from {lo:g} to {hi:g}° 2θ and the file "
             f"fits {start:g} to {end:g}°. FullProf's manual does not say what "
             f"the background is outside the points",
             "Give the file a point at each end of its fitted range.")
        return None
    if diagnostics is not None:
        shared: dict[int, list[int]] = {}
        for k, (_, v) in enumerate(points):
            if v.code is not None:
                shared.setdefault(v.code.number, []).append(k)
        diagnostics.extend(Diagnostic(
            level="warning", code="FULLPROF_TIE_DROPPED",
            where=[f"instrument.background.h{k}" for k in tied],
            message=(f"{where}: codeword parameter {number} ties the background "
                     f"points at 2θ = "
                     f"{', '.join(f'{points[k][0]:g}' for k in tied)}°, and each "
                     f"refines alone here."),
            suggestion="Re-declare it with Refinement.tie(path, source, scale=m, "
                       "offset=path's value - m*source's value), m being path's "
                       "multiplier over source's.")
            for number, tied in shared.items() if len(tied) > 1)
    return BackgroundManual(
        two_theta=[tt for tt, _ in points], curve="linear",
        heights=[Parameter(value=v.value, vary=None) for _, v in points])


def to_instrument(model: FullProfModel, instrument, *,
                  phase: str | None = None, dataset: int | None = None,
                  diagnostics: list[Diagnostic] | None = None):
    """The ``Instrument`` a ``.pcr``'s wavelength, zero and widths state.

    Parameters
    ----------
    model
        The file as :func:`read_fullprof_pcr` read it.
    instrument
        What supplies everything the file does not, such as the geometry. A
        changed copy is returned, and the one passed in never changes.
    phase
        The phase whose peak shape to read, where the pattern's phases state
        different ones. ``None`` is refused where they differ. The instrument
        gives every phase the chosen one's width, so choose the narrowest. A
        broader phase's difference goes on that phase: ``lor_size`` for Y,
        ``lor_strain`` for X, ``gauss_size`` for W + GauSiz, and
        ``gauss_strain`` for U less that for W.
    dataset
        The pattern of a multi-pattern (``NPATT``) file, counted from 0, as
        :func:`to_structure` takes it.
    diagnostics
        A list that gets one ``FULLPROF_PROFILE_ADJUSTED`` (``info``) per
        value the read raised or widened a bound for, and one for widths that
        go negative outside the range the file fits, and
        one ``FULLPROF_INSTRUMENT_TERM_NOT_REPRODUCED`` (``warning``) for the axial terms,
        for ``Asy1`` to ``Asy4``, for ``muR`` and for the background, where the returned instrument
        computes the file's differently, and one ``FULLPROF_TIE_DROPPED``
        (``warning``) per codeword two background points share. ``None`` reads
        silently and returns the same instrument.

    Notes
    -----
    **The widths are totals.** A ``.pcr`` states each phase's instrument and
    sample broadening in one number, and does not say how to divide them. This
    call puts the whole on the instrument, as the TOPAS reader's does. The
    calculated pattern is the file's, and a crystallite size or strain refined
    from there measures only what the phase adds to the file's total, so it
    means nothing as a size. For a size, calibrate the instrument on a
    standard.

    The file gives these, and each comes back held (``vary=False``):

    - the wavelength, or the two of an X-ray doublet with ``Ratio`` as the
      second line's weight;
    - the X-ray ``source.polarization``, from ``Cthm`` (and ``Rpolarz`` under
      ``Ilo = 3``), manual eq. 3.26;
    - ``zero_shift``, FullProf's ``Zero`` in degrees with the same sign;
    - U, V, W, X, Y, from ``Npr = 7`` (manual eqs 3.24 and 3.25; Thompson, Cox
      & Hastings 1987, J. Appl. Cryst. 20, 79-83), whose FWHMs in degrees 2θ
      are H_G² = U·tan²θ + V·tanθ + W + GauSiz/cos²θ and H_L = X·tanθ +
      Y/cosθ. So ``u`` = U + GauSiz, ``v`` = V, ``w`` = W + GauSiz (1/cos²θ is
      1 + tan²θ), and the Lorentzian letters swap: ``x`` = Y and ``y`` = X;
    - ``axial_sl`` and ``axial_hl``, FullProf's ``S_L`` and ``D_L`` (Finger,
      Cox & Jephcoat 1994, J. Appl. Cryst. 27, 892-900);
    - ``Asy1`` to ``Asy4`` are left out, since rietx has no such term, and the
      warning says how far they move the file's own peaks;
    - on a Bragg-Brentano instrument, ``SyCos`` as ``sample_displacement`` and
      ``SySin`` as ``sample_transparency`` (each left to the plan where both
      the file and the instrument have 0), the
      inverse of what :func:`write_fullprof_pcr` writes (manual eqs 3.37 and
      3.38).

    **The background.** A list of points (``Nba`` >= 2) comes back as a
    :class:`~rietx.schemas.instrument.BackgroundManual` with straight lines
    between them, as FullProf defines it. Every height is left to the plan
    (``vary=None``), as :func:`to_structure` leaves the file's other flags,
    and the codewords stay on ``FullProfModel.background``. An analytic background (``Nba`` 0, -1,
    -3, -4, -5) is not built, and neither are points that stop short of the
    range the file fits or share a position: the instrument passed keeps its
    background, and ``FULLPROF_INSTRUMENT_TERM_NOT_REPRODUCED`` says so. The two points
    :func:`write_fullprof_pcr` writes for a background it cannot state are not
    read as one.

    Refused, each naming the file and what to change: phases whose shapes
    differ with no ``phase=``; a peak shape other than ``Npr = 7``; a size or
    strain model that adds width; an instrument of the other radiation;
    ``SyCos`` or ``SySin`` on another geometry; an ``Ilo`` other than 0 or 3; and a width that goes negative
    inside the 2θ range the file fits. One that goes negative only outside it
    draws no peak of the file's, so it is read and
    ``FULLPROF_PROFILE_ADJUSTED`` names the angle.
    """
    from ...model.profiles.caglioti import _MIN_GAMMA_G2
    from ...schemas.instrument import EmissionLine, Instrument, ProfileTCHZ

    if not isinstance(instrument, Instrument):
        raise TypeError(
            f"instrument must be a rietx.Instrument, which gives the geometry "
            f"the file does not state, not {type(instrument).__name__}")
    view = _select_pattern(model, dataset)
    where = view.path or "<model>"
    if model.patterns:
        where += f": pattern {(dataset or 0) + 1}"
    kind, words, make = (
        ("neutron_cw", "neutron", "rx.Instrument.constant_wavelength_neutron")
        if view.job == 1 else
        ("xray_cw", "X-ray", "rx.Instrument.bragg_brentano"))
    if instrument.source.kind != kind:
        raise FullProfPcrError(
            f"{where}: Job = {view.job} is constant-wavelength {words} data, and "
            f"the instrument passed has a {instrument.source.kind!r} source. "
            f"Pass a constant-wavelength {words} instrument, such as {make}(…)")
    if not isinstance(instrument.profile, ProfileTCHZ):
        raise FullProfPcrError(
            f"{where}: the instrument passed has a "
            f"{type(instrument.profile).__name__} profile, and Npr = 7 reads "
            f"into a ProfileTCHZ")
    ilo = int(view.control["ilo"])
    if ilo not in (0, 3):
        raise FullProfPcrError(
            f"{where}: Ilo = {ilo} asks for a Lorentz-polarisation correction "
            f"rietx does not compute (manual p. 70), so the intensities would "
            f"differ at every angle. Ilo 0 and 3 are read")
    ph = _the_phase(view, phase, where)
    fitted = _fitted_range(view)
    widths, outside = _total_widths(ph, where, fitted)
    s_l, d_l = _stated(ph, "s_l"), _stated(ph, "d_l")
    if s_l < 0.0 or d_l < 0.0:
        raise FullProfPcrError(
            f"{where}: phase {ph.name!r} has S_L = {s_l:g} and D_L = {d_l:g}, "
            f"and a length over the detector distance is not negative")
    lam1, lam2, ratio = _the_wavelengths(view, where)
    polarization = _the_polarization(view, where) if view.job == 0 else None
    zero, sycos, sysin = (float(view.zero_shift[key].value)
                          if key in view.zero_shift else 0.0
                          for key in ("zero", "sycos", "sysin"))
    geometry = instrument.geometry
    if sycos or sysin:
        if geometry.kind != "bragg_brentano":
            raise FullProfPcrError(
                f"{where}: SyCos = {sycos:g} and SySin = {sysin:g} shift every "
                f"peak by an amount that depends on the angle, and only a "
                f"bragg_brentano geometry has both terms (sample_displacement, "
                f"sample_transparency). The instrument passed is "
                f"{geometry.kind!r}. Set both to 0 in the file to read it "
                f"without them, then refine instrument.zero_shift, since the "
                f"file's Zero was refined beside them")
        if sysin > 0.0:
            raise FullProfPcrError(
                f"{where}: SySin = {sysin:g} is a negative sample transparency, "
                f"which rietx's bound at 0 does not take. Set it to 0 in the "
                f"file to read it without the term, then refine "
                f"instrument.zero_shift")

    out = instrument.model_copy(deep=True)

    def hold(path: str, column: str, value: float, *, floored: bool = False,
             floor: float = -math.inf) -> None:
        param = out
        for part in path.split("."):
            param = getattr(param, part)
        moved = []
        stated = value
        if value < floor:
            value = floor
            moved.append(f"raised to {value:g}, the floor this package holds "
                         f"the Gaussian variance Γ_G² at, as a stored W is")
        moved += hold_at(param, value, floored=floored)
        if moved and diagnostics is not None:
            diagnostics.append(Diagnostic(
                level="info", code="FULLPROF_PROFILE_ADJUSTED",
                where=[f"instrument.{path}"],
                message=(f"{where}: {column} gives {stated:g}, "
                         + "; and ".join(moved)
                         + ". The value is held (vary=False).")))

    if view.job == 1:
        hold("source.wavelength", "Lambda1", lam1, floored=True)
    else:
        out.source.lines = [EmissionLine(wavelength=lam1)] + ([EmissionLine(
            wavelength=lam2, weight=Parameter(value=ratio, min=0.0))]
            if ratio else [])
        for line in out.source.lines:
            line.wavelength.vary = line.weight.vary = False
        hold("source.polarization", "Cthm", polarization)
    hold("zero_shift", "Zero", zero)
    hold("profile.u", "U + GauSiz", widths["u"])
    hold("profile.v", "V", widths["v"])
    hold("profile.w", "W + GauSiz", widths["w"], floored=True,
         floor=_MIN_GAMMA_G2)
    hold("profile.x", "Y", widths["x"], floored=True)
    hold("profile.y", "X", widths["y"])
    if outside and diagnostics is not None:
        diagnostics.append(dip_outside(
            "FULLPROF_PROFILE_ADJUSTED", where, outside,
            "the fit it came from" if fitted is None else
            f"the {fitted[0]:g} to {fitted[1]:g}° the file fits"))
    hold("geometry.axial_sl", "S_L", s_l)
    hold("geometry.axial_hl", "D_L", d_l)
    if sycos or (geometry.kind == "bragg_brentano"
                 and geometry.sample_displacement.value):
        hold("geometry.sample_displacement", "SyCos", -sycos * math.pi / 180.0
             * float(geometry.goniometer_radius_mm) / 2.0 + 0.0)
    if sysin or (geometry.kind == "bragg_brentano"
                 and geometry.sample_transparency.value):
        hold("geometry.sample_transparency", "SySin", -sysin * math.pi / 180.0)
    if (background := _the_background(view, where, diagnostics)) is not None:
        out.background = background
    if diagnostics is not None:
        diagnostics.extend(_differs(view, out, s_l, d_l, where))
        if left := _asymmetry_left_out(ph, widths, fitted,
                                       float(view.pattern["asylim"])):
            diagnostics.append(Diagnostic(
                level="warning", code="FULLPROF_INSTRUMENT_TERM_NOT_REPRODUCED",
                where=["instrument.zero_shift"],
                value=left[1], message=f"{where}: {left[0]}.",
                # measured on FullProf's own curve of its PbSO4 example, where
                # the file's cell is the answer: 0.03 % off with the zero held,
                # 0.005 % with it free, 0.06 % with the axial terms free too
                suggestion="Refine the zero beside the cell, with "
                           "ref.set_vary('instrument.zero_shift', True). The "
                           "file's Zero is usually refined beside its asymmetry, so "
                           "a cell refined with it held is biased. Free "
                           "instrument.geometry.axial_sl and axial_hl only on a "
                           "standard: they fit an asymmetry too, and they move "
                           "the cell."))
    return out


def _differs(view: FullProfModel, out, s_l: float, d_l: float,
             where: str) -> list[Diagnostic]:
    """One report per axial or absorption term of the file ``out`` computes
    differently. ``Asy1`` to ``Asy4`` are :func:`_asymmetry_left_out`'s."""
    found: list[tuple[str, str, float]] = []
    if s_l or d_l:
        limit = float(view.pattern["asylim"])
        found.append(("instrument.geometry.axial_sl", (
            f"S_L = {s_l:g} and D_L = {d_l:g} are set, and FullProf computes "
            f"the same Finger-Cox-Jephcoat asymmetry its own way, below 2θ = "
            f"AsyLim = {limit:g}° only, where rietx applies it at every angle. "
            f"Peak heights differ: by 3.6 % of the largest peak on FullProf's "
            f"fluorapatite example at S_L = 0.03 and D_L = 0.02, and by more at "
            f"wider slits and above AsyLim"), s_l))
    mur = float(view.pattern["mur"])
    if mur != (out.geometry.mu_r or 0.0):
        capillary = out.geometry.kind == "debye_scherrer"
        found.append(("instrument.geometry.mu_r", (
            f"muR = {mur:g} is the file's absorption correction, and the "
            f"instrument passed has mu_r = {out.geometry.mu_r}, which is kept. "
            + ("Set mu_r where the file's value is the specimen's" if capillary
               else f"rietx has mu_r on a debye_scherrer geometry only, and "
                    f"this one is {out.geometry.kind!r}")), mur))
    return [Diagnostic(level="warning", code="FULLPROF_INSTRUMENT_TERM_NOT_REPRODUCED",
                       where=[path], value=value, message=f"{where}: {message}.")
            for path, message, value in found]


@dataclass(frozen=True)
class FullProfJoint:
    """What a multi-pattern ``.pcr`` states, as :func:`rietx.refine_joint`
    takes it. Each field is named as the argument it goes to::

        rx.refine_joint(data, joint.structure, joint.instruments,
                        declare=joint.declare, weights=joint.weights)
    """

    #: one :class:`~rietx.schemas.Structure` per pattern, the same phases and
    #: atoms in each
    structure: list
    #: one :class:`~rietx.schemas.Instrument` per pattern
    instruments: list
    #: the :class:`~rietx.schemas.declaration.Declaration`: a phase's cell parameters per pattern
    #: where the file refines or states it per pattern, and the call's own
    #: defaults for the rest
    declare: object
    #: ``W_PAT`` over its mean, or ``None`` where the file weighs its patterns
    #: alike
    weights: list | None


def _one_per_pattern(value, n: int, name: str, where: str) -> list:
    if isinstance(value, (list, tuple)) and len(value) == n:
        return list(value)
    given = (f"{len(value)}" if isinstance(value, (list, tuple))
             else type(value).__name__)
    raise FullProfPcrError(
        f"{where}: {name}= takes a list with one entry per pattern, {n} here "
        f"in the file's order, not {given}")


def to_joint_refinement(model: FullProfModel, instruments, *,
                        phase=None, drop_parameter_ties: bool = False,
                        cell_limits: bool = True,
                        diagnostics: list[Diagnostic] | None = None) -> FullProfJoint:
    """The joint refinement a multi-pattern (``NPATT``) ``.pcr`` states.

    Parameters
    ----------
    model
        The file as :func:`read_fullprof_pcr` read it.
    instruments
        One :class:`~rietx.schemas.Instrument` per pattern, in the file's
        order. Each gives what the file does not, as in :func:`to_instrument`.
    phase
        The phase whose peak shape :func:`to_instrument` reads: one name for
        every pattern, or a list with one name or ``None`` per pattern.
    drop_parameter_ties, cell_limits
        As :func:`to_structure` takes them.
    diagnostics
        A list that gets what :func:`to_structure` and :func:`to_instrument`
        report on each pattern, and one ``FULLPROF_PHASE_HELD_AT_ZERO_IN_PATTERN``
        (``info``) per phase and pattern with ``JCONTR = 0``.

    Notes
    -----
    Every pattern gets every phase, since a joint refinement has one list. A
    phase the file leaves out of a pattern (``JCONTR = 0``) is there with
    ``scale`` 0, and that pattern's own parameters of it are held
    (``vary=False``), so no plan frees them.

    The atoms are shared, as in the file. A cell parameter is shared where
    every pattern the phase contributes to states one value and one codeword
    for it. Otherwise ``declare`` refines it per pattern, with those the space
    group ties to it. Scale, preferred orientation and every instrument term
    are per pattern, the joint call's own default. ``FULLPROF_TIE_DROPPED``
    reports a codeword that ties a per-pattern cell parameter, scale or March r
    across patterns.

    ``W_PAT`` weighs each pattern's χ² in FullProf's sum (manual eq. 3.4), and
    FullProf normalises the weights to sum to 1, so only their ratios matter.
    :func:`rietx.refine_joint` multiplies the same χ² by ``weights``, which come
    back with a mean of 1.

    The patterns, their fitted ranges and their excluded regions stay on
    ``model.patterns[N]``.

    Refused before anything is built: a single-pattern file, a list of the
    wrong length, a phase whose overall B (``Bov``) differs between patterns
    (:func:`to_structure` adds it to each atom's B, and the atoms are shared), and an isotope one neutron pattern gives
    a scattering length and another uses without one.
    """
    from ...crystallography.symmetry import cell_constraints
    from ...schemas.declaration import Declaration

    where = model.path or "<model>"
    n = len(model.patterns)
    if n < 2:
        raise FullProfPcrError(
            f"{where}: this file refines one pattern, so there is no joint "
            f"refinement to build. Call to_structure(model) and "
            f"to_instrument(model, instrument)")
    instruments = _one_per_pattern(instruments, n, "instruments", where)
    named = ([phase] * n if phase is None or isinstance(phase, str)
             else _one_per_pattern(phase, n, "phase", where))
    isotopes = {nam: user[1] for view in model.patterns
                for nam, user in view.user_scatterers.items()}
    overall_b: dict[int, tuple[int, float]] = {}
    for k, view in enumerate(model.patterns):
        for ph in view.phases:
            bare = {a.species_raw.upper() for a in ph.atoms
                    if a.species_raw.upper() in isotopes
                    and a.species != isotopes[a.species_raw.upper()]}
            if bare:
                raise FullProfPcrError(
                    f"{where}: neutron pattern {k + 1} uses {sorted(bare)} with "
                    f"no scattering length on its own LINE 12, where another "
                    f"pattern gives one. FullProf runs such a pattern at natural "
                    f"abundance, and a joint refinement has one isotope at each "
                    f"site. Repeat the LINE 12 entry in pattern {k + 1}")
            bov = _stated(ph, "bov")
            k0, bov0 = overall_b.setdefault(ph.index, (k, bov))
            if bov != bov0:
                raise FullProfPcrError(
                    f"{where}: phase {ph.name!r} has Bov = {bov0:g} in pattern "
                    f"{k0 + 1} and {bov:g} in pattern {k + 1}. FullProf adds "
                    f"each to every atom's Biso, and a joint refinement has one "
                    f"set of atoms. State one Bov for both, or build each "
                    f"pattern alone with to_structure(model, dataset=N)")

    built, optics = [], []
    for k, view in enumerate(model.patterns):
        found: list[Diagnostic] = []
        built.append(to_structure(
            model, dataset=k, drop_parameter_ties=drop_parameter_ties,
            cell_limits=cell_limits, diagnostics=found))
        # the instrument this call builds below carries the pattern's K
        found = [d for d in found if d.where != ["instrument.polarization"]]
        # a phase is counted within its pattern there and within the file here
        order = [ph.index - 1 for ph in view.phases]
        in_file = partial(re.sub, r"\bphases\.(\d+)",
                          lambda m, order=order: f"phases.{order[int(m[1])]}")
        reports = [d.model_copy(update={
            "where": [f"pattern.{k}.{p}" if p.startswith("instrument") else
                      in_file(p) for p in d.where],
            "message": in_file(d.message),
            "suggestion": d.suggestion and in_file(d.suggestion)})
            for d in found]
        found = []
        optics.append(to_instrument(model, instruments[k], phase=named[k],
                                    dataset=k, diagnostics=found))
        reports += [d.model_copy(update={
            "where": [f"pattern.{k}.{p}" for p in d.where]}) for d in found]
        for d in reports:
            # the atoms are shared, so each pattern's build reports them again
            if diagnostics is not None and d not in diagnostics:
                diagnostics.append(d)

    phases: list[list] = [[] for _ in range(n)]
    per_pattern: list[str] = []
    for i in range(int(model.control["nph"])):
        mine = {k: (ph, built[k].phases[at])
                for k, view in enumerate(model.patterns)
                for at, ph in enumerate(view.phases) if ph.index == i + 1}
        stand_in = next(iter(mine.values()))
        terms = {f"cell.{key}": [ph.cell[key] for ph, _ in mine.values()]
                 for key in _CELL_COLUMNS}
        split = {key for key in _CELL_COLUMNS
                 if len({(v.value, v.code) for v in terms[f"cell.{key}"]}) > 1}
        ties = cell_constraints(resolve_group(
            stand_in[1].space_group, stand_in[1].symmetry_operations)).ties
        split |= {key for key in _CELL_COLUMNS
                  if {ties.get(key, key)} & {ties.get(k, k) for k in split}}
        per_pattern += [f"phases.{i}.cell.{key}" for key in _CELL_COLUMNS
                        if key in split]
        own = {f"cell.{key}": terms[f"cell.{key}"] for key in _CELL_COLUMNS
               if key in split}
        own["scale"] = [ph.profile.get("scale") for ph, _ in mine.values()]
        if stand_in[1].preferred_orientation is not None:
            own["preferred_orientation.r"] = [
                ph.profile.get("pref1") for ph, _ in mine.values()]
        tied = []
        for path, values in own.items():
            numbers = [v.code.number for v in values if v and v.code]
            if len(set(numbers)) < len(numbers):
                tied.append(f"phases.{i}.{path}")
        if tied and diagnostics is not None:
            diagnostics.append(Diagnostic(
                level="warning", code="FULLPROF_TIE_DROPPED", where=tied,
                message=(f"{where}: one codeword ties {', '.join(tied)} of "
                         f"phase {stand_in[0].name!r} across patterns, and "
                         f"each pattern refines its own here."),
                suggestion="To refine one value for every pattern, start every "
                           "structure at one value and list the path in "
                           "Declaration.shared, out of per_pattern."))
        for k in range(n):
            if k in mine:
                phases[k].append(mine[k][1])
                continue
            absent = stand_in[1].model_copy(deep=True)
            absent.scale.value, absent.scale.vary = 0.0, False
            if absent.preferred_orientation is not None:
                absent.preferred_orientation.r.vary = False
            for key in split:
                getattr(absent.cell, key).vary = False
            phases[k].append(absent)
            if diagnostics is not None:
                diagnostics.append(Diagnostic(
                    level="info", code="FULLPROF_PHASE_HELD_AT_ZERO_IN_PATTERN",
                    where=[f"pattern.{k}.phases.{i}.scale"], value=0.0,
                    message=(f"{where}: phase {stand_in[0].name!r} does not "
                             f"contribute to pattern {k + 1} (JCONTR = 0), so "
                             f"its scale there is held at 0.")))

    weights = None
    stated = model.pattern_weights
    if stated is not None and len(set(stated)) > 1:
        weights = [w * n / sum(stated) for w in stated]
    return FullProfJoint(
        structure=[s.model_copy(update={"phases": ps})
                   for s, ps in zip(built, phases, strict=True)],
        instruments=optics, declare=Declaration(per_pattern=per_pattern),
        weights=weights)


def _fmt(v: float) -> str:
    return f"{v:.4g}"


def _merged_message(d: Diagnostic, structure, path: str | None) -> str:
    """The merge's message in the file's own terms: ``Occ``, not the reader's intermediate.

    The column's one free common factor cancels (:func:`occupancy_factor`), so
    the structure holds occupancy 1.0 for every site and the generic message's
    "8 x 1 = 8 -> 4 x 1 = 4, occupancy unchanged" would state a number the file
    never wrote.  This says what the file's ``Occ`` implies on each reading
    instead, with the counts of both (#1014 round 7, item 3): ``Occ`` is
    occupancy x m/M, so the same ``Occ`` is one full atom on the special
    position (m positions) and a part-atom on each of the M positions at the
    stated coordinates, the same content per cell either way.  Anything the
    merge said after its content sentence (coordinates released, a tensor
    projected) is carried over.
    """
    import numpy as np

    i, j = _atom_paths.locate(d.where[0], structure.phases)
    phase = structure.phases[i]
    atom = phase.atoms[j]
    sg = resolve_group(phase.space_group, phase.symmetry_operations)
    merge = site_twin_merge(sg, phase.cell.lengths_angles(),
                            np.array([atom.x.value, atom.y.value, atom.z.value]))
    notes = message_notes(d.message)
    prefix = f"{path + ': ' if path else ''}{d.where[0]}: "
    if merge is None:        # the structure's own gate acted on what the reader's did not
        return d.message     # already carries the file prefix (``source=`` above)
    stated = [round(float(v), 6) for v in (atom.x.value, atom.y.value, atom.z.value)]
    onto = [round(float(v), 6) for v in merge.position]
    part = merge.after / merge.before
    return (
        f"{prefix}site {atom.label!r} of phase {phase.name!r}: FullProf's Occ is "
        f"occupancy x m/M (times one free common factor, which cancels), so this "
        f"column reads the site as one full atom on its special position, "
        f"{merge.after} positions, and it was moved onto {onto} from the stated "
        f"{stated}, where it puts {merge.before} positions in pairs "
        f"{merge.gap:.2g} Å apart.  The other reading of the same Occ is a split "
        f"pair of part-atoms at the stated position: {merge.before} positions at "
        f"occupancy {_fmt(part)} each, which holds {_fmt(merge.before * part)} "
        f"atoms per cell, as {merge.after} x 1 = {_fmt(merge.after)} does on the "
        f"special position.  If the file meant the split pair, state the "
        f"occupancy on the special position instead." + notes)


# ------------------------------------------------------------------- the writer


def _bare_symbol(xhm: str) -> str:
    return xhm.split(":", 1)[0].strip()


def _finite(value: float, what: str) -> float:
    """``value``, or a refusal naming the field: ``repr`` spells a non-finite
    one ``inf``/``nan``, which FullProf does not parse (``io/CLAUDE.md`` §
    Project writers)."""
    if not math.isfinite(value):
        raise ValueError(
            f"{what} is {value!r}, which `repr` spells '{value}' and FullProf "
            f"does not parse — refused here rather than written into a file "
            f"that fails in another program")
    return value


def _radiation(instrument: Instrument | None, *, strict: bool = True,
               diagnostics: list[Diagnostic] | None = None
               ) -> tuple[int, float, float, float]:
    """``(Job, Lambda1, Lambda2, Ratio)`` for LINE 4 and LINE 8.

    No instrument: Cu Kα1/Kα2 at Ratio 0.5 from the package's own anode table,
    the writer's placeholder before an ``instrument`` could be passed. An X-ray
    source of one line writes ``Lambda2 = Lambda1`` and ``Ratio = 0`` (the
    manual: "=λ1 for monochromatic beam"), two lines write the second line's
    weight relative to the first as ``Ratio = I2/I1``; a neutron CW source is
    ``Job = 1`` at one wavelength. Refused by name: more than two lines and a
    declared harmonic, neither of which LINE 8 has a slot for; a non-finite
    wavelength or weight; a first line of weight 0, which has no ratio to be
    relative to; and a negative second weight, since a negative ``Ratio`` is
    FullProf's flag that U, V, W for the second wavelength follow, which
    desynchronises every later line.
    """
    from ...schemas.instrument import _KA_DOUBLETS, Instrument
    if instrument is None:
        ka1, ka2 = _KA_DOUBLETS["CuKa"]
        return 0, ka1, ka2, 0.5
    if not isinstance(instrument, Instrument):
        raise TypeError(
            f"instrument must be a constant-wavelength rietx.Instrument, got "
            f"{type(instrument).__name__}: a FullProf time-of-flight file "
            f"(Job = -1) has a different profile block, which this writer "
            f"does not write")
    from .export_loss import setting_changed
    source = instrument.source
    if source.harmonics:
        orders = ', '.join(f'n = {h.order}' for h in source.harmonics)
        setting_changed(
            strict, diagnostics,
            f"instrument declares harmonics ({orders}), and "
            f"a .pcr's LINE 8 states at most two wavelengths with one ratio "
            f"and no lambda/n contamination, so the file would compute a "
            f"different pattern from rietx's",
            where="instrument.source.harmonics",
            message=f"Harmonic contamination ({orders}). The file states none.",
            setting="Harmonic contamination")
    if source.kind == "neutron_cw":
        lam = _finite(source.wavelength.value, "instrument.source.wavelength")
        return 1, lam, lam, 0.0
    lines = source.lines
    if len(lines) == 1:
        lam = _finite(lines[0].wavelength.value, "instrument.source.lines.0.wavelength")
        return 0, lam, lam, 0.0
    if len(lines) == 2:
        lam1, lam2, w1, w2 = (
            _finite(v, f"instrument.source.lines.{k}")
            for v, k in ((lines[0].wavelength.value, "0.wavelength"),
                         (lines[1].wavelength.value, "1.wavelength"),
                         (lines[0].weight.value, "0.weight"),
                         (lines[1].weight.value, "1.weight")))
        if w1 <= 0.0:
            raise ValueError(
                f"instrument.source.lines.0.weight is {w1!r}, and LINE 8's "
                f"Ratio is the second line's intensity over the first's, so a "
                f"first line of no intensity has no ratio to write")
        if w2 < 0.0:
            raise ValueError(
                f"instrument.source.lines.1.weight is {w2!r}, and a negative "
                f"LINE 8 Ratio is FullProf's flag that U, V, W for the second "
                f"wavelength follow on later lines, so every line after it "
                f"would be read as the wrong field")
        return 0, lam1, lam2, w2 / w1
    setting_changed(
        strict, diagnostics,
        f"instrument's source has {len(lines)} emission lines, and a .pcr's "
        f"LINE 8 states at most two (Lambda1, Lambda2 and their intensity "
        f"Ratio)", where="instrument.source.lines",
        message=f"{len(lines)} emission lines. The file states the first two.",
        setting="Emission lines", instead="first two only")
    return _radiation(instrument.model_copy(update={"source": source.model_copy(
        update={"lines": list(lines[:2]), "harmonics": []})}))


def _instrument_terms(instrument: Instrument | None, *,
                      write_zero_shift: bool = False, strict: bool = True,
                      diagnostics: list[Diagnostic] | None = None) -> dict:
    """The ``.pcr`` terms rietx's instrument maps onto, and what it cannot.

    Three map exactly, each measured against FullProf 8.20 (fp2k, February
    2025) as a black box on the fluorapatite example, its calculated pattern
    against rietx's within 1.8e-3 of the largest peak, where the comparison's
    own floor is 1.3e-3 (WP-2378):

    * **sample displacement** s (Bragg-Brentano) as ``SyCos`` =
      -(2s/R)(180/π), FullProf's "systematic 2θ shift with cos θ dependence"
      in degrees (manual p. 56, eq. 3.37, and p. 83, LINE 14); rietx's law is
      Δ2θ = -(2s/R)cos θ rad (Wilson 1963), R the goniometer radius, which a
      Bragg-Brentano geometry always declares (``Geometry``'s validator).
      Measured: 1.32e-3, against 0.96
      with the term left out.
    * **sample transparency** t (Bragg-Brentano) as ``SySin`` = -t(180/π),
      the sin 2θ shift in degrees (manual p. 56, eq. 3.38); rietx's law is
      Δ2θ = -t sin 2θ rad. Measured: 1.32e-3, against 0.82 left out.
    * **polarisation** K ≠ 1/2 (X-ray) as ``Ilo = 3``, ``Cthm = 1``,
      ``Rpolarz = 1 - K``. FullProf's Lp is (1 - K' + K' Cthm cos² 2θ)/(2 sin²θ
      cos θ) with K' = Rpolarz applied under Ilo = 3 (manual p. 53, eq. 3.26;
      p. 70, Ilo; p. 76, Rpolarz); rietx's is (K + (1 - K) cos² 2θ)/(sin²θ cos θ)
      (``model.corrections.lorentz_polarization``), so K' = 1 - K gives the
      same angular dependence and the constant 2 falls into the scale.
      Measured: 1.75e-3 at K = 0.95 (4.9e-2 unpolarised) and 1.66e-3 at K = 0.3.

    Every other term is refused under ``strict`` (``io/CLAUDE.md`` § Project
    writers), since the file would compute a different pattern. Under
    ``strict=False`` it is written at FullProf's identity and named
    (:mod:`.export_loss`). The zero shift is the caller's
    (``write_zero_shift``); ``.prm``'s writer is the precedent for refusing it.
    Returns the LINE-3, LINE-8 and LINE-14 values to write.
    """
    from .export_loss import absorption_in_use, automatic_slit_in_use, setting_changed

    terms = dict(sycos=0.0, sysin=0.0, ilo=0, cthm=1.0, rpolarz=0.0, zero=0.0)
    if instrument is None:
        return terms

    def lost(refusal, where, message, setting):
        setting_changed(strict, diagnostics, refusal, where=where,
                        message=message, setting=setting)

    from ...help import _setting_words

    def label_of(path):
        return _setting_words([path])

    geometry = instrument.geometry
    if write_zero_shift:
        terms["zero"] = float(instrument.zero_shift.value)
    elif instrument.zero_shift.value != 0.0:
        lost(f"instrument.zero_shift is {instrument.zero_shift.value!r}, and "
             f"this writer does not map it onto the .pcr's own term, so the "
             f"file would place every peak where rietx does not; set it to 0 "
             f"and let FullProf refine its own",
             "instrument.zero_shift",
             f"Zero shift {instrument.zero_shift.value:g}°. The file states 0.",
             label_of("instrument.zero_shift"))
    bb = geometry.kind == "bragg_brentano"
    s = geometry.sample_displacement.value
    t = geometry.sample_transparency.value
    if bb:
        # `+ 0.0` writes 0.0 rather than -0.0 at the identity
        radius = float(geometry.goniometer_radius_mm)
        terms["sycos"] = -2.0 * s / radius * 180.0 / math.pi + 0.0
        terms["sysin"] = -t * 180.0 / math.pi + 0.0
    held = [] if bb else [
        ("instrument.geometry.sample_displacement", s),
        ("instrument.geometry.sample_transparency", t)]
    held += [("instrument.geometry.capillary_offset_along_beam",
              geometry.capillary_offset_along_beam.value),
             ("instrument.geometry.capillary_offset_across_beam",
              geometry.capillary_offset_across_beam.value)]
    for what, value in held:
        # the words the GUI uses for the parameter (WP-2378)
        label = label_of(what)
        if value != 0.0:
            lost(f"{what} is {value!r}, and this writer does not map it onto "
                 f"the .pcr's own term, so the file would place every peak "
                 f"where rietx does not; set it to 0 and let FullProf refine "
                 f"its own", what,
                 f"{label} {value:g}. The file states none.", label)
    if geometry.surface_roughness is not None:
        lost(f"instrument.geometry.surface_roughness is a "
             f"{geometry.surface_roughness.kind!r} model, which this writer "
             f"does not map, so the file would state intensities rietx does "
             f"not compute", "instrument.geometry.surface_roughness",
             f"Surface roughness ({geometry.surface_roughness.kind.capitalize()}). "
             f"The file states none.", "Surface roughness")
    absorbing = absorption_in_use(geometry)
    if absorbing:
        lost(f"{absorbing[1]}, and this writer writes muR = 0 with no absorption "
             f"correction, so the file would state intensities rietx does not "
             f"compute", "instrument.geometry",
             "Absorption correction. The file states muR = 0, "
             "with no absorption correction.", "Absorption correction")
    if (slit := automatic_slit_in_use(geometry)) is not None:
        lost(slit[1], slit[0], slit[2], "Automatic divergence slit")
    source = instrument.source
    if source.kind == "xray_cw" and source.polarization.value != 0.5:
        k = float(source.polarization.value)
        terms.update(ilo=3, cthm=1.0, rpolarz=1.0 - k)
    if instrument.extra_components:
        lost(f"instrument.extra_components holds "
             f"{len(instrument.extra_components)} declared hump or peak "
             f"component(s), which this writer does not write, so the file "
             f"would state a pattern without them",
             "instrument.extra_components",
             f"{len(instrument.extra_components)} extra background "
             f"component(s). The file states none.", "Extra background peaks")
    return terms


def _refuse_unreadable_dispersion(phase, atom, fp: float, fpp: float,
                                  lam: float, *, strict: bool = True,
                                  diagnostics: list[Diagnostic] | None = None
                                  ) -> None:
    """Refuse at write a pair :func:`_check_stated_dispersion` would refuse on read.

    A ``Structure`` carries no dispersion, so the reader accepts only a pair
    within tolerance of rietx's own at the file's primary wavelength; a file
    stating any other (a measured ``Dispersion.overrides`` entry, or the
    zeros ``dispersion=None`` means) would be one this module could not read
    back, and the refusal belongs on the way out (#568 review round 3).
    """
    why = _dispersion_disagreement(atom.species, fp, fpp, lam)
    if why is not None:
        from .export_loss import CODE_READ_BACK, setting_changed
        off = fp == 0.0 and fpp == 0.0
        if off and not strict and any(
                d.code == CODE_READ_BACK and d.where == ["instrument.source.dispersion"]
                for d in diagnostics or ()):
            return      # one note says dispersion is off, for every species
        setting_changed(strict, diagnostics, (
            f"phase {phase.name!r}: atom {atom.label!r}: the instrument's "
            f"dispersion for {atom.species} is f' = {fp!r}, f'' = {fpp!r}, and "
            f"{why}. FullProf would compute with the pair the file states, "
            f"but this module's reader refuses any pair other than rietx's "
            f"Cromer-Liberman value (a Structure carries no dispersion), so "
            f"the file could not be read back. A measured override or "
            f"`source.dispersion = None` (f' = f'' = 0) cannot be exported "
            f"yet"), where="instrument.source.dispersion",
            # FullProf computes with the pair LINE 12 states (ITY = 2), so the
            # file is FullProf's exact statement; only this reader refuses it
            level="info",
            message=("Anomalous dispersion is off. The file states f′ = f″ = "
                     "0 for every species, which FullProf computes with. "
                     "rietx's own FullProf reader will not read the file back."
                     if off else
                     f"Anomalous dispersion of {atom.species} (f′ {fp:g}, "
                     f"f″ {fpp:g}). The file states these values. rietx's own "
                     f"FullProf reader will not read the file back."))


def _anomalous(phase, atom, typ: str, dispersion, wavelengths: tuple[float, ...],
               *, strict: bool = True,
               diagnostics: list[Diagnostic] | None = None
               ) -> tuple[float, float, int]:
    """LINE 12's ``(DFP, DFPP, 2)`` for an X-ray ``Typ``: rietx's own f′, f″.

    Measured against FullProf 8.20 as a black box (#568 review): a file with
    no LINE 12 is computed with FullProf's **own** f′/f″, which it prints and
    which are not rietx's (Fe at 1.85 Å: −2.095/0.566 against Cromer-Liberman
    −2.548/0.521; a CsCl-type FeAl's Icalc/rietx spread 9.7 % over hkl), so
    the file always states them. ITY = 2 is "just Df′ and Df″", with
    FullProf's tabulated sinθ/λ part of f, under the lower-case ``NAM``
    (manual pp. 79–80); measured, it takes the values for an element and an
    ion ``Typ`` alike, and the FeAl spread falls to 0.31 %. rietx applies one
    f′ + i·f″ per element at the primary line, as FullProf does per ``NAM``.
    Where rietx gives the second line a pair of its own
    (``dispersion.resolve_lines``, WP-2416) the file cannot, so that is a
    changed setting. A pair the reader would refuse (an override beyond tolerance, the zeros of
    ``dispersion=None``) is refused here (:func:`_refuse_unreadable_dispersion`).
    """
    if len(typ) > _NAM_WIDTH:
        raise ValueError(
            f"phase {phase.name!r}: atom {atom.label!r}: Typ {typ!r} is longer "
            f"than LINE 12's {_NAM_WIDTH}-character NAM, which states its "
            f"anomalous dispersion, and FullProf stops on a longer name")
    if dispersion is None:
        fp = fpp = 0.0
        _refuse_unreadable_dispersion(phase, atom, fp, fpp, wavelengths[0],
                                      strict=strict, diagnostics=diagnostics)
        return fp, fpp, 2
    from ...crystallography.dispersion import OUT_OF_BAND_ESCAPE, resolve_lines
    from .export_loss import setting_changed
    try:
        lines = resolve_lines([atom.species], wavelengths, dispersion.overrides)
    except (KeyError, ValueError) as exc:
        # a strict write refuses both ways out the table names (``dispersion =
        # None``, an override) as unreadable back, so neither is advice there
        # (WP-1532)
        reason = str(exc).removesuffix(OUT_OF_BAND_ESCAPE) if strict else str(exc)
        raise ValueError(f"phase {phase.name!r}: atom {atom.label!r}: "
                         f"{reason}") from None
    f, last = lines[0][atom.species], lines[-1][atom.species]
    if lines[-1] is not lines[0]:
        setting_changed(
            strict, diagnostics,
            f"phase {phase.name!r}: atom {atom.label!r}: rietx computes "
            f"{atom.species} with f' = {last.real:.3f}, f'' = {last.imag:.3f} at the "
            f"{wavelengths[-1]} A line and f' = {f.real:.3f}, f'' = {f.imag:.3f} at the "
            f"{wavelengths[0]} A line, and a .pcr states one pair for both, so "
            f"FullProf would compute a different pattern. Write it from a "
            f"single-line instrument, or pass strict=False and "
            f"diagnostics=[] to write the first line's pair",
            where="instrument.source.dispersion",
            message=f"Anomalous dispersion of {atom.species} at the second "
                    f"emission line. The file states the first line's f\u2032 "
                    f"and f\u2033 for both.",
            setting=f"f\u2032, f\u2033 of {atom.species} at line 2",
            instead="as line 1")
    fp = _finite(f.real, f"the f' of {atom.species}")
    fpp = _finite(f.imag, f"the f'' of {atom.species}")
    _refuse_unreadable_dispersion(phase, atom, fp, fpp, wavelengths[0],
                                  strict=strict, diagnostics=diagnostics)
    return fp, fpp, 2


def _widths(phase, instrument: Instrument | None, *, strict: bool = True,
            diagnostics: list[Diagnostic] | None = None,
            index: int = 0) -> list[float]:
    """LINE 27's ``U V W X Y GauSiz`` for ``phase``, FullProf's Npr = 7.

    FullProf's TCH pseudo-Voigt (Npr = 7; manual eqs 3.24–3.25) is
    ``H_G² = U tan²θ + V tanθ + W + IG/cos²θ`` and ``H_L = X tanθ + Y/cosθ``,
    each a FWHM in degrees 2θ (U, V, W in deg², "the units of parameters U V W
    IG are (degrees 2θ)²"), with η from the same Thompson, Cox & Hastings
    (1987, *J. Appl. Cryst.* **20**, 79) quintic rietx uses. rietx's laws are the same functions with the
    Lorentzian letters swapped (``x`` is rietx's 1/cosθ size term, ``y`` its
    tanθ strain term; ``model/profiles/caglioti.py``), and FullProf states
    widths **per phase**, so each phase gets rietx's instrument widths plus its
    own sample terms: ``U = u + gauss_strain``, ``V = v``, ``W = w``,
    ``X = y + lor_strain``, ``Y = x + lor_size``, ``GauSiz = gauss_size``.

    No instrument: the widths of a default ``ProfileTCHZ()`` — never zero,
    because FullProf refuses a phase whose U = V = W = 0 with no resolution
    file ("Zero half-width parameters ... and NO resolution-file provided!",
    issue #557).
    """
    from ...schemas.instrument import ProfileTCHZ, box_in_use, tail_in_use
    from .export_loss import setting_changed
    profile = ProfileTCHZ() if instrument is None else instrument.profile
    strain_block = False
    if profile.shape != "tchz_pv":
        setting_changed(strict, diagnostics, (
            f"instrument.profile.shape is {profile.shape!r}, the exact "
            f"Gaussian-Lorentzian convolution, and FullProf's constant-"
            f"wavelength profile for these widths is the Thompson-Cox-"
            f"Hastings pseudo-Voigt approximation to it (Npr = 7); FullProf "
            f"has no exact Voigt, so the file would compute a different "
            f"profile. Write it from a 'tchz_pv' instrument"),
            where="instrument.profile.shape",
            message="Exact Voigt peak shape. The file states the "
                    "Thompson-Cox-Hastings pseudo-Voigt with the same widths.",
            setting="Exact Voigt peak shape", instead="as TCH pseudo-Voigt")
    if box_in_use(profile):
        setting_changed(
            strict, diagnostics,
            "instrument.profile declares the monochromator box "
            "(box_a, box_b), and this writer has no FullProf statement for a "
            "pseudo-Voigt convolved with a box; writing the widths without it "
            "would state narrower, rounder lines than rietx computes. Write "
            "from an instrument without the box term",
            where="instrument.profile.box_a",
            message="Monochromator box width. The file states the peak "
                    "shape without it.", setting="Monochromator box")
    if tail_in_use(instrument):
        setting_changed(
            strict, diagnostics,
            "instrument declares a tail_extent peak equation, and this writer "
            "has no FullProf statement for a pseudo-Voigt convolved with a "
            "one-sided exponential; writing the widths without it would state "
            "symmetric lines where rietx computes tailed ones. Write from an "
            "instrument without the tail",
            where="instrument.profile.tail_extent",
            message="Peak tail. The file states the peak shape without it.",
            setting="Peak tail")
    if phase.microstrain is not None:
        setting_changed(
            strict, diagnostics,
            f"phase {phase.name!r} carries a Stephens anisotropic-strain "
            f"block, and this writer does not map it onto FullProf's own "
            f"Str = 1 strain model; writing the phase without it would state "
            f"narrower lines than rietx computes",
            where=f"phases.{index}.microstrain",
            message=f"Anisotropic strain on {phase.name}. The file states no "
                    f"strain broadening for this phase.",
            setting="Anisotropic strain")
        # a block replaces lor_strain, whose stored value rietx then ignores
        # (CompiledModel.lor_strain_term), so the file states it as zero too
        strain_block = True
    terms = {name: _finite(param.value, what) for name, param, what in (
        ("u", profile.u, "instrument.profile.u"),
        ("v", profile.v, "instrument.profile.v"),
        ("w", profile.w, "instrument.profile.w"),
        ("x", profile.x, "instrument.profile.x"),
        ("y", profile.y, "instrument.profile.y"),
        ("gauss_strain", phase.gauss_strain, f"phase {phase.name!r} gauss_strain"),
        ("gauss_size", phase.gauss_size, f"phase {phase.name!r} gauss_size"),
        ("lor_strain", phase.lor_strain, f"phase {phase.name!r} lor_strain"),
        ("lor_size", phase.lor_size, f"phase {phase.name!r} lor_size"))}
    if strain_block:
        terms["lor_strain"] = 0.0
    return [terms["u"] + terms["gauss_strain"], terms["v"], terms["w"],
            terms["y"] + terms["lor_strain"], terms["x"] + terms["lor_size"],
            terms["gauss_size"]]


def _held_flags(structure: Structure, instrument: Instrument | None,
                numbers: dict[str, int], restated: list[str]) -> list[str]:
    """The free parameters that got no codeword of their own (WP-1911).

    ``numbers`` holds each source the writer gave a FullProf parameter number.
    A FullProf width is the instrument's plus the sample's in one number, so no
    codeword can state either flag, and every instrument term is written held
    but a manual background's heights.  ``restated`` lists the phases written
    on hexagonal axes, whose held cell and sites
    ``FULLPROF_RHOMBOHEDRAL_RESTATED`` names.
    """
    from .topas_refined import stored_rows

    def key(path: str) -> str:
        head, _, rest = path.partition(".")
        if head == "phases":
            index, _, rest = rest.partition(".")
            return f"{index}:phases.0.{rest}"
        return f"background:{path.rsplit('.', 1)[-1]}"

    def on_new_axes(path: str) -> bool:
        # the cell and the coordinates alone: an occupancy is held there too,
        # and the restatement's note does not say so
        return any(re.match(rf"{re.escape(base)}\.(cell\.|atoms\.{SEGMENT}\.(x$|y$|z$|dof\.))",
                            path) for base in restated)

    # LINE 8 holds one neutron wavelength (a further line is a harmonic) or
    # the first two X-ray lines
    lines = 1 if instrument is not None and instrument.source.kind == "neutron_cw" else 2

    def not_in_file(path: str) -> bool:
        # an anisotropic site is written as its B, and an emission line past
        # LINE 8's is left out; each has its own note
        m = re.match(r"instrument\.source\.lines\.(\d+)\.", path)
        return ".adp." in path or (m is not None and int(m[1]) >= lines)

    return [r.path for r in stored_rows(structure, instrument)
            if r.vary and key(r.path) not in numbers
            and not on_new_axes(r.path) and not not_in_file(r.path)]


def _limit_not_written(param: Parameter, number: int | None, entry: tuple,
                       phase, restated: bool) -> str | None:
    """Why a written cell edge's or Biso's bound cannot be a LINE-47 limit.

    ``None`` where it can: the parameter is refined, so it has its own
    codeword ``number`` (``p`` of the codeword ``10p + m``; a space-group tie that
    shares it is named below), both ends are finite,
    and :func:`read_fullprof_pcr` with :func:`limit_readings` would apply the
    limit to the same entry, which this asks of the reader's own predicates
    (:func:`_undefined_at`, :func:`_cell_entry_tied`) rather than restating
    them. A cell entry and ``biso`` refine in FullProf's units (A, degrees,
    B in A^2; manual p. 126), so the bound is written unchanged. ``entry`` is
    ``("cell", key)`` or ``("atom", "biso")``; ``phase`` is the phase as
    written, after any restatement on hexagonal axes.
    """
    kind, key = entry
    if kind == "cell" and restated:
        return ("the phase is written on hexagonal axes, which FullProf reads "
                "for an R symbol, and a bound on a rhombohedral cell entry has "
                "no counterpart there")
    if number is None:
        return ("it is held, and a .pcr limit names the number of a refined "
                "parameter's codeword (LINE 47, manual p. 126)")
    if not (math.isfinite(param.min) and math.isfinite(param.max)):
        return ("it is one-sided, and a .pcr limit is an interval with two "
                "finite ends")
    if not param.min <= param.value <= param.max:
        return (f"the value {param.value:g} lies outside it, and the reader "
                f"applies no limit its value lies outside")
    if kind == "cell":
        limit = ParameterLimit(number=number, low=param.min, high=param.max,
                               ibound=0)
        return (_undefined_at(entry, None, limit)
                or _cell_entry_tied(None, key, phase))
    return None


def _limits_not_written(unwritten: list[tuple], structure: Structure) -> list[Diagnostic]:
    """One ``FULLPROF_LIMITS_NOT_WRITTEN`` per family, phase, bound and reason.

    ``where`` lists every path; the message names them in words
    (``help._setting_words``), so a phase's three bounded cell lengths are one
    row reading "the lattice parameter a, b, c of fluorapatite" rather than
    three rows spelling dot-paths (WP-2378, the export dialog lists these).
    """
    from ...help import _setting_words, help_for
    from .export_loss import record

    groups: dict[tuple, list] = {}
    for path, param, why in unwritten:
        parts = path.split(".")
        key = (id(help_for(path)), parts[1], param.min, param.max, why)
        groups.setdefault(key, []).append((path, param))
    out = []
    for (_, _, lo, hi, why), rows in groups.items():
        paths = [p for p, _ in rows]
        words = _setting_words(paths, structure, start=False)
        several = len(paths) > 1
        if several and why.startswith("it is held"):
            why = "they are held" + why[len("it is held"):]
        record(paths, "Limits on " + _setting_words(paths, start=False,
                                                    place=False))
        out.append(Diagnostic(
            level="info", code="FULLPROF_LIMITS_NOT_WRITTEN", where=paths,
            value=None if several else rows[0][1].value,
            message=(f"The bound [{lo:g}, {hi:g}] on the {words} is not "
                     f"written to the .pcr: {why}. Read back, "
                     f"{'they have' if several else 'it has'} no bound.")))
    return out


def from_structure(structure: Structure, *,
                   instrument: Instrument | None = None,
                   diagnostics: list[Diagnostic] | None = None,
                   write_zero_shift: bool = False,
                   strict: bool = True) -> str:
    """Serialise ``structure`` as a FullProf ``.pcr`` — the inverse of
    :func:`to_structure`.

    Carries exactly what :func:`to_structure` reads back: per phase, the
    space group, the six cell edges, and every atom's coordinates, Biso and
    ``vary``. Beside that, what FullProf needs to *run* the file rather than
    only to parse it:

    * **the profile widths**, as FullProf's TCH pseudo-Voigt (``Npr = 7``):
      ``instrument``'s Caglioti and Lorentzian widths plus each phase's own
      sample terms, per phase (:func:`_widths` states the translation). With
      no ``instrument`` the widths are a default ``ProfileTCHZ()``'s, never
      zero: FullProf refuses a phase with U = V = W = 0 and no resolution file
      before it reads anything else (issue #557), so the zero widths this
      writer used to call inert made every file it wrote unrunnable.
    * **the radiation**, from ``instrument`` (:func:`_radiation`): ``Job = 0``
      with one or two X-ray lines, ``Job = 1`` for a CW neutron source, or Cu
      Kα1/Kα2 without one.
    * **the species in FullProf's spelling**, which depends on the radiation
      (:func:`fullprof_species`): ``ZR+4``/``O-2`` for X-rays, the bare element
      for neutrons, and an isotope as a LINE-12 user scattering length on a
      neutron file (refused on an X-ray one, which has no slot for it). A
      call with no ``instrument`` always writes an X-ray file, so a deuterated
      structure (``D``, ``7Li``) needs a neutron ``instrument``, or its sites
      respelled as the element, before it can be exported. No species is
      refused for its charge: an ion rietx's X-ray table lacks (``Fe+``) is
      written as the neutral element rietx computed, and named
      ``FULLPROF_SPECIES_WRITTEN_NEUTRAL`` when ``diagnostics=`` is a list.
    * **the anomalous dispersion** on an X-ray file, as one LINE-12
      ``nam f′ f″ 2`` per ``Typ`` (:func:`_anomalous`): rietx's own
      Cromer-Liberman values at the primary line. Without them FullProf
      applies its own table
      (measured), which is not rietx's away from Cu Kα. With no
      ``instrument`` they are resolved at the placeholder Cu Kα lines, so an
      element with an edge there (Eu, Ho) is refused, naming ``instrument=``
      with a source whose wavelength has a value for it.
      :func:`read_fullprof_pcr` reads these lines back and accepts a pair
      within ``_DISPERSION_ATOL_E`` of rietx's own, so the first two forms
      round-trip. A measured ``Dispersion.overrides`` pair, or the zeros of
      ``dispersion=None``, would be refused by that reader (a ``Structure``
      carries no dispersion), so the writer refuses them, naming the atom.

    ``write_zero_shift=True`` (default ``False``, which refuses a non-zero zero
    shift as below) writes ``instrument.zero_shift`` as the ``.pcr``'s ``Zero``,
    with its codeword held.  The convention is measured against FullProf 8.20
    (black box): ``Zero`` is in degrees 2θ and has rietx's sign, a constant
    added to the calculated 2θ, so ``Zero = +0.1`` moves a line by +0.1° where
    ``zero_shift = +0.1`` does, and the calculated patterns agree to 9e-5 of
    their maximum (4.4e-2 at the opposite sign).  :func:`read_fullprof_pcr`
    reads it back as ``FullProfModel.zero_shift["zero"]``.  (#723, first item.)

    Stated in FullProf's own terms, each measured against fp2k 8.20 to the
    comparison's floor (:func:`_instrument_terms`, WP-2378): a Bragg-Brentano
    displacement as ``SyCos`` and transparency as ``SySin`` (manual eq. 3.37,
    3.38), an X-ray polarisation as ``Ilo = 3``, ``Cthm = 1``,
    ``Rpolarz = 1 - K`` (eq. 3.26), and March-Dollase preferred orientation as
    ``Nor = 1`` with ``Pref1 = r``. What still does not travel, at its
    identity: the zero shift (unless ``write_zero_shift``), a displacement or
    transparency off Bragg-Brentano, the capillary offsets, absorption (no
    ``mu_r``/``mu_t``/specimen dimension, and not a transmission plate),
    surface roughness, declared extra components, texture, extinction (0) and
    a declared peak equation. Each is written at FullProf's identity (``Zero = 0``, ``muR = 0``), and
    each is **refused away from its identity** under ``strict=True`` (the
    ``.prm`` writer's zero shift is the precedent), because the file would
    compute a different model; ``strict=False`` writes it at the identity and
    names it (:mod:`.export_loss`). Two things do not travel at any value: the
    fitted 2θ range and the background. FullProf has polynomial and Chebyshev
    backgrounds (``_BACKGROUND_LINES``), and this writer does not translate a
    fitted one into them. The file holds two points at height 10 in its place,
    with codeword 0, so FullProf holds them until the user sets a background.
    ``EXPORT_FIELD_NOT_WRITTEN`` says so at either ``strict`` when an
    ``instrument`` is given (#2582); a call without one gave the writer no
    background to lose. The same code names a phase whose intensities rietx
    does not take from its atoms
    (:func:`~.export_loss.intensities_not_written`), a restraint or a rigid
    body, and a refine flag no codeword here states: a width's, a preferred
    orientation's or an instrument term's (WP-1911). None of those last three
    moves the calculated pattern. The one
    exception on the background is a manual background, whose points the user placed and which FullProf states
    the same way (``Nba`` ≥ 2 points, each with its height and codeword, a
    held height's codeword 0). Its straight lines are written exactly. Its
    cubic spline is written as straight lines through the same points, the
    closest curve the file can state, and ``FULLPROF_BACKGROUND_STRAIGHTENED``
    says so: the manual's spline ``Nba`` collides with the release notes'
    ``-4`` and ``-5`` (:func:`read_fullprof_pcr`). Otherwise the file
    carries safe, inert values (a two-point flat background, one cycle) purely so
    it is *complete* — a ``.pcr`` is positional with no keyword to
    resynchronise on, so every line :func:`read_fullprof_pcr` expects must
    exist even where a ``Structure`` carries nothing for it. Refused by name
    under ``strict=True``, because the file would state a different profile
    from rietx's: an exact Voigt shape (TCH pV under ``strict=False``), a
    Stephens strain block, axial divergence (``S_L``/``D_L`` at
    ``AsyLim = 180`` under ``strict=False``, within 3.6 % of the largest peak
    on fap), harmonics, more than two emission lines (the first two under
    ``strict=False``); and at any ``strict``, a first line of weight 0, a negative second
    weight (a negative ``Ratio`` is FullProf's flag for a second U, V, W
    block), and a non-finite wavelength, weight or width, each by its field.

    **Bounds on the cell and on ``biso``** travel as ``Nre`` hard limits
    (LINE 47, manual p. 126), one per bounded entry on that entry's own
    codeword number, in FullProf's units, which are rietx's for these entries
    (Å, degrees, B in Å²). They are the entries :func:`to_structure` applies a
    limit to, so a ``Structure`` that reader bounded, written and read back,
    has the same bounds (FullProf holds them in least squares too:
    ``docs/practice.md`` § Limits a control file declares). A bound a limit
    cannot carry is named in ``FULLPROF_LIMITS_NOT_WRITTEN`` (info), one row
    per family, phase, bound and reason, when ``diagnostics=`` is a list
    (:func:`_limit_not_written`, :func:`_limits_not_written`): on a held
    parameter, which has no codeword number; a one-sided bound; a cell entry
    rietx ties or fixes by the space group, where the reader would bind
    nothing with it; and a rhombohedral cell restated on hexagonal axes. A
    bound on any other entry (an occupancy, a scale, a width) is not written
    and not named: :func:`to_structure` rebuilds those entries with the
    schema's own floors and never bounds them from a limit.

    The codewords state the stored ``vary`` flags as one ``ParameterTable``
    reads them (:func:`~.topas_refined.stored_rows`, #1853), as the TOPAS
    writer does. FullProf 8.20 applies the Laue class's cell constraints
    itself (measured, `docs/docs/switching/fullprof.md`); whether it
    constrains a special position's coordinates itself is not measured, so
    the file states the site ties. Every free
    parameter gets its own codeword number (``10 * n + 1``, `n` counting up
    from 1). A value the table ties to one free source shares that source's
    number, with the tie's coefficient as the multiplier: a tetragonal ``b``
    shares ``a``'s, and a 4h site's ``y`` shares its ``x``'s. A
    symmetry-fixed value is held whatever its flag says, and a fully fixed
    site asking to vary is refused, as the table refuses it. A tie to two
    sources, or with a coefficient one codeword cannot carry, is refused. A
    user tie is not written: a Structure carries no record of one.

    FullProf's ``Occ`` column is discarded by :func:`to_structure` — every
    atom always comes back fully occupied — so this writer computes it from
    each site's own multiplicity (``Occ = M_site / M_general``, the *only*
    value that makes every ratio equal to 1 and so passes
    :func:`occupancy_factor`'s consistency check). That is the fully
    occupied value, so an atom whose ``occ`` is not 1 is **refused**, as the
    ``.prm`` writer refuses it: writing ``occ·m/M`` would not read back
    (:func:`occupancy_factor` refuses a partial occupancy, or reads one under
    0.5 % off as full), and writing
    ``m/M`` would state a whole atom where rietx refined a fraction.

    Further refusals, each naming what FullProf's grammar cannot state, or
    what this same module's own reader would refuse on the way back in. A
    blank phase name: the name line is comment-stripped like every other
    line, so a name that strips to nothing leaves the line blank and the
    reader's own blank-line filter drops it from the positional walk
    entirely, desynchronising everything after it rather than raising. A
    phase name, or an atom's label or species, carrying one of FullProf's
    comment markers (``!``/``#``/``<--``): the reader cuts a line at the
    first one it meets, so the rest of that line, codeword and all, would
    silently vanish. An anisotropic site: FullProf's β_ij convention is
    exactly what :func:`to_structure` itself refuses to assume on the way
    in, so writing one would assume the convention this reader declines to
    read back. A space group whose resolved setting a bare symbol cannot
    reach: FullProf writes no origin or axis suffix at all, so
    :func:`normalize_space_group` always *prefers* origin choice 2 over a
    bare symbol landing on choice 1, and the rhombohedral axes only where
    the cell metric already says so — there is no way to spell "no, choice
    1" in this format. The check is not a heuristic: it calls
    :func:`normalize_space_group` on the candidate bare symbol and this
    phase's own cell, the same call :func:`read_fullprof_pcr` will make, and
    refuses unless that reproduces ``get_spacegroup(phase.space_group).xhm()``
    exactly. An atom's label or species carrying whitespace: a ``.pcr`` atom
    line is whitespace-tokenized, so an embedded space would desynchronise
    every column after it. And a **non-finite**
    value, which ``repr`` spells ``inf``/``nan`` and FullProf does not parse —
    surfaced by the review pass on this writer's own branch and answered for
    all three foreign-format writers at once (WP-1118).
    """
    import numpy as np

    from ...crystallography.symmetry import (
        expand_positions,
        get_spacegroup,
        refuse_distortion_modes,
        refuse_magnetic_phase,
        refuse_operation_list,
        refuse_parent_cell,
    )
    from .export_loss import (
        check_strict,
        lose_peak_equations,
        peak_equations,
        refuse_without_atoms,
        setting_changed,
    )
    refuse_without_atoms(structure, "write_fullprof_pcr()")
    check_strict(strict, diagnostics)
    start = len(diagnostics) if diagnostics is not None else 0
    job, lambda1, lambda2, ratio = _radiation(instrument, strict=strict,
                                              diagnostics=diagnostics)
    lose_peak_equations(partial(setting_changed, strict, diagnostics),
                        peak_equations(structure, instrument),
                        program="FullProf")
    neutron = job == 1
    terms = _instrument_terms(instrument, write_zero_shift=write_zero_shift,
                              strict=strict, diagnostics=diagnostics)
    # Axial divergence as S_L, D_L under Npr = 7, which is Finger, Cox &
    # Jephcoat (1994, J. Appl. Cryst. 27, 892) in FullProf as in rietx
    # (manual p. 69, Npr = 7; p. 112, S_L and D_L), with AsyLim = 180 since
    # FullProf applies it only below that angle (manual p. 76) and rietx at
    # every angle. The two implementations differ: measured against FullProf
    # 8.20 on the fluorapatite example (S/L 0.03, H/L 0.02, Cu Kα), the
    # calculated patterns differ by 3.6e-2 of the largest peak at its own
    # 2θ (31.9°), against 2.7e-1 with the term left out and 1.3e-3 without
    # axial divergence (WP-2378). So it is the closest equivalent, not an
    # exact statement: refused under strict, written and named otherwise.
    axial = (0.0, 0.0)
    if instrument is not None and (instrument.geometry.axial_sl.value
                                   or instrument.geometry.axial_hl.value):
        sl = float(instrument.geometry.axial_sl.value)
        hl = float(instrument.geometry.axial_hl.value)
        setting_changed(
            strict, diagnostics,
            f"instrument carries axial divergence (axial_sl = {sl!r}, axial_hl "
            f"= {hl!r}), and FullProf's S_L/D_L asymmetry is the same Finger-"
            f"Cox-Jephcoat model computed differently: measured, the strongest "
            f"peak differs by 3.6 % of its height, so the file would state "
            f"other lines than rietx computes",
            where="instrument.geometry.axial_sl",
            message=f"Axial divergence (S/L {sl:g}, H/L {hl:g}). The file "
                    f"states FullProf's S_L and D_L with these values. "
                    f"FullProf computes the asymmetry its own way, so peak "
                    f"heights differ: by up to 3.6 % of the largest peak on "
                    f"the fluorapatite example, and more at low angle or "
                    f"wider slits.",
            setting="Axial divergence", instead="as FullProf's S_L, D_L")
        axial = (sl, hl)
    nor = 0
    for phase in structure.phases:
        # A non-finite value is refused before anything else, for all three
        # foreign-format writers at once (WP-1118). `Parameter` does not forbid
        # one and a converged fit cannot reach one, but `repr` spells it
        # `inf`/`nan` and FullProf parses neither — so the file would be
        # written and fail in someone else's program instead of here.
        for param in (phase.cell.a, phase.cell.b, phase.cell.c,
                      phase.cell.alpha, phase.cell.beta, phase.cell.gamma,
                      phase.scale,
                      *(p for atom in phase.atoms
                        for p in (atom.x, atom.y, atom.z, atom.biso))):
            if not math.isfinite(param.value):
                raise ValueError(
                    f"phase {phase.name!r} carries a value of "
                    f"{param.value!r}, which `repr` spells "
                    f"'{param.value}' and FullProf does not parse — refused "
                    f"here rather than written into a file that fails in "
                    f"another program")
        ip = structure.phases.index(phase)
        if phase.extinction is not None and phase.extinction.value != 0.0:
            setting_changed(
                strict, diagnostics,
                f"phase {phase.name!r} has extinction = "
                f"{phase.extinction.value!r}, and this writer writes no "
                f"extinction term, so the file would state stronger low-angle "
                f"lines than rietx computes", where=f"phases.{ip}.extinction",
                message=f"Extinction on {phase.name} "
                        f"({phase.extinction.value:g}). The file states none.",
                setting="Extinction")
        po = phase.preferred_orientation
        if po is not None and po.r.value != 1.0:
            # March-Dollase as Nor = 1, Pref1 = r along Pr1 Pr2 Pr3, the
            # reciprocal-lattice axis (manual pp. 54-55, eq. 3.32), the mapping
            # read_fullprof_pcr makes and tests/test_projects_fullprof_flags.py
            # measured against FullProf 8.20 (orbit-averaged, axis in the
            # reciprocal basis, to 1.1e-4)
            nor = 1
        texture = phase.texture
        if texture is not None and any(
                c.value != 0.0 for c in texture.coefficients.values()):
            setting_changed(
                strict, diagnostics,
                f"phase {phase.name!r} carries a spherical-harmonics texture "
                f"(order {texture.order}) away from zero, and this writer "
                f"writes no texture, so the file would state intensities "
                f"rietx does not compute", where=f"phases.{ip}.texture",
                message=f"Spherical-harmonics texture on {phase.name} (order "
                        f"{texture.order}). The file states none.",
                setting="Spherical-harmonics texture")
        if not phase.name.strip():
            raise ValueError(
                f"phase name {phase.name!r} cannot be written to a FullProf "
                f".pcr: the phase-name line is comment-stripped like every "
                f"other line, so a blank name leaves nothing on it and the "
                f"line is dropped from the positional walk entirely — "
                f"desynchronising every line after it rather than raising")
        if "\n" in phase.name or "\r" in phase.name:
            raise ValueError(
                f"phase name {phase.name!r} cannot be written to a FullProf "
                f".pcr: it carries a line break, and the phase-name line is "
                f"one line of a positional walk — the remainder becomes a "
                f"line of its own and every line after it is read under the "
                f"wrong name, the same desynchronisation a blank name causes "
                f"above")
        for marker in ("!", "#", "<--"):
            if marker in phase.name:
                raise ValueError(
                    f"phase name {phase.name!r} cannot be written to a "
                    f"FullProf .pcr: it contains {marker!r}, which the reader "
                    f"takes as a comment marker and cuts the line there")
        for atom in phase.atoms:
            for marker in ("!", "#", "<--"):
                if marker in atom.label or marker in atom.species:
                    raise ValueError(
                        f"phase {phase.name!r}: atom label {atom.label!r} / "
                        f"species {atom.species!r} contains {marker!r}, which "
                        f"a .pcr atom line takes as a comment marker and cuts "
                        f"the line there — the same reason the phase name is "
                        f"refused this marker above")
            if atom.aniso is not None:
                # B takes the codeword of the site's own biso flag
                held = (not atom.biso.vary and any(
                    getattr(atom.aniso, u).vary
                    for u in ("u11", "u22", "u33", "u12", "u13", "u23")))
                setting_changed(strict, diagnostics, (
                    f"phase {phase.name!r}: atom {atom.label!r} carries an "
                    f"anisotropic displacement tensor. FullProf's beta_ij "
                    f"convention (whether the stored off-diagonal already "
                    f"carries the exponent's factor of 2) is not settled by "
                    f"any file to_structure was written against, so writing "
                    f"one would assume a convention this reader refuses to "
                    f"read back — the same refusal to_structure makes on the "
                    f"way in."),
                    where=f"{_atom_paths.base(ip, phase.atoms, phase.atoms.index(atom))}"
                          ".aniso",
                    message=f"Anisotropic displacement of {atom.label} in "
                            f"{phase.name}. The file states its isotropic "
                            f"equivalent, B = 8π²·U_eq."
                            + (" FullProf holds it until you free it there."
                               if held else ""),
                    setting="Anisotropic displacement", instead="as isotropic B")
            if any(ch.isspace() for ch in atom.label) or any(
                    ch.isspace() for ch in atom.species):
                raise ValueError(
                    f"phase {phase.name!r}: atom label {atom.label!r} / "
                    f"species {atom.species!r} contains whitespace, which a "
                    f".pcr atom line cannot carry — the line is "
                    f"whitespace-tokenized and a space inside either field "
                    f"desynchronises every column after it")
            if atom.occ.value != 1.0:
                setting_changed(strict, diagnostics, (
                    f"phase {phase.name!r}: atom {atom.label!r} has occ = "
                    f"{atom.occ.value!r}. This writer's Occ column is the site "
                    f"multiplicity over the general one, the fully occupied "
                    f"value, because to_structure reads no partial occupancy back "
                    f"in (it refuses one, or reads one under 0.5 % off as "
                    f"full); writing occ·m/M would not read back, and writing m/M would state a full "
                    f"site. The .prm writer refuses it for the same reason"),
                    where=f"{_atom_paths.base(ip, phase.atoms, phase.atoms.index(atom))}"
                          ".occ",
                    # FullProf's Occ is the chemical occupancy times m/M
                    # (manual p. 102), so occ·m/M is FullProf's own statement
                    # of it; only this module's reader does not read it back
                    level="info",
                    message=f"Occupancy {atom.occ.value:g} of {atom.label} in "
                            f"{phase.name}. The file states it as FullProf's "
                            f"Occ = occ·m/M. rietx's own FullProf reader "
                            f"does not read a partial occupancy back.")

    from ...schemas.structure import Structure as _Structure
    from .topas_refined import stored_rows

    #: ``"<phase>:<source path>"`` → FullProf's parameter number p
    numbers: dict[str, int] = {}

    def _codeword(rows: dict, index: int, path: str) -> float:
        """FullProf's codeword C = sign(m)(10p + |m|) (manual § Codewords) for
        the row at ``path``, read through the table's rows (#1853): a free row
        is its own p, a row the table ties to one free source shares that
        source's p with the tie's coefficient as m, and anything else is held
        (0). A tetragonal ``b`` thus shares ``a``'s codeword, the form a
        hand-written file uses, and a 4h site's ``y`` shares its ``x``'s."""
        row = rows[path]
        if row.tie is None:
            terms = [(path, 1.0)] if row.vary else []
        else:
            terms = [(src, c) for src, c in row.tie.terms
                     if src in rows and rows[src].vary]
        if not terms:
            return 0.0
        (src, m), *rest = terms
        if rest or not 0.0 < abs(m) < 10.0:
            raise ValueError(
                f"phases.{index}{path[len('phases.0'):]} follows "
                f"{', '.join(f'{c:g}*{s}' for s, c in terms)}, which one .pcr "
                f"codeword (a parameter number and a multiplier under 10) "
                f"cannot state; hold the parameter, or write the file with "
                f"its sources held")
        key = f"{index}:{src}"
        if key not in numbers:
            numbers[key] = len(numbers) + 1
        return math.copysign(10.0 * numbers[key] + abs(m), m)

    #: (path, name, Parameter, codeword number or None, entry, phase,
    #: restated) per cell edge and Biso written with a finite bound.
    bounded: list[tuple] = []

    def _bounded_code(param: Parameter, rows: dict, index: int, row_path: str,
                      path: str, name: str, entry: tuple, phase,
                      restated: bool) -> float:
        code = _codeword(rows, index, row_path)
        if math.isfinite(param.min) or math.isfinite(param.max):
            # FullProf's parameter number p of C = sign(m)(10p + |m|)
            bounded.append((path, name, param,
                            int(abs(code) // 10) if code else None,
                            entry, phase, restated))
        return code

    body: list[str] = []
    #: LINE 12, ``NAM`` → (DFP, DFPP, ITY): on a neutron file an isotope's b
    #: (10⁻¹² cm, ITY 0); on an X-ray file every Typ's f′/f″ (ITY 2).
    user_scatterers: dict[str, tuple[float, float, int]] = {}
    if neutron:
        dispersion = None
    else:
        from ...schemas.instrument import Dispersion
        dispersion = (Dispersion() if instrument is None
                      else instrument.source.dispersion)
        wavelengths = (lambda1,) if ratio == 0.0 else (lambda1, lambda2)
    # The zero-shift line: value/codeword interleaved, four pairs. Nothing a
    # Structure carries maps onto it, so every value is inert and every
    # codeword held — `lambda_slot`'s own docstring calls it "a stale number
    # with an inert codeword, never the wavelength".
    body.append(f"{terms['zero']!r} 0.0 {terms['sycos']!r} 0.0 "
                f"{terms['sysin']!r} 0.0 1.0 0.0")

    from ...crystallography.symmetry import (
        refuse_propagation_vector,
        restate_in_hexagonal_axes,
        rhombohedral_restated_diagnostic,
    )
    rhombohedral: list[str] = []
    for index, phase in enumerate(structure.phases):
        refuse_operation_list(phase, "a FullProf `.pcr`")
        refuse_distortion_modes(phase, "a FullProf `.pcr`")
        refuse_parent_cell(phase, "a FullProf `.pcr`")
        refuse_magnetic_phase(phase, "a FullProf `.pcr`")
        if any(a.aniso is not None for a in phase.atoms):
            # strict=False only (refused and named above): each anisotropic
            # site becomes its isotropic equivalent B = 8π²·U_eq on the cell
            # it was stated in, before any restatement in hexagonal axes,
            # which would otherwise refuse the tensor it cannot rotate
            from ...crystallography.adp import u_equivalent
            cell6 = phase.cell.lengths_angles()
            phase = phase.model_copy(update={"atoms": [
                a if a.aniso is None else a.model_copy(update={
                    "aniso": None,
                    "biso": a.biso.model_copy(update={
                        "value": 8.0 * math.pi ** 2 * u_equivalent(
                            a.aniso.values(), cell6)})})
                for a in phase.atoms]})
        phase, restated = restate_in_hexagonal_axes(phase, "a FullProf `.pcr`")
        if restated:
            rhombohedral.append(f"phases.{index}")
        refuse_propagation_vector(
            phase, "a FullProf `.pcr`",
            why="a .pcr's k (Nvk) on a nuclear phase makes FullProf compute a "
                "nuclear structure factor on the satellites, where rietx's k "
                "contributes nothing to a Rietveld stage")
        # the stored flags as the table reads them, on the axes written
        # restraints left out: a value restraint's path names its atom by the
        # whole structure's phase index, which a one-phase structure built
        # for phase 1 or later lacks, and the flags read here need none
        rows = {r.path: r for r in stored_rows(_Structure(
            phases=[phase.model_copy(update={"restraints": []})]))}
        sg = get_spacegroup(phase.space_group)
        resolved = sg.xhm()
        bare = _bare_symbol(resolved)
        cell_dict = {"a": phase.cell.a.value, "b": phase.cell.b.value,
                    "c": phase.cell.c.value, "alpha": phase.cell.alpha.value,
                    "beta": phase.cell.beta.value, "gamma": phase.cell.gamma.value}
        check = normalize_space_group(bare, cell_dict)
        # Compared as *settings*, not as text: a hexagonal-axes R symbol reads
        # back with no suffix at all (`get_spacegroup`'s default for a bare
        # `R -3 c` already is `:H`), so the literal strings disagree while the
        # group is the same one.
        if get_spacegroup(check).xhm() != resolved:
            raise ValueError(
                f"phase {phase.name!r}: space group {resolved!r} cannot be "
                f"written to a FullProf .pcr — the format has no suffix for "
                f"an origin or axis choice, and the bare symbol {bare!r} "
                f"would read back as {check!r} instead. FullProf can only "
                f"state a setting its own case/origin/rhombohedral-axes "
                f"convention already prefers.")

        general = len(list(sg.operations()))
        widths = _widths(phase, instrument, strict=strict,
                         diagnostics=diagnostics, index=index)
        typs = []
        for atom in phase.atoms:
            try:
                typ, user_b = fullprof_species(atom.species, neutron=neutron)
            except ValueError as exc:
                raise ValueError(f"phase {phase.name!r}: atom {atom.label!r}: "
                                 f"{exc}") from None
            typs.append(typ)
            if user_b is not None:
                user_scatterers[typ] = (round(user_b / 10.0, 8), 0.0, 0)
            elif not neutron and typ.lower() not in user_scatterers:
                try:
                    user_scatterers[typ.lower()] = _anomalous(
                        phase, atom, typ, dispersion, wavelengths,
                        strict=strict, diagnostics=diagnostics)
                except ValueError as exc:
                    if instrument is not None:
                        raise
                    raise ValueError(
                        f"{exc}. No instrument was given, so the file's "
                        f"dispersion was resolved at the placeholder Cu "
                        f"K\u03b1 lines, which the caller never chose; pass "
                        f"`instrument=` with the real source") from None
        body.append(phase.name)
        po = phase.preferred_orientation
        textured = po is not None and po.r.value != 1.0
        pr = tuple(float(h) for h in po.axis) if textured else (0.0, 0.0, 1.0)
        phase_control = dict(nat=len(phase.atoms), dis=0, ang_or_mom=0,
                             pr1=pr[0], pr2=pr[1], pr3=pr[2], jbt=0, irf=0, isy=0,
                             str=0, furth=0, atz=0.0, nvk=0, npr=7, more=0)
        body.append(" ".join(repr(phase_control[k]) for k in _PHASE_FIELDS))
        body.append(bare)

        for ia, (atom, typ) in enumerate(zip(phase.atoms, typs, strict=True)):
            xyz = np.array([atom.x.value, atom.y.value, atom.z.value], float)
            multiplicity = len(expand_positions(sg, xyz))
            occ = multiplicity / general * atom.occ.value
            # an anisotropic site is already its B_eq (strict=False, above)
            biso = atom.biso.value
            body.append(f"{atom.label} {typ} {atom.x.value!r} "
                       f"{atom.y.value!r} {atom.z.value!r} {biso!r} "
                       f"{occ!r}")
            site = _atom_paths.base(0, phase.atoms, ia)
            # Occ carries no vary state on our side (to_structure discards the
            # column entire), so its own codeword is held.
            codes = [_codeword(rows, index, f"{site}.{k}")
                     for k in ("x", "y", "z")]
            codes.append(_bounded_code(
                atom.biso, rows, index, f"{site}.biso",
                f"{_atom_paths.base(index, phase.atoms, ia)}.biso",
                f"Biso_{atom.label}_ph{index + 1}", ("atom", "biso"), phase,
                restated))
            body.append(" ".join(repr(c) for c in codes) + " 0.0")

        # Scale/shape line: `scale` is the phase's own, everything else is a
        # profile term no Structure carries, so it is inert and held.
        body.append(f"{phase.scale.value!r} 0.0 0.0 0.0 0.0 0.0 0")
        body.append(f"{_codeword(rows, index, 'phases.0.scale')!r} "
                    "0.0 0.0 0.0 0.0 0.0")
        # Width line (U/V/W/X/Y/GauSiz/LorSiz, Size-Model 0) under Npr = 7:
        # `_widths` states the translation. Every codeword is held: a FullProf
        # width is instrument + sample in one number, and a Structure's refine
        # flags split it into two halves no single codeword can carry.
        body.append(" ".join(repr(v) for v in widths) + " 0.0 0")
        body.append("0.0 0.0 0.0 0.0 0.0 0.0 0.0")
        # Cell line: the six edges, each its own codeword, no trailing selector.
        cell_params = (phase.cell.a, phase.cell.b, phase.cell.c,
                       phase.cell.alpha, phase.cell.beta, phase.cell.gamma)
        body.append(" ".join(repr(p.value) for p in cell_params))
        body.append(" ".join(
            repr(_bounded_code(p, rows, index, f"phases.0.cell.{key}",
                               f"phases.{index}.cell.{key}",
                               f"Cell_{key}_ph{index + 1}", ("cell", key),
                               phase, restated))
            for key, p in zip(("a", "b", "c", "alpha", "beta", "gamma"),
                              cell_params, strict=True)))
        # Pref/Asy line: March-Dollase G1 under Nor = 1 (1 is none there,
        # 0 is none under Nor = 0), then the asymmetry: PA1-PA4 held at 0,
        # S_L and D_L the axial divergence written above
        pref1 = (po.r.value if textured else 1.0) if nor else 0.0
        body.append(f"{pref1!r} 0.0 0.0 0.0 0.0 0.0 {axial[0]!r} {axial[1]!r}")
        body.append("0.0 0.0 0.0 0.0 0.0 0.0 0.0 0.0")

    # LINE 47 (p. 126): NUMPAR LowLIMIT HighLIMIT Step IBOUND NAMPAR, a hard
    # box (IBOUND 0) on the bounded entry's own codeword number; Step is read
    # only by simulated annealing (Cry = 3), which this file does not ask for.
    limits: list[str] = []
    #: (path, Parameter, why) per bound no limit can carry.
    unwritten: list[tuple] = []
    for path, name, param, number, entry, phase, restated in bounded:
        why = _limit_not_written(param, number, entry, phase, restated)
        if why is None:
            limits.append(f"{number} {param.min!r} {param.max!r} 0.0 0 {name}")
        else:
            unwritten.append((path, param, why))

    # A manual background's points travel (the docstring has why); any other
    # background is the flat two-point placeholder below.
    from ...schemas.instrument import BackgroundManual

    manual = (instrument.background if instrument is not None
              and isinstance(instrument.background, BackgroundManual) else None)
    if manual is None:
        # Nba = 2, a flat two-point background — the minimum this reader accepts.
        point_lines = [f"{tt!r} {y!r} 0.0" for tt, y in _NO_BACKGROUND]
    else:
        point_lines = []
        for k, (tt, height) in enumerate(zip(manual.two_theta, manual.heights)):
            code = 0.0
            if height.vary:
                key = f"background:h{k}"
                numbers.setdefault(key, len(numbers) + 1)
                code = 10.0 * numbers[key] + 1.0
            point_lines.append(f"{float(tt)!r} {float(height.value)!r} {code!r}")
        if manual.curve == "cubic" and diagnostics is not None:
            diagnostics.append(Diagnostic(
                level="info", code="FULLPROF_BACKGROUND_STRAIGHTENED",
                where=["instrument.background"],
                message=(f"The manual background's cubic spline through "
                         f"{len(point_lines)} points is written as straight "
                         "lines through the same points (Nba = "
                         f"{len(point_lines)}). FullProf's code for a spline "
                         "through points is ambiguous between its manual and "
                         "its release notes, so the file states the curve it "
                         "can state exactly. Between points the two curves "
                         "differ.")))
    lines: list[str] = [f"COMM {_OWN_TITLE}"]
    control = dict(job=job, npr=7, nph=len(structure.phases), nba=len(point_lines), nex=0,
                   nsc=len(user_scatterers), nor=nor, dum=0, iwg=0, ilo=terms["ilo"],
                   ias=0, res=0, ste=0,
                   nre=len(limits), cry=0, uni=0, cor=0, opt=0, aut=0)
    lines.append(" ".join(str(control[k]) for k in _CONTROL_FIELDS))
    lines.append(" ".join("0" for _ in _OUTPUT_FIELDS))
    # The instrument's wavelengths (`_radiation`), or Cu Kα1/Kα2 from the
    # package's own anode table without one. `to_structure` never reads this
    # line back into a `Structure`. Wdt = 30 FWHM, the manual's range for a
    # Lorentzian tail, because a TCH line is part Lorentzian and a shorter cut
    # would drop intensity rietx's own windows keep.
    pattern = dict(lambda1=lambda1, lambda2=lambda2, ratio=ratio, bkpos=40.0,
                   wdt=30.0, cthm=terms["cthm"], mur=0.0,
                   asylim=180.0 if any(axial) else 50.0, rpolarz=terms["rpolarz"],
                   mur2=0.0)
    lines.append(" ".join(repr(pattern[k]) for k in _PATTERN_FIELDS))
    # The range is a placeholder, except beside a manual background: its points
    # cover the pattern it was placed on, and no program states what the
    # background is outside them.
    thmin, thmax = (_NO_RANGE if manual is None else
                    (float(manual.two_theta[0]), float(manual.two_theta[-1])))
    cycles = dict(ncy=1, eps=0.01, r_at=1.0, r_an=1.0, r_pr=1.0, r_gl=1.0,
                 thmin=thmin, step=0.02, thmax=thmax, psd=0.0, sent0=0.0)
    lines.append(" ".join(repr(cycles[k]) for k in _CYCLE_FIELDS))
    # A manual background's points travel (Nba = N); any other kind writes a
    # flat two-point placeholder, the minimum this reader accepts, so the
    # export dialog lists the background as left out (WP-2378), and a Python
    # caller is told at either `strict` (#2582)
    from .export_loss import (
        CODE,
        CODE_NOT_WRITTEN,
        constraints_left_out,
        flags_left_out,
        intensities_not_written,
        not_written,
        record,
    )
    if instrument is not None:
        if manual is None:
            record("instrument.background", "Background")
            not_written(
                diagnostics, where=["instrument.background"], file=".pcr",
                what="the background",
                instead=("It holds two points at height 10 instead. Both are "
                         "held, so FullProf keeps the background flat and does "
                         "not refine it."),
                suggestion=("Before you refine in FullProf, set a background "
                            "there: your own points, or one of its "
                            "polynomials."))
        elif manual.curve == "cubic":
            record("instrument.background", "Background curve",
                   "straight lines through the same points")
    intensities_not_written(diagnostics, structure, file=".pcr",
                            program="FullProf")
    constraints_left_out(diagnostics, structure, code=CODE_NOT_WRITTEN,
                         file=".pcr", program="FullProf")
    if diagnostics is not None:
        flags_left_out(
            diagnostics, structure,
            _held_flags(structure, instrument, numbers, rhombohedral),
            # axial divergence is named for how FullProf computes it, with its
            # values written, so its flags still need naming; the absorption
            # correction and the extra emission lines are named at a whole
            # block, whose other terms' flags they say nothing about
            {w for d in diagnostics[start:]
             if d.code in (CODE, CODE_NOT_WRITTEN) for w in d.where
             if w not in ("instrument.geometry", "instrument.geometry.axial_sl",
                          "instrument.source.lines")},
            code=CODE_NOT_WRITTEN, file=".pcr", program="FullProf")
    lines.extend(point_lines)
    # LINE 12 (Nsc > 0), NAM DFP DFPP ITY. Neutron: an isotope's b as a user
    # scattering length, DFP in 10^-12 cm and ITY 0 ("only reads a user
    # defined atomic Fermi length b"); `fullprof_species` says why this is the
    # route. X-ray: each Typ's f'/f'' with ITY 2 (`_anomalous`).
    for nam, (dfp, dfpp, ity) in user_scatterers.items():
        lines.append(f"{nam} {dfp!r} {dfpp!r} {ity}")
    # Nex = 0, so no excluded-region lines follow the background — then the
    # refined-parameter count `_read_phase`'s caller reads next
    # (`cur.floats("the refined-parameter count", ...)`), which is a
    # required line regardless of Nex and is the number of distinct
    # parameter numbers this writer actually handed out.
    lines.append(str(len(numbers)))
    lines.extend(body)
    # LINE 47 follows the phase loop (`_read_trailing`).
    if limits:
        lines.append("! Limits for selected parameters:")
        lines.extend(limits)
    if diagnostics is not None:
        diagnostics.extend(_limits_not_written(unwritten, structure))
    if diagnostics is not None and rhombohedral:
        diagnostics.append(rhombohedral_restated_diagnostic(
            where=rhombohedral, level="warning", code="FULLPROF_RHOMBOHEDRAL_RESTATED",
            program="FullProf",
            line="as hexagonal, all held",
            lost=("Every lattice parameter and coordinate is held, and the "
                  "scale is divided by 9."),
            suggestion=("Free the hexagonal parameters you mean to refine in "
                        "FullProf.")))
    # A neutron file writes the element for every ion, and rietx's b is the
    # element's too, so nothing was substituted there.
    if diagnostics is not None and not neutron:
        from ...crystallography.scattering import written_neutral_diagnostics
        diagnostics.extend(written_neutral_diagnostics(
            structure, level="info", code="FULLPROF_SPECIES_WRITTEN_NEUTRAL",
            program="FullProf"))
    return "\n".join(lines) + "\n"


def write_fullprof_pcr(structure: Structure, path: str | Path, *,
                       instrument: Instrument | None = None,
                       diagnostics: list[Diagnostic] | None = None,
                       write_zero_shift: bool = False,
                       strict: bool = True) -> None:
    """Write a ``.pcr``. ``structure`` goes to ``path``; see
    :func:`from_structure` for exactly what carries and what does not.

    Parameters
    ----------
    structure
        The phases to write. A phase with a cell and no atoms is refused, and so is a
        partly occupied site.
    path
        The file to write. An existing one is overwritten.
    instrument
        The instrument whose radiation and peak widths the file states. ``None`` writes
        Cu Kα and rietx's default widths, so that FullProf can run the file.
    diagnostics
        A list that gains a :class:`Diagnostic` naming what the file leaves out or
        states differently. ``None`` collects none.
    write_zero_shift
        ``True`` writes the instrument's zero shift as FullProf's ``Zero``, held.
        ``False`` refuses an instrument whose zero shift is not 0.
    strict
        ``True`` raises on a setting this writer refuses because the file cannot
        state it. ``False`` writes its closest equivalent, or leaves it out, and
        names it in ``diagnostics=`` (``EXPORT_SETTING_CHANGED``), which it then
        requires. Neither changes what the file leaves out without refusing,
        such as a fitted background curve, or what the writer always refuses,
        such as a time-of-flight bank.

    Notes
    -----
    The refusal policy is in :mod:`.export_loss`.

    The name ``EXPORT_SETTING_CHANGED`` is provisional (WP-2378).  A setting
    FullProf reads exactly and rietx's own reader refuses is written in full
    under ``strict=False``, and named as ``EXPORT_NOT_READ_BACK``.
    """
    from ...schemas.pattern import require_two_theta

    if instrument is not None:
        require_two_theta(None, "write_fullprof_pcr()", instrument=instrument)
    Path(path).write_text(from_structure(structure, instrument=instrument,
                                         diagnostics=diagnostics,
                                         write_zero_shift=write_zero_shift,
                                         strict=strict),
                          encoding="utf-8")
