- A CIF's `_atom_site_site_symmetry_multiplicity` is read. rietx writes that column and read only its deprecated
  name, `_atom_site_symmetry_multiplicity`. A part-occupied site printed to three decimals could then read back with
  two or three times its atoms. It is now put on the special position the file states, and
  `SITE_SNAPPED_TO_SPECIAL_POSITION` says so where the move is more than the file's rounding. A file whose
  coordinates cannot reach the number reports `CIF_SITE_MULTIPLICITY_DISAGREES`. A magnetic CIF is read as before.
