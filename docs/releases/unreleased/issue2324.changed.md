- **`structure_from_cif` reads a CIF's items under their DDLm names as well as
  their DDL1 ones** (#2324, WP-1933). A file that stated its operator loop
  (`_space_group_symop.operation_xyz`), Hall symbol (`_space_group.name_Hall`),
  cell (`_cell.length_a` …), H-M symbol or atom sites (`_atom_site.label` …)
  only under the core dictionary's dotted names lost them without a word:
  origin-1 diamond read in origin 2 with twice the atoms, a dotted cell as a
  1 Å cube, dotted sites as "no atom sites found". Each now reads as its DDL1
  alias does. A file that states one item under both names is read where the two
  mean one value, however each is typed: operators in any order, `P4(2)/mnm` and
  `P 42/m n m`, `5.43` and `5.430(1)`. The one that says more is taken, so
  `F d -3 m` beside `F d -3 m:1` reads in origin 1. Values that differ are
  refused, naming both tags; a null (`?` or `.`) beside a value is not a second
  value. Two space-group symbols that contradict each other, one of them dotted,
  are refused only where no operators and no Hall symbol settle the setting.
  Where they do, the file reads in the setting they state, and an operator loop
  is held to the symbol that agrees with it. Sites split over two loops, one
  under each kind of name, are joined by label.
