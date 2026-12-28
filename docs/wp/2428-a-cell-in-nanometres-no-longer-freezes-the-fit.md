# WP-2428 — A cell typed in nanometres no longer freezes the fit

Milestone: unscheduled · Status: 🔄 2026-12-28
Track: What fires, and what stays silent
Depends on: —
Priority: P2 2026-12-28 — a fit that never returns on an ordinary typing slip, and no workaround until the slip is seen

## Goal

A fit, a geometry table or a structure figure returns in seconds however many atoms the cell packs
together, and its result says what it left out. Every table a real structure gives stays as it was.

## Context

Found by the shift's triage agent on main `9d93fe024a`. Rock salt with a = 0.42 Å was not done
after 50 s, in `model/geometry._torsion_chains`. The table a Rietveld fit closes with lists each
atom's bonds, the angles between them and the chains of four bonded atoms. Their numbers grow as
the first, second and third power of the atom density. A cell typed in nanometres has 1000 times
the density.

| rock salt, a (Å) | bonds | angles | chains |
|---|---|---|---|
| 5.64 | 12 | 30 | 150 |
| 1.5 | 310 | 25 391 | 8.2 × 10⁶ |
| 0.9 | 1 684 | 733 722 | 1.3 × 10⁹ |
| 0.564 | 6 844 | 1.2 × 10⁷ | 8.5 × 10¹⁰ |

- **The class.** Growth faster than the density itself sits in two places: this table, and the
  structure figure's coordination polyhedra, whose screen compares every pair of a centre's
  possible ligands. It took 11 s a picture at 0.564 Å and filled 6 GB at 0.42 Å. Contacts,
  `anti_bump_restraints`, `solve.chemistry.contacts` and the figure's bonds grow as the density.
  They took 0.02 to 10 s down to 0.3 Å, and they are unchanged.
- **The tier.** `_ROOM_BONDS_PER_ATOM` is tier 1, report scope, beside the table's three caps.
  Rule 1's first kind: no refiner wants 10¹⁰ rows. It judges nothing about the cell.
- No open WP owned it. 1815 (torsions) and 2347 (the scaling audit) are closed. 1335 is about the
  report's cost on a large cell.
- Practice: [practice.md](../practice.md) § A geometry table on a cell far too small.

## Non-goals

- A warning that a cell looks wrong. See *Decisions*.
- A fence on small cells. Every cell that fits today still fits.
- The restraint builder's row count. The caller asks for those rows, and they grow as the density.
- The figure under 0.1 Å. No cell typed in nanometres is that small.

## Tasks

- [x] The table counts before it lists, and leaves out what is past its room, with the count in
      `GeometryTable.notes`.
- [x] The structure figure bounds its ligand screen and says so in `note`.
- [x] Tests, the audit row, the manual, the practice survey.
- [x] Skill: none. The note is the package's own output and names what was left out.

## Decisions

DECISIONS

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_geometry_table.py tests/test_geometry_torsions.py tests/test_structure3d.py tests/test_solve_chemistry.py tests/test_audit_table.py -n auto --dist loadgroup
.venv/bin/python -m ruff check src tests examples
```

A cell in nanometres fits in about the time its right cell does, and the table of every CIF in
`tests/data` is byte for byte the one main gives.

## References

- SHELXL's `CONN` and CrysFML's `Allocate_Coordination_Type`, as read in `docs/practice.md`.

## Handover log

- **2026-12-28** — created from the shift's triage note, checked against main `9d93fe024a`.
