- A magnetic group given as a UNI, BNS or OG number stores `MagneticSymmetry.setting = None`, and its
  magCIF carries no `_space_group_magn.transform_BNS_Pp_abc` line, for the 218 of the 1651 groups
  on a space group with two origin choices. spglib's database serves those in origin choice 1
  where the published tables have choice 2, and both stored and wrote the identity transform
  `'a,b,c;0,0,0'` before, which is true only of groups served in the published setting. The
  operators a number resolves to are unchanged, and a project saved earlier keeps the value it
  stored.
