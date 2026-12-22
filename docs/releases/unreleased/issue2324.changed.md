- **`structure_from_cif` reads a CIF's items under their DDLm names as well as
  their DDL1 ones** (#2324, WP-1933). A file that stated its operator loop
  (`_space_group_symop.operation_xyz`), Hall symbol (`_space_group.name_Hall`),
  cell (`_cell.length_a` …), H-M symbol or atom sites (`_atom_site.label` …)
  only under the core dictionary's dotted names lost them without a word:
  origin-1 diamond read in origin 2 with twice the atoms, a dotted cell as a
  1 Å cube, dotted sites as "no atom sites found". Each now reads as its DDL1
  alias does. A file that states one item under both names with different
  values is refused, naming both tags; a null (`?` or `.`) beside a value is not
  a second value.
