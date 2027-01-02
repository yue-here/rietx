"""The parameter table as data: one row per refinable scalar.

``params.vector.Entry`` is the ground truth of what a parameter *is* — path,
value, vary flag, bounds, affine tie, locked flag — but it is a
dataclass inside the optimiser's translation layer, and the hot loop is
deliberately free of pydantic.  :class:`ParameterRow` is its serializable twin
for the cold paths: a listing for a caller (``Refinement.parameters()``), a GUI
parameter table (WP-1011), a text document (WP-1009).

Unlike :class:`~rietx.schemas.results.RefinedParameter`, which reports what a
fit *refined*, a row exists for **every** entry — fixed, locked and tied ones
included.  A caller deciding what to free next has to see the whole table,
including the parts it may not touch and why it may not.  Five separate
reasons make a row un-refinable and they are distinguishable on purpose:

* ``locked`` — structurally fixed, ``set_vary`` can never free it (a
  symmetry-fixed cell angle, the line-0 emission weight, ``biso`` on a site
  that declares an anisotropic tensor);
* ``tie`` — an affine function of other entries, so the freedom lives in its
  sources (``b`` in a tetragonal cell, an atom coordinate behind its Wyckoff
  DOFs);
* ``mode_fixed`` — refinable in principle, but force-fixed by the intensity
  mode currently in force;
* ``held`` — the caller fixed it with its refine setting, ``vary=False``
  (WP-1435, WP-2341), or through ``Phase.floating_origin``, which holds one
  coordinate per floating-origin direction (WP-1912; ``origin_axis`` says
  which).  The only one a caller both created and can lift;
* ``needs_held_cell`` — a wavelength beside a free cell, where the caller fixed
  no phase's whole cell in this pattern, or left another cell neither free nor
  fixed (WP-2148).
  The only *dynamic* one: another parameter's state decides it.

:attr:`ParameterRow.refinable` is the single predicate over the five, so a
front end has one rule to grey a row by rather than five it could get wrong.
:attr:`ParameterRow.held_because` orders them by what the caller can do.
"""

from __future__ import annotations

from typing import Any

from pydantic import Field, PrivateAttr, model_validator

from .common import Base


class TieSpec(Base):
    """The JSON form of ``params.vector.AffineTie``, value = Σ c·src + k.

    :attr:`user` separates the two populations that share this shape.
    ``ParameterTable`` rebuilds a **symmetry** tie from the space
    group and the Wyckoff position every time it is constructed.  A **user**
    tie (WP-1070) is declared through
    ``Refinement.tie``/``tie_equal`` and lives in the history.  Both hold a
    row the same way, so ``held_because``
    reads the same for either; the flag is what lets a client tell a row it may
    release from one it may not, without having to try.

    :attr:`expression` is the third form (WP-2118), a user tie declared through
    ``Refinement.tie(path, expression=...)``.
    Its text is the whole tie, so :attr:`terms` stays empty and :attr:`const`
    at zero.  The names it reads are ``vars.<name>``.
    ``None`` too on every tie stored
    before schema 0.61.  One writer, ``Refinement.tie``; a formula always runs
    as a formula, even when it is linear, so a linear tie is never stored as
    text (the maintainer's ruling of 2026-11-07).

    Attributes
    ----------
    terms
        The parameters it follows, each a dot-path with the factor that multiplies
        it. Empty for a formula.
    const
        What is added to the sum of the terms, in the tied parameter's own unit.
    user
        ``True`` where ``untie`` can remove the tie: a caller declared it, or a stage
        with ``tie_axial_ratios`` tied the two axial-divergence ratios. ``False``
        where it follows from the model, as from the space group.
    expression
        The formula of a tie declared as one, such as ``"B0 * debye(thD / 300)"``.
        Its names are named variables. ``None`` on every other tie.
    """

    terms: list[tuple[str, float]] = Field(default_factory=list)
    const: float = 0.0
    user: bool = False
    expression: str | None = None
    #: the tie in words, in the numbering of the ``Refinement`` a series started
    #: from.  Written by ``sequential._constraints_of`` alone, and never stored
    _declared: str | None = PrivateAttr(default=None)

    @model_validator(mode="after")
    def _one_form(self) -> "TieSpec":
        """Refuse a stored tie that is a formula and a linear tie at once.

        ``Refinement.tie(path, expression=...)`` writes the text alone, so a
        document carrying ``expression`` beside ``terms`` (or beside a nonzero
        ``const``) was written by something else, and either reading would
        drop half of what it says.  The maintainer's ruling of 2026-11-07.
        """
        if self.expression is not None:
            if self.terms:
                raise ValueError(
                    "a tie carries both 'expression' and 'terms'; a formula tie's "
                    "text is the whole tie, so store one or the other")
            if self.const:
                raise ValueError(
                    "a tie carries both 'expression' and a nonzero 'const'; a "
                    "formula tie's text is the whole tie, so store one or the other")
        return self

    @classmethod
    def _from_tie(cls, tie: Any, *, user: bool = False) -> "TieSpec":
        """Convert a :class:`rietx.params.vector.AffineTie` — **internal**.

        Private because its argument is (WP-1076).  ``AffineTie`` is not on the
        public surface and has no reason to be: it is what ``ParameterTable``
        holds, a caller only ever sees the ``TieSpec`` this returns.  As a
        public classmethod it was a converter that could not name what it
        converts, so it sat in the manual's provisional bucket with nothing
        honest to say about it.
        """
        return cls(terms=[(p, float(c)) for p, c in tie.terms], const=float(tie.const),
                   user=user)

    @property
    def sources(self) -> list[str]:
        """The paths this value follows — what to edit instead of this row.

        For a formula, the variables it reads, first use first.
        """
        if self.expression is not None:
            from ..params.expression import Expression
            from ..params.vector import VAR_PREFIX
            return [f"{VAR_PREFIX}{n}" for n in Expression(self.expression).names]
        return [p for p, _ in self.terms]

    def describe(self) -> str:
        """Human-readable right-hand side, e.g. ``0.1993 + 1·phases.0.atoms.O2.dof.0``.

        A formula reads as the text it was declared with.
        """
        if self.expression is not None:
            return self.expression
        parts = [f"{c:g}·{p}" for p, c in self.terms]
        if self.const or not parts:
            parts.insert(0, f"{self.const:g}")
        return " + ".join(parts)


class ParameterRow(Base):
    """One row of the parameter table, mirroring ``params.vector.Entry``.

    Attributes
    ----------
    path
        The parameter's name, such as ``phases.0.cell.a``. Every method that takes a
        path takes this one.
    value
        The value now, in the parameter's own unit.
    vary
        Your setting: ``True`` refines it in every fit, ``False`` fixes it, and
        ``None`` leaves it to the plan.
    lo, hi
        The lowest and highest value a fit may give it. Infinite where there is no
        limit.
    tie
        What the value follows, from the symmetry or from a tie you declared.
        ``None`` for a value of its own.
    locked
        ``True`` where the structure fixes the value, such as a 90° angle. No call
        can free it.
    held
        ``True`` where ``vary=False`` fixes the value, or where it holds a polar
        structure's origin.
    free
        ``True`` where the parameter would refine if a fit ran now. A plan's stages
        change it.
    esd
        The esd from the last fit. ``None`` where that fit measured none, and before
        any fit.
    mode_fixed
        ``True`` where a Le Bail or Pawley fit fixes the row, as it does an atom or
        a scale.
    needs_held_cell
        ``True`` for a wavelength that cannot refine while the cell is free, because
        the pattern measures only their ratio. Hold the cell first.
    body
        The rigid body whose motion sets this row. ``None`` where no body does.
    origin_axis
        The polar direction along which this row fixes the origin, as three whole
        numbers. ``None`` on every other row.
    carried_by
        On the cell of a phase with a ``parent_cell``, the paths to refine instead
        of this row. ``()`` means nothing moves it, and ``None`` is any other row.
    help_key
        The name of the parameter's family in :mod:`rietx.help`, which describes it.
        ``None`` where there is no entry.

    Notes
    -----
    ``.value``/``.esd`` are the numbers; the whole table, held rows included,
    comes from ``Refinement.parameters()``, never from re-deriving one here.

    ``vary`` is the row's refine setting (WP-2341): ``True``, ``False`` or
    ``None``, as the models carry it; a derived row's is its sources'.

    The first eight fields are ``Entry``'s, name for name;
    ``tests/test_params_surface.py`` asserts that against
    ``dataclasses.fields(Entry)`` so a new ``Entry`` field cannot go unexposed.
    The rest are **deliberate additions**, listed in that same test's
    ``DELIBERATE_EXTRAS`` rather than special-cased silently:

    ``esd``
        the standard uncertainty from the most recent fit, if this parameter was
        free or tied in it.  It belongs on the row and not on ``Entry`` because
        ``Entry`` is what the residual reads; an esd is a property of a
        *completed* fit, and merging it here is what lets one listing answer
        "what is this worth, and how well is it known".
    ``free``
        whether the row is free in the working table now (``Entry.vary``).
    ``mode_fixed``
        ``True`` when ``lebail``/``pawley`` mode force-fixes this path (every
        ``.atoms.`` path, the phase scale, a texture coefficient — see
        ``Refinement._run_stage``).  It is not ``locked``: nothing about the
        parameter is structurally fixed, and switching back to ``rietveld``
        frees it again.  The distinction matters most for a Le Bail-only phase,
        which must carry a dummy atom to exist at all — presenting its
        ``biso`` as editable would invite refining something the mode discards.
    """

    path: str
    value: float
    #: the refine setting; ``Entry.vary`` is the free state (WP-2341, D4(a))
    vary: bool | None = None
    lo: float = float("-inf")
    hi: float = float("inf")
    tie: TieSpec | None = None
    locked: bool = False
    #: The caller fixed this parameter with its refine setting, ``vary=False``
    #: (WP-1435, WP-2341).  An ``Entry`` field rather than one of the extras
    #: below, because a fixed row behaves exactly as ``locked`` does inside
    #: ``ParameterTable.set_vary`` and the table has to carry it to enforce it.
    #:
    #: It is the one held-reason a caller can lift, with ``set_vary``.  Before
    #: WP-2341 a stage's ``turn_on`` glob freed a ``vary=False`` row, and a
    #: certified cell pinned for a calibration was refined anyway.
    held: bool = False
    free: bool = False
    esd: float | None = None
    mode_fixed: bool = False
    #: A wavelength that cannot be freed **right now**: a cell in this pattern
    #: is free, and either the caller fixed no phase's whole cell or another
    #: cell is neither free nor fixed by the caller.  The fourth
    #: held-reason, and the only *dynamic* one: unlike ``locked`` it is not a
    #: fact about the parameter, and unlike ``mode_fixed`` it is undone by
    #: holding the cell rather than by changing the mode.  It exists because
    #: ``refinable`` promises "``set_vary`` could free this", and with a free
    #: cell ``set_vary`` skips the row — so without this flag the promise would
    #: be false while ``held_because`` said nothing (the defaulted-``False``
    #: failure WP-1076 removes).  Since WP-2148 it is the fence's own predicate
    #: (``ParameterTable.wavelength_pin``): one phase whose whole cell the
    #: caller fixed, a standard in the mixture, pins the scale where every
    #: other cell is free or fixed by the caller too.  An undecided cell
    #: (``vary=None``) pins it only while no cell is free.
    needs_held_cell: bool = False
    #: The rigid body whose map writes this row (WP-1805), or ``None``.  A
    #: body atom's x, y, z are locked like a symmetry-fixed coordinate, and
    #: this says which of the two holds it: the remedy differs (refine the
    #: body's origin and rotation), so ``held_because`` names it first.
    body: str | None = None
    #: The direction this row holds a polar group's floating origin along
    #: (WP-1912), as the integer axis ``wyckoff.floating_origin_basis``
    #: returns, or ``None``.  Set only beside ``held``: the hold is
    #: ``ParameterTable``'s, derived from ``Phase.floating_origin``, so this
    #: says which of the two holds a ``held`` row and ``held_because`` gives
    #: that reason.  Written by ``Refinement.parameters`` from
    #: ``ParameterTable.origin_holds`` for every row, so ``None`` means "not
    #: holding an origin", never "not checked".
    origin_axis: tuple[int, int, int] | None = None
    #: What refines this row's freedom when the row is derived from other
    #: entries (WP-1419; Michael's ruling of 2026-11-24; WP-1419 C3b, round 4 of #1533), or ``None``.  Set
    #: on a ``Phase.parent_cell`` child's six cell rows, which the table holds,
    #: naming only the globs that move that row: ``phases.i.parent_cell.cell.*``
    #: (reached by ``phases.*.cell.*``) and, where the child's group allows one
    #: that moves it, ``phases.i.parent_cell.strain.*``, freed only by naming
    #: it.  A parent edge the user tied to a path outside its block
    #: (``Refinement.tie``) is no column of that edge glob, which leaves it
    #: tied, so the rows it moves name the tie's source path instead, the one
    #: path that frees them (Michael's ruling of 2026-12-02; WP-1419 C3b,
    #: round 6 of #1533).  Every path named frees the row unless the user holds it (``Refinement.hold``), which keeps its row held as before; the source's own row says so.  A row nothing moves (an angle the child's group fixes at 90 deg) has
    #: ``()``, and its ``held_because`` is the symmetry reason.  Written by
    #: ``Refinement.parameters`` from ``ParameterTable.parent_cell_rows`` for
    #: every row, so ``None`` means "not derived from a parent cell", never "not
    #: checked".  ``held_because`` names a carrier ahead of ``locked``, whose
    #: generic reason would send the caller looking for a symmetry that is not
    #: there.
    carried_by: tuple[str, ...] | None = None
    #: The :data:`rietx.help.PARAMETER_HELP` glob whose entry describes this
    #: path, or ``None`` when no family claims it.  The only extra that is not
    #: a held-reason: it says what the parameter *is*, and it is a key rather
    #: than the entry because an entry describes a family and a table repeats
    #: each one once per atom (``help.help_key_for`` has the measurement).
    #: Filled here rather than by whichever surface displays it, so ``None``
    #: means "no family claims this" for every caller and not "nobody looked" —
    #: the defaulted-answer failure WP-1076 went through the result rows for.
    help_key: str | None = None

    @property
    def refinable(self) -> bool:
        """Whether ``set_vary`` could free this row in the current mode.

        A row fixed by its own setting is: ``set_vary(path, True)`` replaces
        the setting.  One the floating-origin fix holds is not.
        """
        return (not self.locked and self.tie is None and not self.mode_fixed
                and not (self.held and self.vary is not False)
                and not self.needs_held_cell)

    def __str__(self) -> str:
        """``path  value(esd)  state`` on one line, so a list of rows reads as
        a table (WP-1544)."""
        from .._display import parameter_cells
        return "  ".join(parameter_cells(self))

    @property
    def held_because(self) -> str:
        """Why this row cannot be freed, or ``""`` when it can be.

        Ordered by what a caller can do about it.  The three structural
        reasons come first, because no verb lifts them.  A fix comes next,
        being the caller's own and liftable with ``set_vary``; it is reported
        after ``mode_fixed`` so that a Le Bail phase's held atom names the
        mode, which is the reason that would still hold if the hold went.  The
        same rule puts the mode before a body: under Le Bail or Pawley the
        body's origin and rotation are force-fixed too, so "refine them
        instead" would send the caller to a refusal (#801).
        """
        if self.body is not None:
            if self.mode_fixed:
                return "force-fixed by the intensity mode (lebail/pawley)"
            return (f"placed by rigid body {self.body!r}: refine its origin "
                    "and rotation instead")
        if self.carried_by:
            strain = [g for g in self.carried_by if g.endswith(".strain.*")]
            edges = [g for g in self.carried_by if g.endswith(".parent_cell.cell.*")]
            source = [g for g in self.carried_by if g not in strain and g not in edges]
            head = "derived from the parent's cell (Phase.parent_cell): "
            main = []
            if edges:
                main.append(f"free {edges[0]}, which phases.*.cell.* reaches")
            if source:
                main.append(f"free {', '.join(source)}, which the tied parent edge follows")
            if main:
                return (head + "; ".join(main)
                        + (f", and a strain only by naming {strain[0]}" if strain else ""))
            return head + f"free {strain[0]}, which only naming it frees"
        if self.locked:
            return "structurally fixed by symmetry or by the model"
        if self.tie is not None:
            return f"tied: = {self.tie.describe()}"
        if self.mode_fixed:
            return "force-fixed by the intensity mode (lebail/pawley)"
        if self.held and self.origin_axis is not None:
            return (f"holds the phase's floating origin along "
                    f"{list(self.origin_axis)}: shifting every atom that way "
                    "changes no intensity, so one coordinate is held "
                    "(Phase.floating_origin); unhold() releases it")
        if self.held and self.vary is False:
            return ("fixed by its refine setting (vary=False), so no stage's "
                    "turn_on frees it; set_vary(path, None) returns it to the "
                    "plan and set_vary(path, True) refines it")
        if self.held:
            return ("held by this refinement: declared with hold(), so no "
                    "stage's turn_on frees it until unhold()")
        if self.needs_held_cell:
            return ("a free wavelength beside a free cell needs a phase's whole "
                    "cell held by you (vary=False) in this pattern, and every "
                    "other cell free or held by you too: "
                    "d = lambda/(2 sin theta) fixes only the product")
        return ""
