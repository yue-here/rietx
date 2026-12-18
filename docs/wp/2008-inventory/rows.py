"""Split the hand-written skill files into rows for the WP-2008 inventory.

    python docs/wp/2008-inventory/rows.py .    # from the repository root

A row is: a table body row; a list item (with its continuation lines); a
paragraph; a fenced code block joins the row before it.  Headings, table
header/separator lines and the reference header (H1, load line, provenance)
are not rows.  Prints TSV: file, line, words, text (newlines as ' / ').
"""
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
SK = ROOT / "docs/skill/rietx"
files = [SK / "SKILL.md"] + sorted(p for p in (SK / "references").glob("*.md")
                                    if not p.name.startswith("api"))

def units(path):
    lines = path.read_text(encoding="utf-8").split("\n")
    i = 0
    if path.name == "SKILL.md" and lines[0] == "---":
        i = lines.index("---", 1) + 1
    out = []          # [start_line, [lines]]
    cur = None
    in_code = False
    def close():
        nonlocal cur
        if cur:
            out.append(cur)
        cur = None
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if s.startswith("```"):
            if cur is None and out:
                cur = out.pop()
            elif cur is None:
                cur = [i + 1, []]
            cur[1].append(ln)
            in_code = not in_code
            i += 1
            continue
        if in_code:
            cur[1].append(ln)
            i += 1
            continue
        if not s:
            close(); i += 1; continue
        if s.startswith("#"):
            close(); i += 1; continue
        if s.startswith("|"):
            close()
            if re.match(r"^\|[\s:|-]+\|?$", s):
                i += 1; continue
            # header row: next line is separator
            if i + 1 < len(lines) and re.match(r"^\|[\s:|-]+\|?$", lines[i + 1].strip()):
                i += 1; continue
            out.append([i + 1, [ln]]); i += 1; continue
        if re.match(r"^\s{0,3}([-*]|\d+\.)\s", ln):
            close(); cur = [i + 1, [ln]]; i += 1; continue
        if cur is None:
            cur = [i + 1, [ln]]
        else:
            cur[1].append(ln)
        i += 1
    close()
    rows = []
    for start, ls in out:
        kept = [x.strip() for x in ls if x.strip()]
        # count before joining: each " / " separator would count as a word
        rows.append((start, len(" ".join(kept).split()), " / ".join(kept)))
    if path.parent.name == "references":
        # drop the load line and provenance paragraph (first two paragraphs)
        rows = [r for r in rows if not (r[2].startswith("Load it ") or
                r[2].startswith("*A reference file of the `rietx` skill."))]
    return rows

if __name__ == "__main__":
    for f in files:
        for start, w, text in units(f):
            print(f"{f.relative_to(SK)}\t{start}\t{w}\t{text}")
