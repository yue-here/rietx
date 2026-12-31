#!/usr/bin/env python3
"""Which WP each worktree is working, so two sessions never pick the same one.

Read-only by default, stdlib-only, and independent of the project venv, for the
same reason ``session_start.py`` is: the state it reports must survive a broken
or wrong-tree venv.

**A claim is held by a worktree, and a worktree is live when a session sits in
it.**  That is the whole model, and it is chosen because every part of it is
observable.  A worktree is in ``git worktree list``; a session is a ``claude``
process with a cwd (``session_start.live_sessions``); the WP is in the tree's
name by the repo's own convention (``/wp-start`` step 3 names a tree
``wp1422-<slug>`` and ``worktree_create.py`` cuts the branch to match).  So the
answer to "is anyone on WP-1422?" needs no ledger at all in the ordinary case,
and a ledger that can be forgotten is worse than one that is never needed.

What the ledger adds is the two cases the convention cannot carry, and nothing
else:

* **A tree whose name says the wrong WP.**  Measured on this repo 2026-09-15:
  a live session sat in ``.claude/worktrees/wp1404-what-recording-every-fit-costs``
  on branch ``wp1413-snapshot-cost``, working WP-1413.  The branch happened to
  say so; had the session reused the branch too, the derivation would have
  named 1404 and the real claim would have been invisible.
* **An override.**  ``worktree_create.py`` refuses a WP another live session
  holds, and a refusal with no way past it is a trap: a session parked idle in
  a tree it has finished with would block the next one for ever.  ``release``
  is that way past, and it is one line printed in the refusal itself.

So the declaration only ever *sharpens* the derivation.  Skipping it degrades
to the branch name rather than to nothing, which is why no step of ``/wp-start``
is load-bearing for this to work.

**A claim carries who made it, and only a session's outranks the branch.**  The
claim ``worktree_create.py`` writes is the tree's own name read back, so ranking
it with a session's would re-elevate the weakest source above the strongest and
pin the measured tree above to 1404 for ever — the exact case this exists to get
right.  The hook's claim still beats the tree *name*, which is what it is for: a
detached HEAD, or a branch later renamed to something naming no WP.  ``by`` is
therefore not bookkeeping, and a writer that omits it changes the ranking.

**Where the files live.**  ``<git-common-dir>/wp-claims/``.  Git guarantees the
common dir is shared by every worktree of a repository (measured: the main
checkout, a worktree, and a worktree nested inside a worktree all resolve
``git rev-parse --git-common-dir`` to the same path), it is untracked, no
``git status`` sees it, and a fresh clone starts empty.  A tracked file could
not work: a claim has to be visible across branches that never merge.

**Staleness cannot accumulate.**  A claim whose worktree is gone is deleted on
the next read, so the ledger can never outlive the trees it describes and there
is no expiry policy to tune.  ``worktree_remove.py`` needs no cooperation, and
a claim survives exactly as long as the work does.  This matters more than it
looks: ``session_start.py``'s docstring records that a false alarm costs more
than no alarm, because it teaches the reader to skip the one line that is ever
load-bearing.

**Two states, not three.**  A claim with a live session in its tree is *held*;
one without is *dormant*.  Dormant is not a problem and is not reported at
session start — it is the ordinary state of a tree whose session has ended with
the work unfinished, and it is what ``/wp-start`` reads to find that work again.
Only *held* bears on a clash.

**A ghostshift runner is the one live tree with no session in it** (WP-2077).
Its process is the shift lead's, in the main checkout, so ``status`` and the
create hook also read the shift's own claims, refs on origin.  The section
above the CLI says how, and why it stays out of the SessionStart hook.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from typing import Iterable, NamedTuple, Optional

_HERE = str(Path(__file__).resolve().parent)
CLAIM_DIR = "wp-claims"
# ``wp1422-slug``, ``1331-landing-page``: the repo writes both, and the four
# digits are the WP either way.  A name with no four-digit head claims nothing,
# which is how ``pr-bench`` and ``termplot`` stay out of this entirely.
_WP_NAME_RE = re.compile(r"^wp[-_]?(\d{4})(?:[-_.]|$)|^(\d{4})(?:[-_.]|$)", re.I)


class Claim(NamedTuple):
    wp: str  # four-digit WP number
    worktree: Path
    declared: str  # YYYY-MM-DD the claim was written
    by: str  # "worktree" (the create hook) or "session" (the claim verb)


class Holder(NamedTuple):
    """A worktree that is working a WP, and the live sessions inside it."""

    wp: str
    worktree: Path
    branch: Optional[str]  # None when the tree is on a detached HEAD
    source: str  # "claim", "branch" or "tree" — where the WP number came from
    sessions: tuple  # session_start.Session, live and in this tree
    claim: Optional[Claim] = None  # set only when source == "claim"

    @property
    def held(self) -> bool:
        return bool(self.sessions)

    @property
    def provenance(self) -> str:
        """Where the WP number came from, and for a claim, who said so and when.

        ``by`` and ``declared`` are written into every claim and this is what
        reads them.  A field nothing reads is a declared name with no writer's
        twin, and it rots the same way: the pair distinguishes the create hook's
        automatic claim from a session's correction, which ``source`` alone
        cannot, and that is exactly the case worth seeing in the table.
        """
        if self.claim is None:
            return f"from the {self.source}"
        return f"from the claim, by {self.claim.by} {self.claim.declared}"


def wp_from_name(name: str) -> Optional[str]:
    """The four-digit WP a worktree or branch name declares, if it declares one."""
    m = _WP_NAME_RE.match(name.strip())
    if not m:
        return None
    return m.group(1) or m.group(2)


def _git(root: Path, *args: str) -> Optional[str]:
    try:
        proc = subprocess.run(
            ["git", *args], cwd=root, capture_output=True, encoding="utf-8", errors="replace", timeout=10
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return proc.stdout.rstrip("\n") if proc.returncode == 0 else None


def claims_dir(root: Path) -> Optional[Path]:
    """``<git-common-dir>/wp-claims`` — the one directory every worktree shares."""
    common = _git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if not common:
        return None
    return Path(common) / CLAIM_DIR


def _claim_file(root: Path, worktree: Path) -> Optional[Path]:
    """One file per worktree, named for the tree it belongs to.

    Keyed by the *tree* rather than by the WP, for two reasons.  Pruning is then
    a question with an observable answer ("does this path exist?"), and two
    trees claiming one WP is the clash itself, which a WP-keyed store would
    overwrite into silence rather than report.

    The path's hash keeps the name unique — worktrees nest here, so
    ``wp1402-x/.claude/worktrees/wp1403-y`` and a sibling ``wp1403-y`` share a
    basename — and the basename is kept in front so the directory can be read.
    """
    d = claims_dir(root)
    if d is None:
        return None
    digest = hashlib.sha1(str(worktree.resolve()).encode()).hexdigest()[:12]
    return d / f"{worktree.name}-{digest}.json"


def read_claims(root: Path, prune: bool = True) -> dict[Path, Claim]:
    """Every claim whose worktree still exists, keyed by resolved tree path.

    Pruning on read is what keeps the ledger from ever describing a tree that
    is gone.  It is deliberately not conditional on a hook having run: the
    remove hook, a bare ``git worktree remove``, and a directory someone
    deleted by hand all end the same way.
    """
    d = claims_dir(root)
    if d is None or not d.is_dir():
        return {}
    claims: dict[Path, Claim] = {}
    for path in sorted(d.glob("*.json")):
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            tree = Path(raw["worktree"]).resolve()
            wp = str(raw["wp"])
        except (OSError, ValueError, KeyError, TypeError):
            if prune:
                path.unlink(missing_ok=True)  # unreadable is indistinguishable from absent
            continue
        if not tree.is_dir():
            if prune:
                path.unlink(missing_ok=True)
            continue
        claims[tree] = Claim(wp, tree, str(raw.get("declared", "")), str(raw.get("by", "")))
    return claims


def write_claim(root: Path, worktree: Path, wp: str, by: str = "session") -> Optional[Path]:
    """Declare that *worktree* is working *wp*, overriding what its name says."""
    path = _claim_file(root, worktree)
    if path is None:
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "wp": wp,
        "worktree": str(worktree.resolve()),
        "declared": date.today().isoformat(),
        "by": by,
    }
    # Per-writer temp name, so "two sessions may write at once" holds for the
    # one case it names: a shared ``.tmp`` would let two writers interleave into
    # one file and ``os.replace`` that.  Not globbed by ``read_claims``, which
    # takes ``*.json`` only, so a crash between the two lines leaves no claim.
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    # bytes keep LF on Windows; macOS's python3 is 3.9, without write_text(newline=)
    tmp.write_bytes((json.dumps(payload, indent=1) + "\n").encode("utf-8"))
    os.replace(tmp, path)
    return path


def release_claim(root: Path, worktree: Path) -> bool:
    """Drop *worktree*'s claim.  True when there was one to drop."""
    path = _claim_file(root, worktree)
    if path is None or not path.exists():
        return False
    path.unlink()
    return True


def worktree_branches(root: Path) -> dict[Path, Optional[str]]:
    """Every worktree of this repository, with the branch it has checked out.

    One ``git worktree list --porcelain`` call rather than a ``rev-parse`` per
    tree: this runs before every session.  Git's order is kept, main worktree
    first, because ``main_checkout`` reads it.
    """
    out = _git(root, "worktree", "list", "--porcelain") or ""
    trees: dict[Path, Optional[str]] = {}
    current: Optional[Path] = None
    for line in out.splitlines():
        if line.startswith("worktree "):
            current = Path(line[9:]).resolve()
            trees[current] = None
        elif line.startswith("branch ") and current is not None:
            trees[current] = line[7:].rsplit("/", 1)[-1]
    return trees or {root.resolve(): None}


def _sessions_in(tree: Path, trees: Iterable[Path], sessions, exclude: set) -> tuple:
    """The live sessions whose cwd belongs to *tree* rather than to a deeper one.

    The same containment rule ``session_start.sessions_sharing`` applies, and
    for the same reason: worktrees nest under one another here, so a cwd goes
    to the deepest registered tree that contains it.
    """
    resolved = list(trees)
    hits = []
    for s in sessions:
        if s.pid in exclude or s.cwd is None:
            continue
        try:
            cwd = Path(s.cwd).resolve()
        except OSError:
            continue
        owners = [r for r in resolved if cwd == r or r in cwd.parents]
        if owners and max(owners, key=lambda r: len(r.parts)) == tree:
            hits.append(s)
    return tuple(hits)


def occupancy(
    trees: dict[Path, Optional[str]],
    sessions,
    exclude: set,
    claims: Optional[dict[Path, Claim]] = None,
    main: Optional[Path] = None,
) -> list[Holder]:
    """Which WP each worktree is working, and who is live in it.

    Pure: the git call, the process scan and the claim read all happen in the
    caller, so this is driven straight from fixtures.

    The WP comes from the first source that names one: a **session's** claim,
    then the branch, then the create hook's claim, then the tree's own directory
    name.  Branch before tree name because a branch is what the session is
    committing to, and the tree it sits in may be one it resumed: measured
    2026-09-15, a session in ``wp1404-what-recording-every-fit-costs`` on branch
    ``wp1413-snapshot-cost`` was working 1413.

    **Only a session's claim outranks the branch.**  The claim
    ``worktree_create.py`` writes is the tree's own name read back, so ranking
    it with the session's would re-elevate the weakest source above the
    strongest and pin that measured tree to 1404 for ever — the exact case the
    ledger exists to get right.  It still beats the tree name, which is what it
    is for: a detached HEAD, or a branch renamed to something naming no WP.

    The main checkout is excluded whatever it is called.  It is read-only for a
    session (``worktree_only.py``), so it claims nothing, and on this repo it
    is called ``rietx`` and would name no WP anyway.
    """
    claims = claims or {}
    holders = []
    for tree, branch in trees.items():
        if main is not None and tree == main.resolve():
            continue
        declared = claims.get(tree)
        branch_wp = wp_from_name(branch) if branch else None
        if declared is not None and (declared.by == "session" or branch_wp is None):
            wp, source = declared.wp, "claim"
        elif branch_wp:
            wp, source, declared = branch_wp, "branch", None
        elif wp_from_name(tree.name):
            # Reached by a WP tree on a detached HEAD whose claim is gone, and
            # by one whose branch was renamed to something that names no WP.
            wp, source, declared = wp_from_name(tree.name), "tree", None
        else:
            continue
        holders.append(
            Holder(
                wp, tree, branch, source,
                _sessions_in(tree, trees, sessions, exclude), declared,
            )
        )
    return sorted(holders, key=lambda h: (h.wp, str(h.worktree)))


def held_elsewhere(holders: list[Holder], mine: Optional[Path]) -> list[Holder]:
    """The WPs a live session is working, in some tree other than *mine*."""
    mine = mine.resolve() if mine is not None else None
    return [h for h in holders if h.held and h.worktree != mine]


def clashes(holders: list[Holder]) -> list[str]:
    """Every WP that more than one live tree is working.  The thing itself."""
    seen: dict[str, int] = {}
    for h in holders:
        if h.held:
            seen[h.wp] = seen.get(h.wp, 0) + 1
    return sorted(wp for wp, n in seen.items() if n > 1)


CLOSED_GLYPHS = ("✅", "🛑")


def bears_on_a_clash(holders: list[Holder], glyphs: dict[str, Optional[str]]) -> list[Holder]:
    """The rows worth printing: everything held, plus dormant work still open.

    A **closed** WP whose tree was kept is dropped.  It is the commonest row by
    far on this repo — four of six trees on 2026-09-15 were finished work whose
    directory had simply not been removed — and it says nothing about who is
    working what.  Printing it would put the one line that matters fifth.
    """
    return [
        h for h in holders if h.held or glyphs.get(h.wp) not in CLOSED_GLYPHS
    ]


def where(holder: Holder, main: Optional[Path]) -> str:
    """The tree's path, relative to the main checkout when it is under it."""
    if main is not None:
        try:
            return str(holder.worktree.relative_to(main.resolve()))
        except ValueError:
            pass
    return str(holder.worktree)


def describe(holder: Holder, main: Optional[Path]) -> str:
    """One line naming who holds a WP, where, and for how long.

    A dormant tree reads "dormant", never "held by no session": the two states
    are the whole vocabulary and a line that says both at once is a lie an
    absent writer cannot be caught in (WP-1076's class).
    """
    who = ", ".join(f"pid {s.pid} up {s.age}" for s in holder.sessions)
    state = f"held by {who}" if who else "dormant"
    branch = f", branch {holder.branch}" if holder.branch else ""
    return (
        f"WP-{holder.wp} {state} in {where(holder, main)}{branch} "
        f"({holder.provenance})"
    )


# --------------------------------------------------------------------------
# The other half: a contributor, on another machine, whose work this repo can
# only see through GitHub.
#
# The local half above answers "which of *my* trees is on this WP", and that is
# all it can answer: a claim keyed on a live local process means nothing on
# someone else's laptop.  Measured 2026-09-15, the three open contributor PRs on
# this repo were `pr/skill-recipe-rows-7g`, `pr/cell-degenerate-guard` and
# `cw-neutron-seed` — every one on a **fork**, so absent from
# ``git ls-remote origin``, and not one naming a WP in its branch, title or body.
# Both halves of the local model are therefore blind to them by construction.
#
# What contributors do key on is **issues**: those PRs cite #287 and #283, and
# every WP file cites the issues it closes (the triage's own audit greps
# ``#N\b`` across ``docs/wp/``).  So the chain that reaches a contributor is
# PR → issue → WP, and it needs no new convention from anyone.  Issue
# *assignment* was measured and rejected: 0 of 78 open issues carried an
# assignee, so building on it would mean asking contributors to adopt a habit
# they do not have.
#
# **Reported, never refused, and never in the SessionStart hook.**  This tier
# needs the network and a ``gh`` login, while that hook must stay stdlib-only,
# offline-safe and fast (0.246 s).  "Is this WP taken?" is asked once, when
# picking, so it lives in ``/wp-start`` step 2.  And a WP citing an issue a PR
# addresses is *evidence of overlap*, not proof of a clash — #287 is cited by
# five WPs — so every line here says what it saw and lets the reader judge.


class PullRequest(NamedTuple):
    number: int
    title: str
    author: str
    branch: str
    updated: str  # YYYY-MM-DD
    draft: bool
    wps: tuple  # WPs this PR names outright: its title, else the WP files it edits, else its branch
    issues: tuple  # int numbers cited anywhere in the title or body (backlog.py's column)
    mentions: tuple  # WPs its body mentions; a reference, never a claim
    chain: tuple  # issues the overlap match follows (title's and closing); empty when wps is not
    fork: bool  # the head branch lives on someone else's repository


_ISSUE_RE = re.compile(r"#(\d{1,5})\b")
_WP_TEXT_RE = re.compile(r"\bWP-(\d{4})\b")
_WP_FILE_RE = re.compile(r"docs/wp/(\d{4})-")


def _gh(root: Path, *args: str, timeout: int = 20, partial: bool = False) -> Optional[str]:
    """``gh`` from the repo root, so it resolves this repository from the remote.

    ``None`` on every way it can decline — not installed, not logged in,
    offline, rate-limited, slow.  The caller turns that into a sentence rather
    than an empty table, because "no PRs" and "could not look" must not read
    alike.

    *partial* keeps stdout on a non-zero exit.  ``gh api graphql`` exits 1 when
    any one alias fails to resolve, and still prints the other aliases' data.
    """
    try:
        proc = subprocess.run(
            ["gh", *args], cwd=root, capture_output=True, encoding="utf-8", errors="replace", timeout=timeout
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return proc.stdout if proc.returncode == 0 or (partial and proc.stdout) else None


# ``gh pr list`` returns at most ``--limit`` rows and says nothing when it
# stops there, so a listing of exactly this many is read as possibly cut off
# (``listing_cut``), never as the whole backlog (WP-2312).  This listing's
# fields stay far under GitHub's 500 000-node query limit at gh's page of
# 100; ``commits`` is the field that would not (``/pr-review`` triage).
OPEN_PR_LIMIT = 200


def listing_cut(rows: Optional[list], limit: int = OPEN_PR_LIMIT) -> bool:
    """True when *rows* reached *limit*, so gh may have stopped before the end.

    A listing of exactly *limit* rows may also be the whole backlog; gh gives
    no way to tell the two apart, so the caller says "may be cut off".
    """
    return rows is not None and len(rows) >= limit


def pr_open_in(prs: Optional[list]):
    """A *pr_open* for ``ghost_live``: True, False, or None where the list cannot tell.

    A number missing from a cut list may be open past the cut, so it is
    unknown rather than closed; read as closed, it dropped a live claim.
    """
    if prs is None:
        return lambda n: None
    numbers = {p.number for p in prs}
    cut = listing_cut(prs)
    return lambda n: True if n in numbers else (None if cut else False)


def open_prs(root: Path) -> Optional[list[PullRequest]]:
    """Open pull requests, forks included, up to ``OPEN_PR_LIMIT``.  ``None`` when gh cannot answer.

    ``None`` rather than ``[]``, because "no PRs" and "could not look" are
    different answers and only the second should stop a session trusting the
    table.  Not installed, not logged in, offline and rate-limited all land
    here.  A list of ``OPEN_PR_LIMIT`` rows may be cut off: ``listing_cut``.
    """
    proc = _gh(
        root, "pr", "list", "--state", "open", "--limit", str(OPEN_PR_LIMIT), "--json",
        "number,title,body,author,headRefName,updatedAt,isDraft,files,"
        "closingIssuesReferences,isCrossRepository,url",
    )
    if proc is None:
        return None
    try:
        raw = json.loads(proc)
    except ValueError:
        return None
    # A number in a title may be a pull request: "#1140's follow-ups", "a
    # follow-up to #1257".  WP files cite PR numbers too, so following one
    # links the PR to every WP that ever named the earlier PR (WP-2046: #1257
    # reached five WPs, one of them real).  GitHub numbers issues and PRs in one
    # sequence, so only GitHub can say which is which.
    # Only a title naming no WP is read for its issues, so only its numbers are asked.
    titled = {int(n) for item in raw if not _WP_TEXT_RE.search(item.get("title", ""))
              for n in _ISSUE_RE.findall(item.get("title", ""))}
    pull_requests = {int(item["number"]) for item in raw}
    pull_requests |= _pull_requests_among(root, titled - pull_requests)
    prs = []
    for item in raw:
        title, body = item.get("title", ""), item.get("body") or ""
        files = [f.get("path", "") for f in item.get("files") or []]
        # The WPs the PR names outright: its title, else every WP file it
        # edits, else its branch.  The body is not among them.  A
        # contributor's body cites WPs in passing, and taking the first one as
        # the claim filed #941 (all of WP-1956) under WP-1325 (WP-2046).
        wps = list(dict.fromkeys(_WP_TEXT_RE.findall(title)))
        if not wps:
            wps = list(dict.fromkeys(m.group(1) for p in files if (m := _WP_FILE_RE.match(p))))
        # The branch last, and it is not redundant: a claim PR is opened before
        # its first commit exists on some flows, and `/wp-start` names every
        # branch after its WP, so `wp1414-slug` says which WP this is when the
        # title has not been written and no WP file has been touched yet.
        if not wps:
            from_branch = wp_from_name(item.get("headRefName", ""))
            wps = [from_branch] if from_branch else []
        # The issues the overlap match follows: the title's, and the ones
        # GitHub itself parsed from a closing keyword.  A body's other numbers
        # are context ("see #1153"), and following them gave #941 eighteen WPs.
        # A closing reference may name another repository's issue ("closes
        # owner/repo#5"), whose number means nothing here.
        here = (item.get("url") or "").rpartition("/pull/")[0]
        closing = {int(c["number"]) for c in item.get("closingIssuesReferences") or []
                   if c.get("number") is not None
                   and not (here and c.get("url") and c["url"].rpartition("/issues/")[0] != here)}
        # A PR that names its WP is linked to that WP alone, so it follows none.
        chain = set() if wps else {int(n) for n in _ISSUE_RE.findall(title)} - pull_requests | closing
        prs.append(
            PullRequest(
                number=int(item["number"]),
                title=title,
                author=(item.get("author") or {}).get("login", "?"),
                branch=item.get("headRefName", ""),
                updated=(item.get("updatedAt") or "")[:10],
                draft=bool(item.get("isDraft")),
                wps=tuple(wps),
                issues=tuple(sorted({int(n) for n in _ISSUE_RE.findall(f"{title}\n{body}")})),
                mentions=tuple(sorted(set(_WP_TEXT_RE.findall(body)) - set(wps))),
                chain=tuple(sorted(chain)),
                fork=bool(item.get("isCrossRepository")),
            )
        )
    return prs


def _pull_requests_among(root: Path, numbers: set) -> set:
    """Which of *numbers* are pull requests in this repository: one GraphQL call.

    Empty when ``gh`` cannot answer.  The numbers then stay in the issue chain,
    which costs extra rows and never a missing one.
    """
    if not numbers:
        return set()
    fields = " ".join(f"n{n}: issueOrPullRequest(number: {n}) {{ __typename }}" for n in sorted(numbers))
    query = f"query($owner: String!, $name: String!) {{ repository(owner: $owner, name: $name) {{ {fields} }} }}"
    # A number resolving to nothing (a discussion, a typo, #0) nulls its own
    # alias and fails the whole call; it must not void the other answers.
    proc = _gh(root, "api", "graphql", "-F", "owner={owner}", "-F", "name={repo}", "-f", f"query={query}",
               partial=True)
    try:
        found = json.loads(proc or "")["data"]["repository"]
        return {int(key[1:]) for key, kind in found.items()
                if (kind or {}).get("__typename") == "PullRequest"}
    except (ValueError, KeyError, TypeError, AttributeError):
        return set()


def wp_issue_citations(root: Path) -> dict[str, set]:
    """Each WP's cited issue numbers, read from ``docs/wp/NNNN-*.md``.

    The same ``#N`` grep the triage protocol already uses to audit its own
    citations, so a WP is reachable from an issue without anyone writing a
    second index that could drift.
    """
    out: dict[str, set] = {}
    for path in sorted((root / "docs" / "wp").glob("[0-9][0-9][0-9][0-9]-*.md")):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        out[path.name[:4]] = {int(n) for n in _ISSUE_RE.findall(text)}
    return out


class Overlap(NamedTuple):
    """An open PR that touches a WP, and how it was connected to it."""

    wp: str
    pr: PullRequest
    via: str  # "names it", or "mentions it" and/or "issue #N, ...", joined by " and "


def overlaps(
    prs: list[PullRequest], citations: dict[str, set], branch: Optional[str] = None
) -> list[Overlap]:
    """Which WPs the open pull requests touch, directly or through an issue.

    A PR that names a WP outright is linked to that WP alone, which keeps the
    table readable.  One that names none is linked to each WP its body mentions
    and to each WP citing an issue it follows; one row per WP, its reasons
    joined.

    *branch* is this tree's branch, and drops this session's own PR, which is
    otherwise the loudest row in the table and the least informative.  It is
    matched by head branch, never by WP: filtering by WP dropped every PR on
    the tree's WP, a contributor's included (WP-2046, #941).
    """
    found: list[Overlap] = []
    for pr in prs:
        if branch and pr.branch == branch and not pr.fork:
            continue
        if pr.wps:
            found.extend(Overlap(wp, pr, "names it") for wp in pr.wps)
            continue
        why: dict[str, list] = {wp: ["mentions it"] for wp in pr.mentions}
        for wp, cited in sorted(citations.items()):
            shared = sorted(cited & set(pr.chain))
            if shared:
                why.setdefault(wp, []).append("issue " + ", ".join(f"#{n}" for n in shared))
        found.extend(Overlap(wp, pr, " and ".join(vias)) for wp, vias in why.items())
    return sorted(found, key=lambda o: (o.wp, o.pr.number))


def by_pull_request(found: list[Overlap]) -> list[tuple]:
    """Regroup overlaps under their PR: ``(pr, [(wp, via), ...])``.

    Printed per WP, one broad issue repeats its PR once a WP: issue #287 is
    cited by five WP files, so PR #291 filled five of the eight rows in the
    first live run of this table.  Per PR the fan-out shows as a list, which is
    also what it is — a weaker signal than a PR that names one WP — and no
    threshold has to be invented to say so.
    """
    order: list = []
    seen: dict = {}
    for o in found:
        if o.pr.number not in seen:
            seen[o.pr.number] = (o.pr, [])
            order.append(o.pr.number)
        seen[o.pr.number][1].append((o.wp, o.via))
    return [seen[n] for n in order]


def describe_pull_request(pr: PullRequest, touched: list) -> str:
    draft = " (draft)" if pr.draft else ""
    vias = {via for _, via in touched}
    if len(vias) == 1:
        wps = ", ".join(f"WP-{wp}" for wp, _ in touched) + f" ({vias.pop()})"
    else:
        # Each WP keeps its own reason: one shared list cannot say which
        # mention or which issue led to which WP.
        wps = ", ".join(f"WP-{wp} ({via})" for wp, via in touched)
    return (
        f"PR #{pr.number}{draft} by {pr.author}, updated {pr.updated} — "
        f"{wps}\n    {pr.title[:88]}"
    )


# --------------------------------------------------------------------------
# The third source: a ghostshift runner, which has no session of its own.
#
# Ghostshift (claude-config's maintenance skill) runs WPs as background
# subagents.  Each sits in an Agent-isolation tree named ``agent-<id>``, but its
# process is the shift lead's, whose cwd is the main checkout.  So the local
# half above finds no session in a runner's tree and calls it dormant, and
# ``/wp-start`` offers dormant work to resume (WP-2077, measured 2026-11-02 on
# WP-1977 and WP-2067).
#
# The shift writes its own claims, as refs on origin: ``refs/ghostshift/claims/
# <item>``, each a parentless commit whose message is JSON {owner, item, taken,
# pr, at}.  Read here with git into the namespace ghostshift's ``claim.py``
# itself fetches into, never by importing that script: it lives outside this
# repository.  A claim is free once its PR has merged or closed, or with no PR
# 24 h after ``taken`` (``claim.py``'s rule, restated).  The fetch needs the
# network, so this source stays out of the SessionStart hook, like the PR half.

GHOST_NS = "refs/ghostshift/claims"
GHOST_STALE_SECONDS = 24 * 3600


class GhostClaim(NamedTuple):
    item: str  # wp-<N>, issue-<N>, pr-<N>, or a free-form name
    wp: Optional[str]  # the four-digit WP, when the item is one
    owner: str  # <machine id>-<account hash>
    taken: float  # epoch seconds of the owner's last take
    pr: Optional[int]


def fetch_ghost_claims(root: Path, remote: str = "origin") -> bool:
    """Refresh the local copy of origin's claims.  False when the fetch failed.

    ``--prune`` so a released claim leaves the local copy too.  A failure is not
    fatal: the local refs are as fresh as the last fetch on this clone, and
    ghostshift's own ``claim.py`` fetches before every take.
    """
    return _git(
        root, "fetch", "--quiet", "--prune", remote, f"+{GHOST_NS}/*:{GHOST_NS}/*"
    ) is not None


def read_ghost_claims(root: Path) -> list[GhostClaim]:
    """Every claim in this clone's copy of the namespace.  Local, no network."""
    out = _git(root, "for-each-ref", "--format=%(refname)%00%(contents)%00", GHOST_NS) or ""
    found = []
    for chunk in out.split("\0\n"):
        ref, _, body = chunk.partition("\0")
        if not ref.startswith(GHOST_NS + "/"):
            continue
        item = ref[len(GHOST_NS) + 1:]
        m = re.fullmatch(r"wp-(\d{4})", item)
        # A record this cannot read is skipped, never raised: the create hook
        # calls this, and a raise there refuses every WP tree.
        try:
            rec = json.loads(body.strip("\0\n"))
            pr = rec.get("pr")
            found.append(GhostClaim(
                item, m.group(1) if m else None, str(rec.get("owner", "?")),
                float(rec.get("taken") or 0), int(pr) if pr else None,
            ))
        except (ValueError, TypeError, AttributeError):
            continue
    return found


def ghost_live(claim: GhostClaim, pr_open, now: float) -> Optional[bool]:
    """Whether *claim* still holds its item.  ``None`` when that cannot be told.

    *pr_open* maps a PR number to True, False or None (gh could not answer).
    ``None`` is its own answer, as in the PR half: a claim whose PR state is
    unknown is neither reported free nor allowed to refuse a tree.
    """
    if claim.pr is not None:
        return pr_open(claim.pr)
    return now - claim.taken <= GHOST_STALE_SECONDS


def describe_ghost(claim: GhostClaim, now: float) -> str:
    age = max(0.0, now - claim.taken) / 3600
    pr = f", PR #{claim.pr}" if claim.pr is not None else ""
    return f"ghostshift {claim.owner} for {age:.1f} h{pr}"


def ghost_refusal(root: Path, wp: str) -> str:
    """The create hook's refusal for a WP a live ghostshift claim holds, or "".

    Fetches first, so the answer is origin's.  Pays one ``gh`` call, only when a
    claim on *wp* exists and names a PR.  Refuses only on a claim known to be
    live: an unknown PR state passes, because a refusal that fires whenever gh is
    offline would teach the reader to clear it unread.
    """
    fetch_ghost_claims(root)
    claim = next((c for c in read_ghost_claims(root) if c.wp == wp), None)
    if claim is None:
        return ""

    def pr_open(n: int) -> Optional[bool]:
        state = _gh(root, "pr", "view", str(n), "--json", "state", "-q", ".state")
        return None if state is None else state.strip() == "OPEN"

    now = time.time()
    if not ghost_live(claim, pr_open, now):
        return ""
    return (
        f"WP-{wp} is claimed by a ghostshift runner: {describe_ghost(claim, now)}.\n"
        "A runner has no session in its agent-<id> tree, so the process scan finds\n"
        "nobody there; the claim on origin is what says it is live. Pick another\n"
        "WP. The claim frees itself once its PR merges or closes, or 24 h after its\n"
        "last take when it names no PR. Its owner releases it sooner with\n"
        f"  python3 ~/Code/claude-config/skills/ghostshift/bin/claim.py release {claim.item}\n"
        "and a claim whose shift has gone is dropped by hand with\n"
        f"  git push origin :{GHOST_NS}/{claim.item}"
    )


# --------------------------------------------------------------------------
# CLI — ``/wp-start`` step 2 reads ``status``; the other two verbs are the
# override the refusal in ``worktree_create.py`` names.


def sibling(name: str):
    """A sibling hook module, imported by path so this works however it is run.

    Appended rather than inserted, and only once: these are loose scripts on a
    directory that is not a package, so putting it *first* would let a file here
    shadow a stdlib module, and inserting per call would grow ``sys.path``
    without bound.
    """
    if _HERE not in sys.path:
        sys.path.append(_HERE)
    return importlib.import_module(name)


def main_checkout(trees: dict[Path, Optional[str]]) -> Optional[Path]:
    """The main worktree, which ``git worktree list`` always prints first.

    Git's own ordering rather than the shallowest path: a worktree made outside
    ``.claude/worktrees`` can sit *above* the checkout it belongs to
    (``/tmp/wp1500-x`` against ``/Users/yue/Code/rietx``), and the shallowest
    rule would then call that tree the main checkout — excluding the one tree
    the scan was asked about.  ``worktree_branches`` keeps git's order.
    """
    return next(iter(trees), None)


def glyphs_for(root: Path, holders: list[Holder]) -> dict[str, Optional[str]]:
    """Each held WP's Status glyph, read from *this* tree's ``docs/wp/``.

    This tree and not the claiming one: a tree on an old branch may not have
    the WP file at all, and the question being asked is whether the WP is still
    open on the trunk this session will branch from.
    """
    state = sibling("session_start")
    return {h.wp: state.wp_file_state(root, h.wp)[1] for h in holders}


# The slow suite reaches main only after a merge (``slow-due.yml``, WP-2413),
# and GitHub mails nobody about a run a workflow started.  So the command every
# session opens with says when it is red.  The prefix of its job name in
# ``nightly.yml``; the other jobs of that workflow are not read here.
SLOW_JOB = "full suite"
SLOW_RUNS = 6


def slow_suite(root: Path) -> Optional[tuple]:
    """``(conclusion, sha, started, url, cut)`` of main's newest finished slow run.

    A run still going, cancelled or without the job gave no verdict, so the
    one before it is read.  ``("none", ...)`` where the last ``SLOW_RUNS`` hold
    no verdict, and ``None`` where gh could not answer.  *cut* lists the newer
    runs whose slow job was cancelled: GitHub ends a job past its time limit
    that way, so a merge that hangs a test shows only there.
    """
    cut: list[str] = []
    raw = _gh(root, "run", "list", "--workflow", "nightly.yml", "--branch", "main",
              "--limit", str(SLOW_RUNS), "--json", "databaseId,headSha,createdAt,url")
    try:
        for run in json.loads(raw or ""):
            jobs = json.loads(_gh(root, "run", "view", str(run["databaseId"]), "--json", "jobs") or "")
            for job in jobs["jobs"]:
                if not job["name"].startswith(SLOW_JOB):
                    continue
                if job["conclusion"] in ("success", "failure"):
                    return job["conclusion"], run["headSha"][:9], run["createdAt"], run["url"], cut
                if job["conclusion"] in ("cancelled", "timed_out"):
                    cut.append(run["url"])
    except (ValueError, KeyError, TypeError):
        return None
    return "none", "", "", "", cut


def describe_slow(found: Optional[tuple]) -> str:
    if found is None:
        return "  gh could not say"
    conclusion, sha, started, url, cut = found
    newer = (f"\n  ⚠ {len(cut)} newer run(s) cancelled, by hand or at the time limit (a hung test?): {cut[0]}"
             if cut else "")
    if conclusion == "none":
        return f"  ⚠ no verdict in the last {SLOW_RUNS} runs of nightly.yml{newer}"
    if conclusion == "success":
        return f"  green at {sha}, started {started}{newer}"
    return (f"  ⚠ RED at {sha}, started {started}: {url}\n"
            f"  Read its log. Tell the user, unless an open WP or PR already names the test.{newer}")


def _status(root: Path, here: Path, wp: Optional[str] = None) -> int:
    trees = worktree_branches(root)
    main = main_checkout(trees)
    # No exclusion: ``status`` is asked *for* the full picture, and this
    # session's own row is the one marked, never the one hidden.
    scan = sibling("session_start").live_sessions()
    holders = occupancy(trees, scan or [], set(), read_claims(root), main)
    here = here.resolve()
    mine = next((h.wp for h in holders if h.worktree == here), None)
    # Both network reads first: a ghostshift claim naming a PR is live only
    # while that PR is open, and the local table needs the answer.  Side by
    # side, so the fetch (0.54-0.64 s) hides behind gh's slower list.
    with ThreadPoolExecutor(2) as pool:
        fetch = pool.submit(fetch_ghost_claims, root)
        slow = pool.submit(slow_suite, root)
        prs = open_prs(root)
        fetched = fetch.result()
        slow_found = slow.result()
    pr_open = pr_open_in(prs)
    now = time.time()
    ghosts = []
    for c in read_ghost_claims(root):
        if c.wp is None:
            continue
        live = ghost_live(c, pr_open, now)
        if live is not False:
            ghosts.append((c, live))
    # Every claim marks the table, which ``status NNNN`` still prints whole;
    # the WP argument narrows only the list below it.
    ghost_held = {c.wp: c for c, live in ghosts if live}
    if wp is not None:
        ghosts = [(c, live) for c, live in ghosts if c.wp == wp]

    shown = bears_on_a_clash(holders, glyphs_for(root, holders))
    rows = [h for h in holders if h in shown or h.wp in ghost_held]
    print("This machine's worktrees:")
    if not rows:
        print("  none is working an open WP")
    for h in rows:
        mark = "→" if h.worktree == here else " "
        who = ", ".join(f"pid {s.pid} up {s.age}" for s in h.sessions)
        if h.held:
            state = f"held by {who}"
        elif h.wp in ghost_held:
            state = f"held by ghostshift {ghost_held[h.wp].owner}"
        else:
            # Dormant is a measurement: a scan that placed every session and found nobody here.
            state = sibling("session_start").unmeasured(scan) or "dormant"
        branch = h.branch or "detached"
        print(f"{mark} WP-{h.wp}  {state}  in {where(h, main)} ({branch}, {h.provenance})")
    for clash in clashes(holders):
        print(f"⚠ WP-{clash} is live in more than one tree — that is the clash")
    for clash in sorted({h.wp for h in holders if h.held} & set(ghost_held)):
        print(f"⚠ WP-{clash} is held here and by a ghostshift runner — that is the clash")

    # A runner on any machine, which only the shift's own claims can show.
    print("\nGhostshift claims on origin (runners, any machine):")
    if not fetched:
        print("  could not fetch them; this is the clone's copy from its last fetch")
    if not ghosts:
        print("  none holds " + (f"WP-{wp}" if wp else "a WP"))
    for c, live in ghosts:
        own = (
            "  (this tree's WP: a runner's own claim; anyone else's session clashes)"
            if c.wp == mine else ""
        )
        if live:
            print(f"⚠ WP-{c.wp} held by {describe_ghost(c, now)}{own}")
        else:
            print(f"? WP-{c.wp} claimed by {describe_ghost(c, now)}, PR state unknown{own}")

    print("\nSlow suite on main:")
    print(describe_slow(slow_found))

    # The other machines, which this repo can only see through GitHub.  The
    # tree's own PR is told apart by its branch, in full: ``worktree_branches``
    # keeps only the last path segment, and a branch may hold a slash.
    branch = _git(here, "symbolic-ref", "--short", "-q", "HEAD")
    print("\nOpen pull requests, including contributors' forks:")
    if prs is None:
        print("  gh could not answer (offline, not installed, or not logged in)")
        print("  — the table above is this machine only, so ask before starting")
        return 0
    if listing_cut(prs):
        print(f"  ⚠ gh returned its limit of {OPEN_PR_LIMIT} open PRs, so the list may be cut off:")
        print("    a PR past it is not checked below, and a claim naming one reads as state unknown")
    found = overlaps(prs, wp_issue_citations(root), branch)
    if wp is not None:
        found = [o for o in found if o.wp == wp]
    scope = f" touching WP-{wp}" if wp else " touching a WP"
    if not found:
        count = f"{len(prs)}+" if listing_cut(prs) else str(len(prs))
        print(f"  {count} open, none{scope} other than this session's")
        return 0
    for pr, touched in by_pull_request(found):
        print(f"⚠ {describe_pull_request(pr, touched)}")
    print(
        "  An issue link is evidence of overlap, not proof of a clash: one issue\n"
        "  can be cited by several WPs. Read the PR before picking one of these."
    )
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("verb", choices=("status", "claim", "release"))
    ap.add_argument(
        "wp", nargs="?",
        help="four-digit WP number: required by `claim`, narrows `status` to one WP",
    )
    ap.add_argument(
        "--worktree", type=Path, default=None, help="the tree to act on (default: this one)"
    )
    args = ap.parse_args(argv)

    root = _git(Path.cwd(), "rev-parse", "--show-toplevel")
    if root is None:
        print("wp_claim: not inside a git repository", file=sys.stderr)
        return 1
    here = (args.worktree or Path(root)).resolve()

    if args.verb == "status":
        return _status(Path(root), here, args.wp)
    if args.verb == "claim":
        if not (args.wp and args.wp.isdigit() and len(args.wp) == 4):
            print("wp_claim: claim needs a four-digit WP number", file=sys.stderr)
            return 1
        path = write_claim(Path(root), here, args.wp, by="session")
        print(f"WP-{args.wp} claimed for {here}" + ("" if path else " (no claim store)"))
        return 0
    dropped = release_claim(Path(root), here)
    print(f"{'released' if dropped else 'no claim to release for'} {here}")
    return 0


if __name__ == "__main__":
    # A Windows pipe is cp1252, and these hooks print ⚠ and em dashes (WP-2385).
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8", errors="backslashreplace")
    sys.exit(main())
