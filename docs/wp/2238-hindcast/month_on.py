"""Count dated rulings and settlements in the records, week by week (WP-2238, 2026-12-25).

    python docs/wp/2238-hindcast/month_on.py [REV]

An *occasion* is one record (a WP file or a milestone) that dates a ruling of the
maintainer's to one day. A *settlement* is one record carrying a dated "settled by Claude".
Each week is read from main's tree as it stood 5 days after the week ended, so an old week
gains nothing from later citations. The last week is read from REV and is incomplete.
WP-2238, docs/rulings.md and docs/practice.md are left out, since they quote other records.
"""

import datetime as dt
import io
import re
import subprocess
import sys
import tarfile

REV = sys.argv[1] if len(sys.argv) > 1 else "origin/main"
DATE = r"2026-1[0-2]-\d\d"
HIM = r"(?:Yue|the maintainer|maintainer)"
VERB = (
    r"(?:ruled|answered|approved|declined|chose|decided|picked|confirmed|reversed|said"
    r"|asked for|delegated)"
)
RULING = re.compile(
    rf"(?:{VERB}\b[^.;|]{{0,40}}?(?P<a>{DATE}))"
    rf"|(?:(?P<b>{DATE})[^.;|]{{0,25}}?\b{VERB}\b)"
    rf"|(?:{HIM},? (?:on )?(?P<c>{DATE}))",
    re.I,
)
SETTLED = re.compile(r"settled by claude", re.I)
SKIP = {"docs/rulings.md", "docs/practice.md"}


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], capture_output=True, check=True).stdout


def count(tree: str, start: dt.date, end: dt.date) -> tuple[int, int, int]:
    inside = lambda d: start.isoformat() <= d < end.isoformat()  # noqa: E731
    ruled, settled, marks = set(), set(), 0
    archive = tarfile.open(fileobj=io.BytesIO(git("archive", tree, "docs")))
    for member in archive.getmembers():
        name = member.name
        if not name.endswith(".md") or "_generated" in name or name in SKIP:
            continue
        wp = re.match(r"docs/wp/(\d{4})", name)
        key = wp.group(1) if wp else name
        if key == "2238":
            continue
        text = archive.extractfile(member).read().decode("utf-8", "replace")
        flat = re.sub(r"\s+", " ", text)
        for m in RULING.finditer(flat):
            day = next(g for g in m.group("a", "b", "c") if g)
            near = flat[max(0, m.start() - 25) : m.end() + 15]
            wide = flat[max(0, m.start() - 50) : m.end() + 40]
            if not inside(day) or "Claude" in m.group(0) or re.search("Mike|mustache", near):
                continue
            if re.search(rf"\b{HIM}\b", wide, re.I):
                ruled.add((key, day))
        lines, entry = text.split("\n"), None
        for i, line in enumerate(lines):
            head = re.match(rf"- \*\*({DATE})", line)
            entry = head.group(1) if head else entry
            for m in SETTLED.finditer(line):
                after = (line[m.end() :] + " " + "".join(lines[i + 1 : i + 2]))[:45]
                stated = re.search(DATE, after)
                day = stated.group(0) if stated else entry
                if day and inside(day):
                    settled.add((key, day))
                    marks += 1
    return len(ruled), len(settled), marks


print("week from   ruled  settled  settled marks  merges")
for week in range(8):
    start = dt.date(2026, 11, 1) + dt.timedelta(7 * week)
    end = start + dt.timedelta(7)
    before = f"--before={end + dt.timedelta(5)} 00:00Z"
    tree = git("rev-list", "-1", "--first-parent", before, REV).decode().strip()
    span = (f"--since={start} 00:00Z", f"--before={end} 00:00Z")
    merges = git("rev-list", "--count", "--first-parent", "--merges", *span, REV).decode().strip()
    ruled, settled, marks = count(tree, start, end)
    print(f"{start}  {ruled:5}  {settled:7}  {marks:13}  {merges:>6}")
