- A magCIF whose `_space_group_magn.transform_BNS_Pp_abc` is not a (P,p) transform is refused,
  naming the file and the value. It was read into `MagneticSymmetry.setting` as written, with no
  word, and dropped from any rewrite. A comma closing the basis part (`'a,b,c,;0,0,0'`) is the one
  malformation read: the value without that comma, which `CIF_MAGNETIC_TRANSFORM_RESPELLED` reports.
