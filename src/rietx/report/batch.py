"""Diagnostics over a batch of results, as counts (WP-2037).

One refinement's diagnostics are read row by row.  A batch's are read as a
table: how often each code fires, how many warnings a result carries for
each purpose, and which codes make up most of the warning load.  The last is
the alarm-management "bad actor" Pareto (ISA-18.2, EEMUA 191): the few codes
that account for most alarms, ranked so a person can rationalise them first.

The aggregate decides nothing and reports numbers (DESIGN.md § Rules 1, kind
3).  It serves two readers with one function: a pipeline triaging its own
batch, and the package's audit, which reads the same table over the
acceptance suites as a prompt (``tests/suite_alarms.py``) and never as a
verdict, since a code firing on every one of rietx's own fits may mean every
one of those fits has the fault.

Every level counted here is a row's level in
:func:`rietx.schemas.results.diagnostic_view`, the one filter every renderer
calls, so a count can never disagree with what a printed summary shows.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable

from pydantic import Field

from ..schemas.common import Base
from ..schemas.results import (
    _NAMED_PURPOSES,
    RefinementResult,
    _check_deliverable,
    _check_levels,
    _refused_text,
    diagnostic_view,
)


class CodeTally(Base):
    """One code's firing over a batch.

    The three counts by level read the level
    :func:`~rietx.schemas.results.diagnostic_view` gives each row: under the
    summary's deliverable when it has one, else the level the row was raised
    at, with a caller's ``levels=`` word applied either way.

    Attributes
    ----------
    code
        The diagnostic code.
    n_results
        How many results it appeared in, once or more.
    rate
        That number as a share of the batch, from 0 to 1.
    n_rows
        How many times it appeared in all.
    n_error, n_warning, n_info
        How many of those were errors, warnings and information.
    """

    code: str
    n_results: int
    rate: float
    n_rows: int
    n_error: int
    n_warning: int
    n_info: int


class ParetoRow(Base):
    """One code's share of a batch's warning rows, in Pareto order.

    Attributes
    ----------
    code
        The diagnostic code.
    n_warning
        How many warnings it raised in the batch.
    share
        Its share of all the batch's warnings, from 0 to 1.
    cumulative
        The share of this code and every code above it. The last row reads 1.
    """

    code: str
    n_warning: int
    share: float
    cumulative: float


class DiagnosticsSummary(Base):
    """The diagnostics of a batch of results as counts, from
    :func:`diagnostics_summary`.

    ``codes`` holds every code that fired, most results first.
    ``warnings_per_result`` is the mean number of warning rows a result
    carries, keyed by purpose: the one deliverable when the summary was given
    one, else every purpose of :data:`rietx.purposes.PURPOSES` but ``series``.
    ``pareto`` ranks the codes that raised a warning row by their share of
    all of them, under the deliverable when there is one and else at the
    level each row was raised at.  A code that fired only as ``info`` or
    ``error`` is in ``codes`` and not in ``pareto``.  ``levels`` is the
    caller's override map the counts were taken under, empty when none was
    given.  ``refused`` maps a code to that map's ``allow`` or ``warn`` where
    the code was raised at ``error`` in the batch: the word did not lower
    those rows, as :attr:`~rietx.schemas.results.DiagnosticRow.refused` says
    of one row.  An empty batch gives empty tallies.

    Attributes
    ----------
    n_results
        How many results were counted.
    deliverable
        The purpose the warnings were counted for, such as ``qpa``. ``None`` where
        none was given, and each message then counts at the level it was raised at.
    levels
        The levels you set per code. Empty where you set none.
    refused
        Codes that still count as errors in places, because an error is never lowered,
        each with the level you asked for. Empty where there are none.
    codes
        One row per code that appeared, the one in most results first.
    warnings_per_result
        The mean number of warnings a result has, for each purpose. Empty for an
        empty batch.
    pareto
        The codes that raised warnings, the most frequent first. Empty where none
        did.
    """

    n_results: int
    deliverable: str | None = None
    levels: dict[str, str] = Field(default_factory=dict)
    refused: dict[str, str] = Field(default_factory=dict)
    codes: list[CodeTally] = Field(default_factory=list)
    warnings_per_result: dict[str, float] = Field(default_factory=dict)
    pareto: list[ParetoRow] = Field(default_factory=list)

    def __str__(self) -> str:
        """A header, the Pareto table, the codes with no warning row, and the
        warnings a result carries per purpose."""
        from .._display import table_text

        under = (f"under {self.deliverable}" if self.deliverable
                 else "no deliverable, rows at their raised level")
        fired = {t.code: t for t in self.codes}
        # a code refused on every row it raised was not set by the map; one
        # raised at error and below it was set on the rows below
        n_set = sum(code not in self.refused or fired[code].n_rows > fired[code].n_error
                    for code in self.levels)
        set_by = f", {n_set} code(s) set by levels=" if n_set else ""
        lines = [f"DiagnosticsSummary: {self.n_results} result(s), {under}{set_by}"
                 f"{_refused_text(list(self.refused.values()))}"]
        if self.pareto:
            rows = [(p.code, f"{fired[p.code].n_results}/{self.n_results}",
                     str(p.n_warning), f"{p.cumulative:.0%}") for p in self.pareto]
            lines += table_text(("code", "fired on", "warnings", "cumulative"), rows, "  ")
        else:
            lines.append("  no warning rows")
        quiet = [t for t in self.codes if t.n_warning == 0]
        if quiet:
            lines.append("  fired with no warning row: " + ", ".join(
                f"{t.code} {t.n_results}/{self.n_results}" for t in quiet))
        if self.warnings_per_result:
            lines.append("  warnings per result: " + ", ".join(
                f"{p} {m:.2g}" for p, m in self.warnings_per_result.items()))
        return "\n".join(lines)


def diagnostics_summary(results: Iterable[RefinementResult],
                        deliverable: str | None = None,
                        levels: dict[str, str] | None = None) -> DiagnosticsSummary:
    """The diagnostics of a batch of results as counts: each code's firing
    rate, the warning rows a result carries per purpose, and the codes ranked
    by their share of the warnings (WP-2037).

    Parameters
    ----------
    results
        The results to count over, such as a list of :class:`RefinementResult`. A
        ``SeriesResult`` counts as one result with its series diagnostics only, and a
        joint result as one with every pattern's.
    deliverable
        The purpose the warnings are counted for, one of :data:`rietx.purposes.PURPOSES`
        such as ``"qpa"``. ``None`` counts each code at the level it was raised at, and
        the warnings per result for every purpose but ``"series"``.
    levels
        Per-code overrides, ``{code: "allow" | "warn" | "deny"}``, which replace the
        audited level but never lower an error. ``None`` overrides nothing.

    Notes
    -----
    ``results`` is any iterable of objects carrying ``.diagnostics``, such as
    a list of :class:`~rietx.schemas.results.RefinementResult`.  A
    :class:`~rietx.schemas.sequential.SeriesResult` counts as one result, with
    its own series rows.  A joint result counts as one too, with the fit's own
    rows and every pattern's, so its warnings are summed over its patterns.  ``deliverable`` and ``levels`` mean what they mean
    to ``summary()``, and an unknown deliverable, code or level word is
    refused the same way, even on an empty batch.  An ``allow`` or ``warn``
    that would lower an error is refused too, and
    :attr:`DiagnosticsSummary.refused` names its code.  The counts are a prompt:
    a code that fires on most of a batch is a statement about the model or
    the plan the batch shares, which the batch's own data cannot settle.
    """
    if deliverable is not None:
        _check_deliverable(deliverable)
    levels = _check_levels(levels)
    batch = list(results)
    n = len(batch)
    purposes = (deliverable,) if deliverable is not None else _NAMED_PURPOSES

    fired: Counter[str] = Counter()
    by_level: dict[str, Counter[str]] = {}
    warnings: Counter[str] = Counter()
    refused: dict[str, str] = {}
    for result in batch:
        found = [*result.diagnostics,
                 *(d for p in getattr(result, "patterns", ()) for d in p.diagnostics)]
        rows = diagnostic_view(found, deliverable, levels)
        for row in rows:
            by_level.setdefault(row.diagnostic.code, Counter())[row.level] += 1
            if row.refused is not None:
                refused[row.diagnostic.code] = row.refused
        fired.update({row.diagnostic.code for row in rows})
        if deliverable is not None:
            warnings[deliverable] += sum(row.level == "warning" for row in rows)
        else:
            # a row's ``warning_under`` is the purposes its level under each is
            # a warning, override included, so one view answers all seven
            for row in rows:
                warnings.update(row.warning_under)

    codes = [CodeTally(code=code, n_results=fired[code], rate=fired[code] / n,
                       n_rows=sum(counts.values()), n_error=counts["error"],
                       n_warning=counts["warning"], n_info=counts["info"])
             for code, counts in by_level.items()]
    codes.sort(key=lambda t: (-t.n_results, -t.n_rows, t.code))

    ranked = sorted((t for t in codes if t.n_warning),
                    key=lambda t: (-t.n_warning, -t.n_results, t.code))
    total = sum(t.n_warning for t in ranked)
    pareto, running = [], 0
    for t in ranked:
        running += t.n_warning
        pareto.append(ParetoRow(code=t.code, n_warning=t.n_warning,
                                share=t.n_warning / total, cumulative=running / total))

    per_result = {p: warnings[p] / n for p in purposes} if n else {}
    return DiagnosticsSummary(n_results=n, deliverable=deliverable, levels=levels,
                              refused=refused, codes=codes, warnings_per_result=per_result, pareto=pareto)
