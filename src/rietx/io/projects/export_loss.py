"""What a project writer does with a setting its format cannot state (WP-2378).

A writer refuses such a setting by default, because the file would compute a
different pattern from rietx's (``io/CLAUDE.md`` § Project writers).  The
maintainer ruled on 2026-12-17 that an export should still be possible:
"They should then still be allowed to export the file, just without those
settings (closest equivalent offered)."  So each writer takes ``strict=``.
``strict=True`` (the default) keeps the refusal.  ``strict=False`` writes the
closest equivalent the format has, or leaves the setting out, and names each
one in ``diagnostics=`` as :data:`CODE`, the way a pattern reader names a
repair.

The keyword name is provisional: new API names are the maintainer's.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar

from ...schemas.common import Diagnostic

#: The code every writer uses for a setting it changed (warning): the other
#: program computes a different pattern from the file than rietx computes from
#: the model.
CODE = "EXPORT_SETTING_CHANGED"
#: The code for a setting the file states exactly for the other program, in a
#: form rietx's own reader of that format refuses (info): a different
#: consequence, so a different code rather than a level on one.
CODE_READ_BACK = "EXPORT_NOT_READ_BACK"


def check_strict(strict: bool, diagnostics: list | None) -> None:
    """Refuse ``strict=False`` with nowhere to say what changed, before any work.

    The likeliest misuse of the keyword: a file that silently lacks a setting
    reads as a faithful export (Rule 4's API test).
    """
    if strict not in (True, False):
        raise ValueError(f"strict must be True or False, not {strict!r}")
    if not strict and diagnostics is None:
        raise ValueError(
            "strict=False writes a file without the settings its format cannot "
            "state, and names each one in diagnostics=. Pass diagnostics=[] to "
            "receive that list")


def setting_changed(strict: bool, diagnostics: list | None, refusal: str, *,
                    where: str, message: str, level: str = "warning") -> None:
    """Raise ``refusal`` under ``strict``, else record ``message`` and return.

    ``message`` names the setting with its value, then what the file holds
    instead, in short sentences: the GUI's export dialog lists it as written.
    The caller then writes the substitute it names.
    """
    if strict:
        raise ValueError(refusal)
    assert diagnostics is not None  # check_strict ran first
    if level == "info":
        diagnostics.append(Diagnostic(level="info", code="EXPORT_NOT_READ_BACK",
                                      where=[where], message=message))
    else:
        diagnostics.append(Diagnostic(level="warning", code="EXPORT_SETTING_CHANGED",
                                      where=[where], message=message))


# The TOPAS and GSAS writers reach their refusals through several helper
# layers, so the policy rides in a context variable that the public writer sets
# for the length of one write, rather than as a keyword through every helper.
_POLICY: ContextVar[tuple[bool, list | None]] = ContextVar(
    "export_loss_policy", default=(True, None))


@contextmanager
def policy(strict: bool, diagnostics: list | None):
    """Hold ``strict`` and ``diagnostics`` for :func:`lost` during one write."""
    check_strict(strict, diagnostics)
    token = _POLICY.set((strict, diagnostics))
    try:
        yield
    finally:
        _POLICY.reset(token)


def lost(refusal: str, *, where: str, message: str, level: str = "warning") -> None:
    """:func:`setting_changed` under the policy :func:`policy` set (strict
    outside one, so a helper called directly keeps refusing)."""
    strict, diagnostics = _POLICY.get()
    setting_changed(strict, diagnostics, refusal, where=where, message=message,
                    level=level)
