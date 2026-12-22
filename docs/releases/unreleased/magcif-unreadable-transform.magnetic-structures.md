- A magCIF whose `_space_group_magn.transform_BNS_Pp_abc` does not read as a (P,p) transform is refused,
  naming the file and the value, and offering `?` where the transform is not known. It was
  read into `MagneticSymmetry.setting` as written, with no word, and dropped from any rewrite.
