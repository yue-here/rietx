- **A `.pks` or `.udi` file that opens as a scan says when it looks like a peak list** (WP-2006).
  Those suffixes name peak lists, and a file of eight or more bare number rows under one opens as a scan.
  Where its steps are uneven, the read now warns `PATTERN_MAY_BE_PEAK_LIST`. The numbers read are the same.
- **`CIF_SITE_MULTIPLICITY_DISAGREES` no longer fires on a column of site-symmetry orders** (WP-2006).
  SHELXL-97 wrote 1 for a general position under `_atom_site_symmetry_multiplicity`, and the order for a special one.
  A file whose stated numbers are all that is read as before, without the warning.
  On 1789 files drawn at random from the Crystallography Open Database the warning went from 361 files to 21.
- **Two copies of a site whose occupancies differ by 0.01 are read as one** (WP-2006).
  Two copies stating occupancies 1.00 and 0.99 were refused on the last bits of their difference. The copy is now dropped with `CIF_SITE_LISTED_TWICE`, as it is at any smaller gap.
- **`split_site_tests` keeps a site whose occupancy is a rounded fraction** (WP-2006).
  Six images at 0.17, which is 1/6 printed to two decimals, sum to 1.02 and were taken for atoms in contact.
