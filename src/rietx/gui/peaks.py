"""``peaks.json`` and the editing engine behind the GUI's peak verbs (WP-1027).

Peak picking is the one step where a human eye genuinely beats the algorithm: a
shoulder the fitter missed is obvious on screen and invisible in a number.  This
module is what makes that correction *cheap* — every verb refits exactly one
group, through the same solver the picker used, and splices the result into the
stored list.

**The stored list is the authority.**  A peak list is a project artifact
(WP-1005's ``.rex/`` container, ``peaks.json``), keyed by ``data_fingerprint``
so it can never be displayed against the wrong pattern — the device
``TreeHeader.data_fingerprint`` already uses for history trees.  It is *not* a
history node: peaks are measurements about the pattern, not model state, and
they survive a ``checkout`` unchanged.

**An edit is surgical, and what it may touch is the rule.**  Refitting group
``g`` recomputes that group's components, their fitter-owned flags
(:func:`~rietx.indexing.pick.peaks_of_group` — the same translation the
picker used, never a second reading) and their ghost marks
(:func:`~rietx.indexing.pick.flag_ghosts` with ``only=`` the new indices, so
recomputing cannot resurrect a mark a user cleared on an untouched peak).
Everything a *human* decided — an ``excluded`` flag, an ``origin``, a flag the person overruled (WP-2329) — is carried
across the refit by component identity, because a fitter must not overrule the
person correcting it.  A peak in another group keeps its own fit and flags,
with two exceptions, each a mark whose basis the edit moved.  The
false-discovery bar (``weak_line``) is the whole pattern's, so every line is
re-marked.  A cross-group mark (``duplicate_line``, ``ghost_kbeta``,
``ghost_tungsten``) is judged against a line that may sit in the edited group,
so an untouched peak's mark follows a *change* in that judgement and nothing
else (:func:`_follow_cross_group_marks`, WP-2030).

**What ``peaks.json`` stores beyond the list** is exactly what re-editing
needs and the flattened list has lost: per group, the fitted width pair
(``gamma_g``/``gamma_l`` — the combined ``fwhm``/``eta`` on each peak cannot be
inverted back to them), the frozen window bounds in 2θ, and ``from_reseed``
(which components were a residual's proposal rather than a detection — the
provenance :func:`~rietx.indexing.pick._not_separable` needs, known only at
fit time).  The :class:`~rietx.indexing.peaks.Detection` itself is *not*
stored: it is deterministic in (data, instrument, range) and rebuilt lazily.
"""

from __future__ import annotations

import dataclasses
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, get_args

import numpy as np

from .. import runs
from ..indexing.diagnostics import peak_diagnostics
from ..indexing.peakfit import GroupFit, fit_group, fit_group_at, group_profile
from ..indexing.peaks import Detection, PeakGroup, detect_peaks, group_at
from ..indexing.pick import (
    flag_duplicate_lines,
    flag_ghosts,
    flag_kalpha2_residuals,
    flag_weak_lines,
    peaks_of_group,
    pick_peaks_with_state,
)
from ..schemas.indexing import (
    PEAK_UNUSABLE_FLAGS,
    ObservedPeak,
    PeakFlag,
    PeakList,
)
from ..schemas.instrument import Instrument
from ..schemas.pattern import PatternData

PEAKS_FILE = "peaks.json"
PEAKS_FORMAT_VERSION = "1"


def _utcnow() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class GroupMeta:
    """The per-group state an editor needs and the flattened list has lost."""

    lo: float                    # window bounds, ° 2θ (values of det channels)
    hi: float
    seed_fwhm: float             # ° 2θ, the frozen width the solve is bounded by
    gamma_g: float               # fitted component FWHMs — fwhm/eta on a peak
    gamma_l: float               # cannot be inverted back to this pair
    from_reseed: list[bool]      # per component, ascending 2θ
    #: per component, ascending 2θ: the machine's flags a person removed
    #: (:func:`set_flags`), which no refit puts back (WP-2329).  Shorter than
    #: the group, or absent from a list stored before, reads as none
    overruled: list[list[str]] = field(default_factory=list)

    def as_dict(self) -> dict:
        out = {"lo": self.lo, "hi": self.hi, "seed_fwhm": self.seed_fwhm,
               "gamma_g": self.gamma_g, "gamma_l": self.gamma_l,
               "from_reseed": list(self.from_reseed)}
        if any(self.overruled):
            # written only where a person overruled something, so a list
            # nobody overruled stays readable by a build without the key
            out["overruled"] = [list(o) for o in self.overruled]
        return out

    def overruled_at(self, j: int) -> frozenset[str]:
        """Component ``j``'s overruled flags (``j`` in ascending 2θ)."""
        return frozenset(self.overruled[j]) if j < len(self.overruled) else frozenset()


@dataclass
class PeakDoc:
    """What ``peaks.json`` holds: the list, the group state, the pick call."""

    peaks: PeakList
    groups: dict[int, GroupMeta] = field(default_factory=dict)
    pick_options: dict = field(default_factory=dict)
    created_utc: str = ""


def pick_settings(*, two_theta_range=None, shoulders: bool = True,
                  flag_contamination: bool = True) -> dict:
    """:func:`~rietx.indexing.pick.pick_peaks`'s three options, normalised.

    The keyword arguments :class:`PeakEditor` takes, so one dict both builds an
    editor and keys the session's cache of it (WP-2124).
    """
    rng = None if two_theta_range is None else (
        float(two_theta_range[0]), float(two_theta_range[1]))
    return {"two_theta_range": rng, "shoulders": bool(shoulders),
            "flag_contamination": bool(flag_contamination)}


def settings_of(doc: PeakDoc | None, *, default_range=None) -> dict:
    """The options ``doc`` was picked with, for an editor that refits it.

    A refit must see the detection the list came from, so the stored range
    wins over the project's current limits.  ``default_range`` and the
    defaults stand in only for a key a list does not record: no list yet, or
    a list picked before WP-2124 recorded ``flag_contamination``, which was
    then always on.
    """
    opts = {} if doc is None else doc.pick_options
    return pick_settings(
        two_theta_range=opts.get("two_theta_range", default_range),
        shoulders=opts.get("shoulders", True),
        flag_contamination=opts.get("flag_contamination", True))


def pick_call(options: dict, *, default_range=None) -> str:
    """The pick as the API line the console echoes and ``.rxt`` quotes.

    ``shoulders`` is always written, as it always was.  The range is written
    when it is not ``default_range`` (the project's limits, which the pick
    uses unasked), as ``None`` for a whole-pattern pick under limits that
    have since been set, and ``flag_contamination`` only when it is off.
    Numbers go at 12 significant digits, the ``.rxt`` document's precision.
    """
    opts = pick_settings(**{k: options[k] for k in
                            ("two_theta_range", "shoulders",
                             "flag_contamination") if k in options})
    args = [f"shoulders={opts['shoulders']}"]
    rng = opts["two_theta_range"]
    default = pick_settings(two_theta_range=default_range)["two_theta_range"]
    if rng != default:
        args.append("two_theta_range=None" if rng is None else
                    f"two_theta_range=({rng[0]:.12g}, {rng[1]:.12g})")
    if not opts["flag_contamination"]:
        args.append("flag_contamination=False")
    return f"session.pick_peaks({', '.join(args)})"


# ----------------------------------------------------------------------
# the store
# ----------------------------------------------------------------------
def peaks_path(project) -> Path:
    return Path(project.path) / PEAKS_FILE


def load(project) -> PeakDoc | None:
    """The project's stored peak list, or ``None`` when none was ever picked.

    Raises ``ValueError`` when the stored ``data_fingerprint`` disagrees with
    the project's pattern: a peak list must never be displayed against — or
    worse, indexed against — data it was not measured on.  The mismatch is a
    refusal, not a silent re-pick, because the list may carry human edits.
    """
    path = peaks_path(project)
    if not path.is_file():
        return None
    raw = json.loads(path.read_text(encoding="utf-8"))
    actual = project.data_ref.fingerprint
    stored = raw.get("data_fingerprint", "")
    if stored != actual:
        raise ValueError(
            f"{path}: this peak list was picked from a different pattern "
            f"(fingerprint {stored[:8] or '(none)'}, the project's data reads "
            f"{actual[:8]}); re-pick rather than trusting positions measured "
            "on other data")
    return PeakDoc(
        peaks=PeakList.model_validate(raw["peaks"]),
        groups={int(k): GroupMeta(**v) for k, v in raw.get("groups", {}).items()},
        pick_options=dict(raw.get("pick_options", {})),
        created_utc=raw.get("created_utc", ""))


def save(project, doc: PeakDoc) -> None:
    payload = {
        "format_version": PEAKS_FORMAT_VERSION,
        "data_fingerprint": project.data_ref.fingerprint,
        "created_utc": doc.created_utc or _utcnow(),
        "pick_options": dict(doc.pick_options),
        "peaks": json.loads(doc.peaks.model_dump_json()),
        "groups": {str(k): v.as_dict() for k, v in sorted(doc.groups.items())},
    }
    _replace(project, json.dumps(payload, indent=1).encode("utf-8"))


def _replace(project, raw: bytes) -> None:
    target = peaks_path(project)
    tmp = target.with_suffix(".json.tmp")
    tmp.write_bytes(raw)
    runs._replace(tmp, target)  # a crash leaves the previous list, not half of one


def delete(project) -> bool:
    path = peaks_path(project)
    if path.is_file():
        path.unlink()
        return True
    return False


def snapshot(project) -> bytes | None:
    """The stored list's bytes, or ``None`` when none was ever picked: one
    step of the GUI's undo stack (WP-2240)."""
    path = peaks_path(project)
    return path.read_bytes() if path.is_file() else None


def restore(project, raw: bytes | None) -> None:
    """Put back a :func:`snapshot`, through the same replace as :func:`save`."""
    if raw is None:
        delete(project)
    else:
        _replace(project, raw)


# ----------------------------------------------------------------------
# flags — pure list surgery, no refit
# ----------------------------------------------------------------------
def set_flags(doc: PeakDoc, index: int, *, use_for_indexing: bool | None = None,
              flags: list[str] | None = None) -> PeakDoc:
    """One peak's flags, edited as the user's own decision.

    ``use_for_indexing=False`` adds ``excluded`` — the existing route for a
    caller's decision.  ``use_for_indexing=True`` removes every flag in
    :data:`~rietx.schemas.indexing.PEAK_UNUSABLE_FLAGS` from this peak: that
    is the overrule act (most often of ``not_separable``, a judgement about a
    real component), and it is deliberately *lossy* about the fitter's marks —
    a human who says "this is a line" is not asking for a debate.  ``flags``
    replaces the list wholesale for surgical edits; the vocabulary is closed.

    **The overrule is remembered** (WP-2329).  Every flag a person removes,
    by either argument, joins the component's ``overruled`` set in its
    group's state, and no later refit puts one of them back: the carry rule
    the module docstring states for ``excluded``.  A flag is not recorded by
    who set it, so one the person typed and then deleted is held off too;
    the deletion is theirs either way.  Listing a flag again in ``flags``
    withdraws its overrule.  ``excluded`` is the person's own flag, so
    removing it overrules nothing.
    """
    peak = _peak_at(doc, index)
    if (use_for_indexing is None) == (flags is None):
        raise ValueError("send exactly one of use_for_indexing or flags")
    before = set(peak.flags)
    if flags is not None:
        vocabulary = set(get_args(PeakFlag))
        unknown = [f for f in flags if f not in vocabulary]
        if unknown:
            raise ValueError(f"unknown flag(s) {unknown}; the vocabulary is "
                             f"{sorted(vocabulary)}")
        peak.flags = list(dict.fromkeys(flags))  # de-dup, order kept
    elif use_for_indexing:
        peak.flags = [f for f in peak.flags if f not in PEAK_UNUSABLE_FLAGS]
    elif "excluded" not in peak.flags:
        peak.flags = [*peak.flags, "excluded"]
    slot = _slot_of(doc, peak)
    if slot is not None:
        meta, j = slot
        after = set(peak.flags)
        kept = (meta.overruled_at(j) | (before - after - {"excluded"})) - after
        meta.overruled = [list(o) for o in meta.overruled] + [
            [] for _ in range(len(meta.overruled), j + 1)]
        meta.overruled[j] = sorted(kept)
    return doc


def _slot_of(doc: PeakDoc, peak: ObservedPeak) -> tuple[GroupMeta, int] | None:
    """``peak``'s group state and its place there (ascending 2θ), the
    position every per-component list of :class:`GroupMeta` is kept in."""
    meta = doc.groups.get(peak.group)
    if meta is None:
        return None
    members = sorted((p for p in doc.peaks.peaks if p.group == peak.group),
                     key=lambda p: p.two_theta)
    return meta, next(j for j, p in enumerate(members) if p is peak)


def overruled_by_peak(doc: PeakDoc) -> list[list[str]]:
    """Each peak's overruled flags, in ``doc.peaks.peaks`` order (WP-2329)."""
    out: dict[int, list[str]] = {}
    for g, meta in doc.groups.items():
        members = sorted((p for p in doc.peaks.peaks if p.group == g),
                         key=lambda p: p.two_theta)
        for j, p in enumerate(members):
            out[id(p)] = sorted(meta.overruled_at(j))
    return [out.get(id(p), []) for p in doc.peaks.peaks]


def _peak_at(doc: PeakDoc, index: int) -> ObservedPeak:
    if not 0 <= index < len(doc.peaks.peaks):
        raise IndexError(f"no peak {index}; the list has "
                         f"{len(doc.peaks.peaks)}")
    return doc.peaks.peaks[index]


# ----------------------------------------------------------------------
# the editor
# ----------------------------------------------------------------------
@dataclass
class _Carry:
    """What survives a refit because a human owns it, per component."""

    origin: Literal["fitted", "manual", "edited"] = "fitted"
    excluded: bool = False
    from_reseed: bool = False
    #: the machine flags a person removed, which a refit never puts back
    overruled: frozenset[str] = frozenset()


class PeakEditor:
    """The verbs, over one (data, instrument, pick options) set.

    Holds the lazily built :class:`Detection` — the masked pattern, the frozen
    background envelope and the measured width scale — which every refit and
    every drawn curve reads.  The session caches the editor keyed on what the
    detection depends on, so an instrument edit or a changed exclusion rebuilds
    it and a run of peak edits does not.

    The three options are :func:`~rietx.indexing.pick.pick_peaks`'s own, and
    an editor holds the ones its list was picked with (``PeakDoc.pick_options``):
    a refit must see the detection the list came from, and must not add the
    contamination marks a pick declined (WP-2124).
    """

    def __init__(self, data: PatternData, instrument: Instrument, *,
                 two_theta_range: tuple[float, float] | None = None,
                 shoulders: bool = True, flag_contamination: bool = True):
        self.data = data
        self.instrument = instrument
        self.two_theta_range = two_theta_range
        self.shoulders = shoulders
        self.flag_contamination = flag_contamination
        self._det: Detection | None = None

    @property
    def det(self) -> Detection:
        if self._det is None:
            self._det = detect_peaks(self.data, self.instrument,
                                     two_theta_limits=self.two_theta_range,
                                     shoulders=self.shoulders)
        return self._det

    @property
    def wavelength(self) -> float:
        return self.instrument.source.lines[0].wavelength.value

    # -- picking -------------------------------------------------------
    def pick(self) -> PeakDoc:
        """A fresh list — and a fresh detection, since the fits come from one."""
        peaks, det, fits = pick_peaks_with_state(
            self.data, self.instrument, two_theta_limits=self.two_theta_range,
            shoulders=self.shoulders,
            flag_contamination=self.flag_contamination)
        self._det = det
        groups: dict[int, GroupMeta] = {}
        for gi, (group, fit) in enumerate(zip(det.groups, fits)):
            if fit.n == 0:
                continue  # every component was pruned; nothing to edit or draw
            groups[gi] = GroupMeta(
                lo=float(det.two_theta[group.i0]),
                hi=float(det.two_theta[group.i1 - 1]),
                seed_fwhm=float(group.seed_fwhm),
                gamma_g=float(fit.gamma_g), gamma_l=float(fit.gamma_l),
                # ascending 2θ, as :meth:`_components` reads it back
                from_reseed=[bool(b) for b in fit.reseeded()[
                    np.argsort(fit.two_theta, kind="stable")]])
        return PeakDoc(peaks=peaks, groups=groups, created_utc=_utcnow(),
                       pick_options=self.pick_options())

    def pick_options(self) -> dict:
        """The options a list picked by this editor records, as stored."""
        rng = self.two_theta_range
        return {"shoulders": self.shoulders,
                "two_theta_range": None if rng is None else list(rng),
                "flag_contamination": self.flag_contamination}

    # -- editing -------------------------------------------------------
    def add(self, doc: PeakDoc, two_theta: float, *,
            origin: Literal["manual", "edited"] = "manual") -> PeakDoc:
        """Seed a component at ``two_theta`` and refit the group it lands in.

        A click inside an existing group's window adds a component to that
        group's simultaneous fit; a click anywhere else opens a fresh window
        around the position, mirroring detection's own sizing.
        """
        tt = float(two_theta)
        g = self._group_containing(doc, tt)
        if g is None:
            g, meta = self._new_group(doc, tt)
            doc.groups[g] = meta
            comps: list[tuple[ObservedPeak, _Carry]] = []
        else:
            comps = self._components(doc, g)
        seeds = [p.two_theta for p, _ in comps] + [tt]
        carries = [c for _, c in comps] + [_Carry(origin=origin)]
        return self._refit_with(doc, g, seeds, carries)

    def move(self, doc: PeakDoc, index: int, two_theta: float) -> PeakDoc:
        """Reseed one component at the dragged position and refit its group.

        A drag beyond the group's own window is a removal from that group plus
        an :meth:`add` at the target — the component's identity (its ``origin``
        and any ``excluded`` mark) does not survive the crossing, because the
        window it was fitted in no longer contains it.
        """
        peak = _peak_at(doc, index)
        tt = float(two_theta)
        g = peak.group
        meta = self._meta(doc, g)
        if not meta.lo <= tt <= meta.hi:
            doc = self.remove(doc, index)
            return self.add(doc, tt, origin="edited")
        comps = self._components(doc, g)
        seeds, carries = [], []
        for p, carry in comps:
            if p is peak:
                seeds.append(tt)
                carries.append(_Carry(origin="edited", excluded=carry.excluded,
                                      from_reseed=False,
                                      overruled=carry.overruled))
            else:
                seeds.append(p.two_theta)
                carries.append(carry)
        return self._refit_with(doc, g, seeds, carries)

    def remove(self, doc: PeakDoc, index: int) -> PeakDoc:
        """Drop one component and refit what its group still holds."""
        peak = _peak_at(doc, index)
        g = peak.group
        comps = [(p, c) for p, c in self._components(doc, g) if p is not peak]
        if not comps:
            # the declared source, as a refit passes it: the cross-group ghost
            # marks are re-judged here too, and a neutron or monochromated
            # source must skip that search (WP-1445)
            doc.peaks = _spliced(doc.peaks, g, [], self.det,
                                 self.instrument.source.lines,
                                 source=self.instrument.source,
                                 windows=doc.groups,
                                 contamination=self.flag_contamination,
                                 overruled=_overrules_outside(doc, g))
            doc.groups.pop(g, None)
            return doc
        return self._refit_with(doc, g, [p.two_theta for p, _ in comps],
                                [c for _, c in comps])

    def refit(self, doc: PeakDoc, group: int, *,
              n_components: int | None = None) -> PeakDoc:
        """Refit one group — at a component count the user chose, or freshly.

        With ``n_components`` the count is the user's: extra components are
        seeded one at a time at the fitter's own residual proposal
        (``reseed_at``) and surplus ones dropped weakest-first by |I|/σ(I).
        Without it the group is refitted under the picker's full judgement
        (:func:`~rietx.indexing.peakfit.fit_group`: shoulder pruning and
        ΔBIC-gated re-seeding), which is "start this group over".
        """
        meta = self._meta(doc, group)
        comps = self._components(doc, group)
        if not comps:
            raise IndexError(f"group {group} holds no peaks")
        seeds = [p.two_theta for p, _ in comps]
        carries = [c for _, c in comps]
        if n_components is None:
            return self._refit_fresh(doc, group, seeds, carries)
        n = int(n_components)
        if n < 1:
            raise ValueError("n_components must be at least 1")
        while n < len(seeds):
            weakest = min(
                range(len(comps)),
                key=lambda j: abs(comps[j][0].intensity)
                / (comps[j][0].intensity_esd or float("inf")))
            comps.pop(weakest)
            seeds.pop(weakest)
            carries.pop(weakest)
        while n > len(seeds):
            fit = self._solve(meta, seeds)
            if fit.reseed_at is None:
                raise ValueError(
                    f"the residual proposes no position for component "
                    f"{len(seeds) + 1}; add one by clicking where you see it")
            k = int(np.searchsorted(np.sort(np.asarray(seeds)), fit.reseed_at))
            seeds.insert(k, float(fit.reseed_at))
            carries.insert(k, _Carry(origin="fitted", from_reseed=True))
        return self._refit_with(doc, group, seeds, carries)

    def flag(self, doc: PeakDoc, index: int, *,
             use_for_indexing: bool | None = None,
             flags: list[str] | None = None) -> PeakDoc:
        """:func:`set_flags`, then the list's diagnostics recomputed — a flags
        edit changes what ``usable()`` returns, and the diagnostics speak about
        the usable lines."""
        set_flags(doc, index, use_for_indexing=use_for_indexing, flags=flags)
        doc.peaks = doc.peaks.model_copy(update={
            "diagnostics": peak_diagnostics(doc.peaks, self.det,
                                            windows=doc.groups)})
        return doc

    # -- drawing -------------------------------------------------------
    def curves(self, doc: PeakDoc) -> list[dict]:
        """Per group: the fitted profile over its window, and the residual strip.

        Evaluation only — the profile is reconstructed from the stored width
        pair and the stored component positions/areas
        (:func:`~rietx.indexing.peakfit.group_profile`), so drawing costs no
        solve.  ``y_fit`` includes the frozen envelope because the panel draws
        it over the measured counts; ``delta`` is (y − env − model)/σ, the same
        weighting the group was fitted under.  ``y_obs`` is the counts the
        group was fitted to, every channel of the window: the pattern the
        payload carries beside the groups is decimated, and a window a few
        tenths of a degree wide would show a fraction of its channels.

        ``lines`` is each component's own curve over the same window, model
        only (no envelope), lowest 2θ first, each with the row ``index`` it
        draws (WP-2240).  The model is linear in the component areas, so the
        group's model evaluated with one area kept and the rest zeroed is that
        line's curve, its Kα2 partner included, and the lines sum to the
        group's model to rounding.  No route of its own: the panel draws them
        from the group it already has.
        """
        det = self.det
        rows = {id(p): i for i, p in enumerate(doc.peaks.peaks)}
        out = []
        for g, meta in sorted(doc.groups.items()):
            members = [p for p in doc.peaks.peaks if p.group == g]
            if not members:
                continue
            pg, fit = self._as_fit(meta, members)
            model = group_profile(det, pg, self.instrument, fit)
            ordered = sorted(members, key=lambda p: p.two_theta)
            lines = []
            for j, peak in enumerate(ordered):
                if len(ordered) == 1:
                    # a singleton's one line is the group's model itself
                    y = model
                else:
                    one = np.zeros_like(fit.intensity)
                    one[j] = fit.intensity[j]
                    y = group_profile(det, pg, self.instrument,
                                      dataclasses.replace(fit, intensity=one))
                lines.append({"index": rows[id(peak)], "y": y.tolist()})
            sl = slice(pg.i0, pg.i1)
            y_fit = det.envelope[sl] + model
            out.append({
                "group": g,
                "two_theta": det.two_theta[sl].tolist(),
                "y_obs": det.intensity[sl].tolist(),
                "y_fit": y_fit.tolist(),
                "y_env": det.envelope[sl].tolist(),
                "delta": ((det.intensity[sl] - y_fit) / det.sigma[sl]).tolist(),
                "chi2_red": members[0].chi2_red,
                "n_components": len(members),
                "lines": lines,
            })
        return out

    # -- internals -----------------------------------------------------
    def _meta(self, doc: PeakDoc, g: int) -> GroupMeta:
        try:
            return doc.groups[g]
        except KeyError:
            raise IndexError(f"no group {g}; the list has groups "
                             f"{sorted(doc.groups)}") from None

    def _components(self, doc: PeakDoc, g: int
                    ) -> list[tuple[ObservedPeak, _Carry]]:
        """Group ``g``'s peaks in ascending 2θ, each with what a refit carries."""
        meta = doc.groups.get(g)
        reseed = list(meta.from_reseed) if meta is not None else []
        members = [p for p in doc.peaks.peaks if p.group == g]
        members.sort(key=lambda p: p.two_theta)
        return [(p, _Carry(origin=p.origin, excluded="excluded" in p.flags,
                           from_reseed=bool(reseed[j]) if j < len(reseed)
                           else False,
                           overruled=(meta.overruled_at(j) if meta is not None
                                      else frozenset())))
                for j, p in enumerate(members)]

    def _group_containing(self, doc: PeakDoc, tt: float) -> int | None:
        hits = [(g, m) for g, m in doc.groups.items() if m.lo <= tt <= m.hi]
        if not hits:
            return None
        # windows can overlap by their margins; the group whose components sit
        # closest is the one a human meant
        def distance(item):
            g, _ = item
            members = [p.two_theta for p in doc.peaks.peaks if p.group == g]
            return min((abs(tt - m) for m in members), default=float("inf"))
        return min(hits, key=distance)[0]

    def _new_group(self, doc: PeakDoc, tt: float) -> tuple[int, GroupMeta]:
        """A fresh window around ``tt``, sized as detection sizes its own.

        The sizing and both refusals live in :func:`~rietx.indexing.peaks.group_at`
        — one arithmetic shared with detection and with ``fit_peaks`` (WP-1101).
        """
        det = self.det
        pg = group_at(det, np.array([tt], dtype=np.float64), self.instrument)
        g = max(doc.groups, default=-1) + 1
        return g, GroupMeta(
            lo=float(det.two_theta[pg.i0]), hi=float(det.two_theta[pg.i1 - 1]),
            seed_fwhm=pg.seed_fwhm, gamma_g=0.0, gamma_l=0.0, from_reseed=[])

    def _peak_group(self, meta: GroupMeta, seeds: list[float]) -> PeakGroup:
        det = self.det
        i0 = int(np.searchsorted(det.two_theta, meta.lo, "left"))
        i1 = int(np.searchsorted(det.two_theta, meta.hi, "right"))
        return PeakGroup(i0=i0, i1=i1,
                         seed_two_theta=np.sort(np.asarray(seeds, dtype=np.float64)),
                         seed_fwhm=meta.seed_fwhm,
                         from_shoulder=np.zeros(len(seeds), dtype=bool))

    def _solve(self, meta: GroupMeta, seeds: list[float]) -> GroupFit:
        pg = self._peak_group(meta, seeds)
        return fit_group_at(self.det, pg, self.instrument, pg.seed_two_theta)

    def _as_fit(self, meta: GroupMeta, members: list[ObservedPeak]
                ) -> tuple[PeakGroup, GroupFit]:
        """A drawable :class:`GroupFit` from stored state — no solving."""
        members = sorted(members, key=lambda p: p.two_theta)
        pg = self._peak_group(meta, [p.two_theta for p in members])
        n = len(members)
        fit = GroupFit(
            group=pg, n=n,
            two_theta=np.array([p.two_theta for p in members]),
            two_theta_esd=np.array([p.two_theta_esd for p in members]),
            intensity=np.array([p.intensity for p in members]),
            intensity_esd=np.array([p.intensity_esd for p in members]),
            gamma_g=meta.gamma_g, gamma_l=meta.gamma_l,
            fwhm=members[0].fwhm, eta=members[0].eta,
            chi2_red=members[0].chi2_red, converged=True,
            at_bound=np.zeros(n, dtype=bool), asymmetry_t=np.zeros(n),
            n_points=pg.i1 - pg.i0)
        return pg, fit

    def _refit_fresh(self, doc: PeakDoc, g: int, seeds: list[float],
                     carries: list[_Carry]) -> PeakDoc:
        """The picker's own judgement over this group (prune + reseed)."""
        meta = self._meta(doc, g)
        pg = self._peak_group(meta, seeds)
        fit = fit_group(self.det, pg, self.instrument)
        # fit_group may have added components (its from_reseed marks them) but
        # never reorders the survivors; carries map onto the non-added slots
        added = fit.reseeded()
        merged: list[_Carry] = []
        k = 0
        for j in range(fit.n):
            if added[j]:
                merged.append(_Carry(origin="fitted", from_reseed=True))
            else:
                merged.append(carries[k] if k < len(carries) else _Carry())
                k += 1
        return self._absorb(doc, g, meta, fit, merged)

    def _refit_with(self, doc: PeakDoc, g: int, seeds: list[float],
                    carries: list[_Carry]) -> PeakDoc:
        """One frozen-count solve at the caller's seeds."""
        meta = self._meta(doc, g)
        order = np.argsort(np.asarray(seeds))
        fit = self._solve(meta, [seeds[int(j)] for j in order])
        return self._absorb(doc, g, meta, fit,
                            [carries[int(j)] for j in order])

    def _absorb(self, doc: PeakDoc, g: int, meta: GroupMeta, fit: GroupFit,
                carries: list[_Carry]) -> PeakDoc:
        """Translate, re-apply what humans own, splice, and update the meta."""
        fit.from_reseed = np.array([c.from_reseed for c in carries], dtype=bool)
        fresh = peaks_of_group(fit, g, self.wavelength)
        overruled = _overrules_outside(doc, g)
        for peak, carry in zip(fresh, carries):
            peak.origin = carry.origin
            if carry.excluded and "excluded" not in peak.flags:
                peak.flags = [*peak.flags, "excluded"]
            overruled[id(peak)] = carry.overruled
        doc.peaks = _spliced(doc.peaks, g, fresh, self.det,
                             self.instrument.source.lines,
                             source=self.instrument.source,
                             windows=doc.groups,
                             contamination=self.flag_contamination,
                             overruled=overruled)
        meta.gamma_g, meta.gamma_l = float(fit.gamma_g), float(fit.gamma_l)
        # both per-component lists in ascending 2θ, the order :meth:`_components`
        # reads them back in: two components can cross while solving, so the
        # fit's order is not it (stable, as the splice's sort is, for two at
        # one 2θ)
        rank = sorted(range(len(fresh)), key=lambda i: fresh[i].two_theta)
        reseeded = fit.reseeded()
        meta.from_reseed = [bool(reseeded[i]) for i in rank]
        meta.overruled = [sorted(carries[i].overruled) for i in rank]
        return doc


#: the marks :func:`~rietx.indexing.pick.flag_ghosts` writes
_GHOST_MARKS = frozenset({"ghost_kbeta", "ghost_tungsten"})


def _machine_marks(peaks: list[ObservedPeak], marks, flagger
                   ) -> set[tuple[int, str]]:
    """Which of ``marks`` the picker's own rule puts on each peak of ``peaks``.

    The rule runs on copies stripped of ``marks``, so the answer is the
    machine's judgement alone, whatever a user has set or cleared since.
    Returned as ``(id(peak), mark)`` pairs, keyed on the caller's objects.
    """
    copies = [p.model_copy(update={"flags": [f for f in p.flags
                                             if f not in marks]})
              for p in peaks]
    flagger(copies)
    return {(id(p), m) for p, c in zip(peaks, copies, strict=True)
            for m in marks if m in c.flags}


def _follow_cross_group_marks(untouched: list[ObservedPeak],
                              before: set[tuple[int, str]],
                              after: set[tuple[int, str]]) -> None:
    """Move an untouched peak's cross-group mark where the judgement moved.

    A ghost's parent and a copy's owner can sit in any group, so an edit to one
    group can leave another group's mark stale, or owe it one (WP-2030).  Only
    a *change* in the machine's judgement acts: a mark the rule set before the
    edit and not after is cleared, and one it sets only after is added.  Where
    the judgement did not move, the peak keeps whatever a user made of it, so a
    mark a user cleared is not resurrected (WP-1043's rule, which ``only=``
    keeps for the edited group's own marks).
    """
    moved: dict[int, list[tuple[str, bool]]] = {}
    for pid, mark in before ^ after:
        moved.setdefault(pid, []).append((mark, (pid, mark) in after))
    for p in untouched:
        for mark, now in moved.get(id(p), ()):
            if now and mark not in p.flags:
                p.flags = [*p.flags, mark]
            elif not now and mark in p.flags:
                p.flags = [f for f in p.flags if f != mark]


def _overrules_outside(doc: PeakDoc, g: int) -> dict[int, frozenset[str]]:
    """Every peak's overruled flags outside group ``g``, keyed on the peak
    object, read before a splice moves anything (WP-2329)."""
    out: dict[int, frozenset[str]] = {}
    for gg, meta in doc.groups.items():
        if gg == g:
            continue
        members = sorted((p for p in doc.peaks.peaks if p.group == gg),
                         key=lambda p: p.two_theta)
        for j, p in enumerate(members):
            if meta.overruled_at(j):
                out[id(p)] = meta.overruled_at(j)
    return out


def _spliced(peaks: PeakList, g: int, fresh: list[ObservedPeak],
             det: Detection, lines=(), source=None,
             windows: dict[int, GroupMeta] | None = None,
             contamination: bool = True,
             overruled: dict[int, frozenset[str]] | None = None) -> PeakList:
    """The list with group ``g`` replaced by ``fresh``, marks and diagnostics
    recomputed for exactly the spliced components.

    ``windows`` are the editor's own (``PeakDoc.groups``): ``ObservedPeak.group``
    numbers those, not detection's, so a bound is read from the window the
    component was fitted in.  ``contamination`` is the pick's
    ``flag_contamination``: a list picked without the Kβ and tungsten marks
    gains none from an edit (WP-2124)."""
    merged = [p for p in peaks.peaks if p.group != g] + list(fresh)
    merged.sort(key=lambda p: p.two_theta)
    untouched = [p for p in merged if p.group != g]

    def ghosts(ps, only=None):
        flag_ghosts(ps, peaks.wavelength, det, only=only, source=source)

    # judged on the list as it was, before anything below moves a flag
    ghosts_before = (_machine_marks(peaks.peaks, _GHOST_MARKS, ghosts)
                     if contamination else set())
    copies_before = _machine_marks(peaks.peaks, {"duplicate_line"},
                                   flag_duplicate_lines)
    only: set[int] = set()
    if fresh:
        new_ids = {id(p) for p in fresh}
        only = {i for i, p in enumerate(merged) if id(p) in new_ids}
        if contamination:
            ghosts(merged, only=only)
        # the same one-group restriction, for the same reason: recomputing the
        # Kα2-residual mark on edited components must not resurrect one a user
        # cleared on an untouched line (WP-1043).  A Kα2 residual is judged
        # against its own group's strongest line, so it never crosses groups.
        flag_kalpha2_residuals(merged, lines, only=only)
    # a ghost or a copy is judged against a line anywhere in the list, so an
    # untouched peak's mark follows the edit, a deleted group included
    # (WP-2030).  Ghosts first: a ghost owns no line, so the copies read them.
    if contamination:
        _follow_cross_group_marks(untouched, ghosts_before,
                                  _machine_marks(merged, _GHOST_MARKS, ghosts))
    _follow_cross_group_marks(
        untouched, copies_before,
        _machine_marks(merged, {"duplicate_line"}, flag_duplicate_lines))
    if fresh:
        flag_duplicate_lines(merged, only=only)
    # unlike the three above, the false-discovery bar is the whole pattern's:
    # an edit moves it for every line (a deleted group too, which is why this
    # sits outside ``if fresh``), so every component is re-marked and a flag
    # the new bar no longer supports is cleared
    flag_weak_lines(merged, det)
    # last of all, so no mark above can outlast it: a flag a person removed
    # stays removed, whichever rule re-judged its line (WP-2329)
    for p in merged:
        taken = (overruled or {}).get(id(p))
        if taken:
            p.flags = [f for f in p.flags if f not in taken]
    out = peaks.model_copy(update={"peaks": merged})
    return out.model_copy(update={
        "diagnostics": peak_diagnostics(out, det, windows=windows)})
