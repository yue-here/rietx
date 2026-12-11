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
  row, or a physics or arithmetic identity the row states. `ref` is that source. The
  review found 31 of the 55 name no source in their text: the sorter took it from the
  row's subject. The source test counts those rows as unsourced, so they are kind (c-src)
  until a source is written in.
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
| `SKILL.md` | 1018 (50) | 229 (9) | 324 (9) | 165 (5) | 510 (15) | 2246 (88) |
| `abstention.md` | 554 (6) | 34 (1) | 0 (0) | 505 (4) | 3087 (36) | 4180 (47) |
| `batch-operating.md` | 194 (3) | 0 (0) | 146 (2) | 392 (3) | 0 (0) | 732 (8) |
| `batch.md` | 53 (1) | 66 (1) | 267 (8) | 337 (4) | 242 (2) | 965 (16) |
| `diagnostics-gsas.md` | 2987 (46) | 122 (2) | 0 (0) | 64 (1) | 0 (0) | 3173 (49) |
| `diagnostics-indexing.md` | 1974 (29) | 213 (3) | 185 (3) | 808 (10) | 1198 (34) | 4378 (79) |
| `diagnostics-projects.md` | 2265 (27) | 476 (7) | 0 (0) | 296 (4) | 30 (1) | 3067 (39) |
| `diagnostics-reading.md` | 3017 (41) | 74 (1) | 0 (0) | 307 (2) | 57 (1) | 3455 (45) |
| `diagnostics.md` | 2853 (38) | 385 (6) | 184 (4) | 472 (5) | 1293 (28) | 5187 (81) |
| `history.md` | 589 (12) | 0 (0) | 0 (0) | 85 (2) | 248 (3) | 922 (17) |
| `judging.md` | 775 (16) | 547 (10) | 172 (3) | 90 (2) | 360 (4) | 1944 (35) |
| `magnetic.md` | 3847 (59) | 350 (5) | 194 (4) | 340 (4) | 308 (4) | 5039 (76) |
| `neutron.md` | 97 (3) | 0 (0) | 84 (1) | 31 (1) | 89 (3) | 301 (8) |
| `numbers.md` | 430 (10) | 210 (1) | 33 (1) | 146 (2) | 40 (1) | 859 (15) |
| `series.md` | 2284 (35) | 44 (1) | 150 (3) | 226 (4) | 0 (0) | 2704 (43) |
| `surprises.md` | 423 (10) | 433 (7) | 0 (0) | 214 (4) | 43 (1) | 1113 (22) |
| `tof.md` | 722 (9) | 51 (1) | 0 (0) | 0 (0) | 0 (0) | 773 (10) |
| `watching.md` | 1025 (18) | 0 (0) | 0 (0) | 588 (12) | 0 (0) | 1613 (30) |
| **all** | 25107 (413) | 3234 (55) | 1739 (38) | 5066 (69) | 7505 (133) | 42651 (708) |

Kind (a) is 59 % of the words. Kinds (c) and (c-src) together are 16 %, and kind (d) is
18 %. Kind (d) sits mostly in code tables: 3 087 of `abstention.md`'s 4 180 words, and
about a quarter of `diagnostics.md` and `diagnostics-indexing.md`. Kind (c) sits mostly in
`watching.md` (588 words in 12 rows) and `diagnostics-indexing.md` (808 in 10).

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
