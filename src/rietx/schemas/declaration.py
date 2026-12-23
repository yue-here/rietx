"""Which parameters a fit over several patterns refines, and how (WP-2300).

Series rule 1 (``docs/milestones/series.md``) declares each parameter as one
of four kinds, by glob: refined separately on each pattern, refined as one
value shared by every pattern, held at the value the caller's models carry,
or computed from a parametric equation in each pattern's coordinates.  One
:class:`Declaration` names all four, and both calls over several patterns take
it as ``declare=``: :func:`rietx.refine_joint` honours every kind, and
:func:`rietx.refine_sequential` honours ``per_pattern`` and ``held`` and
refuses the other two, naming the joint call (series rule 2).
"""

from __future__ import annotations

from pydantic import Field, field_validator, model_validator

from .common import Base
from .parametric import ParametricEquation

#: A field name a caller may reach for, answered with the field that does the
#: job.  ``fixed`` is what ``held`` does;
#: ``per_histogram`` is the joint call's name before v1.14; ``common`` and
#: ``global`` are the milestone's and the literature's words for ``shared``.
_FIELD_FOR: dict[str, str] = {
    "fixed": "held",
    "per_histogram": "per_pattern",
    "common": "shared",
    "global": "shared",
}

_GLOB_FIELDS = ("per_pattern", "shared", "held")


def _not_a_declaration(declare: object, example: str) -> TypeError:
    """The refusal both calls raise for a ``declare=`` that is no
    :class:`Declaration`, ``example`` being the call's own spelling of one.

    A preset's name is the likeliest such value (WP-2301): series rule 4
    says a named preset bundles declarations, and ``series_sample_refine``
    is passed as ``plan=``.  So a plan preset's name is answered with the
    argument it belongs to."""
    from ..strategy.staged import PLAN_PRESETS

    if isinstance(declare, str) and declare in PLAN_PRESETS:
        return TypeError(
            f"{declare!r} is a plan preset, so it goes to plan=: write "
            f"plan={declare!r}. declare= takes a rietx.Declaration")
    return TypeError(
        f"declare takes a rietx.Declaration, not {type(declare).__name__}; "
        f"write declare={example}")


class Declaration(Base):
    """Each parameter's kind in a fit over several patterns, by glob.

    The globs are parameter dot-paths with fnmatch semantics, written without
    the joint fit's ``pattern.N.`` scope (``"phases.*.cell.*"``,
    ``"instrument.zero_shift"``), as :meth:`Refinement.set_vary
    <rietx.refine.Refinement.set_vary>` and a stage's ``turn_on`` take them.  A
    single string is one glob.  The call checks every glob against the
    model before any fit: an unknown literal path raises, and a glob that
    matches no parameter warns.

    ``per_pattern``
        Refined separately on each pattern.  The series call refines every
        parameter this way, so there it changes nothing.  In the joint call it
        overrides the default split.
    ``shared``
        Refined as one value for every pattern.  The joint call only.
    ``held``
        Fixed on every pattern at the value the models passed in carry, whatever
        a plan's stage frees.  The series call writes the refine setting
        ``False`` on each pattern (:meth:`Refinement.set_vary
        <rietx.refine.Refinement.set_vary>`), which is what ``vary=False`` on
        the models passed in does too (WP-2341), so a series keeps the value
        on every rung, the cold one included (series rule 6).  The joint call
        holds the paths on its joint table.  A path both held and named by
        ``per_pattern`` or
        ``shared`` is refused, since a parameter is one kind.  In the joint
        call a held parameter spans the patterns by the default split.
    ``parametric``
        :class:`~rietx.schemas.parametric.ParametricEquation` declarations, each
        target computed from the pattern's coordinates.  The joint call only.

    Undeclared parameters keep each call's default.  The series call refines
    them on each pattern.  The joint call refines an ``instrument.`` path, a
    ``.scale`` and a phase's preferred orientation
    (``phases.N.preferred_orientation.*``, ``phases.N.texture.*``) on each
    pattern and shares everything else, since the patterns are one specimen in
    different mounts.  Patterns taken on one mount pool their orientation with
    ``shared=["phases.*.preferred_orientation.*", "phases.*.texture.*"]``.
    ``per_pattern`` is read before ``shared``, so
    ``shared=["phases.0.*"], per_pattern=["phases.0.scale"]`` shares the whole
    phase but its scale.
    A parametric target is refined per pattern through its equation, whatever
    either list says.
    """

    per_pattern: list[str] = Field(default_factory=list)
    shared: list[str] = Field(default_factory=list)
    held: list[str] = Field(default_factory=list)
    parametric: list[ParametricEquation] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _name_the_field(cls, data):
        if not isinstance(data, dict):
            return data
        for key, field in _FIELD_FOR.items():
            if key in data:
                raise ValueError(
                    f"Declaration has no field {key!r}; the field is {field!r}"
                    + (" (the paths fixed on every pattern, which no plan frees)"
                       if field == "held" else ""))
        out = dict(data)
        for field in _GLOB_FIELDS:
            if isinstance(out.get(field), str):
                out[field] = [out[field]]
        return out

    @field_validator(*_GLOB_FIELDS)
    @classmethod
    def _bare_paths(cls, globs: list[str]) -> list[str]:
        # a scoped glob would match no bare path and declare nothing in silence
        for glob in globs:
            scope = next((p for p in ("pattern.", "hist.") if glob.startswith(p)), None)
            if scope is not None:
                bare = glob.split(".", 2)[2] if glob.count(".") >= 2 else glob
                raise ValueError(
                    f"{glob!r} starts with the joint fit's {scope!r} scope; a "
                    "Declaration names a parameter on every pattern, so write "
                    f"it bare: {bare!r}")
        return globs
