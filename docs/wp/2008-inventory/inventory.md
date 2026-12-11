# WP-2008 inventory: every hand-written skill row sorted into the four kinds

Task 2 of [WP-2008](../2008-the-skill-read-against-the-table.md). Taken on 2026-12-11 at
`f7fb36bd7`, after the two cuts of 2026-12-09 and 2026-12-10. The generated `api*.md`
indexes are kind (a) by construction and are left out.

## Files

- `rows.py` splits the 18 hand-written files into rows. A row is a table body row, a list
  item, or a paragraph. A fenced code block joins the row before it. Headings and each
  reference's load line and provenance line are not rows.
- `inventory.tsv` has one line per row: file, start line, words, kind, `ref`, note, and
  the row's first 90 characters. Line numbers hold for `f7fb36bd7` only. The opening text
  finds a row after an edit.

## The kinds

The WP's four kinds, with kind (c) split in two:

- **a**: API or feedback vocabulary, routing rows included. `ref` names the call, field or
  code. A note `generated?` marks a row that may restate `help.py` or a diagnostic's own
  text.
- **b**: a trap, exception or practice whose source outside rietx's runs is named in the
  row. `ref` is that source.
- **c-src**: a row that would be kind (b) if it named its source. One plainly exists. `ref`
  is the candidate. The WP counts these as kind (c) until the source is written in.
- **c**: a heuristic resting on rietx's own runs or judgement. `ref` is the audit-table row
  it rests on, with its tier, or `none`.
- **d**: a verdict restated. `ref` is the code or field where the package states the
  number.

A row mixing kinds takes the kind of most of its words. The note names the other.

## Counts

Words, with rows in parentheses.

| file | a | b | c-src | c | d | total |
|---|---:|---:|---:|---:|---:|---:|
| `SKILL.md` | 1043 (50) | 229 (9) | 324 (9) | 165 (5) | 510 (15) | 2271 (88) |
| `abstention.md` | 566 (6) | 34 (1) | 0 (0) | 505 (4) | 3087 (36) | 4192 (47) |
| `batch-operating.md` | 209 (3) | 0 (0) | 156 (2) | 420 (3) | 0 (0) | 785 (8) |
| `batch.md` | 57 (1) | 71 (1) | 283 (8) | 359 (4) | 259 (2) | 1029 (16) |
| `diagnostics-gsas.md` | 3014 (46) | 122 (2) | 0 (0) | 64 (1) | 0 (0) | 3200 (49) |
| `diagnostics-indexing.md` | 2136 (29) | 227 (3) | 199 (3) | 857 (10) | 1202 (34) | 4621 (79) |
| `diagnostics-projects.md` | 2307 (27) | 476 (7) | 0 (0) | 296 (4) | 30 (1) | 3109 (39) |
| `diagnostics-reading.md` | 3029 (41) | 74 (1) | 0 (0) | 307 (2) | 57 (1) | 3467 (45) |
| `diagnostics.md` | 2891 (38) | 385 (6) | 184 (4) | 480 (5) | 1293 (28) | 5233 (81) |
| `history.md` | 645 (12) | 0 (0) | 0 (0) | 91 (2) | 268 (3) | 1004 (17) |
| `judging.md` | 832 (16) | 572 (10) | 178 (3) | 96 (2) | 385 (4) | 2063 (35) |
| `magnetic.md` | 3851 (59) | 350 (5) | 194 (4) | 340 (4) | 308 (4) | 5043 (76) |
| `neutron.md` | 106 (3) | 0 (0) | 84 (1) | 33 (1) | 89 (3) | 312 (8) |
| `numbers.md` | 466 (10) | 225 (1) | 35 (1) | 157 (2) | 44 (1) | 927 (15) |
| `series.md` | 2441 (35) | 47 (1) | 161 (3) | 242 (4) | 0 (0) | 2891 (43) |
| `surprises.md` | 455 (10) | 466 (7) | 0 (0) | 230 (4) | 46 (1) | 1197 (22) |
| `tof.md` | 722 (9) | 51 (1) | 0 (0) | 0 (0) | 0 (0) | 773 (10) |
| `watching.md` | 1094 (18) | 0 (0) | 0 (0) | 629 (12) | 0 (0) | 1723 (30) |
| **all** | 25864 (413) | 3329 (55) | 1798 (38) | 5271 (69) | 7578 (133) | 43840 (708) |

Kind (a) is 59 % of the words. Kinds (c) and (c-src) together are 16 %, and kind (d) is
17 %. Kind (d) sits mostly in code tables: 3 087 of `abstention.md`'s 4 192 words, and
about a quarter of `diagnostics.md` and `diagnostics-indexing.md`. Kind (c) sits mostly in
`watching.md` (629 words in 12 rows) and `diagnostics-indexing.md` (857 in 10).

## How it was sorted, and how far to trust it

Four Sonnet agents sorted the rows from their text, one batch of files each, under the
WP's definitions. They ran nothing and read the audit table (`src/rietx/_audit.py`) to
fill `ref` for kind (c). The session read 14 rows drawn at random and moved none. That
sample is too small to bound the error rate. A row's kind is a judgement, so a cut rests
on the row as read at the time of the cut, with this table as the starting list.

## Not settled here

- Whether a kind (d) row in a code table goes, or stays as a pointer to the field. That is
  the eval round's question (task 1).
- `magnetic.md` is Mike's to rule on.
- `diagnostics.md` has had no trim pass. A trim waits on Yue's yes.
